# jcmd và cách tra các lệnh thực sự được JVM hỗ trợ

`jcmd` là công cụ chẩn đoán đi kèm JDK, cho phép gửi các diagnostic command tới một tiến trình Java đang chạy. Thay vì giả định mọi JVM đều hỗ trợ cùng một tập lệnh, người vận hành có thể hỏi chính tiến trình đích bằng `jcmd <pid> help`, xem cú pháp của từng lệnh bằng `jcmd <pid> help <command>`, rồi chỉ chạy lệnh mà runtime đó công bố.

Điểm quan trọng của chủ đề này là khám phá lệnh theo runtime thực tế. Tập command phụ thuộc phiên bản JDK, vendor, platform, loại JVM, cấu hình khởi động và khả năng attach tới process. Một lệnh có trên máy phát triển có thể không có trong production; một lệnh có thể được liệt kê nhưng vẫn thất bại do điều kiện tiên quyết chưa được bật hoặc do quyền truy cập. Một số lệnh chỉ đọc thông tin, trong khi lệnh khác có thể tạo pause, kích hoạt GC, ghi heap dump hoặc tạo recording lớn.

Bài học này hướng dẫn cách xác định đúng process, khám phá command set, đọc trợ giúp theo từng lệnh, đánh giá mức ảnh hưởng trước khi thực thi và dùng `jcmd` để điều tra JVM an toàn. Các ví dụ bao gồm thông tin runtime, JVM flags, heap, thread, class loader, Native Memory Tracking và Java Flight Recorder; mỗi ví dụ đều nhấn mạnh việc kiểm tra lệnh được hỗ trợ trên JVM đích trước khi dùng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích `jcmd` dùng để làm gì và cơ chế attach ở mức vận hành.
2. Phân biệt `jcmd -l` với việc liệt kê mọi process Java trên toàn máy.
3. Khám phá danh sách diagnostic command của đúng JVM đích.
4. Dùng trợ giúp tổng quát và trợ giúp theo từng command để tra cú pháp.
5. Hiểu vì sao command set khác nhau giữa JDK, vendor, platform và cấu hình.
6. Nhận diện command có impact thấp, trung bình hoặc cao theo trợ giúp runtime.
7. Chọn lệnh phù hợp để xem JVM flags, heap, thread, class loader, NMT và JFR.
8. Xác định các điều kiện tiên quyết như NMT hoặc JFR recording support.
9. Chẩn đoán lỗi attach, sai PID, thiếu quyền và command không được hỗ trợ.
10. Xây dựng quy trình sử dụng `jcmd` có kiểm soát trong production.

## 1. jcmd trong hệ sinh thái công cụ JVM

### 1.1. Vai trò của jcmd

`jcmd` là công cụ dòng lệnh trong JDK dùng để gửi các diagnostic command tới JVM đang chạy. JVM nhận command và thực hiện hành động tương ứng, sau đó trả kết quả về terminal.

Các nhóm tác vụ thường gặp:

- Xem phiên bản, uptime, command line và JVM flags.
- Xem heap information và thống kê class.
- In thread dump.
- Xem class loader statistics.
- Xem Native Memory Tracking nếu đã bật.
- Bắt đầu, kiểm tra, dừng hoặc dump JFR recording.
- Thực hiện một số thao tác quản trị/chẩn đoán khác do runtime cung cấp.

`jcmd` không phải một bộ lệnh cố định độc lập với JVM. Nó là giao diện gửi yêu cầu; chính JVM đích công bố những command mà nó hỗ trợ và thực hiện chúng.

### 1.2. Vì sao nên hỏi JVM đích trước?

Hai tiến trình Java trên cùng máy có thể khác nhau về:

- JDK major version.
- JDK vendor và build.
- HotSpot hoặc một JVM implementation khác.
- Platform và architecture.
- Tùy chọn khởi động.
- Module hoặc tính năng runtime được đóng gói.
- Cấu hình diagnostic như Native Memory Tracking.
- JFR availability và recording options.

Vì vậy, danh sách lệnh từ tài liệu của một phiên bản không phải bằng chứng rằng process khác có cùng command set. Cách đáng tin cậy là truy vấn trợ giúp trực tiếp từ PID đang điều tra.

### 1.3. jcmd khác gì jps, jstack, jmap và jstat?

| Công cụ | Vai trò thường gặp |
|---|---|
| `jcmd` | Gửi nhiều diagnostic command tới JVM; command set được runtime công bố |
| `jps` | Liệt kê các JVM process có thể nhìn thấy qua cơ chế tương ứng |
| `jstack` | Lấy thread stack dump; khả năng và cách dùng tùy JDK |
| `jmap` | Một số thao tác liên quan heap/map; hành vi tùy phiên bản |
| `jstat` | Lấy mẫu thống kê GC/performance counter |
| `jfr` | Phân tích JFR recording đã thu thập |

Trong nhiều tình huống, `jcmd` là điểm bắt đầu thuận tiện vì nó gom nhiều diagnostic action dưới một giao diện. Tuy nhiên, không nên giả định nó thay thế mọi công cụ khác hoặc có mọi chức năng trên mọi runtime.

### 1.4. jcmd cần JDK tools

`jcmd` thường được phân phối trong thư mục `bin` của JDK. Production image chỉ cài JRE tối giản có thể không chứa công cụ này.

Có thể kiểm tra executable đang dùng:

~~~bash
which jcmd
jcmd -h
~~~

Trên Windows:

~~~powershell
where.exe jcmd
jcmd -h
~~~

Nếu có nhiều JDK, kiểm tra đường dẫn đầy đủ để tránh gọi nhầm bản `jcmd` của JDK khác với JVM đích.

## 2. Xác định đúng JVM process

### 2.1. Liệt kê JVM process có thể nhìn thấy

Dùng:

~~~bash
jcmd -l
~~~

Lệnh này liệt kê các JVM process mà công cụ có thể phát hiện trong phạm vi môi trường hiện tại. Output thường gồm PID và thông tin class/main hoặc command line rút gọn.

Không coi đây là danh sách tuyệt đối của mọi Java process trên host. Khả năng nhìn thấy có thể bị giới hạn bởi user, container, namespace, quyền truy cập và cách JVM được khởi chạy.

### 2.2. Dùng PID từ hệ thống quản lý process

Trong production, PID có thể được lấy từ:

- Process supervisor hoặc service manager.
- Container runtime hoặc orchestrator.
- Process listing của hệ điều hành.
- Monitoring/agent đã gắn với process.
- Thông tin PID được service ghi lại khi khởi động.

Sau khi xác định PID, đối chiếu command line, user, thời gian khởi động và service identity. Tránh gửi diagnostic command tới một PID chỉ vì nó tình cờ là số PID đang quan sát được.

### 2.3. PID trong container

PID hiển thị từ host có thể khác PID trong PID namespace của container. Một lệnh chạy bên trong container có thể thấy PID 1, trong khi host thấy PID khác.

Hãy chạy `jcmd` trong cùng môi trường/namespace phù hợp hoặc dùng PID mà cơ chế attach của môi trường đó nhận diện. Không lấy PID host rồi giả định nó dùng được từ shell trong container.

### 2.4. Xác minh process trước khi thực thi

Một quy trình ngắn:

1. Liệt kê process bằng `jcmd -l` hoặc công cụ OS.
2. Xác nhận PID thuộc đúng ứng dụng.
3. Kiểm tra user sở hữu process.
4. Xác nhận JDK/toolchain phù hợp.
5. Gửi lệnh đọc thông tin nhẹ như `VM.version` hoặc `VM.command_line` nếu được hỗ trợ.
6. Chỉ sau đó mới chạy diagnostic có thể tốn tài nguyên.

## 3. Khám phá command set của JVM đích

### 3.1. Trợ giúp của jcmd executable

Bắt đầu bằng:

~~~bash
jcmd -h
~~~

Trợ giúp này mô tả cú pháp của executable, cách chỉ định PID và các dạng gọi phổ biến. Nó không nhất thiết liệt kê toàn bộ diagnostic command của một process cụ thể.

### 3.2. Hỏi JVM đích về danh sách command

Cú pháp:

~~~bash
jcmd <pid> help
~~~

Ví dụ:

~~~bash
jcmd 24680 help
~~~

JVM trả về các command mà process đó công bố. Danh sách có thể gồm những nhóm như:

- `VM.version`
- `VM.command_line`
- `VM.flags`
- `VM.uptime`
- `GC.heap_info`
- `GC.class_histogram`
- `Thread.print`
- `VM.classloader_stats`
- `JFR.*`
- `VM.native_memory`

Đây chỉ là các ví dụ thường gặp ở một số HotSpot/JDK build. Không dùng danh sách minh họa này thay cho output thật từ PID đích.

### 3.3. Tra cú pháp của một command

Sau khi command xuất hiện trong danh sách, hỏi trợ giúp cụ thể:

~~~bash
jcmd <pid> help <command>
~~~

Ví dụ:

~~~bash
jcmd 24680 help GC.heap_info
jcmd 24680 help Thread.print
jcmd 24680 help JFR.start
~~~

Trợ giúp cụ thể là nơi xác nhận:

- Command có được process hỗ trợ không.
- Cú pháp và thứ tự tham số.
- Option bắt buộc/tùy chọn.
- Giá trị mặc định.
- File output hoặc tham số đường dẫn.
- Điều kiện tiên quyết.
- Impact hoặc cảnh báo vận hành nếu runtime cung cấp.

Đừng đoán option dựa trên command cùng tên ở JDK khác.

### 3.4. Command không có trợ giúp hoặc không được liệt kê

Nếu một command không xuất hiện trong `jcmd <pid> help`:

1. Không tiếp tục thử hàng loạt biến thể.
2. Xác nhận PID và runtime đích.
3. Kiểm tra `jcmd` đang dùng có đúng JDK/vendor phù hợp không.
4. Kiểm tra command có được cung cấp bởi runtime đó hay không.
5. Dùng công cụ/API khác được runtime hỗ trợ nếu cần.

Command không được liệt kê có thể không tồn tại trên build đó, bị loại bỏ, đổi tên hoặc không khả dụng trong môi trường hiện tại.

### 3.5. Sơ đồ khám phá lệnh

~~~mermaid
flowchart TD
    A["Xác định PID JVM"] --> B["jcmd -l / xác minh process"]
    B --> C["jcmd PID help"]
    C --> D{"Command cần dùng có được liệt kê?"}
    D -->|Không| E["Xác minh JDK, PID, vendor và môi trường"]
    E --> F["Chọn công cụ/command được hỗ trợ"]
    D -->|Có| G["jcmd PID help command"]
    G --> H{"Cú pháp và điều kiện đã rõ?"}
    H -->|Không| I["Đọc trợ giúp, impact và prerequisite"]
    I --> G
    H -->|Có| J["Đánh giá tác động và chạy có kiểm soát"]
    J --> K["Lưu output, timestamp và đối chiếu metrics"]
~~~

## 4. Đọc trợ giúp và đánh giá mức ảnh hưởng

### 4.1. Help là hợp đồng runtime tại thời điểm chạy

Output của `help` trên process đích có giá trị hơn một lệnh copy từ runbook cũ. Nó phản ánh command set và cú pháp mà runtime đang công bố tại thời điểm truy vấn.

Runbook nên ghi nhận:

- JDK vendor/version.
- PID hoặc service instance.
- Command đã xác minh.
- Output của trợ giúp liên quan.
- Điều kiện tiên quyết.
- Mức ảnh hưởng và thời điểm chạy.
- Nơi lưu kết quả.

### 4.2. Impact thấp không có nghĩa là miễn phí

Một command đọc thông tin vẫn cần attach, xử lý yêu cầu và tạo output. Output quá lớn có thể gây I/O, tăng log volume hoặc ảnh hưởng terminal/automation.

Với command có thể duyệt heap, in histogram hoặc dump dữ liệu, chi phí có thể cao hơn đáng kể. Hãy xem impact được JVM công bố và đánh giá trên môi trường cụ thể.

### 4.3. Impact trung bình/cao

Một số diagnostic action có thể:

- Gây stop-the-world hoặc kích hoạt GC.
- Duyệt lượng lớn object/class/thread.
- Tạo file dump lớn.
- Ghi recording JFR với event volume đáng kể.
- Tăng I/O hoặc CPU trong thời gian thực hiện.

Nếu help output có trường impact, hãy đọc đúng giá trị và ghi nhận. Nếu không có impact label, đừng tự suy ra rằng command an toàn; xem mô tả, điều kiện và tác dụng của lệnh.

### 4.4. Ưu tiên command quan sát trước

Khi điều tra incident, bắt đầu với command ít tác động và trả lời câu hỏi cụ thể. Ví dụ, xem phiên bản/flags trước khi yêu cầu heap dump. Nếu chỉ cần thread state, chưa cần dump toàn bộ heap.

Không chạy hàng loạt command nặng "để có đủ dữ liệu". Mỗi lệnh nên có giả thuyết, mục đích, người thực hiện, thời điểm và nơi lưu output.

## 5. Các command thông tin runtime thường gặp

Các ví dụ trong phần này chỉ là mẫu. Trước khi dùng trên process thật, xác nhận command được liệt kê và đọc trợ giúp riêng.

### 5.1. VM.version

~~~bash
jcmd <pid> VM.version
~~~

Dùng để xem thông tin phiên bản VM. Hữu ích khi cần xác nhận process thực sự đang chạy JDK/vendor nào thay vì dựa trên JDK của shell.

### 5.2. VM.command_line

~~~bash
jcmd <pid> VM.command_line
~~~

Cho biết command line mà JVM nhận khi khởi chạy. Có thể dùng để kiểm tra:

- JAR/main class/module.
- JVM options.
- Các system property được truyền qua `-D`.
- Heap/GC flags đã khai báo.

Output có thể chứa thông tin nhạy cảm nếu command line có token hoặc credential. Xử lý và lưu output theo chính sách bảo mật của hệ thống.

### 5.3. VM.flags

~~~bash
jcmd <pid> VM.flags
~~~

Dùng để xem JVM flags hiệu lực hoặc giá trị runtime báo cáo. Đây là cách kiểm tra cấu hình thực tế thay vì chỉ đọc file cấu hình dự kiến.

Cách trình bày và mức độ chi tiết phụ thuộc JDK. Đối chiếu với command line và startup log khi cần phân biệt flag được đặt trực tiếp với flag do ergonomics chọn.

### 5.4. VM.uptime

~~~bash
jcmd <pid> VM.uptime
~~~

Cho biết thời gian JVM đã chạy. Hữu ích khi tương quan GC event, JFR recording, incident timeline và thời gian kể từ khi service khởi động.

### 5.5. VM.system_properties

~~~bash
jcmd <pid> VM.system_properties
~~~

Có thể in system properties của process. Output có thể chứa đường dẫn nội bộ, thông tin môi trường hoặc dữ liệu nhạy cảm do ứng dụng tự đặt. Không gửi nguyên output ra ticket/chat công khai nếu chưa lọc.

### 5.6. Kiểm tra command trước khi gọi

Ví dụ quy trình:

~~~bash
jcmd <pid> help VM.flags
jcmd <pid> VM.flags
~~~

Nếu command help không trả về hoặc command không được liệt kê, dừng và xác minh thay vì đoán cú pháp.

## 6. Các command liên quan heap và GC

### 6.1. GC.heap_info

~~~bash
jcmd <pid> help GC.heap_info
jcmd <pid> GC.heap_info
~~~

Command này thường cung cấp thông tin heap tại thời điểm lấy mẫu. Format phụ thuộc collector/JDK, có thể thể hiện capacity, used hoặc chi tiết generation/region.

Dùng để trả lời câu hỏi về trạng thái heap hiện tại; nó không cho biết object nào đang giữ bộ nhớ và không thay thế heap dump.

### 6.2. GC.class_histogram

~~~bash
jcmd <pid> help GC.class_histogram
~~~

Nếu command được hỗ trợ và help xác nhận cú pháp, có thể dùng để lấy histogram theo class. Output thường giúp xác định class có nhiều instance hoặc tổng shallow size lớn.

Cần đánh giá impact trước khi chạy. Histogram có thể yêu cầu duyệt nhiều object và gây ảnh hưởng đáng kể; tùy option/runtime, hành vi liên quan GC có thể khác nhau. Đọc trợ giúp của process đích, đặc biệt các option ảnh hưởng việc bao gồm object unreachable hoặc cách thực hiện.

Histogram không cho retained size và không giải thích đầy đủ object nào giữ object khác. Dùng heap dump và dominator/path to GC roots khi cần phân tích retention.

### 6.3. GC.heap_dump

~~~bash
jcmd <pid> help GC.heap_dump
~~~

Heap dump có thể tạo file lớn và ảnh hưởng đáng kể tới process. Một số runtime/option có thể yêu cầu full GC trước khi dump; option và default phải được xác nhận từ help của JVM đích.

Trước khi chạy, kiểm tra:

- Dung lượng đĩa trống.
- Đường dẫn output và quyền ghi.
- Mức nhạy cảm của dữ liệu trong heap.
- Thời gian pause/ảnh hưởng tới request.
- Quy trình lưu trữ và xóa dump an toàn.
- Có thực sự cần heap dump để trả lời câu hỏi hay không.

Không tự chạy heap dump trong incident chỉ để "xem thử". Đây là thao tác cần lý do, thời điểm và dung lượng phù hợp.

### 6.4. GC.run

Một số HotSpot/JDK có command `GC.run` để yêu cầu garbage collection. Nó có thể tương đương yêu cầu GC tường minh, nhưng hành vi thực tế phụ thuộc JVM và cấu hình.

Không dùng lệnh này như thao tác mặc định để "làm sạch heap" trước khi đọc số liệu. Explicit GC có thể tạo pause, thay đổi trạng thái cần điều tra và không thu hồi object còn reachable.

### 6.5. Đối chiếu GC log

`jcmd` cung cấp snapshot hoặc diagnostic action; GC log cung cấp timeline. Khi điều tra heap pressure, hãy đối chiếu:

- Heap used/capacity trước và sau collection.
- Loại collection và lý do.
- Pause duration.
- Tần suất collection.
- Post-GC baseline.
- Allocation rate và promotion nếu có.

## 7. Các command liên quan thread

### 7.1. Thread.print

~~~bash
jcmd <pid> help Thread.print
jcmd <pid> Thread.print
~~~

Command này thường in thread dump gồm thread name, state, stack trace và thông tin đồng bộ liên quan mà JVM cung cấp.

Dùng thread dump để điều tra:

- Thread bị BLOCKED hoặc WAITING.
- Deadlock.
- Lock contention.
- Thread pool bão hòa.
- Nhiều thread cùng chờ một resource.
- Thread đang ở native method hoặc I/O path.

### 7.2. Một dump là một snapshot

Một thread dump đơn lẻ cho biết trạng thái tại một thời điểm. Để phân biệt deadlock thật, thread bị chậm hay trạng thái chờ bình thường, có thể cần nhiều dump cách nhau một khoảng phù hợp và tương quan với metrics.

Nếu nhiều thread có cùng stack, kiểm tra chúng có thực sự bị kẹt hay chỉ đang chờ theo thiết kế.

### 7.3. Impact và bảo vệ dữ liệu

Thread dump thường nhỏ hơn heap dump, nhưng ứng dụng có thể có hàng nghìn thread hoặc stack rất dài. Output có thể chứa tên thread, URL, query hoặc dữ liệu nhạy cảm trong stack/local diagnostic context.

Đánh giá kích thước, quyền truy cập và cách lưu trữ trước khi chia sẻ.

## 8. Class loader và class metadata

### 8.1. VM.classloader_stats

Nếu JVM đích công bố command này:

~~~bash
jcmd <pid> help VM.classloader_stats
jcmd <pid> VM.classloader_stats
~~~

Output có thể cung cấp số liệu về class loader, số class hoặc vùng metadata liên quan theo implementation.

Hữu ích khi điều tra:

- Class loader tăng liên tục.
- Redeploy/plugin lifecycle không giải phóng class loader.
- Metaspace tăng.
- Số lượng class được nạp bất thường.

### 8.2. Histogram và class loader stats trả lời hai câu hỏi khác nhau

Histogram tập trung vào số lượng/kích thước instance theo class. Class loader stats tập trung vào loader và class metadata. Hai nguồn có thể bổ sung nhau nhưng không thay thế heap dump hoặc phân tích class unloading.

### 8.3. Không giả định mọi JVM có cùng command

Tên command và output phụ thuộc runtime. Luôn hỏi help trước. Nếu không có command, dùng JMX, JFR, logging hoặc công cụ khác được runtime hỗ trợ.

## 9. Native Memory Tracking

### 9.1. Điều kiện tiên quyết

Native Memory Tracking (NMT) cần được bật khi JVM khởi động bằng cấu hình phù hợp, ví dụ:

~~~bash
-XX:NativeMemoryTracking=summary
~~~

Hoặc mức chi tiết khác nếu runtime hỗ trợ và workload chấp nhận overhead.

Không thể bật NMT hồi tố để thu thập đầy đủ allocation đã xảy ra trước đó.

### 9.2. Tra command

~~~bash
jcmd <pid> help VM.native_memory
~~~

Nếu được hỗ trợ và NMT đã bật, command có thể cung cấp summary hoặc detail theo cú pháp mà help chỉ ra.

Ví dụ thường gặp:

~~~bash
jcmd <pid> VM.native_memory summary
~~~

Có thể có subcommand baseline/diff hoặc detail tùy phiên bản. Không dùng option chưa được help của process xác nhận.

### 9.3. NMT giúp phân tích gì?

NMT có thể phân loại một số vùng native memory do JVM quản lý, ví dụ:

- Java Heap.
- Class/Metaspace.
- Thread.
- Code.
- GC.
- Compiler.
- Internal và các nhóm khác theo implementation.

NMT hữu ích khi RSS tăng nhưng heap usage không tăng tương ứng. Tuy nhiên, nó không theo dõi đầy đủ mọi allocation của thư viện native bên thứ ba hoặc mọi memory mapping của OS.

### 9.4. So sánh baseline và diff

Nếu NMT command set hỗ trợ baseline/diff, có thể chụp baseline sau khi ứng dụng ổn định rồi so sánh sau một khoảng workload. Đọc rõ output để phân biệt reserved và committed, và tránh cộng các nhóm bao hàm nhau.

## 10. Java Flight Recorder qua jcmd

### 10.1. Kiểm tra JFR command set

Bắt đầu:

~~~bash
jcmd <pid> help
jcmd <pid> help JFR.start
~~~

JFR command availability, option và default phụ thuộc JDK/vendor. Hãy dùng trợ giúp của process đích để xác nhận cú pháp.

### 10.2. Bắt đầu recording

Một dạng lệnh thường gặp trên các HotSpot JDK có JFR:

~~~bash
jcmd <pid> JFR.start name=incident settings=profile duration=60s filename=/var/tmp/incident.jfr
~~~

Đây là ví dụ, không phải cú pháp được bảo đảm trên mọi phiên bản. Trước khi chạy, kiểm tra option thực tế và chính sách lưu file. Recording profile có thể tạo event volume và overhead; chọn thời lượng/setting phù hợp.

### 10.3. Kiểm tra recording

Nếu được hỗ trợ:

~~~bash
jcmd <pid> JFR.check
~~~

Command này có thể liệt kê recording đang hoạt động hoặc thông tin liên quan. Đọc help trước để xác nhận option.

### 10.4. Dừng hoặc dump recording

Một số runtime hỗ trợ command như `JFR.stop` hoặc `JFR.dump`. Cú pháp và yêu cầu filename phải được xác minh:

~~~bash
jcmd <pid> help JFR.stop
jcmd <pid> help JFR.dump
~~~

Không tự giả định recording sẽ dừng khi ứng dụng kết thúc hay file được ghi ở thư mục hiện tại. Xác nhận file output tồn tại, dung lượng và quyền truy cập.

### 10.5. Phân tích file JFR

Sau khi có recording, có thể dùng `jfr` tool từ JDK phù hợp:

~~~bash
jfr summary /var/tmp/incident.jfr
jfr print --events jdk.GarbageCollection /var/tmp/incident.jfr
~~~

Event name và option của `jfr` cũng phụ thuộc phiên bản. JFR là nguồn dữ liệu để tương quan GC, allocation, CPU và thread activity; nó không tự kết luận nguyên nhân.

## 11. Một quy trình chẩn đoán mẫu

### 11.1. Tình huống: latency tăng và nghi ngờ GC

Mục tiêu là xác định có GC pause bất thường hay không, đồng thời tránh tạo thêm tải không cần thiết.

1. Xác nhận PID và service instance.
2. Chạy `jcmd <pid> help` để khám phá command set.
3. Tra trợ giúp cho `VM.version`, `VM.command_line`, `VM.flags`, `GC.heap_info` và `Thread.print` nếu chúng được liệt kê.
4. Thu thông tin runtime/flags và heap snapshot.
5. Đối chiếu GC log với p95/p99 latency.
6. Nếu cần thread state, chạy Thread.print và lưu timestamp.
7. Nếu cần allocation/GC timeline, kiểm tra JFR command set và recording policy.
8. Chỉ lấy heap dump khi câu hỏi liên quan object retention và đã đánh giá impact/disk/privacy.

### 11.2. Tình huống: RSS tăng nhưng heap ổn định

1. Khám phá `VM.native_memory` trong help.
2. Xác nhận NMT đã bật từ startup.
3. Thu NMT summary/diff theo command được hỗ trợ.
4. Đối chiếu process RSS, thread count và container memory.
5. Kiểm tra direct buffers, JNI/native library, metaspace và code cache.
6. Nếu NMT không bao phủ vùng nghi vấn, dùng OS metrics hoặc profiler native phù hợp.

### 11.3. Tình huống: nghi ngờ deadlock

1. Xác nhận đúng PID.
2. Tra `Thread.print`.
3. Thu dump và timestamp.
4. Đọc trạng thái thread, stack và thông tin monitor/lock.
5. Lặp lại snapshot nếu cần để xem trạng thái có tiến triển không.
6. Kiểm tra deadlock report nếu JVM in ra.
7. Tương quan với request/thread pool metrics.

### 11.4. Tình huống: Metaspace tăng sau redeploy

1. Kiểm tra `VM.classloader_stats` nếu có.
2. Đối chiếu heap histogram hoặc heap dump khi cần.
3. Kiểm tra JFR/class loading events nếu recording có dữ liệu.
4. Tìm class loader còn reachable qua thread, ThreadLocal, static reference hoặc registry.
5. Không kết luận chỉ từ số class loader tăng trong một snapshot; cần xu hướng và lifecycle evidence.

## 12. Attach mechanism và các giới hạn vận hành

### 12.1. Attach là giao tiếp với JVM process đang chạy

`jcmd` cần giao tiếp với target JVM thông qua cơ chế attach của runtime/platform. Đây là lý do lệnh có thể thất bại dù PID tồn tại.

Các điều kiện thường liên quan:

- Process target đang chạy và attach listener có thể phục vụ.
- User thực thi có quyền phù hợp với process.
- Công cụ và process ở môi trường/namespace có thể giao tiếp.
- JVM không tắt dynamic attach theo cấu hình.
- Platform/runtime hỗ trợ cơ chế đó.

Chi tiết khác nhau giữa OS và JDK; hãy dùng lỗi thực tế và tài liệu của runtime để xác định.

### 12.2. Quyền người dùng

Trên nhiều hệ thống, diagnostic attach được giới hạn theo user hoặc quyền OS. Chạy `jcmd` bằng user khác có thể không attach được.

Ưu tiên dùng đúng service account hoặc quy trình vận hành được phê duyệt. Không tự động nâng quyền rộng chỉ vì một lần attach thất bại.

### 12.3. Disable attach hoặc môi trường hardened

Một số JVM có thể được khởi động với flag tắt attach mechanism hoặc được đóng gói trong môi trường hardened. Khi đó, `jcmd` có thể không kết nối được dù process hoạt động.

Nếu attach bị vô hiệu hóa, dùng telemetry đã được cấu hình trước như JMX, GC log, JFR startup recording hoặc service-level diagnostics theo policy.

### 12.4. PID namespace và container

Chạy từ host và từ trong container có thể nhìn thấy PID khác nhau. Công cụ cần hoạt động trong namespace phù hợp. Đồng thời kiểm tra filesystem/socket dùng cho attach có thể truy cập được và user mapping tương ứng.

### 12.5. JDK mismatch

Một JDK tool mới hơn hoặc cũ hơn có thể tương tác khác với target JVM. Khi có thể, dùng toolchain phù hợp với target JDK/vendor và xác minh output bằng help/version. Không coi việc command chạy được là bảo đảm toàn bộ semantics giống nhau.

## 13. Lưu trữ và diễn giải output

### 13.1. Ghi timestamp và context

Mỗi lần chạy diagnostic nên lưu:

- Thời điểm và timezone.
- Host/container/service instance.
- PID và user.
- JDK vendor/version.
- Command đầy đủ.
- Exit code và stderr.
- Đường dẫn output.
- Tải hệ thống tại thời điểm chạy.
- Ghi chú impact hoặc pause nếu quan sát được.

Không chỉ lưu output rời rạc mà bỏ context, vì một thread dump hoặc heap snapshot không có timestamp rất khó tương quan với incident.

### 13.2. Bảo vệ dữ liệu nhạy cảm

Output của `VM.command_line`, `VM.system_properties`, thread dump, heap dump và JFR có thể chứa:

- Token hoặc credential vô tình truyền trong command line/property.
- URL nội bộ, SQL hoặc thông tin request.
- Tên class/package và cấu trúc hệ thống.
- Dữ liệu người dùng trong heap.
- Thông tin hạ tầng và đường dẫn nội bộ.

Lưu theo access control, retention và data handling policy. Không gửi dump nguyên bản ra nơi không được phép.

### 13.3. Không biến output thành kết luận ngay lập tức

Diagnostic command cung cấp bằng chứng ở một thời điểm hoặc một góc nhìn. Kết luận cần đối chiếu nhiều nguồn:

- Heap snapshot với GC log.
- Thread dump với CPU/latency.
- NMT với RSS/container metrics.
- JFR với allocation và request timeline.
- Class loader stats với redeploy lifecycle.

Một con số cao không tự chứng minh leak; một thread WAITING không tự chứng minh deadlock.

## 14. Lỗi thường gặp và cách xử lý

### 14.1. Không tìm thấy jcmd

Nguyên nhân có thể là chỉ cài JRE/minimal runtime, PATH trỏ sai JDK hoặc công cụ không nằm trong image.

Cách xử lý: xác định JDK tool location được phép sử dụng, kiểm tra executable và tránh tải/copy binary không rõ nguồn vào production.

### 14.2. Không tìm thấy process

`jcmd -l` không liệt kê process dự kiến. Kiểm tra:

- Process có thực sự là JVM không?
- User và namespace có giống nhau không?
- PID có đúng không?
- JVM có thuộc môi trường/container khác không?
- Có hạn chế attach/process discovery không?

### 14.3. Attach failed hoặc operation not permitted

Kiểm tra quyền user, attach setting, platform, namespace và trạng thái process. Nếu môi trường chủ động disable attach, dùng phương thức diagnostics đã chuẩn bị từ startup thay vì tìm cách vượt chính sách.

### 14.4. Unknown diagnostic command

Command có thể không được hỗ trợ trên target JVM. Chạy help tổng quát lại trên đúng PID, xác minh version/vendor và chọn command có trong danh sách.

### 14.5. Illegal argument hoặc cú pháp sai

Dùng `jcmd <pid> help <command>` để lấy syntax của target. Kiểm tra thứ tự option, giá trị, dấu cách và cách quote path theo shell.

### 14.6. Command chạy lâu hoặc tạo pause

Kiểm tra impact trong help, output size, heap size và hoạt động của process. Với command có thể dump/histogram/GC, dừng việc lặp lại và đánh giá tác động trước khi chạy tiếp.

### 14.7. Không ghi được file output

Kiểm tra path tuyệt đối, quyền ghi của user JVM/tool, dung lượng filesystem, mount read-only và policy container. Đừng chọn thư mục output tùy tiện có thể chứa dữ liệu nhạy cảm hoặc bị dọn tự động.

### 14.8. Command JFR hoặc NMT không hoạt động

- Với JFR: xác minh command được liệt kê, option help, quyền ghi và support của JDK.
- Với NMT: xác minh command được hỗ trợ và NMT đã bật từ startup.
- Nếu prerequisite chưa được đáp ứng, ghi nhận giới hạn và dùng nguồn telemetry khác.

## 15. Runbook mẫu cho jcmd

Runbook dưới đây là trình tự, không phải script chạy mù. Mỗi bước chỉ thực hiện sau khi kiểm tra output bước trước.

~~~bash
# 1. Xác định JVM process có thể nhìn thấy
jcmd -l

# 2. Hỏi command set của process đích
jcmd <pid> help

# 3. Tra command cụ thể trước khi chạy
jcmd <pid> help VM.version
jcmd <pid> help VM.command_line
jcmd <pid> help VM.flags
jcmd <pid> help GC.heap_info
jcmd <pid> help Thread.print

# 4. Chạy các lệnh quan sát cần thiết nếu chúng được hỗ trợ
jcmd <pid> VM.version
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info
jcmd <pid> Thread.print
~~~

Không chạy toàn bộ ví dụ nếu command không có trong help hoặc impact không phù hợp. Với `GC.class_histogram`, `GC.heap_dump`, `GC.run`, NMT và JFR, cần kiểm tra trợ giúp riêng và điều kiện vận hành trước khi thực thi.

### 15.1. Mẫu ghi nhận kết quả

| Trường | Nội dung cần ghi |
|---|---|
| Service/instance | Tên service và instance |
| PID/namespace | PID đúng trong môi trường chạy |
| JDK | Vendor, version, build |
| Command | Lệnh đầy đủ đã thực thi |
| Help verified | Có/không, thời điểm xác minh |
| Impact | Theo help hoặc đánh giá vận hành |
| Timestamp | Thời điểm bắt đầu/kết thúc |
| Output | Đường dẫn file hoặc nơi lưu |
| Exit/error | Exit code, stderr, attach error |
| Correlation | GC log, JFR, latency, CPU, memory |

## 16. Checklist trước khi chạy diagnostic command

- [ ] Đã xác định đúng PID và service instance.
- [ ] Đã xác nhận user và PID namespace.
- [ ] Đã kiểm tra JDK/vendor/version của target.
- [ ] Đã chạy `jcmd <pid> help`.
- [ ] Command cần dùng có trong danh sách target công bố.
- [ ] Đã chạy `jcmd <pid> help <command>`.
- [ ] Đã đọc syntax, option, prerequisite và impact.
- [ ] Đã xác định câu hỏi chẩn đoán mà command cần trả lời.
- [ ] Đã kiểm tra CPU, latency, heap và disk headroom phù hợp.
- [ ] Đã xác định output path và quyền ghi.
- [ ] Đã xem xét dữ liệu nhạy cảm trong output.
- [ ] Đã ghi timestamp, command, exit code và context.
- [ ] Đã có kế hoạch đối chiếu với GC log/JFR/JMX/OS metrics.
- [ ] Không lặp lại command nặng chỉ vì lần đầu chưa thấy kết quả mong muốn.

## 17. Những nhầm lẫn cần tránh

1. **Cho rằng mọi JVM có cùng command set.** Command phụ thuộc JDK, vendor, platform và cấu hình.
2. **Cho rằng trợ giúp của jcmd executable là danh sách command của process.** Phải hỏi `jcmd <pid> help`.
3. **Cho rằng tài liệu JDK khác xác nhận command tồn tại.** Runtime đích mới là nguồn xác nhận cuối cùng.
4. **Cho rằng command được liệt kê chắc chắn chạy thành công.** Nó còn có thể yêu cầu prerequisite, quyền hoặc tài nguyên.
5. **Cho rằng jcmd -l nhìn thấy mọi Java process trên host.** User, namespace, container và attach discovery có thể giới hạn kết quả.
6. **Cho rằng PID trong host và container luôn giống nhau.** PID namespace có thể ánh xạ khác.
7. **Cho rằng mọi command đều read-only và không có impact.** Một số command có thể GC, pause, dump hoặc tạo I/O lớn.
8. **Cho rằng GC.class_histogram và GC.heap_dump có chi phí giống GC.heap_info.** Chúng có thể tốn tài nguyên và ảnh hưởng process đáng kể hơn.
9. **Cho rằng jcmd có thể bật NMT hồi tố.** NMT cần được bật từ lúc JVM khởi động.
10. **Cho rằng JFR command/options giống nhau trên mọi JDK.** Phải kiểm tra help của target.
11. **Cho rằng Thread.print một lần đủ chứng minh deadlock.** Cần đọc lock information và có thể so sánh nhiều snapshot.
12. **Cho rằng histogram cho biết retained size.** Histogram chủ yếu là thống kê theo class; heap dump cần thiết cho object graph/retention.
13. **Cho rằng heap dump luôn không gây pause.** Hành vi GC và impact phụ thuộc command/options/runtime.
14. **Cho rằng output command line/system properties không nhạy cảm.** Chúng có thể chứa credential hoặc cấu hình nội bộ.
15. **Cho rằng attach failure luôn là lỗi quyền.** Có thể do attach disabled, sai namespace, sai PID hoặc runtime/platform.
16. **Cho rằng có thể chạy jcmd từ bất kỳ JDK nào.** Nên xác minh tool phù hợp với target JVM.
17. **Cho rằng output diagnostic tự nó là kết luận.** Cần tương quan với timeline và metrics khác.
18. **Cho rằng nên chạy càng nhiều command càng tốt khi có incident.** Mỗi command cần mục đích và đánh giá impact.
19. **Cho rằng command không được hỗ trợ có thể sửa bằng cách đoán tên gần giống.** Hãy dùng command set thật hoặc công cụ thay thế đã xác minh.
20. **Cho rằng jcmd thay thế GC log, JFR và OS monitoring.** Nó là một công cụ trong bộ chẩn đoán, không phải nguồn dữ liệu duy nhất.

## Kết luận

`jcmd` là giao diện chẩn đoán linh hoạt cho JVM đang chạy, nhưng command set không cố định giữa mọi runtime. Quy trình đúng là xác định đúng PID, hỏi `jcmd <pid> help`, tra `jcmd <pid> help <command>`, đọc cú pháp/prerequisite/impact rồi mới thực thi.

Dùng các command thông tin để xác nhận version, command line và flags; dùng heap/thread/class-loader command theo câu hỏi chẩn đoán; chỉ dùng histogram, heap dump, NMT hoặc JFR sau khi xác nhận support và điều kiện vận hành. Khi attach thất bại, kiểm tra user, PID namespace, JDK mismatch và attach policy thay vì tự động nâng quyền hoặc lặp lệnh.

Ghi lại PID, JDK, command, timestamp, exit status và output location; bảo vệ dữ liệu nhạy cảm; tương quan kết quả với GC log, JFR, JMX và OS/container metrics. Thói quen tra lệnh trực tiếp trên JVM đích giúp runbook chính xác theo runtime đang chạy và giảm rủi ro khi điều tra production.
