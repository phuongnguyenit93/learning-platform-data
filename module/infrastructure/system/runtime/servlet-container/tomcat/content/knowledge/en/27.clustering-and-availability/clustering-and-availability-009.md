# Lưu session bên ngoài container và đánh đổi

## 1. Mục tiêu và bối cảnh

Apache Tomcat là servlet container có thể triển khai ứng dụng Java dưới dạng WAR. Khi code gọi HttpServletRequest.getSession(), container cung cấp một HttpSession có định danh và các thuộc tính lưu trạng thái liên quan đến người dùng. Trong cấu hình thông thường, session đang hoạt động nằm trong bộ nhớ của instance Tomcat đã tạo ra nó. Nếu load balancer chuyển request tới node khác, hoặc node cũ chết, trạng thái ấy không nhất thiết có sẵn.

Trong chương **Cụm và tính sẵn sàng**, bài học này tập trung vào việc **đặt trạng thái phiên dùng chung ở một kho lưu trữ bên ngoài container (external session store)**, thường là Redis hoặc một hệ thống dữ liệu có các đặc điểm tương tự. Đồng thời phân tích các đánh đổi với session local, sticky sessions, session replication và cơ chế persistence có sẵn của Tomcat.

Đây không đơn thuần là bài cấu hình Redis. Chuyển session ra ngoài làm thay đổi ranh giới tin cậy, chi phí mỗi request, khả năng chịu lỗi, tính nhất quán khi có nhiều request đồng thời, vòng đời dữ liệu, cách triển khai nhiều phiên bản WAR và mô hình vận hành production. Một kiến trúc chỉ có thể gọi là sẵn sàng cao khi đã kiểm chứng cả trường hợp **Tomcat chết** lẫn **session store chết**.

Sau bài học, người đọc có thể:

- Phân biệt HttpSession API, session cookie, phiên xác thực, session manager và kho dữ liệu lưu trạng thái.
- So sánh local sessions, load-balancer affinity, Tomcat DeltaManager/BackupManager, PersistentManager với Store, và giải pháp Redis/database bên ngoài.
- Giải thích việc chuyển từ node A sang node B khi session lưu ngoài, cũng như những điều **không** được tự động khôi phục.
- Nhận diện sự khác nhau giữa Tomcat-native Manager, third-party Manager và Spring Session dùng Servlet Filter.
- Thiết kế key namespace, session ID, idle expiration, absolute lifetime và logout/revocation.
- Hiểu serialization, class evolution, classloader và rủi ro khi rolling deployment nhiều WAR version.
- Phân tích lost update, concurrent requests, read-after-write, cache coherence, failover data loss và split brain.
- Đánh giá latency, throughput, memory/network budget, connection pools, cost và SLO khi session store trở thành dependency của mỗi request.
- Bảo vệ session IDs, cookie, Redis/database credentials, TLS, ACL và dữ liệu phiên nhạy cảm.
- Xây kế hoạch migration, canary, fault injection, kiểm thử failover và runbook khôi phục.

Ví dụ dựa trên **Tomcat 10.1, Jakarta Servlet 6.0, Java 17/21**. Một số ví dụ dùng Spring Session Data Redis theo tài liệu chính thức; đây là **thư viện/framework bổ sung**, không phải tính năng Redis session mặc định đi kèm Tomcat. Mọi host, tài khoản, kích thước pool và TTL là giá trị minh họa cần điều chỉnh theo ứng dụng thực.

## 2. Cần phân biệt cookie, HttpSession và phiên đăng nhập

Mô hình phổ biến:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant L as Load balancer
    participant T as Tomcat A
    participant S as Session store
    B->>L: HTTP POST /login
    L->>T: Forward request
    T->>S: Tạo session record khi dùng external store
    S-->>T: Acknowledged theo backend
    T-->>B: Set-Cookie: SESSION_ID=opaque-value
    B->>L: GET /orders + Cookie
    L->>T: Forward cookie
    T->>S: Đọc session theo ID
    S-->>T: Attributes + expiry
    T-->>B: Response
~~~

### 2.1. Session ID không phải nội dung session

Thông thường browser giữ **một cookie chứa session identifier** do server tạo; session attributes và dữ liệu thực nằm phía server. Không nhầm với mô hình stateless token mà payload/claims nằm trong một signed token do client mang.

Cookie như JSESSIONID trong Tomcat native là một **bearer credential**: ai có giá trị hợp lệ có thể giả mạo phiên trong các điều kiện tương ứng. Bất kể session nằm trong RAM hay Redis, phải bảo vệ cookie bằng HTTPS/WSS theo ngữ cảnh, Secure, HttpOnly, SameSite và chính sách chống CSRF/XSS.

### 2.2. HttpSession không đồng nghĩa authentication

Một HttpSession có thể tồn tại **trước khi người dùng đăng nhập** (ví dụ lưu một lựa chọn giao diện). Một phiên xác thực có thể hết hạn/thu hồi sớm hơn session HTTP. Ngoài ra, webapp có thể dùng bearer token mà không gọi getSession().

Vì vậy:

- HttpSession.setMaxInactiveInterval điều khiển thời gian không hoạt động của phiên theo API.
- Authentication timeout, account disabled, password reset hoặc token revocation cần chính sách riêng.
- Redis TTL không tự động bảo đảm đã thu hồi mọi quyền đã được cache ở application hoặc mọi WebSocket đang mở.
- Thay đổi dữ liệu người dùng trong database không tự làm mới một đối tượng user profile bị lưu trong session.

### 2.3. Phân biệt session với cache

Session chứa trạng thái gắn với một client (login-related state, CSRF state, tạm chọn workflow). Cache chứa dữ liệu có thể tái tạo từ nguồn gốc, thường chia sẻ theo key và có thể xóa mà không mất tính đúng đắn. Redis dùng được cho cả hai nhưng **xóa cache** có thể chấp nhận được, còn **mất session** có thể buộc hàng nghìn người dùng đăng nhập lại.

Không áp dụng cùng eviction policy, TTL, namespace, backup và quota cho session và một cache best-effort chỉ vì đều nằm trong Redis.

## 3. Vì sao lưu session local gặp vấn đề khi chạy nhiều node?

Giả sử có hai Tomcat nodes A và B phía sau load balancer:

~~~mermaid
flowchart TB
    U["User + JSESSIONID"]
    L["Load balancer"]
    A["Tomcat A: session S trong RAM"]
    B["Tomcat B: chưa có S"]
    U --> L
    L --> A
    L --> B
~~~

Khi request đầu tiên đến A, A tạo session S. Nếu request tiếp theo đến B, B không biết các thuộc tính của S, trừ khi có cơ chế chia sẻ/replication/persistence hoặc một chiến lược xử lý khác.

### 3.1. Sticky sessions (session affinity)

Load balancer có thể dùng cookie affinity hoặc route suffix để cố đưa các request của cùng client về cùng một node. Với Tomcat, thuộc tính Engine.jvmRoute thường được dùng trong một số mô hình cluster routing, khiến ID mang dấu hiệu route tương ứng. Cơ chế sticky còn phụ thuộc load balancer (Apache mod_jk, mod_proxy_balancer, ingress, cloud LB...), không phải chỉ cần bật một flag ở Tomcat.

Ưu điểm: đơn giản, độ trễ thấp vì thường không phải đọc state qua mạng. Nhược điểm:

- Node A chết thì RAM chứa session mất nếu không có replication/persistence.
- Node bị drain để deploy có thể làm người dùng phải tạo session mới.
- Tải có thể phân bố không đều nếu một nhóm sticky clients hoạt động rất nặng.
- Affinity phụ thuộc cookie/route và health check, không bảo đảm tuyệt đối.

**Sticky sessions không phải session replication hay external session store.** Nó chỉ là chính sách định tuyến.

### 3.2. Khi nào local sessions vẫn là lựa chọn hợp lý?

Một hệ thống nội bộ đơn node, hoặc một ứng dụng coi việc user đăng nhập lại sau node restart là chấp nhận được, có thể không cần external store. Sự phức tạp thêm vào của Redis cluster, serialization và network I/O có thể lớn hơn lợi ích.

Đừng mặc định “dùng Redis thì luôn tốt hơn”. Trước hết phải định nghĩa mức chấp nhận mất phiên, lượng concurrent users, traffic pattern, độ trễ mạng, yêu cầu bảo mật và ngân sách vận hành.

## 4. Các chiến lược quản lý session: không gọi chung là external session

| Chiến lược | State chủ yếu nằm đâu? | Failover khi Tomcat A chết? | Đánh đổi nổi bật |
|---|---|---|---|
| StandardManager mặc định | RAM của mỗi Context | Không bảo đảm; persistence shutdown không cứu crash | Đơn giản, nhanh, gắn node |
| Sticky + local | RAM của node đích | Thường mất khi node chết | Ít network I/O, phụ thuộc affinity |
| Tomcat DeltaManager | RAM các node; replicate tới mọi member | Có thể phục hồi nếu replicate kịp | Network/serialization cost tăng với số node |
| Tomcat BackupManager | RAM node chính và một backup | Có thể phục hồi nếu backup nhận state | Ít fan-out hơn, phụ thuộc backup/membership |
| PersistentManager + FileStore | RAM + file store cho swap/persistence | Phụ thuộc thiết kế store, timing và cấu hình | Disk I/O, file lifecycle, không phải cache-coherent cluster manager |
| PersistentManager + DataSourceStore | RAM + table qua DataSource | Có thể phục hồi theo cơ chế persistence; không mặc nhiên strong consistency | Serialization, DB load, mô hình swap |
| External session qua Redis/DB | State canonical thường ở shared store | Node B có thể tải phiên nếu store và dữ liệu vẫn có | Mỗi request phụ thuộc store, latency/cost/consistency |
| Stateless signed tokens | Claims bên client, state nhỏ/không có ở server | Dễ chuyển node nếu verify keys đồng nhất | Logout/revocation, token exposure, freshness |

Các đánh giá “có thể phục hồi” **không phải** cam kết RPO=0/RTO=0. Chúng phụ thuộc backend acknowledgement, replicate/flush timing, failover chính node lưu dữ liệu, TTL và trạng thái của authentication/session API.

### 4.1. Tomcat DeltaManager và BackupManager là replication

Tomcat Clustering/Session Replication How-To mô tả:

- DeltaManager replicate session deltas tới toàn bộ các member; thích hợp cụm nhỏ, network traffic tăng với số node.
- BackupManager chỉ replicate tới một backup node và hỗ trợ mô hình primary-secondary.
- Với SimpleTcpCluster, replication có thể được thực hiện khi request kết thúc bởi ReplicationValve, tùy cấu hình và phiên bản.
- Ứng dụng dùng replication thường cần khai báo web.xml với phần tử distributable và bảo đảm session attributes có khả năng serialization.

Đây là state được giữ **trong các Tomcat JVM khác**, không phải một Redis session repository ở ngoài cụm Tomcat. Đừng nhầm cấu hình SimpleTcpCluster với việc mọi WAR đã sử dụng external store.

### 4.2. StandardManager có persistence qua restart không phải HA

Tomcat StandardManager có thể serialize sessions khi shutdown bình thường hoặc application reload, theo cấu hình Manager/pathname và những điều kiện cần thiết. Điều này **không bảo vệ đầy đủ** trước SIGKILL, mất điện hoặc container bị loại đột ngột, và không biến các node thành một distributed session service.

Nếu ứng dụng cần failover node bất kỳ, không dùng tính năng save/reload cục bộ làm bằng chứng HA. Cần test crash thật, không chỉ shutdown sạch.

### 4.3. PersistentManager với Store là gì?

Tomcat 10.1 có PersistentManager để swap idle sessions ra Store và lưu sessions theo chu kỳ/lifecycle. FileStore lưu mỗi session thành file; DataSourceStore dùng bảng trong database thông qua DataSource. Đây là tính năng native **session persistence/swapping**, không phải Redis integration.

Khi có shared filesystem/database, tài liệu cluster Tomcat liệt kê persistence như một lựa chọn, nhưng **không được suy ra** tất cả node tự có coherent concurrent session access: phải xét thời điểm swap/save, sự truy cập đồng thời, quyền sở hữu session, serialization và behavior Manager cụ thể.

Một điểm quan trọng trong tài liệu Tomcat 10.1 Manager: PersistentManager cần nested Store và yêu cầu bật session activity tracking qua sessionActivityCheck hoặc system property tương ứng để hoạt động đúng. Không copy cấu hình PersistentManager từ bản cũ rồi bỏ qua cảnh báo này.

## 5. Mô hình session store nằm ngoài Tomcat

~~~mermaid
flowchart LR
    U["Browser"]
    L["LB / Ingress"]
    A["Tomcat A + WAR"]
    B["Tomcat B + WAR"]
    S[("Shared session store\nRedis hoặc DB")]
    U --> L
    L --> A
    L --> B
    A <-->|"Read/write session"| S
    B <-->|"Read/write session"| S
~~~

Sau khi chuyển sang shared store, node A và B không nhất thiết phải replicate tất cả session records qua Tomcat Tribes. Cả hai có thể tìm session theo ID mà browser gửi, với điều kiện:

1. Cùng áp dụng một repository/Manager tương thích.
2. Cùng dùng namespace và session schema thích hợp.
3. Có khả năng deserialize/đọc attributes được tạo bởi node/phiên bản khác.
4. Cùng chính sách cookie name/path/domain, signing/keys nếu dùng.
5. Cùng truy cập được store đúng vùng mạng và có credential/ACL.
6. Store còn bản ghi, chưa expire/evict và dữ liệu mới nhất đã được commit/replicate.

### 5.1. Luồng đọc/ghi đơn giản

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant L as LB
    participant A as Tomcat A
    participant R as Shared Redis
    participant T as Tomcat B
    B->>L: Request 1 + session cookie
    L->>A: Route A
    A->>R: GET session S
    R-->>A: Attributes/version
    A->>A: Xử lý request, cập nhật cart
    A->>R: Save S (khi/như repository cấu hình)
    A-->>B: Response
    Note over A,T: Node A chết sau khi save đã thành công
    B->>L: Request 2 + cùng cookie
    L->>T: Route B
    T->>R: GET session S
    R-->>T: Attributes mới nhất mà store có
    T-->>B: Tiếp tục phiên
~~~

Nếu A chết **trước khi ghi session** (hoặc ghi được vào Redis primary nhưng không được replica giữ sau failover), B có thể thấy state cũ hoặc không tìm được session. Kiến trúc này tăng khả năng failover, không tự bảo đảm mọi lần cập nhật phiên sẽ không bao giờ mất.

### 5.2. “Bên ngoài container” nghĩa là tách lifecycle, không nhất thiết tách máy

Một Redis process trên cùng host với Tomcat vẫn là một store ngoài JVM, nhưng **không loại được single-host failure domain**. Muốn node failure tolerance, store phải được triển khai ở failure domain phù hợp (cluster, replicated service, managed HA) và được kiểm thử failover.

Tương tự, gọi một SQL database đã có sẵn làm kho session có thể tiết kiệm hạ tầng nhưng cũng đặt lưu lượng session ghi/đọc vào database đang phục vụ nghiệp vụ, có nguy cơ cạnh tranh connection/IO.

### 5.3. Tách nơi giữ session và nơi giữ nghiệp vụ

Một session record nên tương đối nhỏ và chỉ giữ dữ liệu cần thiết để xác định/tiếp tục thao tác. Các entities lớn, file uploads, shopping cart hàng nghìn sản phẩm hoặc toàn bộ object graph ORM không nên được serialize vào HttpSession. Lưu trạng thái nghiệp vụ bền vững vào database riêng và giữ ID/reference tối thiểu trong session.

## 6. Ba lớp tích hợp external sessions trong hệ sinh thái Tomcat

Có ba cách tiếp cận khác nhau về mặt kỹ thuật:

**A. Tomcat Manager ở cấp Context.** Một class triển khai org.apache.catalina.Manager quyết định cách tạo, lưu, tìm và hết hạn sessions trong chính container. Tomcat cung cấp StandardManager/PersistentManager và cluster managers. Một số nhà cung cấp bên ngoài có Manager riêng cho Redis hoặc database, nhưng phải xác minh bản đó hỗ trợ đúng Tomcat 10.1/Jakarta Servlet 6, classloader và lifecycle.

**B. Servlet Filter thay thế HttpSession.** Ví dụ Spring Session tạo springSessionRepositoryFilter để wrap request/response và cung cấp HttpSession dựa trên repository. Lưu trữ nằm ở Spring Session Data Redis/JDBC. Đây là integration thuộc **web application**, không phải một Manager Redis native đã được Tomcat tích hợp sẵn.

**C. Tầng ứng dụng tự quản state.** Ứng dụng chỉ dùng HttpSession tối thiểu hoặc không dùng, tự đọc/ghi trạng thái đăng nhập/workflow vào một repository với key/token riêng. Cách này linh hoạt nhưng phải tự giải quyết session ID lifecycle, expiration, CSRF, logout, concurrency, storage failures và migration.

### 6.1. Không trộn nhiều session authorities cùng lúc

Một WAR vừa cấu hình Tomcat clustering Manager để replicate session, vừa bật Spring Session Filter để thay HttpSession và vừa có custom Redis session Manager có thể dẫn đến trùng trách nhiệm, cookie mismatch, update không nhất quán và khó debug.

Trước khi triển khai, xác định **nguồn sự thật của session** và nơi xử lý từng trách nhiệm:

| Trách nhiệm | Ai thực hiện? |
|---|---|
| Generate/rotate session ID | Servlet container hoặc session framework đã chọn |
| HTTP cookie resolution | Container hoặc SessionIdResolver/Filter |
| Đọc và lưu attributes | Manager, SessionRepository hoặc ứng dụng |
| Idle timeout/expiration | Session provider kết hợp store |
| Login/logout/CSRF | Authentication framework/ứng dụng |
| Session event và invalidation | Provider + event mechanisms đã cấu hình |
| Failover giữa Tomcat nodes | Shared store/replication theo kiến trúc |
| Durability/failover của store | Redis/DB HA topology, không phải Tomcat tự làm |

Hệ thống càng rõ một source of truth, việc xử lý concurrent update và incident càng dễ kiểm chứng.

## 7. Ví dụ Tomcat PersistentManager và DataSourceStore

Ví dụ dưới đây minh họa **persistence/swapping của Tomcat**, không phải khuyến nghị dùng làm distributed strongly consistent session repository cho mọi node.

Trong Context descriptor của WAR:

~~~xml
<Context>
    <Manager className="org.apache.catalina.session.PersistentManager"
             sessionActivityCheck="true"
             maxIdleBackup="60"
             maxIdleSwap="300"
             saveOnRestart="true">
        <Store className="org.apache.catalina.session.DataSourceStore"
               dataSourceName="jdbc/SessionStore"
               localDataSource="true"
               sessionTable="tomcat_sessions"
               sessionIdCol="session_id"
               sessionAppCol="app_name"
               sessionDataCol="session_data"
               sessionValidCol="valid_session"
               sessionMaxInactiveCol="max_inactive"
               sessionLastAccessedCol="last_access" />
    </Manager>
    <Resource name="jdbc/SessionStore"
              auth="Container"
              type="javax.sql.DataSource"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://db.example.internal:5432/sessiondb"
              username="svc_sessions"
              password="REPLACE_WITH_MANAGED_SECRET"
              maxTotal="20" />
</Context>
~~~

Lưu ý:

1. Đoạn XML là **ví dụ cấu trúc**. Cần tạo table trước, với các cột và database types phù hợp. Bảng có session data dạng binary large object; ví dụ SQL/DDL cho PostgreSQL sẽ khác MySQL.
2. localDataSource=true bảo Tomcat dùng DataSource trong Context; khi false (mặc định), DataSourceStore dùng global DataSource. Đặt sai scope là một nguyên nhân lookup/factory failure.
3. maxIdleBackup và maxIdleSwap tính bằng giây. Backup sau 60 giây idle không có nghĩa mọi mutation đều được commit ngay trong từng request.
4. sessionActivityCheck=true giúp tránh swap session khi vẫn có request đang dùng theo semantics Tomcat; tài liệu chính thức cũng yêu cầu session activity tracking cho PersistentManager.
5. Pool properties ở Resource phải phù hợp factory thực tế (Tomcat DBCP2 trong cấu hình mặc định). Không hardcode mật khẩu thật vào repo.
6. Trước khi dùng ở production, kiểm tra serialization/filter của session attributes, restore behavior, concurrency, table indexes, cleanup, DB permission, crash-test và rollback.

Tài liệu Tomcat 10.1 yêu cầu bật một trong các **JVM system properties** sau để PersistentManager hoạt động đúng, ví dụ trong startup options:

~~~text
-Dorg.apache.catalina.session.StandardSession.ACTIVITY_CHECK=true
~~~

hoặc sử dụng STRICT_SERVLET_COMPLIANCE=true theo tài liệu. Đặt sessionActivityCheck=true trong XML ở trên **không thay thế việc đối chiếu yêu cầu system property** của phiên bản Tomcat đang chạy. Phải đưa system property vào đúng process startup config và xác minh tác dụng sau khởi động.

### 7.1. DDL tối thiểu mang tính minh họa

~~~sql
-- Minh họa cú pháp PostgreSQL; phải điều chỉnh theo database thực.
CREATE TABLE tomcat_sessions (
    session_id     VARCHAR(100) PRIMARY KEY,
    valid_session  CHAR(1) NOT NULL,
    max_inactive   INTEGER NOT NULL,
    last_access    BIGINT NOT NULL,
    app_name       VARCHAR(255),
    session_data   BYTEA
);
CREATE INDEX idx_tomcat_sessions_app ON tomcat_sessions(app_name);
~~~

Tên cột khớp XML trên, nhưng còn phải xác minh DDL/index/permissions và mọi yêu cầu của đúng phiên bản DataSourceStore. Không copy schema này lên database production mà chưa review và thử load/restore.

### 7.2. PersistentManager không phải per-request Redis lookup

PersistentManager có thể giữ active session trong RAM, backup khi idle và swap theo ngưỡng. Trong khoảng session chỉ nằm ở RAM node A, nếu A bị kill bất ngờ, một mutation chưa được backup có thể không hiện ra ở store.

Điều đó khác với một external SessionRepository được thiết kế để đọc và commit state theo từng HTTP request. Cả hai dùng “storage ngoài RAM” nhưng có **điểm ghi, cache semantics và RPO khác nhau**.

### 7.3. FileStore cũng có đánh đổi

FileStore lưu mỗi session ra một file. Với nhiều sessions, filesystem metadata, I/O, shared filesystem locks/latency và cleanup trở thành vấn đề. Tài liệu Tomcat lưu ý FileStore phù hợp để thử nghiệm hơn là mặc định xem như lựa chọn scale lớn.

Không đặt FileStore trên một filesystem dùng chung giữa nhiều nodes rồi tự kết luận mọi node có synchronized active sessions. Cần hiểu cơ chế Manager tạo/swap/cache và ownership.

## 8. Ví dụ Spring Session Data Redis cho ứng dụng WAR

Đối với ứng dụng sử dụng Spring Boot/Spring MVC đóng gói WAR và triển khai trên Tomcat standalone, Spring Session Data Redis là một giải pháp ở **tầng framework** để thay thế HttpSession do container lưu local.

Với môi trường Tomcat 10.1, cần chọn bộ phiên bản tương thích của Spring Boot/Spring Framework/Spring Session với Jakarta Servlet 6. Ví dụ một stack Spring Boot 3.x/Spring Session 3.x; **không ghép tự động** dependency mới nhất thuộc thế hệ Spring Boot/Spring Session khác mà chưa kiểm tra support matrix.

### 8.1. Dependencies và WAR packaging

Đoạn Maven dưới đây là minh họa cho dự án đã dùng Spring Boot 3.x dependency management:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.session</groupId>
        <artifactId>spring-session-data-redis</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-redis</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-tomcat</artifactId>
        <scope>provided</scope>
    </dependency>
</dependencies>
<packaging>war</packaging>
~~~

Đây là **phần trích dependencies**, không phải một pom.xml đầy đủ: parent/BOM và plugin build WAR phải được cấu hình phù hợp. Nếu ứng dụng không dùng Spring Boot, cách đăng ký Spring Session Filter khác; không áp dụng các properties Boot như thể Tomcat tự đọc chúng.

### 8.2. Spring Session Filter thay thế HttpSession

Spring Session tạo một Servlet Filter tên springSessionRepositoryFilter. Filter bọc servlet request để các lời gọi getSession/getAttribute/setAttribute sử dụng SessionRepository được cấu hình. Spring Boot có thể auto-configure filter khi các dependencies phù hợp, hoặc ứng dụng tự bật cấu hình bằng annotation.

**Chọn một trong hai cách cấu hình**, tránh vừa dùng auto-config vừa đăng ký một filter thứ hai không cần thiết. Nếu dùng annotation với Redis:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisHttpSession;

@Configuration
@EnableRedisHttpSession(
    maxInactiveIntervalInSeconds = 1800,
    redisNamespace = "orders:session"
)
public class SessionStorageConfiguration {
}
~~~

Khi dùng Spring Boot và annotation có hiệu lực, auto-configuration phần SessionRepository có thể lùi lại theo nguyên tắc của framework; phải bảo đảm RedisConnectionFactory cùng dependencies sẵn sàng. Với cấu hình Boot tự động, có thể bỏ annotation và cấu hình các properties tương ứng. Cần đối chiếu property namespace theo phiên bản: ví dụ tài liệu Spring Session 3.5 dùng spring.session.redis.namespace, còn các hướng dẫn 4.x mới có thể dùng spring.session.data.redis.namespace.

### 8.3. Cấu hình Redis endpoint minh họa

Đối với Spring Boot 3.x dùng RedisConnectionFactory do Boot quản lý:

~~~properties
spring.data.redis.host=redis.internal.example
spring.data.redis.port=6379

# Ví dụ timeout ứng dụng; thời gian tối đa idle tính theo provider.
server.servlet.session.timeout=30m
~~~

Đây chỉ là ví dụ staging có host nội bộ. Production cần TLS, ACL/service identity, secret management, Redis topology (standalone/Sentinel/Cluster/managed), connect/read timeout và client pool/command timeout phù hợp. Không thêm password hoặc token thật vào đoạn properties này, và không mặc định cổng 6379 đã có TLS.

### 8.4. Servlet code vẫn dùng HttpSession API

~~~java
package com.example.orders;

import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import java.io.IOException;

public final class CartServlet extends HttpServlet {
    @Override
    protected void doPost(HttpServletRequest request,
                          HttpServletResponse response) throws IOException {
        // Lưu ID tối thiểu, không đặt entity hoặc JDBC Connection vào session.
        String cartId = request.getParameter("cartId");
        if (cartId == null || !cartId.matches("[A-Za-z0-9-]{1,64}")) {
            response.sendError(400);
            return;
        }

        // Quyền truy cập cartId cần được xác thực theo user; regex không đủ.
        // Chỉ tạo session sau khi dữ liệu đầu vào cơ bản đã hợp lệ.
        HttpSession session = request.getSession(true);
        session.setAttribute("cartId", cartId);
        response.setStatus(204);
    }
}
~~~

Code trên là ví dụ minh họa cách API HttpSession không phải thay đổi khi filter đã tích hợp đúng. Nó **không phải ví dụ hoàn chỉnh về authentication/authorization**: application cần xác minh người dùng sở hữu cartId trước khi lưu hoặc thao tác giỏ hàng.

Trong Tomcat native Manager, setAttribute tác động tới session của container; khi Spring Session Filter hoạt động, cùng lời gọi được repository quản lý. Vì thế phải kiểm chứng filter được đăng ký đúng thứ tự, áp dụng cho endpoints/dispatcher types cần thiết và không có một session manager cạnh tranh.

### 8.5. Nhận diện cookie khi migration

Tomcat native thường dùng JSESSIONID; ví dụ Spring Session mặc định có thể dùng SESSION, nhưng tên cookie có thể được cấu hình lại. Khi chuyển mô hình:

- Nếu cookie name/path/domain thay đổi, browser có thể có hai cookie khác nhau.
- Một client đã đăng nhập bằng session local có thể bị yêu cầu đăng nhập lại vì external repository chưa có record tương ứng.
- Chỉ copy tên cookie cũ không tạo nội dung session bên ngoài một cách thần kỳ.
- Cần chuẩn bị session rotation, session fixation protection, CSRF token semantics và cookie cleanup.

Không log giá trị cookie thực khi test migration. Chỉ ghi cookie name, flags, domain/path và kết quả xác thực một cách an toàn.

## 9. RedisSessionRepository, Indexed Repository và session lifecycle

Theo tài liệu Spring Session Data Redis:

| Lựa chọn | Mục tiêu | Điểm lưu ý |
|---|---|---|
| RedisSessionRepository | Lưu và tìm session theo ID; không indexing phong phú | Đơn giản hơn, thường dùng cho cơ chế session thông thường |
| RedisIndexedSessionRepository | Bổ sung index và event-handling để tìm sessions theo thuộc tính/principal | Thêm bộ nhớ/chi phí indexes, phụ thuộc keyspace notifications và topology |

Ví dụ một tính năng “đăng xuất tất cả thiết bị” thường cần tìm mọi session của một principal; indexed repository có thể hỗ trợ, nhưng **không** biến index thành nguồn sự thật cho trạng thái quyền truy cập.

Tài liệu hiện hành lưu ý RedisIndexedSessionRepository trong một số cách dùng Redis Cluster chỉ subscribe event từ một node, có thể dẫn đến index cleanup thiếu. Cần kiểm tra đúng phiên bản repository, Redis topology, keyspace notification config và hành vi expiration trước khi dựa vào events để đảm bảo logout/revocation.

### 9.1. Event không phải lời hứa chạy chính xác thời điểm TTL

Redis có cơ chế expire key, nhưng thời điểm expired keyspace event xuất hiện không nhất thiết đúng từng mili giây khi key không được truy cập. Spring Session có cơ chế bổ sung để hỗ trợ theo dõi expiration events. Dù vậy, các event dùng cho cleanup hoặc notification **không được coi là đồng hồ tuyệt đối để authorize request**.

Mỗi lần truy cập session phải kiểm tra nó còn hợp lệ theo repository policy; một webhook/event đến trễ không được mở lại phiên đã hết hạn.

### 9.2. FlushMode, SaveMode và mutability

Trong Spring Session Redis, các khái niệm quan trọng gồm:

- FlushMode.ON_SAVE: ghi thay đổi khi repository save session, trong web flow thường gần lúc response commit.
- FlushMode.IMMEDIATE: cố gắng ghi sớm khi create/setAttribute, đổi lấy nhiều round trips hơn và các đánh đổi concurrency.
- SaveMode.ON_SET_ATTRIBUTE: theo dõi những attributes được set, thay vì tự phát hiện mọi mutation sâu trong object graph.

Không giả định “chỉnh một field trong một object đã lấy ra bằng getAttribute” luôn kích hoạt persistence:

~~~java
// Ví dụ rủi ro với mutable object:
Cart cart = (Cart) session.getAttribute("cart");
cart.addItem(item);              // Chưa chắc repository nhận ra thay đổi.
// Không gọi session.setAttribute("cart", cart).
~~~

Trong nhiều repository, phải gọi setAttribute lại hoặc thiết kế các immutable values để việc ghi trở nên rõ ràng. Lưu cartId và quản lý giỏ hàng bằng database riêng thường giảm rủi ro này.

### 9.3. Serializer mặc định và compatibility

Spring Session Redis có thể dùng Java serialization cho session attributes theo cấu hình mặc định; một custom RedisSerializer có thể chuyển sang định dạng khác như JSON. Không tự giả định chuyển sang JSON là không còn vấn đề bảo mật/version: JSON có type metadata tùy serializer, custom class registration và lỗi tương thích schema.

Các session attrs ở Redis được đọc bởi nhiều Tomcat versions trong rolling deployment, vì vậy những thay đổi class package/field/type phải được kiểm thử **theo cả hai chiều** giữa phiên bản WAR cũ và mới.

## 10. Thiết kế vòng đời session: idle timeout, TTL và hard expiry

External store có thể làm vấn đề expiration trở nên **phân tán**: browser giữ cookie, Tomcat có HttpSession semantics, repository có lastAccessedTime và Redis/database có cơ chế TTL/cleanup.

### 10.1. Những đồng hồ khác nhau

| Thời hạn | Ý nghĩa | Nơi xử lý thường gặp |
|---|---|---|
| Idle timeout | Session hết hạn sau một khoảng không được truy cập | Servlet SessionRepository/Manager |
| Storage TTL | Key/row bị expire/xóa theo policy store | Redis expire hoặc database cleanup |
| Cookie Max-Age/Expires | Browser ngừng gửi cookie hoặc xóa cookie theo policy | Browser |
| Absolute session lifetime | Dù còn hoạt động, sau một mốc vẫn yêu cầu đăng nhập lại | Authentication/application policy |
| Authentication credential lifetime | Token/Principal/SSO assertion hết hạn | Identity provider/security framework |
| CSRF token lifetime | Token gắn với session hoặc policy riêng | Security framework |

Một cookie còn sống nhưng record đã expire → không có session hợp lệ để khôi phục. Một record Redis còn tồn tại nhưng authentication đã bị thu hồi → không được tiếp tục cấp quyền chỉ vì lookup có dữ liệu.

### 10.2. Ví dụ idle TTL 30 phút

~~~text
T0 = 09:00:00    Session S tạo, idle timeout=30 phút
T1 = 09:10:00    Request hợp lệ truy cập session
T2 = 09:39:00    Request kế tiếp: session có thể còn hợp lệ
T3 = 10:20:00    Không có request trong hơn 30 phút:
                 S phải bị coi đã hết hạn theo repository policy
~~~

Các mốc chỉ minh họa. Thời điểm lastAccessedTime được cập nhật có thể khác nhau theo provider và cấu hình; không dùng một chuỗi thời gian giả định làm SLA expire chính xác từng giây.

### 10.3. Sliding idle timeout làm phát sinh chi phí ghi

Muốn phiên duy trì khi người dùng hoạt động, hệ thống phải biết session đã được truy cập và cập nhật thời điểm hết hạn tương ứng. Tùy thư viện, việc này có thể dẫn đến một Redis command hoặc một tập commands ngay cả trên request chỉ đọc.

Khi thiết kế capacity, đừng chỉ đếm số lần setAttribute; hãy đo **số Redis operations thực tế trên mỗi HTTP request**, bytes transferred, write amplification và command latency.

### 10.4. Absolute lifetime và phiên đăng nhập dài ngày

Đối với chính sách yêu cầu reauthentication sau tối đa 8 giờ, không đủ chỉ đặt idle timeout=30m nếu mỗi request liên tục gia hạn session. Hãy lưu creation/authentication time và áp dụng hard expiry riêng. Hành vi cụ thể phải được xây vào authentication framework; Tomcat HttpSession mặc định chỉ có idle timeout.

### 10.5. Expiration race

Hai request đồng thời:

~~~mermaid
sequenceDiagram
    participant A as Request A / Tomcat A
    participant R as Session repository
    participant B as Request B / Tomcat B
    A->>R: Read session S at t0
    B->>R: Session S expires / invalidated
    A->>R: Save stale S at t1
    Note over A,R: Repository phải xác định hành vi khi save sau expiry/invalidate
~~~

Một implementation không kiểm soát có thể vô tình ghi lại dữ liệu sau invalidate. Cần dùng session repository có semantics đã được kiểm chứng, cơ chế version/tombstone hoặc thao tác atomic phù hợp với threat model. Không chỉ trông chờ Redis EXPIRE giải quyết mọi race.

## 11. Lost update và concurrent requests: nút thắt tính nhất quán

Trong một browser, nhiều HTTP requests được gửi đồng thời là bình thường (AJAX, fetch, multiple tabs, HTTP/2 multiplexing). Không thể dựa vào “cùng user đi qua một session” để chắc chắn chỉ có **một request sửa session tại một thời điểm**.

### 11.1. Kịch bản hai nodes ghi đè nhau

Session ban đầu:

~~~json
{"cartCount":1,"locale":"vi"}
~~~

Diễn tiến:

~~~mermaid
sequenceDiagram
    participant A as Tomcat A
    participant R as Shared session store
    participant B as Tomcat B
    A->>R: READ S => cartCount=1, locale=vi
    B->>R: READ S => cartCount=1, locale=vi
    A->>A: cartCount = 2
    B->>B: locale = en
    A->>R: SAVE S => cartCount=2, locale=vi
    B->>R: SAVE S => cartCount=1, locale=en
    Note over R: cartCount=2 có thể bị mất nếu ghi đè toàn bộ record
~~~

Nếu repository viết lại toàn bộ object snapshot bằng last-write-wins, update của A có thể mất. Nếu repository chỉ ghi các attributes thực sự thay đổi, hai request sửa **hai thuộc tính khác nhau** có thể tránh được xung đột đó, nhưng **không** bảo đảm mọi sửa đổi cùng attribute hoặc object mutable sẽ an toàn.

### 11.2. Các mô hình nhất quán có thể chọn

| Phương án | Ưu điểm | Nhược điểm |
|---|---|---|
| Last-write-wins | Dễ triển khai, nhanh | Lost updates trong các races |
| Ghi delta theo từng attribute | Giảm xung đột attributes không liên quan | Vẫn xung đột khi cùng attribute |
| Optimistic locking/version/CAS | Phát hiện conflict | Cần retry/merge và xử lý HTTP semantics |
| Atomic increment/set operations | Chính xác cho counter/set tại store | Cần thiết kế riêng theo kiểu dữ liệu |
| Per-session distributed lock | Có thể serialize writers | Lock contention, TTL lease, orphan lock, latency |
| Đẩy mutable business state sang DB | Có transaction/index/consistency phù hợp | Thêm bước query, schema và nghiệp vụ |

Không phải mọi session attribute đều cần serializable transactions; nhưng các trạng thái như checkout, balance, quyền truy cập, đặt vé hoặc thanh toán **không nên** dựa vào một HashMap trong session làm hệ thống giao dịch chính.

### 11.3. Session attribute thay đổi sâu

~~~java
Cart cart = (Cart) session.getAttribute("cart");
cart.incrementQuantity(sku);
// Một repository theo dõi setAttribute có thể không biết cart đã đổi.
~~~

Giải pháp có thể là immutable cart snapshot và setAttribute rõ ràng, hoặc chuyển cart sang database và session chỉ lưu cartId. Với concurrency cao, phương án thứ hai thường cho phép áp dụng transaction/idempotency theo nghiệp vụ chính xác hơn.

### 11.4. Trong-flight request và logout

Request A đọc session lúc t0. Request B logout/invalidate ở t1. Nếu A tiếp tục thực thi privileged action tại t2 chỉ dựa vào trạng thái đã đọc trước logout, việc xóa Redis key không tự hủy transaction đang chạy.

Với các tác vụ nhạy cảm cần kiểm tra lại authorization tại điểm thực hiện, dùng revocation state hoặc policy từ nguồn đáng tin và không coi một session snapshot cũ là chứng cứ quyền vĩnh viễn.

### 11.5. Session store không tạo distributed transaction cho business DB

Ví dụ đặt hàng:

~~~text
1. Application thay đổi session.cartStatus = "paid"
2. Application ghi payment vào database
3. Một bước commit thành công, bước khác thất bại
~~~

Việc Redis lưu session riêng và database ghi order riêng không tự thành một transaction atomic hai hệ thống. Sử dụng transaction/outbox/idempotency và nguồn trạng thái nghiệp vụ chính thức thay vì cố bảo đảm tính đúng của thanh toán bằng session attributes.

## 12. Lợi ích failover và các cửa sổ mất dữ liệu

Việc một Tomcat node chết không nhất thiết làm mất session khi có shared repository. Tuy nhiên, session availability thực tế phụ thuộc cả **node app, mạng, store primary, replicas và quá trình xác nhận ghi**.

### 12.1. Phân biệt RTO và RPO

- **RTO (Recovery Time Objective):** Mất bao lâu để người dùng có thể tiếp tục phục vụ sau sự cố.
- **RPO (Recovery Point Objective):** Có thể mất tối đa bao nhiêu dữ liệu/updates gần nhất.

Ví dụ: Tomcat A chết, LB chuyển request sang B sau vài giây (RTO ngắn). Nếu Redis primary trước đó trả ACK ghi nhưng replica chưa nhận bản ghi và sau đó failover, cart/session attr gần nhất có thể bị mất (RPO không bằng 0).

### 12.2. Redis replication mặc định không đồng bộ

Redis replication thông thường là asynchronous. Theo tài liệu Redis, ngay cả WAIT giúp giảm khả năng mất acknowledged writes cũng không biến cluster thành một hệ thống strong-consistency tuyệt đối trong mọi failover.

Do đó:

- Đừng viết cam kết “Redis Cluster bảo đảm mọi session update không bao giờ mất”.
- Cần thử failover thực và xác định cửa sổ lost updates chấp nhận được.
- Với trạng thái không thể mất (payment, booking), database transaction/event log mới là nguồn sự thật.
- Nếu session chỉ có auth context tạm và UI preference, một mức mất nhỏ có thể chấp nhận được theo policy.

### 12.3. External store có thể thành single point of failure

Nếu cả Tomcat A và B đều cần Redis cho mỗi request, một Redis endpoint không HA bị chết sẽ ảnh hưởng **cả hai node**. Kiến trúc hai Tomcat nodes trước một Redis đơn lẻ chưa phải HA end-to-end.

~~~mermaid
flowchart TB
    A["Tomcat A"]
    B["Tomcat B"]
    S["Single Redis instance"]
    A --> S
    B --> S
    S --> F["Failure: các request cần session đều bị ảnh hưởng"]
~~~

Ngay cả Redis HA cũng có failover delay, network partition, DNS/endpoint update và client retry behavior. Nên đo RTO/RPO thực bằng chaos/fault injection, thay vì chỉ xem topology diagram.

### 12.4. Multi-region latency và consistency

Lưu session ở một region xa app sẽ cộng thêm network RTT vào request path. Multi-region active-active với ghi cùng session từ hai region còn cần giải quyết ordering, conflict resolution và session ID ownership.

Không tự nhân bản một Redis primary ở hai vùng rồi cho phép ghi song song mà không có consistency model. Nếu mỗi vùng có repository riêng, phải quyết định policy stickiness, replication lag, conflict handling hoặc chấp nhận reauthentication khi vùng failover.

## 13. Khi session store lỗi: fail closed hay degrade?

Đây là quyết định quan trọng nhất về bảo mật và tính sẵn sàng.

### 13.1. Ba loại request

| Request | Cần session? | Khi Redis/DB session store lỗi |
|---|---|---|
| /health/live đơn giản | Không cần | Có thể vẫn trả OK nếu process khỏe |
| Public catalog đọc dữ liệu công khai | Có thể không cần | Có thể phục vụ khi thiết kế tách khỏi session |
| /account, /checkout, /admin | Thường cần auth/session | Không được tự cho phép request dựa vào state chưa xác minh |

Một thiết kế tốt tách health liveness, readiness và các endpoint không cần session. Không bắt buộc mọi request đều tạo phiên mới bằng request.getSession(true), vì làm tăng tải external store và tạo session không cần thiết.

### 13.2. Không fallback âm thầm sang session local khi store mất

Anti-pattern:

~~~text
try:
  session = RedisSessionRepository.find(id)
catch RedisTimeout:
  session = localMap.get(id)      # Nguy hiểm nếu auth đã bị revoke ở node khác
~~~

Fallback local có thể tạo stale auth state, session divergence, inconsistent logout và lost updates sau reconnect. Nếu có offline-mode/circuit breaker, phải được thiết kế rõ với policy bảo mật, phạm vi chức năng rất giới hạn và thời gian sống riêng, **không phải** một catch-all cho mọi thao tác có quyền.

### 13.3. HTTP status phản ánh loại lỗi

Nếu store không kết nối được, đây thường là **sự cố hạ tầng**, không phải bằng chứng cookie/session đã hết hạn. Khi request không thể xác minh phiên, hệ thống có thể trả 503 hoặc phản hồi lỗi tương ứng theo API contract, thay vì tự động kết luận user sai mật khẩu hoặc xóa mọi cookie.

Nếu repository xác nhận không còn session (đã hết hạn/invalid), 401 hoặc redirect login có thể phù hợp với giao diện và security framework. Phải phân biệt **not found** với **store unavailable**.

### 13.4. Timeout budget và circuit breaker

Ví dụ ngân sách request:

~~~text
Proxy end-to-end timeout: 3.0 s
App expected business processing: 2.0 s
Session store connect timeout: 0.2 s (minh họa)
Session store command timeout: 0.3 s (minh họa)
Retries: giới hạn; không retry ẩn vượt deadline request
~~~

Giá trị chỉ là ví dụ. Tối ưu timeout phải dựa trên p99 latency, network RTT, Redis failover behavior và request SLO. Nếu mọi request đều đợi 10 giây khi Redis down, có thể nhanh chóng giữ hết Tomcat workers dù CPU thấp.

Không retry vô hạn hoặc nhân tải lên Redis đang phục hồi. Cần exponential backoff + jitter cho reconnect client, giới hạn concurrent requests vào store và circuit breaker/bulkhead khi phù hợp.

## 14. Chi phí hiệu năng: bộ nhớ đổi lấy network I/O

### 14.1. Một session operation có thể tạo nhiều network round trips

Với local HttpSession, getAttribute/setAttribute thường thao tác trong memory JVM. Khi lưu ngoài:

~~~text
Request incoming
  -> Session ID resolved
  -> Query session store (network)
  -> Deserialize attributes
  -> Business logic
  -> Serialize changed data
  -> Save/update/TTL refresh (network)
  -> Response
~~~

Không phải framework nào cũng thực hiện đủ hai network trips ở mọi request; một số cache trong request, batch updates hoặc tối ưu delta. Vì vậy phải **đo protocol commands thực** thay vì suy từ sơ đồ.

### 14.2. Công thức ước lượng sơ bộ

Giả sử:

- R = số HTTP requests mỗi giây có dùng session.
- q = số operations tới session store trên mỗi request.
- s = bytes đọc/ghi trung bình mỗi operation tính cả metadata.

Khi đó:

~~~text
Store operations/s ~ R × q
Network payload bytes/s ~ R × q × s
~~~

Ví dụ giả định R=2.000 requests/s và q=2 operations/request → khoảng 4.000 operations/s, **chưa tính** login/logout, TTL housekeeping, replication, reconnect và các lệnh trong Redis client pipeline.

Mỗi store operation cũng dùng CPU để encode/serialize và có latency tail. Nếu Redis p99 tăng, request p99 của Tomcat có thể tăng ngay cả khi Tomcat CPU còn dư.

### 14.3. Ước lượng dung lượng phiên

Với N=500.000 active sessions và payload serialization trung bình 4 KiB:

~~~text
Logical serialized payload = 500000 × 4096 bytes
                           = 2,048,000,000 bytes
                           ≈ 1.91 GiB
~~~

Đây **chưa phải tổng RAM Redis**. Cần cộng overhead key/hash/index, allocator fragmentation, replication buffers, persistence, expire tracking, peak concurrency và overhead của client/connection pools. Dữ liệu session tăng lên trong một ngày cao điểm có thể vượt con số trung bình này rất nhiều.

### 14.4. Mục tiêu cân bằng

| Muốn tối ưu | Cách điều chỉnh | Rủi ro |
|---|---|---|
| Latency thấp | Giảm payload, đặt Redis gần app, pipelining hợp lý | Local cache stale, khó invalidation |
| Storage cost thấp | TTL hợp lý, giảm attributes, expire không cần thiết | Logout/expiring quá sớm nếu tính sai |
| Ghi ít | Delta saves, on-save flush | Mất updates chưa flush khi crash |
| Read nhiều nhanh | Cache tại app trong phạm vi request | Cache coherence và data freshness |
| Availability cao | Redis HA/replication/multi-zone | Failover loss, operational complexity |
| Consistency mạnh hơn | Version/CAS/transaction cho state quan trọng | Latency/retry contention tăng |

Không dùng một con số maxConnections/Redis pool size cho mọi ứng dụng. Cần capacity test theo session creation, read-only request, mutation rate, peak login, expire burst và failover.

## 15. Serialization và tương thích class qua nhiều WAR version

Khi lưu object Java vào session ngoài container, các nodes cần biến object thành bytes và đọc lại chúng. Điều này liên quan đến Java class identity, serialVersionUID, dependency versions, custom serializers và tính bảo mật của dữ liệu được deserialize.

### 15.1. Những object không nên cất trong session

- JDBC Connection, DataSource object hoặc EntityManager/Session của ORM.
- Thread, ExecutorService, Socket, InputStream, ServletRequest/ServletResponse.
- Object chứa API client với credential hoặc references tới Spring ApplicationContext.
- Hibernate lazy proxies và entity graph lớn chưa được load hết.
- Các model class đổi phiên bản quá nhanh mà không có schema compatibility.
- User principal object chứa secret/privilege snapshot không được kiểm tra lại.

Không có nghĩa cứ implements Serializable là nên lưu. Một object serializable vẫn có thể quá lớn, chứa dữ liệu nhạy cảm, hoặc không còn hợp lệ sau WAR redeploy.

### 15.2. Java serialization và rủi ro version

Ví dụ bản WAR v1:

~~~java
public final class CheckoutState implements java.io.Serializable {
    private static final long serialVersionUID = 1L;
    private String currency;
    private long totalCents;
}
~~~

WAR v2 thay class thành kiểu dữ liệu khác, đổi package, đổi serialVersionUID hoặc loại bỏ field. Node B chạy v2 đọc session do node A v1 ghi có thể gặp InvalidClassException, ClassNotFoundException hoặc object hợp lệ về mặt binary nhưng không còn đúng nghiệp vụ.

Quy trình rolling deployment phải thử cả:

~~~text
v1 WRITE -> v1 READ
v1 WRITE -> v2 READ
v2 WRITE -> v1 READ  (vì v1 vẫn còn nhận request khi rollout)
v2 WRITE -> v2 READ
~~~

Không chỉ thử chiều v1 sang v2. Khi rollback, v1 phải xử lý được state mới nhất mà v2 đã ghi hoặc có kế hoạch clear/migrate session có kiểm soát.

### 15.3. Schema nhỏ và ổn định hơn object graph

Thay vì serialize toàn bộ Cart entity:

~~~json
{
  "schemaVersion": 2,
  "cartId": "c-001",
  "locale": "vi",
  "authTime": 1790000000
}
~~~

Giữ một bộ primitive/ID có schema version và logic migration rõ ràng. Đây là cấu trúc minh họa, không phải khuyến nghị lưu authTime làm nguồn quyền duy nhất. Cart thực nằm ở database có transaction, kiểm tra quyền sở hữu theo user ở mỗi thao tác.

### 15.4. JSON không tự hết rủi ro

Custom JSON serializer cần cấu hình type allowlist/known DTOs, giới hạn kích thước, xử lý unknown fields, backwards compatibility và security. Tùy thư viện, polymorphic type metadata cho arbitrary classes có thể làm bề mặt deserialization nguy hiểm hơn. Không bật default typing mở rộng chỉ để “parse được mọi object Java”.

Nếu dùng Java serialization, phải kiểm soát nguồn bytes, class filtering và thư viện được nạp. Redis key mà attacker có thể ghi không được coi là dữ liệu đã tin cậy chỉ vì nằm phía server.

### 15.5. Classloader sau redeploy

Tomcat mỗi WAR Context có classloader riêng. Một phiên được serialize bằng class trong WAR v1, khi WAR được redeploy v2 phải deserialize bằng các classes tương thích của v2. Nếu một shared library ngoài container giữ references tới old webapp classloader, có thể xảy ra memory leak.

Đừng dùng static global Map trong JAR ở $CATALINA_BASE/lib để “cache sessions” của WAR qua nhiều lần deploy: nó vừa phá ranh giới scope vừa có thể giữ object cũ không giải phóng.

## 16. Cookie, session fixation và quản trị bảo mật

### 16.1. Session cookie là credential

Cookie chứa session ID phải được bảo vệ:

| Thuộc tính | Mục đích |
|---|---|
| Secure | Browser chỉ gửi qua HTTPS đối với cookie có flag này |
| HttpOnly | Giảm khả năng JavaScript đọc cookie trực tiếp |
| SameSite | Hạn chế gửi cookie trong một số ngữ cảnh cross-site; không thay CSRF control |
| Path | Giới hạn path được browser gửi cookie |
| Domain | Phạm vi hosts có thể nhận cookie; đặt càng hẹp phù hợp càng tốt |
| Max-Age/Expires | Chính sách lưu cookie trên browser; không thay server TTL |

Ví dụ ý tưởng:

~~~http
Set-Cookie: SESSION=opaque-random-value; Path=/orders; Secure; HttpOnly; SameSite=Lax
~~~

Cookie trên chỉ là ví dụ trình bày flags, **không chứa session ID thật** và không áp dụng nguyên trạng cho mọi login flow. Với SSO cross-site hoặc iframe, SameSite policy có thể cần thay đổi, nhưng phải đánh giá CSRF và các yêu cầu HTTPS tương ứng.

### 16.2. Session fixation sau login

Khi người dùng chuyển từ anonymous sang authenticated, cần rotation/change session ID theo security framework/Servlet API, như HttpServletRequest.changeSessionId() trong mô hình container phù hợp. Với external repository, phải xác minh cơ chế đổi ID, xóa ID cũ và event propagation hoạt động đúng.

Không chấp nhận session ID do client tự chọn làm ID mới không kiểm tra; server/framework phải tạo identifier có độ ngẫu nhiên đủ mạnh và không dự đoán được.

### 16.3. Logout và revocation

Đăng xuất cần:

1. Invalidate session và xóa/từ chối record theo repository semantics.
2. Xóa cookie browser theo đúng name/path/domain.
3. Thu hồi token/credential liên quan khi security architecture yêu cầu.
4. Ngắt hoặc thu hồi quyền ở các WebSocket connections và background tasks liên quan.
5. Có cơ chế xử lý request đang chạy với session snapshot cũ.

Đừng coi việc Redis key tự expire sau 30 phút là cách xử lý logout ngay lập tức.

### 16.4. Session ID không nên lộ qua logs và metrics

Không ghi session ID vào query string, URL path, metrics label, trace span name hoặc access logs công cộng. Nếu bắt buộc phải đối chiếu session giữa nodes trong incident, sử dụng correlation ID độc lập hoặc fingerprint một chiều có salt/secret theo quy trình nội bộ, với retention ngắn và quyền truy cập hẹp.

### 16.5. Tách session store khỏi cache và tenant khác

Sử dụng namespace/session key prefix cho từng ứng dụng và môi trường. Trong production, nên có ACL/credential riêng, quota/eviction policy và topology phù hợp; chỉ namespace khác **không phải tenant isolation ở tầng Redis security** nếu mọi ứng dụng vẫn chia sẻ quyền read/write toàn bộ database.

Khi cùng một Redis instance phục vụ nhiều ứng dụng, một app có quyền wildcard delete hoặc FLUSHDB có thể làm mất sessions của app khác. Không cho ứng dụng quyền xóa toàn bộ keyspace; áp dụng ACL và automation review.

## 17. Bảo mật đường truyền và dữ liệu trong external store

External session lưu dữ liệu mà có thể bao gồm thông tin quyền, user profile, trạng thái workflow và CSRF state. Không xem Redis là kho cache vô hại.

### 17.1. Network và authentication

- Redis/DB chỉ accessible qua private network, network ACL, security groups hoặc service mesh phù hợp.
- Dùng TLS cho traffic qua mạng không tin cậy; xác minh CA, hostname/certificate và credential.
- Sử dụng per-application service identity/ACL; không dùng shared admin account cho mọi WAR.
- Secrets được cấp qua secret manager hoặc cơ chế deploy được phê duyệt, có rotation.
- Không để Redis unauthenticated listener ra Internet hoặc lộ thông qua port-forward công khai.
- Trên Kubernetes, dùng network policies và quản lý persistent volume/backup encryption theo chính sách.

### 17.2. At-rest, backup và retention

Persistence snapshots/AOF hoặc database backups có thể chứa session attributes và credentials. Cần encrypt at rest nếu yêu cầu, RBAC khi backup/restore, retention phù hợp và quy trình xóa. Một session expired ở Redis **không có nghĩa mọi bản backup chứa dữ liệu phiên đã được xóa ngay**.

### 17.3. Không dùng raw Redis DEL tùy tiện trên production

Các lệnh quản trị:

~~~text
FLUSHALL
FLUSHDB
KEYS *
DEL <session-key>
~~~

có rủi ro cao nếu chạy trên shared production Redis. FLUSHALL/FLUSHDB xóa dữ liệu ngoài phạm vi, KEYS * có thể tiêu tốn tài nguyên trên keyspace lớn, DEL key sai có thể logout người dùng khác.

Trong incident, ưu tiên tooling/SessionRepository APIs đã giới hạn quyền. Nếu cần inspect keys, dùng cơ chế SCAN/metrics/query có kiểm soát, tránh in session payload hoặc cookie thật.

### 17.4. Deserialization trust boundary

Redis không phải tự nhiên là nguồn bytes an toàn nếu credentials bị lộ hoặc có dịch vụ khác cùng quyền ghi. Java serialization với object graph không tin cậy có thể dẫn đến rủi ro bảo mật. Cần theo dõi vulnerabilities và cấu hình allowlist/serializers của đúng phiên bản thư viện, không dùng default deserialization kiểu arbitrary class cho dữ liệu từ nguồn không đáng tin.

## 18. Redis HA, Sentinel/Cluster và những đánh đổi

### 18.1. Cách triển khai Redis khác nhau

| Topology | Ưu điểm | Rủi ro/trường hợp cần xét |
|---|---|---|
| Single Redis instance | Đơn giản, dễ thử | Một điểm lỗi, downtime/mất dữ liệu nếu không backup |
| Redis primary + replicas, quản lý failover | Có thể phục hồi khi primary lỗi | Asynchronous replication lag, promotion delay |
| Redis Sentinel | Tự động phát hiện/quản lý failover cho các deployment phù hợp | Client phải hiểu topology, không bảo đảm 0 data loss |
| Redis Cluster | Sharding + failover qua nhiều nodes | Slot routing, client support, partition behavior, cross-key ops |
| Managed Redis service | Giảm vận hành hạ tầng | Chi phí, service limits, region/quota, provider-specific behavior |

Không chọn Redis Cluster chỉ vì gọi là “cluster” khi workload chưa cần sharding và client/repository không phù hợp với slot constraints. Một Redis primary+replica có thể đáp ứng quy mô vừa, nhưng phải được test HA/RPO theo yêu cầu.

### 18.2. Async replication và RPO

Redis có replication mặc định asynchronous. Kịch bản:

~~~text
09:00:00.000  Tomcat A SAVE session S vào Redis primary
09:00:00.003  Primary trả response thành công
09:00:00.005  Primary chết trước khi replica nhận write
09:00:00.xxx  Replica được promote với version cũ của S
~~~

Các mốc giả định nhằm minh họa cửa sổ mất cập nhật. Không khẳng định mọi failover đều mất dữ liệu. Dùng WAIT hoặc cấu hình replica acknowledgement có thể giảm xác suất mất dữ liệu nhưng không tự tạo linearizability trong mọi partition/failover.

### 18.3. Eviction policy và session durability

Nếu Redis chạy như cache best-effort và eviction được phép loại key khi chạm memory limit, session có thể bị mất dù TTL chưa hết. Cần chọn eviction/memory policy tương thích yêu cầu: ví dụ noeviction để tránh xóa dữ liệu phiên ngoài ý muốn, nhưng khi memory đầy nó có thể **từ chối writes**, tạo outage. Không có policy miễn phí.

Phải đặt memory alarms, capacity headroom, key TTL và giới hạn kích thước session. Không chỉ tăng maxmemory khi có dấu hiệu leak/oversized attributes.

### 18.4. Keyspace expiration events có thể không bao phủ mọi topology

Nếu ứng dụng phụ thuộc Redis keyspace notifications để thu hồi WebSocket hoặc cleanup index, phải kiểm tra event subscription trên Sentinel/Cluster và phiên bản Spring Session. Các events có thể bị miss trong network partition, failover hoặc event consumer restart. Các hành động bảo mật cần một cơ chế xác minh độc lập thay vì chỉ dựa vào event notification.

### 18.5. Read replicas và stale data

Không tự chuyển session reads sang Redis replica chỉ để giảm tải primary nếu ứng dụng cần read-after-write. Replica lag có thể làm user nhìn thấy session cũ ngay sau login/logout hoặc thay đổi quyền. Đối với session authentication, consistency model phải được quyết định theo security requirement, không chỉ throughput.

## 19. Database làm session store: lợi và hại

Một ứng dụng có thể dùng database quan hệ làm nguồn lưu session, ví dụ Spring Session JDBC hoặc giải pháp Manager/Store tương thích. DB có thể cho transaction, backup/restore, monitoring và HA tooling đã quen thuộc.

### 19.1. Khi database là lựa chọn hợp lý

- Tải session thấp hoặc vừa, yêu cầu giữ state bền vững và dễ audit.
- Tổ chức đã có DB HA, backup và monitoring tốt.
- Cần transaction/locking strategy có semantics rõ hơn một cache đơn giản.
- Không muốn vận hành Redis service riêng.

### 19.2. Rủi ro đáng kể

- Mỗi request cần session có thể sinh SELECT/UPDATE, cạnh tranh với workload nghiệp vụ.
- Row locks, indexes, cleanup expired rows và vacuum/storage churn.
- Pool connections ở app có thể bị cạn do session operations.
- DB primary outage ảnh hưởng cả business data lẫn authentication sessions.
- Tables tăng nhanh, cần partition/retention/maintenance.
- Tăng write amplification nếu refresh lastAccessedTime quá thường xuyên.

### 19.3. Tomcat DataSourceStore khác Spring Session JDBC

Tomcat DataSourceStore là Store bên dưới PersistentManager và sử dụng serialized session payload theo schema của nó. Spring Session JDBC là SessionRepository riêng, có bảng/index/SQL semantics của Spring Session. Chúng **không đọc được dữ liệu của nhau mặc định** và không nên dùng chung một table/name như thể cùng format.

Trước khi chọn giải pháp, xác định owner framework, schema, transactional guarantees, TTL cleanup và migration support. Không chỉ đổi JDBC URL để “chuyển” session từ Tomcat Manager sang Spring Session.

## 20. Stateless tokens có loại bỏ nhu cầu session store?

Signed JWT/PASETO hoặc access token tự chứa claims cho phép các Tomcat nodes xác minh token bằng cùng trust/key infrastructure mà không phải lookup full session ở mỗi request. Tuy nhiên, **stateless không có nghĩa không có state ở đâu**.

### 20.1. Đánh đổi với server-side sessions

| Khía cạnh | External server-side session | Stateless access token |
|---|---|---|
| Kiểm tra trạng thái phiên | Lookup session store | Verify signature/claims local |
| Logout ngay lập tức | Xóa/revoke record và xử lý caches | Cần blacklist/revocation, short TTL hoặc server-side check |
| Quyền thay đổi | Có thể cập nhật repository và revalidate | Claims cũ tồn tại tới khi token expire nếu không check |
| Dữ liệu token bị đánh cắp | Session ID bị lạm dụng tới khi expire/revoke | Token bị lạm dụng tới khi expire/revoke |
| Thêm state nghiệp vụ | Dễ đặt trong session nhưng có chi phí | Thường để trong DB/cache riêng |
| Network calls mỗi request | Có thể cần truy vấn store | Không nhất thiết cho basic verification |
| Key management | Session ID entropy + store auth | Cryptographic signing/verifying keys, key rotation |

Không đổi session sang JWT chỉ để “khỏi Redis” nếu hệ thống vẫn yêu cầu revocation ngay lập tức, multi-device logout và high-freshness authorization. Khi đó cần revocation database/store hoặc thiết kế token lifetime ngắn và refresh flow có state.

### 20.2. Hybrid approach

Một kiến trúc thường hợp lý là access token ngắn hạn cùng refresh-token/session state phía server, hoặc chỉ đặt principal/session ID tối thiểu trong HttpSession và lưu workflow vào database. Cần đánh giá threat model và business requirements cụ thể.

Không truyền nhầm JWT hay session ID vào URL, browser localStorage không bảo vệ, log hoặc analytics. Phương án lưu credential phía client phải cân nhắc XSS/CSRF riêng.

## 21. Migration từ local session sang external store

Việc chuyển backend không chỉ là đổi datasource; phiên cũ trong RAM không tự biến thành Redis record. Migration phải có quyết định rõ về **người đang đăng nhập**, session cookie và khả năng rollback.

### 21.1. Kiểm kê trước khi chuyển

1. Ứng dụng dùng HttpSession ở các đường code nào? (authentication, cart, locale, CSRF, wizard...)
2. Session được tạo vô tình ở endpoints nào qua getSession(true)?
3. Những attributes nào đang lưu object lớn/không Serializable?
4. Có custom HttpSessionListener/HttpSessionAttributeListener không?
5. Có ứng dụng nào phụ thuộc vào Tomcat Manager trực tiếp qua JMX/internal API không?
6. Có Tomcat Cluster replication hoặc sticky jvmRoute đang bật không?
7. Các WAR versions có cùng serialization schema và cookie contract không?
8. Mức chấp nhận user phải đăng nhập lại trong migration là bao nhiêu?

### 21.2. Chọn một trong hai cách chuyển phiên cũ

**Cắt chuyển và yêu cầu đăng nhập lại.** Đơn giản, ít nguy cơ nạp nhầm state, nhưng ảnh hưởng trải nghiệm người dùng. Cần thông báo, chọn maintenance window và không làm thất lạc nghiệp vụ đang xử lý.

**Migrate/bridge có điều kiện.** Một adapter đọc phiên cũ từ local Manager hoặc một transitional store và tạo record mới ở shared repository. Cách này phức tạp hơn: phải kiểm soát auth, ownership, versioning, one-time migration, đồng bộ giữa nodes và tránh session fixation.

Không tự viết script đọc toàn bộ Java serialized HttpSession blobs rồi bulk insert Redis nếu không hiểu classloader, security context và serializer mới. Việc migrate cần thiết kế, thử nghiệm và audit riêng.

### 21.3. Chiến lược rollout an toàn

~~~mermaid
flowchart TD
    A["Inventory cookies/attrs/Manager hiện tại"]
    B["Thiết kế schema + SessionRepository contract"]
    C["Staging: 2 Tomcat nodes + store HA"]
    D["Canary app subset / có tính tương thích"]
    E["Đo login rate, errors, latency, Redis latency"]
    F{"Kết quả đạt?"}
    G["Rollout dần + drain old nodes"]
    R["Rollback hoặc sửa config trước mở rộng"]
    A --> B --> C --> D --> E --> F
    F -->|Có| G
    F -->|Không| R
~~~

Nếu dùng canary theo cookie/route, phải kiểm tra session ownership khi một client chuyển qua lại giữa old và new nodes. Một old node chỉ hiểu local session có thể không đọc được cookie SESSION của new stack; một new node có thể không đọc JSESSIONID cũ. Không trộn traffic cho cùng client giữa hai session schemes khi chưa có adapter hoặc quy tắc route rõ.

### 21.4. Rolling WAR deployment và backward compatibility

Trong khi rollout:

~~~text
Tomcat A: orders.war v1
Tomcat B: orders.war v2
Shared store: sessions do cả v1 và v2 đọc/ghi
~~~

Chỉ an toàn khi schema/serialized classes, security context format và attribute names tương thích. Một schema migration một chiều có thể khiến rollback v2→v1 thất bại. Chọn dữ liệu trong session nhỏ, ổn định và có versioning. Nếu phải breaking change, dùng namespace version riêng và migration/reauthentication plan thay vì trộn payload không tương thích.

### 21.5. Có thể bỏ sticky sessions không?

Về mặt **lấy session**, shared repository giúp một request đi tới node B vẫn có state, nên sticky không còn bắt buộc chỉ để tìm session. Nhưng một số workload vẫn có affinity vì WebSocket connection, local caches, expensive per-node state hoặc performance tuning.

Đừng tắt affinity mà không test:

- Request liên tiếp chuyển node.
- Concurrent requests đến hai nodes.
- CSRF/authentication flows.
- Session expiration and regeneration.
- Node drain/restart.
- Session mutation lost-update.

### 21.6. Rollback không được giả định dữ liệu không thay đổi

Khi rollback bản WAR hoặc SessionRepository:

- Bản cũ có đọc được state mới không?
- Cookie name và namespace có còn khớp không?
- Các user đã login trên new stack sẽ bị logout hay được chuyển tiếp?
- Quyền/role và CSRF tokens có được tái tạo an toàn không?
- Store schema có cần downgrade không, hay rollback chỉ application code?

Rollback plan phải được thử trên staging trước. Không dùng việc “đổi DNS về A” làm kế hoạch rollback hoàn chỉnh nếu A không đọc được session mới.

## 22. Monitoring external session ở hai tầng

Chỉ giám sát Tomcat currentThreadsBusy là không đủ. Cần telemetry của cả **HTTP application** và **session repository/backend**.

### 22.1. Application metrics đề xuất

| Metric | Loại | Ý nghĩa |
|---|---|---|
| session_lookup_total{result} | Counter | Số lần tìm session: hit/miss/error |
| session_lookup_duration_seconds | Histogram | Độ trễ đọc session |
| session_save_duration_seconds | Histogram | Độ trễ lưu/refresh session |
| session_create_total | Counter | Session được tạo mới |
| session_invalidate_total{reason} | Counter | Đăng xuất/revoke/timeout |
| session_deserialization_errors_total | Counter | Lỗi class/schema/payload |
| session_store_errors_total{operation} | Counter | Lỗi read/write/timeout/connection |
| session_payload_bytes | Histogram | Phân bố kích thước payload |
| http_request_duration_seconds | Histogram | SLO end-to-end gồm session lookup/save |
| http_auth_failure_total{category} | Counter | Phân biệt invalid session và store unavailable |

Các tên là **gợi ý**, không phải metrics Tomcat mặc định xuất sẵn. Instrument qua framework, session library hoặc code tương ứng. Không gắn raw session ID, user ID, email, cookie, key Redis hoặc auth token vào metric labels.

### 22.2. Store/Redis metrics

- Command throughput, p50/p95/p99 latency.
- Connected clients và connection pool active/wait/reject.
- Memory used, maxmemory, fragmentation, eviction count.
- Key count, expired/evicted keys, keyspace size và TTL distribution.
- Replication lag, replica state, failover count/duration.
- Timeout/error rate và network throughput.
- Persistence/AOF/RDB performance và disk utilization theo topology.

Nếu Redis dùng chung cho cache khác, phân biệt traffic/namespace của session khi thu telemetry, tránh quy mọi evictions hoặc CPU spike cho session.

### 22.3. Tomcat metrics vẫn quan trọng

Trong một store outage, nhiều HTTP request workers có thể cùng WAITING/BLOCKED ở Redis client future hoặc socket I/O. Tomcat currentThreadsBusy tăng, HTTP 5xx tăng, nhưng CPU Tomcat có thể thấp.

Khi đó cần kết hợp:

~~~text
Tomcat workers busy           -> Symptom
Redis client timeout          -> Direct dependency failure
Redis primary failover event  -> Infrastructure trigger
Session lookups failed        -> Affected functionality
HTTP p99 / 503 rate           -> User impact
~~~

Không tự tăng maxThreads chỉ vì thấy saturation. Nếu hàng trăm workers đang chờ Redis, tăng maxThreads có thể tạo thêm pressure lên store.

### 22.4. Logging và tracing

Một request trace có thể có:

~~~text
SERVER GET /orders
  INTERNAL authenticate-session
    CLIENT read session repository    40 ms
  INTERNAL load-cart
    CLIENT business DB query          30 ms
  INTERNAL update-session
    CLIENT write session repository   25 ms
~~~

Đây là ví dụ instrumentation tùy ứng dụng/framework. Trace của Spring Session/Redis không tự xuất hiện với mọi Java agent và phiên bản library. Nếu cần, instrument ranh giới repository an toàn, không tạo duplicate spans và không ghi session IDs/payloads trong attributes.

### 22.5. Những alerts đáng có

- Redis/session store p99 vượt latency budget liên tục.
- Tỷ lệ session store errors/read timeouts vượt ngưỡng.
- Evictions xảy ra trên namespace hoặc instance có session không được phép mất.
- Session miss rate tăng đột ngột sau rolling deploy/failover.
- De/serialization exceptions tăng sau cập nhật WAR.
- Replication lag/failover kéo dài.
- Login failures tăng **đồng thời** với session lookup errors.
- Tomcat request worker busy cao khi Redis client pending requests tăng.

Đừng alert chỉ vì session create count tăng vào giờ cao điểm; đặt ngữ cảnh theo request rate và expected login traffic.

## 23. Sáu tình huống sự cố và đánh đổi

### 23.1. Case A: Tomcat A đột ngột chết nhưng user vẫn đăng nhập

**Cấu hình:** hai Tomcat WAR cùng Spring Session Redis, LB không bắt buộc sticky, Redis HA.

**Diễn tiến:** user gửi request đến A; A đã lưu session ở Redis; A bị kill; request kế tiếp chuyển B; B đọc record còn tồn tại và sử dụng session.

**Điều cần xác minh:** session attributes vừa cập nhật có được commit chưa; Redis failover/TTL có giữ record không; auth credentials/keys đồng nhất; response in-flight bị gián đoạn cần retry idempotent.

Kết luận: external store giải quyết được một phần **app node failover** nhưng không bảo đảm request đang chạy trên A được hoàn tất hoặc trả đúng response.

### 23.2. Case B: Redis primary mất trước khi replicate

**Diễn tiến:** A lưu cartId mới, Redis primary ACK rồi chết; replica chưa nhận write, được promote. B đọc lại phiên cũ.

**Điểm học:** store HA không bảo đảm zero lost updates. Không đặt trạng thái thanh toán/order confirmation trong session làm nguồn sự thật; cần DB transaction, idempotency và business event log.

### 23.3. Case C: Logout thành công nhưng request khác vẫn làm việc

**Diễn tiến:** request A lấy authentication/session snapshot, request B logout xóa Redis key, request A đang tiếp tục một thao tác quan trọng.

**Điểm học:** invalidation không tự cancel in-flight work. Các thao tác nhạy cảm cần authorization tại thời điểm thực hiện, idempotency và/hoặc revocation checks theo policy.

### 23.4. Case D: Rolling deploy sinh nhiều InvalidClassException

**Diễn tiến:** Tomcat v1 lưu một Java object của class cũ; v2 đổi package hoặc serialVersionUID. Một phần traffic tới v2 làm deserialization fail.

**Điểm học:** test forward/backward schema và classloader, dùng primitive/DTO nhỏ, versioning hoặc migration. Cân nhắc giảm dữ liệu trong session thay vì serialize domain entities.

### 23.5. Case E: Redis vẫn sống nhưng Tomcat p99 tăng

**Diễn tiến:** Redis p99 tăng từ vài milliseconds lên hàng chục/hàng trăm ms khi login burst, network cross-AZ hoặc persistence overhead. Mỗi HTTP request đọc/refresh session khiến latency tăng.

**Điểm học:** external store nằm trên critical path; cần capacity/latency test, co-locate theo region/AZ policy, tối ưu payload/commands và connection pools. Không chỉ đo Redis availability “ping OK”.

### 23.6. Case F: Invalid session bị nhầm với backend outage

**Diễn tiến:** Redis timeout, app catch exception rồi coi là session expired, xóa cookie và redirect login mọi người. Khi Redis hồi phục, nhiều người bị logout và login storm càng tạo tải.

**Điểm học:** phân biệt missing/expired record với unreachable repository. Với endpoint cần session, phản hồi lỗi hạ tầng đúng contract thay vì thay đổi authentication state không có bằng chứng.

## 24. Kiểm thử failover và tính nhất quán trên staging

### 24.1. Ma trận kiểm thử

| Thử nghiệm | Thao tác | Kỳ vọng cần xác minh |
|---|---|---|
| Node failover | Kill Tomcat A sau commit session, chuyển request sang B | B đọc đúng record đã commit |
| Node drain | Stop accepting requests, đợi in-flight xong | Không mất login/trạng thái nghiệp vụ |
| Redis downtime | Tạm chặn Redis cho một nhóm app test | Endpoint auth fail closed, không fallback local |
| Redis failover | Trigger failover theo môi trường test | RTO/RPO đo được, client reconnect hợp lý |
| Concurrent sessions | Hai requests cùng session update khác attributes | Không mất update không mong muốn |
| Same-attribute race | Hai requests cùng sửa cart count | Có cơ chế conflict/atomic business update |
| Idle timeout | Không hoạt động quá TTL | Session bị coi hết hạn, cookie không tự đăng nhập lại |
| Logout/invalidation | Xóa session khi request khác đang hoạt động | Không có stale privilege không kiểm soát |
| Rolling WAR | Node v1/v2 đọc/ghi lẫn nhau | Schema compatible hoặc có policy cô lập |
| Store memory pressure | Giảm headroom trong staging | Alerts, không silent eviction nếu cần durability |
| Client retry storm | Redis tạm chậm/timeout | Rate/circuit breaker có giới hạn |
| WebSocket + logout | Revoke session có active WS | WS hoặc authorization state được thu hồi đúng |

### 24.2. Chạy qua hai nodes không sticky

Một bài test minh họa:

~~~text
1. Login qua Tomcat A, ghi cartId=C1 trong HttpSession.
2. GET /cart qua A: nhận C1.
3. Chuyển routing sang Tomcat B, giữ nguyên cookie.
4. GET /cart qua B: nhận C1.
5. PUT /cart qua B: đổi C2.
6. GET /cart qua A: nhận C2 sau khi update đã commit.
7. Stop A, tiếp tục qua B.
8. Kiểm tra session không bị sinh lại ngoài ý muốn.
~~~

Không dùng test này một mình để khẳng định consistency dưới concurrent requests hoặc Redis failover; nó chỉ là smoke test đường đi bình thường.

### 24.3. Test session serialization trước khi deploy

- Tạo session attr ở WAR v1, serialize qua repository.
- Đọc bằng WAR v2 và so field values/behavior.
- Ghi từ WAR v2, đọc lại bằng WAR v1 nếu cần rollback.
- Thử expired records và corrupted payloads có kiểm soát.
- Không dùng serialized payload chứa dữ liệu cá nhân thật trong fixture.

### 24.4. Test load và đo cost

Tạo traffic mix gần production:

~~~text
40% public requests không cần session
30% authenticated read-only requests
20% session attribute updates
10% login/logout/session creation
~~~

Đây là workload minh họa; phải thay theo traffic thực. Đo p99 Tomcat, Redis ops/request, bytes/request, connection pool occupancy, CPU/RAM của cả hai, login failure và miss rate. Test burst/expire/failover, không chỉ steady-state.

### 24.5. Test rollback

Trước rollout, thực sự chạy rollback v2→v1 trên staging trong khi Redis có records do v2 tạo. Xác minh cookie/session schema, CSRF, auth state và API behavior. Nếu breaking change bắt buộc người dùng đăng nhập lại, phải mô tả rõ và xin phê duyệt thay vì coi là sự cố ngẫu nhiên.

## 25. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân cần xem | Hành động ưu tiên |
|---|---|---|
| Login thành công ở A, sang B lại login | B không dùng cùng repository, cookie khác, state chưa flush | Kiểm tra filter/Manager, namespace, save timing, cookie |
| B thấy session nhưng thiếu attribute mới | Lost update, serializer, save mode, replica lag | Đối chiếu timing/version và write semantics |
| Mọi request auth 503 khi Redis down | Session store là dependency chung | Kiểm tra Redis HA, timeouts, app fail-closed behavior |
| App âm thầm tạo session mới khi Redis lỗi | Catch store exception như miss, getSession(true) quá rộng | Phân biệt lookup error với not found; dừng silent fallback |
| Redis key count tăng nhanh | Tạo session cho requests không cần, TTL sai, cleanup lỗi | Audit getSession(true), key TTL và expire metrics |
| Người dùng logout nhưng tab khác còn quyền | In-flight request, stale local cache, WS không revoke | Revalidate auth, invalidation propagation, test races |
| Sau deploy lỗi ClassNotFound/InvalidClass | Serializer class evolution không tương thích | So v1/v2, DTO schema và versions |
| Rollback v2→v1 làm người dùng logout | Session format/cookie thay đổi | Có schema compatibility hoặc planned reauth |
| Redis p99 cao, Tomcat CPU thấp | Network/store bottleneck | Đo Redis latency, pending client ops, Tomcat busy threads |
| Redis OOM/evictions | Payload lớn, quota thấp, cache/session chung | Memory sizing, namespace/ACL, eviction policy |
| Database session table phình to | TTL cleanup chưa chạy, query/index chưa tối ưu | Expired-row cleanup, indexes, retention |
| Một node không load được session | Sai Redis credentials/network/TLS, version lệch | So config theo node, cert, deployment version |
| Session events thiếu trên Redis Cluster | Keyspace notification/subscribe topology | Kiểm tra indexed repository version, event handling |
| Sticky sessions còn nhưng failover mất login | Chỉ có affinity, không có shared state | Rà soát chiến lược persistence/replication |
| Tomcat PersistentManager không save khi kỳ vọng | Sai Store, idle threshold, activity flags, class serialization | So Manager config với tài liệu, quan sát save/swap |
| Quá nhiều Redis commands trên request GET | TTL refresh, flush mode, session filter chạy mọi endpoint | Đo command rate, tách public endpoints, tối ưu |
| Cookie hiện hai tên JSESSIONID và SESSION | Migration Tomcat native → Spring Session | Kiểm tra resolver, Path/Domain/Max-Age và test logout |
| Tomcat cluster replication vẫn chạy ngoài dự kiến | Vẫn bật Cluster/DeltaManager bên cạnh session repository | Audit Manager/Filter source of truth |

### 25.1. Tìm lỗi từ đúng lớp

~~~mermaid
flowchart TD
    A["User mất session hoặc HTTP lỗi"]
    B{"Có session cookie đúng?"}
    C["Kiểm tra Cookie name/path/domain/Secure"]
    D{"Repository có truy cập được?"}
    E["Store outage/network/TLS/credential"]
    F{"Session record còn hợp lệ?"}
    G["TTL/eviction/invalidation/migration"]
    H{"Attributes deserialize được?"}
    I["Serializer/schema/rolling WAR version"]
    J["Kiểm tra concurrency và quyền nghiệp vụ"]
    A --> B
    B -->|Không| C
    B -->|Có| D
    D -->|Không| E
    D -->|Có| F
    F -->|Không| G
    F -->|Có| H
    H -->|Không| I
    H -->|Có| J
~~~

Một kết nối Redis TCP thành công không chứng minh session schema đúng; một cookie có mặt không chứng minh session còn ở store; một HTTP 200 ở node A không chứng minh B đọc cùng trạng thái. Chẩn đoán theo từng lớp và giữ đúng error categories.

## 26. Runbook khi Redis/session store ảnh hưởng đăng nhập

### Bước 1. Xác định sự cố có phải toàn cụm không

Kiểm tra nodes/instances, routes, tỉ lệ 401/403/503, login failures, session miss rate, timestamp deploy và Redis availability. Nếu chỉ một node lỗi, ưu tiên so app config/credential/TLS; nếu mọi node lỗi, ưu tiên shared dependency.

### Bước 2. Phân biệt miss và store error

Một session missing/expired khác một timeout, network error hoặc deserialization failure. Kiểm tra exception class và metrics; không xóa mọi cookie khi chưa có bằng chứng session thật sự hết hạn.

### Bước 3. Kiểm tra Redis/backend health

Xác định primary/replica roles, failover timeline, replication lag, memory/evictions, command p99, connected clients và permission denied. Với database, xem pool saturation, slow queries, locks và disk IO.

### Bước 4. Đọc application traces

Nếu đã instrument, xem session lookup/save durations, pending Redis commands và currentThreadsBusy. Không thu session payload/secret để điều tra. So p99 ứng dụng với p99 store.

### Bước 5. Xác minh cookie và repository configuration

Đọc tên cookie (không cần giá trị), Path/Domain/SameSite, session namespace, framework version, Redis TLS endpoint và filter registration ở từng node. Kiểm tra canary/rolling deploy có tạo hai session schemes không.

### Bước 6. Đánh giá fail-closed

Đảm bảo endpoints có quyền không được phục vụ bằng stale local state. Nếu hệ thống có public endpoints không cần session, có thể duy trì chúng mà không dùng Redis theo thiết kế sẵn. Phân biệt response 503 hạ tầng và 401 hết phiên.

### Bước 7. Giới hạn tác động khi phục hồi

Khi Redis failover hoặc đang khôi phục:

- Giới hạn retries và concurrent reconnects tới store.
- Có backoff/jitter cho clients hoặc worker reattempts.
- Không khởi động ồ ạt session migrations trên cùng datastore.
- Theo dõi login surge và bot/crawler traffic.
- Ưu tiên recovery theo SLO, không xóa session keys bừa bãi.

### Bước 8. Quyết định rollback hoặc drain nodes

Nếu root cause là WAR incompatible serializer, có thể rollback canary theo kế hoạch đã thử. Nếu store HA bị lỗi, rollback WAR không giúp nếu cả cũ và mới đều phụ thuộc store. Đánh giá failure domain để tránh thao tác vô hiệu.

### Bước 9. Xác minh end-to-end

Đăng nhập bằng test account, chuyển request A→B, kiểm tra session attr an toàn, logout/revoke, login lại, kiểm tra không có hàng loạt session reset ngoài ý muốn. Kiểm tra một tập representative requests chứ không chỉ ping Redis.

### Bước 10. Đóng incident

Ghi root cause, timeline, RTO/RPO thực tế, số phiên bị ảnh hưởng, schema/serializer issues, changes và các alert bổ sung. Không đưa cookie thật, serialized session data hoặc keys chứa user identifiers vào ticket không có quyền.

## 27. Cách chọn kiến trúc theo yêu cầu

Không có một đáp án phù hợp mọi ứng dụng. Một tiêu chí ra quyết định:

| Yêu cầu | Phương án thường cần đánh giá |
|---|---|
| Ứng dụng đơn node, logout sau restart chấp nhận được | Local StandardManager |
| Nhiều nodes, mỗi user sticky, node failure có thể yêu cầu login lại | Sticky local sessions |
| Cụm Tomcat nhỏ, session serializable, cần replication | DeltaManager/BackupManager |
| Cần persistence qua reload/shutdown và swap idle session | PersistentManager + phù hợp Store |
| Nhiều app nodes, muốn session share độc lập node | External SessionRepository Redis hoặc JDBC |
| Cần gỡ hết server-side session lookup cho nhiều requests | Stateless access tokens, với revocation tradeoff |
| Nhiều vùng địa lý active-active | Region-specific session ownership/consistent store strategy và explicit conflict model |
| Mức bảo mật đòi revoke ngay | Server-side revocation checks/session repository, không chỉ JWT dài hạn |
| Số session cực lớn, attrs nhỏ, latency thấp | Redis HA/managed service với capacity và failover testing |
| Tải nhỏ, đã có DB HA, không muốn Redis riêng | Session JDBC store có đo tác động lên business DB |

### 27.1. Câu hỏi kiến trúc phải trả lời trước khi chốt

1. Mất phiên sau crash có chấp nhận được không? Bao nhiêu % users?
2. Mục tiêu RTO/RPO khi app node và store node chết là bao nhiêu?
3. Traffic peak, mutation frequency và session payload size thực là bao nhiêu?
4. Có yêu cầu concurrent requests cùng session từ nhiều tab/devices không?
5. Có bắt buộc logout toàn bộ thiết bị ngay khi đổi mật khẩu hoặc khóa tài khoản không?
6. Mỗi rollout có tồn tại hai WAR versions cùng đọc một store không?
7. Có thể lưu dữ liệu nghiệp vụ vào DB và giữ session chỉ chứa IDs không?
8. Redis/DB session store được giám sát/backup/HA bởi ai?
9. Rủi ro data exposure từ serialization, backups và admin access thế nào?
10. Khi store lỗi, hệ thống phục vụ được những endpoint nào một cách an toàn?

Chỉ sau khi trả lời mới xác định có nên thay đổi session architecture, thay vì bắt đầu từ câu hỏi “Redis nên đặt port nào?”.

## 28. Checklist production

1. Đã định nghĩa session source of truth: Manager, SessionRepository hay application service.
2. Không bật cùng lúc các cơ chế duplicate session persistence/replication không chủ đích.
3. Mọi Tomcat nodes dùng cùng namespace/schema và cookie contract phù hợp.
4. Đã test node A→B với cùng session cookie khi không sticky.
5. Đã test crash-kill node sau commit và trước commit session update.
6. Đã test Redis/DB failover và ghi nhận RTO/RPO thực tế.
7. Backend session store không phải single point of failure không được giám sát.
8. Redis client kết nối đúng topology và có timeout/retry/bulkhead giới hạn.
9. Khi store lỗi, authenticated endpoints fail closed theo chính sách, không fallback local âm thầm.
10. Public endpoints không cần session tránh gọi getSession(true) ngoài ý muốn.
11. Session attributes nhỏ, không chứa Connection, Socket, InputStream, ORM graph hay secret.
12. Serialization có schema/versioning và policy bảo mật, không dùng untrusted arbitrary deserialization.
13. Đã test đọc/ghi hai chiều giữa phiên bản WAR cũ và mới trong rolling deploy.
14. Có kế hoạch rollback khi session schema hoặc cookie name thay đổi.
15. Cookie Secure/HttpOnly/SameSite/Path/Domain và CSRF/XSS policy đã được kiểm tra.
16. Login rotation/session fixation protection và logout/invalidation được kiểm chứng.
17. Authorization không dựa vĩnh viễn vào stale session privilege snapshot.
18. Idle TTL, absolute lifetime, storage TTL và cookie expiry nhất quán theo policy.
19. Không coi keyspace expired event là trigger bảo mật thời gian chính xác tuyệt đối.
20. Concurrent updates cùng session được kiểm thử, có conflict strategy cho data quan trọng.
21. Durable business state không chỉ lưu trong session, có transaction/idempotency ở DB.
22. Redis/cache eviction không vô tình loại sessions; noeviction cũng đã có overflow policy.
23. Replication lag, failover count, latency p99, evictions và memory được giám sát.
24. Session lookup/save errors, hit/miss ratio, payload size và session create rate được đo.
25. Metrics và logs không chứa raw session ID/cookie, Redis key chứa PII hoặc serialized payload.
26. Store ACL/TLS/private network, secrets rotation và backup encryption được kiểm tra.
27. Đã tính network ops/request, capacity peak và chi phí của session traffic.
28. Có giới hạn kết nối/buffer/queue để tránh Tomcat worker exhaustion khi Redis chậm.
29. Đã kiểm thử invalidate/revoke khi user có nhiều tabs/WebSocket.
30. Session lifecycle trong Spring Session/Manager phù hợp Tomcat và framework phiên bản thực.
31. Nếu dùng PersistentManager, đã kiểm tra Store schema, activity tracking, swap thresholds và restore.
32. Nếu dùng RedisIndexedSessionRepository, đã test indexes/keyspace notifications trên topology thực.
33. Không chia sẻ credential admin hoặc quyền FLUSHDB/FLUSHALL cho session application.
34. Có SLO/incident runbook để phân biệt store outage với session not found.
35. Đã test load, failover, migration, rollback và cleanup dưới traffic đại diện.

## 29. Kết luận

Lưu session bên ngoài Tomcat làm giảm sự phụ thuộc của phiên vào vòng đời một node ứng dụng, giúp load balancer chuyển traffic và mở rộng nhiều WAR instances linh hoạt hơn. Tuy nhiên nó không phải phép biến đổi miễn phí: mỗi request có thể chịu thêm network I/O, serialization và latency của session store. Store trở thành một dependency mới có thể gây outage cho toàn cụm nếu không có HA, timeout và cách xử lý lỗi đúng.

Các cơ chế Tomcat cũng không tương đương nhau. StandardManager giữ session local; DeltaManager/BackupManager replicate qua các Tomcat nodes; PersistentManager dùng Store để swap/persist state; Spring Session Redis/JDBC thay HttpSession ở tầng ứng dụng bằng repository bên ngoài. Mỗi lựa chọn có semantics của riêng nó về flush, failover, concurrent access, serialization và lifecycle.

**Nguyên tắc thiết kế:** giữ session nhỏ, dùng phiên bản dữ liệu tương thích, kiểm soát cookie và authentication, không đặt dữ liệu giao dịch quan trọng vào session, fail closed khi không xác minh được quyền, đo RTO/RPO trên cả app node lẫn store node. Chỉ tuyên bố có high availability sau khi đã thử lỗi thực và chứng minh các session flows vẫn đúng qua nhiều node.

## 30. Tài liệu tham khảo

- Apache Tomcat 10.1 — The Manager Component (StandardManager/PersistentManager/Stores): https://tomcat.apache.org/tomcat-10.1-doc/config/manager.html
- Apache Tomcat 10.1 — Clustering/Session Replication How-To: https://tomcat.apache.org/tomcat-10.1-doc/cluster-howto.html
- Apache Tomcat 10.1 — ClusterManager (DeltaManager/BackupManager): https://tomcat.apache.org/tomcat-10.1-doc/config/cluster-manager.html
- Apache Tomcat 10.1 — Cluster Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/cluster.html
- Apache Tomcat 10.1 — The Context Container: https://tomcat.apache.org/tomcat-10.1-doc/config/context.html
- Apache Tomcat 10.1 — JDBC DataSource Examples: https://tomcat.apache.org/tomcat-10.1-doc/jndi-datasource-examples-howto.html
- Jakarta Servlet 6.0 Specification: https://jakarta.ee/specifications/servlet/6.0/
- Spring Session — Spring Boot with Redis: https://docs.spring.io/spring-session/reference/guides/boot-redis.html
- Spring Session 3.5 — Redis Configurations: https://docs.spring.io/spring-session/reference/3.5/configuration/redis.html
- Spring Session — Redis Repository, Serialization, Indexed Events: https://docs.spring.io/spring-session/reference/configuration/redis.html
- Spring Boot 3.5 — Redis client and configuration: https://docs.spring.io/spring-boot/3.5/reference/data/nosql.html
- Redis — Replication and acknowledged-write limitations: https://redis.io/docs/latest/manual/replication/
- Redis — Cluster Specification and write safety: https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/
- OWASP — Session Management Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html
