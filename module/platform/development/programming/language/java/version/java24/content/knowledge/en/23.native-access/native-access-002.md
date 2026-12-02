# Cảnh báo native access khi load thư viện và liên kết native method

## 1. Vì sao Java 24 bắt đầu cảnh báo khi dùng JNI?

Java có thể tương tác với mã C/C++ hoặc thư viện hệ điều hành qua **Java Native Interface (JNI)** và **Foreign Function & Memory (FFM) API**. Khả năng đó thiết yếu cho một số công việc: driver, xử lý ảnh, tăng tốc phần cứng, thư viện tương thích hệ thống, cơ chế native được framework dùng gián tiếp hoặc một số thuật toán bên ngoài JVM.

Tuy nhiên, native code hoạt động ngoài các bảo đảm thông thường của Java:

- Một con trỏ không hợp lệ hoặc thao tác ghi quá vùng nhớ có thể khiến **cả JVM sập**, không chỉ ném một exception Java.
- Thư viện native khi nạp có thể tự chạy mã khởi tạo của hệ điều hành, hoặc hàm `JNI_OnLoad` do thư viện định nghĩa.
- Liên kết một Java `native` method tới một hàm ở thư viện bên ngoài có thể sai kiểu tham số/calling convention mà JVM không xác minh được đầy đủ.
- Native code có thể dùng JNI để truy cập trạng thái trong JVM theo những cách phá vỡ tính toàn vẹn của ứng dụng.

**JEP 472 — Prepare to Restrict the Use of JNI** được đưa vào **JDK 24** để cảnh báo về hai điểm rủi ro nhất: **nạp thư viện native** và **liên kết (binding) native method**. JEP 472 cũng làm cho cơ chế cảnh báo JNI đồng bộ hơn với những *restricted methods* trong FFM API.

Mục tiêu là **integrity by default**: người phát triển/triển khai ứng dụng chủ động cấp quyền native access cho các **module thực sự cần**, thay vì mọi thư viện tự động có quyền gọi mã không được JVM quản lý.

**JEP 472 không xóa, không deprecate JNI và không cấm toàn bộ JNI trong Java 24.** Trên JDK 24–27 hiện hành, thao tác native chưa được cấp quyền vẫn **được thực hiện và in cảnh báo theo mặc định**. Khi một phiên bản JDK tương lai chuyển sang chặn mặc định, ứng dụng chưa cấu hình quyền sẽ gặp lỗi; **chưa được khẳng định JDK 27 đã chặn mặc định**.

### Trạng thái phiên bản (đối chiếu 29/11/2026)

| Phiên bản | Trạng thái JNI/native access | Cách chuẩn bị |
| --- | --- | --- |
| **JDK 21** | Các điều kiện cảnh báo của **JEP 472 chưa được áp dụng**; FFM vẫn ở giai đoạn preview trong một số phiên bản trước JDK 22. | Không dùng JDK 21 làm phép thử quyết định độ tương thích native access của JDK 24+. |
| **JDK 22–23** | **FFM API final từ JDK 22/JEP 454**, những thao tác FFM bị hạn chế đã cần quyền native access. JNI chưa có chính sách cảnh báo đồng bộ của JEP 472. | Xác định ứng dụng dùng JNI, FFM hoặc cả hai. |
| **JDK 24** | **JEP 472**: cảnh báo khi dùng các thao tác JNI loading/linking chưa được cấp quyền; mặc định `--illegal-native-access=warn`. | Bật có chọn lọc bằng `--enable-native-access`; thử `deny`. |
| **JDK 25 LTS, 26, 27** | Cơ chế JEP 472 **tiếp tục áp dụng**; theo manpage JDK 27, mặc định **vẫn là `warn`**. | Giữ cấu hình phân quyền tối thiểu; chuẩn bị cho khả năng `deny` sẽ thành mặc định ở một bản tương lai. |

Trong module `JAVA_VERSION_JAVA24`, bài này chỉ tập trung vào những hướng dẫn **còn áp dụng hiện nay**: cơ chế cấp quyền của JEP 472, module path/classpath, công cụ `jnativescan`, JFR và kiểm thử `--illegal-native-access=deny`. Không dùng các chỉ thị từng áp dụng cho `--illegal-access` của Java 9 làm cách xử lý cảnh báo JNI.

### Kết quả cần đạt

Sau bài học, bạn có thể:

1. Phân biệt **load native library** và **link/bind native method**, hiểu vì sao hai thao tác có thể cảnh báo khác nhau.
2. Nhận diện module nào cần quyền khi gọi `System.loadLibrary`/`System.load` và module nào cần quyền khi **khai báo** một `native` method.
3. Giải thích `--enable-native-access` và các chế độ `--illegal-native-access=warn/deny/allow` trên JDK 24–27.
4. Chạy ví dụ JNI tối giản, thấy cảnh báo trong stderr và loại bỏ **đúng cách** khi cấp quyền cho module phù hợp.
5. Dùng `jnativescan`, JFR và kiểm thử vận hành để phát hiện dependency dùng native code.
6. Phân biệt warning do chính sách native access với lỗi **`UnsatisfiedLinkError`**, lỗi symbol, file DLL/SO/DYLIB không tìm thấy, hoặc lỗi ABI.
7. Lập kế hoạch nâng JDK/kiểm thử CI không phụ thuộc vào chế độ `allow` để che cảnh báo.

## 2. Hai sự kiện khác nhau: load thư viện và bind native method

Với JNI, một ứng dụng thường có hai bước:

```mermaid
flowchart TD
    A["Java application/module"] --> B["Gọi System.loadLibrary hoặc System.load"]
    B --> C{"Module gọi load đã có native access?"}
    C -->|"Có"| D["JVM/OS nạp thư viện và có thể gọi JNI_OnLoad"]
    C -->|"Chưa, warn"| E["In cảnh báo theo module, rồi tiếp tục load"]
    C -->|"Chưa, deny"| F["IllegalCallerException"]
    E --> D
    D --> G["Java gọi native method lần đầu"]
    G --> H{"Module KHAI BÁO native method có native access?"}
    H -->|"Có"| I["Bind method với hàm trong native library"]
    H -->|"Chưa, warn"| J["Cảnh báo nếu module chưa được cảnh báo"]
    H -->|"Chưa, deny"| K["IllegalCallerException"]
    J --> I
    I --> L["Thực thi native code"]
```

Hai điểm cần quyền **không nhất thiết thuộc cùng module**.

### 2.1. Nạp thư viện bằng `System.loadLibrary`, `System.load` và `Runtime`

JDK 24 trở đi xem các thao tác sau là restricted do có thể chạy mã native ngay khi tải:

- `System.loadLibrary(String libname)` — tải thư viện theo **tên logic**; JVM tìm file hệ điều hành phù hợp như `libmathbridge.so`, `libmathbridge.dylib` hoặc `mathbridge.dll`.
- `System.load(String absolutePath)` — tải thư viện từ **đường dẫn tuyệt đối** theo hợp đồng của Java.
- `Runtime.getRuntime().loadLibrary(String)`.
- `Runtime.getRuntime().load(String)`.

Quyền native access cần được bật cho **module chứa lớp gọi các phương thức load**, bởi đó là *caller module* thực hiện restricted invocation. Không phải module `java.base` chỉ vì `System` được định nghĩa trong `java.base`.

Một thư viện native có thể chứa hàm khởi tạo được chạy ngay trong `load` và hàm `JNI_OnLoad` được JVM gọi khi thư viện được nạp. Vì vậy cảnh báo **có thể xuất hiện trước khi Java gọi bất kỳ `native` method nào**.

### 2.2. Liên kết một `native` method khi được gọi lần đầu

Một phương thức Java được khai báo, ví dụ:

```java
package com.example.bridge;

public final class NativeCodec {
    public static native int compress(byte[] source);
}
```

Chỉ **khai báo** một `native` method hoặc biên dịch lớp chứa nó **không tự làm phát sinh cảnh báo binding**. Khi phương thức native này **được gọi lần đầu**, JVM tìm và liên kết nó với hàm trong thư viện thích hợp; bước liên kết (*binding*) được xem là restricted.

**Module cần quyền là module khai báo method native** — trong ví dụ là module chứa `com.example.bridge.NativeCodec`, **không đơn thuần là module của lớp nào gọi `NativeCodec.compress`**.

Điều này đặc biệt quan trọng khi một application module gọi JNI của thư viện third-party: ứng dụng có thể không khai báo `native` method nào, nhưng vẫn cần **cấp native access cho module của thư viện**.

### 2.3. Một module thường chỉ cảnh báo một lần

Ở chế độ mặc định `warn`, HotSpot phát **tối đa một cảnh báo cho mỗi module chưa được cấp native access**:

- Nếu thao tác `System.loadLibrary` của module X đã cảnh báo trước, việc bind `native` method cũng trong module X thường **không in thêm cảnh báo thứ hai**.
- Nếu module Y chưa được cấp native access **khai báo** một `native` method và việc load do module X thực hiện, Y có thể phát cảnh báo khi lần đầu bind method của Y.
- Các phương thức native được gọi hàng nghìn lần **không sinh ra hàng nghìn cảnh báo**; ở cùng module cảnh báo xuất hiện tại restricted operation đầu tiên.
- Cảnh báo được ghi ra **standard error (stderr)**, không phải `System.out`.

**Không thấy cảnh báo không đủ kết luận không dùng native code.** Module có thể đã được cấp quyền, restricted path chưa được chạy, module đã cảnh báo trước đó hoặc cấu hình `allow` đang che cảnh báo. Vì thế phải dùng thêm scanning và kiểm thử `deny`.

## 3. Đọc cảnh báo đúng nguyên nhân

### 3.1. Cảnh báo khi load

Một thông báo mẫu theo JEP 472:

```text
WARNING: A restricted method in java.lang.System has been called
WARNING: java.lang.System::loadLibrary has been called by com.example.NativeLoader in an unnamed module
WARNING: Use --enable-native-access=ALL-UNNAMED to avoid a warning for callers in this module
WARNING: Restricted methods will be blocked in a future release unless native access is enabled
```

**Đây là mẫu minh họa**, không phải yêu cầu kiểm tra từng ký tự của output. Lời nhắc thực tế có thể có `System::load` thay vì `System::loadLibrary`, tên lớp/module, đường dẫn JAR khác nhau hoặc cách trình bày thay đổi theo JDK.

Cách đọc:

1. **Restricted method**: thao tác nạp thư viện.
2. **Caller**: lớp/module thực hiện thao tác.
3. **Suggested option**: cho phép đúng module đó dùng native access.
4. **Future restriction**: cảnh báo về chính sách Java đang tiến tới, không tuyên bố thao tác đã bị chặn trong JDK 27.

### 3.2. Cảnh báo khi bind

Nếu library đã được tải từ module có quyền nhưng method được khai báo trong module khác chưa có quyền, một mẫu cảnh báo là:

```text
WARNING: A native method in com.example.bridge.NativeCodec has been bound
WARNING: NativeCodec::compress in module com.example.bridge has been called
WARNING: Use --enable-native-access=com.example.bridge to avoid a warning for native methods declared in com.example.bridge
WARNING: Native methods will be blocked in a future release unless native access is enabled
```

Chú ý điểm khác:

- Thông báo không nhất thiết nói `System.loadLibrary`.
- Tên module đáng quan tâm là **module khai báo native method**.
- Cảnh báo được tạo khi **binding lần đầu**, không phải mỗi lần method được gọi.
- Khi dùng `--illegal-native-access=deny`, bước binding không được cấp quyền dẫn đến **`IllegalCallerException`** trước khi native method thực thi.

### 3.3. Cảnh báo native access không phải ngoại lệ từ thư viện

| Hiện tượng | Nó nói lên điều gì? | Cách xử lý |
| --- | --- | --- |
| `WARNING: ... restricted method ...` | Java phát hiện native access chưa được cấp; ở `warn` vẫn cho tiếp tục. | Xác định đúng module; cấp quyền có chọn lọc sau khi audit. |
| `WARNING: ... native method ... bound` | JVM vừa liên kết lần đầu một `native` method thuộc module chưa có quyền. | Cấp quyền cho **module khai báo method**. |
| `java.lang.IllegalCallerException` với `deny` | Bị chính sách native access chặn. | Kiểm tra launcher flags, module và đường restricted operation. |
| `java.lang.UnsatisfiedLinkError: no ... in java.library.path` | Thư viện OS không tìm thấy, bị thiếu hoặc không tải được. | Sửa location, platform binary, `java.library.path`, dependencies. |
| `java.lang.UnsatisfiedLinkError` khi gọi method | Không tìm thấy symbol phù hợp hoặc JNI naming/signature/ABI sai. | Dùng `javac -h`, kiểm tra symbol exported và C signature. |
| Process sập với lỗi native | Native code có undefined behavior, access sai memory/ABI. | Debug thư viện C/C++, crash logs, sanitizers, kiểm thử bên ngoài JVM. |

**Không sửa `UnsatisfiedLinkError` bằng cách bật `--enable-native-access` nếu lỗi thực sự do thiếu thư viện/symbol**. Một ứng dụng có thể đồng thời có native access warning **và** `UnsatisfiedLinkError`; cần xử lý độc lập.

## 4. Ba chế độ xử lý truy cập trái quyền trên JDK 24–27

JVM cung cấp:

```text
--illegal-native-access=allow
--illegal-native-access=warn
--illegal-native-access=deny
```

| Chế độ | Thao tác chưa được cấp native access | Mục đích |
| --- | --- | --- |
| **`warn`** | **Cho chạy** và **in tối đa một cảnh báo trên mỗi module**. **Mặc định JDK 24–27**. | Phát hiện phụ thuộc JNI/FFM trước khi chính sách trở nên nghiêm ngặt. |
| **`deny`** | **Ném `IllegalCallerException`** tại restricted operation. | Kiểm thử khả năng tương thích tương lai và fail-fast trong CI/staging. |
| **`allow`** | Cho chạy **không cảnh báo**, kể cả khi module chưa được cấp quyền. | Chỉ hữu ích khi hiểu rõ rủi ro tạm thời; **không phải cách sửa bền vững**. |

Khi module đã được cấp quyền bằng `--enable-native-access`, những thao tác native access được cho phép đối với module đó **bất kể mode chung là `warn` hay `deny`**. Đây là cấu hình mong muốn: **deny cho phần lớn module, cho phép đúng những module đã được duyệt**.

**Đến JDK 27, mặc định vẫn là `warn`.** Theo tài liệu Oracle, **`deny` sẽ trở thành mặc định ở một bản JDK tương lai chưa xác định**; `--illegal-native-access` và các chế độ chuyển tiếp có thể bị loại bỏ theo kế hoạch. Không tuyên bố một mốc GA cụ thể nếu chưa có nguồn chính thức.

### 4.1. Chạy thử tương thích kiểu tương lai

```bash
# Phát hiện native access không được cấp, không cần đổi binary.
java --illegal-native-access=deny -jar app.jar

# Cấp quyền cho module JNI đã xác minh, vẫn chặn module khác.
java --illegal-native-access=deny \
     --enable-native-access=com.example.nativebridge \
     --module-path libs:mods \
     --module com.example.app/com.example.app.Main
```

Ví dụ module path ở trên dùng dấu `:` kiểu Linux/macOS; trên Windows module path dùng `;`. Đây là **lệnh minh họa ứng dụng đã có module tương ứng**, không phải ví dụ mã hoàn chỉnh. Phải sửa tên module, main class và đường dẫn theo dự án thật.

**Không chuyển toàn bộ production sang `deny` mà chưa chạy integration tests với mọi đường JNI/FFM cần thiết.** Để kiểm thử, bật `deny` ở staging/CI và chỉ mở quyền đã được kiểm kê; dùng canary khi triển khai.

## 5. Cấp quyền đúng module: `--enable-native-access`

Có hai mẫu phổ biến.

### 5.1. Ứng dụng classpath: `ALL-UNNAMED`

Nếu code ở **classpath**, nó nằm trong **unnamed module** của class loader tương ứng. Lệnh:

```bash
java --enable-native-access=ALL-UNNAMED -cp app.jar com.example.Main
```

cho phép native access cho **các unnamed modules**, bao gồm ứng dụng và các thư viện nằm trên classpath. Nếu một thư viện ở **named module** trên module path, `ALL-UNNAMED` **không** tự cấp quyền cho module có tên đó.

Đây là cách thực dụng khi ứng dụng chưa dùng JPMS, nhưng **phạm vi rộng**. Cấp quyền cho một dependency chưa kiểm soát trên classpath cũng cấp quyền cho các code classpath khác. Khi có yêu cầu integrity nghiêm ngặt, nên cô lập code native vào **named module** để cho phép chính xác hơn.

### 5.2. Ứng dụng module path: chọn tên module

```bash
java --enable-native-access=com.example.nativebridge \
     --module-path mods \
     --module com.example.app/com.example.app.Main
```

Lệnh này cấp native access cho **module `com.example.nativebridge`**. Những code trong module khác không tự có quyền.

Nếu **module A tải thư viện** bằng `System.loadLibrary` còn **module B khai báo native method**, **cả A và B có thể cần quyền**:

```bash
java --illegal-native-access=deny \
     --enable-native-access=com.example.loader,com.example.nativebridge \
     --module-path mods \
     --module com.example.app/com.example.app.Main
```

Không dùng một tên **package** như `com.example.nativebridge.impl` nếu đó chỉ là package mà không phải module name. Với automatic module, tên được JVM suy từ JAR; nên xác minh tên thật bằng `jar --describe-module --file library.jar` hoặc JDK tooling trước khi cấu hình.

### 5.3. Module nào cần quyền trong những tình huống thực tế?

| Tình huống | Module cần quyền |
| --- | --- |
| `app.Main` ở classpath gọi `System.loadLibrary` | **`ALL-UNNAMED`**. |
| Module `com.vendor.codec` gọi `System.loadLibrary` | **`com.vendor.codec`**. |
| Module `com.vendor.codec` khai báo `public native int decode(...)` | **`com.vendor.codec`**, kể cả caller ở module khác. |
| Module `com.example.loader` tải thư viện; `com.vendor.codec` khai báo method | **Hai module** nếu cả load lẫn binding là restricted operations. |
| Ứng dụng chỉ gọi method Java bình thường của library, library tự dùng JNI | Thường **module của library**, không phải module caller chỉ vì caller sử dụng API Java của nó. |
| Code dùng FFM `SymbolLookup.libraryLookup`/`Linker.downcallHandle` | **Module gọi restricted FFM method**. |
| Thư viện Java thuần không dùng JNI hoặc restricted FFM methods | **Không cần** native access chỉ vì chạy trên JDK 24+. |

**Cấp quyền là quyết định của application developer/deployer**, không phải cách library author mặc nhiên ép tất cả ứng dụng dùng thư viện phải cấp quyền. Library maintainer nên **ghi rõ tên module và nhu cầu native access** trong tài liệu tích hợp.

### 5.4. Các cách cấp quyền khác được Java hỗ trợ

| Cách | Ví dụ | Khi nào phù hợp |
| --- | --- | --- |
| Launcher | `--enable-native-access=M1,M2` | Cách minh bạch, ưu tiên trong deployment config. |
| `JDK_JAVA_OPTIONS` | `JDK_JAVA_OPTIONS='--enable-native-access=M1'` | Runtime launcher được vận hành qua biến môi trường; cần kiểm soát kế thừa vào các JVM khác. |
| Java argument file | `java @jvm-options app.Main` | Script/CI muốn quản lý tập JVM options có version. |
| Executable JAR manifest | `Enable-Native-Access: ALL-UNNAMED` | Đóng gói ứng dụng classpath chạy bằng `java -jar`; **chỉ giá trị `ALL-UNNAMED` được hỗ trợ** cho manifest entry này. |
| `jlink` runtime image | Plugin `--add-options` | Đóng JVM flags vào image có kiểm soát. |
| Dynamic module layer | `ModuleLayer.Controller.enableNativeAccess(module)` | Trường hợp nâng cao tạo module động; **bản thân phương thức này cũng restricted** và bị kiểm soát quyền. |

Kiểm tra trạng thái quyền trong code bằng:

```java
Module module = NativeBridge.class.getModule();
System.out.println("Module: " + module.getName());
System.out.println("Native access enabled: "
        + module.isNativeAccessEnabled());
```

Đây là đoạn tích hợp, giả định `NativeBridge` là class trong module cần xem. Với classpath, `module.getName()` có thể trả `null` (unnamed module). **Không dùng introspection rồi tự bypass restriction**; trạng thái này chỉ phục vụ chẩn đoán và kiểm thử.

## 6. Ví dụ thực hành: Java JNI tải `libnativeadder` và bind `native` method

Ví dụ tối giản sau giúp thấy cảnh báo từ **thao tác load** và kiểm tra kết quả của **native method**. Thực hành yêu cầu **một JDK 24–27** và **C compiler** trong môi trường Linux; **bài học này chỉ lưu nội dung Markdown**, không tự tạo các tệp demo trong workspace dự án.

### 6.1. File `NativeAdder.java`

```java
public final class NativeAdder {
    static {
        // nativeadder là tên LOGIC; JVM tự ánh xạ sang libnativeadder.so,
        // libnativeadder.dylib hoặc nativeadder.dll theo hệ điều hành.
        System.loadLibrary("nativeadder");
    }

    private NativeAdder() {}

    public static native int add(int a, int b);

    public static void main(String[] args) {
        System.out.println("Module: " + NativeAdder.class.getModule());
        System.out.println("Native allowed: "
                + NativeAdder.class.getModule().isNativeAccessEnabled());
        System.out.println("Native sum: " + add(7, 5));
    }
}
```

Tại sao có hai điểm nhạy cảm?

- `static` initializer gọi `System.loadLibrary("nativeadder")` khi lớp được khởi tạo. Đây là **restricted library load**.
- `public static native int add(int,int)` khai báo method được JVM **bind với C function** khi gọi `add(7, 5)` lần đầu.
- Cả hai thuộc **unnamed module** khi biên dịch/chạy qua classpath. Vì cảnh báo **tối đa một lần mỗi module**, trong ví dụ thường chỉ có **một nhóm WARNING lúc load** — không phải hai nhóm độc lập.

### 6.2. Sinh JNI header

Dùng JDK đã chọn:

```bash
java -version
javac -version
javac -h . NativeAdder.java
```

`javac -h .` tạo `NativeAdder.h` với **JNI signature chính xác** cho phương thức `add`. Dùng header này để tránh tự đoán tên symbol hoặc kiểu JNI.

### 6.3. File `NativeAdder.c`

```c
#include <jni.h>
#include "NativeAdder.h"

JNIEXPORT jint JNICALL Java_NativeAdder_add(
        JNIEnv *env, jclass cls, jint a, jint b) {
    (void) env;
    (void) cls;
    return a + b;
}
```

Đây là hàm C tương ứng với `public static native int add(int,int)`. Tham số thứ hai là `jclass` vì method **static**; với method instance nó thường là `jobject`. `JNIEXPORT`/`JNICALL` phục vụ export ABI và calling convention phù hợp nền tảng.

### 6.4. Build shared library trên Linux

```bash
# JAVA_HOME phải trỏ tới JDK thực tế.
echo "$JAVA_HOME"
cc -O2 -fPIC -shared \
   -I "$JAVA_HOME/include" \
   -I "$JAVA_HOME/include/linux" \
   -o libnativeadder.so NativeAdder.c
```

Lệnh `cc` trên chỉ dành cho **Linux x64/AArch64 tương ứng compiler/JDK**; trên macOS dùng convention `.dylib`/include platform `darwin`, còn Windows dùng DLL và compiler toolchain thích hợp. Không sao chép nguyên cờ `-fPIC`/`-shared` của Linux sang MSVC.

**Cẩn trọng:** JVM chạy Java 64-bit cần native library build đúng kiến trúc/ABI và đáp ứng các runtime dependencies. `-Djava.library.path` có thể giúp tìm thư viện, nhưng không thay thế việc cấp quyền native access.

### 6.5. Chạy trên JDK 24–27 ở chế độ mặc định `warn`

```bash
java -Djava.library.path=. NativeAdder
```

Output mẫu:

```text
WARNING: A restricted method in java.lang.System has been called
WARNING: ... System.loadLibrary ... NativeAdder ... ALL-UNNAMED ...
WARNING: ... --enable-native-access=ALL-UNNAMED ...
Module: unnamed module ...
Native allowed: false
Native sum: 12
```

**Các dòng có dấu `...` là tóm tắt minh họa**, không phải nguyên văn JVM. Cảnh báo được ghi ra **stderr** và có thể được hiển thị xen kẽ với `stdout`. Giá trị chính cần kiểm tra: **native access của module chưa bật**, nhưng chương trình vẫn in `Native sum: 12` trong chế độ `warn`.

Không bắt buộc phải thấy hai warning: lần gọi `System.loadLibrary` có thể đã dùng “suất cảnh báo” của unnamed module, nên lần bind `add` không in thêm.

### 6.6. Chạy lại với quyền `ALL-UNNAMED`

```bash
java --enable-native-access=ALL-UNNAMED \
     -Djava.library.path=. \
     NativeAdder
```

Output nghiệp vụ:

```text
Module: unnamed module ...
Native allowed: true
Native sum: 12
```

Khi được cấp quyền đầy đủ, **không có warning native access của module này**; lỗi khác như không tìm thấy file `.so` vẫn có thể phát sinh. Cờ `-Djava.library.path=.` và `--enable-native-access=ALL-UNNAMED` giải quyết **hai vấn đề riêng**: tìm file binary và cấp quyền thực hiện restricted operations.

### 6.7. Chạy `deny` để kiểm chứng fail-fast

```bash
# THẤT BẠI đúng kỳ vọng: module chưa có quyền.
java --illegal-native-access=deny \
     -Djava.library.path=. \
     NativeAdder

# THÀNH CÔNG: cấp quyền cần thiết.
java --illegal-native-access=deny \
     --enable-native-access=ALL-UNNAMED \
     -Djava.library.path=. \
     NativeAdder
```

Khi chạy lệnh thứ nhất, `System.loadLibrary` bị chặn với `IllegalCallerException`. Vì lời gọi nằm trong **static initializer**, lỗi hiển thị có thể kèm ngữ cảnh khởi tạo lớp; đừng coi chính xác hình thức stack trace là contract cho mọi build.

Lệnh thứ hai vẫn in `Native sum: 12`. Đây là bài test minh họa cho điều kiện **được phép thực hiện JNI**; nó **không chứng minh native code an toàn hoặc đúng toàn diện**.

**Quan trọng:** Nếu một library thiếu hoặc bị build sai, cả `warn` và `deny` đã cấp quyền đều có thể thất bại với `UnsatisfiedLinkError`. Hãy phân biệt **access policy failure** với **native linkage failure**.

## 7. Bài toán thực tế: loader và nơi khai báo method ở hai module khác nhau

Với hệ thống phân lớp:

```text
com.example.bootstrap
    └─ NativeLoader.load()  → System.loadLibrary("codec")

com.vendor.codec
    └─ NativeCodec.decode(...)  → public native ...

com.example.application
    └─ Gọi API Java của com.vendor.codec
```

Khi `com.example.bootstrap` thực hiện `load`, nó cần **native access của chính nó**. Khi `com.vendor.codec` khai báo `native` method và method được bind lần đầu, **`com.vendor.codec` cũng cần native access**, ngay cả khi code gọi method đến từ `com.example.application`.

Cấu hình rõ ràng:

```bash
java --illegal-native-access=deny \
     --enable-native-access=com.example.bootstrap,com.vendor.codec \
     --module-path mods \
     --module com.example.application/com.example.application.Main
```

Nếu chỉ cấp `com.example.bootstrap`, thao tác **load** có thể thành công nhưng binding `com.vendor.codec.NativeCodec.decode` sẽ bị chặn. Nếu chỉ cấp `com.vendor.codec`, binding được cấp quyền nhưng loader có thể bị chặn ngay ở `System.loadLibrary`.

Không phải mọi thư viện được thiết kế như trên. Nhiều JNI library vừa load vừa khai báo native method trong **cùng một module**, khi đó chỉ cần cấp quyền cho module đó. Các thư viện Java khác có thể dùng **FFM** hoặc gọi JNI thông qua một module tiện ích; hãy xác minh đường thực tế thay vì suy theo package của ứng dụng.

### 7.1. Vì sao caller ở module khác không tự cần quyền?

Giả sử:

```java
// Đoạn minh họa bên ứng dụng; method đã được định nghĩa trong library.
int output = NativeCodec.decode(data);
```

Đây là một lời gọi Java bình thường tới `NativeCodec.decode`; khi runtime xử lý **binding của native method**, module khai báo `NativeCodec` là nơi phát sinh nhu cầu quyền native access. Bản thân caller module không cần quyền chỉ vì nó gọi method đó.

**Khác với restricted `System.loadLibrary`:** nếu chính caller module gọi `System.loadLibrary`, nó đang thực hiện restricted operation, nên module của nó cần quyền.

## 8. FFM API cùng chính sách, nhưng không phải mọi lời gọi FFM đều restricted

**FFM API** được chuẩn hóa từ **JDK 22 (JEP 454)** và là **hướng tích hợp được ưu tiên** khi có thể thay JNI, bởi API mang đến cơ chế memory segment, arena/lifetime và function descriptor trong Java. Tuy nhiên, các thao tác nguy hiểm của FFM cũng cần native access:

| FFM operation | Vì sao restricted? |
| --- | --- |
| `SymbolLookup.libraryLookup(...)` | Việc nạp thư viện có thể kích hoạt mã native ngay lập tức. |
| `Linker.downcallHandle(...)` | Tạo một liên kết tới hàm native; chữ ký sai có thể gây crash/memory corruption. |
| `Linker.upcallStub(...)` | Tạo stub để native gọi lại Java theo function descriptor. |
| `MemorySegment.reinterpret(...)` | Có thể thay đổi giả định kích thước/vòng đời vùng nhớ ngoài. |
| `AddressLayout.withTargetLayout(...)` | Có thể dẫn tới dereference vùng nhớ native không hợp lệ. |
| `ModuleLayer.Controller.enableNativeAccess(...)` | Lan truyền quyền native access nên chính nó phải được kiểm soát. |

**Không phải mọi thao tác với `MemorySegment` đều restricted**: những thao tác memory-safe trong phạm vi segment vẫn có hợp đồng riêng. Hãy đọc **Javadoc trên JDK đích** của từng phương thức được đánh dấu restricted.

Ví dụ minh họa FFM tích hợp (không phải tệp độc lập):

```java
import java.lang.foreign.Arena;
import java.lang.foreign.SymbolLookup;

try (Arena arena = Arena.ofConfined()) {
    SymbolLookup lookup = SymbolLookup.libraryLookup("mathbridge", arena);
    // Tiếp tục lookup symbol, tạo Linker.downcallHandle đúng signature.
}
```

`SymbolLookup.libraryLookup` là restricted method. Nếu gọi từ một module chưa được cấp quyền, nó phát warning ở JDK 24–27 `warn` hoặc `IllegalCallerException` ở `deny`. Cấp quyền module tương ứng bằng **cùng `--enable-native-access`** như JNI.

**FFM không biến mọi native function trở thành an toàn** và **không luôn thay được mọi JNI workflow**, đặc biệt khi native code cần tương tác sâu với Java objects. Mục tiêu dài hạn là hạn chế rủi ro và giảm sự phụ thuộc vào những phần JNI nguy hiểm, **không phải xóa JNI khỏi Java**.

## 9. Dò nguồn native access bằng `jnativescan` và JFR

Warnings runtime chỉ cho biết **đường đã thực thi**. Trong một ứng dụng lớn, JNI có thể ẩn trong driver, native transport, compression, database client, image processing, cryptography hoặc một thư viện được tải có điều kiện theo OS.

### 9.1. `jnativescan`: quét bytecode trước khi chạy

Từ JDK 24, công cụ **`jnativescan`** giúp dò trong classpath/module path:

- Các lời gọi tới **restricted methods**.
- Những khai báo **`native` method** có khả năng bị bind.
- Các module có thể cần `--enable-native-access`.

Ví dụ với JAR classpath:

```bash
jnativescan --class-path app.jar
```

In danh sách module dự kiến cần quyền:

```bash
jnativescan --class-path app.jar --print-native-access
```

Khi ứng dụng có nhiều dependency classpath, cung cấp **classpath giống thực tế** (cú pháp phân cách đường dẫn khác theo OS); không chỉ scan `app.jar` nếu các JNI dependencies nằm ở những JAR riêng.

Với named modules:

```bash
jnativescan --module-path mods \
           --add-modules com.example.application
```

Trước khi tự động tạo flags từ kết quả, kiểm tra output trong toolchain JDK cụ thể:

```bash
jnativescan --help
jnativescan --version
```

**Hạn chế:** `jnativescan` là **static scanner**. Nó không đảm bảo phát hiện mọi dynamic reflective call, native library được nạp bởi code C, plugin tải muộn hoặc class mà scanner không có input. Nó cũng có thể báo những nhánh bytecode **không chạy trong workload**. Vì vậy cần kết hợp **runtime logs, integration tests và kiểm thử `deny`**.

### 9.2. Java Flight Recorder (JFR)

JFR có những event liên quan đến native library:

- `jdk.NativeLibraryLoad`.
- `jdk.NativeLibraryUnload`.

Ghi một lần chạy của ứng dụng:

```bash
java -XX:StartFlightRecording=filename=native-access.jfr,dumponexit=true \
     -jar app.jar
```

Xem event:

```bash
jfr print --events jdk.NativeLibraryLoad,jdk.NativeLibraryUnload \
    native-access.jfr
```

**Giới hạn:** các event này quan sát **library load/unload**; chúng **không tự thay thế kiểm tra binding của mọi `native` method**, không chứng minh module có quyền hay không và không bảo đảm mọi event được bật trong cấu hình JFR hiện tại. Có thể cần chỉnh recording settings cho workload thực.

### 9.3. Đối chiếu ba nguồn bằng chứng

| Công cụ | Thấy gì? | Không thấy đầy đủ điều gì? |
| --- | --- | --- |
| **`jnativescan`** | Bytecode có restricted calls/`native` declarations. | Các đường reflection/native dynamic ngoài phạm vi scan và việc có thực thi. |
| **Runtime warnings stderr** | Module vi phạm đầu tiên được kích hoạt dưới `warn`. | Những truy cập sau đó trong cùng module hoặc những đường chưa chạy. |
| **`--illegal-native-access=deny`** | Các đường restricted trong test không được cấp quyền sẽ thất bại. | Những nhánh không được chạy trong test. |
| **JFR native library events** | Load/unload native libraries trong giai đoạn ghi. | Binding của mọi native method, module permissions và các lời gọi không liên quan library loading. |
| **`Module.isNativeAccessEnabled()`** | Quyền của một module **ở runtime đó**. | Mã native có bug, file binary có sẵn hay full coverage. |

Kết luận thực tế cần **scan đầy đủ + cho chạy tất cả đường quan trọng + deny smoke tests + review dependency và deployment flags**.

## 10. Manifest, JPMS và giới hạn của cấp quyền

### 10.1. Executable JAR manifest

Đối với ứng dụng chạy bằng `java -jar app.jar` và library native nằm trên classpath, manifest có thể chứa:

```text
Manifest-Version: 1.0
Main-Class: com.example.Main
Enable-Native-Access: ALL-UNNAMED
```

Lúc chạy:

```bash
java -jar app.jar
```

Chỉ `ALL-UNNAMED` là giá trị được hỗ trợ trong **`Enable-Native-Access` manifest attribute**. Không đưa `Enable-Native-Access: com.example.nativebridge` vào manifest rồi cho rằng được cấp quyền cho named module; với named modules, dùng launcher `--enable-native-access=M1,M2` hoặc cơ chế phù hợp runtime.

**Khuyến nghị vận hành:** Ưu tiên lưu quyết định cấp quyền trong deployment manifests/start scripts, để security reviewers nhìn thấy một cách tường minh. Đưa quyền vào JAR manifest có thể hợp lý khi ứng dụng thực sự chỉ chạy dưới `java -jar`; vẫn cần kiểm thử launcher và các dependency thực tế.

### 10.2. Automatic module làm bước chuyển tiếp

Một third-party JAR chưa có `module-info.class` có thể được đưa lên **module path** để trở thành *automatic module*. Khi đó ứng dụng có thể cấp quyền theo **module name** của automatic module thay vì cho toàn `ALL-UNNAMED`.

Điểm cần kiểm tra:

1. Tên module thực tế: dùng `jar --describe-module --file some-lib.jar`.
2. Ứng dụng resolve module đó (đưa vào root module graph khi cần), không chỉ copy file vào thư mục.
3. Package exports/dependencies và khả năng chạy dưới module path có tương thích.
4. `--enable-native-access=automatic.module.name` được truyền tới launcher.
5. CI, IDE, test runner và runtime image dùng đúng cấu hình.
6. Khi upgrade library/JAR filename, **module name có thể thay đổi** nếu là automatic module; dùng `Automatic-Module-Name`/JPMS metadata do vendor cung cấp khi có.

Di chuyển JAR lên module path **không tự cấp native access**. Nó chỉ giúp bạn cấp quyền hẹp hơn bằng module name.

### 10.3. Không nhầm những cờ Java khác

| Cờ | Mục đích | Có thay quyền native access không? |
| --- | --- | --- |
| `--enable-native-access=...` | Cấp quyền cho restricted JNI/FFM operations theo module. | **Có**, đúng cơ chế của JEP 472. |
| `--illegal-native-access=warn/deny/allow` | Điều khiển phản ứng với thao tác **chưa được cấp quyền**. | **Không tự cấp quyền**; `allow` chỉ bỏ chặn/cảnh báo chung. |
| `--enable-preview` | Bật preview language/API của JDK tương ứng. | **Không**. JNI/FFM final không cần preview chỉ vì native. |
| `--add-opens` | Mở package cho deep reflection theo JPMS. | **Không**. |
| `--add-exports` | Mở truy cập type API ở package được export đặc biệt. | **Không**. |
| `-Djava.library.path=...` | Tìm dynamic library khi `loadLibrary`. | **Không**. |
| `-Djdk.module.illegalAccess=...` hoặc `--illegal-access` cũ | Thuộc các cơ chế reflection/compatibility đã thay đổi qua các JDK cũ. | **Không liên quan**; đừng dùng làm workaround JNI. |
| `--enable-native-access=ALL-UNNAMED` | Cho mọi unnamed module có quyền native. | **Có nhưng rộng**, nên thay bằng named module khi có thể. |

Chính sách native access là **opt-in về tính toàn vẹn của JVM**, không phải **sandbox an ninh OS**. Một library native độc hại hoặc có lỗi vẫn có thể gây hỏng heap/crash sau khi được cấp quyền. Cần tiếp tục quản lý nguồn thư viện, signature/supply chain, quyền OS, architecture và cập nhật bản vá.

## 11. Tích hợp vào build, test, CI/CD và container

### 11.1. Chạy với đúng launcher flags

Một ví dụ classpath cho quá trình integration test:

```bash
java --illegal-native-access=deny \
     --enable-native-access=ALL-UNNAMED \
     -Djava.library.path=./native \
     -cp "app.jar:lib/*" \
     com.example.Main
```

Trên Windows, dấu phân cách classpath là `;` thay vì `:`; `java.library.path` và binary DLL phải phù hợp platform.

Một ví dụ named module:

```bash
java --illegal-native-access=deny \
     --enable-native-access=com.vendor.nativeengine \
     --module-path mods \
     --module com.example.app/com.example.app.Main
```

Các lệnh trên là **mẫu để thay tên/đường dẫn thật**, không phải dự án demo đang tồn tại. Trong Maven/Gradle test runners, phải truyền JVM args vào **process chạy tests**, không chỉ `javac` hoặc build daemon. Các test native cần có đúng library binary/ABI và thư mục phát hành.

### 11.2. Ma trận kiểm thử tối thiểu

| Kịch bản | Kỳ vọng |
| --- | --- |
| JDK 24–27, `warn`, chưa cấp quyền, đường JNI chạy | Có warning trên stderr (tối đa một/module), chức năng native thành công nếu library hợp lệ. |
| `deny`, không cấp quyền, có `System.loadLibrary` | Restricted load thất bại với `IllegalCallerException`. |
| `deny`, cấp đúng module load/bind | Không còn lỗi native access policy và kết quả nghiệp vụ đúng. |
| `deny`, cấp module loader nhưng bỏ module khai báo native | Load được nhưng binding lần đầu ở module chưa có quyền bị chặn. |
| `deny`, cấp module khai báo method nhưng bỏ module loader | Thao tác load của module không có quyền bị chặn. |
| Không tìm được binary `.so/.dll/.dylib` | `UnsatisfiedLinkError` dù đã cấp native access. |
| Sai JNI exported symbol/ABI | Linking/invocation thất bại hoặc crash; không sửa bằng quyền native. |
| Chỉ test compile, không chạy đường native | Có thể **không có warning**, không chứng minh tương thích. |
| App đổi dependency/agent/JDK | Quét lại `jnativescan` và chạy regression `deny`. |
| Container image đổi architecture | Dùng đúng binary/version và kiểm tra JVM startup/native library load. |

### 11.3. Một pipeline nâng cấp có thể thực hiện

1. **Inventory:** liệt kê native dependencies và Java/JNI entrypoints bằng `jnativescan`, source scan, dependency metadata.
2. **Baseline:** chạy JDK 24–27 ở `warn`, thu stderr và JFR ở workload test đủ bao phủ.
3. **Attribution:** xác định module thực sự thực hiện load và module khai báo `native` method; kiểm tra tên module khi dùng JPMS/automatic modules.
4. **Restrict:** ưu tiên module path, cấp `--enable-native-access` cho module tối thiểu; tránh `ALL-UNNAMED` nếu có cách cấp hẹp.
5. **Fail-fast:** bật `--illegal-native-access=deny` trong CI/staging, thực thi mọi chức năng JNI/FFM quan trọng.
6. **Validate OS/ABI:** thử Linux, macOS, Windows hoặc architecture/containers mà sản phẩm hỗ trợ; kiểm tra library path, native dependency chain, symbols và crash handling.
7. **Release:** đưa flags vào cấu hình deployment có version; ghi rõ vì sao module đó được cấp quyền.
8. **Monitor:** quan sát lỗi native library load, `IllegalCallerException`, `UnsatisfiedLinkError`, crash và thay đổi dependency.
9. **Migrate nếu phù hợp:** cập nhật JNI wrapper hoặc cân nhắc FFM API cho use case dễ mô tả bằng function descriptor/MemorySegment, nhưng vẫn cần cấp native access cho restricted calls.
10. **Retest khi nâng JDK:** đừng giả định `warn` sẽ tồn tại mặc định mãi hoặc một thư viện tương thích lâu dài mà không chạy `deny`.

**Lưu ý:** `--illegal-native-access=allow` không giúp ứng dụng tương thích với chính sách integrity-by-default tương lai. Nó chỉ **che cảnh báo ở hiện tại**, giảm khả năng phát hiện sự phụ thuộc trước khi bị chặn.

## 12. Phân tích lỗi và checklist thực hành

### 12.1. Các sai lầm phổ biến

| Sai lầm | Hậu quả | Sửa đúng |
| --- | --- | --- |
| “JDK 24 đã cấm JNI.” | Chẩn đoán sai các warning, tốn công thay JNI không cần thiết. | JEP 472 là **cảnh báo và chuẩn bị hạn chế**, không loại bỏ JNI. |
| “JDK 27 mặc định `deny`.” | Dùng sai chính sách thực tế. | JDK 27 **vẫn `warn`**, `deny` dự kiến thành mặc định ở bản tương lai. |
| “`System.loadLibrary` cảnh báo nghĩa là thư viện thiếu.” | Nhầm policy với `UnsatisfiedLinkError`. | Tách lỗi **quyền** khỏi lỗi **đường dẫn/ABI**. |
| “Khai báo `native` là sẽ cảnh báo lúc compile.” | Test không kích hoạt JNI nhưng tưởng đã kiểm thử. | Warning binding xảy ra lúc **gọi method lần đầu**. |
| “Một module có 10 JNI methods thì 10 warnings.” | Đếm sai số lượng native operations. | Tối đa **một warning cho mỗi module** ở `warn`. |
| “Chỉ cấp quyền module gọi method từ bên ngoài.” | Binding native method vẫn bị chặn. | Cấp quyền cho **module khai báo** method; thêm loader module nếu khác. |
| “`ALL-UNNAMED` cấp luôn cho named modules.” | Named JNI library vẫn gặp warning/error. | Dùng `--enable-native-access=module.name`. |
| “`--enable-preview` hoặc `--add-opens` sửa native warning.” | Không thay đổi điều kiện cấp quyền. | Dùng `--enable-native-access`. |
| “Đưa JAR lên module path tự cho phép native.” | Runtime vẫn chặn khi `deny`. | Resolve module rồi cấp native access đúng tên. |
| “`--illegal-native-access=allow` là giải pháp an toàn vĩnh viễn.” | Giấu vi phạm, tăng rủi ro khi nâng JDK. | Cấp quyền có chọn lọc và chạy `deny` trong CI. |
| “FFM thì không cần native access.” | Restricted FFM calls vẫn warning/throw. | Cấp quyền cho module thực hiện restricted FFM methods. |
| “JDK cảnh báo là native code không an toàn, còn không cảnh báo thì native code an toàn.” | Suy luận sai về tính đúng của mã C/C++. | Warning biểu thị **permission policy**, không chứng minh an toàn memory/ABI. |
| “`jnativescan` phát hiện mọi dynamic native call.” | Bỏ sót thư viện tải bởi reflection/native code. | Kết hợp static scan, workload runtime, JFR và `deny`. |
| “Chỉ cần chạy test một OS.” | Bỏ sót DLL/SO/DYLIB hoặc ABI lỗi nền tảng. | Test đúng OS/architecture/toolchain triển khai. |

### 12.2. Bài tập

1. Dùng `NativeAdder.java` và `NativeAdder.c`, chạy trên JDK 24–27 ở chế độ `warn`; ghi lại warning về `System.loadLibrary` và kết quả `Native sum: 12`.
2. Chạy lại với `--enable-native-access=ALL-UNNAMED`; xác minh `Module.isNativeAccessEnabled()` trả `true` và native call vẫn đúng.
3. Dùng `--illegal-native-access=deny` khi không cấp quyền; giải thích vì sao bị chặn **ngay ở load**, không cần đợi bind method.
4. Đưa loader và class khai báo native method vào **hai named modules** trong một dự án thử nghiệm; chạy `deny` và lần lượt cấp quyền chỉ loader, chỉ bridge, cả hai. Ghi lại bước thất bại tương ứng.
5. Đổi tên thư viện ở `System.loadLibrary` thành một tên không tồn tại. Phân biệt `UnsatisfiedLinkError` với warning native access.
6. Dùng `jnativescan --class-path app.jar --print-native-access` để xem những module có thể cần quyền, đối chiếu với stderr runtime.
7. Bật JFR events `jdk.NativeLibraryLoad`/`jdk.NativeLibraryUnload` trên ứng dụng có native dependency. Vì sao chúng không chứng minh mọi binding thành công?
8. Chuyển một JAR JNI từ classpath lên module path dưới dạng automatic module, kiểm tra tên module và thu hẹp quyền thay vì `ALL-UNNAMED`.
9. So sánh `System.loadLibrary` với FFM `SymbolLookup.libraryLookup`: chúng khác API nhưng tại sao cùng bị hạn chế?
10. Lập checklist release cho ứng dụng dùng JNI gián tiếp qua một database driver: dependency inventory, quyền module, binary ABI, `deny` CI và cách xử lý khi provider update.

### 12.3. Checklist trước khi triển khai

- [ ] Nắm được **JDK version thực tế**; JDK 24–27 mặc định `warn`, không suy từ tương lai.
- [ ] Ghi nhận module **thực hiện load** và module **khai báo native method**.
- [ ] Không phụ thuộc vào warning xuất hiện lặp lại; mỗi module tối đa một warning.
- [ ] Dùng `jnativescan` và runtime tests thay vì chỉ grep source.
- [ ] Dùng **`--enable-native-access=M1,M2`** cho named modules; dùng `ALL-UNNAMED` khi thực sự triển khai classpath.
- [ ] Không nhầm `-Djava.library.path`, `--enable-preview` hoặc `--add-opens` với native permissions.
- [ ] Thử `--illegal-native-access=deny` cùng quyền đã cấp ở CI/staging.
- [ ] Kiểm tra native binaries và dependencies đúng OS/CPU/ABI.
- [ ] Xác nhận JFR/native library loads khi cần và giới hạn quyền truy cập logs/dumps.
- [ ] Audit/supply-chain review thư viện native trước khi cấp quyền.
- [ ] Không dùng `--illegal-native-access=allow` làm chiến lược lâu dài.
- [ ] Có kế hoạch kiểm thử lại khi nâng Java, dependency hoặc thay đổi launcher.

## 13. Nguồn chính thức và kết luận

- [OpenJDK JEP 472 — Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472): JDK 24, hai restricted operations (load/link), cảnh báo theo module, ý nghĩa `--enable-native-access` và `--illegal-native-access`.
- [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): xác nhận JEP 472 và thay đổi cảnh báo JNI/FFM từ JDK 24.
- [Oracle JDK 24 — Migration Guide: Restrictions on Accessing Native Code](https://docs.oracle.com/en/java/javase/24/migrate/migrating-jdk-8-later-jdk-releases.html): áp dụng chính sách JNI/FFM ở JDK 24.
- [Oracle JDK 27 — Migration Guide: Restrictions on and Warnings from Accessing Native Code](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html): hành vi `warn/deny/allow` và quy trình nâng cấp còn áp dụng trong JDK mới.
- [Oracle JDK 27 — `java` Launcher](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `--enable-native-access`, `--illegal-native-access`, module launcher/manifest/native permissions.
- [Oracle JDK 27 — Restricted Methods (FFM)](https://docs.oracle.com/en/java/javase/27/core/restricted-methods.html): các phương thức FFM bị hạn chế, cấp quyền theo module, `ModuleLayer.Controller.enableNativeAccess`.
- [Oracle JDK 27 — JNI Specification](https://docs.oracle.com/en/java/javase/27/docs/specs/jni/index.html): hợp đồng native methods, loading/binding, `JNI_OnLoad` và interface JNI.
- [Oracle JDK 27 — `System.loadLibrary` API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/System.html#loadLibrary(java.lang.String)): yêu cầu load native library và điều kiện restricted.
- [Oracle JDK 27 — `Module.isNativeAccessEnabled()`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Module.html#isNativeAccessEnabled()): chẩn đoán quyền native access theo module.
- [Oracle JDK 27 — `jnativescan`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jnativescan.html): quét bytecode restricted calls, native methods, `--print-native-access` và cách dùng module/class path.
- [Oracle JDK 27 — `jfr`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html): xem `jdk.NativeLibraryLoad`/`jdk.NativeLibraryUnload` trong Flight Recording.
- [OpenJDK JEP 454 — Foreign Function & Memory API](https://openjdk.org/jeps/454): FFM API final từ JDK 22, mục tiêu giảm rủi ro khi gọi mã native.

**Ghi nhớ:** Từ **JDK 24/JEP 472**, khi Java **nạp thư viện native** bằng `System.load`, `System.loadLibrary`, `Runtime.load` hoặc `Runtime.loadLibrary`, hoặc khi JVM **bind một `native` method được gọi lần đầu**, JVM kiểm tra quyền native access của **module thực hiện load** hoặc **module khai báo method**. Trên **JDK 24–27**, mặc định **`--illegal-native-access=warn`**, nên thao tác được thực hiện nhưng một module chưa được cấp quyền có thể **cảnh báo một lần trên stderr**. Đừng che warning bằng `allow`; hãy xác minh bằng `jnativescan`/tests, rồi cấp **`--enable-native-access=M1,M2`** hoặc `ALL-UNNAMED` khi cần. Kiểm thử **`--illegal-native-access=deny`** ngay bây giờ để sẵn sàng cho chính sách chặn mặc định trong tương lai, đồng thời xử lý riêng những lỗi đường dẫn/ABI như `UnsatisfiedLinkError`.

