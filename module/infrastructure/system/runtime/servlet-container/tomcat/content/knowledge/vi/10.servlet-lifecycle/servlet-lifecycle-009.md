# AsyncContext, dispatch, timeout và AsyncListener

Servlet asynchronous processing cho phép một HTTP request tiếp tục tồn tại sau khi Servlet trả quyền điều khiển ban đầu về Tomcat. Trong thời gian chờ I/O hoặc kết quả từ dịch vụ khác, worker thread đã nhận request có thể được giải phóng để xử lý công việc khác. Khi có kết quả, ứng dụng có thể ghi response qua `AsyncContext`, dispatch lại đến một Servlet hoặc tài nguyên khác, hoặc kết thúc request.

Các API trung tâm là `request.startAsync()`, `AsyncContext.dispatch()`, `AsyncContext.complete()`, `AsyncContext.setTimeout()` và `AsyncListener`. Chúng quản lý vòng đời bất đồng bộ ở tầng Servlet. Chúng không tự biến một lời gọi database hay HTTP client đồng bộ thành non-blocking; ứng dụng vẫn phải dùng client bất đồng bộ hoặc Executor có giới hạn nếu muốn tránh giữ thread trong lúc chờ.

## 1. Vì sao cần Servlet asynchronous processing?

Trong xử lý Servlet đồng bộ, Tomcat cấp một worker thread để chạy Filter và Servlet. Nếu Servlet gọi database, gọi HTTP service hoặc chờ một sự kiện I/O lâu, worker thread thường bị giữ cho đến khi xử lý xong response. Khi nhiều request cùng chờ, thread pool có thể cạn dù CPU chưa bão hòa.

Async processing tách thời gian sống của HTTP request khỏi thời gian chiếm dụng worker thread ban đầu:

- Request và response vẫn tồn tại trong async cycle.
- Worker thread ban đầu được trả về container sau khi lượt dispatch hiện tại kết thúc.
- Công việc có thể tiếp tục trên một Executor hoặc callback bất đồng bộ.
- Khi kết quả sẵn sàng, ứng dụng ghi response hoặc yêu cầu Tomcat dispatch lại.

```mermaid
sequenceDiagram
    participant C as Client
    participant T as Tomcat
    participant S as Servlet
    participant E as Async service
    C->>T: HTTP request
    T->>S: REQUEST dispatch (worker A)
    S->>S: request.startAsync()
    S-->>T: Kết thúc lượt dispatch ban đầu
    Note over T: Worker A được trả về pool
    T->>E: Bắt đầu tác vụ bất đồng bộ
    Note over C,E: Request vẫn đang mở; ứng dụng chờ kết quả
    E-->>T: Kết quả hoặc lỗi
    T->>S: Ghi response hoặc ASYNC dispatch (worker B)
    S-->>T: AsyncContext.complete()
    T-->>C: Response hoàn tất
```

Async hữu ích cho I/O có thời gian chờ dài, long polling, streaming, gọi dịch vụ ngoài và các workflow cần giữ HTTP response mở. Với tác vụ CPU-bound, async không làm phép tính chạy nhanh hơn; cần kiểm soát số worker và năng lực CPU.

## 2. Vòng đời của một async request

Một async cycle thường đi qua các bước sau:

1. Client gửi request; Tomcat thực hiện `REQUEST` dispatch qua các Filter và Servlet được ánh xạ.
2. Servlet gọi `request.startAsync()` hoặc `request.startAsync(request, response)`.
3. Servlet và Filter kết thúc lượt dispatch ban đầu. Container giữ request/response trong trạng thái async và trả worker thread về pool.
4. Ứng dụng chờ kết quả bằng callback, CompletionStage, I/O event hoặc Executor.
5. Khi có kết quả, ứng dụng gọi `AsyncContext.dispatch()` để chạy lại Filter/Servlet với `DispatcherType.ASYNC`, hoặc ghi response rồi gọi `complete()`.
6. Nếu Servlet trong async dispatch gọi `startAsync()` lần nữa, một async cycle mới bắt đầu. Nếu không, container hoàn tất request sau khi async dispatch kết thúc.
7. `AsyncListener` nhận các callback về timeout, lỗi, hoàn tất và việc bắt đầu async cycle mới.

```mermaid
flowchart TD
    A[REQUEST dispatch] --> B{isAsyncSupported?}
    B -->|No| X[Không được startAsync]
    B -->|Yes| C[startAsync]
    C --> D[Servlet/Filter trả worker về pool]
    D --> E[Chờ tác vụ hoặc I/O]
    E --> F{Kết quả / timeout / lỗi?}
    F -->|Kết quả, ghi trực tiếp| G[Ghi response]
    G --> H[complete]
    F -->|Kết quả, cần Servlet xử lý| I[dispatch]
    I --> J[ASYNC Filter và Servlet]
    J --> K{startAsync lần nữa?}
    K -->|Có| D
    K -->|Không| L[Container hoàn tất request]
    F -->|Timeout hoặc lỗi| M[AsyncListener xử lý]
    M --> H
```

Điểm cần nhớ là `startAsync()` không hoàn tất request. Nó chỉ bắt đầu chế độ async. Request kết thúc khi ứng dụng gọi `complete()`, khi async dispatch hoàn tất mà không bắt đầu cycle mới, hoặc khi container kết thúc request theo xử lý timeout/error.

## 3. Điều kiện để bắt đầu async

Servlet asynchronous processing thuộc Servlet API từ phiên bản 3.0. Để gọi `startAsync()` thành công, toàn bộ chuỗi xử lý request cần cho phép async:

- Servlet đích được khai báo `asyncSupported=true`.
- Mỗi Filter đã tham gia xử lý request cũng được khai báo hỗ trợ async.
- Request đang ở một dispatch hợp lệ và response chưa commit.
- Async cycle chưa được kết thúc hoặc chuyển sang trạng thái không còn cho phép bắt đầu.

Nếu một Servlet hoặc Filter trong chain không hỗ trợ async, `request.isAsyncSupported()` có thể trả về `false`; gọi `startAsync()` khi đó sẽ ném `IllegalStateException`.

Ví dụ khai báo Servlet bằng annotation:

```java
@WebServlet(value = "/reports", asyncSupported = true)
public class ReportServlet extends HttpServlet {
    // Xử lý request bất đồng bộ.
}
```

Hoặc trong `web.xml`:

```xml
<servlet>
    <servlet-name>ReportServlet</servlet-name>
    <servlet-class>com.example.web.ReportServlet</servlet-class>
    <async-supported>true</async-supported>
</servlet>
```

Filter cũng phải bật async support:

```java
@WebFilter(urlPatterns = "/*", asyncSupported = true)
public class CorrelationFilter implements Filter {
    @Override
    public void doFilter(ServletRequest request,
                         ServletResponse response,
                         FilterChain chain)
            throws IOException, ServletException {
        chain.doFilter(request, response);
    }
}
```

Trong `web.xml`, phần tử `<async-supported>true</async-supported>` được khai báo trong cấu hình Filter tương ứng. Giá trị mặc định của `asyncSupported` là `false` nếu không khai báo.

### 3.1. Hai cấu hình Filter khác nhau

Không nhầm `asyncSupported` với dispatcher mapping:

| Cấu hình | Trả lời câu hỏi |
|---|---|
| `asyncSupported=true` | Filter/Servlet có cho phép request bắt đầu async processing không? |
| `dispatcherTypes = ASYNC` hoặc `<dispatcher>ASYNC</dispatcher>` | Filter có được gọi lại khi `AsyncContext.dispatch()` tạo ASYNC dispatch không? |

Một Filter có thể hỗ trợ async nhưng không được ánh xạ cho ASYNC dispatcher; khi đó Filter tham gia request ban đầu nhưng không chạy lại trong lần async dispatch. Ngược lại, chỉ thêm ASYNC vào dispatcher mapping không làm Filter trở nên async-supported.

## 4. Bắt đầu async bằng AsyncContext

### 4.1. `startAsync()`

```java
AsyncContext asyncContext = request.startAsync();
```

Overload không tham số dùng request và response gốc của container. Nếu ứng dụng đang dùng `HttpServletRequestWrapper` hoặc `HttpServletResponseWrapper`, các wrapper đó không được giữ trong AsyncContext được tạo bằng overload này.

### 4.2. `startAsync(request, response)`

```java
AsyncContext asyncContext = request.startAsync(
        wrappedRequest,
        wrappedResponse);
```

Overload này cho phép ứng dụng truyền request/response hiện tại, bao gồm wrapper cần giữ trong async cycle. Các object truyền vào phải là object hợp lệ thuộc request/response hiện tại theo contract của Servlet API.

`AsyncContext.hasOriginalRequestAndResponse()` cho biết AsyncContext có đang dùng request/response gốc hay không. Điều này hữu ích khi Filter hoặc framework cần biết wrapper có được giữ lại hay không.

### 4.3. Các phương thức thường dùng

| API | Tác dụng |
|---|---|
| `getRequest()` | Lấy request của async cycle |
| `getResponse()` | Lấy response của async cycle |
| `setTimeout(long)` | Đặt timeout cho async cycle, tính bằng mili giây |
| `start(Runnable)` | Yêu cầu container chạy tác vụ trên thread do container quản lý |
| `dispatch()` | Dispatch lại theo URI ban đầu |
| `dispatch(String path)` | Dispatch đến path trong Context hiện tại |
| `dispatch(ServletContext, String path)` | Dispatch đến path trong Context được chỉ định nếu cross-context được phép |
| `complete()` | Hoàn tất async cycle và response |
| `addListener(AsyncListener)` | Đăng ký listener theo dõi vòng đời async |
| `createListener(Class<T>)` | Tạo listener theo cơ chế khởi tạo của web application |

`AsyncContext.start(Runnable)` dùng thread do container quản lý, nhưng không có nghĩa tác vụ sẽ không chiếm worker. Nếu Runnable thực hiện một lời gọi blocking kéo dài, thread chạy Runnable vẫn bị giữ trong thời gian đó. Với I/O thật sự bất đồng bộ, nên dùng callback từ HTTP client/driver hoặc một Executor có giới hạn, rồi chỉ dispatch/ghi response khi có kết quả.

## 5. Dispatch lại bằng AsyncContext

### 5.1. `dispatch()` không tham số

```java
asyncContext.dispatch();
```

Container dispatch lại request theo URI của request ban đầu. Filter được ánh xạ cho `DispatcherType.ASYNC` có thể chạy trước Servlet đích.

### 5.2. `dispatch(path)`

```java
asyncContext.dispatch("/reports/render");
```

Path được tính từ context root của web application hiện tại và thường bắt đầu bằng `/`. Có thể thêm query string nếu cần truyền tham số cho lần dispatch. Servlet đích đọc dữ liệu đã tính toán qua request attribute:

```java
request.setAttribute("report.result", report);
asyncContext.dispatch("/reports/render");
```

Trong Servlet `/reports/render`:

```java
Report report = (Report) request.getAttribute("report.result");
response.setContentType("application/json");
response.setCharacterEncoding("UTF-8");
response.getWriter().write(toJson(report));
```

Không cần tạo một HTTP request mới từ client. Đây là dispatch nội bộ của cùng request lifecycle.

### 5.3. Dispatch sang Context khác

`dispatch(ServletContext, path)` có thể dispatch đến Context khác khi container và ứng dụng cho phép cross-context access. Trên Tomcat, cần cấu hình cross-context phù hợp cho Context gọi. Việc này tạo phụ thuộc giữa các web application, vì vậy chỉ dùng khi có lý do rõ ràng và đã xem xét ranh giới bảo mật, classloader cùng vòng đời triển khai.

### 5.4. Một lần dispatch trong mỗi async cycle

Khi ứng dụng gọi `dispatch()`, container lên lịch cho một ASYNC dispatch và phương thức trả về. Không gọi lặp `dispatch()` hoặc `complete()` trên cùng cycle sau khi đã chuyển cycle sang trạng thái kết thúc/dispatch. Nếu Servlet đích muốn tiếp tục xử lý bất đồng bộ, nó phải gọi `startAsync()` để bắt đầu cycle mới trong lần dispatch đó.

Nếu Servlet đích không gọi `startAsync()` lần nữa, container hoàn tất request khi lần ASYNC dispatch kết thúc. Đây là điểm thường bị bỏ sót khi code chỉ dispatch đến Servlet render và chờ một lệnh `complete()` ở nơi khác.

## 6. `complete()` và kết thúc request

Nếu ứng dụng tự ghi response từ callback, gọi `complete()` sau khi đã ghi xong:

```java
HttpServletResponse asyncResponse =
        (HttpServletResponse) asyncContext.getResponse();

asyncResponse.setContentType("text/plain");
asyncResponse.setCharacterEncoding("UTF-8");
asyncResponse.getWriter().write("Report is ready");

asyncContext.complete();
```

Sau `complete()`:

- Async cycle hiện tại kết thúc.
- Container hoàn tất response và giải phóng tài nguyên request khi phù hợp.
- Không tiếp tục đọc request hoặc ghi response qua các object đã hết vòng đời.
- Listener nhận callback `onComplete()`.

`complete()` có thể được gọi từ thread ứng dụng. Tuy nhiên, ứng dụng phải bảo đảm chỉ có một nhánh điều khiển response và kết thúc cycle. Nếu callback hoàn tất đồng thời với timeout hoặc error handler, cần phối hợp bằng trạng thái atomic/lock để tránh ghi response hai lần hoặc gọi `complete()` nhiều lần.

## 7. Timeout của async request

Async request có thể chờ vô thời hạn nếu ứng dụng không đặt timeout và dependency không trả kết quả. Timeout giúp giới hạn thời gian giữ request, socket và các tài nguyên liên quan.

### 7.1. Đặt timeout theo request

```java
AsyncContext asyncContext = request.startAsync();
asyncContext.setTimeout(20_000); // 20 giây
```

Timeout được tính bằng mili giây. Ứng dụng có thể đặt timeout phù hợp với loại nghiệp vụ, ví dụ báo cáo có thể chờ lâu hơn health check. Không nên tắt timeout cho mọi request vì callback bị mất hoặc dependency treo có thể làm request tồn tại quá lâu.

### 7.2. Timeout mặc định ở Tomcat Connector

Tomcat cung cấp thuộc tính `asyncTimeout` trên Connector để đặt timeout mặc định cho async request. Giá trị mặc định thường là 30.000 ms; cần kiểm tra tài liệu của đúng nhánh Tomcat đang vận hành. `AsyncContext.setTimeout()` có thể đặt timeout riêng cho từng request sau khi async cycle bắt đầu.

Ví dụ:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    asyncTimeout="30000" />
```

Giá trị timeout phải phối hợp với timeout của reverse proxy, load balancer, client, database và HTTP client. Nếu proxy đóng kết nối sau 15 giây nhưng Tomcat chờ 30 giây, callback có thể hoàn tất sau khi client đã ngắt kết nối.

### 7.3. Điều gì xảy ra khi timeout?

Khi async timeout xảy ra, container gọi `AsyncListener.onTimeout()`. Ứng dụng nên quyết định rõ sẽ trả lỗi, dispatch đến error handler hay kết thúc cycle. Trong callback timeout, cần kiểm tra trạng thái response và tránh ghi nội dung nếu response đã commit hoặc client đã ngắt kết nối.

Timeout của Servlet không tự động hủy truy vấn database, HTTP request đang chạy hoặc tác vụ trong Executor. Ứng dụng cần lưu handle của tác vụ (Future, cancellation token hoặc request handle) và chủ động hủy/đóng tài nguyên khi timeout nếu API phía sau hỗ trợ.

## 8. AsyncListener và các sự kiện vòng đời

`AsyncListener` nhận thông báo khi async cycle gặp timeout, lỗi, hoàn tất hoặc bắt đầu cycle mới.

| Callback | Ý nghĩa | Việc ứng dụng thường làm |
|---|---|---|
| `onComplete(AsyncEvent)` | Async cycle đã hoàn tất | Ghi metric, giải phóng trạng thái ứng dụng |
| `onTimeout(AsyncEvent)` | Async timeout đã xảy ra | Hủy tác vụ nếu có thể, chọn phản hồi timeout |
| `onError(AsyncEvent)` | Có lỗi trong async processing | Ghi log, kiểm tra `event.getThrowable()`, giải phóng dependency |
| `onStartAsync(AsyncEvent)` | Một async cycle mới được bắt đầu trong async dispatch | Đăng ký lại listener cho cycle mới nếu cần |

Ví dụ listener:

```java
public class RequestAsyncListener implements AsyncListener {
    @Override
    public void onComplete(AsyncEvent event) {
        metrics.asyncCompleted();
    }

    @Override
    public void onTimeout(AsyncEvent event) {
        metrics.asyncTimedOut();
        cancelOutstandingWork(event);
    }

    @Override
    public void onError(AsyncEvent event) {
        metrics.asyncFailed();
        Throwable cause = event.getThrowable();
        log.error("Async request failed", cause);
        cancelOutstandingWork(event);
    }

    @Override
    public void onStartAsync(AsyncEvent event) {
        // Listener của cycle trước không tự động gắn vào cycle mới.
        event.getAsyncContext().addListener(this);
    }
}
```

`AsyncEvent` còn cung cấp `getAsyncContext()`, `getSuppliedRequest()` và `getSuppliedResponse()`. Không log toàn bộ request/response hoặc header nhạy cảm trong listener.

### 8.1. Vì sao cần đăng ký lại listener?

Khi một ASYNC dispatch bắt đầu async cycle mới bằng `startAsync()`, container gọi `onStartAsync()` trên listener đã đăng ký ở cycle trước. Listener muốn tiếp tục nhận callback của cycle mới phải tự đăng ký lại trên AsyncContext mới:

```java
@Override
public void onStartAsync(AsyncEvent event) {
    event.getAsyncContext().addListener(this);
}
```

Nếu bỏ bước này, listener có thể nhận callback của cycle đầu nhưng không nhận `onComplete()` hoặc `onTimeout()` của cycle tiếp theo.

## 9. Ví dụ: gọi dịch vụ bất đồng bộ rồi ghi response

Ví dụ dưới đây minh họa cách kết hợp `CompletionStage` với `AsyncContext`. Giả sử `reportService.fetchAsync()` thực sự trả kết quả bất đồng bộ, không block thread Servlet. Executor của service cần có giới hạn và được quản lý theo vòng đời ứng dụng.

```java
@WebServlet(value = "/reports", asyncSupported = true)
public class ReportServlet extends HttpServlet {
    private final ReportService reportService = ...;

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {

        AsyncContext async = request.startAsync();
        async.setTimeout(20_000);

        AtomicBoolean responseClaimed = new AtomicBoolean(false);

        async.addListener(new AsyncListener() {
            @Override
            public void onComplete(AsyncEvent event) {
                metrics.asyncCompleted();
            }

            @Override
            public void onTimeout(AsyncEvent event) {
                metrics.asyncTimedOut();
                if (responseClaimed.compareAndSet(false, true)) {
                    try {
                        HttpServletResponse asyncResponse =
                                (HttpServletResponse) event.getSuppliedResponse();
                        if (!asyncResponse.isCommitted()) {
                            asyncResponse.sendError(
                                    HttpServletResponse.SC_GATEWAY_TIMEOUT);
                        }
                    } catch (IOException e) {
                        log.warn("Cannot write timeout response", e);
                    } finally {
                        event.getAsyncContext().complete();
                    }
                }
            }

            @Override
            public void onError(AsyncEvent event) {
                metrics.asyncFailed();
            }

            @Override
            public void onStartAsync(AsyncEvent event) {
                event.getAsyncContext().addListener(this);
            }
        });

        reportService.fetchAsync().whenComplete((report, error) -> {
            if (!responseClaimed.compareAndSet(false, true)) {
                return; // Timeout/error path đã nhận quyền xử lý response.
            }

            try {
                async.start(() -> {
                    try {
                        HttpServletResponse asyncResponse =
                                (HttpServletResponse) async.getResponse();

                        if (error != null) {
                            if (!asyncResponse.isCommitted()) {
                                asyncResponse.sendError(
                                        HttpServletResponse.SC_INTERNAL_SERVER_ERROR);
                            }
                            return;
                        }

                        asyncResponse.setContentType("application/json");
                        asyncResponse.setCharacterEncoding("UTF-8");
                        asyncResponse.getWriter().write(toJson(report));
                    } catch (IOException e) {
                        log.warn("Client disconnected while writing report", e);
                    } finally {
                        async.complete();
                    }
                });
            } catch (IllegalStateException alreadyEnded) {
                // Async cycle có thể đã timeout hoặc kết thúc trước khi callback chạy.
                log.debug("Async cycle is no longer active", alreadyEnded);
            }
        });
    }
}
```

Đây là khung minh họa, cần bổ sung theo API của `ReportService` và chính sách lỗi của ứng dụng. Đặc biệt:

- `responseClaimed` minh họa việc chỉ một nhánh nhận quyền ghi response; production code phải phối hợp cả timeout, lỗi, cancellation và callback hoàn tất.
- Khi timeout, cần hủy tác vụ phía sau nếu có thể. Ví dụ trên chưa minh họa handle hủy của `CompletionStage`.
- Nếu `async.start()` không thể lên lịch do async cycle đã kết thúc, không được tiếp tục ghi response từ callback.
- Không ghi response đồng thời từ hai thread. Một thread phải sở hữu việc ghi và kết thúc response.
- Nếu dùng `sendError()`, không tiếp tục ghi body sau đó.

## 10. Async dispatch và Filter chain

Khi gọi `AsyncContext.dispatch()`, Tomcat thực hiện một dispatch mới với `DispatcherType.ASYNC`. Filter chỉ được gọi nếu mapping của nó bao gồm ASYNC.

Ví dụ `web.xml`:

```xml
<filter>
    <filter-name>RequestMetricsFilter</filter-name>
    <filter-class>com.example.web.RequestMetricsFilter</filter-class>
    <async-supported>true</async-supported>
</filter>

<filter-mapping>
    <filter-name>RequestMetricsFilter</filter-name>
    <url-pattern>/*</url-pattern>
    <dispatcher>REQUEST</dispatcher>
    <dispatcher>ASYNC</dispatcher>
</filter-mapping>
```

`async-supported=true` cho phép request bắt đầu async; `<dispatcher>ASYNC</dispatcher>` quyết định Filter có chạy trong lần dispatch lại hay không. Đây là hai cấu hình độc lập.

Một Filter đo request có thể được gọi ở REQUEST và ASYNC. Nếu tăng counter mỗi lần `doFilter()` chạy, cùng một HTTP request có thể bị đếm hai lần. Nên phân biệt dispatch count với logical request count, hoặc lưu trạng thái đo trên request attribute để chỉ ghi nhận request gốc một lần.

## 11. Async processing và non-blocking I/O

Servlet async và non-blocking I/O có liên quan nhưng không đồng nghĩa:

- **AsyncContext** tách vòng đời HTTP request khỏi worker thread của dispatch ban đầu.
- **Non-blocking I/O** cho phép đọc/ghi dữ liệu khi stream sẵn sàng, thông qua `ReadListener` hoặc `WriteListener`.

Với Servlet 3.1 trở lên, `ServletInputStream` và `ServletOutputStream` hỗ trợ readiness API. Ví dụ, `WriteListener.onWritePossible()` được gọi khi output stream có thể ghi mà không block. Ứng dụng phải bắt đầu async processing trước khi đăng ký `ReadListener`/`WriteListener`, kiểm tra `isReady()` trước khi ghi thêm dữ liệu và xử lý `onError()`.

AsyncContext hữu ích khi ứng dụng chờ một kết quả; non-blocking I/O hữu ích khi stream dữ liệu lớn hoặc chậm. Có thể dùng cùng nhau để giữ request mở và ghi response theo từng đợt mà không giữ worker thread trong lúc socket chưa sẵn sàng.

## 12. Thread safety và truyền context

Async processing tạo ranh giới thread. Request/response, session và object nghiệp vụ có thể bị truy cập từ nhiều thread nếu ứng dụng không thiết kế rõ quyền sở hữu.

- Không đọc/ghi cùng `HttpServletResponse` đồng thời từ nhiều thread.
- Không giữ `PrintWriter`, `ServletOutputStream`, request hoặc response sau khi async cycle kết thúc.
- Chỉ truyền dữ liệu cần thiết sang callback; ưu tiên object bất biến.
- Không giả định `ThreadLocal`, MDC hoặc security context tự động đi theo callback.
- Nếu cần trace ID, tenant hoặc user identity, capture và propagate bằng cơ chế của framework, sau đó dọn context khỏi thread.
- Không dùng một Executor không giới hạn. Queue lớn có thể giữ quá nhiều request và dữ liệu trong heap.
- Giới hạn số tác vụ async đang chờ và áp dụng backpressure khi dependency quá tải.

Async không làm biến mất giới hạn database pool, HTTP client pool hay CPU. Nếu mọi request async đều chờ cùng một pool nhỏ, queue vẫn tích tụ ở dependency đó.

## 13. Timeout và lỗi: phối hợp các lớp

Một request có thể đi qua nhiều timeout khác nhau:

| Lớp | Timeout cần xem xét |
|---|---|
| Tomcat Servlet async | `AsyncContext.setTimeout()` hoặc Connector `asyncTimeout` |
| HTTP client | Connect timeout, response/read timeout, request deadline |
| Database | Pool acquisition timeout, query timeout, transaction timeout |
| Reverse proxy/load balancer | Backend response timeout, idle timeout |
| Client | Request deadline hoặc thời gian chờ UI |

Nên xác định một deadline tổng thể và phân bổ ngân sách cho các dependency. Ví dụ, nếu client chờ tối đa 25 giây, không nên để Tomcat async timeout 60 giây trong khi proxy chỉ chờ 20 giây mà không có kế hoạch xử lý disconnect.

Khi timeout hoặc lỗi xảy ra:

1. Ghi nhận request ID, trạng thái async và nguyên nhân timeout/error.
2. Ngăn callback khác tiếp tục ghi response nếu nhánh timeout đã nhận quyền xử lý.
3. Hủy truy vấn hoặc HTTP call đang chạy nếu API hỗ trợ.
4. Đóng hoặc trả lại connection/pool resource.
5. Hoàn tất hoặc dispatch request đúng một lần.
6. Ghi metric timeout/error riêng để phát hiện dependency chậm.

## 14. Chẩn đoán trong Tomcat

Khi async request bị treo hoặc timeout, hãy kiểm tra:

- Servlet và tất cả Filter trong request chain có `asyncSupported=true` không.
- `request.isAsyncSupported()` và `request.isAsyncStarted()` tại các điểm thích hợp.
- Async cycle đã gọi `dispatch()` hoặc `complete()` chưa.
- AsyncListener có được đăng ký lại khi bắt đầu cycle mới không.
- Callback có bị block trên Executor, database pool hoặc HTTP client pool không.
- Async timeout có ngắn hơn/thừa so với timeout proxy và dependency không.
- Client đã ngắt kết nối trước khi callback hoàn tất chưa.
- Có race giữa timeout, error và callback thành công không.

Ghi log các mốc `async-start`, `async-dispatch`, `async-timeout`, `async-error` và `async-complete` cùng request ID. Có thể đo gauge số async request đang hoạt động, histogram thời gian chờ, counter timeout/error và thời gian xử lý sau dispatch. Access log thường ghi khi request hoàn tất nên không đủ để theo dõi mọi request đang chờ.

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `startAsync()` ném `IllegalStateException` | Servlet/Filter không hỗ trợ async hoặc response đã commit | Kiểm tra `isAsyncSupported()`, annotation và Filter chain |
| Request không kết thúc | Không gọi complete/dispatch, callback không chạy hoặc dependency treo | Thêm timeout, AsyncListener và log lifecycle |
| `onTimeout()` xảy ra thường xuyên | Timeout quá ngắn hoặc dependency chậm | Đo thời gian từng dependency, điều chỉnh deadline và năng lực xử lý |
| Callback chạy sau khi response đã complete | Race giữa timeout và tác vụ | Dùng trạng thái atomic, hủy tác vụ và chỉ một response owner |
| Filter không chạy ở async dispatch | Thiếu dispatcher mapping ASYNC | Bổ sung ASYNC mapping nếu Filter cần chạy lại |
| Filter chạy lặp và metrics tăng gấp đôi | Filter map cả REQUEST và ASYNC nhưng đếm mỗi dispatch như request mới | Tách dispatch metrics và logical request metrics |
| Async vẫn làm cạn thread pool | Tác vụ trong `AsyncContext.start()` hoặc Executor vẫn block | Dùng I/O client bất đồng bộ, pool có giới hạn và backpressure |
| Mất user/trace context | ThreadLocal không được truyền sang thread callback | Capture/propagate context rõ ràng |

## 15. Jakarta Servlet và phiên bản Tomcat

Servlet async có từ Servlet 3.0. Các ứng dụng trên Tomcat 9 dùng namespace `javax.servlet`; Tomcat 10 trở lên dùng namespace `jakarta.servlet`. Các tên API `AsyncContext`, `AsyncListener`, `AsyncEvent` và `DispatcherType` vẫn cùng vai trò, nhưng package import và dependency phải tương ứng với phiên bản container.

Ví dụ trong bài dùng Jakarta namespace. Không trộn `javax.servlet.*` với `jakarta.servlet.*` trong cùng một ứng dụng. Khi nâng từ Tomcat 9 lên Tomcat 10+, cần migration dependency và mã nguồn trước khi triển khai.

## 16. Checklist triển khai async an toàn

- [ ] Servlet và tất cả Filter trong chain có `asyncSupported=true`.
- [ ] Dispatcher mapping ASYNC được khai báo cho Filter cần chạy lại.
- [ ] Chọn đúng overload `startAsync()` để giữ hoặc bỏ wrapper theo chủ đích.
- [ ] Đặt timeout theo deadline nghiệp vụ và phối hợp với proxy/client/dependency.
- [ ] Có AsyncListener cho complete, timeout, error và start cycle mới.
- [ ] Listener được đăng ký lại trong `onStartAsync()` nếu cần theo dõi cycle mới.
- [ ] Mỗi async cycle chỉ có một nhánh kết thúc hoặc dispatch.
- [ ] Callback không ghi response sau complete hoặc đồng thời với thread khác.
- [ ] Tác vụ phía sau có thể cancel khi timeout/client disconnect.
- [ ] Executor có giới hạn; có backpressure và metric queue.
- [ ] ThreadLocal, MDC và security context được propagate có kiểm soát.
- [ ] Có metric active async request, duration, timeout và error.
- [ ] Dùng đúng namespace `javax.servlet` hoặc `jakarta.servlet` theo Tomcat.

## Kết luận

`AsyncContext` quản lý vòng đời HTTP request bất đồng bộ. `startAsync()` bắt đầu async cycle và trả worker thread ban đầu về Tomcat sau khi dispatch hiện tại kết thúc; `dispatch()` yêu cầu container chạy lại Filter/Servlet với `DispatcherType.ASYNC`; `complete()` kết thúc request; `setTimeout()` và `AsyncListener` giúp kiểm soát timeout, lỗi và các lần bắt đầu cycle mới. Async chỉ hiệu quả khi ứng dụng quản lý callback, Executor, dependency, response và thread context cẩn thận. Thiết kế một chủ sở hữu response, timeout rõ ràng, cancellation và backpressure sẽ giúp Tomcat xử lý I/O dài ổn định hơn.
