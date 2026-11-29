# Truy cập cùng session từ nhiều request đồng thời

Trong ứng dụng web Java chạy trên Apache Tomcat, `HttpSession` giữ trạng thái giữa nhiều HTTP request của một phiên làm việc: giỏ hàng, tùy chọn giao diện, trạng thái wizard hoặc thông tin liên quan đến đăng nhập. Điểm dễ gây nhầm lẫn là **session không phải một hàng đợi tuần tự và cũng không phải một khóa tự động**. Hai request mang cùng session ID có thể được Tomcat xử lý trên hai worker thread khác nhau, cùng lúc đọc hoặc thay đổi các session attribute.

Vì vậy, một ứng dụng có thể hoạt động đúng khi kiểm thử bằng một tab nhưng lại mất dữ liệu, đếm sai số lượng hoặc gặp lỗi khó tái hiện khi người dùng mở nhiều tab, trình duyệt gửi nhiều `fetch()` song song, HTTP/2 multiplex request hoặc có job background thao tác với dữ liệu của session. Bài học này giải thích phạm vi bảo đảm của Servlet container, các race condition thường gặp, mẫu thiết kế an toàn trên một Tomcat instance và giới hạn của các mẫu đó khi chạy nhiều node.

## 1. Session thuộc về ai và có thể được dùng đồng thời thế nào?

Một `HttpSession` đại diện cho phiên làm việc của client trong phạm vi một web application (`Context`). Tomcat thường liên kết các request kế tiếp với session dựa vào cookie `JSESSIONID`; khi ứng dụng hỗ trợ URL rewriting, session ID cũng có thể được truyền qua URL theo quy tắc container. **Một session không đồng nghĩa một tab, một HTTP connection hay một worker thread.**

Ví dụ trình duyệt có cookie hợp lệ:

```http
Cookie: JSESSIONID=example-session-id
```

Người dùng mở hai tab, rồi đồng thời thực hiện:

```text
Tab A: POST /shop/cart/add        -> Cookie: JSESSIONID=...
Tab B: POST /shop/cart/add        -> Cookie: JSESSIONID=...
XHR  : GET  /shop/cart/summary    -> Cookie: JSESSIONID=...
```

Tomcat có thể giao ba request cho ba worker khác nhau, cùng truy cập một tập session attribute:

```mermaid
flowchart TD
    B[Browser có JSESSIONID] --> A[Request A - worker 17]
    B --> C[Request B - worker 23]
    B --> D[Request C - worker 41]
    A --> S[HttpSession của Context /shop]
    C --> S
    D --> S
    S --> ATTR[Attributes: cart, preferences, wizardState]
```

Các trường hợp tạo concurrency thường gặp:

- Người dùng thao tác ở nhiều tab/cửa sổ trong cùng browser profile.
- JavaScript gửi nhiều request `fetch()`/XHR song song; ảnh hoặc API phụ trợ cùng dùng cookie.
- Trình duyệt hủy một request ở giao diện nhưng xử lý phía server vẫn chưa kết thúc.
- HTTP/2 chạy nhiều stream đồng thời trên cùng TCP connection.
- Reverse proxy phân phối nhiều request của cùng session đến các thread hoặc Tomcat instance khác nhau.
- Async Servlet hoàn tất công việc ở callback trong khi một request mới của cùng session đã bắt đầu.

HTTP keep-alive và HTTP/2 chỉ quyết định cách sử dụng kết nối mạng; chúng không tạo ra cơ chế khóa session. `maxThreads` của Connector/Executor giới hạn khả năng xử lý request trên worker, **không đặt giới hạn một request tại một thời điểm cho mỗi session**.

## 2. Tomcat và Servlet API bảo đảm điều gì?

Servlet container có trách nhiệm quản lý cấu trúc dữ liệu nội bộ của `HttpSession` theo cách an toàn khi nhiều request cùng truy cập. Điều đó giúp các thao tác riêng lẻ như `getAttribute()`, `setAttribute()`, `removeAttribute()` không làm hỏng cấu trúc quản lý attribute của container chỉ vì có nhiều thread gọi đồng thời.

Tuy nhiên, container **không** tự động bảo đảm:

- Một chuỗi `getAttribute()` → tính toán → `setAttribute()` là giao dịch nguyên tử.
- Object mutable được lưu trong session, như `HashMap`, `ArrayList` hoặc giỏ hàng custom, được bảo vệ khỏi truy cập đồng thời.
- Hai request cùng session sẽ được xử lý tuần tự hoặc theo thứ tự client gửi.
- Một lần cập nhật session ở node A đã được đồng bộ ngay cho node B trong cluster.
- Việc gọi `invalidate()` hủy ngay tất cả request đang chạy hoặc rollback tác dụng phụ trong database.

**Phân biệt an toàn của “bảng attribute” với an toàn của “giá trị attribute”.** Container bảo vệ việc quản lý tên và tham chiếu attribute; lập trình viên chịu trách nhiệm bảo vệ trạng thái của các object nằm bên trong. Một `HashMap` đặt làm attribute vẫn là `HashMap` không thread-safe, dù được lấy từ một `HttpSession` hợp lệ.

| Thao tác | Container bảo đảm đến đâu? | Trách nhiệm ứng dụng |
|---|---|---|
| `session.getAttribute("cart")` | Tra cứu attribute trong cấu trúc session | Đảm bảo object trả về được dùng an toàn |
| `session.setAttribute("cart", cart)` | Cập nhật binding attribute trong session | Không để mất cập nhật giữa bước đọc và bước ghi |
| `session.removeAttribute("cart")` | Xóa binding attribute | Phối hợp với request khác vẫn giữ tham chiếu object cũ |
| `cart.add(item)` trên `ArrayList` | Không được container bảo vệ | Khóa/thiết kế bất biến hoặc cấu trúc concurrent thích hợp |
| `session.invalidate()` | Vô hiệu session theo vòng đời container | Xử lý request đang chạy, logout và race bảo mật ở tầng nghiệp vụ |

## 3. Race condition: mất cập nhật dù mỗi lời gọi session đều hợp lệ

Giả sử session lưu số lượng mặt hàng bằng một `Integer`:

```java
HttpSession session = request.getSession();

Integer current = (Integer) session.getAttribute("cartCount");
int next = (current == null ? 0 : current) + 1;

session.setAttribute("cartCount", next);
```

Đoạn code trên dễ đọc, nhưng **không an toàn** khi hai request cùng session chạy song song. Nếu giá trị ban đầu là `7`, lịch thực thi có thể là:

```mermaid
sequenceDiagram
    participant A as Worker A
    participant S as HttpSession
    participant B as Worker B
    Note over S: cartCount = 7
    A->>S: getAttribute(cartCount)
    S-->>A: 7
    B->>S: getAttribute(cartCount)
    S-->>B: 7
    A->>A: next = 8
    B->>B: next = 8
    A->>S: setAttribute(cartCount, 8)
    B->>S: setAttribute(cartCount, 8)
    Note over S: Kết quả = 8, đáng ra = 9
```

Hai lệnh `setAttribute()` riêng lẻ đều hợp lệ và không làm hỏng dữ liệu nội bộ của Tomcat. Vấn đề là **read-modify-write không nguyên tử**: cả A và B đọc cùng trạng thái cũ, tính cùng kết quả và ghi đè nhau. Đây là *lost update*.

Trong hệ thống thực tế, cùng kiểu lỗi này có thể xảy ra khi:

- Hai tab đồng thời thêm sản phẩm vào `List<CartItem>`.
- Hai request cập nhật hai bước khác nhau của cùng một wizard.
- Một request thay đổi `selectedAddress`, request khác vừa tạo đơn hàng từ giá trị cũ.
- Một request logout hoặc invalidate trong lúc request khác còn thực hiện hành động dựa trên trạng thái đăng nhập cũ.
- Hai request cùng thay thế cả object `Cart` từ hai snapshot đã lỗi thời, khiến một phần thay đổi biến mất.

Nếu request A hoàn tất trước request B ở phía server, response của B vẫn có thể về client trước do scheduling/network. **Thứ tự response nhận được không phải chứng cứ cho thứ tự cập nhật state**.

## 4. Vì sao `synchronized(session)` không phải giải pháp chung?

Một cách sửa thường được đề xuất là:

```java
synchronized (session) {
    Integer current = (Integer) session.getAttribute("cartCount");
    session.setAttribute("cartCount", (current == null ? 0 : current) + 1);
}
```

Đây chỉ có thể bảo vệ một đoạn code khi tất cả thread thực sự đồng bộ trên **cùng một object lock trong cùng JVM**. Nó không phải một hợp đồng khóa phân tán của Servlet API. Container có thể trả các facade/wrapper khác nhau; các request chạy trên hai Tomcat instance lại càng không chia sẻ Java monitor. Những đoạn code không dùng cùng lock vẫn có thể truy cập object một cách không an toàn.

Những hạn chế khác:

- Nếu giữ khóa trong khi gọi database hoặc HTTP service, một request chậm có thể chặn mọi request khác của cùng session.
- Khóa trên `String`, một object tạo mới mỗi request hoặc Servlet instance thường không đại diện đúng phạm vi session.
- Dùng `synchronized` quanh object trong session không khiến session replication tự động có tính nguyên tử giữa các node.
- Sử dụng nhiều khóa khác nhau và lấy theo thứ tự không nhất quán có thể gây deadlock.

Có thể thiết kế per-session synchronization cho một ứng dụng chỉ chạy trên một JVM khi kiểm soát chặt identity của lock, phạm vi truy cập và cleanup. Nhưng với workload cần scale, failover hoặc giữ dữ liệu bền vững, **transaction/atomic operation ở nơi lưu trữ dữ liệu** thường là lựa chọn vững chắc hơn.

## 5. Mẫu an toàn cho bộ đếm: AtomicInteger theo session

Nếu cần một bộ đếm đơn giản trên một Tomcat instance, `AtomicInteger` hỗ trợ thao tác tăng nguyên tử:

```java
AtomicInteger counter = ...;
int newValue = counter.incrementAndGet();
```

Điểm quan trọng là mọi request phải nhận **cùng một `AtomicInteger` đã được tạo một lần cho session**. Nếu request tự kiểm tra `null` rồi tạo object mới, lại có race khi hai request cùng khởi tạo attribute. Có thể khởi tạo attribute khi session được tạo thông qua `HttpSessionListener`:

```java
import jakarta.servlet.annotation.WebListener;
import jakarta.servlet.http.HttpSessionEvent;
import jakarta.servlet.http.HttpSessionListener;
import java.util.concurrent.atomic.AtomicInteger;

@WebListener
public class CounterSessionListener implements HttpSessionListener {
    @Override
    public void sessionCreated(HttpSessionEvent event) {
        event.getSession().setAttribute("demo.counter", new AtomicInteger());
    }
}
```

Servlet minh họa:

```java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import java.io.IOException;
import java.util.concurrent.atomic.AtomicInteger;

@WebServlet("/demo/counter")
public class CounterServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        HttpSession session = request.getSession(true);
        AtomicInteger counter =
                (AtomicInteger) session.getAttribute("demo.counter");
        response.setContentType("text/plain;charset=UTF-8");
        response.setHeader("Cache-Control", "no-store");
        response.getWriter().println("count=" + counter.get());
    }

    @Override
    protected void doPost(HttpServletRequest request,
                          HttpServletResponse response) throws IOException {
        HttpSession session = request.getSession(false);
        if (session == null) {
            response.sendError(HttpServletResponse.SC_UNAUTHORIZED);
            return;
        }

        AtomicInteger counter =
                (AtomicInteger) session.getAttribute("demo.counter");
        int next = counter.incrementAndGet();
        response.setContentType("text/plain;charset=UTF-8");
        response.setHeader("Cache-Control", "no-store");
        response.getWriter().println("count=" + next);
    }
}
```

Ví dụ dùng namespace **Jakarta Servlet** dành cho Tomcat 10 trở lên; ứng dụng trên Tomcat 9 cần dùng package `javax.servlet` tương ứng. Servlet giả định listener được đăng ký và attribute đã được khởi tạo; production code cần xử lý session mới phục hồi, attribute thiếu hoặc bị thay thế, logout concurrent và cơ chế bảo vệ POST (authentication/authorization/CSRF) phù hợp.

Với **một JVM và cùng object AtomicInteger**, các lần `incrementAndGet()` là nguyên tử nên không làm mất phép cộng. Tuy nhiên:

- Không suy ra giá trị nào sẽ về browser trước; response của các request có thể đến không theo thứ tự.
- `AtomicInteger` không biến toàn bộ giỏ hàng thành một transaction.
- Trong cluster, mỗi replica của session có thể giữ bản sao `AtomicInteger` khác nhau.
- **Sửa bên trong object** (`incrementAndGet`) có thể không kích hoạt cơ chế đánh dấu attribute đã thay đổi để session replication gửi state mới. Các cơ chế Manager của Tomcat có chính sách theo dõi thay đổi khác nhau; cần kiểm tra và không dựa vào việc object tự đồng bộ.

Với số đếm có ý nghĩa nghiệp vụ như tồn kho, số dư hoặc lượt thanh toán, **không** lấy AtomicInteger trong session làm nguồn dữ liệu chính. Dùng transaction database hoặc atomic operation trong kho dữ liệu chung.

## 6. Dùng collection thread-safe đúng mức

Giả sử session chứa giỏ hàng dạng `HashMap<String, Integer>`:

```java
Map<String, Integer> cart =
        (Map<String, Integer>) session.getAttribute("cart");

cart.put(sku, cart.getOrDefault(sku, 0) + 1);
```

`HashMap` không thread-safe, và phép đọc-rồi-ghi vẫn có lost update. Nếu giỏ hàng chỉ cần tăng số lượng độc lập theo SKU trong cùng JVM, có thể khởi tạo sẵn `ConcurrentHashMap` và dùng `merge()`:

```java
// cart được khởi tạo đúng một lần cho mỗi session.
ConcurrentHashMap<String, Integer> cart =
        (ConcurrentHashMap<String, Integer>) session.getAttribute("demo.cart");

cart.merge(sku, 1, Integer::sum);
```

`merge()` cung cấp thao tác cập nhật nguyên tử theo key, không phải transaction cho toàn bộ cart. Ví dụ, điều kiện “tổng số lượng các sản phẩm không vượt 20” là một bất biến trải qua nhiều key; nhiều `merge()` độc lập không thể bảo đảm ràng buộc này nếu không có cơ chế đồng bộ/giao dịch bổ sung.

Những nguyên tắc quan trọng:

- Khởi tạo collection một lần theo vòng đời session; tránh hai request đồng thời tạo và ghi đè hai collection khác nhau.
- Dùng thao tác nguyên tử (`compute`, `merge`, `putIfAbsent`) khi cần cập nhật theo key; không ghép `get()` với `put()` rồi mặc định là atomic.
- Không trả tham chiếu mutable của collection cho các thành phần có thể sửa ngoài giao thức cập nhật đã định.
- Nếu nhiều field phải đổi đồng thời, dùng một state object bất biến với cơ chế compare-and-set, lock được quản lý đúng cách hoặc transaction trong kho dữ liệu ngoài.
- Khi dùng session persistence/replication, kiểm tra khả năng serialize và cách Manager phát hiện thay đổi **bên trong** collection.

Một `ConcurrentHashMap` nằm trong session không thể tự biến thành distributed map. Hai JVM giữ hai object khác nhau; concurrent collection chỉ giải quyết đồng thời **trong cùng JVM**.

## 7. State bất biến, phiên bản và optimistic concurrency

Với dữ liệu phức tạp, một cách giảm rủi ro là xem session attribute như **snapshot bất biến** thay vì để nhiều request sửa cùng object. Ví dụ `CartSnapshot` lưu danh sách hàng không thay đổi; thao tác cập nhật tạo snapshot mới.

Tuy nhiên, đoạn sau vẫn **chưa an toàn**:

```java
CartSnapshot oldCart =
        (CartSnapshot) session.getAttribute("cart");
CartSnapshot newCart = oldCart.withAddedItem(sku);
session.setAttribute("cart", newCart);
```

Hai request vẫn có thể đọc cùng snapshot và lần `setAttribute` sau ghi đè kết quả trước. Bất biến giúp tránh sửa object giữa chừng, nhưng không tự bảo đảm cập nhật nguyên tử.

Nếu trạng thái chỉ ở một JVM, có thể lưu một `AtomicReference<CartSnapshot>` được khởi tạo duy nhất và sử dụng `updateAndGet()` để biến đổi snapshot theo cách nguyên tử, với hàm biến đổi không có side effect:

```java
AtomicReference<CartSnapshot> cartRef =
        (AtomicReference<CartSnapshot>) session.getAttribute("cartRef");

CartSnapshot updated = cartRef.updateAndGet(
        old -> old.withAddedItem(sku));
```

Hàm `withAddedItem()` cần trả về một snapshot mới với collection đã được sao chép/bảo vệ khỏi sửa trực tiếp. Vì `updateAndGet` có thể gọi lại hàm khi cạnh tranh CAS, hàm biến đổi **không được** gọi database, gửi email, trừ tiền hay tạo side effect không idempotent.

Nếu hệ thống cần đồng bộ nhiều node, phân tán hoặc dữ liệu bền vững, cân nhắc optimistic concurrency ở database:

```sql
UPDATE carts
SET payload = :new_payload,
    version = version + 1
WHERE cart_id = :cart_id
  AND version = :expected_version;
```

Nếu affected rows bằng `0`, một request khác đã cập nhật trước; ứng dụng tải state mới, tính lại thay đổi rồi retry có giới hạn hoặc trả `409 Conflict` để client xử lý. Cần ràng buộc transactional và quyền truy cập cart phù hợp. Cách này giải quyết tranh chấp qua nhiều Tomcat instance tốt hơn một Java monitor cục bộ.

## 8. Session và transaction nghiệp vụ không phải một

`HttpSession` hữu ích để lưu trạng thái giao diện, nhưng **không phải kho dữ liệu giao dịch**. Giỏ hàng, thanh toán, đơn hàng và tồn kho có thể có ràng buộc tồn tại lâu hơn session và nhiều tác nhân cùng cập nhật.

Ví dụ hai request `POST /checkout` dùng chung session đều đọc `cart.ready=true`. Nếu code chỉ khóa session attribute, vẫn có thể tạo hai đơn hàng khi:

- User retry vì client timeout; request cũ vẫn đang được xử lý.
- Load balancer gửi hai request tới hai Tomcat node khác nhau.
- Một callback async hoàn tất sau khi request đã trả response lỗi.

Để bảo vệ nghiệp vụ, dùng kết hợp:

- Idempotency key riêng cho thao tác tạo đơn/thanh toán.
- Transaction database và unique constraint cho định danh giao dịch.
- Optimistic/pessimistic locking theo quy tắc nghiệp vụ.
- State machine xác nhận bước chuyển trạng thái hợp lệ.
- Retry có giới hạn và xử lý xung đột minh bạch.

Lock trên `HttpSession` không thể thay thế tính đúng đắn của database. Session có thể hết hạn, bị invalidate, bị mất khi failover hoặc không tồn tại ở tác vụ background.

## 9. Một session chạy trên nhiều Tomcat instance

Khi triển khai sau load balancer, request cùng `JSESSIONID` có thể được route đến nhiều node. Cần phân biệt ba kiểu quản lý session:

| Mô hình | Session state nằm ở đâu? | Điều cần lưu ý |
|---|---|---|
| Một Tomcat instance | Trong bộ nhớ node | Atomic/lock nội bộ JVM chỉ có hiệu lực tại node đó |
| Sticky session | Client thường được route về cùng node | Failover, drain hoặc route thay đổi vẫn có thể làm mất/chậm cập nhật session |
| Replicated/distributed session | State được sao chép hoặc lưu trong shared store | Phải xét consistency, serialization, conflict và replication latency |

```mermaid
flowchart TD
    C[Browser JSESSIONID] --> LB[Load balancer]
    LB --> A[Tomcat A: bản session A]
    LB --> B[Tomcat B: bản session B]
    A --> R[Replication / shared session storage]
    B --> R
    R --> DB[(Nguồn dữ liệu chung)]
```

Sơ đồ minh họa các mô hình có thể áp dụng, **không** có nghĩa Tomcat tự bật replication/shared storage trong mọi cluster. Cần cấu hình `Manager`/Cluster hoặc giải pháp session ngoài tương ứng.

### 9.1. Sticky session không phải khóa phân tán

Sticky routing giảm xác suất hai node xử lý song song một session, nhưng không chứng minh các request của một session luôn tuần tự. Hai request vẫn có thể đến cùng node trên hai thread. Ngoài ra, failover, kết nối dài, thay đổi route hoặc client mới có thể làm session được phục vụ bởi node khác.

Một số cấu hình Tomcat sử dụng `jvmRoute` và session ID có hậu tố route, nhưng hành vi cụ thể phụ thuộc load balancer và session Manager. Không dùng hậu tố route như cơ chế xác thực hoặc đồng bộ dữ liệu.

### 9.2. Replication và session attribute mutable

Tomcat có nhiều cách quản lý session, như session in-memory, persistence hoặc cơ chế cluster replication. Khi state được gửi giữa các JVM, các attribute cần có khả năng serialize theo yêu cầu của Manager; object giữ file descriptor, thread, connection pool, Servlet request/response hoặc live resource thường không phù hợp để đưa vào session.

Một số Manager chỉ nhận biết attribute được thay khi `setAttribute()`/`removeAttribute()` hoặc vào các điểm kích hoạt khác. Nếu application chỉ gọi `AtomicInteger.incrementAndGet()` hoặc `ConcurrentHashMap.merge()` trên object đã lưu, replica khác **có thể không nhận được thay đổi đó** ngay cả khi object có thể serialize. Việc gọi lại `setAttribute` có thể là yêu cầu của một cấu hình replication cụ thể, nhưng **không biến hai node thành một transaction nguyên tử** và không loại bỏ lost update khi cả hai cùng ghi.

Nếu bắt buộc bảo đảm một state nhất quán trên nhiều node, đặt dữ liệu đó trong database hoặc một kho dữ liệu có atomic operations/transaction phù hợp, rồi chỉ lưu identifier hoặc snapshot ít quan trọng hơn trong session. Với shared session store của framework, kiểm tra kỹ mô hình consistency và cách xử lý ghi đồng thời; dùng store chung không mặc nhiên ngăn lost update.

## 10. Những race ở vòng đời session

### 10.1. Hai request đầu tiên chưa có cookie

Nếu browser đồng thời gửi hai request lần đầu mà **chưa có** `JSESSIONID`, mỗi request gọi `getSession()` có thể khiến container tạo một session khác nhau. Browser có thể nhận hai header `Set-Cookie` và cuối cùng giữ một trong hai session ID. Vì vậy, không thể lấy kết quả của hai request đầu tiên làm bằng chứng hai request đã dùng chung session.

Khi kiểm thử concurrency, hãy tạo session trước bằng một request, lưu cookie, rồi gửi nhiều request song song **với cùng cookie**.

### 10.2. Invalidate/logout khi request khác đang chạy

Ví dụ request A đang tạo đơn, trong khi request B gọi logout:

```text
Request A: đọc session và bắt đầu xử lý checkout
Request B: session.invalidate() và trả trang logout
Request A: vẫn có thể đang thực hiện logic nghiệp vụ
```

`invalidate()` làm session không còn hợp lệ cho việc truy cập về sau, nhưng không được coi là cơ chế hủy hoặc rollback tất cả request đã bắt đầu. Một request đang giữ `HttpSession` có thể gặp `IllegalStateException` nếu tiếp tục gọi các phương thức trên session đã bị invalidated. Những dữ liệu đã sao chép ra khỏi session trước đó vẫn có thể tồn tại trong request và tác vụ đang chạy.

Với thao tác nhạy cảm, cần kiểm tra quyền ở tầng nghiệp vụ tại thời điểm thích hợp, dùng token/session revocation hoặc authorization state có thể kiểm chứng khi commit, và dựa trên transaction/idempotency thay vì coi logout là một mutex. Hãy xử lý `IllegalStateException` có chủ đích khi có race với invalidation; không bắt rồi âm thầm tạo session mới để tiếp tục giao dịch.

### 10.3. Đổi session ID khi đăng nhập

Để giảm rủi ro session fixation, ứng dụng có thể dùng `request.changeSessionId()` theo Servlet API. Việc đổi ID giữ lại logic session đang tồn tại nhưng tạo thay đổi về định danh mà client phải dùng ở các request tiếp theo. Các request song song đã được gửi với cookie cũ trước lúc đổi ID có thể chịu ảnh hưởng bởi thời điểm xử lý và chính sách của container.

Không dùng session ID cũ làm khóa nghiệp vụ lâu dài. Khi login/logout, nên kiểm thử các request cùng tab và nhiều tab, phối hợp với CSRF protection và cookie policies; tránh phụ thuộc vào thứ tự phản hồi hoặc cookie update ở browser.

### 10.4. Timeout không tạo serialization

`session.setMaxInactiveInterval(seconds)` đặt thời gian không hoạt động trước khi session có thể hết hạn. Nó **không** có nghĩa mọi request chạy trong một transaction được tuần tự hóa, và việc gọi `getAttribute()` không phải cách gia hạn thời gian phiên tùy ý ở mỗi dòng code. Thời điểm truy cập được container quản lý theo vòng đời request.

Khi session hết hạn, các request mới có thể tạo session khác. Với request dài/async, cần thiết kế timeout của session, auth và ứng dụng phù hợp; không giả định session chắc chắn còn hợp lệ cho đến khi mọi callback kết thúc.

## 11. Async Servlet và session concurrency

Servlet asynchronous processing tách thời gian tồn tại của HTTP request khỏi thời gian chiếm dụng worker thread. Điều đó **không** tách request khỏi session hay tự khóa session.

Ví dụ:

```text
Request A: /report/start -> startAsync() -> chờ service ngoài
Request B: /preferences -> setAttribute("locale", "vi")
Callback A: dùng lại locale đã lấy trước đó hoặc gọi session.getAttribute()
```

Giữa ba thời điểm, session state có thể đã thay đổi, thậm chí đã invalidate. Để tránh hành vi không xác định:

- Chụp những giá trị nghiệp vụ cần thiết thành object bất biến trước khi bắt đầu tác vụ; hoặc chủ động đọc lại state tại điểm cần quyết định.
- Không giữ một `HttpSession` như nơi chia sẻ mutable state cho callback không được kiểm soát.
- Xác định rõ khi nào một thao tác cần state tại thời điểm bắt đầu, khi nào cần state mới nhất.
- Không ghi response từ nhiều thread cùng lúc; xử lý timeout, cancellation và callback để chỉ một nhánh hoàn tất request.
- Khi có side effect, kiểm tra authorization và idempotency trong business layer.

MDC/ThreadLocal của request không tự được chuyển sang thread callback. Nếu log hoặc security context cần liên kết request với session, capture và truyền các giá trị đã được phép sử dụng theo cơ chế của framework, rồi dọn context sau xử lý.

## 12. Kiểm thử hai request cùng một session

Có thể tạo phép thử đơn giản với `CounterSessionListener` và `CounterServlet` ở mục 5. Ví dụ deploy application dưới Context `/demoapp` trên Tomcat local:

```bash
# 1. Tạo session trước và lưu cookie từ response.
curl -sS -c cookies.txt http://localhost:8080/demoapp/demo/counter

# 2. Gửi 100 POST đồng thời (tối đa 20 tiến trình curl một lượt).
seq 1 100 | xargs -P 20 -I {} \
  curl -sS -b cookies.txt -X POST \
  -o /dev/null http://localhost:8080/demoapp/demo/counter

# 3. Đọc kết quả sau khi các lệnh ở bước 2 hoàn tất.
curl -sS -b cookies.txt http://localhost:8080/demoapp/demo/counter
```

Nếu tất cả 100 POST thành công, không có session expiry/invalidation và các request thực sự đi vào **một JVM dùng chung AtomicInteger**, giá trị cuối kỳ vọng là `100`. Nếu thay increment nguyên tử bằng phiên bản get/set không an toàn, kết quả có thể thấp hơn 100 do lost update. Với `xargs -P`, thứ tự request và response không được bảo đảm.

Khi kiểm thử nghiêm túc, nên bổ sung:

1. Kiểm tra HTTP status của từng request, thay vì chỉ đếm số lệnh `curl` đã chạy.
2. Log/trace một request ID riêng; tránh ghi raw `JSESSIONID` vào access log.
3. Tăng dần concurrency, chạy nhiều vòng, tạo khoảng trễ ngẫu nhiên để tăng cơ hội lộ race.
4. Thử với session mới, session đang logout và session gần hết hạn.
5. Thử qua load balancer với và không có sticky routing, cùng failover node nếu có cluster.
6. Thử session persist/restore và so sánh trạng thái sau restart theo Manager được cấu hình.
7. Kiểm tra tài nguyên (CPU, memory, thread, session count, DB pool) và timeout của client/proxy.

Đây là phép thử trong môi trường kiểm soát, không phải endpoint POST sẵn sàng cho production. Trong triển khai thực tế, phải có authentication, authorization, CSRF protection khi dùng cookie và kiểm tra input theo nghiệp vụ.

## 13. Quan sát và chẩn đoán trên Tomcat

Tomcat có thể cung cấp MBean của session Manager trong JMX, tùy phiên bản và cấu hình, với các chỉ số như active sessions, session creation/expiration hoặc thời gian sống session. Các số liệu này cho biết quy mô và vòng đời session, **không tự đo số request đồng thời trên từng session**.

Để quan sát vấn đề concurrency, cần kết hợp:

| Dữ liệu | Câu hỏi giúp trả lời |
|---|---|
| `currentThreadsBusy` của Tomcat ThreadPool | Có bao nhiêu worker đang bận? Không phải số session active |
| Request in-flight metric của ứng dụng | Có bao nhiêu HTTP request chưa hoàn tất? |
| Session Manager JMX | Có bao nhiêu session đang active/hết hạn/được tạo? |
| Application conflict/lost-update metric | Có bao nhiêu optimistic-lock retry hoặc cập nhật thất bại? |
| Database transaction/lock metrics | Nơi dữ liệu thật được đồng bộ có bị tranh chấp không? |
| Distributed session store metrics | Độ trễ, lỗi, xung đột và kết nối tới session store thế nào? |
| Trace theo request ID | Hai request đã cùng tác động đến một state ở thời điểm nào? |

Không dùng `JSESSIONID` raw làm tag metric hoặc log correlation ID: đó là credential cho phiên đăng nhập và cũng gây cardinality cao. Dùng request ID độc lập; khi thực sự cần liên hệ theo session, sử dụng định danh giám sát được tạo/giảm nhạy cảm có chính sách lưu trữ và kiểm soát truy cập thích hợp.

Một số dấu hiệu dễ nhầm:

- **Thêm vào cart mất một sản phẩm:** lost update trên mutable object hoặc ghi đè snapshot.
- **Hai lần tạo đơn:** thiếu idempotency/transaction, không đơn thuần vì session chưa đồng bộ.
- **Chỉ lỗi sau failover:** session replication thiếu attribute, object không serialize được hoặc in-place mutation không được gửi sang node khác.
- **Logout nhưng request khác vẫn tạo giao dịch:** request A đã bắt đầu trước invalidation; cần kiểm soát authorization tại business commit.
- **Session biến mất ngẫu nhiên khi nhiều tab mới mở:** nhiều request chưa có cookie cùng tạo session hoặc load balancer không duy trì session đúng cách.
- **CPU thấp nhưng request đợi lâu:** có thể là lock/session-level serialization do ứng dụng tự áp dụng quá rộng hoặc chờ DB/HTTP pool.

## 14. Chiến lược thiết kế phù hợp từng loại dữ liệu

| Dữ liệu hoặc thao tác | Nơi nên quản lý | Chiến lược an toàn |
|---|---|---|
| Locale, theme, lựa chọn UI ít xung đột | Session attribute đơn giản | Giá trị bất biến, cập nhật rõ ràng; chấp nhận last-writer-wins nếu nghiệp vụ cho phép |
| Bộ đếm chỉ phục vụ một node, không quan trọng sau failover | Session attribute đã khởi tạo trước | `AtomicInteger` hoặc cập nhật nguyên tử cùng JVM; ghi nhận giới hạn replication |
| Giỏ hàng nhiều thao tác cùng lúc | Cart service/DB/shared store, hoặc state object được điều phối | Atomic per-item/optimistic version; transaction cho bất biến xuyên item |
| Checkout, thanh toán, tồn kho | Database/service nghiệp vụ | Transaction, idempotency key, unique constraint, authorization |
| Trạng thái wizard cần tránh ghi đè | DB hoặc versioned state | Compare-and-set/version check; trả conflict rõ ràng |
| Session auth và logout | Container + hệ thống xác thực | Session ID rotation, cookie protection, revocation/authorization ở điểm quan trọng |
| Dữ liệu cần dùng sau restart/failover | Store có persistence/replication được kiểm chứng | Serializable/serialization format phù hợp, consistency và kiểm thử khôi phục |

Một nguyên tắc thiết kế hữu ích là: **giữ session nhỏ, giữ dữ liệu nhạy cảm và cần giao dịch trong nơi lưu trữ có tính đúng đắn rõ ràng, và chỉ để session giữ tham chiếu/định danh khi phù hợp**. Điều này vừa giảm rủi ro race vừa giảm áp lực heap, replication và thời gian failover.

## 15. Bảo mật và giới hạn tài nguyên

Session concurrency không chỉ liên quan tới data race. Một kẻ tấn công có session hợp lệ có thể gửi nhiều request cùng lúc để gây áp lực lên memory, DB pool hoặc chạy lại thao tác nhạy cảm. Một số thực hành nên áp dụng:

- Bật các thuộc tính cookie phù hợp (`Secure` trên HTTPS, `HttpOnly`, `SameSite` theo kiến trúc và yêu cầu CSRF).
- Kiểm soát session fixation bằng rotation session ID khi đăng nhập thành công theo quy trình xác thực.
- Không đặt credential gốc, object giữ connection, thread hoặc lượng dữ liệu lớn trong session.
- Đặt session timeout và cleanup listener/resource hợp lý; đừng dựa vào timeout để sửa race.
- Rate limit và giới hạn request/tác vụ đồng thời ở các endpoint đắt tiền.
- Phân quyền và idempotency cho thao tác có side effect; không tin vào một cờ session như bằng chứng duy nhất đã thực hiện hành động.
- Với nhiều replica, đánh giá consistency và dữ liệu rò rỉ khi session state bị copy hoặc serialize.
- Tránh dùng session ID làm khóa nghiệp vụ hoặc log raw cookie/token.

Khi lưu object lớn trong session, tổng mức dùng heap phụ thuộc số session hoạt động và kích thước state trung bình, không chỉ số worker thread. Ví dụ giỏ hàng giữ toàn bộ DTO sản phẩm, ảnh hoặc cache dễ làm session lớn, gây chậm serialization và GC khi cluster replication.

## 16. Checklist trước khi hoàn tất tính năng dựa trên session

- [ ] Đã xác định những request nào có thể dùng **cùng session** đồng thời.
- [ ] Đã phân biệt thread-safe attribute binding của container với mutable attribute value.
- [ ] Không có thao tác `getAttribute` → compute → `setAttribute` cần nguyên tử nhưng thiếu cơ chế bảo vệ.
- [ ] Object mutable được thiết kế an toàn hoặc thay bằng snapshot bất biến có atomic update.
- [ ] Không sử dụng `synchronized(session)` như khóa phân tán hoặc giả định nó tuần tự hóa toàn bộ request.
- [ ] Khi cần tính đúng đắn nghiệp vụ, có DB transaction, optimistic lock hoặc atomic shared-store operation.
- [ ] Các thao tác checkout/thanh toán có idempotency key và kiểm tra authorization thích hợp.
- [ ] Đã kiểm thử hai tab, nhiều XHR, HTTP/2, logout, timeout và callback async.
- [ ] Đã tạo session trước khi kiểm thử bằng một cookie dùng chung, tránh nhầm hai session mới.
- [ ] Nếu có cluster, đã kiểm thử sticky routing, replication/persistence, failover và in-place mutation.
- [ ] Không lưu tài nguyên không thể serialize hoặc object quá lớn nếu session cần được sao chép.
- [ ] Metrics/log không để lộ `JSESSIONID`, cookie hoặc dữ liệu người dùng nhạy cảm.

## Kết luận

Trong Tomcat, nhiều request mang cùng session ID có thể được xử lý đồng thời. Servlet container bảo vệ cấu trúc attribute của `HttpSession`, nhưng **không tự động đồng bộ các bước đọc–sửa–ghi hoặc object mutable được lưu trong session**. Với trạng thái đơn giản trên một JVM, các phép cập nhật nguyên tử như `AtomicInteger.incrementAndGet()` hoặc `ConcurrentHashMap.merge()` có thể phù hợp khi khởi tạo object đúng cách. Với dữ liệu cần nhất quán qua nhiều Tomcat instance hoặc có tác dụng nghiệp vụ quan trọng, cần giao dịch, versioning và idempotency ở tầng lưu trữ chung. Hãy kiểm thử bằng các request song song mang cùng cookie, theo dõi race cả lúc logout/failover/async, và lựa chọn phạm vi đồng bộ dựa trên **nơi trạng thái thực sự được chia sẻ**, không dựa trên giả định “một session chỉ có một request”.
