# Mối liên hệ giữa JVM, tiến trình, luồng và tài nguyên máy tính

JVM chạy bên trong một tiến trình của hệ điều hành và sử dụng tài nguyên mà hệ điều hành cấp cho tiến trình đó. Bên trong JVM có heap, vùng lưu metadata lớp, bộ thu gom rác, trình biên dịch JIT và nhiều luồng runtime. Ứng dụng Java cũng tạo luồng, cấp phát đối tượng, mở tệp, kết nối mạng và sử dụng bộ nhớ native. Vì vậy, một ứng dụng có thể gặp vấn đề về CPU, bộ nhớ hoặc tài nguyên hệ điều hành ngay cả khi heap Java vẫn còn nhiều chỗ trống.

Muốn giải thích đúng một vấn đề runtime, cần nhìn đồng thời ở hai cấp độ: **bên trong JVM** và **tiến trình dưới góc nhìn hệ điều hành**. Heap dump cho biết nhiều điều về đối tượng Java; thread dump cho biết trạng thái các luồng Java; GC log và Java Flight Recorder (JFR) ghi lại hoạt động runtime. Các công cụ của hệ điều hành bổ sung thông tin về CPU, bộ nhớ tiến trình, số luồng và handle đang được sử dụng.

## 1. Bốn khái niệm cần phân biệt

### Tiến trình hệ điều hành

Tiến trình (process) là một chương trình đang chạy dưới sự quản lý của hệ điều hành. Hệ điều hành cấp cho tiến trình một không gian địa chỉ ảo riêng, mã định danh (PID), quyền truy cập và khả năng sử dụng tài nguyên. Tùy hệ điều hành, tiến trình có thể sở hữu hoặc mở các tài nguyên như:

- Các vùng bộ nhớ ảo và trang bộ nhớ vật lý đang cư trú.
- Một hoặc nhiều luồng hệ điều hành (OS thread).
- Tệp đang mở, socket mạng, pipe và các handle khác.
- Bộ định thời CPU, thông tin bảo mật, biến môi trường và tham số khởi chạy.

Không gian địa chỉ ảo của tiến trình tạo ra ranh giới bảo vệ giữa các tiến trình. Một tiến trình thường không thể tùy ý đọc hoặc ghi bộ nhớ của tiến trình khác. Tuy nhiên, nhiều tiến trình vẫn có thể chia sẻ dữ liệu qua tệp, socket, bộ nhớ chia sẻ hoặc các cơ chế IPC.

### JVM

JVM (Java Virtual Machine) là môi trường thực thi bytecode Java. JVM quản lý việc nạp lớp, liên kết, thực thi bytecode, biên dịch JIT, cấp phát đối tượng, thu gom rác, đồng bộ hóa và tương tác với mã native.

Trong cách chạy phổ biến, lệnh `java` khởi chạy một tiến trình; mã native của trình khởi chạy nạp thư viện JVM và tạo một JVM bên trong tiến trình đó. JVM sử dụng các vùng bộ nhớ và luồng thuộc tiến trình. JVM không phải một tiến trình hệ điều hành riêng nằm bên cạnh tiến trình Java.

Đây là mô hình thường gặp khi chạy ứng dụng bằng lệnh `java`. Một số ứng dụng native có thể nhúng JVM thông qua JNI Invocation API; khi đó tiến trình chủ được tạo bởi ứng dụng native và JVM được khởi tạo bên trong tiến trình đó. Cách triển khai và giới hạn số JVM trong một tiến trình phụ thuộc nhà cung cấp.

### Luồng

Luồng (thread) là đơn vị thực thi độc lập trong một tiến trình. Các luồng trong cùng tiến trình thường chia sẻ không gian địa chỉ, heap, mã chương trình và các tài nguyên tiến trình. Mỗi luồng có trạng thái thực thi và stack riêng theo mô hình luồng tương ứng.

JVM có các luồng thực thi mã ứng dụng và các luồng nội bộ. Ví dụ, luồng GC thu gom rác, luồng JIT biên dịch mã nóng, luồng xử lý tín hiệu hoặc các luồng dịch vụ khác. Những luồng nội bộ cũng tiêu thụ CPU, bộ nhớ stack và tài nguyên hệ điều hành.

### Tài nguyên máy tính

Tài nguyên máy tính là các năng lực và đối tượng mà tiến trình sử dụng, gồm CPU, RAM, bộ nhớ ảo, luồng, thiết bị lưu trữ, tệp, socket, băng thông mạng và các giới hạn do hệ điều hành hoặc container áp đặt.

Một ứng dụng Java có thể hoạt động tốt ở cấp độ logic nhưng vẫn bị giới hạn bởi tài nguyên bên ngoài JVM. Ví dụ: hết file descriptor khiến ứng dụng không mở được socket mới; thiếu bộ nhớ native khiến JVM không tạo thêm OS thread; CPU quota thấp khiến thời gian xử lý request tăng dù heap vẫn ổn định.

## 2. Quan hệ giữa tiến trình và JVM

Trong cách khởi chạy thông thường, có thể hình dung cấu trúc như sau:

~~~mermaid
flowchart TB
    OS["Hệ điều hành"]
    P["Tiến trình Java (PID)"]
    JVM["JVM runtime"]
    APP["Mã ứng dụng Java"]
    RT["Các dịch vụ JVM"]
    HEAP["Heap và đối tượng"]
    META["Metadata lớp"]
    CODE["Code cache và cấu trúc runtime"]
    T1["Luồng ứng dụng"]
    T2["Luồng GC / JIT / service"]
    RES["Tệp, socket, CPU, RAM và handle"]
    OS --> P
    P --> JVM
    JVM --> APP
    JVM --> RT
    JVM --> HEAP
    JVM --> META
    JVM --> CODE
    JVM --> T1
    JVM --> T2
    P --> RES
    OS --> RES
~~~

Sơ đồ mô tả quan hệ logic, không phải ranh giới bộ nhớ chính xác của mọi JVM. JVM sử dụng tài nguyên của tiến trình; hệ điều hành mới là thành phần lập lịch OS thread, ánh xạ bộ nhớ ảo, quản lý tệp đang mở và áp dụng giới hạn tài nguyên.

Một PID thường đại diện cho một tiến trình Java khi khởi chạy bằng `java`. Các luồng Java của tiến trình đó có thể xuất hiện dưới dạng nhiều thread ID trong công cụ giám sát hệ điều hành. Nếu chạy ba bản sao dịch vụ bằng ba lệnh `java`, thông thường sẽ có ba tiến trình độc lập, mỗi tiến trình có heap, GC và vòng đời riêng.

Điều này có ý nghĩa trong vận hành:

- Khởi động lại một tiến trình JVM không trực tiếp khởi động lại các tiến trình Java khác.
- Heap của các JVM riêng biệt không tự động chia sẻ với nhau.
- Một tiến trình có thể kết thúc dù các tiến trình khác vẫn hoạt động.
- Nhiều JVM trên cùng máy cạnh tranh CPU, RAM, bộ nhớ native, đĩa và băng thông mạng.

## 3. JVM tổ chức bộ nhớ như thế nào?

Đặc tả JVM mô tả các vùng dữ liệu runtime theo chức năng. Cách bố trí vật lý cụ thể phụ thuộc triển khai. Với HotSpot, ngoài heap còn có nhiều vùng native memory và cấu trúc nội bộ.

| Vùng hoặc thành phần | Phạm vi chia sẻ | Mục đích | Liên hệ với tài nguyên tiến trình |
|---|---|---|---|
| Heap | Chia sẻ giữa các luồng | Lưu đối tượng và mảng Java | Thường là phần lớn vùng nhớ do GC quản lý; đóng góp vào bộ nhớ tiến trình. |
| Method area / metadata lớp | Chia sẻ | Lưu cấu trúc lớp, phương thức, runtime constant pool | Trong HotSpot, metadata lớp được lưu chủ yếu ở Metaspace, thuộc native memory. |
| Java stack của platform thread | Riêng từng luồng | Lưu khung gọi phương thức, biến cục bộ và thông tin lời gọi | Thường gắn với stack native của OS thread; nhiều luồng làm tăng nhu cầu bộ nhớ native. |
| PC register | Riêng từng luồng | Theo dõi vị trí lệnh bytecode đang thực thi | Là trạng thái thực thi của luồng trong JVM. |
| Native method stack | Theo luồng khi dùng mã native | Hỗ trợ lời gọi phương thức native | Có thể liên quan đến stack và bộ nhớ do thư viện native sử dụng. |
| Code cache | Dùng chung trong JVM | Lưu mã máy do JIT biên dịch | Là bộ nhớ native; không nằm trong Java heap. |
| Direct buffer / native allocation | Tùy đối tượng và thư viện | Trao đổi dữ liệu I/O hoặc làm việc với native code | Có thể tiêu thụ RAM ngoài heap và chịu các giới hạn riêng. |
| Cấu trúc GC và runtime | Chủ yếu dùng chung | Theo dõi heap, quản lý GC, biên dịch và điều phối | Tiêu thụ native memory và CPU. |

### Heap không phải toàn bộ bộ nhớ của JVM

Heap chứa các đối tượng Java được quản lý bởi GC. Các tùy chọn `-Xms` và `-Xmx` cấu hình kích thước heap ban đầu và tối đa theo JVM. Ví dụ:

~~~bash
java -Xms512m -Xmx2g -jar service.jar
~~~

`-Xmx2g` đặt giới hạn heap tối đa khoảng 2 GiB. Điều đó không có nghĩa tiến trình chỉ có thể dùng tối đa 2 GiB RAM. JVM còn cần Metaspace, code cache, stack, cấu trúc GC, direct buffer, bộ nhớ native của thư viện và các vùng ánh xạ khác.

Do đó, mức sử dụng bộ nhớ của tiến trình (chẳng hạn RSS trên Linux hoặc Working Set trên Windows) có thể lớn hơn đáng kể so với lượng heap đang dùng. Ngược lại, heap có thể được JVM dành trước hoặc commit theo cách riêng của triển khai; không nên đồng nhất kích thước heap được cấu hình, heap đã commit, heap đang dùng và RAM vật lý tiến trình đang cư trú.

### Metaspace và các vùng native

Trong HotSpot từ Java 8, metadata lớp được lưu chủ yếu trong Metaspace, sử dụng native memory. Khi ứng dụng nạp rất nhiều lớp, tạo class loader liên tục hoặc giữ class loader lâu hơn dự kiến, Metaspace có thể tăng. Giới hạn có thể được cấu hình bằng `-XX:MaxMetaspaceSize`, nhưng đặt giới hạn quá thấp có thể gây `OutOfMemoryError: Metaspace`.

Code cache lưu mã máy mà JIT tạo ra. Direct byte buffer, thư viện JNI, TLS, driver, client native và một số thư viện xử lý dữ liệu cũng có thể sử dụng bộ nhớ ngoài heap. Những vùng này không được phản ánh đầy đủ trong biểu đồ heap thông thường.

### Stack và số lượng luồng

Mỗi platform thread thường có stack riêng. Tùy chọn `-Xss` điều chỉnh kích thước stack cho mỗi platform thread theo JVM. Nếu một ứng dụng tạo quá nhiều platform thread, tổng nhu cầu bộ nhớ stack và tài nguyên OS thread có thể tăng đáng kể.

Virtual thread (được chuẩn hóa từ Java 21) có mô hình khác: JVM quản lý trạng thái và stack của chúng theo các stack chunk, thường lưu trong heap, và lập lịch chúng trên một nhóm platform thread gọi là carrier thread. Virtual thread không chiếm một OS thread riêng trong toàn bộ thời gian sống. Tuy vậy, chúng vẫn tiêu thụ bộ nhớ, đối tượng và tài nguyên khi chạy; thao tác chặn hoặc lời gọi native trong một số trường hợp có thể làm carrier thread bị giữ lại. Chi tiết tối ưu phụ thuộc phiên bản JDK và loại tác vụ.

## 4. Luồng Java và luồng hệ điều hành

### Platform thread

Trong các JVM hiện đại phổ biến, platform thread thường ánh xạ một-một với OS thread. Khi một platform thread thực thi mã Java, hệ điều hành lập lịch OS thread đó lên CPU. Nếu luồng chờ I/O hoặc chờ khóa, OS thread có thể bị chặn hoặc chuyển sang trạng thái chờ.

Tạo nhiều platform thread đồng nghĩa JVM yêu cầu hệ điều hành tạo thêm OS thread. Việc này có chi phí tạo luồng, stack, cấu trúc kernel và lập lịch. Khi số luồng tăng quá mức, ứng dụng có thể tốn nhiều bộ nhớ, tăng chuyển ngữ cảnh và tranh chấp CPU.

### Virtual thread

Virtual thread cho phép ứng dụng tạo số lượng luồng logic lớn với chi phí thấp hơn platform thread trong các workload có nhiều thao tác chờ. JVM lập lịch virtual thread lên các carrier platform thread. Khi virtual thread chờ ở thao tác có thể tháo khỏi carrier, carrier có thể chạy virtual thread khác.

Virtual thread không làm CPU xử lý nhanh hơn và không tạo thêm năng lực CPU. Với tác vụ tính toán nặng, số CPU lõi và CPU quota vẫn là giới hạn. Virtual thread cũng không làm biến mất giới hạn kết nối cơ sở dữ liệu, socket, file descriptor hoặc giới hạn dịch vụ bên ngoài. Ứng dụng vẫn cần giới hạn đồng thời ở những tài nguyên có dung lượng hữu hạn.

### Các trạng thái của luồng Java

Java định nghĩa các trạng thái qua `Thread.State`:

| Trạng thái | Ý nghĩa |
|---|---|
| `NEW` | Đã tạo đối tượng Thread nhưng chưa gọi `start()`. |
| `RUNNABLE` | Đang sẵn sàng hoặc đang thực thi trong JVM; không nhất thiết đang chạy trên CPU tại đúng thời điểm quan sát. |
| `BLOCKED` | Đang chờ lấy intrinsic lock / monitor để vào hoặc tiếp tục một khối `synchronized`. |
| `WAITING` | Đang chờ vô thời hạn một luồng hoặc điều kiện khác, ví dụ `Object.wait()` không timeout hoặc `Thread.join()` không timeout. |
| `TIMED_WAITING` | Đang chờ trong một khoảng thời gian, ví dụ `sleep()`, `wait(timeout)` hoặc `join(timeout)`. |
| `TERMINATED` | Phương thức `run()` đã kết thúc. |

Trạng thái Java không phải bản sao trực tiếp của trạng thái OS thread. Ví dụ, `RUNNABLE` có thể bao gồm luồng đang thực thi và luồng đang chờ một số hoạt động ở tầng hệ điều hành. Khi đọc thread dump, cần xem cả stack trace, trạng thái, monitor và quan hệ giữa các luồng.

### Luồng daemon và non-daemon

Luồng daemon phục vụ công việc nền; sự tồn tại của luồng daemon không giữ JVM sống khi tất cả luồng non-daemon đã kết thúc. Luồng non-daemon thường thực hiện công việc chính của ứng dụng. JVM có thể bắt đầu shutdown bình thường khi không còn luồng non-daemon đang hoạt động, trừ khi ứng dụng gọi các cơ chế kết thúc khác.

Không nên đánh dấu mọi luồng nền là daemon để giải quyết vấn đề shutdown. Nếu một luồng daemon đang ghi dữ liệu hoặc hoàn tất giao dịch, JVM có thể dừng trước khi công việc đó hoàn tất. Các tác vụ cần bảo đảm hoàn thành nên có quy trình dừng và chờ rõ ràng.

## 5. Ai quản lý tài nguyên nào?

JVM và hệ điều hành phối hợp nhưng chịu trách nhiệm khác nhau:

| Tài nguyên | JVM / ứng dụng Java | Hệ điều hành |
|---|---|---|
| Đối tượng Java | Cấp phát trên heap; GC thu gom khi không còn reachable theo quy tắc tham chiếu | Cấp phát và ánh xạ bộ nhớ vật lý/ảo cho tiến trình. |
| Platform thread | API Java tạo, đồng bộ hóa và điều phối luồng ở tầng JVM | Tạo OS thread, lập lịch, chuyển ngữ cảnh và quản lý stack native. |
| Virtual thread | JVM tạo và lập lịch trên carrier thread | Lập lịch carrier OS thread; không lập lịch trực tiếp từng virtual thread như một OS thread riêng. |
| Tệp | Java API mở, đọc, ghi và đóng file handle | Kiểm tra quyền, cấp handle/file descriptor, thực hiện I/O. |
| Socket | Java networking API tạo và sử dụng kết nối | Quản lý socket, buffer kernel, port và tài nguyên mạng. |
| CPU | JIT tối ưu mã; GC và ứng dụng tiêu thụ thời gian CPU | Lập lịch thread trên CPU và áp dụng quota/ưu tiên. |
| Bộ nhớ native | JVM và thư viện native yêu cầu vùng nhớ | Cấp phát/ánh xạ trang bộ nhớ và áp dụng giới hạn tiến trình/container. |

GC quản lý vòng đời của đối tượng Java trên heap. GC không thay thế việc đóng tệp, socket, kết nối database, khóa hoặc tài nguyên native một cách có chủ đích. Một đối tượng Java có thể không còn được dùng trong logic nghiệp vụ nhưng vẫn giữ file descriptor hoặc native resource cho đến khi ứng dụng đóng nó hoặc cơ chế dọn dẹp khác chạy.

### Đóng tài nguyên một cách xác định

Với tài nguyên triển khai `AutoCloseable`, nên dùng try-with-resources:

~~~java
import java.io.BufferedReader;
import java.nio.file.Files;
import java.nio.file.Path;

public class ReadConfig {
    public static void main(String[] args) throws Exception {
        Path path = Path.of("config.properties");
        try (BufferedReader reader = Files.newBufferedReader(path)) {
            System.out.println(reader.readLine());
        }
    }
}
~~~

Khi rời khỏi khối `try`, Java gọi `close()` ngay cả khi thân khối ném ngoại lệ. Cách này giúp vòng đời tài nguyên gắn với phạm vi sử dụng rõ ràng. Áp dụng cùng nguyên tắc cho stream, socket, JDBC connection, statement, channel và các client có phương thức đóng.

Với thread pool hoặc executor, cần quản lý việc dừng, chờ tác vụ và giải phóng tài nguyên theo API của nó. Với direct buffer hoặc tài nguyên JNI, cần tuân thủ hợp đồng giải phóng của thư viện; không dựa vào GC để quyết định thời điểm thu hồi tài nguyên bên ngoài heap.

## 6. CPU: JVM thực thi, hệ điều hành lập lịch

JVM quyết định cách thực thi bytecode: thông dịch, biên dịch JIT và tối ưu mã dựa trên hành vi runtime. Tuy nhiên, hệ điều hành quyết định OS thread nào được chạy trên CPU, trong bao lâu và ở lõi nào.

CPU của tiến trình Java được tiêu thụ bởi nhiều hoạt động:

- Mã nghiệp vụ của ứng dụng và các thư viện.
- GC, gồm các giai đoạn đồng thời và các giai đoạn cần phối hợp với luồng ứng dụng.
- JIT compiler và các dịch vụ runtime.
- Xử lý serialization, mã hóa, nén, logging và I/O.
- Vòng lặp bận, tranh chấp khóa hoặc chuyển ngữ cảnh do có quá nhiều luồng.

Nếu CPU sử dụng cao, không thể mặc định mã nghiệp vụ là nguyên nhân. Một GC liên tục chạy, JIT biên dịch nhiều, vòng lặp polling hoặc một nhóm luồng tranh chấp khóa cũng có thể làm CPU tăng.

### Giới hạn CPU trong container

Trong môi trường container, CPU có thể bị giới hạn bằng quota hoặc cấu hình cgroup. Một máy có nhiều lõi vật lý không đồng nghĩa một container được phép sử dụng toàn bộ năng lực đó. JVM hiện đại có khả năng nhận diện nhiều giới hạn container, nhưng hành vi phụ thuộc phiên bản JDK và cấu hình.

`Runtime.getRuntime().availableProcessors()` trả về số bộ xử lý mà JVM nhìn thấy là khả dụng tại thời điểm gọi. Ứng dụng thường dùng giá trị này để cấu hình pool; cần kiểm tra trong chính container đang chạy vì số lõi nhìn thấy có thể khác máy host.

Nếu số worker lớn hơn nhiều năng lực CPU thực tế, tác vụ CPU-bound có thể tranh chấp và tăng thời gian phản hồi. Với tác vụ I/O-bound, số luồng đồng thời có thể lớn hơn số lõi, nhưng vẫn cần giới hạn socket, connection pool và tải của dịch vụ phụ thuộc.

## 7. Bộ nhớ tiến trình, heap và container memory

Khi giám sát Java, cần phân biệt ít nhất bốn số liệu:

1. **Heap used**: dung lượng heap đang được đối tượng sử dụng.
2. **Heap committed**: dung lượng heap JVM đã cam kết có thể sử dụng.
3. **Native memory**: bộ nhớ ngoài heap, ví dụ Metaspace, code cache, stack, direct buffer và thư viện native.
4. **Process RSS / Working Set**: phần bộ nhớ của tiến trình đang cư trú trong RAM theo cách đo của hệ điều hành.

Các số liệu không bằng nhau và có cách tính khác nhau. Một số vùng chia sẻ hoặc ánh xạ có thể được tính khác giữa RSS, PSS, Working Set và các bộ đếm container. Vì vậy, khi so sánh, phải kiểm tra định nghĩa metric của công cụ đang dùng.

### Ví dụ: heap ổn định nhưng container vẫn hết bộ nhớ

Giả sử một dịch vụ có `-Xmx2g`. Biểu đồ heap sau GC vẫn chỉ dao động quanh 700 MiB, nhưng bộ nhớ tiến trình tăng dần và container bị OOM kill.

Các khả năng cần kiểm tra gồm:

- Metaspace tăng do nạp nhiều lớp hoặc class loader không được giải phóng.
- Số platform thread tăng; mỗi luồng cần stack và tài nguyên kernel.
- Direct buffer hoặc thư viện native giữ nhiều vùng nhớ ngoài heap.
- JNI hoặc thư viện bên thứ ba cấp phát native memory mà không giải phóng.
- Bộ nhớ ánh xạ tệp, buffer I/O hoặc cache native tăng.
- Tiến trình khác trong cùng container hoặc sidecar cùng tiêu thụ memory limit.

Trong tình huống này, tăng `-Xmx` có thể làm tình hình xấu hơn vì heap có thể chiếm phần lớn giới hạn container còn lại. Cần đối chiếu heap, native memory, số luồng và bộ đếm container trước khi thay đổi cấu hình.

### OOM của JVM và OOM của hệ điều hành

Một số lỗi thường gặp:

| Dấu hiệu | Phạm vi | Hướng điều tra |
|---|---|---|
| `OutOfMemoryError: Java heap space` | Java heap | Heap dump, retained object, allocation rate, cấu trúc cache và vòng đời đối tượng. |
| `OutOfMemoryError: Metaspace` | Metadata lớp trong native memory | Số lớp được nạp, class loader, giới hạn Metaspace. |
| `OutOfMemoryError: unable to create native thread` | OS thread hoặc tài nguyên native liên quan | Số luồng, giới hạn user/process/container, stack size và native memory. |
| `OutOfMemoryError: Direct buffer memory` | Direct buffer ngoài heap | Số lượng và vòng đời direct buffer, giới hạn direct memory, thư viện NIO. |
| Tiến trình bị hệ điều hành/container kill | Giới hạn bộ nhớ tiến trình hoặc container | Kernel/container OOM event, RSS, memory limit, native memory và các tiến trình cùng container. |

OOM kill có thể kết thúc tiến trình mà không tạo được Java stack trace hoặc heap dump. Khi chạy container, cần xem trạng thái thoát, sự kiện OOM của nền tảng và log hệ điều hành; không chỉ tìm chuỗi `OutOfMemoryError` trong log ứng dụng.

## 8. Đo và chẩn đoán từ cả hai phía

Không có một công cụ đơn lẻ cho thấy toàn bộ tài nguyên. Nên ghép thông tin từ JVM với số liệu hệ điều hành trong cùng khoảng thời gian.

### Kiểm tra tiến trình và tài nguyên ở hệ điều hành

Trên Linux, một số lệnh thường dùng:

~~~bash
# Tìm tiến trình Java
ps -ef | grep '[j]ava'

# Xem CPU, RAM và trạng thái của các thread trong tiến trình
top -H -p <pid>

# Xem các thread của tiến trình
ps -L -p <pid> -o pid,tid,stat,pcpu,comm

# Xem giới hạn file descriptor và số lượng descriptor đang mở
ls /proc/<pid>/fd | wc -l
cat /proc/<pid>/limits
~~~

Trên Windows, có thể dùng Task Manager hoặc Process Explorer để xem CPU, Working Set, số thread và handle của tiến trình. PowerShell có thể hỗ trợ kiểm tra nhanh:

~~~powershell
Get-Process -Id <pid> | Select-Object Id, CPU, WorkingSet64, Threads, HandleCount
~~~

Các công cụ và tên metric khác nhau giữa hệ điều hành. Khi so sánh với JVM, hãy ghi rõ đơn vị, thời điểm lấy mẫu và PID để tránh ghép nhầm số liệu của tiến trình.

### Kiểm tra từ JVM bằng jcmd

`jcmd` thường là điểm bắt đầu hữu ích để hỏi một JVM đang chạy:

~~~bash
# Liệt kê JVM mà công cụ nhìn thấy
jcmd -l

# Xem dòng lệnh và cờ JVM
jcmd <pid> VM.command_line
jcmd <pid> VM.flags

# Xem thông tin heap
jcmd <pid> GC.heap_info

# Lấy thread dump
jcmd <pid> Thread.print
~~~

Lệnh chẩn đoán có thể cần cùng user hoặc quyền attach phù hợp. JVM bị treo nghiêm trọng, bị giới hạn quyền hoặc đã thoát có thể không nhận lệnh. Cần lưu output kèm thời gian, PID và phiên bản JDK.

### Theo dõi native memory

HotSpot cung cấp Native Memory Tracking (NMT) để theo dõi một số nhóm native memory mà JVM quản lý. Phải bật NMT lúc khởi chạy:

~~~bash
java -XX:NativeMemoryTracking=summary -jar service.jar
~~~

Sau đó có thể truy vấn:

~~~bash
jcmd <pid> VM.native_memory summary
~~~

Chế độ `detail` cung cấp thêm thông tin nhưng có thể có chi phí lớn hơn. NMT không theo dõi mọi vùng nhớ do mọi thư viện native cấp phát; vì vậy số liệu NMT không nhất thiết bằng toàn bộ RSS của tiến trình. Đây là một nguồn bằng chứng để khoanh vùng, cần đối chiếu với hệ điều hành và thư viện ứng dụng.

### GC log và heap dump

GC log cho biết hoạt động thu gom rác, thời gian pause, dung lượng heap trước/sau GC và các sự kiện liên quan. Trên HotSpot hiện đại, có thể bật unified logging:

~~~bash
java -Xlog:gc*:file=gc.log:time,uptime,level,tags -jar service.jar
~~~

Heap dump lưu đồ thị đối tượng Java tại một thời điểm. Có thể cấu hình tạo dump khi gặp heap OOM:

~~~bash
java -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=./dumps -jar service.jar
~~~

Hoặc yêu cầu dump từ tiến trình đang chạy:

~~~bash
jcmd <pid> GC.heap_dump ./heap.hprof
~~~

Heap dump hữu ích để tìm đối tượng được giữ lại, đường dẫn tham chiếu và cấu trúc chiếm heap. Nó không mô tả đầy đủ native memory, file descriptor hoặc toàn bộ bộ nhớ tiến trình. Dump có thể lớn, tốn I/O và làm ứng dụng tạm dừng; cần bảo đảm đủ dung lượng lưu trữ và kiểm soát quyền truy cập vì dump có thể chứa dữ liệu nhạy cảm của ứng dụng.

### Thread dump và Java Flight Recorder

Thread dump ghi lại stack trace, trạng thái luồng và một số thông tin đồng bộ hóa tại thời điểm lấy mẫu. Lấy nhiều thread dump cách nhau vài giây có thể giúp phân biệt một trạng thái chờ ngắn với một luồng bị kẹt lâu, đồng thời phát hiện deadlock hoặc tranh chấp khóa.

JFR ghi nhận sự kiện runtime như CPU sampling, allocation, GC, thread park, monitor contention, I/O và nhiều sự kiện khác tùy cấu hình. Ví dụ có thể chạy một bản ghi ngắn:

~~~bash
jcmd <pid> JFR.start name=runtime-check settings=profile duration=60s filename=runtime-check.jfr
~~~

Sau khi hoàn tất, mở tệp `.jfr` bằng Java Mission Control (JMC) để xem sự kiện và tương quan thời gian. JFR hữu ích khi cần hiểu CPU đang được dùng ở đâu, allocation đến từ phương thức nào, GC diễn ra ra sao và luồng dành thời gian chờ ở đâu. Chi phí ghi phụ thuộc loại sự kiện và cấu hình; nên chọn thời lượng, mức chi tiết và nơi lưu phù hợp.

## 9. Kết hợp bằng chứng để tìm nguyên nhân

Một quy trình điều tra có thể đi theo các bước:

1. Xác định đúng PID, thời điểm sự cố, phiên bản JDK, giới hạn container và câu lệnh khởi chạy.
2. Kiểm tra CPU, RSS/Working Set, số luồng, handle/file descriptor và sự kiện OOM từ hệ điều hành.
3. Lấy heap info, GC log, thread dump và các cờ JVM tại cùng khoảng thời gian.
4. Nếu heap không giải thích được mức dùng RAM, bật hoặc truy vấn NMT khi điều kiện cho phép; kiểm tra direct buffer và thư viện native.
5. Dùng JFR để xác định hoạt động CPU, allocation, GC, khóa hoặc I/O có liên quan.
6. Đối chiếu thời điểm tăng tài nguyên với tải request, số kết nối, số tác vụ và thay đổi triển khai.

Không nên kết luận “memory leak” chỉ vì RSS tăng. Một tiến trình có thể giữ lại bộ nhớ đã commit để tái sử dụng, cache có thể tăng theo tải, hoặc native allocator có thể chưa trả trang cho hệ điều hành ngay cả khi ứng dụng đã giải phóng vùng nhớ. Cần xem xu hướng qua thời gian và loại bộ nhớ đang tăng.

## 10. Ví dụ: dịch vụ tạo quá nhiều luồng

Giả sử một dịch vụ tạo một platform thread cho mỗi request. Khi lưu lượng tăng, số luồng tăng liên tục. Hệ quả có thể là:

- Stack và cấu trúc OS thread tiêu thụ nhiều native memory.
- Hệ điều hành tốn thời gian lập lịch và chuyển ngữ cảnh.
- Nhiều luồng cùng tranh chấp pool kết nối database hoặc khóa dùng chung.
- Ứng dụng có thể gặp `unable to create native thread` hoặc độ trễ tăng trước khi heap chạm `-Xmx`.

Để kiểm tra, hãy so sánh số thread theo thời gian từ hệ điều hành với thread dump. Nếu số thread tăng cùng số request đang chờ, hãy tìm nơi tạo thread và stack trace lặp lại. Kiểm tra giới hạn OS/container và cấu hình connection pool. Với workload phù hợp, có thể dùng executor có giới hạn hoặc virtual thread, đồng thời giới hạn tài nguyên downstream như số kết nối database.

Một executor có giới hạn giúp áp đặt backpressure thay vì tạo số lượng luồng không kiểm soát. Virtual thread giúp giảm chi phí cho nhiều tác vụ chờ, nhưng không thay thế giới hạn tải lên database, API bên ngoài hoặc file descriptor.

## 11. Các nguyên tắc vận hành cần nhớ

- **Một tiến trình có ranh giới tài nguyên riêng.** PID giúp liên kết số liệu JVM với số liệu hệ điều hành.
- **JVM dùng cả heap lẫn native memory.** `-Xmx` không phải giới hạn RAM tổng của tiến trình.
- **Luồng Java và OS thread có quan hệ nhưng không phải lúc nào cũng một-một.** Platform thread thường ánh xạ một-một; virtual thread được JVM lập lịch trên carrier thread.
- **Hệ điều hành lập lịch CPU và quản lý handle.** JVM có thể tối ưu mã nhưng không thể vượt qua CPU quota hoặc giới hạn tài nguyên hệ điều hành.
- **GC không đóng thay ứng dụng mọi tài nguyên bên ngoài heap.** Hãy đóng tệp, socket, connection và các tài nguyên `AutoCloseable` một cách xác định.
- **Chẩn đoán cần nhiều nguồn bằng chứng.** Ghép GC log, heap dump, thread dump, JFR, NMT và metric hệ điều hành theo cùng PID và mốc thời gian.

Khi một dịch vụ Java chậm, hết bộ nhớ hoặc không tạo được luồng mới, hãy xác định tài nguyên nào đang cạn và thành phần nào đang giữ nó. Phân biệt đúng trách nhiệm giữa ứng dụng, JVM và hệ điều hành là nền tảng để giải thích sự cố và chọn biện pháp xử lý phù hợp.
