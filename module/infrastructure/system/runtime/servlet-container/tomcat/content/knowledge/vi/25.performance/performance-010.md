# Ảnh hưởng của session, JSP và quét thư viện

Một Apache Tomcat khởi động chậm, request đầu tiên có độ trễ cao hoặc JVM tăng heap sau vài giờ chưa chắc đang thiếu `maxThreads` hay cần đổi Garbage Collector. Ba thành phần thường ít được đo riêng là **HTTP session**, **JSP/Jasper** và **quá trình quét JAR/classpath**. Mỗi thành phần gây chi phí khác nhau: session giữ object trong bộ nhớ và có thể phải expire/persist/replicate; JSP có thể cần chuyển mã nguồn thành Servlet, biên dịch và nạp class; JAR scanning phải đọc metadata từ các thư viện để tìm các thành phần Servlet pluggability hoặc JSP tag library. Khi chúng kết hợp, một WAR lớn với nhiều JAR, trang JSP chưa biên dịch và hàng chục nghìn session có thể có thời gian deploy dài, cold-request latency cao, GC thường xuyên và cả vấn đề failover.

Bài học thuộc chương **Hiệu năng** của module Apache Tomcat, servlet container phục vụ ứng dụng web Java. Chúng ta sẽ phân tích từng cơ chế, nhận diện số liệu trước/sau khi tối ưu, thực hành cấu hình có giới hạn trên Tomcat 11, thiết kế kiểm thử tương đương production và chuẩn bị runbook xử lý sự cố. Các ví dụ dùng Jakarta Servlet/Jakarta Pages và Java 17+; với Tomcat 9 dùng `javax.*` hoặc bản Jasper/GC khác, phải kiểm tra tài liệu đúng phiên bản.

**Nguyên tắc xuyên suốt:** tối ưu hóa không đồng nghĩa với vô hiệu hóa các tính năng bảo đảm đúng chức năng. Session timeout quá ngắn có thể làm mất trạng thái đăng nhập; bỏ quét một JAR có thể làm mất ServletContainerInitializer, TLD hoặc `web-fragment.xml`; cấu hình JSP chỉ phù hợp cho WAR bất biến có thể sai với ứng dụng sinh JSP động. Đo và xác minh chức năng trước, thay đổi có kiểm soát sau.

## 1. Hiệu năng có nhiều giai đoạn, cần đo đúng giai đoạn

Tách ít nhất bốn thời điểm:

| Giai đoạn | Cơ chế chi phối có thể gặp | Chỉ số quan sát |
|---|---|---|
| **Startup/deploy** | Quét JAR, web fragments, ServletContainerInitializer, Spring startup, TLD scan, đăng ký Servlet/Filter | Deploy duration, CPU/I/O, số JAR được quét, log Catalina |
| **Request đầu tiên (cold)** | JSP translation/compilation, class loading, lazy initialization, JIT, cache warm-up | First-hit TTFB, compilation log, work directory, heap/CPU |
| **Steady-state** | Session lookup/update, JSP render, tag/EL, allocation/GC, dependency latency | RPS, p95/p99 latency, allocations, active sessions, busy threads |
| **Restart/redeploy/failover** | Session persistence/replication, classloader teardown, reload JSP, JAR re-scan | Reload duration, session survival, replication bytes, GC/Metaspace |

~~~mermaid
flowchart TD
    A["Tomcat start / deploy WAR"] --> B["Webapp classloader + JarScanner"]
    B --> C["web.xml / fragments / SCIs / TLD metadata"]
    C --> D["Context ready"]
    D --> E["HTTP request đầu tiên đến JSP"]
    E --> F["Jasper translate + compile JSP nếu cần"]
    F --> G["JSP Servlet service"]
    G --> H["Session lookup/create/update"]
    H --> I["Response tới client"]
    H --> J["Heap + expire/persist/replicate nếu cấu hình"]
    D --> K["Các request thông thường"]
    K --> G
~~~

Đây là đường đi khái quát, không phải trace bắt buộc của mọi request. Session có thể được truy cập **trước** JSP qua authentication Filter, framework hoặc Servlet; JSP đã precompile có thể không cần biên dịch khi request đến; tag library discovery cũng có thể phát sinh trong lifecycle của Jasper. Sơ đồ giúp tách nơi chi phí có thể xuất hiện, không khẳng định thứ tự cứng của mọi ứng dụng.

### Phân biệt wall-clock và CPU

- Startup mất 20 giây với CPU thấp có thể đang chờ disk/network/DB, không nhất thiết do JarScanner.
- JSP đầu tiên mất 500 ms có thể do compile, nhưng cũng có thể là SQL cache miss hoặc JIT warm-up.
- Heap cao nhưng latency ổn định có thể là cache hợp lệ; heap sau GC tăng liên tục cùng session count mới đáng nghi hơn.
- Lỗi 500 sau khi bật skip JAR không phải là “đã tăng hiệu năng”, mà là regression correctness.

Mọi thí nghiệm cần cố định WAR checksum, JDK, Tomcat version, JVM flags, CPU/memory limit, số session, dữ liệu và trạng thái cold/warm. So sánh hai node với cấu hình khác nhau mà không ghi các biến này dễ tạo kết luận sai.

## 2. HttpSession lưu gì và vì sao nó ảnh hưởng heap?

`jakarta.servlet.http.HttpSession` đại diện cho trạng thái gắn với nhiều HTTP requests của cùng một client. Session thường chứa user ID, giỏ hàng nhỏ, CSRF/auth state, wizard progress hoặc thông tin tạm. Với Tomcat `StandardManager`, các session đang hoạt động được quản lý trong bộ nhớ của JVM. Chi phí không chỉ là một session ID:

~~~text
StandardManager / session registry
  |
  +-- Session object + metadata (id, timestamps, status...)
  |     |
  |     +-- Attribute map
  |           +-- userId: String
  |           +-- cart: CartDto
  |           +-- preferences: Map
  |           +-- nested collections, strings, byte arrays...
  |
  +-- Runtime mechanisms: expiration, listeners, optional persistence
  +-- Optional cluster replication / external store integration
~~~

Nhiều session cùng trỏ đến các objects lớn có thể giữ cả một object graph sống qua GC. Một attribute nhỏ chứa reference tới Hibernate entity, danh sách lịch sử dài, file upload hoặc report byte array có thể làm retained heap lớn hơn rất nhiều so với kích thước object gốc.

**Cookie session chỉ mang session identifier** (thường tên `JSESSIONID`), không chứa toàn bộ Java object attributes. Vì vậy, “mỗi request gửi lại toàn bộ giỏ hàng qua cookie” là mô tả sai của session server-side thông thường. Overhead của mỗi request phụ thuộc lookup/locking/filter logic, trong khi chi phí lớn của session thường là **retention + expiration + persistence/replication nếu bật**.

### Session không đồng nghĩa với connection

HTTP/1.1 keep-alive hay HTTP/2 connection có thể có nhiều request, và các request của cùng một session có thể tới từ nhiều kết nối. Ngược lại, một request không cần session có thể phục vụ hoàn toàn stateless. Không suy số session bằng số socket đang mở hay số thread đang bận.

### Dấu hiệu session là nguyên nhân

- `activeSessions` tăng cùng retained heap/Old Gen và GC pressure.
- Sau đợt login lớn, heap sau GC không trở về baseline như khi không tạo session.
- Redeploy hoặc restart tốn nhiều thời gian hơn khi có nhiều session cần persist/restore.
- Trong cluster, p99 latency tăng cùng lượng bytes serialize/replicate.
- Session expiry callbacks hoặc thao tác xóa dữ liệu lớn tạo CPU/GC spike theo chu kỳ.

Một session active count cao không tự chứng minh memory leak. Người dùng hợp lệ có thể duy trì phiên lâu; cần xét số người dùng thực, TTL, session size và traffic.

## 3. Ước lượng session footprint và ngân sách bộ nhớ

Để hình dung, có thể dùng:

\[
\text{Session retained heap (xấp xỉ)}
\approx \text{activeSessions} \times \text{average retained bytes/session}
\]

Với 20.000 session, trung bình **16 KiB retained heap/session**, phần dữ liệu được giữ sẽ xấp xỉ:

\[
20{,}000 \times 16\,\text{KiB} = 312.5\,\text{MiB}
\]

Nếu 20.000 session lại giữ **64 KiB/session**, kết quả khoảng **1.22 GiB**, chưa tính phần chung/độ lệch và áp lực GC. Đây chỉ là bài toán số học, không phải giá trị mặc định của Tomcat. `retained bytes/session` cần được **đo** qua heap dump/MAT, allocation profiling hoặc thí nghiệm tải; cộng kích thước các file JSON không phản ánh chính xác object graph trong heap.

| Yếu tố | Tác động có thể có | Cách kiểm chứng |
|---|---|---|
| Số session active | Tăng session objects và tổng attributes | Manager JMX, dashboard login/logout |
| Attribute map lớn | Giữ nhiều DTO/collections | Heap dump, retained paths |
| TTL dài | Session không hoạt động còn tồn tại lâu | `session-timeout`, expiration metrics |
| Session tạo không chủ ý | Client ẩn danh cũng chiếm bộ nhớ | Audit `getSession()`/Filter/JSP defaults |
| Replication | Thêm serialization, network, bản copy trên node khác | Cluster metrics, packet/CPU, failover |
| Persistence | Ghi/đọc disk/DB và yêu cầu Serializable | Restart tests, Store latency |
| Session listeners | Tốn CPU/I/O khi create/destroy/change | JFR, thread stacks, logs có sampling |

### Headroom quan trọng hơn tính toán chỉ với `-Xmx`

Nếu JVM giới hạn heap 4 GiB, không nên quyết định “dành 3 GiB cho session” chỉ vì phép nhân trên. JVM còn cần object request/response, JSON/XML buffers, JSP render, caches, class metadata trong non-heap, thread stacks và direct buffers. Dùng load test đo **heap sau GC, process RSS và độ trễ** tại số session dự kiến ở cả steady-state và peak.

Nếu một cluster dùng `DeltaManager` all-to-all, mỗi node có thể giữ bản replica của các sessions của node khác; số node tăng làm tăng tổng bản sao và memory/network footprint. Không dùng công thức `activeSessionsLocal × size` mà quên session replicas khi tính capacity.

## 4. Tránh tạo session ngoài ý muốn

Servlet API phân biệt:

~~~java
// Trả về session hiện có hoặc null, không tạo session mới.
HttpSession existing = request.getSession(false);

// Tạo mới nếu chưa có session: chỉ gọi khi nghiệp vụ thực sự cần.
HttpSession session = request.getSession(true);
~~~

Trong endpoint public/stateless như ảnh, catalog, health hay status API, dùng `getSession(false)` nếu chỉ muốn đọc trạng thái **đã có**; đừng gọi `getSession()` mặc định ở mọi request “cho tiện”. Những framework/security Filter cũng có thể tạo session khi giữ thông tin authentication hoặc request cache, vì vậy cần kiểm tra cả filter chain, không chỉ Controller.

### Mẫu servlet không tạo session mới

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import java.io.IOException;

@WebServlet("/catalog")
public class CatalogServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        HttpSession session = request.getSession(false);
        boolean signedIn =
                session != null && session.getAttribute("userId") != null;

        response.setContentType("text/plain; charset=UTF-8");
        response.getWriter().println(
                signedIn ? "Returning customer" : "Guest");
    }
}
~~~

**Mục tiêu:** endpoint chỉ đọc session nếu đã tồn tại; không phát cookie session mới cho visitor ẩn danh. Cần test qua proxy/cache, kiểm tra có thành phần khác gọi `getSession(true)` trước Servlet hay không.

### JSP mặc định có thể dùng session

Theo Jakarta Pages/JSP, trang JSP mặc định có `session="true"`. Nếu một trang hoàn toàn không cần session, có thể khai báo:

~~~jsp
<%@ page contentType="text/html; charset=UTF-8" session="false" %>
<!doctype html>
<html><body><h1>Public catalog</h1></body></html>
~~~

Tùy JSP runtime và các tag/framework được dùng, khai báo `session="false"` làm implicit variable `session` không khả dụng trong JSP đó. **Không áp dụng đại trà** cho trang đang dùng session scope, login, CSRF hoặc custom tags cần session. Để xác nhận không còn tạo session, đo `Set-Cookie: JSESSIONID`, session creation rate và behavior sau login/logout.

### Ngữ nghĩa thay đổi là rủi ro bảo mật

Việc thay stateful authentication bằng stateless không chỉ là tối ưu bộ nhớ: phải thiết kế token lifetime, revocation, CSRF, session fixation, cookie SameSite/Secure/HttpOnly, logout và quyền truy cập. Không đổi `SessionCreationPolicy` của Spring Security hoặc loại session state nếu chưa kiểm thử toàn bộ flow.

## 5. Quản lý TTL và maxActiveSessions

Trong `WEB-INF/web.xml` của ứng dụng, session timeout thông thường được cấu hình bằng **phút**:

~~~xml
<session-config>
    <session-timeout>20</session-timeout>
</session-config>
~~~

Hoặc trong Servlet:

~~~java
HttpSession session = request.getSession();
session.setMaxInactiveInterval(20 * 60); // seconds
~~~

Hai đơn vị khác nhau: `web.xml session-timeout` dùng phút, `setMaxInactiveInterval` dùng giây. Timeout ảnh hưởng đến việc session được xem là idle/expired; **không bảo đảm chính xác đúng giây đó heap lập tức giảm** vì việc kiểm tra expiry, listeners và GC diễn ra theo lifecycle riêng.

Tomcat cho phép cấu hình `Manager` bên trong `Context`. Ví dụ đặt giới hạn số session active cho một ứng dụng:

~~~xml
<Context>
    <Manager className="org.apache.catalina.session.StandardManager"
             maxActiveSessions="15000" />
</Context>
~~~

Đây là fragment Context cho môi trường thử nghiệm, không phải file `server.xml` hoàn chỉnh. Theo tài liệu Tomcat 11:

- `maxActiveSessions=-1` là mặc định, nghĩa là **không có giới hạn theo tham số này**.
- Khi chạm giới hạn, yêu cầu tạo session mới có thể thất bại với `IllegalStateException`. Nó không phải queue hay rate limit tự động bảo toàn trải nghiệm.
- `StandardManager` theo cấu hình mặc định có thể giữ sessions active trong memory; thuộc tính `pathname` dùng để bật persistence qua restart khi được cấu hình (mặc định `null` trên bản tài liệu được kiểm tra).
- Mỗi Context có Manager riêng. Đặt giới hạn 15.000 tại một Context không tự giới hạn số session trên mọi WAR của JVM.

Vì thất bại tạo session có thể gây lỗi login, việc giới hạn phải đi kèm capacity test, status/error handling và alert. Không dùng `maxActiveSessions` như biện pháp chữa cháy duy nhất khi một endpoint đang tạo session ngoài ý muốn.

### Chú ý session expiry listeners

`HttpSessionListener.sessionDestroyed` có thể chạy logic cleanup. Nếu listener thực hiện SQL/network blocking hoặc xử lý một Map lớn đồng bộ, expiry batch có thể làm tăng latency. Nên giới hạn công việc trực tiếp, quản lý timeout của external calls và kiểm thử với số lượng session hết hạn đồng thời. Tối ưu listener phải giữ tính đúng đắn của nghiệp vụ/logout và cleanup, không chỉ đo CPU.

## 6. Session persistence và replication: hiệu năng đổi lấy độ sẵn sàng

Các mô hình thường gặp:

| Mô hình | Nơi giữ state | Lợi ích | Chi phí/rủi ro |
|---|---|---|---|
| In-memory session, không replicate | Một JVM | Đơn giản, ít serialization/network | Node hỏng thì session mất hoặc user cần login lại |
| Sticky sessions ở load balancer | State vẫn ở một node | Ít phân phối state khi node khỏe | Sticky không tự cứu state khi node chết |
| Tomcat `DeltaManager` | Replica ở mọi node cluster | Failover state giữa các node | Network/copy/serialization tăng theo cluster |
| Tomcat `BackupManager` | Primary + một backup node | Giảm số replica so với all-to-all | Vẫn cần replication/consistency/failover testing |
| `PersistentManager` + Store | Swap/backup state vào disk/DB store | Có thể giảm memory theo policy, giúp persistence | Disk/DB latency, serialization, I/O, store availability |
| External session store do framework quản lý | Redis/DB hoặc dịch vụ khác | Scale/failover theo kiến trúc framework | Round-trip/network/serialization, TTL và cache consistency |

**Các lựa chọn này không tự bật chỉ vì Tomcat chạy nhiều node.** Cấu hình cluster, `<distributable/>`, SessionManager, Store, sticky routing và framework phải phối hợp; ví dụ session trong Spring Session/Redis cần theo contract của framework. Không cấu hình đồng thời hai hệ session manager chồng lấn mà chưa hiểu ownership.

### DeltaManager và BackupManager

Theo tài liệu Tomcat 11, `DeltaManager` sao chép dữ liệu session tới **mọi node** và phù hợp nhất với cluster nhỏ, đồng nhất; tài liệu clustering gợi ý xem lại lựa chọn nếu cluster trên khoảng bốn node. `BackupManager` chỉ sao chép tới **một backup node** và có thể hữu ích khi cluster lớn hơn. Cả hai đều có chi phí serialize và lưu/di chuyển dữ liệu.

Replication có thể async hoặc sync tùy `channelSendOptions` và cấu hình. **Sync** làm request chờ thêm cho replication/ack theo policy, có thể tăng tail latency; **async** giảm chờ trên request path nhưng có cửa sổ mất dữ liệu nếu node lỗi trước khi replica được cập nhật. Không đánh giá một mô hình chỉ dựa trên RPS mà bỏ qua failover correctness.

### Đừng sửa mutable attribute lén bên trong session

Một framework replication có thể quyết định “session đã thay đổi” dựa trên `setAttribute`/`removeAttribute` hoặc dirty tracking của Manager/Valve. Mã như:

~~~java
// Dễ bỏ sót dirty tracking tùy implementation/replication policy.
Cart cart = (Cart) session.getAttribute("cart");
cart.addItem(item); // Thay đổi object bên trong mà không setAttribute lại.
~~~

cần được kiểm thử với SessionManager cụ thể. Có thể dùng immutable value rồi `setAttribute("cart", newCart)` hoặc cơ chế được framework hướng dẫn; đồng thời cân nhắc race giữa các request cùng session. **Không khẳng định mọi Tomcat Manager đều phát hiện mọi mutation của nested object như nhau**.

### Serializable và serialization cost

Trong các mô hình cần session persistence/replication, các attributes hợp lệ thường phải `Serializable` và dependency graph phải tương thích với serialization. Đừng lưu `Connection`, `EntityManager`, thread, socket, stream hoặc Hibernate session sống vào HttpSession.

Ngay cả object serialize được vẫn có thể gây:

- Payload lớn, CPU marshal/unmarshal cao, GC churn.
- Version incompatibility sau rolling deployment khác WAR version.
- Deserialization risk nếu trust boundary của store/replication không được bảo vệ.
- Session data inconsistency nếu mutable objects bị sửa concurrent.

Nếu dùng cluster, phải bảo vệ mạng replication, tài khoản và store; không để serialized session chứa secret vượt mức cần thiết hoặc truy cập được từ node không tin cậy.

## 7. Metrics và phương pháp tìm chi phí của session

Tomcat Manager/Context có các MBeans/metrics tùy Manager implementation và exporter. Những tín hiệu nên thu gồm:

| Metric/đặc điểm | Câu hỏi |
|---|---|
| `activeSessions` | Có bao nhiêu session còn sống tại thời điểm đo? |
| `sessionCounter` / `expiredSessions` | Tốc độ tạo và hủy/expire có bất thường? |
| `rejectedSessions` | Có bị chặn bởi `maxActiveSessions`? |
| Heap-after-GC, Old Gen, allocation rate | Session giữ object lâu hay tạo nhiều object tạm? |
| Login/logout success/error | Người dùng có bị mất phiên, đăng nhập lại bất thường? |
| Session creation per endpoint (instrumented) | Endpoint công khai nào đang tạo session? |
| Session serialization/persistence latency | Có gây tail latency/restart chậm? |
| Cluster replication bytes/events/queue | State đồng bộ tốn bao nhiêu network/CPU? |
| App request p95/p99, RPS, GC pauses | Chi phí session có tác động người dùng không? |

Không phải mọi metric trên có sẵn cùng tên. `Manager` MBean name phụ thuộc Context/Host và Manager; chi phí serialization tùy cluster/store cần instrumentation bổ sung. Khi export Prometheus, tránh label theo `JSESSIONID`, user ID hoặc request ID: cardinality rất cao và vi phạm quyền riêng tư.

### Bài toán xác minh bằng A/B trên staging

1. Chạy workload **anonymous stateless** trong 15 phút, lưu heap/GC/latency baseline.
2. Chạy cùng traffic nhưng tạo session nhỏ, đo active count và retained heap.
3. Giữ session count như nhau, thay payload attributes từ nhỏ sang lớn có kiểm soát.
4. Sau đó bật persistence/replication theo topology thử nghiệm và đo bytes/latency.
5. Ngừng traffic, chờ đủ TTL/expiration window; kiểm tra session count/heap quay về baseline nào.
6. Chụp heap dump chỉ khi được phê duyệt; tìm retained objects thay vì ước lượng từ kích thước JSON.

Thay đổi từng yếu tố để biết chi phí đến từ **số session**, **giá trị attributes**, hay **cơ chế lưu/replicate**. Không tạo hàng trăm nghìn session trên production để “benchmark trực tiếp”.

## 8. JSP không phải HTML tĩnh: vòng đời của Jasper

Tomcat 11 dùng **Jasper 2** để thực thi Jakarta Pages 4.0. Một JSP được xử lý như một nguồn sinh Servlet: Jasper phân tích JSP/taglib, tạo Java source tương ứng, biên dịch thành class rồi container nạp và phục vụ request. Bởi vậy, một trang `index.jsp` đã nằm trong WAR **không chắc đã được biên dịch** khi ứng dụng vừa deploy.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant T as Tomcat / JspServlet
    participant J as Jasper / JDT Compiler
    participant W as work/ + WebappClassLoader

    B->>T: GET /shop/index.jsp (lần đầu)
    T->>J: Resolve JSP + tags + dependencies
    J->>W: Generate Java & compile class
    W-->>T: Compiled JSP Servlet available
    T-->>B: HTTP 200 response
    B->>T: GET /shop/index.jsp (lần sau)
    T->>W: Reuse compiled servlet nếu hợp lệ
    T-->>B: Response, không cần compile lại
~~~

Ở production, việc **biên dịch JSP theo yêu cầu** (lazy/first-hit compilation) tạo latency spike mà bài kiểm thử chỉ dùng warm requests có thể không phát hiện. Ngược lại, nếu precompile toàn bộ JSP trước khi deploy, chi phí chuyển về build pipeline, làm giảm first-hit latency nhưng có thêm chi phí build, artifact và phải khớp runtime Tomcat version.

### Những thành phần phát sinh chi phí

- Phân tích JSP syntax, directive và tag libraries.
- Resolve `taglib URI`, TLD metadata và tag files.
- Generate Java servlet source; dùng Eclipse JDT compiler biên dịch.
- Ghi Java/class vào `scratchdir`, mặc định dưới Context `work`.
- Nạp class mới vào WebappClassLoader, tăng Metaspace/class-loading cost.
- Thực thi lần đầu, JIT warm-up và lấy tài nguyên từ DB/cache nếu có.

Không phải mọi chi phí của request JSP đều là biên dịch. JSP có thể chứa JSTL iteration, EL property lookups, custom tag dùng reflection/DB, động tác tạo session và include nhiều tài nguyên. Sau khi trang đã được compile, **rendering** vẫn tiêu CPU, allocation, heap và đôi khi I/O.

## 9. Phân biệt cold JSP latency và steady-state render latency

Ví dụ giả định một WAR có 200 JSP:

| Đo | First hit sau deploy | Warm hit sau vài lần gọi |
|---|---:|---:|
| `/shop/catalog.jsp` TTFB | 480 ms | 22 ms |
| JSP compile | 330 ms | ~0 ms |
| DB/API dependency | 80 ms | 12 ms |
| Page render + overhead khác | 70 ms | 10 ms |

Các giá trị là **tình huống minh họa**, không phải benchmark chính thức. Nếu trang đầu tiên chậm 480 ms, không thể nói toàn bộ 480 ms là Jasper. Cần trace từng bước, xem work directory/log compile, thay dependency bằng stub hoặc precompile rồi so sánh trên cùng workload.

### Warm-up có lợi và có giới hạn

Trong quy trình deploy, có thể gọi trước một tập **URL an toàn** nhằm warm JSP/JIT/cache:

1. Chọn page không có side effect và không tiết lộ dữ liệu nhạy cảm.
2. Dùng identity hoặc fixture đúng để có thể render mọi branch cần thiết.
3. Gọi trên từng node trước khi cho node nhận production traffic.
4. Đo thời gian compile/TTFB và xác nhận output/version.
5. Không dùng URL làm thay đổi đơn hàng, thanh toán, tạo session hàng loạt hoặc truy cập admin chỉ để warm.

Warm-up giảm cold-start trải nghiệm của người dùng thật **nhưng không thay** precompilation hoặc sửa custom tag chậm. Nếu có nhiều template và dynamic JSP/tag files, không thể kỳ vọng gọi một trang sẽ compile mọi dependency.

### Một số dấu hiệu khác

- Chỉ request đầu tiên sau deploy/restart chậm, các request sau bình thường: nghi lazy compile, JIT hoặc cache cold.
- Mỗi request JSP đều chậm: nghi render, database, tag/EL hoặc development-time file modification checks.
- Sau khi đổi JSP file, request thỉnh thoảng chậm: nghi recompile/dynamic development mode.
- Request tới Servlet JSON nhanh, cùng business logic qua JSP chậm: đo riêng view rendering và tag execution.

## 10. Cấu hình Jasper cho production

Jasper được triển khai bởi servlet `org.apache.jasper.servlet.JspServlet`. Tomcat tarball cấu hình servlet này trong `$CATALINA_BASE/conf/web.xml`. Một web application cũng có thể có cấu hình/mappings đặc biệt; khi tối ưu phải xác định **JspServlet hiệu lực** trước, không thêm servlet/mapping trùng lặp.

Đoạn init-param minh họa cho `jsp` servlet đã tồn tại:

~~~xml
<!-- Thêm/chỉnh các init-param trên JspServlet đang được cấu hình.
     Đây không phải web.xml đầy đủ; không tạo hai servlet cùng mapping. -->
<servlet>
    <servlet-name>jsp</servlet-name>
    <servlet-class>org.apache.jasper.servlet.JspServlet</servlet-class>

    <init-param>
        <param-name>development</param-name>
        <param-value>false</param-value>
    </init-param>
    <init-param>
        <param-name>checkInterval</param-name>
        <param-value>0</param-value>
    </init-param>
    <init-param>
        <param-name>genStringAsCharArray</param-name>
        <param-value>true</param-value>
    </init-param>
    <init-param>
        <param-name>trimSpaces</param-name>
        <param-value>single</param-value>
    </init-param>
</servlet>
~~~

| Tham số | Ý nghĩa theo Jasper | Rủi ro khi đổi |
|---|---|---|
| `development=false` | Tắt các kiểm tra sửa đổi JSP trên mỗi lần truy cập theo development mode | Không phù hợp nếu đang sửa JSP động trên production |
| `modificationTestInterval` | Trong development mode, kiểm soát tần suất kiểm tra JSP/dependency đã đổi; mặc định 4 giây | Đặt quá cao làm thay đổi triển khai code phát hiện chậm |
| `checkInterval` | Khi `development=false` và giá trị >0, bật kiểm tra/recompile nền theo giây; mặc định 0 | Tốn I/O/background work và thay chính sách reload |
| `genStringAsCharArray=true` | Có thể tạo code JSP hiệu quả hơn trong một số template | Lợi ích tùy JSP; cần benchmark và so sánh output |
| `trimSpaces=single/extended` | Giảm whitespace trong template output | **Có thể thay đổi HTML/text semantics**, JS/CSS literal, preformatted content |
| `classdebuginfo` | Bao gồm thông tin debug trong class; mặc định true | Tắt ảnh hưởng khả năng debug stack |
| `keepgenerated` | Giữ Java source đã generate; mặc định true | Bỏ source làm khó debug compile |
| `maxLoadedJsps` / `jspIdleTimeout` | Giới hạn số JSP Servlet load hoặc thời gian idle trước unload | Có thể tăng reloading/cold hit nếu đặt quá thấp |
| `enablePooling` | Pooling tag handlers; mặc định true | Tắt có thể tăng allocation, cần chứng minh |

Tài liệu Jasper 2 khuyến nghị **precompile JSP là tối ưu chính**; khi không khả thi, mới cân nhắc các tham số production này. Không đặt toàn bộ tham số thành một “profile nhanh nhất” không kiểm thử: thay đổi whitespace và compile lifecycle có thể phá giao diện.

### Chọn development=false theo mô hình deploy

Trong môi trường WAR **bất biến** (JSP chỉ thay khi rebuild/redeploy), `development=false` thường hợp lý để tránh file timestamp checks trên request path. Khi có nhóm vận hành sửa file JSP trực tiếp trên filesystem lúc server chạy, chính cách triển khai đó đã làm mất tính lặp lại; cần đánh giá lại release workflow thay vì bật development mode vĩnh viễn.

Mặc định `development=true` trong cấu hình Jasper được tài liệu Tomcat mô tả là hướng tới development. Mức cấu hình hiệu lực có thể khác khi package hoặc tổ chức đã chỉnh `conf/web.xml`. Hãy xem bằng công cụ quản lý cấu hình được phê duyệt và test trên staging trước.

### TLD/tag handler pooling không đồng nghĩa với cache kết quả trang

Jasper hỗ trợ pooling Java tag handler objects. Pooling có thể giảm allocation cho custom tags nhưng không tự cache HTML cuối. Nếu tag handler truy vấn DB hoặc render tốn CPU, pooling object không giải quyết logic chậm. Muốn cache kết quả, phải thiết kế cache theo quyền truy cập, user/tenant, TTL và invalidation.

## 11. Precompile JSP trong build pipeline

Precompilation chuyển chi phí JSP translation/compile từ runtime sang **build time**, giúp tránh nhiều cold-hit spikes và phát hiện một số lỗi cú pháp trước release. Tomcat cung cấp Jasper JSPC/Ant tasks để hỗ trợ.

Quy trình khái quát:

~~~mermaid
flowchart LR
    A["JSP + taglibs + WEB-INF/lib"] --> B["Build: Jasper/JspC"]
    B --> C["Generated Java & compiled JSP servlet classes"]
    C --> D["Mappings hợp lệ trong web.xml / generated fragment"]
    D --> E["WAR artifact có version/hash"]
    E --> F["Deploy Tomcat cùng bản tương thích"]
    F --> G["Request đầu tiên dùng compiled servlet"]
~~~

Đoạn Ant minh họa ý tưởng gọi Jasper JSPC, dựa trên cấu trúc được tài liệu Tomcat giới thiệu:

~~~xml
<project name="jsp-precompile" default="jspc" basedir=".">
    <!-- Properties thường được truyền từ build pipeline. -->
    <property name="tomcat.home" value="/opt/tomcat-11"/>
    <property name="webapp.path" value="build/staged-webapp"/>

    <import file="${tomcat.home}/bin/catalina-tasks.xml"/>

    <target name="jspc">
        <jasper
            validateXml="false"
            uriroot="${webapp.path}"
            webXmlInclude="${webapp.path}/WEB-INF/generated_web.xml"
            outputDir="${webapp.path}/WEB-INF/src"/>
    </target>
</project>
~~~

**Đây là fragment mô tả bước JSPC, chưa phải pipeline build hoàn chỉnh.** Phải thêm compile generated Java thành class, đóng gói đúng `WEB-INF/classes`/`WEB-INF/lib`, quản lý generated JSP servlet mappings theo `web.xml` mà JSPC tạo, và xác minh ứng dụng hoàn chỉnh. Tài liệu Tomcat hướng dẫn cả cách merge generated mappings bằng `addWebXmlMappings` trong `jasper` task và cách compile. Không chỉ chạy JSPC rồi bỏ file `generated_web.xml` nằm không dùng trong WAR.

### Điều kiện và cạm bẫy khi precompile

- Dùng Jasper/JSPC tương thích **đúng Tomcat/Jakarta Pages version**; khi nâng Tomcat, rebuild JSP-generated classes.
- Đảm bảo toàn bộ taglib, JSTL, custom tags và dependencies có trong classpath build.
- Kiểm tra JSP include, tag files, EL và JSP property groups.
- Kiểm tra các JSP có thể được tạo động sau deploy; không thể precompile những file chưa tồn tại trong build.
- Nếu một số JSP chỉ truy cập sau login hoặc theo feature flag, cần smoke test cả các trang đó.
- Generated Servlet/class/mapping phải được đóng gói/đăng ký đúng; sai có thể gây 404/500 hoặc mất chức năng.
- Cần cân nhắc artifact size, build duration và số lượng generated classes/Metaspace.
- Không dùng precompile để bỏ qua kiểm tra XSS/escaping, authorization hoặc test output.

Precompile không loại bỏ **JSP runtime rendering cost**. Một template chứa vòng lặp 10.000 bản ghi hoặc tag chạy SQL vẫn sẽ chậm sau khi đã precompile.

## 12. Tối ưu rendering JSP sau khi đã compile

Sau compilation, mỗi request vẫn thực thi generated servlet. Một vài nhóm chi phí thường gặp:

| Anti-pattern | Chi phí | Hướng giải quyết |
|---|---|---|
| Gọi DB trong JSP hoặc custom tag | I/O nhiều lần, N+1 query | Đưa truy vấn về service/controller, batch/pagination |
| Duyệt collection lớn bằng JSTL | Allocation, StringBuilder/writer, response size | Phân trang, giới hạn record, stream đúng design |
| Expression Language lặp lại phép tính đắt | Reflection/property lookups và logic | Chuẩn bị view model sẵn; benchmark với profiler |
| Include nhiều fragment/tag lồng nhau | Rendering overhead và dependency graph | Đơn giản hóa template/hợp lý hóa component |
| JSP chứa Java scriptlets | Logic khó test/cache, side effect | Dịch logic sang service/controller |
| Ghi object lớn vào session trong JSP | Retained heap và replication overhead | Giữ key/ID nhỏ, dữ liệu ở store có TTL |
| Không kiểm soát output | HTML quá lớn làm network/TTFB chậm | Gzip phù hợp, trim whitespace có test, pagination |
| Không tách page cache theo user/role | Rủi ro lộ dữ liệu | Cache theo authorization context hoặc không cache |

### Dynamic include và compile-time include

~~~jsp
<%@ include file="/WEB-INF/jsp/header.jspf" %>
<jsp:include page="/WEB-INF/jsp/summary.jsp"/>
~~~

Directive `include` nhập nội dung vào nguồn JSP khi biên dịch (thay đổi dependency có thể dẫn tới recompile). `jsp:include` xử lý một include tại thời điểm request, tạo thêm một đoạn dispatch/render. Không chọn một kiểu chỉ vì nghe “nhanh hơn”: semantics, scope, data binding, security và khả năng tái sử dụng khác nhau.

### JSP không phải luôn là nút nghẽn

Nếu tracing chỉ ra 90% request time nằm ở database hoặc downstream HTTP, việc chỉnh `trimSpaces`/`mappedfile` thường không đáng kể. Đo p95/p99, CPU profile, allocation, response bytes và cache hit ratio trước khi quyết định.

## 13. Liên hệ JSP với session: một trang công khai vẫn có thể giữ state

JSP mặc định có session support, còn nhiều frameworks có Filter và security mechanisms hoạt động trước rendering. Một endpoint có thể vô tình tạo session bởi:

1. JSP implicit session được yêu cầu.
2. Custom tag/library lưu thông tin vào session scope.
3. Authentication request cache hoặc CSRF configuration tạo session.
4. Controller/Servlet gọi `getSession()` mặc định.
5. Error page hoặc login redirect chạm session.

Nếu trang công khai có hàng trăm nghìn anonymous visits, tạo session cho mọi lượt có thể làm heap tăng dù response HTML rất nhỏ. Kiểm tra:

- Tỷ lệ request ẩn danh đi kèm `Set-Cookie: JSESSIONID` mới.
- Session creation rate theo URL/route, có filter/tracing phù hợp.
- `activeSessions` khi load test với cookie jar được bật/tắt.
- Session retained heap khi số visitor đồng thời tăng.

**Đừng tắt session cho mọi JSP**: trang có login, giỏ hàng, CSRF, security tags hoặc nghiệp vụ stateful có thể cần. Tốt hơn là phân loại các view stateless, giữ scope nhỏ, test chức năng và đo lại. Nếu dùng caching ở reverse proxy, phải đặt `Cache-Control`/Vary/Cookie policy để không cache HTML cá nhân sai đối tượng.

## 14. JarScanner thực sự tìm gì?

Khi WAR khởi động, Tomcat phải tìm những thông tin cấu hình không nằm riêng trong `WEB-INF/web.xml`. Servlet specification cho phép thư viện đóng góp thành phần vào quá trình khởi tạo; Jasper còn cần tìm JSP tag libraries. Tomcat dùng `JarScanner` để duyệt các JAR/classpath và cung cấp metadata cho những thành phần liên quan.

Hai loại quét quan trọng cần phân biệt:

| Loại | Mục đích | Nếu lọc nhầm |
|---|---|---|
| **Pluggability** | Servlet web fragments, ServletContainerInitializer (SCI), annotation/`@HandlesTypes` processing theo quy tắc Servlet | Framework/Filter/Listener/Servlet có thể không đăng ký, app khởi động sai |
| **TLD** | Tìm Tag Library Descriptors cho JSP, ví dụ `META-INF/*.tld` | JSTL/custom tag không resolve, JSP compile lỗi |

Trong bản WAR giả định:

~~~text
WEB-INF/lib/
├── my-web-framework.jar
│   ├── META-INF/services/jakarta.servlet.ServletContainerInitializer
│   └── META-INF/web-fragment.xml
├── my-company-tags.jar
│   └── META-INF/company-tags.tld
└── pure-math-utils.jar
    └── (không có TLD/SCI trong ví dụ minh họa)
~~~

**Không** kết luận một JAR an toàn để bỏ qua cả hai scan chỉ vì không thấy `*.tld`. Nó có thể chứa SCI, annotations hoặc classes được một SCI trong JAR khác quan tâm. Kiểm tra đúng phiên bản artifact và tích hợp framework trước khi đưa vào skip list.

### Hiệu năng ở thời điểm nào?

Library scanning thường ảnh hưởng **deployment/startup** và các phần initialization liên quan JSP. Vì vậy:

- WAR chứa nhiều dependencies có thể tốn CPU, I/O và thời gian mở JAR.
- Network filesystem hoặc image layer lạnh làm chi phí đọc classpath tăng.
- Giảm scan không bảo đảm giảm steady-state latency của một Servlet đã warm.
- Scan quá ít có thể làm Servlet/Filter/JSP không hoạt động mà startup log không mô tả rõ nguyên nhân.

## 15. StandardJarScanner và JarScanFilter: các nút cấu hình

`StandardJarScanner` của Tomcat 11 hỗ trợ:

| Thuộc tính | Mặc định | Ý nghĩa / cảnh báo |
|---|---|---|
| `scanClassPath` | `true` | Có thể quét cả webapp, shared/common/system classpath theo quy tắc; tắt có thể bỏ metadata cần thiết |
| `scanBootstrapClassPath` | `false` | Chỉ có ý nghĩa nếu scanClassPath bật |
| `scanManifest` | `true` | Theo các entries classpath khai báo trong JAR manifests |
| `scanAllDirectories` | `false` | Xem directories như expanded JAR khi có `META-INF`; có ngoại lệ với `@HandlesTypes` |
| `scanAllFiles` | `false` | Xem cả file không có extension `.jar` như JAR |

Một `JarScanner` có thể được khai báo bên trong `Context`; nếu không có, Tomcat tạo scanner mặc định phù hợp với nhiều ứng dụng.

`StandardJarScanFilter` phân biệt hai nhóm skip/scan:

| Thuộc tính | Ý nghĩa |
|---|---|
| `pluggabilitySkip` | Pattern các JAR bỏ qua cho Servlet pluggability |
| `pluggabilityScan` | Pattern các JAR vẫn cần quét pluggability |
| `tldSkip` | Pattern các JAR bỏ qua cho TLD scan |
| `tldScan` | Pattern các JAR vẫn cần quét TLD |
| `defaultPluggabilityScan` | Quyết định quét hay bỏ các JAR không khớp pattern; mặc định `true` |
| `defaultTldScan` | Quyết định tương tự cho TLD scan; mặc định `true` |

Patterns khớp **tên file JAR**, phân biệt hoa/thường, ngăn cách dấu phẩy, hỗ trợ `*` và `?` — **không phải regex**. Với `default*Scan=true`, một pattern trong scan list có thể khiến JAR được quét dù nó khớp skip list. Khi đổi `default*Scan=false`, quy tắc về whitelist/skip khác đi; đừng tự ý đảo cờ này.

### System properties mặc định

Tomcat thường có các giá trị trong `$CATALINA_BASE/conf/catalina.properties`:

~~~properties
# Tên property: giá trị thực tế do bản cài đặt cấu hình.
tomcat.util.scan.StandardJarScanFilter.jarsToSkip=<existing-patterns>
tomcat.util.scan.StandardJarScanFilter.jarsToScan=<existing-patterns>
~~~

`jarsToSkip` được dùng làm mặc định cho **cả** `tldSkip` và `pluggabilitySkip`; `jarsToScan` là mặc định cho các scan lists. Giá trị trong ví dụ là placeholder, **không phải lệnh cấu hình có thể paste**. Tomcat mặc định đã có những exclusions được chọn; thay bằng `*.jar` hoặc xóa hết danh sách có thể ảnh hưởng correctness và hiệu năng theo cách khó dự đoán.

## 16. Ví dụ Context: chỉ skip JAR đã xác minh không cần

Giả sử phiên bản cụ thể `pure-math-utils-2.5.jar` đã được xác minh không có TLD/SCI và không cung cấp classes/metadata nào cần bởi Servlet pluggability của ứng dụng. Có thể thử trên staging bằng Context descriptor:

~~~xml
<Context reloadable="false">
    <JarScanner scanClassPath="true"
                scanManifest="true">
        <JarScanFilter
            tldSkip="${tomcat.util.scan.StandardJarScanFilter.jarsToSkip},pure-math-utils-*.jar"
            pluggabilitySkip="${tomcat.util.scan.StandardJarScanFilter.jarsToSkip},pure-math-utils-*.jar" />
    </JarScanner>
</Context>
~~~

Các điểm phải xác minh:

- `pure-math-utils-*` là **tên tưởng tượng**; không áp cho thư viện thật chỉ từ tên file.
- Cần giữ giá trị skip mặc định qua placeholder `${tomcat.util.scan.StandardJarScanFilter.jarsToSkip}` trong môi trường có property substitution tương ứng.
- Khi chỉ chứng minh JAR không có TLD, hãy cân nhắc chỉ chỉnh `tldSkip`, chưa tự ý chỉnh `pluggabilitySkip`.
- `scanClassPath=true` và `scanManifest=true` vẫn giữ mặc định để chỉ thay một biến.
- `reloadable=false` là default của Context phù hợp với deploy bất biến; nó không bỏ qua bước scan lúc khởi động.
- Context descriptor cần được triển khai theo đúng precedence của bản cài, không sửa trùng `server.xml`, `META-INF/context.xml` và `conf/Catalina/...`.

**Hậu điều kiện kiểm thử:** mọi Servlet/Filter/Listener, security, login/CSRF, JSP sử dụng taglib, ServletContextInitializer, WebSocket mapping, error page và integration framework phải hoạt động. Nếu một route/feature biến mất sau skip, rollback.

### Kiểm tra JAR trong staging

Có thể đọc danh sách entries bằng công cụ JDK trên artifact build đã được xác định:

~~~bash
# Chỉ minh họa; không dùng để thay đổi JAR trên production.
jar tf /opt/staging/shop/WEB-INF/lib/pure-math-utils-2.5.jar
~~~

Tìm `META-INF/*.tld`, `META-INF/web-fragment.xml`, `META-INF/services/jakarta.servlet.ServletContainerInitializer` và annotation/class integration. Liệt kê entries **không đủ chứng minh** mọi `@HandlesTypes` có thể bỏ qua, vì SCI trong JAR khác hoặc container có thể quan tâm classes đang xét.

## 17. TLD và pluggability không thể tối ưu theo cùng quy tắc

### TLD scanning

TLD chứa URI, tag handlers/validators/functions cho JSP. Ví dụ:

~~~jsp
<%@ taglib prefix="ui" uri="https://example.invalid/tags/ui" %>
<ui:card title="Order status">Ready</ui:card>
~~~

URI trên là ví dụ, không phải endpoint thật. Nếu JAR chứa TLD bị skip, Jasper có thể không tìm thấy taglib URI và JSP bị lỗi khi compile. Một WAR không có JSP ở các luồng chính vẫn có thể có JSP trong error page, trang admin hoặc flow ít được kiểm thử.

### Servlet pluggability

SCI, `web-fragment.xml` và annotation discovery đóng vai trò khởi tạo framework. Bỏ qua sai một JAR có thể:

- Ngăn Servlet/Filter/Listener được đăng ký.
- Làm mất filter bảo mật, đây là **regression an toàn**, không chỉ chức năng.
- Ngăn integration của CDI/JSF/Spring/WebSocket hoặc thành phần phụ.
- Chỉ gây lỗi ở route sử dụng ít, bỏ sót nếu smoke test quá nông.

Tomcat lưu ý: skip JAR trong `WEB-INF/lib` khỏi pluggability scan có thể ngăn SCI do **JAR đó** cung cấp được nạp, nhưng không ngăn SCI do **container** cung cấp được nạp. `Context.containerSciFilter` là cơ chế riêng để lọc SCI do container cung cấp; không xem `pluggabilitySkip` là biện pháp vô hiệu hóa mọi SCI.

### metadata-complete và absolute-ordering

Các thiết lập `metadata-complete="true"` và `absolute-ordering` thuộc Servlet deployment descriptor, ảnh hưởng annotation/fragment processing theo specification:

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         version="6.1"
         metadata-complete="true">
    <!-- Chỉ dùng khi registrations đáp ứng đúng Servlet contract. -->
</web-app>
~~~

Đây là **skeleton** cho Servlet 6.1/Tomcat 11, chưa phải descriptor deploy được cho ứng dụng thật. Không suy rằng `metadata-complete` loại toàn bộ SCI/TLD hoặc an toàn để bật trong mọi framework. Trước khi dùng phải hiểu annotations, fragments, ordering và những bootstrapping mechanisms mà WAR đang cần.

## 18. Giảm chi phí quét thư viện bằng dependency hygiene

Giảm số JAR không cần thiết trong WAR thường dễ kiểm chứng hơn tạo một skip list khổng lồ:

1. Xác định danh sách runtime dependencies của build đã phát hành.
2. Loại thư viện chỉ dùng test/build, JAR duplicate, optional modules không còn cần.
3. Đừng đóng gói nhầm `jakarta.servlet-api` như runtime dependency nếu Tomcat cung cấp và build dùng scope `provided`.
4. Kiểm tra những thư viện cùng class/version ở `CATALINA_HOME/lib` và `WEB-INF/lib` để tránh classloader conflict.
5. Build artifact mới có checksum, chạy integration/regression tests đầy đủ.
6. Đo số JAR, startup/deploy time, class loading/Metaspace và JSP behavior.
7. Sau đó mới cân nhắc JarScanFilter theo từng Context.

**JarScanner không phải công cụ quét CVE.** Bỏ một thư viện khỏi Servlet/JSP metadata scanning không làm dependency an toàn hơn. Vẫn cần SBOM, dependency vulnerability checks và bảo trì phiên bản thư viện.

### Các thiết lập khác cũng ảnh hưởng startup

| Thiết lập | Tác động | Đổi lại |
|---|---|---|
| `Context reloadable=false` | Tránh overhead theo dõi hot-reload classes/JAR | Cần deploy/restart có kiểm soát |
| `Host autoDeploy=false` | Không tiếp tục scan appBase tìm deploy mới trong runtime | Không tự phát hiện artifact vừa được copy khi đang chạy |
| `Host unpackWARs` | Cách WAR được giải nén/serve ảnh hưởng filesystem I/O | Khác nhau theo app, quyền ghi, resource access |
| `JarScanner scanManifest=false` | Bớt đi theo Manifest Class-Path | Có thể bỏ metadata cần xử lý |
| `JarScanFilter` | Bỏ quét JAR đã được xác minh không cần | Có thể phá taglib/SCI/bootstrap |
| JSP precompile | Chuyển công việc compile sang build | Build/artifact cost và version compatibility |

Không thay tất cả trong một lượt. Khi startup nhanh hơn nhưng application thiếu một Filter hoặc JSP tag, cần biết thay đổi nào gây regression.

## 19. Khi session, JSP và JAR scanning kết hợp

Ba cơ chế không độc lập trong trải nghiệm người dùng sau một lần rolling deploy:

~~~mermaid
sequenceDiagram
    participant CI as CI/CD
    participant T as Tomcat
    participant S as Session Manager
    participant J as Jasper
    participant U as Browser
    CI->>T: Deploy WAR
    T->>T: Scan JAR, web fragments, SCIs, TLDs
    T-->>CI: Context ready
    U->>T: GET /dashboard.jsp
    T->>S: Lookup/create session nếu flow cần
    T->>J: Compile JSP nếu chưa precompiled
    J-->>T: Generated JSP Servlet
    T->>S: Update state
    S-->>T: Optional replication/persistence
    T-->>U: HTML response
~~~

- **Deployment readiness** có thể tăng vì JarScanner, classpath, framework bootstrap.
- **First-hit latency** có thể tăng vì Jasper/JSP compilation và cache warm-up.
- **Steady-state** có thể tăng vì JSP rendering, session retention hoặc mỗi request làm thay đổi state cần replicate.
- **Failover/redeploy** có thể tăng vì restore session, nạp class, JSP cold-start và session state transfer.

Sơ đồ là minh họa, không quy định thứ tự cứng. Filter có thể chạm session trước JSP, hoặc một JSP đã precompile không phải gọi compiler.

### Ví dụ phân bổ first-hit latency

~~~text
Proxy / network                         15 ms
Authentication / filters                12 ms
Session lookup/update                    8 ms
JSP translate + compile                420 ms
DB/service                               60 ms
View render                              25 ms
Other                                    10 ms
---------------------------------------------
TTFB giả định                           550 ms
~~~

Các số này hoàn toàn giả định và không nhất thiết cộng tuyến tính trong trace thật. Nếu precompile loại được 420 ms nhưng request vẫn có SQL chậm, phải đo lại với workload tương đương. Nhiều request cùng cold-hit một JSP có thể gặp compile contention hoặc đợi một giai đoạn initialization.

## 20. Instrumentation: biết chính xác tốn thời gian ở đâu

Tomcat/JULI, JMX, Servlet metrics, JVM Flight Recorder và application tracing cung cấp những mảnh dữ liệu khác nhau:

| Điểm đo | Nguồn | Câu hỏi |
|---|---|---|
| JVM startup, Context deploy | Catalina/JULI logs có timestamps | Chậm ở Connector, deployer hay Context? |
| JAR/TLD scanning | JarScanner/TldScanner diagnostics trên staging, JFR file I/O | JAR nào và I/O nào tăng? |
| JSP compile | Jasper log, first-hit timers, output `work` | Chậm vì compile hay business logic? |
| JSP runtime | Profiler, controller/view timing, traces | Có N+1, custom tag chậm hoặc HTML quá lớn? |
| Session | Manager JMX, create/expire counts, heap retained | Có tạo phiên ngoài ý muốn hay state quá lớn? |
| Replication/store | Cluster/Store metrics, network, traces | Serialization/network có kéo dài request không? |
| JVM/OS | Heap after GC, GC pauses, CPU, disk I/O, RSS | CPU, GC, disk hay network là giới hạn? |
| UX | HTTP p95/p99, TTFB, error rate, RPS | Người dùng có được hưởng lợi không? |

Có thể bật DEBUG ở `org.apache.tomcat.util.scan` hoặc `org.apache.jasper.servlet.TldScanner` trên **staging** để quan sát chi tiết, rồi tắt. Không bật DEBUG vô thời hạn trên production vì log I/O cũng có overhead.

### Định nghĩa các mốc readiness

1. JVM process start.
2. Connector lắng nghe.
3. Context deploy hoàn tất.
4. Readiness/health logic ứng dụng thành công.
5. Representative JSP URLs đã warm hoặc precompiled.
6. Ứng dụng đáp ứng SLO ở concurrency mong đợi.

Một thay đổi JarScanner có thể rút ngắn mốc 3 nhưng không làm mốc 6 tốt hơn. Nếu health endpoint không gọi JSP, nó có thể bỏ sót cold compile của view mà người dùng thật gặp.

### Giữ nhãn metric an toàn

Sử dụng các nhãn ổn định như `service`, `instance`, `Tomcat_version`, `JDK_version`, `WAR_version`, `deployment_id`, `route_class`. Không đưa `JSESSIONID`, user ID, request ID hoặc query chứa token vào Prometheus labels. Dùng log/trace với sampling, masking và quyền đọc riêng cho các thông tin chi tiết.

## 21. Benchmark có thể tái lập

Thực hiện trên staging có thể reset, **mỗi lần chỉ thay một yếu tố**:

| Kịch bản | Biến thay đổi | Kết quả cần đo |
|---|---|---|
| B0: Baseline | Default WAR/Tomcat/JDK | Startup, cold JSP, warm p99, heap |
| S1: Stateless public | Không tạo guest sessions ở route/JSP được phép | Session creation rate, retained heap, correctness |
| S2: Session state nhỏ | Đổi large object graph thành DTO/ID nhỏ | Heap after GC, replication bytes |
| S3: Replication | DeltaManager so với BackupManager ở cluster lab | Tail latency, network, failover |
| J1: Jasper production | `development=false` | Runtime checks, warm JSP p99 |
| J2: JSP precompile | Generated classes/mappings đúng | Cold JSP latency, build/deploy duration |
| R1: Dependency hygiene | Loại một JAR runtime thật sự không cần | Startup, classes, regression tests |
| R2: Skip được chứng minh | Một `tldSkip` hoặc `pluggabilitySkip` | Scan duration, framework/JSP correctness |

### Các nhóm request phải tách riêng

- **Anonymous stateless:** không dùng cookie jar, xác minh không tạo JSESSIONID mới.
- **Returning session:** giữ session ID, đo lookup/update và login/logout đúng.
- **Cold JSP:** chạy từ Context mới với compiled artifacts/caches đúng kịch bản.
- **Warm JSP:** cố định số lần warm-up rồi đo cùng dữ liệu.
- **Redeploy:** đo classloaders, session survival, JAR scan và first-hit lại.
- **Failover:** drain/kill node theo quy trình lab để đo consistency và latency.

Ví dụ bảng kết quả **giả định**:

| Kịch bản | Context deploy p95 | JSP first-hit p95 | Warm route p99 | Heap after GC | Regression |
|---|---:|---:|---:|---:|---|
| B0 | 18 s | 520 ms | 110 ms | 1.8 GiB | PASS |
| J1 | 18 s | 515 ms | 104 ms | 1.8 GiB | PASS |
| J2 | 20 s | 95 ms | 104 ms | 1.9 GiB | PASS |
| S2 | 18 s | 520 ms | 95 ms | 1.3 GiB | PASS |
| R2 | 15.5 s | 520 ms | 110 ms | 1.8 GiB | PASS |
| Skip quá rộng | 13 s | HTTP 500 | Không hợp lệ | N/A | **FAIL** |

Một cấu hình làm ứng dụng khởi động nhanh hơn nhưng mất Servlet Filter hoặc JSP tag **không được xem là thành công**.

Để phép đo đáng tin: chạy lại nhiều lần, tách cold/warm, giữ cố định WAR hash/JVM/CPU/disk/memory limit, báo median và p95/p99 nếu đủ mẫu, so sánh lỗi và correctness, không chỉ so một số đo latency. Không dùng p99 của ba request để đại diện production.

## 22. Những tình huống troubleshooting điển hình

### A. Heap tăng dù RPS không tăng

~~~text
HTTP RPS                    ổn định
activeSessions              tăng liên tục
heap after GC              tăng liên tục
Old Gen và GC pause         tăng dần
~~~

Kiểm tra session creation/expiry, route public/JSP/Filter tạo session, attributes lớn, retained paths. So sánh sau khi giảm footprint/TTL **có kiểm thử login và security**. Đừng chỉ tăng `-Xmx` hoặc ép GC để che việc session tăng vô kiểm soát.

### B. Chỉ request JSP đầu tiên sau rollout chậm

~~~text
Readiness Servlet JSON       nhanh
First /reports.jsp           1.2 s
Second /reports.jsp          40 ms
GC                           bình thường
work/                        có generated JSP classes
~~~

Tách Jasper compile khỏi JIT/cache/SQL; thử precompile hoặc warm-up một tập URL an toàn; xác minh generated mappings, taglibs, runtime compatibility. Nếu nhiều clients cùng cold-hit JSP, cần kiểm tra compile contention và CPU/locks.

### C. Context startup chậm sau khi thêm dependency

~~~text
WAR size và số JAR           tăng mạnh
Context deploy              7 s -> 25 s
Warm request latency        gần như không đổi
JAR/TLD diagnostics         nhiều entries mới
~~~

So dependency manifest, tách JarScanner time với framework boot/DB migrations. Loại dependencies thừa trước; nếu cần, thử skip **một** JAR đã xác minh, chạy toàn regression cho Servlet/Filter/security/JSP/SCI. Không tắt `scanClassPath` chỉ vì WAR nhiều JAR.

### D. Cluster thêm node, login/checkout p99 tăng

~~~text
Nodes                         2 -> 6
DeltaManager                  all-to-all
Session payload               lớn
Replication bytes             tăng rõ
Login/checkout p99            tăng
~~~

Đo serialize bytes, replication modes, `setAttribute` frequency, network queue và p99. Tối giản state, benchmark BackupManager hoặc external store theo yêu cầu failover. Không chuyển sync sang async chỉ vì latency đẹp hơn mà bỏ qua cửa sổ mất state khi node lỗi.

## 23. Runbook rollout và khắc phục production

1. **Inventory:** Tomcat/JDK/Jasper version, WAR hash, Manager/cluster mode, JarScanner settings, JSP config và deployment mode.
2. **Baseline:** startup/deploy time, cold/warm JSP, activeSessions, heap after GC, replication traffic, HTTP p95/p99/error rate.
3. **Xác định bottleneck:** state retention, JSP compile/render, JAR scanning hay external dependency.
4. **Ưu tiên thay đổi an toàn:** không tạo session vô ý, thu nhỏ attributes, giảm dependency thừa, Jasper production/precompilation hợp lệ.
5. **Một thay đổi mỗi lần:** có commit/config diff và khả năng rollback.
6. **Regression:** đăng nhập/logout, CSRF, Servlet/Filter/Listener, JSP/JSTL/custom tags, SCI, WebSocket/REST nếu có và failover.
7. **Benchmark:** cả cold start, first-hit, warm throughput, p99 và GC tại cùng workload.
8. **Canary:** drain node, deploy có kiểm soát, mở traffic nhỏ rồi tăng dần.
9. **Quan sát:** JSP 404/500, startup scan logs, session expiration, logout/re-login bất thường, p99 và heap.
10. **Rollback:** khôi phục artifact/cấu hình đã biết tốt khi chức năng hoặc SLO xấu đi.
11. **Post-change:** lưu số đo, kết luận và danh sách JAR exclusions được phê duyệt.

Nếu JarScanFilter mới làm mất security Filter hoặc taglib, rollback **ngay** bằng pipeline. Nếu session heap tăng, ưu tiên giảm traffic/drain có kiểm soát và sửa nguyên nhân; đừng hủy tất cả sessions gây mất giao dịch. Nếu JSP không compile do `work` thiếu quyền, sửa đúng scratchdir/mount/ACL, không `chmod 777` toàn bộ Tomcat.

## 24. Checklist tối ưu hiệu năng

- [ ] Đã phân biệt deploy time, first-hit JSP và steady-state latency.
- [ ] Đã xác nhận Tomcat/Jakarta Pages/Servlet version, JDK và WAR checksum.
- [ ] Có activeSessions, session creation/expiry/rejection, heap after GC và GC pause metrics.
- [ ] Đã đo retained heap/session thay vì đoán từ kích thước cookie.
- [ ] Public routes không vô tình tạo session qua Servlet/Filter/JSP.
- [ ] JSP `session=false` chỉ được bật ở những view không cần session, có regression tests.
- [ ] TTL cân bằng bảo mật/UX; không expire giao dịch người dùng sai.
- [ ] `maxActiveSessions` đi cùng alert/capacity plan và hiểu failure mode.
- [ ] Không lưu file upload, Connection/EntityManager hoặc dữ liệu rất lớn trong session.
- [ ] Replication/Store được benchmark cả performance, consistency và failover.
- [ ] Jasper `development`/`checkInterval`/`modificationTestInterval` phù hợp deployment.
- [ ] Có cold JSP benchmark, precompile hoặc warm-up khi first-hit vi phạm SLO.
- [ ] JSPC artifact/generation mappings khớp Tomcat/Jakarta version.
- [ ] Đã profile runtime rendering, custom tags, EL và database trước khi chỉnh whitespace.
- [ ] Phân biệt JarScanner TLD và Servlet pluggability scan.
- [ ] Không dùng `*.jar` để skip tất cả, không bỏ security SCI/filter theo suy đoán.
- [ ] Bảo toàn default JAR skip list và chỉ thêm JAR đã xác minh.
- [ ] Dependency hygiene được xem xét trước skip list phức tạp.
- [ ] `metadata-complete`/`absolute-ordering` chỉ đổi khi biết bootstrap contract.
- [ ] Có regression cho Servlet, Filter, Listener, auth, taglib, Spring/JSF/CDI nếu dùng.
- [ ] Thí nghiệm lặp lại với cùng CPU/memory limits, hash artifact và dataset.
- [ ] Có canary, health check, metric quan sát và rollback được thử trước.

## Kết luận

Hiệu năng Tomcat chịu ảnh hưởng của **session, Jasper/JSP và JarScanner ở những giai đoạn khác nhau**. Session tạo chi phí về heap, expiry và đôi khi serialization/replication; JSP gây compile latency lần đầu và rendering cost ở mọi request; library scanning chi phối bootstrap, startup I/O và chính xác của cơ chế đăng ký Servlet/JSP tags. Tối ưu đúng là giảm state không cần thiết, dùng Jasper production configuration hoặc precompilation khi phù hợp, loại dependencies thừa và chỉ skip quét một JAR sau khi chứng minh an toàn.

Hãy đo bằng thời gian deploy, cold-hit, warm p99, activeSessions, retained heap, GC và regression security/functional tests. **Khởi động nhanh hơn nhưng mất Filter xác thực, lỗi JSP hoặc mất session failover không phải là cải thiện hiệu năng có thể chấp nhận.**

## Tài liệu tham khảo

- [Apache Tomcat 11 — Jasper 2 JSP Engine How-To](https://tomcat.apache.org/tomcat-11.0-doc/jasper-howto.html)
- [Apache Tomcat 11 — Jar Scanner Component](https://tomcat.apache.org/tomcat-11.0-doc/config/jar-scanner.html)
- [Apache Tomcat 11 — Jar Scan Filter Component](https://tomcat.apache.org/tomcat-11.0-doc/config/jar-scan-filter.html)
- [Apache Tomcat 11 — System Properties: JAR Scanning](https://tomcat.apache.org/tomcat-11.0-doc/config/systemprops.html)
- [Apache Tomcat 11 — Manager Component: Session](https://tomcat.apache.org/tomcat-11.0-doc/config/manager.html)
- [Apache Tomcat 11 — Clustering/Session Replication How-To](https://tomcat.apache.org/tomcat-11.0-doc/cluster-howto.html)
- [Apache Tomcat 11 — ClusterManager Implementation](https://tomcat.apache.org/tomcat-11.0-doc/config/cluster-manager.html)
- [Apache Tomcat 11 — Context Container](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html)
- [Apache Tomcat 11 — Host Container](https://tomcat.apache.org/tomcat-11.0-doc/config/host.html)
- [Apache Tomcat 11 — Monitoring and Managing Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/monitoring.html)
- [Jakarta Servlet 6.1 Specification](https://jakarta.ee/specifications/servlet/6.1/)
- [Jakarta Pages 4.0 Specification](https://jakarta.ee/specifications/pages/4.0/)
