# JEP 479: Loại bỏ Windows 32-bit x86 port

> **Chương: Thay đổi nền tảng 32-bit — Java 24.** **JEP 479 — Remove the Windows 32-bit x86 Port** được triển khai trong **JDK 24 (03/2025)**. OpenJDK **xóa mã nguồn đặc thù và hỗ trợ build cho Windows x86 32-bit**, sau khi port này được **deprecated for removal ở JDK 21 bằng JEP 449**. Đây là **quyết định hỗ trợ nền tảng của JDK/HotSpot**, không phải thay đổi cú pháp Java, không phải preview feature và **không yêu cầu / không thể khôi phục bằng `--enable-preview`**. **Windows x64 vẫn có JDK 24+**; Java bytecode thuần không tự biến thành “32-bit only” hay “64-bit only”. Đến **29/11/2026**, định hướng triển khai phù hợp là **dùng OS, JDK và thư viện native 64-bit cùng kiến trúc tương thích**, ưu tiên bản JDK còn được cập nhật như **JDK 25 LTS**, và không giữ những cách build port Windows x86-32 đã bị loại bỏ.

## 1. JEP 479 loại bỏ chính xác điều gì?

**Port** trong thuật ngữ OpenJDK là **phần triển khai JVM/JDK cho một tổ hợp hệ điều hành và kiến trúc CPU**. Đối với JEP 479:

- **OS:** Windows.
- **CPU/ABI:** x86 **32-bit**, còn gọi *x86-32*, *IA-32* hoặc *i386/i586* trong một số toolchain.
- **Thành phần bị ảnh hưởng:** mã nguồn, các nhánh xử lý platform-specific trong HotSpot và **quy trình xây dựng JDK** nhằm tạo ra bản Windows x86-32.
- **Thay đổi từ JDK 24:** dự án OpenJDK **không còn một Windows x86-32 port chính thức để build** từ source release hiện hành.
- **Không phải phạm vi loại bỏ:** JDK cho Windows **x86-64/AMD64**, Java bytecode, các API Java SE phổ biến, các Windows 64-bit applications và phần lớn mã Java thuần kiến trúc.

**Không đồng nhất việc upstream xóa port với việc Windows chặn mọi chương trình x86 32-bit.** Một Windows 64-bit tương thích có thể chạy những ứng dụng Windows x86 32-bit qua cơ chế tương thích của OS. Tuy nhiên, điều đó **không tạo ra một JDK 24 x86-32**, cũng không cho phép x86 DLL chạy trong **JVM 64-bit**.

| Câu hỏi | Trả lời đúng |
| --- | --- |
| JDK 24 còn build được Windows x86 32-bit theo OpenJDK upstream? | **Không**, JEP 479 đã bỏ source/build support |
| JDK 24 có chạy trên Windows x64 được không? | **Có**, với JDK binary x64 tương ứng và OS được vendor hỗ trợ |
| JDK 24 tự ngăn các chương trình Java từng chạy bằng JVM 32-bit? | **Không nhất thiết**; cần kiểm tra version bytecode, API, JNI/native dependencies và OS |
| Có còn thể dùng bản JRE 32-bit cũ đang cài? | Về mặt kỹ thuật có thể trong môi trường phù hợp, nhưng **không phải JDK 24** và có rủi ro bảo trì/bảo mật |
| Có thể tải bản Java 24 Windows x86-32 từ mọi vendor? | **Không nên kỳ vọng**; upstream đã bỏ port, vendor fork riêng nếu có không phải bằng chứng hỗ trợ OpenJDK chính thức |
| Có cờ `-XX:...` hoặc `--enable-preview` để bật lại port không? | **Không**; port là một **binary/build target**, không phải runtime feature |

## 2. Từ deprecation đến removal: các mốc chính xác

Lịch sử của Windows x86 32-bit và Linux x86 32-bit **không hoàn toàn giống nhau**. Đây là điểm quan trọng khi đọc release notes Java 24 và Java 25.

| Phiên bản | JEP | Phạm vi | Trạng thái |
| --- | --- | --- | --- |
| **JDK 21 (09/2023)** | **JEP 449** | **Windows x86-32** | **Deprecated for removal**; build cũ từng có cơ chế chấp nhận port deprecated |
| **JDK 24 (03/2025)** | **JEP 479** | **Windows x86-32** | **Removed** source code và build support |
| **JDK 24 (03/2025)** | **JEP 501** | **Cổng x86-32 còn lại, chủ yếu Linux x86-32** | **Deprecated for removal**, chưa xóa trong chính JDK 24 |
| **JDK 25 (09/2025)** | **JEP 503** | **Linux x86-32/optimized x86-32 port còn lại** | **Removed** source code và build support |
| **JDK 25–27** | Tiếp nối JEP 479/503 | Windows/Linux x86-32 tối ưu hóa trong OpenJDK upstream | **Không quay trở lại**; phải chọn kiến trúc/port còn được hỗ trợ |

**Điểm cần nhớ khi đọc riêng Java 24:**

- JEP 479 = **đã xóa Windows x86-32 port**.
- JEP 501 = **mới deprecate cổng x86-32 còn lại**, liên quan Linux x86-32.
- JEP 503 ở Java 25 = **bước xóa tiếp theo** đối với 32-bit x86 port còn lại.

Vì vậy phát biểu “**Java 24 xóa mọi cổng x86 32-bit trên mọi OS**” là **không chính xác**. Ngược lại, hướng dẫn “**Java 25 vẫn có Linux x86-32 optimized HotSpot port chính thức**” cũng không còn đúng.

### Trạng thái của Zero port sau JDK 25

Sau JEP 503, OpenJDK mô tả **Zero port** — một đường thực thi **ít phụ thuộc kiến trúc, không có JIT compiler truyền thống như C1/C2** — là phương án còn lại để **có thể chạy Java trên CPU x86 32-bit** trong những bản build phù hợp.

**Không suy từ đó rằng:**

- Có sẵn gói JDK 25+/Windows x86 32-bit Zero được nhà cung cấp hỗ trợ.
- Zero là **thay thế ngang hiệu năng** cho HotSpot optimized Server VM.
- Zero đủ cho mọi ứng dụng cần JNI, JIT-dependent tooling hoặc low-latency throughput.
- Một bản 32-bit JDK do cộng đồng tự xây đồng nghĩa có **SLA và cập nhật bảo mật**.

**Ưu tiên thực tế:** chuyển workload sang **64-bit OS/JVM**; Zero chỉ là lựa chọn có điều kiện dành cho những nhu cầu kỹ thuật đặc biệt và cần tự xác minh vendor/platform/hiệu năng.

## 3. Vì sao OpenJDK bỏ port Windows 32-bit?

JEP 449 và JEP 479 phản ánh các chi phí duy trì một runtime ngày càng ít người dùng:

1. **Mã HotSpot phụ thuộc platform** cần được cập nhật mỗi khi JIT/compiler, GC, threading, stack, calling convention hoặc build chain thay đổi.
2. **Mỗi target cần build, test và kiểm thử regression**, dù đường chạy có thể không được dùng trong production hiện đại.
3. Một số tính năng mới yêu cầu hỗ trợ native/JVM đặc thù. Ví dụ ở giai đoạn deprecation, triển khai **virtual threads trên Windows x86-32** từng phải dùng đường thay thế dựa trên **kernel threads**, không đem lại lợi ích mong đợi của Loom.
4. Việc bỏ nhánh code ít dùng giúp **đơn giản hóa maintenance và release engineering**, tránh kéo dài các fallbacks phức tạp.
5. Hệ sinh thái **Windows OS và phần cứng 64-bit** đã trở thành lựa chọn chính cho JDK mới.

**Không phải mục tiêu của JEP 479** là làm mọi chương trình Java chạy nhanh hơn một tỷ lệ xác định, thay đổi class-file format hay xóa các API Java. Một lượng code native và build test được giảm giúp bảo trì JDK dễ hơn; **không phải benchmark throughput cho ứng dụng**.

## 4. Phân biệt CPU, hệ điều hành, JVM và thư viện native

Một quyết định di trú đúng cần nhận diện **bốn tầng** chứ không chỉ nhìn chữ “Windows”:

| Tầng | Ví dụ 32-bit | Ví dụ 64-bit | Tại sao phải biết? |
| --- | --- | --- | --- |
| **CPU architecture/capability** | CPU chỉ hỗ trợ IA-32 | CPU x86-64 (AMD64), ARM64 | Quyết định instruction set có thể chạy |
| **OS installation** | Windows x86 32-bit | Windows x64 hoặc ARM64 | Quyết định process architecture được hỗ trợ |
| **Java runtime binary** | `java.exe` x86 32-bit từ JDK cũ | `java.exe` x64 hoặc ARM64 từ JDK được hỗ trợ | Quyết định JVM, address space, native ABI |
| **JNI/JNA/FFM native binaries** | `native.dll` x86 32-bit | `native.dll` x64 hoặc ARM64 | Phải tương thích **process JVM thực sự load** |

### Trường hợp dễ nhầm

- **CPU x86-64 + Windows 32-bit**: CPU có 64-bit **không đủ**; OS 32-bit **không chạy một JDK Windows x64** theo cách bình thường. Cần nâng OS lên bản 64-bit tương thích hoặc chuyển máy.
- **Windows x64 + ứng dụng legacy EXE x86**: OS có thể chạy EXE 32-bit, nhưng nếu EXE muốn **load JVM 64-bit vào cùng process** thì không được. Nếu EXE chỉ **spawn `java.exe` thành process riêng**, có thể dùng JDK x64 rồi giao tiếp bằng IPC/network.
- **Windows x64 + JDK x64 + JNI DLL x86**: tải DLL trong JVM sẽ **thất bại**. Phải tìm/built DLL 64-bit phù hợp.
- **Windows ARM64 + JDK ARM64**: cần đúng runtime ARM64 và các native modules/installer tương ứng; không suy mọi binary x64 có thể thay thế ARM64 mà không kiểm thử vendor/OS.
- **Mã Java không có native code**: thường dễ di trú vì Java bytecode không ràng buộc PE architecture, nhưng vẫn phải đáp ứng **JDK release compatibility, modules/APIs và behavior changes**.

```mermaid
flowchart TD
    A["Ứng dụng Java hiện chạy 32-bit?"] --> B{"OS đích hỗ trợ JVM 64-bit?"}
    B -->|Không| C["Nâng OS/hardware hoặc chuyển workload"]
    B -->|Có| D["Chọn đúng JDK Windows x64/ARM64"]
    D --> E{"Có JNI/JNA/native libs hoặc launcher riêng?"}
    E -->|Không| F["Chạy bytecode với runtime mới và test"]
    E -->|Có| G["Kiểm kê và thay native binary đúng ABI"]
    G --> H["Kiểm tra installer/jpackage/jlink"]
    H --> F
    F --> I["CI, regression, performance, security"]
```

## 5. Điều **không** bị JEP 479 loại bỏ

**Không loại bỏ:**

- **Java SE language**, các kiểu `int`/`long`, memory model hay JVM bytecode.
- **Khả năng biên dịch ứng dụng Java cho Windows x64**, Linux x64, macOS và các target còn được vendor hỗ trợ.
- Khả năng một số Windows 64-bit chạy **phần mềm x86 32-bit** dưới cơ chế tương thích OS.
- Các **cổng 32-bit khác** chỉ vì cùng số “32” — ví dụ ARM 32-bit là kiến trúc khác, phải kiểm tra riêng.
- Hệ thống đã có **Java 8/11/17/21 runtime cũ** tại chỗ, xét về khả năng vật lý file vẫn tồn tại. Tuy nhiên runtime cũ có thể đã quá hạn hỗ trợ/không có vá lỗi nếu dùng bản không còn bảo trì.

**Có loại bỏ/không còn được đảm bảo:**

- Build một **Windows x86 32-bit OpenJDK 24** bằng cách dùng code/upstream build system chính thức.
- Áp dụng nguyên xi hướng dẫn build JDK **Windows x86 32-bit của JDK 21–23** cho JDK 24+.
- Hy vọng `--enable-deprecated-ports=yes` hoặc `--with-target-bits=32` **tái tạo source port đã bị xóa**.
- Xem một gói **community/vendor fork Windows 32-bit** nếu có như đường nâng cấp mặc định có cùng bảo hành với JDK 64-bit.

## 6. Java bytecode “write once” và giới hạn của binary compatibility

Java source như:

```java
public final class Greeting {
    public static void main(String[] args) {
        System.out.println("Hello from Java");
    }
}
```

có thể **biên dịch và chạy trên nhiều kiến trúc** nếu chọn đúng Java runtime. Nhưng hãy phân biệt:

- **Bytecode compatibility**: class file từ phiên bản Java mới hơn thường **không chạy trên runtime cũ** vì `class file major version` vượt mức hỗ trợ.
- **Native binary compatibility**: DLL/EXE/JVM image được biên dịch theo **CPU architecture + OS ABI** cụ thể.
- **API compatibility**: gọi API chỉ có từ JDK mới không thể khôi phục bằng `--release` hay copy DLL.
- **Behavior compatibility**: charset, locale, security providers, container ergonomics và module policy có thể thay đổi qua các JDK.

Ví dụ, trên **JDK 25**:

```sh
# Source không dùng API mới vẫn có thể target Java 17:
javac --release 17 Greeting.java
java Greeting
```

`--release 17` kiểm soát **ngôn ngữ/API/class-file target** khi biên dịch. Nó **không tạo JVM Windows 32-bit** và **không biến DLL x86 thành x64**. Để chạy class Java 17 trên JDK mới vẫn cần JVM binary đúng platform.

### Tại sao phải test lại dù chỉ có Java thuần?

- Một số dependencies có mã native ẩn bên trong (compression, crypto provider, database drivers, GUI).
- Runtime mới có thể bỏ APIs hoặc thay đổi defaults.
- Deployment scripts có thể hardcode `Program Files (x86)`, tên `jre` cũ hoặc launcher path.
- Kích thước pointer, memory footprint và GC ergonomics của JVM 64-bit **không đồng nhất** JVM 32-bit.
- Mã Java tự dùng `sun.misc.Unsafe`/reflection tới native address/offset có thể đã mang giả định không tương thích.

## 7. Chẩn đoán Windows: kiểm tra OS, JVM, đường dẫn và DLL

Khi di trú, **không kiểm tra chỉ bằng tên thiết bị**. Một máy có CPU 64-bit vẫn có thể đã cài OS 32-bit, hoặc `PATH` có thể đang trỏ sang một JVM cũ khác với JVM mà service thực sự dùng.

### 7.1. PowerShell trên Windows

```powershell
# Bản Windows đang chạy và OS architecture:
Get-CimInstance Win32_OperatingSystem |
    Select-Object Caption, Version, OSArchitecture

# Bản java.exe mà shell sẽ tìm qua PATH:
Get-Command java | Select-Object Source

# Nếu có nhiều java.exe trên PATH:
where.exe java

# Version và VM architecture có trong output của JVM:
java --version
java -XshowSettings:properties -version

# Với đúng JDK mà dịch vụ đã cấu hình qua JAVA_HOME:
& "$env:JAVA_HOME\bin\java.exe" --version
& "$env:JAVA_HOME\bin\java.exe" -XshowSettings:properties -version
```

Trong phần properties có thể quan sát:

```text
os.name = Windows ...
os.arch = amd64
java.home = ...
java.vm.name = ... 64-Bit Server VM
```

Đó là **kết quả minh họa** cho JVM x64, không phải output của mọi JDK. Trên các bản dựng khác, các tên như `x86_64`, `aarch64` hoặc `arm64` có thể xuất hiện. Luôn đọc thông báo của **binary JVM thực sự dùng**.

**Không lấy riêng `$env:PROCESSOR_ARCHITECTURE` làm sự thật tuyệt đối.** Nếu PowerShell là tiến trình 32-bit đang chạy dưới WOW64, biến này có thể mô tả kiến trúc của **process shell**, không phải kiến trúc tối đa của OS/CPU hay của JVM khác.

### 7.2. Command Prompt

```bat
where java
java --version
java -XshowSettings:properties -version

rem Nếu JAVA_HOME đã trỏ đến JDK đích:
"%JAVA_HOME%\bin\java.exe" --version
```

Những lệnh trên giúp phát hiện trường hợp máy cài cả **old 32-bit Java** và **new x64 JDK**, nhưng `PATH` hoặc service wrapper vẫn chọn JVM cũ.

### 7.3. Kiểm tra file PE/DLL khi có Visual Studio Build Tools

Trong **Developer Command Prompt** có lệnh `dumpbin`:

```bat
dumpbin /headers "%JAVA_HOME%\bin\java.exe" | findstr /I "machine"
dumpbin /headers "C:\app\native\bridge.dll" | findstr /I "machine"
```

Một số giá trị machine thường gặp:

| PE machine | Ý nghĩa thường gặp |
| --- | --- |
| `14C` hoặc `x86` | Windows 32-bit x86 |
| `8664` hoặc `x64` | Windows x86-64/AMD64 |
| `AA64` hoặc `ARM64` | Windows ARM64 |

**Công cụ `dumpbin` không được cài cùng JDK**; nó thuộc Visual Studio/Build Tools. Không yêu cầu pipeline Java bất kỳ đều phải có sẵn công cụ này. Có thể dùng PE-inspection tool đáng tin cậy tương đương.

**Cần kiểm tra toàn bộ chuỗi phụ thuộc native**: một DLL x64 có thể load thất bại nếu nó tiếp tục phụ thuộc một DLL chưa có đúng ABI, path hoặc version.

## 8. Ví dụ Java 24: báo cáo platform từ đúng JVM đang chạy

Không cần dùng thư viện native để **khảo sát** các thuộc tính của JVM. Tạo file **`RuntimePlatformReport.java`**:

```java
public final class RuntimePlatformReport {
    private static void print(String label, String property) {
        String value = System.getProperty(property, "(không công bố)");
        System.out.printf("%-24s: %s%n", label, value);
    }

    public static void main(String[] args) {
        print("Java version", "java.version");
        print("Java vendor", "java.vendor");
        print("Java VM name", "java.vm.name");
        print("Java home", "java.home");
        print("OS name", "os.name");
        print("OS version", "os.version");
        print("JVM architecture", "os.arch");

        // HotSpot thường có thuộc tính này; không thuộc Java SE API contract.
        print("VM data model", "sun.arch.data.model");

        long pid = ProcessHandle.current().pid();
        System.out.println("Current PID              : " + pid);
        System.out.println("Java int bytes           : " + Integer.BYTES);
        System.out.println("Java long bytes          : " + Long.BYTES);
    }
}
```

Biên dịch và chạy bằng **JDK 24**:

```powershell
& "$env:JAVA_HOME\bin\javac.exe" --release 24 RuntimePlatformReport.java
& "$env:JAVA_HOME\bin\java.exe" RuntimePlatformReport
```

**Kết quả cần diễn giải:**

- `os.arch` thường mô tả **kiến trúc mà JVM binary dùng**, không phải bằng chứng các JNI DLL đã đúng kiến trúc.
- `sun.arch.data.model` có thể là `32` hoặc `64` với một số HotSpot builds, nhưng là **thuộc tính implementation-specific**, không được bảo đảm trên mọi VM.
- `Integer.BYTES == 4` và `Long.BYTES == 8` **ở cả JVM 32-bit lẫn 64-bit**: đây là kích thước kiểu Java, **không phải** kích thước native pointer.
- Nếu `java.home` và đường dẫn service không khớp kỳ vọng, sửa **launcher/JAVA_HOME/PATH** trước khi điều tra sâu.
- Không dùng kết quả Java report để thay thế việc xác nhận **OS architecture**, **PE machine của JNI DLL** và hệ thống quản lý phiên bản JDK.

### Tại sao code không ném lỗi ngay khi thấy `os.arch = x86`?

Một chương trình có thể chạy trên **runtime cũ** hoặc bản build riêng. Việc in report là **chẩn đoán**, không tuyên bố “mọi JVM x86 đang chạy đều đã bị JEP 479 chặn”. Bài chỉ khẳng định **OpenJDK 24 không có Windows x86-32 upstream port**, còn các tình huống legacy cần inventory.

## 9. Thách thức lớn nhất khi chuyển 32 → 64-bit: JNI, JNA, FFM và launcher native

Đối với mã Java thuần, phần lớn bytecode có thể độc lập với ISA của CPU. Nhưng khi JVM nạp mã máy qua **JNI**, **JNA**, một native agent, database client DLL hoặc thư viện khác, **kiến trúc binary phải tương thích với process JVM**.

### 9.1. Không thể nạp DLL x86 vào JVM x64

Một chương trình Java:

```java
public final class LegacyBridge {
    static {
        System.loadLibrary("legacybridge");
    }

    public static native int compute(int input);

    public static void main(String[] args) {
        System.out.println(compute(123));
    }
}
```

Khi chạy bằng **JDK x64**, JVM sẽ tìm và nạp **`legacybridge.dll` tương ứng x64**. Nếu thư viện chỉ tồn tại dưới dạng x86 32-bit, có thể gặp `UnsatisfiedLinkError`, thông báo từ Windows loader hoặc lỗi do DLL dependency chưa đủ. **Không thể sửa lỗi khác kiến trúc bằng `--enable-preview` hoặc tăng heap**.

### 9.2. Quy trình xử lý DLL cũ

1. Tìm tất cả DLL/JNI agents đang được nạp, bao gồm cả thư viện native nằm trong JAR.
2. Xác định **source/build system** và license của DLL.
3. Tạo **bản x64** (hoặc ARM64 nếu runtime đích là ARM64), đúng công cụ và calling convention.
4. Kiểm tra mọi DLL phụ thuộc cũng có **architecture và runtime redistributables tương thích**.
5. Nếu sử dụng `java.library.path` hoặc `System.load(...)`, cập nhật đúng thư mục/đường dẫn cho bản 64-bit.
6. Thử load và gọi hàm qua **integration tests**, không chỉ thấy file tồn tại.
7. Chạy **error paths**, multi-thread tests và memory-leak tests trên kiến trúc đích.

### 9.3. Kiểm tra kiểu C/C++ khi tăng pointer width

Mã native dùng `jint` để cất một địa chỉ, hoặc ép `void*` sang `int`, có thể hoạt động ngẫu nhiên ở 32-bit và bị **cắt mất bits** khi chuyển sang 64-bit.

| Thành phần | Trên Java | Trên code native |
| --- | --- | --- |
| `int`/`jint` | **32-bit** | Giữ 32-bit, không là container cho pointer |
| `long`/`jlong` | **64-bit** | Có thể lưu ID kiểu số, nhưng vẫn cần contract rõ |
| `void*`, `uintptr_t` | Không phải Java primitive | Pointer-width phụ thuộc ABI |
| `size_t`, `ptrdiff_t` | Không có bản tương ứng trực tiếp 1:1 | Độ rộng thay đổi theo process architecture |
| C struct alignment/padding | Có thể ẩn sau JNI/FFM | Phải cập nhật layout đúng ABI x64/ARM64 |
| C calling convention | Không nằm trong Java source | Phụ thuộc OS/CPU/compiler/ABI |

Ví dụ **sai** trong C:

```c
/* Ví dụ antipattern, không sử dụng. */
int handle = (int)native_pointer;
```

Nếu ứng dụng cần đại diện một native handle, hãy dùng **opaque handle abstraction** và cấu trúc quản lý lifetime; nếu chỉ cần FFM memory thì cân nhắc `MemorySegment` thay vì truyền địa chỉ raw qua Java. Không xem việc đổi mọi `int` thành `long` là đủ để sửa toàn bộ ABI — còn alignment, ownership, race và cấu trúc dữ liệu.

### 9.4. FFM API và giới hạn native access

**Foreign Function & Memory API (JEP 454)** đã **final từ JDK 22**, cung cấp `MemorySegment`, `Arena` và các layout rõ ràng thay cho việc tự quản lý vùng nhớ qua địa chỉ raw. Khi thay JNI/Unsafe, FFM có thể hỗ trợ một số hướng di trú phù hợp.

Tuy nhiên:

- FFM **không biến một thư viện native 32-bit thành 64-bit**.
- Khi dùng **native function downcalls** hay các restricted operations, cần theo dõi **chính sách native access của JDK** (JEP 472 trong Java 24 và các bản sau).
- Việc xử lý struct layouts, endianness, alignment, calling convention và resource lifetime **vẫn phải đúng**.
- Không đưa một mã FFM chỉ biên dịch ở JDK mới vào hệ thống Java cũ mà không đổi runtime.

### 9.5. Khi EXE x86 cũ bắt buộc được giữ lại

Nếu legacy EXE **phải chạy x86 32-bit** trên Windows x64, nhưng phần Java cần JDK 25 x64:

- **Không** nhúng JVM x64 vào **cùng process x86**.
- Có thể tách thành **hai processes**: EXE x86 ↔ Java service/JVM x64.
- Giao tiếp qua **HTTP/gRPC, named pipes, sockets, message queue hoặc IPC phù hợp**.
- Tự thiết kế authentication, timeouts, retry, message schema, error handling và bảo mật trên kênh.
- Nếu ứng dụng cũ đang chạy **Windows 32-bit OS**, trước tiên phải nâng OS/hardware hoặc chuyển service đến một máy Windows x64.

**Đây là phương án kiến trúc**, không phải một JVM flag. Phù hợp khi vendor độc quyền không còn cung cấp DLL x64 nhưng chức năng có thể được cô lập thành service riêng.

## 10. Build OpenJDK: vì sao các tùy chọn “cứu port 32-bit” là hướng dẫn cũ

Ở **JDK 21** khi Windows x86-32 mới bị **deprecated for removal**, bộ công cụ cấu hình build đã có cơ chế báo lỗi cảnh báo và tùy chọn **`--enable-deprecated-ports=yes`** để tiếp tục build port đó **trong phạm vi JDK còn chứa mã nguồn của port**.

Các trang build xưa cũng có thể chứa:

```sh
# CHỈ LÀ VÍ DỤ LỊCH SỬ - KHÔNG DÙNG ĐỂ BUILD JDK 24 WINDOWS x86-32
bash configure --enable-deprecated-ports=yes
bash configure --with-target-bits=32
```

**Trên OpenJDK 24+**, JEP 479 **đã xóa mã và hỗ trợ build Windows x86-32**. Vì vậy:

- `--enable-deprecated-ports=yes` **không thể phục hồi mã nguồn đã bị xóa**.
- `--with-target-bits=32` trong tài liệu build cũ **không tạo lại Windows x86-32 JDK** cho nhánh đã remove.
- Biên dịch bằng Microsoft Visual C++ x86 tools **không tự làm được một JVM 32-bit** nếu các phần platform-specific của HotSpot không tồn tại.
- Tự backport một port từ nhánh cũ là dự án fork có chi phí bảo trì/security testing rất lớn, **không phải cách nâng cấp đáng khuyến nghị**.

### Phân biệt tên macro `WIN32` với kiến trúc

Trong lập trình C/C++ trên Windows, `_WIN32` có thể được định nghĩa **cả khi biên dịch ứng dụng Windows 64-bit**. Tên macro này **không chứng minh output là 32-bit**.

Dùng thông tin target compiler/PE headers hoặc macro phù hợp như `_WIN64` khi thực sự cần phân biệt kiến trúc. Tránh logic di trú kiểu “cứ xóa mọi dòng có `WIN32` trong native code” — nhiều lời gọi Win32 API vẫn được Windows x64 hỗ trợ.

## 11. `jlink` và `jpackage`: runtime và installer phải đúng kiến trúc

Các công cụ đóng gói Java chỉ tạo đầu ra theo **JDK/target modules tương thích**, không tự chuyển một JDK Windows x64 thành runtime Windows x86-32.

### `jlink` trên Windows x64

Nếu dùng JDK x64 có `jlink`:

```powershell
# Dùng đúng binary trong JAVA_HOME.
& "$env:JAVA_HOME\bin\jlink.exe" `
    --add-modules java.base,java.logging `
    --output .\runtime-x64

& ".\runtime-x64\bin\java.exe" --version
& ".\runtime-x64\bin\java.exe" --list-modules
```

Output là runtime image dựa trên **Windows x64 JDK đang sử dụng**, với module graph đã chọn. Nó **không phải Windows x86-32 image**, dù thư mục có thể đặt tên tùy ý.

**Quan hệ với JEP 493:** Java 24 có **Linking Run-Time Images without JMODs (JEP 493)**, cho phép một số bản phân phối JDK được xây dựng theo chế độ linkable runtime. Nhưng JEP 493 **không phục hồi port Windows 32-bit** đã bị JEP 479 xóa. Có module sources hay không và CPU ABI được hỗ trợ là **hai vấn đề độc lập**.

### `jpackage` trên Windows x64

Với `app.jar` có entrypoint hợp lệ trong thư mục `dist`, và runtime image đã được tạo thành công:

```powershell
& "$env:JAVA_HOME\bin\jpackage.exe" `
    --type app-image `
    --name Demo64 `
    --input .\dist `
    --main-jar app.jar `
    --runtime-image .\runtime-x64 `
    --dest .\out
```

Đây là **mẫu command**, không phải build đã chạy trong bài. Application image/launcher sẽ phụ thuộc kiến trúc của runtime đi kèm. Nếu tạo installer `--type exe` hoặc `--type msi` thì còn cần toolchain installer Windows tương ứng; kiểm tra tài liệu của JDK và WiX được hỗ trợ trước khi dùng.

**Các bẫy thường gặp:**

- Installer x86 cũ hardcode `C:\Program Files (x86)\Java\...`.
- Service wrapper hoặc launcher tự tạo chỉ biết tìm JVM DLL 32-bit.
- JNI DLL được chép vào installer mà không phân loại x64/x86.
- Khởi động bằng `java.exe` trong `PATH` thay vì đúng runtime image đóng gói.
- Trong CI, build thành công nhưng artifact được kiểm thử trên JVM khác với runtime thực sự phân phối.
- `jpackage` đóng gói đúng 64-bit runtime nhưng ứng dụng gọi một `.exe` native phụ trợ chỉ hỗ trợ 32-bit hoặc có requirements riêng.

**Kiểm tra đầu ra thật** bằng cách chạy `bin\java.exe --version`, kiểm tra PE machine và thực thi các đường nghiệp vụ có native calls.

## 12. Tình huống quyết định di trú

| Tình huống hiện tại | Hướng xử lý ưu tiên | Giới hạn phải nêu rõ |
| --- | --- | --- |
| Ứng dụng Java thuần, máy Windows x64 | Chọn JDK x64 còn bảo trì; kiểm thử và đóng gói lại | Xem API/module changes giữa phiên bản Java |
| Windows x64 nhưng service vô tình gọi JRE 32-bit cũ | Sửa `JAVA_HOME`, launcher, service config và `PATH` | Đảm bảo đúng JDK mỗi môi trường |
| Windows 32-bit OS trên CPU x64 | Nâng OS thành 64-bit nếu hardware/license đáp ứng, hoặc chuyển service | Không thể chỉ cài x64 JDK lên OS x86 32-bit |
| Máy CPU **chỉ** hỗ trợ 32-bit x86 | Di dời workload đến máy 64-bit hoặc thiết kế lại hệ thống | OpenJDK upstream 25+ không có optimized x86-32 port; Zero không phải drop-in |
| JVM x64 nhưng DLL/JNI x86 | Xây/tải bản DLL x64 cùng phụ thuộc | Không thể nạp x86 DLL vào JVM x64 |
| Ứng dụng launcher viết C++ x86 và nhúng JVM | Nâng/rebuild launcher x64 hoặc tách Java thành process/service riêng | Không trộn hai process architectures trong cùng address space |
| Ứng dụng có JAR cùng native library tùy platform | Dùng artifact classifiers/packaging theo OS + arch; test cả load path | Không đóng gói nhầm DLL x86 |
| Build JDK từ source để tạo Windows x86-32 | Chuyển mục tiêu build sang x64/ARM64 được hỗ trợ | Cờ deprecated port của JDK 21 không giúp với JDK 24+ |
| Dùng JDK 21 x86-32 còn chạy | Lập kế hoạch di trú sớm tới target hỗ trợ | Không mặc định mọi binary JDK 21 x86-32 vẫn còn bản vá |
| Chạy Linux x86-32 | Xem JEP 501 (deprecated ở JDK 24), JEP 503 (removed ở JDK 25); ưu tiên x86-64 | Chỉ dùng Zero trong trường hợp có bản build và chính sách hỗ trợ rõ |

## 13. Lộ trình nâng cấp ứng dụng phụ thuộc Windows 32-bit

```mermaid
flowchart TD
    A["Inventory: OS + CPU + JVM + native libs + launcher"] --> B["Phân loại Java thuần / có native"]
    B --> C["Chọn OS và JDK 64-bit còn hỗ trợ"]
    C --> D["Nâng/rebuild DLLs, drivers, launcher x64"]
    D --> E["javac --release, jdeps, cập nhật dependencies"]
    E --> F["jlink / jpackage theo kiến trúc đích"]
    F --> G["Smoke test đúng runtime artifact"]
    G --> H["Functional + concurrency + load + security tests"]
    H --> I{"Đạt yêu cầu?"}
    I -->|Có| J["Canary rollout + provenance/SBOM + monitoring"]
    I -->|Không| K["Sửa lỗi và chạy lại tests"]
    K --> D
```

### Bước 1 — Inventory đầy đủ

Thu thập:

- OS edition/version và **OSArchitecture**.
- CPU hardware và **khả năng chạy 64-bit**.
- `JAVA_HOME`, `PATH`, bản `java.exe`/`javac.exe`/service wrapper thực sự dùng.
- Dependency JAR, class-file target, plugin builds, GUI/framework.
- Native DLLs, JNI, JNA, FFM, database clients, hardware vendor SDKs, Java agents.
- Môi trường CI/CD và công cụ tạo package `jlink`/`jpackage`.
- Network protocol hoặc IPC giữa thành phần 32-bit và 64-bit (nếu cần tách process).
- Chính sách cập nhật JDK/vendor và yêu cầu lưu giữ cấu hình legacy.

**Đừng kết luận ứng dụng “pure Java” chỉ vì mã nguồn chính không viết C**: nhiều thư viện JNI được ship kèm JAR và chỉ giải nén DLL khi code path được gọi.

### Bước 2 — Chọn target kiến trúc và JDK

Trên Windows x64, chọn một **JDK distribution x64 có hỗ trợ và nhận bản vá**; trên Windows ARM64, chọn một runtime phù hợp và có chứng nhận của vendor cho môi trường đó. Mục tiêu phải tương thích với CPU, OS, container và native dependencies.

**Không giữ JDK 24 non-LTS như lựa chọn production mặc định** chỉ vì đó là bản đầu tiên có JEP 479. JDK 25 LTS hoặc bản được vendor cập nhật sau đó đã mang cùng trạng thái loại bỏ port Windows x86-32.

### Bước 3 — Kiểm tra Java code và dependency

- Biên dịch source với target phù hợp (ví dụ `--release 17` nếu cần tương thích Java 17 runtime).
- Chạy `jdeps` kiểm tra các module phụ thuộc.
- Kiểm tra các thay đổi riêng của JDK đích như encapsulation, security defaults và APIs đã removed.
- Dùng `jdeps --jdk-internals` tìm thư viện đang phụ thuộc internal APIs.
- Với Unsafe/native offsets, xem hướng thay sang VarHandle hoặc FFM nếu phù hợp.
- Rà JNI signatures và data structures có pointer width khác nhau.

Ví dụ thăm dò dependency:

```powershell
& "$env:JAVA_HOME\bin\jdeps.exe" --print-module-deps .\app.jar
& "$env:JAVA_HOME\bin\jdeps.exe" --jdk-internals .\app.jar
```

`jdeps` chỉ thấy phần có thể phân tích **tĩnh**; không tìm hết reflection, dynamic classloading hoặc các native dependencies do code lúc chạy mới nạp.

### Bước 4 — Gói đúng runtime

- `jlink`: chọn module graph đủ cho ứng dụng và runtime image đúng OS/arch.
- `jpackage`: tạo application image/installer với runtime và launcher đúng.
- Kiểm tra DLLs, JDK toolchain, service wrapper, environment variables và file paths.
- Ghi lại **vendor/patch, checksum và module graph** để tạo artifact tái lập.

### Bước 5 — Chạy trên môi trường đích

Kiểm thử bằng **đúng artifact cuối cùng**, không chỉ `java -cp app.jar` trên máy developer.

- Startup/shutdown, logging, TLS, network và DB connections.
- GUI/printing/USB/hardware integration nếu ứng dụng desktop.
- JNI/JNA/FFM: tải library, gọi hàm, exception/cleanup paths.
- Workload, memory, CPU, p95/p99 latency và GC behavior.
- Restart/recovery, Windows service permissions và security policies.
- Installer upgrade/rollback, native architecture và backward compatibility của dữ liệu.

### Bước 6 — Chuyển tiếp an toàn và cập nhật

- Canary hoặc staged deployment nếu đủ môi trường.
- Duy trì rollback tới **artifact được hỗ trợ** với chính sách bảo mật rõ, không biến 32-bit runtime hết vòng đời thành fallback vĩnh viễn.
- Theo dõi JDK security patches và **rebuild custom runtime image** khi dùng `jlink`.
- Ghi lại quyết định ABI/architecture để tránh regression khi nâng lại dependencies.

## 14. Lỗi thường gặp và nguyên nhân thật

| Triệu chứng | Lớp vấn đề có thể xảy ra | Hành động |
| --- | --- | --- |
| Không tìm thấy JDK 24 cho Windows x86 32-bit | **JEP 479 đã xóa upstream port** | Chọn Windows/JDK 64-bit, không tìm flag để bật lại |
| `bash configure` báo lỗi với target Windows x86-32 | Build target bị xóa từ JDK 24 | Đổi kiến trúc đích, không dùng `--enable-deprecated-ports=yes` |
| JVM x64 không chạy trên Windows x86 OS | Hệ điều hành không chạy được chương trình x64 | Nâng OS/hardware hoặc di chuyển service |
| `java --version` hiện JVM 32-bit dù máy có x64 | `PATH`, service wrapper hoặc `JAVA_HOME` còn trỏ tới runtime cũ | Kiểm tra đường dẫn và cấu hình cuối |
| `UnsatisfiedLinkError` khi load `.dll` | DLL sai PE machine, thiếu transitive DLL hoặc sai search path | Kiểm tra kiến trúc và dependencies của native library |
| EXE x86 không thể nhúng JVM x64 | Hai bitness không thể chia sẻ cùng process address space | Nâng/rebuild launcher hoặc tách service/IPC |
| `UnsupportedClassVersionError` | Java class file được biên dịch cho runtime **mới hơn JVM hiện tại** | Dùng runtime đúng phiên bản hoặc biên dịch với `--release` phù hợp |
| `NoSuchMethodError`/`NoClassDefFoundError` khi nâng JDK | API/bytecode/module/library không tương thích | Kiểm tra migration guide và dependencies; không đổ mặc định cho JEP 479 |
| JNI xử lý sai dữ liệu khi chuyển x64 | Cắt native pointer, layout/padding, calling convention, race | Kiểm toán mã C/C++, test với x64 compiler và công cụ chẩn đoán native |
| `jlink` chạy nhưng installer vẫn dùng JRE x86 cũ | Launcher hoặc installer không dùng runtime image vừa tạo | Kiểm tra artifact đầu ra, environment và cách khởi động |
| Startup thành công nhưng API p99 tăng | GC/heap ergonomics, memory footprint, JIT và tải thay đổi | Benchmark trên cùng hardware và workload, thu thập CPU/heap/GC |
| Package Windows x64 chạy trên dev nhưng thất bại ở server | OS version, DLL runtime, service permissions hoặc native dependencies | Chạy smoke/integration tests trên OS đích |

**Không coi `NoSuchMethodError` là bằng chứng “port bị xóa”.** JEP 479 là thay đổi **khả năng build/run trên một OS/CPU target**; còn `NoSuchMethodError` liên quan **binary/API linkage** trong runtime đã khởi động được.

### Native DLL 32-bit trên JVM 64-bit: vì sao flag không giúp?

`java.library.path` chỉ hướng dẫn **đường tìm thư viện**; nó không chuyển đổi PE machine. `--add-opens` chỉ liên quan quyền deep reflection của Java modules. `--enable-native-access` liên quan phép truy cập native bị hạn chế. **Không flag nào thay thế được việc có đúng bản DLL x64 hoặc ARM64**.

## 15. Ma trận kiểm thử để đóng dự án di trú

| Kiểm thử | Môi trường | Tiêu chí đạt |
| --- | --- | --- |
| Xác nhận OS architecture | Windows đích qua CIM/OS inventory | OS đủ khả năng chạy JDK 64-bit |
| Xác nhận CPU/ISA | Hardware đích | Đúng CPU architecture cho JDK đã chọn |
| Xác nhận JVM đang chạy | `java --version` + `os.arch` + đường dẫn | Đúng vendor/version/patch và x64/ARM64 |
| Xác nhận PE machine | `java.exe`, launcher, JNI DLLs | Các binary nạp **trong cùng process** có ABI tương thích |
| Compile source | `javac --release` cho bản target | Không dùng nhầm APIs chỉ có ở phiên bản mới |
| Classpath/module graph | `jdeps` và runtime launch | Đủ module/dependency, không lỗi link |
| Native library loading | Các test có gọi JNI/JNA/FFM | Không `UnsatisfiedLinkError`, không crash |
| Native data contract | Truyền structs, pointers/handles, buffers | Không truncation/overflow, alignment đúng |
| Native failure paths | Lỗi I/O, timeout, resource cleanup | Không memory leak hay use-after-free |
| Multi-threaded access | Thử đồng thời trên ABI mới | Atomicity, visibility và lifecycle đúng |
| Java heap & GC | Cùng input, heap policy | Footprint/throughput/p99 phù hợp SLO |
| `jlink` runtime image | Chạy `bin\java.exe` từ output | Image đúng OS/arch, module graph đủ |
| `jpackage` app image | Cài/chạy đúng artifact | Launcher dùng đúng runtime bundled |
| Service startup | Windows Service/task scheduler nếu có | Không bị ảnh hưởng bởi PATH/permissions |
| Windows x64 + legacy EXE x86 | Nếu giữ thành phần 32-bit riêng | Giao tiếp IPC hoạt động, không nạp JVM x64 in-process |
| CI/CD release | Windows x64 runner, package checksum/SBOM | Artifact tái lập, có provenance |
| OS/arch khác (nếu hỗ trợ) | Windows ARM64 hoặc Linux x64 | Build/test đúng vendor/runtime riêng |
| Security update | Từ JDK đã vá | Rebuild và smoke/load tests đều đạt |

**Không chỉ chạy một unit test Java thuần rồi xác nhận thành công nếu ứng dụng có native code.** Các lỗi ABI thường chỉ xuất hiện ở hardware/OS thực hoặc ở đường code được kích hoạt hiếm.

### Các metric nên giữ làm baseline

- JVM version/vendor/patch, OS version và process architecture.
- Startup time và thời gian phục hồi service.
- Peak RSS, Java heap committed/used và native memory footprint.
- CPU, throughput và p95/p99 latency với workload đại diện.
- GC pauses và allocation stalls (nếu có).
- Số native library load failures hoặc lỗi từ Windows loader.
- Dung lượng runtime image, installer và các native dependencies.

**Không mặc định JVM 64-bit nhanh hơn 32-bit ở mọi workload**: 64-bit có address space lớn hơn, có thể dùng ISA/registers khác, nhưng pointer width, compressed references và GC/JIT ergonomics cũng ảnh hưởng. Cần benchmark từng hệ thống.

## 16. Phân biệt các thay đổi Java 24 có tên dễ nhầm

| Tính năng/JEP | Đối tượng | Có liên quan tới JEP 479 như thế nào? |
| --- | --- | --- |
| **JEP 479 — Remove Windows 32-bit x86 Port** | **Build/source/HotSpot port** cho Windows x86-32 | Chủ đề chính, đã removed từ JDK 24 |
| **JEP 501 — Deprecate 32-bit x86 Port** | 32-bit x86 port còn lại (Linux) | JDK 24 **mới deprecated**, chưa xóa Linux port ở bản này |
| **JEP 503 — Remove 32-bit x86 Port** | Linux x86-32 optimized port | Bước **removed từ JDK 25** |
| **JEP 493 — Link Runtime Images without JMODs** | Thay cách `jlink` lấy module JDK từ runtime image | **Không tạo lại** target Windows x86-32 |
| **JEP 484 — Class-File API** | Đọc/sinh/biến đổi class files | Final Java 24; bytecode không đồng nghĩa native DLL |
| **JEP 491 — Synchronize Virtual Threads without Pinning** | Scheduler/carrier của virtual threads trên JVM | Cải tiến JVM khác; Windows x86-32 từng là gánh nặng triển khai Loom |
| **JEP 475 — Late Barrier Expansion for G1** | C2 JIT/compiler và GC barriers | Không thể dùng để “cứu” port x86-32 đã bị xóa |
| **JEP 454 — FFM API (JDK 22)** | API Java chuẩn cho native memory/function access | Hữu ích khi di trú mã native/Unsafe, **không chuyển DLL 32 → 64-bit** |

**Thông điệp cho module Java 24:** cần phân biệt một **API final** (ví dụ Class-File API), một **feature phụ thuộc JDK/runtime** (ví dụ AOT), một **thay đổi HotSpot** (G1/Loom) và một **port đã bị xóa khỏi source/build** (JEP 479). Không phải thay đổi Java nào cũng có một cờ để bật hay một câu lệnh `javac` có thể sửa.

## 17. Những nhận định sai thường gặp

| Nhận định | Kết luận chính xác |
| --- | --- |
| “Java 24 không chạy trên Windows nữa.” | **Sai**: Windows **64-bit** vẫn là target chính |
| “Java 24 xóa mọi kiểu `int` 32-bit.” | **Sai**: `int` trong Java vẫn là kiểu 32-bit |
| “JEP 479 xóa Linux x86-32 cùng lúc trong JDK 24.” | **Sai**: JEP 501 mới deprecate; JEP 503 xóa trong JDK 25 |
| “Java JAR luôn chạy ở mọi nơi mà không cần kiểm thử.” | **Sai**: còn Java version, APIs, JNI và target runtime |
| “CPU 64-bit thì cài JDK x64 trên Windows 32-bit được.” | **Sai**: cần OS có khả năng chạy process 64-bit |
| “Windows x64 có WOW64, vậy có JDK 24 x86-32.” | **Sai**: OS emulation không khôi phục JDK port đã removed |
| “DLL x86 có thể nạp vào JVM x64 nhờ `java.library.path`.” | **Sai**: phải đúng PE machine/ABI |
| “`javac --release 17` tạo Windows x86 32-bit Java binary.” | **Sai**: chỉ điều chỉnh class-file/API target |
| “`--enable-deprecated-ports=yes` sửa được JDK 24 configure.” | **Sai**: chỉ là workaround cũ khi source port còn tồn tại |
| “`--with-target-bits=32` đủ để tự build Windows 32-bit JDK mới.” | **Sai** với upstream JDK 24+ |
| “Zero là optimized HotSpot x86-32 tương đương.” | **Sai**: Zero có đặc tính khác, không là drop-in production |
| “Tên macro `_WIN32` có nghĩa binary chỉ là 32-bit.” | **Sai**: macro có thể tồn tại trong build Windows x64 |
| “Ứng dụng Java thuần không bị ảnh hưởng gì khi nâng JDK.” | **Không luôn đúng**: cần kiểm tra API/version/dependencies |
| “Đổi JDK là xong, không cần cập nhật service wrapper.” | **Sai** nếu launcher/DLL/installer còn phụ thuộc 32-bit |
| “JEP 479 là preview phải bật `--enable-preview`.” | **Sai**: đây là removal của platform port |

## 18. Câu hỏi ôn tập

**Câu 1: JEP 479 đã remove cái gì ở JDK 24?**

Nó **xóa mã nguồn và hỗ trợ build OpenJDK dành cho Windows 32-bit x86**. Không phải xóa Java language hoặc Windows x64 JDK.

**Câu 2: Windows x86 32-bit bị deprecate từ khi nào?**

Từ **JDK 21 qua JEP 449**; sau đó removed trong JDK 24 qua **JEP 479**.

**Câu 3: Linux x86 32-bit có bị JEP 479 xóa ngay trong JDK 24 không?**

Không. **JEP 501 deprecate trong JDK 24**, sau đó **JEP 503 remove trong JDK 25**.

**Câu 4: Vì sao một Java JAR từng chạy ở Windows 32-bit có thể chạy lại trên JDK 25 Windows x64?**

Vì Java bytecode có tính độc lập kiến trúc, **nếu** version/API/dependencies phù hợp. Các phần native phải được chuyển sang x64 và OS phải chạy được JVM x64.

**Câu 5: Một DLL x86 còn dùng được trong JVM x64 không?**

Không thể **nạp trực tiếp trong cùng process**. Phải có DLL x64/ARM64 tương ứng hoặc tách chức năng thành process riêng với IPC.

**Câu 6: `--enable-deprecated-ports=yes` có phục hồi Windows x86 32-bit port của JDK 24 không?**

Không. Cờ này từng có ý nghĩa lúc **port chỉ deprecated**; **JEP 479 đã xóa implementation**.

**Câu 7: `javac --release 17` có liên quan gì tới x86/x64?**

Không trực tiếp. Nó kiểm soát **Java language/API/class-file target**, không biến JDK/JNI thành 32-bit.

**Câu 8: Nên xác nhận kiến trúc JVM bằng gì?**

Xem `java --version`, `java -XshowSettings:properties -version`, `os.arch`, đường dẫn JVM thực và kiểm tra PE machine của binary native khi cần.

## 19. Checklist quyết định trước khi chuyển production

- [ ] Xác nhận JEP 479 **đã removed Windows x86-32 trong JDK 24**, không gọi đó là preview.
- [ ] Phân biệt JEP 449 (deprecate Windows JDK 21), JEP 501 (deprecate Linux JDK 24) và JEP 503 (remove Linux JDK 25).
- [ ] Không dựa vào các cờ build cũ như `--enable-deprecated-ports=yes` để tạo Windows x86-32 JDK 24+.
- [ ] Xác nhận CPU, Windows OS **và JVM process** đều tương thích với target 64-bit.
- [ ] Kiểm tra `JAVA_HOME`, `PATH`, service wrapper và runtime được bundle trong installer.
- [ ] Biết rõ native libraries, Java agents, driver SDK và architecture của từng DLL.
- [ ] Tất cả DLL nạp vào JVM x64 có **ABI tương thích**, bao gồm transitive dependencies.
- [ ] Đã rà pointer width, `size_t`, struct layout và calling conventions trong JNI/C++.
- [ ] Nếu EXE x86 bắt buộc tồn tại, đã xác định có thể tách process/IPC thay vì nhúng JVM x64.
- [ ] Đã kiểm tra Java version/class-file target và API dependencies bằng `javac --release`/`jdeps` khi phù hợp.
- [ ] Đã dựng runtime image/installer với `jlink`/`jpackage` từ đúng JDK và kiến trúc đích.
- [ ] Đã chạy smoke tests **trên artifact thực tế**, bao gồm các native code paths.
- [ ] Có số liệu throughput, p99, heap và memory footprint để so sánh 32→64-bit.
- [ ] Không xem Zero port là thay thế ngang hiệu năng cho JVM tối ưu trên 32-bit x86.
- [ ] Sử dụng JDK/vendor **còn nhận security patches** và lưu checksum/provenance.
- [ ] Có kế hoạch staged deployment, rollback và re-test sau các lần cập nhật JDK.

**Kết luận:** **JEP 479 loại bỏ một target platform cụ thể khỏi OpenJDK 24: Windows x86 32-bit**, không loại bỏ Java bytecode hay Windows 64-bit. Hướng nâng cấp còn phù hợp hiện nay là **chọn Windows/JDK 64-bit được hỗ trợ, kiểm toán những phụ thuộc native, kiểm thử đúng architecture và đóng gói lại artifact**. Không cố dùng cờ từ quy trình build JDK 21 hoặc giữ JVM 32-bit không còn được vá để né việc di trú.

## Tài liệu tham khảo chính thức

- [JEP 479 — Remove the Windows 32-bit x86 Port](https://openjdk.org/jeps/479) — phạm vi source/build removal ở JDK 24.
- [JEP 449 — Deprecate the Windows 32-bit x86 Port for Removal](https://openjdk.org/jeps/449) — tình trạng deprecated từ JDK 21, những ràng buộc build lịch sử.
- [JEP 501 — Deprecate the 32-bit x86 Port for Removal](https://openjdk.org/jeps/501) — Linux 32-bit x86 port được deprecate trong JDK 24.
- [JEP 503 — Remove the 32-bit x86 Port](https://openjdk.org/jeps/503) — bước xóa 32-bit x86 port còn lại trong JDK 25.
- [Oracle — The Arrival of Java 24](https://blogs.oracle.com/java/the-arrival-of-java-24) — giải thích JEP 479 và 501 trong cùng bản Java 24.
- [Oracle — Java 24 Release Announcement](https://www.oracle.com/news/announcement/oracle-releases-java-24-2025-03-18/) — danh sách các JEP liên quan build/source changes.
- [Oracle Java 24 — Windows Installation](https://docs.oracle.com/en/java/javase/24/install/installation-jdk-microsoft-windows-platforms.html) — hướng dẫn cài JDK cho Windows 64-bit, ví dụ installer x64.
- [Red Hat — Release Notes for Eclipse Temurin 25](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html/release_notes_for_eclipse_temurin_25/openjdk-temurin25-deprecated-unsupported-features) — xác nhận cả Windows và Linux x86-32 source/build ports đã removed, tình trạng Zero port.
- [OpenJDK — JEP 479 Implementation Changeset](https://git.openjdk.org/jdk/commit/79345bbbae2564f9f523859d1227a1784293b20f) — thay đổi code được tích hợp để bỏ port Windows x86-32.
- [OpenJDK JDK 24u — Build Instructions](https://github.com/openjdk/jdk24u/blob/master/doc/building.md) — hướng dẫn build có một số nội dung 32-bit cũ; phải đọc theo trạng thái JEP mới.
- [Oracle — Frequently Asked Questions About the Java HotSpot VM](https://www.oracle.com/java/technologies/hotspotfaq.html) — không thể nạp native code 32-bit trong VM 64-bit; một số câu hỏi có tính lịch sử.
- [Oracle Java 24 — Preparing for Migration](https://docs.oracle.com/en/java/javase/24/migrate/preparing-migration.html) — nâng dependencies, chạy app, `jdeps` và kiểm thử.
- [Oracle Java 24 — jdeps Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jdeps.html) — phân tích module references và internal APIs.
- [Oracle Java 24 — jlink Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jlink.html) — xây custom runtime images.
- [Oracle Java 24 — jpackage Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jpackage.html) — ứng dụng đóng gói với launcher/runtime.
- [JEP 493 — Linking Run-Time Images without JMODs](https://openjdk.org/jeps/493) — khả năng build JDK khác, không phục hồi port x86-32.
- [JEP 454 — Foreign Function & Memory API](https://openjdk.org/jeps/454) — API chuẩn hỗ trợ thay thế các thao tác native memory không an toàn.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — đối chiếu các dòng JDK còn được cập nhật và hỗ trợ.
