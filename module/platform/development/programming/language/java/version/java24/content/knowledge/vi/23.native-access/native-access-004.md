# Cấp quyền bằng `--enable-native-access` cho named module và `ALL-UNNAMED`

> **Chương:** Quyền truy cập native  
> **Module:** `JAVA_VERSION_JAVA24` — khảo sát các khả năng Java 24 vẫn quan trọng khi phát triển trên JDK mới, phân biệt tính năng chuẩn và quy tắc phụ thuộc phiên bản, lựa chọn cách áp dụng, kiểm thử và nâng cấp.  
> **Mốc đối chiếu:** 29/11/2026. Từ **JDK 24**, [JEP 472 — Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472) thống nhất cơ chế cảnh báo và cấp quyền native access cho **JNI** và **Foreign Function & Memory API (FFM)**. Trên **JDK 27**, `--enable-native-access=<modules>` vẫn là cách cấp quyền được hỗ trợ; `--illegal-native-access=warn` vẫn là mặc định, còn `deny` được dự kiến trở thành mặc định trong **một phiên bản tương lai chưa được ấn định ở đây**. Bài ưu tiên cách cấp quyền chính xác, phạm vi hẹp và kiểm thử với `deny`; không coi việc tắt cảnh báo bằng `allow` là giải pháp lâu dài.

## 1. Vì sao Java kiểm soát native access?

Java cung cấp môi trường quản lý bộ nhớ, kiểm tra kiểu và quy tắc truy cập tương đối chặt. Khi ứng dụng **nạp thư viện mã máy của hệ điều hành** hoặc **liên kết tới hàm native**, code ngoài JVM có thể:

- đọc/ghi bộ nhớ ngoài giới hạn mà JVM có thể chứng minh là an toàn;
- gọi hàm với ABI/chữ ký không khớp, gây **crash** hoặc hỏng dữ liệu âm thầm;
- thực hiện lệnh trong phần khởi tạo của thư viện native ngay khi thư viện được load;
- tương tác với tài nguyên hệ điều hành, native threads, file descriptors hoặc cấu trúc JNI.

Java hỗ trợ native interop qua hai hướng quan trọng:

1. **JNI — Java Native Interface:** thường gặp trong thư viện C/C++ lâu đời, JDBC drivers có native bridge, JNI wrappers, JNA/JNR, machine-learning libraries, compression, cryptography và các agent.
2. **FFM — Foreign Function & Memory API:** API chuẩn từ **JDK 22 (JEP 454)** để quản lý foreign memory và gọi native functions mà không cần tạo wrapper JNI cho mọi hàm.

Không phải mọi thao tác FFM hoặc mọi lời gọi thư viện Java đều là **restricted operation**. Phạm vi bị hạn chế gồm những thao tác thực sự mở quyền native nguy hiểm như **nạp thư viện, bind native method, tạo downcall handle, upcall stub hoặc reinterpret foreign memory**; danh sách phương thức cụ thể phải đối chiếu Javadoc của JDK đích.

**JEP 472** không xóa JNI, không vô hiệu hóa FFM và không buộc tất cả ứng dụng bật native access. Nó yêu cầu người vận hành **quyết định tường minh module nào được phép thực hiện restricted native operations**, thay vì để thư viện bất kỳ tự động có quyền mà không thấy dấu vết.

### 1.1. Ranh giới quyền nằm ở module, không phải package hay class

Trong JPMS (Java Platform Module System), mỗi class thuộc **một module**:

- **Named module:** module có tên, có thể là module tường minh trong `module-info.java` hoặc automatic module trên module path.
- **Unnamed module:** class đặt trên **classpath** thường thuộc unnamed module của class loader tương ứng.

`--enable-native-access` nhận **tên named module** hoặc giá trị đặc biệt **`ALL-UNNAMED`**. Không có cú pháp chính thức `--enable-native-access=com.acme.package.SomeClass` hay cấp quyền riêng cho một method.

## 2. JDK 24 đến JDK 27: trạng thái nào vẫn đúng?

| Giai đoạn | Tình trạng JDK / JEP | Điều phải ghi nhớ |
|---|---|---|
| **JDK 22–23** | **FFM chuẩn** từ [JEP 454](https://openjdk.org/jeps/454), có native access restrictions cho những thao tác FFM restricted. | Quy tắc phối hợp giữa FFM và JNI **chưa đồng nhất** như JDK 24. |
| **JDK 24** | **JEP 472**, JNI bắt đầu cảnh báo khi load native library/bind native methods mà module không được cấp quyền; FFM cũng theo chính sách thống nhất. | `--enable-native-access=M1,M2` hoặc `ALL-UNNAMED`; `--illegal-native-access=warn` mặc định, `deny` để kiểm tra. |
| **JDK 25–26** | Mô hình native access theo module tiếp tục được hỗ trợ. | Không sửa sang cờ truy cập reflection hoặc legacy hacks; tập trung module đúng. |
| **JDK 27** | Oracle [java launcher](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) vẫn quy định `warn` là mặc định; tài liệu nhắc **sẽ đổi sang `deny` trong tương lai**. | Nên test bằng `--illegal-native-access=deny` ngay từ bây giờ; cấp đúng module thực hiện operation. |

**Không được ghi “JDK 27 đã chuyển mặc định sang deny”.** Tài liệu JDK 27 hiện hành vẫn ghi mặc định **`warn`**. Tương lai có thể thay đổi, nhưng không tự suy ra chính xác JDK release hoặc ngày triển khai từ một cảnh báo.

Quy tắc native access này **không** phải một tính năng preview: không dùng `--enable-preview` để cấp quyền, và nó khác với `--add-opens`, `--add-exports` hay `--enable-final-field-mutation`. Chúng có mục tiêu riêng và không thể hoán đổi cho nhau.

## 3. Cú pháp chính xác của `--enable-native-access`

### 3.1. Một named module

```bash
java --enable-native-access=com.acme.nativebridge \
     --module-path mods \
     --module com.acme.app/com.acme.app.Main
```

Điều này cấp quyền native access cho **`com.acme.nativebridge`**, **không mặc nhiên cấp cho `com.acme.app`**. Code trong `com.acme.app` có thể gọi API Java của bridge; **module trực tiếp thực hiện restricted operation** mới là nơi cần quyền. Nếu cả hai module tự thực hiện thao tác restricted, cả hai phải được cấp.

### 3.2. Nhiều named modules

```bash
java --enable-native-access=com.acme.nativebridge,com.vendor.codec \
     --module-path mods:libs \
     --module com.acme.app/com.acme.app.Main
```

Trên Linux/macOS, dấu ngăn cách **module path** thường là dấu hai chấm `:`; trên Windows là dấu chấm phẩy `;`. **Danh sách module cấp quyền** của `--enable-native-access` dùng dấu phẩy **ở cả hai hệ điều hành**. Không để khoảng trắng vô tình tách thành JVM options riêng.

### 3.3. Code chạy trên classpath

```bash
java --enable-native-access=ALL-UNNAMED \
     --class-path app.jar:lib/native-wrapper.jar \
     com.acme.Main
```

**`ALL-UNNAMED` cấp quyền cho mọi unnamed module** (mã trên classpath, có thể thuộc nhiều class loaders), **không chỉ cho một JAR hoặc một class**. Đây là phạm vi khá rộng. Nếu ứng dụng đã chọn mô hình classpath và cần JNI/FFM, cách này có thể cần thiết; nhưng với hệ thống có yêu cầu hardening, nên cân nhắc **đưa riêng thư viện native lên module path** và cấp quyền theo named module để hạn chế phạm vi.

Một ứng dụng có cả classpath và module path có thể cần **cả hai loại module**:

```bash
java --enable-native-access=ALL-UNNAMED,com.acme.nativebridge \
     --module-path mods --add-modules com.acme.nativebridge \
     --class-path app.jar com.acme.Main
```

Chỉ đưa module vào danh sách khi đã xác minh thật sự có restricted native calls. Không khai báo `ALL-UNNAMED` theo thói quen “cho chắc” khi các thư viện cần quyền đã được tách thành named modules.

### 3.4. Cấp quyền không đồng nghĩa mở toàn bộ bảo vệ của JVM

| Option/cơ chế | Phạm vi chính | Có thay thế `--enable-native-access` không? |
|---|---|---|
| **`--enable-native-access=M1,M2`** | Cho những named modules dùng restricted native operations. | **Đúng cơ chế cần dùng** cho mục tiêu này. |
| **`--enable-native-access=ALL-UNNAMED`** | Cho code trong các unnamed modules dùng restricted native operations. | **Đúng nhưng phạm vi rộng**. |
| `--add-opens=M/P=N` | Mở một package cho deep reflection. | **Không.** Reflection access khác native access. |
| `--add-exports=M/P=N` | Mở truy cập đến public types của package đã export có điều kiện. | **Không.** Không cấp JNI/FFM restricted permissions. |
| `--enable-preview` | Cho sử dụng các tính năng preview của đúng JDK. | **Không.** FFM đã chuẩn từ JDK 22. |
| `-Djava.library.path=...` | Góp phần chỉ đường tìm thư viện native cho loadLibrary. | **Không.** Thư viện tìm được vẫn cần permission nếu module thực hiện load chưa được cấp. |
| Quyền hệ điều hành/containers | Kiểm soát process, filesystem, capabilities và tài nguyên OS. | **Không.** JVM flag không thay thế bảo mật OS. |

## 4. Chế độ xử lý truy cập chưa được cấp quyền

Tùy chọn thứ hai là **`--illegal-native-access=<mode>`**, kiểm soát hành vi khi module thực hiện restricted native access **mà chưa được cấp quyền**.

| Mode | Hành vi trên JDK 24–27 | Khi nào dùng? |
|---|---|---|
| **`warn`** | Cho thao tác tiếp tục nhưng phát cảnh báo lần đầu có illegal native access **trong một module** (tối đa một cảnh báo/module theo JEP 472). | **Mặc định hiện hành**, thuận tiện phát hiện thư viện còn thiếu permission. |
| **`deny`** | Từ chối restricted operation bằng **`IllegalCallerException`**. | **Khuyến nghị trong CI/smoke tests**, để chứng minh các module thật sự cần native đã được cấp đúng và chuẩn bị cho chính sách tương lai. |
| **`allow`** | Cho thao tác tiếp tục mà không in warning. | Chỉ là **lối thoát tạm**, có thể che cấu hình sai; **không** dùng để tuyên bố đã harden hệ thống. |

Ví dụ chủ động kiểm tra:

```bash
# Thử chính sách chặt: mọi module không được cấp quyền bị từ chối.
java --enable-native-access=com.acme.nativebridge \
     --illegal-native-access=deny \
     --module-path mods \
     --module com.acme.app/com.acme.app.Main
```

**Ý nghĩa:** `com.acme.nativebridge` được phép; **bất kỳ module nào khác** thực hiện restricted operation vẫn có thể bị từ chối. Đó là giá trị của phép thử: không lạm dụng `ALL-UNNAMED` hoặc `allow` để vô tình cấp quyền toàn bộ ứng dụng.

**Phân biệt cảnh báo và lỗi khác:**

- `WARNING: ... Use --enable-native-access=...`: module thiếu permission, nhưng ở `warn` thao tác vẫn diễn ra.
- `IllegalCallerException`: policy `deny` từ chối restricted access.
- `UnsatisfiedLinkError`: JVM không tìm hoặc không liên kết được native library/symbol/ABI; **cấp quyền không tự sửa đường dẫn thư viện hoặc lỗi symbols**.
- `NoSuchMethodError`/`ClassNotFoundException`: lỗi classpath, phiên bản hoặc API, **không phải** bằng chứng thiếu native access.

## 5. Ví dụ runnable — kiểm tra quyền native trên classpath mà không gọi thư viện C

Để quan sát permission, ta dùng một **restricted FFM method** thay vì tự tạo thư viện native. Mục đích chỉ là yêu cầu JVM tạo **downcall method handle**; chương trình **không invoke handle** và không gọi địa chỉ native nào.

File `NativeAccessProbe.java`, chạy trên **JDK 24+**:

```java
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.invoke.MethodHandle;

public final class NativeAccessProbe {
    public static void main(String[] args) {
        Module owner = NativeAccessProbe.class.getModule();
        String label = owner.isNamed() ? owner.getName() : "ALL-UNNAMED";

        System.out.println("Module = " + label);
        System.out.println("Native access enabled = "
                + owner.isNativeAccessEnabled());

        // Linker.nativeLinker() không phải thao tác restricted ở ví dụ này;
        // Linker.downcallHandle(...) LÀ restricted method.
        // Không invoke method handle, không cần thư viện C đi kèm.
        MethodHandle handle = Linker.nativeLinker()
                .downcallHandle(FunctionDescriptor.ofVoid());
        System.out.println("Downcall handle type = " + handle.type());
    }
}
```

Biên dịch:

```bash
java --version
javac --version
javac --release 24 NativeAccessProbe.java
```

Chạy theo ba chính sách:

```bash
# A — default warn, vẫn tạo handle và có warning native access:
java NativeAccessProbe

# B — deny, không cấp quyền: bị từ chối tại downcallHandle(...):
java --illegal-native-access=deny NativeAccessProbe

# C — cấp quyền ALL-UNNAMED, deny mọi truy cập còn lại: thành công:
java --enable-native-access=ALL-UNNAMED \
     --illegal-native-access=deny NativeAccessProbe
```

Khi chạy **C**, kết quả điển hình:

```text
Module = ALL-UNNAMED
Native access enabled = true
Downcall handle type = (MemorySegment)void
```

JDK/ABI có thể định dạng tên kiểu hoặc mô tả handle khác nhau. Điều quan trọng là **`isNativeAccessEnabled() == true`**, không phát warning thiếu permission, và tạo handle thành công. Ở chế độ **B**, exception dự kiến là `IllegalCallerException` do restricted operation; không được nhầm với native symbol lookup vì ví dụ chưa hề gọi một hàm C cụ thể.

**Lý do dùng FFM sample:** Nếu ví dụ dùng `System.loadLibrary("missing")`, sau khi cấp quyền JVM vẫn sẽ báo **`UnsatisfiedLinkError`** do không có thư viện. Đó là test hai nguyên nhân lỗi khác nhau, dễ làm người học nghĩ permission chưa có hiệu lực. Ví dụ FFM này tách riêng policy native access mà **không cần cài compiler C hoặc tải DLL/SO/DYLIB**.

### 5.1. Vì sao `Module.isNativeAccessEnabled()` hữu ích?

`java.lang.Module.isNativeAccessEnabled()` là **API chuẩn từ Java 22**, cho biết module hiện có thể thực hiện restricted native operations hay không.

Có thể dùng nó khi khởi động để phát hiện cấu hình thiếu:

```java
static void requireNativeAccess(Class<?> bridgeClass) {
    Module module = bridgeClass.getModule();
    if (!module.isNativeAccessEnabled()) {
        throw new IllegalStateException(
                "Cần --enable-native-access cho module: "
                + (module.isNamed() ? module.getName() : "ALL-UNNAMED"));
    }
}
```

Đoạn này là **utility minh họa**, không tự cấp quyền và không thay thế check runtime của JVM. Nó không chứng minh **file native có tồn tại** hoặc **ABI tương thích**; chỉ phát hiện trạng thái enable của module chứa bridge class.

## 6. Ví dụ named module: cấp quyền hẹp thay vì cho cả classpath

Ví dụ này đặt code restricted trong **named module `com.example.nativeprobe`**. Không có dependency ngoài JDK; chỉ có **hai tệp source** được minh họa trong bài, người học tự tạo trong project của họ.

### 6.1. Sơ đồ nguồn

```text
src/
  com.example.nativeprobe/
    module-info.java
    com/
      example/
        nativeprobe/
          Main.java
```

File `src/com.example.nativeprobe/module-info.java`:

```java
module com.example.nativeprobe {
    // java.base (chứa FFM API) được đọc tự động.
}
```

File `src/com.example.nativeprobe/com/example/nativeprobe/Main.java`:

```java
package com.example.nativeprobe;

import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.invoke.MethodHandle;

public final class Main {
    public static void main(String[] args) {
        Module module = Main.class.getModule();
        System.out.println("Module = " + module.getName());
        System.out.println("Native access enabled = "
                + module.isNativeAccessEnabled());

        MethodHandle handle = Linker.nativeLinker()
                .downcallHandle(FunctionDescriptor.ofVoid());
        System.out.println("Created handle = " + handle.type());
    }
}
```

### 6.2. Biên dịch và chạy

```bash
# Chạy ở thư mục chứa "src"; java/javac thực sự thuộc JDK 24+.
javac --release 24 --module-source-path src -d mods \
      -m com.example.nativeprobe

# Sai permission theo chính sách deny (không cấp cho module):
java --illegal-native-access=deny \
     --module-path mods \
     -m com.example.nativeprobe/com.example.nativeprobe.Main

# Đúng: chỉ cấp cho module cần restricted FFM access:
java --enable-native-access=com.example.nativeprobe \
     --illegal-native-access=deny \
     --module-path mods \
     -m com.example.nativeprobe/com.example.nativeprobe.Main
```

Ở lượt cuối, dự kiến:

```text
Module = com.example.nativeprobe
Native access enabled = true
Created handle = (MemorySegment)void
```

**Thử phản ví dụ:** Dùng `--enable-native-access=ALL-UNNAMED` **một mình** với named module ở trên và `--illegal-native-access=deny`. Module `com.example.nativeprobe` **vẫn không được cấp quyền**. Giá trị `ALL-UNNAMED` không phải wildcard cho mọi named module.

### 6.3. Nếu ứng dụng chính và thư viện native là hai module

```mermaid
flowchart LR
    A["com.acme.service (main)"] --> B["com.acme.nativebridge (JNI/FFM)"]
    B --> C["Restricted native load / link"]
    D["--enable-native-access=com.acme.nativebridge"] -.-> B
```

Một service module có thể chỉ gọi Java wrapper như `NativeCodec.compress(...)`, trong khi wrapper module mới thực hiện `System.loadLibrary(...)` hoặc `Linker.downcallHandle(...)`. **Cấp quyền cho module wrapper**, không cấp bừa cho service vì nó là module có `main`. Nếu service cũng trực tiếp thực hiện restricted operation, phải bổ sung quyền cho service.

## 7. JNI khác FFM ở điểm xác định module cần cấp quyền

**JEP 472** nêu rõ hai nhóm thao tác JNI restricted:

1. **Load native library**: `System.load(...)`, `System.loadLibrary(...)` và biến thể tương ứng của `Runtime`. Quyền cần nằm ở **module của code gọi load**.
2. **Bind native method**: khi JVM lần đầu liên kết một method được khai báo `native` với hàm native tương ứng. Quyền cần nằm ở **module khai báo native method**, không nhất thiết là module đã gọi method đó từ bên ngoài.

### 7.1. Ví dụ phân biệt module gọi và module khai báo

```java
// File minh họa nằm trong module com.vendor.bridge:
package com.vendor.bridge;

public final class NativeMath {
    static {
        System.loadLibrary("acme_math"); // restricted load bởi com.vendor.bridge
    }

    public static native long add(long a, long b);
    // Binding của native method cũng thuộc com.vendor.bridge.
}
```

Nếu module `com.acme.service` gọi `NativeMath.add(...)`, cấu hình đúng thường là:

```bash
# Demo command: yêu cầu có thư viện "acme_math" đúng OS/ABI và module path hợp lệ.
java --enable-native-access=com.vendor.bridge \
     --illegal-native-access=deny \
     --module-path libs:mods \
     -m com.acme.service/com.acme.service.Main
```

**Không có file native thật trong bài này**, nên ví dụ JNI chỉ mô tả ranh giới quyền, **không phải chương trình chạy độc lập**. Tạo đúng thư viện, kiểm soát `java.library.path`/native library path và xử lý ABI là vấn đề riêng. Chỉ gọi `System.loadLibrary` khi ứng dụng thực sự cần load thư viện được phê duyệt; đừng dùng tên thư viện ngẫu nhiên để thử trên production.

**Không nên cấp `java.base` chỉ vì `System.loadLibrary` nằm trong class `java.lang.System`**: JVM dùng **module của caller thực hiện thao tác**. Cũng không cần cấp native access cho mọi module **chỉ gọi** một `native` method được khai báo trong module khác, nếu các module gọi không tự thực hiện restricted operation.

### 7.2. Những phương thức FFM được đánh dấu restricted

Tài liệu Oracle JDK 27 [Restricted Methods](https://docs.oracle.com/en/java/javase/27/core/restricted-methods.html) liệt kê ví dụ:

| Restricted API | Vì sao cần cấp quyền? |
|---|---|
| `Linker.downcallHandle(...)` | Tạo lời gọi tới native function với function descriptor mà JVM không thể chứng minh đúng ABI. |
| `Linker.upcallStub(...)` | Cấp native function pointer/callback trỏ về Java; ràng buộc chữ ký và lifetime nguy hiểm nếu dùng sai. |
| `SymbolLookup.libraryLookup(...)` | Nạp native library có thể chạy code khởi tạo và phụ thuộc OS/loader. |
| `MemorySegment.reinterpret(...)` | Có thể thay đổi kích thước/lifetime được tin là hợp lệ của vùng memory, dẫn tới out-of-bounds. |
| `AddressLayout.withTargetLayout(...)` | Cho phép dereference con trỏ và quy mô vùng memory không thể được chứng minh an toàn chỉ từ kiểu Java. |
| `ModuleLayer.Controller.enableNativeAccess(...)` | Mở rộng native-access privilege cho dynamic module; chính operation ủy quyền này cũng restricted. |

**Đừng khái quát “mọi FFM call đều cần `--enable-native-access`”.** Các thao tác có quản lý lifetime và không cho phép vượt phạm vi an toàn, ví dụ cấp phát/truy cập một phân đoạn được quản lý bằng `Arena` theo đúng Javadoc, có thể được dùng mà không cần privilege này. Nhưng khi xây downcall/upcall, load foreign library hoặc reinterpret memory, phải kiểm tra danh sách restricted của đúng release.

## 8. Khi thư viện không có `module-info.java`: automatic module

Một JAR không phải modular JAR vẫn có thể được đặt lên **module path** và hoạt động như một **automatic module**. JVM gán tên module từ `Automatic-Module-Name` trong manifest nếu có, hoặc suy ra từ tên tệp JAR theo quy tắc JPMS.

Ví dụ có JAR giả định `native-codec-2.4.jar`:

```bash
# Kiểm tra tên module do JDK suy ra, không đoán từ tên file:
jar --describe-module --file native-codec-2.4.jar
```

Giả sử đầu ra cho thấy tên thực của module là `com.vendor.codec`, có thể cấp:

```bash
java --enable-native-access=com.vendor.codec \
     --illegal-native-access=deny \
     --module-path libs:native-codec-2.4.jar \
     -m com.acme.service/com.acme.service.Main
```

**Điều kiện thực tế:** Thư viện phải load đúng trên module path (dependencies/exports/service loader/classloader không bị vỡ). Automatic module có những đặc điểm khác classpath, nên không di chuyển mù quáng chỉ để bỏ warning. Với thư viện phức tạp như JNA/JNR hoặc framework dùng plugin classloader, nên theo tài liệu hỗ trợ JPMS của vendor.

**Tên module có thể đổi** nếu chỉ suy từ tên JAR và artifact đổi cách đặt tên. Cần pin module name có chủ đích (ví dụ manifest `Automatic-Module-Name`) hoặc kiểm chứng tên bằng `jar --describe-module` trong CI. Không tạo `--enable-native-access=lib.jar` vì tham số yêu cầu **module name**, không phải tên tệp hoặc đường dẫn.

## 9. Các con đường cấu hình quyền native vẫn được hỗ trợ

Cách ưu tiên là truyền tùy chọn **cho Java launcher trước class/JAR/module chính** trong startup scripts hoặc deployment manifest. Ngoài ra, tài liệu JDK 27 nêu:

| Đường cấu hình | Ví dụ hoặc yêu cầu | Lưu ý vận hành |
|---|---|---|
| **Dòng lệnh Java** | `java --enable-native-access=M1,M2 ...` | Rõ ràng nhất, dễ audit trong image/manifest và CI. |
| **`JDK_JAVA_OPTIONS`** | Thêm `--enable-native-access=...` vào biến môi trường. | JVM launcher tự đọc; phải kiểm soát nguồn env và tránh vô tình lan rộng tới mọi Java process trên host. |
| **Argument file** | `java @runtime.args -jar app.jar` | Phù hợp cho lệnh dài; kiểm tra encoding, permissions và phiên bản file. |
| **Executable JAR manifest** | `Enable-Native-Access: ALL-UNNAMED` | **Chỉ hỗ trợ giá trị `ALL-UNNAMED`** trong executable JAR `java -jar`; không cấp riêng named modules qua manifest này. |
| **`jlink` custom runtime** | `--add-options` plugin tích hợp launcher defaults trong image. | Cần build runtime có kiểm soát; chỉ cho các module thật cần quyền, audit artifact cuối. |
| **Dynamic module layers** | `ModuleLayer.Controller.enableNativeAccess(module)` | Caller phải có quyền native phù hợp; bản thân phương thức là restricted. Không phải cách mở quyền bừa từ code không được tin. |

### 9.1. Ví dụ argument file

Nội dung `runtime.args` (file text minh họa):

```text
--enable-native-access=com.acme.nativebridge
--illegal-native-access=deny
--module-path
mods
```

Lệnh:

```bash
java @runtime.args --module com.acme.app/com.acme.app.Main
```

Argument file do người vận hành tạo và bảo vệ; đây không phải file được bài học tự sinh trong repository. **Không đưa secrets hoặc một danh sách JVM flags không được review vào file có quyền đọc công khai**.

### 9.2. Manifest cho executable JAR classpath

Ví dụ manifest:

```text
Manifest-Version: 1.0
Main-Class: com.acme.Main
Enable-Native-Access: ALL-UNNAMED

```

Chỉ có hiệu lực khi chạy kiểu **`java -jar app.jar`** của executable JAR có manifest đúng. Không dùng `Enable-Native-Access: com.vendor.bridge` trong manifest: **không được hỗ trợ**. Khi ứng dụng đa module, đưa quyền named module bằng CLI/argument file/cấu hình runtime thay vì ép khai báo sai ở manifest.

### 9.3. `ModuleLayer.Controller.enableNativeAccess` không phải lối thoát quyền

Code tạo module layer động đôi khi cần enable native access cho module được nạp sau startup. API `ModuleLayer.Controller.enableNativeAccess(Module)` tồn tại, nhưng **nó là restricted method**: chỉ caller đã có native access mới có thể truyền quyền qua cơ chế được thiết kế. Không viết utility cho mọi plugin không tin cậy để tự gọi API này.

Có thể **kiểm tra** trạng thái quyền bằng:

```java
Module module = SomeNativeBridge.class.getModule();
System.out.println(module.getName()); // null nếu unnamed module
System.out.println(module.isNativeAccessEnabled());
```

Đây là kiểm tra quyền đã có, **không cấp quyền** cho module khi trả `false`.

## 10. Tìm đúng module cần cấp quyền bằng `jnativescan`

Từ JDK 24 có công cụ **`jnativescan`** để phân tích tĩnh **JAR** và phát hiện:

- chỗ gọi các phương thức FFM/native-related đã được đánh dấu restricted;
- khai báo phương thức `native` liên quan JNI;
- JAR/module chứa những điểm truy cập này.

### 10.1. Quét classpath

```bash
jnativescan --version
jnativescan --release 27 --class-path app.jar:lib/nativebridge.jar

# In gọn danh sách module cần quyền:
jnativescan --release 27 \
    --class-path app.jar:lib/nativebridge.jar \
    --print-native-access
```

Nếu công cụ trả **`ALL-UNNAMED`** thì có code trong **JAR trên classpath** cần native access; đó không có nghĩa mọi class trong app đều trực tiếp dùng JNI. Từ đây nên tìm tên JAR/method ở output chi tiết để xác định thư viện nào có thể chuyển sang module path.

### 10.2. Quét named modules

```bash
jnativescan --release 27 \
    --module-path libs \
    --add-modules com.acme.app \
    --print-native-access
```

Ở chế độ này, công cụ quét root module và các dependencies liên quan từ module path. **Thư mục `libs` phải chứa JAR/module phù hợp với cấu hình scanner**, không nên giả định cú pháp scan một thư mục classes đã biên dịch giống hệt Java launcher. Với dự án dùng JPMS, nên scan artifact JAR thực tế sau khi build.

### 10.3. Tại sao phải đặt `--release`?

Với **multi-release JAR**, nội dung class có thể khác theo JDK. `jnativescan --release 27` chọn các class tương ứng và bộ restricted APIs theo **JDK sẽ triển khai**. Ví dụ `--release 27` cần công cụ `jnativescan` thuộc **JDK 27** (hoặc bản được ghi rõ là hỗ trợ target đó), không dùng bản JDK 24 rồi mặc nhiên cho rằng nó hiểu release 27. Nếu không chỉ định, công cụ dùng release của chính JDK chứa `jnativescan`. Khi CI kiểm tra Java 24 và 27, hãy chọn target tương ứng rồi so kết quả thay vì suy ra từ một lần scan.

### 10.4. Giới hạn của phân tích tĩnh

**Không coi output rỗng là bằng chứng ứng dụng không dùng native.** Một số library:

- nạp class/JAR bằng reflection hoặc custom class loaders;
- tạo bytecode động, dùng method handles hoặc generated JNI/FFM bridges;
- chỉ tải native library khi một feature được sử dụng ở runtime;
- có artifact/implementation khác ở mỗi hệ điều hành/CPU architecture;
- gọi JNI/FFM từ code nằm ngoài tập JAR scanner đang quét.

Kết hợp `jnativescan` với **startup warnings, `--illegal-native-access=deny`, integration tests và JFR**. JFR có sự kiện `jdk.NativeLibraryLoad` và `jdk.NativeLibraryUnload` để hỗ trợ nhận diện thư viện native được nạp. Static scan giúp lập bản đồ rủi ro; runtime tests xác minh đường hoạt động thật.

## 11. Rà soát launcher trong Docker, Kubernetes và môi trường build

Quyền native được cấp bởi **JVM đang chạy process thực**, không phải bởi trình biên dịch source Java. Rà soát các lớp có thể thêm flags:

- entrypoint của Docker image, `CMD`/`ENTRYPOINT`, shell wrapper và service manager;
- Kubernetes `command`, `args`, `env`, Helm values và rendered manifests;
- `JDK_JAVA_OPTIONS` hoặc biến môi trường do buildpacks/agents bổ sung;
- Gradle/Maven test JVM args, IDE Run Configuration và integration-test launchers;
- APM/Java agents, JNI/JNA/native codecs, drivers, machine-learning dependencies;
- custom JDK image được xây bằng `jlink`.

### 11.1. Ví dụ launcher POSIX shell

```bash
#!/bin/sh
set -eu

# JAR trên classpath; chỉ dùng ALL-UNNAMED nếu thật sự cần.
exec java \
  --enable-native-access=ALL-UNNAMED \
  --illegal-native-access=deny \
  -jar service.jar
```

Đây là ví dụ khi ứng dụng phụ thuộc **classpath JNI/FFM**. Nếu thư viện đã có named module, nên chuyển sang cờ `--enable-native-access=com.vendor.bridge` và launcher tương ứng. Đừng chọn `ALL-UNNAMED` khi chỉ vì chạy CLI dễ hơn.

### 11.2. Ví dụ cấu hình container dạng Kubernetes

```yaml
# Trích đoạn container, không phải một Deployment hoàn chỉnh.
containers:
  - name: service
    image: registry.example.invalid/acme-service:jdk27
    command: ["java"]
    args:
      - "--enable-native-access=ALL-UNNAMED"
      - "--illegal-native-access=deny"
      - "-jar"
      - "/app/service.jar"
```

Đường dẫn và image chỉ là dữ liệu minh họa. Nếu app chạy module path, **thay `ALL-UNNAMED` bằng đúng tên module JNI/FFM**. Không thêm flag này vào mọi Pod Java trong cluster: permission là lựa chọn của một **JVM application cụ thể**.

### 11.3. PowerShell trên Windows

```powershell
$jvmArgs = @(
  "--enable-native-access=ALL-UNNAMED",
  "--illegal-native-access=deny"
)
& java @jvmArgs -jar service.jar
exit $LASTEXITCODE
```

Sử dụng array arguments để không bị lỗi quoting khi tên đường dẫn chứa dấu cách. Trên Windows, DLL còn phải phù hợp architecture, ABI và đường tìm thư viện; native access flag **không sửa lỗi thiếu DLL**.

## 12. Kiểm thử migration bằng deny, không che warning

### 12.1. Quy trình từng bước

```mermaid
flowchart TD
    A["Ghi nhận JDK và launcher thực"] --> B["jnativescan: scan JAR + module path"]
    B --> C["Chạy với warn và xem module bị cảnh báo"]
    C --> D["Xác định chủ sở hữu restricted operation"]
    D --> E["Chỉ cấp native access cho modules cần thiết"]
    E --> F["Chạy với --illegal-native-access=deny"]
    F --> G{"Integration tests PASS?"}
    G -->|"Không"| H["Rà custom classloader, JNI binding, FFM / flags"]
    H --> D
    G -->|"Có"| I["Canary + quan sát JFR/native load"]
    I --> J["Duy trì config hẹp, test mỗi lần nâng JDK"]
```

1. **Kiểm kê:** ghi JDK vendor/build, OS/architecture, ứng dụng JAR/modules, native artifacts và thư viện third-party.
2. **Static scan:** dùng `jnativescan` theo target release, lưu danh sách module/JAR có restricted calls.
3. **Runtime observation:** chạy workload đại diện ở `warn` trên staging và thu cảnh báo. Một warning mỗi module **không bao phủ tất cả paths**; đừng bỏ qua các tính năng lazy-loaded.
4. **Xác định ranh giới:** code thực hiện `System.loadLibrary`/khai báo `native`/FFM restricted thuộc named hay unnamed module?
5. **Cấp hẹp:** dùng `--enable-native-access=M1,M2` nếu có tên module ổn định; nếu code chỉ ở classpath và chưa thể modularize, dùng `ALL-UNNAMED` có biện pháp bảo vệ bổ sung.
6. **Kiểm thử chặt:** chạy cùng flags ở `--illegal-native-access=deny` trong CI/integration, kích hoạt các flows dùng native thực, test trên OS/CPU đích.
7. **Rollout:** theo dõi Java stderr, `IllegalCallerException`, `UnsatisfiedLinkError`, native crashes, memory corruption, plugin/agent behavior.
8. **Nâng JDK:** chạy lại static scan và deny tests vì danh sách restricted methods, providers và chính sách JVM có thể thay đổi.

### 12.2. Ma trận kiểm thử nên có

| Case | Điều kỳ vọng |
|---|---|
| Classpath FFM, không enable, mặc định warn | Có cảnh báo lần đầu ở unnamed module, operation được phép thực hiện. |
| Classpath FFM, `deny` và không enable | `IllegalCallerException`. |
| Classpath FFM, `ALL-UNNAMED` + `deny` | Restricted operation được phép, không bị warning vì thiếu native access. |
| Named FFM module, chỉ cấp `ALL-UNNAMED` | Named module **không được cấp**; deny chặn. |
| Named FFM module, cấp đúng tên + `deny` | Thành công về permission; ABI/library errors vẫn có thể xảy ra. |
| JNI bridge nằm ở named module, main ở module khác | Enable cho **bridge** nơi load/khai báo `native`, không tự cấp main module. |
| Mixed classpath + named modules | Chỉ cấp các tập module thực sự cần quyền, tránh thiếu/nhầm. |
| Native library không tồn tại | Có thể gặp `UnsatisfiedLinkError` **dù native access đã enabled**. |
| JAR là automatic module | Tên module thực được xác minh và cố định qua build. |
| Custom classloader/plugin lazy-load | Thử đầy đủ lifecycle, không chỉ startup. |
| `jnativescan` không báo nhưng runtime vẫn warn | Điều tra dynamic/loading/reflection/JAR chưa được scan. |
| Nâng JDK 24 → 27 | Chính sách vẫn warn mặc định hiện nay; deny test bảo đảm không phụ thuộc chế độ lỏng. |

### 12.3. Audit không in thông tin nhạy cảm

Trên host/container, JVM arguments và environment variables có thể mang secrets hoặc token. Khi ghi log `JDK_JAVA_OPTIONS`, `JAVA_TOOL_OPTIONS` hoặc output `jcmd VM.command_line`, hãy **redact** trước khi chia sẻ. Việc xác minh native-access flag không yêu cầu in toàn bộ biến môi trường hoặc key material.

Không thêm `--illegal-native-access=allow` vào config toàn đội chỉ để console sạch cảnh báo. Điều đó che mất tín hiệu migration và có thể làm hệ thống vỡ khi JVM đổi default sang `deny`.

## 13. Bảo mật và mô hình quyền: hiểu đúng giới hạn

`--enable-native-access` là một **khai báo chấp nhận rủi ro** của ứng dụng ở ranh giới native interop, không phải một cơ chế sandbox hoàn chỉnh.

### 13.1. Nguyên tắc least privilege

| Nguyên tắc | Cách áp dụng |
|---|---|
| **Grant only where needed** | Cấp đúng module chứa restricted method calls/JNI native declarations. |
| **Prefer named module** | Đưa thư viện native lên module path nếu tương thích, tránh `ALL-UNNAMED` toàn classpath. |
| **Version-pin native binaries** | Giữ artifact/ABI theo OS/CPU/JDK đích; kiểm soát checksum và nguồn cung ứng. |
| **Avoid native calls for simple Java work** | Dùng Java APIs chuẩn nếu đáp ứng nhu cầu; không dùng JNI/FFM cho thao tác không cần. |
| **Inspect provider/agent injection** | Biết ai load thư viện native và nơi flags được thêm. |
| **Test under deny** | Phát hiện thiếu permission trước khi trở thành mặc định của JVM tương lai. |
| **Keep OS barriers** | Bảo vệ filesystem, service accounts, SELinux/AppArmor/seccomp/container policies theo nhu cầu. |
| **Don't weaken unrelated controls** | Không mở toàn bộ packages bằng `--add-opens` hoặc bỏ checks khác chỉ để tắt native warnings. |

### 13.2. Không có bảo đảm an toàn tuyệt đối

Ngay cả khi `--enable-native-access=com.acme.nativebridge` cấp quyền **đúng module**, code C/C++ bên trong vẫn có thể gây crash, use-after-free hoặc truy cập bộ nhớ trái phép. JVM không thể kiểm tra mọi hành vi native. Bảo mật chuỗi cung ứng, review ABI, test memory safety và tách process/service cho thành phần không đáng tin cậy vẫn quan trọng.

Trên JDK 24+, **Security Manager đã bị vô hiệu hóa vĩnh viễn** theo JEP 486 và không được dùng như một giải pháp thay thế cho sandbox native code. Không xem việc “thêm `--enable-native-access`” là cách cấp một quyền người dùng tầm ứng dụng: nó chỉ cho một Java module thực hiện các thao tác native mà JVM đánh dấu restricted.

## 14. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
|---|---|---|
| `WARNING: ... Use --enable-native-access=...` | Module thực hiện restricted operation chưa được cấp. | Đọc **tên module trong warning**, kiểm tra JAR/owner, cấp quyền chính xác. |
| `IllegalCallerException` sau khi bật `deny` | Có restricted call trong module chưa enabled. | Chạy `jnativescan`, xác minh `isNativeAccessEnabled()` và launcher. |
| Đã cấp `ALL-UNNAMED` nhưng named module vẫn bị chặn | `ALL-UNNAMED` chỉ dành cho unnamed modules. | Cấp bằng tên named module thực. |
| Cấp cho module `main` nhưng vẫn warn | Restricted operation thuộc module bridge/thư viện. | Xác định **caller của load** hoặc **declarer của `native` method**. |
| Tên automatic module không khớp | Tên suy từ JAR/manifest khác dự đoán. | `jar --describe-module --file ...` và cố định tên module. |
| `java.lang.UnsatisfiedLinkError` | Thiếu/không khớp SO/DLL/dylib, symbol, architecture hoặc native path. | Kiểm tra native artifact/ABI/loader; flag permission không đủ. |
| `NoSuchAlgorithmException` hoặc library feature fail | API/provider không tồn tại hoặc tính năng native không hỗ trợ môi trường. | Kiểm tra dependency, provider và runtime thay vì mở quyền bừa. |
| JDK 27 vẫn cảnh báo khi thiếu quyền | JDK 27 **mặc định warn**; không phải bug. | Dùng đúng `--enable-native-access`, test `deny` chuẩn bị nâng cấp. |
| Ứng dụng chỉ fail ở một feature hiếm | Native library hoặc generated bridge chỉ load khi dùng feature. | Bổ sung integration tests/observability theo workflow. |
| `jnativescan` không tìm được thư viện | Scanner chỉ quét JAR/module path đã cung cấp, phân tích tĩnh có giới hạn. | Kiểm tra JAR artifact thực, multi-release target và runtime dynamic loading. |
| Thêm `--add-opens` mà cảnh báo vẫn còn | Reflection package opening không liên quan native privilege. | Dùng `--enable-native-access` cho module tương ứng. |
| Chạy manifest `Enable-Native-Access: M1` bị từ chối | Manifest chỉ cho phép `ALL-UNNAMED`. | Đổi sang Java launcher CLI/argument file để cấp named module. |
| Có warning trong CI nhưng không có khi developer chạy | JVM args, loader, OS/native libs hoặc workload khác nhau. | Chạy **đúng image và cùng flags**, so dependency/artifact. |
| Ứng dụng crash dù đã enable native | Native ABI/memory management vẫn có thể sai. | Phân tích hs_err log, core dump, native diagnostics; không coi permission là xác minh an toàn. |
| Cấp sai module do tự viết tên package | Cú pháp cần module name, không phải package. | Dùng `Module.getName()`, `jar --describe-module` hoặc `jnativescan`. |

## 15. Checklist nâng cấp JDK và review PR

```text
[ ] Xác định JDK vendor, release, OS/CPU, container image và launcher thật.
[ ] Kiểm kê JNI, FFM, JNA/JNR, native agents và thư viện SO/DLL/dylib.
[ ] Dùng jnativescan trên JARs, đúng --release của runtime đích.
[ ] Xác định module của System/Runtime.load và khai báo native method.
[ ] Xác định module của FFM restricted methods (Linker/SymbolLookup/...).
[ ] Chỉ cấp --enable-native-access cho modules cần quyền.
[ ] Dùng ALL-UNNAMED chỉ khi thật sự cần classpath native operations.
[ ] Nếu dùng automatic module, xác nhận tên bằng jar --describe-module.
[ ] Không thay bằng --add-opens, --enable-preview hoặc --illegal-native-access=allow.
[ ] Chạy unit/integration smoke tests với --illegal-native-access=deny.
[ ] Kiểm thử các đường lazy-load JNI/FFM, third-party plugins và agents.
[ ] Xác minh library path, ABI, native artifacts trên đúng OS/CPU.
[ ] Theo dõi JVM stderr warnings và JFR NativeLibraryLoad/Unload.
[ ] Redact secrets trong JVM args, logs, CI artifacts.
[ ] Canary và có rollback; duy trì test khi nâng JDK 24→25→26→27.
```

### 15.1. Tiêu chí chấp nhận

Một PR sửa native access nên đáp ứng các điều kiện:

1. **Chính xác module:** có danh sách named modules/ALL-UNNAMED và lý do mỗi quyền cần cấp.
2. **Có bằng chứng:** kết quả `jnativescan`, warning logs hoặc source inventory chỉ ra call site/load/declaration tương ứng.
3. **Fail-fast test:** integration tests chạy với `--illegal-native-access=deny` trên JVM đích, không chỉ dựa vào `warn` mặc định.
4. **Không tăng phạm vi quyền vô cớ:** nếu chỉ một thư viện JNI cần quyền, không bật cho tất cả modules khác.
5. **Không che các lỗi khác:** `UnsatisfiedLinkError`, native crash, classloader issues được kiểm thử riêng.
6. **Dễ vận hành:** command line, arguments, manifest, image và môi trường phát triển nhất quán; không ẩn flags ở nhiều chỗ.

## 16. Bài tập tự đánh giá

**Bài 1 — Named module:** `com.acme.service` gọi `com.vendor.codec.NativeCodec.compress()`, còn `com.vendor.codec` mới gọi `System.loadLibrary`. Module nào cần `--enable-native-access`? **Gợi ý:** module của operation load, không nhất thiết module `main`.

**Bài 2 — Classpath:** `jna.jar` và app JAR đều trên classpath. Hãy chạy với `--enable-native-access=ALL-UNNAMED --illegal-native-access=deny`. Vì sao đây là lựa chọn **rộng hơn** cấp một named module?

**Bài 3 — Điều tra permission:** Chạy `NativeAccessProbe` ba lượt: mặc định, `deny`, và `ALL-UNNAMED + deny`. Ghi `Module.isNativeAccessEnabled()` và hành vi của restricted `Linker.downcallHandle`; giải thích nguyên nhân khác biệt.

**Bài 4 — Automatic module:** Cho JAR không có `module-info.java` nhưng đã đặt trên module path. Cách tìm đúng module name? **Gợi ý:** `jar --describe-module --file ...`; không lấy package hoặc filename nguyên văn làm module name.

**Bài 5 — JNI declaration:** Một module khác chỉ **gọi** native method của `com.vendor.bridge`. Có cần cấp quyền cho module caller không? **Gợi ý:** Không chỉ vì gọi; cần xét module khai báo `native` và module thực hiện `loadLibrary`.

**Bài 6 — Manifest:** Vì sao `Enable-Native-Access: com.vendor.bridge` không phải cách hợp lệ trong executable JAR manifest? Cách thay thế? **Gợi ý:** entry chỉ chấp nhận `ALL-UNNAMED`; tên modules cấp bằng launcher.

**Bài 7 — Scan:** Dùng `jnativescan --release 27 --class-path app.jar --print-native-access`. Nếu không có output nhưng runtime báo cảnh báo, bạn sẽ kiểm tra những đường dynamic/plugin/native loading nào?

**Bài 8 — Deny gate:** Đề xuất một CI pipeline cho JDK 27 chạy được với `--illegal-native-access=deny`, chỉ cấp quyền cho named module bridge, kích hoạt JNI/FFM paths trong integration tests và lưu evidence.

**Bài 9 — Sự cố:** App đã thêm `--enable-native-access=ALL-UNNAMED` nhưng báo `UnsatisfiedLinkError`. Vì sao thêm quyền nữa không sửa được? Những dữ liệu OS/ABI/path nào cần xác minh?

**Bài 10 — Khác nhau giữa native/reflective:** Một thư viện phản chiếu private fields và đồng thời dùng JNI. Vì sao nó có thể cần **hai** cơ chế cấu hình độc lập? Giải thích `--add-opens` so với `--enable-native-access` và rủi ro khi cấp quyền quá mức.

## 17. Kết luận cho JDK hiện hành

**JEP 472 của JDK 24** chuyển việc dùng **JNI** và những thao tác **FFM restricted** sang cùng nguyên tắc **cấp quyền native theo module**. Với ứng dụng trên module path, truyền **`--enable-native-access=com.acme.nativebridge`** hoặc danh sách tên module phân tách bởi dấu phẩy; với code chạy trên classpath, sử dụng **`--enable-native-access=ALL-UNNAMED`** khi thực sự cần, hiểu rằng phạm vi rất rộng.

**JDK 27 vẫn mặc định cảnh báo** nếu không được cấp quyền, **chưa mặc định từ chối**. Nhưng mặc định tương lai sẽ nghiêm ngặt hơn; vì thế quy trình bền vững là chạy **`--illegal-native-access=deny` trong CI/integration**, tìm đúng module dùng `jnativescan` và warning logs, cấp quyền tối thiểu, kiểm tra `Module.isNativeAccessEnabled()` và test native artifact/ABI riêng. Không dùng `--illegal-native-access=allow` để che vấn đề, không nhầm quyền native với `--add-opens` hoặc preview, và không cấp toàn bộ classpath nếu có thể tách riêng thư viện native thành named module.

Native access permissions không chứng minh thư viện native an toàn: chương trình vẫn cần quản lý lifetime, memory safety, compatibility và ranh giới hệ điều hành. Cách sử dụng còn phù hợp trên Java 24–27 là **chấp nhận rủi ro tường minh, trong phạm vi hẹp, kiểm chứng trên JVM đích và duy trì test hồi quy**.

## 18. Nguồn chính thức

1. [OpenJDK — JEP 472: Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472) — thay đổi JNI tại JDK 24, warning/deny, quyền theo module, manifest và `jnativescan`.
2. [OpenJDK — JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454) — FFM trở thành API chuẩn từ JDK 22.
3. [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — cảnh báo JNI và thống nhất cơ chế native access.
4. [Oracle JDK 27 — Restricted Methods](https://docs.oracle.com/en/java/javase/27/core/restricted-methods.html) — danh sách restricted FFM APIs, named modules và `ALL-UNNAMED`, policy `warn/deny`.
5. [Oracle JDK 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — `--enable-native-access`, `--illegal-native-access`, argument files và `JDK_JAVA_OPTIONS`.
6. [Oracle JDK 27 — Migrating from JDK 8 to Later JDK Releases](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html) — JNI/FFM restrictions, granularity và migration.
7. [Oracle JDK 27 — The jnativescan Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jnativescan.html) — `--class-path`, `--module-path`, `--add-modules`, `--release`, `--print-native-access`.
8. [Oracle JDK 27 — Module.isNativeAccessEnabled()](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Module.html#isNativeAccessEnabled()) — kiểm tra trạng thái quyền trong module.
9. [Oracle JDK 27 — Linker](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Linker.html) — `downcallHandle`/`upcallStub` và các ranh giới nguy hiểm.
10. [Oracle JDK 27 — Restricted Methods API notes](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/doc-files/RestrictedMethods.html) — phân biệt caller modules, runtime warning và restricted methods.
11. [Inside.java — Quality Outreach Heads-up: JDK 24 Prepares Restricted Native Access](https://inside.java/2024/12/09/quality-heads-up/) — lộ trình `warn` tới `deny`, đề xuất test chặt.
12. [Oracle JDK 27 — ModuleLayer.Controller](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ModuleLayer.Controller.html) — quyền cho dynamic module layers.
13. [Oracle JDK 27 — The JAR File Specification, JAR Manifest](https://docs.oracle.com/en/java/javase/27/docs/specs/jar/jar.html) — attribute `Enable-Native-Access: ALL-UNNAMED` cho executable JAR.
14. [OpenJDK — JEP 486: Permanently Disable the Security Manager](https://openjdk.org/jeps/486) — giới hạn Security Manager hiện hành khi đánh giá sandbox.

> **Giới hạn thực hành:** Các đường dẫn JAR/module, module names và Docker/Kubernetes snippets là ví dụ; để chạy thực phải dùng đúng artifact, JDK, OS/CPU và thư viện native được phê duyệt. Ví dụ FFM chỉ tạo downcall handle để thử quyền, **không invoke native code**. Bài thuộc bước viết nội dung STEP 4; vòng kiểm định chuyên môn và kiểm thử tích hợp hệ thống thực tế sẽ thực hiện ở bước riêng.
