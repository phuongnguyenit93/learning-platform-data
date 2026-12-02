# Kiểm tra bitness của JDK, launcher và thư viện native

## 1. Mục tiêu và phạm vi thực tế

Bài học thuộc chương **Thay đổi nền tảng 32-bit** của module `JAVA_VERSION_JAVA24`. Yêu cầu của bài là **kiểm tra chính xác bitness và architecture** trước khi chạy một ứng dụng Java có JNI/JNA hoặc thư viện native, đặc biệt khi chuyển từ máy chạy x86 32-bit sang JDK mới.

Sau bài học, bạn có thể:

1. Phân biệt **CPU/OS 32-bit hay 64-bit**, **file `java`/`java.exe`**, **JVM process**, **launcher đóng gói của ứng dụng**, và **thư viện native**.
2. Xác nhận bằng lệnh thực tế trên **Windows, Linux và macOS**, không đoán từ tên máy, biến môi trường hoặc filename.
3. Giải thích thay đổi ở **JDK 24 (JEP 479, JEP 501)** và **JDK 25 (JEP 503)**, đồng thời xác định trạng thái hỗ trợ x86 32-bit còn phù hợp tại thời điểm hiện nay.
4. Xác định vì sao **JVM 64-bit không thể nạp DLL/SO 32-bit trong cùng process** dù Windows x64 có khả năng chạy một số ứng dụng 32-bit.
5. Dùng chương trình Java tiêu chuẩn để in thông tin runtime, kiểm tra thư viện bằng công cụ hệ điều hành, và phát hiện `UnsatisfiedLinkError` trong smoke test.
6. Lập kế hoạch thay thế native dependencies và triển khai JDK 64-bit, không dựa vào các mẹo port 32-bit đã bị loại bỏ.

> **Trạng thái cập nhật tháng 11/2026:** **JEP 479** đã xóa source/build support của **Windows x86 32-bit HotSpot port** trên **JDK 24**. **JEP 501** trong **JDK 24** đánh dấu **cổng x86 32-bit còn lại trên Linux** là *deprecated for removal*; **JEP 503** xóa cổng x86 32-bit HotSpot còn lại trong **JDK 25**. Từ JDK 25–27, OpenJDK chính không còn các cổng x86 32-bit HotSpot này. **Zero VM** (cổng có tính độc lập kiến trúc, diễn giải bytecode) là hướng riêng vẫn có thể được các bản build thích hợp dùng trên CPU x86 32-bit; **không đồng nghĩa mọi nhà cung cấp đều phát hành một bản JDK 25+ 32-bit, không bảo đảm cùng hiệu năng hoặc tính năng với HotSpot 64-bit**. Một số vendor có build tùy biến khác: luôn đối chiếu danh sách binary và mức hỗ trợ thực tế của vendor.

**JDK 24 là bản non-LTS đã qua vòng hỗ trợ cập nhật thông thường.** Với ứng dụng sản xuất mới, chọn JDK đang được vendor hỗ trợ (ví dụ JDK 25 LTS), xác minh architecture của package và native dependencies. Các thay đổi port không làm ngôn ngữ Java bớt hỗ trợ `int` 32-bit hoặc ngăn chương trình bytecode thông thường chạy trên **JVM phù hợp**.

## 2. Dòng thời gian đúng: JDK 21 → JDK 24 → JDK 25+

| Phiên bản | Windows x86 32-bit HotSpot | Linux x86 32-bit HotSpot | Ý nghĩa cho người triển khai |
|---|---|---|---|
| **JDK 21** | JEP 449: **deprecated for removal**, build port bắt đầu bị cảnh báo/giới hạn cấu hình | Cổng Linux 32-bit vẫn còn trong upstream | Lập kế hoạch bỏ phụ thuộc launcher/DLL 32-bit |
| **JDK 24** | JEP 479: **loại bỏ source và build support** | JEP 501: **deprecated for removal** | Không xem Java 24 là một đường nâng cấp lâu dài cho Windows x86-32 |
| **JDK 25** | Đã bị xóa | JEP 503: **loại bỏ source/build support** | Không còn HotSpot x86-32 upstream cho hai hệ điều hành này |
| **JDK 26–27** | Không phục hồi các HotSpot ports đã xóa | Không phục hồi các HotSpot ports đã xóa | Dùng JDK 64-bit đúng nền tảng, hoặc đánh giá Zero/vendor builds có giới hạn nếu bắt buộc chạy x86-32 |

**Phạm vi của các JEP:** Đây là chuyện **HotSpot/OpenJDK ports và build distribution**, không phải JEP xóa Java bytecode 32-bit, xóa `int`, hay cấm mọi loại CPU 32-bit. **“JDK 25 không có port HotSpot x86-32 upstream” cũng không phải bằng chứng không tồn tại bất kỳ build 32-bit riêng của một vendor.**

Không nên giữ bản JDK non-LTS hoặc 32-bit không còn được vá chỉ vì ứng dụng cần một DLL cũ. Nếu nhà cung cấp có một bản 32-bit được hỗ trợ đặc biệt, cần xác minh hợp đồng hỗ trợ, quy trình CVE, GC/JIT và ứng dụng có thực sự tương thích.

### Phân biệt loại bỏ port với lỗi native library

**JEP 479/JEP 503** liên quan việc **xây bản thân JVM/HotSpot** cho x86 32-bit. Ngược lại, lỗi nạp `libfoo.so` hay `foo.dll` 32-bit bằng JVM 64-bit là **lỗi tương thích nhị phân ở runtime**, có thể xảy ra với bất kỳ bản Java nào, kể cả trước Java 24. Hai vấn đề có liên quan trong quá trình chuyển đổi nhưng không phải cùng một lỗi.

## 3. Năm lớp phải kiểm tra trước khi kết luận “32-bit/64-bit”

```text
+----------------------------------------------------+
| 1. CPU / host OS                                    |
|    Ví dụ Windows x64, Linux x86_64, macOS ARM64      |
+----------------------------+-----------------------+
                             |
                             v
+----------------------------------------------------+
| 2. PATH / JAVA_HOME / wrapper / service launcher   |
|    Lệnh thực chạy trỏ đến executable nào?           |
+----------------------------+-----------------------+
                             |
                             v
+----------------------------------------------------+
| 3. Java launcher / JVM process                     |
|    32-bit hay 64-bit? HotSpot hay Zero? Vendor?     |
+----------------------------+-----------------------+
                             |
                             v
+----------------------------------------------------+
| 4. Native libraries và phụ thuộc bắc cầu           |
|    DLL / .so / .dylib thuộc OS, arch, ABI nào?     |
+----------------------------+-----------------------+
                             |
                             v
+----------------------------------------------------+
| 5. Java bytecode, JAR, module / protocol / data    |
|    Class-file version, JNI signatures, data format |
+----------------------------------------------------+
```

### Những từ dễ nhầm

| Thuật ngữ | Ý nghĩa | Có đủ để kết luận JVM 64-bit? |
|---|---|---|
| **CPU x86_64 / AMD64** | Bộ xử lý có khả năng chạy mã x86-64 | **Không**; CPU còn có thể chạy process x86-32 tùy OS |
| **OS 64-bit** | Kernel/userland hỗ trợ processes 64-bit | **Không**; có thể chạy 32-bit process qua compatibility layer |
| **Shell/terminal 64-bit** | Kiến trúc của shell đang nhận lệnh | **Không**; PATH có thể gọi Java của architecture khác |
| **`JAVA_HOME`** | Một biến cấu hình đường dẫn | **Không**; lệnh `java` trên PATH có thể không lấy từ đó |
| **File `java.exe` / `java`** | Executable native khởi động JVM | Cần **kiểm tra binary thực tế** và runtime process |
| **`javac`** | Java compiler | `javac -version` chỉ chứng minh phiên bản compiler, **không chỉ ra bitness của JVM khác** |
| **`java -version`** | Phiên bản/vendor/VM name khi chạy | Rất hữu ích; HotSpot thường in `64-Bit Server VM`, nhưng nên kết hợp với binary inspection |
| **`os.arch`** | Thuộc tính Java phụ thuộc implementation về architecture | **Không đủ một mình**; không phải public bitness contract |
| **`sun.arch.data.model`** | Thuộc tính implementation-specific của một số HotSpot builds | Có thể là `32` hoặc `64`; **không phải API chuẩn Java SE**, có thể vắng |
| **JAR `.class`** | Bytecode Java, độc lập kiến trúc CPU theo thiết kế | Không chứng minh các native components đi kèm tương thích |
| **`foo.dll`/`libfoo.so`** | Binary native có machine type, word size và ABI | **Phải** tương thích với process JVM sẽ nạp nó |

**Điểm then chốt:** cần quan sát **process thực thi ứng dụng** chứ không chỉ xem khả năng của host. Một service có thể chạy JDK riêng qua absolute path, không phải `java` trên terminal. Một launcher tự viết có thể là 32-bit **wrapper**, nhưng nó mở một **process Java 64-bit riêng**: wrapper và JVM không nhất thiết cùng bitness nếu ở **hai processes**.

## 4. Quy trình kiểm tra tổng quát — làm theo thứ tự

Trước khi thay thư viện hay nâng JDK, thu các thông tin:

1. **OS + CPU architecture** và phiên bản hệ điều hành.
2. **Lệnh `java` thực sự được gọi**: executable path, `JAVA_HOME`, PATH priority; với service/container ghi nhận lệnh của service hoặc entrypoint.
3. **Thông tin JVM đang chạy**: `java -version`, `java -XshowSettings:properties -version`, `java.vm.name`, `java.home`, `os.arch`, `sun.arch.data.model` nếu có.
4. **Định dạng binary của `java` và thư viện native**: ELF32/ELF64, PE x86/x64, Mach-O x86_64/arm64; **kiểm tra mọi dependent libraries**.
5. **Thử nạp thư viện thật** trong chính runtime đích: JNI/JNA/FFM và các tùy chọn native access phù hợp.
6. **Smoke/integration tests** cho đường chạy có native, không chỉ startup.
7. **Tài liệu hóa** kết quả: OS, architecture, JDK vendor/full build, libc/ABI, library checksum/version, lệnh launch và đường dẫn.

Lệnh `-XshowSettings:properties` không thay thế bước kiểm tra binary: nó ghi các thuộc tính do JVM cung cấp, còn bitness của native loader và các phụ thuộc phải được xác minh từ file thực tế.

### Một baseline chung, chạy trước

```bash
java -version
javac -version
java -XshowSettings:properties -version
```

Output có thể bao gồm:

```text
java.version = 25.0.x
java.home = /path/to/jdk
java.vm.name = OpenJDK 64-Bit Server VM
os.arch = amd64
sun.arch.data.model = 64  (nếu implementation công bố)
```

Đây chỉ là **minh họa**; `sun.arch.data.model` có thể không xuất hiện và đường dẫn/vendor/version khác theo máy. Từng bản JDK có thể dùng các tên kiến trúc khác nhau (`amd64`, `x86_64`, `aarch64`, `x86`) mà không thay đổi thực tế CPU. Nếu là `Zero VM`, việc không thấy chữ `Server VM` không đồng nghĩa đó là 32-bit.

## 5. Trên Windows: phân biệt OS, PATH, JVM và DLL

### 5.1. Tìm `java.exe`/`javac.exe` thực sự

Trong **PowerShell**:

```powershell
$env:JAVA_HOME
Get-Command java | Select-Object Source
Get-Command javac | Select-Object Source
where.exe java
where.exe javac

java -version
javac -version
java -XshowSettings:properties -version
```

`where.exe` được chỉ đích danh vì từ `where` trong PowerShell có thể là alias khác. `Get-Command` và `where.exe` giúp thấy **PATH shadowing**: ví dụ `java.exe` từ JDK cũ hoặc một shim nằm trước JDK mong muốn.

Để chạy đúng JDK mục tiêu mà không phụ thuộc PATH:

```powershell
& "$env:JAVA_HOME\bin\java.exe" -version
& "$env:JAVA_HOME\bin\javac.exe" -version
```

Đừng giả định `$env:JAVA_HOME` đã được đặt đúng. Ghi đầy đủ đường dẫn `java.exe` dùng bởi **Windows Service**, IDE launcher, build tools, installer hoặc scheduler; chúng có thể có môi trường PATH riêng.

### 5.2. Xác minh bitness của file PE

Nếu có **Visual Studio Developer Command Prompt / `dumpbin`**:

```text
dumpbin /headers "C:\path\to\jdk\bin\java.exe"
dumpbin /headers "C:\app\native\bridge.dll"
```

Trong output, xem **machine**:

- `14C machine (x86)` hoặc `I386` → binary **x86 32-bit**.
- `8664 machine (x64)` hoặc `AMD64` → binary **x86-64**.
- `AA64` hoặc `ARM64` → binary **ARM64**, không được nhầm với x86-64 dù cùng 64-bit.

`dumpbin` là công cụ thuộc Visual Studio C++ tools, **không phải lệnh PowerShell có sẵn** trên mọi máy. Có thể dùng PE viewer/ABI inspection tool đáng tin cậy tương đương. Không coi folder `C:\Program Files` hoặc `C:\Program Files (x86)` là **bằng chứng tuyệt đối** về bitness của một executable đã được copy thủ công.

### 5.3. Windows x64 vẫn có thể chạy 32-bit process — nhưng không mix DLL

Windows x64 có cơ chế **WOW64** hỗ trợ nhiều ứng dụng native x86 32-bit như **process riêng**. Điều đó **không cho phép** một JVM **64-bit** nạp trực tiếp một DLL **32-bit** trong cùng process. Một bản JDK cũ chạy được với DLL 32-bit không chứng minh JDK 24/25 x64 sẽ dùng được cùng DLL đó.

```text
Windows x64
  |-- Java.exe 64-bit process
  |      `-- có thể load bridge_x64.dll
  |      `-- KHÔNG load bridge_x86.dll trong cùng process
  |
  `-- Legacy.exe 32-bit process (nếu OS còn hỗ trợ WOW64)
         `-- có thể load bridge_x86.dll
```

**Đừng cố thêm `-d32` hoặc `-d64`** để tự biến một `java.exe` 64-bit thành 32-bit. Các flag cũ đó không phải cách chuyển architecture của JDK hiện hành. **Chọn đúng binary/runtime** và xây DLL phù hợp, hoặc tách thiết bị/thư viện legacy sang process riêng được hỗ trợ.

### 5.4. Khi nào gặp `UnsatisfiedLinkError`?

Nếu JVM 64-bit gọi:

```java
System.loadLibrary("bridge");
```

mà Windows loader tìm thấy **`bridge.dll` có machine type x86 32-bit**, JVM không nạp được. Thông báo thường có thể đề cập `Can't load ... on a AMD 64-bit platform`, `not a valid Win32 application`, hoặc lỗi dependency. Chuỗi lỗi phụ thuộc OS/JDK nên **đừng kiểm tra logic bằng một câu thông báo duy nhất**.

Ngoài bitness, kiểm tra DLL phụ thuộc bắc cầu, thư mục PATH, VC++ runtime, signatures, access permissions và API xuất ra (*exports*).

## 6. Trên Linux: kiểm tra executable ELF và `.so`

### 6.1. Phân biệt host CPU với JVM thực sự chạy

Trên Linux:

```bash
uname -m
command -v java
command -v javac
java -version
javac -version
java -XshowSettings:properties -version
```

Ví dụ `uname -m` trả `x86_64` **chỉ cho biết environment của lệnh trên host**, không tự chứng minh JVM được gọi là x86-64. Nếu có nhiều JDK hoặc dùng container, cần kiểm tra file và process trong **chính môi trường triển khai**.

Xác minh binary của JDK cần dùng:

```bash
file -L "$JAVA_HOME/bin/java"
readelf -h "$JAVA_HOME/bin/java"
```

Trên một hệ thống ELF, chú ý:

| ELF header | Ý nghĩa |
|---|---|
| `Class: ELF32` | Binary ELF 32-bit |
| `Class: ELF64` | Binary ELF 64-bit |
| `Machine: Intel 80386` | CPU ISA x86-32 |
| `Machine: Advanced Micro Devices X86-64` | CPU ISA x86-64 |
| `Machine: AArch64` | CPU ISA ARM64; **không** tương thích x86-64 chỉ vì cùng 64-bit |

`file`, `readelf` không thuộc JDK và có thể cần cài từ các gói công cụ OS. `-L` của `file` giúp theo symlink nếu đường dẫn là liên kết. Tránh chỉ đọc symlink `/usr/bin/java` mà không xem target hoặc `JAVA_HOME` thực tế.

### 6.2. Kiểm tra `lib*.so` được phân phối

```bash
file /opt/myapp/native/libbridge.so
readelf -h /opt/myapp/native/libbridge.so
readelf -d /opt/myapp/native/libbridge.so
```

`readelf -h` cho **ELF class và machine**, còn `readelf -d` có thể cho danh sách các shared objects phụ thuộc (`NEEDED`). Ví dụ:

```text
JVM process:     ELF64 / x86-64
libbridge.so:    ELF32 / Intel 80386

Kết luận: không thể load libbridge.so vào JVM process này.
```

Sau khi library trực tiếp cùng architecture, vẫn phải xác minh **tất cả thư viện phụ thuộc** tương ứng. Một `.so` x86-64 có thể không load được do một dependency sai kiến trúc, glibc/libstdc++ không phù hợp, `RPATH/RUNPATH`, symbol hoặc quyền file. Không dùng `ldd` tùy tiện với file binary **chưa đáng tin** vì việc kiểm tra bằng dynamic loader có thể nguy hiểm; ưu tiên `readelf` để phân tích metadata tĩnh trước.

### 6.3. Container và image đa kiến trúc

Khi kiểm tra trong Docker/Kubernetes, phải chạy các lệnh **bên trong container thực tế**, không chỉ trên host CI:

```bash
uname -m
java -version
java -XshowSettings:properties -version
```

Trong Docker, bạn có thể xem metadata của image từ môi trường có Docker:

```bash
docker image inspect myapp:tag --format '{{.Os}}/{{.Architecture}}'
```

**Image architecture không chứng minh mọi native `.so` đóng gói bên trong đều đúng.** Multi-arch manifest có thể trỏ tới image Linux/amd64 và Linux/arm64 khác nhau, nhưng một build sai vẫn có thể copy nhầm `libbridge.so` amd64 vào image arm64. Cần test tải JNI trên từng image/architecture. Đồng thời phân biệt **`glibc`** với **`musl`**: hai thư viện có thể cùng x86-64 nhưng không tương thích với base image do khác ABI/loader.

Trên Linux x86-32 đời cũ, một vendor JDK 24 vẫn **có thể** có bản build theo tình trạng thời đó; từ OpenJDK HotSpot JDK 25, cổng đã bị xóa. **Không lấy một file Java cũ còn chạy trên máy để khẳng định môi trường ấy vẫn được vá bảo mật.**

## 7. Trên macOS: x86_64, arm64 và Universal binaries

Trên macOS hiện hành, câu hỏi thường gặp không phải x86-32 mà là **x86_64 so với arm64** — cả hai đều 64-bit nhưng **khác ISA**. Một máy Apple Silicon có thể chạy Java x86_64 qua **Rosetta 2** trong những điều kiện được OS hỗ trợ, song **JVM process x86_64 vẫn không load trực tiếp dylib chỉ có slice arm64**, và ngược lại.

Kiểm tra:

```bash
uname -m
command -v java
java -version
/usr/libexec/java_home -V
```

`/usr/libexec/java_home -V` hiển thị các JDK được macOS tìm thấy, **không bảo đảm** service/IDE đang dùng đúng một entry. Kiểm tra binary mục tiêu:

```bash
file "$JAVA_HOME/bin/java"
file /opt/myapp/native/libbridge.dylib

lipo -archs "$JAVA_HOME/bin/java"
lipo -archs /opt/myapp/native/libbridge.dylib
```

`lipo -archs` hữu ích với **Mach-O universal/fat binaries** có nhiều slices. Nếu `libbridge.dylib` chỉ có `x86_64` nhưng JVM là `arm64`, phải build/dùng một native library có **arm64 slice**, hoặc chạy toàn bộ JVM và thư viện trong một môi trường x86_64 tương thích được hỗ trợ.

Bên cạnh architecture, còn phải kiểm tra **minimum macOS version**, code signing/notarization, hệ thống library search/security restrictions, JNI ABI và dependencies. `DYLD_LIBRARY_PATH` không phải cách sửa chung: cơ chế bảo mật macOS có thể hạn chế biến này; giải quyết đúng `install_name`/rpath và packaging.

**Không dùng `-d32`/`-d64` hoặc một biến môi trường để biến file Mach-O x86_64 thành arm64.** Architecture của process được quyết định bởi executable được OS tải (hoặc slice/chế độ được chọn khi chạy).

## 8. Chương trình Java chuẩn: kiểm tra runtime, launcher và thử nạp native

Tạo file **`PlatformProbe.java`**. Chương trình chạy từ **Java 24 trở lên** mà không cần preview hay thư viện ngoài, trừ khi bạn **chủ động** truyền tên thư viện native để kiểm thử.

```java
import java.util.Optional;

public class PlatformProbe {

    static void show(String key) {
        String value = System.getProperty(key, "<not available>");
        System.out.printf("%-25s : %s%n", key, value);
    }

    public static void main(String[] args) {
        System.out.println("Java runtime : " + Runtime.version());

        show("java.version");
        show("java.vendor");
        show("java.home");
        show("java.vm.name");
        show("java.vm.version");
        show("os.name");
        show("os.arch");
        show("sun.arch.data.model"); // Non-standard; có thể vắng.
        show("java.library.path");

        Optional<String> command =
                ProcessHandle.current().info().command();
        System.out.println("Process command : "
                + command.orElse("<not exposed>"));

        if (args.length == 0) {
            System.out.println(
                    "Metadata only; no native library was loaded.");
            return;
        }

        // Ví dụ gọi "bridge" để JVM tra cứu bridge.dll,
        // libbridge.so hoặc libbridge.dylib tùy nền tảng.
        String libName = args[0];
        System.out.println("Trying to load native library: " + libName);

        try {
            System.loadLibrary(libName);
            System.out.println("Native library loaded successfully.");
        } catch (UnsatisfiedLinkError ex) {
            System.err.println("Native library load FAILED: "
                    + ex.getMessage());
            throw ex;
        }
    }
}
```

**Chạy chế độ chỉ lấy metadata:**

```bash
java -version
javac PlatformProbe.java
java PlatformProbe
```

Chương trình cho biết **JVM đang thực thi chính lớp Java đó**, không chỉ một biến môi trường mà người dùng tự đặt. Khi process command bị che vì hạn chế quyền, chương trình vẫn chạy và in `<not exposed>`; cần kiểm tra launcher/service bằng công cụ OS.

**Quan trọng:** `sun.arch.data.model` là **implementation-specific property**, không nằm trong hợp đồng Java SE. Nếu nó trả `64` trên một HotSpot build, có thể dùng như dấu hiệu hỗ trợ; nếu vắng thì **không phải lỗi Java**. `os.arch` cũng không nên được sử dụng một mình như API xác định bitness. Đối chiếu với `java -version` và binary machine type đã đọc bằng `dumpbin`, `readelf` hoặc `file`.

### 8.1. Chạy native smoke test khi có một library thực

Giả sử dự án có thư viện tên logic `bridge` đã đóng gói đúng nền tảng. Trên Linux:

```bash
java -Djava.library.path=/opt/myapp/native \
     PlatformProbe bridge
```

Trên Windows PowerShell:

```powershell
java '-Djava.library.path=C:\myapp\native' PlatformProbe bridge
```

**Không kỳ vọng lệnh thành công nếu thư viện `bridge` không tồn tại**: mục đích là cung cấp cách smoke test **library thật do dự án sở hữu**. `System.loadLibrary("bridge")` tra cứu tên logic và ánh xạ tên file theo OS. `java.library.path` chỉ góp phần xác định nơi tìm **library trực tiếp**; native loader của OS còn có quy tắc tìm các dependent DLL/SO/dylib riêng.

`System.loadLibrary` là API native/restricted; **JEP 472 (JDK 24)** chuẩn bị cơ chế kiểm soát native access và có thể có warning khi không cấp quyền. Nếu bản JDK và chính sách cho phép, khi *thực sự cần sử dụng JNI*, có thể chạy ứng dụng classpath với:

```bash
java --enable-native-access=ALL-UNNAMED \
     -Djava.library.path=/opt/myapp/native \
     PlatformProbe bridge
```

Flag native-access **không làm binary 32-bit tương thích JVM 64-bit**. Nó giải quyết **quyền gọi native restricted methods**, là vấn đề khác với CPU architecture, ABI và linker.

### 8.2. Thử bằng cùng runtime mà production sẽ dùng

Đừng chỉ chạy `java PlatformProbe` từ PATH. Với service, chạy bằng **absolute path** tới runtime đóng gói:

```bash
/opt/myapp/runtime/bin/java \
    -cp /opt/myapp/tools PlatformProbe bridge
```

Ví dụ giả định class `PlatformProbe.class` nằm ở `/opt/myapp/tools`, còn thư viện native được cấu hình qua launcher/service. Hãy ghi nhận full build của runtime, loader paths và environment được service sử dụng. Một **custom `jlink` runtime image** cũng có kiến trúc/ABI cụ thể, không thể biến bản Linux/amd64 thành Windows/x64 hoặc Linux/arm64 chỉ bằng cách copy thư mục.

## 9. JNI, JNA và FFM: ba lớp Java-to-native đều phải đúng architecture

### JNI — `System.loadLibrary` + `native` method

JNI load một DLL/SO/dylib bằng **native loader của process**; thư viện phải đúng architecture và ABI. Nếu Java source định nghĩa:

```java
public final class NativeBridge {
    static {
        System.loadLibrary("bridge");
    }

    public static native int process(int value);
}
```

thì chỉ có **một class chứa `native` method** không đủ: phải có thư viện thực sự export được implementation theo JNI naming hoặc `RegisterNatives`, đúng kiến trúc và toolchain. Có thể dùng:

```bash
javac -h native NativeBridge.java
```

để tạo JNI C/C++ header phù hợp với mã Java. Không tự đoán C signature hoặc dùng header cũ của một class đã đổi package/method.

### JNA — tự động binding vẫn cần native binary đúng

Một thư viện Java như **JNA** giúp liên kết native APIs, nhưng **không cho phép JVM 64-bit gọi trực tiếp DLL 32-bit trong cùng process**. Khi nâng runtime, ngoài JNA jar còn phải kiểm tra JNA's native support library và tất cả third-party native libraries được tải.

### FFM — API chuẩn, không phải “máy phiên dịch” giữa các ISA

**Foreign Function & Memory (FFM) API** chuẩn từ Java 22 cung cấp cách truy cập native memory/function có phạm vi và kiểm soát tốt hơn. Nó **không chuyển đổi một thư viện x86-32 thành x86-64/arm64**. Với FFM, ABI của library, calling convention, layouts, alignment và permissions vẫn phải được kiểm tra đúng. Đừng coi việc đổi JNI sang FFM là đủ để giải quyết lỗi `wrong ELF class`.

| API | Có thể nạp native 32-bit vào JVM 64-bit? | Việc vẫn phải làm |
|---|---|---|
| JNI | **Không** | Library tương thích process + đúng signatures + loader |
| JNA | **Không** | Native JNA bridge và target library đúng architecture |
| FFM | **Không** | ABI/architecture/layouts và native access policy đúng |
| IPC sang process khác | **Có thể**, nếu mỗi process tự hỗ trợ bitness/OS của nó | Thiết kế protocol và vận hành riêng; không phải in-process loading |

## 10. ABI và độ rộng con trỏ: cùng 64-bit vẫn có thể sai

**Bitness** chỉ là một thuộc tính. Khi chuyển JNI/native từ x86-32 sang x86-64 hoặc ARM64, cần kiểm tra:

| Hạng mục | Vấn đề có thể xảy ra | Cách kiểm tra |
|---|---|---|
| **Pointer width** | C/C++ code lưu pointer vào `int` 32-bit gây cắt mất bit trên JVM/process 64-bit | Rà `void*`, `intptr_t`, `uintptr_t`, `size_t` và mọi phép cast |
| **C data model** | Trên nhiều Unix 64-bit, `long` là 64-bit (LP64); trên Windows x64, `long` vẫn 32-bit (LLP64) | Đối chiếu `sizeof(long)`/`sizeof(void*)`, không suy từ bitness |
| **Struct layout** | Padding, alignment, field ordering hoặc `#pragma pack` sai | Test `sizeof(struct)`, offsets, ABI definitions của FFM/JNA |
| **Calling convention / symbols** | Hàm native không export đúng tên/calling convention | Dùng header từ `javac -h`, kiểm tra exports và loader |
| **OS/ISA** | Linux x86-64 `.so` không phải Windows x64 `.dll` và không phải Linux ARM64 `.so` | ELF/PE/Mach-O machine type |
| **libc và C++ ABI** | `glibc` khác `musl`; symbol version/CRT khác | Xem dependent libraries và base OS |
| **JNI lifecycle** | Sai thread attachment, global refs, native resource lifetime | Chạy integration/soak tests với native component |
| **JNI warning / native access** | Từ JDK 24 có chính sách chuẩn bị giới hạn native access | Tách khỏi lỗi bitness, chỉ cấp quyền cho module cần thiết |

Ví dụ legacy đáng rà:

```c
// KHÔNG NÊN: giả định pointer vừa trong int
int handle = (int)(uintptr_t)ptr;

// Về mặt lưu trữ native, sử dụng kiểu có thể giữ pointer:
uintptr_t pointer_bits = (uintptr_t)ptr;
```

Đây là **minh họa vấn đề thiết kế**, không phải một JNI API hoàn chỉnh. Nếu phải trao native handle sang Java, đừng tự encode pointer vào `int` và đoán kích thước; hãy thiết kế handle table, `jlong` khi thích hợp cùng quy tắc chuyển đổi an toàn, ownership, lifetime và locking. `jlong` có độ rộng 64-bit nhưng **không sửa mọi vấn đề ABI** hoặc bảo đảm lifetime của native pointer.

**Cùng 64-bit không đồng nghĩa tương thích:** `aarch64`, `x86_64` và `ppc64le` đều là những kiến trúc 64-bit khác nhau. Ngoài CPU còn có calling convention, object formats, native runtime dependencies và các giới hạn nền tảng.

## 11. Đóng gói đúng Java + native libraries

Một cấu trúc phân phối dễ kiểm soát:

```text
myapp/
  app.jar
  runtimes/
    linux-amd64/         # Java runtime phù hợp, có thể là jlink image
    linux-arm64/
    windows-x64/
  native/
    linux-amd64/libbridge.so
    linux-arm64/libbridge.so
    windows-x64/bridge.dll
  manifest/
    provenance.txt
    checksums.txt
```

Đây là **cách tổ chức minh họa**. Chưa có quy tắc Java tự động hiểu folder names. Launcher/build script cần chọn runtime và thư viện **dựa trên target platform đã kiểm tra**, không chỉ so một chuỗi `os.arch`.

### Những nguyên tắc đóng gói

1. Build `app.jar` từ Java bytecode **một lần khi phù hợp**, nhưng build **native binaries riêng** theo OS, CPU architecture và ABI.
2. Đóng gói **JDK/runtime version được hỗ trợ** theo target; **không copy** runtime image tạo bằng `jlink` Linux x86-64 sang Windows hoặc arm64.
3. Chốt checksum/version của binary native và dependencies; không dùng filename `bridge.dll` làm dấu hiệu phiên bản.
4. Chọn thư mục native cụ thể và loader configuration được kiểm thử; tránh `PATH`, `LD_LIBRARY_PATH` hoặc search order không được kiểm soát dẫn đến nạp nhầm version.
5. Đối với các module bảo mật/thiết bị, kiểm tra signatures, runtime CRT, permissions và các yêu cầu về native access.
6. Test **`System.loadLibrary` thành công** và chạy **ít nhất một native method nghiệp vụ**; nạp file thành công chưa chứng minh interface/ABI đúng.
7. Với container đa kiến trúc, tạo và kiểm tra biến thể riêng cho `linux/amd64` và `linux/arm64`, không copy lẫn `.so`.

### Một ví dụ dễ sai

```text
Builder chạy trên Linux/amd64
  -> build libbridge.so amd64
  -> copy vào cả image linux/amd64 và linux/arm64
  -> tag multi-arch
  -> chạy Linux/arm64 gặp loader error
```

Sửa bằng cách build native theo **target architecture** trong pipeline tương ứng, kiểm tra ELF header của output, rồi chạy smoke test trên target đó. Nếu build bằng cross-compiler/emulator, phải xác nhận toolchain thực sự sinh ra machine type mong muốn.

## 12. Chuyển hệ thống legacy x86 32-bit sang JDK mới

### Phương án A — Biên dịch lại native library cho 64-bit

Đây thường là cách ít phức tạp nhất **nếu có source và được cấp quyền**:

1. Xác định native library thực sự cần và vị trí mọi JNI/JNA/FFM binding.
2. Chọn OS/architecture đích: ví dụ Windows x64 hoặc Linux x86-64/ARM64.
3. Dùng toolchain 64-bit phù hợp và JNI headers sinh từ source Java hiện hành.
4. Rà pointer truncation, packing, C `long`, ABI và các native dependencies.
5. Tạo native binary đúng architecture; kiểm tra bằng `dumpbin`/`readelf`/`file`.
6. Chạy `PlatformProbe` và toàn bộ chức năng native trên JDK được hỗ trợ.
7. Triển khai canary/rollback theo **bộ Java + native artifact**, không nâng một thành phần riêng lẻ mà chưa kiểm chứng.

**Không cho rằng chỉ đổi compiler flag là đủ**; code có thể chứa giả định 32-bit cần sửa ở data structures hoặc wire formats.

### Phương án B — Thay dependency hoặc chuyển sang pure Java

Nếu native library cũ đã ngừng bảo trì hoặc không thể build x64, cân nhắc thư viện được vendor hỗ trợ trên JDK hiện hành, hoặc triển khai phần chức năng bằng Java chuẩn khi hợp lý. Phải đánh giá correctness, hiệu năng, license, cryptography/compliance và khả năng sử dụng thiết bị thật.

Nếu JNI chỉ để truy cập API mà Java SE/FFM hoặc một thư viện mới đã cung cấp, đây có thể là dịp loại bỏ phần code native khó bảo trì. **FFM vẫn cần binary đúng ISA/ABI nếu tiếp tục gọi native function**.

### Phương án C — Tách thư viện x86 32-bit thành process riêng

Khi không thể biên dịch lại (ví dụ DLL điều khiển thiết bị chỉ có bản 32-bit), có thể giữ một **helper process 32-bit trong môi trường còn được hỗ trợ**, rồi để Java 64-bit giao tiếp qua **IPC/network**:

```text
Modern Java 64-bit service             Legacy native helper 32-bit
---------------------------            --------------------------
JDK được hỗ trợ                        OS/Runtime 32-bit được hỗ trợ
Business logic                         Vendor DLL x86-32
             |                                  |
             +-------- IPC/RPC/API ------------+
                        |
                Protocol rõ ràng, auth, timeout
```

Tách process là cách **khác với nạp DLL trực tiếp**: mỗi process có loader và address space riêng, nên bitness có thể khác. Hệ thống phải thiết kế:

- Versioned protocol, serialization, timeout, retry/idempotency và backpressure.
- Xác thực/ủy quyền, bảo mật kênh, giới hạn truy cập thiết bị.
- Giám sát helper process, restart/health checks, xử lý crash và dữ liệu chưa hoàn tất.
- Chi phí vận hành của thành phần cũ và **rủi ro bản vá OS/JDK 32-bit**.

**Cảnh báo:** helper process chỉ có giá trị khi có một môi trường **thực sự còn được hỗ trợ và cập nhật**. Không coi việc giữ JDK 8/17/24 không được vá là một giải pháp lâu dài hay tự động an toàn.

### Phương án D — Zero VM/vendored 32-bit build chỉ khi thật sự bắt buộc

JEP 503 không xóa mọi cách triển khai JVM trên mọi nền tảng 32-bit: **Zero port** là một khả năng cho x86 32-bit, và một số vendor có thể xây các bản riêng. Tuy nhiên:

- Cần vendor công bố **build cụ thể, OS/architecture/ABI và thời hạn hỗ trợ**, không suy từ JEP rằng có binary tải về sẵn.
- Đánh giá **hiệu năng/JIT/GC và native JNI support thực tế**; Zero không phải HotSpot x86-32 tối ưu cũ.
- Kiểm tra toàn bộ stack (security patches, thiết bị, thư viện, API, mô hình vận hành) trước khi chấp nhận.
- Nếu ứng dụng cần throughput/latency production, benchmark **trên bản build thật** thay vì giả định Zero tương đương Server VM.

Với ứng dụng mới, hướng ưu tiên vẫn là JDK và native stack **64-bit được hỗ trợ**.

## 13. Kiểm thử CI/CD theo platform và bitness

### Manifest tối thiểu

```text
app-version:         5.1.0
jdk-vendor:          <vendor>
jdk-full-build:      <java --version>
runtime-target:      linux/amd64
jvm-binary-format:   ELF64 / x86-64
native-bridge:       libbridge.so
native-format:       ELF64 / x86-64
native-dependencies: <danh-sach-va-phien-ban>
native-sha256:       <hash>
base-image:          <image-digest>
```

Đây là **mẫu metadata nội bộ**, không phải format bắt buộc của Java.

### Test matrix phù hợp

| Target | Java launcher/JVM | Native package | Bài kiểm tra |
|---|---|---|---|
| Windows x64 | JDK Windows x64 | PE AMD64 DLL | `java -version`, `dumpbin`, smoke JNI trong Windows |
| Linux amd64 (glibc) | JDK Linux x64 | ELF64 x86-64 + glibc phù hợp | `readelf`, `System.loadLibrary`, native methods |
| Linux arm64 | JDK Linux aarch64 | ELF64 AArch64 | `readelf`, load và call chức năng trên ARM |
| macOS ARM64 | JDK macOS arm64 | Mach-O arm64 hoặc universal có arm64 slice | `lipo`, `file`, load/call với quyền phù hợp |
| macOS x86_64 | JDK macOS x86_64 | Mach-O x86_64 hoặc universal có x86_64 slice | Test native dưới JVM thực sự x86_64 |
| Windows/Linux x86-32 legacy | **Không giả định có JDK 25+ HotSpot upstream** | X86-32 DLL/ELF | Đánh giá chiến lược loại bỏ, helper process hoặc vendor Zero build |

Mỗi job nên thực hiện:

1. Ghi `java -version`, `javac -version`, `PlatformProbe` và architecture của native binary.
2. Chạy smoke `System.loadLibrary` với **đúng library**.
3. Gọi một JNI/JNA/FFM function thật và kiểm tra kết quả.
4. Chạy test dưới cùng base OS image/ABI/CPU tương thích production.
5. Thử cả library search dependencies và lỗi có kiểm soát.
6. Ghi artifacts, checksum và test evidence, không chỉ trạng thái “build success”.
7. Khi nâng JDK update hoặc base image, **chạy lại** toàn bộ native test matrix.

Trong test dùng JDK 24+, việc bật `--enable-native-access` nếu cần **không chữa được lỗi machine type**; phân biệt lỗi native permission với lỗi loader/binary incompatibility trong báo cáo.

## 14. Bảng chẩn đoán lỗi phổ biến

| Triệu chứng | Nguyên nhân có thể | Bước điều tra chính xác |
|---|---|---|
| `java: command not found` | PATH/JDK chưa cài | Kiểm tra `JAVA_HOME`, PATH, file executable |
| `java -version` cho JDK cũ | Shim/alias/PATH trước JDK mục tiêu | `Get-Command`, `where.exe`, `command -v` và absolute path |
| `java -version` không có `64-Bit` | VM name khác hoặc binary khác | Xem runtime metadata và PE/ELF/Mach-O, không đoán |
| `os.arch=amd64` nhưng Java load DLL x86 lỗi | 64-bit JVM không load 32-bit DLL | `dumpbin /headers` trên DLL và java.exe |
| `wrong ELF class: ELFCLASS32` | ELF32 được loader 64-bit thử nạp | `readelf -h` trên `.so` và JDK binary |
| `wrong ELF class: ELFCLASS64` | Process/loader ELF32 thử nạp ELF64 | Xem process và library machine type |
| `not a valid Win32 application` | DLL/PE sai machine type hoặc hỏng | Kiểm tra `dumpbin`, dependent DLLs và integrity |
| macOS `mach-o ... incompatible architecture` | Mach-O thiếu slice cho JVM architecture | `file`, `lipo -archs`, native build target |
| `no bridge in java.library.path` | Library không ở search path hoặc tên sai | Xem `java.library.path`, mapping tên và OS loader |
| `UnsatisfiedLinkError` dù `.so`/DLL là 64-bit | Thiếu native dependency, CRT/libc, export, ABI hoặc permissions | Xem transitive libraries, `readelf -d`, exports |
| Native method symbol không tìm được | JNI header/symbol/calling convention sai | `javac -h`, `nm`/`dumpbin /exports`, đăng ký natives |
| App Java chạy nhưng JNI lỗi sau đổi JDK | Native ABI/loader/permission và dependency chưa được migrate | Cố định runtime, kiểm tra native path và test method |
| Có warning về native access | JDK native access policy (JEP 472), **không phải bitness** | Cấp quyền tối thiểu cho module phù hợp khi cần |
| `System.loadLibrary` chạy được nhưng native call crash | ABI/pointer truncation/struct layout/lifecycle | Kiểm thử native với đúng SDK, sanitizer và memory checks |
| Chạy Linux amd64 nhưng image arm64 bị lỗi | Image/runtime/`.so` sai target hoặc emulator không tương thích | Xem OCI architecture và ELF header trong container |
| `javac` thành công nhưng Java không chạy | Source compile không xác minh runtime/JNI/OS | Tách compile checks, launcher checks và native smoke |

**`UnsatisfiedLinkError` không tự đồng nghĩa “sai bitness”**. Nó cũng có thể do tên library, loader path, dependent libraries, symbol mangling hoặc class-loader behavior. Phải **đọc lỗi và kiểm tra binary thực**, tránh ngay lập tức thay cấu hình hệ thống hoặc copy DLL từ nguồn không đáng tin.

## 15. Hai tình huống phân tích

### Tình huống A — Windows x64, Java 25 LTS và DLL x86-32

Một dịch vụ kế thừa dùng JDK cũ trên Windows x64 và DLL từ nhà sản xuất thiết bị 32-bit. Khi chuyển service sang Oracle JDK 25 Windows x64, `System.loadLibrary` thất bại.

**Phân tích:**

- Host Windows x64 không tự bảo đảm JVM đang chạy 64-bit; phải ghi nhận `java.exe` của service.
- Nhưng nếu JVM thực tế là x64 và DLL là x86-32 thì **không thể nạp trực tiếp** trong một process.
- JDK 24 bỏ Windows x86-32 port, JDK 25 bỏ mọi x86-32 HotSpot port của upstream. **Không có cờ launcher khôi phục điều này**.
- Quyết định: ưu tiên DLL x64 từ vendor, chuyển thư viện khác, hoặc chuyển thiết bị sang helper x86-32 process có kiểm soát/được vá.

**Không làm:** bật `-d32`, giả định `Program Files (x86)` là cách đổi bitness, copy DLL vào `java.library.path` rồi chờ JVM chuyển kiến trúc.

### Tình huống B — Linux ARM64 container nhưng binary JNI x86-64

Pipeline build native trên máy CI amd64 và copy `libbridge.so` sang image Linux ARM64. `java -version` trong pod báo AArch64, còn `readelf -h libbridge.so` cho `Machine: Advanced Micro Devices X86-64`.

**Phân tích:**

- Cả hai có thể là **ELF64**, nhưng ISA khác nhau.
- `-Xmx`, `--enable-native-access`, `LD_LIBRARY_PATH` hoặc JVM flags không phiên dịch được machine code.
- Cần build lại `.so` cho ARM64, giải quyết libc/ABI cùng phụ thuộc và chạy native smoke trên ARM64.
- Tạo image multi-arch với native artifact riêng, xác minh đúng image được deployment chọn.

## 16. Bài tập và checklist

### Bài tập

1. Giải thích **JEP 449 → JEP 479 → JEP 501 → JEP 503**. Vì sao không thể nói đơn giản “Java 24 đã loại bỏ mọi cổng x86 32-bit”?
2. Trên một máy có nhiều JDK, dùng `where.exe` hoặc `command -v` xác định JDK thực sự được gọi; so `java` của PATH với `JAVA_HOME/bin/java`.
3. Chạy `PlatformProbe` và ghi `java.home`, VM name, `os.arch`, `sun.arch.data.model` nếu có. Thuộc tính nào **không phải Java SE API ổn định**?
4. Trên Linux, chạy `file`/`readelf -h` cho Java launcher và `.so` thật. Giải thích sự khác nhau giữa `ELF64/x86-64` và `ELF64/AArch64`.
5. Trên Windows, dùng `dumpbin /headers` với `java.exe` và DLL của ứng dụng. Nếu Java là AMD64 nhưng DLL là `14C machine (x86)`, đề xuất cách sửa.
6. Trên macOS, dùng `lipo -archs` kiểm tra JVM và dylib; nếu JVM là arm64 nhưng dylib chỉ x86_64, có những phương án nào?
7. Chạy `PlatformProbe bridge` khi đã có `bridge` được build đúng nền tảng, kiểm tra native loader và phụ thuộc bắc cầu. Tại sao chỉ compile Java thành công là chưa đủ?
8. Liệt kê các rủi ro của một JNI C/C++ layer khi chuyển từ 32-bit lên Windows x64: pointer, `long`, struct packing, calling convention.
9. Thiết kế build matrix Windows x64/Linux amd64/Linux arm64, gồm toolchain, Java version, native format, smoke tests, SBOM/manifest và rollback.
10. Một vendor chỉ còn DLL 32-bit nhưng thiết bị vẫn quan trọng. Thiết kế service 64-bit và helper process, giao thức IPC, chính sách cấp quyền/bản vá và kế hoạch loại bỏ legacy.

### Checklist tự đánh giá

- [ ] Biết JDK 24 xóa **Windows x86-32 HotSpot** (JEP 479) và deprecate **Linux x86-32** (JEP 501).
- [ ] Biết JDK 25 xóa HotSpot x86-32 port còn lại (JEP 503); không suy rằng mọi vendor 32-bit build đều không tồn tại.
- [ ] Hiểu JDK, launcher, JVM process, OS, CPU và native library là **những lớp khác nhau**.
- [ ] Biết dùng `java -version` và `-XshowSettings:properties -version` cùng kiểm tra executable thực.
- [ ] Không xem `os.arch` hoặc `sun.arch.data.model` riêng lẻ là bằng chứng đủ; hiểu property thứ hai không chuẩn.
- [ ] Biết `where.exe`, `Get-Command`, `command -v` để tìm launcher trong PATH.
- [ ] Biết `dumpbin`, `readelf`, `file` và `lipo` cho PE/ELF/Mach-O machine type.
- [ ] Biết JVM 64-bit **không thể nạp thư viện native 32-bit trong cùng process**.
- [ ] Biết cùng 64-bit nhưng `x86_64` khác `aarch64` và ABI/base OS vẫn quan trọng.
- [ ] Không tin `-d32/-d64`, `-Xmx`, `--enable-native-access` hoặc thay search path làm đổi machine type.
- [ ] Biết JNI/JNA/FFM vẫn phải sử dụng native binary tương thích.
- [ ] Có smoke/integration tests thực sự nạp và gọi native code trên target platform.
- [ ] Có chiến lược build native x64/arm64, thay dependency hoặc tách helper process legacy.
- [ ] Chọn JDK được hỗ trợ và ghi đầy đủ vendor/build/native checksum để vá/rollback.

## Tài liệu chính thức và nguồn còn áp dụng

1. [OpenJDK — JEP 449: Deprecate the Windows 32-bit x86 Port for Removal](https://openjdk.org/jeps/449) — bước deprecate ở JDK 21.
2. [OpenJDK — JEP 479: Remove the Windows 32-bit x86 Port](https://openjdk.org/jeps/479) — loại source/build support Windows x86-32 ở JDK 24.
3. [OpenJDK — JEP 501: Deprecate the 32-bit x86 Port for Removal](https://openjdk.org/jeps/501) — Linux x86-32 HotSpot deprecate trong JDK 24.
4. [OpenJDK — JEP 503: Remove the 32-bit x86 Port](https://openjdk.org/jeps/503) — loại cổng x86-32 HotSpot còn lại trong JDK 25.
5. [Oracle — Java 24 Release Announcement](https://www.oracle.com/news/announcement/oracle-releases-java-24-2025-03-18/) — danh sách JEP 479 và JEP 501 của JDK 24.
6. [Inside Java — What's New in JDK 25](https://inside.java/2025/10/17/new-in-jdk-25-2-mins/) — giải thích JEP 503 và kết quả phân phối JDK 25.
7. [Red Hat — Eclipse Temurin 25 Release Notes](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html/release_notes_for_eclipse_temurin_25/openjdk-temurin25-deprecated-unsupported-features) — xác nhận các ports bị xóa và phương án Zero.
8. [Oracle JDK 24 — Install JDK on Windows](https://docs.oracle.com/en/java/javase/24/install/installation-jdk-microsoft-windows-platforms.html) — package Windows x64 và cách cài JDK 24.
9. [Oracle JDK 27 — Install JDK on Linux](https://docs.oracle.com/en/java/javase/27/install/installation-jdk-linux-platforms.html) — phân phối x64 và AArch64 hiện hành.
10. [Oracle HotSpot FAQ](https://www.oracle.com/java/technologies/hotspotfaq.html) — khác biệt JVM 32/64-bit, native libraries, property `sun.arch.data.model` không chuẩn, porting pointer.
11. [Oracle JDK 24 — `System.loadLibrary`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/System.html) — cách nạp library và lỗi `UnsatisfiedLinkError`.
12. [Oracle JDK 24 — JNI Invocation API](https://docs.oracle.com/en/java/javase/24/docs/specs/jni/invocation.html) — quản lý native library, classloader và lỗi liên kết.
13. [OpenJDK — JEP 472: Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472) — cảnh báo native access từ JDK 24, phân biệt permission và architecture.
14. [OpenJDK — JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454) — FFM chuẩn từ Java 22; ABI/loader vẫn phải tương thích.
15. [Azul Zulu 25 Release Notes](https://docs.azul.com/core/pdfs/25-ga/azul-zulu-ca-release-notes-25-ga-rev1.0.pdf) — minh họa vendor có thể cung cấp các build 32-bit đặc thù; không coi chúng là HotSpot x86-32 upstream tiêu chuẩn.
