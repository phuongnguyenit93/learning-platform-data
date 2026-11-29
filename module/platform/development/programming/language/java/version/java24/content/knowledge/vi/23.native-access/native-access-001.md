# JEP 472: Chuẩn bị hạn chế việc sử dụng JNI

## 1. Tại sao Java 24 bắt đầu cảnh báo về native access?

**JNI (Java Native Interface)** là cơ chế tiêu chuẩn cho phép Java gọi hàm trong thư viện native (C/C++), và cho phép mã native tương tác ngược lại với JVM. JNI rất hữu ích với driver, codec, cơ sở dữ liệu, hệ điều hành, các thư viện tính toán và thiết bị chuyên dụng. Tuy nhiên, mã native có thể truy cập vùng nhớ không an toàn, phá vỡ bất biến của đối tượng Java, gây rò rỉ tài nguyên hoặc làm sập cả tiến trình JVM.

**JEP 472 – Prepare to Restrict the Use of JNI**, được triển khai trong **JDK 24**, đặt JNI và **Foreign Function & Memory API (FFM)** dưới chính sách **native access** thống nhất: các hoạt động có khả năng phá vỡ tính toàn vẹn của JVM phải được ứng dụng **chấp thuận rõ ràng**.

**Điểm quan trọng nhất:** Trong Java 24, hành vi mặc định đối với **native access chưa được cấp phép** là **cảnh báo rồi vẫn cho thao tác tiếp tục**, không phải cấm mọi JNI. JEP 472 chuẩn bị cho một bản JDK tương lai, khi hành vi mặc định sẽ trở thành **từ chối**. Thay đổi này **không deprecate JNI, không loại bỏ JNI**, cũng không cố kiểm soát từng lệnh C/C++ sau khi đã chuyển quyền điều khiển sang native code.

Đây là một nội dung trong module **`JAVA_VERSION_JAVA24`**: cần phân biệt **tính năng đã áp dụng từ Java 24** (cảnh báo và cờ cấu hình native access) với **kế hoạch tương lai** (từ chối mặc định). Tương tự những khả năng khác của Java 24 như AOT, cải tiến virtual threads hay mật mã hậu lượng tử, cấu hình JVM phải được lựa chọn dựa trên **phiên bản và rủi ro thực tế**, không sao chép hướng dẫn đã lỗi thời.

### Trạng thái phiên bản đến tháng 11/2026

| Phiên bản | Trạng thái thực tế | Điều cần làm |
| --- | --- | --- |
| **JDK 24** | **JEP 472 đã triển khai**; mặc định `--illegal-native-access=warn` | Xác định module dùng JNI/FFM; cấp quyền bằng `--enable-native-access`. |
| **JDK 25–27** | Cơ chế và các cờ vẫn được hỗ trợ; tài liệu JDK 27 vẫn ghi **`warn` là mặc định** | Tiếp tục cấp quyền tường minh và kiểm thử với `deny`. |
| **JDK tương lai** | **Dự kiến** chuyển mặc định sang `deny`; có kế hoạch loại bỏ `allow` về sau | Không khẳng định điều đó đã xảy ra ở JDK 24–27; thiết kế sẵn cho `deny`. |

> **Lưu ý vận hành:** JDK 24 là bản non-LTS cũ. Với hệ thống cần hỗ trợ dài hạn, hãy chọn một JDK đang được hỗ trợ (ví dụ JDK 25 LTS), nhưng vẫn áp dụng đúng nguyên tắc **cấp native access cho module cần dùng, không cấp tràn lan**.

## 2. Tại sao việc nạp và liên kết mã native có rủi ro?

Một ứng dụng Java có thể gọi:

```java
System.loadLibrary("mycodec");
```

Lệnh này tìm và nạp thư viện native theo quy tắc của JVM/hệ điều hành. Nếu thư viện có các hàm khởi tạo ở cấp hệ điều hành hoặc `JNI_OnLoad`, mã native có thể **được thực thi ngay khi nạp**, trước khi bất kỳ `native` method nào của ứng dụng được gọi.

Mã C/C++ native chạy ngoài những bảo đảm kiểm tra thông thường của Java:

- Ghi sai địa chỉ có thể **làm hỏng bộ nhớ** JVM, dẫn tới crash hoặc lỗi khó tái hiện.
- Dùng sai JNI pointer, direct buffer, vùng nhớ ngoài heap có thể phá vỡ an toàn bộ nhớ.
- Native code có thể truy cập/biến đổi trạng thái Java theo cách JVM không kiểm soát được như code Java thuần.
- Một số thao tác JNI quan trọng có thể ảnh hưởng hoạt động của GC và thời gian dừng ứng dụng.

**Cấp native access không làm thư viện trở nên an toàn.** Nó chỉ ghi nhận rằng **chủ ứng dụng chấp thuận rủi ro của việc nạp/liên kết mã native**. Ứng dụng vẫn phải dùng thư viện đáng tin, kiểm tra chữ ký/nguồn gốc, quyền truy cập tệp, kiến trúc ABI, phương pháp xử lý lỗi và kiểm thử với tải thực tế.

### JNI và FFM cùng cần sự chấp thuận

FFM là API chuẩn từ **Java 22 (JEP 454)** để gọi hàm và truy cập bộ nhớ bên ngoài JVM mà không nhất thiết phải viết JNI glue code. Một số thao tác FFM vẫn thuộc loại **restricted** vì có nguy cơ làm hỏng tiến trình:

| Cơ chế | Ví dụ thao tác nhạy cảm | Lý do |
| --- | --- | --- |
| **JNI** | `System.load(...)`, `System.loadLibrary(...)` | Có thể chạy mã native ngay trong lúc nạp. |
| **JNI** | JVM **bind** một `native` method khi nó được gọi lần đầu | JVM không thể bảo đảm chữ ký/hành vi thực tế của hàm C/C++ được liên kết. |
| **FFM** | `SymbolLookup.libraryLookup(...)` | Nạp thư viện native, cũng có thể chạy mã khởi tạo. |
| **FFM** | `Linker.downcallHandle(...)`, `Linker.upcallStub(...)` | Sai function descriptor hoặc ABI có thể gây undefined behavior. |
| **FFM** | `MemorySegment.reinterpret(...)`, `AddressLayout.withTargetLayout(...)` | Có thể phá vỡ giả định kích thước/vòng đời vùng nhớ ngoài. |
| **Đọc/ghi mảng Java thuần** | `byte[]`, `ByteBuffer` dùng thông thường | **Không** tự động bị coi là native access chỉ vì dùng bộ nhớ. |

JEP 472 muốn **thống nhất cơ chế cấp quyền** cho cả JNI và FFM. Đừng mặc định rằng chuyển JNI sang FFM là cách né chính sách native access; các FFM restricted methods vẫn đòi hỏi quyền tương ứng.

## 3. Hai nhóm thao tác JNI được kiểm soát từ Java 24

### 3.1. Nạp thư viện native

Những phương thức sau được xem là **restricted**:

```java
System.load("/absolute/path/to/library.so");
System.loadLibrary("mylib");
Runtime.getRuntime().load("/absolute/path/to/library.so");
Runtime.getRuntime().loadLibrary("mylib");
```

Đây chỉ là **ví dụ cú pháp**, không phải các đường dẫn hoặc thư viện tồn tại trên máy của bạn. Không chạy `System.load` với path giả; `load` yêu cầu **đường dẫn tuyệt đối**, còn `loadLibrary` nhận **tên thư viện logic** không có prefix, extension hoặc directory path.

**Quyền được kiểm tra theo module chứa mã Java thực hiện lệnh gọi restricted method.** Nếu lời gọi `System.loadLibrary` nằm trong module `com.acme.nativebridge`, hãy cấp quyền **cho module đó**, dù lệnh được kích hoạt gián tiếp từ một lớp thuộc module `com.acme.app`.

### 3.2. Liên kết một `native` method

```java
package com.acme.nativebridge;

public final class NativeMath {
    public static native int add(int a, int b);
}
```

**Chỉ khai báo** `native` method trong source hoặc nạp class **chưa phải thời điểm cảnh báo**. JVM thực hiện *binding* khi method được **gọi lần đầu** và liên kết nó tới hàm tương ứng trong thư viện native; chính bước này được kiểm soát.

Quyền tương ứng với **module khai báo method native** (`com.acme.nativebridge` trong ví dụ), **không phải nhất thiết** là module gọi method (`com.acme.app`). Vì thế có thể có hai điểm cần chấp thuận:

1. Module thực hiện `System.loadLibrary` để nạp thư viện.
2. Module **khai báo** `native` methods được JVM bind.

Nếu chúng là **cùng module**, một quyền `--enable-native-access=com.acme.nativebridge` thường bao phủ cả hai. Nếu ở **hai module khác nhau**, phải cấp quyền cho cả hai **nếu cả hai thật sự thực hiện restricted operations**.

**Giới hạn quan trọng:** Khi một method `native` đã được bind, các lời gọi tiếp theo không nhất thiết tạo cảnh báo mới. Không suy ra rằng “không thấy warning” nghĩa là không có JNI — có thể module đã được cấp quyền hoặc cảnh báo đã xuất hiện trước đó.

## 4. Hai tùy chọn JVM cốt lõi

### 4.1. `--enable-native-access=...`: cho phép tường minh

Đây là **cơ chế lâu dài được khuyến nghị**:

```bash
# Cấp quyền cho toàn bộ code ở classpath (unnamed modules):
java --enable-native-access=ALL-UNNAMED \
     -cp app.jar com.acme.Main

# Cấp cho các named modules cụ thể trên module path:
java --enable-native-access=com.acme.nativebridge,com.acme.codec \
     --module-path mods \
     --module com.acme.app/com.acme.Main
```

Trong lệnh thứ hai, tên module/JAR/main class chỉ **minh họa**; muốn chạy phải có application modules tương ứng. Tên module **không phải package name**. Một module có thể chứa nhiều package, và quyền áp dụng cho **toàn bộ module**.

| Cách cấp quyền | Phạm vi | Khi dùng |
| --- | --- | --- |
| `--enable-native-access=ALL-UNNAMED` | Mọi unnamed module, thường là code trên **classpath** | Ứng dụng chưa modular hóa; giải pháp chuyển tiếp có phạm vi rộng. |
| `--enable-native-access=com.acme.nativebridge` | **Một named module** | Ưu tiên khi đã biết chính xác thành phần JNI/FFM. |
| `--enable-native-access=m1,m2` | Danh sách nhiều named modules | Khi các module khác nhau thực hiện các restricted operations. |
| **Không cấp quyền** | Module tiếp tục chịu chính sách `--illegal-native-access` | Phù hợp code thuần Java không cần native code. |

**`ALL-UNNAMED` không đồng nghĩa `ALL-MODULES`**: nó không tự cấp quyền cho các **named modules** được đặt trên module path. Nếu cần vừa classpath vừa named modules, một cách là đưa các mục tương ứng vào danh sách theo cú pháp được hỗ trợ, ví dụ `--enable-native-access=ALL-UNNAMED,com.acme.nativebridge`.

**Phân tách module giúp giảm quyền:** có thể chuyển JAR dùng JNI từ classpath sang module path. Với JAR chưa có `module-info.class`, JVM có thể coi nó là **automatic module**, tên dựa trên JAR/manifest. Cần kiểm tra **tên module thực tế** trước khi cấp quyền:

```bash
jar --describe-module --file nativebridge.jar
```

Chuyển classpath → module path có thể làm thay đổi resolution, reflection, service loading hoặc phụ thuộc của ứng dụng; hãy kiểm thử trước khi áp dụng production. **Không dùng `--add-opens` thay `--enable-native-access`**: chúng giải quyết hai loại quyền khác nhau.

### 4.2. `--illegal-native-access=...`: xử lý truy cập chưa cấp quyền

| Chế độ | Hành vi với module **không được cấp quyền** | Vai trò hiện nay |
| --- | --- | --- |
| `allow` | Thao tác được thực hiện, **không cảnh báo native access** | Chỉ là phương án tương thích ngắn hạn, có kế hoạch loại bỏ ở bản tương lai. |
| `warn` | Thao tác được thực hiện, cảnh báo ra **stderr** khi phát hiện lần đầu trong mỗi module | **Mặc định của JDK 24–27** theo tài liệu đã công bố. |
| `deny` | Ném **`IllegalCallerException`** khi module không được cấp quyền thử thao tác restricted | **Chế độ kiểm thử khuyến nghị** để chuẩn bị cho mặc định nghiêm ngặt trong tương lai. |

Trong `warn`, JVM phát tối đa **một cảnh báo native-access cho mỗi module**, không phải một cảnh báo cho mỗi lần gọi. Cảnh báo có thể xuất hiện khi **load** hoặc **bind** tùy hoạt động nào xảy ra trước. Các lỗi độc lập như `UnsatisfiedLinkError` do thiếu thư viện vẫn có thể xảy ra **sau khi** kiểm tra quyền.

**Lệnh khuyến nghị dùng trong CI và kiểm thử tương thích:**

```bash
java --enable-native-access=com.acme.nativebridge \
     --illegal-native-access=deny \
     --module-path mods \
     --module com.acme.app/com.acme.Main
```

Nếu ứng dụng cần quyền cho module khác, `deny` sẽ giúp lộ ra điểm còn thiếu. **Không cần đợi JDK đổi mặc định** mới thực hiện kiểm thử này.

> **Không khuyến nghị** dùng `--illegal-native-access=allow` để “dọn sạch log” vĩnh viễn. Nó làm mất tín hiệu về các thư viện JNI không được xác định và không phải phương án migration bền vững.

## 5. Thực hành Java 24 không cần cài thư viện C

Ví dụ này cố ý **thử tải một thư viện không tồn tại**. Nó cho phép quan sát **quyết định native access của JVM** mà **không chạy mã native thực sự**. `UnsatisfiedLinkError` là kết quả **được dự kiến** khi quyền đã cho phép bước thử nạp; không phải lỗi cần sửa bằng cách tìm một binary lạ trên internet.

Tạo file **`NativeAccessProbe.java`**:

```java
public class NativeAccessProbe {
    // Chỉ để jnativescan nhận diện một native method declaration.
    // Không có thư viện C chứa implementation và KHÔNG gọi method này.
    private static native int neverLinked(int value);

    public static void main(String[] args) {
        Module owner = NativeAccessProbe.class.getModule();
        String name = owner.isNamed() ? owner.getName() : "ALL-UNNAMED";
        System.out.println("JDK: " + Runtime.version());
        System.out.println("Module: " + name);
        System.out.println("Native access enabled: "
                + owner.isNativeAccessEnabled());

        try {
            // Tên thư viện giả: không tạo/không tải binary không rõ nguồn.
            System.loadLibrary("missing_jni_probe_472_demo_only");
            System.out.println("Unexpected: library found");
        } catch (IllegalCallerException e) {
            System.out.println("BLOCKED by native-access policy");
        } catch (UnsatisfiedLinkError e) {
            System.out.println("Allowed to try loading; "
                    + "library is intentionally missing");
        }
    }
}
```

Biên dịch với **JDK 24**:

```bash
java -version
javac -version
javac --release 24 NativeAccessProbe.java
```

### Kịch bản A – mặc định `warn`

```bash
java NativeAccessProbe
```

Kỳ vọng:

- `Native access enabled: false`.
- JVM có thể in cảnh báo `WARNING: A restricted method in java.lang.System has been called`, chỉ ra caller trong **unnamed module** và gợi ý `--enable-native-access=ALL-UNNAMED`.
- Bởi policy `warn` **không chặn** việc gọi `loadLibrary`, chương trình bắt được **`UnsatisfiedLinkError`** do thư viện **cố ý không tồn tại**.

Cảnh báo ở **stderr**, trong khi `System.out.println` đi tới **stdout**; thứ tự các dòng khi terminal hợp nhất hai luồng có thể khác nhau. Đây là kết quả mẫu, không phải log đã thu thập trong bài.

### Kịch bản B – dùng `deny` khi chưa cấp quyền

```bash
java --illegal-native-access=deny NativeAccessProbe
```

Kỳ vọng:

- `Native access enabled: false`.
- `System.loadLibrary` bị từ chối bằng **`IllegalCallerException`** và chương trình in `BLOCKED by native-access policy`.
- JVM không cần thử tìm thư viện vì restricted operation đã bị ngăn trước đó.

**Trong ứng dụng thật, không nên nuốt lỗi này rồi tiếp tục như không có chuyện gì.** Ví dụ có `catch` chỉ để giảng giải hành vi của các chế độ. Khi chức năng JNI là bắt buộc, lỗi `IllegalCallerException` là một **misconfiguration** cần xử lý trước khi tiếp tục phục vụ yêu cầu.

### Kịch bản C – cấp quyền đúng module

```bash
java --enable-native-access=ALL-UNNAMED \
     --illegal-native-access=deny \
     NativeAccessProbe
```

Kỳ vọng:

- `Native access enabled: true`.
- **Không còn cảnh báo hay `IllegalCallerException` cho native access** của unnamed module.
- Vẫn có **`UnsatisfiedLinkError`** cho thư viện giả không tồn tại; chương trình in dòng `Allowed to try loading; library is intentionally missing`.

**Đây không phải bài kiểm tra thư viện JNI thành công**. Nó cố tình cô lập chính sách quyền khỏi sự hiện diện của file native/ABI. Khi tích hợp JNI thật, bạn còn phải kiểm tra đúng `java.library.path`, tên file/kiến trúc, ABI, JNI signatures và hành vi của thư viện.

### Windows PowerShell

Các lệnh trên PowerShell phải viết **một dòng** (không dùng dấu `\` để nối dòng kiểu Bash):

```powershell
java --illegal-native-access=deny NativeAccessProbe
java --enable-native-access=ALL-UNNAMED --illegal-native-access=deny NativeAccessProbe
```

Không cần tạo `.dll` cho bài `NativeAccessProbe` này.

## 6. Ví dụ JNI có thư viện thật (tùy chọn, để hiểu bước binding)

Nếu có bộ công cụ **C compiler và JDK headers** đáng tin cậy, một demo JNI thuần nhỏ sẽ giúp thấy cả **load** và **first native method binding**. **Không cần thực hiện phần này** để hiểu hay kiểm thử `--enable-native-access` ở mục 5.

### Java class

Tạo file **`NativeAdd.java`**:

```java
public class NativeAdd {
    static {
        System.loadLibrary("nativeadd");
    }

    public static native int add(int left, int right);

    public static void main(String[] args) {
        System.out.println("2 + 3 = " + add(2, 3));
    }
}
```

### JNI implementation (C)

Tạo file **`nativeadd.c`**:

```c
#include <jni.h>

JNIEXPORT jint JNICALL
Java_NativeAdd_add(JNIEnv *env, jclass clazz, jint left, jint right) {
    (void)env;
    (void)clazz;
    return left + right;
}
```

Với một bản JDK 24 và **compiler C** đã cài, tạo JNI header:

```bash
javac --release 24 -h . NativeAdd.java
```

Trên **Linux x86-64/aarch64**, ví dụ với GCC và biến môi trường `JAVA_HOME` trỏ đúng JDK 24:

```bash
gcc -fPIC -shared \
    -I"$JAVA_HOME/include" \
    -I"$JAVA_HOME/include/linux" \
    -o libnativeadd.so nativeadd.c
```

Trên **macOS**, có thể xây thư viện bằng clang/cc:

```bash
cc -dynamiclib \
   -I"$JAVA_HOME/include" \
   -I"$JAVA_HOME/include/darwin" \
   -o libnativeadd.dylib nativeadd.c
```

Trên **Windows**, cần build thư viện tên **`nativeadd.dll`** bằng MSVC hoặc toolchain C tương thích JVM, với headers từ `%JAVA_HOME%\include` và `%JAVA_HOME%\include\win32`. Tên file, command compiler, ABI phụ thuộc toolchain; không lấy lệnh GCC của Linux chạy trực tiếp trên PowerShell.

Chạy sau khi build đúng thư viện:

```bash
java --enable-native-access=ALL-UNNAMED \
     --illegal-native-access=deny \
     -Djava.library.path=. NativeAdd
```

Kết quả mong đợi: `2 + 3 = 5`. Cùng binary đó, nếu **bỏ** `--enable-native-access`:

- Mặc định `warn` của JDK 24: JVM cảnh báo lần đầu khi `System.loadLibrary` chạy; không nhất thiết có **cảnh báo thứ hai** cho native method `add` vì **mỗi module chỉ cảnh báo tối đa một lần**.
- Với `--illegal-native-access=deny`: `System.loadLibrary` bị ngăn, class initialization thất bại; chương trình **không gọi** được `add`.

**Không chuyển output từ `--enable-native-access` thành một thư viện JNI “an toàn”.** Quyền mở chỉ có nghĩa là ứng dụng chấp thuận load/bind; nếu C code có lỗi memory safety, JVM vẫn có thể crash.

## 7. Tìm thành phần JNI trước khi ứng dụng phát sinh warning

### 7.1. Dùng `jnativescan` từ JDK 24

JDK 24 cung cấp công cụ **`jnativescan`** để **quét tĩnh các JAR** tìm lời gọi restricted methods và các khai báo `native` method. Trong một dự án đã được đóng gói:

```bash
jnativescan --class-path app.jar --release 24
```

Nếu có nhiều JAR, cung cấp classpath thích hợp; dấu phân cách là **`:`** trên Linux/macOS và **`;`** trên Windows. Đối với named modules:

```bash
jnativescan --module-path mods \
    --add-modules com.acme.app \
    --release 24
```

Để in **chỉ tên module** cần rà soát:

```bash
jnativescan --module-path mods \
    --add-modules com.acme.app \
    --release 24 \
    --print-native-access
```

Đây là cú pháp JDK 24 chính thức. Với classpath, output module là **`ALL-UNNAMED`**; với named modules, output có tên module thực tế. Ví dụ đóng gói riêng mã `NativeAccessProbe.java`:

```bash
javac --release 24 NativeAccessProbe.java
jar --create --file native-probe.jar NativeAccessProbe.class
jnativescan --class-path native-probe.jar --release 24
jnativescan --class-path native-probe.jar --print-native-access
```

Tool sẽ có cơ sở nhận diện cả lời gọi `System.loadLibrary` lẫn khai báo `neverLinked`. **Không cần thực thi thư viện giả** để tool tìm các dấu hiệu trong bytecode.

**Giới hạn của quét tĩnh:**

- Chỉ phát hiện các vị trí trong các **JAR đã đưa vào phạm vi quét**; không tự biết toàn bộ dependency tải khi runtime.
- Có thể bỏ sót hành vi được xây dựng động bằng reflection, generated code, custom class loader hoặc native code bên trong thư viện.
- Cảnh báo `jnativescan` là **đầu mối kiểm kê**, không chứng minh path đó chắc chắn được gọi khi vận hành.
- Kết quả **không thay thế** smoke test trên phiên bản JVM và library thực.

### 7.2. Quan sát warning và JFR trên runtime

Trong staging, chạy ứng dụng với:

```bash
java --illegal-native-access=warn -jar app.jar
```

Thu **stderr** và phân loại module được JVM nhắc đến. Khi đã xác định được các module được phép, chuyển thử:

```bash
java --enable-native-access=ALL-UNNAMED \
     --illegal-native-access=deny \
     -jar app.jar
```

Ở đây, `ALL-UNNAMED` chỉ là ví dụ cho **JAR chạy trên classpath/unnamed module**. Nếu native code nằm trong **named module**, cần cấp quyền theo **tên module ấy**; `ALL-UNNAMED` không giải quyết được.

JDK Flight Recorder cung cấp các sự kiện **`jdk.NativeLibraryLoad`** và **`jdk.NativeLibraryUnload`** để theo dõi **thư viện thực sự được nạp/tháo**:

```bash
java -XX:StartFlightRecording=filename=native-access.jfr,settings=profile,dumponexit=true \
     --enable-native-access=ALL-UNNAMED \
     --illegal-native-access=deny \
     -jar app.jar

jfr print --events jdk.NativeLibraryLoad,jdk.NativeLibraryUnload native-access.jfr
```

Sự kiện JFR chỉ xuất hiện khi tương ứng với hoạt động thực tế **và cấu hình recording đã bật event**. **Không thấy event** có thể là thư viện chưa được nạp, event chưa bật hoặc recording chưa bao phủ giai đoạn cần xem. Ví dụ `NativeAccessProbe` có thư viện **giả**, vì vậy nó **không chứng minh** sự kiện `NativeLibraryLoad` cho thư viện ấy.

## 8. Cấp quyền ở deployment: classpath, module path và JAR manifest

| Cách triển khai | Cấu hình phù hợp | Ghi chú |
| --- | --- | --- |
| Ứng dụng chưa modular hóa, chạy bằng `java -cp ...` | `--enable-native-access=ALL-UNNAMED` | Dễ áp dụng nhưng cấp quyền rộng cho mọi classpath JAR. |
| Named modules trên module path | `--enable-native-access=module.a,module.b` | **Ưu tiên** khi cần nguyên tắc least privilege. |
| Executable JAR chạy bằng `java -jar app.jar` | Dùng launcher flag hoặc manifest `Enable-Native-Access: ALL-UNNAMED` | Manifest chỉ hỗ trợ giá trị **`ALL-UNNAMED`**, không hỗ trợ danh sách module tùy ý. |
| Ứng dụng chạy trong container | Đặt flag trong entrypoint/startup script hoặc `JDK_JAVA_OPTIONS` | Xác minh cờ thật sự được launcher nhận trong tiến trình production. |
| Custom runtime tạo bằng `jlink` | Cấu hình `--enable-native-access` qua plugin `--add-options` | Runtime image phải được kiểm thử cùng module graph đã chọn. |
| Dynamic module layer | `ModuleLayer.Controller.enableNativeAccess(targetModule)` | Bản thân API này **restricted**; caller phải có quyền, không phải cách bypass chính sách. |

**Về container/runtime options:** `JDK_JAVA_OPTIONS` được launcher `java` hiểu và có thể chứa `--enable-native-access=...`. `JAVA_TOOL_OPTIONS` có các quy tắc áp dụng khác nhau và được xử lý khi JVM được tạo; đừng khẳng định hai biến thay thế được nhau trong mọi bối cảnh. Đối với production, kiểm tra command line/runtime logs và pipeline deploy thực tế.

**Quyền native là thuộc tính của module tại runtime**, không dựa vào tên package. Kiểm tra bằng:

```java
Module module = MyJniBridge.class.getModule();
System.out.println(module.isNamed() ? module.getName() : "ALL-UNNAMED");
System.out.println(module.isNativeAccessEnabled());
```

`MyJniBridge` là class **minh họa** do ứng dụng tự định nghĩa. `Module.isNativeAccessEnabled()` trả `true` khi quyền đã được cấp; nếu `--illegal-native-access=warn` cho phép thao tác tạm thời **nhưng chưa có grant**, giá trị có thể vẫn là `false`. Đừng nhầm “hoạt động vẫn chạy” với “module được cấp quyền”.

## 9. Các hiểu lầm và lỗi thường gặp

| Hiện tượng / nhận định | Giải thích chính xác | Hành động |
| --- | --- | --- |
| “Java 24 đã bỏ JNI.” | **Sai**: JEP 472 duy trì JNI và cảnh báo để chuẩn bị hạn chế quyền native. | Giữ JNI khi cần, cấp quyền đúng module và kiểm tra tương thích. |
| “Warning native access nghĩa là chương trình đã lỗi.” | Mặc định `warn` vẫn cho thực hiện. | Xem stderr, xác định module, thêm `--enable-native-access` tường minh. |
| `IllegalCallerException` ở `System.loadLibrary` | Module không được cấp quyền khi chạy `--illegal-native-access=deny`. | Cấp quyền **cho module chứa lệnh load**, không bật `allow` bừa bãi. |
| `UnsatisfiedLinkError` dù đã cấp native access | Thiếu library, sai `java.library.path`/ABI/architecture, hoặc thiếu JNI symbol. | Kiểm tra binary, tên thư viện, JNI headers, OS và kiến trúc. |
| Không còn warning nhưng thư viện native vẫn chạy | Có thể module đã được cấp quyền **hoặc** cảnh báo chỉ xuất hiện một lần trước đó. | Kiểm tra cờ, `isNativeAccessEnabled()`, `jnativescan` và JFR. |
| Cấp quyền cho module gọi `native` nhưng vẫn warning | Quyền linking thuộc về **module khai báo method**. | Xem module chứa `native` declaration. |
| `--enable-native-access=ALL-UNNAMED` không giúp named module | Quyền chỉ dành cho unnamed modules. | Cấp đúng tên module trên module path. |
| `--add-opens` hoặc `--add-exports` đã đủ | Chúng điều khiển encapsulation/reflection, **không** cấp native access. | Thêm `--enable-native-access` theo yêu cầu JNI/FFM. |
| `--enable-preview` làm JNI chạy không warning | Preview API không liên quan quyền native. | Dùng `--enable-native-access`, không dùng preview để chữa cảnh báo. |
| `--illegal-native-access=allow` là cách chuẩn lâu dài | Đây là chế độ tương thích có kế hoạch loại bỏ. | Chuẩn bị cho `deny`, ghi quyền trong deployment. |
| FFM là cách “né native access”. | Các FFM restricted operations bị quản lý **cùng chính sách**. | Cấp quyền đúng module cho cả JNI và FFM. |
| Không có dấu hiệu từ `jnativescan` nghĩa là chắc chắn không dùng native | Công cụ quét tĩnh không nhìn thấy mọi đường tải động. | Kết hợp quét tĩnh, runtime warnings, JFR và kiểm thử chức năng. |
| Đưa quyền native cho tất cả module để hết warning | Mở rộng bề mặt rủi ro, giảm tính toàn vẹn mặc định. | Dùng named module và phân quyền tối thiểu khi có thể. |

## 10. Quy trình nâng cấp thực tế cho dự án Java

**Bước 1 – Kiểm kê:** Xác định JAR/thư viện dùng JNI/FFM. Chạy `jnativescan` với `--release` tương ứng và đầy đủ classpath/module path; ghi lại phiên bản dependency và nhà cung cấp native libraries.

**Bước 2 – Quan sát trên staging:** Chạy JDK 24+ mặc định hoặc với `--illegal-native-access=warn`. Thu stderr, JFR load/unload và kiểm tra các nhánh nghiệp vụ thực sự dùng native code (driver, codecs, TLS providers, image manipulation, machine learning, v.v.).

**Bước 3 – Phân quyền:** Xác định module trực tiếp gọi restricted load/FFM methods hoặc **khai báo** native methods. Cấp `--enable-native-access=<module list>` ở deployment. Nếu code vẫn nằm trên classpath, dùng `ALL-UNNAMED` và lập kế hoạch tách dần module khi phù hợp.

**Bước 4 – Mô phỏng tương lai:** Chạy đầy đủ integration tests với `--illegal-native-access=deny`. Mọi lỗi `IllegalCallerException` phải được đối chiếu với nơi thiếu grant; tránh catch để bỏ qua lỗi cần xử lý.

**Bước 5 – Kiểm tra chất lượng native library:** Xác nhận đường load, ABI, OS/CPU architecture, signature JNI, đường đóng tài nguyên, thread-safety, memory safety và độ tin cậy nguồn cung ứng thư viện. `--enable-native-access` **không thay** các kiểm soát này.

**Bước 6 – Cố định trong CI/CD:** Ghi launcher flags, danh sách module có quyền và lý do trong cấu hình chạy. Khi nâng JDK, provider hoặc dependency, chạy lại scanner, JFR/integration tests và cập nhật quyền theo nhu cầu mới.

### Bảng kiểm soát trước/sau

| Kiểm tra | Trước migration | Sau migration |
| --- | --- | --- |
| Module thực hiện native access | Chưa xác định / dựa vào warning | Có danh sách module và owner rõ ràng |
| Launcher flags | Mặc định `warn` hoặc dùng `allow` để im lặng | `--enable-native-access=...` đúng phạm vi |
| Bài kiểm thử tương thích | Chỉ chạy mặc định | CI chạy thêm `--illegal-native-access=deny` |
| Native libraries | Không kiểm tra đầy đủ | Rà OS/ABI, JNI signatures, nguồn gốc và quyền |
| Chẩn đoán | Thấy warning rồi bỏ qua | `jnativescan` + stderr + JFR + integration test |
| Dự phòng khi nâng JDK | Có thể hỏng khi `deny` thành mặc định | Được kiểm tra trước với chính policy `deny` |

## 11. Tự kiểm tra kiến thức

1. **JEP 472 có xóa JNI khỏi Java không?** Không. JNI vẫn là API tiêu chuẩn, nhưng thao tác nạp/liên kết native được quản lý bằng native-access permission.
2. **JDK 24 xử lý module chưa có quyền thế nào theo mặc định?** `warn`: cho thao tác tiếp tục nhưng cảnh báo tối đa một lần cho mỗi module.
3. **Một app ở `com.acme.app` gọi `NativeMath.add` khai báo trong `com.acme.nativebridge`. Cấp quyền cho ai khi method được bind?** Cho `com.acme.nativebridge`; thêm quyền cho module khác nếu module đó tự thực hiện restricted operations.
4. **Khi nào warning của `native` declaration xuất hiện?** Không phải lúc compile hay load class; thường là **lúc method được gọi và bind lần đầu**.
5. **Sự khác nhau giữa `--enable-native-access` và `--illegal-native-access`?** Cờ đầu **cấp quyền**; cờ sau **quy định xử lý hành vi không được cấp quyền**.
6. **`ALL-UNNAMED` có cấp quyền cho mọi named module không?** Không. Named modules cần được liệt kê theo tên hoặc cấp quyền bằng cơ chế phù hợp.
7. **`jnativescan` có thay thế kiểm thử runtime không?** Không. Đây là công cụ **quét tĩnh** để phát hiện các dấu hiệu sử dụng JNI/restricted APIs.
8. **Bật native access có sửa `UnsatisfiedLinkError` vì thiếu `.dll/.so/.dylib` không?** Không. Đó là vấn đề đường dẫn/thư viện/ABI, cần xử lý riêng.
9. **Từ JDK 24 đến JDK 27, `deny` đã là mặc định chưa?** Chưa, theo tài liệu JDK hiện hành tính đến 11/2026; `deny` là chế độ **nên thử ngay** để chuẩn bị cho tương lai.

### Checklist trước khi triển khai

- [ ] Xác minh đúng JDK và phiên bản của JVM đang dùng thực tế.
- [ ] Rà `System.loadLibrary`, `System.load`, `Runtime.load*`, các `native` declarations và FFM restricted methods.
- [ ] Dùng `jnativescan` trên **JAR thực sự được deploy**, không chỉ source đơn lẻ.
- [ ] Phân biệt module **gọi restricted method** và module **khai báo native method**.
- [ ] Cấp native access bằng `--enable-native-access=...`; ưu tiên named modules.
- [ ] Dùng `--illegal-native-access=deny` cho integration tests/migration.
- [ ] Không coi `--illegal-native-access=allow` là giải pháp lâu dài.
- [ ] Không nhầm native access với `--enable-preview`, `--add-opens` hoặc OS file permissions.
- [ ] Quan sát stderr và JFR nếu cần xác định thư viện thực sự nạp.
- [ ] Kiểm tra memory safety, ABI, native library provenance và khả năng rollback.

## Tài liệu tham khảo chính thức và còn áp dụng

1. [OpenJDK — JEP 472: Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472): phạm vi hạn chế JNI/FFM, warning theo module và lộ trình chuyển sang từ chối mặc định.
2. [Oracle Java 24 — Migrating from JDK 8 to Later JDK Releases: Restrictions on and Warnings from Accessing Native Code](https://docs.oracle.com/en/java/javase/24/migrate/migrating-jdk-8-later-jdk-releases.html): `--enable-native-access`, `--illegal-native-access` và hướng dẫn triển khai.
3. [Oracle Java 24 — The java Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): định nghĩa launcher flags, manifest/argfile/JDK_JAVA_OPTIONS.
4. [Oracle Java 24 — The jnativescan Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jnativescan.html): quét JAR, `--class-path`/`--module-path`/`--add-modules`/`--release`/`--print-native-access`.
5. [Oracle Java 24 — Restricted Methods](https://docs.oracle.com/en/java/javase/24/core/restricted-methods.html): danh sách FFM restricted methods và cơ chế cấp native access.
6. [Oracle Java 24 — `System.loadLibrary`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/System.html#loadLibrary(java.lang.String)): restricted method và phân biệt `IllegalCallerException` với `UnsatisfiedLinkError`.
7. [Oracle Java 24 — `Module.isNativeAccessEnabled()`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/Module.html#isNativeAccessEnabled()): kiểm tra quyền của module; [`ModuleLayer.Controller.enableNativeAccess`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ModuleLayer.Controller.html#enableNativeAccess(java.lang.Module)): cấp quyền cho dynamic layers khi caller có quyền.
8. [Oracle Java 27 — Restricted Methods](https://docs.oracle.com/en/java/javase/27/core/restricted-methods.html) và [Oracle Java 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): xác nhận đến JDK 27 mặc định vẫn `warn`, `deny` là lộ trình tương lai.
9. [OpenJDK — JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454): FFM chính thức từ JDK 22; sự khác biệt với JNI và các restricted operations.
