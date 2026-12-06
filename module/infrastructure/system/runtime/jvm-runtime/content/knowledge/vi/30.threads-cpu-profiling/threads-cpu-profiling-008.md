# Theo dõi luồng ảo bằng công cụ phù hợp với phiên bản JDK

Virtual thread là một đối tượng Thread của Java nhưng không tương ứng cố định với một OS thread. JVM lập lịch nhiều virtual thread trên một số ít platform thread được gọi là carrier threads. Khi virtual thread chờ trên một thao tác blocking được JVM hỗ trợ, nó thường có thể unmount khỏi carrier để carrier chạy virtual thread khác. Vì vậy, số virtual thread có thể lớn hơn rất nhiều số carrier và số OS thread.

Cách theo dõi luồng ảo phải phù hợp với phiên bản JDK. Các công cụ thread dump truyền thống như jstack, Thread.print và ThreadMXBean chủ yếu phản ánh platform threads, nên không đủ để kiểm tra toàn bộ virtual threads. Từ JDK 21, có thể dùng lệnh jcmd Thread.dump_to_file để tạo thread dump dạng plain hoặc JSON có khả năng liệt kê virtual threads. Java Flight Recorder (JFR) bổ sung sự kiện bắt đầu/kết thúc virtual thread, pinning và lỗi submit; JDK Mission Control giúp phân tích các sự kiện trên timeline.

Một nguyên tắc quan trọng là không dùng số lượng thread như một chỉ số đơn lẻ. Hãy kết hợp thread dump, JFR, CPU, độ trễ queue, thời gian chờ downstream và số liệu ứng dụng để phân biệt workload đang chờ I/O bình thường với scheduler saturation, pinning hoặc CPU saturation.

Bài học này giải thích mô hình virtual thread và carrier, các thay đổi công cụ theo JDK, cách tạo thread dump, bật JFR, đọc pinning, quan sát scheduler và xây dựng quy trình điều tra cho ứng dụng dùng virtual threads.

## 1. Mô hình virtual thread và carrier thread

Virtual thread là thread được JVM quản lý và lập lịch. Khi chạy, virtual thread được mount lên một platform thread làm carrier. Carrier là OS thread thực thi mã Java tại thời điểm đó.

~~~mermaid
flowchart TD
    A["Nhiều virtual threads"] --> B["Virtual thread scheduler"]
    B --> C["Carrier platform thread 1"]
    B --> D["Carrier platform thread 2"]
    B --> E["Carrier platform thread N"]
    C --> F["OS thread"]
    D --> G["OS thread"]
    E --> H["OS thread"]
    I["Virtual thread chờ I/O hỗ trợ"] --> J["Unmount khỏi carrier"]
    J --> B
    K["Virtual thread sẵn sàng chạy"] --> B
~~~

Virtual thread không sở hữu một OS thread riêng trong suốt vòng đời. Khi unmount, trạng thái thực thi Java được lưu để virtual thread có thể tiếp tục trên một carrier khác khi được scheduler chạy lại.

### 1.1. Blocking và unmount

Với các thao tác blocking mà JDK hỗ trợ, virtual thread có thể nhường carrier thay vì giữ OS thread trong suốt thời gian chờ. Các ví dụ thường gặp gồm nhiều thao tác trong java.net, java.nio và LockSupport.

Điều này làm virtual threads phù hợp với workload có nhiều tác vụ đồng thời và phần lớn thời gian chờ I/O. Ứng dụng có thể duy trì nhiều tác vụ đang chờ mà không cần tạo một platform thread cho mỗi tác vụ.

Không phải mọi blocking operation đều có thể unmount. Một số lời gọi native hoặc foreign function có thể giữ virtual thread gắn với carrier trong lúc chạy. Trên các JDK cũ hơn, việc chờ trong synchronized code khi đang giữ monitor cũng có thể gây pinning.

### 1.2. Virtual thread không làm CPU nhanh hơn

Virtual threads cải thiện khả năng tổ chức nhiều tác vụ chờ đồng thời. Chúng không tạo thêm CPU core và không làm một tác vụ CPU-bound chạy song song hơn chỉ vì tác vụ đó dùng virtual thread.

Nếu có hàng nghìn virtual threads cùng thực hiện tính toán CPU-bound, chúng vẫn cạnh tranh trên số carrier và CPU core hữu hạn. Với CPU-heavy work, cần giới hạn concurrency phù hợp và tối ưu thuật toán như với platform threads.

### 1.3. Carrier thread là platform thread

Carrier là platform thread thuộc scheduler của virtual threads. Nó có stack native và được hệ điều hành lập lịch như thread thông thường.

Một carrier có thể thực thi nhiều virtual threads theo thời gian. Do đó:
- Số carrier đang chạy không bằng số virtual threads đang tồn tại.
- Một virtual thread có thể chạy trên các carrier khác nhau ở những thời điểm khác nhau.
- Thread-local của virtual thread gắn với virtual thread, không gắn với carrier.
- Thread-local của carrier không phải nơi lưu ngữ cảnh nghiệp vụ của virtual thread.

## 2. Công cụ thay đổi theo phiên bản JDK

Virtual threads được hoàn tất trong JDK 21 theo JEP 444. Các bản preview trước đó có API và hành vi có thể thay đổi, vì vậy công cụ và cách phân tích cần căn cứ vào runtime thực tế.

| Phiên bản | Trạng thái virtual threads và cách theo dõi |
|---|---|
| JDK 19 | Virtual threads ở giai đoạn preview đầu tiên; không dùng làm baseline cho tooling production |
| JDK 20 | Preview tiếp theo; API và implementation tiếp tục thay đổi |
| JDK 21 | Virtual threads final; có JFR events và lệnh jcmd Thread.dump_to_file để tạo dump hỗ trợ virtual threads |
| JDK 22–23 | API virtual threads ổn định; vẫn cần dùng thread dump mới và JFR để quan sát virtual threads |
| JDK 24 | JEP 491 thay đổi monitor implementation để virtual threads có thể unmount khi chờ trong synchronized code; native/foreign calls vẫn cần được xem xét |
| JDK 25 trở lên | Tiếp tục dùng API chuẩn và công cụ JDK tương ứng; kiểm tra event metadata, command help và release notes của đúng build |

Nếu ứng dụng dùng JDK 19 hoặc 20, hãy xác định chính xác bản preview mà ứng dụng được biên dịch. Không lấy một ví dụ thread dump hoặc JFR event từ JDK 21+ rồi giả định nó có cùng khả năng trên preview runtime.

### 2.1. JDK 21 là mốc quan trọng cho tooling

JDK 21 cung cấp API virtual threads final và một định dạng thread dump mới qua diagnostic command:

~~~shell
jcmd <pid> Thread.dump_to_file -format=json /tmp/threads.json
~~~

Lệnh này tạo dump có thể bao gồm virtual threads. Định dạng plain cũng có thể được dùng:

~~~shell
jcmd <pid> Thread.dump_to_file -format=plain /tmp/threads.txt
~~~

Kiểm tra command trên runtime mục tiêu trước khi dùng:

~~~shell
jcmd <pid> help Thread.dump_to_file
~~~

Thread dump mới được thiết kế để xử lý số lượng virtual threads lớn và có thể ghi ra file thay vì in toàn bộ vào terminal.

### 2.2. JDK 24 và thay đổi pinning

Trước JDK 24, virtual thread có thể bị pin vào carrier khi nó block trong một synchronized method hoặc block trong lúc giữ monitor. JEP 491, được tích hợp trong JDK 24, thay đổi cách JVM quản lý monitor để virtual thread có thể unmount trong nhiều trường hợp trước đây bị pin chỉ vì đang giữ monitor.

Điều này giảm một nguồn pinning phổ biến. Nó không có nghĩa mọi native interaction đều có thể unmount. Khi virtual thread chạy native method hoặc một số foreign function, carrier vẫn có thể bị giữ trong thời gian native call thực thi. Hãy dùng JFR và kiểm tra stack trace thay vì suy ra pinning chỉ từ việc thấy synchronized trong source.

## 3. Vì sao thread dump truyền thống không đủ?

Các API và công cụ quản lý thread có lịch sử lâu đời được thiết kế quanh platform threads. Chúng vẫn hữu ích để xem carrier, GC worker, compiler thread và các platform threads khác, nhưng không phải cách đầy đủ để liệt kê hàng trăm nghìn virtual threads.

Các công cụ cần phân biệt:

| Công cụ/API | Dùng tốt cho | Giới hạn khi quan sát virtual threads |
|---|---|---|
| jstack | Thread dump truyền thống của platform threads | Không phải cách đầy đủ để liệt kê virtual threads |
| jcmd Thread.print | Dump kiểu truyền thống, hữu ích cho platform threads và monitor | Không thay thế dump virtual-thread-aware |
| Thread.getAllStackTraces() | Stack traces của các thread mà API quản lý theo semantics truyền thống | Không liệt kê toàn bộ virtual threads |
| ThreadMXBean | Số lượng, trạng thái và CPU metrics của platform threads | Không phải bộ đếm tổng virtual threads |
| jcmd Thread.dump_to_file | Thread dump mới, hỗ trợ virtual threads từ JDK 21 | File có thể rất lớn; format khác dump truyền thống |
| JFR | Timeline event, pinning, lifecycle và runtime activity | Cần bật đúng event và hiểu threshold |
| JDK Mission Control | Phân tích recording, event, stack và timeline | Cần recording có dữ liệu phù hợp |

### 3.1. ThreadMXBean không phải bộ đếm virtual threads

ThreadMXBean và các API quản lý thread truyền thống chủ yếu phản ánh platform threads. Vì vậy, ThreadCount trong JMX không thể được diễn giải là tổng số thread logic đang chạy nếu ứng dụng dùng virtual threads.

Một ứng dụng có thể có hàng chục nghìn virtual threads nhưng chỉ có vài chục platform threads/carriers. ThreadCount thấp không chứng minh ứng dụng không có nhiều tác vụ đồng thời.

Nếu cần số liệu virtual-thread workload, hãy bổ sung metrics ở tầng ứng dụng: số task đang hoạt động, số task chờ, queue wait, task duration, timeout và concurrency tới dependency.

### 3.2. Thread dump truyền thống vẫn có giá trị

Dump truyền thống vẫn giúp:
- Xem carrier threads và trạng thái platform threads.
- Tìm platform thread bị block hoặc deadlock.
- Kiểm tra GC worker, JIT compiler và các thread hệ thống.
- Xem monitor ownership trong những trường hợp công cụ cung cấp.
- Đối chiếu stack native hoặc platform thread đang chạy mã JNI.

Dùng dump truyền thống cùng dump mới khi điều tra toàn bộ ứng dụng. Mỗi định dạng trả lời một phần câu hỏi khác nhau.

## 4. Tạo virtual-thread-aware thread dump bằng jcmd

Trước hết tìm PID của JVM:

~~~shell
jcmd -l
~~~

Xác nhận phiên bản và command:

~~~shell
jcmd <pid> VM.version
jcmd <pid> help Thread.dump_to_file
~~~

Tạo JSON dump:

~~~shell
jcmd <pid> Thread.dump_to_file -format=json /tmp/virtual-threads.json
~~~

Hoặc plain text:

~~~shell
jcmd <pid> Thread.dump_to_file -format=plain /tmp/virtual-threads.txt
~~~

Nếu file đích đã tồn tại, command có thể từ chối ghi đè theo mặc định. Dùng tùy chọn overwrite nếu command help của runtime xác nhận hỗ trợ và việc ghi đè là có chủ đích.

### 4.1. Chọn JSON hay plain text?

| Định dạng | Ưu điểm | Dùng khi |
|---|---|---|
| JSON | Có cấu trúc, thuận tiện lọc và xử lý tự động | Cần thống kê state, thread name, stack hoặc so sánh snapshot |
| Plain | Dễ đọc trực tiếp và chia sẻ trong phiên điều tra | Cần đọc stack nhanh hoặc gửi cho người vận hành |

JSON không nên được coi là schema bất biến giữa mọi JDK. Nếu viết parser, hãy kiểm tra format của đúng JDK và xử lý field có thể vắng mặt. Tránh phụ thuộc vào thứ tự field hoặc chuỗi stack cố định.

### 4.2. Thread dump có thể rất lớn

Virtual threads được tạo theo task, nên dump có thể chứa số lượng entry rất lớn. Một dump có thể:
- Tạo file lớn.
- Tốn thời gian ghi và xử lý.
- Chứa nhiều stack tương tự nhau.
- Làm lộ class name, URL hoặc thông tin nội bộ trong stack.
- Gây khó khăn nếu gửi nguyên file vào công cụ giới hạn kích thước.

Chỉ lấy dump khi có câu hỏi cụ thể. Lọc theo tên task, state, stack frame hoặc nhóm component. Bảo vệ file như artifact chẩn đoán nội bộ và xóa theo retention policy.

### 4.3. Đọc trạng thái virtual thread

Một số trạng thái thường gặp:

- RUNNABLE: thread có thể đang thực thi hoặc sẵn sàng chạy; không phải lúc nào cũng chứng minh nó đang tiêu thụ CPU liên tục.
- WAITING: thread đang chờ một điều kiện hoặc được park.
- TIMED_WAITING: thread đang chờ có timeout, chẳng hạn sleep hoặc timed wait.
- BLOCKED: thread đang chờ monitor entry theo semantics của Java thread state.

Nhiều virtual threads ở WAITING hoặc TIMED_WAITING có thể là bình thường trong một dịch vụ I/O-bound. Cần tìm các nhóm bất thường: task chờ quá lâu, queue wait tăng, nhiều task cùng chờ một dependency hoặc stack tập trung tại một lock.

Không suy ra CPU saturation chỉ từ số virtual threads RUNNABLE. Hãy đối chiếu JFR execution samples và OS CPU metrics.

## 5. Đọc dump để tìm scheduler hoặc dependency bottleneck

Khi có dump, phân nhóm theo stack và trạng thái thay vì đọc từng thread một.

### 5.1. Nhiều virtual threads chờ socket hoặc database

Nếu nhiều stack dừng ở socket read, HTTP client hoặc JDBC call:
- Có thể downstream đang chậm.
- Có thể connection pool đã cạn.
- Có thể request đang chờ response hợp lệ.
- Có thể timeout quá dài khiến task giữ resource lâu.

Đối chiếu với:
- Connection pool active/idle/pending.
- HTTP client connection pool.
- Downstream latency và error rate.
- Request timeout.
- Queue wait và in-flight request count.

Virtual threads giúp giữ nhiều task chờ với chi phí platform thread thấp hơn, nhưng không tăng capacity của database hoặc dịch vụ downstream.

### 5.2. Nhiều virtual threads chờ semaphore hoặc lock

Một số lượng lớn virtual threads chờ cùng một semaphore/lock có thể cho thấy concurrency limit đang hoạt động hoặc một critical section bị nghẽn.

Cần phân biệt:
- Chờ semaphore do giới hạn downstream có chủ đích.
- Chờ lock do contention ngoài dự kiến.
- Lock bị giữ quá lâu bởi I/O hoặc công việc nặng.
- Deadlock hoặc chu trình chờ.

Nếu dùng semaphore để giới hạn số request tới dependency, hãy theo dõi số permit đang dùng, số task chờ và thời gian chờ permit.

### 5.3. Nhiều virtual threads đã submit nhưng chưa bắt đầu

Nếu thời gian từ submit tới start tăng, scheduler hoặc carrier có thể không đáp ứng đủ workload. Nguyên nhân có thể là:
- Carrier đang bận CPU-bound tasks.
- Nhiều virtual threads bị pin.
- CPU quota bị throttling.
- Task thực hiện blocking native call.
- Workload tạo burst lớn vượt capacity downstream hoặc application.

Dùng JFR event và application metrics để phân biệt scheduler delay với queue delay do chính ứng dụng.

## 6. JFR events dành cho virtual threads

JFR cung cấp các event để quan sát vòng đời và pinning của virtual threads. Trên JDK hỗ trợ virtual threads final, các event quan trọng thường gồm:

| Event | Ý nghĩa |
|---|---|
| jdk.VirtualThreadStart | Virtual thread bắt đầu chạy |
| jdk.VirtualThreadEnd | Virtual thread kết thúc |
| jdk.VirtualThreadPinned | Virtual thread bị pin vào carrier trong một khoảng thời gian |
| jdk.VirtualThreadSubmitFailed | Scheduler không thể submit virtual thread theo điều kiện runtime |

Event availability, field và default settings phụ thuộc JDK. Kiểm tra metadata của chính recording:

~~~shell
jfr metadata recording.jfr
~~~

Không giả định mọi event đều bật trong profile mặc định. Có thể cần bật tường minh trong JFC hoặc qua Recording API.

### 6.1. VirtualThreadStart và VirtualThreadEnd

Hai event này giúp quan sát số lượng virtual threads được tạo và kết thúc theo thời gian. Chúng hữu ích khi:
- Xác định task tạo thread quá nhiều.
- Kiểm tra workload có tăng đột biến.
- So sánh task creation với completion.
- Phát hiện task bị treo hoặc chưa kết thúc theo dự kiến.

Event lifecycle có thể tạo dữ liệu lớn nếu ứng dụng tạo hàng triệu virtual threads. Chỉ bật trong khoảng điều tra cần thiết, dùng recording có thời hạn và đánh giá overhead.

### 6.2. VirtualThreadPinned

VirtualThreadPinned được phát khi virtual thread bị pin vào carrier trong lúc có một tình huống blocking cần được ghi nhận. Event có thể có threshold; các khoảng pin ngắn hơn threshold có thể không xuất hiện trong recording.

Pinning đáng quan tâm vì carrier bị giữ lại và không thể chạy virtual thread khác trong khoảng đó. Nếu nhiều carrier cùng bị pin, scheduler có thể thiếu carrier khả dụng dù số virtual threads rất lớn.

Đọc event cùng stack trace để xác định nguyên nhân. Trên JDK 21–23, kiểm tra synchronized block/method và native calls. Trên JDK 24+, monitor pinning do synchronized đã được cải thiện theo JEP 491; native/foreign calls vẫn cần được xem xét.

### 6.3. VirtualThreadSubmitFailed

Event này hữu ích khi scheduler không thể nhận một virtual thread để thực thi. Nếu xuất hiện, hãy xem:
- Thời điểm và tần suất.
- Scheduler configuration.
- Carrier availability.
- CPU saturation/throttling.
- Số task được tạo đồng thời.
- Native blocking hoặc pinning.

Không dùng một event đơn lẻ để kết luận scheduler bug. Kiểm tra JDK build, recording metadata và tình trạng tài nguyên của process.

## 7. Bắt đầu JFR recording để theo dõi virtual threads

Dùng jcmd để tạo recording có thời hạn:

~~~shell
jcmd <pid> JFR.start name=virtual-thread-analysis settings=profile duration=120s filename=virtual-thread-analysis.jfr
~~~

Kiểm tra recording đang chạy:

~~~shell
jcmd <pid> JFR.check
~~~

Sau khi recording kết thúc, đọc summary và metadata:

~~~shell
jfr summary virtual-thread-analysis.jfr
jfr metadata virtual-thread-analysis.jfr
~~~

Lọc các event virtual thread:

~~~shell
jfr print --events jdk.VirtualThreadStart,jdk.VirtualThreadEnd,jdk.VirtualThreadPinned,jdk.VirtualThreadSubmitFailed virtual-thread-analysis.jfr
~~~

Tên event phải có trong runtime và recording metadata. Nếu lệnh báo event không tồn tại, kiểm tra JDK version và event list thay vì giả định mọi build đều giống nhau.

### 7.1. Dùng JDK Mission Control

JDK Mission Control (JMC) có thể phân tích:
- Event timeline.
- Virtual thread lifecycle.
- Pinning events và stack trace.
- Execution samples.
- CPU load và thread activity.
- GC, allocation và safepoint.
- Correlation giữa application event và JVM event.

Dùng JMC tương thích với định dạng recording và JDK mục tiêu. Nếu JMC quá cũ, một số event hoặc metadata mới có thể không hiển thị đúng.

### 7.2. Tạo cấu hình recording tập trung

Nếu chỉ cần theo dõi virtual thread, có thể tạo JFC configuration bật đúng event và threshold cần thiết. Kiểm tra tên event trong metadata trước khi chỉnh file cấu hình.

Tránh bật toàn bộ event ở mức verbose trong thời gian dài. Bắt đầu với profile phù hợp, sau đó bật thêm event chuyên biệt cho một khoảng điều tra ngắn.

## 8. Pinning: nguyên nhân và cách xử lý theo JDK

Pinning xảy ra khi virtual thread không thể unmount khỏi carrier trong một khoảng thời gian mà nó đang blocking. Khi đó carrier platform thread bị giữ, làm giảm khả năng scheduler chạy các virtual threads khác.

### 8.1. JDK 21–23: synchronized và native calls

Trên JDK 21–23, một virtual thread có thể bị pin nếu nó block trong synchronized method/block khi đang giữ monitor. Native method cũng có thể giữ virtual thread gắn với carrier.

Ví dụ cần điều tra:

~~~java
synchronized (lock) {
    // Nếu thao tác bên trong block sẽ chờ lâu,
    // virtual thread có thể bị pin trên các JDK 21–23.
    remoteClient.call();
}
~~~

Nếu remoteClient.call() block, monitor vẫn được giữ và carrier có thể không được giải phóng cho virtual thread khác.

Cách xử lý:
- Không giữ monitor trong lúc thực hiện I/O chậm.
- Thu hẹp synchronized region.
- Tách cập nhật trạng thái ngắn khỏi lời gọi downstream.
- Dùng lock phù hợp nếu semantics cho phép.
- Kiểm tra native library và thời gian native call.
- Dùng JFR VirtualThreadPinned để xác nhận stack thực tế.

Không thay mọi synchronized bằng ReentrantLock theo kiểu máy móc. Chỉ thay khi semantics lock, reentrancy, condition và memory visibility phù hợp.

### 8.2. JDK 24+: JEP 491

JEP 491 thay đổi monitor implementation để virtual threads không bị pin chỉ vì đang giữ Java monitor khi blocking trong synchronized code. Điều này loại bỏ một nguồn pinning quan trọng trên JDK 24 trở lên.

Tuy nhiên:
- Native method có thể vẫn giữ carrier.
- Foreign function call có thể có giới hạn tương tự.
- Thư viện native hoặc code blocking không được JVM hỗ trợ có thể cần điều tra riêng.
- CPU-bound code vẫn chiếm carrier khi đang chạy.
- Lock contention vẫn có thể làm task chờ, dù không còn cùng vấn đề pinning do monitor.

Không coi JDK 24 là lý do để bỏ JFR pinning monitoring. Hãy đo trên đúng JDK/vendor và xác định stack thực tế.

### 8.3. Pinning khác với lock contention

Lock contention là nhiều thread tranh cùng lock. Pinning là virtual thread không thể unmount khỏi carrier trong tình huống blocking.

Một virtual thread có thể chờ lock và được park/unmount mà không giữ carrier. Ngược lại, một native call có thể pin carrier mà không có monitor contention. Cần đọc stack và event thay vì coi hai khái niệm là một.

## 9. Theo dõi scheduler và carrier capacity

Virtual thread scheduler thường dùng một ForkJoinPool riêng để lập lịch virtual threads trên carrier platform threads. Parallelism mặc định gắn với số processor khả dụng mà JVM nhìn thấy; cấu hình có thể thay đổi bằng system properties.

Các property thường gặp trên HotSpot gồm:

- jdk.virtualThreadScheduler.parallelism
- jdk.virtualThreadScheduler.maxPoolSize

Có thể xem system properties của process:

~~~shell
jcmd <pid> VM.system_properties
~~~

Không thay đổi scheduler property chỉ dựa vào số virtual threads. Cần đo CPU, carrier availability, pinning, task start delay và workload. Đây là implementation configuration; kiểm tra tài liệu của đúng JDK/vendor trước khi dùng trong production.

### 9.1. Scheduler parallelism không phải giới hạn số virtual threads

Parallelism điều khiển số carrier có thể thực thi tác vụ đồng thời theo scheduler. Nó không đặt giới hạn tổng số virtual threads được tạo.

Nếu ứng dụng tạo quá nhiều task, cần giới hạn ở tầng nghiệp vụ:
- Semaphore cho downstream có capacity hữu hạn.
- Bounded queue hoặc admission control.
- Rate limiting.
- Timeout và cancellation.
- Giới hạn batch size và payload.
- Backpressure khi downstream chậm.

Virtual threads giảm chi phí của nhiều task đang chờ, nhưng không làm database, connection pool hoặc API downstream có thêm capacity.

### 9.2. Dấu hiệu scheduler hoặc carrier pressure

Quan sát các dấu hiệu kết hợp:
- Task submit-to-start latency tăng.
- CPU gần saturation hoặc container bị throttling.
- Nhiều carrier đang bận CPU-bound work.
- JFR có VirtualThreadPinned events.
- VirtualThreadSubmitFailed xuất hiện.
- Throughput không tăng dù số virtual threads tăng.
- Request timeout hoặc queue backlog tăng.

Không dùng thread count làm tín hiệu duy nhất. Scheduler pressure có thể xuất hiện khi số carrier cố định nhưng task start delay tăng mạnh.

## 10. Theo dõi ứng dụng bằng metrics

JVM tooling cung cấp góc nhìn runtime; application metrics cho biết workload có ý nghĩa nghiệp vụ.

Các metrics nên cân nhắc:
- Virtual tasks active.
- Virtual tasks submitted/completed/failed.
- Task start delay.
- Queue wait duration.
- Task duration.
- I/O wait duration nếu có thể đo.
- Số request đang chờ từng dependency.
- Semaphore permits đang dùng và số waiter.
- Timeout/cancellation rate.
- Retry rate.
- Throughput và p95/p99/p999 latency.

### 10.1. Đo số task trong application scope

Nếu ứng dụng dùng ExecutorService per-task, có thể bọc task để tăng/giảm counter:

~~~java
final LongAdder activeTasks = new LongAdder();

void submitTask(ExecutorService executor, Runnable task) {
    executor.submit(() -> {
        activeTasks.increment();
        try {
            task.run();
        } finally {
            activeTasks.decrement();
        }
    });
}
~~~

Đây là ví dụ minh họa; trong triển khai thật, cần phân biệt task được submit, bắt đầu, hoàn tất, bị hủy trước khi chạy và bị reject. Nếu executor được chia sẻ, metric nên có tag bounded theo service hoặc workload, không gắn request ID làm label.

### 10.2. Dùng isVirtual() trong instrumentation

JDK 21 cung cấp Thread.isVirtual():

~~~java
Thread current = Thread.currentThread();

if (current.isVirtual()) {
    // Ghi nhận task đang chạy trên virtual thread.
}
~~~

Đây là cách phân loại thread tại điểm code đang chạy. Không cần dùng tên thread để suy ra nó là virtual hay platform thread vì tên có thể được ứng dụng tùy chỉnh.

## 11. Kết hợp CPU profiling với virtual-thread diagnostics

Thread dump cho biết thread đang ở đâu tại thời điểm snapshot; JFR và CPU profiler cho biết hoạt động theo thời gian.

Khi virtual thread nhiều nhưng throughput thấp:
1. Kiểm tra CPU usage của process/container.
2. Lấy JFR recording có execution samples.
3. Xem stack tiêu thụ CPU.
4. Đối chiếu carrier threads và task start delay.
5. Kiểm tra pinned events và native calls.
6. Kiểm tra downstream wait và connection pool.

Nếu CPU cao và nhiều stack nằm trong tính toán, vấn đề có thể là CPU-bound workload. Nếu CPU thấp nhưng task wait lâu, điều tra I/O, lock, queue hoặc downstream.

### 11.1. Không đồng nhất RUNNABLE với CPU usage

RUNNABLE là trạng thái Java thread, không phải phép đo CPU time. Một thread có thể ở RUNNABLE trong lúc thực thi native code hoặc chờ một số hoạt động runtime. Để biết code nào thực sự tiêu thụ CPU, dùng JFR execution samples, profiler tương thích virtual threads và OS metrics.

### 11.2. Kiểm tra profiler tương thích

Profiler bên thứ ba có thể có mức hỗ trợ virtual threads khác nhau theo version. Trước khi dùng trong production:
- Kiểm tra tài liệu version profiler.
- Xác nhận cách profiler biểu diễn virtual thread và carrier.
- Thử với workload có nhiều virtual threads.
- Kiểm tra overhead và khả năng ghi stack khi thread unmount.
- Đối chiếu kết quả với JFR và thread dump của JDK.

Không giả định một profiler được xây dựng trước JDK 21 sẽ tự động hiển thị đúng logical virtual-thread stacks.

## 12. Ví dụ điều tra

### 12.1. Hàng nghìn virtual threads chờ database

Triệu chứng:
- Virtual-thread dump có nhiều stack tại JDBC call hoặc connection acquisition.
- CPU thấp.
- Request latency tăng.
- Connection pool pending count tăng.

Giả thuyết ưu tiên là database/connection pool bottleneck, không phải thiếu carrier threads.

Điều tra:
1. Xem pool active/idle/pending.
2. Đo thời gian lấy connection.
3. Kiểm tra query duration và database saturation.
4. Kiểm tra timeout và transaction lifetime.
5. Giới hạn concurrency tới database bằng pool/semaphore.
6. Dùng backpressure để không tạo backlog không giới hạn.

### 12.2. Carrier pressure do native call

Triệu chứng:
- JFR có VirtualThreadPinned.
- Stack trace đi vào native library.
- Carrier availability giảm.
- Task start delay tăng.

Điều tra:
1. Xác định native function và thời gian thực thi.
2. Kiểm tra native call có block trên I/O hoặc lock không.
3. Tìm API non-blocking hoặc async nếu có.
4. Cô lập native workload trong một executor/platform-thread pool có giới hạn nếu phù hợp.
5. Đo lại pinning và task start delay.

Không dùng một pool không giới hạn để chứa native calls; mục tiêu là cô lập và đặt capacity rõ ràng.

### 12.3. Nhiều virtual threads RUNNABLE và CPU cao

Triệu chứng:
- CPU process/container gần 100% quota.
- JFR execution samples tập trung ở một số method tính toán.
- Ít pinned events.
- Task latency tăng khi concurrency tăng.

Đây có thể là CPU saturation. Tối ưu thuật toán, giảm concurrency CPU-bound hoặc phân bổ CPU quota phù hợp. Thêm virtual threads không làm tăng CPU capacity.

### 12.4. ThreadMXBean báo ít thread nhưng ứng dụng có rất nhiều task

Triệu chứng:
- JMX ThreadCount chỉ vài chục.
- Application metric cho thấy hàng chục nghìn task đồng thời.
- jstack chỉ thấy platform threads.

Đây có thể là hành vi bình thường khi dùng virtual threads. Dùng jcmd Thread.dump_to_file và JFR events để quan sát logical threads. Không xem ThreadMXBean count là tổng virtual threads.

## 13. Quy trình theo dõi theo phiên bản JDK

1. **Xác định runtime:** lấy java -version, VM.version, vendor, build và OS.
2. **Xác nhận API:** nếu dùng JDK 21+, virtual threads là API final; JDK 19/20 dùng preview và có tooling khác biệt.
3. **Lấy baseline platform threads:** dùng ThreadMXBean và jcmd Thread.print để kiểm tra carrier/system threads.
4. **Lấy virtual-thread dump:** trên JDK 21+, dùng jcmd Thread.dump_to_file với JSON hoặc plain.
5. **Bắt JFR:** bật virtual thread lifecycle/pinning events và execution samples cần thiết.
6. **Kiểm tra event metadata:** dùng jfr metadata để xác nhận event và field có trong runtime.
7. **Đọc dump:** nhóm theo state, stack, task type và dependency.
8. **Đọc pinning:** xác định stack và phân biệt monitor pinning trên JDK 21–23 với native/foreign call trên JDK 24+.
9. **Đo scheduler pressure:** task start delay, CPU, throttling, carrier activity và submit failures.
10. **Ghép application metrics:** queue wait, downstream pool, request latency, timeout và throughput.
11. **Tái hiện có kiểm soát:** giữ cùng workload, concurrency, JDK và CPU quota.
12. **Thay đổi một yếu tố:** native boundary, lock scope, concurrency limit, timeout hoặc scheduler setting.
13. **Đo lại:** JFR, thread dump, CPU và tail latency.
14. **Lưu artifact:** recording, dump và runtime flags theo retention/security policy.

## 14. Bảo mật và chi phí khi thu thập

Thread dump và JFR recording có thể chứa:
- Tên class, package và method nội bộ.
- URL hoặc endpoint.
- Thread name do ứng dụng đặt.
- Stack trace có thể chứa thông tin nghiệp vụ.
- Event fields do ứng dụng tự ghi.
- Correlation identifiers.

Không ghi password, access token, cookie, raw request body hoặc dữ liệu định danh không cần thiết. Giới hạn quyền truy cập, thời gian lưu và nơi upload file.

Thu thập có thể có overhead:
- Thread dump lớn cần thời gian ghi và phân tích.
- JFR event lifecycle tần suất cao làm recording lớn.
- Stack trace tăng chi phí và dung lượng.
- Profiler sampling có overhead tùy cấu hình.

Bắt đầu với recording ngắn, settings có chọn lọc và một thread dump đúng thời điểm. Chỉ mở rộng khi bằng chứng ban đầu chưa đủ.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Mỗi virtual thread có một OS thread | Virtual threads được lập lịch trên carrier platform threads |
| ThreadMXBean count là tổng thread trong ứng dụng | ThreadMXBean chủ yếu phản ánh platform threads, không phải toàn bộ virtual threads |
| jstack hiển thị mọi virtual thread | Dùng Thread.dump_to_file trên JDK 21+ để có dump hỗ trợ virtual threads |
| Nhiều virtual threads nghĩa là scheduler cần nhiều carrier hơn | Số virtual threads có thể rất lớn; cần đo task start delay và carrier pressure |
| RUNNABLE luôn có nghĩa đang dùng CPU | Phải đối chiếu CPU profiling và OS metrics |
| WAITING virtual thread là bị treo | Nhiều task I/O-bound chờ là bình thường; cần kiểm tra duration và dependency |
| Pinning giống lock contention | Pinning giữ carrier; lock contention là tranh chấp lock |
| JDK 24 loại bỏ mọi pinning | JEP 491 xử lý monitor pinning; native/foreign calls vẫn cần điều tra |
| Tăng scheduler parallelism luôn giải quyết vấn đề | CPU quota và downstream capacity vẫn hữu hạn |
| Virtual threads tăng CPU parallelism | Chúng cải thiện scalability cho task chờ, không tạo thêm CPU core |
| JFR mặc định ghi mọi virtual-thread event | Kiểm tra recording settings và metadata; có thể cần bật event tường minh |
| Thread dump thay thế JFR | Dump là snapshot; JFR cung cấp timeline và event theo thời gian |
| Có thể tạo dump không giới hạn | Dump có thể rất lớn và chứa dữ liệu nội bộ; thu thập có kiểm soát |

## 16. Ghi nhớ

- Virtual thread là thread logic của Java; carrier là platform thread thực thi nó.
- Một virtual thread không gắn cố định với một OS thread trong suốt vòng đời.
- JDK 21 hoàn tất virtual threads và cung cấp jcmd Thread.dump_to_file để tạo dump hỗ trợ virtual threads.
- jstack, Thread.print và ThreadMXBean truyền thống không phải công cụ đầy đủ để liệt kê virtual threads.
- JSON dump phù hợp xử lý tự động; plain dump dễ đọc trực tiếp nhưng cả hai có thể rất lớn.
- JFR có các event virtual thread lifecycle, pinning và submit failure; xác minh event metadata của đúng JDK.
- JDK 21–23 có thể pin khi blocking trong synchronized code; JDK 24 cải thiện điều này theo JEP 491.
- Native/foreign calls vẫn có thể giữ carrier; dùng JFR VirtualThreadPinned và stack trace để xác định.
- Pinning khác lock contention; WAITING virtual thread không tự động là lỗi.
- Scheduler parallelism không phải giới hạn số virtual threads; đặt backpressure theo capacity của dependency.
- Thread count thấp trong JMX không chứng minh ít virtual threads.
- Ghép thread dump, JFR, CPU, task start delay, queue wait và downstream metrics để xác định bottleneck.
- Thu thập recording/dump có kiểm soát vì file có thể lớn và chứa thông tin nhạy cảm.

Khi theo dõi virtual threads, hãy dùng công cụ hiểu được logical threads của JDK đang chạy. Thread dump mới cho biết các task và stack tại một thời điểm; JFR cho biết lifecycle, pinning và runtime activity theo thời gian; metrics ứng dụng cho biết queue và dependency đang chịu áp lực ra sao. Kết hợp ba góc nhìn này giúp phân biệt chờ I/O bình thường, pinning, scheduler pressure và CPU saturation.

## Tài liệu tham khảo

- JEP 444 — Virtual Threads: https://openjdk.org/jeps/444
- JEP 491 — Synchronize Virtual Threads without Pinning: https://openjdk.org/jeps/491
- Java Thread API: https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/Thread.html
- jcmd command reference: https://docs.oracle.com/en/java/javase/24/docs/specs/man/jcmd.html
- Java Flight Recorder API: https://docs.oracle.com/en/java/javase/24/docs/api/jdk.jfr/jdk/jfr/package-summary.html
- JDK Mission Control: https://www.oracle.com/java/technologies/jdk-mission-control.html

