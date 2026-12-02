# Servlet async và thời điểm trả luồng cho container

Servlet asynchronous processing cho phép một HTTP request tiếp tục tồn tại sau khi lần gọi Servlet ban đầu đã kết thúc. Tomcat có thể trả request-processing thread về pool để phục vụ request khác, trong khi công việc của request cũ vẫn đang chờ database, dịch vụ bên ngoài hoặc một sự kiện I/O. Khi có kết quả, ứng dụng có thể yêu cầu container dispatch request trở lại hoặc hoàn tất response.

Điểm quan trọng nhất là thời điểm trả thread: lời gọi `request.startAsync()` chỉ chuyển request sang chế độ có thể xử lý bất đồng bộ. Thread hiện tại vẫn chạy phần code còn lại của Filter và Servlet. Container chỉ có thể tái sử dụng thread đó sau khi lần dispatch ban đầu đã rời khỏi chuỗi xử lý. Request vẫn còn hiệu lực cho đến khi được dispatch và hoàn tất, hoặc được hoàn tất trực tiếp.

## 1. Request đồng bộ giữ thread như thế nào?

Trong xử lý Servlet đồng bộ, Tomcat lấy một worker thread để xử lý request. Thread đi qua Filter Chain, gọi Servlet, chạy business logic, chờ dependency và ghi response. Khi xử lý kết thúc, container hoàn tất request và trả thread về pool.

```mermaid
sequenceDiagram
    participant C as Client
    participant T as Tomcat
    participant W as Request thread
    participant DB as Database
    C->>T: HTTP request
    T->>W: Gán request cho worker
    W->>DB: Truy vấn đồng bộ
    DB-->>W: Kết quả
    W-->>T: Hoàn tất Servlet và response
    T-->>C: HTTP response
    Note over W,T: Thread chỉ về pool sau khi dispatch kết thúc
```

Nếu truy vấn database mất 2 giây, worker thread thường bị giữ trong khoảng thời gian chờ đó, dù CPU có thể gần như không làm việc. Khi nhiều request cùng chờ I/O, số worker khả dụng giảm và request mới phải đợi.

Mô hình này dễ hiểu và phù hợp với nhiều ứng dụng. Tuy nhiên, năng lực phục vụ đồng thời phụ thuộc vào số worker, thời gian xử lý và thời gian chờ ở dependency.

## 2. Servlet async thay đổi vòng đời request ra sao?

Servlet API hỗ trợ asynchronous processing từ Servlet 3.0. Một Servlet hoặc Filter được cấu hình hỗ trợ async có thể gọi `request.startAsync()` để bắt đầu một chu kỳ async.

Luồng khái quát:

```mermaid
sequenceDiagram
    participant C as Client
    participant T as Tomcat
    participant R as Request thread
    participant A as Async task
    participant D as Dependency
    C->>T: HTTP request
    T->>R: Worker xử lý dispatch ban đầu
    R->>R: Filter chain và Servlet
    R->>T: startAsync()
    Note over R: Thread vẫn chạy phần code còn lại
    R-->>T: Dispatch ban đầu kết thúc
    Note over T: Request vẫn đang mở; worker được trả về pool
    T->>A: Công việc async tiếp tục
    A->>D: Gọi dependency
    D-->>A: Kết quả
    A->>T: dispatch() hoặc complete()
    T-->>C: Hoàn tất response
```

Các giai đoạn:

1. **Dispatch ban đầu:** Tomcat gọi Filter Chain và Servlet trên request thread.
2. **Bắt đầu async:** ứng dụng gọi `startAsync()`; container tạo `AsyncContext` và giữ request/response cho chu kỳ async.
3. **Kết thúc dispatch ban đầu:** phương thức Servlet và các Filter trong chuỗi trả về. Container kết thúc lần dispatch này và có thể trả worker thread về pool.
4. **Xử lý bất đồng bộ:** tác vụ tiếp tục trên thread do container quản lý hoặc executor của ứng dụng.
5. **Kết thúc chu kỳ:** ứng dụng gọi `dispatch()` để tiếp tục xử lý trong container, hoặc gọi `complete()` để hoàn tất request.

`startAsync()` không tạo ra một thread mới theo cách tự động và cũng không làm request thread biến mất ngay tại dòng gọi. Nó thay đổi vòng đời của request để container có thể kết thúc dispatch hiện tại mà vẫn giữ request ở trạng thái đang xử lý.

Tác vụ được đăng ký bằng `AsyncContext.start()` hoặc executor riêng có thể bắt đầu chạy trước khi dispatch ban đầu trả về. Điều đó không làm request thread ban đầu được trả về sớm hơn: thread này chỉ rời pool xử lý request khi toàn bộ Filter/Servlet của dispatch ban đầu đã kết thúc. Nếu tác vụ async chạy đồng thời với phần code còn lại của dispatch ban đầu, ứng dụng phải tránh truy cập đồng thời vào request, response hoặc dữ liệu dùng chung.

## 3. Điều kiện để dùng async

Servlet phải được đánh dấu hỗ trợ asynchronous processing. Các Filter nằm trong chuỗi xử lý request cũng phải cho phép async.

Với annotation:

```java
@WebServlet(
    urlPatterns = "/reports",
    asyncSupported = true
)
public class ReportServlet extends HttpServlet {
    // ...
}
```

Với Filter:

```java
@WebFilter(
    urlPatterns = "/*",
    asyncSupported = true
)
public class RequestLoggingFilter implements Filter {
    // ...
}
```

Hoặc trong `web.xml`:

```xml
<servlet>
    <servlet-name>reportServlet</servlet-name>
    <servlet-class>com.example.ReportServlet</servlet-class>
    <async-supported>true</async-supported>
</servlet>

<filter>
    <filter-name>requestLoggingFilter</filter-name>
    <filter-class>com.example.RequestLoggingFilter</filter-class>
    <async-supported>true</async-supported>
</filter>
```

Nếu một Servlet hoặc Filter trong chuỗi không hỗ trợ async, việc gọi `startAsync()` có thể ném `IllegalStateException`. Khi chẩn đoán, hãy kiểm tra toàn bộ Filter Chain và cấu hình deployment, không chỉ annotation trên Servlet đích.

Async cũng không thể bắt đầu sau khi request đã đi qua giai đoạn mà container cho phép chuyển sang async, chẳng hạn response đã commit hoặc dispatch hiện tại đã kết thúc. Hãy gọi `startAsync()` trong quá trình xử lý request ban đầu khi request/response còn hợp lệ.

## 4. AsyncContext quản lý request đang chờ

`AsyncContext` là đối tượng đại diện cho chu kỳ xử lý asynchronous. Ứng dụng lấy đối tượng này từ request và dùng nó để lấy request/response, đặt timeout, chạy tác vụ, dispatch hoặc hoàn tất.

Các phương thức thường dùng:

| API | Vai trò |
|---|---|
| `request.startAsync()` | Bắt đầu async và tạo AsyncContext |
| `async.getRequest()` | Lấy request gắn với chu kỳ async |
| `async.getResponse()` | Lấy response gắn với chu kỳ async |
| `async.setTimeout(ms)` | Đặt thời gian chờ cho chu kỳ async |
| `async.start(task)` | Yêu cầu container chạy tác vụ trên thread do container quản lý |
| `async.dispatch()` | Dispatch request trở lại container |
| `async.complete()` | Hoàn tất xử lý asynchronous |
| `async.addListener(listener)` | Đăng ký theo dõi sự kiện async |

Request và response vẫn thuộc vòng đời của request gốc. Không lưu chúng vào cache hoặc sử dụng sau khi async đã hoàn tất. Khi nhiều thread cùng tham gia, ứng dụng phải kiểm soát quyền truy cập và tránh hai thread ghi response đồng thời.

## 5. Ví dụ: trả request thread về pool trong lúc chờ tác vụ

Ví dụ dưới đây dùng `AsyncContext.start()` để chạy tác vụ trên thread do container quản lý. Tác vụ tải báo cáo, đặt kết quả vào request attribute rồi dispatch đến đường dẫn hiển thị.

```java
@WebServlet(urlPatterns = "/reports", asyncSupported = true)
public class ReportServlet extends HttpServlet {

    private final ReportService reportService = new ReportService();

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        AsyncContext async = request.startAsync();
        async.setTimeout(30_000);

        async.start(() -> {
            try {
                Report report = reportService.load();

                async.getRequest().setAttribute("report", report);
                async.dispatch("/WEB-INF/views/report.jsp");
            } catch (Exception error) {
                async.getRequest().setAttribute("failure", error);
                async.dispatch("/WEB-INF/views/report-error.jsp");
            }
        });
    }
}
```

Đây là ví dụ minh họa vòng đời. `ReportService` cần được cấu hình phù hợp với ứng dụng; trang JSP hoặc servlet đích chịu trách nhiệm tạo response. Nếu cần trả status lỗi, trang xử lý lỗi có thể đọc attribute `failure` và thiết lập status trước khi response được commit.

Điều xảy ra với request thread:

- `doGet()` gọi `startAsync()` và đăng ký tác vụ.
- Khi `doGet()` trả về và Filter Chain kết thúc, dispatch ban đầu hoàn tất.
- Tomcat có thể trả worker thread của dispatch ban đầu về pool.
- Tác vụ tải báo cáo tiếp tục trên thread do container cấp.
- `dispatch()` yêu cầu Tomcat thực hiện dispatch mới; phần render chạy trên một container thread.
- Khi dispatch mới kết thúc mà không bắt đầu chu kỳ async khác, container hoàn tất request.

Nếu tác vụ chạy quá lâu, thread chạy tác vụ vẫn bị chiếm dụng trong thời gian đó. Async giải phóng request thread ban đầu; nó không làm một lời gọi blocking tự trở thành non-blocking.

## 6. dispatch() và complete() khác nhau thế nào?

Hai cách kết thúc thường gặp giải quyết hai nhu cầu khác nhau.

### dispatch(): quay lại xử lý trong container

`dispatch()` yêu cầu container dispatch request đến tài nguyên web. Container chọn một thread phù hợp để chạy Filter/Servlet của dispatch mới. Đây là lựa chọn tốt khi muốn phần xử lý cuối cùng tiếp tục trong luồng Servlet bình thường, chẳng hạn render JSP hoặc gọi một Servlet chuyên tạo response.

Ví dụ:

```java
async.dispatch("/reports/render");
```

Dispatch có thể chỉ định path trong cùng web application. Các Filter được ánh xạ cho dispatcher type `ASYNC` có thể được gọi trong lần dispatch asynchronous. Cần xem mapping Filter để biết Filter nào chạy lại.

Dispatch không đồng nghĩa với việc tạo một request HTTP mới từ client. Nó là một lần dispatch nội bộ của cùng request.

### complete(): kết thúc request async

`complete()` thông báo với container rằng ứng dụng đã hoàn tất xử lý asynchronous. Container hoàn tất response và kết thúc vòng đời request.

Ví dụ khái niệm:

```java
// Gọi sau khi công việc async hoàn tất và response đã được tạo hợp lệ.
async.complete();
```

Dùng `complete()` khi ứng dụng đã tạo response và không cần dispatch về một Servlet/JSP khác. Không gọi cả `dispatch()` và `complete()` như hai bước kết thúc của cùng một chu kỳ. Chọn một đường kết thúc rõ ràng; nếu dispatch mới bắt đầu một chu kỳ async khác, chu kỳ mới sẽ có vòng đời riêng.

## 7. AsyncListener: theo dõi complete, timeout và lỗi

`AsyncListener` cho phép ứng dụng quan sát các sự kiện trong vòng đời asynchronous:

| Callback | Khi nào được gọi |
|---|---|
| `onComplete()` | Chu kỳ async hoàn tất |
| `onTimeout()` | Chu kỳ async vượt quá timeout |
| `onError()` | Có lỗi trong quá trình async |
| `onStartAsync()` | Một chu kỳ async mới bắt đầu từ dispatch asynchronous |

Ví dụ đăng ký listener:

```java
async.addListener(new AsyncListener() {
    @Override
    public void onComplete(AsyncEvent event) {
        metrics.recordAsyncCompleted();
    }

    @Override
    public void onTimeout(AsyncEvent event) {
        metrics.recordAsyncTimeout();
    }

    @Override
    public void onError(AsyncEvent event) {
        metrics.recordAsyncError();
    }

    @Override
    public void onStartAsync(AsyncEvent event) {
        // Đăng ký lại listener nếu cần theo dõi chu kỳ async mới.
        event.getAsyncContext().addListener(this);
    }
});
```

Đoạn mã giả định `metrics` là thành phần thread-safe của ứng dụng. Listener không nên thực hiện công việc nặng hoặc gọi dependency blocking kéo dài, vì callback cũng cần thread để thực thi.

Khi một request được dispatch và ứng dụng lại gọi `startAsync()`, một chu kỳ async mới được tạo. Nếu muốn tiếp tục theo dõi chu kỳ mới, hãy xử lý `onStartAsync()` và đăng ký listener cho chu kỳ mới theo hợp đồng API.

## 8. Timeout không tự hủy mọi công việc nền

Ứng dụng có thể đặt timeout cho AsyncContext:

```java
async.setTimeout(30_000); // 30 giây
```

Timeout giới hạn thời gian request được phép ở trạng thái async theo cấu hình container. Khi quá hạn, container thông báo qua `onTimeout()` cho các listener đã đăng ký. Ứng dụng cần quyết định cách xử lý: dispatch đến trang lỗi, hoàn tất response hoặc kích hoạt hủy tác vụ nếu dependency hỗ trợ.

Điểm cần chú ý là timeout của AsyncContext không tự động dừng mọi công việc đang chạy trong executor của ứng dụng. Ví dụ, nếu một thread đang chờ JDBC hoặc HTTP client, việc request async timeout không bảo đảm lời gọi blocking đó lập tức bị hủy. Công việc có thể tiếp tục giữ thread, connection hoặc tài nguyên sau khi client đã nhận timeout.

Cần thiết kế timeout theo từng lớp:

| Lớp | Timeout cần quản lý |
|---|---|
| Client | Thời gian client chờ response |
| Reverse proxy / load balancer | Thời gian chờ upstream |
| Tomcat Connector | Thời gian chờ kết nối hoặc đọc dữ liệu theo cấu hình |
| AsyncContext | Thời gian chờ chu kỳ Servlet async |
| HTTP client / JDBC | Timeout gọi dịch vụ hoặc truy vấn |
| Executor | Thời gian chờ trong queue và chính sách từ chối |

Khi timeout xảy ra, nên truyền tín hiệu cancellation đến công việc nền nếu API hỗ trợ, hủy Future phù hợp và giải phóng tài nguyên. Không được giả định `Future.cancel(true)` luôn dừng được I/O hoặc JDBC; thư viện phụ thuộc phải hỗ trợ interruption/cancellation.

## 9. Async không đồng nghĩa non-blocking I/O

Đây là nhầm lẫn phổ biến trong vận hành Tomcat:

| Cơ chế | Điều thay đổi |
|---|---|
| NIO Connector | Cách Tomcat quản lý socket và sự kiện I/O ở tầng mạng |
| Servlet Async | Vòng đời request; request thread ban đầu có thể được trả về pool sau dispatch ban đầu |
| Servlet non-blocking I/O | Cách đọc/ghi request và response body thông qua ReadListener/WriteListener |
| Reactive processing | Cách biểu diễn và điều phối luồng dữ liệu/tác vụ theo mô hình reactive của framework |

Một Servlet dùng `AsyncContext` vẫn có thể gọi JDBC blocking. Request thread ban đầu được giải phóng, nhưng thread chạy tác vụ vẫn phải chờ database. Tương tự, NIO Connector không làm `request.getInputStream().read()` trong Servlet tự động non-blocking.

Muốn đọc/ghi body theo readiness, Servlet API cung cấp `ReadListener` và `WriteListener` từ Servlet 3.1. Đây là cơ chế riêng, thường được kết hợp với async mode. Hãy chọn cơ chế theo điểm nghẽn thực tế thay vì chỉ đổi tên phương thức hoặc chuyển code sang callback.

## 10. Thread safety và quyền sở hữu dữ liệu

Async processing có thể đưa cùng một request qua nhiều thread ở các thời điểm khác nhau. Ứng dụng cần bảo đảm trạng thái dùng chung được truy cập an toàn.

Các nguyên tắc:

- Không giả định request thread ban đầu và async worker chạy tuần tự nếu ứng dụng tự tạo concurrency.
- Không để hai thread cùng ghi `HttpServletResponse` hoặc cùng commit response.
- Chỉ truy cập request/response trong thời gian vòng đời async còn hiệu lực.
- Đồng bộ hoặc dùng cấu trúc thread-safe khi chia sẻ dữ liệu giữa callback và worker.
- Không giữ request, response, session hoặc object gắn với Context lâu hơn cần thiết.
- Không lưu dữ liệu request vào field mutable của Servlet dùng chung cho mọi request.
- Giải phóng stream, buffer, connection và tài nguyên khi complete, timeout, error hoặc client disconnect.

Servlet instance thường phục vụ nhiều request đồng thời. Field của Servlet không phải vùng lưu trữ riêng cho từng request. Nếu cần giữ trạng thái của một request, dùng biến cục bộ, request attribute hoặc một đối tượng công việc riêng có vòng đời rõ ràng.

## 11. Giới hạn executor và kiểm soát tải

Nếu ứng dụng dùng executor riêng để chạy tác vụ async, executor phải có giới hạn. Một executor không giới hạn có thể tạo quá nhiều thread hoặc tích lũy queue khi dependency chậm.

Ví dụ tạo ThreadPoolExecutor có giới hạn:

```java
ExecutorService reportExecutor = new ThreadPoolExecutor(
    8,
    16,
    60L,
    TimeUnit.SECONDS,
    new ArrayBlockingQueue<>(200),
    new ThreadPoolExecutor.AbortPolicy()
);
```

Đây là giá trị minh họa. Cần quản lý shutdown của executor theo vòng đời ứng dụng, theo dõi queue và xử lý `RejectedExecutionException` khi tải vượt khả năng.

Các lựa chọn thực thi:

- `AsyncContext.start(Runnable)` yêu cầu container chạy tác vụ bằng thread do container quản lý.
- Executor của ứng dụng cho phép kiểm soát riêng worker, queue và chính sách từ chối.
- Không nên tự tạo một thread mới cho mỗi request.
- Không dùng queue không giới hạn để che giấu việc dependency không đáp ứng tải.
- Nếu công việc lâu hoặc không cần giữ HTTP request mở, cân nhắc đưa công việc vào job queue/background worker và trả mã tiếp nhận công việc cho client.

Async chỉ chuyển cách quản lý request và thread. Tổng năng lực vẫn bị giới hạn bởi CPU, bộ nhớ, database connection, dịch vụ ngoài và số worker có thể chạy.

## 12. Đo lường và troubleshooting Servlet async

Cần quan sát riêng số request đang async, thời gian async, timeout, lỗi, dispatch và trạng thái executor. Chỉ nhìn số request đang xử lý hoặc số thread của Connector không đủ để đánh giá.

| Triệu chứng | Hướng kiểm tra |
|---|---|
| `startAsync()` ném IllegalStateException | Servlet và mọi Filter trong chain có `asyncSupported=true` không; response đã commit chưa |
| Request thread vẫn bận lâu sau startAsync | Dispatch ban đầu chưa trả về; Servlet/Filter còn chạy hoặc bị block |
| Async request không bao giờ kết thúc | Thiếu `complete()` hoặc `dispatch()`; callback bị bỏ sót |
| Nhiều request timeout | Dependency chậm, executor queue, timeout không đồng bộ hoặc công việc nền không được hủy |
| Executor queue tăng liên tục | Tốc độ tạo tác vụ vượt tốc độ xử lý; dependency là nút thắt |
| Response bị ghi trùng hoặc lỗi committed | Nhiều thread cùng ghi response hoặc nhiều nhánh cùng kết thúc request |
| CPU thấp nhưng worker async bận | Tác vụ chờ database, HTTP client, lock hoặc I/O |
| Listener không nhận sự kiện chu kỳ mới | Chưa đăng ký listener lại trong `onStartAsync()` khi request bắt đầu chu kỳ async mới |

Các chỉ số nên theo dõi:

- Số request async đang hoạt động.
- Thời gian từ `startAsync()` đến `complete()` hoặc dispatch cuối.
- Tỷ lệ timeout và error callback.
- Số lần dispatch và số chu kỳ async trên mỗi request.
- Số worker đang hoạt động, queue size và task bị từ chối của executor.
- Thời gian chờ database/HTTP client và số connection trong pool.
- Thread dump để tìm thread đang block, deadlock hoặc giữ lock.
- p50/p95/p99 latency, throughput và error rate của endpoint.

Khi điều tra, lấy thread dump ở thời điểm tải cao và đối chiếu với metric async. Nếu request thread ban đầu đã về pool nhưng executor worker đang block ở JDBC, vấn đề nằm ở tác vụ nền hoặc dependency. Nếu request thread vẫn nằm trong Filter/Servlet ban đầu, dispatch chưa kết thúc nên container chưa thể tái sử dụng thread đó.

## 13. Khi nào nên dùng Servlet async?

Servlet async hữu ích khi request cần tồn tại trong lúc chờ công việc mà không cần giữ request thread ban đầu. Một số trường hợp:

| Tình huống | Hướng tiếp cận |
|---|---|
| Chờ dịch vụ bên ngoài phản hồi | AsyncContext với HTTP client có timeout và cancellation |
| Tác vụ tạo báo cáo mất nhiều thời gian | AsyncContext dispatch đến Servlet/JSP render kết quả |
| Streaming hoặc upload/download | Xem xét Servlet non-blocking I/O và backpressure |
| Tác vụ nền không cần response ngay | Job queue/background worker và API polling/callback |
| CRUD ngắn, dependency phản hồi nhanh | Servlet synchronous thường đơn giản và đủ hiệu quả |
| Công việc CPU nặng | Executor có giới hạn, điều tiết tải và kiểm soát CPU; async không làm giảm chi phí tính toán |

Không nên chuyển toàn bộ endpoint sang async theo mặc định. Async làm vòng đời request phức tạp hơn, cần quản lý timeout, thread safety, error handling và tài nguyên. Chỉ nên áp dụng khi thời gian chờ và số request đồng thời cho thấy lợi ích rõ ràng.

## 14. Checklist triển khai async trong production

- [ ] Servlet và toàn bộ Filter Chain hỗ trợ async.
- [ ] Gọi `startAsync()` khi request/response còn hợp lệ.
- [ ] Xác định chính xác dispatch ban đầu kết thúc ở đâu; không kỳ vọng thread được trả về ngay tại dòng startAsync.
- [ ] Chọn rõ cách hoàn tất: dispatch về container hoặc complete.
- [ ] Đặt timeout AsyncContext và timeout riêng cho từng dependency.
- [ ] Có xử lý onComplete, onTimeout, onError và chu kỳ async mới khi cần.
- [ ] Executor có số worker và queue hữu hạn; xử lý từ chối tác vụ.
- [ ] Không để nhiều thread cùng ghi response.
- [ ] Hủy công việc nền và giải phóng tài nguyên khi timeout/error/client disconnect.
- [ ] Theo dõi số request async, latency, timeout, queue và dependency.
- [ ] Kiểm thử tải với dependency chậm, client ngắt kết nối và request timeout.
- [ ] Kiểm tra shutdown ứng dụng có dừng executor và tác vụ nền đúng cách.

Servlet async giúp Tomcat tách thời gian sống của request khỏi thời gian chiếm dụng request thread ban đầu. Thread chỉ được trả về pool sau khi dispatch ban đầu kết thúc; request tiếp tục tồn tại cho đến khi ứng dụng dispatch và hoàn tất hoặc gọi complete. Hiểu đúng mốc này là nền tảng để thiết kế executor, timeout và xử lý lỗi mà không làm cạn thread hoặc giữ request vô thời hạn.
