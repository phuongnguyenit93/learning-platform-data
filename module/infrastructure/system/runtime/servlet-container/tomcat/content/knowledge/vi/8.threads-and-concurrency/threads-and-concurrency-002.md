# Thread pool của Connector và Executor dùng chung

Tomcat xử lý request đồng thời bằng các worker thread. Khi một request HTTP đi vào Connector, các thành phần I/O tiếp nhận socket và chuyển công việc xử lý đến một thread trong pool. Thread đó đọc và phân tích request, gọi Catalina, chạy Filter/Servlet hoặc controller, rồi tạo response. Nếu ứng dụng xử lý đồng bộ, worker thường bị giữ cho đến khi request hoàn tất.

Mỗi Connector có thể sử dụng thread pool nội bộ của chính nó hoặc tham chiếu đến một **Executor** được khai báo trong Service. Executor có thể được nhiều Connector cùng sử dụng. Cách chọn này ảnh hưởng đến giới hạn xử lý đồng thời, mức độ cô lập tải giữa các cổng và cách điều tra khi thread bị bão hòa.

Trong vận hành Tomcat, cần phân biệt:

- **maxThreads:** giới hạn số worker thread xử lý công việc đồng thời trong pool tương ứng.
- **maxConnections:** giới hạn số kết nối mà Endpoint quản lý; đây không phải số request đồng thời.
- **acceptCount:** backlog chờ kết nối ở tầng socket khi Endpoint đạt giới hạn kết nối; đây không phải hàng đợi task của Executor.
- **maxQueueSize:** giới hạn số task chờ trong hàng đợi của StandardThreadExecutor khi dùng Executor đó.

Các giới hạn thuộc những tầng khác nhau. Tăng một giới hạn không tự động làm các tầng còn lại tăng năng lực.

## 1. Thread pool nằm ở đâu trong luồng request?

Với NIO Connector, Acceptor nhận TCP connection mới, Poller theo dõi sự kiện I/O, sau đó SocketProcessor được thực thi bởi worker thread. Worker gọi Protocol Processor để phân tích HTTP và chuyển request qua Coyote Adapter vào Catalina.

~~~text
Client
  |
  v
Connector / Endpoint
  |
  +-- Acceptor: accept TCP connection
  |
  +-- Poller: theo dõi socket readiness
          |
          v
      SocketProcessor
          |
          v
      Executor / Thread pool
          |
          v
      Protocol Processor
          |
          v
      Coyote Adapter
          |
          v
      Catalina: Engine -> Host -> Context -> Wrapper
          |
          v
      Filter -> Servlet / Controller -> Application
~~~

Thread pool giúp tái sử dụng thread thay vì tạo một thread mới cho mỗi request. Việc tái sử dụng giảm chi phí tạo/hủy thread, đồng thời cho phép giới hạn số công việc chạy đồng thời để bảo vệ CPU, heap và các dependency.

Với request xử lý đồng bộ, worker thường tiếp tục gắn với request trong lúc servlet chạy. Nếu servlet gọi database hoặc API bên ngoài theo cách blocking, worker vẫn bị giữ trong thời gian chờ đó. Khi request hoàn tất, worker quay lại pool để nhận task khác.

Không phải mỗi kết nối TCP luôn giữ một worker thread. Với NIO, socket keep-alive nhàn rỗi thường được theo dõi bằng Poller và không chiếm một worker liên tục. Vì vậy số connection có thể lớn hơn số worker thread. Điều này khác với mô hình xử lý blocking cũ, nơi một thread có thể gắn lâu hơn với một connection.

## 2. Pool mặc định của Connector

Nếu Connector không tham chiếu đến một Executor bên ngoài, Tomcat sử dụng cơ chế thực thi nội bộ của Endpoint. Connector có thể cấu hình các thuộc tính như:

- **maxThreads:** số thread xử lý request tối đa của pool nội bộ.
- **minSpareThreads:** số thread nhàn rỗi tối thiểu mà pool cố duy trì theo cơ chế của implementation.
- **maxQueueSize:** giới hạn hàng đợi task nếu thuộc tính được hỗ trợ bởi Endpoint/implementation tương ứng.

Tên thuộc tính, mặc định và mức độ hỗ trợ có thể khác giữa phiên bản Tomcat và loại Connector. Cần kiểm tra tài liệu đúng phiên bản thay vì sao chép một giá trị mặc định từ môi trường khác.

Ví dụ Connector HTTP/1.1 dùng NIO với pool nội bộ:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxThreads="200"
    minSpareThreads="25"
    maxConnections="8192"
    acceptCount="100"
    connectionTimeout="20000"
    keepAliveTimeout="15000" />
~~~

Ví dụ trên chỉ minh họa cách cấu hình. 200 worker không có nghĩa Tomcat chỉ nhận được 200 TCP connection. Endpoint NIO có thể quản lý nhiều kết nối hơn, trong khi tối đa 200 worker xử lý công việc đồng thời theo pool được cấu hình. Kết quả thực tế còn phụ thuộc các giới hạn khác, workload, phiên bản và cấu hình hệ điều hành.

### Khi nào dùng pool nội bộ?

Pool nội bộ phù hợp khi:

- Chỉ có một Connector hoặc các Connector cần mức cô lập thread riêng.
- Tải trên từng cổng khác nhau rõ rệt và cần điều chỉnh riêng.
- Muốn cấu hình đơn giản, không cần một pool chia sẻ.
- Cần tránh một Connector chiếm toàn bộ worker capacity của Connector khác.

Nhược điểm là mỗi Connector có thể duy trì pool riêng, dẫn đến tổng số thread lớn nếu có nhiều Connector. Khi nhiều Connector cùng phục vụ một workload tương tự, Executor dùng chung có thể giảm số pool cần quản lý.

## 3. Executor là gì?

Tomcat cung cấp thành phần **Executor** để quản lý một thread pool có thể được Connector tham chiếu. Implementation thường dùng là StandardThreadExecutor, triển khai interface Executor của Tomcat và cơ chế thực thi task của Java.

Executor có vòng đời do Tomcat quản lý và có thể được khai báo trong Service. Connector đặt thuộc tính executor bằng tên của Executor muốn sử dụng. Một Executor có thể được nhiều Connector trong cùng cấu hình tham chiếu, do đó tổng năng lực worker được chia sẻ.

Ví dụ:

~~~xml
<Service name="Catalina">
    <Executor
        name="tomcatWorkerPool"
        namePrefix="tomcat-worker-"
        maxThreads="200"
        minSpareThreads="25"
        maxQueueSize="1000" />

    <Connector
        port="8080"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        executor="tomcatWorkerPool"
        maxConnections="8192"
        acceptCount="100" />

    <Engine name="Catalina" defaultHost="localhost">
        <!-- Hosts -->
    </Engine>
</Service>
~~~

Executor cần được khai báo trước các Connector tham chiếu đến nó trong cấu hình Service. Tên trong thuộc tính executor phải khớp chính xác với tên Executor.

Khi Connector sử dụng Executor bên ngoài:

- Worker task của Connector được đưa vào pool được tham chiếu.
- maxThreads và minSpareThreads của pool được điều khiển tại Executor.
- Các thuộc tính thread pool nội bộ trên Connector không còn là nơi điều khiển pool được chia sẻ.
- Các thuộc tính kết nối riêng của Connector như port, maxConnections, acceptCount và timeout vẫn thuộc Connector đó.

Điều này tạo ra một ranh giới rõ ràng: Executor quản lý năng lực worker; mỗi Connector vẫn quản lý listener, connection và các chính sách protocol riêng.

## 4. Dùng chung một Executor cho nhiều Connector

Một Service có thể có HTTP Connector và HTTPS Connector cùng tham chiếu một Executor:

~~~xml
<Service name="Catalina">
    <Executor
        name="sharedWorkerPool"
        namePrefix="shared-http-"
        maxThreads="250"
        minSpareThreads="30"
        maxQueueSize="1500" />

    <Connector
        port="8080"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        executor="sharedWorkerPool"
        maxConnections="6000" />

    <Connector
        port="8443"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        SSLEnabled="true"
        executor="sharedWorkerPool"
        maxConnections="6000" />

    <Engine name="Catalina" defaultHost="localhost">
        <!-- Hosts -->
    </Engine>
</Service>
~~~

Trong ví dụ này, hai Connector có thể cùng gửi task vào pool có tối đa 250 worker thread. Đây là giới hạn tổng của Executor, không phải 250 thread cho mỗi Connector. Nếu HTTP và HTTPS cùng bận, chúng cạnh tranh sử dụng các worker đó.

### Lợi ích của Executor dùng chung

- Giảm số pool độc lập và đơn giản hóa quản lý thread.
- Cho phép chia sẻ năng lực worker giữa nhiều Connector có tải biến động.
- Tránh trường hợp một Connector giữ nhiều thread nhàn rỗi trong khi Connector khác thiếu worker.
- Tập trung quan sát pool và đặt giới hạn xử lý tổng thể.

### Rủi ro khi chia sẻ

- Một Connector có lượng request lớn hoặc request chậm có thể chiếm phần lớn worker.
- Sự cố hoặc tải đột biến ở một cổng có thể ảnh hưởng các Connector còn lại.
- Khó đảm bảo mức phục vụ riêng cho traffic quan trọng nếu không có cơ chế ưu tiên hoặc cô lập.
- Hàng đợi chung có thể khiến request từ Connector ít tải phải chờ task của Connector đang quá tải.

Nếu traffic công khai và traffic quản trị có yêu cầu độ sẵn sàng khác nhau, dùng một pool chung có thể tạo ra điểm tranh chấp. Khi cần cô lập, có thể tạo Executor riêng cho từng nhóm Connector hoặc tách instance Tomcat. Cách lựa chọn phụ thuộc yêu cầu vận hành và mức tải.

## 5. Các thuộc tính quan trọng của StandardThreadExecutor

Các thuộc tính thường được dùng để cấu hình Executor:

| Thuộc tính | Ý nghĩa |
|---|---|
| name | Tên Executor để Connector tham chiếu |
| namePrefix | Tiền tố tên worker thread, hữu ích khi đọc thread dump |
| maxThreads | Số worker thread tối đa trong pool |
| minSpareThreads | Số worker thread nhàn rỗi tối thiểu mà pool cố duy trì |
| maxQueueSize | Số task tối đa có thể chờ trong hàng đợi |
| maxIdleTime | Thời gian thread vượt mức tối thiểu có thể nhàn rỗi trước khi được thu hồi |
| prestartminSpareThreads | Có khởi tạo trước các thread tối thiểu khi Executor start hay không |
| threadPriority | Độ ưu tiên thread theo cơ chế của JVM |
| daemon | Có tạo worker thread dạng daemon hay không |

Mặc định và giá trị hợp lệ phụ thuộc phiên bản Tomcat. Ví dụ cấu hình cần được kiểm tra với tài liệu của bản Tomcat đang sử dụng.

### maxThreads

maxThreads giới hạn số task có thể chạy đồng thời trên pool. Nếu đặt quá thấp, request phải chờ dù CPU và dependency còn khả năng xử lý. Nếu đặt quá cao, nhiều request có thể đồng thời tranh CPU, heap, lock hoặc connection database, làm latency tăng và gây quá tải downstream.

### minSpareThreads

minSpareThreads giúp pool có sẵn một số worker nhàn rỗi để đáp ứng nhanh khi request đến. Đặt quá cao làm tăng số thread thường trực và bộ nhớ stack; đặt quá thấp có thể khiến pool cần tạo thêm thread khi tải tăng.

### maxQueueSize

maxQueueSize giới hạn số task được chấp nhận chờ khi worker chưa thể xử lý ngay. Hàng đợi lớn hấp thụ burst ngắn, nhưng cũng có thể làm request chờ lâu, tăng latency và giữ tài nguyên liên quan.

Hàng đợi không giới hạn có thể che giấu tình trạng thiếu năng lực xử lý. Khi tốc độ task đến liên tục cao hơn tốc độ hoàn thành, backlog tăng cho đến khi bộ nhớ hoặc timeout trở thành vấn đề.

### maxIdleTime

maxIdleTime kiểm soát thời gian thread vượt mức tối thiểu có thể tồn tại khi nhàn rỗi trước khi được thu hồi. Giá trị phù hợp cân bằng giữa khả năng đáp ứng burst và chi phí duy trì thread.

## 6. Phân biệt maxThreads, maxConnections, acceptCount và maxQueueSize

Đây là bốn tham số dễ bị nhầm lẫn nhất khi tuning Tomcat:

| Tham số | Tầng | Giới hạn điều gì? | Khi chạm giới hạn |
|---|---|---|---|
| maxConnections | Connector / Endpoint | Số kết nối đồng thời được quản lý | Kết nối mới có thể chờ trong backlog hoặc bị từ chối tùy hệ điều hành và cấu hình |
| acceptCount | Socket listen backlog | Số kết nối chờ được hệ điều hành xếp hàng khi không thể accept thêm | Client có thể chờ, timeout hoặc bị từ chối khi backlog đầy |
| maxThreads | Executor hoặc pool nội bộ | Số task xử lý đồng thời bằng worker thread | Task mới có thể phải chờ trong queue |
| maxQueueSize | Executor queue | Số task chờ thực thi | Task có thể bị từ chối khi queue đầy |

Một ví dụ:

- Tomcat quản lý 5.000 TCP connection nhờ NIO.
- Chỉ 200 worker thread đang được cấu hình để xử lý task.
- Có thể có hàng trăm request đang chờ hoặc được xử lý theo các giai đoạn khác nhau.
- Nếu 200 worker đều bận và queue đã đạt maxQueueSize, task mới không thể được nhận vào queue.
- Nếu maxConnections đã đạt, kết nối mới có thể phải chờ ở backlog hoặc bị từ chối.

Những giới hạn này không cộng thành một con số duy nhất. Chúng kiểm soát các loại tài nguyên khác nhau và cần được giám sát riêng.

## 7. Điều gì xảy ra khi pool hoặc queue bị bão hòa?

Giả sử pool có 100 worker. Nếu 100 request đều đang chạy đồng thời và mỗi request mất 2 giây, các request đến tiếp theo có thể phải đợi worker rảnh. Nếu thời gian chờ vượt timeout của client hoặc proxy, người dùng sẽ thấy request chậm hoặc lỗi timeout dù Tomcat process vẫn sống.

Khi queue đầy, Executor có thể từ chối task. Biểu hiện phía client tùy thời điểm và cách Connector xử lý lỗi: kết nối có thể bị đóng, request không nhận response hoàn chỉnh hoặc proxy ghi nhận lỗi upstream. Cần đối chiếu log Tomcat, metrics queue, rejected task và log proxy để xác định nơi kết thúc request.

Các nguyên nhân thường gặp:

- Request xử lý lâu do database query, lock hoặc API ngoài.
- Một endpoint tiêu thụ CPU cao hoặc giữ worker trong thời gian dài.
- Database connection pool nhỏ hơn số request cần truy cập đồng thời.
- Retry làm tăng request rate khi dependency đang lỗi.
- maxThreads quá thấp so với concurrency cần thiết.
- maxQueueSize quá lớn khiến request tích tụ và timeout muộn.
- Một Connector dùng chung Executor chiếm phần lớn năng lực pool.

Không nên xử lý bão hòa bằng cách tăng đồng thời cả maxThreads và maxQueueSize. Nếu nguyên nhân nằm ở database hoặc API ngoài, điều này có thể đẩy nhiều công việc hơn xuống dependency và làm sự cố lan rộng.

## 8. Sizing thread pool theo workload

Không có một con số maxThreads đúng cho mọi ứng dụng. Cần ước lượng concurrency dựa trên lưu lượng, thời gian xử lý và tỷ lệ thời gian chờ.

Một quan hệ hữu ích là định luật Little:

\[
L = \lambda \times W
\]

Trong đó:

- **L** là số request trung bình đang ở trong hệ thống.
- **λ** là tốc độ request đến, tính bằng request/giây.
- **W** là thời gian trung bình một request ở trong hệ thống, tính bằng giây.

Ví dụ, hệ thống nhận 80 request/giây và thời gian xử lý trung bình là 0,5 giây:

\[
L = 80 \times 0.5 = 40
\]

Trung bình có khoảng 40 request đang ở trong hệ thống. Đây là mức concurrency trung bình theo giả định ổn định; nó không trực tiếp quyết định maxThreads. Cần tính thêm burst, latency tail, tỷ lệ request blocking, CPU, số instance, queue và khả năng dependency.

### Các bước chọn cấu hình

1. Đo request rate theo endpoint và theo Connector.
2. Đo latency p50, p95, p99 và thời gian xử lý ứng dụng.
3. Xác định tỷ lệ thời gian CPU-bound so với thời gian chờ I/O.
4. Đo connection pool, database throughput và concurrency cho phép ở downstream.
5. Chọn maxThreads ban đầu dựa trên khả năng CPU và dependency, sau đó kiểm thử tải.
6. Đặt maxQueueSize hữu hạn phù hợp với thời gian chờ mà người dùng chấp nhận.
7. Quan sát busy threads, queue length, rejected tasks, latency và error rate.
8. Điều chỉnh từng tham số một và đo lại dưới cùng workload.

Với tác vụ CPU-bound, số worker lớn hơn số core hữu dụng nhiều lần thường không giúp tăng throughput và có thể tăng context switching. Với tác vụ I/O-bound, có thể cần nhiều worker hơn số core vì nhiều thread đang chờ I/O; tuy nhiên số lượng vẫn bị giới hạn bởi database pool, API quota, memory và timeout.

### Đừng để thread pool vượt khả năng database

Giả sử Tomcat có 300 worker nhưng DataSource chỉ có 40 connection. Nếu phần lớn request cần database, nhiều worker sẽ chờ connection. Khi đó tăng worker lên 600 có thể chỉ làm tăng số thread chờ và bộ nhớ tiêu thụ.

Cần xem xét:

- Số request đồng thời thực sự truy cập database.
- Kích thước connection pool và thời gian giữ connection.
- Query latency, lock và transaction duration.
- Tổng connection từ tất cả Tomcat instance đến database.
- Giới hạn connection của database và các ứng dụng khác.

Thread pool và connection pool là hai cơ chế độc lập nhưng có quan hệ năng lực. Nên đặt giới hạn concurrency của ứng dụng sao cho không làm downstream vượt khả năng phục vụ.

## 9. Ví dụ cấu hình nhiều Connector với pool riêng và pool chung

### Một pool riêng cho từng Connector

Nếu không đặt thuộc tính executor, mỗi Connector có thể dùng pool nội bộ:

~~~xml
<Service name="Catalina">
    <Connector
        port="8080"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        maxThreads="150"
        maxConnections="5000" />

    <Connector
        port="8443"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        SSLEnabled="true"
        maxThreads="100"
        maxConnections="3000" />

    <Engine name="Catalina" defaultHost="localhost">
        <!-- Hosts -->
    </Engine>
</Service>
~~~

HTTP và HTTPS có pool nội bộ riêng, cho phép giới hạn worker khác nhau. Đổi lại, tổng worker tiềm năng là tổng năng lực của các pool, không phải một giới hạn chung.

### Một pool dùng chung

~~~xml
<Service name="Catalina">
    <Executor
        name="commonPool"
        namePrefix="catalina-common-"
        maxThreads="220"
        minSpareThreads="30"
        maxQueueSize="1200" />

    <Connector
        port="8080"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        executor="commonPool"
        maxConnections="5000" />

    <Connector
        port="8443"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        SSLEnabled="true"
        executor="commonPool"
        maxConnections="3000" />

    <Engine name="Catalina" defaultHost="localhost">
        <!-- Hosts -->
    </Engine>
</Service>
~~~

Hai Connector cùng chia sẻ tối đa 220 worker. Cấu hình này đơn giản hóa quản lý tổng pool nhưng không tạo ra quota riêng cho từng Connector. Nếu HTTPS có tải lớn, nó có thể chiếm worker khiến HTTP phải chờ, và ngược lại.

## 10. Asynchronous Servlet và thread pool

Servlet asynchronous processing cho phép ứng dụng giải phóng worker ban đầu trong lúc chờ một công việc hoàn tất. Servlet có thể gọi startAsync, sau đó một executor của ứng dụng thực hiện tác vụ nền và cuối cùng gọi dispatch hoặc complete.

Điều này không có nghĩa công việc nền miễn phí hoặc không cần giới hạn:

- Executor của ứng dụng là pool khác với Executor của Connector, trừ khi được cấu hình tích hợp rõ ràng.
- Tạo thread mới cho mỗi tác vụ có thể gây cạn bộ nhớ và scheduler.
- Queue của tác vụ nền cần có giới hạn và chính sách từ chối.
- AsyncContext cần được hoàn tất hoặc timeout đúng cách.
- Nếu tác vụ nền gọi database, vẫn phải tính đến connection pool và khả năng downstream.

Ví dụ khái niệm:

~~~java
@WebServlet(urlPatterns = "/report", asyncSupported = true)
public class ReportServlet extends HttpServlet {
    private ExecutorService reportExecutor;

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) {
        AsyncContext async = request.startAsync();
        reportExecutor.execute(() -> {
            try {
                String result = buildReport();
                HttpServletResponse asyncResponse =
                    (HttpServletResponse) async.getResponse();
                asyncResponse.setContentType("text/plain;charset=UTF-8");
                asyncResponse.getWriter().write(result);
            } catch (Exception ex) {
                async.getRequest().getServletContext()
                    .log("Unable to build report", ex);
                HttpServletResponse asyncResponse =
                    (HttpServletResponse) async.getResponse();
                if (!asyncResponse.isCommitted()) {
                    asyncResponse.setStatus(
                        HttpServletResponse.SC_INTERNAL_SERVER_ERROR);
                }
            } finally {
                async.complete();
            }
        });
    }
}
~~~

Đây chỉ là ví dụ khái niệm để minh họa AsyncContext; code production cần xử lý exception, response state, timeout, thread safety, encoding và vòng đời Executor đầy đủ. Không tạo hoặc bỏ quên Executor mà không shutdown khi ứng dụng dừng. Cũng cần tránh ghi response sau khi async request đã timeout hoặc hoàn tất.

## 11. Monitoring và chẩn đoán thread pool

Khi kiểm tra thread pool, cần kết hợp số liệu pool với latency và dependency. Một pool có 100 busy thread chưa chắc là lỗi nếu maxThreads là 500 và latency ổn định; một pool có 50 busy thread có thể đã bão hòa nếu maxThreads là 50 và queue liên tục tăng.

Các chỉ số nên theo dõi:

| Chỉ số | Câu hỏi cần trả lời |
|---|---|
| currentThreadCount / poolSize | Hiện có bao nhiêu worker thread? |
| currentThreadsBusy / activeCount | Bao nhiêu worker đang xử lý task? |
| maxThreads | Giới hạn pool là bao nhiêu? |
| queueSize | Có bao nhiêu task đang chờ? |
| maxQueueSize | Queue có gần chạm giới hạn không? |
| completedTaskCount | Pool hoàn thành bao nhiêu task trong khoảng thời gian? |
| rejected tasks | Có task bị từ chối do pool/queue không nhận thêm được không? |
| request latency | Request chậm ở mức nào và phân vị nào tăng? |
| downstream wait | Worker chờ database/API/lock bao lâu? |

Tomcat có thể expose thông tin qua JMX. Tên MBean và thuộc tính cụ thể phụ thuộc phiên bản và loại pool; thường có MBean cho Executor hoặc ThreadPool. Có thể dùng JConsole, VisualVM hoặc hệ thống monitoring tích hợp JMX để quan sát.

Thread dump giúp hiểu worker đang làm gì:

~~~bash
jcmd <pid> Thread.print
~~~

Thay <pid> bằng PID JVM Tomcat. Khi điều tra sự cố kéo dài, lấy vài thread dump cách nhau một khoảng ngắn và so sánh:

- Nhiều thread cùng chờ cùng một JDBC pool: nghi ngờ thiếu connection hoặc query chậm.
- Nhiều thread cùng chờ một monitor: có thể có lock contention.
- Nhiều thread ở trạng thái RUNNABLE và CPU cao: kiểm tra code CPU-bound, vòng lặp hoặc serialization.
- Nhiều thread chờ socket/API: kiểm tra timeout, network và dependency.
- Nhiều worker bận nhưng queue thấp: task có thể đang chạy lâu hoặc task arrival chưa vượt năng lực.

Không chỉ nhìn tên thread để kết luận. Thread dump là ảnh chụp tại một thời điểm; cần đối chiếu stack trace, metrics, log và thời gian.

## 12. Tình huống: một Connector làm nghẽn pool dùng chung

Giả sử Service có hai Connector:

- HTTP nội bộ phục vụ health check và API quản trị.
- HTTPS công khai phục vụ người dùng.

Cả hai tham chiếu một Executor có maxThreads bằng 200. Trong giờ cao điểm, traffic HTTPS tăng mạnh. Một số endpoint thực hiện truy vấn báo cáo lâu, khiến nhiều worker bị giữ trong lúc chờ database. Health check và API quản trị dùng cùng pool nên cũng phải chờ, dù bản thân chúng rất nhẹ.

Điều tra:

1. JMX cho thấy busy threads gần 200 và queue tăng.
2. Access log cho thấy latency cao tập trung ở một số endpoint báo cáo HTTPS.
3. Thread dump cho thấy nhiều worker chờ lấy connection hoặc chờ query.
4. Database metrics cho thấy pool/DB đang bão hòa.
5. Request health check chậm vì dùng chung Executor, không phải do health endpoint tự xử lý nặng.

Các hướng xử lý có thể gồm tối ưu query và transaction, giới hạn concurrency của endpoint báo cáo, điều chỉnh DataSource theo năng lực database, và tách Executor riêng cho traffic quản trị nếu cần bảo đảm health check. Chỉ tăng maxThreads có thể làm số request đồng thời chờ database lớn hơn.

## 13. Những sai lầm thường gặp

**Nhầm maxConnections với maxThreads.** NIO có thể giữ nhiều kết nối nhàn rỗi mà không cần một worker cho mỗi connection. Hãy theo dõi connection và busy thread riêng.

**Nhầm acceptCount với queue của Executor.** acceptCount là backlog ở tầng socket; maxQueueSize là hàng đợi task trong thread pool. Hai tham số bảo vệ các tầng khác nhau.

**Đặt maxThreads rất cao để tăng throughput.** Nếu CPU hoặc database đã bão hòa, nhiều worker hơn có thể tăng contention, context switching và số request chờ downstream.

**Dùng một Executor chung mà không xét cô lập tải.** Connector có traffic lớn có thể chiếm năng lực chung và làm Connector khác bị ảnh hưởng.

**Đặt queue quá lớn để tránh rejected task.** Queue lớn có thể biến quá tải tức thời thành thời gian chờ kéo dài, làm request timeout và tiêu thụ bộ nhớ.

**Chỉ nhìn số thread mà không xem stack.** Busy thread có thể đang chạy CPU, chờ database, chờ lock hoặc chờ network. Mỗi nguyên nhân cần cách xử lý khác nhau.

**Quên Executor riêng của ứng dụng.** Thread pool do ứng dụng tạo cho AsyncContext hoặc tác vụ nền không tự động bị giới hạn bởi pool của Connector. Cần quản lý vòng đời và giới hạn riêng.

## 14. Checklist thiết kế và vận hành

1. Xác định mỗi Connector dùng pool nội bộ hay tham chiếu Executor.
2. Nếu dùng Executor chung, xác định tất cả Connector đang chia sẻ pool đó.
3. Kiểm tra maxThreads, minSpareThreads, maxQueueSize và maxIdleTime của pool thực tế.
4. Kiểm tra maxConnections và acceptCount riêng trên từng Connector.
5. Đo request rate, latency và tỷ lệ request blocking.
6. Đối chiếu worker concurrency với giới hạn DataSource, database và API ngoài.
7. Theo dõi busy threads, queue, completed tasks, rejected tasks và thread dump.
8. Cân nhắc pool riêng nếu cần cô lập traffic hoặc bảo vệ endpoint quan trọng.
9. Thay đổi từng tham số dựa trên workload kiểm thử, không dựa trên một con số mặc định.
10. Kiểm tra lại latency, throughput, error rate, CPU, heap và dependency sau mỗi lần tuning.

## Kết luận

Connector có thể dùng thread pool nội bộ hoặc tham chiếu một Executor do Service quản lý. Executor dùng chung cho phép nhiều Connector chia sẻ một giới hạn worker tổng, giúp tận dụng tài nguyên nhưng cũng tạo ra cạnh tranh và khả năng ảnh hưởng chéo giữa các cổng. Khi vận hành, cần phân biệt maxThreads, maxConnections, acceptCount và maxQueueSize; đo busy worker, queue, request latency và thời gian chờ dependency. Cấu hình thread pool tốt phải cân bằng năng lực xử lý của Tomcat với CPU, bộ nhớ, database và các dịch vụ phía sau, đồng thời bảo đảm mức cô lập phù hợp giữa các loại traffic.
