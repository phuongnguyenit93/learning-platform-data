# Quan sát một JVM đang chạy để nối kiến trúc với bằng chứng

Muốn hiểu một JVM đang hoạt động, ta cần kết hợp nhiều góc nhìn: tiến trình và cấu hình JVM, trạng thái các thread, mức sử dụng heap, hoạt động của garbage collector, mã đang được thực thi và sự kiện xảy ra theo thời gian. Không một lệnh đơn lẻ nào giải thích được toàn bộ một sự cố runtime.

Bài học này trình bày cách thu thập và đọc bằng chứng từ một tiến trình Java đang chạy bằng các công cụ có trong JDK: `jcmd`, `jstack`, `jstat`, GC log và Java Flight Recorder (JFR). Ta cũng xem cách phân tích heap dump, class histogram và native memory để nối những dấu hiệu quan sát được với kiến trúc bên trong JVM.

## 1. Bắt đầu từ đúng tiến trình JVM

Trước khi chụp thread dump hay heap dump, cần xác định chính xác tiến trình cần điều tra. Một máy có thể chạy nhiều dịch vụ Java, nhiều phiên bản JDK hoặc nhiều JVM trong các container khác nhau.

### 1.1 Liệt kê các tiến trình Java

Chạy `jcmd -l` từ một JDK phù hợp:

```bash
jcmd -l
```

Lệnh liệt kê các JVM mà cơ chế attach có thể nhìn thấy, thường kèm PID và tên main class hoặc JAR. PID là định danh tiến trình ở hệ điều hành. Trong môi trường container, PID nhìn từ host có thể khác PID bên trong container; hãy chạy công cụ trong đúng namespace hoặc container chứa tiến trình đích.

Sau khi có PID, hỏi chính tiến trình đó về môi trường đang chạy:

```bash
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
jcmd <pid> VM.uptime
```

Các lệnh này giúp xác nhận phiên bản JVM, tham số khởi chạy, cờ VM và thời gian hoạt động. Chúng đặc biệt hữu ích khi cấu hình production khác với cấu hình local hoặc staging.

### 1.2 Điều kiện để attach thành công

Các công cụ như `jcmd`, `jstack` và `jmap` thường dùng cơ chế attach để gửi yêu cầu đến JVM đích. Trong môi trường thông thường, cần chú ý:

- Công cụ nên đến từ JDK tương thích với JVM đích; dùng cùng major version là lựa chọn an toàn khi có thể.
- Người chạy công cụ cần có quyền hệ điều hành phù hợp, thường là cùng user với tiến trình Java.
- Công cụ phải nhìn thấy tiến trình trong cùng máy/namespace; với container, hãy kiểm tra PID namespace và quyền truy cập.
- Cơ chế attach có thể bị tắt bằng tùy chọn JVM hoặc bị hạn chế bởi chính sách hệ điều hành và môi trường triển khai.

Nếu attach thất bại, trước tiên xác minh PID, user, container và phiên bản JDK. Đừng kết luận JVM đã dừng chỉ từ việc `jcmd` không kết nối được. Có thể xem `jcmd <pid> help` để biết các lệnh được JVM đó hỗ trợ; dùng `jcmd <pid> help <command>` để xem cú pháp của một lệnh cụ thể.

## 2. Lập ảnh chụp nhanh trạng thái runtime

Một lần kiểm tra ban đầu nên thu thập những thông tin ít gây xáo trộn trước:

```bash
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
jcmd <pid> VM.classloader_stats
jcmd <pid> GC.heap_info
```

Các lệnh cho biết JVM đang chạy phiên bản nào, được khởi động với cờ gì, có bao nhiêu class loader, và heap đang được tổ chức/sử dụng ra sao. `VM.classloader_stats` là lệnh chẩn đoán của HotSpot; mức chi tiết có thể thay đổi theo JDK. Nếu lệnh không có trong `help`, hãy dùng công cụ tương ứng của bản phân phối đang chạy.

Nên ghi lại thời điểm, PID, hostname/container, phiên bản JDK, tên dịch vụ, mức tải và thao tác đang diễn ra khi thu thập. Các snapshot chỉ có ý nghĩa khi ta biết chúng thuộc cùng một tiến trình và cùng khoảng thời gian.

## 3. Thread dump: JVM đang làm gì ở cấp thread?

Thread dump là ảnh chụp các thread Java tại một thời điểm, thường bao gồm tên thread, trạng thái, stack trace và thông tin monitor/lock. Nó giúp trả lời câu hỏi: thread nào đang chạy, đang chờ, đang bị chặn, hoặc đang giữ một khóa cần thiết cho thread khác?

### 3.1 Thu thập thread dump

Có thể dùng `jcmd`:

```bash
jcmd <pid> Thread.print
```

Để xem thêm thông tin về các lock thuộc `java.util.concurrent` khi JVM hỗ trợ:

```bash
jcmd <pid> Thread.print -l
```

`jstack` là công cụ JDK khác để lấy thread dump:

```bash
jstack -l <pid>
```

Tùy phiên bản JDK, tùy chọn có thể khác nhau; kiểm tra `jcmd <pid> help Thread.print` hoặc `jstack -help` nếu cú pháp không được chấp nhận. Lưu output vào file có timestamp để so sánh các lần chụp.

### 3.2 Đọc trạng thái thread

Các trạng thái thường gặp trong thread dump Java:

| Trạng thái | Ý nghĩa | Dấu hiệu cần xem tiếp |
|---|---|---|
| `RUNNABLE` | Thread có thể đang chạy trên CPU hoặc đang thực hiện một thao tác native/I/O. | Stack trace, mức CPU ở hệ điều hành và các snapshot kế tiếp. `RUNNABLE` không luôn đồng nghĩa với CPU cao. |
| `BLOCKED` | Thread đang chờ lấy một monitor để vào hoặc tiếp tục một khối `synchronized`. | Thread nào đang giữ monitor đó; có nhiều thread cùng chờ một lock không? |
| `WAITING` | Thread chờ một sự kiện hoặc điều kiện mà không có timeout. | `Object.wait`, `LockSupport.park`, `Future.get` hay cơ chế đồng bộ nào đang chờ? |
| `TIMED_WAITING` | Thread chờ với giới hạn thời gian. | `Thread.sleep`, `wait(timeout)`, `parkNanos` hoặc thao tác chờ có timeout. |

Ví dụ rút gọn:

```text
"http-worker-17" #82 prio=5 os_prio=0 tid=0x... nid=0x52a waiting for monitor entry
   java.lang.Thread.State: BLOCKED (on object monitor)
        at com.acme.OrderService.update(OrderService.java:84)
        - waiting to lock <0x000000071234abcd>
        at com.acme.OrderController.handle(OrderController.java:41)
```

Thread này đang chờ monitor tại `OrderService.update`. Cần tìm thread đang sở hữu monitor tương ứng và xem stack trace của nó. Chỉ nhìn thread bị BLOCKED chưa đủ để xác định nguyên nhân gốc; thread giữ khóa có thể đang chạy chậm, chờ I/O trong vùng synchronized hoặc chờ một lock khác.

### 3.3 Phân biệt chờ hợp lệ và tắc nghẽn

Một thread `WAITING` trong thread pool có thể hoàn toàn bình thường nếu nó đang chờ việc mới. Một thread `TIMED_WAITING` trong scheduler có thể đang ngủ đến chu kỳ tiếp theo. Ngược lại, hàng trăm thread `BLOCKED` trên cùng monitor thường là dấu hiệu tranh chấp khóa.

Để phân biệt trạng thái nhất thời với tình trạng kéo dài, hãy chụp nhiều thread dump cách nhau vài giây, chẳng hạn ba snapshot trong một khoảng ngắn. Nếu cùng một thread liên tục dừng tại cùng stack frame hoặc cùng monitor, đó là bằng chứng mạnh hơn một snapshot riêng lẻ.

### 3.4 Tìm deadlock

Deadlock xảy ra khi các thread giữ tài nguyên và chờ tài nguyên do thread khác giữ, tạo thành vòng chờ không thể tự phá vỡ. Một thread dump có thể báo phần `Found one Java-level deadlock` và liệt kê các thread cùng lock liên quan.

Ví dụ về thứ tự khóa gây deadlock:

```java
final Object accountLock = new Object();
final Object inventoryLock = new Object();

void updateAccountThenInventory() {
    synchronized (accountLock) {
        synchronized (inventoryLock) {
            // Cập nhật cả hai tài nguyên.
        }
    }
}

void updateInventoryThenAccount() {
    synchronized (inventoryLock) {
        synchronized (accountLock) {
            // Cập nhật cả hai tài nguyên.
        }
    }
}
```

Nếu hai thread vào hai phương thức cùng lúc, mỗi thread có thể giữ một khóa và chờ khóa còn lại. Một cách phòng tránh phổ biến là quy định thứ tự lấy khóa thống nhất ở mọi đường thực thi. Với các loại lock khác, cần xem cả stack trace và trạng thái của `LockSupport`, `Condition`, `Future` hoặc thư viện đồng bộ tương ứng.

### 3.5 Nối thread dump với CPU

Thread dump cho biết thread đang ở đâu trong call stack; công cụ hệ điều hành cho biết thread nào đang tiêu thụ CPU. Trên Linux, có thể xem thread theo tiến trình bằng:

```bash
top -H -p <pid>
```

Khi cần đối chiếu, cột TID ở hệ điều hành thường hiển thị dạng thập phân, còn `nid` trong thread dump HotSpot thường ở dạng hexadecimal. Chuyển TID sang hex rồi tìm `nid=0x...` trong dump để nối mức CPU với stack trace của đúng thread. Cú pháp và công cụ tương đương phụ thuộc hệ điều hành.

Một thread `RUNNABLE` có CPU cao và cùng stack lặp lại trong nhiều snapshot có thể đang mắc trong vòng lặp tốn CPU. Một thread `RUNNABLE` nhưng CPU thấp có thể đang ở native call hoặc I/O; cần thêm dữ liệu hệ điều hành/JFR để phân biệt.

## 4. Heap histogram và heap dump: đối tượng nào đang giữ bộ nhớ?

Thread dump mô tả hoạt động của thread; heap dump mô tả các đối tượng và quan hệ tham chiếu tại thời điểm chụp. Hai loại dữ liệu này trả lời các câu hỏi khác nhau.

### 4.1 Xem heap và histogram trước

Kiểm tra tổng quan heap:

```bash
jcmd <pid> GC.heap_info
```

Lấy class histogram:

```bash
jcmd <pid> GC.class_histogram
```

Histogram thường liệt kê tên lớp, số instance và tổng shallow size của các instance thuộc lớp đó. Nó giúp phát hiện những nhóm đối tượng chiếm số lượng hoặc dung lượng đáng kể, ví dụ `byte[]`, `char[]`, `String`, collection hoặc lớp domain của ứng dụng.

Histogram không cho biết đầy đủ object nào đang giữ những object khác. Một lớp có shallow size nhỏ vẫn có thể giữ một cây tham chiếu rất lớn. Để tìm chủ sở hữu bộ nhớ, cần xem retained size và đường tham chiếu. Việc tạo histogram có thể tốn CPU hoặc ảnh hưởng tiến trình tùy tùy chọn/JDK; hãy kiểm tra `jcmd <pid> help GC.class_histogram` trước khi chạy trên dịch vụ nhạy cảm.

### 4.2 Tạo heap dump

Có thể yêu cầu JVM ghi heap dump:

```bash
jcmd <pid> GC.heap_dump /path/to/heap.hprof
```

Trên Windows, dùng đường dẫn hợp lệ trên máy chạy tiến trình, ví dụ `C:\temp\heap.hprof`. Thư mục đích phải tồn tại và user của JVM phải có quyền ghi. Đường dẫn cần được hiểu trong filesystem mà tiến trình đích nhìn thấy; với container, file có thể được tạo bên trong container.

Heap dump có thể rất lớn và việc tạo dump có thể làm ứng dụng tạm dừng đáng kể. Với HotSpot, lệnh `GC.heap_dump` mặc định yêu cầu full GC trước khi dump để chỉ ghi các đối tượng còn sống. Tùy chọn `-all` yêu cầu ghi cả đối tượng unreachable và bỏ qua full GC mặc định trước khi dump. Cú pháp chi tiết có thể khác theo phiên bản, vì vậy hãy kiểm tra:

```bash
jcmd <pid> help GC.heap_dump
```

Heap dump có thể chứa dữ liệu nghiệp vụ đang nằm trong bộ nhớ như token, thông tin người dùng hoặc nội dung request. Hãy lưu trữ và chia sẻ file theo chính sách bảo vệ dữ liệu của hệ thống.

### 4.3 Đọc heap dump

Có thể mở file `.hprof` bằng Eclipse Memory Analyzer (MAT), Java Mission Control hoặc công cụ phân tích heap tương thích. Khi điều tra memory leak, các khái niệm quan trọng gồm:

- **Shallow size:** dung lượng trực tiếp của một object, không tính các object được nó tham chiếu.
- **Retained size:** lượng bộ nhớ có thể được giải phóng nếu object hoặc nhóm object đó không còn được giữ bởi các đường tham chiếu đang xét.
- **Dominator:** object chi phối một object khác nếu mọi đường đi từ GC roots đến object kia đều phải đi qua object chi phối đó.
- **Path to GC roots:** đường tham chiếu từ một GC root đến object, giúp tìm ai đang giữ object sống.

Quy trình đọc cơ bản:

1. Mở histogram hoặc dominator tree để tìm nhóm object có retained heap lớn.
2. Xem lớp và số lượng instance bất thường so với mức tải dự kiến.
3. Chọn một object đại diện và xem path to GC roots.
4. Lần theo collection, cache, listener, thread hoặc static field đang giữ object.
5. Đối chiếu với mã nguồn và vòng đời nghiệp vụ để xác định vì sao tham chiếu chưa được loại bỏ.

Ví dụ, một cache có thể giữ hàng triệu entry vì không có giới hạn kích thước hoặc thời gian hết hạn. Heap dump cho thấy object graph và đường giữ tham chiếu; histogram riêng lẻ chỉ cho biết số lượng và shallow size.

## 5. GC log: collector đang thu gom như thế nào?

GC log là bằng chứng theo thời gian về các chu kỳ thu gom, mức sử dụng heap, pause và các phase của collector. Khác với heap dump là ảnh chụp một thời điểm, GC log giúp nhìn xu hướng và tần suất.

### 5.1 Bật Unified Logging trên JDK hiện đại

Với JDK 9 trở lên, có thể bật log khi khởi chạy JVM:

```bash
java \
  -Xlog:gc*,safepoint:file=logs/gc.log:time,uptime,level,tags:filecount=5,filesize=20M \
  -jar app.jar
```

Đảm bảo thư mục `logs` đã tồn tại và user chạy JVM có quyền ghi. `gc*` thu thập các tag liên quan GC; `safepoint` giúp nối pause GC với các lần JVM dừng thread ứng dụng. `time` ghi thời gian thực, `uptime` ghi thời gian từ lúc JVM khởi động, còn `filecount` và `filesize` giới hạn việc xoay vòng file log.

Trên JDK cũ hơn, cú pháp thường gặp là `-verbose:gc` hoặc các cờ `-XX:+PrintGCDetails`, `-XX:+PrintGCDateStamps`; các cờ cũ không thay thế cú pháp Unified Logging trên JDK hiện đại.

### 5.2 Đọc một dòng GC log

Ví dụ minh họa một dòng G1 young collection:

```text
[12.345s][info][gc] GC(42) Pause Young (Normal) (G1 Evacuation Pause) 1024M->256M(2048M) 18.7ms
```

Có thể đọc các phần chính như sau:

- `12.345s`: thời gian uptime tại sự kiện.
- `GC(42)`: mã định danh chu kỳ GC trong log.
- `Pause Young`: loại collection và phase pause.
- `1024M->256M`: mức heap được ghi nhận trước và sau collection.
- `(2048M)`: dung lượng heap được commit/ghi nhận trong ngữ cảnh dòng log đó, không nhất thiết là toàn bộ giới hạn heap tối đa.
- `18.7ms`: thời gian pause được báo cho sự kiện.

Định dạng cụ thể thay đổi theo collector và phiên bản JDK. Khi phân tích thật, hãy đọc cả những dòng phase liên quan thay vì chỉ một dòng tổng kết.

### 5.3 Những dấu hiệu cần theo dõi

| Dấu hiệu | Câu hỏi điều tra |
|---|---|
| Pause kéo dài | Phase nào chiếm thời gian? Có liên quan safepoint hoặc tải CPU không? |
| Young GC xảy ra quá dày | Tốc độ cấp phát có cao bất thường? Có nhiều object sống sót qua young collection không? |
| Heap sau GC tăng dần | Tập object sống có tăng theo thời gian hay do tải và cache đang ấm lên? |
| Full GC lặp lại | Heap/Metaspace có gần giới hạn? Có allocation lớn, promotion failure hoặc yêu cầu explicit GC không? |
| Concurrent phase kéo dài | Collector thiếu CPU, lượng object sống lớn hay tốc độ cấp phát vượt khả năng thu gom? |
| Safepoint dài | Thời gian dừng có nằm trong GC hay ở một hoạt động safepoint khác? |

Không nên kết luận memory leak chỉ từ việc heap tăng trước GC. Cần quan sát mức sử dụng sau các chu kỳ thu gom tương tự, đối chiếu với tải, cache, số request đang xử lý và heap dump nếu cần.

### 5.4 Theo dõi nhanh bằng `jstat`

`jstat` lấy thống kê từ JVM đang chạy theo chu kỳ. Ví dụ:

```bash
jstat -gcutil <pid> 1000 10
```

Lệnh lấy mẫu mỗi 1.000 ms, tổng cộng 10 lần. Tùy JDK và collector, output có thể có các cột như `S0`, `S1`, `E`, `O`, `M`, `CCS`, `YGC`, `YGCT`, `FGC`, `FGCT` và `GCT`. Với collector không dùng mô hình thế hệ truyền thống, một số cột có thể không có ý nghĩa như mong đợi.

`jstat` phù hợp để quan sát xu hướng nhanh, ví dụ tỷ lệ vùng old tăng hay số lần young collection tăng. Nó không thay thế GC log chi tiết, heap dump hoặc JFR. Kiểm tra `jstat -options` và `jstat -help` của JDK đang dùng để biết các tùy chọn hỗ trợ.

## 6. Java Flight Recorder: nối các sự kiện theo thời gian

Java Flight Recorder (JFR) là cơ chế ghi sự kiện runtime với chi phí thường thấp khi dùng cấu hình phù hợp. JFR có thể ghi nhận hoạt động CPU, allocation, GC, class loading, thread, monitor contention, I/O và nhiều sự kiện khác. Một file `.jfr` giúp đặt các sự kiện này lên cùng timeline.

### 6.1 Bắt đầu recording

Với JDK có hỗ trợ JFR, có thể bắt đầu recording trên JVM đang chạy:

```bash
jcmd <pid> JFR.start name=incident settings=profile
```

`settings=profile` thường thu thập nhiều chi tiết hơn cấu hình mặc định, phù hợp khi cần chẩn đoán nhưng có thể tạo thêm overhead và dữ liệu lớn hơn. Với hệ thống nhạy cảm về hiệu năng, cân nhắc cấu hình recording và thời lượng phù hợp.

Kiểm tra recording đang hoạt động:

```bash
jcmd <pid> JFR.check
```

### 6.2 Dump và dừng recording

Khi đã thu thập đủ dữ liệu, ghi recording ra file rồi dừng:

```bash
jcmd <pid> JFR.dump name=incident filename=incident.jfr
jcmd <pid> JFR.stop name=incident
```

Có thể đặt thời lượng khi khởi chạy recording nếu muốn tự kết thúc sau một khoảng thời gian; xem `jcmd <pid> help JFR.start` để kiểm tra cú pháp theo phiên bản. File recording cần được lưu ở nơi tiến trình/công cụ có quyền truy cập.

### 6.3 Đọc recording

Tóm tắt file:

```bash
jfr summary incident.jfr
```

In một số sự kiện cụ thể ra văn bản:

```bash
jfr print --events jdk.GarbageCollection,jdk.GCPhasePause,jdk.ExecutionSample incident.jfr
```

Java Mission Control (JMC) cung cấp giao diện để xem timeline, hot methods, allocation, GC pause, thread activity và lock contention. Tên sự kiện và khả năng hiển thị có thể khác giữa phiên bản JDK/JMC.

JFR hữu ích khi cần trả lời những câu hỏi có quan hệ thời gian: CPU tăng trước hay sau GC pause? Thread contention xảy ra cùng lúc với latency spike? Lớp nào được nạp trong giai đoạn khởi động? Allocation tăng ở method nào? JFR không tự động chứng minh nguyên nhân gốc; cần đọc sự kiện trong bối cảnh tải và hành vi ứng dụng.

## 7. Quan sát native memory và class loader

Java heap chỉ là một phần bộ nhớ tiến trình. Metaspace, thread stack, direct buffer, Code Cache, thư viện native và cấu trúc nội bộ JVM có thể chiếm native memory.

### 7.1 Native Memory Tracking

HotSpot có Native Memory Tracking (NMT) để theo dõi một số nhóm native allocation do JVM quản lý. NMT cần được bật khi JVM khởi động, ví dụ:

```bash
java -XX:NativeMemoryTracking=summary -jar app.jar
```

Sau đó có thể yêu cầu thống kê:

```bash
jcmd <pid> VM.native_memory summary
```

NMT có overhead và không nhất thiết theo dõi mọi allocation do thư viện native bên ngoài JVM thực hiện. Nếu NMT chưa bật lúc khởi động, không thể bật đầy đủ cho tiến trình hiện tại chỉ bằng một lệnh `jcmd`; cần lên kế hoạch cho lần khởi động sau.

### 7.2 Theo dõi class loader

```bash
jcmd <pid> VM.classloader_stats
```

Nếu số class loader hoặc số lớp tăng liên tục sau các lần deploy/reload, cần kiểm tra liệu loader cũ có còn bị giữ bởi thread, `ThreadLocal`, static cache, listener hoặc context class loader hay không. Log class unload có thể cung cấp thêm bằng chứng về lớp đã được thu hồi.

Một class loader chỉ có thể được thu hồi khi không còn đường tham chiếu giữ nó sống và các điều kiện unload được đáp ứng. Vì vậy, việc một plugin đã ngừng nhận request không có nghĩa các lớp của plugin lập tức được unload.

## 8. Ghép bằng chứng theo từng tình huống

Các công cụ trên mạnh nhất khi được dùng cùng nhau. Bảng sau gợi ý chuỗi điều tra theo triệu chứng:

| Triệu chứng | Bằng chứng đầu tiên | Bằng chứng tiếp theo | Điều cần xác nhận |
|---|---|---|---|
| CPU tăng cao | OS thread CPU và thread dump | JFR execution samples | Thread nóng, stack lặp lại, method tiêu thụ CPU. |
| Request chậm hoặc treo | Nhiều thread dump | JFR lock/I/O/CPU events và log ứng dụng | Thread chờ lock, I/O, pool cạn hay deadlock. |
| GC pause dài | GC log và safepoint log | JFR GC events | Collector phase, pause, allocation rate và tải CPU. |
| Heap tăng qua thời gian | GC log, `jstat`, histogram | Heap dump và dominator tree | Object nào sống lâu, đường tham chiếu nào giữ chúng. |
| Metaspace tăng | `VM.classloader_stats`, GC/class unload log | NMT và heap dump | Số lớp/loader có tăng; loader nào còn được giữ. |
| Khởi động chậm | Class loading log và JFR | Thread dump, log ứng dụng | Thời gian nạp lớp, I/O, khởi tạo static hoặc tác vụ startup. |
| Native memory tăng nhưng heap ổn định | NMT summary | Kiểm tra direct buffer/JNI và công cụ OS | Nhóm native allocation nào tăng và liệu NMT có bao phủ chúng. |

### 8.1 Ví dụ: dịch vụ có CPU cao

1. Xác định đúng PID bằng `jcmd -l`, sau đó kiểm tra phiên bản và command line.
2. Dùng công cụ OS tìm thread tiêu thụ CPU cao.
3. Chụp ba thread dump cách nhau vài giây bằng `jcmd <pid> Thread.print -l`.
4. Đối chiếu TID với `nid` trong dump và kiểm tra stack trace của thread nóng.
5. Ghi JFR trong một khoảng thời gian ngắn để xem execution samples và hot methods.
6. Đối chiếu với request, tải và thay đổi gần thời điểm sự cố.

Nếu cùng một thread tiêu thụ CPU cao và stack lặp lại tại một method, hãy kiểm tra vòng lặp, thuật toán, dữ liệu đầu vào và mức tối ưu JIT. Nếu CPU phân tán trên nhiều thread, hãy xem tổng tải, số worker, contention và khả năng tạo quá nhiều công việc đồng thời.

### 8.2 Ví dụ: heap sau GC vẫn tăng

1. Bật hoặc lấy GC log để xác định mức heap sau các chu kỳ thu gom tương tự.
2. Dùng `jstat -gcutil` để theo dõi vùng heap và tần suất collection theo thời gian.
3. Lấy class histogram ở hai thời điểm có tải tương đương để so sánh số instance.
4. Nếu xu hướng vẫn tăng, tạo heap dump theo quy trình phù hợp.
5. Trong MAT, xem dominator tree và path to GC roots để tìm collection hoặc object giữ bộ nhớ.
6. Đối chiếu với vòng đời cache, session, listener và dữ liệu nghiệp vụ.

Heap tăng có thể là hành vi hợp lệ khi cache đang ấm lên hoặc tải tăng. Bằng chứng của leak mạnh hơn khi object không còn cần cho nghiệp vụ vẫn được giữ qua nhiều chu kỳ và số lượng/retained heap tiếp tục tăng.

### 8.3 Ví dụ: latency tăng cùng GC pause

1. So timestamp request chậm với GC log và safepoint log.
2. Xác định pause nào trùng với latency spike và pause đó thuộc phase nào.
3. Dùng JFR xem allocation, GC phase, CPU và thread activity trong cùng khoảng thời gian.
4. Kiểm tra tốc độ cấp phát, tỷ lệ object sống sót, kích thước heap và cấu hình collector.
5. Chỉ cân nhắc thay đổi heap/collector sau khi đã xác định nguyên nhân chi phối và đo lại dưới tải đại diện.

Nếu pause không trùng với thời gian request chậm, hãy tiếp tục điều tra lock contention, I/O, thread pool hoặc phụ thuộc bên ngoài. Tương quan thời gian là đầu mối; nó chưa tự chứng minh quan hệ nhân quả.

## 9. Quy trình thu thập bằng chứng có thể lặp lại

Một lần điều tra dễ so sánh cần có quy ước lưu bằng chứng:

1. Ghi hostname/container, PID, service, JDK version, command line và thời điểm bắt đầu.
2. Ghi nhận triệu chứng, mức tải, request mẫu và mốc thời gian từ log ứng dụng.
3. Chụp snapshot ít xáo trộn: `VM.flags`, `VM.uptime`, `GC.heap_info`, class loader stats.
4. Thu thập loại dữ liệu phù hợp: thread dump cho trạng thái luồng, GC log/JFR cho timeline, heap dump cho object graph.
5. Đặt tên file có PID và timestamp, ví dụ `thread-<pid>-2026-12-05T101500.txt`.
6. Ghi rõ lệnh, phiên bản JDK, tùy chọn, thời lượng recording và mọi tác động quan sát được khi capture.
7. So sánh nhiều snapshot hoặc nhiều lần chạy dưới tải tương đương trước khi kết luận.

Các file dump và recording có thể chứa dữ liệu nhạy cảm từ bộ nhớ tiến trình. Lưu chúng ở nơi được kiểm soát truy cập, giới hạn thời gian lưu và chỉ chia sẻ phần cần thiết cho người xử lý sự cố.

## 10. Chọn công cụ theo câu hỏi

| Câu hỏi | Công cụ phù hợp | Loại bằng chứng |
|---|---|---|
| JVM nào đang chạy và dùng cờ gì? | `jcmd -l`, `VM.version`, `VM.command_line`, `VM.flags` | Danh tính và cấu hình tiến trình. |
| Thread đang chạy hay chờ ở đâu? | `Thread.print`, `jstack` | Stack trace và trạng thái thread. |
| Thread nào đang tiêu thụ CPU? | Công cụ OS kết hợp `nid` trong thread dump; JFR | CPU theo thread và execution samples. |
| Lớp nào chiếm nhiều instance? | `GC.class_histogram` | Số lượng và shallow size theo lớp. |
| Object nào đang giữ heap? | Heap dump và MAT/JMC | Object graph, dominator, retained size, path to roots. |
| GC xảy ra khi nào và pause bao lâu? | Unified GC log, `jstat`, JFR | Chu kỳ thu gom và timeline. |
| CPU, allocation, lock và GC liên hệ thế nào? | JFR và JMC | Các sự kiện runtime trên cùng timeline. |
| Native memory tăng ở đâu? | NMT qua `jcmd`, công cụ OS | Thống kê native allocation được theo dõi. |

Không cần thu thập mọi loại dump trong mọi sự cố. Hãy bắt đầu từ câu hỏi cụ thể, chọn bằng chứng ít xáo trộn nhất có thể trả lời câu hỏi đó, rồi mở rộng khi dữ liệu chỉ ra hướng cần kiểm tra tiếp theo. Mục tiêu là nối một hiện tượng có thể quan sát với thành phần runtime chịu trách nhiệm: class loader, thread, JIT, heap, collector hay native memory.
