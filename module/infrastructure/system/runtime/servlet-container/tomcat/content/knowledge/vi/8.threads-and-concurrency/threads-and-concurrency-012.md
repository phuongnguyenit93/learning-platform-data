# ThreadLocal và rủi ro lưu dữ liệu qua nhiều request

`ThreadLocal` lưu một giá trị riêng cho từng thread. Nó không tự tạo phạm vi dữ liệu theo HTTP request, session hay người dùng. Trong Tomcat, worker thread thường được tái sử dụng để xử lý nhiều request khác nhau; vì vậy, giá trị đặt vào `ThreadLocal` trong request trước có thể còn tồn tại khi cùng worker xử lý request tiếp theo nếu ứng dụng không gọi `remove()`.

Đây là nguồn gốc của nhiều lỗi khó phát hiện: thông tin người dùng hoặc tenant của request trước xuất hiện trong request sau, dữ liệu request bị giữ lâu hơn vòng đời mong muốn, hoặc classloader của ứng dụng không được giải phóng sau khi undeploy. Cách sử dụng an toàn cần gắn việc thiết lập và dọn dẹp `ThreadLocal` với ranh giới xử lý công việc, đồng thời truyền context tường minh khi công việc chuyển sang thread khác.

## 1. `ThreadLocal` hoạt động như thế nào?

`ThreadLocal<T>` cung cấp một biến mà mỗi thread nhìn thấy giá trị riêng của mình. Khi thread A gọi `set(valueA)`, thread B không đọc được `valueA` qua cùng đối tượng `ThreadLocal`; B có vùng lưu trữ riêng.

```java
private static final ThreadLocal<String> CURRENT_USER = new ThreadLocal<>();

// Thread A
CURRENT_USER.set("alice");
System.out.println(CURRENT_USER.get()); // alice

// Thread B, khi chưa set giá trị của chính nó
System.out.println(CURRENT_USER.get()); // null
```

Về mặt triển khai, mỗi thread có một bảng lưu trữ nội bộ cho các giá trị ThreadLocal. Đối tượng `ThreadLocal` đóng vai trò khóa để truy cập giá trị của thread hiện tại. `set()` ghi giá trị cho thread hiện tại, `get()` đọc giá trị của thread hiện tại và `remove()` xóa entry tương ứng khỏi bảng đó.

Nếu ThreadLocal chưa có giá trị, `get()` có thể gọi `initialValue()` hoặc supplier được cung cấp qua `withInitial(...)` để tạo giá trị ban đầu cho thread đó. Giá trị khởi tạo này cũng tồn tại theo vòng đời entry của thread, không tự biến mất khi một HTTP request kết thúc.

## 2. ThreadLocal không đồng nghĩa với request scope

Trong ứng dụng Java web chạy trên Tomcat, Connector giao request cho worker thread. Thread pool giữ các thread để tái sử dụng, thay vì tạo mới một thread cho mỗi request.

Ví dụ một worker có thể xử lý lần lượt:

```text
Worker thread http-nio-8080-exec-7
    Request A: user=alice, tenant=tenant-a
    Request A kết thúc
    (thread được trả về pool)
    Request B: user=bob, tenant=tenant-b
    Request B bắt đầu trên cùng worker
```

Nếu request A gọi `ThreadLocal.set(contextA)` nhưng không gọi `remove()` khi kết thúc, request B có thể đọc nhầm `contextA` trước khi ghi đè. Nếu request B không đặt giá trị mới trên một nhánh xử lý nào đó, dữ liệu của A có thể được dùng nhầm.

Điều này không có nghĩa mọi request tiếp theo luôn chạy trên cùng một thread. Tomcat có thể chọn bất kỳ worker thread rảnh nào. Rủi ro xuất hiện khi một thread cụ thể được tái sử dụng và giá trị ThreadLocal chưa được dọn sạch.

| Khái niệm | Vòng đời |
|---|---|
| `ThreadLocal` | Theo thread hiện tại cho tới khi giá trị bị thay thế, `remove()` hoặc thread kết thúc |
| HTTP request | Từ lúc container tiếp nhận request tới khi request hoàn tất hoặc chuyển sang xử lý async |
| HTTP session | Có thể tồn tại qua nhiều request và thường gắn với định danh session |
| Servlet application context | Vòng đời của web application được triển khai trong Tomcat |

Do đó, không dùng `ThreadLocal` như thể nó tự động là một request context. Nếu ứng dụng muốn lưu thông tin tạm trong một request, phải thiết kế rõ ai đặt, ai đọc và ai dọn dẹp.

## 3. Ví dụ lỗi rò rỉ context giữa hai request

Giả sử ứng dụng có một holder lưu user hiện tại:

```java
public final class CurrentUser {
    private static final ThreadLocal<String> USER = new ThreadLocal<>();

    private CurrentUser() {
    }

    public static void set(String username) {
        USER.set(username);
    }

    public static String get() {
        return USER.get();
    }
}
```

Một filter đặt user khi request đến nhưng quên dọn:

```java
public void doFilter(ServletRequest request,
                     ServletResponse response,
                     FilterChain chain)
        throws IOException, ServletException {

    HttpServletRequest httpRequest = (HttpServletRequest) request;
    CurrentUser.set(httpRequest.getUserPrincipal().getName());
    chain.doFilter(request, response);
}
```

Nếu `chain.doFilter()` kết thúc bình thường, ném exception hoặc request bị từ chối ở một nhánh khác, giá trị vẫn nằm trong ThreadLocal vì không có bước dọn dẹp. Khi worker thread được dùng lại, mã phía sau có thể nhìn thấy user cũ.

Một lỗi tương tự xảy ra nếu code chỉ gọi `set()` khi có user nhưng không xóa giá trị cũ khi request không có principal. Không nên phụ thuộc vào việc mọi request đều ghi đè giá trị trước đó.

## 4. Thiết lập và dọn dẹp bằng `try/finally`

Nguyên tắc cơ bản là mọi lần `set()` trong một phạm vi xử lý phải có đường dọn dẹp chắc chắn bằng `remove()` trong `finally`.

```java
public final class RequestContextHolder {
    private static final ThreadLocal<RequestContext> CURRENT =
            new ThreadLocal<>();

    private RequestContextHolder() {
    }

    public static void set(RequestContext context) {
        CURRENT.set(context);
    }

    public static RequestContext get() {
        return CURRENT.get();
    }

    public static void clear() {
        CURRENT.remove();
    }
}
```

Filter có thể thiết lập context và luôn xóa sau khi chuỗi xử lý kết thúc:

```java
public class RequestContextFilter implements Filter {

    @Override
    public void doFilter(ServletRequest request,
                         ServletResponse response,
                         FilterChain chain)
            throws IOException, ServletException {

        HttpServletRequest httpRequest = (HttpServletRequest) request;

        // Phòng vệ nếu thread từng có context từ một luồng xử lý lỗi.
        RequestContextHolder.clear();

        try {
            RequestContext context = new RequestContext(
                    httpRequest.getUserPrincipal() == null
                            ? null
                            : httpRequest.getUserPrincipal().getName(),
                    httpRequest.getHeader("X-Correlation-Id"));

            RequestContextHolder.set(context);
            chain.doFilter(request, response);
        } finally {
            RequestContextHolder.clear();
        }
    }
}
```

`RequestContext` trong ví dụ là một đối tượng do ứng dụng định nghĩa; nên giữ nó bất biến và chỉ chứa dữ liệu cần thiết. Không đưa toàn bộ `HttpServletRequest`, response, session hoặc một object graph lớn vào ThreadLocal vì các đối tượng đó có vòng đời và tham chiếu riêng.

Việc `clear()` trước khi thiết lập là một lớp phòng vệ bổ sung. Điều quan trọng vẫn là `finally`: nó được thực thi khi chuỗi filter kết thúc bình thường hoặc ném exception. Không đặt `remove()` sau `chain.doFilter()` mà không dùng `finally`, vì exception sẽ bỏ qua dòng dọn dẹp.

## 5. Vì sao nên dùng `remove()` thay vì chỉ `set(null)`?

Hai cách này không hoàn toàn giống nhau:

- `set(null)` giữ entry của ThreadLocal trong bảng của thread nhưng thay giá trị thành `null`.
- `remove()` xóa entry tương ứng khỏi bảng của thread.

Với mục đích kết thúc một context tạm thời, `remove()` thể hiện đúng ý nghĩa và tránh giữ entry không cần thiết. Nếu ThreadLocal có `initialValue()` hoặc supplier, lần `get()` sau khi `remove()` có thể khởi tạo giá trị mới; vì vậy, chỉ gọi `get()` để kiểm tra sau cleanup cũng có thể tạo lại entry.

Không nên dùng `ThreadLocal.set(null)` như quy ước dọn dẹp mặc định. Dùng `remove()` trong `finally` giúp code rõ ràng và phù hợp với vòng đời của thread pool.

## 6. Rủi ro bảo mật: lộ user, tenant và quyền truy cập

Rò rỉ ThreadLocal có thể trở thành lỗi bảo mật nghiêm trọng nếu lưu:

- User ID hoặc principal.
- Tenant ID trong hệ thống multi-tenant.
- Role hoặc permission đã tính toán.
- Access token hoặc thông tin xác thực.
- Locale, timezone hoặc dữ liệu định danh nhạy cảm.

Ví dụ, request của `tenant-a` đặt tenant vào ThreadLocal. Sau khi request kết thúc, worker được tái sử dụng cho `tenant-b`. Nếu một nhánh code không đặt tenant mới nhưng vẫn đọc ThreadLocal cũ, truy vấn dữ liệu có thể chạy dưới tenant sai. Đây có thể dẫn đến đọc hoặc ghi dữ liệu chéo tenant.

Các nguyên tắc bảo vệ:

1. Luôn xác thực và phân quyền từ nguồn tin cậy ở ranh giới request; không coi giá trị ThreadLocal còn sót là bằng chứng danh tính.
2. Đặt context từ principal/credential đã được xác minh, không lấy một header tùy ý làm danh tính tin cậy.
3. Dùng `try/finally` để xóa context trên mọi nhánh xử lý.
4. Không lưu token hoặc secret nếu mã xử lý có thể nhận dữ liệu cần thiết qua tham số an toàn hơn.
5. Kiểm thử nhiều request của các user/tenant khác nhau trên cùng worker để phát hiện rò rỉ.
6. Không dùng ThreadLocal thay thế kiểm tra quyền ở tầng service hoặc repository.

ThreadLocal chỉ cô lập giá trị giữa các thread. Nó không tự bảo đảm tính đúng đắn của authorization, không mã hóa dữ liệu và không bảo vệ dữ liệu khỏi code khác đang chạy trên cùng thread.

## 7. `InheritableThreadLocal` không giải quyết an toàn việc truyền context vào thread pool

`InheritableThreadLocal` cho phép thread con nhận giá trị kế thừa từ thread cha tại thời điểm thread con được tạo. Cơ chế này thường bị nhầm với việc tự truyền context cho từng task được submit vào Executor.

Thread pool tái sử dụng thread. Worker có thể được tạo từ một request đầu tiên, kế thừa context của request đó, rồi sau này xử lý task của request khác. Việc submit task mới không tự động tạo worker thread mới và cũng không cập nhật giá trị kế thừa theo context của task hiện tại.

Ví dụ minh họa rủi ro:

```java
private static final InheritableThreadLocal<String> USER =
        new InheritableThreadLocal<>();

ExecutorService pool = Executors.newFixedThreadPool(1);

USER.set("alice");
pool.submit(() -> System.out.println(USER.get()));

USER.set("bob");
pool.submit(() -> System.out.println(USER.get()));
```

Nếu worker được tạo trong lúc context của `alice` đang tồn tại, worker có thể giữ giá trị kế thừa đó cho cả hai task. Task thứ hai không tự động nhận `bob` chỉ vì thread submit đã đổi context. Hành vi thực tế còn phụ thuộc thời điểm worker được tạo, nhưng đây chính là lý do không dùng `InheritableThreadLocal` như một cơ chế context propagation cho thread pool.

Ngoài ra, giá trị kế thừa mặc định có thể là cùng một object reference; nếu object mutable, thread cha và thread con có thể cùng nhìn thấy object đó. Không nên giả định cơ chế kế thừa tạo bản sao sâu an toàn.

## 8. Truyền context qua Executor một cách tường minh

Khi task cần một phần context từ request hiện tại, hãy chụp một snapshot nhỏ, bất biến, rồi thiết lập và dọn dẹp trên worker thread.

Ví dụ wrapper cho `Runnable`:

```java
public final class ContextTasks {
    private ContextTasks() {
    }

    public static Runnable withContext(Runnable task) {
        RequestContext captured = RequestContextHolder.get();

        return () -> {
            RequestContext previous = RequestContextHolder.get();
            try {
                if (captured == null) {
                    RequestContextHolder.clear();
                } else {
                    RequestContextHolder.set(captured);
                }
                task.run();
            } finally {
                if (previous == null) {
                    RequestContextHolder.clear();
                } else {
                    RequestContextHolder.set(previous);
                }
            }
        };
    }
}
```

Sử dụng:

```java
executor.submit(ContextTasks.withContext(() -> {
    RequestContext context = RequestContextHolder.get();
    generateReport(context);
}));
```

Ví dụ trên minh họa việc truyền context có kiểm soát. Trong thread pool thông thường, worker nên không có context trước task; việc khôi phục `previous` giúp wrapper hoạt động đúng hơn khi có lồng nhau hoặc executor chạy task ngay trên thread gọi. Cần bảo đảm `RequestContext` bất biến hoặc được sao chép an toàn, không giữ request/response hoặc đối tượng gắn với vòng đời servlet.

Nếu task không cần context, không truyền nó. Truyền ít dữ liệu nhất có thể giúp tránh kéo dài vòng đời của principal, session hoặc object graph của web application.

## 9. Servlet asynchronous processing và thread khác

Khi servlet gọi `request.startAsync()`, việc xử lý có thể tiếp tục sau khi thread ban đầu rời khỏi filter/servlet. Callback, `AsyncContext.start(...)` hoặc một Executor có thể chạy trên thread khác. ThreadLocal của worker ban đầu không tự động xuất hiện trên thread tiếp tục xử lý.

Ví dụ khái quát:

```java
AsyncContext asyncContext = request.startAsync();
RequestContext captured = RequestContextHolder.get();

asyncContext.start(() -> {
    try {
        if (captured != null) {
            RequestContextHolder.set(captured);
        }

        // Thực hiện công việc async cần context.
        processAsyncWork();
        asyncContext.complete();
    } catch (RuntimeException ex) {
        // Ghi nhận lỗi và hoàn tất theo chính sách ứng dụng.
        asyncContext.complete();
        throw ex;
    } finally {
        RequestContextHolder.clear();
    }
});
```

Đây là ví dụ khái niệm; code production cần quyết định cách xử lý exception, response, timeout và race condition để không gọi `complete()` nhiều lần hoặc ghi response sau khi request đã hoàn tất. Nếu `captured` có thể null, cần xóa context trước khi chạy task để không sử dụng giá trị cũ trên worker.

`asyncSupported=true` trên filter/servlet chỉ cho phép async processing; nó không tự động truyền ThreadLocal. Nếu filter cần chạy lại ở async dispatch, cấu hình dispatcher type `ASYNC` phù hợp. Tuy nhiên, callback bất đồng bộ không nhất thiết là một dispatch qua filter; phải truyền context ở điểm chuyển thread thực tế.

## 10. ThreadLocal và logging MDC

Nhiều logging framework cung cấp MDC (Mapped Diagnostic Context) để gắn thông tin như correlation ID, trace ID hoặc user ID vào log của thread hiện tại. MDC thường dựa trên cơ chế thread-local, vì vậy cũng chịu rủi ro còn dữ liệu sau khi thread được tái sử dụng.

Ví dụ:

```java
try {
    MDC.put("correlationId", correlationId);
    MDC.put("requestPath", request.getRequestURI());

    chain.doFilter(request, response);
} finally {
    MDC.clear();
}
```

Nếu ứng dụng chỉ đặt một số key và có thể tồn tại MDC context khác, có thể lưu trạng thái trước rồi khôi phục đúng cách hoặc xóa các key do filter sở hữu. Dùng `MDC.clear()` khi filter chịu trách nhiệm toàn bộ MDC của request và không có thành phần khác cần giữ giá trị trong phạm vi đó.

Khi gọi Executor hoặc xử lý async, MDC cũng cần được truyền qua snapshot và dọn dẹp trên thread thực thi. Một số framework có task decorator hoặc context propagation integration để làm việc này; vẫn cần hiểu cơ chế và xác minh cleanup.

## 11. Rò rỉ bộ nhớ và classloader khi undeploy

Tomcat dùng thread pool có thread sống lâu hơn một web application. Nếu một worker thread của container giữ tham chiếu tới object được tạo bởi classloader của ứng dụng, classloader đó có thể không được garbage collector giải phóng sau khi ứng dụng undeploy.

Một tình huống có thể gây rò rỉ:

1. Web application khai báo một `static ThreadLocal` và giá trị của nó là object thuộc classloader của ứng dụng.
2. Một thread sống lâu của Tomcat đặt giá trị đó vào ThreadLocalMap.
3. Ứng dụng bị undeploy; classloader đáng lẽ có thể được thu hồi.
4. Entry trong ThreadLocalMap hoặc một tham chiếu liên quan vẫn giữ object của ứng dụng.
5. Object đó giữ tham chiếu tới classloader, khiến classloader không được giải phóng.

Trong triển khai Java, khóa của một entry ThreadLocalMap được giữ bằng weak reference, nhưng value được giữ bằng strong reference. Nếu key bị thu gom mà value chưa được dọn khỏi bảng, entry stale vẫn có thể giữ value cho tới khi bảng được làm sạch. Đây là một trong các cơ chế khiến ThreadLocal không được cleanup có thể góp phần gây classloader leak.

Các nguyên nhân liên quan khác gồm:

- Ứng dụng tạo thread riêng nhưng không dừng thread khi context bị undeploy.
- Thread hoặc executor sống lâu giữ `Runnable`, `Callable`, callback hoặc context classloader của ứng dụng.
- Timer, JDBC driver, logging handler hoặc thư viện giữ tham chiếu tới classloader.
- ThreadLocal chứa object lớn, request/session hoặc cache không được xóa.

Tomcat có cơ chế phát hiện và trong một số trường hợp cố gắng xử lý các tham chiếu gây leak khi web application dừng. Log có thể cảnh báo về ThreadLocal hoặc thread do ứng dụng tạo. Không nên dựa vào cơ chế dọn dẹp của Tomcat thay cho việc ứng dụng tự quản lý vòng đời thread và gọi `remove()` đúng lúc.

## 12. Không lưu object có vòng đời dài trong ThreadLocal

Một số loại dữ liệu không nên đặt trong ThreadLocal của worker Tomcat:

| Dữ liệu | Rủi ro | Cách phù hợp hơn |
|---|---|---|
| `HttpServletRequest` / `HttpServletResponse` | Giữ object request sau khi response kết thúc; dùng nhầm ở request khác | Truyền qua tham số trong chuỗi xử lý hoặc dùng request attribute |
| `HttpSession` | Giữ session lâu hơn dự kiến, tạo tham chiếu và lỗi đồng thời | Dùng session API trong request; chỉ lưu dữ liệu cần thiết |
| Principal hoặc security context | Rò rỉ danh tính/role giữa request | Dùng security framework và cleanup filter; truyền snapshot rõ ràng khi async |
| Entity hoặc object graph lớn | Giữ heap và classloader | Truyền ID hoặc dữ liệu nhỏ, tải lại khi cần |
| Database connection | Connection bị giữ ngoài transaction và pool lifecycle | Dùng connection/transaction manager theo scope |
| Request body hoặc payload | Giữ bộ nhớ lớn và dữ liệu nhạy cảm | Xử lý theo luồng hoặc lưu trữ có vòng đời rõ ràng |

ThreadLocal phù hợp hơn với dữ liệu nhỏ, tạm thời, gắn với thao tác trên một thread như correlation ID hoặc context bất biến ngắn hạn. Ngay cả các dữ liệu này cũng phải được cleanup.

## 13. Thay thế ThreadLocal bằng cơ chế phù hợp hơn

Trước khi dùng ThreadLocal, hãy xem xét các cách sau:

- **Truyền tham số tường minh:** phù hợp nhất khi muốn thấy rõ dependency và luồng dữ liệu giữa các method.
- **Servlet request attribute:** phù hợp với dữ liệu chỉ sống trong một HTTP request và cần được chia sẻ giữa filter, servlet hoặc component trong request đó.
- **Session attribute:** chỉ dùng cho dữ liệu thực sự cần tồn tại qua nhiều request của cùng session; phải xét bảo mật và concurrency.
- **Request-scoped bean:** Spring hoặc CDI có cơ chế scope theo request, giúp quản lý vòng đời ở framework thay vì tự duy trì ThreadLocal.
- **Context propagation library:** phù hợp khi cần truyền trace/security context qua Executor, nhưng cần cấu hình và kiểm tra cleanup.
- **ScopedValue hoặc cấu trúc scope hiện đại của Java:** có thể phù hợp cho một số luồng xử lý có lexical/dynamic scope rõ ràng khi phiên bản Java hỗ trợ; không tự giải quyết mọi tích hợp với Servlet async hoặc thư viện cũ.

Nếu dữ liệu cần sống qua nhiều request, ThreadLocal là lựa chọn sai phạm vi. Nếu dữ liệu cần đi qua nhiều thread, phải có cơ chế truyền context rõ ràng thay vì mong ThreadLocal tự chia sẻ.

## 14. Kiểm thử rò rỉ ThreadLocal

Một bài kiểm thử hữu ích nên ép hai request chạy tuần tự trên cùng một worker thread, sau đó xác minh request thứ hai không nhìn thấy context của request thứ nhất.

Có thể kiểm thử ở tầng unit bằng một Executor chỉ có một thread:

```java
ExecutorService singleWorker = Executors.newSingleThreadExecutor();
try {
    singleWorker.submit(() -> {
        RequestContextHolder.set(contextFor("alice"));
        // Giả lập kết thúc request.
        RequestContextHolder.clear();
    }).get();

    RequestContext next = singleWorker.submit(
            RequestContextHolder::get).get();

    if (next != null) {
        throw new AssertionError("ThreadLocal context leaked");
    }
} finally {
    singleWorker.shutdownNow();
}
```

Trong integration test với Tomcat, cần tạo endpoint thử nghiệm có thể trả thread name và context hiện tại, rồi gửi request theo cách kiểm soát để tái sử dụng worker. Không dựa vào việc hai request bất kỳ tình cờ dùng cùng thread; cần giới hạn pool trong môi trường test hoặc dùng một cơ chế đồng bộ để buộc request đi qua cùng worker.

Các kịch bản cần kiểm tra:

1. Request thành công: context được xóa sau response.
2. Request ném exception: context vẫn được xóa.
3. Request bị từ chối hoặc principal null: không đọc lại context cũ.
4. Async request: context được truyền rõ ràng tới thread tiếp tục và được xóa sau task.
5. Executor task: worker không giữ context sau khi task kết thúc hoặc thất bại.
6. Undeploy/redeploy: không còn thread ứng dụng hoặc ThreadLocal value giữ classloader cũ.
7. Multi-tenant: request của tenant khác không thể nhìn thấy user, tenant hoặc quyền của request trước.

Khi kiểm tra production-like environment, có thể dùng thread dump, heap dump, log Tomcat và công cụ theo dõi classloader để điều tra. Không bật endpoint debug hiển thị principal/token thật cho người dùng cuối.

## 15. Các lỗi thường gặp và hướng điều tra

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Request B nhìn thấy user của request A | ThreadLocal không được remove trên worker tái sử dụng | Tìm mọi `set()` và xác nhận có `remove()` trong `finally` |
| Chỉ rò rỉ khi request trước ném exception | Cleanup nằm sau lời gọi có thể ném exception | Đưa cleanup vào `finally` và kiểm thử exception path |
| Async callback không có trace/user context | ThreadLocal không tự truyền sang thread khác | Chụp context và truyền rõ ràng tới callback/task |
| Task Executor dùng nhầm context cũ | Worker pool giữ giá trị từ task trước hoặc InheritableThreadLocal bị dùng sai | Cleanup ở cuối task, bỏ inheritance không phù hợp và dùng task wrapper |
| Heap tăng sau nhiều lần redeploy | Thread sống lâu giữ object/classloader của ứng dụng | Kiểm tra ThreadLocal, thread do app tạo, executor, timer và heap dump |
| Log của request có correlation ID sai | MDC chưa được xóa hoặc context không được truyền đúng | Kiểm tra MDC put/clear và propagation qua async |
| Dữ liệu tenant bị truy cập chéo | Context tenant cũ được dùng lại hoặc nguồn tenant không đáng tin | Kiểm tra ranh giới xác thực, filter setup/cleanup và authorization ở service |

## 16. Checklist sử dụng ThreadLocal an toàn trong Tomcat

- Xác định dữ liệu thực sự cần gắn với thread; ưu tiên tham số tường minh hoặc request scope khi phù hợp.
- Không nhầm ThreadLocal scope với HTTP request/session scope.
- Đặt giá trị ở ranh giới xử lý rõ ràng và gọi `remove()` trong `finally`.
- Cleanup cả khi request lỗi, bị từ chối, timeout hoặc xử lý bất đồng bộ.
- Không dựa vào `InheritableThreadLocal` để truyền context theo từng task của thread pool.
- Khi chuyển sang Executor hoặc async callback, truyền snapshot nhỏ và bất biến, sau đó cleanup trên worker.
- Không lưu request, response, session, connection hoặc object graph lớn trong ThreadLocal.
- Dọn MDC và security context theo đúng lifecycle của framework.
- Dừng executor, timer và thread do ứng dụng tạo khi Context undeploy.
- Kiểm thử request liên tiếp trên cùng worker, exception path, async path và redeploy.
- Theo dõi log cảnh báo thread leak, classloader leak và heap growth.

## 17. Tự kiểm tra kiến thức

1. Vì sao `ThreadLocal` không phải request scope dù mỗi request thường được xử lý trên một worker thread?
2. Điều gì có thể xảy ra nếu filter gọi `set()` nhưng không gọi `remove()` trong `finally`?
3. Phân biệt `set(null)` và `remove()`.
4. Vì sao `InheritableThreadLocal` không truyền context đúng theo từng task khi dùng thread pool?
5. Cần làm gì khi Servlet chuyển sang asynchronous processing hoặc submit task vào Executor?
6. ThreadLocal có thể góp phần gây classloader leak sau undeploy theo cơ chế nào?
7. Vì sao lưu `HttpServletRequest`, `HttpSession` hoặc database connection trong ThreadLocal là rủi ro?
8. Thiết kế một test chứng minh request của tenant B không nhìn thấy context của tenant A khi cùng worker thread được tái sử dụng.

## 18. Kết luận

`ThreadLocal` cô lập giá trị theo thread, trong khi Tomcat tái sử dụng worker thread qua nhiều request. Vì vậy, dữ liệu không được dọn sạch có thể rò rỉ từ request trước sang request sau, gây sai ngữ cảnh, vi phạm phân tách tenant, giữ bộ nhớ hoặc cản trở giải phóng classloader khi undeploy. Hãy thiết lập context ở ranh giới xử lý, xóa bằng `remove()` trong `finally`, và truyền snapshot tường minh khi công việc chuyển sang Executor hoặc async thread. Khi dữ liệu thuộc request, session hoặc security scope, ưu tiên cơ chế quản lý vòng đời tương ứng thay vì dùng ThreadLocal như một kho lưu trữ lâu dài.
