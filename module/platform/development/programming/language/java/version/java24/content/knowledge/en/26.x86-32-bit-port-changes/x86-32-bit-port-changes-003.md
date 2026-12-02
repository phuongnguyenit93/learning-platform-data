# Phân biệt việc loại bỏ Windows x86 với deprecation của Linux x86 trong JDK 24

## 1. Bài học giải quyết điều gì?

**Java 24** có hai thay đổi dễ bị đọc nhầm thành cùng một sự kiện:

- **JEP 479 — Remove the Windows 32-bit x86 Port:** **đã loại bỏ** cổng (*port*) **Windows x86 32-bit** khỏi mã nguồn và hệ thống build của OpenJDK 24.
- **JEP 501 — Deprecate the 32-bit x86 Port for Removal:** **đánh dấu để loại bỏ** cổng **x86 32-bit còn lại là Linux x86 32-bit**, nhưng **chưa xóa nó khỏi JDK 24**.

Đây là đề bài của chương **Thay đổi nền tảng 32-bit** trong module **`JAVA_VERSION_JAVA24`**. Cần hiểu đúng vì **xóa cổng JVM**, **cảnh báo deprecation**, **khả năng chạy bytecode Java**, **kiến trúc của thư viện native** và **hỗ trợ của nhà phân phối JDK** là những vấn đề khác nhau.

### Thông tin hiện hành (tháng 11/2026)

**Sự kiện đã xảy ra sau Java 24:** **JDK 25 áp dụng JEP 503 — Remove the 32-bit x86 Port**, xóa mã nguồn/hỗ trợ build của cổng **Linux x86 32-bit còn lại** trong OpenJDK chính. Vì vậy, câu “JDK 24 deprecates Linux x86 32-bit” chỉ mô tả **mốc lịch sử của Java 24**, **không phải trạng thái hiện nay của OpenJDK 25–27**.

Trong hệ sinh thái upstream OpenJDK 25+, muốn chạy Java trên **CPU x86 chỉ có 32 bit**, lựa chọn còn lại là cổng **Zero** không phụ thuộc kiến trúc, nếu có bản build thích hợp; **không còn cổng HotSpot x86 32-bit chuyên biệt**. Một số nhà phân phối có thể duy trì **bản build 32-bit riêng** hoặc bản vá ngoài upstream, nhưng phải kiểm tra bằng cam kết của chính nhà cung cấp, không suy ra từ tên “OpenJDK 25”.

> **Phạm vi:** JEP 479, 501 và 503 nói về **x86 32-bit / IA-32**, không tuyên bố “Java không còn chạy trên mọi hệ 32-bit” và **không xóa Windows/Linux x86-64**. Với hệ thống mới cần hỗ trợ dài hạn, chọn JDK đang được hỗ trợ, ví dụ **JDK 25 LTS trên nền tảng 64-bit**. Java 24 là bản non-LTS cũ.

## 2. Dòng thời gian chính xác: từ JDK 21 tới JDK 27

| Phiên bản | Windows x86 32-bit | Linux x86 32-bit | JEP và ý nghĩa |
| --- | --- | --- | --- |
| **JDK 21** | **Deprecated for removal** | Cổng 32-bit Linux vẫn tồn tại | **JEP 449** deprecate riêng Windows x86-32. |
| **JDK 22–23** | Đã được cảnh báo từ JDK 21 | Vẫn có cổng x86-32 trong upstream | Chưa phải mốc xóa Linux x86-32. |
| **JDK 24** | **Removed**: không còn source/build support | **Deprecated for removal**, còn mã cổng ở thời điểm phát hành | **JEP 479** xóa Windows; **JEP 501** cảnh báo Linux x86-32. |
| **JDK 25** | Đã bị loại bỏ từ JDK 24 | **Removed** trong upstream | **JEP 503** xóa cổng x86-32 còn lại. |
| **JDK 26–27** | Không được đưa trở lại upstream | Không được đưa trở lại upstream | Lựa chọn chính là **64-bit JVM** hoặc đánh giá **Zero/vendor-specific** nếu buộc ở lại x86-32. |

### Tại sao có hai JEP cùng xuất hiện ở JDK 24?

**JEP 479** là giai đoạn **thực thi việc loại bỏ** Windows x86-32 sau cảnh báo từ JDK 21. **JEP 501** là giai đoạn **thông báo trước** rằng cổng Linux x86-32 còn sót lại sẽ bị loại bỏ sau này. Hai JEP có **đối tượng khác nhau** và **mức thay đổi khác nhau**:

```text
                       JDK 21                    JDK 24              JDK 25
                         │                         │                   │
Windows x86 32-bit       │ JEP 449                 │ JEP 479           │
                         └─ deprecated ────────────┴─ REMOVED ─────────┤
                                                                        │
Linux x86 32-bit                                 JEP 501               │ JEP 503
                                                 deprecated ───────────┴─ REMOVED

Windows x86-64 / Linux x86-64: KHÔNG thuộc hai cổng x86-32 đã xóa.
```

**“Deprecated for removal” không đồng nghĩa “đã bị loại bỏ”.** Lúc JDK 24 phát hành, Linux x86-32 vẫn có mã cổng chuyên biệt dù đã bị đánh dấu không nên tiếp tục phụ thuộc. Ngược lại, Windows x86-32 ở JDK 24 **không thể khôi phục chỉ bằng một cờ cảnh báo** vì implementation đã bị xóa khỏi nhánh nguồn chính.

## 3. Phải phân biệt bốn lớp khái niệm

| Khái niệm | Ví dụ | Câu hỏi cần trả lời |
| --- | --- | --- |
| **Kiến trúc CPU** | x86 32-bit, x86-64/AMD64, AArch64 | CPU có chạy được mã máy 64-bit không? |
| **Hệ điều hành / userland** | Windows 32-bit, Windows 64-bit, Linux i386, Linux x86_64 | OS có hỗ trợ tiến trình 64-bit và thư viện native phù hợp không? |
| **Kiến trúc của tiến trình JVM** | JVM x86 32-bit hoặc x86-64 64-bit | Bản `java` thực tế được build cho kiến trúc nào? |
| **Định dạng Java bytecode** | Tệp `.class` / `.jar`, ví dụ major version 68 của Java 24 | Bytecode có tương thích với **phiên bản Java** và các API được dùng không? |

### x86-32 khác x86-64

- **x86-32**, **x86 32-bit**, **IA-32**, **i386/i686**: các cách gọi liên quan nhóm 32-bit x86.
- **x86-64**, **x64**, **AMD64**, **`amd64`**, **`x86_64`**: tên gọi thường gặp của kiến trúc x86 64-bit. **Windows x64 không bị JEP 479 xóa.**
- **AArch64 / ARM64**: một dòng kiến trúc CPU **khác x86**, dù cũng là 64-bit. Không bị xóa bởi hai JEP chỉ nói đến x86 32-bit.

Trên **Windows x64**, hệ điều hành có thể hỗ trợ nhiều tiến trình 32-bit cũ, nhưng điều đó **không tạo ra một bản JDK 24 Windows x86-32 upstream**. Trên **Windows 32-bit**, không thể cài một JVM x64 thông thường và mong nó hoạt động: phải nâng kiến trúc OS/thiết bị hoặc chọn giải pháp vendor/legacy được hỗ trợ riêng.

### Việc xóa port không phải thay đổi của Java Language Specification

`javac` tạo **class files**, không biên dịch Java thông thường trực tiếp thành binary x86 cho OS đích. Một tệp `.jar` chỉ dùng API Java SE chuẩn có thể chạy trên JVM Windows x64, Linux x64 hoặc AArch64 **nếu phiên bản runtime hỗ trợ phiên bản bytecode và những tính năng ứng dụng sử dụng**.

Ngược lại, khi ứng dụng gói **`.dll`**, **`.so`**, native agent, JNI, FFM downcalls hoặc mã dùng địa chỉ/con trỏ giả định 32-bit, phần native **không trung lập kiến trúc**. Khi chuyển từ x86-32 sang x64, phải chọn lại hoặc build lại các binary ấy.

## 4. JEP 479: Windows 32-bit x86 bị **loại bỏ** trong JDK 24

### Trạng thái trước và sau

- **JDK 21 — JEP 449:** OpenJDK thông báo kế hoạch bỏ Windows x86-32; build cổng này thuộc loại deprecated và cần tùy chọn xác nhận nếu build từ nguồn.
- **JDK 24 — JEP 479:** OpenJDK **xóa mã nguồn và hỗ trợ build** cho cổng Windows x86-32. Đây là thay đổi **đã triển khai**, không còn là cảnh báo có thể bỏ qua.

Việc xóa này giúp giảm công sức duy trì mã platform-specific, công cụ build và test matrix cho cổng ngày càng ít người sử dụng. Các tính năng JVM mới như virtual threads, FFM và SIMD có thể cần nhánh triển khai khác nhau theo kiến trúc; bớt port ít được bảo trì giúp tránh kéo dài việc phát triển tính năng cho các hệ hiện đại.

### Những nhận định đúng / sai

| Nhận định | Kết luận | Giải thích |
| --- | --- | --- |
| “JDK 24 upstream không còn build Windows x86 32-bit HotSpot.” | **Đúng** | JEP 479 đã xóa mã và build support. |
| “JDK 24 không chạy trên Windows 64-bit.” | **Sai** | Windows x64 vẫn có JDK 24 phù hợp. |
| “`--enable-deprecated-ports=yes` sẽ khôi phục Windows x86-32 trên JDK 24.” | **Sai** | Cờ build từng có ý nghĩa khi port còn mã; nó không hồi sinh mã đã bị xóa. |
| “Chương trình Java bytecode từ Windows x86-32 nhất thiết phải viết lại toàn bộ.” | **Sai** | Java thuần thường chuyển được; cần kiểm thử JDK/API, đường dẫn và phụ thuộc native. |
| “Mọi bản JDK của mọi vendor đều cấm chạy 32-bit vĩnh viễn.” | **Sai** | JEP chỉ nói về upstream; downstream có thể duy trì fork riêng. |

### Vì sao không nên giữ Windows 32-bit làm môi trường mục tiêu mới?

Vào thời điểm tháng 11/2026, OpenJDK mới đã đi qua các mốc loại bỏ này; việc lựa chọn Windows x86-32 cho hệ mới gây khó khăn trong việc nhận cập nhật bảo mật, build CI, cập nhật thư viện C/C++, và triển khai các cải tiến JVM yêu cầu CPU/ABI hiện đại. Khi buộc bảo trì hệ cũ, hãy xác minh **hợp đồng cập nhật và hỗ trợ thực tế của vendor**, không tải JDK/binary 32-bit không rõ nguồn gốc chỉ để chạy được tạm thời.

## 5. JEP 501: Linux x86 32-bit mới **deprecated** trong JDK 24

### Điều gì khác Windows?

Trong JDK 24, sau khi bỏ Windows x86-32, **Linux x86-32 là cổng x86 32-bit chuyên biệt cuối cùng** của upstream HotSpot. **JEP 501 không xóa ngay mã này**; nó đánh dấu để loại bỏ và thông báo rằng mã ứng dụng/hệ thống đang lệ thuộc Linux x86-32 cần lên kế hoạch chuyển nền tảng.

Với người **tự build OpenJDK 24 từ source**, cấu hình Linux x86-32 có thể báo **deprecated port**; JEP cung cấp **`--enable-deprecated-ports=yes`** cho các tình huống build thử nghiệm. Tuy nhiên, **cờ này không cam kết build sẽ thành công, không đảm bảo correctness/performance và không cung cấp bảo trì bảo mật dài hạn**.

**Chỉ xem ví dụ build dưới đây là minh họa lịch sử JDK 24**, không phải quy trình nâng cấp được khuyên dùng:

```bash
# Minh họa option của ./configure trên NHÁNH NGUỒN OpenJDK 24.
# Không chạy trên JDK25+ với hy vọng khôi phục port đã xóa.
bash configure --enable-deprecated-ports=yes --with-target-bits=32
```

Lệnh trên **không phải flag của `java`/`javac`**, không tự cài compiler sysroot/các thư viện 32-bit, và không nên coi là recipe build hoàn chỉnh. Để build x86-32 trong bối cảnh lịch sử, môi trường cần toolchain, headers và các dependencies 32-bit phù hợp; điều đó khác nhau theo distro.

### “Deprecated for removal” ảnh hưởng ai?

- **Người duy trì JVM/OpenJDK port**: biết port sẽ không còn được bảo trì trong upstream, phải chuẩn bị sửa build/test scripts.
- **Nhóm vận hành hệ Linux i386/i686**: kiểm kê máy 32-bit thực, package JDK đang được hỗ trợ và nguy cơ bị kẹt khi nâng lên 25+.
- **Nhóm viết thư viện native**: rà con trỏ 32-bit, ABI, JNI và các binary `.so` trước khi đổi sang Linux x64 hoặc AArch64.
- **Nhóm viết Java thuần**: phần lớn không phải sửa source **vì bản thân JEP 501**, nhưng cần test platform, performance, phụ thuộc hệ điều hành và mức bytecode Java.

**Lưu ý cập nhật:** Tính đến năm 2026, đoạn “Linux x86-32 chỉ mới deprecated” **không còn đúng nếu đang nói về JDK 25–27**: JEP 503 đã hoàn tất bước loại bỏ trong **JDK 25**.

## 6. JEP 503: sự thay đổi trong **JDK 25** không được bỏ sót

**JEP 503 – Remove the 32-bit x86 Port** có hiệu lực từ **JDK 25**, xóa toàn bộ mã nguồn/hỗ trợ build của cổng x86 32-bit chuyên biệt còn lại, trong đó có Linux. Điều này xác định đường nâng cấp thực tế sau Java 24:

```text
                         OpenJDK HotSpot port

            Java 24                          Java 25+
     ┌────────────────────┐           ┌────────────────────┐
     │ Windows x86-32     │           │ Windows x86-32     │
     │   REMOVED          │           │   REMOVED          │
     ├────────────────────┤           ├────────────────────┤
     │ Linux x86-32       │           │ Linux x86-32       │
     │   DEPRECATED       │           │   REMOVED          │
     ├────────────────────┤           ├────────────────────┤
     │ Windows/Linux x64  │           │ Windows/Linux x64  │
     │   AVAILABLE        │           │   AVAILABLE        │
     └────────────────────┘           └────────────────────┘

     Nếu chỉ có CPU x86-32: kiểm tra Zero port hoặc vendor-specific build.
```

### Zero port là gì?

**HotSpot Zero** là cách triển khai JVM **trung lập kiến trúc ở tầng port**, không yêu cầu bộ sinh mã máy/JIT dành riêng cho từng kiến trúc như cổng HotSpot x86-32. Nó có thể là đường chạy Java trên x86 32-bit **khi có toolchain và bản build tương thích**.

Tuy nhiên:

- **Zero là lựa chọn mang tính kỹ thuật/khả năng tương thích**, không phải sự thay thế có hiệu năng tương đương một HotSpot Server VM x64 tối ưu bằng JIT.
- Nó chủ yếu hoạt động theo cơ chế **interpreter** (không mặc định có tối ưu hóa JIT như HotSpot x64); nhiều workload CPU-bound có thể chậm hơn đáng kể.
- Việc có gói binary Zero cho **OS, bản distro, libc và Java version cụ thể** là chuyện của nhà phân phối; không khẳng định mọi JDK 25 download đều có sẵn.
- Các giả định về GC, native calls, Serviceability Agent, JIT-only options và hiệu năng phải được kiểm thử lại trên **Zero build cụ thể**.

**Lựa chọn ưu tiên:** Khi có thể, nâng **OS và phần cứng lên x86-64/AArch64** rồi sử dụng bản JDK 25 LTS (hoặc bản còn được hỗ trợ phù hợp). Chỉ đánh giá Zero hoặc vendor-managed 32-bit JDK khi **không thể thay nền tảng**, có SLA/update policy rõ ràng và benchmark được kiểm chứng.

### Ngoại lệ của các nhà cung cấp JDK

Thông báo JEP 503 là chính sách của **upstream OpenJDK**. Một nhà cung cấp có thể duy trì bản vá riêng và cung cấp build 32-bit theo hợp đồng. Chẳng hạn, **Azul Zulu 25 Release Notes** ghi nhận khả năng cung cấp **32-bit bundles có điều kiện** cho khách hàng. Vì vậy, hai khẳng định cần phân biệt:

1. **Đúng:** upstream OpenJDK 25 không còn **cổng HotSpot x86-32 chuyên biệt**.
2. **Không đủ bằng chứng:** “không ai trên thế giới có thể chạy một JVM 32-bit nào ở Java 25+”.

Vendor build riêng **không có nghĩa** upstream JEP 503 bị đảo ngược; cần kiểm tra **architecture, VM engine, phiên bản, hỗ trợ bảo mật, license và thời hạn bảo trì** của binary thực.

## 7. Tự kiểm tra kiến trúc môi trường: OS, JVM, ứng dụng

Đừng kết luận chỉ vì máy được quảng cáo “Intel” hay “Windows 64-bit”. Cần kiểm tra **cả hệ điều hành lẫn tiến trình Java**.

### 7.1. Kiểm tra từ terminal

**Chung cho mọi môi trường có JDK:**

```bash
java -version
javac -version
java -XshowSettings:properties -version
```

Trong đầu ra, tìm:

- `java.version`: JDK đang chạy (24, 25, 26...), khác với JDK IDE chọn.
- `java.vendor`: nhà phân phối, giúp biết chính sách hỗ trợ.
- `java.vm.name`: ví dụ `OpenJDK 64-Bit Server VM` hoặc **Zero** trên bản build đặc thù.
- `os.arch`: thông thường `amd64`/`x86_64` với x64, `x86`/`i386` với x86 32-bit. **Không dựa một mình vào chuỗi này để kết luận OS/JVM bitness**.
- `sun.arch.data.model`: có thể hiện `32`/`64` trên HotSpot. Đây **không phải system property chuẩn Java SE** và có thể không tồn tại ở VM khác.

**Linux:**

```bash
uname -m
getconf LONG_BIT
command -v java
java -version
```

`uname -m` phản ánh kernel/kiến trúc host; `getconf LONG_BIT` phản ánh môi trường userspace của lệnh `getconf`, **không bắt buộc trùng với kiến trúc binary `java`**. Khi cần phân tích native compatibility, kiểm tra **đúng file thực thi `java` và các `.so` phụ thuộc** bằng công cụ kiểm tra ELF của OS hoặc trình quản lý gói.

**Windows PowerShell:**

```powershell
Get-Command java
java -version
java -XshowSettings:properties -version
Get-CimInstance Win32_OperatingSystem | Select-Object OSArchitecture
```

Lệnh `Get-CimInstance` cung cấp thông tin kiến trúc **OS**, không đảm bảo JVM mà `PATH` đang trỏ đến có cùng kiến trúc. Nếu có nhiều JDK, chạy `java` bằng **đường dẫn đầy đủ của JDK đích** và xác minh lại.

### 7.2. Chương trình Java tự chứa: kiểm kê thông tin runtime

Tạo tệp **`PortDiagnostics.java`**:

```java
public class PortDiagnostics {
    private static void print(String property) {
        System.out.printf("%-22s : %s%n",
                property, System.getProperty(property, "(not exposed)"));
    }

    public static void main(String[] args) {
        System.out.println("Runtime/platform diagnostics");
        print("java.version");
        print("java.vendor");
        print("java.vm.name");
        print("java.vm.version");
        print("os.name");
        print("os.arch");
        print("sun.arch.data.model");

        String model = System.getProperty("sun.arch.data.model");
        if ("32".equals(model)) {
            System.out.println("HotSpot reports a 32-bit data model.");
        } else if ("64".equals(model)) {
            System.out.println("HotSpot reports a 64-bit data model.");
        } else {
            System.out.println("Data model not exposed; inspect JVM binary.");
        }
    }
}
```

**Biên dịch và chạy với JDK 24** trên một kiến trúc **đang được hỗ trợ**, ví dụ Windows x64 hoặc Linux x64:

```bash
javac --release 24 PortDiagnostics.java
java PortDiagnostics
```

Ví dụ **đầu ra minh họa** khi dùng JVM x64:

```text
Runtime/platform diagnostics
java.version           : 24.0.2
java.vendor            : Eclipse Adoptium
java.vm.name           : OpenJDK 64-Bit Server VM
java.vm.version        : ...
os.name                : Linux
os.arch                : amd64
sun.arch.data.model    : 64
HotSpot reports a 64-bit data model.
```

Phiên bản/vendor thực tế **có thể khác**. Không cần thêm cờ preview/incubator để chạy chương trình này.

**Giới hạn của phép kiểm tra:** `sun.arch.data.model` là chi tiết triển khai; `os.arch` có thể phản ánh tên kiến trúc do VM báo cáo. Kết hợp với metadata của binary, package vendor và khả năng load native code. **Không tạo giả định rằng một JAR tự kiểm tra và in `64` đã bảo đảm mọi thư viện native đều là 64-bit.**

## 8. Ảnh hưởng lên bytecode, JAR/WAR và khả năng chạy ngược

### Java thuần có thể vẫn dùng chung artifact

Một Java program không nhúng native code hoặc API đặc thù kiến trúc thường có thể **biên dịch một lần thành `.jar`** rồi chạy trên Windows x64, Linux x64, AArch64 với một JDK đủ mới. Tệp bytecode **không chứa mã máy HotSpot Windows 32-bit**.

```bash
# Trên compiler JDK24, xuất bytecode target Java 24:
javac --release 24 PortDiagnostics.java

# Chạy trên các runtime JDK24+ có hỗ trợ đúng OS/architecture:
java PortDiagnostics
```

**`--release 24` quyết định target Java API/class file version**, **không** yêu cầu `java` là JVM 32-bit. Bytecode Java 24 dùng **class file major version 68**; **Java 25 = 69**. Một class đã compile cho Java 25 **không chạy được trên JVM Java 24** nếu JVM không hỗ trợ major version 69, bất kể cả hai JVM là x64.

### Những thứ không tự động portable

| Thành phần ứng dụng | Tự động portable x86-32 → x64? | Cần làm gì |
| --- | --- | --- |
| `.class`, Java `.jar` thuần | **Thường có**, nếu đúng bytecode/API/runtime | Thử trên OS, JDK và cấu hình mục tiêu. |
| `.dll` JNI trên Windows x86-32 | **Không** | Có binary **Windows x64** cùng ABI, build lại và kiểm thử. |
| `.so` JNI trên Linux i386 | **Không** | Cần `.so` cho Linux x86_64/AArch64 theo ABI đích. |
| Native agent `-agentpath`/`-agentlib` | **Không** | Chọn bản tương thích JVM mới, kiến trúc và chính sách native access. |
| FFM `Linker`/`SymbolLookup` | **Không bảo đảm** | Kiểm tra pointer width, struct layout, calling convention, ABI và thư viện đích. |
| `jlink` custom runtime / `jpackage` app image | **Không** | Tạo image mới bằng JDK và toolchain cho platform đích. |
| Chương trình dùng `sun.misc.Unsafe`/memory offsets | **Rủi ro cao** | Chuyển sang FFM/`VarHandle`, loại bỏ giả định kích thước pointer. |

### Lỗi thường thấy khi lẫn kiến trúc

```text
java.lang.UnsatisfiedLinkError: ... wrong ELF class: ELFCLASS32

java.lang.UnsatisfiedLinkError: ... wrong ELF class: ELFCLASS64

java.lang.UnsatisfiedLinkError: ... Can't load IA 32-bit .dll
on a AMD 64-bit platform
```

Đây là **các chuỗi lỗi minh họa**; wording thực tế do OS/JVM/vendor quy định. Khi gặp, xác minh **kiến trúc của chính tiến trình Java** và thư viện native đang nạp. **Không** khắc phục bằng `--add-opens`, `--enable-preview` hoặc đổi class file bytecode version: đó là lỗi **mã máy/ABI**, không phải module encapsulation hay ngôn ngữ Java.

## 9. Kiểm tra tác động với FFM, Virtual Threads và Vector API

Việc loại bỏ port x86-32 giúp OpenJDK giảm số platform-specific fallbacks, nhưng **không thể kết luận một tính năng Java 24 luôn có lợi giống nhau trên mọi CPU**.

### Foreign Function & Memory API (FFM)

FFM đã **final từ Java 22 (JEP 454)**. Java 24 cung cấp các API `Arena`, `MemorySegment`, `Linker` để thao tác với bộ nhớ và hàm native. Khi chuyển từ Linux x86-32 sang x64:

- Kiểm tra `ValueLayout.ADDRESS.byteSize()` theo layout của JVM đích, không hard-code 4 byte.
- Xác minh `MemoryLayout.structLayout(...)` khớp C ABI đích, kể cả **padding/alignment**.
- Cấp native access theo chính sách của JEP 472 khi gọi các **restricted** FFM operations; quyền native access **không sửa** lỗi ABI.
- Test thư viện thực tế với các giá trị biên, con trỏ, callback và lỗi tải native.

### Virtual threads

Java 24 cải thiện `synchronized` khi chạy virtual threads (JEP 491), nhưng khả năng này **không hồi sinh Windows x86-32 JVM**. Việc ứng dụng dùng Loom không tự nói được CPU/VM nào đang thực thi. Sau khi chuyển lên 64-bit, đo mức concurrency, I/O, memory và latency trong JVM đích thay vì so sánh cứng với triển khai trên port đã mất.

### Vector API / SIMD

Vector API trong Java 24 là **incubator** (JEP 489) và đòi module `jdk.incubator.vector`; phạm vi hỗ trợ vector hóa phụ thuộc CPU/JIT. `SPECIES_PREFERRED` có thể chọn số lane khác trên x86-64 và AArch64. **Không cài `--add-modules` để “sửa” lỗi JDK không có port 32-bit**; flag đó chỉ liên quan incubator module, không liên quan architecture support.

## 10. Lộ trình nâng cấp từ ứng dụng x86 32-bit còn tồn tại

### Bước 1 — Kiểm kê hệ thống đang chạy

Ghi lại ít nhất các mục sau:

- **OS** và edition/bitness (Windows 32/64-bit, Linux i386/x86_64).
- **CPU** có hỗ trợ x86-64 hay không (khác với hệ điều hành hiện đang cài).
- **JVM**: Java version, vendor, build, VM name, runtime architecture.
- **Java artifacts**: JAR/WAR, service wrappers, launch scripts, `jlink` images.
- **Native code**: tên và architecture của `.dll`/`.so`, JNI/FFM, native agents và driver.
- **SLA**: yêu cầu bảo mật, bản JDK còn được nhận cập nhật, thời gian có thể nâng cấp OS/hardware.

### Bước 2 — Phân nhóm đường nâng cấp

| Điều kiện hiện tại | Hướng xử lý phù hợp |
| --- | --- |
| Windows x86-32 trên thiết bị có CPU 64-bit | Nâng **hệ điều hành lên 64-bit**, cài JDK x64 còn được hỗ trợ; kiểm tra driver/native dependencies. |
| Windows x86-32 trên **CPU chỉ hỗ trợ 32-bit** | Xây dựng kế hoạch thay thiết bị; nếu chưa thể, đánh giá vendor-supported legacy runtime trong phạm vi rủi ro đã chấp nhận. |
| Linux i386 trên CPU có x86-64 | Nâng userland/OS lên x86-64, chuẩn hóa JDK 25 LTS x64 và library packages. |
| Linux x86-32 bắt buộc trên CPU chỉ có 32-bit | Xem **Zero port** hoặc JDK downstream có cam kết hỗ trợ, benchmark thật, giới hạn chức năng và cập nhật bảo mật. |
| Ứng dụng Java thuần, không có JNI/FFM | Thử deploy artifact trên x64 trước; nhiều trường hợp không cần đổi source chỉ vì port bị xóa. |
| Ứng dụng nhiều native dependencies | Lập danh sách ABI/architecture, nâng thư viện và test từng thành phần trước canary rollout. |

**Không chọn JDK 24 non-LTS làm lời giải lâu dài** vì trên JDK 24 Linux x86-32 mới deprecated. Đó là mốc lịch sử, không phải chiến lược bảo trì an toàn vào cuối năm 2026.

### Bước 3 — Thử trên JDK đích trước khi sửa source

1. Chọn **JDK còn được hỗ trợ**, ví dụ bản JDK 25 LTS x64 chính thức phù hợp nhà phân phối.
2. Dùng `java -version` và `PortDiagnostics` để xác minh JVM/OS.
3. Chạy các **artifact Java hiện tại** trên runtime mới, với cùng cấu hình dịch vụ và dữ liệu giả lập.
4. Nếu phát sinh lỗi version/API, **chỉ sửa nơi cần thiết**, sử dụng `jdeps` để kiểm tra JDK internals và `jdeprscan` khi thích hợp.
5. Nếu có JNI/FFM, thay thư viện native bằng build đúng kiến trúc và kiểm tra `--enable-native-access` theo JEP 472.
6. Thu GC, CPU, RSS, thời gian startup, throughput, error rate và tail latency trước khi canary.

### Bước 4 — Cập nhật build và phát hành

- Chọn CI runners cho **Windows x64, Linux x64** và AArch64 khi sản phẩm có hỗ trợ.
- Phân phối **JAR trung lập kiến trúc** riêng với các **native artifacts theo OS/CPU**.
- Build lại `jlink`/`jpackage` images, kiểm tra installer, service wrapper và OCI container **architecture labels**.
- Không dùng `--with-target-bits=32` hoặc `--enable-deprecated-ports=yes` của nhánh cũ để giả định JDK 25+ sẽ tạo HotSpot x86-32.
- Bảo đảm có rollback an toàn nếu driver/thư viện native hoặc dữ liệu cũ không tương thích.

## 11. Ma trận kiểm thử: tách thay đổi Java với thay đổi kiến trúc

Để tránh so sánh lẫn lộn, thực hiện phép thử theo các trục riêng:

| Kịch bản | JVM/OS | Mục tiêu |
| --- | --- | --- |
| A — baseline lịch sử | JDK trước thời điểm loại bỏ, trên Windows/Linux 32-bit thực tế nếu còn môi trường hỗ trợ | Ghi lại chức năng và giới hạn hệ thống cũ, **không dùng làm production mới**. |
| B — Java 24 x64 | JDK 24 Windows/Linux x64 khi cần tái hiện JEP | Xác nhận các thay đổi của Java 24 không phụ thuộc cổng x86-32 bị bỏ. |
| C — runtime mục tiêu | JDK 25 LTS Windows/Linux x64 | Xác nhận chức năng, hiệu năng, chính sách bảo mật và native libraries. |
| D — kiến trúc khác | JDK 25+ AArch64 | Thử code portable và native ABI khác x86. |
| E — bắt buộc giữ x86-32 | Zero hoặc build vendor-specific **đã được xác minh** | Đánh giá phạm vi hỗ trợ, hiệu năng, security updates; **không coi là tương đương x64**. |

Nên chạy ít nhất:

1. **Unit/integration tests** và các luồng startup/stop, shutdown hooks, file/network I/O.
2. **Native loading tests**, FFM callbacks/JNI, drivers, agent, libraries nhúng.
3. **Serialization/file format compatibility** và migration dữ liệu.
4. **Hiệu năng**: CPU, memory, GC, p95/p99 latency, startup; cùng tải và điều kiện máy tương đương.
5. **Deployment checks**: Docker/OCI architecture, native library dependencies và runtime image.
6. **Security/support checks**: JDK security updates, OS lifecycle, signing/patching của native binaries.

**Không bịa con số “x64 nhanh hơn x86-32 N lần”**. Khi đổi CPU/OS/JDK cùng lúc, nhiều biến thay đổi. Cần benchmark đúng workloads và cấu hình đích.

## 12. Lỗi và hiểu nhầm thường gặp

| Triệu chứng / nhận định | Nguyên nhân thực | Cách xử lý |
| --- | --- | --- |
| “Windows x86-32 chỉ deprecated trên JDK 24.” | **Sai**: JEP 479 **đã xóa** Windows port ở JDK 24. | Phân biệt mốc JEP 449 (JDK 21) với JEP 479 (JDK 24). |
| “Linux x86-32 bị xóa ngay trong Java 24.” | **Sai**: JEP 501 **deprecates** Linux port trong JDK 24. | Bỏ nhầm lẫn; ghi rõ JEP 503 **JDK 25** mới xóa. |
| “Linux x86-32 còn được upstream hỗ trợ chuyên biệt trên JDK 27.” | **Sai**: JEP 503 đã hoàn thành ở JDK 25. | Đổi sang 64-bit hoặc đánh giá Zero/vendor fork. |
| “Windows x64 cũng bị xóa vì có chữ x86.” | Nhầm IA-32 với AMD64/x86-64. | Xác minh bản JDK là **Windows x64**. |
| “Chỉ cần đặt `--enable-deprecated-ports=yes` là có Windows x86-32 JDK 24.” | Source port đã bị xóa. | Không thể mở lại bằng cấu hình; nâng OS/kiến trúc hoặc dùng vendor path. |
| “Dùng `javac --release 24` sinh binary Windows 32-bit.” | `--release` chỉ chọn Java API/class file target. | Dùng đúng JVM/runtime image ở kiến trúc đích; phân phối native files riêng. |
| “`java.version` là 25 thì chắc chắn 64-bit.” | Một vendor có thể cung cấp bản Java 25 32-bit đặc thù. | Kiểm tra `java.vm.name`, kiến trúc binary, hỗ trợ vendor. |
| “`os.arch=amd64` đủ chứng minh mọi JNI library tương thích.” | Library có thể vẫn là x86-32. | Kiểm tra ELF/PE binary, kiến trúc của `java` và native libs. |
| `UnsatisfiedLinkError` với `ELFCLASS32` | Dùng Linux 32-bit `.so` trong JVM 64-bit. | Thay bằng `.so` đúng ABI/kiến trúc. |
| `UnsupportedClassVersionError` sau nâng/hạ JDK | JVM chạy không hỗ trợ version của `.class`. | Kiểm tra major version, `--release` và toolchain; không đổ cho JEP 479. |
| “Zero VM luôn nhanh như HotSpot x64.” | Zero không có cùng JIT/tối ưu nền tảng. | Chỉ dùng sau benchmark và đánh giá ràng buộc. |
| “JEP 501 cấm mọi nền tảng Java 32-bit.” | JEP nhắm **32-bit x86**, không có phạm vi bao trùm mọi kiến trúc. | Đọc đúng mục tiêu của JEP và danh sách platform hỗ trợ vendor. |

## 13. Bài tập thực hành và kiểm tra hiểu biết

### Bài tập 1 — Phân loại đúng JEP

Một nhóm chạy **Windows x86 32-bit** với JDK 21, muốn nâng lên JDK 24 nhưng tiếp tục tự build một HotSpot Windows x86-32. Họ có thể chỉ thêm `--enable-deprecated-ports=yes` không?

**Đáp án:** **Không.** JDK 21 đã deprecate Windows port theo **JEP 449**; JDK 24 **JEP 479 đã xóa implementation**. Cờ deprecated build không thể khôi phục mã không còn tồn tại.

### Bài tập 2 — Linux trong JDK 24

Một tài liệu năm 2025 nói “Linux x86-32 ở Java 24 còn nhưng deprecated”. Đúng hay sai?

**Đáp án:** **Đúng cho JDK 24** theo **JEP 501**, nhưng **đã lỗi thời nếu khẳng định tình trạng JDK 25+** vì **JEP 503** đã loại bỏ cổng đó.

### Bài tập 3 — Đọc báo cáo môi trường

Một máy trả:

```text
os.name = Windows 11
os.arch = amd64
java.vm.name = OpenJDK 64-Bit Server VM
sun.arch.data.model = 64
```

**Câu hỏi:** Nó có chịu tác động “không còn Windows x86-32 port” không?

**Đáp án:** **Không trực tiếp**. Máy đang dùng Windows x64 JVM, không phải cổng Windows x86 32-bit đã bị xóa. Vẫn cần kiểm tra các thay đổi JDK khác và các native libraries.

### Bài tập 4 — Hai kiểu lỗi khác nhau

Sau khi chuyển ứng dụng sang JDK 25 x64, một module báo `UnsupportedClassVersionError`, module khác báo `wrong ELF class: ELFCLASS32`. Chúng có cùng nguyên nhân không?

**Đáp án:** **Không**. Lỗi thứ nhất liên quan **class file version / JDK runtime**; lỗi thứ hai liên quan **native ELF 32-bit được tải vào tiến trình 64-bit**. Cách khắc phục khác nhau.

### Bài tập 5 — Giữ thiết bị chỉ có CPU 32-bit

Một thiết bị công nghiệp Linux chỉ có CPU i686 và không thể nâng phần cứng. Có thể coi Zero trên JDK 25 là bản thay thế HotSpot x86-32 không?

**Đáp án:** Có thể **đánh giá Zero** nếu có build phù hợp, nhưng **không coi nó tương đương** về hiệu năng, khả năng hỗ trợ native/JIT/GC và bảo trì. Cần SLA vendor, đo thực tế và chính sách an toàn hệ thống.

### Checklist trước khi triển khai

- [ ] Phân biệt **JDK 21 JEP 449**, **JDK 24 JEP 479/501** và **JDK 25 JEP 503**.
- [ ] Nhớ **Windows x86-32 removed ở JDK 24**, **Linux x86-32 deprecated ở JDK 24, removed ở JDK 25**.
- [ ] Không nhầm **x86-32** với **x86-64/amd64/x64**.
- [ ] Kiểm tra **JDK version, vendor, OS và JVM bitness**, không dựa vào một system property.
- [ ] Giữ riêng **Java bytecode portability** và **native binary ABI compatibility**.
- [ ] Build lại `.dll`/`.so`/native agents/jlink images cho OS và kiến trúc mục tiêu.
- [ ] Không sử dụng cờ cấu hình deprecated port của JDK 24 như hướng triển khai JDK 25+.
- [ ] Nếu bắt buộc x86-32, xác minh Zero/vendor build và **cập nhật bảo mật thực tế**.
- [ ] Chạy integration tests, native tests, p95/p99/GC, deployment và rollback trên x64.
- [ ] Ưu tiên JDK **đang được hỗ trợ**, không giữ JDK 24 non-LTS để níu cổng Linux x86-32.

## Tài liệu chính thức và còn áp dụng

1. [OpenJDK — JEP 449: Deprecate the Windows 32-bit x86 Port for Removal](https://openjdk.org/jeps/449): mốc deprecate **Windows x86-32 trong JDK 21**.
2. [OpenJDK — JEP 479: Remove the Windows 32-bit x86 Port](https://openjdk.org/jeps/479): xóa mã nguồn và build support cho **Windows x86-32 trong JDK 24**.
3. [OpenJDK — JEP 501: Deprecate the 32-bit x86 Port for Removal](https://openjdk.org/jeps/501): đánh dấu **Linux x86-32** — cổng x86-32 còn lại — trong **JDK 24**.
4. [OpenJDK — JEP 503: Remove the 32-bit x86 Port](https://openjdk.org/jeps/503): loại bỏ cổng x86-32 còn lại từ **JDK 25**.
5. [Oracle — The Arrival of Java 24](https://blogs.oracle.com/java/the-arrival-of-java-24): xác nhận cả **JEP 479** và **JEP 501** trong cùng bản Java 24.
6. [Oracle — JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html): mô tả thay đổi nguồn/build của Java 24 và các giới hạn nền tảng.
7. [OpenJDK — Building the JDK (nhánh JDK 24 Updates)](https://github.com/openjdk/jdk24u/blob/master/doc/building.md): ngữ cảnh build x86-32 lịch sử; không dùng làm hướng dẫn cho nhánh JDK 25+.
8. [Inside Java — What's New in Java 25 in 2 Minutes](https://inside.java/2025/10/17/new-in-jdk-25-2-mins/): xác nhận **JEP 503** được phát hành trong Java 25.
9. [Red Hat — OpenJDK 25: Deprecated and Unsupported Capabilities](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html/release_notes_for_eclipse_temurin_25/openjdk-temurin25-deprecated-unsupported-features): Windows/Linux x86-32 removal và giải pháp Zero khi còn CPU 32-bit.
10. [Oracle — JDK 24 Installation Guide for Windows](https://docs.oracle.com/en/java/javase/24/install/installation-jdk-microsoft-windows-platforms.html) và [Linux](https://docs.oracle.com/en/java/javase/24/install/installation-jdk-linux-platforms.html): các binary 64-bit được phân phối.
11. [Azul — Azul Zulu 25 Release Notes](https://docs.azul.com/core/pdfs/25-ga/azul-zulu-ca-release-notes-25-ga-rev1.0.pdf): ví dụ nhà phân phối có dịch vụ 32-bit riêng dù upstream JEP 503 loại bỏ cổng.
