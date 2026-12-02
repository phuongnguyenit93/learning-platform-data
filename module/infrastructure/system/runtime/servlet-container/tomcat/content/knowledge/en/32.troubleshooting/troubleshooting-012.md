# Lỗi session mất sau cân bằng tải hoặc triển khai lại

Khi người dùng đăng nhập thành công nhưng chuyển request sang node khác thì bị đăng xuất, hoặc phiên làm việc biến mất sau khi Tomcat redeploy/restart, nguyên nhân thường nằm ở **vị trí lưu session, cách load balancer chọn node, cấu hình replication/persistence và vòng đời triển khai ứng dụng**. Cookie `JSESSIONID` thường chỉ mang định danh phiên; dữ liệu session thực tế có thể vẫn nằm trong heap của một Tomcat JVM. Vì vậy, việc browser giữ cookie không chứng minh phiên vẫn còn.

Bài học này hướng dẫn chẩn đoán hai nhóm sự cố thường gặp: **session mất khi cân bằng tải/failover** và **session mất khi deploy/redeploy/restart Tomcat**. Nội dung bao gồm session affinity, `jvmRoute`, Tomcat Cluster với `DeltaManager`/`BackupManager`, session store ngoài, tính tương thích khi serialize, cookie scope, rolling deployment, logging/metrics và quy trình tái hiện lỗi trong staging.

Mục tiêu là tìm đúng nơi session bị mất, xác định nó mất do routing, expiration, invalidation, serialization hay lifecycle, rồi chọn cơ chế giữ phiên phù hợp với mức sẵn sàng của hệ thống. Không có một cấu hình duy nhất bảo đảm mọi session luôn tồn tại; yêu cầu cần được định nghĩa theo **RTO, chấp nhận đăng nhập lại, mức mất dữ liệu phiên và topology triển khai**.

## 1. Biểu hiện và phạm vi sự cố

Các triệu chứng nhìn bề ngoài giống nhau nhưng nguyên nhân có thể khác:

- Đăng nhập thành công trên node A, request tiếp theo vào node B lại quay về trang login.
- Session mất ngay khi load balancer chuyển backend sau health check failure.
- Một số người dùng bị mất phiên ngẫu nhiên, người khác không bị.
- Phiên biến mất khi scale replicas, rolling update hoặc thay Pod.
- Session tồn tại khi chạy một Tomcat nhưng mất khi chạy hai Tomcat.
- Sau redeploy WAR, cookie vẫn còn nhưng server báo không tìm thấy session.
- Một số session còn tồn tại, nhưng một số attribute trong session bị mất.
- Người dùng bị logout sau khi đổi hostname, HTTPS, Context path hoặc cookie policy.
- Session chỉ mất khi có request đồng thời từ nhiều tab.
- Một node báo session count cao nhưng node mới không nhận được state.

**Đầu tiên hãy xác định sự cố là mất toàn bộ session, mất một vài attribute, hay cookie không được gửi lên request.** Ba tình huống này cần điều tra các tầng khác nhau.

## 2. Session nằm ở đâu?

Với Servlet API, `HttpSession` là giao diện ứng dụng sử dụng để lưu state giữa các HTTP requests. Trong cấu hình Tomcat phổ biến, session được quản lý bởi một `Manager` thuộc từng web application Context.

~~~text
Browser
  |
  | Cookie: JSESSIONID=abc...
  v
Load balancer
  |
  v
Tomcat node A
  |
  +-- Context /shop
        |
        +-- Manager
              |
              +-- Session ID: abc...
                    +-- userId
                    +-- cartId
                    +-- security context
                    +-- temporary workflow state
~~~

Nếu Manager lưu session trong memory, session đó thuộc process/node A. Request sang node B chỉ có session ID `abc...` nhưng node B không có state tương ứng; ứng dụng thường tạo session mới hoặc coi request là unauthenticated.

Session có thể được lưu bằng:

- **Local in-memory Manager:** đơn giản, nhanh, nhưng state gắn với JVM.
- **Tomcat Cluster replication:** sao chép session giữa các Tomcat nodes theo cấu hình cluster.
- **Persistent Manager/store:** ghi hoặc swap session theo cấu hình; cần phân biệt persistence cục bộ với chia sẻ giữa nodes.
- **External session store:** ví dụ Redis/database thông qua integration như Spring Session hoặc giải pháp tương đương.
- **Stateless token:** application không dựa vào server-side HttpSession cho mỗi request; token vẫn có expiry/revocation/rotation concerns riêng.

Không suy ra vị trí session chỉ từ việc nhìn thấy cookie `JSESSIONID`.

## 3. Cookie JSESSIONID không chứa toàn bộ session data

Ví dụ response:

~~~http
HTTP/1.1 200 OK
Set-Cookie: JSESSIONID=9A12BC34DEF567; Path=/shop; HttpOnly; Secure; SameSite=Lax
~~~

Browser lưu cookie và gửi lại trong các request phù hợp:

~~~http
GET /shop/account HTTP/1.1
Host: shop.example.test
Cookie: JSESSIONID=9A12BC34DEF567
~~~

Giá trị cookie thông thường là **session identifier**, không phải toàn bộ object `HttpSession`. Server dùng identifier để tìm state trong Manager hoặc session store.

Điều này dẫn đến ba nguyên nhân có vẻ giống nhau:

1. Browser không gửi cookie vì domain/path/Secure/SameSite/expiry không phù hợp.
2. Browser gửi đúng cookie nhưng node nhận request không có session state.
3. Node tìm thấy session nhưng application không còn hiểu một attribute hoặc session đã bị invalidate/expire.

Khi debug, lấy request/response headers đã redacted; không đưa session ID thật vào ticket, chat, screenshot hay log công khai. Session ID là bearer-like credential và cần được bảo vệ.

## 4. Phân biệt mất cookie với mất server-side session

| Quan sát | Khả năng | Tầng điều tra |
|---|---|---|
| Request không có `Cookie: JSESSIONID` | Browser không lưu/gửi cookie | Domain, Path, Secure, SameSite, expiry, proxy |
| Cookie đổi ở response sau mỗi request | App liên tục tạo session mới hoặc rotate ID | Servlet/session lifecycle, cookie path, invalidation |
| Cookie giống nhau, node A thấy session, node B không thấy | Local session không được chia sẻ | LB affinity, replication, external store |
| Cookie giống nhau, node A/B đều không thấy | Expired, invalidated, redeployed, ID đổi | Manager, timeout, app code, lifecycle |
| Session tồn tại nhưng mất một attribute | Serialization/replication hoặc app logic | Attribute type, mutation, class versions |
| Sau login bị đổi ID | Có thể là session fixation protection bình thường | Security flow, old/new session ID |
| Chỉ HTTP/HTTPS khác nhau mới mất | Secure cookie hoặc proxy scheme | TLS termination, forwarded headers |
| Chỉ một Context path bị mất | Cookie Path/context mismatch | Context deployment và Set-Cookie |

Không nên sửa bằng cách tắt `HttpOnly`, `Secure` hoặc session fixation protection trước khi biết nguyên nhân. Những thuộc tính bảo mật này không phải nguyên nhân mặc định của mọi lỗi session.

## 5. Cây chẩn đoán nhanh

~~~mermaid
flowchart TD
    A[User reports session lost] --> B{Request có JSESSIONID?}
    B -->|Không| C[Kiểm tra Set-Cookie, Domain, Path, Secure, SameSite]
    B -->|Có| D{Node xử lý request là node nào?}
    D --> E{Node có session state?}
    E -->|Có| F[Kiểm tra app invalidation, timeout, attributes]
    E -->|Không| G{LB có sticky affinity?}
    G -->|Có| H[Kiểm tra route cookie/jvmRoute, node health, failover]
    G -->|Không| I[Kiểm tra replication hoặc external session store]
    H --> J[Kiểm tra deploy/restart và replication]
    I --> J
    F --> K[Thu thập logs, metrics, lifecycle events]
    J --> K
~~~

Trình tự này giúp tránh thay đổi cluster config trước khi biết cookie có đến server hay không. Mỗi nhánh phải được xác minh bằng request thực tế, node identity, session lifecycle logs và metrics.

## 6. Xác định chính xác thời điểm session mất

Ghi lại timeline cho một phiên test:

1. Browser gửi request đầu tiên.
2. Response nào tạo `JSESSIONID`?
3. Request login gửi cookie nào?
4. Response login có rotate session ID không?
5. Request sau login tới node nào?
6. Khi nào request đầu tiên không còn session?
7. Có deployment, restart, scale hoặc health-check event gần thời điểm đó không?
8. Node A/B có log session create/destroy/expire/replication không?
9. Browser có nhận cookie mới với Domain/Path khác không?
10. Có session timeout/invalidation event do application code không?

Nếu không có timeline, log “user bị logout lúc 10:00” không đủ để kết luận session replication bị lỗi.

Tạo test account và session data giả trong staging. Không sử dụng session ID hoặc cookie production để tái hiện.

## 7. Load balancer không tự chia sẻ HttpSession

Một load balancer chọn backend cho mỗi request. Nếu không có affinity:

~~~text
Request 1: Browser -- LB --> Tomcat A (session created)
Request 2: Browser -- LB --> Tomcat B (session not found)
Request 3: Browser -- LB --> Tomcat A (session found)
~~~

Người dùng có thể thấy lúc login thành công, lúc lại bị logout tùy request rơi vào node nào.

**Load balancing và session sharing là hai chức năng khác nhau.** LB chỉ biết cách chọn node và có thể giữ affinity; nó không tự copy Java objects giữa Tomcat instances.

Có ba chiến lược thường gặp:

- Sticky/session affinity để request của một client tiếp tục tới node đã tạo session.
- Session replication để node khác có thể phục hồi session state.
- External session store dùng chung để các nodes đọc/ghi cùng state.

Chọn theo yêu cầu failover, latency, consistency, số replicas và khả năng chấp nhận mất phiên khi node hỏng.

## 8. Sticky sessions: giải pháp đơn giản có giới hạn

Với sticky sessions, LB gắn một client với một backend trong thời gian affinity còn hiệu lực:

~~~text
Browser A --> Load balancer --> Tomcat A
                 |
                 +-- affinity: client A -> node A

Browser B --> Load balancer --> Tomcat B
                 |
                 +-- affinity: client B -> node B
~~~

Ưu điểm:

- Không cần replication cho các request thông thường.
- Tránh session lookup ở shared store.
- Có thể giảm network chatter và serialization.
- Dễ triển khai với ứng dụng legacy có state local.

Giới hạn:

- Khi node A chết, session local trong heap A có thể mất hoàn toàn.
- Khi scale down hoặc redeploy, affinity có thể trỏ tới node không còn tồn tại.
- Một node quá tải có thể giữ nhiều user sessions hơn nodes khác.
- Session không được chuyển sang node khác chỉ vì LB retry request.
- Cookie/route affinity cần tương thích với proxy và domain/path.

**Sticky session không phải high availability cho session.** Nó chủ yếu giảm xác suất request bị gửi nhầm node trong điều kiện bình thường.

## 9. Session affinity dựa trên cookie và source IP

LB có thể dùng:

- Cookie riêng do LB phát, ví dụ cookie affinity.
- Cookie `JSESSIONID` hoặc route suffix.
- Source IP affinity.
- Consistent hashing trên header/cookie.

Cookie affinity thường phù hợp hơn source IP khi nhiều người dùng chia sẻ NAT/proxy, vì hàng nghìn user có thể cùng một public IP. Nhưng cookie affinity cần domain/path/expiry được quản lý, và browser phải gửi cookie đó.

Source IP affinity có thể mất cân bằng khi văn phòng/mobile carrier dùng NAT, hoặc khi IP người dùng thay đổi. Không dùng source IP như định danh user hoặc cơ chế bảo mật.

Hãy xem tài liệu LB thực tế để biết affinity timeout, failover policy, cookie rewrite, draining và behavior khi backend unhealthy. Không mặc định mọi LB đều giữ affinity khi một node bị đánh dấu down.

## 10. jvmRoute và cookie route của Tomcat

Tomcat có thể dùng `jvmRoute` để gắn route identifier vào session ID, giúp load balancer chọn đúng node. Ví dụ cấu hình Engine:

~~~xml
<Engine name="Catalina" defaultHost="localhost" jvmRoute="shop-a">
    ...
</Engine>
~~~

Trong mô hình cluster:

~~~text
JSESSIONID=ABC123.shop-a
JSESSIONID=XYZ789.shop-b
~~~

Đây là ví dụ minh họa route suffix; format thực tế và cách LB đọc route phụ thuộc Tomcat/LB config.

- Mỗi node phải có route identifier **duy nhất**.
- LB cần cấu hình để hiểu route và chuyển request tới backend tương ứng.
- Node restart với route thay đổi có thể khiến cookie cũ trỏ sai node.
- Route suffix không mang session data và không tự bật replication.
- Nếu LB cookie affinity riêng được dùng, phải hiểu precedence với route cookie.

Nếu hai nodes cùng dùng `jvmRoute=shop-a`, LB có thể không phân biệt được route. Nếu Tomcat route và LB backend names lệch, sticky behavior không đáng tin.

## 11. Cookie Path và Context path khi deploy/redeploy

Cookie có thể bị giới hạn theo Path. Ví dụ:

~~~http
Set-Cookie: JSESSIONID=abc; Path=/shop; HttpOnly
~~~

Nếu app đổi Context path từ `/shop` sang `/store`, browser không gửi cookie cũ tới URL mới theo cùng rule. Ứng dụng có thể tạo session mới, khiến user nghĩ session mất sau deploy.

Các yếu tố cần kiểm tra:

- WAR filename/Context path thay đổi.
- `sessionCookiePath` hoặc cookie config của Context.
- Reverse proxy rewrite path.
- Public URL và backend Context path khác nhau.
- Cookie Path bị set thủ công không còn đúng.
- Nhiều ứng dụng cùng host dùng cookie name `JSESSIONID` nhưng path/domain chồng lấn.

Không set `Path=/` chỉ để mọi Context dùng chung một session cookie; có thể làm các ứng dụng đè cookie hoặc mở rộng phạm vi gửi session ID. Chỉ chia sẻ cookie giữa apps khi thiết kế authentication/session đã được review.

## 12. Domain, Secure, SameSite và TLS termination

Cookie có thể biến mất ở browser dù session server vẫn còn.

Ví dụ:

~~~http
Set-Cookie: JSESSIONID=abc; Path=/shop; Secure; HttpOnly; SameSite=Lax
~~~

- `Secure`: browser chỉ gửi cookie trên kết nối HTTPS phù hợp.
- `HttpOnly`: JavaScript không đọc cookie; đây thường là bảo vệ mong muốn.
- `SameSite`: điều khiển gửi cookie trong các ngữ cảnh cross-site.
- `Domain`: quyết định host nào được gửi cookie.
- `Path`: giới hạn URL path.
- `Max-Age`/`Expires`: thời hạn cookie phía client; session cookie cũng có behavior riêng khi browser đóng.

Khi TLS terminate ở ingress nhưng backend dùng HTTP, ứng dụng phải hiểu đúng scheme gốc nếu cần tạo Secure cookie/redirect. Cấu hình forwarded headers chỉ được tin từ proxy được phép; không nhận header do client tùy ý đặt.

Không bỏ `Secure` hoặc `SameSite` như cách khắc phục chung. Kiểm tra response `Set-Cookie` và request `Cookie` ở browser devtools với dữ liệu đã redacted.

## 13. Session ID rotation sau authentication

Framework bảo mật có thể đổi session ID sau login để phòng session fixation. Ví dụ:

~~~text
Before login:
  JSESSIONID=old-id

Successful authentication:
  session id rotated

After login:
  JSESSIONID=new-id
~~~

Việc ID đổi **không nhất thiết là mất session**. Security framework có thể migrate attributes sang session mới hoặc áp dụng policy khác. Cần xác minh:

- Response login có `Set-Cookie` mới?
- Browser có chấp nhận cookie mới?
- Request tiếp theo có gửi ID mới?
- LB affinity/route có cập nhật theo ID mới?
- Application có tự invalidate old session?
- Có custom login handler làm mất attributes?

Nếu LB route được nhúng trong `JSESSIONID`, ID rotation có thể tạo route cookie mới; LB phải đọc giá trị mới. Không tắt session fixation protection để giữ nguyên ID.

## 14. Phân biệt session timeout và node failover

Session timeout thường được cấu hình ở web application, ví dụ:

~~~xml
<session-config>
    <session-timeout>30</session-timeout>
    <cookie-config>
        <http-only>true</http-only>
        <secure>true</secure>
    </cookie-config>
</session-config>
~~~

`session-timeout` tính theo phút trong `web.xml` theo Servlet specification. Tomcat Context cũng có thể có session timeout, và application/framework có thể gọi `setMaxInactiveInterval` cho một session cụ thể. Phải xác minh precedence/effective setting.

Nếu người dùng idle hơn timeout, session có thể hết hạn trên server dù browser còn cookie. Khi request tới, server không tìm thấy session và có thể tạo session mới.

**Timeout không giống failover**: timeout xảy ra theo thời gian không hoạt động; failover thường xảy ra khi request chuyển node hoặc node chết. Ghi session last-access/expiry event (không ghi ID thô) để phân biệt.
## 15. Session bị invalidate bởi ứng dụng

Không phải session nào mất cũng do load balancer. Mã ứng dụng hoặc security framework có thể chủ động invalidate session:

~~~java
HttpSession session = request.getSession(false);
if (session != null) {
    session.invalidate();
}
~~~

Các nguyên nhân thường gặp:

- Logout handler gọi `invalidate()` đúng như thiết kế.
- Login flow đổi ID hoặc tạo session mới theo security policy.
- Session bị invalidate khi user đổi password/role hoặc bị revoke.
- Application cleanup job xóa session theo business rule.
- `HttpSessionListener` hoặc listener tùy biến xử lý lifecycle sai.
- Code tạo session mới mỗi request do cookie không được gửi/đọc.
- Context reload hoặc undeploy làm Manager hủy state.

Tìm các điểm gọi `invalidate()`, `changeSessionId()`, `getSession()` và `setMaxInactiveInterval()` trong authentication/logout flow. Ghi **event và reason code** thay vì log session ID hoặc attributes nhạy cảm.

## 16. PersistentManager và StandardManager không thay thế replication

Tomcat có các Manager/persistence mechanisms khác nhau. Cần phân biệt:

- **StandardManager:** quản lý session trong memory và có thể persist/restore session qua cơ chế unload/load khi instance dừng/khởi động bình thường, tùy cấu hình.
- **PersistentManager:** có khả năng swap/passivate session không hoạt động sang Store theo cấu hình.
- **Cluster Manager:** phối hợp session replication giữa các cluster members.
- **External store:** lưu state ở một hệ thống ngoài mà các application instances cùng truy cập.

**Lưu session xuống đĩa của node A không khiến node B đọc được session đó.** Local persistence có thể hữu ích cho restart scenario cụ thể, nhưng không phải shared HA state. File store trên local disk cũng có thể mất khi Pod bị xóa hoặc node thay thế.

Khi dùng persistence, kiểm tra serialization, file path, permissions, disk capacity, encryption/retention và hành vi khi shutdown không graceful. Không mặc định mọi session đều khôi phục được sau OOMKill/SIGKILL.

## 17. Điều kiện cơ bản để Tomcat replication hoạt động

Tomcat clustering sử dụng `Tribes` channel/membership và cluster Manager để truyền session changes giữa nodes. Những điều kiện cần kiểm tra:

1. Các nodes thuộc cùng cluster/membership theo cấu hình.
2. Cluster receiver/sender ports có thể kết nối theo network policy/firewall.
3. Node identifiers/routes là duy nhất.
4. Ứng dụng được đánh dấu distributable khi yêu cầu cấu hình clustering của Tomcat.
5. Session attributes có thể serialize và tương thích giữa các nodes.
6. Manager/ClusterListener/ReplicationValve được cấu hình đúng với Tomcat version.
7. Replication timing và failure behavior được hiểu rõ.
8. LB có thể route request tới node khác sau failover.
9. Cluster messages không bị chặn bởi network segmentation.
10. Logs/JMX cho thấy replication/member events.

**Bật một thẻ `distributable/` không tự tạo cluster.** Nó đánh dấu web application có thể hoạt động trong môi trường phân tán; vẫn cần cấu hình cluster/manager, network và attributes tương thích.

## 18. Đánh dấu ứng dụng distributable

Với web application có `WEB-INF/web.xml`, khai báo:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app
    xmlns="https://jakarta.ee/xml/ns/jakartaee"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
      https://jakarta.ee/xml/ns/jakartaee
      https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
    version="6.0">

    <distributable/>

</web-app>
~~~

Đoạn trên minh họa **Jakarta Servlet 6.0**; cần khớp Servlet API mà Tomcat version hỗ trợ. Nếu ứng dụng dùng một `web.xml` đã có, thêm marker vào đúng descriptor thay vì tạo file thứ hai hoặc ghi đè cấu hình hiện tại.

Đánh dấu distributable là một cam kết về khả năng phân tán của application. Cần audit mọi session attributes, listeners và libraries trước khi bật. Một số framework/container integration có cách khai báo khác, nhưng không được giả định annotation hoặc Spring property bất kỳ tự thay thế marker này mà chưa kiểm tra tài liệu đúng phiên bản.

## 19. Session attributes phải serialize được

Nếu dùng Tomcat replication hoặc persistence, session attributes thường cần triển khai `java.io.Serializable` và phải tương thích class versions.

Ví dụ phù hợp hơn:

~~~java
import java.io.Serializable;

public final class CartSummary implements Serializable {
    private static final long serialVersionUID = 1L;

    private final String cartId;
    private final int itemCount;

    public CartSummary(String cartId, int itemCount) {
        this.cartId = cartId;
        this.itemCount = itemCount;
    }

    public String getCartId() {
        return cartId;
    }

    public int getItemCount() {
        return itemCount;
    }
}
~~~

Ví dụ rủi ro:

~~~java
session.setAttribute("dbConnection", connection);
session.setAttribute("request", request);
session.setAttribute("executor", executorService);
session.setAttribute("socket", socket);
~~~

Các đối tượng như JDBC Connection, Servlet request/response, thread pool và socket không phù hợp để đưa vào replicated session.

Thiết kế tốt hơn:

- Lưu ID/keys và dữ liệu nhỏ cần thiết.
- Lưu cart/order/business data trong database hoặc service phù hợp.
- Không lưu object graph lớn, mutable và gắn chặt classloader.
- Tránh giữ entity lazy proxies/session-bound resources trong HttpSession.
- Dùng DTO/versioned serializable structures khi cần replication.

**Serializable không tự bảo đảm tương thích khi deploy version mới.** Thay đổi class schema, nested types hoặc classloader có thể khiến deserialize fail.

## 20. Mutation trong session phải được container nhận biết

Một lỗi khó thấy là sửa object đã đặt trong session mà không gọi lại `setAttribute`:

~~~java
CartState cart = (CartState) session.getAttribute("cart");
cart.addItem(item); // Mutate object đang lưu
~~~

Một số cơ chế replication dựa vào session attribute events/delta tracking; việc sửa sâu object graph tại chỗ có thể không được phát hiện hoặc replicate theo cách mong muốn.

Cách dễ kiểm soát hơn:

~~~java
CartState cart = (CartState) session.getAttribute("cart");
cart.addItem(item);
session.setAttribute("cart", cart);
~~~

Ngay cả khi gọi `setAttribute` lại, behavior còn phụ thuộc Manager/replication configuration và serialization. Với dữ liệu quan trọng, dùng store có hợp đồng update/transaction rõ ràng, không coi session replication là database.

Tránh hai request đồng thời đọc-sửa-ghi cùng một mutable attribute: có thể lost update dù replication hoạt động. Cần thiết kế concurrency/idempotency hoặc giảm state mutable trong session.

## 21. DeltaManager và BackupManager khác nhau thế nào?

Tomcat có các cluster session managers thường được nhắc đến:

| Manager | Cách hoạt động khái quát | Trade-off |
|---|---|---|
| `DeltaManager` | Phát các thay đổi session tới các cluster members theo cơ chế replication | Dễ hình dung với cluster nhỏ; replication traffic tăng theo số nodes |
| `BackupManager` | Duy trì bản session backup trên một node backup theo thiết kế | Có thể giảm replication fan-out; cần membership và backup selection phù hợp |

Không có Manager nào tự biến mọi session state thành durable database. Cần xem đúng Tomcat version và tài liệu Manager vì các option/behavior có thể thay đổi.

Với `DeltaManager`, khi số nodes tăng, số nơi nhận state và chi phí network/serialization có thể tăng. Với `BackupManager`, phải kiểm tra node backup được chọn, membership changes và khả năng phục hồi khi primary cùng backup mất.

Đánh giá bằng failure tests: node A chết, LB route sang node B, session có attribute nào còn, request nào bị retry và state mới nhất đã được replicate tới đâu.
## 22. Cluster configuration: cấu trúc minh họa

Một cấu hình Tomcat Cluster thường được khai báo trong `Engine` hoặc `Host` tùy phạm vi chia sẻ mong muốn. Ví dụ **fragment rút gọn**:

~~~xml
<Engine name="Catalina"
        defaultHost="localhost"
        jvmRoute="shop-a">

    <Cluster
        className="org.apache.catalina.ha.tcp.SimpleTcpCluster">

        <Manager
            className="org.apache.catalina.ha.session.DeltaManager"
            expireSessionsOnShutdown="false"
            notifyListenersOnReplication="true" />

    </Cluster>
</Engine>
~~~

Đây chỉ thể hiện vị trí và các lớp cốt lõi. `SimpleTcpCluster` còn cần cấu hình membership, channel, receiver/sender, interceptors, replication valve/listeners phù hợp với topology và Tomcat version. **Không copy fragment này thành cấu hình production hoàn chỉnh** rồi giả định cluster đã hoạt động.

Mỗi node cần một route duy nhất, ví dụ `jvmRoute="shop-a"` và `jvmRoute="shop-b"`. Nếu hai node dùng cùng route, load balancer không thể phân biệt node theo route suffix.

Đọc đúng tài liệu clustering của phiên bản Tomcat đang triển khai và kiểm tra effective configuration/JMX sau startup.

## 23. Membership: multicast hay static membership?

Tomcat Tribes cần biết node nào thuộc cluster. Một số môi trường hỗ trợ multicast membership; các môi trường cloud/container thường chặn multicast hoặc không định tuyến multicast giữa các subnets.

Các lựa chọn có thể gồm:

- **Multicast membership:** các nodes gửi/nhận membership messages qua multicast group. Phải kiểm tra network thực tế cho phép multicast và IGMP.
- **Static membership:** cấu hình địa chỉ/port thành viên rõ ràng hoặc dùng cơ chế discovery khác được hỗ trợ.
- **Platform/service discovery integration:** chỉ dùng khi có giải pháp tương thích và được kiểm thử; không mặc định Kubernetes Service tự tạo Tomcat Tribes membership.

Khi Pod scale/replace, IP có thể thay đổi. Danh sách static member với IP cũ sẽ khiến cluster view không cập nhật đúng nếu không có quy trình quản lý membership. Hãy xác định cách nodes join/leave và cách phát hiện node chết.

**Không mở multicast/receiver ports rộng ra toàn mạng** để “thử cho chạy”. Chỉ mở các luồng cần thiết giữa cluster members và giới hạn source/destination theo network policy.

## 24. Firewall và receiver ports

Cluster replication dùng các luồng mạng riêng ngoài HTTP Connector. Khi debug, cần lập sơ đồ:

~~~text
LB / ingress
   | HTTP/HTTPS
   v
Tomcat A :8080
   | Tribes receiver/sender traffic
   +------------------------> Tomcat B :4100
   |                           ^
   +---------------------------+
   
Tomcat B :8080 <--- HTTP/HTTPS --- LB
~~~

Cần ghi:

- HTTP/HTTPS Connector ports.
- Tribes receiver listening address/port.
- Membership multicast address/port hoặc static member addresses.
- Source/destination ranges.
- Network policy, host firewall, cloud security groups.
- Pod/container network namespaces và NAT.
- Receiver bind address có thực sự reachable từ peer không.

Không dùng một lệnh `curl /health` để kết luận replication network hoạt động: HTTP health path và Tribes channel là hai luồng khác nhau. Dùng connection tests/metrics/logs được phép ở cluster ports.

## 25. Route suffix phải khớp với LB

Nếu Tomcat tạo session ID kèm `jvmRoute`, LB phải biết cách đọc route đó. Một ví dụ khái niệm:

~~~text
JSESSIONID=6A91F...shop-a
             |
             +--> LB routes to Tomcat A

JSESSIONID=4F20C...shop-b
             |
             +--> LB routes to Tomcat B
~~~

Khi kiểm tra, hãy so sánh:

1. Route được khai báo trong Tomcat Engine.
2. Route thực tế xuất hiện trong cookie/session ID nếu cấu hình sử dụng suffix.
3. Backend names/route tokens trong LB.
4. Hành vi sau khi node unhealthy, draining hoặc thay thế.
5. Cookie affinity do LB tự phát có đang override hoặc song song với JSESSIONID route không?

Đừng sửa `jvmRoute` giữa rolling deployment nếu chưa tính tới cookie đang nằm ở browser. Route suffix cũ có thể tiếp tục tồn tại trong cookie đến khi session rotate/expire.

## 26. Replication timing và request boundary

Session replication không nên được hiểu là mỗi byte trong session được đồng bộ tức thời trước khi mọi HTTP response rời server.

Behavior phụ thuộc Manager, replication valve/trigger, async/sync options, serialization và network. Trong một số cấu hình, thay đổi được gửi ở các điểm trong request lifecycle; lỗi mạng hoặc process crash có thể xảy ra trước khi state tới node khác.

Khi test, ghi lại:

- Thời điểm app gọi `setAttribute`/`removeAttribute`.
- Thời điểm request kết thúc.
- Thời điểm replication event được phát/nhận.
- Node B có nhận attribute mới trước failover hay không.
- Có lỗi serialization/network trong log không.
- Request nào bị retry sau khi node A chết.

**Không dùng replication như cam kết exactly-once cho business operations.** Payment/order phải có transaction, idempotency key và durable state ở database/service tương ứng.

## 27. Session replication không loại bỏ mất dữ liệu cuối cùng

Giả sử user vừa cập nhật giỏ hàng trên node A:

~~~text
T0: Request cập nhật cart đến A
T1: A cập nhật HttpSession
T2: A gửi response 200
T3: Node A bị kill trước khi state replicate hoàn tất
T4: LB chuyển request tiếp theo sang B
T5: B có thể chỉ thấy phiên bản session trước đó
~~~

Tình huống cụ thể phụ thuộc replication mode/timing, nhưng **không nên hứa zero data loss chỉ vì đã bật cluster**.

Nếu dữ liệu session cần được giữ chắc chắn:

- Persist business state trong database/store trước khi trả success.
- Dùng transaction hoặc write-through theo yêu cầu consistency.
- Dùng idempotency để retry không nhân đôi thao tác.
- Kiểm thử crash ở các thời điểm khác nhau trong request/replication.
- Định nghĩa phần state nào chấp nhận mất và phần nào phải durable.

Session thường nên chứa thông tin điều hướng/UI ngắn hạn; order/payment/cart quan trọng nên có nguồn sự thật bền vững riêng.

## 28. Class version mismatch sau rolling deployment

Một node cũ có thể serialize attribute theo class version A, node mới deserialize theo version B:

~~~text
Node A: CartSummary v1
    |
    | replicated serialized state
    v
Node B: CartSummary v2
    |
    +--> deserialization may fail
~~~

Các nguyên nhân:

- `serialVersionUID` thay đổi hoặc không được khai báo ổn định.
- Field type/class hierarchy thay đổi.
- Nested attribute class bị xóa/đổi package.
- Classloader khác nhau giữa các WAR versions.
- Một node đang chạy artifact cũ trong khi node khác đã nâng.
- Session attribute chứa framework/proxy implementation classes.

Giải pháp:

1. Giữ session DTO nhỏ, có schema và version rõ.
2. Dùng class serialization compatibility tests nếu replication.
3. Giữ tương thích giữa old/new app trong thời gian rolling overlap.
4. Tránh lưu trực tiếp framework proxies/entities vào session.
5. Có policy xử lý session cũ: migrate, invalidate có chủ đích hoặc buộc login lại.
6. Không coi `serialVersionUID = 1L` là bảo đảm mọi schema changes đều tương thích.

Nếu deserialize fail, thu exception/class name và node/version; không dump serialized session chứa PII/secret vào log thường.

## 29. External session store: chia sẻ state giữa nhiều Tomcat nodes

Một mô hình phổ biến là dùng session store ngoài:

~~~text
             Load balancer
              /        \
             v          v
        Tomcat A      Tomcat B
             \          /
              \        /
               v      v
             Session store
             (e.g. Redis)
~~~

Mỗi request có session ID; ứng dụng/framework dùng integration để đọc/ghi session state vào store chung. Điều này giảm phụ thuộc vào affinity, nhưng tạo thêm một dependency quan trọng trong request path.

Spring Session có thể tích hợp Servlet application với Redis hoặc JDBC theo module/phiên bản tương thích. Khi dùng Spring Boot, cần đúng starter/config và xác minh cơ chế serialization/namespace/TTL. **Chỉ cài Redis không tự chuyển HttpSession sang Redis**; phải cấu hình integration thực sự.

Cần kiểm tra:

- Store key namespace tránh đụng giữa apps/environments.
- TTL phù hợp với session inactivity/absolute timeout.
- Session ID random/secure và cookie policy vẫn được bảo vệ.
- Serialization format và compatibility qua deploy.
- Redis/database availability, latency, connection pool và failover.
- Access control, TLS, authentication và secret rotation.
- Cleanup/expiry, eviction policy và memory budget.
- Monitoring store operations/latency/error rates.

External store không phải lựa chọn miễn phí: nó chuyển một phần rủi ro từ node-local memory sang dependency ngoài.

## 30. External store down: session có thể mất hoặc request fail

Nếu mọi request phải đọc session từ Redis/JDBC, store unavailable có thể gây:

- Request authentication thất bại.
- Session lookup timeout hoặc lỗi 5xx.
- App tạo session mới ngoài ý muốn nếu lỗi bị hiểu sai thành “not found”.
- Login không giữ được trạng thái qua redirect.
- Pool connections cạn do store latency.
- User bị logout hàng loạt sau failover/eviction.

Cần định nghĩa rõ **fail-open hay fail-closed**. Với session xác thực, tự động coi lỗi store là session rỗng rồi tạo session anonymous có thể nguy hiểm; với một số workflow, fail-closed và trả lỗi tạm thời an toàn hơn.

Không fallback âm thầm sang local in-memory session khi Redis lỗi: user có thể được authenticated ở node A nhưng node B không hiểu state, làm hành vi khó dự đoán và che sự cố.

Thiết kế timeout/retry có giới hạn, circuit breaker nếu phù hợp, readiness semantics và incident alert cho store. Đừng để retry storm làm dependency vốn đang lỗi càng quá tải.

## 31. So sánh các lựa chọn giữ session

| Cơ chế | Qua LB sang node khác | Qua restart/deploy | Điểm cần lưu ý |
|---|---|---|---|
| Local memory + no affinity | Thường mất | Mất | Chỉ phù hợp stateless hoặc single node |
| Sticky session + local memory | Có khi affinity còn | Node restart có thể mất | Không bảo vệ khi node chết |
| Local StandardManager persistence | Không tự chia sẻ | Có thể phục hồi qua graceful restart theo config | Local disk, serialization; không phải cluster HA |
| Tomcat Delta/Backup replication | Có thể failover nếu state đã replicate | Tùy cluster/rolling lifecycle | Serialization, network, version compatibility |
| External session store | Nodes cùng đọc state | Có thể giữ qua deploy nếu TTL/schema tương thích | Store trở thành dependency |
| Stateless token | Không cần local HttpSession cho auth state | Token vẫn còn hạn theo policy | Revocation, rotation, token leakage |

Không có một phương án tốt cho mọi ứng dụng. Chọn theo yêu cầu: có cần giữ login khi một node chết không, có chấp nhận user đăng nhập lại sau deploy không, session có dữ liệu gì, số nodes bao nhiêu và team vận hành store/cluster ra sao.
## 32. Context reload khác JVM restart

Có nhiều thao tác được gọi chung là “restart Tomcat” nhưng tác động session khác nhau:

- **Application Context reload/redeploy:** một webapp được dừng rồi khởi tạo lại; Manager/session state phụ thuộc cấu hình persistence và lifecycle.
- **Tomcat process restart:** toàn bộ JVM và mọi Context trên instance dừng; session memory biến mất trừ khi được persist/replicate/store bên ngoài.
- **Pod/container replacement:** filesystem ephemeral và local heap có thể bị xóa; volume và external store có vòng đời riêng.
- **Rolling deployment:** node cũ và node mới cùng tồn tại một thời gian; LB cần drain/route đúng và session format phải tương thích.
- **Scale down:** một hoặc nhiều node rời cluster; affinity tới node bị rút phải được xử lý.

Khi người dùng nói “mất session sau deploy”, cần xác định chính xác thao tác là WAR hot redeploy, Context reload, service restart, image replacement, Pod eviction hay rolling update.

## 33. Session persistence khi Tomcat restart

Tomcat Manager có thể hỗ trợ lưu/khôi phục session qua cơ chế persistence trong một số tình huống shutdown/restart bình thường, tùy Manager, `pathname`, Store và phiên bản.

Một cấu hình minh họa có thể vô hiệu hóa persistence của StandardManager bằng pathname rỗng:

~~~xml
<Manager pathname="" />
~~~

Đây chỉ là ví dụ về một lựa chọn; **không áp dụng chỉ để “sửa lỗi session”**. Nếu cần phục hồi session sau restart, phải kiểm tra Manager thực tế, path, quyền file, serialization, shutdown lifecycle và logs.

Các giới hạn:

- SIGKILL/OOMKill/crash không bảo đảm chạy cơ chế unload/save.
- Local session file không được node khác tự động đọc.
- Class version thay đổi có thể làm deserialize fail.
- Session data có thể chứa PII/credential và phải bảo vệ file.
- File `SESSIONS.ser` có thể không nằm ở path đang kiểm tra nếu BASE/Context khác.
- Rolling deploy có thể không tương thích khi nhiều app versions cùng đọc/ghi session.

**Persistence qua graceful restart không đồng nghĩa HA failover** và không thay thế database/object storage.

## 34. Redeploy WAR và Context path có thể làm session mất

Các thay đổi sau thường ảnh hưởng session:

- Đổi tên WAR khiến Context path đổi.
- Thay `Context` descriptor hoặc `sessionCookiePath`.
- Đổi cookie name/domain/SameSite/Secure/expiry.
- Thay class trong session attributes.
- Thay session Manager hoặc serialization strategy.
- Redeploy khiến Manager invalidate hoặc không restore state.
- Hai WAR versions chạy cùng lúc nhưng dùng session namespace/cookie path khác nhau.

Hãy kiểm tra trước và sau deploy:

1. Context path và cookie path.
2. Cookie name, domain, Secure, SameSite, expiry.
3. Manager class và persistence/cluster settings.
4. Session timeout và code invalidation.
5. Artifact version và class compatibility.
6. Session store namespace/TTL nếu dùng external store.
7. LB affinity route và node drain policy.

Không thay cookie path/domain giữa một rollout mà không có kế hoạch chuyển tiếp. Browser có thể giữ cookie cũ song song cookie mới nếu name/path khác nhau.

## 35. Rolling deployment: drain trước khi rút node

~~~mermaid
sequenceDiagram
    participant LB as Load balancer
    participant A as Old Tomcat A
    participant B as New Tomcat B
    participant U as User browser

    U->>LB: Request with existing session cookie
    LB->>A: Route by existing affinity
    A-->>U: Response
    Note over LB,A: Begin draining A
    LB->>LB: Stop assigning new sessions to A
    LB->>A: Allow in-flight requests within deadline
    LB->>B: New users route to B
    Note over A,B: Existing session migration/store policy applies
    LB->>A: Remove A after drain window
~~~

Sơ đồ chỉ mô tả nguyên tắc. LB có thể không “di chuyển” session cũ khi drain; nó có thể giữ affinity tới A cho tới khi A bị remove, rồi user cần replication/external store hoặc login lại.

Một rollout an toàn:

- Đặt node ở trạng thái drain/no-new-sessions nếu LB hỗ trợ.
- Chờ in-flight requests kết thúc trong deadline.
- Không giết node khi đang ghi session/business state quan trọng.
- Xác minh replica/store đã nhận state cần thiết.
- Rút node sau readiness/affinity policy.
- Có rollback path tương thích với cookie/session schema.
- Quan sát login failures, session misses và request errors trong toàn rollout.

## 36. Blue-green deployment và session compatibility

Blue-green có hai environment/cluster song song:

~~~text
             Load balancer
              /        \
             v          v
        Blue cluster   Green cluster
        app version N  app version N+1
        session schema ? session schema ?
~~~

Nếu cả hai cluster dùng chung session store, phải bảo đảm **hai versions có thể đọc/ghi cùng schema trong thời gian overlap**. Nếu mỗi cluster có store riêng, switch traffic có thể khiến toàn bộ user cần login lại.

Các chính sách có thể chọn:

- **Session continuity:** schema tương thích và cùng store; cần migration/backward compatibility.
- **Controlled re-authentication:** chấp nhận user login lại, thông báo và đo tác động.
- **Versioned session namespace:** tách state, có kế hoạch chuyển tiếp/expiry.
- **Stateless authentication:** token dùng được qua deploy, nhưng vẫn cần revocation/rotation.

Không switch toàn bộ traffic sang Green trước khi kiểm thử cookie, auth principal, logout, CSRF token và attributes cũ.

## 37. Spring Session với Redis: mô hình tích hợp

Một kiến trúc dùng external session store:

~~~text
Tomcat A / Spring application ----+
                                  |
Tomcat B / Spring application ----+---- Redis session store
                                  |
Tomcat C / Spring application ----+
~~~

Spring Session có thể tích hợp Servlet application với Redis hoặc JDBC thông qua module tương thích. Ví dụ dependency Maven:

~~~xml
<dependency>
    <groupId>org.springframework.session</groupId>
    <artifactId>spring-session-data-redis</artifactId>
</dependency>
~~~

Cần đúng version và configuration cho Spring Boot đang dùng. Externalized properties phải chỉ rõ Redis endpoint, TLS/authentication và namespace; secret không được commit vào source.

Kiểm tra:

- Spring Session được auto-configured/enabled thực sự.
- Session filter/repository được đăng ký.
- Cookie name/path/domain/Secure attributes đúng.
- Redis namespace không xung đột giữa apps/environments.
- TTL và max inactive interval phù hợp.
- Serializer tương thích giữa application versions.
- Redis ACL/TLS/secret rotation được bảo vệ.
- Metrics cho latency, errors, memory, evictions và failover.
- Store backup/recovery và availability phù hợp.

**Chỉ thêm dependency Redis không tự chuyển HttpSession sang Redis** nếu auto-configuration bị tắt, filter không đăng ký hoặc cấu hình repository sai.

## 38. TTL của session store và timeout của ứng dụng

Có thể tồn tại nhiều timeout:

- Servlet `session-timeout` hoặc `HttpSession.setMaxInactiveInterval`.
- Spring Session max inactive interval.
- Redis key TTL.
- LB affinity cookie timeout.
- Browser cookie expiry/Max-Age.
- Authentication token expiry/idle timeout.
- Absolute session lifetime theo security policy.

Ví dụ browser cookie còn hạn 8 giờ nhưng Redis key hết hạn sau 30 phút không hoạt động. Request sau 40 phút vẫn gửi cookie hợp lệ, nhưng store không còn session.

Ngược lại, store TTL quá dài có thể giữ session nhạy cảm lâu hơn policy. Cần phân biệt idle timeout và absolute lifetime, có cleanup/revocation rõ ràng.

Khi debug, ghi **last access, expiry reason, store TTL và cookie expiry** (đã redacted) thay vì chỉ nói “cookie vẫn còn”.

## 39. Concurrent requests có thể làm session state bị ghi đè

Một người dùng có thể phát nhiều requests cùng lúc từ nhiều tabs hoặc AJAX calls. Nếu chúng cùng sửa một session attribute:

~~~text
Request A reads cart version 5
Request B reads cart version 5
Request A adds item X and writes version 6
Request B adds item Y and writes version 6
Final state may miss X or Y
~~~

Replication có thể hoạt động đúng nhưng ứng dụng vẫn mất update do race condition trong object mutable. External store cũng không tự giải quyết nếu code dùng read-modify-write không atomic.

Giải pháp:

- Giảm dữ liệu mutable trong session.
- Dùng immutable DTO hoặc update semantics rõ.
- Persist cart/business state trong database với transaction/versioning.
- Dùng optimistic locking hoặc atomic operation khi cần.
- Đảm bảo request retries/idempotency không nhân đôi side effects.
- Không giả định Servlet container serialize mọi request của một session thành một hàng đợi duy nhất.

Đây là **mất attribute/update**, không giống session ID lookup failure.

## 40. Session ID security và fixation protection

Session ID là bí mật xác thực tạm thời. Khi bị lộ, kẻ khác có thể thử chiếm session cho đến khi ID hết hạn hoặc bị revoke.

Bảo vệ:

- Dùng cookie `HttpOnly` và `Secure` khi chạy HTTPS.
- `SameSite` phù hợp với luồng login/SSO/CSRF.
- Đổi session ID sau authentication/privilege change theo framework policy.
- Không log hoặc expose `JSESSIONID` trong metrics labels, traces hay support tickets.
- Giới hạn session lifetime và revoke khi logout/password compromise.
- Không chấp nhận session ID do client tùy ý chọn mà không có kiểm soát.
- Bảo vệ store/replication channel bằng network segmentation và auth/TLS theo khả năng.
- Hạn chế quyền truy cập heap dumps, Redis keys và persistent session files.

Không tắt session fixation protection để khắc phục route suffix đổi sau login. Hãy cấu hình LB nhận cookie mới hoặc dùng external store/strategy phù hợp.

## 41. Logging và metrics phục vụ session troubleshooting

Các event nên quan sát:

| Event/metric | Điều muốn biết |
|---|---|
| Session created/destroyed/expired count | Có tạo session mới hoặc expire bất thường? |
| Active sessions theo Context/node | Phân bố session có lệch? |
| Login success/failure/logout | Mất session có trùng auth events? |
| Cookie present/missing (boolean) | Browser có gửi session cookie không? |
| Node identity/route | Request tới backend nào? |
| Manager replication/member events | Cluster có trao đổi state không? |
| Serialization exceptions | Attribute có serialize/deserialize được? |
| External store lookup latency/errors | Store có chậm hoặc lỗi? |
| Session TTL/expiry reason | Timeout hay store eviction? |
| Deployment/restart events | Có trùng thời điểm mất session? |

Log nên dùng request correlation ID, app version, node ID và event name. **Không ghi raw session ID, cookie header, Redis session payload hoặc principal nhạy cảm.** Nếu cần đối chiếu session trong lab, dùng HMAC/hash ngắn với secret test riêng, retention ngắn và quyền hạn chế.

Metrics labels không nên chứa session IDs vì cardinality rất cao và làm lộ định danh phiên.
## 42. Ma trận troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân khả dĩ | Bằng chứng cần thu |
|---|---|---|
| Cookie không xuất hiện trong request | Domain/Path/Secure/SameSite/expiry | Request/response headers đã redacted |
| Cookie có nhưng node khác báo session mới | Local Manager và LB không sticky | Backend node ID, session presence theo node |
| Sticky hoạt động nhưng node chết là mất login | Session chỉ nằm trong memory node | Failover test, replication/store state |
| Route suffix trỏ node cũ | `jvmRoute` và LB backend mapping lệch | Cookie route, LB route table, node inventory |
| Chỉ mất sau login | Session ID rotation, cookie mới không được chấp nhận | Set-Cookie sau auth, security logs |
| Chỉ mất khi đổi HTTPS | Secure cookie hoặc forwarded scheme | TLS termination, request scheme, cookie flags |
| Chỉ mất sau đổi Context path | Cookie Path/Context mapping | WAR name, Context descriptor, cookie Path |
| Một số attributes mất trên node khác | Serialization/mutation/replication | Serialization warnings, attribute type/version |
| Session mất sau redeploy | Context reload, Manager persistence, app invalidation | Deployment logs, Manager lifecycle events |
| Session mất sau Pod replacement | Local heap/ephemeral storage | Pod lifecycle, session store/volume design |
| Session store trả timeout | Redis/DB/network/pool saturation | Store latency, pool wait, error counters |
| Login mất sau Redis eviction | TTL/memory policy/namespace collision | Key TTL, eviction metrics, namespace |
| Lỗi deserialize sau rolling update | Class version incompatibility | App versions, class names, serialization errors |
| Session còn nhưng cart update mất | Concurrent read-modify-write race | Request traces, version/locking behavior |
| Session timeout quá sớm | Inactive interval/cookie/store TTL lệch | Effective timeout và last access |
| User logout hàng loạt | Shared store/cluster failure hoặc key namespace đổi | Store health, deployment/config timeline |

Không kết luận “replication lỗi” chỉ vì session mất. Trước hết phải chứng minh browser gửi cookie, request đến node nào, Manager/store có tìm thấy ID hay không và session đã bị invalidate/expire khi nào.

## 43. Runbook điều tra một người dùng bị mất session

**Phạm vi:** một tài khoản test trong staging, không sử dụng session ID production.

1. Ghi timestamp và request correlation ID lúc user login.
2. Xác minh response login có `Set-Cookie` hay không; ghi cookie attributes, không ghi giá trị.
3. Xác minh request kế tiếp có gửi cookie cùng tên/path/domain.
4. Ghi node/backend ID của request login và request đầu tiên bị lỗi.
5. So sánh session count/lookup outcome tại node A và node B.
6. Kiểm tra LB affinity cookie, route suffix, health/drain events.
7. Nếu dùng Tomcat Cluster, kiểm tra member view, replication events, receiver ports và serialization warnings.
8. Nếu dùng external store, kiểm tra lookup latency, TTL, eviction, auth errors và namespace.
9. Kiểm tra app code/logout flow/listeners có gọi `invalidate()` hoặc rotate ID không.
10. Đối chiếu session timeout, last access và deployment/restart events.
11. Phân loại root cause: cookie, routing, missing replica, store, expiry, invalidation, serialization hay concurrent update.
12. Đề xuất thay đổi nhỏ nhất và tạo test tái hiện trước khi triển khai.

Không log raw cookie/session ID để làm correlation. Dùng request ID và node ID; nếu lab cần đối chiếu phiên, dùng fingerprint được bảo vệ và chỉ giữ trong thời gian ngắn.

## 44. Bài thực hành staging: tái hiện sticky và failover

**Mục tiêu:** phân biệt affinity với session replication. Dùng hai Tomcat nodes và test application chỉ chứa dữ liệu giả.

### A. Baseline một node

1. Deploy app có endpoint tạo session và endpoint đọc session.
2. Khi tạo session, lưu một giá trị test như `cartVersion=1`.
3. Ghi node ID trong response header/log.
4. Gửi request đọc liên tiếp, xác nhận cùng node và state tồn tại.
5. Ghi cookie attributes, không lưu session ID thật vào báo cáo.

### B. Hai nodes không có affinity/replication

1. Deploy cùng app lên node A và B.
2. Đặt LB phân phối request để test có thể đi qua cả hai.
3. Tạo session trên A.
4. Ép request tiếp theo tới B bằng route test/LB policy được phê duyệt.
5. Quan sát B có session state hay không.
6. Ghi kết quả để chứng minh local memory không tự chia sẻ.

### C. Sticky session

1. Bật affinity trên LB theo cơ chế của môi trường staging.
2. Lặp login/request và xác nhận requests bình thường về cùng node.
3. Drain node A và quan sát LB behavior.
4. Đánh giá phiên còn hay mất khi A bị remove.
5. Không kết luận sticky session bảo vệ node failure nếu không có replication/store.

### D. Replication hoặc external store

1. Cấu hình Tomcat Cluster/Manager hoặc external session store trong staging.
2. Xác nhận cluster membership/store health trước khi tạo session.
3. Tạo và cập nhật session attribute.
4. Kiểm tra node B đọc được state theo replication/store semantics.
5. Kill/restart node A theo test plan và đo failover.
6. Kiểm tra state mới nhất có thể bị mất trong cửa sổ replication hay không.
7. Ghi serialization, network và store metrics.

## 45. Bài thực hành staging: deploy lại và kiểm tra tương thích

1. Deploy version N và tạo session test có các attributes đại diện.
2. Ghi cookie path/domain/flags, Context path, Manager/store và app version.
3. Deploy version N+1 theo đúng rollout strategy.
4. Gửi request với cookie cũ tới node N+1.
5. Kiểm tra app đọc session, auth principal, CSRF state và cart version.
6. Thử logout, login lại và session ID rotation.
7. Thử rollback về version N nếu được thiết kế hỗ trợ.
8. Đo session misses, serialization exceptions và auth failures.
9. Thay Context path/cookie path trong một test riêng để thấy tác động.
10. Chấp nhận controlled re-authentication nếu đó là policy đã thông báo và đo được; không gọi đó là replication bug.

**Không chạy redeploy/failover drills trên production nếu chưa có phê duyệt và phương án rollback.** Không dùng tài khoản thật, cookie thật hoặc dữ liệu nhạy cảm trong test.

## 46. Checklist xử lý và phòng ngừa session loss

- [ ] Đã phân biệt browser cookie với server-side HttpSession data.
- [ ] Xác minh request có gửi cookie, cookie name/Domain/Path/Secure/SameSite/expiry.
- [ ] Ghi node/backend ID cho request login và request bị mất phiên.
- [ ] Xác định LB có sticky affinity không và failover policy ra sao.
- [ ] Nếu dùng `jvmRoute`, route là duy nhất và khớp LB backend mapping.
- [ ] Không coi sticky sessions là replication hoặc HA session storage.
- [ ] Xác định Manager thật của mỗi Context: Standard, Persistent, Cluster hoặc external.
- [ ] Phân biệt local persistence qua graceful restart với state sharing giữa nodes.
- [ ] Nếu dùng Tomcat Cluster, kiểm tra membership, receiver/sender network, Manager, listeners/valves và đúng version.
- [ ] Ứng dụng được đánh dấu distributable khi cần và session attributes tương thích serialization.
- [ ] Không lưu JDBC connection, request, thread pool, socket hoặc object gắn classloader vào session.
- [ ] Attribute mutation được container/replication nhận biết; tránh lost updates từ concurrent requests.
- [ ] Xác định replication timing và phần state có thể mất khi node chết.
- [ ] Nếu dùng external store, kiểm tra integration thật sự được bật, namespace, TTL, serializer, auth/TLS và availability.
- [ ] Có timeout/retry/circuit behavior phù hợp khi session store unavailable; không fallback local âm thầm.
- [ ] Session cookie/path/Context path ổn định qua deploy hoặc có migration plan.
- [ ] Login/session fixation protection được giữ; LB chấp nhận cookie ID/route mới.
- [ ] Rolling deployment drain node cũ và kiểm thử old/new session schema compatibility.
- [ ] Có policy rõ: giữ session, migrate hay yêu cầu login lại sau deploy.
- [ ] Có logs/metrics cho create/expire/invalidate/replication/store failures, không log raw session IDs.
- [ ] Có staging tests cho cross-node request, node failure, redeploy, rollback và cookie changes.
- [ ] Business data quan trọng nằm trong database/durable store, không chỉ trong HttpSession.
- [ ] Session TTL, absolute lifetime, revocation và cleanup đáp ứng security policy.

**Kết luận:** Session mất sau cân bằng tải thường xảy ra khi **cookie chỉ mang session ID nhưng node nhận request không có state tương ứng**; session mất sau deploy thường liên quan tới Context/Manager lifecycle, persistence, cookie scope hoặc class compatibility. Sticky sessions giữ request ở cùng node trong điều kiện bình thường nhưng không tự bảo vệ khi node chết. Tomcat Cluster replication có thể hỗ trợ failover nếu membership, Manager, network và serializable attributes được cấu hình đúng; external session store chia sẻ state giữa nodes nhưng trở thành dependency cần vận hành. Muốn chẩn đoán chính xác, hãy lần theo cookie → LB route → Tomcat node → Manager/store → session lifecycle, kiểm thử cả failover lẫn redeploy trong staging và đặt business state bền vững ngoài HttpSession.









