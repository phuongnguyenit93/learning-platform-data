# Blocking I/O trong Servlet trên nền Connector non-blocking

Apache Tomcat có thể dùng NIO Connector để theo dõi nhiều kết nối mạng bằng Poller/Selector mà không cần giữ một thread riêng cho mỗi socket đang idle. Tuy nhiên, chữ “non-blocking” ở tên Connector không có nghĩa toàn bộ request/response đều non-blocking. Với NIO/NIO2 HTTP Connector tiêu chuẩn, Tomcat đọc request headers theo cách non-blocking và chờ request keep-alive tiếp theo theo cách non-blocking, nhưng đọc request body và ghi response headers/body vẫn là các thao tác blocking ở Connector. Khi request được chuyển vào ứng dụng, phương thức `doGet()`, `doPost()` hoặc service layer cũng có thể gọi JDBC, HTTP client hoặc file API blocking và giữ worker thread.

Đây là điểm quan trọng khi vận hành Tomcat: **Connector non-blocking ở tầng socket và Servlet blocking ở tầng xử lý ứng dụng là hai đặc tính khác nhau**. NIO giúp Tomcat quản lý kết nối hiệu quả; Async Servlet và non-blocking I/O API giúp ứng dụng giảm thời gian giữ request thread khi phải chờ dữ liệu. Muốn chọn đúng cơ chế, cần biết chính xác thread đang bị giữ ở tầng nào.

## 1. Blocking I/O và non-blocking I/O

### 1.1. Blocking I/O là gì?

Với thao tác I/O blocking, thread gọi hàm sẽ chờ cho tới khi thao tác có thể tiếp tục hoặc hoàn tất theo hợp đồng của API. Trong thời gian chờ, thread không thể xử lý một request khác.

Ví dụ trong Servlet:

```java
protected void doPost(HttpServletRequest request,
                      HttpServletResponse response) throws IOException {
    try (InputStream input = request.getInputStream()) {
        byte[] buffer = new byte[8192];
        int length;

        while ((length = input.read(buffer)) != -1) {
            processChunk(buffer, length);
        }
    }
}
```

`InputStream.read()` có thể chờ nếu client chưa gửi đủ dữ liệu tiếp theo. Nếu client upload chậm, thread đang chạy `doPost()` có thể bị giữ trong thời gian dài. Tương tự, `OutputStream.write()` có thể phải chờ khi client nhận dữ liệu chậm và bộ đệm ghi không còn chỗ.

Blocking I/O không phải lúc nào cũng xấu. Với request ngắn, thao tác nhanh và tải ổn định, mã blocking thường dễ đọc, dễ debug và đủ hiệu quả. Vấn đề xuất hiện khi nhiều request cùng chờ I/O lâu, khiến thread pool của Tomcat bị chiếm hết.

### 1.2. Non-blocking I/O là gì?

Với non-blocking I/O, thao tác đọc hoặc ghi chỉ được thực hiện khi dữ liệu hoặc khả năng ghi đã sẵn sàng. Nếu chưa sẵn sàng, thread không phải đứng chờ; thành phần quản lý I/O sẽ thông báo khi trạng thái thay đổi để ứng dụng tiếp tục xử lý.

Một mô hình đơn giản:

```text
Blocking:
Request thread -> read() -> chờ dữ liệu -> xử lý tiếp -> trả response

Non-blocking:
Request thread -> đăng ký listener -> trả thread về pool
                                      |
                                      v
                               Dữ liệu sẵn sàng
                                      |
                                      v
                               Callback được gọi
                                      |
                                      v
                                Đọc/ghi tiếp
```

Non-blocking không có nghĩa thao tác tự hoàn tất nhanh hơn. Nó thay đổi cách thread chờ: thay vì giữ một thread trong lúc chờ, ứng dụng đăng ký sự kiện và tiếp tục khi có thể đọc/ghi. Công việc CPU hoặc một lời gọi JDBC blocking vẫn cần tài nguyên xử lý riêng.

### 1.3. Phân biệt ba lớp thường bị nhầm

| Lớp | Cơ chế | Ví dụ |
|---|---|---|
| Network Connector | NIO Selector/Poller theo dõi socket có thể đọc/ghi | `Http11NioProtocol` |
| Servlet request processing | Servlet xử lý đồng bộ hoặc bất đồng bộ | `doGet()`, `AsyncContext` |
| Application/downstream I/O | API mà service sử dụng để truy cập tài nguyên | JDBC, HTTP client, file I/O, message broker |

Một ứng dụng có thể dùng NIO Connector nhưng vẫn blocking ở hai lớp sau. Ví dụ, Tomcat dùng selector để chờ request đến, sau đó chạy servlet trên worker thread; servlet gọi JDBC `executeQuery()` và giữ worker thread cho tới khi database trả kết quả.

## 2. Connector NIO xử lý kết nối như thế nào?

### 2.1. Từ socket tới Servlet

Với HTTP/1.1 NIO Connector, luồng xử lý khái quát có thể mô tả như sau:

```mermaid
flowchart TD
    A[Client TCP connection] --> B[Acceptor nhận socket]
    B --> C[Poller / Selector đăng ký readiness]
    C --> D{Socket có sự kiện?}
    D -->|Chưa| C
    D -->|Readable / Writable| E[Socket processing]
    E --> F[Coyote HTTP processor]
    F --> G[Catalina Adapter và Container pipeline]
    G --> H[Filter chain và Servlet]
    H --> I[Application / service]
    I --> J[HTTP response]
    J --> C
```

Ở mức khái quát:

1. **Acceptor** nhận kết nối TCP mới từ operating system.
2. **Poller/Selector** theo dõi trạng thái socket, chẳng hạn có dữ liệu để đọc hoặc có thể ghi tiếp.
3. Khi socket có sự kiện phù hợp, Tomcat tiếp tục xử lý socket và giao công việc giao thức cho cơ chế xử lý tương ứng.
4. **Coyote** phân tích HTTP và chuyển request qua Adapter.
5. **Catalina** định tuyến request qua Engine, Host, Context, pipeline, filter và servlet.
6. Ứng dụng tạo response; Connector gửi dữ liệu về client. Với NIO/NIO2 Connector tiêu chuẩn, việc ghi response headers/body vẫn có thể blocking.

Tên thread, số bước và điểm dispatch cụ thể phụ thuộc implementation, phiên bản Tomcat và cấu hình Executor. Sơ đồ nhấn mạnh ranh giới quan trọng: Poller theo dõi readiness của socket; mã Servlet có thể chạy trên worker thread riêng.

### 2.2. “Non-blocking Connector” không có nghĩa body và response đều non-blocking

Bảng so sánh Connector chính thức của Tomcat phân biệt rõ các giai đoạn I/O của Java NIO và NIO2:

| Giai đoạn | NIO/NIO2 Connector tiêu chuẩn |
|---|---|
| Polling socket | Có |
| Đọc HTTP request headers | Non-blocking |
| Đọc HTTP request body | Blocking |
| Ghi HTTP response headers và body | Blocking |
| Chờ request tiếp theo trên keep-alive connection | Non-blocking |
| TLS handshake | Non-blocking |

Đây là điểm cần nhớ khi đọc tài liệu hoặc cấu hình `Http11NioProtocol`: Connector dùng cơ chế polling để quản lý socket và tránh giữ thread cho kết nối đang chờ request tiếp theo, nhưng các giai đoạn body/response vẫn có thể chiếm worker thread. Servlet 3.1+ Non-blocking I/O API bổ sung cơ chế callback cho ứng dụng đọc `ServletInputStream` và ghi `ServletOutputStream` khi sẵn sàng. Đây là lớp API riêng, không tự động được bật chỉ vì Connector dùng NIO.

### 2.3. Poller không giữ worker thread cho mọi kết nối đang idle

Khi một kết nối keep-alive chưa có request mới, NIO Connector có thể để socket ở trạng thái được Poller theo dõi. Worker thread đã xử lý request trước đó có thể quay lại pool để phục vụ request khác. Đây là lý do NIO có thể quản lý nhiều kết nối đồng thời hơn số lượng request thread.

Khi request đến và được dispatch cho ứng dụng, worker thread vẫn phải thực thi logic Servlet. Nếu logic đó blocking, thread bị giữ cho tới khi công việc trả về hoặc bị timeout/interrupt theo cơ chế liên quan.

Do đó, không thể suy ra rằng `maxConnections` và `maxThreads` phải bằng nhau. Một Tomcat có thể giữ nhiều socket kết nối hơn số worker thread, nhưng số request đang chạy đồng thời vẫn bị giới hạn bởi thread pool và tài nguyên downstream.

### 2.4. NIO không biến mọi thao tác I/O thành non-blocking

NIO Connector kiểm soát socket HTTP giữa client và Tomcat. Nó không tự động chuyển các API sau thành non-blocking:

- `request.getInputStream().read()` khi Servlet đọc request body theo kiểu đồng bộ.
- `response.getOutputStream().write()` khi ghi response theo kiểu đồng bộ.
- `DataSource.getConnection()` hoặc `PreparedStatement.executeQuery()`.
- `Files.readAllBytes()`, `FileInputStream.read()` hoặc thao tác file blocking.
- HTTP client đồng bộ, LDAP client đồng bộ hoặc lời gọi tới message broker dùng API blocking.
- `Thread.sleep()`, lock contention hoặc chờ `Future.get()`.

Những thao tác này vẫn chiếm thread gọi chúng. Cần phân tích call stack và thời gian chờ để xác định blocking xảy ra trong Connector, Servlet hay service phụ thuộc.

## 3. Vì sao Servlet vẫn blocking trên NIO Connector?

### 3.1. Servlet đồng bộ là mô hình mặc định

Trong Servlet đồng bộ, Tomcat gọi `service()` rồi phương thức xử lý như `doGet()` hoặc `doPost()` trên thread xử lý request. Khi phương thức trả về, container có thể hoàn tất response và tái sử dụng thread.

Ví dụ:

```java
@WebServlet("/orders")
public class OrdersServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {

        Order order = orderService.findById(
                request.getParameter("id"));

        response.setContentType("application/json");
        response.getWriter().write(toJson(order));
    }
}
```

Nếu `orderService.findById()` gọi JDBC đồng bộ, request thread phải chờ database. Nếu `response.getWriter().write()` phải chờ client đọc dữ liệu, request thread cũng có thể bị giữ. Connector NIO không loại bỏ hai điểm chờ này.

### 3.2. Các nguồn blocking thường gặp

| Nguồn chờ | Ví dụ | Tác động tới request thread |
|---|---|---|
| Client upload chậm | Đọc request body đồng bộ | Thread giữ trong khi chờ thêm byte từ client |
| Client download chậm | Ghi response đồng bộ | Thread giữ khi socket/buffer không thể nhận thêm dữ liệu |
| Database | Lấy connection, query, commit | Thread chờ pool, mạng hoặc database xử lý |
| HTTP downstream | Gọi REST API đồng bộ | Thread chờ kết nối, response hoặc timeout |
| File system | Đọc/ghi file lớn | Thread chờ thiết bị lưu trữ hoặc filesystem |
| Lock và monitor | `synchronized`, `Lock.lock()` | Thread chờ thread khác giải phóng lock |
| Chờ Future | `future.get()` | Thread chờ kết quả của công việc khác |
| Sleep/retry | `Thread.sleep()` | Thread không làm việc nhưng vẫn bị chiếm dụng |

Một request có thể đi qua nhiều nguồn blocking nối tiếp. Ví dụ: chờ lấy connection 200 ms, query database 800 ms, gọi API khác 600 ms và ghi response 100 ms. Request thread có thể bị giữ khoảng 1,7 giây dù phần CPU thực tế chỉ dùng một phần nhỏ thời gian đó.

### 3.3. Slow client có thể làm cạn thread pool

Giả sử nhiều client gửi upload chậm. NIO Poller vẫn quản lý socket hiệu quả, nhưng khi Tomcat dispatch request tới Servlet đồng bộ và Servlet đọc body bằng `InputStream.read()`, các worker thread có thể bị giữ chờ dữ liệu. Khi số request như vậy tăng lên, thread pool còn ít thread rảnh để xử lý request mới.

Tình huống tương tự xảy ra khi client nhận response chậm. Nếu ứng dụng ghi response lớn bằng blocking output stream, worker thread có thể chờ socket writable.

Các biện pháp giảm rủi ro gồm giới hạn kích thước request, đặt timeout phù hợp, giới hạn thời gian xử lý, dùng cơ chế streaming phù hợp và chuyển sang Servlet non-blocking I/O khi thực sự cần.

## 4. Thread pool và giới hạn đồng thời của Tomcat

### 4.1. `maxThreads` không phải số kết nối tối đa

Với Connector dùng Executor nội bộ, `maxThreads` giới hạn số thread xử lý request đồng thời của Connector. Nếu Connector dùng một Executor được khai báo riêng, việc quản lý thread thuộc Executor đó và thuộc tính `maxThreads` trên Connector không còn là nguồn giới hạn chính.

Các tham số cần phân biệt:

| Thuộc tính | Vai trò |
|---|---|
| `maxThreads` | Giới hạn thread xử lý khi Connector dùng Executor nội bộ |
| `minSpareThreads` | Số thread dự phòng tối thiểu mà pool cố duy trì |
| `maxConnections` | Giới hạn kết nối mà endpoint có thể quản lý đồng thời theo implementation |
| `acceptCount` | Độ dài hàng đợi do operating system cung cấp cho kết nối mới khi `maxConnections` đã đạt giới hạn |
| `connectionTimeout` | Thời gian chờ kết nối ở các giai đoạn được Connector quy định; không thay thế timeout của database hoặc HTTP client |
| Executor `maxThreads` | Giới hạn thread nếu Connector được gắn với Executor dùng chung |

Ý nghĩa chi tiết và giá trị mặc định có thể thay đổi theo phiên bản, protocol và cấu hình. Hãy dùng Configuration Reference đúng phiên bản Tomcat đang chạy.

### 4.2. Ví dụ cấu hình NIO Connector

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    maxThreads="200"
    minSpareThreads="25"
    maxConnections="8192"
    acceptCount="100" />
```

Các con số trên chỉ là giá trị minh họa, không phải cấu hình tối ưu cho mọi ứng dụng. Khi điều chỉnh cần xem số CPU, thời gian chờ downstream, tỷ lệ request blocking, heap, connection pool và đặc điểm tải thực tế.

Nếu dùng Executor chung:

```xml
<Service name="Catalina">
    <Executor
        name="tomcatRequestPool"
        namePrefix="tomcat-exec-"
        maxThreads="200"
        minSpareThreads="25" />

    <Connector
        port="8080"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        executor="tomcatRequestPool"
        maxConnections="8192"
        acceptCount="100" />

    <Engine name="Catalina" defaultHost="localhost">
        <Host name="localhost" appBase="webapps" />
    </Engine>
</Service>
```

Executor là phần tử con của `Service` và phải xuất hiện trước Connector tham chiếu tới nó. Trong mô hình này, nhiều Connector có thể dùng chung Executor. Cần tính tổng tải từ tất cả Connector và ứng dụng cùng sử dụng pool đó. Một request chờ database lâu vẫn chiếm một thread trong Executor.

### 4.3. Blocking I/O làm cạn thread pool ra sao?

Giả sử pool có 200 worker thread. Nếu 200 request cùng chờ một dịch vụ downstream, pool không còn thread rảnh để chạy request khác, dù CPU của máy có thể vẫn thấp.

```mermaid
flowchart TD
    A[Request đến qua NIO Connector] --> B[Dispatch vào worker pool]
    B --> C{Còn worker rảnh?}
    C -->|Có| D[Chạy Servlet]
    C -->|Không| E[Request phải chờ hoặc bị giới hạn ở tầng kết nối/queue]
    D --> F[Gọi JDBC / HTTP blocking]
    F --> G[Worker thread bị giữ]
    G --> H{Downstream trả kết quả?}
    H -->|Chưa| G
    H -->|Có| I[Hoàn tất response, trả worker về pool]
```

Đây là thread starvation do thời gian chờ I/O. Tăng `maxThreads` có thể tạm thời tăng sức chứa, nhưng nếu database hoặc dịch vụ ngoài đã quá tải thì số thread lớn hơn có thể làm hệ thống phía sau chịu thêm áp lực.

### 4.4. Ước lượng số request đang chờ

Định luật Little cung cấp ước lượng hữu ích:

\[
L = \lambda \times W
\]

Trong đó:

- `L` là số request trung bình đang ở trong hệ thống.
- `λ` là tốc độ request đến, ví dụ request/giây.
- `W` là thời gian trung bình một request ở trong hệ thống, tính bằng giây.

Ví dụ, với 120 request/giây và thời gian xử lý trung bình 0,5 giây:

\[
L = 120 \times 0.5 = 60
\]

Trung bình có khoảng 60 request đang xử lý hoặc chờ tại thời điểm đó. Nếu thời gian tăng lên 2 giây do downstream chậm:

\[
L = 120 \times 2 = 240
\]

Số request đồng thời tăng lên khoảng 240. Nếu tất cả request giữ worker thread trong phần lớn thời gian đó, pool 200 thread có thể bị bão hòa. Đây là ước lượng trung bình; đỉnh tải, phân bố latency và các hàng đợi cần được đo riêng.

## 5. Async Servlet: giải phóng request thread trong lúc chờ

### 5.1. `AsyncContext` giải quyết vấn đề gì?

Servlet API hỗ trợ asynchronous processing từ Servlet 3.0. Ứng dụng gọi `request.startAsync()` để chuyển request sang chế độ bất đồng bộ. Khi phương thức Servlet trả về mà chưa gọi `complete()` hoặc `dispatch()`, container giữ request/response ở trạng thái async nhưng có thể trả request thread ban đầu về pool.

Một luồng thường gặp:

1. Tomcat dispatch request tới worker thread.
2. Servlet gọi `startAsync()` và đăng ký công việc cần thực hiện.
3. Servlet trả về; request thread ban đầu được giải phóng.
4. Công việc hoàn thành trên executor hoặc callback khác.
5. Ứng dụng ghi response rồi gọi `async.complete()`, hoặc gọi `async.dispatch()` để quay lại xử lý trong container.

Async Servlet giúp request thread của Tomcat không phải chờ toàn bộ thời gian xử lý bất đồng bộ. Tuy nhiên, nó không tự biến một lời gọi blocking thành non-blocking. Nếu worker riêng gọi JDBC đồng bộ và chờ 2 giây, worker đó vẫn bị giữ trong 2 giây; lợi ích là thread pool request của Tomcat không bị chiếm bởi thời gian chờ đó.

### 5.2. Điều kiện bật async

Servlet và tất cả Filter nằm trong chuỗi xử lý cần hỗ trợ async. Với annotation:

```java
@WebServlet(urlPatterns = "/reports", asyncSupported = true)
public class ReportsServlet extends HttpServlet {
    // ...
}
```

Với Filter, khai báo `asyncSupported = true` trong `@WebFilter` hoặc cấu hình tương ứng trong `web.xml`. Nếu một Filter trong chuỗi không hỗ trợ async, `request.isAsyncSupported()` có thể trả về `false` và gọi `startAsync()` sẽ thất bại với `IllegalStateException`.

### 5.3. Offload công việc blocking sang executor có giới hạn

Ví dụ sau minh họa một request tạo báo cáo bằng service blocking. Executor cần được quản lý vòng đời và có hàng đợi hữu hạn:

```java
@WebServlet(urlPatterns = "/reports", asyncSupported = true)
public class ReportsServlet extends HttpServlet {
    private final ExecutorService reportExecutor =
            new ThreadPoolExecutor(
                    8,
                    8,
                    0L,
                    TimeUnit.MILLISECONDS,
                    new ArrayBlockingQueue<>(100),
                    new ThreadPoolExecutor.AbortPolicy());

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {

        AsyncContext async = request.startAsync();
        async.setTimeout(30_000);

        try {
            reportExecutor.execute(() -> {
                try {
                    // Có thể là JDBC hoặc HTTP client blocking.
                    String report = reportService.generate();

                    HttpServletResponse asyncResponse =
                            (HttpServletResponse) async.getResponse();
                    asyncResponse.setContentType("text/plain; charset=UTF-8");
                    asyncResponse.getWriter().write(report);
                } catch (Exception ex) {
                    HttpServletResponse asyncResponse =
                            (HttpServletResponse) async.getResponse();
                    asyncResponse.setStatus(
                            HttpServletResponse.SC_INTERNAL_SERVER_ERROR);
                } finally {
                    async.complete();
                }
            });
        } catch (RejectedExecutionException ex) {
            response.setStatus(HttpServletResponse.SC_SERVICE_UNAVAILABLE);
            async.complete();
        }
    }

    @Override
    public void destroy() {
        reportExecutor.shutdown();
        try {
            if (!reportExecutor.awaitTermination(10, TimeUnit.SECONDS)) {
                reportExecutor.shutdownNow();
            }
        } catch (InterruptedException ex) {
            reportExecutor.shutdownNow();
            Thread.currentThread().interrupt();
        }
        super.destroy();
    }
}
```

Đây là ví dụ khung để minh họa việc tách request thread khỏi worker thực hiện I/O. Trong ứng dụng thực tế, cần bổ sung `AsyncListener` để xử lý timeout/error, hủy công việc phù hợp, tránh worker ghi response sau khi request đã timeout hoặc complete, và đóng `reportExecutor` khi Context dừng. Không dùng executor không giới hạn hoặc tạo một thread mới cho mỗi request. `reportService` cũng cần được inject/khởi tạo theo framework thực tế.

### 5.4. Timeout, lỗi và vòng đời AsyncContext

`AsyncContext` có thể kết thúc theo các cách:

- `complete()`: hoàn tất xử lý async và commit response theo quy trình container.
- `dispatch()`: chuyển request trở lại container để tiếp tục xử lý một resource/đường dẫn.
- Timeout: container phát sự kiện timeout; ứng dụng cần xử lý và kết thúc hoặc dispatch theo thiết kế.
- Error: lỗi trong quá trình async được báo qua callback/listener tương ứng.

Có thể đăng ký `AsyncListener` để theo dõi:

- `onComplete`: request async hoàn tất.
- `onTimeout`: quá thời gian cho phép.
- `onError`: xảy ra lỗi trong quá trình async.
- `onStartAsync`: một chu kỳ async mới bắt đầu sau dispatch/restart async.

Không truy cập request/response sau khi async đã complete. Cũng không để worker thread tiếp tục ghi response khi timeout handler đã hoàn tất request. Cần thiết kế trạng thái hoàn tất dùng chung hoặc cancellation để tránh race condition.

## 6. Servlet 3.1+ Non-blocking I/O API

### 6.1. Khác biệt với AsyncContext

`AsyncContext` cho phép request tiếp tục xử lý sau khi phương thức Servlet ban đầu trả về. Servlet 3.1 bổ sung API non-blocking cho request/response body:

- `ServletInputStream.setReadListener(ReadListener)` để đọc khi dữ liệu đầu vào sẵn sàng.
- `ServletOutputStream.setWriteListener(WriteListener)` để ghi khi output sẵn sàng.

Hai API này dùng callback thay cho việc thread gọi `read()` hoặc `write()` rồi chờ. Non-blocking I/O phải được sử dụng trong async processing hoặc chế độ upgrade theo Servlet specification; trong ví dụ thông thường, gọi `startAsync()` trước khi đăng ký listener.

Các ví dụ mã trong bài dùng namespace `jakarta.servlet` (Tomcat 10+). Với Tomcat 9, dùng namespace `javax.servlet`; Servlet non-blocking I/O đã có từ Servlet 3.1 nên vẫn tồn tại ở Tomcat 9 / Servlet 4.0.

### 6.2. Đọc request body bằng `ReadListener`

Các trạng thái cần hiểu:

- `isReady()`: có thể đọc mà không phải chờ.
- `isFinished()`: đã đọc hết dữ liệu request body.
- `onDataAvailable()`: container thông báo có dữ liệu để đọc.
- `onAllDataRead()`: toàn bộ dữ liệu đã được đọc.
- `onError(Throwable)`: có lỗi trong quá trình đọc.

Ví dụ khung:

```java
@WebServlet(urlPatterns = "/upload-stream", asyncSupported = true)
public class UploadStreamServlet extends HttpServlet {
    @Override
    protected void doPost(HttpServletRequest request,
                          HttpServletResponse response)
            throws IOException {

        AsyncContext async = request.startAsync();
        ServletInputStream input = request.getInputStream();

        input.setReadListener(new ReadListener() {
            private final byte[] buffer = new byte[8192];

            @Override
            public void onDataAvailable() throws IOException {
                while (input.isReady() && !input.isFinished()) {
                    int length = input.read(buffer);
                    if (length > 0) {
                        // Chuyển chunk tới sink nhanh, có giới hạn bộ nhớ.
                        // Không gọi database/file API blocking tại đây.
                        consumeAvailableChunk(buffer, length);
                    }
                }
            }

            @Override
            public void onAllDataRead() throws IOException {
                HttpServletResponse asyncResponse =
                        (HttpServletResponse) async.getResponse();
                asyncResponse.setStatus(HttpServletResponse.SC_NO_CONTENT);
                async.complete();
            }

            @Override
            public void onError(Throwable error) {
                async.complete();
            }
        });
    }
}
```

`consumeAvailableChunk()` là hàm minh họa, không phải API Servlet. Trong triển khai thực tế, cần bảo đảm sink xử lý nhanh hoặc chuyển chunk vào một pipeline có backpressure và giới hạn dung lượng. Nếu hàm này ghi file bằng `FileOutputStream` blocking hoặc gọi JDBC đồng bộ, callback lại bị block và lợi ích non-blocking bị mất.

Không đọc thêm khi `isReady()` trả về `false`. Không tạo vòng lặp chờ bằng `while (!input.isReady())`; container sẽ gọi callback khi có dữ liệu tiếp theo. `setReadListener()` chỉ được gọi một lần cho stream trong chu kỳ phù hợp, và không trộn `getReader()` với `getInputStream()` trên cùng request.

### 6.3. Ghi response bằng `WriteListener`

Với response lớn hoặc client nhận chậm, `WriteListener` cho phép ứng dụng ghi theo từng đợt khi output stream sẵn sàng.

```java
@WebServlet(urlPatterns = "/download-stream", asyncSupported = true)
public class DownloadStreamServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {

        AsyncContext async = request.startAsync();
        response.setContentType("text/plain; charset=UTF-8");

        ServletOutputStream output = response.getOutputStream();
        byte[] data = createSmallDemoPayload();

        output.setWriteListener(new WriteListener() {
            private int offset;

            @Override
            public void onWritePossible() throws IOException {
                while (output.isReady() && offset < data.length) {
                    int length = Math.min(4096, data.length - offset);
                    output.write(data, offset, length);
                    offset += length;
                }

                if (offset == data.length) {
                    async.complete();
                }
            }

            @Override
            public void onError(Throwable error) {
                async.complete();
            }
        });
    }
}
```

`createSmallDemoPayload()` là hàm minh họa. Với file lớn, không nên nạp toàn bộ nội dung vào một mảng byte; hãy dùng nguồn dữ liệu có thể đọc theo chunk, giới hạn bộ nhớ và chỉ lấy chunk tiếp theo khi output sẵn sàng.

Trong `onWritePossible()`, chỉ ghi khi `output.isReady()` là `true`. Khi trả về `false`, dừng ghi và để container gọi callback lại khi socket có thể nhận thêm dữ liệu. Không dùng vòng lặp bận (busy loop) để đợi writable và không gọi `Thread.sleep()` trong callback.

### 6.4. Non-blocking I/O không tự làm database hoặc file trở thành non-blocking

`ReadListener` và `WriteListener` chỉ điều khiển luồng đọc/ghi Servlet request/response. Nếu callback gọi:

- JDBC blocking,
- file I/O blocking,
- HTTP client blocking,
- một queue API chờ vô hạn,

thì thread callback vẫn có thể bị giữ. Để đạt non-blocking xuyên suốt, các tầng downstream cũng cần API async/non-blocking phù hợp hoặc được tách sang executor có giới hạn với backpressure.

## 7. Chọn giữa blocking, async và non-blocking I/O

### 7.1. Khi nào giữ Servlet đồng bộ?

Servlet đồng bộ là lựa chọn hợp lý khi:

- Request xử lý ngắn và thời gian I/O ổn định.
- Số request đồng thời vừa phải.
- Framework/service sử dụng API blocking và không có yêu cầu streaming lớn.
- Đội phát triển muốn giữ luồng code tuyến tính, dễ theo dõi.

Không cần chuyển mọi endpoint sang async chỉ vì Tomcat dùng NIO. Async thêm trạng thái, callback, timeout và khả năng race; chỉ nên áp dụng khi có lợi ích đo được.

### 7.2. Khi nào dùng AsyncContext?

AsyncContext hữu ích khi request phải chờ một công việc có thời gian hoàn thành không xác định hoặc dài, chẳng hạn:

- Gọi một API bên ngoài với client async.
- Chờ callback từ hệ thống khác.
- Xử lý tác vụ nền có kết quả trả về cho request sau đó.
- Long polling hoặc các request giữ mở để chờ sự kiện.
- Offload một thao tác blocking sang executor riêng có giới hạn để không giữ Tomcat request thread.

Nếu offload blocking I/O, phải tính thread pool đó như một nguồn tài nguyên riêng. Bounded queue, timeout, cancellation và rejection policy là bắt buộc trong hệ thống tải lớn.

### 7.3. Khi nào dùng Servlet non-blocking I/O?

Non-blocking I/O phù hợp khi ứng dụng cần:

- Streaming upload/download với client chậm.
- Xử lý request body lớn theo chunk.
- Ghi response lớn mà không giữ request thread trong lúc socket chưa writable.
- Kết hợp với pipeline xử lý dữ liệu có backpressure.
- Xây dựng gateway hoặc proxy chuyển tiếp dữ liệu theo luồng.

Nếu ứng dụng chỉ đọc một JSON nhỏ và query database nhanh, API đồng bộ có thể đơn giản hơn. Nếu cần streaming dữ liệu lớn, non-blocking I/O có thể giảm số thread bị giữ trong thời gian chờ mạng.

### 7.4. Bảng so sánh

| Tiêu chí | Servlet blocking | AsyncContext với worker blocking | Servlet non-blocking I/O |
|---|---|---|---|
| Thread request ban đầu | Giữ tới khi Servlet trả về | Được giải phóng sau khi Servlet trả về | Được giải phóng sau khi đăng ký listener và trả về |
| Cách chờ dữ liệu | Thread chờ trong `read()`/`write()` | Worker riêng có thể chờ | Callback khi stream sẵn sàng |
| JDBC blocking | Giữ request thread | Giữ worker thread riêng | Vẫn blocking nếu gọi trực tiếp trong callback |
| Độ phức tạp | Thấp | Trung bình, cần quản lý async lifecycle | Cao hơn, cần quản lý trạng thái và backpressure |
| Phù hợp | Request ngắn, logic tuyến tính | Chờ tác vụ dài hoặc API async/offload | Streaming và I/O socket theo readiness |

## 8. Backpressure và bảo vệ tài nguyên

### 8.1. Vì sao queue vô hạn nguy hiểm?

Khi downstream chậm, số request chờ có thể tăng nhanh. Nếu ứng dụng chuyển tất cả công việc sang một queue không giới hạn, Tomcat request thread có thể được giải phóng nhưng heap sẽ tăng do queue giữ task, payload và context của request.

Một executor có giới hạn:

```java
ExecutorService ioExecutor = new ThreadPoolExecutor(
        16,
        16,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(200),
        new ThreadPoolExecutor.AbortPolicy());
```

Khi queue đầy, `RejectedExecutionException` cho phép ứng dụng phản hồi có kiểm soát, chẳng hạn HTTP 503 hoặc 429 tùy chính sách. Không nên âm thầm tạo thêm thread hoặc bỏ task mà không ghi nhận.

### 8.2. Backpressure trong streaming

Với non-blocking output, khi `isReady()` trả về `false`, ứng dụng cần ngừng tạo/đẩy thêm dữ liệu cho tới khi callback tiếp theo cho biết stream sẵn sàng. Đây là điểm phối hợp giữa tốc độ producer và khả năng nhận của client.

Một pipeline tốt nên:

- Giới hạn số chunk đang nằm trong bộ nhớ.
- Không đọc dữ liệu upstream nhanh hơn khả năng ghi downstream trong thời gian dài.
- Hủy hoặc đóng upstream khi client ngắt kết nối.
- Có timeout cho từng giai đoạn.
- Giới hạn kích thước request và response.
- Có cơ chế retry phù hợp nhưng không lặp vô hạn.

Nếu producer luôn tạo dữ liệu nhanh hơn consumer, backpressure hoặc giới hạn queue là cần thiết để tránh tăng heap không kiểm soát.

### 8.3. Timeout theo từng tầng

Không dùng một timeout chung cho mọi loại chờ. Nên phân biệt:

| Tầng | Timeout cần xem xét |
|---|---|
| Client → Connector | Connection timeout, upload/read timeout và giới hạn request |
| Async Servlet | Async timeout và chính sách xử lý `onTimeout` |
| Executor | Thời gian chờ queue, giới hạn queue và task deadline |
| JDBC | Connection acquisition timeout, query timeout và transaction timeout |
| HTTP downstream | Connect timeout, response timeout và cancellation |
| Load balancer/proxy | Idle timeout, response timeout và drain timeout |
| Shutdown | Thời gian drain request và grace period của service/container |

Timeout cần phối hợp theo deadline tổng thể. Nếu proxy timeout sau 30 giây nhưng ứng dụng tiếp tục query trong 2 phút, request thread hoặc worker có thể vẫn bị giữ sau khi client đã bỏ cuộc. Khi request bị hủy, cần truyền cancellation tới công việc downstream nếu API hỗ trợ.

## 9. Theo dõi blocking và thread starvation trong Tomcat

### 9.1. Các chỉ số nên theo dõi

Với JMX, có thể theo dõi MBean của ThreadPool và GlobalRequestProcessor. Tên ObjectName phụ thuộc connector, ví dụ `http-nio-8080`.

| Chỉ số | Ý nghĩa | Dấu hiệu cần chú ý |
|---|---|---|
| `currentThreadCount` | Số thread hiện có trong pool | Tăng liên tục hoặc tiến gần giới hạn |
| `currentThreadsBusy` | Số thread đang bận | Thường xuyên gần `maxThreads` |
| `maxThreads` | Giới hạn thread của pool | Cần so với tải và latency thực tế |
| `requestCount` | Tổng request đã xử lý | Dùng để tính throughput theo khoảng thời gian |
| `processingTime` | Tổng thời gian xử lý request theo MBean | Theo dõi xu hướng, kết hợp percentile từ APM |
| `maxTime` | Thời gian request lâu nhất được ghi nhận | Có thể chỉ ra request bất thường |
| `errorCount` | Số response lỗi theo bộ đếm | Đối chiếu với HTTP 5xx và log ứng dụng |

Các thuộc tính và tên MBean có thể khác theo phiên bản/connector. Không chỉ nhìn CPU; thread pool bão hòa do I/O blocking có thể xảy ra trong khi CPU vẫn thấp.

### 9.2. Dùng thread dump để tìm nơi đang block

Khi `currentThreadsBusy` tăng cao, lấy nhiều thread dump cách nhau vài giây để xác định trạng thái ổn định của thread:

```bash
jcmd "$TOMCAT_PID" Thread.print
```

Các dấu hiệu thường gặp:

- Nhiều thread `http-nio-8080-exec-*` cùng chờ ở JDBC driver hoặc connection pool.
- Nhiều thread cùng chờ socket read trong HTTP client.
- Thread ở `java.io`, `FileInputStream` hoặc filesystem call.
- Thread `WAITING`/`BLOCKED` tại lock của ứng dụng.
- Thread chờ `Future.get()` hoặc `CountDownLatch.await()`.
- Thread nằm trong `ServletInputStream.read()` hoặc `ServletOutputStream.write()` do client chậm.

Một thread dump chỉ là ảnh chụp tại một thời điểm. Nhiều dump liên tiếp giúp phân biệt thread đang chờ hợp lệ, thread bị kẹt lâu và deadlock. Dùng APM/trace để liên kết stack trace với endpoint và downstream call.

### 9.3. Kết hợp access log và APM

Access log có thể ghi request path, status, thời gian xử lý và byte gửi/nhận. APM có thể tách thời gian trong Servlet, JDBC, HTTP client và các service call. Khi điều tra, đối chiếu:

1. Endpoint nào có latency tăng?
2. Tỷ lệ request chậm có tập trung ở một dependency không?
3. `currentThreadsBusy` có tăng cùng lúc với latency không?
4. CPU có cao hay phần lớn thread đang WAITING/BLOCKED?
5. Connection pool database có cạn không?
6. Queue của executor async có tăng không?
7. Có nhiều client upload/download chậm hoặc response lớn không?

Chỉ tăng `maxThreads` khi đã biết giới hạn nằm ở thread capacity và downstream đủ sức nhận tải tăng thêm. Nếu database đã hết connection hoặc API ngoài bị rate limit, tăng thread chỉ làm nhiều request cùng chờ hơn.

## 10. Thực hành: xác định blocking trong một endpoint

Giả sử `/orders` chạy trên Tomcat NIO Connector. Khi tải tăng, người dùng báo request chậm và CPU không cao.

**Bước 1 — Kiểm tra thread pool.** Dùng JMX xem `currentThreadsBusy`, `currentThreadCount` và `maxThreads`. Nếu số thread bận gần giới hạn trong thời gian dài, xác định pool có bị bão hòa không.

**Bước 2 — Thu thập thread dump.** Lấy hai hoặc ba dump cách nhau vài giây. Tìm các thread `http-nio-*-exec-*` và call stack nơi chúng chờ.

**Bước 3 — Phân loại điểm chờ.** Nếu thread chờ `DataSource.getConnection()`, kiểm tra pool database. Nếu chờ `executeQuery()`, kiểm tra query và database. Nếu chờ socket read trong HTTP client, kiểm tra downstream và response timeout. Nếu chờ `ServletInputStream.read()`, kiểm tra client upload.

**Bước 4 — Đo thời gian từng tầng.** Dùng APM/trace hoặc log có correlation ID để tách thời gian lấy connection, query, gọi API và ghi response. Không ghi credential hoặc payload nhạy cảm vào log.

**Bước 5 — Chọn cách xử lý.** Tối ưu query hoặc timeout nếu database chậm; dùng HTTP client async nếu downstream hỗ trợ; dùng AsyncContext với bounded executor nếu cần offload blocking; dùng ReadListener/WriteListener cho streaming request/response.

**Bước 6 — Kiểm thử tải và backpressure.** Kiểm tra latency percentile, thread usage, queue size, memory và số connection downstream. Tạo tình huống client chậm và dependency chậm để xác nhận hệ thống không tạo queue vô hạn.

**Bước 7 — Theo dõi sau thay đổi.** Triển khai từng phần, so sánh metric trước/sau và xác nhận thread pool còn headroom trong giờ cao điểm.

## 11. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Cho rằng NIO Connector làm Servlet non-blocking | Đánh giá thấp số worker thread bị giữ | Phân tích riêng connector, Servlet và downstream I/O |
| Gọi JDBC đồng bộ trong callback non-blocking | Callback thread vẫn bị block | Dùng API async phù hợp hoặc offload sang executor có giới hạn |
| Tạo thread mới cho mỗi request | Tăng context switch, heap và nguy cơ cạn tài nguyên | Dùng executor có giới hạn và chính sách từ chối rõ ràng |
| Dùng queue vô hạn | Heap tăng khi downstream chậm | Dùng bounded queue, backpressure và overload response |
| Tăng `maxThreads` mà không đo downstream | Database/API ngoài bị quá tải hơn | Kiểm tra pool, timeout, throughput và latency trước khi tăng |
| Gọi `Future.get()` trong request thread | Thread vẫn chờ kết quả như blocking | Dùng callback/AsyncContext hoặc xử lý đồng bộ nếu công việc ngắn |
| Vòng lặp chờ `isReady()` | Busy loop tiêu thụ CPU | Thoát callback khi chưa sẵn sàng, chờ callback kế tiếp |
| Không xử lý async timeout/error | Request treo hoặc worker tiếp tục chạy sau khi client bỏ cuộc | Dùng AsyncListener, cancellation và deadline |
| Ghi response sau `async.complete()` | Race condition và lỗi response đã đóng | Quản lý trạng thái hoàn tất, chỉ một đường kết thúc |
| Không đóng executor khi Context stop | Thread còn sống và classloader leak sau redeploy | Dừng executor trong lifecycle callback |
| Dùng non-blocking API cho mọi endpoint | Tăng độ phức tạp mà không có lợi ích rõ | Chọn theo profile tải và thời gian chờ thực tế |

## 12. Những điểm cần nhớ

- NIO Connector dùng readiness/selector để quản lý socket hiệu quả; nó không làm cho mã Servlet hoặc service layer tự động non-blocking.
- Servlet đồng bộ chạy trên request worker thread. Blocking trong request body, response, JDBC, HTTP client hoặc file I/O vẫn giữ thread đó.
- NIO có thể theo dõi nhiều kết nối idle bằng Poller; `maxConnections` không đồng nghĩa `maxThreads`.
- `AsyncContext` cho phép trả request thread về pool trong khi request tiếp tục ở trạng thái async. Blocking worker riêng vẫn cần thread và giới hạn riêng.
- Servlet 3.1+ cung cấp `ReadListener` và `WriteListener`; chỉ đọc/ghi khi `isReady()` cho phép và không busy-wait.
- Non-blocking I/O ở Servlet stream không làm JDBC hoặc file API trở thành non-blocking.
- Dùng executor có giới hạn, queue hữu hạn, timeout, cancellation và backpressure để bảo vệ tài nguyên.
- Theo dõi `currentThreadsBusy`, latency, thread dump, connection pool và thời gian downstream; CPU thấp không loại trừ thread starvation.
- Chỉ tăng `maxThreads` sau khi đo được bottleneck và xác nhận hệ thống phụ thuộc có thể chịu thêm tải.

## Tài liệu tham chiếu chính thức

- [Apache Tomcat 11 — HTTP Connector Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html)
- [Apache Tomcat 11 — Executor Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/executor.html)
- [Apache Tomcat 11 — Monitoring and Management](https://tomcat.apache.org/tomcat-11.0-doc/monitoring.html)
- [Jakarta Servlet 6.1 Specification](https://jakarta.ee/specifications/servlet/6.1/jakarta-servlet-spec-6.1)
- [Tomcat 11 Servlet API — AsyncContext](https://tomcat.apache.org/tomcat-11.0-doc/servletapi/jakarta/servlet/AsyncContext.html)
- [Tomcat 11 Servlet API — ServletInputStream](https://tomcat.apache.org/tomcat-11.0-doc/servletapi/jakarta/servlet/ServletInputStream.html)
- [Tomcat 11 Servlet API — ServletOutputStream](https://tomcat.apache.org/tomcat-11.0-doc/servletapi/jakarta/servlet/ServletOutputStream.html)
- [Tomcat 11 Servlet API — ReadListener](https://tomcat.apache.org/tomcat-11.0-doc/servletapi/jakarta/servlet/ReadListener.html)
- [Tomcat 11 Servlet API — WriteListener](https://tomcat.apache.org/tomcat-11.0-doc/servletapi/jakarta/servlet/WriteListener.html)
