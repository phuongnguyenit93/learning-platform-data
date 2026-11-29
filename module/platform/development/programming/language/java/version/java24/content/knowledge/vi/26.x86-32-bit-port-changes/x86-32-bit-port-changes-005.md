# Lập kế hoạch chuyển sang x64 hoặc kiến trúc được bản phân phối JDK hỗ trợ

> **Chương:** Thay đổi nền tảng 32-bit  
> **Module:** `JAVA_VERSION_JAVA24` — tìm hiểu các thay đổi có giá trị của Java 24 khi phát triển trên JDK mới, phân biệt khả năng chuẩn với giới hạn của phiên bản, runtime, hệ điều hành và kiến trúc để lên kế hoạch kiểm thử/nâng cấp.  
> **Cập nhật:** 29/11/2026. **JDK 24** đưa vào [JEP 479](https://openjdk.org/jeps/479), **xóa cổng Windows x86 32-bit**, và [JEP 501](https://openjdk.org/jeps/501), **deprecate cổng x86 32-bit còn lại (Linux) để loại bỏ**. Đây là các mốc lịch sử: **JDK 25 đã triển khai [JEP 503](https://openjdk.org/jeps/503), xóa hẳn cổng HotSpot x86 32-bit và hỗ trợ build tương ứng**. Đến JDK 27, không nên lập kế hoạch triển khai mới dựa trên cổng HotSpot 32-bit đã mất; hãy chuyển sang **x64 (x86-64/AMD64)**, **AArch64/ARM64** hoặc kiến trúc **thực sự được JDK vendor chứng nhận cho hệ điều hành đích**. Đây là yêu cầu phân phối/triển khai, không phải thay đổi cú pháp Java hoặc một tính năng preview.

## 1. Mục tiêu: nâng cả ứng dụng lẫn nền tảng chạy JVM

Một chương trình Java có thể mang bytecode tương đối độc lập CPU, nhưng **Java Virtual Machine là chương trình native**. Muốn chạy được một bản Java hiện hành, phải có JVM build tương ứng với **CPU instruction set, bitness, hệ điều hành, ABI và runtime dependencies**. Nếu vẫn dùng máy/OS/JVM x86 32-bit, chỉ thay `java -version` hoặc `javac --release 27` sẽ **không tạo ra môi trường x64**.

Tình huống thực tế: hệ thống cũ sử dụng Windows 32-bit hoặc Linux `i386/i686`, chạy một ứng dụng Java cùng thư viện JNI và một executable helper. Nhóm muốn nâng tới JDK 25 LTS hoặc JDK 27 để dùng các cải tiến hiện hành. Kế hoạch đúng phải trả lời:

1. CPU hiện tại **có hỗ trợ x86-64** hay chỉ x86 32-bit?
2. OS đang chạy là **64-bit** hay **32-bit**? Có chính sách hỗ trợ từ OS vendor không?
3. Bộ phân phối JDK dự định dùng có **bản build cho đúng tổ hợp OS/CPU**, trong vòng đời hỗ trợ cần thiết không?
4. Code thuần Java có chạy được sau nâng JDK, và có dùng API/flag bị loại bỏ không?
5. Có những **DLL/.so/.dylib, JNI, JNA, FFM, drivers hoặc native agents** nào chỉ có 32-bit?
6. Hệ thống build, test và CI/CD có tạo đúng **artifact/runtime image theo từng kiến trúc** không?
7. Database, file/data formats, message protocol và các client 32-bit còn phải tương tác thế nào?
8. Điều kiện kiểm thử, canary, rollback và hạn chót hỗ trợ các máy x86 32-bit là gì?

Đây là **kế hoạch di trú nền tảng có kiểm chứng**, không chỉ biên dịch lại ứng dụng. Kết luận “Java bytecode portable” là đúng trong phạm vi phù hợp nhưng **không đủ** cho hệ thống có native code hoặc runtime đóng gói kèm.

### 1.1. Phân biệt CPU, hệ điều hành, process và bytecode

| Khái niệm | Ví dụ | Đừng nhầm với |
|---|---|---|
| **CPU architecture** | x86 32-bit, x86-64/AMD64, AArch64/ARM64 | Tên phiên bản Java. |
| **OS bitness / userspace** | Windows x64, Linux x86_64, Linux i686 | Chỉ riêng CPU có hỗ trợ 64-bit. |
| **JVM binary architecture** | `java` executable dạng ELF64/PE64/ARM64 | File `.jar`. |
| **Java bytecode version** | Class file version 65 (Java 21), 68 (Java 24), 69 (Java 25), 71 (Java 27) | X86/ARM machine instructions. |
| **Native dependency ABI** | `foo.dll` x86, `libfoo.so` ELF64 x86-64, `libfoo.so` AArch64 | Java package/module name. |
| **JDK distribution support** | Oracle, Temurin, Red Hat, Azul, vendor khác | “Upstream OpenJDK từng build được” hoặc CPU “có thể chạy”. |

**Lưu ý:** class file major versions được nêu để giúp kiểm tra; một class build cho Java 24 không tự trở thành class “x64”. Trong khi đó, JNI library là **mã máy** cụ thể; một file `.so` x86 32-bit không thể nạp trực tiếp vào JVM x64.

## 2. Dòng thời gian chính xác: JEP 449 → 479/501 → 503

| Bản JDK | Mốc OpenJDK | Hệ quả thực tế |
|---|---|---|
| **JDK 21** | [JEP 449](https://openjdk.org/jeps/449): đánh dấu cổng **Windows 32-bit x86** để loại bỏ. | Phải lập kế hoạch rời cổng Windows x86 32-bit; việc một vendor còn bản build cũ **không** bảo đảm support ở feature release mới. |
| **JDK 24** | [JEP 479](https://openjdk.org/jeps/479): **loại bỏ mã nguồn/build support cổng Windows 32-bit x86**. | Không tiếp tục dựa trên cổng HotSpot Windows x86 32-bit trong upstream JDK 24. |
| **JDK 24** | [JEP 501](https://openjdk.org/jeps/501): **deprecate cổng x86 32-bit còn lại**, chủ yếu Linux, để loại bỏ. | Những build/công việc còn liên quan Linux x86 32-bit ở JDK 24 đã có hạn sử dụng rõ ràng; không dùng làm nền tảng dài hạn. |
| **JDK 25** | [JEP 503](https://openjdk.org/jeps/503): **loại bỏ hoàn toàn mã nguồn và build support cho cổng x86 32-bit của HotSpot**. | **Đã bị loại**, không còn là dự báo “sẽ bị bỏ”. JDK 25 không còn upstream HotSpot port dành cho Linux/Windows x86 32-bit. |
| **JDK 26–27** | Kế thừa trạng thái sau JEP 503. | Chọn JDK binary trên một kiến trúc **được hỗ trợ thực tế**, thường x64 hoặc AArch64 tùy OS/vendor. |

Nguồn xác nhận mốc xóa thực tế: [Inside.java, JDK 25 Removed Features](https://inside.java/2025/10/17/new-in-jdk-25-2-mins/), [Red Hat: OpenJDK/Temurin 25 deprecated and unsupported capabilities](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html/release_notes_for_eclipse_temurin_25/openjdk-temurin25-deprecated-unsupported-features), và bản thân [JEP 503](https://openjdk.org/jeps/503).

**Hai điều dễ viết sai:**

- “Java 24 đã loại bỏ mọi nền tảng x86 32-bit” — **không chính xác**: JEP 479 loại bỏ **Windows 32-bit x86**; JEP 501 là **deprecation** cho phần còn lại. Mốc xóa toàn bộ cổng **HotSpot x86 32-bit** là **JDK 25/JEP 503**.
- “Đến JDK 27 vẫn có thể bật lại HotSpot 32-bit bằng một flag” — **không chính xác** với upstream OpenJDK. Source/build support đã bị loại. Một JVM build tùy biến của vendor, nếu có, phải được xác minh riêng về nguồn gốc, bản vá, quyền sử dụng và hỗ trợ.

### 2.1. “Zero port vẫn còn” không phải một chiến lược production mặc định

Sau JEP 503, OpenJDK vẫn có **Zero interpreter port** độc lập kiến trúc về mặt thiết kế; đây là đường khả dĩ để chạy Java trên CPU x86 **chỉ 32-bit**, với **bản build được một vendor thực sự cung cấp/hỗ trợ**.

Tuy nhiên Zero **không đồng nghĩa** “HotSpot 32-bit vẫn được duy trì”: Zero là JVM **thông dịch**, không mang lại cùng hạ tầng JIT tối ưu theo x86 như cổng HotSpot cũ. Những giả định về hiệu năng, native interop, GC, JVMTI/agents và tính sẵn có của binary cần kiểm tra theo **bản build cụ thể**. Oracle JDK 27 chỉ chứng nhận **JVM 64-bit** trên các tổ hợp OS/CPU được liệt kê; không được suy từ tên “OpenJDK” rằng 32-bit Zero sẵn có dưới dạng package thương mại.

Vì vậy:

1. **Ưu tiên đổi phần cứng/OS/JVM sang 64-bit được chứng nhận**.
2. Nếu **không thể đổi phần cứng**, cô lập workload, xem xét giao tiếp từ thiết bị 32-bit sang dịch vụ Java 64-bit từ xa.
3. Chỉ đánh giá Zero hoặc fork vendor như **phương án đặc biệt có hợp đồng hỗ trợ**, có kiểm thử hiệu năng và vòng đời riêng.
4. Nếu phải giữ JVM cũ, dùng **release được nhà cung cấp còn hỗ trợ bảo mật** và lập deadline thay thế; không giả định Java 24 là một LTS dài hạn cho x86 32-bit.

## 3. Chọn kiến trúc đích: x64, ARM64 hay trường hợp ngoại lệ

Không có câu trả lời “x64 luôn tốt hơn ARM64”. Cần chọn theo phần cứng hiện có, hỗ trợ OS/JDK vendor, JNI libraries, performance, chi phí vận hành và thời gian bảo trì.

| Lựa chọn đích | Khi nào hợp lý | Rủi ro phải kiểm tra |
|---|---|---|
| **x64 / x86-64 / AMD64** | Máy chủ Windows/Linux đang có CPU hỗ trợ x86-64; native dependencies có bản x64; tối thiểu hóa thay đổi ISA. | Phải chạy **OS 64-bit**; DLL/.so x86 cũ phải được thay bằng x64; kiểm tra API/ABI và CPU instructions. |
| **AArch64 / ARM64** | Hạ tầng Linux ARM64 hoặc macOS Apple Silicon được vendor JDK hỗ trợ; muốn chuẩn hóa fleet ARM. | JNI/FFM/native libraries, drivers, compiler toolchain, endianness/layout assumptions, hiệu năng theo ISA mới. |
| **Tiếp tục x86 32-bit với Zero/vendor fork** | Thiết bị cố định không nâng CPU/OS; có bản runtime được hỗ trợ/đã được thẩm định. | Không có cổng HotSpot x86 32-bit upstream từ JDK 25; cần đánh giá nghiêm ngặt tốc độ, security patches, licensing, tool compatibility. |
| **Tách thiết bị legacy khỏi service Java** | Không thể thay thiết bị nhưng có mạng/IPC tới máy chủ 64-bit. | Protocol, latency, offline behavior, bảo mật kênh, retry/idempotency và trách nhiệm vận hành hai thành phần. |

**Chính sách khuyến nghị:** với hệ thống backend mới, ưu tiên **JDK 25 LTS** trên x64/ARM64 nếu cần vòng đời hỗ trợ dài theo vendor; **JDK 27** là feature release mới nhất tính đến 11/2026 nếu dự án cần tính năng mới và có nhịp cập nhật nhanh. JDK feature release ≠ chứng nhận hỗ trợ cho mọi OS/CPU; phải xác minh **bản phát hành, patch và architecture** cụ thể.

### 3.1. Kiểm chứng hỗ trợ từ vendor, không đoán theo tên CPU

Theo [Oracle JDK 27 Certified System Configurations](https://www.oracle.com/java/technologies/javase/products-doc-jdk27certconfig.html), Oracle chỉ chứng nhận **JVM 64-bit**. Những ví dụ rõ ràng trong danh sách gồm Windows **x64**, Linux **x64/AArch64** trên các bản phân phối OS cụ thể và macOS **AArch64** trên các bản được liệt kê.

**Không suy ra** rằng mọi máy Windows ARM64, mọi hệ điều hành Linux ARM 32-bit, hoặc mọi phiên bản macOS Intel đều được **Oracle JDK 27** chứng nhận. Nhà cung cấp khác có thể có ma trận khác; xác minh từng bộ:

```text
JDK vendor + JDK feature/update + OS name/version
         + CPU ISA + bitness + build/package
         + support lifecycle + licensing/security updates
```

Ví dụ, một nhà cung cấp có thể phát hành bản runtime tùy biến cho nền tảng không có trong bảng Oracle. Điều đó **không làm upstream JDK 25 HotSpot x86 32-bit quay trở lại**; hãy coi đó là một sản phẩm riêng, yêu cầu bằng chứng vendor support và kế hoạch lỗi bảo mật.

## 4. Kiểm kê hiện trạng: phần cứng, hệ điều hành và Java process

Từ kinh nghiệm di trú, ba tầng dễ bị nhầm nhất là **CPU 64-bit nhưng OS 32-bit**, **OS 64-bit nhưng Java process 32-bit**, và **Java process x64 nhưng JNI library vẫn x86**. Đừng chỉ dựa vào một nhãn “64-bit” trên máy.

### 4.1. Kiểm tra Linux

```bash
# Kiến trúc kernel/CPU được hệ điều hành công bố.
uname -m

# Bề rộng integer long của userland nơi getconf chạy (thường 32 hoặc 64).
getconf LONG_BIT

# Hệ điều hành và bản phát hành.
cat /etc/os-release

# Kiểm tra Java đang được resolve và phiên bản runtime.
command -v java
java -version
java -XshowSettings:properties -version 2>&1 |
  grep -E 'os.arch|java.vm.name|java.home|sun.arch.data.model'

# Xác định ELF của executable Java thực, đi qua symbolic links.
file -L "$(command -v java)"
```

**Cách đọc kết quả:**

- `uname -m = x86_64` thường báo kernel/CPU chạy ở chế độ x64, **không tự bảo đảm mọi Java process đều 64-bit**.
- `getconf LONG_BIT = 32` báo bề rộng của **userland đang chạy lệnh**, không chứng minh CPU không thể chạy OS 64-bit.
- `file -L ...java` hiển thị ELF32/ELF64 cho **executable được trỏ tới**. Nếu `java` chỉ là launcher/wrapper shell, kiểm tra executable thật trong `java.home/bin`.
- `os.arch` và `sun.arch.data.model` hữu ích khi chẩn đoán **HotSpot**; tên property/alias có thể khác vendor. `sun.arch.data.model` **không thuộc API Java SE được cam kết**. Không dựa vào mỗi một chuỗi để quyết định production readiness.

Với Debian/Ubuntu, có thể bổ sung:

```bash
dpkg --print-architecture
```

Kết quả phổ biến: `i386`, `amd64` hoặc `arm64`; đây là kiến trúc package/userland chứ không phải lời hứa vendor Java hỗ trợ bản OS đó.

### 4.2. Kiểm tra Windows PowerShell

```powershell
# OS của máy chứa shell hiện tại.
Get-CimInstance Win32_OperatingSystem | Select-Object OSArchitecture

# Process PowerShell và OS có bitness tương ứng hay không.
[Environment]::Is64BitOperatingSystem
[Environment]::Is64BitProcess

# Java trong PATH, dùng đúng JVM mà launcher triển khai sẽ gọi.
Get-Command java | Select-Object Source
java -version
java -XshowSettings:properties -version 2>&1 |
  Select-String 'os.arch|java.vm.name|java.home|sun.arch.data.model'
```

**Chú ý:** `[Environment]::Is64BitProcess` ở đây kiểm tra **PowerShell**, **không phải Java process**. Một PowerShell 32-bit có thể chạy trên Windows 64-bit, và ngược lại Java executable được resolve từ PATH có thể là bản khác `JAVA_HOME`. Kết hợp OS metadata, đường dẫn Java, thông tin JVM và **native binary architecture**.

### 4.3. Kiểm tra đúng JVM trong container/production

Không kết luận từ `java -version` trên laptop khi ứng dụng chạy bên trong container hoặc service manager:

```bash
# Chạy trên host/container có JDK tools và đủ quyền attach.
jcmd -l
jcmd 12345 VM.version
jcmd 12345 VM.command_line
jcmd 12345 VM.flags
```

Thay `12345` bằng **PID thực**. Nếu image chỉ có JRE/custom runtime và không có `jcmd`, lấy version/architecture từ startup logs, image digest và metadata deployment; đừng tùy tiện bật attach trên production. `VM.command_line` có thể chứa credentials; **redact** khi chia sẻ.

## 5. Ví dụ Java chuẩn để kiểm tra kiến trúc runtime

Một phép kiểm tra **không dùng `sun.misc.Unsafe` hoặc nội bộ HotSpot** là đọc thông tin JVM, OS và độ rộng của **native address layout** qua FFM API chuẩn (từ JDK 22). Độ rộng native address **phản ánh process/ABI** của runtime này, không phải bitness CPU độc lập.

File `PlatformAudit.java`:

```java
import java.lang.foreign.ValueLayout;
import java.nio.ByteOrder;

public final class PlatformAudit {
    public static void main(String[] args) {
        Runtime.Version version = Runtime.version();
        String architecture = System.getProperty("os.arch");
        String osName = System.getProperty("os.name");
        String osVersion = System.getProperty("os.version");

        long addressBytes = ValueLayout.ADDRESS.byteSize();
        long addressBits = Math.multiplyExact(addressBytes, 8L);

        System.out.println("JDK version: " + version);
        System.out.println("VM: " + System.getProperty("java.vm.name"));
        System.out.println("OS: " + osName + " " + osVersion);
        System.out.println("os.arch: " + architecture);
        System.out.println("Native address width: " + addressBits + " bits");
        System.out.println("Native byte order: " + ByteOrder.nativeOrder());
        System.out.println("java.home: " + System.getProperty("java.home"));

        if (addressBits != 64) {
            throw new IllegalStateException(
                    "Runtime này không có native address width 64-bit");
        }
    }
}
```

Biên dịch/chạy với JDK 24 trở lên:

```bash
javac --release 24 PlatformAudit.java
java PlatformAudit
```

Ví dụ đầu ra **trên một HotSpot Linux x64 64-bit**:

```text
JDK version: 27.0.1
VM: OpenJDK 64-Bit Server VM
OS: Linux 6.x
os.arch: amd64
Native address width: 64 bits
Native byte order: LITTLE_ENDIAN
java.home: /opt/jdk-27
```

**Không snapshot test nguyên văn ví dụ**: strings `os.arch`, `java.vm.name`, version và đường dẫn thay đổi theo vendor/OS. `ValueLayout.ADDRESS.byteSize()` là cách **có ngữ nghĩa FFM** để quan sát độ lớn native address của ABI nơi JVM chạy, nhưng nó **không** thay thế ma trận certified platforms, không chứng minh JNI dependencies có bản tương thích.

Nếu yêu cầu phần mềm **chỉ chạy trên 64-bit** thì phép kiểm tra ở cuối ví dụ giúp **fail fast** với process không phù hợp. Nếu dự án còn phải hỗ trợ máy 32-bit tạm thời, chuyển phép kiểm tra thành **diagnostic warning** hoặc feature-gating có chủ đích, không tự chặn khả năng khởi động trước thời hạn migration.

## 6. Java bytecode portable, nhưng JVM và native binary không portable

### 6.1. Điều thường không cần đổi trong code thuần Java

Code chỉ dùng Java SE APIs, không truy cập native memory/address trực tiếp, thường có thể **biên dịch một lần** với target bytecode thích hợp rồi chạy trên các JDK tương thích của x64 và AArch64:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;

public final class PureJavaExample {
    public static void main(String[] args) throws Exception {
        byte[] data = "hello".getBytes(StandardCharsets.UTF_8);
        byte[] digest = MessageDigest.getInstance("SHA-256").digest(data);
        System.out.println(java.util.HexFormat.of().formatHex(digest));
    }
}
```

```bash
# JDK đích tương thích API/source level này.
javac --release 24 PureJavaExample.java
java PureJavaExample
```

Code này không tham chiếu CPU instructions trực tiếp. **Tuy vậy** các điều kiện khác vẫn phải đúng: runtime **JDK 24+** (để hiểu class-file target), provider/locale/font/path filesystem, dependency versions và behavior ứng dụng. Có thể chọn `--release 25`/`27` nếu sử dụng API/chức năng của bản mới, nhưng sẽ không còn chạy được trên runtime cũ tương ứng.

### 6.2. Điều buộc phải có artifact theo kiến trúc

```text
app.jar  (Java bytecode, phần lớn độc lập CPU)
   │
   ├── Linux x64 JVM ─────── libfoo.so  [ELF64, x86-64]
   │
   ├── Linux ARM64 JVM ───── libfoo.so  [ELF64, AArch64]
   │
   └── Windows x64 JVM ───── foo.dll    [PE64, AMD64]

                  KHÔNG thể nạp trực tiếp:
             foo.dll [PE32, x86] vào Windows x64 JVM
             libfoo.so [ELF32, i386] vào Linux x64 JVM
```

Giao diện Java `System.loadLibrary("foo")` giống nhau ở hai kiến trúc nhưng **native loader** phải tìm đúng binary cho **OS, CPU ISA, bitness và ABI**. Điều này áp dụng với JNI, JNA/JNR, FFM native libraries, JVM agents và executable helpers.

### 6.3. Không dùng kiến trúc máy chủ để chọn nhầm thư viện

Một OS 64-bit có thể chạy **process 32-bit** trong một số cấu hình tương thích; thư viện native nạp bởi process đó vẫn phải là **32-bit**. Một JVM 64-bit **không thể nạp 32-bit DLL/SO** chỉ vì hệ điều hành có WoW64 hoặc multilib.

Giải pháp là **cung cấp bản native 64-bit**, thay thư viện, hoặc đặt thành phần 32-bit trong **process riêng** với IPC/network có giao thức rõ. Không có JVM flag `-d64` nào tự biến một DLL x86 thành DLL x64; một số launcher cũ có cờ `-d64` nhưng nó không cứu được port đã bị loại.

## 7. Kiểm kê native dependencies trước khi đổi JVM

Không được bỏ sót thành phần native chỉ vì ứng dụng chủ yếu là Java. Một số thư viện native chỉ load trong chức năng hiếm dùng hoặc trên platform cụ thể.

| Nhóm dependency | Ví dụ | Rủi ro khi chuyển x86 32-bit → x64/ARM64 |
|---|---|---|
| **JNI shared libraries** | `System.loadLibrary`, `System.load` | File x86 32-bit không tương thích process 64-bit. |
| **JNA / JNR** | Cầu nối trực tiếp DLL/SO | Native access, signatures, word size/struct packing có thể khác. |
| **FFM downcalls** | `Linker.downcallHandle`, `SymbolLookup.libraryLookup` | ABI khác, sizes/alignments/calling conventions thay đổi; có restricted native access. |
| **APM / JVMTI agent** | `-agentpath`, native profiler | Cần agent binary tương thích cả JDK/OS/CPU. |
| **Database native driver** | ODBC vendor, embedded database engine | Phải có driver/embedded engine 64-bit đúng OS. |
| **Cryptographic provider/HSM** | PKCS#11 shared libraries | Nạp module native cùng bitness và kiến trúc, đúng driver/vendor certification. |
| **Media/ML/accelerator** | Codec, GPU/TPU runtimes, BLAS | Khả dụng/driver/toolchain có thể chỉ hỗ trợ một ISA. |
| **System tooling** | Executable gọi bằng `ProcessBuilder` | Binary OS/CPU riêng; exit codes, paths, permissions khác. |
| **Ứng dụng desktop** | JavaFX, embedded browser, printer drivers | Runtime/renderer native, OS UI support và installer architecture riêng. |

### 7.1. Lệnh kiểm tra trên Linux

```bash
# Phân loại thư viện native; chỉ trên artifact bạn tin cậy/được phép kiểm tra.
file -L libfoo.so
readelf -h libfoo.so | grep -E 'Class:|Machine:'

# Ví dụ đầu ra của bản phù hợp:
#   Class:   ELF64
#   Machine: Advanced Micro Devices X86-64

# Xem phần native artifact hiện có trong gói ứng dụng, nếu giải nén hợp lệ.
find native-libs -type f \( -name '*.so' -o -name '*.so.*' \) \
  -exec file {} \;
```

`readelf -h` cho biết file ELF32/ELF64 và machine type; **không** chứng minh đầy đủ dependencies, symbol ABI hay khả năng load. Nếu cần dùng `ldd`, chỉ chạy với **binary đáng tin** và chính sách kiểm tra phù hợp: một số trường hợp tool này có nguy cơ thực thi logic của binary; ưu tiên static inspection trên artifact không tin cậy.

### 7.2. Kiểm tra DLL trên Windows

Khi có **Visual Studio Developer Command Prompt** hoặc công cụ PE inspection được phê duyệt, có thể dùng:

```powershell
# Cần có dumpbin.exe từ MSVC Build Tools/Visual Studio.
dumpbin /headers .\native\foo.dll |
  Select-String -Pattern "machine"
```

PE machine type phân biệt **x86/Intel 386** và **x64/AMD64**. Nếu tool không được cài, hãy sử dụng metadata của vendor/tooling được cấp phép; **không chạy DLL ngẫu nhiên** chỉ để đo bitness. Cũng phải kiểm tra native dependencies bắc cầu của DLL, trình biên dịch runtime C/C++ tương ứng và driver.

### 7.3. Java-to-native boundary cần kiểm tra gì?

1. **Pointer width**: 32-bit address/handle không phù hợp trong trường int khi chuyển sang 64-bit. Dùng representation chuẩn của FFM và JNI.
2. **C types**: `long` của C có thể khác bề rộng giữa Windows x64 (LLP64) và Linux x64 (LP64); **Java `long` luôn 64-bit**, không phải C `long`.
3. **Struct alignment/padding**: kích thước và offset của field có thể thay đổi; không tự áp `sizeof(struct)` từ x86 32-bit.
4. **Calling convention/ABI**: x86 x64/AArch64 có rules về register/stack khác, nhất là các function pointers/callbacks.
5. **Byte order**: đa số x64 và AArch64 phổ biến là little-endian, nhưng **không mã hóa ngầm giả định** khi xây format lưu trữ/giao thức.
6. **Memory access permissions**: JDK 24+ áp dụng [JEP 472](https://openjdk.org/jeps/472), restricted JNI/FFM operations có thể cần `--enable-native-access=<module>`; **quyền này không tự sửa lỗi ELF/DLL sai architecture**.
7. **Unsafe memory access**: JDK 24+ [JEP 498](https://openjdk.org/jeps/498) cảnh báo các methods `sun.misc.Unsafe` deprecated for removal; cập nhật sang FFM/VarHandle, không dùng layout x86 32-bit hard-code.

## 8. Native memory layout và serialization: nơi dễ xảy ra lỗi âm thầm

### 8.1. Kiểu Java ổn định, con trỏ C thì không

| Dữ liệu | Java language | ABI native cần xét |
|---|---|---|
| `byte` | 8 bit signed | `char` C có signedness phụ thuộc implementation. |
| `short` | 16 bit | `short` C thường 16 bit trên platform đích; xác minh ABI. |
| `int` | 32 bit | `int` C thường 32 bit trên các ABI phổ biến, không khẳng định chung cho mọi ABI. |
| `long` | 64 bit | C `long` 32 bit trên Windows x64 (LLP64), 64 bit trên Linux x64 (LP64). |
| `boolean` | Semantics true/false, array layout do JVM quản lý | Native `bool`/`jboolean` không tự tương thích binary layout của Java object. |
| **Pointer/address** | Không phải primitive Java có thể giữ địa chỉ tùy ý an toàn | Thường 4 B ở x86 32-bit, 8 B trên x64/ARM64; dùng FFM `ValueLayout.ADDRESS`. |
| **Object header** | Không có layout object bảo đảm trong JLS | Đừng dùng raw object offset. JDK 27 HotSpot còn bật **Compact Object Headers** mặc định, càng không nên hard-code. |

### 8.2. Ví dụ FFM mô tả cấu trúc native có địa chỉ

Khi cần biểu diễn struct C chứa pointer và một số nguyên, **dùng layout có padding/alignment được kiểm chứng theo ABI**; không giả định hai field luôn nối nhau với offset của x86 32-bit.

```java
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.ValueLayout;

public final class PointerLayoutAudit {
    public static void main(String[] args) {
        long pointerBytes = ValueLayout.ADDRESS.byteSize();
        long pointerAlign = ValueLayout.ADDRESS.byteAlignment();

        System.out.println("Address bytes: " + pointerBytes);
        System.out.println("Address alignment: " + pointerAlign);
        System.out.println("C int layout bytes: "
                + ValueLayout.JAVA_INT.byteSize());

        // Không tự gán field offset/struct size của C ở đây.
        // ABI có thể yêu cầu padding giữa các fields hoặc ở cuối struct.
        MemoryLayout fields = MemoryLayout.structLayout(
                ValueLayout.ADDRESS.withName("next"),
                ValueLayout.JAVA_INT.withName("flags"));
        System.out.println("Illustrative layout bytes: "
                + fields.byteSize());
    }
}
```

**Cảnh báo:** `ValueLayout.JAVA_INT` là Java 32-bit int layout, không phải tên/size của mọi kiểu C int và `MemoryLayout.structLayout` **không tự chèn mọi padding cần thiết cho ABI native**. Đoạn code chỉ là phép quan sát, **không cam kết layout này có thể truyền thẳng cho một thư viện C**. Với native struct thật, dùng header C, ABI spec và thêm padding/alignments tường minh; thực hiện integration tests native theo platform.

### 8.3. Persistence và wire protocol không được phụ thuộc vào bitness

Khi đổi JVM architecture, dữ liệu lưu trữ cần có **định dạng ổn định**:

- Mã hóa số nguyên bằng số bit và byte order **định nghĩa trong protocol**, không dùng `sizeof(long)` hoặc raw pointer dump.
- Không ghi địa chỉ native hoặc Java object offsets ra database/cross-process messages rồi dùng lại giữa các lần khởi động.
- Khi dùng memory-mapped files, cần xác minh structure version, alignment, byte order và transaction recovery.
- Serialized Java objects không phải giải pháp chung cho long-term interoperable data formats; version class, dependencies và security policies vẫn quan trọng.
- Database schemas có thể đã dùng `INT32` để lưu native handle ID; cần kiểm tra liệu đây chỉ là identifier hay địa chỉ không còn vừa 32 bit.

**Mục tiêu:** file/giao thức được dùng bởi **x86 32-bit client cũ** và service **64-bit** phải có schema được đặc tả, versioning, migration và compatibility tests — không chia sẻ raw in-memory struct.

## 9. Chọn JDK bản nào và bản phân phối nào cho dự án?

Không nên hỏi chung “JDK nào có Java 27?” mà cần một **support matrix**:

| Tiêu chí | Câu hỏi quyết định | Bằng chứng |
|---|---|---|
| **Java release** | Cần JDK 25 LTS hay JDK 27 feature release? | Lộ trình hỗ trợ/security updates và API sử dụng. |
| **CPU/OS** | Windows x64, Linux x64, Linux AArch64 hoặc OS khác có được vendor chứng nhận? | Vendor supported platforms/certified configs. |
| **Vendor/build** | Oracle JDK, Temurin, Red Hat build, Azul… release và update nào? | Tên gói, release notes, support agreement, checksum. |
| **Native libraries** | Có đủ bản x64/ARM64 của toàn bộ JNI/JNA/FFM/agent? | Vendor matrix, artifact signatures và integration tests. |
| **Container image** | Multi-arch manifest list có đúng variant, OS base và libc? | Image digest/platform inspect, smoke test trên CPU thật. |
| **Security lifecycle** | Bản JDK/OS được cung cấp patch tới khi nào? | Vendor support roadmap/terms, không đoán theo “LTS” chung. |
| **Runtime profile** | Heap, GC, startup, JIT, AOT, CDS có khác 32-bit không? | Load test, JFR, GC logs, performance baselines. |
| **Rollback** | Có thể quay lại build cũ mà vẫn đọc dữ liệu/schema mới không? | Test rollback, data migrations tương thích và quy trình incident. |

**Khuyến nghị:** Java 25 là release **LTS** từ 09/2025, phù hợp nếu nhà cung cấp cam kết security updates dài hạn cho OS/architecture dự án. JDK 27 là bản mới hơn (09/2026), nhưng không mặc nhiên là lựa chọn ổn định nhất trong mọi tổ chức; kiểm tra vòng đời và nhu cầu tính năng thật. Tránh coi Java 24 là chiến lược mới để giữ Linux x86 32-bit lâu dài vì port đã bị xóa ở JDK 25.

### 9.1. Kiểm tra binary và checksum

Khi đã chọn tổ hợp OS/CPU được hỗ trợ:

1. Lấy runtime từ **kênh phát hành chính thức** của vendor.
2. Ghim **exact JDK version/update, architecture và artifact digest**.
3. Xác minh checksum/signature theo tài liệu vendor trước khi dùng.
4. Không trộn `java` của JDK khác với `libjvm.so`/DLL của bản này, không sao chép từng binary riêng lẻ giữa architectures.
5. Cập nhật pipeline khi có security patch, có tests để tránh kéo nhầm artifact x86 32-bit vào image mới.

Nguồn: [Oracle Java Downloads](https://www.oracle.com/java/technologies/downloads/), [Oracle JDK 27 Certified System Configurations](https://www.oracle.com/java/technologies/javase/products-doc-jdk27certconfig.html), [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html).

## 10. CI/CD: build và kiểm thử trên đúng kiến trúc

### 10.1. Phân biệt JVM target và binary target

```text
Source + dependencies
       │
       ├── javac --release 24 ──> Java class/JAR
       │                          (target API/bytecode version)
       │
       ├── compile native C/C++ for Linux x64 ──> libfoo.so [x86-64]
       ├── compile native C/C++ for Linux ARM64 ─> libfoo.so [AArch64]
       └── compile native C/C++ for Windows x64 ─> foo.dll [AMD64]
                                       │
                         package/test cho đúng platform
```

`javac --release 24` **không phải cross compiler native**. Nó chọn mức Java source/API/bytecode target. Muốn dùng JNI và thư viện native trên kiến trúc khác, cần **native compiler và toolchain** phù hợp, kể cả transitive DLL/SO dependencies.

### 10.2. Một pipeline cần bao phủ gì?

| Job | Đầu vào | Điều kiện PASS |
|---|---|---|
| **Java build** | JDK target, source, dependencies | Tests Java thuần đạt, bytecode target phù hợp runtime đích. |
| **Native x64 build** | C/C++, headers, OS-specific tools | Xuất DLL/SO x64 đúng ABI, symbols, security hardening. |
| **Native ARM64 build** | Cross compiler hoặc ARM64 runner hợp lệ | Xuất artifact ARM64, kiểm tra ELF/PE machine type. |
| **Package/runtime image** | JDK vendor build và libraries đúng architecture | Không trộn libraries nhiều ISA/bitness trong cùng load path. |
| **Smoke on target** | Machine/runner x64/ARM64 thật hoặc môi trường được chứng nhận | `java -version`, PlatformAudit và JNI load PASS. |
| **Integration/load** | Dữ liệu, DB, native drivers, agents, traffic đại diện | SLA, crash-free, data parity, memory/GC trong ngưỡng. |
| **Security** | SBOM, checksum, policy vendor | Dùng runtime/native dependencies được hỗ trợ và đã vá. |
| **Release/canary** | Image digest theo OS/arch | Rollout và rollback có thể xác minh. |

### 10.3. Docker/OCI multi-architecture

Đừng gán mọi image tag `:latest` là “tự có x64/ARM64”. Một OCI image có thể có **manifest list** cho nhiều architectures hoặc chỉ một platform; **native libraries phải phù hợp từng variant**.

Ví dụ lệnh **chỉ minh họa quy trình**, không thực thi trong bài:

```bash
# Kiểm tra các platform đã publish (nếu image đã tồn tại và có quyền truy cập).
docker buildx imagetools inspect registry.example.invalid/acme/app:25

# Kiểm tra image cụ thể đã pull vào local cache.
docker image inspect --format '{{.Os}}/{{.Architecture}}' \
  registry.example.invalid/acme/app:25
```

Ví dụ xây nhiều platforms **chỉ khi Dockerfile và native build đã thật sự hỗ trợ**:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.invalid/acme/app:25 \
  --push .
```

**Không xem dòng `--platform` là phép dịch mã máy tự động**. Nếu Dockerfile `COPY libfoo.so` là x86-64 vào image ARM64 thì image vẫn chứa thư viện **sai ISA**, dù manifest có nhãn ARM64. Multiarch pipeline cần tải/build đúng native variant và **chạy kiểm thử thực trên mỗi target**. Nếu host hỗ trợ QEMU/emulation, đó chỉ là hỗ trợ test/build tùy trường hợp; performance emulation không đại diện production native.

### 10.4. Custom runtimes bằng `jlink` và installer bằng `jpackage`

Một bản runtime đã đóng gói không đơn thuần là tập class files; nó còn có JVM và platform-specific native modules. Vì vậy:

- **Không** tạo `jlink` image x64 rồi copy sang ARM64/32-bit và mong chạy được.
- Dùng đúng JDK/JMODs/runtime inputs của **platform đích** để sinh runtime image; kiểm tra output bằng `java -version` và thực thi trên OS/CPU dự định.
- Theo [Oracle JDK 27 jpackage command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jpackage.html), native installer packages **phải được tạo trên platform mà chúng sẽ chạy**; công cụ **không hỗ trợ đóng gói installer cross-platform** chỉ trong một bước.
- Nếu có MSIX/MSI, RPM/DEB, DMG và các native plugins, phân phối theo platform và duy trì smoke tests cho từng loại.

Ví dụ tạo runtime image trên máy **Linux x64**:

```bash
# Chạy bằng JDK phù hợp với OS/CPU target; chỉ ví dụ module chuẩn.
jlink --add-modules java.base,java.logging \
      --output runtime-linux-x64
runtime-linux-x64/bin/java -version
```

Image này **chỉ phù hợp với platform/ABI mà nó được tạo cho**, không phải một JVM có thể mang sang Linux ARM64 hoặc Windows.

## 11. Test về GC, heap và hiệu năng sau chuyển 64-bit

### 11.1. Memory footprint không đổi theo tỷ lệ đơn giản

Thay JVM 32-bit bằng 64-bit có thể thay đổi:

- kích thước/encoding object references, alignment và padding;
- object headers, class metadata và code cache;
- overhead cho native pointers, JNI handles và structures;
- khả năng cấp phát heap vượt giới hạn address space 32-bit của process cũ;
- chiến lược JIT, garbage collectors, AOT startup và mapping vùng nhớ.

**Không dùng công thức “64-bit gấp đôi RAM”.** HotSpot có **compressed ordinary object pointers** trong những điều kiện phù hợp, và trên **JDK 27** có **Compact Object Headers mặc định** theo [JEP 534](https://openjdk.org/jeps/534). Cả hai làm ví dụ đối chiếu trực giác khó đúng; phải đo cùng JDK build/flags/collector và workload thực.

### 11.2. Mẫu baseline

```bash
# Chạy trên JDK/OS/CPU đích, đặt heap phù hợp container và service.
java -Xms512m -Xmx2g \
  -Xlog:gc*:file=gc.log:uptime,level,tags \
  -XX:StartFlightRecording=filename=upgrade.jfr,dumponexit=true \
  -jar service.jar
```

Thu:

| Metric | Đọc ở đâu | Vì sao quan trọng |
|---|---|---|
| Startup / readiness | Service health/readiness logs | Phát hiện native library fail, JIT/class loading/startup chậm. |
| Peak RSS / container working set | OS/cgroup metrics | Bắt overhead off-heap và native ngoài `-Xmx`. |
| Heap occupancy / allocation | GC logs, JFR, metrics | Quan sát live set, throughput và object layout. |
| GC pauses p95/p99 | GC logs/JFR | GC có thể chọn thuật toán/ergonomics khác theo JDK. |
| Throughput/CPU | Load test/APM | Đo phần mềm thực chứ không chỉ overhead JNI call. |
| Native crashes | `hs_err_pid*.log`, OS crash report | Tìm ABI/struct/calling-convention/driver mismatch. |
| File/network output parity | Golden vectors, integration tests | Phát hiện lỗi 32/64-bit data representation âm thầm. |
| Security + support | Vendor/OS release notes | Không chuyển sang tổ hợp runtime không có security patches. |

**Đừng gán mọi khác biệt cho “64-bit”** khi đồng thời nâng **JDK 21/24 → 25/27**, đổi OS, native drivers và GC. Hãy xây baseline theo từng bước hoặc ít nhất ghi nhận rõ các biến đã thay đổi.

## 12. Những lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý |
|---|---|---|
| Không tìm thấy JDK 25/27 x86 32-bit từ OpenJDK | **JEP 503 đã xóa** HotSpot x86 32-bit trong JDK 25. | Chọn OS/JVM 64-bit được hỗ trợ; chỉ xem Zero/vendor fork với điều kiện đặc biệt. |
| X86 64-bit CPU nhưng x64 Java không khởi động | OS/userland vẫn 32-bit hoặc thiếu loader/system libraries. | Nâng OS 64-bit được chứng nhận, kiểm tra `file`/`uname`/OS version. |
| `wrong ELF class: ELFCLASS32` | JVM 64-bit cố load ELF32 native library. | Cung cấp `.so` ELF64 đúng ISA và ABI. |
| `Can't load IA 32-bit .dll on a AMD 64-bit platform` | JVM x64 cố load DLL x86. | Cập nhật DLL x64 và native dependencies; không dùng WoW64 để mix trong cùng process. |
| `UnsatisfiedLinkError: no foo in java.library.path` | Không tìm được library; không nhất thiết do bitness. | Kiểm tra artifact path/loader/permissions và packaging. |
| `UnsatisfiedLinkError` hoặc native symbol lookup fail | ELF/PE đúng bitness nhưng sai ABI/version hoặc transitive library. | Đối chiếu symbol exports, compiler, vendor driver, OS libc. |
| Crash sau `JNIEnv`/native callback | Calling convention, layout/pointer assumptions hoặc lifetime sai. | Dùng ABI/JNI types chuẩn, ASan/Valgrind/native diagnostics nếu phù hợp. |
| Int bị tràn khi lưu native handle | Pointer được cast vào Java `int` hoặc C `int32_t`. | Dùng API handle/MemorySegment phù hợp; không serialize raw addresses. |
| Giao thức/DB đọc sai sau chuyển | Cấu trúc binary phụ thuộc pointer size, endian, alignment. | Định nghĩa format version, fixed-width types và golden vectors. |
| Runtime image `jlink` chạy sai platform | Sao chép image chứa JVM native của OS/CPU khác. | Xây runtime image trên/cho target hợp lệ. |
| Docker image ARM64 fail dù tag multiarch | Native `.so` chỉ có amd64 hoặc base image không khớp. | Kiểm tra từng manifest digest và native artifacts, chạy test trên ARM64. |
| `UnsupportedClassVersionError` | Class file được biên dịch cho Java **mới hơn** runtime. | Chỉnh `javac --release` hoặc nâng JVM; **không phải** lỗi CPU 32/64-bit. |
| Windows x64 không chạy được một OS/process cũ | Installer/service/driver phụ thuộc Windows 32-bit. | Nâng driver hoặc dùng process/service riêng có migration protocol. |
| JDK 27 dùng GC/memory khác JDK 24 | Thay đổi mặc định GC/object headers và nhiều JDK improvements. | Đo lại heap/RSS/GC; không quy về bitness đơn lẻ. |
| Build script cũ dùng `--with-target-bits=32` | Hướng build một cổng HotSpot x86 32-bit đã bị loại khỏi upstream JDK 25. | Loại logic build cũ; không dạy tiếp như cấu hình JDK 27 hợp lệ. |
| Zero interpreter chạy chậm/thiếu tích hợp | Zero không có cùng optimized x86 HotSpot JIT và vendor support. | Xem là ngoại lệ, đo và tách workload sang hạ tầng 64-bit. |

## 13. Kiến trúc tham chiếu cho thiết bị bắt buộc chạy 32-bit

Nếu một thiết bị/driver cần giữ Windows/Linux x86 32-bit vì quy định phần cứng, hãy tách **thành phần phụ thuộc thiết bị** khỏi phần xử lý Java hiện đại khi khả thi:

```mermaid
flowchart LR
    D["Thiết bị/driver x86 32-bit"] --> A["Adapter legacy: protocol ổn định"]
    A -->|"mTLS/IPC có kiểm soát"| S["Dịch vụ Java trên x64 hoặc ARM64"]
    S --> B["Database / event stream"]
    S --> O["Metrics, logs, tracing"]
```

**Điều quan trọng** không phải chỉ “dịch vụ nói chuyện được”: cần thiết kế protocol có version và checksum/signature phù hợp, timeout, idempotency, key rotation, lưu trữ hàng đợi offline, retry và xử lý mất kết nối.

| Lựa chọn tạm | Có thể được chấp nhận khi | Không nên coi là |
|---|---|---|
| **Giữ adapter 32-bit riêng** | Thiết bị/driver chỉ tồn tại 32-bit; adapter cô lập và có security maintenance. | Giải pháp cho toàn bộ backend Java tiếp tục chạy 32-bit vô thời hạn. |
| **32-bit Zero JVM theo vendor** | Bản runtime hiện hành có bản vá/hỗ trợ thật; workload nhẹ và đã benchmark. | “HotSpot 32-bit vẫn còn trong upstream JDK 27”. |
| **JDK cũ được vendor support** | Có hợp đồng/security backports và mốc thay thế đã định. | Quyền miễn nâng cấp hoặc lý do bỏ qua CVE đã biết. |
| **32-bit helper process trên OS 64-bit** | OS hỗ trợ compatibility layer; helper có giao thức và ACL rõ. | Khả năng load DLL 32-bit vào JVM x64 cùng process. |
| **Thay phần cứng/driver** | Có ngân sách và đường thay thế đã được xác nhận. | Thao tác không cần regression tests. |

## 14. Lộ trình migration theo từng pha

### Pha 0 — Inventory và ra quyết định

1. Lập danh mục **máy/VM/container/JDK/vendor/version** đang chạy Java, CPU/OS/process bitness.
2. Xác định yêu cầu nghiệp vụ và số lượng client/thiết bị legacy 32-bit còn sống.
3. Lấy **ma trận certified platform** và thời hạn security support của JDK target.
4. Lập **native dependency map** (DLL/SO, JNI/JNA/FFM, agents, drivers, executable helpers), ai là owner.
5. Chọn một trong ba hướng: **x64**, **AArch64**, hoặc **tách thành phần 32-bit sang process khác**.

### Pha 1 — Build và phục hồi tính tương thích

1. Di chuyển build agents sang OS/CPU 64-bit, cài JDK release target từ vendor.
2. Biên dịch Java với `--release` thích hợp; lập test cho APIs preview/version-bound nếu dùng.
3. Build/tải native artifacts theo từng platform và kiểm tra architecture metadata.
4. Thay hard-coded pointer/int, offset, alignment và assumptions trong file/protocol.
5. Xác minh `jlink`/`jpackage` và OCI images đúng platform; không copy native runtime sang OS khác.

### Pha 2 — Tích hợp và hiệu năng

1. Chạy unit/integration tests, JNI/FFM/native load, classloader và plugin paths.
2. Kiểm tra serialization/persistence/wire protocol tương thích clients cũ.
3. Chạy load tests với startup, CPU, heap/RSS, GC, JFR và latency p95/p99.
4. Rà soát quyền native (JEP 472), memory safety và `Unsafe` (JEP 498), version thư viện.
5. Chạy security scanners/SBOM trên **đúng image architecture** sẽ triển khai.

### Pha 3 — Triển khai dần và rollback

1. Deploy canary theo architecture/OS cohort, giữ metrics/alert rõ ràng.
2. Quan sát production-like workload, bao gồm các chức năng dùng native libs hiếm.
3. Thêm rollback procedure cho **JDK, OS image, native libraries và data schema**; thử trước.
4. Tăng dần traffic/replicas khi đạt SLO, đóng băng legacy build theo mốc công bố.
5. Sau cutover, bỏ build jobs cho x86 32-bit đã bị upstream loại và theo dõi security patches của nền tảng mới.

### 14.1. Sơ đồ quyết định

```mermaid
flowchart TD
    A["Hệ thống dùng Java trên x86 32-bit?"] --> B{"CPU và OS nâng được 64-bit?"}
    B -->|"Có"| C["Chọn x64 hoặc AArch64 được JDK vendor hỗ trợ"]
    B -->|"Không"| D{"Có thể tách workload khỏi thiết bị?"}
    D -->|"Có"| E["Adapter legacy 32-bit + Java service 64-bit"]
    D -->|"Không"| F["Ngoại lệ vendor/Zero/JDK cũ có security support"]
    C --> G["Audit JNI/native binary + ABI + persistence"]
    E --> G
    F --> H["Báo rõ rủi ro, giới hạn và deadline"]
    G --> I["Build/package per target + integration tests"]
    I --> J["Performance + canary + rollback"]
    J --> K{"Pass SLO và data parity?"}
    K -->|"Có"| L["Triển khai rộng và retire legacy"]
    K -->|"Không"| M["Sửa dependency/layout/OS/JDK rồi thử lại"]
    M --> I
```

## 15. Checklist review một PR chuyển kiến trúc

```text
[ ] Đã xác minh JDK24 JEP479/501 và JDK25 JEP503 là mốc đúng.
[ ] Không còn dựa trên upstream HotSpot x86 32-bit ở JDK25+.
[ ] Chọn rõ JDK vendor/update, OS/version, CPU/ABI và lifecycle hỗ trợ.
[ ] Kiểm tra CPU có x64, OS là 64-bit, JVM process đúng architecture.
[ ] Đã kiểm kê mọi JNI/JNA/FFM/native agent, driver, helper executable.
[ ] Có binary DLL/SO/agent cho đúng x64 hoặc ARM64, không mix 32/64-bit.
[ ] Test C ABI, sizeof(long), pointer width, struct padding và callbacks.
[ ] Không serialize raw pointer hoặc lưu native handles như int32 vô nghĩa.
[ ] Build Java API/bytecode target tách khỏi native artifact architecture.
[ ] jlink/jpackage outputs theo từng target, không sao chép cross-platform.
[ ] Docker/OCI image manifest và native files đúng architecture từng variant.
[ ] Kiểm thử actual hardware/runner tương ứng với production.
[ ] Kiểm tra JEP472 native access và JEP498 Unsafe khi nâng JDK.
[ ] So sánh startup, heap/RSS, GC, CPU, throughput, p95/p99 và error rate.
[ ] Test DB/file/protocol data parity giữa 32-bit clients và server 64-bit.
[ ] Có canary, security review, SBOM, rollback đầy đủ và owner hỗ trợ.
[ ] Có kế hoạch cụ thể retire phần 32-bit còn sót.
```

### 15.1. Tiêu chí chấp nhận rollout

Một kế hoạch chuyển đổi được coi là sẵn sàng khi có **bằng chứng** chứ không chỉ câu trả lời “Java chạy mọi nơi”:

| Điều kiện | Bằng chứng mong đợi |
|---|---|
| **Runtime đúng platform** | Java version, native address width, OS/arch, vendor certification và image digest. |
| **Native integrations hoạt động** | Load DLL/SO/FFM/JNI đầy đủ, ABI validation, no native crash ở flows quan trọng. |
| **Data parity** | Golden vectors/DB migrations/protocol compatibility tests PASS. |
| **Phù hợp bảo mật** | OS/JDK/native libs còn nhận patch, SBOM/quét lỗ hổng, quyền runtime hợp lý. |
| **SLA đạt** | Load test và canary cho throughput/latency, memory/GC dưới ngưỡng yêu cầu. |
| **Rollback được** | Đã diễn tập rollback cả runtime artifact và dữ liệu/feature flags. |
| **Quản trị vòng đời** | Owner, lịch bỏ 32-bit, tài liệu và plan nâng JDK patch về sau. |

## 16. FAQ — những nhầm lẫn thường gặp

### 16.1. “Windows x86 32-bit bị loại từ JDK 24, Linux cũng thế?”

**Không.** Ở JDK 24, Windows x86 32-bit đã bị loại theo **JEP 479**, còn cổng Linux x86 32-bit được **deprecate for removal** theo **JEP 501**. JDK **25/JEP 503** mới là mốc loại bỏ hẳn hỗ trợ source/build của cổng HotSpot x86 32-bit còn lại.

### 16.2. “X64 CPU nhưng Linux i386 có chạy được JDK x64 không?”

Thông thường **không trực tiếp** nếu OS/userland chỉ 32-bit, dù CPU hỗ trợ x86-64. Cần **OS/runtime 64-bit** cùng loader/libraries phù hợp; lên kế hoạch nâng OS, không chỉ thay file `java`.

### 16.3. “Java source có phải viết lại khi từ 32 lên 64 bit?”

Với code Java SE thuần túy thường **không cần viết lại vì độ rộng con trỏ**, nhưng cần kiểm tra API compatibility giữa các bản Java và môi trường chạy. Với **JNI, FFM, JNA, agents hoặc hard-coded memory layout**, phải audit/build lại, đôi khi cần sửa code native hoặc format dữ liệu.

### 16.4. “Dùng `javac --release 27` là build cho CPU 64-bit?”

**Không.** Nó tạo Java bytecode theo Java SE 27, không tạo x64 executable. JVM/JNI/native image/installer phải chọn theo kiến trúc ở bước phát hành riêng.

### 16.5. “JDK 25 là LTS, có nghĩa còn hỗ trợ 32-bit?”

**Không.** LTS nói về vòng đời hỗ trợ của **release và vendor**, không mở lại một CPU port đã bị xóa. **JEP 503 đã được áp dụng trong JDK 25**. Kiểm tra vendor-specific builds nếu có nhu cầu bất thường và yêu cầu bằng chứng hỗ trợ.

### 16.6. “Nếu thiết bị 32-bit không thể thay thì Java 27 hết cách?”

Một lựa chọn kỹ thuật có thể là **Zero port** với build/vendor thực sự hỗ trợ, nhưng performance và phạm vi hỗ trợ khác HotSpot; không coi là lựa chọn mặc định. Trong nhiều hệ thống, **tách adapter native 32-bit khỏi Java service 64-bit** là chiến lược lâu dài hơn.

### 16.7. “Windows x64 có WoW64, vậy DLL x86 có load vào Java x64 không?”

**Không.** WoW64 cho phép **process x86 riêng** chạy trên Windows x64. Nó không cho phép một JVM x64 **load DLL x86 trong cùng process**. Dùng DLL x64 hoặc process 32-bit riêng giao tiếp qua IPC.

### 16.8. “Đổi ARM64 thay x64 có phải chỉ đổi Docker tag?”

**Không** nếu có native dependencies. Image phải có bản ARM64 của JVM, libraries, drivers và agents, cùng ABI/layout chính xác. Không chỉ kiểm tra manifest; chạy integration tests trên ARM64 thật.

### 16.9. “JDK 27 có thể dùng Java 24 bytecode?”

**Thông thường có** với class files tương thích và APIs còn được hỗ trợ, nhưng điều đó **không** nói gì về khả năng chạy **JNI x86 32-bit** hoặc quyền sử dụng JDK mới. Class file compatibility và binary platform support là hai kiểm tra khác nhau.

## 17. Bài tập thực hành

**Bài 1 — Dòng thời gian:** Viết đúng ba thay đổi: JEP 479 (Windows 32-bit x86 bị xóa ở JDK 24), JEP 501 (Linux x86 32-bit deprecate ở JDK 24), JEP 503 (HotSpot x86 32-bit bị xóa ở JDK 25). Vì sao tài liệu chỉ nói “sẽ xóa” là đã lỗi thời vào 11/2026?

**Bài 2 — Kiểm tra host:** Một Linux server cho `uname -m = x86_64` nhưng `getconf LONG_BIT = 32`. Có thể kết luận đang chạy Java x64 không? Hãy chỉ ra bước tiếp theo (OS/userland, `file -L java`, JVM properties).

**Bài 3 — Java vs native:** Biên dịch `PureJavaExample` bằng `--release 24`, giải thích khác nhau giữa Java bytecode và thư viện `libfoo.so` ELF32. Code cần thay đổi gì để dùng `libfoo.so` ELF64?

**Bài 4 — Runtime audit:** Chạy `PlatformAudit` trên một JDK 25/27 x64 hoặc AArch64. Ghi native address width, `os.arch`, VM name. Vì sao vẫn cần certified platform matrix của vendor?

**Bài 5 — JNI mismatch:** Một service Windows x64 JVM nạp `foo.dll` x86 và gặp `UnsatisfiedLinkError`. Lập kế hoạch lấy DLL x64, kiểm tra transitive dependencies, ABI và tải canary. Tại sao `-d64` không giúp?

**Bài 6 — Struct layout:** Giao thức binary từ app C cũ ghi raw struct chứa `long` và con trỏ. Mô tả vì sao đọc bằng Java x64 trên Linux/Windows có thể sai, và thiết kế format dùng fixed-width integer và schema version.

**Bài 7 — OCI image:** Một Docker manifest có `linux/amd64` và `linux/arm64`, nhưng Dockerfile copy cùng một `libcodec.so` x86-64 cho cả hai. Hãy chỉ ra lỗi và đề xuất pipeline xuất đúng native variant cho mỗi platform.

**Bài 8 — JDK chọn bản nào?:** Một doanh nghiệp cần hỗ trợ bảo mật dài, máy chủ Linux x64, muốn dùng Java 25 LTS. Hãy liệt kê bằng chứng chọn vendor/update, OS support, native artifacts và JDK patch policy.

**Bài 9 — Thiết bị cố định:** Một thiết bị y tế/thiết bị công nghiệp chỉ có x86 32-bit và driver cũ. Thiết kế adapter/process 32-bit giao tiếp với dịch vụ Java 64-bit; xác định protocol, security, offline và rollback requirements.

**Bài 10 — SLO:** Sau khi chuyển Java 21 x86 32-bit sang Java 27 x64, heap RSS tăng và p99 giảm. Vì sao không thể kết luận mức thay đổi này chỉ do bitness? Bạn sẽ giữ cố định hoặc đo riêng những yếu tố JVM/GC/CPU/OS nào?

## 18. Tổng kết áp dụng hiện nay

Đối với bài học “**Lập kế hoạch chuyển sang x64 hoặc kiến trúc được bản phân phối hỗ trợ**”, câu trả lời ở **tháng 11/2026** phải bắt đầu từ sự thật: **JDK 24/JEP 479 đã xóa Windows x86 32-bit; JDK 24/JEP 501 deprecate Linux x86 32-bit; JDK 25/JEP 503 đã xóa toàn bộ cổng HotSpot x86 32-bit còn lại**. Không tiếp tục dạy `--with-target-bits=32` như cách xây HotSpot JDK 27, không trình bày việc xóa cổng như một dự báo còn chưa xảy ra.

Lựa chọn chính cho ứng dụng Java mới là **x64 hoặc AArch64 có hỗ trợ chính thức từ JDK vendor/OS**, với kế hoạch kiểm kê JVM, JNI/FFM/native binaries, ABI/data formats, đóng gói OCI/`jlink`/`jpackage`, kiểm thử hiệu năng và rollout/rollback. Giữ thiết bị 32-bit chỉ dưới dạng **ngoại lệ có cô lập**, hoặc đánh giá Zero/vendor fork với các điều kiện hỗ trợ và benchmark riêng.

**Java bytecode portable không đồng nghĩa native runtime portable.** Kế hoạch được coi là hoàn thành khi JDK binary, thư viện native, dữ liệu, bảo mật và SLO đều được **xác minh trên kiến trúc đích**, chứ không chỉ khi `java -version` in ra số phiên bản mới.

## 19. Nguồn chính thức và tài liệu kiểm chứng

1. [OpenJDK — JEP 449: Deprecate the Windows 32-bit x86 Port for Removal](https://openjdk.org/jeps/449) — mốc deprecation ở JDK 21.
2. [OpenJDK — JEP 479: Remove the Windows 32-bit x86 Port](https://openjdk.org/jeps/479) — Windows x86 32-bit bị xóa khỏi mã nguồn/build support ở JDK 24.
3. [OpenJDK — JEP 501: Deprecate the 32-bit x86 Port for Removal](https://openjdk.org/jeps/501) — cảnh báo ở JDK 24 cho phần còn lại, chủ yếu Linux x86 32-bit.
4. [OpenJDK — JEP 503: Remove the 32-bit x86 Port](https://openjdk.org/jeps/503) — loại bỏ hoàn toàn cổng HotSpot x86 32-bit từ JDK 25.
5. [Inside.java — The Arrival of Java 24](https://blogs.oracle.com/java/the-arrival-of-java-24) — giải thích JEP 479/501 trong JDK 24.
6. [Inside.java — What's New in JDK 25 in 2 Minutes](https://inside.java/2025/10/17/new-in-jdk-25-2-mins/) — xác nhận JEP 503 được đưa vào JDK 25.
7. [Red Hat — OpenJDK/Temurin 25: Deprecated and Unsupported Capabilities](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html/release_notes_for_eclipse_temurin_25/openjdk-temurin25-deprecated-unsupported-features) — trạng thái các cổng Windows/Linux 32-bit và Zero port.
8. [Oracle — JDK 27 Certified System Configurations](https://www.oracle.com/java/technologies/javase/products-doc-jdk27certconfig.html) — hệ điều hành/CPU được chứng nhận, chỉ JVM 64-bit.
9. [Oracle — Java Downloads](https://www.oracle.com/java/technologies/downloads/) — JDK 25 LTS, JDK 27, gói kiến trúc được phân phối chính thức.
10. [Oracle — Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — khung vòng đời hỗ trợ/security updates theo vendor.
11. [Oracle — Installation of the JDK on Linux (JDK 27)](https://docs.oracle.com/en/java/javase/27/install/installation-jdk-linux-platforms.html) — các gói Linux x64/AArch64 và OS requirements.
12. [Oracle — JDK 27 jpackage Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jpackage.html) — native installers phải build trên platform đích, không hỗ trợ cross-platform packaging.
13. [Oracle — JDK 27 jlink Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jlink.html) — tạo custom runtime images từ modules.
14. [Oracle — JDK 27 java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — `-XshowSettings`, launcher/runtime diagnostics.
15. [Oracle — ValueLayout API (JDK 27)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/ValueLayout.html) — quan sát native address layout và FFM memory layout.
16. [OpenJDK — JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454) — native interop chuẩn từ JDK 22.
17. [OpenJDK — JEP 472: Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472) — native-access policy JDK 24+.
18. [OpenJDK — JEP 498: Warn upon Use of Memory-Access Methods in sun.misc.Unsafe](https://openjdk.org/jeps/498) — di trú khỏi memory-layout assumptions không được hỗ trợ.
19. [OpenJDK — JEP 534: Compact Object Headers by Default](https://openjdk.org/jeps/534) — JDK 27 có layout object 64-bit khác, cần benchmark trên bản đích.
20. [Oracle — JDK 27 Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html) — bối cảnh các thay đổi runtime của JDK 27.

> **Giới hạn học thuật:** Các lệnh, Docker image tags, source files và metadata trong bài là ví dụ; phải kiểm tra trên hệ thống thật trước khi triển khai. Bài thuộc bước viết nội dung **STEP 4**, chưa bao gồm chạy build, kiểm thử native libraries, benchmark trên target hardware hoặc vòng Content QA chuyên môn STEP 6.
