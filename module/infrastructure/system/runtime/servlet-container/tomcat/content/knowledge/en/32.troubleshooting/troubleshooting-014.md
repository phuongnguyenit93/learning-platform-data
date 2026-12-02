# CPU cao, GC kéo dài và rò rỉ bộ nhớ trong Apache Tomcat

Apache Tomcat chạy bên trong một tiến trình JVM. Vì vậy, khi Tomcat phản hồi chậm, CPU tăng cao hoặc tiến trình dùng ngày càng nhiều bộ nhớ, nguyên nhân có thể nằm ở mã ứng dụng, cấu hình thread pool, cách quản lý session, hoạt động của Garbage Collector (GC), hoặc tài nguyên native của JVM.

Ba hiện tượng thường xuất hiện cùng nhau nhưng cần được chẩn đoán riêng:

- **CPU cao** cho biết một hay nhiều luồng đang tiêu thụ nhiều thời gian xử lý. Luồng đó có thể đang chạy mã ứng dụng, xử lý request, thực hiện GC hoặc quay vòng do lỗi.
- **GC kéo dài** cho biết JVM dành nhiều thời gian cho việc thu gom rác hoặc các chu kỳ GC gây pause đáng kể. Nguyên nhân có thể là tốc độ cấp phát object cao, heap thiếu dung lượng, tập object sống lớn hoặc rò rỉ bộ nhớ.
- **Rò rỉ bộ nhớ** xảy ra khi object không còn cần thiết nhưng vẫn được tham chiếu, khiến GC không thể thu hồi. Heap có thể tiếp tục tăng dù lưu lượng đã giảm.

Mục tiêu của bài học là xác định đúng loại tài nguyên đang tăng, thu thập bằng chứng từ JVM và Tomcat, tìm đường tham chiếu giữ object, rồi xác minh hiệu quả sau khi sửa.

## 1. Hiểu các vùng bộ nhớ của tiến trình Tomcat

Không phải toàn bộ bộ nhớ mà hệ điều hành báo cho tiến trình Java đều thuộc Java heap.

| Vùng tài nguyên | Nội dung thường gặp | Dấu hiệu khi có vấn đề |
|---|---|---|
| Java heap | Object request, session, cache, collection, buffer dạng object | Heap sau GC vẫn tăng; Full GC thường xuyên; có thể gặp `OutOfMemoryError: Java heap space` |
| Metaspace | Metadata của class và classloader | Metaspace tăng sau mỗi lần deploy/redeploy; có thể gặp `OutOfMemoryError: Metaspace` |
| Direct/native memory | DirectByteBuffer, TLS, thư viện native, cấu trúc nội bộ JVM | RSS tăng trong khi heap tương đối ổn định; có thể gặp lỗi cấp phát direct buffer hoặc native memory |
| Thread stack | Stack riêng của từng Java thread | Số thread quá lớn làm tăng bộ nhớ native; có thể gặp lỗi không tạo được thread |
| Bộ nhớ ngoài JVM | Page cache, shared library và các vùng do hệ điều hành quản lý | RSS và bộ nhớ container khác đáng kể so với số liệu heap |

Tomcat thường tạo request thread thông qua connector hoặc executor. Ứng dụng cũng có thể tạo scheduler, executor và thread riêng. Mỗi thread có stack native; do đó tăng `maxThreads` không chỉ ảnh hưởng khả năng xử lý request mà còn làm tăng mức tiêu thụ bộ nhớ và chi phí chuyển ngữ cảnh.

GC chỉ quản lý object trên heap. GC không tự giải phóng thread đang chạy, file descriptor, socket, connection chưa đóng hoặc mọi vùng native. Vì vậy, heap ổn định không có nghĩa tiến trình chắc chắn không bị tăng bộ nhớ.

## 2. Thu thập thông tin trước khi thay đổi cấu hình

Trước khi restart hoặc thay đổi `-Xmx`, hãy ghi lại thời điểm sự cố, phiên bản Java và Tomcat, mức tải, số request, độ trễ, tỷ lệ lỗi, số session, lần deploy gần nhất và các thay đổi cấu hình gần đây. So sánh số liệu ở thời điểm bình thường với thời điểm xảy ra sự cố giúp tránh kết luận chỉ dựa trên một ảnh chụp.

Tìm PID của tiến trình Tomcat và xác nhận JVM đang chạy:

~~~bash
jcmd -l
jcmd <PID> VM.version
jcmd <PID> VM.flags
jcmd <PID> GC.heap_info
~~~

Trên Linux, có thể quan sát CPU ở cấp tiến trình và từng thread:

~~~bash
top -H -p <PID>
ps -L -p <PID> -o pid,tid,pcpu,stat,comm
free -h
~~~

Trên Windows, có thể xác định tiến trình Java bằng PowerShell rồi dùng các lệnh `jcmd` tương ứng:

~~~powershell
Get-CimInstance Win32_Process -Filter "name='java.exe'" |
  Select-Object ProcessId, CommandLine

jcmd -l
~~~

Lệnh `jcmd` thường cần chạy dưới cùng tài khoản hệ điều hành với tiến trình JVM. Hãy dùng bộ công cụ JDK tương thích với JVM đang chạy và kiểm tra quyền attach nếu không kết nối được.

Để quan sát xu hướng sử dụng heap và hoạt động GC trong một khoảng thời gian:

~~~bash
jstat -gcutil <PID> 5s 12
~~~

Các cột thường gặp gồm mức sử dụng Eden, Survivor, Old Generation, Metaspace, số lần Young GC và Full GC cùng tổng thời gian GC. Tên và tập cột có thể khác theo phiên bản JDK. Một lần đọc đơn lẻ ít giá trị hơn chuỗi mẫu theo thời gian.

Không nên chỉ ghi nhận phần trăm heap hiện tại. Cần biết heap tăng nhanh hay chậm, có giảm sau GC hay không, Old Generation có tiếp tục tăng sau các chu kỳ thu gom hay không và mức tăng có tương quan với request hoặc số session không.

## 3. Chẩn đoán CPU cao

### 3.1. Xác định thread đang tiêu thụ CPU

Khi CPU của tiến trình Java tăng cao, hãy xem thread nào đang sử dụng CPU. Trên Linux, `top -H -p <PID>` hiển thị từng thread. Lấy TID của thread nóng, đổi TID sang hệ thập lục phân rồi đối chiếu với trường `nid` trong thread dump.

~~~bash
printf '%x\n' <TID>
jcmd <PID> Thread.print -l > /tmp/tomcat-threads-1.txt
~~~

Ví dụ, nếu TID được đổi thành `2a7c`, tìm `nid=0x2a7c` trong file thread dump. Stack trace tại vị trí đó cho biết thread đang chạy trong servlet, filter, thư viện JSON, JDBC driver, logger hay một đoạn mã khác.

Hãy lấy khoảng ba thread dump cách nhau từ 5 đến 10 giây trong lúc sự cố đang diễn ra. Nếu cùng một thread liên tục xuất hiện ở cùng một vị trí stack và CPU vẫn cao, đó là dấu hiệu đáng chú ý. Một thread ở trạng thái `RUNNABLE` không nhất thiết luôn tiêu thụ CPU; cần đối chiếu với số liệu CPU của hệ điều hành.

Các nguyên nhân thường gặp gồm:

- Vòng lặp không có điều kiện thoát hoặc thuật toán có độ phức tạp tăng nhanh khi dữ liệu lớn.
- Biểu thức chính quy xử lý đầu vào bất thường, tuần tự hóa hoặc giải tuần tự hóa payload lớn.
- Tạo quá nhiều object tạm thời, khiến GC phải làm việc liên tục.
- Ghi log quá dày, định dạng log tốn CPU hoặc logger bị gọi trong vòng lặp.
- Nhiều request tranh chấp cùng một lock, cache hoặc tài nguyên dùng chung.
- Mã ứng dụng gọi dịch vụ ngoài theo cách đồng bộ và tạo ra số lượng thread hoặc callback lớn.
- Các thread GC tiêu thụ CPU do áp lực cấp phát hoặc tập object sống quá lớn.

Nếu CPU chủ yếu nằm ở GC thread, hãy chuyển sang phân tích GC log. Nếu CPU nằm ở request thread, hãy xem stack trace và profile mã ứng dụng trước khi thay đổi tham số GC.

### 3.2. Dùng Java Flight Recorder để tìm điểm nóng

Java Flight Recorder (JFR) ghi lại mẫu CPU, stack trace, cấp phát object, lock contention, hoạt động thread và sự kiện JVM. Với các JDK hỗ trợ JFR, có thể thu một profile ngắn trong lúc sự cố xảy ra:

~~~bash
jcmd <PID> JFR.start name=tomcat-cpu settings=profile duration=120s filename=/tmp/tomcat-cpu.jfr
~~~

Mở file ghi nhận bằng Java Mission Control để xem các method tiêu thụ CPU, stack trace, allocation hot spots, lock contention và thời điểm GC. Chọn khoảng thu đủ dài để bao phủ một chu kỳ tải thực tế. Profile có overhead, vì vậy cần cân nhắc thời lượng và mức tải trên production.

JFR giúp phân biệt một method thực sự tiêu thụ CPU với một method chỉ xuất hiện nhiều trong thread dump. Nếu điểm nóng thuộc thư viện bên thứ ba, hãy kiểm tra phiên bản thư viện và cách gọi trước khi tự viết lại phần xử lý.

### 3.3. Kiểm tra thread pool và mức đồng thời

Trong Tomcat, số thread bận tăng sát `maxThreads` có thể làm request chờ, độ trễ tăng và CPU bị đẩy lên do lượng công việc đồng thời quá lớn. Tăng `maxThreads` một cách máy móc có thể khiến tình hình xấu hơn vì nhiều request cùng cạnh tranh CPU, heap, connection pool và hệ thống phụ trợ.

Hãy kiểm tra:

- Số thread hiện tại và số thread đang bận.
- Số request, thời gian xử lý, lỗi và độ trễ p95/p99.
- Connection pool của JDBC và các dịch vụ ngoài.
- Số request đồng thời và kích thước payload.
- Các lock hoặc vùng đồng bộ dùng chung.

Nếu CPU đã bão hòa, giới hạn đồng thời, giảm tải hoặc mở rộng số instance thường cần được cân nhắc trước khi tăng số thread trên một JVM.

## 4. Phân tích GC kéo dài

### 4.1. Bật GC log

Với JDK 9 trở lên, unified logging cho phép ghi GC và safepoint. Có thể đặt trong `CATALINA_OPTS` của script `setenv.sh`:

~~~bash
CATALINA_OPTS="$CATALINA_OPTS -Xlog:gc*,safepoint:file=/var/log/tomcat/gc.log:time,uptime,level,tags:filecount=5,filesize=20M"
~~~

Đảm bảo thư mục log tồn tại, có quyền ghi và có giới hạn dung lượng phù hợp. Cần kiểm tra cú pháp với đúng phiên bản JDK trước khi triển khai.

Với JDK 8, cấu hình thường dùng là:

~~~bash
CATALINA_OPTS="$CATALINA_OPTS -Xloggc:/var/log/tomcat/gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+UseGCLogFileRotation -XX:NumberOfGCLogFiles=5 -XX:GCLogFileSize=20M"
~~~

Sau khi bật log, theo dõi trong điều kiện tải đại diện. Không kết luận từ một lần Full GC hoặc một khoảng thời gian ngắn bất thường.

### 4.2. Đọc các dấu hiệu chính

Khi phân tích GC log, hãy tập trung vào các điểm sau:

- **Tần suất Young GC:** Young GC xảy ra thường xuyên có thể là bình thường nếu thời gian pause ngắn và throughput tốt. Tần suất tăng đột ngột có thể cho thấy tốc độ cấp phát object tăng.
- **Thời gian pause:** Pause dài làm request bị ngừng xử lý trong thời gian tương ứng. Đối chiếu thời điểm pause với độ trễ request và cảnh báo từ hệ thống giám sát.
- **Old Generation sau GC:** Nếu vùng object sống tiếp tục tăng sau các chu kỳ thu gom, hãy kiểm tra cache, session, queue hoặc object bị giữ tham chiếu.
- **Full GC:** Full GC lặp lại thường là dấu hiệu áp lực bộ nhớ nghiêm trọng, nhưng cần xem nguyên nhân kích hoạt, dung lượng heap và lượng object còn sống sau GC.
- **Allocation rate:** Tốc độ cấp phát cao có thể khiến GC hoạt động nhiều dù ứng dụng không bị rò rỉ. Một request tạo nhiều object tạm thời là ví dụ phổ biến.
- **Metaspace:** Nếu Metaspace tăng theo số lần deploy, cần kiểm tra classloader và tài nguyên của web application.
- **Safepoint:** Một số pause có thể liên quan đến safepoint hoặc thao tác JVM khác. Hãy xem log safepoint cùng GC log để phân biệt.

Có hai tình huống cần tách biệt. Nếu heap tăng trong lúc tải cao nhưng giảm đáng kể sau GC, ứng dụng có thể đang tạo nhiều object tạm thời. Nếu lượng heap còn sống sau GC tăng dần qua nhiều chu kỳ, khả năng object bị giữ lại lâu hoặc rò rỉ bộ nhớ cao hơn.

### 4.3. Kiểm tra kích thước heap và thuật toán GC

Các tùy chọn `-Xms` và `-Xmx` đặt heap khởi đầu và giới hạn heap. Giá trị cần được chọn dựa trên mức sử dụng thực tế, số instance trên máy, giới hạn container và bộ nhớ dành cho native memory, thread stack, Metaspace cùng hệ điều hành.

Không nên tăng `-Xmx` chỉ vì thấy heap thường xuyên gần đầy. Nếu object bị rò rỉ, heap lớn hơn chỉ kéo dài thời gian trước khi sự cố lặp lại và có thể làm Full GC tốn thời gian hơn. Nếu heap quá nhỏ so với tải hợp lệ, tăng heap có thể giúp nhưng vẫn cần kiểm tra allocation rate và thời gian pause.

G1 GC là lựa chọn mặc định phổ biến trên các JDK hiện đại. Tham số `MaxGCPauseMillis` là mục tiêu điều khiển của collector, không phải cam kết rằng mọi pause sẽ luôn ngắn hơn giá trị đó. Chỉ điều chỉnh các tham số G1 sau khi đã có GC log và hiểu rõ đặc điểm heap. ZGC hoặc collector khác có thể phù hợp với yêu cầu pause cụ thể, nhưng cần đánh giá phiên bản JDK, mức tiêu thụ CPU, bộ nhớ và hành vi tải của ứng dụng.

## 5. Xác định và xử lý rò rỉ bộ nhớ

### 5.1. Dấu hiệu nhận biết

Dấu hiệu mạnh của heap leak là lượng object còn sống sau GC tăng theo thời gian trong khi tải và số request không giải thích được mức tăng đó. Một heap đang dùng nhiều bộ nhớ chưa đủ để kết luận là leak: cache có giới hạn, session hợp lệ hoặc dữ liệu được giữ trong thời gian nghiệp vụ có thể tạo ra live set lớn nhưng ổn định.

Hãy đối chiếu xu hướng heap với số session, số request, kích thước cache, số phần tử trong queue, số thread và lịch deploy. Nếu heap tăng ngay sau mỗi lần deploy rồi không giảm, cần kiểm tra tham chiếu từ classloader của ứng dụng.

### 5.2. Các nguồn giữ object thường gặp

| Nguồn | Cách object bị giữ lại | Hướng xử lý |
|---|---|---|
| Static collection hoặc cache | Map/list toàn cục giữ dữ liệu không giới hạn | Đặt giới hạn kích thước, TTL và chính sách eviction; xóa entry khi hết vòng đời |
| ThreadLocal | Thread pool tái sử dụng thread nên giá trị cũ còn gắn với thread | Gọi `remove()` trong khối `finally` |
| HttpSession | Session không hết hạn hoặc chứa object lớn | Kiểm tra thời gian hết hạn, số session và dữ liệu lưu trong session |
| Queue hoặc executor | Producer tạo việc nhanh hơn consumer xử lý | Giới hạn queue, áp dụng backpressure và xử lý từ chối tác vụ |
| Listener hoặc callback | Đăng ký listener nhưng không hủy đăng ký | Gỡ listener khi component hoặc web application dừng |
| Scheduler và thread tự tạo | Thread tiếp tục chạy hoặc giữ context classloader của ứng dụng | Hủy task, dừng executor và chờ thread kết thúc khi ứng dụng shutdown |
| JDBC và I/O | Connection, statement, result set hoặc stream không được đóng | Dùng try-with-resources và đóng tài nguyên đúng vòng đời |
| Redeploy web application | Thread, ThreadLocal, driver hoặc static reference giữ WebappClassLoader cũ | Dừng tài nguyên do ứng dụng tạo và giải phóng tham chiếu khi undeploy |
| Direct buffer | Buffer native còn được tham chiếu hoặc được cấp phát quá nhiều | Kiểm tra vòng đời buffer và giới hạn direct memory phù hợp |

Một lỗi thường gặp với ThreadLocal là đặt dữ liệu theo request trên thread của Tomcat nhưng không xóa sau khi request hoàn tất. Vì thread được tái sử dụng, dữ liệu có thể sống lâu hơn request và thậm chí làm rò rỉ classloader.

~~~java
try {
    requestContext.set(context);
    processRequest();
} finally {
    requestContext.remove();
}
~~~

Với executor do ứng dụng tự tạo, cần dừng nó trong vòng đời shutdown của ứng dụng. Ví dụ, gọi `shutdown()`, chờ tác vụ hoàn tất trong một khoảng thời gian hợp lý rồi mới dùng `shutdownNow()` nếu cần. Không để thread nền tiếp tục giữ classloader sau khi Tomcat undeploy ứng dụng.

### 5.3. Dùng class histogram và heap dump

Class histogram cho biết số lượng instance và tổng dung lượng ước tính theo class:

~~~bash
jcmd <PID> GC.class_histogram
~~~

Chụp histogram ở các thời điểm khác nhau, tốt nhất trong điều kiện tải tương đương. Nếu số lượng instance của một class tăng liên tục, hãy truy ngược xem collection hoặc object nào đang giữ chúng. Histogram là dữ liệu định hướng; nó không chỉ ra đầy đủ đường tham chiếu.

Heap dump cung cấp dữ liệu để phân tích sâu hơn:

~~~bash
jcmd <PID> GC.heap_dump /secure-dump/tomcat-heap.hprof
~~~

Heap dump có thể gây pause đáng kể, tiêu tốn dung lượng đĩa và làm tăng I/O. Tùy JDK và tùy chọn, thao tác có thể kích hoạt Full GC. Trước khi chạy, kiểm tra hướng dẫn của chính JVM bằng `jcmd <PID> help GC.heap_dump`, đánh giá tải, dung lượng trống và quyền truy cập vào file dump. Heap dump có thể chứa dữ liệu nhạy cảm trong object ứng dụng, vì vậy phải lưu trữ và chia sẻ theo chính sách bảo mật.

Mở file HPROF bằng Eclipse Memory Analyzer (MAT) hoặc công cụ tương đương. Tập trung vào:

1. **Dominator Tree:** tìm object hoặc collection đang giữ phần lớn heap.
2. **Retained Heap:** xác định lượng bộ nhớ sẽ được giải phóng nếu một object không còn được tham chiếu.
3. **Path to GC Roots:** tìm đường tham chiếu từ GC root đến object đáng ngờ.
4. **Leak Suspects:** dùng báo cáo gợi ý để khoanh vùng, sau đó xác minh bằng đường tham chiếu thực tế.
5. **So sánh heap dump:** xem object nào tăng giữa hai thời điểm có tải tương đương.

Nếu heap không tăng nhưng RSS tăng, heap dump có thể không tìm ra nguyên nhân. Khi đó cần kiểm tra direct memory, thread stack và native memory. Nếu JVM được khởi động với Native Memory Tracking, có thể xem tổng quan bằng:

~~~bash
jcmd <PID> VM.native_memory summary
~~~

Native Memory Tracking phải được bật từ lúc khởi động JVM, ví dụ bằng `-XX:NativeMemoryTracking=summary`. Việc bật theo dõi có overhead; hãy cân nhắc trước khi áp dụng rộng rãi trên hệ thống nhạy cảm về hiệu năng.

### 5.4. Rò rỉ classloader sau redeploy

Mỗi web application trong Tomcat có classloader riêng. Khi undeploy hoặc redeploy, classloader cũ chỉ được GC thu hồi nếu không còn tham chiếu từ vùng sống khác.

Các nguồn tham chiếu thường gặp gồm:

- Thread do ứng dụng tạo nhưng không dừng, đặc biệt khi thread giữ context classloader của web application.
- ThreadLocal trên thread của container còn chứa object được nạp bởi classloader cũ.
- JDBC driver, logging handler, MBean hoặc listener được đăng ký nhưng không hủy đăng ký.
- Static field trong thư viện dùng chung giữ object thuộc web application.
- Shutdown hook hoặc scheduler vẫn giữ callback của ứng dụng.

Khi dừng ứng dụng, hãy chủ động đóng connection pool, dừng executor và scheduler, hủy đăng ký listener/MBean/driver do ứng dụng đăng ký, đóng tài nguyên I/O và xóa ThreadLocal. Các cảnh báo của Tomcat về thread hoặc JDBC driver còn hoạt động khi undeploy là tín hiệu cần điều tra. Không nên chỉ tắt cảnh báo vì điều đó không giải phóng tham chiếu đang tồn tại.

## 6. Theo dõi Tomcat bằng JMX và metrics

JMX cho phép quan sát trạng thái connector, request processor, session manager và nhiều thành phần khác. Một số MBean thường dùng:

| MBean | Thuộc tính nên theo dõi | Ý nghĩa |
|---|---|---|
| `Catalina:type=ThreadPool,name="http-nio-8080"` | `currentThreadCount`, `currentThreadsBusy`, `maxThreads` | Số thread hiện có, số thread bận và giới hạn thread |
| `Catalina:type=GlobalRequestProcessor,name="http-nio-8080"` | `requestCount`, `errorCount`, `processingTime`, `maxTime` | Lượng request, lỗi và thời gian xử lý |
| `Catalina:type=Manager,context=/app,host=localhost` | `activeSessions`, `sessionCounter`, `expiredSessions`, `rejectedSessions` | Số session hiện tại, được tạo, hết hạn và bị từ chối |

Tên MBean phụ thuộc connector, host, context và phiên bản Tomcat. Hãy duyệt MBean thực tế trên môi trường đang chạy trước khi cấu hình hệ thống giám sát.

Kết hợp JMX với metrics của ứng dụng và hệ thống:

- CPU của tiến trình Java và CPU theo thread.
- Heap đã dùng, heap sau GC, Metaspace và RSS.
- Số Young GC, Full GC, tổng thời gian GC và thời gian pause.
- Số request, throughput, p95/p99 latency và error rate.
- Số thread bận, tổng thread và độ dài queue.
- Số session đang hoạt động và kích thước dữ liệu session.
- Số connection đang dùng trong JDBC pool và số connection chờ.

Bảo vệ JMX như một giao diện quản trị. Không mở cổng JMX từ xa ra mạng công cộng; giới hạn địa chỉ truy cập, bật xác thực và mã hóa theo cấu hình triển khai. Chỉ thu thập các thuộc tính cần thiết và tránh để endpoint quản trị trở thành điểm truy cập không được bảo vệ.

## 7. Quy trình xử lý sự cố thực tế

Có thể áp dụng quy trình sau cho một instance Tomcat đang có CPU cao, GC kéo dài hoặc bộ nhớ tăng liên tục:

1. **Xác nhận phạm vi:** kiểm tra một instance hay toàn bộ cụm, CPU của tiến trình hay CPU máy chủ, heap hay RSS. Ghi thời điểm và mức tải.
2. **Ghi nhận cấu hình:** lấy phiên bản JVM, tham số JVM, cấu hình connector/executor, giới hạn container và lịch sử deploy.
3. **Thu thập thread dump:** lấy ba bản cách nhau 5–10 giây. Nếu có thread CPU nóng, đối chiếu TID với `nid` và xem stack trace.
4. **Thu JFR khi CPU cao:** profile trong khoảng thời gian ngắn có tải đại diện để xác định method nóng, allocation và lock contention.
5. **Phân tích GC log:** đối chiếu pause, tần suất GC, allocation rate và lượng Old Generation còn sống sau GC.
6. **Kiểm tra object giữ lại:** chụp histogram; nếu cần và có đủ điều kiện vận hành, tạo heap dump để phân tích dominator tree và GC roots.
7. **Kiểm tra tài nguyên Tomcat:** xem thread pool, session, executor, JDBC pool, listener và trạng thái sau redeploy.
8. **Sửa nguyên nhân:** giới hạn cache/queue, sửa vòng đời ThreadLocal, đóng tài nguyên, dừng thread nền hoặc tối ưu đoạn mã tạo nhiều object.
9. **Xác minh dưới tải tương đương:** theo dõi lại CPU, pause GC, heap sau GC, RSS, số thread, session, p95/p99 latency và error rate.

Trong sự cố production nghiêm trọng, có thể cần giảm tải, drain instance hoặc mở rộng số instance để khôi phục dịch vụ. Nếu buộc phải restart, hãy thu thập bằng chứng khả thi trước khi restart vì restart có thể làm mất trạng thái heap và thread đang gây lỗi. Restart chỉ khôi phục tạm thời nếu nguyên nhân gốc vẫn còn.

## 8. Ba tình huống minh họa

### Tình huống A: CPU gần 100%, heap ổn định

Một instance Tomcat có CPU cao nhưng heap dao động trong phạm vi ổn định và GC pause ngắn. `top -H` cho thấy một request thread tiêu thụ CPU liên tục. Ba thread dump liên tiếp đều có stack ở cùng một hàm xử lý biểu thức chính quy.

Hướng xử lý là profile bằng JFR, kiểm tra đầu vào gây thời gian xử lý tăng bất thường, sau đó sửa biểu thức hoặc giới hạn kích thước đầu vào. Tăng heap hay đổi GC không giải quyết được điểm nóng CPU này.

### Tình huống B: GC liên tục và Old Generation tăng

Lưu lượng request tăng, Young GC xảy ra dày hơn và thời gian pause tăng. Sau mỗi chu kỳ, Old Generation vẫn giữ lại nhiều object hơn trước. Histogram cho thấy một cache map tăng liên tục.

Hướng xử lý là kiểm tra khóa cache, chính sách hết hạn và số entry theo thời gian. Đặt giới hạn dung lượng hoặc TTL, đồng thời xác minh cache không giữ object của request đã kết thúc. Sau khi sửa, heap sau GC cần ổn định dưới cùng mức tải.

### Tình huống C: Metaspace tăng sau mỗi lần redeploy

Heap không tăng nhiều nhưng Metaspace và số classloader tăng sau nhiều lần deploy. Log Tomcat cảnh báo thread do ứng dụng tạo vẫn còn hoạt động khi undeploy.

Hướng xử lý là tìm executor hoặc scheduler do ứng dụng khởi tạo, dừng chúng trong callback shutdown, hủy đăng ký listener và xóa ThreadLocal. Sau nhiều chu kỳ redeploy, số classloader và Metaspace cần trở về mức ổn định thay vì tăng đều.

## 9. Những sai lầm cần tránh

- **Chỉ tăng `-Xmx`:** có thể trì hoãn OOM nhưng không sửa tham chiếu bị rò rỉ, đồng thời làm giảm phần bộ nhớ dành cho native và hệ điều hành.
- **Tăng `maxThreads` khi CPU đã bão hòa:** làm tăng cạnh tranh CPU, stack memory và tải lên database hoặc dịch vụ ngoài.
- **Đổi GC theo cảm tính:** collector mới không thể tự sửa cache không giới hạn hoặc allocation bất thường.
- **Chỉ xem heap usage hiện tại:** cần xem xu hướng sau GC, Metaspace, direct/native memory và RSS.
- **Restart trước khi thu bằng chứng:** làm mất thread stack và object graph có ích cho việc tìm nguyên nhân.
- **Chạy heap dump mà không chuẩn bị:** dump có thể lớn, gây pause và chứa dữ liệu nhạy cảm.
- **Xem cảnh báo redeploy là vô hại:** thread hoặc driver còn sống có thể giữ classloader và làm Metaspace tăng qua nhiều lần deploy.

## 10. Checklist vận hành

Khi xử lý sự cố, hãy bảo đảm đã trả lời được các câu hỏi sau:

- CPU cao nằm ở tiến trình Java, GC thread hay một request thread cụ thể?
- Heap, Metaspace, direct memory và RSS đang thay đổi như thế nào?
- Heap sau GC có tăng đều qua các chu kỳ hay chỉ tăng theo tải rồi giảm?
- GC pause và tổng thời gian GC có tương quan với độ trễ request không?
- Thread pool có cạn thread hoặc có quá nhiều thread đồng thời không?
- Số session, cache entry, queue item hoặc executor task có tăng không?
- Có thread, ThreadLocal, JDBC driver hoặc listener còn sống sau redeploy không?
- Đã có thread dump, GC log, JFR hoặc heap dump đủ để kiểm chứng giả thuyết chưa?
- Sau khi sửa, các chỉ số có ổn định dưới tải tương đương và qua nhiều chu kỳ deploy không?

Một chẩn đoán tốt phải nối được triệu chứng với bằng chứng cụ thể: thread nào tiêu thụ CPU, chu kỳ GC nào gây pause, object nào giữ phần lớn heap hoặc tài nguyên nào còn tồn tại sau khi ứng dụng kết thúc. Khi có được mối liên hệ đó, việc chọn thay đổi trong mã ứng dụng, cấu hình Tomcat hay tham số JVM sẽ chính xác và dễ xác minh hơn.

