# Request dispatcher: forward, include và xử lý bất đồng bộ

Trong một ứng dụng web chạy trên Apache Tomcat, một request có thể được chuyển từ Servlet này sang tài nguyên khác trong cùng ứng dụng mà không tạo một HTTP connection mới. `RequestDispatcher` cung cấp hai cách dispatch đồng bộ là `forward()` và `include()`. Servlet asynchronous processing cho phép request tiếp tục tồn tại sau khi lượt xử lý ban đầu trả worker thread về pool, rồi hoàn tất response hoặc dispatch tiếp khi có kết quả.

Ba cơ chế này giải quyết các nhu cầu khác nhau:

- **`forward()`** chuyển quyền tạo response cho tài nguyên đích. Nội dung đã ghi trong response buffer chưa commit sẽ bị xóa trước khi dispatch.
- **`include()`** chèn output của tài nguyên đích vào response hiện tại. Tài nguyên được include không được thay đổi status hoặc header của response.
- **Async processing** giữ HTTP request mở trong khi công việc tiếp tục bất đồng bộ; worker thread ban đầu có thể được giải phóng để xử lý request khác.

Hiểu đúng dispatch type, vòng đời request và response giúp tránh lỗi response đã commit, Filter chạy thiếu hoặc chạy lặp, request async bị timeout và tài nguyên nội bộ bị lộ qua đường dẫn không được bảo vệ.

## 1. RequestDispatcher nằm ở đâu trong luồng xử lý?

Tomcat Connector tiếp nhận HTTP request và Catalina định tuyến đến Context cùng Servlet phù hợp. Sau khi một Servlet được gọi, ứng dụng có thể yêu cầu container dispatch nội bộ đến Servlet hoặc tài nguyên khác. Dispatch nội bộ không tạo một TCP connection mới và không quay lại điểm vào HTTP Connector như một request từ client.

```mermaid
flowchart TD
    C[Client] --> CN[Tomcat Connector]
    CN --> M[Mapper chọn Host, Context, Wrapper]
    M --> R[Servlet xử lý REQUEST]
    R --> F{Chọn cách xử lý}
    F -->|forward| FW[RequestDispatcher.forward]
    F -->|include| IN[RequestDispatcher.include]
    F -->|async| AS[request.startAsync]
    FW --> FT[Target Servlet / JSP - FORWARD]
    IN --> IT[Target Servlet / JSP - INCLUDE]
    AS --> WAIT[Chờ I/O hoặc tác vụ bất đồng bộ]
    WAIT --> AD[AsyncContext.dispatch - ASYNC]
    WAIT --> AC[AsyncContext.complete]
    FT --> OUT[Response]
    IT --> OUT
    AD --> AT[Target Servlet / Filter - ASYNC]
    AT --> OUT
    AC --> OUT
    OUT --> C
```

Trong quá trình dispatch, Tomcat tạo luồng xử lý mới bên trong cùng request lifecycle và gán `DispatcherType` tương ứng. Filter có thể được ánh xạ riêng cho từng loại dispatch. Vì vậy, request ban đầu và lần forward/include/async dispatch không nhất thiết chạy cùng một tập Filter.

## 2. Lấy RequestDispatcher

Có hai cách phổ biến để lấy dispatcher theo đường dẫn:

```java
// Đường dẫn bắt đầu bằng / được tính từ context root.
RequestDispatcher dispatcher = getServletContext()
        .getRequestDispatcher("/WEB-INF/views/order.jsp");

// RequestDispatcher lấy từ request cũng hỗ trợ đường dẫn tương đối.
RequestDispatcher relativeDispatcher = request
        .getRequestDispatcher("../views/order.jsp");
```

Quy tắc đường dẫn:

- `ServletContext.getRequestDispatcher(path)` yêu cầu path bắt đầu bằng `/` và được tính tương đối từ context root của ứng dụng.
- `ServletRequest.getRequestDispatcher(path)` cho phép path tuyệt đối trong context (bắt đầu bằng `/`) hoặc path tương đối với đường dẫn request hiện tại.
- Path có thể kèm query string; query parameter đích được xử lý theo quy tắc của Servlet API.
- Nếu không tìm được tài nguyên đích phù hợp, dispatcher có thể là `null`; cần kiểm tra trước khi gọi `forward()` hoặc `include()`.

Ví dụ kiểm tra:

```java
RequestDispatcher dispatcher = request.getRequestDispatcher(
        "/WEB-INF/views/order.jsp");

if (dispatcher == null) {
    response.sendError(HttpServletResponse.SC_NOT_FOUND);
    return;
}
```

### 2.1. Named dispatcher

Ngoài dispatch theo URL pattern, ứng dụng có thể lấy dispatcher theo tên Servlet:

```java
RequestDispatcher dispatcher = getServletContext()
        .getNamedDispatcher("AuditServlet");
```

Named dispatcher hữu ích khi muốn gọi một Servlet đã đăng ký trong cùng Context mà không phụ thuộc URL pattern. Tên phải khớp `servlet-name` trong `web.xml` hoặc tên Servlet được đăng ký tương ứng. Nếu không có Servlet với tên đó, kết quả có thể là `null`.

### 2.2. Phạm vi Context

Thông thường, dispatcher lấy từ request hoặc ServletContext được dùng trong cùng web application. Servlet API có hỗ trợ lấy Context khác qua `ServletContext.getContext()` trong môi trường cho phép cross-context access; trên Tomcat, ứng dụng gọi cần được cấu hình `crossContext="true"` ở Context của chính nó để lấy tham chiếu Context khác. Không nên bật cross-context chỉ để tiện gọi ứng dụng khác: nó tạo thêm liên kết giữa các ứng dụng và cần xem xét quyền truy cập, classloader, session và ranh giới bảo mật.

Nếu hai ứng dụng cần trao đổi nghiệp vụ, API nội bộ, message broker hoặc dịch vụ dùng chung thường tạo ranh giới rõ hơn so với dispatch trực tiếp qua Context khác.

## 3. `forward()`: chuyển quyền xử lý response

`forward()` chuyển request hiện tại sang một tài nguyên phía server, thường là Servlet hoặc JSP. Tài nguyên đích tiếp tục xử lý cùng request và tạo response gửi về client.

Ví dụ Controller Servlet nạp dữ liệu rồi forward đến JSP nằm trong `WEB-INF`:

```java
@WebServlet("/orders/detail")
public class OrderDetailServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws ServletException, IOException {

        Order order = orderService.findById(
                request.getParameter("id"));

        if (order == null) {
            response.sendError(HttpServletResponse.SC_NOT_FOUND);
            return;
        }

        request.setAttribute("order", order);
        RequestDispatcher dispatcher = request.getRequestDispatcher(
                "/WEB-INF/views/order-detail.jsp");
        dispatcher.forward(request, response);
    }
}
```

Client chỉ gọi `/orders/detail`; Tomcat gọi Servlet và Servlet forward đến JSP. Thư mục `WEB-INF` không được client truy cập trực tiếp qua URL, nhưng tài nguyên bên trong có thể được ứng dụng dispatch nội bộ. Đây là cách thường dùng để giữ JSP view ngoài vùng truy cập trực tiếp.

### 3.1. Điều kiện và tác động của forward

- Response chưa được commit. Nếu response đã commit, `forward()` ném `IllegalStateException`.
- Nếu response chưa commit, container xóa nội dung trong response buffer trước khi gọi tài nguyên đích. Header đã đặt và chưa commit thường vẫn còn; phần body đã ghi trong buffer bị loại bỏ.
- Tài nguyên đích chịu trách nhiệm tạo nội dung response cuối cùng. Khi forward hoàn tất, container hoàn tất response theo vòng đời request.
- Request và response được truyền vào `forward()` có thể là wrapper; wrapper cần được chuyển tiếp nếu ứng dụng muốn tài nguyên đích nhìn thấy hành vi đã bọc.
- `DispatcherType` của lần gọi đích là `FORWARD`.

Không nên ghi body rồi mới forward với kỳ vọng giữ nguyên phần body trước đó. Nếu cần ghép nội dung của nhiều tài nguyên, dùng `include()`.

### 3.2. Forward attributes

Container lưu thông tin request ban đầu trong các request attribute khi forward lần đầu. Các key có dạng `jakarta.servlet.forward.*` trong Jakarta Servlet và `javax.servlet.forward.*` trong Servlet API cũ.

| Attribute Jakarta | Nội dung |
|---|---|
| `jakarta.servlet.forward.request_uri` | Request URI ban đầu |
| `jakarta.servlet.forward.context_path` | Context path ban đầu |
| `jakarta.servlet.forward.servlet_path` | Servlet path ban đầu |
| `jakarta.servlet.forward.path_info` | Path info ban đầu, nếu có |
| `jakarta.servlet.forward.query_string` | Query string ban đầu |

Có thể dùng các hằng số `RequestDispatcher.FORWARD_REQUEST_URI`, `FORWARD_CONTEXT_PATH`, `FORWARD_SERVLET_PATH`, `FORWARD_PATH_INFO` và `FORWARD_QUERY_STRING` để tránh gõ sai tên attribute:

```java
String originalUri = (String) request.getAttribute(
        RequestDispatcher.FORWARD_REQUEST_URI);
```

Các attribute này giúp ghi log hoặc xử lý view biết request gốc đến từ đâu. Không nên dùng chúng thay cho kiểm tra quyền truy cập; chúng chỉ mô tả đường đi của request.

## 4. `include()`: chèn output của tài nguyên khác

`include()` gọi tài nguyên đích và chèn phần output mà tài nguyên đó ghi vào response hiện tại. Sau khi tài nguyên được include kết thúc, luồng điều khiển quay lại tài nguyên gọi để tiếp tục tạo response.

Ví dụ JSP ghép navigation và nội dung trang:

```jsp
<%@ page contentType="text/html; charset=UTF-8" %>
<html>
<body>
    <header>
        <jsp:include page="/WEB-INF/fragments/navigation.jsp" />
    </header>

    <main>
        <jsp:include page="/WEB-INF/fragments/order-summary.jsp" />
    </main>
</body>
</html>
```

`<jsp:include>` là action của JSP, dùng cơ chế include của Servlet container. Với Servlet thuần, có thể gọi trực tiếp:

```java
response.setContentType("text/html");
response.setCharacterEncoding("UTF-8");
PrintWriter out = response.getWriter();

out.println("<header>");
request.getRequestDispatcher("/WEB-INF/fragments/navigation.jsp")
        .include(request, response);
out.println("</header>");
```

### 4.1. Response của tài nguyên được include

Tài nguyên được include chỉ đóng góp nội dung body. Container truyền một response wrapper để ngăn tài nguyên đó thay đổi metadata của response bên ngoài. Những thao tác như `setStatus`, `sendError`, `sendRedirect`, `setHeader`, `addHeader` và thay đổi content type trong include không có hiệu lực đối với response chính.

Vì vậy:

- Servlet gọi include quyết định status code và header của response.
- Tài nguyên include có thể ghi body tại vị trí hiện tại.
- Sau khi include hoàn tất, Servlet gọi tiếp tục ghi nội dung.
- Không dùng include để thực hiện redirect hoặc thay đổi status của toàn request.

### 4.2. Include attributes

Container cung cấp thông tin về tài nguyên được include qua các attribute `jakarta.servlet.include.*` (hoặc `javax.servlet.include.*` trong API cũ):

| Attribute Jakarta | Nội dung |
|---|---|
| `jakarta.servlet.include.request_uri` | Request URI của tài nguyên được include |
| `jakarta.servlet.include.context_path` | Context path của tài nguyên được include |
| `jakarta.servlet.include.servlet_path` | Servlet path của tài nguyên được include |
| `jakarta.servlet.include.path_info` | Path info của tài nguyên được include, nếu có |
| `jakarta.servlet.include.query_string` | Query string của tài nguyên được include |

Các attribute này đặc biệt hữu ích khi một JSP hoặc Servlet dùng chung cho nhiều URL và cần biết URL đích của lần include. Chúng không thay đổi ý nghĩa của request gốc mà tài nguyên gọi đang xử lý.

## 5. So sánh `forward()` và `include()`

| Tiêu chí | `forward()` | `include()` |
|---|---|---|
| Mục đích | Chuyển việc tạo response cho tài nguyên đích | Chèn output của tài nguyên đích vào response hiện tại |
| Body buffer | Xóa nội dung buffer chưa commit trước khi dispatch | Giữ nội dung hiện tại và ghi output include tại vị trí hiện tại |
| Status/header | Tài nguyên đích có thể tạo response nếu chưa commit | Tài nguyên include không được thay đổi status/header của response chính |
| Luồng điều khiển | Quay lại caller khi tài nguyên đích kết thúc, nhưng response thuộc kết quả forward | Quay lại caller để ghi tiếp response |
| Dispatcher type | `FORWARD` | `INCLUDE` |
| Attribute mô tả target | `jakarta.servlet.forward.*` | `jakarta.servlet.include.*` |
| Trường hợp dùng | Controller → JSP, Servlet → Servlet xử lý tiếp | Layout, fragment, header/footer hoặc nội dung dùng chung |

Không thể gọi `forward()` sau khi response đã commit. `include()` có thể được gọi trong lúc response đang được tạo, kể cả khi caller đã ghi một phần body; tuy nhiên vẫn phải tuân thủ trạng thái và quy tắc buffer của response.

## 6. DispatcherType và Filter chain

Servlet API định nghĩa các dispatcher type sau:

| DispatcherType | Khi nào xuất hiện? | Ví dụ |
|---|---|---|
| `REQUEST` | Request ban đầu từ client hoặc dispatch thông thường vào ứng dụng | Browser gọi `/orders/detail` |
| `FORWARD` | Request được chuyển bằng `RequestDispatcher.forward()` | Servlet forward sang JSP |
| `INCLUDE` | Tài nguyên được gọi bằng `RequestDispatcher.include()` | JSP include navigation fragment |
| `ASYNC` | Request được dispatch lại bằng `AsyncContext.dispatch()` | Callback hoàn tất rồi dispatch sang Servlet kết xuất |
| `ERROR` | Container thực hiện error-page dispatch | Servlet gọi `sendError(404)` và có error page |

Filter mapping có thể chỉ định dispatcher type. Nếu không khai báo dispatcher trong `web.xml`, mapping mặc định áp dụng cho `REQUEST`. `asyncSupported` cũng mặc định là `false` nếu không khai báo; Filter không hỗ trợ async có thể làm `request.isAsyncSupported()` trả về `false` cho phần xử lý tiếp theo.

Ví dụ `web.xml`:

```xml
<filter>
    <filter-name>RequestAuditFilter</filter-name>
    <filter-class>com.example.web.RequestAuditFilter</filter-class>
    <async-supported>true</async-supported>
</filter>

<filter-mapping>
    <filter-name>RequestAuditFilter</filter-name>
    <url-pattern>/*</url-pattern>
    <dispatcher>REQUEST</dispatcher>
    <dispatcher>FORWARD</dispatcher>
    <dispatcher>INCLUDE</dispatcher>
    <dispatcher>ASYNC</dispatcher>
    <dispatcher>ERROR</dispatcher>
</filter-mapping>
```

Với annotation:

```java
@WebFilter(
    urlPatterns = "/*",
    dispatcherTypes = {
        DispatcherType.REQUEST,
        DispatcherType.FORWARD,
        DispatcherType.INCLUDE,
        DispatcherType.ASYNC,
        DispatcherType.ERROR
    },
    asyncSupported = true
)
public class RequestAuditFilter implements Filter {
    // Ghi nhận request và tiếp tục chain.
}
```

Một Filter có thể chạy nhiều lần trong cùng request lifecycle nếu request được forward, include hoặc async dispatch và mapping có chứa các dispatcher type tương ứng. Cần thiết kế logging và metrics để tránh đếm trùng request. Ngược lại, nếu Filter xác thực chỉ map `REQUEST`, lần `FORWARD` hoặc `ASYNC` sau đó có thể không chạy qua Filter đó. Hãy đặt kiểm tra quyền tại đúng tầng và bảo đảm mọi đường truy cập tới tài nguyên nhạy cảm đều được bảo vệ.

## 7. Request/response wrapper trong dispatch

`HttpServletRequestWrapper` và `HttpServletResponseWrapper` cho phép Filter hoặc Servlet thay đổi cách request/response được quan sát. Ví dụ wrapper có thể bổ sung header, chuẩn hóa parameter hoặc ghi nhận dữ liệu response.

Khi gọi `forward()` hoặc `include()`, ứng dụng nên truyền request/response hiện tại (có wrapper nếu đang dùng wrapper) để tài nguyên đích tiếp tục nhận đúng hành vi đã bọc:

```java
chain.doFilter(wrappedRequest, wrappedResponse);

RequestDispatcher dispatcher = wrappedRequest.getRequestDispatcher(
        "/WEB-INF/views/result.jsp");
dispatcher.forward(wrappedRequest, wrappedResponse);
```

Nếu gọi `request.startAsync()` không tham số, AsyncContext dùng request/response gốc không bị wrapper. Nếu cần giữ wrapper trong giai đoạn async, dùng overload `startAsync(request, response)` và truyền các wrapper mong muốn. Wrapper phải tuân thủ contract của Servlet API, đặc biệt với response commit, writer/output stream và các thao tác chỉ được phép trước khi response commit.

Đừng giữ wrapper hoặc request/response object rồi sử dụng sau khi request lifecycle đã kết thúc. Sau `complete()` hoặc khi container kết thúc dispatch, ứng dụng không được tiếp tục ghi response.

## 8. Xử lý bất đồng bộ với AsyncContext

### 8.1. Vì sao cần async processing?

Trong xử lý đồng bộ, worker thread của Tomcat thường bị giữ trong suốt thời gian Servlet chờ database, HTTP service, message broker hoặc một sự kiện khác. Nếu có nhiều request chờ I/O lâu, thread pool có thể cạn dù CPU không bận.

Servlet asynchronous processing cho phép Servlet bắt đầu async cycle, trả quyền điều khiển về container và giải phóng worker thread ban đầu. Request và response vẫn còn tồn tại cho đến khi ứng dụng gọi `complete()`, dispatch tiếp hoặc container xử lý timeout/error.

```mermaid
sequenceDiagram
    participant C as Client
    participant T as Tomcat
    participant S as Servlet
    participant D as Async service
    C->>T: HTTP request
    T->>S: REQUEST dispatch (worker A)
    S->>S: request.startAsync()
    S-->>T: Trả worker A về pool
    T->>D: Tác vụ bất đồng bộ
    Note over C,D: Request vẫn in-flight; worker A có thể phục vụ request khác
    D-->>T: Kết quả hoàn tất
    T->>S: Ghi response hoặc ASYNC dispatch (worker B)
    S-->>T: AsyncContext.complete()
    T-->>C: HTTP response kết thúc
```

### 8.2. Điều kiện để gọi `startAsync()`

- Servlet phải hỗ trợ async bằng `asyncSupported=true` trong annotation hoặc `<async-supported>true</async-supported>` trong `web.xml`; thuộc tính này mặc định là `false` nếu không khai báo.
- Các Filter đã tham gia xử lý request cũng phải hỗ trợ async. Nếu có Filter không hỗ trợ, `request.isAsyncSupported()` có thể là `false` và `startAsync()` không hợp lệ.
- Response chưa được commit và request vẫn đang trong phạm vi xử lý hợp lệ.
- Ứng dụng phải quản lý timeout, lỗi, client disconnect và việc hoàn tất async cycle.

Ví dụ khai báo:

```java
@WebServlet(value = "/reports", asyncSupported = true)
public class ReportServlet extends HttpServlet {
    // Xử lý async request.
}
```

Filter áp dụng cho đường đi đó cũng cần `asyncSupported=true` nếu request phải bắt đầu async.

### 8.3. Các thao tác của AsyncContext

| API | Vai trò |
|---|---|
| `request.startAsync()` | Bắt đầu async cycle bằng request/response gốc |
| `request.startAsync(request, response)` | Bắt đầu async cycle và giữ wrapper được truyền vào |
| `asyncContext.getRequest()` | Lấy request gắn với async cycle |
| `asyncContext.getResponse()` | Lấy response gắn với async cycle |
| `asyncContext.setTimeout(ms)` | Đặt timeout cho async cycle |
| `asyncContext.start(Runnable)` | Yêu cầu container chạy tác vụ trên thread được quản lý |
| `asyncContext.dispatch()` | Dispatch lại theo URI ban đầu |
| `asyncContext.dispatch(path)` | Dispatch đến path trong Context hiện tại |
| `asyncContext.dispatch(context, path)` | Dispatch đến path trong Context được chỉ định, nếu được phép |
| `asyncContext.complete()` | Báo container hoàn tất async cycle và response |
| `asyncContext.addListener(listener)` | Đăng ký callback theo dõi vòng đời async |

`dispatch()` chuyển request sang một lần dispatch mới với `DispatcherType.ASYNC`; Filter map cho ASYNC có thể chạy lại. `complete()` kết thúc async cycle và cho container hoàn tất response. Đây là hai hướng kết thúc khác nhau; không gọi tiếp `dispatch()` sau khi đã complete hoặc dùng AsyncContext đã hết hiệu lực.

### 8.4. Ví dụ async với CompletionStage

Ví dụ sau giả định `reportService.fetchAsync()` thực sự trả về `CompletionStage` và không block thread gọi. Khi kết quả sẵn sàng, ứng dụng dùng `AsyncContext.start()` để ghi response trên thread do container quản lý:

```java
@WebServlet(value = "/reports", asyncSupported = true)
public class ReportServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {

        AsyncContext async = request.startAsync();
        async.setTimeout(30_000);

        reportService.fetchAsync().whenComplete((report, error) -> {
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
                        // Ghi log; client có thể đã ngắt kết nối.
                    } finally {
                        async.complete();
                    }
                });
            } catch (IllegalStateException alreadyCompleted) {
                // Async cycle có thể đã timeout hoặc kết thúc trước callback.
            }
        });
    }
}
```

Đây là khung minh họa; production code cần đồng bộ hóa đường kết thúc khi callback, timeout và lỗi xảy ra gần nhau. Chỉ một nhánh được quyền hoàn tất hoặc dispatch request. Có thể dùng `AtomicBoolean` để bảo đảm một lần kết thúc, đăng ký `AsyncListener` để xử lý `onTimeout`, `onError`, `onComplete` và ghi log. Khi timeout, ứng dụng cần chọn chính sách rõ ràng: trả lỗi, dispatch đến error handler hoặc hoàn tất response.

Không tạo thread không được quản lý trong Servlet để giữ request. Dùng `AsyncContext.start()`, Executor có giới hạn hoặc cơ chế concurrency do nền tảng cung cấp. Nếu tác vụ bất đồng bộ lại block trên một thread pool không giới hạn, điểm nghẽn chỉ chuyển sang pool khác.

### 8.5. AsyncListener và vòng đời

`AsyncListener` cho phép quan sát các sự kiện:

| Callback | Khi nào gọi? |
|---|---|
| `onComplete` | Async cycle đã hoàn tất |
| `onTimeout` | Async request vượt timeout |
| `onError` | Có lỗi trong quá trình async |
| `onStartAsync` | Một async cycle mới bắt đầu từ dispatch async trước đó |

Ví dụ đăng ký listener để ghi nhận vòng đời:

```java
async.addListener(new AsyncListener() {
    @Override
    public void onComplete(AsyncEvent event) {
        metrics.asyncCompleted();
    }

    @Override
    public void onTimeout(AsyncEvent event) {
        metrics.asyncTimedOut();
    }

    @Override
    public void onError(AsyncEvent event) {
        metrics.asyncFailed();
    }

    @Override
    public void onStartAsync(AsyncEvent event) {
        // Đăng ký lại listener nếu ứng dụng bắt đầu async cycle mới.
        event.getAsyncContext().addListener(this);
    }
});
```

Khi request được dispatch lại và bắt đầu async cycle mới, listener cần được đăng ký lại nếu muốn tiếp tục nhận callback của cycle mới. Không giả định listener tự động tồn tại qua mọi async cycle.

## 9. Async dispatch và Filter

Có hai cách phổ biến để hoàn tất một async request:

- Ghi response trực tiếp qua `AsyncContext.getResponse()` rồi gọi `complete()`.
- Gọi `dispatch()` để container chạy lại Filter/Servlet trong một ASYNC dispatch; Servlet đích ghi response rồi kết thúc async cycle.

Ví dụ dispatch đến Servlet kết xuất:

```java
AsyncContext async = request.startAsync();
async.setTimeout(20_000);

reportService.fetchAsync().whenComplete((report, error) -> {
    if (error != null) {
        async.getRequest().setAttribute("report.error", error);
    } else {
        async.getRequest().setAttribute("report.data", report);
    }
    async.dispatch("/reports/render");
});
```

Servlet `/reports/render` được gọi trong ASYNC dispatch. Filter chỉ chạy ở lần này nếu mapping của nó bao gồm `DispatcherType.ASYNC`. Tài nguyên đích có thể đọc attribute, tạo response và kết thúc async cycle theo quy tắc xử lý async.

Khi chọn dispatch thay vì ghi response trực tiếp, cần xác định rõ nơi gọi `complete()` và xử lý exception. Nếu dispatch đến tài nguyên không tồn tại hoặc Filter/Servlet đích phát sinh lỗi, container có thể thực hiện error handling; hãy theo dõi `AsyncListener` và error page để tránh request treo đến timeout.

## 10. Timeout, client disconnect và tài nguyên

Async không có nghĩa request tồn tại vô hạn hoặc miễn phí tài nguyên. Trong thời gian chờ, server vẫn giữ request/response state, AsyncContext, callback, timer và có thể giữ socket. Cần đặt timeout phù hợp cho từng loại tác vụ.

Các timeout cần được phối hợp:

- Async timeout trong Servlet container.
- Connect/read/response timeout của HTTP client hoặc database operation.
- Timeout của reverse proxy/load balancer.
- Timeout phía client.

Nếu timeout ở proxy ngắn hơn async timeout của Tomcat, proxy có thể đóng connection trước khi ứng dụng hoàn tất. Callback vẫn có thể chạy sau đó; ứng dụng phải xử lý client disconnect và tránh ghi response vào connection đã đóng.

Không giữ `HttpServletRequest`, `HttpServletResponse`, `PrintWriter` hoặc `ServletOutputStream` để dùng sau khi async cycle đã complete. Không lưu request/response vào session hoặc biến static. Khi cần dữ liệu cho callback, hãy trích xuất các giá trị cần thiết thành object bất biến trước khi trả worker thread.

ThreadLocal, MDC logging context và security context không tự động được bảo đảm truyền sang thread khác. Nếu callback cần user identity, tenant, trace ID hoặc correlation ID, hãy capture và propagate theo cơ chế của framework; luôn xóa context khỏi thread sau khi xử lý để tránh rò dữ liệu giữa request.

## 11. Bảo mật khi dùng forward, include và async

- Không forward theo path do client cung cấp mà không kiểm tra allowlist. Tránh biến dispatcher thành open redirect nội bộ hoặc đường truy cập tài nguyên ngoài dự kiến.
- Không include JSP hoặc fragment chứa dữ liệu nhạy cảm chỉ dựa trên giả định URL gốc đã được bảo vệ. Kiểm tra quyền ở controller/resource đích và cấu hình Filter phù hợp.
- Xem xét các dispatcher type trong Filter xác thực và authorization. Filter chỉ map `REQUEST` có thể không chạy trong `FORWARD` hoặc `ASYNC`; tài nguyên đích vẫn phải được bảo vệ.
- Không dùng `include()` để tin rằng nội dung được include đã được escape. Output HTML vẫn phải encode theo ngữ cảnh để tránh XSS.
- Không cho callback async sử dụng dữ liệu session hoặc security context mà không có quy tắc đồng bộ và truyền context rõ ràng.
- Hạn chế số async request đồng thời và kích thước queue của Executor; nếu không, client có thể tạo lượng tác vụ chờ làm cạn bộ nhớ.
- Khi async timeout hoặc client disconnect, hủy tác vụ phía sau nếu có thể và giải phóng connection/pool resource.

## 12. Tomcat, Jakarta Servlet và namespace API

Ví dụ trong bài dùng namespace `jakarta.servlet`, phù hợp với Tomcat 10 trở lên. Tomcat 9 và các phiên bản Servlet cũ sử dụng namespace `javax.servlet`. Khi chuyển ứng dụng từ Tomcat 9 sang Tomcat 10+, cần chuyển dependency, import, Filter, Servlet và thư viện liên quan sang Jakarta namespace theo kế hoạch migration. Không trộn `javax.servlet.*` và `jakarta.servlet.*` trong cùng một ứng dụng.

Tên dispatcher attribute cũng thay đổi theo namespace: `javax.servlet.forward.*`/`javax.servlet.include.*` ở API cũ và `jakarta.servlet.forward.*`/`jakarta.servlet.include.*` ở API Jakarta. Các hằng số `RequestDispatcher` giúp mã nguồn tránh phụ thuộc vào chuỗi literal.

## 13. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| `IllegalStateException` khi gọi `forward()` | Response đã commit hoặc async/request lifecycle không còn hợp lệ | Kiểm tra `response.isCommitted()`, thứ tự ghi body và dispatch |
| Nội dung đã ghi biến mất sau forward | Container xóa response buffer chưa commit trước khi forward | Không ghi body trước forward; chuyển dữ liệu qua request attribute |
| Header/status không đổi sau include | Include response wrapper bỏ qua thao tác metadata | Đặt header/status ở Servlet gọi include |
| Filter chạy hai lần | Filter map cho cả REQUEST và FORWARD/INCLUDE/ASYNC | Kiểm tra DispatcherType và thiết kế idempotent/logging |
| Filter xác thực không chạy ở forward/async | Mapping chỉ bao gồm REQUEST | Thêm dispatcher type cần thiết và bảo vệ tài nguyên đích |
| `startAsync()` ném `IllegalStateException` | Servlet hoặc một Filter trong chain không hỗ trợ async; response đã commit | Kiểm tra `isAsyncSupported()`, annotation/XML và trạng thái response |
| Async request treo đến timeout | Không gọi `complete()`/`dispatch()`, callback bị mất hoặc dependency không trả kết quả | Đăng ký AsyncListener, kiểm tra timeout và callback lifecycle |
| Async callback ghi response sau khi đã complete | Race giữa timeout, error và callback | Đồng bộ hóa nhánh kết thúc; dùng cờ atomic và xử lý disconnect |
| Request async không giữ wrapper | Dùng `startAsync()` thay vì `startAsync(request, response)` | Truyền wrapper vào overload phù hợp |
| Security context hoặc MDC bị mất trong callback | ThreadLocal không được truyền tự động | Capture/propagate context theo framework và dọn context sau callback |

Khi điều tra, ghi nhận `DispatcherType`, request URI, context path, servlet path, path info, async state, request ID và thời gian từ lúc bắt đầu đến khi complete. Không ghi Cookie, Authorization header, token hoặc dữ liệu cá nhân vào log.

## 14. Checklist thiết kế dispatch và async

- [ ] Dùng `forward()` khi tài nguyên đích chịu trách nhiệm tạo response cuối cùng.
- [ ] Dùng `include()` khi cần ghép output; status/header được đặt ở tài nguyên gọi.
- [ ] Kiểm tra response chưa commit trước khi forward.
- [ ] Đưa dữ liệu giữa Servlet và JSP qua request attribute, không qua biến static.
- [ ] Hiểu path của `ServletContext.getRequestDispatcher()` và `ServletRequest.getRequestDispatcher()`.
- [ ] Cấu hình Filter cho đúng dispatcher type: REQUEST, FORWARD, INCLUDE, ASYNC và ERROR.
- [ ] Đặt `asyncSupported=true` trên Servlet và toàn bộ Filter cần tham gia async.
- [ ] Đặt async timeout và xử lý onTimeout/onError/onComplete.
- [ ] Chỉ một nhánh được complete hoặc dispatch mỗi async cycle.
- [ ] Dùng Executor có giới hạn và giải phóng dependency resource khi timeout/disconnect.
- [ ] Propagate trace/security context một cách rõ ràng qua thread boundary.
- [ ] Dùng nhất quán `jakarta.servlet` hoặc `javax.servlet` theo phiên bản Tomcat.

## Kết luận

`RequestDispatcher.forward()` chuyển quyền tạo response cho tài nguyên đích; `include()` chèn output của tài nguyên đích vào response hiện tại và giữ quyền quyết định status/header ở tài nguyên gọi. Servlet asynchronous processing giữ request tồn tại trong khi worker thread ban đầu được giải phóng, sau đó ứng dụng hoàn tất response hoặc dispatch lại bằng `AsyncContext`. Khi cấu hình đúng dispatcher type cho Filter, quản lý response commit, timeout, wrapper và thread context, các cơ chế này giúp tổ chức ứng dụng Tomcat rõ ràng và xử lý I/O dài mà không giữ worker thread không cần thiết.
