# Quan sát thread pool với tác vụ nhanh và tác vụ chặn

Thread pool của Apache Tomcat quyết định có bao nhiêu request đồng bộ được xử lý cùng lúc trên một Connector hoặc một Executor dùng chung. Khi các request hoàn thành nhanh, worker thread được trả lại pool để phục vụ request tiếp theo. Khi request chờ cơ sở dữ liệu, gọi HTTP service khác, giữ khóa hoặc thực hiện một thao tác chặn lâu, worker thread vẫn bị chiếm dụng trong thời gian chờ. Nếu nhiều request cùng chặn, pool có thể cạn worker dù CPU còn nhàn rỗi; lúc đó cả request nhanh cũng phải chờ.

Bài thực hành này tạo hai endpoint có hành vi khác nhau, quan sát thread pool qua JMX, tạo tải có kiểm soát và đối chiếu số liệu với thread dump. Mục tiêu là nhận ra sự khác biệt giữa tải xử lý nhanh, tải chặn I/O và tình trạng bão hòa worker thread, từ đó chọn đúng hướng điều tra và điều chỉnh.

## 1. Mô hình xử lý request trong Tomcat

Với HTTP NIO Connector, Tomcat có thể theo dõi nhiều kết nối socket bằng poller. Khi dữ liệu của một request sẵn sàng để xử lý, request được đưa tới worker thread. Với Servlet xử lý đồng bộ, worker thread thực thi chuỗi filter và servlet, gọi các thành phần nghiệp vụ, ghi response rồi mới quay lại pool. Nếu servlet gọi JDBC đồng bộ hoặc chờ một HTTP client đồng bộ, worker thread vẫn bị giữ trong lúc chờ.

Một kết nối HTTP keep-alive đang nghỉ giữa hai request không đồng nghĩa với một worker thread đang bị chiếm. NIO có thể duy trì nhiều kết nối hơn số worker thread. Vì vậy, không được dùng số kết nối TCP thay cho số request đang chiếm worker.

| Khái niệm | Ý nghĩa khi quan sát |
|---|---|
| `maxThreads` | Giới hạn số worker thread của Connector hoặc Executor xử lý request |
| `currentThreadCount` | Số worker thread hiện có trong pool |
| `currentThreadsBusy` | Số worker thread đang bận xử lý công việc tại thời điểm lấy mẫu |
| `maxConnections` | Giới hạn số kết nối đồng thời mà Connector có thể quản lý; không phải giới hạn worker thread |
| `acceptCount` | Độ dài hàng đợi kết nối chờ được chấp nhận khi năng lực xử lý đã chạm giới hạn; hành vi cuối cùng còn phụ thuộc hệ điều hành và Connector |
| `requestCount` | Tổng số request đã xử lý kể từ khi bộ đếm được khởi tạo |
| `processingTime` | Tổng thời gian xử lý request tích lũy, tính bằng mili giây |
| `maxTime` | Thời gian xử lý lớn nhất đã ghi nhận kể từ khi bộ đếm được khởi tạo |

`currentThreadsBusy` là một số đo tức thời. Nó không cho biết request nào đang giữ thread hoặc đã chờ bao lâu. Cần ghép số liệu này với throughput, latency phía client, log ứng dụng và thread dump.

## 2. Tạo endpoint nhanh và endpoint chặn

Tạo một Servlet chỉ dùng trong môi trường lab. Endpoint `/lab/fast` trả lời ngay; endpoint `/lab/block?ms=5000` gọi `Thread.sleep()` để mô phỏng một request đồng bộ giữ worker thread trong khoảng thời gian xác định. Thời gian chặn được giới hạn tối đa 10 giây để tránh tạo tải không kiểm soát.

Ví dụ sau dùng Jakarta Servlet API, phù hợp với Tomcat 10.1 và Tomcat 11:

```java
package example.lab;

import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.util.concurrent.TimeUnit;

@WebServlet(name = "ThreadPoolLabServlet", urlPatterns = "/lab/*")
public class ThreadPoolLabServlet extends HttpServlet {

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws ServletException, IOException {

        String path = request.getPathInfo();
        long delayMs;

        if ("/fast".equals(path)) {
            delayMs = 0;
        } else if ("/block".equals(path)) {
            String rawDelay = request.getParameter("ms");
            try {
                delayMs = rawDelay == null ? 5000L : Long.parseLong(rawDelay);
            } catch (NumberFormatException ex) {
                response.sendError(HttpServletResponse.SC_BAD_REQUEST,
                        "ms must be an integer");
                return;
            }
            if (delayMs < 0 || delayMs > 10000) {
                response.sendError(HttpServletResponse.SC_BAD_REQUEST,
                        "ms must be between 0 and 10000");
                return;
            }
        } else {
            response.sendError(HttpServletResponse.SC_NOT_FOUND);
            return;
        }

        long started = System.nanoTime();
        if (delayMs > 0) {
            try {
                Thread.sleep(delayMs);
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                response.sendError(HttpServletResponse.SC_SERVICE_UNAVAILABLE,
                        "request interrupted");
                return;
            }
        }

        long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - started);
        response.setStatus(HttpServletResponse.SC_OK);
        response.setContentType("text/plain;charset=UTF-8");
        response.setHeader("Cache-Control", "no-store");
        response.getWriter().printf(
                "path=%s delayMs=%d elapsedMs=%d thread=%s%n",
                path, delayMs, elapsedMs, Thread.currentThread().getName());
    }
}
```

Với Tomcat 9, thay các import `jakarta.servlet.*` bằng `javax.servlet.*` và dùng phiên bản Servlet API tương ứng. Đặt ứng dụng trong context riêng, ví dụ `/thread-lab`, rồi kiểm tra thủ công:

```bash
curl -i http://127.0.0.1:8080/thread-lab/lab/fast
curl -i "http://127.0.0.1:8080/thread-lab/lab/block?ms=3000"
```

Response của endpoint chặn phải mất xấp xỉ thời gian yêu cầu cộng overhead xử lý. Tên thread trong response giúp liên hệ request với thread name trong thread dump. Endpoint này chỉ mô phỏng thời gian giữ worker; nó không mô phỏng đầy đủ JDBC, network timeout hay contention của một dependency thật.

**Giới hạn an toàn của lab:** không triển khai Servlet này trên hệ thống production hoặc public Internet. Chỉ chạy trên máy thử nghiệm, giới hạn tải và gỡ endpoint sau khi hoàn tất. Không tạo vòng lặp vô hạn hoặc cho client tự yêu cầu thời gian chặn không giới hạn.

## 3. Cấu hình thread pool cho phép đo

Để kết quả dễ nhìn, cấu hình lab dùng pool nhỏ với 20 worker. Khi 20 request chặn cùng lúc, ta có thể thấy `currentThreadsBusy` tiến sát giới hạn. Con số này chỉ dành cho môi trường thử nghiệm; không lấy 20 làm cấu hình production.

### Dùng Executor dùng chung

Trong `conf/server.xml`, khai báo Executor trước Connector tham chiếu đến nó:

```xml
<Service name="Catalina">
    <Executor
        name="labExecutor"
        namePrefix="lab-exec-"
        maxThreads="20"
        minSpareThreads="5" />

    <Connector
        executor="labExecutor"
        port="8080"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        connectionTimeout="20000"
        maxConnections="1000"
        acceptCount="50" />

    <!-- Engine và Host của cấu hình hiện tại nằm ở đây. -->
</Service>
```

Giữ nguyên cấu trúc `Engine` và `Host` đang có trong file thật; đoạn trên chỉ minh họa vị trí và thuộc tính cần quan sát. Khi Connector dùng Executor, giới hạn worker được đặt ở Executor. Không dựa vào `maxThreads` đặt trên Connector để điều khiển pool dùng chung.

### Dùng pool riêng của Connector

Nếu không cần chia sẻ worker giữa nhiều Connector, có thể cấu hình trực tiếp:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxThreads="20"
    minSpareThreads="5"
    maxConnections="1000"
    acceptCount="50"
    connectionTimeout="20000" />
```

Chọn một trong hai cách cho lab. Không tạo Executor rồi đồng thời kỳ vọng `maxThreads` trên Connector sẽ điều khiển cùng pool. Sau khi sửa `server.xml`, khởi động lại Tomcat theo quy trình của môi trường và xác nhận log cho biết Connector đã khởi tạo thành công.

`maxThreads`, `maxConnections` và `acceptCount` điều khiển các giới hạn khác nhau. Tăng `maxConnections` không làm tăng số worker. Tăng `acceptCount` chỉ cho phép thêm kết nối chờ trong một số tình huống, không làm request được xử lý nhanh hơn. Hàng đợi lớn có thể biến lỗi từ từ chối sớm thành latency kéo dài.

## 4. Quan sát bằng JMX

Tomcat công bố các MBean để theo dõi thread pool và bộ đếm request. Trong lab trên cùng máy, có thể mở `jconsole` hoặc VisualVM bằng cùng tài khoản hệ điều hành chạy Tomcat và kết nối tới tiến trình JVM local. Local attach thường thuận tiện hơn việc mở cổng JMX từ xa.

Trong cây MBeans, tìm domain `Catalina` và kiểm tra các nhóm sau. Tên `name` phụ thuộc protocol handler, port và cách đặt tên Connector; ví dụ dưới đây minh họa một HTTP NIO Connector ở port 8080.

| MBean thường gặp | Thuộc tính cần xem | Cách dùng |
|---|---|---|
| `Catalina:type=ThreadPool,name="http-nio-8080"` | `maxThreads`, `currentThreadCount`, `currentThreadsBusy` | Đánh giá worker hiện có, worker bận và giới hạn pool |
| `Catalina:type=GlobalRequestProcessor,name="http-nio-8080"` | `requestCount`, `processingTime`, `maxTime`, `errorCount`, `bytesReceived`, `bytesSent` | Theo dõi lưu lượng, thời gian xử lý tích lũy và lỗi |
| `Catalina:type=Executor,name="labExecutor"` | Các thuộc tính pool được công bố như `activeCount`, `poolSize`, `maxThreads`, `completedTaskCount` | Quan sát Executor dùng chung; thuộc tính cụ thể phụ thuộc phiên bản |

Nếu Connector dùng Executor, hãy quan sát MBean của Executor tương ứng. Một số thuộc tính hoặc ObjectName có thể khác giữa phiên bản Tomcat và loại Connector. Mở MBean descriptor của tiến trình đang chạy để xác nhận thuộc tính thực sự được công bố; không giả định mọi phiên bản đều có cùng danh sách.

Không mở JMX remote không xác thực ra mạng. Nếu cần giám sát từ xa, cấu hình xác thực, TLS, firewall và quyền truy cập theo hướng dẫn của JDK; chỉ cho phép hệ thống giám sát tin cậy kết nối. Không đưa mật khẩu JMX vào file cấu hình được commit.

### Các phép tính hữu ích

Lấy mẫu các gauge mỗi 1–5 giây và lưu timestamp. Với `maxThreads` lớn hơn 0:

\[
\text{busyRatio} = \frac{\text{currentThreadsBusy}}{\text{maxThreads}} \times 100\%
\]

Để tính throughput trong một cửa sổ thời gian, lấy hiệu hai mẫu `requestCount`:

\[
\text{requestsPerSecond} =
\frac{\Delta \text{requestCount}}{\Delta t_{seconds}}
\]

`processingTime` là bộ đếm thời gian tích lũy theo mili giây. Có thể ước tính thời gian xử lý trung bình của các request hoàn tất trong cửa sổ:

\[
\text{meanProcessingMs} =
\frac{\Delta \text{processingTime}}{\Delta \text{requestCount}}
\]

Chỉ tính khi `ΔrequestCount` lớn hơn 0 và hai bộ đếm được lấy từ cùng một Connector trong cùng khoảng thời gian. Đây là trung bình trong cửa sổ, không phải p95 hoặc p99. `maxTime` thường là giá trị lớn nhất kể từ khi bộ đếm khởi tạo, nên không dùng nó làm latency hiện tại. Để biết phân vị latency, cần metric histogram từ ứng dụng, reverse proxy hoặc hệ thống APM.

`busyRatio` cao liên tục là dấu hiệu pool có ít headroom, nhưng một mẫu cao ngắn không đủ kết luận sự cố. Hãy đối chiếu thời gian duy trì, request rate, latency và loại stack trace của worker thread.

## 5. Chạy thử nghiệm tải có kiểm soát

Cài một công cụ tạo tải như `hey` trên máy lab. Chạy các lệnh sau từ terminal có thể truy cập ứng dụng. Thay URL theo context path thực tế.

### Thử A — chỉ có tác vụ nhanh

```bash
hey -n 1000 -c 10 http://127.0.0.1:8080/thread-lab/lab/fast
```

Trong khi chạy, quan sát `currentThreadsBusy`, `currentThreadCount`, `requestCount` và latency phía client. Với endpoint không có dependency chậm, worker thường được trả lại pool nhanh; số worker bận tăng giảm theo tải. Không yêu cầu số liệu phải bằng 0 vì phép đo và xử lý HTTP vẫn cần thời gian.

### Thử B — chỉ có tác vụ chặn

```bash
hey -n 100 -c 20 "http://127.0.0.1:8080/thread-lab/lab/block?ms=5000"
```

Với `maxThreads=20`, 20 request đầu có thể chiếm gần hết worker trong khoảng năm giây. Khi đó `currentThreadsBusy` tiến sát 20; `currentThreadCount` có thể tăng tới giới hạn. Các request còn lại phải đợi được xử lý hoặc chịu tác động của giới hạn kết nối và hàng đợi. Throughput bị chi phối bởi thời gian giữ worker, không phải chỉ bởi tốc độ CPU.

### Thử C — tác vụ nhanh chạy cùng tác vụ chặn

Khởi chạy lệnh chặn trong một terminal:

```bash
hey -n 100 -c 20 "http://127.0.0.1:8080/thread-lab/lab/block?ms=5000"
```

Ngay sau đó, chạy request nhanh ở terminal thứ hai:

```bash
hey -n 200 -c 5 http://127.0.0.1:8080/thread-lab/lab/fast
```

So sánh latency của endpoint nhanh với thử nghiệm A. Nếu worker đã bị các request chặn chiếm hết, request nhanh có thể chờ dù bản thân endpoint chỉ cần rất ít thời gian CPU. Đây là biểu hiện điển hình của head-of-line waiting ở tầng worker pool: công việc nhanh bị trì hoãn bởi các request đang giữ worker.

### Thử D — lặp lại sau khi tải chặn kết thúc

Chạy lại lệnh thử A. `currentThreadsBusy` cần giảm khi các request chặn kết thúc và latency endpoint nhanh trở về gần baseline. Nếu số worker bận không giảm, kiểm tra request chưa kết thúc, tác vụ nền dùng chung Executor hoặc thread bị mắc ở dependency khác.

Ghi kết quả vào bảng sau thay vì chỉ nhìn một ảnh chụp JConsole:

| Lần chạy | Tải | Busy threads cao nhất | Throughput | Latency endpoint nhanh | Nhận xét |
|---|---|---:|---:|---:|---|
| A | Chỉ `/fast` | Ghi số đo | Ghi số đo | Ghi p50/p95 nếu có | Baseline |
| B | Chỉ `/block` | Ghi số đo | Ghi số đo | Không áp dụng | Worker bị giữ |
| C | `/block` và `/fast` đồng thời | Ghi số đo | Ghi số đo | Ghi số đo | Xác định ảnh hưởng chéo |
| D | `/fast` sau khi dừng tải chặn | Ghi số đo | Ghi số đo | Ghi số đo | Xác nhận hồi phục |

Không coi các giá trị trong ví dụ cấu hình là mục tiêu hiệu năng. Kết quả phụ thuộc CPU, JDK, cấu hình Connector, hệ điều hành và công cụ tạo tải. Chỉ chạy đủ tải trong một môi trường cô lập, đặt giới hạn số request và dừng ngay nếu máy lab ảnh hưởng tới hệ thống khác.

## 6. Đối chiếu metric với thread dump

Metric cho biết pool đang bận; thread dump giúp biết worker đang làm gì. Lấy PID của tiến trình Tomcat và dùng `jcmd` từ JDK tương ứng:

```bash
jcmd <PID> Thread.print -l
```

Trên Windows có thể gọi `jcmd.exe` trong PowerShell. Nếu không có `jcmd`, dùng `jstack -l <PID>`. Lấy một vài dump cách nhau vài giây trong lúc tải đang diễn ra để biết thread có tiến triển hay đứng ở cùng một stack frame. Một dump duy nhất chỉ là ảnh chụp tại một thời điểm.

Tìm các thread có tên prefix của pool, ví dụ `lab-exec-` hoặc `http-nio-8080-exec-`. Đối chiếu thread name trong response `/lab/block` với stack trace tương ứng.

| Trạng thái hoặc stack thường gặp | Diễn giải cần kiểm tra |
|---|---|
| `TIMED_WAITING` tại `Thread.sleep` | Endpoint lab đang chủ động giữ worker để mô phỏng tác vụ chặn |
| `RUNNABLE` trong mã ứng dụng hoặc thư viện tính toán | Có thể đang tiêu thụ CPU; xác minh bằng CPU profile và nhiều thread dump |
| `BLOCKED` khi vào `synchronized` | Thread đang chờ monitor; tìm thread giữ monitor và vùng mã gây contention |
| `WAITING` hoặc `TIMED_WAITING` tại `Future.get`, semaphore hoặc queue | Worker có thể đang chờ một công việc khác hoặc giới hạn tài nguyên |
| Stack nằm trong JDBC driver hoặc socket read | Có thể đang đợi database/network; kiểm tra timeout, connection pool và dependency |
| Nhiều thread cùng chờ một pool connection | Kiểm tra số connection khả dụng, thời gian giữ connection và transaction |

`RUNNABLE` trong Java thread dump không luôn có nghĩa thread đang sử dụng CPU liên tục; một số lời gọi native hoặc socket có thể hiển thị trạng thái này tùy JVM và driver. Dùng CPU profile, OS metrics và nhiều dump để kết luận. Nếu nhiều worker lặp lại cùng stack chờ database, tăng `maxThreads` có thể chỉ làm tăng số request đồng thời đang chờ database.

## 7. Phân biệt bão hòa thread pool với các nút thắt khác

| Quan sát | Khả năng | Hướng điều tra tiếp |
|---|---|---|
| `currentThreadsBusy` gần `maxThreads` liên tục, latency tăng, throughput chững | Worker pool bão hòa | Thread dump, thời gian dependency, queue và request nào giữ worker |
| Busy cao, CPU thấp | Nhiều worker đang chờ I/O, lock hoặc pool khác | JDBC, HTTP client, DNS, file I/O, monitor và timeout |
| Busy cao, CPU cao | Công việc CPU-bound hoặc GC ảnh hưởng | CPU profile, GC log, allocation và mã xử lý nóng |
| Busy thấp nhưng latency client cao | Nút thắt có thể nằm ngoài worker pool hoặc chỉ xảy ra ở một phần request | Reverse proxy, network, TLS, client, async completion và metric theo route |
| `currentThreadCount` cao nhưng `currentThreadsBusy` thấp | Pool giữ các worker rảnh để tái sử dụng | Đây thường là trạng thái bình thường; xem busy ratio và latency |
| `requestCount` tăng nhưng lỗi 5xx cũng tăng | Request vẫn được nhận nhưng xử lý thất bại | Phân loại lỗi ứng dụng, dependency, timeout và từ chối do quá tải |
| Busy giảm sau khi tải dừng nhưng latency không hồi phục | Có thể còn backlog ở tầng khác hoặc dependency chưa hồi phục | Kiểm tra queue, connection pool, circuit breaker và proxy |

Đừng kết luận bão hòa chỉ vì `currentThreadCount` bằng `maxThreads`. Pool có thể tạo đủ worker rồi giữ chúng rảnh. Dấu hiệu quan trọng hơn là `currentThreadsBusy` duy trì gần giới hạn đồng thời với latency tăng hoặc request bị xếp hàng.

## 8. Thử với dependency chặn thực tế

`Thread.sleep()` giúp tái tạo việc giữ worker một cách có kiểm soát, nhưng production thường chặn ở dependency. Có thể thay endpoint lab bằng một trong các tình huống sau trong môi trường staging:

- **JDBC:** gọi một truy vấn có thời gian thực thi được kiểm soát; ghi nhận thời gian lấy connection, thời gian query và thời gian trả connection. Cấu hình query timeout, transaction timeout và connection pool timeout.
- **HTTP client:** gọi một mock service cố ý phản hồi chậm; đặt connect timeout, response/read timeout và deadline tổng. Dùng connection pool có giới hạn.
- **Khóa:** tạo contention trên một khóa dùng chung trong bài thử riêng; thu thread dump để xác định monitor owner và thời gian giữ khóa.
- **File hoặc object storage:** dùng dữ liệu thử nghiệm có kích thước cố định; đo thời gian I/O và kiểm tra timeout/cancel.

Ghi riêng thời gian chờ lấy tài nguyên và thời gian thực hiện thao tác. Ví dụ với JDBC, thời gian request có thể gồm thời gian chờ connection, thời gian database chạy query và thời gian serialize response. Nếu chỉ nhìn tổng thời gian Servlet, ta không biết phần nào cần tối ưu.

Đặt timeout theo một ngân sách nhất quán: thời gian chờ dependency phải nhỏ hơn deadline của request; timeout ở reverse proxy phải đủ lớn để nhận phản hồi lỗi có kiểm soát nhưng không giữ kết nối vô hạn. Khi timeout xảy ra, hủy công việc phía dưới nếu thư viện hỗ trợ và luôn trả connection về pool trong `finally` hoặc cơ chế quản lý tài nguyên tương đương.

## 9. Tác động của Servlet asynchronous processing

Servlet async cho phép container kết thúc lần gọi servlet ban đầu mà không phải giữ worker thread suốt toàn bộ thời gian chờ. Ứng dụng gọi `request.startAsync()`, đăng ký listener và hoàn tất bằng `AsyncContext.complete()` hoặc dispatch khi có kết quả. Cơ chế này hữu ích khi request phải chờ một sự kiện bất đồng bộ.

Async không tự biến lời gọi chặn thành non-blocking. Nếu ứng dụng đưa tác vụ JDBC hoặc HTTP client đồng bộ vào một worker khác rồi để worker đó chờ, thread của executor ứng dụng vẫn bị chiếm. Nếu executor không giới hạn, hệ thống có thể chuyển vấn đề cạn thread từ Tomcat sang một pool khác. Cần giới hạn queue, số worker, thời gian chờ và hành vi từ chối công việc ở mọi pool.

Khi dùng async, đo cả thời gian từ lúc nhận request đến lúc response hoàn tất. `currentThreadsBusy` của Tomcat có thể thấp trong lúc request async đang chờ, nhưng request vẫn tiêu thụ connection, bộ nhớ, state và tài nguyên ở dependency. Vì vậy, metric thread pool cần đi cùng số request async đang hoạt động, timeout, completion, queue và connection.

## 10. Điều chỉnh thread pool dựa trên bằng chứng

Không tăng `maxThreads` ngay khi thấy busy ratio cao. Trước tiên xác định worker đang dùng CPU hay chờ dependency. Tăng worker có thể giúp khi ứng dụng có đủ CPU và downstream capacity để xử lý thêm request; nó có thể làm tình hình xấu hơn nếu database, HTTP service hoặc connection pool đã đạt giới hạn.

Một cách đánh giá có hệ thống:

1. Đo baseline dưới tải đại diện: throughput, p50/p95/p99 latency, busy threads, CPU, heap/GC và số connection đang dùng.
2. Dùng thread dump hoặc profiler để xác định thời gian nằm trong xử lý CPU, chờ lock hay chờ I/O.
3. Kiểm tra giới hạn downstream: kích thước JDBC pool, giới hạn connection của database, HTTP client pool, rate limit và timeout.
4. Thay đổi một tham số mỗi lần trong staging. Tăng hoặc giảm worker theo bước nhỏ và lặp lại cùng workload.
5. Chọn cấu hình có throughput ổn định và latency đạt SLO, còn headroom cho spike và tác vụ nội bộ.
6. Triển khai canary, theo dõi metric và giữ phương án rollback cấu hình.

Định luật Little có thể giúp ước lượng số request đồng thời trung bình: \(L = \lambda W\), trong đó \(L\) là số công việc trung bình trong hệ thống, \(\lambda\) là throughput và \(W\) là thời gian trung bình trong hệ thống. Đây là quan hệ ở trạng thái ổn định, không phải công thức chọn `maxThreads` trực tiếp. Nếu thời gian chờ dependency tăng, số request đồng thời cần tài nguyên cũng tăng dù throughput không đổi.

Không dùng `maxThreads` lớn tùy tiện để che một dependency chậm. Một pool quá lớn có thể tăng context switching, heap dành cho stack, số connection đồng thời và áp lực lên database. Đặt timeout hữu hạn và backpressure ở đúng tầng thường hiệu quả hơn việc mở rộng vô hạn số worker.

## 11. Lỗi thường gặp khi đo

- **Chạy tải và xem metric ở hai Connector khác nhau:** request được gửi qua port hoặc proxy khác nhưng đang quan sát MBean của Connector khác. Xác minh port, protocol và ObjectName.
- **Dùng Executor dùng chung nhưng chỉ nhìn ThreadPool MBean của Connector:** worker thực tế thuộc Executor. Quan sát MBean Executor và xác nhận tên prefix trong thread dump.
- **Đo một mẫu rồi kết luận:** `currentThreadsBusy` dao động nhanh. Lưu chuỗi thời gian và đối chiếu với latency.
- **Chỉ nhìn CPU:** worker chờ socket hoặc database vẫn chiếm thread dù CPU thấp.
- **Chỉ nhìn `maxTime`:** đây là cực đại tích lũy, không cho biết phân vị hoặc latency hiện tại.
- **Dùng `acceptCount` như thread queue size:** đây là cấu hình hàng đợi kết nối ở tầng Connector/hệ điều hành, không phải metric số request đang đợi trong ứng dụng.
- **Tạo tải quá lớn:** công cụ load test có thể làm cạn CPU, socket hoặc port ephemeral của chính máy phát tải. Kiểm tra máy phát tải và chạy tăng dần.
- **Để endpoint chặn tồn tại sau lab:** endpoint mô phỏng có thể bị lạm dụng để chiếm worker. Gỡ code hoặc giới hạn truy cập sau khi hoàn tất.

## 12. Bài thực hành và tiêu chí hoàn thành

Thực hiện các bước sau trên một instance Tomcat riêng:

1. Triển khai Servlet lab và xác nhận `/lab/fast` trả lời ngay, `/lab/block?ms=3000` chờ khoảng ba giây.
2. Cấu hình pool 20 worker và quan sát đúng MBean của Connector hoặc Executor.
3. Chạy thử A để lấy baseline cho endpoint nhanh.
4. Chạy thử B và ghi lại thời điểm `currentThreadsBusy` tiến sát `maxThreads`.
5. Trong lúc thử B còn chạy, thực hiện thử C để so sánh latency của endpoint nhanh.
6. Lấy ít nhất hai thread dump trong lúc worker bận; xác định các thread đang ở `Thread.sleep` và đối chiếu tên thread trong response.
7. Chờ tải kết thúc, chạy thử D và xác nhận pool hồi phục.
8. Thử tăng pool một bước nhỏ trong staging, lặp lại workload và đánh giá cả throughput, latency, CPU cùng tài nguyên downstream.
9. Gỡ Servlet lab hoặc khóa endpoint khỏi môi trường sau khi hoàn tất.

Bài thực hành đạt yêu cầu khi người học giải thích được vì sao endpoint nhanh bị chậm khi worker bị tác vụ chặn chiếm dụng; phân biệt được `currentThreadCount`, `currentThreadsBusy`, `maxThreads`, `maxConnections` và `acceptCount`; đọc được MBean phù hợp; liên hệ metric với stack trace; và đề xuất được cách xử lý dựa trên nguyên nhân thay vì chỉ tăng thread count.

## 13. Checklist vận hành

- [ ] Đã xác định Connector, protocol handler và Executor thực tế đang phục vụ request.
- [ ] Đã ghi lại `maxThreads`, `currentThreadCount`, `currentThreadsBusy`, `maxConnections` và `acceptCount` đúng ngữ cảnh.
- [ ] Đã lấy mẫu JMX liên tục, có timestamp và biết bộ đếm nào là gauge, bộ đếm nào là cumulative.
- [ ] Đã đo throughput và latency phía client cùng thời điểm với busy threads.
- [ ] Đã lấy nhiều thread dump và phân loại CPU, lock, JDBC, socket hoặc queue wait.
- [ ] Đã kiểm tra timeout và giới hạn của dependency trước khi tăng worker.
- [ ] Đã đánh giá tác động của Executor dùng chung tới các Connector khác.
- [ ] Đã chạy thử thay đổi trong staging và có canary/rollback.
- [ ] Đã gỡ endpoint mô phỏng hoặc khóa truy cập sau lab.

## Tài liệu tham khảo

- [Apache Tomcat 10.1 — HTTP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html) — `maxThreads`, `maxConnections`, `acceptCount` và cấu hình HTTP Connector.
- [Apache Tomcat 10.1 — Executor](https://tomcat.apache.org/tomcat-10.1-doc/config/executor.html) — cấu hình thread pool dùng chung giữa các Connector.
- [Apache Tomcat 10.1 — JMX Proxy Servlet](https://tomcat.apache.org/tomcat-10.1-doc/manager-howto.html#JMX_Proxy_Servlet) — truy cập MBean và các thuộc tính quản trị của Tomcat.
- [Jakarta Servlet 6.0 Specification](https://jakarta.ee/specifications/servlet/6.0/) — vòng đời request, Servlet asynchronous processing và API Servlet.
- [Java `Thread` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Thread.html) — trạng thái thread, `sleep()` và xử lý interrupt.
- [Java `jcmd` documentation](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jcmd.html) — thu thập chẩn đoán từ tiến trình JVM.
