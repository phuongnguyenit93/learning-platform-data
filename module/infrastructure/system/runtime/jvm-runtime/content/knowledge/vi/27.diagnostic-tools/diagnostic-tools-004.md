# jps, jinfo, jstat, jstack, jmap và phạm vi dùng theo JDK

Khi một Java service có dấu hiệu chậm, treo, tăng heap hoặc tiêu thụ CPU bất thường, bước đầu tiên thường là xác định đúng JVM process rồi thu thập bằng chứng runtime. Bộ công cụ đi kèm JDK gồm `jps`, `jinfo`, `jstat`, `jstack` và `jmap`; mỗi công cụ trả lời một nhóm câu hỏi khác nhau:

- `jps`: tìm các JVM process mà công cụ có thể phát hiện và xác định PID.
- `jinfo`: xem system properties và JVM flags; một số flag có thể thay đổi khi runtime cho phép.
- `jstat`: lấy mẫu thống kê class loading, compiler và GC.
- `jstack`: chụp thread dump để phân tích thread state, lock và deadlock.
- `jmap`: xem heap summary/histogram và tạo heap dump.

Các công cụ này có lịch sử phát triển lâu dài, nên khả năng và mức hỗ trợ thay đổi theo JDK, vendor, hệ điều hành và cách JVM được khởi chạy. Trên các JDK hiện đại, `jcmd` thường là điểm vào linh hoạt hơn để khám phá lệnh và thực hiện nhiều thao tác chẩn đoán. Tuy vậy, hiểu bộ công cụ truyền thống vẫn hữu ích khi đọc runbook cũ, vận hành nhiều phiên bản JDK hoặc xử lý môi trường chỉ có sẵn một số tiện ích.

Bài học này tập trung vào phạm vi sử dụng và cách phối hợp công cụ. Các lệnh minh họa chủ yếu theo HotSpot/OpenJDK; hãy kiểm tra `-help` và tài liệu đúng phiên bản trước khi dùng trong production.

## 1. Bắt đầu từ câu hỏi chẩn đoán

Đừng chạy tất cả công cụ cùng lúc. Xác định triệu chứng và chọn bằng chứng phù hợp:

| Triệu chứng/câu hỏi | Công cụ khởi đầu | Bằng chứng cần lấy |
|---|---|---|
| Không biết PID Java service | `jps`, OS process tools | PID, main class/JAR, command line |
| JVM đang dùng flag nào? | `jinfo`, `jcmd` | JVM flags, command line |
| Property nào đang có hiệu lực? | `jinfo`, `jcmd` | System properties |
| GC xảy ra thường xuyên? | `jstat`, GC log, JFR | Heap pool, collection count/time, pause |
| Class loading tăng bất thường? | `jstat -class`, JFR | Loaded/unloaded classes, class load activity |
| CPU cao ở thread nào? | `jstack`, JFR, OS profiler | Thread state, stack trace, CPU samples |
| Ứng dụng treo hoặc deadlock? | `jstack`, `jcmd Thread.print` | Thread dump và lock ownership |
| Heap có nhiều instance class nào? | `jmap -histo`, `jcmd GC.class_histogram` | Class histogram |
| Object nào giữ heap? | `jmap` heap dump, MAT | Dominator tree, Path to GC Roots |

Một công cụ không trả lời được mọi câu hỏi. Thread dump không cho biết object nào dominate heap; histogram không cho biết request nào tạo object; GC statistics không chỉ ra nguyên nhân business của allocation.

## 2. Điều kiện để attach vào JVM

Các công cụ như `jps`, `jinfo`, `jstat`, `jstack`, `jmap` và `jcmd` thường giao tiếp với JVM đang chạy thông qua cơ chế attach của HotSpot hoặc cơ chế tương ứng của runtime. Khả năng attach chịu ảnh hưởng bởi:

- Công cụ có cùng host/container và nhìn thấy đúng process namespace hay không.
- User chạy công cụ có đủ quyền với process đích hay không.
- JVM có bật/tắt attach mechanism hay không.
- JDK/JVM vendor và version có tương thích không.
- Process đích có đang phản hồi và cho phép diagnostic operation hay không.
- OS, container policy, filesystem và security restrictions.

Thông thường, nên chạy công cụ bằng cùng user với JVM process. Trên Linux, attach có thể thất bại nếu công cụ chạy ở container khác, PID namespace khác, hoặc `/tmp`/attach socket không nhìn thấy. Chạy bằng root không phải lúc nào cũng giải quyết được namespace hoặc container isolation.

### 2.1. JDK tools và JRE/runtime image

Các tiện ích chẩn đoán thường được phân phối cùng JDK. Một runtime image tối giản hoặc container chỉ chứa JRE/custom runtime image có thể không có `jps`, `jstack`, `jmap` hoặc `jcmd`.

Trước khi chẩn đoán, kiểm tra:

~~~bash
java -version
jcmd -h
jps -h
~~~

Nếu tool không có trong PATH, kiểm tra thư mục `bin` của đúng JDK:

~~~bash
$JAVA_HOME/bin/jcmd
$JAVA_HOME/bin/jps
~~~

Trên Windows, dùng:

~~~powershell
$env:JAVA_HOME\bin\jcmd.exe -h
$env:JAVA_HOME\bin\jps.exe -h
~~~

Không nên lấy tiện ích từ một JDK bất kỳ rồi attach vào JVM khác phiên bản mà không xác minh tương thích. Tool của cùng JDK/vendor với process đích thường là lựa chọn an toàn nhất.

### 2.2. Container và PID namespace

Trong container, PID của Java process có thể là `1` bên trong container nhưng là một PID khác trên host. `jps` chạy trên host có thể không nhìn thấy process trong namespace khác; ngược lại, tool chạy trong container có thể thấy PID nội bộ.

Quy tắc thực hành:

1. Xác định process ở đúng namespace.
2. Chạy tool trong cùng container hoặc môi trường có quyền/namespace tương ứng.
3. Xác minh PID bằng command line và process identity trước khi dump.
4. Kiểm tra container có JDK tools hay chỉ có runtime image.

Không suy đoán PID từ host rồi chạy lệnh có tác động lớn lên một process khác.

## 3. jps — tìm JVM process

`jps` (Java Virtual Machine Process Status Tool) liệt kê các JVM process mà công cụ có thể phát hiện trên môi trường hiện tại. Nó hữu ích khi biết service đang chạy nhưng chưa biết PID.

Lệnh cơ bản:

~~~bash
jps
~~~

Một số option thường dùng:

| Lệnh | Ý nghĩa |
|---|---|
| `jps -q` | Chỉ in PID |
| `jps -l` | In tên class chính hoặc JAR |
| `jps -m` | In arguments truyền cho main method |
| `jps -v` | In JVM arguments |
| `jps -lv` | Kết hợp tên class/JAR và JVM arguments |

Ví dụ:

~~~text
18420 org.example.Server -Dapp.profile=prod
18502 jdk.jcmd/sun.tools.jps.Jps
~~~

Output trên chỉ minh họa. Tùy JDK và cách launch, `jps` có thể hiển thị tên class, JAR, module hoặc chuỗi rút gọn.

### 3.1. Chọn đúng PID

Nếu máy chạy nhiều JVM, đừng chỉ chọn PID đầu tiên. Đối chiếu:

- Tên main class/JAR.
- JVM arguments.
- User sở hữu process.
- Working directory và command line từ OS.
- Port hoặc service identity qua công cụ vận hành.

Trên Linux:

~~~bash
ps -eo pid,user,args | grep '[j]ava'
~~~

Trên Windows PowerShell:

~~~powershell
Get-CimInstance Win32_Process -Filter "Name = 'java.exe'" |
  Select-Object ProcessId, ExecutablePath, CommandLine
~~~

OS process tools là cách bổ sung để xác nhận PID và command line. `jps` không phải danh sách đầy đủ mọi process có executable tên java.

### 3.2. Giới hạn của jps

`jps` chỉ liệt kê JVM mà cơ chế discovery có thể nhận biết. Một process có thể không xuất hiện vì:

- Không cùng user hoặc không đủ quyền.
- Attach/discovery bị hạn chế.
- Process chạy trong namespace/container khác.
- JVM không dùng implementation tương thích.
- Runtime image hoặc môi trường thiếu công cụ/metadata cần thiết.

Nếu `jps` không thấy process, dùng OS process listing để xác nhận process có tồn tại rồi kiểm tra namespace, user và attach configuration.

## 4. jinfo — xem JVM flags và system properties

`jinfo` hiển thị thông tin cấu hình của một JVM đang chạy. Nó thường được dùng để kiểm tra JVM flags và system properties sau khi process đã khởi động.

Các dạng lệnh thường gặp:

~~~bash
jinfo <pid>
jinfo -flags <pid>
jinfo -sysprops <pid>
jinfo -flag <flag-name> <pid>
~~~

Ví dụ:

~~~bash
jinfo -flags 18420
jinfo -sysprops 18420
jinfo -flag UseG1GC 18420
~~~

Các lệnh trên giúp trả lời:

- JVM có dùng heap size hoặc collector flags nào?
- System properties hiện tại có giá trị gì?
- Một flag cụ thể đang bật hay tắt?

### 4.1. Đọc flags

Output `jinfo -flags` có thể chứa các cờ được đặt lúc khởi chạy và cờ có giá trị hiện tại. Để hiểu flag có phải default, ergonomic hoặc được operator chỉ định, cần đối chiếu với:

~~~bash
jcmd <pid> VM.flags
jcmd <pid> VM.command_line
~~~

Không phải mọi flag xuất hiện đều do người vận hành đặt. JVM có thể tự chọn giá trị dựa trên CPU, memory, container limit và phiên bản runtime.

### 4.2. Đọc system properties

`jinfo -sysprops` liệt kê system properties của JVM:

~~~bash
jinfo -sysprops 18420
~~~

Output có thể chứa đường dẫn, user name, endpoint hoặc secret nếu ứng dụng lưu chúng trong property. Trước khi đính kèm vào ticket hoặc chia sẻ, hãy lọc dữ liệu nhạy cảm.

### 4.3. Thay đổi flag khi runtime cho phép

Một số cách dùng `jinfo -flag` có thể bật/tắt hoặc đặt giá trị flag:

~~~bash
jinfo -flag +PrintGCDetails <pid>
jinfo -flag -PrintGCDetails <pid>
jinfo -flag MaxHeapFreeRatio=70 <pid>
~~~

Đây là ví dụ về cú pháp trên những JDK/HotSpot có hỗ trợ flag tương ứng. Không phải mọi flag đều writable/manageable; nhiều flag chỉ có hiệu lực khi startup hoặc không thể đổi sau khi JVM khởi động.

Trước khi đổi flag:

1. Xác minh flag tồn tại trên đúng JDK.
2. Xác minh flag có thể thay đổi runtime.
3. Hiểu tác động và khả năng đảo ngược.
4. Ghi lại giá trị trước thay đổi.
5. Thực hiện trong change window nếu ảnh hưởng production.
6. Xác minh giá trị sau thay đổi và theo dõi ứng dụng.

Không dùng `jinfo` để thử các flag không rõ ý nghĩa trên production. Một thay đổi runtime có thể làm thay đổi GC, logging hoặc hành vi VM ngoài dự kiến.

### 4.4. Phạm vi và trạng thái của jinfo

`jinfo` là công cụ chẩn đoán HotSpot có lịch sử từ các JDK cũ; trong nhiều tài liệu nó được đánh dấu experimental hoặc unsupported so với các giao diện quản trị ổn định. Ở JDK hiện đại, ưu tiên `jcmd` để xem `VM.flags`, `VM.command_line` và `VM.system_properties`.

Nếu runbook dùng `jinfo`, kiểm tra `jinfo -h` của đúng JDK. Không giả định option và khả năng thay flag giống nhau giữa mọi vendor/version.

## 5. jstat — thống kê GC, class loading và compiler

`jstat` (JVM Statistics Monitoring Tool) lấy mẫu các thống kê của JVM đang chạy. Nó hữu ích để theo dõi xu hướng trong một khoảng thời gian ngắn mà không cần tạo heap dump.

Các nhóm thống kê thường dùng:

| Option | Nội dung |
|---|---|
| `-class` | Class loading/unloading và metadata statistics |
| `-compiler` | JIT compilation statistics |
| `-gc` | Heap/GC statistics theo pool |
| `-gccapacity` | Dung lượng các vùng heap |
| `-gcutil` | Mức sử dụng các vùng heap và GC counters |
| `-gccause` | Thống kê GC kèm nguyên nhân gần nhất/hiện tại theo tool |
| `-printcompilation` | Thông tin compilation gần đây |

Danh sách option và tên cột phụ thuộc JDK/collector. Dùng:

~~~bash
jstat -options
~~~

### 5.1. Theo dõi GC utilization

Ví dụ lấy mẫu mỗi giây, 10 lần:

~~~bash
jstat -gcutil <pid> 1000 10
~~~

Thông thường, output có các cột như:

- `S0`, `S1`: mức sử dụng survivor space.
- `E`: Eden utilization.
- `O`: Old generation utilization.
- `M`: Metaspace utilization.
- `CCS`: Compressed Class Space utilization nếu có.
- `YGC`, `YGCT`: số lần và tổng thời gian young GC.
- `FGC`, `FGCT`: số lần và tổng thời gian full GC.
- `GCT`: tổng thời gian GC theo thống kê.

Tên cột và cách trình bày có thể khác. Không dùng một parser cố định cho mọi JDK/collector nếu chưa kiểm tra output.

Ví dụ output giả định:

~~~text
 S0     S1      E      O      M     CCS    YGC   YGCT   FGC  FGCT   GCT
 0.00  45.20  72.10  61.30  88.00  80.00   120   3.20    2  0.80  4.00
 0.00  48.10  12.40  62.00  88.10  80.10   121   3.23    2  0.80  4.03
~~~

Đây là số liệu minh họa. Có thể thấy Eden giảm sau một young GC và YGC tăng từ 120 lên 121. Old utilization tăng nhẹ, nhưng chỉ hai mẫu chưa đủ kết luận có memory leak.

### 5.2. Lấy mẫu liên tục

~~~bash
jstat -gcutil <pid> 1000
~~~

Không truyền count có thể khiến tool tiếp tục in mẫu cho đến khi dừng. Dùng Ctrl+C để kết thúc. Trong script tự động, đặt count hoặc timeout rõ ràng để tránh tiến trình theo dõi chạy vô hạn.

### 5.3. Theo dõi class loading

~~~bash
jstat -class <pid> 1000 10
~~~

Thông tin class loading có thể giúp phát hiện:

- Số class loaded tăng nhanh.
- Class unloading ít hoặc không diễn ra trong khoảng quan sát.
- Metadata usage tăng.
- Framework tạo proxy/class động quá nhiều.

Nhưng class count tăng không tự chứng minh classloader leak. Cần xem classloader retention và heap/classloader graph khi điều tra sâu.

### 5.4. Theo dõi JIT compilation

~~~bash
jstat -compiler <pid> 1000 10
jstat -printcompilation <pid> 1000 10
~~~

Các thống kê compiler giúp nhận biết hoạt động compilation, số method được biên dịch hoặc failure theo cách tool hỗ trợ. Chúng không thay thế JIT compilation log hoặc JFR khi cần biết method cụ thể, tier, inlining và deoptimization.

### 5.5. Giới hạn của jstat

`jstat` là công cụ lấy mẫu thống kê, không phải profiler chi tiết. Một mẫu có thể bỏ lỡ sự kiện ngắn xảy ra giữa hai lần đọc. Cột utilization không cho biết object nào đang chiếm heap; GC time counter tích lũy không tương đương pause của từng request.

Với collector region-based hoặc concurrent, một số cột mang ý nghĩa khác hoặc không phản ánh đầy đủ trạng thái. Luôn đọc theo đúng JDK và collector.

## 6. jstack — chụp thread dump

`jstack` in stack trace của các thread Java trong một JVM. Thread dump là snapshot tại một thời điểm, rất hữu ích khi ứng dụng treo, request không hoàn tất, thread pool cạn hoặc có nghi ngờ deadlock.

Lệnh cơ bản:

~~~bash
jstack <pid>
~~~

Một số option thường gặp:

| Option | Ý nghĩa |
|---|---|
| `-l` | In thêm thông tin lock/ownable synchronizer |
| `-e` | Extended thread information trên JDK hỗ trợ |
| `-m` | In mixed stack, gồm Java và native frame trên HotSpot hỗ trợ |
| `-F` | Ép lấy dump khi lệnh attach thông thường không phản hồi trên một số JDK/OS |

Không phải mọi option tồn tại hoặc có cùng semantics ở mọi JDK. `-F` đặc biệt phụ thuộc platform và phiên bản; kiểm tra help trước khi dùng.

### 6.1. Lưu thread dump

~~~bash
jstack -l <pid> > thread-dump.txt
~~~

Hoặc dùng:

~~~bash
jcmd <pid> Thread.print
~~~

Trên Windows PowerShell:

~~~powershell
jstack.exe -l 18420 | Out-File -Encoding utf8 thread-dump.txt
~~~

Nếu cần phân tích deadlock hoặc contention, lấy nhiều dump cách nhau vài giây:

~~~bash
jstack -l <pid> > dump-1.txt
# Chụp thêm dump sau một khoảng ngắn bằng công cụ điều phối bên ngoài
jstack -l <pid> > dump-2.txt
jstack -l <pid> > dump-3.txt
~~~

So sánh nhiều snapshot giúp phân biệt thread đang chờ tạm thời với thread mắc kẹt lâu dài.

### 6.2. Đọc thread state

Các trạng thái thường gặp:

| State | Ý nghĩa khái quát | Hướng điều tra |
|---|---|---|
| RUNNABLE | Thread có thể đang chạy hoặc sẵn sàng chạy; cũng có thể ở native I/O | Xem CPU profile và stack |
| BLOCKED | Chờ monitor lock | Tìm thread đang giữ lock |
| WAITING | Chờ vô thời hạn một điều kiện/notification | Xem wait target và protocol |
| TIMED_WAITING | Chờ có timeout, ví dụ sleep/park | Xem timeout và call site |
| TERMINATED | Thread đã kết thúc | Xem lifecycle và exception log |

`RUNNABLE` không bảo đảm thread đang chiếm CPU. Một thread có thể đang chờ native I/O nhưng vẫn được hiển thị RUNNABLE tùy đường runtime.

### 6.3. Tìm deadlock

Ở cuối thread dump, HotSpot có thể in phần phát hiện deadlock nếu tìm thấy chu trình monitor/ownable synchronizer mà JVM nhận diện được.

Ví dụ tình huống:

- Thread A giữ Lock 1 và chờ Lock 2.
- Thread B giữ Lock 2 và chờ Lock 1.

~~~mermaid
flowchart LR
    A["Thread A"] -->|"giữ Lock 1"| L1["Lock 1"]
    A -->|"chờ"| L2["Lock 2"]
    B["Thread B"] -->|"giữ Lock 2"| L2
    B -->|"chờ"| L1
~~~

Khi thấy deadlock, xác định thread đang chờ, lock cần lấy, thread sở hữu lock và call stack ở nơi acquire lock. Kiểm tra lock ordering có nhất quán giữa các code path không.

JVM chỉ phát hiện các dạng deadlock mà cơ chế phân tích hỗ trợ. Không thấy phần deadlock trong dump không chứng minh ứng dụng không có logical deadlock hoặc starvation.

### 6.4. CPU cao và thread dump

Một thread dump không đo CPU time. Nếu CPU cao:

1. Dùng OS tool để tìm native thread ID đang tiêu thụ CPU.
2. Chuyển đổi TID sang dạng mà thread dump hiển thị nếu cần.
3. Lấy nhiều thread dump để xem stack có lặp lại.
4. Dùng JFR hoặc CPU profiler để xác định method hot.

Một thread RUNNABLE xuất hiện ở cùng stack trong nhiều dump có thể là dấu hiệu loop hoặc compute path, nhưng cần profile để xác nhận.

## 7. jmap — heap summary, histogram và heap dump

`jmap` cung cấp thông tin heap và hỗ trợ tạo heap dump trên HotSpot. Đây là công cụ có thể gây tác động lớn vì một số thao tác cần phối hợp với GC hoặc tạo file lớn.

Các dạng lệnh thường gặp:

~~~bash
jmap -heap <pid>
jmap -histo <pid>
jmap -histo:live <pid>
jmap -dump:format=b,file=heap.hprof <pid>
jmap -dump:live,format=b,file=heap-live.hprof <pid>
~~~

Option chính xác có thể khác theo JDK/platform. Dùng:

~~~bash
jmap -h
~~~

### 7.1. Heap summary

`jmap -heap` trên các HotSpot/JDK hỗ trợ có thể in cấu hình heap, collector và thông tin vùng nhớ:

~~~bash
jmap -heap <pid>
~~~

Output có thể gồm heap configuration, generation/region summary và usage. Đây là snapshot tổng quan, không thay thế GC log theo thời gian.

Trên JDK mới, có thể xem thông tin heap bằng:

~~~bash
jcmd <pid> GC.heap_info
~~~

### 7.2. Class histogram

~~~bash
jmap -histo <pid>
~~~

Histogram thống kê số instance và shallow bytes theo class. Có thể dùng để nhận diện `byte[]`/`char[]`, collection node, entry, String/object wrapper hoặc class ứng dụng xuất hiện nhiều hơn dự kiến.

`-histo:live` yêu cầu thống kê object còn sống theo semantics của tool; thao tác này có thể kích hoạt GC và gây pause. Đánh giá impact trước khi chạy trên production.

Histogram chỉ cho biết số lượng và shallow size theo class. Nó không chỉ ra object nào giữ object khác hoặc call path tạo object. Dùng heap dump, dominator tree và Path to GC Roots khi cần tìm retention.

### 7.3. Tạo heap dump

~~~bash
jmap -dump:format=b,file=heap.hprof <pid>
~~~

Để yêu cầu dump live objects trên các phiên bản hỗ trợ:

~~~bash
jmap -dump:live,format=b,file=heap-live.hprof <pid>
~~~

Heap dump có thể rất lớn, cần dung lượng đĩa và thời gian ghi. Tùy option/implementation, thao tác có thể yêu cầu GC hoặc dừng ứng dụng trong một khoảng thời gian đáng kể.

Trên JDK hiện đại, lệnh thường được dùng là:

~~~bash
jcmd <pid> GC.heap_dump /path/to/heap.hprof
~~~

Kiểm tra `jcmd <pid> help GC.heap_dump` trên đúng JDK để xem option như `-all` và tác động cụ thể. Mặc định có thể dump live objects và yêu cầu Full GC; tùy chọn dump tất cả object có thể thay đổi semantics/impact.

### 7.4. Heap dump nhạy cảm

Heap dump có thể chứa password, token, session data, request/response payload, PII, nội dung cache và internal endpoint. Lưu dump ở vị trí có quyền truy cập giới hạn, mã hóa khi lưu/chuyển, đặt retention và xóa theo chính sách. Không đính kèm heap dump vào ticket công khai hoặc gửi ra ngoài tổ chức nếu chưa được phép.

### 7.5. Phân tích heap dump

Các công cụ như Eclipse Memory Analyzer (MAT) có thể hỗ trợ:

- Histogram: class nào có nhiều instance.
- Dominator Tree: object nào giữ phần lớn retained heap.
- Path to GC Roots: vì sao object còn reachable.
- Leak Suspects: gợi ý nhóm object có retained size lớn.

Phân biệt:

- **Shallow heap:** kích thước bản thân object.
- **Retained heap:** lượng heap có thể được thu hồi nếu object/dominator đó không còn giữ các object phụ thuộc.

Object có shallow size nhỏ vẫn có thể dominate một object graph rất lớn.

## 8. jcmd — giao diện chẩn đoán hiện đại nên biết

Mặc dù chủ đề tập trung vào năm công cụ truyền thống, `jcmd` là lựa chọn quan trọng trong JDK hiện đại. Nó tập hợp nhiều lệnh VM-specific và thường được ưu tiên hơn các tiện ích cũ.

Liệt kê JVM process:

~~~bash
jcmd -l
~~~

Xem các lệnh được process hỗ trợ:

~~~bash
jcmd <pid> help
~~~

Một số lệnh thường dùng:

| Lệnh | Mục đích |
|---|---|
| `VM.version` | Phiên bản VM |
| `VM.command_line` | Command line đã khởi chạy |
| `VM.flags` | JVM flags hiệu lực |
| `VM.system_properties` | System properties |
| `Thread.print` | Thread dump |
| `GC.heap_info` | Heap summary |
| `GC.class_histogram` | Class histogram |
| `GC.heap_dump` | Heap dump |
| `JFR.start` / `JFR.dump` / `JFR.stop` | Điều khiển Java Flight Recorder |

Ví dụ:

~~~bash
jcmd 18420 VM.flags
jcmd 18420 VM.command_line
jcmd 18420 Thread.print
jcmd 18420 GC.heap_info
~~~

`jcmd` command list phụ thuộc JDK và process đích. Một số command có impact cao; đọc mô tả command trước khi chạy.

### 8.1. Vì sao jcmd thường được ưu tiên?

- Có thể khám phá command qua `help`.
- Bao phủ nhiều thao tác mà trước đây phải dùng công cụ riêng.
- Là giao diện thống nhất cho nhiều VM operation.
- Có thể điều khiển JFR và lấy dữ liệu runtime khác.

Điều đó không có nghĩa mọi command đều an toàn hoặc không gây pause. `GC.heap_dump`, `GC.class_histogram` và một số thao tác VM có thể tốn CPU, I/O hoặc dừng ứng dụng.

## 9. Phạm vi công cụ theo JDK

Các tiện ích truyền thống xuất hiện qua nhiều thế hệ JDK. Cần phân biệt:

1. Tool tồn tại hay không: runtime image có thể không chứa tool; vendor có thể đóng gói khác nhau.
2. Option có tồn tại hay không: cú pháp và flag có thể thay đổi.
3. Operation còn được hỗ trợ hay không: một số tiện ích được giữ lại vì tương thích nhưng có thể bị đánh dấu experimental, unsupported hoặc có khuyến nghị dùng công cụ khác.

### 9.1. JDK 8 và các JDK cũ

Trong các môi trường HotSpot JDK 8:

- `jps`, `jinfo`, `jstat`, `jstack`, `jmap` thường được phân phối trong JDK `bin`.
- Nhiều runbook cũ dùng `jinfo` để xem flags/properties, `jstack` để lấy thread dump và `jmap` để tạo heap dump.
- GC logging thường dùng các flag cũ như `-XX:+PrintGCDetails`.
- Một số option ép lấy dump hoặc mixed mode có thể chỉ khả dụng trên một số OS/architecture.

Nếu đang vận hành JDK 8, dùng tài liệu và help của bản vendor cụ thể; không áp cú pháp unified logging của JDK mới vào mọi bản 8.

### 9.2. JDK 9 trở lên

JDK 9 đưa unified logging vào HotSpot, đồng thời `jcmd` ngày càng là giao diện chẩn đoán chính. Các công cụ truyền thống vẫn có thể hiện diện nhưng không phải tất cả đều là lựa chọn được khuyến nghị cho mọi tác vụ.

Ví dụ GC logging hiện đại:

~~~bash
java -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags -jar app.jar
~~~

So với các flag GC logging cũ, unified logging cho phép chọn tag, level, output file và decorator theo cấu trúc thống nhất.

### 9.3. JDK hiện đại và thay đổi theo vendor

Trên các JDK hiện đại:

- Ưu tiên `jcmd` cho flags, properties, thread dump, heap info/histogram/dump và JFR khi command có sẵn.
- `jinfo` có thể được giữ vì tương thích, nhưng nhiều use case có command tương ứng trong `jcmd`.
- `jstat` vẫn hữu ích cho lấy mẫu thống kê, nhưng không thay thế GC log/JFR.
- `jstack` và `jmap` vẫn có thể hiện diện, nhưng hãy kiểm tra help và khuyến nghị của vendor.
- Một custom runtime image có thể không chứa bất kỳ tool nào nếu quá trình đóng gói đã loại bỏ chúng.

Không nên tuyên bố một tool “đã bị xóa khỏi mọi JDK” chỉ vì nó không có trong một image. Kiểm tra binary, tài liệu vendor và command help của runtime thực tế.

### 9.4. Ma trận lựa chọn thực tế

| Tác vụ | JDK cũ/runbook truyền thống | JDK hiện đại |
|---|---|---|
| Tìm PID | `jps` | `jps`, `jcmd -l`, OS process tools |
| Xem flags | `jinfo -flags` | `jcmd VM.flags`; `jinfo` nếu phù hợp |
| Xem properties | `jinfo -sysprops` | `jcmd VM.system_properties` |
| GC statistics | `jstat -gcutil` | `jstat`, GC unified log, JFR |
| Thread dump | `jstack -l` | `jcmd Thread.print`, `jstack` |
| Heap histogram | `jmap -histo` | `jcmd GC.class_histogram`, `jmap` |
| Heap dump | `jmap -dump` | `jcmd GC.heap_dump`, `jmap` |
| JFR | Theo khả năng JDK/vendor | `jcmd JFR.*`, JDK Mission Control |

Đây là gợi ý lựa chọn, không phải ma trận tương thích tuyệt đối. Hãy kiểm tra command được hỗ trợ trên process đích.

## 10. Mức ảnh hưởng và rủi ro vận hành

Không phải mọi lệnh chẩn đoán đều “read-only” theo nghĩa không ảnh hưởng hiệu năng. Một số thao tác yêu cầu VM operation, safepoint, GC hoặc ghi lượng dữ liệu lớn ra đĩa.

| Thao tác | Mức ảnh hưởng thường gặp | Điều cần lưu ý |
|---|---|---|
| `jps` | Thấp | Discovery có thể bị giới hạn bởi namespace/permission |
| `jinfo -flags/-sysprops` | Thấp đến vừa | Attach, output có thể chứa secret |
| `jstat` | Thấp | Sampling có overhead nhỏ; dữ liệu không phải trace đầy đủ |
| `jstack` | Thấp đến vừa | Có thể cần safepoint/VM operation; dump chỉ là snapshot |
| `jmap -histo` | Vừa đến cao tùy option | Có thể cần quét heap; live histogram có thể yêu cầu GC |
| `jmap -dump` | Cao | Pause, I/O, file lớn, ảnh hưởng latency |
| `jcmd GC.heap_dump` | Cao | Có thể yêu cầu Full GC và ghi heap lớn |
| `jcmd GC.class_histogram` | Vừa đến cao | Có thể quét heap hoặc gây GC tùy tùy chọn/JDK |

Mức ảnh hưởng thực tế phụ thuộc heap size, collector, số thread, filesystem, JDK và trạng thái process. Không chạy heap dump trong giờ cao điểm nếu chưa đánh giá tác động và dung lượng đĩa.

### 10.1. Disk space và I/O

Heap dump có thể gần bằng hoặc lớn hơn dung lượng heap đang dùng tùy nội dung và format. Trước khi dump:

- Kiểm tra dung lượng đĩa.
- Chọn filesystem đủ nhanh và đủ chỗ.
- Đặt file ở volume có quyền truy cập giới hạn.
- Đảm bảo process có quyền ghi.
- Xác định retention và cách chuyển file an toàn.

Nếu filesystem đầy, thao tác dump có thể thất bại và gây ảnh hưởng hệ thống.

### 10.2. Permission và attach restrictions

Attach có thể bị chặn bởi user khác với process owner, JVM option tắt attach mechanism, OS policy, container security profile, PID/mount namespace khác hoặc JVM không phản hồi.

Không tùy tiện bật attach trên production mà không hiểu security boundary. Attach cho phép công cụ gửi lệnh quản trị vào JVM và có thể đọc dữ liệu nhạy cảm.

## 11. Quy trình chẩn đoán theo triệu chứng

### 11.1. Service không phản hồi

1. Dùng `jps -lv` hoặc OS process tools tìm đúng PID.
2. Lấy ba thread dump cách nhau vài giây bằng `jstack -l` hoặc `jcmd Thread.print`.
3. Tìm thread BLOCKED, WAITING, deadlock và stack lặp lại.
4. Đối chiếu request logs, thread pool và downstream latency.
5. Nếu CPU cao, dùng JFR/profiler để xác định hot thread/method.

### 11.2. Heap tăng hoặc nghi memory leak

1. Dùng `jstat -gcutil` lấy mẫu xu hướng.
2. Xem GC log để biết heap after-GC và collection frequency.
3. Dùng `jmap -histo` hoặc `jcmd GC.class_histogram` để tìm class có số lượng lớn.
4. Nếu cần, tạo heap dump trong change window.
5. Dùng MAT xem dominator tree và Path to GC Roots.
6. Phân biệt allocation churn với retention leak.

### 11.3. GC thường xuyên

1. Xác nhận collector và flags bằng `jinfo` hoặc `jcmd VM.flags`.
2. Lấy `jstat -gcutil` theo thời gian.
3. Đọc GC unified log hoặc GC log cũ theo JDK.
4. Xem allocation rate, live set và promotion.
5. Dùng JFR allocation events để tìm nơi tạo object.

### 11.4. Class metadata tăng

1. Theo dõi `jstat -class`.
2. Xem class loading/unloading events trong JFR nếu có.
3. Xem classloader statistics bằng command được JDK hỗ trợ, ví dụ `jcmd VM.classloader_stats`.
4. Kiểm tra dynamic proxy, plugin reload, script engine hoặc classloader lifecycle.
5. Nếu cần, dùng heap dump để tìm classloader còn được giữ bởi object nào.

## 12. Một runbook mẫu

Giả sử service Java chưa rõ PID và đang có dấu hiệu latency tăng:

~~~bash
# 1. Tìm process
jps -lv

# 2. Xác minh cấu hình JVM
jcmd <pid> VM.command_line
jcmd <pid> VM.flags

# 3. Lấy thread dump
jcmd <pid> Thread.print > threads-1.txt

# 4. Theo dõi GC statistics trong 10 giây
jstat -gcutil <pid> 1000 10

# 5. Xem heap summary
jcmd <pid> GC.heap_info
~~~

Chỉ khi histogram hoặc GC evidence cho thấy cần xem object graph mới cân nhắc:

~~~bash
# Thao tác có thể gây GC/pause và tạo output lớn
jcmd <pid> GC.class_histogram

# Heap dump có impact cao; chọn đường dẫn đủ dung lượng
jcmd <pid> GC.heap_dump /secure-diagnostics/heap.hprof
~~~

Đây là chuỗi gợi ý, không phải script phải chạy nguyên khối. Dừng sau mỗi bước để xem kết quả và đánh giá có cần bước tiếp theo không.

## 13. Lưu trữ và so sánh bằng chứng

Một file dump chỉ hữu ích nếu biết nó được lấy từ process nào và trong điều kiện nào. Ghi kèm metadata:

- Timestamp và timezone.
- Host/container/pod identity.
- PID trong namespace tương ứng.
- JDK vendor/version.
- Application build/version.
- JVM command line và flags (đã redact secret).
- Collector và heap size.
- Workload/traffic tại thời điểm lấy.
- Lệnh đã chạy và tool version.

Khi so sánh thread dump, GC log hoặc histogram giữa hai thời điểm, bảo đảm process identity và điều kiện tải tương đương.

## 14. Các lỗi thường gặp khi dùng công cụ

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `jps` không thấy process | Khác user/namespace, attach bị chặn, runtime khác | Xác minh bằng OS tools trong đúng container |
| `jinfo` attach thất bại | Quyền, attach socket, JDK/vendor mismatch | Dùng cùng user/JDK, kiểm tra attach settings |
| `jstat` báo invalid option | Option không có ở JDK/collector đó | Chạy `jstat -options` và đọc help |
| `jstack` không phản hồi | JVM bận, attach không hoạt động hoặc OS restriction | Thử `jcmd Thread.print`, kiểm tra permission; cân nhắc force mode chỉ khi được hỗ trợ |
| Thread dump có nhiều RUNNABLE | Có thể CPU-bound hoặc native I/O | Dùng CPU profile và nhiều snapshot |
| `jmap -histo:live` làm pause tăng | Live histogram có thể kích hoạt GC/quét heap | Đánh giá impact; cân nhắc non-live histogram hoặc JFR |
| Heap dump thất bại | Thiếu disk, permission, attach hoặc VM state | Kiểm tra disk/permission và log lỗi |
| Heap dump rất lớn | Heap/object graph lớn | Chuẩn bị storage, hạn chế quyền và retention |
| Output không giống runbook | JDK/vendor/version khác | Dùng help và tài liệu đúng runtime |
| Tool không có trong container | Chỉ đóng gói runtime image | Dùng JDK tools tương thích trong cùng namespace theo chính sách vận hành |

## 15. Checklist trước khi chạy lệnh trên production

- [ ] Đã xác minh đúng PID và service identity.
- [ ] Đã xác định JDK vendor/version của process.
- [ ] Tool chạy trong đúng host/container/PID namespace.
- [ ] User chạy tool có quyền phù hợp.
- [ ] Đã đọc help của đúng tool/version.
- [ ] Đã phân loại thao tác là sampling, snapshot hay heap-wide operation.
- [ ] Đã đánh giá khả năng safepoint, GC pause và I/O.
- [ ] Đã kiểm tra dung lượng đĩa trước khi dump.
- [ ] Đã chọn nơi lưu có quyền truy cập hạn chế.
- [ ] Đã redact secret trong command line/properties/log.
- [ ] Đã lưu timestamp, flags và workload context.
- [ ] Có kế hoạch dừng, retention và xóa artifact chẩn đoán.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| `jps` liệt kê mọi process Java trên máy | Nó chỉ liệt kê JVM có thể được discovery trong môi trường/quyền hiện tại |
| PID trong host luôn giống PID trong container | PID namespace có thể ánh xạ khác nhau |
| `jinfo` là cách duy nhất xem JVM flags | `jcmd VM.flags` là lựa chọn hiện đại thường được ưu tiên |
| `jinfo -flag` đổi được mọi flag | Chỉ một số flag có thể thay đổi runtime |
| `jstat` là profiler đầy đủ | Nó lấy mẫu thống kê; không cho call stack hoặc object retention |
| `jstat` không thấy GC nghĩa là không có GC | Sampling interval có thể bỏ lỡ event ngắn; dùng GC log/JFR |
| Thread RUNNABLE chắc chắn đang dùng CPU | Có thể ở native I/O hoặc sẵn sàng chạy |
| Một thread dump chứng minh không có deadlock | Dump là snapshot; logical deadlock/starvation có thể không được phát hiện |
| `jmap -histo:live` hoàn toàn không ảnh hưởng | Có thể kích hoạt GC/quét heap và gây pause |
| Heap histogram cho biết object nào giữ heap | Nó chỉ thống kê class/instance; cần heap dump và dominator analysis |
| Heap dump luôn an toàn để chia sẻ | Có thể chứa secret và dữ liệu người dùng |
| Công cụ JDK 8 dùng nguyên cú pháp ở JDK mới | Option và output phụ thuộc JDK/vendor |
| `jcmd` không gây pause vì là công cụ mới | Một số command của jcmd có impact cao và cần VM operation |

## Ghi nhớ

`jps` giúp tìm JVM process; `jinfo` xem flags và properties; `jstat` lấy mẫu GC/class/compiler statistics; `jstack` chụp thread dump; `jmap` xem heap và tạo heap dump. Mỗi công cụ có phạm vi riêng và khả năng thay đổi theo JDK, vendor, OS, user permission và container namespace.

Trên JDK hiện đại, hãy khám phá `jcmd <pid> help` và ưu tiên các command tương ứng như `VM.flags`, `VM.system_properties`, `Thread.print`, `GC.heap_info`, `GC.class_histogram` và `GC.heap_dump` khi phù hợp. Sampling và snapshot không giống profiling liên tục; histogram không thay heap graph; thread dump không đo CPU. Đánh giá impact trước các thao tác quét heap hoặc dump, bảo vệ dữ liệu nhạy cảm và luôn xác minh đúng process/JDK trước khi chạy lệnh trên production.
