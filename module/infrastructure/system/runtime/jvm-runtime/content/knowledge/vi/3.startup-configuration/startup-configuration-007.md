# Đọc phiên bản, nhà cung cấp, kiến trúc CPU và cấu hình hiệu lực

## 1. Vì sao phải xác định đúng JVM đang chạy?

Một máy có thể cài nhiều JDK, nhiều bản phân phối Java hoặc nhiều runtime image. Lệnh `java` trong terminal, trình biên dịch `javac` và JVM của một dịch vụ đang chạy có thể đến từ những vị trí khác nhau. Vì vậy, chỉ nhìn vào `JAVA_HOME` hoặc kết quả `java -version` trong một cửa sổ terminal chưa đủ để kết luận tiến trình ứng dụng đang dùng cấu hình nào.

Khi điều tra lỗi runtime hoặc hiệu năng, cần trả lời bốn nhóm câu hỏi:

1. **Phiên bản:** JVM đang chạy phiên bản Java nào? Phiên bản class file và API mà ứng dụng yêu cầu có tương thích không?
2. **Nhà cung cấp:** Runtime đến từ bản phân phối nào, và JVM được triển khai bởi ai (HotSpot, OpenJ9 hay triển khai khác)?
3. **Kiến trúc CPU:** JVM là tiến trình 32-bit hay 64-bit, đang chạy trên kiến trúc nào, và có bị giới hạn CPU bởi container hay không?
4. **Cấu hình hiệu lực:** JVM thực sự nhận những cờ khởi chạy, system properties và giới hạn tài nguyên nào sau khi kết hợp tham số dòng lệnh, biến môi trường, mặc định và cấu hình container?

Quy trình đáng tin cậy là kiểm tra môi trường shell để hiểu lệnh nào sẽ được gọi, rồi kiểm tra chính tiến trình JVM để biết runtime và cấu hình mà ứng dụng đang sử dụng.

## 2. Đọc phiên bản Java và phiên bản JVM

### 2.1. Phân biệt các loại phiên bản

Một tiến trình Java có nhiều thông tin phiên bản vì Java platform, runtime và JVM có các đặc tả riêng.

| Thuộc tính | Ý nghĩa |
|---|---|
| `java.version` | Phiên bản Java runtime được báo bởi bản phân phối |
| `java.runtime.version` | Phiên bản đầy đủ của runtime, thường có thêm thông tin build/update |
| `java.specification.version` | Phiên bản đặc tả Java Platform mà runtime triển khai |
| `java.vm.version` | Phiên bản build của JVM implementation |
| `java.vm.specification.version` | Phiên bản đặc tả JVM mà implementation tuân theo |
| `java.class.version` | Phiên bản định dạng class file mà runtime hỗ trợ |

Ví dụ, một runtime có thể báo Java 21 ở `java.specification.version`, trong khi `java.runtime.version` chứa số bản cập nhật và thông tin build cụ thể. `java.vm.version` mô tả bản build của máy ảo. Các chuỗi này có định dạng thay đổi theo phiên bản và nhà cung cấp; không nên phân tích chúng bằng một biểu thức cố định nếu chưa biết quy ước của bản phân phối.

### 2.2. Kiểm tra từ terminal

Các lệnh cơ bản:

```bash
java -version
javac -version
```

`java -version` cho biết chương trình `java` được tìm thấy qua môi trường shell hiện tại. `javac -version` cho biết trình biên dịch được gọi bởi lệnh `javac`. Hai lệnh có thể trỏ đến hai bản cài khác nhau.

Từ Java 9 trở lên, có thể dùng:

```bash
java --version
```

Để xem các system properties của runtime mà lệnh vừa khởi chạy:

```bash
java -XshowSettings:properties -version
```

Tìm các dòng `java.version`, `java.runtime.version`, `java.specification.version`, `java.vm.version`, `java.home` và các thuộc tính liên quan. Lệnh này khởi chạy một JVM mới chỉ để in thông tin; nó không tự đọc cấu hình của một dịch vụ Java đang chạy khác.

### 2.3. Kiểm tra đường dẫn thực thi

Nếu máy có nhiều JDK, hãy xác định lệnh đang được shell phân giải đến đâu.

Trên Windows PowerShell:

```powershell
Get-Command java -All
Get-Command javac -All
where.exe java
where.exe javac
```

Trên Linux hoặc macOS:

```bash
type -a java
type -a javac
which -a java
which -a javac
```

Kết quả giúp phát hiện nhiều bản cài trong `PATH`, shim của công cụ quản lý phiên bản hoặc script wrapper. Nếu lệnh `java` đầu tiên không nằm trong JDK mà bạn dự định dùng, hãy sửa `PATH` hoặc gọi bằng đường dẫn tuyệt đối để loại bỏ sự mơ hồ.

`JAVA_HOME` thường được script build, IDE hoặc dịch vụ dùng để chọn JDK. Tuy nhiên, biến này không tự bảo đảm lệnh `java` trong mọi terminal sẽ dùng cùng bản cài; thứ tự `PATH` và cấu hình riêng của ứng dụng vẫn có thể quyết định executable thực tế.

## 3. Đọc nhà cung cấp và tên JVM implementation

Java có nhiều bản phân phối. Các bản phân phối có thể đóng gói cùng một phiên bản đặc tả Java nhưng khác nhà cung cấp, lịch phát hành, bản vá, tùy chọn và công cụ hỗ trợ.

Những system properties hữu ích:

| Thuộc tính | Câu hỏi trả lời |
|---|---|
| `java.vendor` | Nhà cung cấp bản phân phối Java là ai? |
| `java.vendor.url` | URL thông tin của nhà cung cấp, nếu được khai báo |
| `java.vm.vendor` | Nhà cung cấp hoặc đơn vị triển khai JVM là ai? |
| `java.vm.name` | Tên implementation của JVM là gì? |
| `java.runtime.name` | Tên môi trường runtime được phân phối là gì? |
| `java.vm.version` | Bản build của JVM là phiên bản nào? |

Ví dụ, `java.vm.name` có thể chứa `OpenJDK 64-Bit Server VM` trên HotSpot hoặc tên tương ứng của Eclipse OpenJ9. Chuỗi cụ thể phụ thuộc bản phân phối. `java.vendor` và `java.vm.vendor` có thể giống nhau, nhưng không bắt buộc phải giống vì nhà cung cấp JDK có thể đóng gói một JVM do dự án hoặc tổ chức khác phát triển.

Không nên chỉ suy ra nhà cung cấp từ tên thư mục cài đặt hoặc tên file JAR. Hãy đọc thuộc tính của runtime thực tế, đồng thời đối chiếu với thông tin build khi cần xác định bản vá hoặc nguồn phân phối.

## 4. Đọc kiến trúc CPU và mô hình tiến trình

### 4.1. Phân biệt kiến trúc máy, hệ điều hành và JVM

Ba khái niệm thường bị nhầm lẫn:

- **Kiến trúc phần cứng:** loại CPU của máy, ví dụ x86-64 hoặc ARM64.
- **Kiến trúc hệ điều hành:** hệ điều hành và môi trường người dùng đang chạy, có thể là 64-bit hoặc 32-bit.
- **Kiến trúc tiến trình JVM:** kiến trúc mà executable JVM đang dùng. Một JVM 32-bit có thể chạy trên hệ điều hành 64-bit nếu hệ điều hành hỗ trợ; ngược lại, JVM 64-bit cần môi trường hệ điều hành và CPU phù hợp.

System property `os.arch` thường phản ánh kiến trúc mà JVM runtime nhận diện. Các giá trị phổ biến gồm `amd64` hoặc `x86_64` cho x86-64, `aarch64` hoặc `arm64` cho ARM 64-bit, và các tên khác tùy nền tảng. Tên có thể khác nhau giữa hệ điều hành và nhà cung cấp.

`os.arch` không phải một chuẩn hóa tên kiến trúc thống nhất cho mọi JVM. Nếu cần phân biệt chính xác kiến trúc phần cứng, kiến trúc hệ điều hành và kiến trúc tiến trình, hãy đối chiếu thuộc tính Java với công cụ của hệ điều hành.

### 4.2. Các thuộc tính Java liên quan

| Thuộc tính | Ý nghĩa và giới hạn |
|---|---|
| `os.name` | Tên hệ điều hành được runtime báo |
| `os.version` | Phiên bản hệ điều hành được runtime báo |
| `os.arch` | Kiến trúc mà runtime nhận diện cho tiến trình Java |
| `sun.arch.data.model` | Thuộc tính riêng của một số implementation, thường báo `32` hoặc `64`; không phải API Java SE bắt buộc |
| `java.home` | Thư mục runtime mà JVM đang sử dụng |
| `java.library.path` | Các vị trí runtime tìm thư viện native theo cấu hình hiện tại |

Không nên phụ thuộc vào `sun.arch.data.model` trong logic ứng dụng vì đây là thuộc tính không thuộc đặc tả Java SE. Khi viết ứng dụng, ưu tiên API chuẩn và chỉ dùng thuộc tính implementation-specific trong công cụ chẩn đoán có kiểm soát.

### 4.3. Kiểm tra từ hệ điều hành

Trên Linux:

```bash
uname -m
lscpu
getconf LONG_BIT
```

`uname -m` báo kiến trúc máy mà kernel trình bày; `lscpu` cho thêm thông tin CPU và topology; `getconf LONG_BIT` báo độ rộng môi trường người dùng theo cấu hình hệ thống. Trong container, các lệnh có thể hiển thị góc nhìn của container hoặc host tùy namespace và runtime.

Trên macOS:

```bash
uname -m
```

Trên Windows PowerShell:

```powershell
Get-CimInstance Win32_OperatingSystem | Select-Object Caption, OSArchitecture
Get-CimInstance Win32_Processor | Select-Object Name, AddressWidth, DataWidth
```

Để kết luận JVM đang chạy kiến trúc nào, hãy xem `os.arch` từ chính JVM và đối chiếu với thông tin hệ điều hành. Ví dụ, máy có CPU x86-64 không có nghĩa mọi tiến trình Java đều là 64-bit; một JVM 32-bit vẫn có thể chạy trên hệ thống đó.

### 4.4. CPU khả dụng trong container

Trong container hoặc môi trường điều phối, số CPU mà JVM có thể sử dụng có thể nhỏ hơn số lõi vật lý của máy host. Giới hạn có thể đến từ CPU quota, cpuset hoặc cấu hình runtime container. Điều này ảnh hưởng đến số luồng GC, thread pool, ForkJoinPool và những quyết định tối ưu của JVM.

Trong Java, có thể quan sát số processor mà runtime báo:

```java
int processors = Runtime.getRuntime().availableProcessors();
System.out.println("availableProcessors=" + processors);
```

Trên HotSpot hiện đại, khả năng nhận diện giới hạn container và tùy chọn `-XX:ActiveProcessorCount` có thể ảnh hưởng đến số CPU được JVM dùng cho tính toán nội bộ. Hỗ trợ và mặc định phụ thuộc phiên bản JDK, bản cập nhật và nhà cung cấp. Không nên so sánh trực tiếp `availableProcessors()` với số lõi host rồi kết luận JVM nhận sai nếu ứng dụng đang chạy trong container có giới hạn.

## 5. Đọc cấu hình hiệu lực của JVM

**Cấu hình hiệu lực** là trạng thái JVM thực sự sử dụng sau khi kết hợp các nguồn cấu hình. Nó có thể bao gồm:

- Cờ dòng lệnh như `-Xms`, `-Xmx`, `-Xss`, `-XX:+UseG1GC` hoặc `-XX:MaxRAMPercentage`.
- System properties được truyền bằng `-Dname=value`.
- Biến môi trường có thể được launcher hoặc JVM đọc.
- Giá trị mặc định và các quyết định ergonomics dựa trên RAM, CPU, container hoặc phiên bản runtime.
- Cấu hình do script, service manager, IDE, container entrypoint hoặc nền tảng triển khai bổ sung.

Điều quan trọng là phải kiểm tra đúng tiến trình. Một lệnh `java -XshowSettings:properties -version` chỉ mô tả JVM mới được tạo bởi lệnh đó; nó không thể thay thế việc kiểm tra JVM đang xử lý request thật.

### 5.1. Tham số JVM và system properties

Hai nhóm tham số thường gặp:

| Nhóm | Ví dụ | Mục đích |
|---|---|---|
| JVM options | `-Xms512m`, `-Xmx2g`, `-Xss1m`, `-XX:+UseG1GC` | Điều chỉnh heap, stack, GC và hành vi implementation |
| System properties | `-Dapp.env=production`, `-Duser.timezone=UTC` | Truyền cặp tên/giá trị cho ứng dụng và thư viện qua `System.getProperty()` |

Ví dụ:

```bash
java -Xms512m -Xmx2g -Dapp.env=production -jar service.jar
```

Trong ví dụ này, `-Xms512m` yêu cầu heap ban đầu 512 MB, `-Xmx2g` đặt giới hạn heap tối đa 2 GB và `-Dapp.env=production` tạo system property `app.env`. Đơn vị và khả năng chấp nhận của từng cờ phụ thuộc JVM; cần kiểm tra tài liệu của implementation và phiên bản đang dùng.

System property không phải biến môi trường. Ứng dụng đọc property bằng `System.getProperty("app.env")`, còn biến môi trường được đọc bằng `System.getenv("APP_ENV")`. Tên và giá trị của hai loại này không tự động đồng bộ với nhau.

### 5.2. Biến môi trường có thể đưa thêm tùy chọn

Một số biến môi trường có thể ảnh hưởng đến cách JVM khởi động:

| Biến môi trường | Vai trò |
|---|---|
| `JAVA_HOME` | Thường được script hoặc công cụ dùng để chọn bản cài Java; không tự động quyết định mọi lệnh `java` |
| `PATH` | Quyết định shell tìm executable `java`/`javac` nào trước |
| `JDK_JAVA_OPTIONS` | Trên JDK 9 trở lên, launcher có thể thêm các tùy chọn này vào lệnh khởi chạy |
| `JAVA_TOOL_OPTIONS` | Có thể thêm tùy chọn khi JVM được tạo qua giao diện khởi tạo VM; hữu ích cả với ứng dụng nhúng JVM |
| `_JAVA_OPTIONS` | Biến được một số implementation, đặc biệt HotSpot, hỗ trợ; không nên coi là giao diện di động giữa mọi JVM |
| `JAVA_OPTS` | Tên biến thường do script triển khai tự quy ước; bản thân Java launcher không mặc định xử lý biến này |

Ví dụ, một service wrapper có thể đọc `JAVA_OPTS` rồi nối vào lệnh `java`; nếu chạy `java` trực tiếp trong terminal, biến đó có thể không có tác dụng. Ngược lại, `JDK_JAVA_OPTIONS` hoặc `JAVA_TOOL_OPTIONS` có thể đưa cờ vào JVM ngay cả khi chúng không xuất hiện rõ trong dòng lệnh mà người vận hành tưởng mình đã cấu hình.

Không nên đặt cùng một tùy chọn ở nhiều nguồn rồi dựa vào một quy tắc ưu tiên chung. Thứ tự xử lý và cách giải quyết cờ lặp có thể phụ thuộc launcher, loại tùy chọn và implementation. Khi phát hiện giá trị khác dự kiến, hãy xem command line, environment, flags hiệu lực và script khởi chạy cùng nhau.

## 6. Kiểm tra JVM đang chạy bằng jcmd

Với JVM hỗ trợ Attach API và công cụ JDK tương ứng, `jcmd` là cách hữu ích để xem cấu hình của tiến trình thật.

Liệt kê tiến trình Java:

```bash
jcmd -l
```

Giả sử PID của ứng dụng là `24680`, có thể kiểm tra:

```bash
jcmd 24680 VM.version
jcmd 24680 VM.command_line
jcmd 24680 VM.flags -all
jcmd 24680 VM.system_properties
jcmd 24680 VM.info
```

| Lệnh | Thông tin cần tìm |
|---|---|
| `VM.version` | Phiên bản JVM đang chạy |
| `VM.command_line` | Thông tin command line mà JVM ghi nhận |
| `VM.flags -all` | Giá trị các cờ VM, bao gồm nhiều cờ mặc định và cờ hiệu lực |
| `VM.system_properties` | System properties của tiến trình |
| `VM.info` | Thông tin tổng hợp về JVM và môi trường runtime theo implementation |

Danh sách lệnh và trường dữ liệu có thể khác theo JDK/implementation. Dùng `jcmd 24680 help` để xem lệnh mà tiến trình hỗ trợ. Attach có thể bị giới hạn bởi quyền người dùng, cấu hình bảo mật, container hoặc tùy chọn khởi chạy; hãy chạy công cụ với quyền phù hợp và trong cùng môi trường hệ điều hành/namespace khi cần.

Với HotSpot, `jcmd PID VM.flags -all` đặc biệt hữu ích khi cần đối chiếu giá trị cờ như `InitialHeapSize`, `MaxHeapSize`, `UseG1GC`, `ActiveProcessorCount` hoặc các tỷ lệ bộ nhớ. Không nên giả định mọi cờ có mặt hoặc mang cùng tên trên JVM khác.

### 6.1. Xem cấu hình trước khi ứng dụng khởi chạy

Để xem các nhóm thông tin khi khởi chạy một JVM mới:

```bash
java -XshowSettings:all -version
```

Có thể chọn phạm vi hẹp hơn:

```bash
java -XshowSettings:properties -version
java -XshowSettings:vm -version
java -XshowSettings:system -version
```

Các nhóm `-XshowSettings` có sẵn tùy phiên bản JDK. Chúng hữu ích để kiểm tra một cấu hình khởi chạy mới, nhưng nếu ứng dụng đang chạy trong service manager hoặc container, vẫn cần kiểm tra command line và trạng thái của chính tiến trình ứng dụng.

Trên HotSpot, có thể in các giá trị cờ cuối cùng trong lúc khởi động:

```bash
java -XX:+PrintFlagsFinal -version
```

Đây là tùy chọn riêng của HotSpot và các bản tương thích; không phải cờ di động của mọi JVM. Kết quả có thể dài, nên lọc theo tên cờ cần điều tra. Khi kiểm tra tiến trình đã chạy, ưu tiên lệnh chẩn đoán attach nếu implementation hỗ trợ.

## 7. Đọc thông tin runtime từ bên trong ứng dụng

Ứng dụng có thể ghi lại một tập thông tin chẩn đoán lúc khởi động. Điều này hữu ích khi log được gửi về tập trung và mỗi instance có thể chạy trên một image hoặc node khác nhau.

Ví dụ sau dùng API Java chuẩn để đọc system properties, VM input arguments và thông tin runtime cơ bản:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.RuntimeMXBean;

public class RuntimeFingerprint {
    public static void main(String[] args) {
        String[] keys = {
            "java.version",
            "java.runtime.version",
            "java.specification.version",
            "java.vendor",
            "java.vm.name",
            "java.vm.vendor",
            "java.vm.version",
            "java.home",
            "os.name",
            "os.version",
            "os.arch",
            "sun.arch.data.model"
        };

        for (String key : keys) {
            System.out.printf("%s=%s%n", key, System.getProperty(key));
        }

        Runtime runtime = Runtime.getRuntime();
        System.out.println("availableProcessors=" + runtime.availableProcessors());
        System.out.println("maxHeapBytes=" + runtime.maxMemory());

        RuntimeMXBean vm = ManagementFactory.getRuntimeMXBean();
        System.out.println("vmName=" + vm.getVmName());
        System.out.println("vmVendor=" + vm.getVmVendor());
        System.out.println("vmVersion=" + vm.getVmVersion());
        System.out.println("vmInputArguments=" + vm.getInputArguments());
    }
}
```

`RuntimeMXBean.getInputArguments()` trả về các đối số được truyền cho JVM theo thông tin runtime quản lý; không nhất thiết bao gồm mọi cấu hình được tính toán từ mặc định hoặc mọi nguồn bên ngoài. `Runtime.availableProcessors()` và `Runtime.maxMemory()` cung cấp góc nhìn hữu ích của tiến trình, nhưng không thay thế dữ liệu flags chi tiết khi cần chẩn đoán sâu.

Thuộc tính `sun.arch.data.model` không phải thuộc tính chuẩn bắt buộc. Nếu không được runtime hỗ trợ, kết quả có thể là `null`. Trong hệ thống cần hỗ trợ nhiều JVM, hãy chấp nhận thuộc tính tùy chọn có thể vắng mặt.

Không nên ghi toàn bộ system properties hoặc biến môi trường vào log công khai một cách không chọn lọc. Một số giá trị có thể chứa đường dẫn nội bộ, thông tin định danh, endpoint hoặc dữ liệu nhạy cảm do ứng dụng tự đặt. Hãy chọn danh sách thuộc tính cần thiết và kiểm soát quyền truy cập log.

## 8. Đối chiếu cấu hình bộ nhớ và CPU hiệu lực

### 8.1. Heap tối đa không đồng nghĩa RAM tối đa của tiến trình

Các cờ `-Xms` và `-Xmx` thường được dùng để điều chỉnh heap ban đầu và tối đa. Tuy nhiên, tiến trình Java còn dùng Metaspace, thread stack, code cache, direct buffer, thư viện native và cấu trúc nội bộ JVM. Vì vậy, `-Xmx2g` không có nghĩa tiến trình sẽ chỉ dùng tối đa 2 GB RAM.

Với HotSpot, các cờ như `MaxRAMPercentage`, `InitialRAMPercentage` và khả năng nhận diện giới hạn container có thể ảnh hưởng đến cách JVM tính heap khi không đặt `-Xmx` rõ ràng. Giá trị thực tế cần được xác nhận bằng flags hiệu lực và số liệu của tiến trình.

### 8.2. Số CPU ảnh hưởng đến cấu hình runtime

JVM có thể chọn số luồng GC, mức song song hoặc kích thước một số pool dựa trên số CPU mà runtime nhận diện. Trong container, `availableProcessors()` có thể phản ánh giới hạn CPU được cấp, hoặc giá trị bị ghi đè bởi tùy chọn như `-XX:ActiveProcessorCount` trên HotSpot.

Nếu ứng dụng tạo thread pool theo `Runtime.availableProcessors()`, cần hiểu con số đó đến từ JVM và môi trường giới hạn nào. Một cấu hình thread pool lấy theo số lõi vật lý của host có thể quá lớn đối với container chỉ được cấp một phần CPU.

## 9. Quy trình chẩn đoán thực tế

Khi một ứng dụng chạy khác với môi trường phát triển, hãy thu thập thông tin theo thứ tự sau:

1. **Xác định executable:** kiểm tra `PATH`, `JAVA_HOME`, `Get-Command`/`where.exe` hoặc `type -a` để biết lệnh `java` và `javac` nào đang được gọi.
2. **Đọc phiên bản và nhà cung cấp:** lấy `java -version`, `java.vendor`, `java.vm.vendor`, `java.vm.name`, `java.runtime.version` và `java.vm.version`.
3. **Xác định kiến trúc tiến trình:** đọc `os.arch`, thuộc tính data model nếu có và đối chiếu với thông tin hệ điều hành.
4. **Xem cấu hình tiến trình thật:** dùng `jcmd PID VM.command_line`, `VM.flags -all` và `VM.system_properties` khi JVM hỗ trợ.
5. **Kiểm tra giới hạn tài nguyên:** so sánh heap flags, `availableProcessors()`, giới hạn container và số liệu bộ nhớ/CPU của hệ điều hành.
6. **Đối chiếu môi trường build:** kiểm tra `javac -version`, tùy chọn `--release`, dependency và runtime image được đóng gói.
7. **Lưu dấu vết có thể so sánh:** ghi lại phiên bản, nhà cung cấp, kiến trúc, cờ quan trọng và giới hạn tài nguyên cho mỗi lần triển khai.

### Ví dụ: cùng mã nguồn nhưng hai môi trường chạy khác nhau

Giả sử môi trường phát triển báo Java 21, HotSpot 64-bit, 8 processor khả dụng và heap tối đa 4 GB. Container production lại báo Java 17, một processor khả dụng và heap tối đa 768 MB. Cùng một artifact có thể:

- Không chạy được nếu bytecode hoặc API yêu cầu Java 21.
- Chạy với mức song song thấp hơn vì runtime chỉ nhận một processor.
- Gặp áp lực GC sớm hơn vì heap tối đa nhỏ hơn.
- Có hành vi khác nếu vendor, GC mặc định hoặc cờ JVM khác nhau.

Khi thấy khác biệt, hãy đối chiếu thông tin runtime của từng tiến trình và xác định thay đổi đến từ phiên bản, nhà cung cấp, kiến trúc, giới hạn container hay cờ khởi chạy. Tránh thay nhiều cờ cùng lúc trước khi đã có số liệu nền để so sánh.

## 10. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| `JAVA_HOME` cho biết chắc JVM đang chạy | Nó thường hướng dẫn công cụ hoặc script; phải kiểm tra executable và thuộc tính của tiến trình thực tế |
| `java -version` trong terminal mô tả service đang chạy | Lệnh tạo một JVM mới; dùng `jcmd` hoặc thông tin do chính service ghi lại để xem tiến trình hiện hữu |
| `java.version` và `java.vm.version` luôn giống nhau | Một thuộc tính nói về runtime/platform, thuộc tính kia nói về bản build JVM |
| `java.vendor` và `java.vm.vendor` luôn là một | Bản phân phối Java và implementation JVM có thể có nhà cung cấp khác nhau |
| `os.arch` luôn là tên chính xác của CPU vật lý | Nó phản ánh kiến trúc runtime nhận diện; cần đối chiếu với hệ điều hành và tiến trình |
| Máy có CPU 64-bit thì JVM chắc chắn 64-bit | JVM có thể là tiến trình 32-bit trên hệ điều hành 64-bit nếu được hỗ trợ |
| `-Xmx` là giới hạn RAM của toàn tiến trình | Đây chỉ là giới hạn heap; tiến trình còn dùng native memory và nhiều vùng khác |
| `JAVA_OPTS` luôn được Java launcher đọc | Đây thường là quy ước của script; launcher có các cơ chế riêng như `JDK_JAVA_OPTIONS` |
| Cờ ghi trong file cấu hình là giá trị đang có hiệu lực | Phải kiểm tra command line, environment, flags runtime và giới hạn tài nguyên sau khi ứng dụng khởi chạy |

## 11. Tự kiểm tra kiến thức

1. `java.version`, `java.runtime.version` và `java.vm.version` mô tả những điều gì khác nhau?
2. Vì sao `java -version` và `javac -version` có thể trả về thông tin của hai bản cài khác nhau?
3. Phân biệt `java.vendor`, `java.vm.vendor` và `java.vm.name`.
4. `os.arch` cho biết điều gì? Vì sao cần đối chiếu với kiến trúc hệ điều hành và tiến trình?
5. Một máy x86-64 có thể chạy JVM 32-bit trong trường hợp nào?
6. Phân biệt JVM options như `-Xmx` với system properties như `-Dapp.env=production`.
7. `JAVA_HOME`, `PATH`, `JDK_JAVA_OPTIONS`, `JAVA_TOOL_OPTIONS` và `JAVA_OPTS` có vai trò gì?
8. Vì sao `jcmd PID VM.flags -all` có giá trị hơn việc chỉ xem một lệnh khởi chạy dự kiến?
9. Tại sao heap tối đa không bằng giới hạn RAM của toàn bộ tiến trình Java?
10. Container CPU quota có thể ảnh hưởng đến `Runtime.availableProcessors()` và thread pool như thế nào?

## 12. Ghi nhớ

Để hiểu một ứng dụng Java đang chạy trong môi trường nào, cần xác định đúng tiến trình và thu thập phiên bản runtime, phiên bản JVM, nhà cung cấp, kiến trúc tiến trình, system properties, JVM flags và giới hạn tài nguyên. `java -version` và `-XshowSettings` hữu ích để kiểm tra một lần khởi chạy mới; `jcmd` cùng thông tin do ứng dụng ghi lại giúp quan sát tiến trình thật. Khi so sánh hai môi trường, hãy dùng cùng một bộ dữ liệu để tìm ra khác biệt có ảnh hưởng đến tương thích, bộ nhớ, CPU và hành vi runtime.
