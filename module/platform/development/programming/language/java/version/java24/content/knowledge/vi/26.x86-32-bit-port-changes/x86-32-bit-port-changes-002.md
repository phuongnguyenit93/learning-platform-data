# JEP 501: Deprecate for removal đối với 32-bit x86 port còn lại

## 1. Vì sao JEP 501 quan trọng khi học Java 24 ngày nay?

**JEP 501 — Deprecate the 32-bit x86 Port for Removal** là thay đổi về **nền tảng thực thi và khả năng build HotSpot**, không phải tính năng cú pháp Java hay API cho lập trình viên. JEP này được đưa vào **JDK 24**, đánh dấu **Linux x86 32-bit port còn lại** là *deprecated for removal*: bộ mã và cấu hình build của port còn tồn tại ở JDK 24 nhưng được thông báo sẽ bị loại bỏ.

Điểm phải cập nhật khi đọc lại tài liệu Java 24 trong năm 2026 là: điều “sẽ bị loại bỏ” của JEP 501 **đã trở thành sự thật từ JDK 25**. **JEP 503 — Remove the 32-bit x86 Port** đã loại bỏ **mã nguồn và hỗ trợ build cho HotSpot x86 32-bit port** từ JDK 25. Do đó, trên **JDK 25 LTS, 26 và 27**, không được tiếp tục hướng dẫn người học build hoặc chạy một **HotSpot x86 32-bit port chính thức** như thể nó vẫn được duy trì.

Trong phạm vi module `JAVA_VERSION_JAVA24`, bài này phục vụ mục tiêu **hiểu thay đổi ở JDK 24, phân biệt deprecated và removed, rồi lập kế hoạch nâng cấp hiện hành**. Nếu dự án có ứng dụng Java, JNI/DLL 32-bit hoặc hệ thống công nghiệp cũ, hiểu đúng phạm vi của “32-bit x86 port” sẽ giúp tránh các quyết định sai trong triển khai.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **CPU 32/64-bit**, **hệ điều hành 32/64-bit**, **JVM 32/64-bit**, **bytecode Java**, **native binary** và **port HotSpot**.
2. Trình bày đúng dòng thời gian JEP 449 → JEP 479, JEP 501 → JEP 503.
3. Giải thích tại sao **JDK 24 vẫn còn Linux x86 32-bit port ở tình trạng deprecated**, nhưng **JDK 25–27 đã bỏ port đó**.
4. Phân biệt HotSpot port chuyên cho x86 32-bit với **Zero VM** (architecture-agnostic interpreter) còn có thể được một số bản dựng cung cấp.
5. Kiểm kê ứng dụng có phụ thuộc 32-bit thật hay chỉ đang sử dụng JAR bytecode có thể chạy trên JVM 64-bit.
6. Nhận diện rủi ro **JNI, ABI, DLL/SO, memory model, container image và driver** khi chuyển sang 64-bit.
7. Tạo một chương trình Java kiểm tra runtime/architecture, xây dựng ma trận CI và lập kế hoạch chuyển đổi có rollback.
8. Không áp dụng các tùy chọn build **lịch sử của JDK 24** cho JDK 25–27 hoặc đề xuất runtime không còn được hỗ trợ.

## 2. Trạng thái chính xác qua các bản JDK

| Phiên bản | JEP | Điều thực sự xảy ra | Ý nghĩa hiện tại |
| --- | --- | --- | --- |
| **JDK 21** | [JEP 449](https://openjdk.org/jeps/449) | Đánh dấu **Windows x86 32-bit port** để loại bỏ. | Bối cảnh lịch sử của Windows 32-bit; không nên coi đó là port được bảo đảm còn ở JDK mới. |
| **JDK 24** | [JEP 479](https://openjdk.org/jeps/479) | **Loại bỏ Windows x86 32-bit port** khỏi mã nguồn/hệ thống build OpenJDK. | Không dùng JDK 24 OpenJDK chính thống để build HotSpot Windows x86 32-bit. |
| **JDK 24** | **[JEP 501](https://openjdk.org/jeps/501)** | **Deprecated for removal đối với Linux x86 32-bit port** — port x86 32-bit cuối cùng còn lại ở OpenJDK. | Quan sát/lập kế hoạch di trú; tính năng **chưa bị xóa ngay ở JDK 24**. |
| **JDK 25 LTS** | **[JEP 503](https://openjdk.org/jeps/503)** | **Loại bỏ Linux x86 32-bit HotSpot port** và các hỗ trợ build liên quan. | Không có cách bật lại HotSpot x86 32-bit port bằng một JVM flag. |
| **JDK 26** | Tiếp nối JEP 503 | Port x86 32-bit đã bị loại bỏ từ JDK trước. | Chọn nền tảng hỗ trợ, thường là **x86-64** hoặc **AArch64**, thay vì chờ port x86 32-bit quay lại. |
| **JDK 27** | Tiếp nối JEP 503 | Trạng thái loại bỏ vẫn áp dụng. | Xác minh hỗ trợ theo **JDK vendor, OS và kiến trúc**, không dùng hướng dẫn JDK 24 deprecated như trạng thái hiện hành. |

**Mốc đối chiếu: 29/11/2026.** JEP 501 là bài học **JDK 24**, còn **quyết định phát triển/triển khai ngày nay phải tính đến JEP 503 đã thực hiện ở JDK 25**.

Đọc theo dòng thời gian:

```mermaid
flowchart LR
    A["JDK 21\nJEP 449\nWindows x86-32: deprecated"] --> B["JDK 24\nJEP 479\nWindows x86-32: removed"]
    B --> C["JDK 24\nJEP 501\nLinux x86-32: deprecated"]
    C --> D["JDK 25 LTS\nJEP 503\nLinux x86-32: removed"]
    D --> E["JDK 26–27\nKhông còn HotSpot x86-32 port chính thống"]
    E --> F["Giải pháp: x86-64 / nền tảng khác;\nZero tùy bản dựng"]
```

### 2.1. Deprecated for removal khác removed như thế nào?

**Deprecated for removal** trong bối cảnh port có nghĩa là:

- Dự án thông báo **không còn bảo đảm hướng duy trì lâu dài**.
- Người dùng và người quản lý bản phân phối cần **chuyển đổi**.
- Mã nguồn/build logic của port có thể vẫn tồn tại trong **phiên bản được đánh dấu**.
- Việc tiếp tục dùng port đó có rủi ro support, security updates và tương thích tính năng mới.

**Removed** có nghĩa là:

- Mã nguồn/hỗ trợ build của port được **loại khỏi OpenJDK upstream**.
- Không thể giải quyết bằng việc thêm một flag ở `java` launcher.
- Không có lý do giả định sẽ có binary HotSpot x86 32-bit từ bản dựng upstream JDK 25–27.
- Các bản dựng riêng, fork hoặc các nhánh bảo trì cũ phải được đánh giá **riêng** về nguồn gốc, bảo mật và hỗ trợ; chúng không phải port upstream được khôi phục.

**Không được nhầm:** “Deprecated for removal” ở JDK 24 **không giống** một lời cảnh báo biên dịch dành cho một Java method đánh dấu `@Deprecated`. JEP 501 chủ yếu thay đổi **khả năng build và support nền tảng**.

## 3. Thế nào là một x86 32-bit port?

Một **JDK port** là tập hợp mã, cấu hình build, runtime và phần phụ thuộc hệ điều hành/CPU cho phép JVM chạy trên một nền tảng. Với HotSpot, phần việc có thể gồm:

- Mã máy và calling convention cho CPU.
- Các interpreter/JIT backends phù hợp kiến trúc.
- Hỗ trợ stack, register, safepoints, thread scheduling, signal handlers.
- Atomic instructions, memory barriers và GC.
- JNI/native calling convention và runtime linking.
- Kiểm thử trên OS/ABI/toolchain tương ứng.

**x86 32-bit**, còn gọi **IA-32**, `i386`, `i686` hoặc `x86-32` tùy ngữ cảnh, sử dụng ABI/process 32-bit. **x86-64** thường được nhận diện là `amd64` hoặc `x86_64` trên nhiều hệ thống. Đây là hai target **khác nhau**, dù một CPU x86-64 thường có thể hỗ trợ chế độ chạy mã 32-bit khi OS có compatibility layer thích hợp.

### 3.1. Sáu lớp cần phân biệt

| Lớp | Ví dụ | Có được quyết định bởi `javac --release` không? |
| --- | --- | --- |
| **CPU architecture** | x86 32-bit, x86-64, AArch64 | **Không.** Phần cứng. |
| **OS kernel/userland** | Linux i386, Linux x86-64, Windows x64 | **Không.** Hệ điều hành và runtime libraries. |
| **JVM executable** | HotSpot 64-Bit Server VM, Zero VM | **Không.** Binary do JDK vendor build. |
| **Java class files** | Bytecode class version tương ứng `--release 24`/`25` | **Có** cho mức bytecode/API, **không phải CPU architecture**. |
| **Native libraries** | `.so`, `.dll`, `.dylib` 32-bit/64-bit | **Không.** Do C/C++/Rust/native toolchain build. |
| **Deployment image** | Container `linux/amd64` hoặc một image 32-bit đặc biệt | **Không.** Do platform/manifest và package runtime quyết định. |

Một JAR Java SE thông thường **không phải “JAR 32-bit” hay “JAR 64-bit”** chỉ vì được biên dịch trên máy 32-bit. **Java bytecode được thiết kế độc lập kiến trúc**, nhưng khả năng **chạy** còn phụ thuộc JDK version, Java API, runtime đủ hỗ trợ và native libraries đi kèm.

Ví dụ một JAR được build bằng `javac --release 24` có thể được chạy trên một **JDK 24+ tương thích** trên Linux x86-64 hoặc AArch64, miễn API, classpath, module, flags và dependencies phù hợp. Nó **không thể** được biến thành HotSpot x86 32-bit trên JDK 27 bằng cách đổi `--release`.

### 3.2. “32-bit” không nói hết khả năng chạy Java

Một số cấu hình cụ thể:

- **CPU x86 32-bit + OS x86 32-bit**: không chạy được JVM x86-64. Với JDK 25+, phải xem xét **Zero 32-bit nếu bản dựng có hỗ trợ** hoặc môi trường/thiết bị thay thế.
- **CPU x86-64 + OS 32-bit**: phần cứng có 64-bit nhưng userland/OS hiện tại không tự nhiên chạy được JVM 64-bit; thường phải **nâng/cài OS x86-64** trước.
- **CPU x86-64 + OS x86-64**: là hướng khuyến nghị cho JDK hiện hành; kiểm tra DLL/SO/JNI là 64-bit.
- **Windows x64 chạy một chương trình 32-bit qua WOW64**: không có nghĩa JVM 64-bit có thể **load DLL 32-bit trong cùng process**.
- **ARM32** là kiến trúc **khác x86-32**; JEP 503 không tuyên bố xóa mọi port 32-bit của tất cả kiến trúc. Hỗ trợ cụ thể của ARM32 hoặc những kiến trúc khác tùy dự án/vendor.

**Khả năng chạy chương trình** và **hiệu năng/khả năng triển khai sản phẩm** là hai câu hỏi cần kiểm thử riêng.

## 4. Vì sao OpenJDK ngừng duy trì HotSpot x86 32-bit?

Trong nhiều năm, việc duy trì riêng một port 32-bit có chi phí kỹ thuật lớn so với mức độ sử dụng giảm dần:

1. **CPU instruction/register model** khác x86-64, dẫn đến mã xử lý JIT, interpreter, calling convention và assembly riêng.
2. **Garbage collectors và memory model** phải được kiểm thử trên kiến trúc 32-bit, gồm pointer width, atomic operations và memory layout.
3. **Tính năng JDK mới** như virtual threads, FFM và Vector API có những yêu cầu nền tảng/backends khác nhau; việc giữ port ít được dùng có thể làm chậm tiến độ phát triển.
4. **Hệ điều hành và toolchains** 32-bit ngày càng ít được các môi trường production hiện đại hỗ trợ.
5. **Tăng số lượng cấu hình CI** và khó có đủ người maintain, test, security/backport cho một port ít dùng.

Đây là **quyết định phân bổ nguồn lực và hỗ trợ nền tảng của OpenJDK**, **không phải** bằng chứng rằng CPU 32-bit bỗng không thể thực thi Java bytecode về mặt lý thuyết.

Các chức năng Java 24 khác trong module học — chẳng hạn **Stream Gatherers**, **Class-File API**, cải tiến **virtual threads**, **AOT class loading** hay **ML-KEM** — có trạng thái chuẩn hóa **độc lập** với vấn đề port. Tuy vậy, **khả năng thực thi và mức hiệu năng của chúng vẫn phụ thuộc JVM/OS/CPU được hỗ trợ**. Ví dụ một tính năng đã final không đồng nghĩa được mọi kiểu JVM trên mọi kiến trúc hỗ trợ tối ưu như nhau.

## 5. Vị trí của Zero VM sau JEP 503

Điểm dễ hiểu sai nhất: **JEP 503 loại bỏ HotSpot x86 32-bit port chuyên biệt, không xóa tất cả khả năng thực thi Java trên CPU x86 32-bit.**

OpenJDK còn có **Zero interpreter / Zero VM**, một triển khai **architecture-agnostic** sử dụng cách diễn giải bytecode thay vì backend JIT chuyên biệt cho từng CPU. Theo JEP 501/503, sau khi bỏ các x86 32-bit ports, **Zero** là con đường còn lại trong OpenJDK để chạy Java trên các máy x86 32-bit **nếu có bản dựng tương ứng**.

| Tiêu chí | HotSpot x86 32-bit port cũ | Zero VM x86 32-bit |
| --- | --- | --- |
| Trạng thái upstream từ JDK 25 | **Đã loại bỏ** (JEP 503). | Cơ chế interpreter có thể được build/duy trì trên nền tảng phù hợp. |
| Backend thực thi | Port chuyên biệt cho x86 32-bit, có thành phần JVM/JIT/platform-specific. | **Diễn giải bytecode**, không có backend JIT HotSpot x86 32-bit tương đương. |
| Mục đích | JVM hiệu năng cao cho 32-bit x86 trong các JDK trước đây. | Khả năng thực thi/kiểm thử portability trên các kiến trúc không có HotSpot port. |
| Hiệu năng | Có thể tối ưu bằng JIT và intrinsics của port. | **Thường chậm hơn đáng kể** ở workload CPU-bound so với JVM JIT; phải đo. |
| Tính sẵn có | Không thể build từ upstream JDK 25–27 bằng flag cũ. | **Phụ thuộc bản dựng, distro, OS/ABI và vendor**; không giả định có sẵn. |
| Tính năng đặc biệt | Theo những giới hạn của port trước khi bị bỏ. | Một số tối ưu JIT, intrinsics hoặc VM features không hoạt động/tối ưu như HotSpot JIT. |

**Không nên trình bày Zero là lựa chọn “nâng cấp trực tiếp, nhanh tương đương và luôn có binary chính thức”.** Nếu triển khai thực tế, hãy xác minh bản dựng, chính sách security update và đo latency/throughput/CPU/GC/memory trên thiết bị đích.

### 5.1. `-Xint` trên JVM 64-bit có phải Zero 32-bit không?

**Không.** `-Xint` yêu cầu JVM hiện tại chỉ chạy ở chế độ interpreted, nhưng **không đổi kiến trúc của JVM executable**.

```bash
# Chỉ đổi chế độ thực thi của JVM đang chạy, không biến x64 thành x86-32.
java -Xint -version
```

Nếu `java` đang là JVM 64-bit, nó **vẫn là một tiến trình 64-bit** dù chạy `-Xint`. Lệnh đó không mang lại hỗ trợ cho một hệ điều hành 32-bit hay cho phép load thư viện native 32-bit.

### 5.2. Khi nào cân nhắc Zero?

Chỉ cân nhắc nếu **thật sự không thể thay thế thiết bị x86 32-bit** hoặc cần tạm chạy một workload Java giới hạn trong quá trình chuyển đổi; đồng thời phải có:

- Vendor hoặc quy trình build có khả năng cung cấp **Zero runtime tương thích**, đang được duy trì/bản vá bảo mật.
- Không có đòi hỏi hiệu năng JIT mà Zero không đáp ứng trong ngân sách CPU/latency.
- Dependency Java, native binary và các GC/runtime services cần dùng đã được test.
- Giới hạn memory của tiến trình 32-bit phù hợp với live set của ứng dụng.
- Phương án thay thế dài hạn và kế hoạch ngừng phụ thuộc phần cứng cũ.

Đối với sản phẩm mới, **ưu tiên 64-bit** thay vì thiết kế xoay quanh một bản dựng Zero hiếm gặp.

## 6. Kiểm tra JVM đang dùng kiến trúc nào

**Không chỉ xem CPU**. Trong một máy hoặc container x86-64 có thể có **JVM, JDK launcher và native libraries từ kiến trúc khác**. Khi audit, cần ghi nhận cả CPU/OS, JVM, JAR và binary native.

### 6.1. Các lệnh Java đa nền tảng

```bash
java -version
java -XshowSettings:properties -version
javac -version
```

Trong output, quan tâm:

- **`java.version` và `java.vendor`**: bản runtime và nhà cung cấp.
- **`os.name` và `os.arch`**: tên hệ điều hành, nhận dạng kiến trúc do JVM báo; giá trị có thể là `x86`, `i386`, `amd64`, `x86_64`, `aarch64` tùy nền tảng.
- **`java.vm.name`**: tên VM (ví dụ HotSpot Server, OpenJDK Zero).
- **`java.home`**: runtime image nào đang được sử dụng.
- **`sun.arch.data.model`**: nhiều bản HotSpot cho biết `32`/`64`, nhưng đây là **system property không thuộc hợp đồng Java SE ổn định**, không nên viết ứng dụng phụ thuộc cứng vào nó.

**`os.arch=amd64` không có nghĩa Java source code đã được biên dịch “cho AMD”**; đó là kiến trúc runtime, không phải mã bytecode.

### 6.2. Ví dụ Java độc lập: `RuntimeArchitectureProbe.java`

Tạo một file trong môi trường thực hành:

```java
public final class RuntimeArchitectureProbe {
    private static void print(String key) {
        String value = System.getProperty(key, "(not exposed)");
        System.out.println(key + " = " + value);
    }

    public static void main(String[] args) {
        System.out.println("Runtime JDK = " + Runtime.version());
        print("java.vendor");
        print("java.vm.name");
        print("java.vm.info");
        print("java.home");
        print("os.name");
        print("os.arch");
        print("sun.arch.data.model");

        System.out.println("Available processors = "
                + Runtime.getRuntime().availableProcessors());
        System.out.println("Max heap bytes = "
                + Runtime.getRuntime().maxMemory());
    }
}
```

Chạy bằng JDK có hỗ trợ chương trình:

```bash
javac --release 24 RuntimeArchitectureProbe.java
java RuntimeArchitectureProbe
```

Trên JDK 25–27, chương trình này **không cần preview**; `--release 24` ở đây chỉ xác định **API/bytecode baseline** cho ví dụ và **không chọn kiến trúc CPU**.

Output có thể trông như sau (**minh họa, không phải kết quả đã chạy**):

```text
Runtime JDK = 27+...
java.vendor = ...
java.vm.name = OpenJDK 64-Bit Server VM
java.vm.info = mixed mode, sharing
java.home = ...
os.name = Linux
os.arch = amd64
sun.arch.data.model = 64
Available processors = ...
Max heap bytes = ...
```

**Không hardcode chuỗi `OpenJDK 64-Bit Server VM`** làm điều kiện an toàn: tên VM/`os.arch` có thể khác theo nhà cung cấp. Dùng các giá trị này để **quan sát**; khi vận hành cần đối chiếu với kiến trúc binary thực tế.

### 6.3. Linux: xem OS, kernel và executable

```bash
uname -m
getconf LONG_BIT

# Xác minh ELF binary của launcher Java thực sự đang được gọi:
command -v java
file "$(readlink -f "$(command -v java)")"
```

- `uname -m` nói về kiến trúc do kernel báo, **không đủ để chứng minh JVM bitness**.
- `getconf LONG_BIT` đo data model theo môi trường/libc mà lệnh chạy, **không chứng minh process Java dùng cùng bitness**.
- `file` trên launcher đã resolve symlink cho thấy ELF class/architecture; JVM có thể còn dùng các shared libraries riêng, nên khi kiểm thử sâu cần xem VM binary thực tế.
- Trong **container**, chạy các lệnh ở **bên trong image/runtime container**; host có thể khác.

Khi có JNI shared libraries:

```bash
file libsensor.so
file libcodec.so
```

Một JVM 64-bit cần các thư viện native có **cùng process ABI/bitness phù hợp**. Ví dụ một `ELF 32-bit` thư viện không thể được nạp trực tiếp vào tiến trình Linux JVM `ELF 64-bit`.

### 6.4. Windows: kiểm tra runtime và DLL

Trong PowerShell:

```powershell
where.exe java
java -version
java -XshowSettings:properties -version
(Get-CimInstance Win32_OperatingSystem).OSArchitecture
```

Các lệnh trên lần lượt cho biết Java launcher có thể được tìm ở đâu, VM/reporting và **OS bitness**. Nếu ứng dụng dùng DLL/JNI, dùng công cụ như `dumpbin /headers` (Visual Studio Build Tools) hoặc công cụ phân tích PE đáng tin cậy để kiểm tra **Machine = x86/x64/ARM64** của DLL.

**Windows x64 hỗ trợ chạy một số ứng dụng 32-bit trong tiến trình riêng**, nhưng không cho phép **một tiến trình JVM x64 nạp trực tiếp DLL x86**. Sự khác biệt đó là rào cản kỹ thuật quan trọng của migration.

## 7. Những gì vẫn chạy khi chuyển từ JVM 32-bit sang 64-bit

Đối với ứng dụng Java SE thông thường, nhiều loại mã **giữ nguyên**:

- Class files/`.jar` chứa bytecode của chương trình không có native dependencies.
- Các phép toán nguyên thủy `int` vẫn 32 bit, `long` vẫn 64 bit theo ngôn ngữ Java.
- `String`, collections, concurrency, Streams, IO, JDBC theo API chuẩn vẫn có cùng ý nghĩa logic.
- Class-File API và các Java features final/preview/incubator được quyết định theo **JDK version**, không phải số bit của file JAR.
- Mã không tự giả định memory address/field offset/hardware alignment thường dễ chuyển hơn.

Tuy nhiên **không đồng nghĩa không cần kiểm thử**. Tốc độ, footprint, GC, reference width, direct memory, native memory và cách load shared libraries có thể khác.

### 7.1. Vì sao heap/object footprint có thể thay đổi?

HotSpot trên 64-bit có object references và nội bộ pointer representation khác process 32-bit. Nhiều bản HotSpot 64-bit sử dụng **compressed oops** và **compact object headers** để giảm footprint; từ JDK 27, compact headers được bật mặc định theo **JEP 534**. Nhưng không thể dùng một tỷ lệ cố định để suy ra RAM sẽ tăng/giảm.

Một số điều phải đo:

1. **Live heap bytes** và allocation rate dưới workload đại diện.
2. **Shallow object sizes, field padding, arrays** và compressed-reference behavior nếu có nhiều object nhỏ.
3. **RSS/committed heap/direct memory** so với RAM và cgroup container.
4. GC pause/throughput, native thread stack và số threads.
5. Đặc tính dữ liệu: ứng dụng có mã hóa kích thước pointer vào định dạng file/network hay không.

**Không dùng `-XX:-UseCompressedOops` hoặc chỉnh object alignment tùy tiện** để “bắt chước 32-bit” trong production. Việc đó có thể làm tăng RAM và gây regression.

### 7.2. `int` và `long` không đổi kích thước khi JVM đổi bitness

```java
public final class PrimitiveWidthsDemo {
    public static void main(String[] args) {
        System.out.println("int bits = " + Integer.SIZE);
        System.out.println("long bits = " + Long.SIZE);
        System.out.println("char bits = " + Character.SIZE);
    }
}
```

Kết quả trên JVM Java tương thích, bất kể bitness:

```text
int bits = 32
long bits = 64
char bits = 16
```

**Kích thước primitive theo Java không phụ thuộc kiến trúc CPU**. Điều có thể thay đổi là **độ dài pointer/địa chỉ, native structs, object header, alignment và cách mã máy được JIT biên dịch**.

## 8. Rủi ro lớn nhất: JNI, C ABI và thư viện native 32-bit

Một ứng dụng Java có thể nhìn như “Java thuần”, nhưng vẫn dùng native code qua JNI, JNA, FFM, thư viện xử lý ảnh, driver thiết bị, thư viện mã hóa, codec hay binary proprietary.

### 8.1. JVM không nạp được native binary khác bitness

```text
Trường hợp A — phù hợp:
  JVM Linux x86-64 (64-bit)
       |
       +--> libdevice.so (ELF 64-bit x86-64)  [có thể nạp nếu ABI/deps hợp lệ]

Trường hợp B — không phù hợp:
  JVM Linux x86-64 (64-bit)
       |
       +--> libdevice.so (ELF 32-bit x86)     [KHÔNG nạp trực tiếp được]

Trường hợp C — cùng host nhưng tách process:
  JVM x86-64 (64-bit) --IPC/network--> Helper x86-32 (32-bit)
                                          |
                                          +--> libdevice.so (ELF 32-bit)
```

Trong trường hợp B, bạn có thể gặp lỗi kiểu `UnsatisfiedLinkError` hoặc thông báo binary sai ELF class/ABI. **Không sửa được bằng `--add-opens`, `--enable-preview` hoặc `-Djava.library.path`** nếu lỗi gốc là bất tương thích kiến trúc.

Giải pháp ưu tiên:

1. **Tìm bản native library 64-bit** được vendor hỗ trợ, đúng OS/architecture.
2. **Build lại C/C++/Rust code cho 64-bit** với compiler, ABI và dependencies phù hợp.
3. Nếu thư viện có thể sửa đổi: **kiểm toán pointer arithmetic, native struct layout, integer casts, alignment và callback signatures**.
4. Nếu không có 64-bit lib: **tách thiết bị/driver thành một process 32-bit** trên hệ thống được hỗ trợ và giao tiếp bằng IPC/network có kiểm soát.
5. Đánh giá phương án **thay thiết bị, SDK hoặc giao thức giao tiếp**, tránh mắc kẹt vĩnh viễn vào JVM/OS cũ.

### 8.2. Các lỗi thường phát sinh khi recompile C/JNI

| Lỗi | Nguyên nhân điển hình | Hướng sửa |
| --- | --- | --- |
| Truyền `void*` vào `int` trong C | Pointer 64-bit bị cắt xuống 32-bit. | Dùng kiểu con trỏ gốc, hoặc `uintptr_t` khi cần biểu diễn số tương ứng; không cast mất bit. |
| Lưu pointer vào Java `int` | `int` Java luôn 32-bit, không chứa địa chỉ 64-bit. | Nếu API thực sự phải giữ native handle, dùng `long`/`jlong` và conversion được kiểm chứng; tốt hơn là handle opaque do library quản lý. |
| Sai cấu trúc `struct` trên hai ABI | Alignment/padding và kích thước native types khác nhau. | Định nghĩa wire format rõ ràng, dùng field types cố định, kiểm tra `sizeof`/`offsetof` trong native tests. |
| Giả định `long` C luôn 64-bit | Linux LP64 và Windows LLP64 khác nhau. | Dùng `stdint.h` (`int32_t`, `int64_t`, `uintptr_t`) theo dữ liệu thực. |
| JNI symbol/signature sai | Java method/native binary không cùng ABI. | Dùng `javac -h`, kiểm tra exported symbols/calling convention. |
| Driver chỉ có `.dll` x86 hoặc `.so` i386 | Không có native binary tương thích JVM x64. | Vendor 64-bit SDK, build lại hoặc tách process. |
| Sai native struct layout khi dùng FFM | `MemoryLayout` khai báo không khớp ABI đích. | Test integration trên OS/architecture thực, dùng ABI-aware layouts. |
| Runtime cố dùng `java.library.path` trỏ tới lib 32-bit | Tìm đúng file nhưng bản thân file không thể nạp. | Kiểm tra bitness bằng `file`/PE tools và thay binary. |
| Dữ liệu file lưu raw pointer/endianness | Định dạng cũ gắn vào process/ABI. | Chuyển sang schema có version, integer width và byte order tường minh. |

**Không lưu raw process memory addresses vào database/JSON như identifiers ổn định.** Ngay cả trên cùng kiến trúc, ASLR, GC, process restart và native allocation thay đổi địa chỉ.

### 8.3. Native access restriction vẫn là chủ đề riêng

Trên JDK 24+, **JEP 472** có cơ chế cấp quyền cho JNI/FFM restricted operations qua `--enable-native-access`. Đây **không phải** giải pháp cho một native binary 32-bit bị nạp vào JVM 64-bit. Một ứng dụng có thể đồng thời gặp:

- JNI native access warning vì module chưa được cấp quyền.
- `UnsatisfiedLinkError` vì binary/ABI không phù hợp.
- Lỗi runtime do thư viện chưa được cập nhật cho JDK mới.

Hãy kiểm tra và sửa **từng nguyên nhân**, không gom tất cả thành “JEP 501 làm JNI hỏng”.

## 9. Vì sao không thể dùng cờ build JDK 24 để khôi phục port trên JDK 25?

Khi JEP 501 được thực hiện trong **JDK 24**, một người maintain bản dựng OpenJDK trên Linux x86 32-bit có thể gặp thông báo từ `configure`:

```text
configure: error: The 32-bit x86 port is deprecated
and may be removed in a future release.
```

Ở giai đoạn **JDK 24**, tùy chọn:

```bash
# CHỈ DÙNG ĐỂ HIỂU LỊCH SỬ XÂY DỰNG JDK 24.
# KHÔNG khuyến nghị cho hệ thống mới, KHÔNG dùng với JDK 25+.
bash ./configure --enable-deprecated-ports=yes
```

cho phép người build **xác nhận chấp nhận rủi ro deprecated port** để tiếp tục cấu hình source tree còn hỗ trợ port ấy. Nó không làm port trở thành stable, cũng không tự tạo một môi trường production được hỗ trợ.

**Tuyệt đối không hướng dẫn dùng `--enable-deprecated-ports=yes` để build lại HotSpot x86 32-bit từ OpenJDK 25/26/27:** JEP 503 **đã xóa mã/hỗ trợ port**, nên cờ cấu hình của JDK 24 **không thể tái sinh** những thành phần đã bị loại bỏ.

Cũng không nhầm cờ **`bash ./configure` ở quá trình build JDK từ source** với một **`java` runtime flag**. Người chỉ chạy JAR trong production thông thường **không có lý do sử dụng configure**.

### 9.1. Những mẹo không hiệu quả

| Mẹo được đề xuất | Vì sao sai |
| --- | --- |
| `java -d32` hoặc `java -d64` trên JDK mới | Không phải lựa chọn hiện hành để đổi architecture; phải cài **JDK executable có kiến trúc đúng**. |
| `javac --release 24` rồi chạy JAR trên JVM x86-32 JDK 27 | `--release` chọn bytecode/API target, **không tạo JVM port**. |
| `-Xint` để giả lập Zero VM 32-bit | Chỉ đổi execution mode của VM hiện tại, **không đổi bitness**. |
| `--enable-deprecated-ports=yes` trên JDK 25 | Port upstream đã bị xóa theo JEP 503. |
| `--enable-native-access=ALL-UNNAMED` để load DLL x86 vào JVM x64 | Quyền native access không sửa được ABI/bitness mismatch. |
| Chạy Docker container `linux/386` trên host x64 rồi mong có Java 27 HotSpot x86-32 | Container không cung cấp một JVM port đã bị loại bỏ; vẫn cần image/binary tương ứng. |
| Tải JDK x86-32 từ nguồn không rõ ràng | Rủi ro supply chain, thiếu bản vá và không có cam kết tương thích. |

Không giải quyết một **nền tảng đã không còn được upstream hỗ trợ** bằng cách tắt warnings hoặc ép JIT flags của bản 64-bit.

## 10. Lộ trình di trú được khuyến nghị: ưu tiên 64-bit, Zero chỉ là phương án đặc biệt

### 10.1. Bước 1 — kiểm kê tài sản

Lập danh sách:

- Thiết bị/máy chủ: CPU x86 32-bit thật hay CPU x86-64 đang dùng OS 32-bit?
- JDK/JRE: vendor, version, bản vá, `java -version` và `java.vm.name`.
- Kiến trúc runtime: `os.arch`, binary ELF/PE, OS và container image.
- Ứng dụng: Java classes/JAR, libraries, plugins, service dependencies.
- Native dependencies: DLL/SO, JNI/JNA/FFM, driver, device SDK, custom C libraries.
- Ràng buộc vận hành: uptime, RAM, CPU, giao thức thiết bị, dữ liệu không thể di chuyển.
- Ràng buộc bảo mật: EOL của OS, khả năng nhận security updates và quyền truy cập thiết bị.

### 10.2. Bước 2 — phân loại trường hợp

| Hệ thống hiện tại | Hướng ưu tiên | Ghi chú |
| --- | --- | --- |
| CPU x86-64, OS 32-bit, Java app thuần | Cài/nâng **OS 64-bit + JDK được hỗ trợ**. | Có thể giữ phần lớn bytecode Java; test persistence, GC, startup, RAM. |
| CPU/OS 64-bit nhưng JDK/JNI 32-bit | Thay bằng **JDK 64-bit + native libraries 64-bit**. | Audit native ABI, file paths, SDK licensing, startup. |
| CPU x86 32-bit cũ, app yêu cầu cập nhật JDK thường xuyên | **Thay phần cứng/virtualize trên hạ tầng 64-bit** khi khả thi. | Kiểm tra driver/thiết bị và latency của lớp tích hợp. |
| Không thể nâng thiết bị, SDK chỉ 32-bit | **Tách helper 32-bit** có network/IPC protocol rõ ràng; Java service chính chạy 64-bit. | Cần security patch plan cho helper; tránh phụ thuộc vô thời hạn. |
| Không thể đổi thiết bị và workload nhỏ | Xem xét **Zero VM x86 32-bit có vendor hỗ trợ** như giải pháp tạm. | Benchmark thực tế, xác minh JDK version/security fixes và native dependencies. |
| Ứng dụng mới/không có ràng buộc 32-bit | Dùng **JDK 25 LTS hoặc JDK được hỗ trợ mới hơn trên 64-bit**. | Không thiết kế phụ thuộc port x86 32-bit đã bị loại bỏ. |

**Không khuyến nghị “cứ giữ nguyên JDK 24” như giải pháp lâu dài**: JDK 24 là non-LTS và tính năng JEP 501 đã deprecate port; khả năng duy trì bản vá và hỗ trợ thấp hơn lựa chọn được bảo trì. Nếu tạm giữ một runtime cũ để chuyển đổi, cần deadline, risk acceptance và phân đoạn mạng/phân quyền phù hợp.

### 10.3. Bước 3 — làm proof of concept

Thay vì đổi toàn bộ hệ thống ngay:

1. Chọn một **dịch vụ/thiết bị đại diện** với đủ loại dependency.
2. Chạy trên **JDK x86-64 được hỗ trợ**; xác nhận Java version/API compatibility.
3. Nâng/build lại những thư viện native bắt buộc.
4. Chạy integration test với thiết bị thật hoặc mock có độ trung thực cao.
5. Đo request latency, CPU, RAM, GC pauses, startup và network/IPC overhead.
6. Test khôi phục sau lỗi, power cycle, process restart, rollback.
7. Sau khi POC đạt chuẩn, áp dụng theo nhóm môi trường với canary.

**Bản nâng cấp Java 24→25/27 có thể mang thêm thay đổi JDK khác** như AOT, Security Manager, native-access warnings hoặc compact headers. Để cô lập nguyên nhân sự cố, cần theo dõi cả **JDK version** và **kiến trúc runtime** thay vì quy mọi regression cho JEP 503.

## 11. Tách driver 32-bit ra khỏi tiến trình Java 64-bit

Trong nhiều hệ thống công nghiệp, chính **driver hoặc SDK thiết bị** buộc duy trì tiến trình 32-bit, không phải logic Java. Một chiến lược là tách chức năng độc quyền thành **helper service**:

```mermaid
flowchart LR
    A["Java 25+/27 x86-64\nApp / API / business logic"] -->|"IPC / HTTP / gRPC\nschema có version"| B["Helper process 32-bit\nhạ tầng được hỗ trợ"]
    B -->|"Native ABI 32-bit"| C["Legacy SDK / device driver"]
    B --> D["Logs, health checks,\nsecurity updates"]
    A --> E["TLS / authorization / retry\nobservability"]
```

### 11.1. Các yêu cầu tối thiểu cho helper

- **Giao thức dữ liệu rõ ràng**: dùng integer widths, endianness, string encoding và version; không truyền raw pointers/struct memory như serialization.
- **Authentication và authorization** cho IPC/network; không mở endpoint của thiết bị ra mạng công cộng.
- **Timeouts, retries và idempotency** để tránh thực hiện lệnh điều khiển/ghi dữ liệu hai lần khi kết nối đứt.
- **Process lifecycle** rõ: start/stop, watchdog/health checks, restart policy và log.
- **Bảo trì và security fixes**: nếu helper phải chạy trên OS cũ, cần kế hoạch cô lập/ràng buộc truy cập.
- **Đo latency** của IPC. Với device I/O chậm, overhead có thể chấp nhận; với vòng điều khiển hard real-time, một helper qua mạng có thể không phù hợp.
- **Khả năng thay thế sau này**: giao diện IPC không phụ thuộc vào chi tiết 32-bit, để có thể thay helper bằng driver hiện đại khi sẵn sàng.

Một helper 32-bit **không nhất thiết phải chạy Java**. Nếu SDK chỉ có thư viện C x86 32-bit, một helper C/C++ 32-bit có thể dễ đóng gói hơn so với tìm một JVM x86 32-bit còn được bảo trì.

### 11.2. Khi nào không nên tách process?

Nếu yêu cầu latency tuyệt đối khắt khe, direct memory sharing phức tạp hoặc proprietary driver không hỗ trợ phục vụ nhiều clients, tách IPC có thể làm thay đổi semantics. Khi đó cần thảo luận với vendor thiết bị và team vận hành: **nâng SDK/driver/hardware** có thể an toàn và kinh tế hơn so với dựng một protocol trung gian.

## 12. CI/CD và container: đừng chỉ thử trên máy lập trình

Một ứng dụng build thành công bằng `javac` không có nghĩa image chạy được trên tất cả kiến trúc.

### 12.1. Ma trận kiểm thử đề xuất

| Hạng mục | Linux x86-64 | Windows x64 | Linux AArch64 | Legacy x86 32-bit |
| --- | --- | --- | --- | --- |
| **JDK 25+/27 từ vendor được hỗ trợ** | Kiểm tra | Kiểm tra | Kiểm tra | **Không mong có upstream HotSpot x86 32-bit**; Zero chỉ khi vendor cung cấp |
| **Java unit tests** | Có | Có nếu hỗ trợ | Có nếu hỗ trợ | Chỉ khi có runtime khả thi và đang duy trì |
| **JNI/native libraries** | ELF 64-bit x86-64 | DLL x64 | ELF AArch64 | Binary x86 32-bit riêng |
| **Integration với thiết bị** | Có nếu thiết bị hỗ trợ | Có nếu thiết bị hỗ trợ | Có nếu thiết bị hỗ trợ | Test helper/Zero khi có |
| **Performance** | JIT/GC baseline | JIT/GC baseline | JIT/GC baseline | Zero có thể chậm hơn; test budgets |
| **Security/update policy** | Áp dụng | Áp dụng | Áp dụng | Đánh giá riêng EOL/vulnerability |

### 12.2. Artifact architecture và manifest

Phân biệt:

- **`app.jar` thuần Java**: thường dùng chung giữa các kiến trúc có JDK/API phù hợp.
- **`app-native-linux-amd64`, `libcodec.so`, `.dll`**: binary theo từng OS/ABI, **không** dùng chung.
- **Runtime image `jlink`**: được build cho **nền tảng cụ thể**; không coi là file portable như JAR.
- **Container OCI image**: kiến trúc do manifest/image layers xác định; `linux/amd64` **khác** `linux/386` và `linux/arm64`.
- **Native Image hoặc các artifacts AOT**: cần xét theo công cụ và nền tảng; **không suy từ tính portable của bytecode**.

Lệnh chẩn đoán Docker (khi có Docker):

```bash
# Xem hệ điều hành/kiến trúc được khai báo trong image.
docker image inspect my-java-image:tag

# Sau khi container khởi chạy, xác minh JVM BÊN TRONG:
docker exec my-java-container java -version
docker exec my-java-container java -XshowSettings:properties -version
```

Không chạy `docker build --platform linux/386` rồi mặc định “đã có JDK 27 HotSpot 32-bit”: build image và **JVM port** là hai việc khác. Chỉ dùng image runtime có **vendor support thực tế**, cập nhật bảo mật và đúng kiến trúc.

### 12.3. Tài liệu hóa compatibility matrix

Với mỗi release ứng dụng, lưu:

1. `java -version` và **JDK vendor/build** của CI, staging và production.
2. `os.name`/`os.arch`, runtime bitness (nếu xác định được) và image digest.
3. Danh sách native libraries và architecture của từng file.
4. Java classfile version, minimum supported JDK và JVM startup flags.
5. Test results cho từng OS/architecture cần hỗ trợ.
6. Hiệu năng: startup, p95/p99, CPU, RAM/RSS, GC và throughput.
7. Vendor/EOL policy của OS, phần cứng, driver và JDK.

Một release không đạt chỉ vì “chạy qua `java -version`” chưa đủ. Cần **integration smoke test, native linkage tests và workload thật**.

## 13. Những ngộ nhận thường gặp và cách xử lý

| Ngộ nhận / triệu chứng | Giải thích chính xác |
| --- | --- |
| “JEP 501 đã xóa 32-bit x86 ngay trong JDK 24.” | **Sai.** JEP 501 **deprecated** Linux x86 32-bit port trong JDK 24; **JEP 503** mới **remove** từ JDK 25. |
| “JEP 479 và JEP 501 là cùng một việc.” | **Sai.** JEP 479 bỏ **Windows** x86 32-bit; JEP 501 deprecate **Linux** x86 32-bit còn lại. |
| “JDK 25 LTS vẫn còn HotSpot x86 32-bit port.” | **Sai** với upstream OpenJDK; JEP 503 đã loại bỏ source/build support. |
| “Mọi CPU 32-bit bị cấm chạy Java.” | Không. JEP 503 là x86-32 port; **Zero** là con đường còn lại trong OpenJDK với bản dựng tương thích; kiến trúc khác cần xét riêng. |
| “Zero là JVM có cùng JIT performance như HotSpot x86 port.” | Không. Zero interpreter không có backend HotSpot x86-32 JIT tương đương; phải đo workload. |
| “`-Xint` biến JVM 64-bit thành Zero 32-bit.” | Không. Nó chỉ chọn interpreter mode **của JVM đang chạy**. |
| “`javac --release 24` tạo một JAR x86 32-bit.” | Không. `--release` điều khiển bytecode/API level; native architecture là chuyện của JVM. |
| “JVM 64-bit đọc được DLL/.so 32-bit trong cùng process.” | Không thể load trực tiếp do ABI/bitness không khớp. |
| “Chỉ cần CPU hỗ trợ x86-64 là chạy được Java 64-bit trên OS 32-bit.” | Không. OS/userland và runtime phải hỗ trợ process 64-bit. |
| “Thêm `--enable-deprecated-ports=yes` sẽ cứu JDK 27.” | Không. Cờ đó là workaround **build JDK 24 source**; port upstream đã bị xóa từ JDK 25. |
| “32-bit integer Java sẽ thành 64-bit sau migration.” | Không. `Integer.SIZE=32` và `Long.SIZE=64` theo Java, không phụ thuộc JVM bitness. |
| “JDK x86-64 chắc chắn tốn đúng hai lần RAM.” | Không. Object layouts, compressed references, GC và workload quyết định memory use. |
| “JNI lib báo `UnsatisfiedLinkError` thì thêm `--enable-native-access`.” | Không sửa được sai **ELF/PE architecture**, path hoặc symbol/ABI lỗi. |
| “Container `linux/386` sẽ tự tái tạo một port HotSpot bị remove.” | Không. Cần một runtime binary thực sự được vendor hỗ trợ. |
| “Dùng JDK 24 non-LTS mãi là giải pháp bảo trì.” | Không phải hướng bền vững; phải đánh giá patch policy và kế hoạch chuyển sang runtime được hỗ trợ. |
| “Có Java 27 là tất cả tính năng đều tăng tốc như nhau trên Zero.” | Không. Cần test tính sẵn có và performance của tính năng theo VM/port cụ thể. |

## 14. Bài tập kiểm chứng và checklist kiến thức

### 14.1. Bài tập

1. Sắp xếp mốc **JEP 449**, **JEP 479**, **JEP 501**, **JEP 503** theo thời gian. Giải thích tại sao JDK 24 vừa “remove Windows” vừa “deprecate Linux”.
2. Nêu khác biệt giữa **port**, **JVM build**, **Java bytecode**, **OS architecture** và **native library** bằng một ví dụ thực tế.
3. Chạy `RuntimeArchitectureProbe` trên một JVM được hỗ trợ; ghi `java.vm.name`, `os.arch` và nhận xét về property `sun.arch.data.model`.
4. Biên dịch `PrimitiveWidthsDemo` và lý giải vì sao `Integer.SIZE` không thay đổi khi đổi JVM 32/64-bit.
5. Trong môi trường Linux thử nghiệm, chạy `file` trên `java` executable và hai `.so` khác architecture; giải thích trường hợp nào có thể load.
6. Thiết kế migration cho CPU x86-64 nhưng OS 32-bit: những bước nào phải làm **trước** khi cài Java 25 64-bit?
7. Thiết kế migration khi một máy công nghiệp chỉ có **DLL x86** không còn được hỗ trợ: so sánh vendor 64-bit SDK, helper 32-bit qua IPC và thay hardware.
8. Trình bày vì sao **`-Xint` và Zero VM không giống nhau**, dù cả hai có thể chạy interpreted bytecode.
9. Giải thích tại sao **`--enable-deprecated-ports=yes`** không thể phục hồi HotSpot x86-32 từ upstream JDK 25.
10. Thiết kế ma trận CI cho JAR thuần Java và một JNI lib trên Linux x86-64, Windows x64, Linux AArch64; ghi rõ artifacts nào không dùng chung được.
11. Viết checklist đo memory/GC để phát hiện regression khi chuyển từ 32-bit JVM sang 64-bit JVM; không dự đoán phần trăm RAM bằng suy luận.
12. Đọc changelog của JDK vendor mục tiêu, nêu bằng chứng thật về việc có/không có **Zero build**, support window và security patch policy.
13. Đề xuất một bản **wire protocol có version** cho helper 32-bit, ghi cách xử lý timeouts, auth, endianness và idempotency.
14. Lập runbook rollback khi một thiết bị không kết nối được sau khi deploy Java x86-64, ưu tiên đảm bảo an toàn dữ liệu và không tái sử dụng binary thiếu hỗ trợ vô thời hạn.

### 14.2. Checklist trước khi khẳng định ứng dụng “hỗ trợ JDK mới”

- [ ] Biết rằng **JEP 501 (JDK 24) chỉ deprecated Linux x86 32-bit**; **JEP 503 (JDK 25) đã removed**.
- [ ] Không kỳ vọng **HotSpot x86 32-bit port** upstream còn trong JDK 25–27.
- [ ] Không coi `Zero` là lựa chọn luôn có sẵn hoặc có JIT performance tương đương.
- [ ] Xác minh **CPU/OS/JVM/native library/container** architecture thực tế.
- [ ] Kiểm tra mức Java classfile/API compatibility theo JDK version, tách khỏi architecture.
- [ ] Liệt kê mọi JNI/JNA/FFM native dependency, SDK driver và binary architecture.
- [ ] Có bản native **64-bit** hỗ trợ hoặc phương án helper/thiết bị thay thế.
- [ ] Test logic, concurrency, GC, performance và integration với hardware.
- [ ] Đảm bảo **64-bit OS/runtime** trên hạ tầng mục tiêu, không chỉ CPU hỗ trợ 64-bit.
- [ ] Không dùng JDK 24 historical build flags trong deployment mới.
- [ ] Có policy về support, patches, security reviews, canary rollout và rollback.
- [ ] Lưu compatibility matrix theo **JDK vendor/build, OS, architecture và artifact version**.

## 15. Tài liệu tham khảo chính thức và kết luận

### 15.1. Nguồn đối chiếu

- [OpenJDK JEP 501 — Deprecate the 32-bit x86 Port for Removal](https://openjdk.org/jeps/501): chủ đề của bài, **JDK 24** và lý do deprecate Linux x86 32-bit port còn lại.
- [OpenJDK JEP 503 — Remove the 32-bit x86 Port](https://openjdk.org/jeps/503): **JDK 25** đã loại bỏ port x86 32-bit còn lại.
- [OpenJDK JEP 449 — Deprecate the Windows 32-bit x86 Port for Removal](https://openjdk.org/jeps/449): **JDK 21** deprecate Windows port.
- [OpenJDK JEP 479 — Remove the Windows 32-bit x86 Port](https://openjdk.org/jeps/479): **JDK 24** remove Windows port.
- [Oracle — The Arrival of Java 24](https://blogs.oracle.com/java/the-arrival-of-java-24): xác nhận JDK 24 **Linux x86 32-bit là port còn lại duy nhất** và được deprecate; đề cập Zero sau khi loại bỏ.
- [Inside Java — JEP 501 targeted to JDK 24](https://inside.java/2024/12/06/jep501-target-jdk24/): thời điểm JEP 501 được đưa vào JDK 24.
- [Inside Java — JEP 503 targeted to JDK 25](https://inside.java/2025/04/21/jep503-target-jdk25/): xác nhận removal ở JDK 25.
- [Red Hat — Release Notes for Eclipse Temurin 25, Removed Windows and Linux 32-bit x86 ports](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html/release_notes_for_eclipse_temurin_25/openjdk-temurin25-deprecated-unsupported-features): xác nhận **JEP 503 removed** và **Zero là con đường duy nhất** trên x86 32-bit.
- [Oracle — JDK 27 Installation Guide](https://docs.oracle.com/en/java/javase/27/install/index.html): platform/install prerequisites khi dùng runtime mới.
- [Oracle — JDK 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/index.html): tổng quan quy trình migration và kiểm tra API/compatibility.
- [Oracle — Preparing for Migration, JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/preparing-migration.html): giữ test, phụ thuộc JDK, `jdeps` và chiến lược di trú.
- [OpenJDK Build Instructions](https://openjdk.org/groups/build/doc/building.html): nền tảng và cấu hình build; đọc **theo branch của đúng JDK** vì tài liệu có thể chưa phản ánh removal.
- [OpenJDK Zero Project](https://openjdk.org/projects/zero/): bối cảnh VM architecture-agnostic interpreter.
- [OpenJDK JEP 454 — Foreign Function & Memory API](https://openjdk.org/jeps/454): lưu ý khi JNI/FFM native linkage thay đổi giữa các nền tảng.
- [OpenJDK JEP 472 — Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472): native-access flags **không** giải quyết vấn đề binary 32/64-bit.
- [OpenJDK JEP 534 — Compact Object Headers by Default](https://openjdk.org/jeps/534): ví dụ khác của thay đổi memory layout trên JDK hiện hành, cần đo khi nâng 64-bit.

### 15.2. Kết luận

**Ghi nhớ:** **JEP 501 trên JDK 24 chỉ deprecated for removal Linux x86 32-bit port**, sau khi **JEP 479** đã loại bỏ Windows x86 32-bit port trong cùng JDK 24. **JEP 503 đã loại bỏ Linux x86 32-bit HotSpot port khỏi OpenJDK từ JDK 25**, nên **JDK 25–27 không còn HotSpot port đó**. **Zero VM** là đường thực thi dựa trên interpreter còn có thể dành cho x86 32-bit khi có **bản dựng và hỗ trợ thực tế**, không phải giải pháp JIT tương đương hoặc lựa chọn mặc định. Đối với hệ thống cần cập nhật lâu dài, ưu tiên **JDK trên OS/CPU 64-bit được hỗ trợ**, kiểm tra JNI/DLL/SO/ABI và tính portable của bytecode, chạy integration tests trên runtime thật; không sử dụng cờ build `--enable-deprecated-ports=yes` lịch sử của JDK 24 để khôi phục port đã xóa trên JDK 25+.
