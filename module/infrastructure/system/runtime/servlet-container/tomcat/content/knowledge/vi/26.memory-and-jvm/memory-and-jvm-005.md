# Thread dump để phát hiện chờ, khóa và cạn luồng

## 1. Mục tiêu và bối cảnh

Khi một ứng dụng Java chạy trong Apache Tomcat bắt đầu trả HTTP 503, timeout hoặc phản hồi chậm, vấn đề không nhất thiết là thiếu CPU hay heap. Một nhóm thread có thể bị chặn bởi lock; thread khác chờ JDBC connection pool, socket I/O hoặc kết quả của một tác vụ cùng Executor; toàn bộ request-processing workers có thể bị chiếm dụng dù JVM chưa dùng hết bộ nhớ.

**Thread dump** là ảnh chụp trạng thái các Java thread vào một thời điểm: tên thread, stack trace, trạng thái, các monitor đang sở hữu hoặc đang đợi, và một số thông tin runtime khác tùy JDK/công cụ. Nó giúp trả lời: “Thread này đang làm gì?”, “Nó đang đợi ai hoặc đợi tài nguyên nào?” và “Tại sao không còn thread rảnh phục vụ request?”.

Trong học phần **Bộ nhớ và JVM** của Apache Tomcat, bài này tập trung vào chẩn đoán **chờ, khóa và cạn luồng**, liên hệ cụ thể đến Connector, Servlet, JDBC, HTTP client, shared Executor và các tác vụ nền. Nội dung phù hợp cho Tomcat 10.1 và JDK 17/21; một số tính năng virtual threads chỉ có trên Java 21 trở lên.

Sau bài học, người đọc có thể:

- Phân biệt thread dump với heap dump, CPU profile, JFR recording và GC log.
- Lấy thread dump đúng JVM bằng jcmd, jstack hoặc tín hiệu hệ điều hành, có kiểm soát tác động trên production.
- Đọc các trạng thái RUNNABLE, BLOCKED, WAITING và TIMED_WAITING theo ngữ cảnh stack trace.
- Nhận diện Java monitor, ReentrantLock, Condition, CountDownLatch, CompletableFuture và các cơ chế đồng bộ khác.
- Phân biệt deadlock thật với lock contention, pool starvation, starvation do phụ thuộc tác vụ và chờ I/O bình thường.
- Liên hệ số Tomcat request workers với maxThreads, shared Executor, maxConnections và acceptCount.
- Tìm dấu hiệu JDBC connection pool exhaustion, HTTP downstream timeout và request thread bị giữ quá lâu.
- So sánh nhiều thread dumps theo thời gian thay vì chẩn đoán từ một snapshot duy nhất.
- Hiểu giới hạn của ThreadMXBean với virtual threads và cách dùng JDK 21 thread dump riêng.
- Kết hợp thread dump với JMX, access logs, CPU, GC/JFR và distributed traces.
- Xây runbook, chiến lược lấy mẫu, bảo vệ thông tin nhạy cảm và checklist khôi phục dịch vụ.

**Nguyên tắc:** thread dump cho biết trạng thái lúc lấy mẫu, không tự kết luận được nguyên nhân gốc. Tình trạng WAITING có thể hoàn toàn bình thường; cạn worker có thể xuất phát từ backend chậm chứ không phải cấu hình maxThreads quá nhỏ.

## 2. Thread dump nằm ở đâu trong chuỗi xử lý Tomcat?

~~~mermaid
flowchart LR
    C["Browser / API client"]
    P["Proxy / Load balancer"]
    N["Tomcat NIO Connector: acceptor / poller"]
    E["Request-processing Executor"]
    S["Servlet / Filter / business code"]
    J["JDBC pool / database"]
    H["HTTP client / downstream"]
    C --> P --> N --> E --> S
    S --> J
    S --> H
~~~

Trong trường hợp Connector NIO thông thường:

- **Acceptor** nhận kết nối TCP theo cấu hình Connector.
- **Poller** quan sát các socket/event sẵn sàng; chúng thường dùng ít thread hơn số kết nối.
- **Request-processing workers** chạy logic request/Filter/Servlet, có thể chờ JDBC, HTTP client, lock hoặc future.
- **Async Servlet** có thể giải phóng request worker trong lúc xử lý chưa hoàn tất, nhưng các tác vụ ở executor bên ngoài vẫn tiêu thụ thread/tài nguyên.
- **JDBC pool**, HTTP client connection pool và những executor của framework là các giới hạn **khác** với Tomcat Connector pool.

Một kết nối HTTP keep-alive không tương ứng liên tục với một Tomcat worker đang bận. Tomcat NIO có thể quản lý nhiều socket chờ request mà không giữ một platform thread cho từng socket.

### 2.1. Không nhầm bốn loại cạn tài nguyên

| Hiện tượng | Triệu chứng thường gặp | Dấu vết cần xem |
|---|---|---|
| Hết Tomcat request workers | currentThreadsBusy gần maxThreads, request queue tăng, latency cao | Thread dump workers và JMX ThreadPool |
| Hết JDBC connections | Nhiều request workers chờ getConnection | DataSource stack và pool active/idle/waiters |
| Hết HTTP client connections | Workers chờ acquire connection hoặc remote response | HTTP client pool metrics và stack |
| Hết CPU/native threads | RUNNABLE loop/CPU cao hoặc không thể tạo native thread | Per-thread CPU, OS limits, JVM logs |

Một hệ thống có thể rơi vào **nhiều loại cùng lúc**. Chẳng hạn JDBC pool chỉ có 20 connections, 200 Tomcat workers cùng chờ pool; tăng Tomcat maxThreads lên 500 không tăng năng lực DB và có thể làm sự cố tệ hơn.

### 2.2. Những gì dump có và không có

Thông thường dump giúp nhìn thấy:

- Thread name, Java thread ID; đôi khi có native thread ID và OS thread ID.
- Java stack frames, lock owner/monitor information.
- Thread state tại thời điểm chụp.
- Tên package chỉ ra đang ở Tomcat, application, JDBC driver, HTTP client hay thư viện đồng bộ.
- Một số thread statistics và deadlock report tùy phương pháp chụp.

Dump **không trực tiếp** cho biết:

- Toàn bộ HTTP request URL, username, trace ID hay SQL bind parameters của mỗi worker.
- Thời gian thread đã chờ tại stack frame hiện tại một cách chính xác nếu không có dữ liệu bổ sung.
- Tổng hàng đợi request trong kernel/backlog hoặc trạng thái socket đầy đủ.
- Query plan và lock của database server.
- Tất cả platform/virtual threads trong mọi định dạng dump như nhau.

Để có đủ dữ kiện, cần chụp nhiều lần và liên kết với metrics/logs/cấu hình đúng thời điểm.

## 3. Mô hình thread của Tomcat và giới hạn thực sự

Tomcat HTTP Connector thường có thuộc tính:

~~~xml
<Connector port="8080"
           protocol="HTTP/1.1"
           maxThreads="200"
           maxConnections="8192"
           acceptCount="100" />
~~~

Đây là cấu hình minh họa cho HTTP NIO, không phải khuyến nghị dùng nguyên các số trên ở production. Trong Tomcat 10.1, maxThreads mặc định của internal thread pool là 200; khi Connector dùng shared Executor, maxThreads ở Connector không còn là giới hạn có hiệu lực.

### 3.1. maxThreads, maxConnections và acceptCount

| Tham số | Giới hạn | Không phải |
|---|---|---|
| maxThreads | Số request-processing threads tối đa do **Connector internal pool** tạo | Số TCP connections tối đa |
| maxConnections | Số kết nối Connector có thể accept/process ở một thời điểm theo NIO/NIO2 | Số business tasks tối đa toàn JVM |
| acceptCount | Kích thước backlog do OS quản lý khi maxConnections đầy, có thể bị OS điều chỉnh | Số threads dự trữ của Tomcat |
| minSpareThreads | Số worker tối thiểu để sẵn sàng trong internal pool | Số worker có request chạy |
| maxQueueSize | Giới hạn task queue trong những cấu hình Executor/Connector áp dụng | Số socket keep-alive |

Số worker bận cao có thể làm request chờ, nhưng việc một client bị timeout còn chịu tác động của proxy, connect timeout, backlog, downstream timeout và cách ứng dụng xử lý async.

### 3.2. Shared Executor thay đổi chỗ cần quan sát

Ví dụ:

~~~xml
<Service name="Catalina">
    <Executor name="sharedWorkers"
              namePrefix="tomcat-shared-"
              maxThreads="240"
              minSpareThreads="24" />

    <Connector port="8080"
               protocol="HTTP/1.1"
               executor="sharedWorkers" />
</Service>
~~~

Executor cần được khai báo trước Connector tham chiếu tới nó. Trong mô hình shared Executor, Tomcat có thể dùng cùng pool cho nhiều Connector. maxThreads ở Connector bị bỏ qua, và JMX có thể báo giá trị Connector maxThreads là -1 để cho biết tham số ấy không có hiệu lực.

**Khi đọc dump:** worker names có thể mang prefix tomcat-shared- thay vì http-nio-8080-exec-. Nếu chỉ tìm chuỗi http-nio sẽ bỏ sót các request thật. Luôn đối chiếu server.xml và các MBean Executor/ThreadPool có hiệu lực.

### 3.3. Thread name chỉ là manh mối

Các tên thường thấy:

~~~text
http-nio-8080-Acceptor
http-nio-8080-Poller
http-nio-8080-exec-17
https-jsse-nio-8443-exec-4
tomcat-shared-23
Catalina-utility-1
pool-3-thread-2
HikariPool-1 housekeeper
~~~

Tên cụ thể thay đổi theo Tomcat release, Connector, Executor và framework. Một thread tên pool-3-thread-2 có thể phục vụ ứng dụng, scheduler hoặc thư viện bất kỳ. Chẩn đoán phải dựa trên stack và nguồn tạo thread, không chỉ prefix.

### 3.4. Tomcat virtual threads

Tomcat 10.1 hỗ trợ StandardVirtualThreadExecutor khi dùng Java 21 trở lên:

~~~xml
<Service name="Catalina">
    <Executor name="virtualWorkers"
              className="org.apache.catalina.core.StandardVirtualThreadExecutor"
              namePrefix="tomcat-virt-" />
    <Connector port="8080"
               protocol="HTTP/1.1"
               executor="virtualWorkers" />
</Service>
~~~

VirtualThreadExecutor tạo virtual thread cho mỗi task thay vì dùng bounded pool platform threads như StandardThreadExecutor. Vì vậy cách diễn giải “200 busy threads trên 200 maxThreads” không thể áp dụng máy móc. Resource bottleneck vẫn có thể là DB pool, HTTP downstream, memory, CPU hoặc số concurrent tasks.

Các virtual threads không tự làm query SQL nhanh hơn; chúng chủ yếu giúp mở rộng concurrency khi I/O có thể block mà không giữ carrier thread. Chi tiết cách dump virtual threads nằm ở mục riêng bên dưới.

## 4. Các trạng thái Java Thread.State

Mỗi platform thread có thể xuất hiện trong những trạng thái tiêu chuẩn:

| State | Nghĩa chính | Tình huống minh họa | Cần cảnh giác |
|---|---|---|---|
| NEW | Thread object chưa được start | Thread chưa chạy | Không điển hình trong dump live threads |
| RUNNABLE | JVM coi thread có thể chạy hoặc đang thực hiện native/I/O | Đang tính toán hoặc ở socketRead | **Không** mặc định là đang tiêu thụ CPU |
| BLOCKED | Chờ vào monitor lock (synchronized) | Đợi một thread khác nhả monitor | Tìm waiting to lock và locked ở owner |
| WAITING | Chờ không có thời hạn Java-level | Object.wait, LockSupport.park, Future.get | Có thể bình thường hoặc bị treo |
| TIMED_WAITING | Chờ với timeout Java-level | Thread.sleep, timed park/wait | Có thể là scheduler bình thường |
| TERMINATED | Thread đã kết thúc | Worker đã xong | Thường không nằm trong dump live threads |

### 4.1. RUNNABLE không chắc đang dùng CPU

Trong dump HotSpot truyền thống:

~~~text
"http-nio-8080-exec-12" ... 
   java.lang.Thread.State: RUNNABLE
    at sun.nio.ch.SocketDispatcher.read0(Native Method)
    at sun.nio.ch.SocketDispatcher.read(...)
    ...
~~~

Nó có thể đang chờ I/O ở native call dù nhãn RUNNABLE. Để xác nhận CPU hotspot, phải so **CPU time theo thread**, OS top -H/pidstat hoặc dùng JFR/CPU profiler. Không tăng CPU limit hay kill thread chỉ vì thấy RUNNABLE.

### 4.2. WAITING không chắc bị deadlock

~~~text
"http-nio-8080-exec-3" ...
   java.lang.Thread.State: WAITING (parking)
    at jdk.internal.misc.Unsafe.park(Native Method)
    at java.util.concurrent.locks.LockSupport.park(...)
    at java.util.concurrent.locks.AbstractQueuedSynchronizer$ConditionObject.await(...)
    ...
~~~

Đây có thể là worker rảnh đang chờ task từ queue — bình thường. Nếu stack sâu hơn có JDBC pool borrow và nhiều request threads cùng đợi, WAITING lại là một triệu chứng đáng điều tra.

### 4.3. BLOCKED chỉ mô tả monitor contention

Một thread chờ synchronized monitor thường hiện BLOCKED. Nhưng ReentrantLock, Semaphore, Condition, CountDownLatch hoặc CompletableFuture có thể xuất hiện là WAITING/TIMED_WAITING (parking). Không giới hạn điều tra lock contention vào những thread có trạng thái BLOCKED.

### 4.4. Một snapshot không cho biết độ dài chờ

Một thread thấy WAITING lúc 10:00:01 có thể đang chờ mới 1 ms hoặc đã chờ từ 09:50. Lấy nhiều dump với timestamp và so cùng thread ID, stack fingerprint để xác định thread có bị giữ lâu.

## 5. Thu thập dump an toàn trên production

Trước khi chụp, phải xác nhận **đúng PID của Tomcat**, người có quyền và nơi chứa output. Thread dump có thể chứa tên class/phương thức, đường dẫn file, hostnames, exception text và một số thông tin cấu hình nhạy cảm. Coi dump là dữ liệu nội bộ cần bảo vệ.

### 5.1. Bước xác định JVM đích

Trên Linux, ví dụ:

~~~sh
jcmd -l
ps -eo pid,user,etime,command | grep '[o]rg.apache.catalina.startup.Bootstrap'
~~~

Một số Tomcat chạy bằng Java command khác, systemd wrapper hoặc trong container; không dựa duy nhất vào grep tên Bootstrap. Đối chiếu PID với CATALINA_BASE, service manager/container ID, start time và port/listener.

Nếu máy chạy nhiều JVM (Tomcat khác instance, build tool hoặc monitoring agent), không chạy diagnostic command với PID chưa được xác nhận.

### 5.2. Dùng jcmd Thread.print

JDK 17/21 HotSpot thường hỗ trợ:

~~~sh
jcmd 12345 Thread.print -l > /var/secure-diagnostics/tomcat-12345-01.txt
~~~

Trong đó 12345 chỉ là PID ví dụ; -l yêu cầu in thêm thông tin java.util.concurrent locks (ownable synchronizers) khi runtime hỗ trợ. Tùy bản JDK, Thread.print còn có tùy chọn -e để in extended information.

Trước khi chạy trong môi trường lạ:

~~~sh
jcmd 12345 help Thread.print
~~~

**Tác động:** Oracle mô tả Thread.print có impact mức trung bình và phụ thuộc số thread. Không chụp hàng trăm dump dồn dập trên JVM đang quá tải; đặt khoảng cách phù hợp và cân nhắc I/O ghi file.

### 5.3. Dùng jstack khi phù hợp

~~~sh
jstack -l 12345 > /var/secure-diagnostics/tomcat-12345-jstack.txt
~~~

jstack có thể cung cấp stack và concurrent locks, nhưng Oracle đánh dấu công cụ này experimental/unsupported, khuyến nghị jcmd cho chẩn đoán JVM hiện đại. Cả hai thường cần cùng user/permission phù hợp với tiến trình JVM.

Nếu jcmd/jstack attach bị từ chối, đừng thử chạy bằng tài khoản khác không được phép hoặc cài agent không rõ nguồn. Kiểm tra quyền effective user, attach policy, PID namespace, OS security settings và quy trình SRE.

### 5.4. Thu 3 bản dump cách nhau một khoảng

Trong sự cố live có thể dùng một chuỗi nhỏ như:

~~~sh
jcmd 12345 Thread.print -l > /var/secure-diagnostics/dump-01.txt
sleep 10
jcmd 12345 Thread.print -l > /var/secure-diagnostics/dump-02.txt
sleep 10
jcmd 12345 Thread.print -l > /var/secure-diagnostics/dump-03.txt
~~~

10 giây là khoảng cách **minh họa**, không phải tiêu chuẩn bắt buộc. Với sự cố thay đổi nhanh, khoảng cách ngắn hơn có thể hữu ích; với job chạy dài, có thể cần khoảng cách xa hơn. Đánh giá chi phí và thời gian trước khi thu nhiều lần.

Nếu dịch vụ có PII/secret trong thread names hoặc stack data, hạn chế quyền file và áp dụng quy trình che thông tin khi chia sẻ. Không để các dump trong webapps, web root hay thư mục mà người dùng HTTP có thể tải về.

### 5.5. Định dạng và nơi lưu dump

File naming nên thể hiện instance, PID, timestamp và thứ tự:

~~~text
tomcat-orders-prod-node03-pid12345-20261128T100000Z-01.txt
tomcat-orders-prod-node03-pid12345-20261128T100010Z-02.txt
tomcat-orders-prod-node03-pid12345-20261128T100020Z-03.txt
~~~

Nên lưu kèm incident record có:

- Host/container/pod identity và JVM PID.
- Timestamp UTC khi lấy dump và timezone của OS.
- Tomcat/JDK version, môi trường staging/production.
- Tình trạng request rate, 5xx, p95/p99 và CPU tại cùng thời điểm.
- Cấu hình Connector hoặc Executor có hiệu lực.
- Công cụ và command dùng để lấy dump.

Tạo thư mục chẩn đoán chỉ tài khoản vận hành đọc, có đủ dung lượng, phân quyền sau khi tạo; không đặt file dump vào /tmp dùng chung nếu chính sách hệ thống không cho phép.

### 5.6. Tín hiệu SIGQUIT trên Linux/Unix

Khi không dùng được attach tool nhưng có quyền gửi tín hiệu tới Java process, HotSpot thường hỗ trợ:

~~~sh
kill -QUIT 12345
~~~

Tín hiệu QUIT (thường gắn với Ctrl+\ trên terminal) yêu cầu JVM in thread dump vào **standard output** hoặc nơi output của service được chuyển tiếp. Đây **không phải** SIGTERM và thông thường **không yêu cầu tắt process**.

Cần xác định stdout đang đi đâu: systemd journal, catalina.out, container logs hay terminal. Với Tomcat chạy bằng service manager, file nhận output có thể rất lớn, bị log rotation hoặc có quyền đọc hạn chế.

**Không dùng kill -9 để lấy dump**: SIGKILL kết thúc process và không cho JVM tạo thread dump kiểu thông thường. Không thử tín hiệu tùy ý trên production mà chưa biết JVM/OS behavior.

### 5.7. Windows service

Trên Windows, Tomcat thường chạy dưới Windows Service wrapper thay vì catalina.bat console. Cách lấy dump an toàn thường là jcmd/jstack từ JDK tương thích:

~~~powershell
jcmd -l
jcmd 12345 Thread.print -l > C:\SecureDiagnostics\tomcat-12345.txt
~~~

Với Windows Service, phải kiểm tra:

- Tiến trình Java thực sự và service account.
- Quyền đọc/attach vào JVM của user vận hành.
- Bitness, phiên bản JDK và quyền filesystem ở thư mục output.
- Có hay không công cụ jcmd trong JRE/runtime image.
- Đường dẫn output có tồn tại và không được public không.

Ctrl+Break có thể tạo dump khi JVM chạy tương tác trong console, nhưng không phải nút chẩn đoán chung cho mọi Windows Service. Không kết luận “không có dump” chỉ vì thử keyboard shortcut trên service chạy nền.

### 5.8. Container và Kubernetes

Trong container, PID của Java process bên trong namespace có thể là 1, trong khi cùng process có PID khác trên host. Lệnh jcmd thường cần chạy **trong cùng PID namespace** hoặc với công cụ được cấp quyền phù hợp để attach tới JVM đích.

Ví dụ nguyên tắc:

~~~sh
# Chạy từ trong container có JDK tools và đúng quyền:
jcmd -l
jcmd 1 Thread.print -l
~~~

Trong Kubernetes, lựa chọn cụ thể phụ thuộc pod security policy, image có JDK tools hay không, quyền exec/debug và namespace sharing. Không giả định PID luôn là 1 ở mọi pod. Kiểm tra PID thực; một image tối giản chỉ có JRE có thể không chứa jcmd.

Nếu xuất dump ra stdout container, nó có thể đi vào log aggregation có retention và quyền xem rộng hơn. Nếu ghi vào file container, cần chuyển file bằng quy trình được phép và xóa sau khi xử lý; không tạo debug HTTP endpoint để trả thread dump cho bất kỳ người dùng.

### 5.9. Khi attach không thành công

Các trường hợp phổ biến:

| Thông báo hoặc dấu hiệu | Nghi vấn |
|---|---|
| Unable to attach to target VM | Khác user, attach bị disable, namespace khác, JVM treo nặng |
| No such process | PID sai, process vừa restart hoặc PID namespace không trùng |
| Command not recognized | Dùng JRE không có jcmd hoặc JVM/JDK khác |
| Permission denied khi ghi file | Thư mục output không phù hợp quyền của shell/service |
| Lệnh trả về chậm hoặc timeout | JVM quá tải, attach mechanism chưa phản hồi |
| Có dump nhưng không có request workers | Sai process, shared Executor tên khác hoặc virtual-thread mode |

Ưu tiên kiểm tra quyền và PID thay vì tăng đặc quyền hệ điều hành không cần thiết. Không dùng công cụ attach không rõ nguồn; các lệnh chẩn đoán có thể làm tăng tải, đặc biệt trên process có số thread rất lớn.

## 6. Cấu trúc một HotSpot thread dump truyền thống

Định dạng phụ thuộc JDK, nhưng một platform thread có thể có dạng:

~~~text
"http-nio-8080-exec-27" #103 daemon prio=5 os_prio=0
   tid=0x00007f... nid=0x2a31 waiting on condition
   java.lang.Thread.State: WAITING (parking)
    at jdk.internal.misc.Unsafe.park(Native Method)
    at java.util.concurrent.locks.LockSupport.park(...)
    at java.util.concurrent.locks.AbstractQueuedSynchronizer$ConditionNode.block(...)
    ...

   Locked ownable synchronizers:
    - None
~~~

Các trường trên là ví dụ được rút gọn, không phải output nguyên văn của một bản JVM cụ thể. Khi đọc:

- **Thread name**: gợi ý pool/component.
- **#103**: Java thread sequence ID hoặc metadata thread tùy format.
- **tid**: JVM internal thread pointer ở một số định dạng.
- **nid**: native OS thread identifier (thường hiển thị dạng hex trên Linux).
- **java.lang.Thread.State**: trạng thái Java-level.
- **at ...**: stack frames, frame gần đỉnh cho biết nơi thực thi/chờ hiện tại.
- **- waiting to lock / - locked / parking to wait for**: manh mối về monitor và synchronizer.
- **Locked ownable synchronizers**: các khóa loại java.util.concurrent mà JVM có thể báo.

### 6.1. Stack đọc từ đỉnh xuống

Ví dụ:

~~~text
java.lang.Thread.State: WAITING (parking)
 at jdk.internal.misc.Unsafe.park(Native Method)
 at java.util.concurrent.locks.LockSupport.park(...)
 at java.util.concurrent.CompletableFuture$Signaller.block(...)
 at java.util.concurrent.CompletableFuture.waitingGet(...)
 at java.util.concurrent.CompletableFuture.join(...)
 at com.example.orders.OrderService.loadPrice(OrderService.java:88)
 at com.example.orders.OrderServlet.doGet(OrderServlet.java:47)
 at jakarta.servlet.http.HttpServlet.service(...)
~~~

Phía dưới cho biết request đi từ Servlet vào OrderService. Phía trên cho biết worker hiện đang chờ CompletableFuture.join, chưa biết vì sao future chưa hoàn tất. Cần tìm thread/task chịu trách nhiệm complete future, tình trạng executor queue và timeout.

Chỉ nhìn dòng đầu Unsafe.park rồi kết luận “Unsafe hỏng” là sai; đó là primitive dùng cho nhiều kiểu chờ hợp lệ.

### 6.2. Java thread ID và OS native thread ID

Khi so dump với top -H, Linux TID có thể xuất hiện dưới dạng **nid hex**. Chẳng hạn nid=0x2a31 tương ứng một native thread ID có giá trị thập phân khác; cần chuyển đổi khi đối chiếu với top/pidstat.

Không trộn java.lang.Thread.getId với native TID. Cần kiểm tra format công cụ và version JDK; virtual threads không có sự tương ứng native OS thread ID cố định như platform threads.

### 6.3. Những thread hệ thống thường không phải root cause

Các tên như Reference Handler, Finalizer (tùy JDK), Signal Dispatcher, Common-Cleaner, Attach Listener, GC Thread, VM Thread hoặc JIT CompilerThread có thể tồn tại bình thường. Không quy tất cả WAITING trong những thread này là hệ thống bị treo.

Tìm các **request workers**, **application-managed executors**, **scheduled workers**, **database/HTTP clients** và **lock owners** liên quan hiện tượng xảy ra tại thời điểm đo.

## 7. Phân biệt lock contention và deadlock

### 7.1. Lock contention

Giả sử nhiều request cần vào một synchronized block:

~~~java
public final class InventoryCache {
    private final Object lock = new Object();

    public void update() {
        synchronized (lock) {
            // Thao tác ngắn với state chung.
        }
    }
}
~~~

Nếu thread A đang giữ lock và thread B phải chờ A nhả, B có thể có state BLOCKED. Đây là **contention**; nếu A nhả sau ít ms, hành vi có thể hoàn toàn chấp nhận được.

Contention trở thành vấn đề khi critical section quá dài hoặc lock bị giữ trong khi gọi database, HTTP, sleep hoặc thao tác blocking khác:

~~~java
synchronized (lock) {
    // Anti-pattern: giữ monitor trong lúc gọi network chậm.
    remotePricingService.call();
}
~~~

Mọi request khác cần cùng monitor sẽ xếp hàng; thread dump có thể hiển thị hàng chục BLOCKED workers, trong khi một owner bị giữ ở socket read.

### 7.2. Deadlock là vòng phụ thuộc

**Deadlock** xuất hiện khi các thread bị chặn vĩnh viễn vì đang chờ những tài nguyên mà chính các thread trong nhóm đang giữ, tạo thành một vòng không thể tự giải quyết (nếu không có timeout, interruption hoặc hành động ngoài).

~~~mermaid
flowchart LR
    A["Thread A giữ Lock X"] -->|"đợi Lock Y"| B["Thread B giữ Lock Y"]
    B -->|"đợi Lock X"| A
~~~

Ví dụ Java minh họa **chỉ để hiểu lỗi, không chạy trên production**:

~~~java
public final class LockOrderAntiPattern {
    private final Object inventoryLock = new Object();
    private final Object orderLock = new Object();

    public void reserve() {
        synchronized (inventoryLock) {
            synchronized (orderLock) {
                // ...
            }
        }
    }

    public void cancel() {
        synchronized (orderLock) {
            synchronized (inventoryLock) {
                // ...
            }
        }
    }
}
~~~

Nếu hai phương thức chạy đồng thời và mỗi thread giữ một lock rồi chờ lock còn lại, có thể deadlock. Ví dụ chưa có code tạo hai thread và cũng không đảm bảo deadlock xảy ra ở mọi lần chạy; nó minh họa lỗi **thứ tự lấy lock không nhất quán**.

### 7.3. Nhận diện owner và waiter trong dump

Một cặp stack rút gọn có thể trông như:

~~~text
"http-nio-8080-exec-11"
   java.lang.Thread.State: BLOCKED (on object monitor)
     at com.example.orders.InventoryService.reserve(...)
     - waiting to lock <0x0000000012345678> (a java.lang.Object)
     - locked <0x0000000087654321> (a java.lang.Object)

"http-nio-8080-exec-12"
   java.lang.Thread.State: BLOCKED (on object monitor)
     at com.example.orders.OrderService.cancel(...)
     - waiting to lock <0x0000000087654321> (a java.lang.Object)
     - locked <0x0000000012345678> (a java.lang.Object)
~~~

Đối chiếu object identity:

- Thread 11 đang giữ Object 87654321 và chờ Object 12345678.
- Thread 12 đang giữ Object 12345678 và chờ Object 87654321.
- Hai cạnh tạo vòng chờ.

Khi dump có đoạn **Found one Java-level deadlock** hoặc thông báo tương đương, đó là bằng chứng mạnh về deadlock trong phạm vi JVM có thể phát hiện. Nhưng không thấy dòng ấy **không đủ** để khẳng định mọi liveness problem đều không phải deadlock.

### 7.4. Phát hiện deadlock bằng ThreadMXBean

java.lang.management.ThreadMXBean cung cấp:

~~~java
long[] ids = ManagementFactory
        .getThreadMXBean()
        .findDeadlockedThreads();
~~~

findDeadlockedThreads có thể phát hiện cycle giữa platform threads chờ object monitors và ownable synchronizers khi JVM hỗ trợ. findMonitorDeadlockedThreads hẹp hơn: chỉ object monitor.

Các API này không phát hiện mọi deadlock dạng application logic, database locks, distributed services, semaphore không có chu kỳ monitor rõ, hoặc cycles có virtual threads theo giới hạn được tài liệu JDK 21 nêu.

### 7.5. Mẫu code đọc owner bằng ThreadInfo

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;

public final class DeadlockInspector {
    public static void main(String[] args) {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();
        long[] deadlocked = bean.findDeadlockedThreads();

        if (deadlocked == null || deadlocked.length == 0) {
            System.out.println("No platform-thread deadlock detected");
            return;
        }

        ThreadInfo[] details =
                bean.getThreadInfo(deadlocked, true, true);
        for (ThreadInfo info : details) {
            if (info != null) {
                System.out.println("Thread: " + info.getThreadName());
                System.out.println("Waiting lock: " + info.getLockName());
                System.out.println("Lock owner: " + info.getLockOwnerName());
                System.out.println(info);
            }
        }
    }
}
~~~

**Quan trọng:** chạy đoạn main này bằng java như một process mới chỉ kiểm tra JVM của process mới. Để kiểm tra Tomcat, phải chạy trong đúng JVM được cấp quyền hoặc gọi Threading MXBean qua JMX connection an toàn. Không thêm một servlet public cho phép bất kỳ client gọi deadlock detection trên JVM production.

### 7.6. Cách sửa deadlock

Biện pháp tùy nghiệp vụ, thường gồm:

1. Áp đặt thứ tự lock toàn cục nhất quán (ví dụ luôn lấy inventoryLock trước orderLock).
2. Rút ngắn critical section, không giữ lock lúc gọi I/O chậm.
3. Dùng concurrent data structures nếu có thiết kế phù hợp.
4. Dùng tryLock với timeout khi cần, nhưng phải xử lý thất bại/rollback trạng thái đúng.
5. Tách resource ownership và tránh callback hai chiều dưới cùng lock.
6. Viết concurrency tests mô phỏng interleavings và kiểm chứng không tạo cycle.

**Không** xử lý bằng cách tăng maxThreads: nếu mọi worker mới cũng đợi các lock đang deadlock, hệ thống chỉ tiêu thụ thêm memory và queue.

## 8. ReentrantLock, Condition, Semaphore và CompletableFuture

Không phải mọi wait trên khóa đều xuất hiện là BLOCKED. Những thư viện đồng bộ phổ biến dựa vào AbstractQueuedSynchronizer (AQS) thường dùng LockSupport.park, làm thread xuất hiện dưới state WAITING hoặc TIMED_WAITING.

| Primitive | Dấu hiệu stack có thể gặp | Hướng điều tra |
|---|---|---|
| synchronized monitor | BLOCKED, waiting to lock, locked | Tìm owner của monitor và cycle |
| ReentrantLock.lock | AQS.acquire, LockSupport.park | Tìm thread giữ ReentrantLock và critical section |
| Condition.await | AQS.ConditionObject.await | Ai signal? Condition predicate có bao giờ đúng? |
| Semaphore.acquire | AQS.acquireSharedInterruptibly | Ai giữ permit? Có release ở finally không? |
| CountDownLatch.await | CountDownLatch.await | Nhiệm vụ nào chưa countDown? |
| CompletableFuture.join/get | CompletableFuture.waitingGet, Signaller.block | Future nào chưa complete? Executor có task chạy không? |
| FutureTask.get | FutureTask.awaitDone | Task có được schedule/execute? |
| BlockingQueue.take | LinkedBlockingQueue.take, ArrayBlockingQueue.take | Worker rảnh hay producer chết? |
| ScheduledThreadPoolExecutor | DelayedWorkQueue.take | Scheduler chờ đến kỳ là bình thường |

### 8.1. Waiter không cho biết owner trong mọi trường hợp

Đối với Java monitors, dump có thể nêu waiting to lock và owner. Với CompletableFuture hoặc CountDownLatch, thông tin “ai sẽ complete/cụ thể worker nào giữ tài nguyên” không nhất thiết có trong output. Cần nhìn **toàn bộ hệ thống phụ thuộc**:

- Task được submit vào executor nào?
- Queue depth, active threads, rejected tasks?
- Task có bị block ở nơi khác không?
- Có timeout/cancellation?
- Có code path không bao giờ complete future hoặc countDown không?

### 8.2. Task starvation deadlock trong cùng bounded pool

Ví dụ anti-pattern:

~~~java
ExecutorService executor = Executors.newFixedThreadPool(1);

Future<String> outer = executor.submit(() -> {
    Future<String> inner =
            executor.submit(() -> "done");
    return inner.get(); // Chờ task bị xếp hàng ngay sau chính nó.
});
~~~

Pool chỉ có 1 worker: outer chiếm worker rồi chờ inner; inner nằm trong queue và không được chạy. Đây là **thread-starvation deadlock**, có thể không hiện thành Java monitor deadlock trong ThreadMXBean vì không có cycle monitor/synchronizer được công cụ nhận ra.

Hướng sửa: không sync wait vào task của cùng bounded executor, dùng continuation async phù hợp, tách executor theo ranh giới workload hoặc thiết kế dependency không tạo vòng chờ.

### 8.3. Mọi WAITING đều có cần đánh thức không?

Không. Một worker bình thường ở BlockingQueue.take khi không có task là dấu hiệu tốt. Cần đặt câu hỏi: “Ở thời điểm request 503, có bao nhiêu request workers bận và stack của họ là gì?”.

Một dump có 100 WAITING threads trong queue có thể cho thấy pool rảnh; một dump có 100 WAITING threads trong JDBC pool borrow lại là dấu hiệu cạn DB connections.

## 9. Phát hiện cạn Tomcat request-processing threads

### 9.1. Hình ảnh thường gặp khi worker pool bão hòa

Một ứng dụng Tomcat NIO dùng internal pool maxThreads=200 có thể gặp:

~~~text
JMX ThreadPool (http-nio-8080):
  currentThreadCount = 200
  currentThreadsBusy = 200
  maxThreads = 200

HTTP telemetry:
  request p99 = 28 seconds
  upstream 504 = tăng
  JVM CPU = 35%
~~~

**Bão hòa worker không đòi hỏi CPU phải cao.** Nếu phần lớn workers chờ network I/O, database pool hoặc lock, CPU có thể thấp trong khi số request đang xử lý đạt trần.

### 9.2. Quy trình liên kết dump với JMX

1. Xác định Connector hoặc shared Executor **thực tế** đang thực hiện requests.
2. Đọc currentThreadsBusy/currentThreadCount/maxThreads (nếu là internal pool và giá trị có hiệu lực).
3. Thu 3 thread dumps vào lúc saturation thực sự xảy ra.
4. Lọc thread names tương ứng worker pool.
5. Nhóm theo stack pattern: JDBC borrow, socket read, lock contention, CPU loops, idle queue wait.
6. Đếm bao nhiêu workers ở mỗi nhóm; tính tỷ lệ trên số workers bận, không phải tổng mọi JVM thread.
7. Đối chiếu HTTP latency, retries, response status và downstream metrics.
8. Chọn root cause và chỉnh đúng pool/timeout/logic.

Ví dụ:

~~~text
200 busy workers:
  120 at DataSource.getConnection()
   55 at remotePriceClient.execute()
   20 at synchronized(InventoryCache)
    5 doing CPU validation
~~~

Phân bố này gợi ý bottleneck mạnh tại JDBC pool và HTTP downstream. Không kết luận tất cả 200 là deadlocked; cần kiểm tra nguyên nhân cụ thể của từng nhóm và stack của lock owners.

### 9.3. maxThreads -1 khi Connector dùng shared Executor

Với server.xml:

~~~xml
<Executor name="sharedWorkers"
          maxThreads="240"
          namePrefix="tomcat-shared-" />
<Connector port="8080" executor="sharedWorkers" />
~~~

Giá trị Connector maxThreads qua JMX có thể hiển thị -1. Đây không phải “số thread âm” hoặc cấu hình hỏng: Tomcat đánh dấu thuộc tính internal Connector maxThreads không áp dụng. Hãy quan sát Executor MBean và worker prefix tomcat-shared-.

Nếu hai Connectors cùng dùng một shared Executor, traffic của một Connector có thể khiến service trên Connector kia thiếu workers. Khi triage, đừng chỉ nhìn request rate của một port.

### 9.4. Worker bận, nhưng thread dump chỉ thấy ít thread RUNNABLE

Một request-processing worker có thể ở WAITING/TIMED_WAITING do chờ:

- JDBC pool borrow.
- Remote HTTP call/response.
- CompletableFuture.join.
- Java monitor/lock.
- Thread.sleep do retry/backoff hoặc code sai.

Vì vậy **busy** là thuộc tính về việc worker đang gánh công việc, không đồng nghĩa mọi worker đều có Java state RUNNABLE. Thread dump phải được nhóm theo stack và nguồn work, không chỉ cộng RUNNABLE.

### 9.5. Không trộn HTTP request concurrency với connection count

Tomcat NIO có thể giữ hàng nghìn keep-alive connections và chỉ vài trăm request workers. maxConnections lớn không đương nhiên làm tăng số request Servlet được xử lý song song vượt maxThreads.

Nếu tăng maxThreads không có tác dụng, xem có shared Executor, queue backlog, DB pool, remote service timeout hoặc locks. Một số request còn đang ở async mode hoặc WebSocket chứ không giữ worker theo cùng mô hình synchronous request.

### 9.6. Dấu hiệu queue buildup và head-of-line blocking

Thread dump không hiển thị đầy đủ số connection đang chờ trong kernel socket queue hoặc backlog. Với overload:

~~~mermaid
flowchart LR
    I["Requests đến"]
    N["Connector accept / processing queue"]
    W["Tất cả workers bận"]
    D["Workers chờ DB/HTTP/lock"]
    I --> N --> W --> D
    D -.->|"Trả kết quả chậm"| W
~~~

Khi request queue tăng, client có thể timeout trước khi Servlet bắt đầu xử lý. Phần thời gian queue **không nhất thiết nằm trong trace Servlet SERVER span**. Dùng proxy timings, access log duration và Executor/Connector metrics để tách thời gian đợi trước dispatch.

## 10. JDBC pool exhaustion trong thread dump

Một Servlet có thể làm đúng lookup JNDI và lấy DataSource, nhưng bị kẹt ở getConnection vì pool cạn.

### 10.1. Stack pattern minh họa

~~~text
"http-nio-8080-exec-78" ...
   java.lang.Thread.State: WAITING (parking)
    at jdk.internal.misc.Unsafe.park(Native Method)
    at java.util.concurrent.locks.LockSupport.park(...)
    at java.util.concurrent.locks.AbstractQueuedSynchronizer$ConditionObject.await(...)
    at org.apache.commons.pool2.impl.GenericObjectPool.borrowObject(...)
    at org.apache.tomcat.dbcp.dbcp2.PoolingDataSource.getConnection(...)
    at com.example.orders.OrderRepository.findOrder(OrderRepository.java:42)
    at com.example.orders.OrderServlet.doGet(OrderServlet.java:63)
~~~

Stack là mô hình được rút gọn để đọc, frame thực thay đổi theo Tomcat DBCP version và pool implementation. Nếu ứng dụng dùng HikariCP hoặc Tomcat JDBC Pool, lớp/frame sẽ khác.

**Ý nghĩa:** request worker đã tới logic repository nhưng chưa lấy được Connection. Đây là một JDBC connection pool wait, không phải bằng chứng SQL query hiện tại chậm vì DB chưa chắc đã nhận query.

### 10.2. Các nguyên nhân khác nhau của cùng stack

| Khả năng | Dữ kiện cần thu |
|---|---|
| Connection leak | Active connections không trở lại idle, stack giữ connection mà không close |
| Query/transaction kéo dài | DB slow queries, long transactions và held connections |
| maxTotal quá thấp | DB connection capacity, request concurrency, pool metrics |
| Nhiều Context/nodes cùng chia sẻ DB quota | Tổng maxTotal của mọi pools vượt server max_connections |
| Database chậm tạo connection mới | DNS/TCP/TLS/auth handshake, connection timeout |
| Health check/monitoring tranh pool | Tần suất kiểm tra tăng, connection acquisition nhiều |

Chỉ sau khi đo pool active/idle/waiters và DB health mới nên điều chỉnh giới hạn. Việc tăng Tomcat maxThreads có thể nhân số request cạnh tranh cùng pool.

### 10.3. Tìm thread nào giữ Connection

Đây là phần khó: thread dump không nhất thiết cho biết trực tiếp một Connection đang thuộc về request nào. Cần dùng:

- Pool metrics (active/idle, borrow wait, pool size).
- Connection leak detection hoặc abandoned connection logging được bật có kiểm soát.
- JDBC statement/transaction tracing đã được làm sạch dữ liệu nhạy cảm.
- DB session/lock monitoring tương ứng với application connection identity.
- Source code paths có try-with-resources.

Ví dụ code tốt:

~~~java
try (Connection conn = dataSource.getConnection();
     PreparedStatement ps = conn.prepareStatement(
             "SELECT status FROM orders WHERE id = ?")) {
    ps.setLong(1, orderId);
    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            return rs.getString(1);
        }
    }
}
~~~

try-with-resources bảo đảm Connection được trả về pool khi ra khỏi block kể cả khi exception xảy ra. Không đặt Connection thành singleton/static được dùng chung bởi nhiều Servlet requests.

### 10.4. Pool timeout khác Connector timeout

Nếu request chờ borrow connection 30 giây rồi ném SQLException, cần xem thời gian chờ borrow của pool (ví dụ DBCP maxWaitMillis) và thời gian transaction/query. Tomcat Connector connectionTimeout/keepAliveTimeout không thay thế các timeout của JDBC pool hay database driver.

Với production, thiết kế timeout theo ngân sách của request end-to-end. Nếu reverse proxy timeout ở 20 giây nhưng JDBC pool wait ở 60 giây, Tomcat workers có thể tiếp tục chờ lâu sau khi client đã bỏ cuộc.

## 11. HTTP downstream và socket I/O waits

Một nhóm workers có thể đang gọi pricing-service hoặc authentication-service:

~~~text
"http-nio-8080-exec-81"
   java.lang.Thread.State: RUNNABLE
    at sun.nio.ch.SocketDispatcher.read0(Native Method)
    at sun.nio.ch.SocketDispatcher.read(...)
    at sun.nio.ch.NioSocketImpl.implRead(...)
    at java.net.Socket$SocketInputStream.read(...)
    at com.example.client.PricingClient.loadPrice(...)
    at com.example.orders.OrderService.checkout(...)
~~~

Đừng hiểu RUNNABLE ở socketRead là CPU-bound. Nó có thể đang đợi dữ liệu từ peer/HTTP client stack. Dùng:

- DNS/connect/read timeout của HTTP client.
- Traces CLIENT span và SERVER span ở downstream.
- Proxy/network metrics, HTTP client connection pool occupancy.
- Thời gian retry và retry budget.
- Per-thread CPU time/JFR để xác nhận có tiêu thụ CPU hay không.

### 11.1. Ba kiểu timeout của HTTP client

| Timeout | Đang chờ | Gợi ý khi dump |
|---|---|---|
| Connection acquisition | Lấy connection từ HTTP client pool | Thường WAITING/parking trong pool client |
| TCP connect/TLS handshake | Thiết lập kết nối mới | Frames connect/SSLSocket/handshake |
| Read/response timeout | Dữ liệu hoặc response từ downstream | Socket read, HTTP client response wait |

Không tăng cả ba vì thấy cùng chữ timeout. Cần đo chính xác đoạn chờ bằng metrics hoặc spans và xác định downstream có timeout/nghẽn mạng/connection leak.

### 11.2. Retry amplification gây cạn luồng

Nếu request của người dùng cần 1 remote call bình thường nhưng library retry 3 lần, một downstream chậm có thể giữ worker lâu hơn và tăng concurrent calls. Khi nhiều requests xảy ra đồng thời, số workers và connections bị chiếm nhanh.

Phải kiểm tra:

1. Số retry, backoff và per-attempt timeout.
2. Overall request deadline qua proxy/Servlet.
3. Cancellation khi client disconnect.
4. Circuit breaker/bulkhead policy có phù hợp.
5. Idempotency cho những operation có side effects.

Không thêm retries vô hạn để “chống lỗi mạng”; nó có thể làm downstream đang quá tải bị quá tải hơn.

## 12. CPU-bound thread: khi RUNNABLE thực sự là vấn đề

Nếu CPU của JVM đạt 90–100% trong khi request latency tăng, cần tìm thread đang sử dụng CPU nhiều nhất thay vì đếm chung RUNNABLE.

### 12.1. So Java dump với native thread CPU

Trên Linux, có thể dùng:

~~~sh
top -H -p 12345
~~~

hoặc công cụ OS tương đương để xem CPU theo native thread. Dùng TID thập phân của Linux chuyển sang hex để đối chiếu với nid trong HotSpot dump. Chẳng hạn:

~~~text
OS TID (decimal): 10801
OS TID (hex):     0x2a31
HotSpot dump:     nid=0x2a31
~~~

Đây là ví dụ minh họa cách đối chiếu; không dùng PID của process thay cho thread TID. Với Windows, dùng công cụ OS/JVM có khả năng hiển thị thread CPU và native ID phù hợp.

### 12.2. Dấu hiệu busy loop

~~~text
"http-nio-8080-exec-22" ... RUNNABLE
    at com.example.orders.DiscountRule.calculate(DiscountRule.java:117)
    at com.example.orders.OrderService.checkout(OrderService.java:65)
    at com.example.orders.OrderServlet.doPost(OrderServlet.java:47)
~~~

Nếu qua ba lần dump cách nhau 10 giây, cùng thread vẫn ở DiscountRule.calculate và OS báo thread này liên tục dùng nhiều CPU, nghi vấn busy loop, thuật toán quá nặng hoặc retry spin.

Tuy nhiên, stack đứng tại một frame trong 30 giây không tự chứng minh loop; có thể đó là phương thức gọi native, blocking operation hoặc sampling trùng ngẫu nhiên. Dùng JFR CPU method profiling hoặc async-profiler theo policy để xác minh.

### 12.3. Nhóm CPU-bound vs I/O-bound

| Dấu hiệu | CPU-bound | I/O-bound |
|---|---|---|
| JVM CPU | Thường cao | Có thể thấp |
| Stack | Application compute, regex, serialization, crypto | Socket read, JDBC borrow, Future.get |
| Per-thread CPU time | Tăng mạnh qua khoảng đo | Ít tăng trong khi wall time tăng |
| Khả năng cải thiện | Tối ưu thuật toán, giảm contention, cache hợp lý | Timeouts, pool capacity, downstream, async |

Nếu hệ thống CPU cao do GC, thread dump ứng dụng thôi chưa đủ: phải xem GC logs, JFR GC events, heap occupancy và allocation pressure.

## 13. Đọc nhiều dumps: phát hiện đứng yên hay tiến triển

Một dump chỉ chụp một khoảnh khắc. Với sự cố intermittent, chọn thời điểm thu khi p99 tăng, CPU spike hoặc JMX busy threads đang đạt ngưỡng.

### 13.1. So cùng thread theo thời gian

Ví dụ:

| Thời điểm | Thread exec-45 | Diễn giải |
|---|---|---|
| T0 | CompletableFuture.join tại OrderService.java:88 | Bắt đầu thấy waiter |
| T0+10s | Cùng stack, cùng future path | Có thể là prolonged wait |
| T0+20s | Cùng stack, chưa timeout | Cần tìm producer/completer của future |

Nếu thread ID thay đổi giữa các dumps vì pool dùng lại thread hoặc process restart, tên thread giống nhau không đủ để coi là cùng work. Với thread pool, cùng worker có thể xử lý nhiều requests liên tiếp; phải kết hợp access logs, tracing/request ID có kiểm soát và thời gian.

### 13.2. Fingerprint stack

Để nhóm nhiều thread cùng đợi, chọn vài frame có ý nghĩa:

~~~text
Tomcat worker -> OrderRepository.findOrder -> DBCP.borrowObject
Tomcat worker -> OrderService.loadPrice -> SocketDispatcher.read0
Tomcat worker -> OrderService.checkout -> CompletableFuture.join
Tomcat worker -> InventoryCache.update -> waiting to lock <...>
~~~

Không nhóm chỉ dựa vào frame đầu Unsafe.park: rất nhiều primitive khác nhau có cùng frame đó. Phải lấy đủ stack để xác định hoạt động nghiệp vụ.

### 13.3. Snapshot không phải trace lịch sử

Một thread có thể chạy nhiều lần giữa hai dumps; việc thấy cùng stack chỉ là bằng chứng lặp lại ở hai thời điểm. Nó không chứng minh thread **liên tục không rời frame** trong toàn bộ khoảng trống.

Nếu cần dòng thời gian chính xác về lock contention, Java Monitor Blocked, thread park và phương thức tiêu thụ CPU, nên kết hợp JFR sampling/events.

### 13.4. Đừng tính thời lượng bằng cách cộng số frame

Stack trace sâu 40 frames không có nghĩa operation chậm hơn stack 10 frames. Độ dài stack là số lời gọi còn trên call stack, không phải tổng thời gian xử lý.

Để tìm critical path, dùng tracing, CPU profiling và timings của pool/network kết hợp dump.

## 14. Kết hợp JMX ThreadMXBean và Tomcat MBeans

JMX có thể cung cấp số liệu động theo thời gian để biết khi nào nên lấy thread dump.

### 14.1. JVM java.lang:type=Threading

Threading MXBean thường có:

~~~text
ThreadCount
PeakThreadCount
DaemonThreadCount
TotalStartedThreadCount
CurrentThreadCpuTime
ThreadCpuTimeEnabled (nếu JVM hỗ trợ)
~~~

ThreadMXBean có thể hỗ trợ deadlock detection và dumpAllThreads với lockedMonitors/lockedSynchronizers, nhưng trong JDK 21 các API ThreadMXBean truyền thống tập trung vào **platform threads**, không bao gồm mọi virtual threads.

### 14.2. Tomcat ThreadPool và GlobalRequestProcessor

Các MBean phổ biến:

~~~text
Catalina:type=ThreadPool,name="http-nio-8080"
Catalina:type=GlobalRequestProcessor,name="http-nio-8080"
~~~

Tên thực phụ thuộc Connector, Engine/Service, Tomcat version. Khám phá qua ObjectName pattern trước:

~~~text
Catalina:type=ThreadPool,*
Catalina:type=GlobalRequestProcessor,*
Catalina:type=Executor,*
~~~

Một số chỉ số:

| Metric | Cách hiểu |
|---|---|
| currentThreadsBusy | Gauge số threads bận trong pool tương ứng |
| currentThreadCount | Số worker thread tồn tại trong pool |
| maxThreads | Giới hạn cấu hình nếu pool kiểu đó áp dụng |
| requestCount | Counter requests đã xử lý, có thể reset sau restart |
| errorCount | Counter lỗi theo implementation của request processor |
| processingTime | Tổng thời gian xử lý tích lũy, không phải latency hiện tại |

Khi Connector dùng shared Executor hoặc virtual thread Executor, phải đọc đúng MBean/metrics của Executor được dùng; không lấy maxThreads của Connector bằng -1 làm mẫu số.

### 14.3. Phối hợp số liệu trước/sau dump

~~~text
10:00:00  currentThreadsBusy=60;  p99=250 ms
10:05:00  currentThreadsBusy=195; p99=8s
10:05:03  thread dump #1
10:05:13  thread dump #2
10:05:23  thread dump #3
10:05:30  pool waiters=150; DB CPU bình thường
~~~

Nếu thread dumps cùng cho thấy nhiều workers ở getConnection, còn pool metrics báo không có idle connections, có cơ sở mạnh để điều tra JDBC pool/connection leak. Nếu thấy 195 busy workers đang SocketDispatcher.read tới pricing-service, cần ưu tiên downstream.

### 14.4. Thread count tăng không tự chứng minh thread leak

Một executor tạo worker tới maxThreads khi traffic tăng là bình thường. Khi traffic giảm, một số idle threads được giữ lại theo minSpareThreads/idle policy.

Thread leak thường thể hiện bằng số thread từ scheduler/custom executor tăng dần qua nhiều deploy/requests và không được shutdown. Cần so thread names, creation paths, Context reload timestamps và stack signatures, không chỉ thấy số thread tăng một lần.

## 15. Java 21 virtual threads: dump đúng loại mới nhìn thấy đúng vấn đề

Java 21 hỗ trợ virtual threads như một tính năng chuẩn. Tomcat 10.1 có thể sử dụng StandardVirtualThreadExecutor hoặc cấu hình Connector hỗ trợ virtual threads tùy phiên bản.

Virtual thread là Java Thread được JVM scheduler gắn lên một **carrier platform thread** khi cần chạy. Khi virtual thread chờ I/O theo cơ chế hỗ trợ, nó có thể được unmount, giải phóng carrier cho virtual thread khác. Vì vậy một workload có hàng chục nghìn virtual threads không tương ứng với hàng chục nghìn OS threads.

### 15.1. Traditional dump và virtual-thread dump

| Công cụ/API | Điều có thể thấy trên JDK 21 | Giới hạn |
|---|---|---|
| jcmd PID Thread.print | Platform threads và các virtual threads đang mounted theo HotSpot dump behavior | Không phải danh sách đầy đủ mọi virtual thread đang parked |
| jcmd PID Thread.dump_to_file | Dump chuyên biệt gồm platform và virtual threads ở dạng text/JSON | Không cùng mức thông tin khóa/native và không tự chạy deadlock detection |
| ThreadMXBean.dumpAllThreads | Các platform threads | Không liệt kê tất cả virtual threads |
| ThreadMXBean.findDeadlockedThreads | Cycles được hỗ trợ giữa platform threads | Không phát hiện cycles có virtual threads |
| JFR virtual-thread events | Những sự kiện virtual-thread đã bật/được ghi | Không phải full snapshot tức thời của mọi task |

Do đó, nếu Tomcat dùng virtual threads và dump truyền thống chỉ có một số ForkJoinPool carrier threads WAITING, **không kết luận không còn work**. Rất nhiều virtual threads có thể đang chờ DB pool hoặc network mà không nằm trong mẫu dump truyền thống đang đọc.

### 15.2. Thu virtual-thread dump với jcmd

Oracle JDK 21 tài liệu hóa:

~~~sh
jcmd 12345 Thread.dump_to_file -format=json /var/secure-diagnostics/vthreads-12345.json
~~~

Định dạng plain/text theo JDK/man page có thể được thể hiện khác nhau giữa các phiên bản. Kiểm tra cú pháp của JVM thực:

~~~sh
jcmd 12345 help Thread.dump_to_file
~~~

Ví dụ trên sử dụng JSON để tránh nhầm tên định dạng plain/text. File đích phải nằm ở đường dẫn writable đối với JVM diagnostic command theo cách implementation sử dụng; tránh ghi đè file cũ nếu không có chủ đích.

Theo tài liệu virtual threads của Oracle, Thread.dump_to_file đưa ra các thread đang hiện diện gồm virtual threads nhưng **không phải một snapshot nhất quán dừng toàn JVM**. Output có timestamps theo thread, không có tất cả object addresses, JNI/heap statistics như HotSpot traditional dump, và **không thực hiện deadlock detection** tự động.

### 15.3. Chờ JDBC pool vẫn có thể là điểm nghẽn

Virtual threads giúp scale số tác vụ có blocking I/O, nhưng không làm DataSource pool có thêm Connection hoặc tăng tốc database. Nếu 10.000 virtual threads đồng thời chờ pool giới hạn 30 connections, bottleneck vẫn tồn tại ở DB/pool.

Thay vì đếm 10.000 virtual threads như 10.000 OS threads đang bị “cạn”, hãy xem:

- Số virtual threads đang chờ nhóm operation nào.
- DB pool active/idle/waiters và transaction duration.
- CPU/carrier utilization, scheduler queues và stalled tasks.
- Memory pressure và ThreadLocal/resource allocations.
- Request rate/latency và overall system backpressure.

**Virtual threads không nên được pool hóa** như platform workers: theo hướng dẫn JDK 21, mỗi virtual thread thường đại diện một task, trong khi concurrency của tài nguyên hạn chế nên được kiểm soát bằng pool/semaphore/bulkhead ở chính resource.

### 15.4. Pinning trong Java 21

Trên JDK 21, một virtual thread có thể bị **pinned** với carrier khi nó blocking trong synchronized section hoặc native/foreign code; carrier không thể được sử dụng cho virtual thread khác trong thời gian đó.

Ví dụ cần cảnh giác:

~~~java
private final Object lock = new Object();

public void loadRemotePrice() {
    synchronized (lock) {
        // Anti-pattern khi I/O blocking kéo dài dưới monitor.
        pricingClient.readPrice();
    }
}
~~~

Nếu synchronized block rất ngắn và hiếm khi chặn, không nhất thiết phải sửa. Nếu critical section giữ lock khi blocking I/O dài và xảy ra thường xuyên, pinning có thể giảm throughput của virtual-thread scheduler.

### 15.5. Phát hiện virtual-thread pinning

JDK 21 có JFR event:

~~~text
jdk.VirtualThreadPinned
~~~

Event có threshold mặc định được tài liệu Oracle nêu là 20 ms khi bật tương ứng. Trên JDK 21 có thể thử diagnostic property:

~~~text
-Djdk.tracePinnedThreads=short
~~~

hoặc full cho môi trường chẩn đoán thích hợp, theo hướng dẫn JDK 21; việc bật có thể làm log tăng mạnh nên không để vô hạn ở production.

Với các JDK mới hơn, triển khai virtual threads và cơ chế pinning đã thay đổi. Đừng áp dụng máy móc mọi hướng dẫn pinning của Java 21 cho một JDK 26/27; luôn đối chiếu JDK version thực.

### 15.6. Lỗi hiểu lầm thường gặp

| Nhận xét sai | Cách hiểu đúng |
|---|---|
| “Mỗi virtual thread là một OS thread.” | Virtual threads được multiplex trên carrier platform threads |
| “ThreadMXBean thấy 200 threads nên chỉ có 200 tác vụ.” | Platform ThreadMXBean có thể không bao gồm virtual threads |
| “Không thấy deadlock report nên virtual threads không có deadlock.” | Legacy detection không bao quát cycles có virtual threads |
| “Dùng virtual threads thì không thể cạn connection pool.” | DB pool vẫn là giới hạn độc lập |
| “Càng nhiều virtual threads càng có thêm CPU.” | CPU/DB/network capacity không tăng tự động |
| “RUNNABLE carrier = CPU bottleneck.” | Phải so CPU usage và stack/JFR của carrier/workload |

## 16. JDK Flight Recorder (JFR) để bổ sung thời gian và nguyên nhân

Thread dump là snapshot; JFR là cơ chế ghi sự kiện/profiling của JVM theo thời gian, có thể giúp xác định:

- Thread park durations hoặc Java monitor blocked events.
- CPU execution samples.
- Allocation pressure và GC pauses.
- File/socket I/O events theo cấu hình.
- Virtual thread pinned hoặc scheduler issues trên JDK hỗ trợ.

### 16.1. Khởi tạo recording có kiểm soát

Ví dụ trên JDK có hỗ trợ JFR:

~~~sh
jcmd 12345 JFR.start name=incident_threads settings=profile duration=60s filename=/var/secure-diagnostics/tomcat-incident.jfr
~~~

Đây là một recording ngắn cho staging hoặc production đã được phê duyệt, không phải lệnh nên chạy bất kỳ lúc nào. Cần kiểm tra quyền, dung lượng và overhead. Settings=profile thường thu nhiều events hơn default, vì vậy cân nhắc việc bật trên hệ thống đang quá tải.

Sau đó dùng JDK Mission Control (JMC) hoặc công cụ JFR tương thích để xem thread states, Java Monitor Blocked, Execution Sample và I/O timeline. Tập events cụ thể còn phụ thuộc file cấu hình recording và JDK version.

### 16.2. In một số events từ JFR

Ví dụ kiểm tra events đã có trong recording:

~~~sh
jfr summary /var/secure-diagnostics/tomcat-incident.jfr
jfr print --events jdk.JavaMonitorEnter,jdk.ThreadPark /var/secure-diagnostics/tomcat-incident.jfr
~~~

Không có event tương ứng **không tự chứng minh lock contention không tồn tại**: có thể threshold cao, loại event chưa enabled hoặc recording không bao trùm thời điểm sự cố.

### 16.3. So sánh Thread.print, JFR, heap dump và CPU profiler

| Công cụ | Phù hợp nhất | Cần cẩn trọng |
|---|---|---|
| Thread.print | Điều tra nhanh vị trí stack, monitors, locks | Snapshot, impact phụ thuộc số thread |
| Thread.dump_to_file (virtual) | Liệt kê virtual-thread workloads | Không thay traditional dump deadlock detection |
| JFR | Timeline, CPU samples, monitor/park events | Recording settings và overhead |
| CPU profiler | Hàm tiêu CPU và hotspot | Sampling/bảo mật/tác động |
| Heap dump | Retained objects, memory leak, classloader references | File rất lớn, chứa dữ liệu nhạy cảm |
| JMX metrics | Theo dõi xu hướng thread/pool | Không cho stack theo từng request |

Không thu heap dump lớn chỉ để xem stack của một request nếu thread dump/JFR đã đủ. Heap dump có mục đích và rủi ro riêng, có thể gây áp lực disk/memory và lộ dữ liệu cá nhân.

## 17. Thread dump và vấn đề bộ nhớ/native thread exhaustion

Một JVM Tomcat không chỉ dùng heap; platform threads có native stack và các cấu trúc OS/JVM khác. Khi tạo quá nhiều platform threads hoặc giữ thread leak lâu, process có thể không tạo thêm thread dù Java heap vẫn còn trống.

### 17.1. Không thể tạo native thread

Thông báo có thể gặp:

~~~text
java.lang.OutOfMemoryError: unable to create native thread
~~~

Thông báo này khác với:

~~~text
java.lang.OutOfMemoryError: Java heap space
~~~

Nguyên nhân native thread failure có thể là OS process/thread limit, container pids limit, cgroup constraint, native memory/stack pressure hoặc việc ứng dụng tạo quá nhiều threads.

### 17.2. Dấu hiệu thread leak

Ví dụ một WAR tạo ScheduledExecutorService trong mỗi request mà không shutdown. Sau vài giờ có thể thấy:

~~~text
pool-41-thread-1
pool-42-thread-1
pool-43-thread-1
...
pool-350-thread-1
~~~

Nhiều worker đang ở TIMED_WAITING trong scheduler queue. Những thread đó **không tự chứng minh deadlock**; vấn đề là số lượng chúng tăng dần không tương xứng workload và không được giải phóng sau khi request/Context kết thúc.

So các dump qua thời gian, startup/redeploy logs, thread count, RSS/native memory, OS limits và source code nơi tạo executor.

### 17.3. Sửa lifecycle đúng

Nếu một ứng dụng cần scheduled job:

1. Tạo một scheduler ở phạm vi ứng dụng, không tạo một scheduler mỗi request.
2. Ghi rõ owner và lifecycle của executor.
3. Shutdown/cancel trong ServletContextListener.contextDestroyed hoặc lifecycle hook phù hợp.
4. Không giữ ThreadLocal/references thuộc webapp sau khi undeploy.
5. Đảm bảo các task không giữ JDBC Connection/HTTP response objects quá lâu.
6. So thread count trước/sau nhiều lần redeploy trên staging.

Không chỉ nâng -Xmx để chữa lỗi unable to create native thread. Thậm chí tăng heap có thể giảm native memory còn lại trong giới hạn container, khiến vấn đề tệ hơn.

### 17.4. Thread stack và -Xss

Platform threads tiêu thụ stack memory theo cấu hình/JVM/OS. -Xss ảnh hưởng kích thước stack của Java threads, nhưng **không nên giảm bừa** để chứa nhiều threads hơn: stack quá nhỏ có thể dẫn tới StackOverflowError và không chữa nguyên nhân tạo thread leak.

Đặt thread pool limits, resource budgets, và quan sát native memory cùng với heap/GC. Mỗi JVM/process có mức giới hạn OS khác nhau, nhất là trong container.

## 18. Thread dump và HTTP async/WebSocket

Với Servlet async, một request có thể chuyển sang AsyncContext.startAsync và trả request worker về pool. Một HTTP response vẫn chưa hoàn tất nhưng worker đó có thể đang idle chờ task mới.

Do đó:

- Không dùng số active requests xấp xỉ trực tiếp số busy platform workers trong mọi chế độ async.
- Đọc Executor hoặc framework task threads đang xử lý async business logic.
- Xem queue size, asyncTimeout, onTimeout/onError/onComplete và lifecycle.
- Khi client đã timeout nhưng background task tiếp tục chạy, thread dump có thể thấy task vẫn chờ I/O.

Với WebSocket, một kết nối lâu dài đã upgrade không nhất thiết giữ một request worker liên tục, đặc biệt với NIO. Số WebSocket sessions và heartbeat liveness cần metrics riêng; không lấy thread count làm số kết nối WebSocket.

### 18.1. Chờ CompletableFuture trong Servlet làm mất lợi ích async

Nếu code:

~~~java
CompletableFuture<Result> future = service.executeAsync();
Result result = future.join();
~~~

ngay trong request worker, worker bị chặn cho đến khi future complete. Ứng dụng tạo future không tự làm request trở thành Servlet async. Hãy kiểm tra stack và cấu trúc framework, lựa chọn AsyncContext/async response APIs đúng khi có nhu cầu.

### 18.2. Thread dump không hiển thị logical request identity

Một background task có thể chạy sau khi HTTP request trả response. Khi triage cần correlation bằng logs/traces/request IDs được kiểm soát, không giả định mọi stack của TaskExecutor thuộc HTTP request đang mở.

## 19. Từ dump tới root cause: phân loại theo chứng cứ

| Nhóm | Thread dump thường thấy | Chứng cứ bổ sung | Hướng giải quyết |
|---|---|---|---|
| Idle Tomcat worker | WAITING ở TaskQueue.take | currentThreadsBusy thấp | Bình thường; không coi là lỗi |
| Java monitor contention | BLOCKED, waiting to lock | Owner giữ lock lâu | Rút critical section, tránh blocking I/O trong lock |
| Java deadlock | Vòng waiting-to-lock/locked, deadlock report | ThreadMXBean, lặp lại dumps | Sửa thứ tự lock hoặc dependency |
| JDBC pool wait | WAITING ở borrowObject/getConnection | Pool active=max, waiters cao | Đóng Connection, giảm slow query, cân capacity |
| HTTP client wait | Socket read/HTTP pool acquire | Downstream latency, retries, timeouts | Sửa network/client pooling/deadlines |
| CPU spin | RUNNABLE ở app compute | Per-thread CPU tăng, JFR samples | Tối ưu thuật toán hoặc chặn busy loop |
| Executor starvation | Future.join/get trên executor task | Queue chứa task cần chạy, workers đều bận | Loại bỏ nested synchronous wait |
| Native thread exhaustion | Nhiều custom threads/schedulers | OS pids/nproc limits, native memory | Sửa lifecycle, bounded executors |
| Virtual-thread carrier pinning | Virtual tasks blocking trong synchronized | JFR VirtualThreadPinned | Giảm blocking trong monitor trên JDK liên quan |
| GC pauses | Nhiều latency spikes nhưng stack khó quy | GC logs, JFR GC pause events | Điều tra allocation/heap/GC |
| Connector/backlog | Không thấy Servlet stacks của timed-out requests | Proxy/Connector/OS queue metrics | Xử lý saturation upstream, maxConnections |

**Không sửa theo triệu chứng duy nhất.** Một vài BLOCKED threads không nhất thiết gây outage; cần số lượng, thời gian, root owner, load và tác động tới business request.

## 20. Năm tình huống thực hành trên hệ thống Tomcat

### 20.1. Tình huống A: 200 workers bận nhưng CPU chỉ 30%

**Giả định:** Tomcat internal Connector maxThreads=200, currentThreadsBusy=200, request p99=20s, CPU=30%. Ba dumps cho thấy:

~~~text
120 workers: getConnection / GenericObjectPool.borrowObject
 50 workers: HTTP response read từ pricing-service
 20 workers: inventoryLock (BLOCKED)
 10 workers: CPU compute
~~~

Quy trình suy luận:

1. Không coi 200 busy workers là 200 CPU-intensive threads.
2. Kiểm tra JDBC pool active/idle/waiters và maxTotal.
3. Xem 50 outbound calls có cùng endpoint/timeouts hay không.
4. Với 20 BLOCKED threads, tìm lock owner; owner có đang chờ JDBC/HTTP không?
5. Liên kết nguyên nhân: một synchronized critical section giữ lock trong lúc gọi DB có thể làm cả ba nhóm ảnh hưởng nhau.
6. Đánh giá timeout budget, connection lifetime và critical section.

**Điểm học:** nếu lock owner bị chặn bởi DB pool, tăng maxThreads sẽ cho thêm request cạnh tranh DB và lock, ít khả năng cải thiện. Cần sửa gốc là giữ lock quá lâu, connection leak/pool contention và downstream.

### 20.2. Tình huống B: 503 sau khi chuyển sang shared Executor

**Giả định:** Trước khi refactor, cổng 8080 có internal maxThreads=200. Sau refactor, hai Connectors 8080 và 8443 dùng shared Executor maxThreads=240.

Khi 8443 traffic tăng, 8080 chậm, nhưng dashboard cho Connector 8080 maxThreads=-1 và đội vận hành hiểu nhầm cấu hình bị hỏng.

Điều tra:

- Đọc server.xml để xác định executor thực.
- Tìm thread names tomcat-shared-* trong dump.
- Đọc JMX Executor MBean của sharedWorkers.
- Phân nhóm calls theo port/URI trong logs hoặc traces, không chỉ theo thread name.
- Kiểm tra queue size, rejected tasks và áp lực từ hai Connectors.

**Điểm học:** chỉ số maxThreads=-1 tại Connector có thể là biểu hiện bình thường của shared Executor; pool bottleneck thật nằm ở Executor mà nhiều Connectors cùng sử dụng.

### 20.3. Tình huống C: ứng dụng treo do future chờ chính Executor của nó

**Giả định:** Scheduled task trên bounded executor có max=4; bốn worker đều chạy task ngoài, mỗi task ngoài submit một task trong vào chính executor rồi gọi Future.get() không timeout.

Ba dumps:

~~~text
pool-worker-1: FutureTask.get()
pool-worker-2: FutureTask.get()
pool-worker-3: FutureTask.get()
pool-worker-4: FutureTask.get()
~~~

Queue còn bốn inner tasks chưa được execute. Deadlock detector cho Java monitors có thể không báo gì.

Chẩn đoán đúng: **thread starvation / dependency deadlock trong executor**. Cần loại bỏ synchronous nested wait hoặc thiết kế executor/dependency graph lại, không chỉ đợi JVM tự phát hiện monitor deadlock.

### 20.4. Tình huống D: sau mỗi WAR redeploy thêm 20 threads

**Giả định:** Mỗi lần deploy orders.war, ứng dụng tạo ScheduledExecutorService có 20 threads nhưng không gọi shutdown trong contextDestroyed.

Các dumps theo thời gian cho thấy:

~~~text
Trước deploy:        230 live platform threads
Sau deploy lần 1:    250
Sau deploy lần 2:    270
Sau deploy lần 3:    290
~~~

Nhiều threads ở TIMED_WAITING trong ScheduledThreadPoolExecutor.DelayedWorkQueue.take. Không có deadlock. Nhưng thread count tăng bền vững dù traffic không đổi, cùng các cảnh báo webapp classloader leak.

Giải pháp: xác định nơi tạo executor, cấp ownership/lifecycle, shutdown đúng khi Context bị destroy, hủy pending tasks và xác minh sau nhiều vòng redeploy.

### 20.5. Tình huống E: virtual threads rất nhiều nhưng traditional dump ít workers

**Giả định:** Tomcat chạy Java 21 với StandardVirtualThreadExecutor. Request rate tăng, JDBC pool 20 connections, app tạo hàng nghìn tasks chờ connection.

Traditional Thread.print cho thấy một số carrier threads, nên người vận hành tưởng JVM đang rảnh. JDK 21 Thread.dump_to_file lại liệt kê nhiều virtual threads trong stack getConnection/park.

Phân tích:

1. Xác nhận Tomcat thực dùng VirtualThreadExecutor.
2. Lấy dump thích hợp cho virtual threads; không dựa chỉ trên ThreadMXBean platform counts.
3. Đối chiếu JDBC pool waiters và DB capacity.
4. Phân biệt virtual-thread count với native threads/scheduler carriers.
5. Nếu có pinned events, kiểm tra synchronized blocks giữ I/O dài.

**Điểm học:** virtual threads thay đổi cách bạn quan sát concurrency, nhưng không xóa giới hạn vật lý của database, CPU và connection pool.

## 21. Runbook điều tra một sự cố thread saturation

Một quy trình thực tế cần thu bằng chứng trước khi restart, nhưng không kéo dài sự cố chỉ để đủ bộ dữ liệu:

### Bước 1. Xác định phạm vi

Xác nhận dịch vụ nào bị ảnh hưởng, node nào, thời điểm bắt đầu, HTTP status/latency, có vừa deploy, thay DB credential, thay proxy hay tăng traffic không.

### Bước 2. Kiểm tra request/CPU/GC

Lấy số liệu:

- Request rate, error rate, p95/p99.
- CPU, RSS, heap occupancy, GC pause/time.
- JVM live/peak platform threads.
- Tomcat Connector/Executor currentThreadsBusy/maxThreads.
- DB pool active/idle/waiters và downstream health.

### Bước 3. Xác định kiểu Executor

Xem internal Connector, shared StandardThreadExecutor hay StandardVirtualThreadExecutor. Điều này quyết định thread name, giới hạn maxThreads có hiệu lực và loại dump phù hợp.

### Bước 4. Xác định đúng PID/runtime

Đối chiếu service manager/CATALINA_BASE, JDK version, container PID namespace và user quyền chạy JVM. Không chụp nhầm JVM khác trong cùng máy.

### Bước 5. Thu dump trong lúc sự cố

Nếu được phép, lấy 2–3 dumps với timestamp và khoảng cách hợp lý. Với virtual threads, bổ sung Thread.dump_to_file nếu JDK hỗ trợ. Ghi dung lượng output và không để dump trong web root hoặc hệ thống log public.

### Bước 6. Nhóm workers theo stack fingerprint

Phân nhóm:

~~~text
JDBC pool borrow
HTTP client read/connect/acquire
Java monitor / ReentrantLock contention
Future join/get / AQS park
CPU-bound application method
Normal executor queue wait
GC/system threads
~~~

Đếm bao nhiêu **request workers bận** thuộc từng nhóm, không chia cho tổng thread JVM gồm GC/acceptor/poller/schedulers.

### Bước 7. Xác định lock owner hoặc upstream completer

Nếu có BLOCKED, tìm object identity lock owner. Nếu có Future.get, tìm task nào sẽ complete future. Nếu có DB borrow, kiểm tra ai giữ Connection và lý do pool không trả connection.

### Bước 8. So nhiều dump

Kiểm tra cùng thread ID và stack qua nhiều mẫu, queue/waiters có giảm không, có task tiến triển hay không. Cẩn thận các workers tái sử dụng thread name để chạy request khác và các pool thread được tạo mới.

### Bước 9. Đối chiếu logs và traces

Chọn một hoặc vài request đại diện; dùng trace IDs/log correlation đã được làm sạch thông tin nhạy cảm, kiểm tra timeout/retry, database metrics, remote server errors và deploy events.

### Bước 10. Chọn can thiệp tạm thời ít rủi ro

Tùy nguyên nhân và quyền vận hành:

- Dừng hoặc giảm lưu lượng của endpoint/job gây quá tải qua feature flag/throttling nếu có.
- Cô lập downstream chậm bằng bulkhead, timeout và circuit breaker đã kiểm chứng.
- Scale replicas khi bottleneck ở request concurrency và downstream có capacity.
- Drain/restart node theo runbook khi deadlock không thể khôi phục và có node dự phòng.
- Không tăng maxThreads một cách phản xạ nếu mọi worker đang chờ một resource đã cạn.

### Bước 11. Sửa nguyên nhân trong code/cấu hình

Rút ngắn synchronized section, đóng JDBC Connection, sửa executor starvation, đặt timeout budget, quản lý lifecycle thread pool hoặc tối ưu CPU-bound path. Test concurrency và performance trên staging.

### Bước 12. Xác minh sau thay đổi

Quan sát busy threads, request queue, pool waiters, error ratio, p95/p99, CPU/GC và lượng thread qua ít nhất một khoảng tải đại diện. Nếu sự cố liên quan redeploy, kiểm tra nhiều lần reload không làm thread count tăng.

### Bước 13. Ghi bài học vận hành

Ghi rõ thời gian, ảnh chụp trước/sau, mẫu stack gây ra lỗi, root cause, fix, rollback, owner và cải tiến alert. Không lưu full dump không kiểm soát trong ticket công cộng.

## 22. Chọn biện pháp đúng theo loại lỗi

| Root cause đã xác minh | Biện pháp dài hạn thường phù hợp | Biện pháp dễ gây phản tác dụng |
|---|---|---|
| Java monitor deadlock | Thống nhất lock order, giảm nested locking, test concurrency | Tăng maxThreads |
| Lock contention kéo dài | Giảm critical section, tránh I/O dưới monitor | Chỉ thêm CPU |
| JDBC pool connection leak | try-with-resources, leak detection, kiểm soát transactions | Tăng pool không giới hạn |
| DB quá tải/long transaction | Query/indices/transactions/DB capacity theo bằng chứng | Tăng cả Tomcat và DB pool bừa |
| HTTP downstream chậm | Timeouts, deadline propagation, retries có budget, bulkhead | Vô hạn retries và timeouts |
| Executor starvation | Loại bỏ nested synchronous joins, thiết kế task graph | Tăng queue vô hạn |
| CPU busy loop | Sửa thuật toán/bug, profiler, guard resources | Restart mãi mà không sửa code |
| Native thread leak | Bounded executors, lifecycle shutdown, thread reuse | Tăng -Xmx |
| Virtual-thread pinning trên JDK 21 | Tránh blocking I/O lâu trong synchronized section, quan sát JFR | Xem virtual-thread count như OS thread count |
| Connector backlog | Kiểm tra true worker bottleneck, backpressure/scale | Chỉ tăng acceptCount để giấu queue |

### 22.1. Restart là một quyết định khôi phục, không phải root cause

Restart JVM có thể giải phóng locks, pools và threads bị kẹt nhưng cũng xóa trạng thái runtime hữu ích cho điều tra, làm mất in-flight requests và session theo architecture. Nếu SLA yêu cầu phục hồi ngay, ưu tiên thu một lượng chẩn đoán an toàn vừa đủ rồi drain/restart với rollback plan; không trì hoãn phục hồi chỉ để lấy nhiều dump.

Khi process đã restart, thread IDs và native IDs thay đổi. Không so thread ID trước/sau restart như cùng một worker; dùng request metrics, stack signature và version/configuration.

### 22.2. Điều chỉnh pool theo capacity thực

Tăng số worker chỉ có ích khi:

- CPU, downstream, DB và native memory còn capacity.
- Concurrency hiện tại thật sự bị giới hạn bởi worker pool thay vì bottleneck khác.
- Request queue được quản lý và error budget cho phép.
- Có load test và capacity planning chứng minh improvement.

Một thread-processing pool quá lớn có thể tăng memory, context switching, connection pressure, GC và timeout amplification. Chọn giới hạn dựa trên workload thực.

## 23. Bảo mật và an toàn khi dùng diagnostic tools

Thread dump có thể lộ tên classes, package nội bộ, endpoints, customer identifiers trong thread names và các dấu vết request đặc thù. JFR có thể thu nhiều dữ liệu về heap allocation, I/O, class loading và thread events.

### 23.1. Nguyên tắc trước khi thu

1. Chỉ thu trên JVM được phép giám sát, với account được phê duyệt.
2. Xác định PID/node và tác động công cụ trước khi thực hiện.
3. Dùng số lần và thời gian lấy mẫu nhỏ nhất đủ phân tích.
4. Lưu file ở nơi chỉ operator/SRE cần thiết đọc được.
5. Tránh dùng jcmd 0 hoặc wildcard tác động tới mọi Java processes không chủ đích.
6. Không đăng thread dump/JFR đầy đủ trong chat/ticket công cộng.
7. Bảo vệ output khi upload; lưu retention phù hợp chính sách.
8. Xóa bản tạm theo quy trình sau khi sự cố được xử lý.

### 23.2. Không biến thread dump thành endpoint công khai

Một servlet trả nội dung Thread.getAllStackTraces hoặc ThreadMXBean dumpAllThreads cho người dùng HTTP có thể làm lộ cấu trúc source, đường dẫn, thư viện, request logic và làm tăng CPU/memory. Không triển khai endpoint này như một health check công khai.

Thay vào đó, dùng kênh vận hành nội bộ, JMX an toàn hoặc tooling của JVM có audit/quyền tối thiểu.

### 23.3. Tránh làm sự cố nặng thêm

Trong một outage đang có hàng chục nghìn threads:

- Mỗi dump có thể dài hàng MB hoặc hơn, gây áp lực ghi log/disk.
- JFR profile recording với nhiều events cũng có chi phí.
- Ghi vào stdout của container có thể flood logging pipeline.
- Thu liên tục có thể làm JVM càng chậm, gây timeout chồng lên.

Luôn cân nhắc ưu tiên phục hồi và chỉ thu dữ liệu có giá trị trực tiếp cho giả thuyết.

## 24. Kiểm thử và bài thực hành trên staging

### 24.1. Quan sát idle vs busy workers

1. Khởi động Tomcat staging với internal Executor xác định.
2. Không gửi tải, chụp một Thread.print -l.
3. Tìm worker threads WAITING ở executor queue.
4. Gửi tải GET/POST có một đoạn xử lý nhỏ và thời gian chờ có kiểm soát.
5. Chụp dump trong lúc tải, đối chiếu worker stacks với currentThreadsBusy.

Kết luận mong đợi: WAITING ở queue có thể là idle, còn worker WAITING trong getConnection/Future khác bản chất.

### 24.2. Thử monitor contention

Trên staging, dùng một phương thức synchronized giữ lock trong thời gian ngắn có giới hạn và nhiều requests đồng thời. Chụp dump, tìm waiting to lock/locked với cùng object identity. Không dùng sleep dài trong synchronized trên production.

Sau đó chuyển blocking I/O ra ngoài critical section, chạy lại load test và so p99/blocked count.

### 24.3. Thử Executor starvation

Tạo một bounded executor test nhỏ với nested Future.get như mục 8, có timeout kiểm thử để không treo test suite. Chụp dump và quan sát task outer chờ inner trong khi worker không còn rảnh.

Sửa bằng continuation hoặc thiết kế Executor/task dependency khác; xác minh hết starvation và không còn pending tasks vô hạn.

### 24.4. Thử JDBC connection pool exhaustion

Trong môi trường DB test có quota rõ ràng, đặt pool maxTotal nhỏ và chạy nhiều requests. Quan sát:

- Đầu vào getConnection có thể chờ.
- Workers có stack pool borrow.
- Pool active/max/idle/waiters.
- SQLException timeout của borrow khi quá giới hạn.

Sau đó kiểm tra code đóng Connection đúng và giới hạn concurrency thay vì tăng maxThreads.

### 24.5. Thử virtual-thread visibility

Với Tomcat 10.1 + JDK 21 hỗ trợ và cấu hình VirtualThreadExecutor:

1. Tạo workload nhiều virtual threads chờ I/O test hợp lệ.
2. Chụp Thread.print và Thread.dump_to_file JSON.
3. So những thread được hiển thị, chú ý carrier threads và virtual threads đang parked.
4. Dùng JFR nếu cần tìm pinning trên JDK 21.
5. Xác minh pool DB vẫn là giới hạn độc lập.

Không chạy thử hàng trăm nghìn virtual threads trên production chỉ để chứng minh tính năng.

## 25. Checklist production

1. Đã xác định Tomcat instance, node, CATALINA_BASE, Java version và PID.
2. Xác định Connector dùng internal pool, shared Executor hay virtual threads.
3. Các cảnh báo thread saturation phân biệt busy workers với total JVM threads.
4. Đã kiểm tra maxThreads có hiệu lực; nếu Connector báo -1, đọc shared Executor MBean.
5. Không coi nhiều keep-alive connections là nhiều busy threads.
6. Có dashboard currentThreadsBusy, currentThreadCount, request rate, latency và error ratio.
7. Có metrics DB/HTTP client pool để xác định resource starvation.
8. Khi xảy ra sự cố, chụp một số ít dumps có timestamp, thay vì spam liên tục.
9. jcmd/jstack được chạy với quyền phù hợp và PID được xác nhận.
10. Không lưu dumps/JFR trong webapps hoặc log storage công khai.
11. Dùng dump nhiều thời điểm và stack fingerprints, không kết luận từ một snapshot.
12. Phân biệt RUNNABLE ở socket read với thread thực dùng CPU.
13. Phân biệt idle WAITING ở task queue với WAITING trong getConnection/Future.
14. Với BLOCKED, tìm monitor owner; với WAITING trên AQS, tìm resource/completer thực.
15. Có khả năng đọc deadlock report/ThreadMXBean và hiểu giới hạn phát hiện.
16. Có quy trình xử lý Executor thread-starvation deadlocks không hiện như monitor deadlock.
17. Kiểm tra per-thread CPU cùng JFR khi nghi CPU spin.
18. Phân biệt pool wait time với SQL query execution time.
19. Điều chỉnh connection pool theo database capacity tổng across nodes.
20. Cấu hình timeout budget và retries cho HTTP downstream hợp lý.
21. Executors/schedulers của WAR có lifecycle shutdown khi Context dừng.
22. Có kiểm tra thread count qua nhiều lần redeploy để phát hiện leaks.
23. Nếu dùng Java 21 virtual threads, bổ sung Thread.dump_to_file khi cần.
24. Không dùng ThreadMXBean platform counts để kết luận tổng virtual tasks.
25. Với virtual-thread pinning, đối chiếu JFR/synchronized I/O trên JDK thực.
26. Theo dõi native thread/pids limits khi gặp unable to create native thread.
27. Có rollback/drain procedure trước khi restart node có session/in-flight requests.
28. Không tăng maxThreads/-Xmx để che root cause chưa xác định.
29. Bảo vệ thông tin nhạy cảm và retention của diagnostic artifacts.
30. Sau fix, đo lại p95/p99, queue wait, error rate, CPU/GC, pool occupancy và thread trends.

## 26. Kết luận

Thread dump là công cụ hiệu quả nhất để bắt đầu phân tích **Java thread đang thực sự làm gì** vào lúc Tomcat chậm, treo hoặc không còn đủ workers. Nó giúp nhận diện monitor locks và deadlocks, nhưng nhiều sự cố nghiêm trọng còn xuất phát từ JDBC pool, HTTP client, Executor starvation hoặc native thread leak mà Java deadlock detector không nhận ra.

Ba điểm cốt lõi là:

1. **Đọc trạng thái trong ngữ cảnh stack:** RUNNABLE có thể đang chờ I/O; WAITING có thể là worker rảnh hoặc đang chờ tài nguyên; BLOCKED thường gợi ý monitor contention.
2. **Tìm đúng giới hạn đang đầy:** request-processing threads của Connector/Executor khác số TCP connections, số JDBC connections, pool HTTP client và virtual threads.
3. **Dùng nhiều nguồn bằng chứng:** ba thread dumps, JMX busy count, pool metrics, OS per-thread CPU, JFR, access logs và distributed traces giúp phân biệt triệu chứng với nguyên nhân gốc.

Đối với Tomcat 10.1 và Java 21, cần hiểu cả shared Executor lẫn VirtualThreadExecutor. Một bản Thread.print truyền thống có thể không cho thấy mọi virtual threads, và ThreadMXBean không phát hiện mọi dạng deadlock. Vận hành tốt nghĩa là thu đúng dữ liệu với tác động vừa đủ, sửa đúng bottleneck và xác minh lại bằng tải thực.

## 27. Tài liệu tham khảo chính thức

- Apache Tomcat 10.1 - HTTP Connector Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/http.html
- Apache Tomcat 10.1 - Executor Thread Pool Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/executor.html
- Apache Tomcat 10.1 - Monitoring and Managing Tomcat: https://tomcat.apache.org/tomcat-10.1-doc/monitoring.html
- Apache Tomcat 10.1 - JDBC DataSource How-To: https://tomcat.apache.org/tomcat-10.1-doc/jndi-datasource-examples-howto.html
- Oracle Java 21 - jcmd command: https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html
- Oracle Java 21 - jstack command: https://docs.oracle.com/en/java/javase/21/docs/specs/man/jstack.html
- Oracle Java 21 - Diagnostic Tools and Thread Dumps: https://docs.oracle.com/en/java/javase/21/troubleshoot/diagnostic-tools.html
- Oracle Java 21 - ThreadMXBean API: https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/ThreadMXBean.html
- Oracle Java 21 - ThreadInfo API: https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/ThreadInfo.html
- Oracle Java 21 - Virtual Threads, Diagnostics and JFR: https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html
- Oracle Java 21 - Java Flight Recorder: https://docs.oracle.com/en/java/javase/21/jfapi/
- Oracle Java 21 - jfr command for viewing recordings: https://docs.oracle.com/en/java/javase/21/docs/specs/man/jfr.html
- Jakarta Servlet 6.0 Specification: https://jakarta.ee/specifications/servlet/6.0/
