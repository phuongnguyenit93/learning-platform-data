# Phạm vi request, session và application

## 1. Vì sao Servlet có nhiều phạm vi dữ liệu?

Một ứng dụng web phục vụ nhiều request từ nhiều người dùng cùng lúc. Có dữ liệu chỉ cần tồn tại trong một lần xử lý request, có dữ liệu cần giữ giữa các request của cùng một người dùng, và có dữ liệu dùng chung cho toàn bộ ứng dụng. Servlet API cung cấp ba phạm vi thường gặp để quản lý những vòng đời này:

- **Request scope:** dữ liệu gắn với một đối tượng `ServletRequest`/`HttpServletRequest`, tồn tại trong vòng đời xử lý request đó.
- **Session scope:** dữ liệu gắn với một `HttpSession`, thường đại diện cho một phiên tương tác của người dùng trong một web application.
- **Application scope:** dữ liệu gắn với `ServletContext`, được chia sẻ giữa các request và session trong cùng một web application.

Ba phạm vi khác nhau về thời gian sống, phạm vi chia sẻ và cách xử lý đồng thời. Chọn sai phạm vi có thể gây rò rỉ dữ liệu giữa người dùng, mất trạng thái, giữ bộ nhớ quá lâu hoặc tạo lỗi race condition.

Ví dụ, kết quả tìm kiếm trung gian chỉ dùng khi forward từ Servlet sang JSP phù hợp với request scope. Giỏ hàng của người dùng có thể thuộc session scope. Danh sách cấu hình bất biến hoặc cache dùng chung có thể thuộc application scope, nếu có chính sách đồng bộ và làm mới phù hợp.

## 2. So sánh ba phạm vi

| Tiêu chí | Request | Session | Application |
|---|---|---|---|
| API chính | `ServletRequest` / `HttpServletRequest` | `HttpSession` | `ServletContext` |
| Cách truy cập attribute | `request.setAttribute()` / `getAttribute()` | `session.setAttribute()` / `getAttribute()` | `servletContext.setAttribute()` / `getAttribute()` |
| Phạm vi chia sẻ | Các thành phần xử lý cùng request | Các request thuộc cùng session trong một Context | Tất cả request/session trong cùng Context |
| Vòng đời | Một request, có thể kéo dài qua async processing | Từ khi tạo đến invalidate hoặc hết hạn | Từ khi Context khởi tạo đến khi Context bị hủy |
| Phù hợp với | Dữ liệu tạm, kết quả xử lý, thông tin truyền qua forward/include | Trạng thái người dùng qua nhiều request | Dữ liệu dùng chung, cache, service registry nội bộ ứng dụng |
| Rủi ro chính | Dùng sau khi request kết thúc hoặc tạo trạng thái phụ thuộc thread | Truy cập đồng thời, session fixation, tiêu thụ bộ nhớ | Race condition, chia sẻ nhầm dữ liệu, rò rỉ tài nguyên |

Sơ đồ phạm vi:

```text
Tomcat instance
└── Web application / Context: /shop
    ├── ServletContext (application scope)
    │   ├── shared configuration
    │   └── shared cache / service reference
    │
    ├── HttpSession: user A
    │   ├── request A1 -> request attributes
    │   └── request A2 -> request attributes
    │
    └── HttpSession: user B
        ├── request B1 -> request attributes
        └── request B2 -> request attributes
```

Sơ đồ cho thấy nhiều request có thể dùng chung một session, và nhiều session cùng truy cập một ServletContext. Mỗi request vẫn có request object riêng. Application scope không có nghĩa là dữ liệu được chia sẻ giữa mọi ứng dụng trong cùng Tomcat: mỗi web application Context có `ServletContext` riêng.

## 3. Request scope: dữ liệu của một lần xử lý

Request scope phù hợp với dữ liệu chỉ có ý nghĩa trong quá trình xử lý một request. Ví dụ:

- Kết quả xác thực hoặc phân loại request đã được filter thực hiện.
- DTO hoặc kết quả truy vấn được chuyển từ Servlet sang JSP.
- Thông báo lỗi hoặc dữ liệu validation để render lại form.
- Correlation ID, thông tin trace hoặc metadata nội bộ của request.

Servlet API lưu dữ liệu request-scoped bằng request attributes:

```java
request.setAttribute("order", order);
request.setAttribute("pageTitle", "Order details");

RequestDispatcher dispatcher =
        request.getRequestDispatcher("/WEB-INF/views/order.jsp");
dispatcher.forward(request, response);
```

Trong JSP, các attribute có thể được truy cập qua EL, ví dụ `${order}` hoặc `${pageTitle}`. Vì forward sử dụng cùng request, các attribute đã đặt trước đó vẫn có thể được thành phần đích đọc.

Request attribute khác request parameter:

| Khái niệm | Nguồn | API |
|---|---|---|
| Request parameter | Query string hoặc form body được container parse | `getParameter()`, `getParameterValues()` |
| Request attribute | Được filter, Servlet hoặc framework đặt trong lúc xử lý | `setAttribute()`, `getAttribute()` |

Parameter là dữ liệu đầu vào do client gửi và cần được xác thực. Attribute thường là dữ liệu nội bộ do các thành phần server truyền cho nhau, nhưng vẫn cần xem xét nguồn gốc nếu nó được đặt từ input client.

## 4. Request scope qua filter, forward và include

Một request có thể đi qua nhiều filter và servlet. Các thành phần đó có thể dùng request attribute để trao đổi dữ liệu mà không cần thêm parameter vào URL hoặc lưu tạm trong session.

Ví dụ filter gắn correlation ID:

```java
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import java.io.IOException;
import java.util.UUID;

public class CorrelationIdFilter implements Filter {
    @Override
    public void doFilter(ServletRequest request,
                         ServletResponse response,
                         FilterChain chain)
            throws IOException, ServletException {
        String correlationId = UUID.randomUUID().toString();
        request.setAttribute("correlationId", correlationId);
        chain.doFilter(request, response);
    }
}
```

Servlet hoặc JSP ở phía sau có thể đọc cùng attribute. Trong thực tế, nếu hệ thống đã có trace ID từ gateway hoặc tracing framework, nên xác thực và tiếp nhận ID đó theo chính sách thống nhất thay vì tạo ID mới ở mọi tầng.

`RequestDispatcher.forward()` chuyển xử lý nội bộ sang tài nguyên khác trong server. `include()` chèn output của tài nguyên được gọi vào response hiện tại. Cả hai đều dùng cùng request object nên request attributes được giữ trong quá trình dispatch.

Redirect thì khác: server trả status và `Location`, browser tạo một request mới. Request attributes không tự động đi theo redirect. Nếu dữ liệu cần tồn tại qua redirect, hãy dùng một cơ chế có vòng đời phù hợp, chẳng hạn session cho flash message ngắn hạn, hoặc lưu dữ liệu phía server rồi chuyển một mã tham chiếu an toàn.

Không dùng request attribute để lưu dữ liệu cần tồn tại sau khi response hoàn tất. Request object và các attribute thuộc về vòng đời request; giữ tham chiếu đến chúng trong static field, application cache hoặc background thread có thể giữ lại dữ liệu không cần thiết và gây lỗi khi request đã kết thúc.

## 5. Request scope và xử lý bất đồng bộ

Với Servlet asynchronous processing, request có thể tồn tại lâu hơn thời gian thực thi của thread ban đầu. Khi Servlet gọi `request.startAsync()`, container giữ request/response cho đến khi async context hoàn tất hoặc dispatch lại. Request scope vẫn gắn với request đó trong khoảng thời gian async còn hiệu lực.

Ví dụ tối giản:

```java
AsyncContext async = request.startAsync();
async.start(() -> {
    try {
        Object result = service.loadData();
        async.getRequest().setAttribute("result", result);
        async.dispatch("/WEB-INF/views/result.jsp");
    } catch (Exception exception) {
        async.getRequest().setAttribute("error", "Unable to load data");
        async.dispatch("/WEB-INF/views/error.jsp");
    }
});
```

Đoạn code minh họa luồng async, nhưng trong ứng dụng thật cần xử lý timeout, lỗi, hủy tác vụ và bảo đảm dispatch/complete đúng một lần. Không truy cập request hoặc response sau khi async lifecycle đã hoàn tất. Khi dùng executor riêng, phải quản lý vòng đời executor và tránh giữ request lâu hơn cần thiết.

Không giả định thread xử lý async giống thread ban đầu. Thread-local không tự đi theo request khi tác vụ chuyển sang thread khác. Nếu cần truyền trace context, security context hoặc thông tin giao dịch, dùng cơ chế context propagation được thiết kế rõ ràng.

## 6. Session scope: trạng thái qua nhiều request

`HttpSession` cho phép ứng dụng giữ trạng thái giữa nhiều request của cùng một session. Tomcat thường gửi session identifier qua cookie `JSESSIONID`; browser gửi lại cookie trong request sau. Server dùng identifier để tìm session tương ứng trong Context.

Ví dụ lưu giỏ hàng:

```java
HttpSession session = request.getSession();
session.setAttribute("cart", cart);

ShoppingCart currentCart =
        (ShoppingCart) session.getAttribute("cart");
```

`request.getSession()` tạo session nếu chưa có. Nếu chỉ muốn kiểm tra session hiện hữu, dùng `request.getSession(false)` để tránh tạo session mới không cần thiết:

```java
HttpSession session = request.getSession(false);
if (session == null) {
    response.sendRedirect(request.getContextPath() + "/login");
    return;
}
```

Session thường phù hợp với:

- Định danh người dùng đã đăng nhập hoặc thông tin tham chiếu đến principal.
- Giỏ hàng hoặc trạng thái quy trình nhiều bước.
- Flash message cần hiển thị ở request kế tiếp.
- Tùy chọn tạm thời theo phiên, nếu không phù hợp lưu ở profile lâu dài.

Không nên lưu toàn bộ entity graph, file upload lớn, connection database, request/response object hoặc dữ liệu có thể truy vấn lại dễ dàng vào session. Session tồn tại lâu và có thể nhân bản/serialize trong môi trường cluster; object lớn làm tăng heap, thời gian serialization và chi phí replication.

## 7. Phạm vi session gắn với web application

Một `HttpSession` thuộc về một web application Context. Nếu cùng Tomcat có `/shop` và `/admin`, mỗi Context có session manager và namespace riêng. Cùng một người dùng có thể có một session ở `/shop` và một session khác ở `/admin`; cookie path, tên cookie và cấu hình chia sẻ có thể ảnh hưởng đến việc browser gửi identifier, nhưng không làm hai session trở thành một đối tượng dùng chung.

Hai Context cũng có `ServletContext` riêng. Việc chúng cùng nằm dưới một Host hoặc cùng chạy trong một JVM không tự động tạo ra application scope chung. Nếu cần chia sẻ dữ liệu giữa ứng dụng, nên dùng một dịch vụ hoặc kho dữ liệu có hợp đồng rõ ràng như database, cache hoặc API nội bộ.

Không dùng static field để lách ranh giới Context. Static field thuộc classloader đã nạp lớp đó: lớp trong `WEB-INF/classes` thường thuộc classloader của ứng dụng, trong khi lớp đặt ở thư viện dùng chung có thể được nhiều ứng dụng nhìn thấy. Phạm vi thực tế phụ thuộc vị trí và classloader của lớp; đây không phải cơ chế chia sẻ session an toàn.

## 8. Vòng đời HttpSession

Session có thể được tạo khi ứng dụng gọi `getSession()` hoặc khi một cơ chế khác yêu cầu tạo session. Session kết thúc khi ứng dụng gọi `invalidate()`, session hết hạn theo timeout hoặc Context bị hủy. Container có thể hỗ trợ lưu trữ/persistence session tùy Manager được cấu hình.

Các API thường dùng:

| API | Ý nghĩa |
|---|---|
| `getId()` | Lấy session identifier. Không ghi giá trị này vào log công khai. |
| `getCreationTime()` | Thời điểm tạo session, dạng epoch milliseconds. |
| `getLastAccessedTime()` | Thời điểm request gần nhất gắn với session được truy cập. |
| `getMaxInactiveInterval()` | Thời gian không hoạt động tối đa tính bằng giây. |
| `setMaxInactiveInterval(seconds)` | Đặt timeout không hoạt động cho session cụ thể. |
| `isNew()` | Cho biết client chưa xác nhận session trong request trước theo trạng thái container. |
| `invalidate()` | Hủy session và các attribute của nó. |
| `getAttributeNames()` | Liệt kê tên attribute trong session. |

Có thể đặt timeout mặc định trong `WEB-INF/web.xml`:

```xml
<session-config>
    <session-timeout>30</session-timeout>
</session-config>
```

Giá trị trong ví dụ là 30 phút. Có thể đặt timeout riêng trong code:

```java
session.setMaxInactiveInterval(15 * 60);
```

Giá trị `0` hoặc số âm thường biểu thị session không hết hạn do inactivity theo hợp đồng Servlet; cần cân nhắc kỹ vì session vô thời hạn có thể làm tăng bộ nhớ và rủi ro bảo mật. Thời điểm hết hạn không nhất thiết được xử lý chính xác ngay tại giây timeout; container có thể kiểm tra và dọn session theo chu kỳ.

## 9. Bảo vệ session identifier

Session identifier là bearer token: người có được ID hợp lệ có thể có khả năng sử dụng session tương ứng. Vì vậy cần bảo vệ cookie session:

- Dùng HTTPS và thuộc tính `Secure` để browser chỉ gửi cookie qua kết nối bảo mật.
- Bật `HttpOnly` để JavaScript thông thường không đọc được session cookie.
- Chọn `SameSite` phù hợp với luồng đăng nhập, SSO và callback; không xem SameSite là biện pháp CSRF duy nhất.
- Hạn chế Domain và Path theo nhu cầu thực tế.
- Không đưa session ID vào URL, log, analytics, email hoặc thông báo lỗi.
- Đặt timeout không hoạt động phù hợp và invalidate session khi logout.

Sau khi xác thực người dùng, nên đổi session ID để giảm nguy cơ session fixation:

```java
HttpSession session = request.getSession();
request.changeSessionId();
session.setAttribute("userId", authenticatedUserId);
```

`changeSessionId()` có trong các phiên bản Servlet hỗ trợ. Kiểm tra API và phiên bản Tomcat mục tiêu. Nếu session chưa tồn tại, hãy tạo hoặc lấy session theo luồng xác thực trước khi đổi ID.

Logout cần hủy trạng thái phía server:

```java
HttpSession session = request.getSession(false);
if (session != null) {
    session.invalidate();
}
```

Nếu cần xóa cookie ở browser, gửi `Set-Cookie` hết hạn với cùng tên, Domain và Path đã dùng khi tạo cookie. Chỉ xóa cookie phía client mà không invalidate session không đảm bảo session cũ đã bị hủy ở server.

## 10. Truy cập session đồng thời

Một điểm dễ bị bỏ qua là nhiều request của cùng người dùng có thể chạy đồng thời. Ví dụ người dùng mở hai tab, trình duyệt gửi hai request gần như cùng lúc với cùng `JSESSIONID`. Tomcat có thể xử lý chúng trên hai worker thread khác nhau, cùng truy cập một `HttpSession`.

Servlet container không bảo đảm object được lưu trong session là thread-safe. Nếu hai request cùng sửa một giỏ hàng mutable, có thể xảy ra lost update hoặc trạng thái không nhất quán. Việc `setAttribute()` và `getAttribute()` thành công không làm cho object bên trong tự an toàn khi nhiều thread sửa.

Ví dụ thao tác không an toàn:

```java
ShoppingCart cart =
        (ShoppingCart) session.getAttribute("cart");
cart.add(product); // Có thể được gọi đồng thời từ request khác
```

Các cách xử lý phù hợp tùy loại dữ liệu:

- Dùng object immutable và thay thế attribute bằng phiên bản mới.
- Dùng collection/thread-safe data structure nếu semantics phù hợp.
- Đồng bộ thao tác đọc-sửa-ghi bằng lock có phạm vi hợp lý.
- Đưa cập nhật quan trọng vào database với transaction, version column hoặc optimistic locking.
- Thiết kế thao tác idempotent để request retry không tạo trạng thái trùng lặp.

Ví dụ dùng synchronized trên một object giỏ hàng:

```java
ShoppingCart cart =
        (ShoppingCart) session.getAttribute("cart");

synchronized (cart) {
    cart.add(product);
}
```

Đây chỉ là minh họa cho thao tác trong một JVM. Nếu session được replicate giữa nhiều Tomcat node, `synchronized` không tạo distributed lock và không bảo vệ thao tác trên node khác. Với dữ liệu nghiệp vụ quan trọng, nên dùng cơ chế transaction/concurrency ở tầng lưu trữ.

## 11. Application scope: dữ liệu dùng chung trong ServletContext

`ServletContext` đại diện cho một web application đang được triển khai trong Tomcat. Application-scoped attributes được truy cập bằng `getAttribute()`, `setAttribute()` và `removeAttribute()`:

```java
ServletContext context = getServletContext();
context.setAttribute("catalogVersion", catalogVersion);

CatalogVersion current =
        (CatalogVersion) context.getAttribute("catalogVersion");
```

Các request và session thuộc cùng Context có thể truy cập attribute đó. Những trường hợp sử dụng phù hợp:

- Cấu hình ứng dụng đã được kiểm tra và không thay đổi thường xuyên.
- Cache dùng chung trong một JVM, có chính sách giới hạn dung lượng và hết hạn.
- Service object hoặc registry nội bộ ứng dụng.
- Thông tin khởi tạo được tạo một lần khi Context khởi động.

Không lưu dữ liệu riêng của người dùng vào `ServletContext`. Nếu đặt `currentUser`, `shoppingCart` hoặc request-specific state ở application scope, các request của người dùng khác có thể đọc/ghi cùng dữ liệu và gây rò rỉ thông tin nghiêm trọng.

Application scope chỉ chia sẻ trong một web application Context của một JVM. Nó không tự chia sẻ giữa hai Tomcat instance hoặc các node trong cluster. Khi deploy lại Context, ServletContext mới được tạo; attribute cũ không nên được xem là dữ liệu bền vững.

## 12. Application scope và xử lý đồng thời

Nhiều request thread cùng truy cập một ServletContext. Do đó object được đặt trong application scope cần được thiết kế cho concurrency. Một cấu hình immutable được khởi tạo đầy đủ trước khi publish thường dễ quản lý hơn một object mutable bị nhiều request sửa tự do.

Ví dụ dùng `ConcurrentHashMap` cho cache đơn giản:

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

@SuppressWarnings("unchecked")
ConcurrentMap<String, Product> cache =
        (ConcurrentMap<String, Product>) context.getAttribute("productCache");

Product product = cache.computeIfAbsent(
        productId, id -> productService.load(id));
```

Đoạn code giả định cache đã được tạo và đặt vào ServletContext trong giai đoạn khởi tạo. `ConcurrentHashMap` bảo vệ thao tác trên map, nhưng không tự làm cho object `Product` mutable bên trong trở nên thread-safe. Cũng cần kiểm soát cache size, eviction, thời gian sống và lỗi khi tải dữ liệu.

Không dùng `synchronized(context)` như một khóa toàn cục cho mọi request nếu không có lý do rõ ràng. Khóa rộng có thể tuần tự hóa nhiều request và làm giảm throughput. Dùng lock ở đúng vùng dữ liệu cần bảo vệ hoặc chọn cấu trúc dữ liệu concurrent phù hợp.

## 13. Khởi tạo và dọn dẹp application scope

`ServletContextListener` cho phép ứng dụng khởi tạo tài nguyên khi Context bắt đầu và giải phóng chúng khi Context bị hủy.

Ví dụ:

```java
import jakarta.servlet.ServletContext;
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

@WebListener
public class ApplicationResourcesListener
        implements ServletContextListener {

    @Override
    public void contextInitialized(ServletContextEvent event) {
        ServletContext context = event.getServletContext();
        ExecutorService executor = Executors.newFixedThreadPool(4);
        context.setAttribute("appExecutor", executor);
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        ServletContext context = event.getServletContext();
        ExecutorService executor =
                (ExecutorService) context.getAttribute("appExecutor");
        if (executor != null) {
            executor.shutdown();
        }
    }
}
```

Ví dụ minh họa việc đặt executor vào application scope và dọn dẹp khi Context dừng. Trong production, cần chờ executor kết thúc trong thời gian giới hạn, xử lý tác vụ còn lại, tránh tạo thread không daemon bị bỏ quên và không đóng executor dùng chung do container hoặc nền tảng khác quản lý.

Không khởi tạo thread pool mới trong mỗi request hoặc mỗi lần gọi Servlet. Nếu dùng executor riêng, nó phải có vòng đời gắn với ứng dụng và được dừng đúng cách khi Context undeploy/reload. Nếu tác vụ nền có thể tiếp tục sau khi Context bị hủy, phải hủy tác vụ và ngăn nó truy cập class hoặc tài nguyên đã bị giải phóng.

`ServletContextListener` là nơi phù hợp cho tài nguyên cấp ứng dụng. `HttpSessionListener` phù hợp để theo dõi session được tạo/hủy; `ServletRequestListener` theo dõi vòng đời request. Các listener không thay thế việc quản lý resource lifecycle của datasource hoặc executor nếu chúng được container/framework quản lý riêng.

## 14. Các listener gắn với từng phạm vi

Servlet API cung cấp listener để quan sát các sự kiện vòng đời:

| Listener | Sự kiện | Phạm vi |
|---|---|---|
| `ServletRequestListener` | Request được khởi tạo và kết thúc | Request |
| `ServletRequestAttributeListener` | Request attribute được thêm, thay đổi hoặc xóa | Request |
| `HttpSessionListener` | Session được tạo hoặc hủy | Session |
| `HttpSessionAttributeListener` | Session attribute được thêm, thay đổi hoặc xóa | Session |
| `HttpSessionIdListener` | Session ID thay đổi | Session |
| `ServletContextListener` | Context khởi tạo hoặc bị hủy | Application |
| `ServletContextAttributeListener` | Application attribute được thêm, thay đổi hoặc xóa | Application |

Listener hữu ích cho logging, metric, cleanup hoặc đồng bộ trạng thái nội bộ. Không nên dùng listener để thực hiện công việc nặng hoặc gọi dịch vụ bên ngoài đồng bộ trong mọi request/session event nếu điều đó làm tăng latency.

Ví dụ theo dõi số session đang hoạt động:

```java
import jakarta.servlet.annotation.WebListener;
import jakarta.servlet.http.HttpSessionEvent;
import jakarta.servlet.http.HttpSessionListener;
import java.util.concurrent.atomic.AtomicInteger;

@WebListener
public class ActiveSessionListener implements HttpSessionListener {
    private static final AtomicInteger ACTIVE = new AtomicInteger();

    @Override
    public void sessionCreated(HttpSessionEvent event) {
        ACTIVE.incrementAndGet();
    }

    @Override
    public void sessionDestroyed(HttpSessionEvent event) {
        ACTIVE.decrementAndGet();
    }

    public static int activeSessions() {
        return ACTIVE.get();
    }
}
```

Counter trên chỉ là ví dụ trong một JVM và classloader. Khi có nhiều Tomcat instance, mỗi node có counter riêng; đây không phải số session toàn cluster. Khi ứng dụng reload, static counter được tạo lại. Metric production nên gắn nhãn node/context và dùng hệ thống giám sát tổng hợp phù hợp.

## 15. Phân biệt scope của Servlet với scope của framework

Các framework như Spring có khái niệm request scope, session scope và application scope. Chúng có thể ánh xạ lên Servlet request, `HttpSession` và `ServletContext`, nhưng vòng đời bean, proxy và cách inject là cơ chế của framework.

Ví dụ:

- Spring request-scoped bean thường được phân giải theo request hiện tại.
- Spring session-scoped bean thường gắn với session hiện tại.
- Spring application-scoped bean thường gắn với `ServletContext` của web application.

Không nên cho rằng mọi object singleton của Spring là object application-scoped theo nghĩa mọi ứng dụng trong Tomcat đều chia sẻ. Singleton thường chỉ là một instance trong một Spring ApplicationContext; một Tomcat có nhiều web application có thể có nhiều Spring ApplicationContext khác nhau.

Khi dùng framework, cần hiểu cả scope Servlet và scope của framework. Một bean singleton chứa mutable state có thể được nhiều request thread dùng đồng thời. Một bean request-scoped được truyền vào singleton thường cần proxy hoặc cơ chế provider để phân giải đúng instance theo request hiện hành.

## 16. Session trong môi trường nhiều node

Khi chạy nhiều Tomcat instance sau load balancer, session scope đặt ra câu hỏi: request tiếp theo của người dùng sẽ đến node nào và node đó có tìm được session không?

Các chiến lược phổ biến:

1. **Sticky session/session affinity:** load balancer cố định một client/session vào một node trong một khoảng thời gian. Cách này giảm nhu cầu replicate mỗi thay đổi session, nhưng node hỏng có thể làm mất session nếu không có persistence/replication.
2. **Session replication:** các node truyền trạng thái session cho nhau theo cơ chế cluster. Cần tính đến serialization, network overhead, latency và tương thích class giữa node.
3. **External session store:** lưu session ở kho bên ngoài như distributed cache hoặc database thông qua cơ chế tích hợp. Các node có thể đọc trạng thái chung, nhưng cần xử lý latency, availability và concurrency.
4. **Stateless application:** tránh giữ trạng thái nghiệp vụ trong session; mỗi request mang thông tin xác thực phù hợp và dữ liệu cần thiết được lấy từ kho dùng chung. Cách này giảm phụ thuộc session affinity nhưng không loại bỏ mọi trạng thái server-side.

Tomcat có các loại Session Manager và cơ chế clustering khác nhau theo phiên bản. Cấu hình `Manager`, `Cluster`, replication và persistence cần theo tài liệu đúng phiên bản, không sao chép cấu hình cũ mà không kiểm tra. Nếu session attributes cần serialize, các object lưu trong session phải đáp ứng yêu cầu serialization và có phiên bản class tương thích giữa node.

Sticky session không phải high availability hoàn chỉnh. Nếu node mất đột ngột và session chỉ nằm trong heap node đó, người dùng có thể phải đăng nhập lại hoặc mất trạng thái phiên. Với dữ liệu quan trọng như đơn hàng, thanh toán hoặc quyền truy cập, database vẫn phải là nguồn dữ liệu bền vững; session chỉ nên giữ trạng thái tạm hoặc tham chiếu.

## 17. Ranh giới giữa session và application trong cluster

Application scope là bộ nhớ của một `ServletContext` trong một JVM. Nếu có ba Tomcat node, mỗi node có một bản ServletContext và các application attributes riêng. Không có cơ chế tự động đồng bộ chúng.

Session scope có thể được sticky, replicate hoặc externalize theo cấu hình. Dù chọn cách nào, không giả định object trong application scope sẽ đi theo session hoặc được chia sẻ giữa node. Một cache trong ServletContext cần chính sách invalidation hoặc cập nhật riêng; không dựa vào việc session replication để đồng bộ cache.

Nếu nhiều node cùng cập nhật một dữ liệu dùng chung, dùng kho dữ liệu hoặc hệ thống coordination có semantics rõ ràng. Static field, `synchronized` và `ConcurrentHashMap` chỉ giải quyết concurrency trong phạm vi JVM/classloader phù hợp; chúng không tạo khóa hoặc dữ liệu dùng chung trên toàn cluster.

## 18. Lỗi thường gặp khi chọn sai scope

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Dữ liệu người dùng A xuất hiện với người dùng B | Lưu dữ liệu riêng người dùng trong ServletContext hoặc static mutable field dùng chung. | Chuyển sang session/request hoặc kho dữ liệu có khóa người dùng rõ ràng; rà soát cache key. |
| Dữ liệu biến mất sau redirect | Đặt dữ liệu trong request attribute rồi redirect tạo request mới. | Dùng session flash attribute hoặc lưu server-side rồi chuyển reference. |
| Hai tab cập nhật giỏ hàng làm mất sản phẩm | Nhiều request đồng thời sửa cùng session object mutable. | Đồng bộ thao tác, dùng immutable update hoặc transaction ở database. |
| Session mất sau khi deploy/restart | Session chỉ nằm trong memory hoặc Context bị reload. | Xác định yêu cầu persistence; dùng session store/replication hoặc thiết kế stateless. |
| Người dùng phải đăng nhập lại khi request đổi node | Sticky session chưa bật hoặc session chưa được chia sẻ. | Kiểm tra affinity, replication/external store và cookie session. |
| Heap tăng theo số người dùng | Session lưu object lớn hoặc timeout quá dài. | Giảm dữ liệu session, đặt timeout, theo dõi session count và heap. |
| Thread tăng sau reload ứng dụng | Executor/timer/background thread không được dừng khi Context bị hủy. | Dọn dẹp trong lifecycle listener và dùng executor có vòng đời rõ ràng. |
| Cache giữa node không đồng nhất | Dùng ServletContext attribute như thể nó là shared cluster state. | Dùng distributed cache hoặc cơ chế invalidation đồng bộ. |
| Request attribute không có ở trang đích | Redirect thay vì forward, hoặc code tạo request mới. | Dùng forward/include nếu cần cùng request; nếu redirect, lưu dữ liệu theo cơ chế khác. |

## 19. Kiểm tra và giám sát các phạm vi

Khi vận hành, cần quan sát từng phạm vi bằng metric phù hợp:

| Phạm vi | Metric/log hữu ích | Câu hỏi vận hành |
|---|---|---|
| Request | Request count, latency, error rate, async timeout, correlation ID | Request nào chậm hoặc thất bại? Có attribute/context propagation sai không? |
| Session | Active session count, creation/destruction rate, timeout, session size, replication failures | Session có tăng không kiểm soát? Người dùng có mất session khi đổi node? |
| Application | Context startup/reload, cache size/hit rate, executor state, resource lifecycle | Cache có tăng vô hạn? Tài nguyên có được giải phóng khi undeploy? |

Tomcat có thể cung cấp thông tin session manager qua JMX tùy Manager và phiên bản. Các metric như active sessions, maximum active sessions, session creation/expiration và processing time giúp phát hiện xu hướng. Nếu cần số liệu toàn cluster, phải tổng hợp từ từng node hoặc dùng hệ thống quản lý session bên ngoài.

Không ghi session ID, cookie, token hoặc dữ liệu cá nhân vào log. Nếu cần liên kết log theo session, dùng mã tham chiếu đã được che hoặc băm theo chính sách bảo mật, và bảo đảm không thể dùng giá trị log để chiếm session.

## 20. Checklist lựa chọn phạm vi

- Dữ liệu chỉ cần trong một lần xử lý và qua forward/include: dùng request attribute.
- Dữ liệu cần tồn tại giữa các request của cùng người dùng: cân nhắc session.
- Dữ liệu dùng chung giữa các request trong một web application: cân nhắc ServletContext/application scope.
- Dữ liệu cần tồn tại qua restart hoặc deploy: lưu ở kho bền vững, không chỉ ở request/session/application memory.
- Dữ liệu cần chia sẻ giữa các Context hoặc Tomcat node: dùng dịch vụ/kho dữ liệu chung có hợp đồng rõ ràng.
- Mọi mutable object trong session/application scope phải có chiến lược concurrency.
- Không giữ request/response object hoặc thread-local qua ranh giới vòng đời.
- Bảo vệ session ID, đổi ID sau xác thực và invalidate khi logout.
- Dọn dẹp executor, timer, listener và resource khi Context dừng.
- Theo dõi session count, session size, cache size, request latency và lifecycle events.

Request, session và application scope mô tả ba vòng đời dữ liệu khác nhau trong một Servlet web application. Request scope truyền dữ liệu trong một lần xử lý; session scope giữ trạng thái theo phiên người dùng; application scope chia sẻ dữ liệu trong một Context. Khi chọn đúng phạm vi, quản lý concurrency và hiểu giới hạn giữa Context/JVM/node, ứng dụng Tomcat sẽ tránh được rò rỉ dữ liệu, lỗi trạng thái và vấn đề tài nguyên trong production.
