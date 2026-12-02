# Khôi phục kết nối Java sau database failover trên Alibaba Cloud

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud, từ tài khoản, RAM, VPC, ECS, OSS, RDS đến container, serverless và tích hợp sự kiện; đồng thời thực hành kiến trúc an toàn, mở rộng, giám sát và kiểm soát chi phí. Bài thuộc chương **Tích hợp dịch vụ trong Java** tập trung vào một tình huống quan trọng: **ứng dụng Spring Boot/JDBC đang sử dụng ApsaraDB RDS hoặc PolarDB thì primary database chuyển sang node khác**.

Tình huống xuyên suốt: nền tảng học trực tuyến chạy `order-service`, `enrollment-service` trên **Alibaba Cloud Container Service for Kubernetes (ACK)**, lưu đơn hàng trong **ApsaraDB RDS for MySQL**. Primary lỗi hoặc được bảo trì, RDS promote secondary. **Endpoint RDS vẫn có thể giữ nguyên**, nhưng các **TCP/JDBC connections cũ có thể đứt, treo hoặc còn trỏ tới node không còn writable**. HikariCP phải phát hiện và thay physical connections; ứng dụng phải phân biệt lỗi kết nối với kết quả nghiệp vụ **không xác định** khi response `COMMIT` thất lạc.

Ba câu hỏi cần giải độc lập:

1. **Kết nối:** JVM/driver có resolve đúng hostname, lấy IP/backend mới và tạo physical connection tới **current primary** không?
2. **Khả năng phục hồi:** pool có loại stale connections, áp timeout/backoff và không tạo connection storm khi nhiều pods reconnect không?
3. **Tính đúng dữ liệu:** giao dịch đang chạy có được rollback, đã commit hay chưa rõ; làm sao tránh tạo **hai đơn hàng, hai lần thu tiền hoặc hai sự kiện ApsaraMQ** khi retry?

**Không có một cấu hình `autoReconnect=true` nào bảo đảm cả ba vấn đề.** MySQL Connector/J không khuyến nghị bật `autoReconnect` vì session state và transaction semantics có thể không nhất quán; ứng dụng nên xử lý `SQLException` ở transaction boundary, để pool quản lý physical connections và dùng idempotency/reconciliation cho nghiệp vụ.

> **Phiên bản và phạm vi:** Bài ưu tiên **ApsaraDB RDS for MySQL**, **MySQL Connector/J**, **Spring Boot/HikariCP**, mở rộng cho **PolarDB for MySQL** và lưu ý riêng **RDS for PostgreSQL**. Tài liệu RDS MySQL switchover cập nhật **28/09/2026**, RDS proxy persistent connections **12/10/2026**, PolarDB MySQL failover **15/09/2026**. Tham số, RTO, proxy support có thể thay đổi theo Region, edition, loại endpoint và phiên bản. Các con số cấu hình sau đây chỉ là **thí nghiệm lab**, không phải SLA hay benchmark đã thực hiện. Thời điểm soạn **29/11/2026**.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **automatic/manual failover**, database proxy switchover, planned maintenance, migration và cross-Region DR.
2. Giải thích tại sao **endpoint giữ nguyên không đồng nghĩa JDBC session không gián đoạn**, và IP backend có thể đổi.
3. Chọn đúng **RDS instance endpoint**, **PolarDB primary/cluster endpoint**, không hardcode IP hoặc node cũ.
4. Mô tả DNS, TCP, TLS, pool lease, SQL execution, query response và **commit-ACK loss**.
5. Phân biệt **JDBC `connectTimeout/socketTimeout`**, HikariCP `connectionTimeout/validationTimeout/keepaliveTime/maxLifetime` và business deadline.
6. Cấu hình **Spring Boot DataSource/HikariCP** và MySQL Connector/J cho tự phục hồi có kiểm soát.
7. Giải thích validation, evict/replenish physical connections, pool metrics và khi nào dùng `isValid`.
8. Biết vì sao **không bật `autoReconnect=true` để tiếp tục transaction cũ**.
9. Phân loại lỗi từ SQLState/vendor code/cause chain; xác định transient/permanent và **unknown outcome**.
10. Thiết kế bounded retries với **exponential backoff + jitter**, retry từ transaction mới, không reuse connection hỏng.
11. Sử dụng **unique idempotency key + state query** để xử lý `POST /orders` khi `COMMIT` response mất.
12. Kết hợp **transactional outbox + idempotent consumer** khi phát ApsaraMQ event sau commit.
13. Phân biệt **primary/replica**, replica lag, read/write splitting, session consistency và false negative sau failover.
14. Nắm hạn chế **RDS proxy persistent connection**: active TX, incomplete result sets, temporary tables và writes.
15. Thiết kế readiness/liveness, bulkhead, circuit breaker, queue và admission control trong ACK.
16. Đo **failover downtime, connection recovery latency, error rate, p95, unknown commits** và business RTO.
17. Thực hành local fault injection/test double và RDS manual switchover chỉ khi có môi trường **được phê duyệt**.
18. Soạn runbook khi connection pool không phục hồi, DNS stale, auth/whitelist sai hay proxy bất thường.
19. Đánh giá **HA vs backup/PITR vs cross-Region DR** và RPO/RTO.
20. Đưa ra checklist an toàn, observability, bảo mật, chi phí cho production readiness.

## 2. Kiến trúc HA database trên Alibaba Cloud

### 2.1. RDS for MySQL: primary/secondary switchover

Theo tài liệu chính thức Alibaba Cloud **Manage primary/secondary switchover**:

- **High-availability/Cluster/Enterprise editions** có chuyển vai trò primary/secondary theo các điều kiện sản phẩm; **Basic Series không có secondary** tương ứng.
- Khi primary không khả dụng hoặc bảo trì, RDS có thể tự chuyển vai trò; **hostname/endpoint vẫn giữ nguyên nhưng underlying IP có thể thay đổi**.
- Ứng dụng cần **tự reconnect**; không kết nối trực tiếp IP vật lý hay lưu IP primary trong config.
- Một số connections/in-flight SQL calls **có thể gián đoạn**, tùy direct endpoint/proxy, network và fault scenario.
- Read-only replicas có thể có **replication delay sau switchover**, cần tránh dùng replica làm nguồn duy nhất để khẳng định một write đã thất bại.
- Thời gian chuyển đổi thực tế khác theo instance class/edition, dữ liệu, load và loại sự cố.

~~~mermaid
flowchart LR
  APP["Spring Boot/HikariCP on ACK"] --> EP["RDS endpoint: stable hostname"]
  EP --> OLD["Primary A before failover"]
  OLD --> REP["Standby B"]
  FAULT["A fails / maintenance"] -.-> SW["RDS promotes B"]
  SW --> NEW["New primary B"]
  EP -->|"new connection"| NEW
  APP -.->|"old socket to A"| DEAD["Reset / timeout / stale connection"]
~~~

**“Endpoint không đổi” không có nghĩa TCP connection tự di chuyển từ A sang B.** JDBC session được gắn vào physical connection đã tạo từ trước.

### 2.2. PolarDB for MySQL: chọn đúng endpoint

PolarDB có **cluster endpoint** (qua PolarProxy, có thể read/write splitting theo mode/consistency) và **primary endpoint** (kết nối trực tiếp primary). Theo tài liệu **Automatic failover and manual failover**, cập nhật **15/09/2026**:

- Không bật hot standby trên read-only node: gián đoạn điển hình khoảng **20–30 giây**.
- Có hot standby: điển hình khoảng **5–10 giây**.
- Tình huống đặc biệt có thể kéo dài tới **3 phút** theo giới hạn tài liệu nêu.
- Đó là mô tả **PolarDB topology tương ứng**, không phải SLA cho RDS MySQL/PostgreSQL hay ứng dụng.

Một **single-node custom endpoint** có thể không tự HA. Nếu cần primary writes hoặc read-after-write consistency, chọn endpoint/consistency level theo contract, không giả định mọi cluster endpoint đều thực thi cùng hành vi.

### 2.3. RDS PostgreSQL: có cùng bài toán nhưng khác driver

ApsaraDB RDS for PostgreSQL High-availability/Cluster editions có automatic/manual failover và stable endpoint theo docs **28/09/2026**. Nhưng **pgJDBC** có `connectTimeout/socketTimeout` tính bằng **giây**; MySQL Connector/J dùng **milliseconds**. Với pgJDBC multi-host `targetServerType=primary` chỉ hợp khi cấu hình **những host được provider chính thức cung cấp**; với managed RDS, thường chỉ dùng một managed endpoint. Không copy nguyên SQLState, MySQL session queries hoặc JDBC URL sang PostgreSQL.

### 2.4. Các tầng phục hồi

~~~mermaid
flowchart TD
  USER["Client web/mobile"] --> GW["Gateway timeout and backpressure"]
  GW --> API["Spring Boot on ACK / ECS"]
  API --> POOL["HikariCP lease / validate / evict"]
  POOL --> JDBC["MySQL Connector/J TCP + TLS"]
  JDBC --> ENDPOINT["RDS stable endpoint / optional proxy"]
  ENDPOINT --> DB["Current writable primary"]
  API --> IDEM["Idempotency ledger + outbox"]
  API -.-> MET["CloudMonitor + SLS + traces"]
  DB -.-> MET
  IDEM --> DB
~~~

HikariCP quản lý pool **không biết mục đích kinh doanh của SQL vừa chạy**. Gateway retry **không tự phân biệt** một transaction đã commit nhưng response bị mất.

## 3. Timeline của một failover

### 3.1. Các bước và failure windows

~~~mermaid
sequenceDiagram
  autonumber
  participant C as Client
  participant A as Spring Boot
  participant H as HikariCP
  participant DB as RDS old primary
  participant HA as RDS HA controller
  participant NEW as New primary
  C->>A: POST order + Idempotency-Key
  A->>H: getConnection()
  H-->>A: Reused physical connection
  A->>DB: INSERT order in TX
  HA->>NEW: Promote standby to primary
  DB--xA: Socket reset / ACK lost
  A-->>C: Retry-later or unknown outcome
  H->>H: Mark broken connection for eviction
  H->>NEW: New connection via RDS endpoint
  NEW-->>H: Ready JDBC session
  A->>NEW: Query durable order by business key
  NEW-->>A: Current order state
~~~

Sơ đồ mang tính logic: failover có thể xảy ra trước insert, sau commit hoặc trong lúc pool acquire; **không mặc định mọi connection lỗi ngay tức thì**.

### 3.2. Loại request và ảnh hưởng

| Request | Lúc failover | Kết quả có thể | Hành động an toàn |
| --- | --- | --- | --- |
| `SELECT` read-only | Trước khi gửi | Không lấy được connection | Bounded retry trên new connection |
| `SELECT` read-only | Đang stream data | Partial result/connection reset | Bỏ partial data, retry query đầy đủ theo consistency contract |
| `INSERT/UPDATE` trước commit | Session chết | Transaction thường rollback ở DB, nhưng caller chưa chắc biết mốc | Query state nếu outcome không thể phân loại |
| `COMMIT` response mất | Commit có thể thành công trên DB | **UNKNOWN** | Lookup theo idempotency/business key và reconcile |
| Read-only replica query | Replication lag sau switch | Không thấy write mới nhất | Query primary/stronger consistency, không tạo lại blindly |

### 3.3. Connection logical vs physical

`java.sql.Connection` mà HikariCP trả ra thường là **proxy handle**; gọi `close()` trả lại connection cho pool, không nhất thiết đóng TCP. Failover có thể để lại socket rỗi nhưng hỏng, socket đang bị thread giữ và treo, hoặc frontend proxy còn sống trong khi backend đã đổi. **Không tái sử dụng Connection như singleton static field**, không kéo một transaction sang connection khác rồi tiếp tục giữa chừng.

## 4. Endpoint, DNS và role của database

### 4.1. Dùng endpoint, không IP

Với RDS MySQL, endpoint mẫu có dạng `rm-xxx...rds.aliyuncs.com` nhưng phải lấy **hostname và port thật** từ RDS Console. Sau switch:

- Endpoint thường **giữ nguyên**.
- IP phía sau **có thể thay đổi**; không hardcode IP tìm được từ `nslookup`.
- **Kết nối JDBC đang mở** không tự truy vấn DNS lần nữa; chỉ new connections có cơ hội resolve lại.
- JVM có **DNS cache**, CoreDNS/node-local DNS và OS resolver có thể có TTL riêng.
- Dùng **private VPC endpoint** khi ACK/ECS và RDS ở topology cho phép; không cần mở public DB chỉ để “dễ reconnect”.

### 4.2. JVM DNS caching: cấu hình đúng lớp

JDK có Java security property **`networkaddress.cache.ttl`** và **`networkaddress.cache.negative.ttl`**. TTL quá dài có thể khiến **new sockets vẫn đi IP cũ** sau failover; TTL quá ngắn gây DNS lookups nhiều. Theo Oracle, mặc định phụ thuộc triển khai/JDK/security policy.

~~~properties
# Ví dụ Java security properties override trong runtime được quản trị.
# CHỈ dùng sau khi xác nhận DNS cache thật sự là bottleneck.
networkaddress.cache.ttl=30
networkaddress.cache.negative.ttl=5
~~~

Đây là **Java security properties**, không phải `application.yml`; không giả định thêm `-Dnetworkaddress.cache.ttl=30` có cùng semantics trong mọi JVM. Điều chỉnh từ startup hoặc security overrides theo hướng dẫn JDK, đồng thời kiểm CoreDNS/NodeLocal DNS trên ACK. **DNS TTL thấp không buộc idle JDBC connections cũ tự reconnect**; cần pool validation/eviction và driver exception handling.

### 4.3. Chọn RDS/PolarDB endpoint theo mục đích

| Endpoint | Đường đi | Cần lưu ý |
| --- | --- | --- |
| **RDS instance endpoint** | Managed primary/secondary topology | Dùng cho app RDS, không hardcode current IP |
| **RDS proxy endpoint** | Frontend proxy → backend RDS | Read/write split, persistent connection có giới hạn theo edition/proxy |
| **PolarDB primary endpoint** | Trực tiếp current primary | Direct read/write, failover vẫn có transient errors |
| **PolarDB cluster endpoint** | PolarProxy → primary/read-only nodes theo policy | Replication/consistency/read routing ảnh hưởng read-after-write |
| **RDS PostgreSQL managed endpoint** | Primary/standby HA service | Dùng pgJDBC với semantics riêng |

**Không tự tạo JDBC multi-host URL với hai IP primary/standby** nếu các node đó không phải documented stable endpoints. **Không biến một read-only endpoint thành writable** bằng `@Transactional(readOnly=false)`.

### 4.4. Same-Region HA không đồng nghĩa cross-Region DR

Cross-Region DR có thể đòi hỏi endpoint switch độc lập, replication checkpoint, RPO/RTO, tránh split brain và **business reconciliation**. Khi Region A outage trước khi changes được replicate, Region B có thể thiếu committed data; chỉ sửa `jdbcUrl` sang B **không bảo đảm zero data loss**. Backup/PITR cũng là cơ chế riêng, không được thay thế bằng failover tự động.

## 5. Timeout quyết định phát hiện lỗi và tái kết nối

### 5.1. Không lẫn JDBC với pool timeouts

| Tham số | Đơn vị | Phạm vi |
| --- | --- | --- |
| MySQL Connector/J `connectTimeout` | **ms** | TCP socket connect timeout |
| MySQL Connector/J `socketTimeout` | **ms** | Socket read timeout; không phải toàn transaction deadline |
| Connector/J `tcpKeepAlive` | boolean | OS TCP keepalive, không thay query timeout |
| HikariCP `connectionTimeout` | **ms** | Thời gian caller chờ **pool cấp connection** |
| HikariCP `validationTimeout` | **ms** | Thời gian kiểm connection còn sống, phải nhỏ hơn connectionTimeout |
| HikariCP `maxLifetime` | **ms** | Tuổi connection trong pool; không cưỡng chế đóng connection đang in use |
| HikariCP `keepaliveTime` | **ms** | Ping **idle** connections, phải nhỏ hơn maxLifetime |
| HikariCP `idleTimeout` | **ms** | Retire idle connections khi pool co giãn |
| JDBC `Statement.setQueryTimeout` | **s** | Timeout câu SQL theo driver |
| Spring TX timeout | **s** | Transaction framework budget theo integration |
| Gateway HTTP timeout | duration | Budget chờ response của caller |

**Lỗi phổ biến:** tăng `spring.datasource.hikari.connection-timeout` từ 3s lên 30s **chỉ tăng thời gian chờ pool**, không đổi `connectTimeout` của driver. Một thread có connection rồi vẫn có thể treo trong `socketTimeout` dài.

### 5.2. Gợi ý chính thức cho RDS MySQL

Trong mục FAQ của Alibaba Cloud **Manage primary/secondary switchover**, với một số OLTP workloads tài liệu đưa giá trị tham khảo **`connectTimeout` 1–2 giây và `socketTimeout` 60–90 giây** để tránh đợi vô hạn. **Đây không phải cấu hình bắt buộc** cho một HTTP API có SLO 2 giây: nếu driver read chờ 60 giây thì transaction thread có thể kéo dài sau khi client đã timeout. Cần **business deadline, query timeout, bulkhead/cancellation** được kiểm nghiệm và có biện pháp với unknown outcome.

### 5.3. Vì sao hai timeout cộng lại không phải tổng request?

~~~text
Client budget 3s
  -> pool acquire (Hikari connectionTimeout)
  -> hostname resolution, TCP connect, TLS/auth
  -> SQL write or read (driver socketTimeout)
  -> transaction commit ACK
  -> optional retry/backoff on a NEW transaction
~~~

Các bước có thể trùng nhau, reused connections không có TCP connect, socket read timeout thường theo hoạt động đọc, retry có thể nhân budget. **Không suy rằng `connectTimeout=2s` + `socketTimeout=15s` bảo đảm toàn bộ call ≤17 giây**.

### 5.4. HikariCP validation và idle keepalive

- JDBC4 `Connection.isValid(timeout)` phù hợp để HikariCP test physical connection trước reuse; không cần `connection-test-query` nếu driver hỗ trợ đúng.
- `validationTimeout < connectionTimeout` (HikariCP yêu cầu); nếu quá thấp sẽ gây false rejects khi DB đang failover.
- `keepaliveTime` chỉ ping **idle connections**; **không giải cứu transaction đang chạy** hay tự phát hiện COMMIT thành công.
- Khi pool xác định connection chết, nó **evict** và cố bổ sung physical connection mới, nhưng **availability phụ thuộc DB/network**.
- Mọi connection handle nên được trả về pool qua `try-with-resources` hoặc Spring TX lifecycle; đừng giữ connection across threads/HTTP requests.

### 5.5. Mô hình phục hồi của pool

~~~mermaid
stateDiagram-v2
  [*] --> Healthy
  Healthy --> Suspect: Broken socket or validation failure
  Suspect --> Evict: Confirm dead connection
  Evict --> Create: Remove and replenish
  Create --> Healthy: New primary reachable
  Create --> Wait: No endpoint/network yet
  Wait --> Create: Bounded retry/backoff
  Suspect --> Healthy: Connection still valid
~~~

Sơ đồ là mô hình để giám sát, **không phải mã state machine nội bộ HikariCP**. Không cần drain toàn bộ pool mỗi khi một query trả business validation error.

## 6. Cấu hình Spring Boot + HikariCP + MySQL Connector/J

### 6.1. Dependencies và phiên bản

Với Spring Boot 3.x, sử dụng `spring-boot-starter-jdbc` hoặc `spring-boot-starter-data-jpa` cùng `com.mysql:mysql-connector-j`. HikariCP thường được Spring Boot autoconfigure làm pool mặc định nếu ở trên classpath.

~~~xml
<!-- Phần dependencies; để Spring Boot BOM quản lý version. -->
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
  </dependency>
  <dependency>
    <groupId>com.mysql</groupId>
    <artifactId>mysql-connector-j</artifactId>
    <scope>runtime</scope>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
  </dependency>
</dependencies>
~~~

Không trộn artifact `mysql:mysql-connector-java` cũ với `com.mysql:mysql-connector-j` và không ép driver version trái BOM khi chưa kiểm thử. Spring Boot 2.x/4.x, JDBC và Hibernate cần version matrix tương ứng; **không** mặc định mã ví dụ production-ready.

### 6.2. `application.yml` và môi trường kết nối lab

~~~yaml
spring:
  datasource:
    url: ${DB_JDBC_URL}
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}
    hikari:
      pool-name: order-rds-lab
      maximum-pool-size: 12
      minimum-idle: 3
      connection-timeout: 3000       # ms: chờ lấy pool slot
      validation-timeout: 1000       # ms: kiểm connection
      idle-timeout: 300000          # ms: retire idle nếu minIdle<maxPool
      max-lifetime: 1500000         # ms, 25 phút
      keepalive-time: 120000        # ms, 2 phút; ping idle
      initialization-fail-timeout: 1
  jpa:
    open-in-view: false
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics
~~~

Ví dụ **giá trị môi trường lab**, không phải endpoint/credential thật:

~~~text
DB_JDBC_URL=jdbc:mysql://rds-lab.internal.example:3306/learning_lab?connectTimeout=2000&socketTimeout=15000&tcpKeepAlive=true
DB_USERNAME=learning_app_lab
DB_PASSWORD=<injected-secret>
~~~

**RDS host là endpoint DNS do Alibaba Cloud cấp, không phải IP primary**. MySQL Connector/J `connectTimeout/socketTimeout` và Hikari `connection-timeout` đều dùng **milliseconds**, nhưng **giới hạn hoàn toàn khác nhau**. Production cần TLS theo version/endpoint, ví dụ `sslMode=VERIFY_IDENTITY` khi đúng truststore và certificate hostname; không bỏ xác minh vì proxy/RDS failover gây lỗi. Credentials nên cấp qua Kubernetes Secret/Alibaba Cloud Secrets Manager với kiểm soát quyền, không commit vào Git, không xuất `/actuator/env` công khai.

**Giải thích cách chọn pool:** 12 connections mỗi pod là giá trị minh họa; nếu HPA tăng 4→12 pods thì tổng theoretical maximum từ một app tăng 48→144 connections. RDS còn connections cho batch/jobs/DBA/other services nên phải trừ headroom. `minimum-idle=3` giúp pool thu nhỏ khi ít tải, nhưng Hikari docs thường khuyến nghị fixed size (bỏ minIdle) cho một số throughput-sensitive workloads; phải chọn theo profile và DB quotas.

### 6.3. Mỗi cấu hình tác động như thế nào?

| Thuộc tính | Mẫu lab | Ý nghĩa |
| --- | ---: | --- |
| `maximum-pool-size` | 12 | Trần physical connections cho **một pool/pod** |
| `minimum-idle` | 3 | Pool giữ một số connections rỗi, có thể co giãn |
| `connection-timeout` | 3000ms | Caller chờ tối đa để lấy connection |
| `validation-timeout` | 1000ms | Budget xác nhận connection còn sống, phải nhỏ hơn connectionTimeout |
| `idle-timeout` | 300000ms | Retire idle connections trên minIdle |
| `max-lifetime` | 1500000ms | Retire connection cũ khi không còn in use |
| `keepalive-time` | 120000ms | Ping idle connection; phải nhỏ hơn maxLifetime |
| `initialization-fail-timeout` | 1ms | Chính sách khi pool startup chưa có connection |
| Connector/J `connectTimeout` | 2000ms | Kết nối TCP mới |
| Connector/J `socketTimeout` | 15000ms | Chờ socket read, không phải transaction deadline |

**Các số là lab, không phải recommended default cho mọi Alibaba Cloud instance.** HikariCP có constraints như `validationTimeout < connectionTimeout` và `keepaliveTime < maxLifetime`. Gần đây maxLifetime tối thiểu 30s và keepalive tối thiểu 30s khi bật; không đặt keepalive 100ms để thử “tự reconnect” gây ping storm. **Connection đang in-use không bị maxLifetime cắt ngang**; latency của SQL đang chạy cần timeout/transaction policy riêng.

### 6.4. Startup khi database đang failover

- Với `initializationFailTimeout > 0`, pool có thể fail startup khi không lấy được connection sau period theo semantics Hikari; phù hợp một service không có giá trị khi thiếu DB.
- Với negative value, pool có thể startup không cần seed connection nhưng các requests sau đó có thể fail; **readiness** phải cho thấy hạn chế.
- Nếu Flyway/Liquibase schema migration chạy khi startup, nó vẫn cần DB; sửa Hikari initialization **không tự bỏ qua migration dependency**.
- **Liveness** nên đo process còn hoạt động, không giết mọi pods khi DB tạm failover; **readiness** có thể phụ thuộc DB nếu service không thể nhận traffic khi DB down, có threshold để tránh flapping.
- HPA/Kubernetes phải tránh liên tục restart/scale pods và cùng lúc mở 100% pool connections (reconnect storm).
- Không đặt `minimum-idle=maximum-pool-size` ở mọi pod chỉ để “warm connections” mà không đo impact ở RDS khi switchover.

### 6.5. Connection lifecycle trong Java

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import javax.sql.DataSource;

public final class JdbcReadProbe {
    private final DataSource dataSource;

    public JdbcReadProbe(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean dbIsResponsive() throws Exception {
        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement("SELECT 1");
             ResultSet rs = ps.executeQuery()) {
            return rs.next() && rs.getInt(1) == 1;
        }
    }
}
~~~

`try-with-resources` trả JDBC connection về Hikari pool, kể cả khi SQL exception. **Trong Spring transaction-managed method**, để `JdbcTemplate`/`EntityManager`/transaction manager quản lý connections, không đóng một connection đang bound vào transaction ngoài framework.

~~~java
// ANTI-PATTERN: không lưu Connection/EntityManager trong singleton/static field.
class BadDao {
    static java.sql.Connection heldForever;
    // Không thread-safe, stale sau failover, bypass pool lifecycle.
}
~~~

Nếu kết nối hỏng **giữa transaction**, không dùng một physical connection khác rồi tiếp tục phát các SQL còn lại trong transaction cũ.

## 7. Phát hiện connection chết: JDBC exceptions và validation

### 7.1. Đọc đúng SQLState/vendor code/cause chain

SQLState class `08` thường dùng cho **connection exceptions**, ví dụ `08001`, `08006` và trong một số driver `08007` (transaction resolution unknown). MySQL Connector/J có thể bọc lỗi network vào `CommunicationsException`/`CJCommunicationsException`; Spring Data/JPA có thể bọc thêm `DataAccessException`/`PersistenceException`.

**Không chỉ grep chuỗi `Communications link failure`**. Cần:

- `SQLException#getSQLState()`, `getErrorCode()`.
- `getCause()`, `getNextException()` để tìm root cause.
- Lệnh đang **read-only hay mutating**, transaction đã vào `COMMIT` hay chưa.
- `SQLTransientConnectionException` có thể retry nếu operation idempotent; `SQLNonTransientConnectionException` thường cần kiểm config/permissions trước.
- `40001`/deadlock thường cho phép retry **toàn transaction** theo DB contract, không retry riêng câu SQL bị lỗi.
- `28000`/AccessDenied, `42xxx`/syntax/schema errors thường **không giải bằng timeout hoặc retry vô hạn**.

### 7.2. Vì sao không bật `autoReconnect`?

Oracle/MySQL Connector/J mô tả `autoReconnect` (mặc định false) không được khuyến nghị vì có thể gây **session state / data consistency issues** khi ứng dụng không xử lý SQLException đúng. Một connection mất trong transaction có thể bị driver báo lỗi, sau đó reconnect trước statement khác **không** đồng nghĩa transaction ban đầu còn tồn tại.

~~~text
# ANTI-PATTERN — KHÔNG COPY vào JDBC URL production:
autoReconnect=true
~~~

Không bật `autoReconnectForPools` để né yêu cầu transaction idempotency. Cho Hikari quản lý physical connections và application quyết định **new transaction + state reconciliation**.

### 7.3. HikariCP validation và eviction

HikariCP có thể dùng JDBC4 `Connection.isValid(timeout)`; không cần gắn `connection-test-query="SELECT 1"` nếu driver hỗ trợ validation đúng.

- Validation trước khi trao một connection không đảm bảo nó **không chết 5ms sau đó**.
- `keepaliveTime` ping **idle** connections; không kiểm current transaction đã commit.
- `maxLifetime` giúp tránh giữ socket quá lâu qua infrastructure timeouts, không đảm bảo zero errors khi failover.
- Khi Hikari nhận fatal connection failure và đánh dấu physical connection broken, nó evict và tạo lại theo capacity/DB availability.
- Hikari `softEvictConnections()` là operational intervention cần evidence, không phải handler mặc định cho mọi SQL error.
- Nếu dự án dùng **Druid**, Alibaba Cloud có lưu ý các phiên bản cũ có thể không tự reconnect đúng sau switchover; đọc docs và nâng lên bản hỗ trợ thay vì dùng cấu hình Hikari cho Druid.

### 7.4. Pool exhaustion khác failover

| Triệu chứng | Giả thuyết | Kiểm tra |
| --- | --- | --- |
| Hikari `Connection is not available...` | Pool active full, leaks hoặc DB down | Active/idle/pending + root failure |
| `SQLState 08xxx` | Broken physical connection/network/failover | Switchover logs, RDS endpoint, DNS, TCP |
| `Too many connections` | App pods×pool vượt DB quota | RDS current connections, HPA, other apps |
| Stale socket sau idle | LB/NAT/DB timeout khác Hikari lifetime | Keepalive/maxLifetime/network metrics |
| Query chậm nhưng connection OK | Lock/SQL/CPU/IOPS/replica lag | Slow query/lock analysis, RDS metrics |
| `Access denied` | DB username/password/whitelist/RAM secret rotation | Auth/SG/VPC, không tăng retry |
| `Read-only database` | Sai endpoint/role/read replica | Current primary, proxy routing |
| `UnknownHostException` | DNS/endpoint issue hoặc stale negative cache | DNS TTL, hostname từ Console |
| `SSLHandshakeException` | CA/certificate/SNI mismatch | TLS trust chain, không disable SSL |

**Một pool-acquire timeout không chứng minh RDS đang failover.** Có thể app chưa đóng JDBC connections, SQL chậm giữ connection hoặc pool-size quá nhỏ. Trước khi tăng pool, hãy phân biệt **pending vs leased vs physical connection errors**.

## 8. Retry boundary: chỉ retry một giao dịch mới và an toàn

### 8.1. Sai lầm: retry một câu SQL trong transaction đã hỏng

~~~java
// ANTI-PATTERN: sau một connection error, JDBC TX đã không đáng tin.
@Transactional
public void badTransfer() {
    debitAccount();
    try {
        creditAccount();
    } catch (RuntimeException e) {
        creditAccount(); // Có thể cùng connection/TX đã bị abort!
    }
}
~~~

**Quy tắc:** Cho exception thoát **transaction boundary**, Spring rollback nếu còn connection (best effort), rồi **orchestrator bên ngoài** mới xem có thể retry **toàn business operation với transaction mới** hay không. **Không retry các side effects ngoài DB** như thu tiền/gửi email trong transaction nếu không có provider idempotency.

### 8.2. Read-only retry helper Java: chỉ dùng cho truy vấn an toàn

~~~java
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.SQLTransientConnectionException;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import javax.sql.DataSource;
import java.util.concurrent.ThreadLocalRandom;

public final class ReadOnlyRetryProbe {
    private final DataSource ds;

    public ReadOnlyRetryProbe(DataSource ds) {
        this.ds = ds;
    }

    public int run() throws SQLException, InterruptedException {
        SQLException last = null;
        for (int attempt = 1; attempt <= 3; attempt++) {
            try (Connection connection = ds.getConnection();
                 PreparedStatement ps =
                     connection.prepareStatement("SELECT 1");
                 ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) throw new SQLException("No result");
                return rs.getInt(1);
            } catch (SQLException ex) {
                last = ex;
                if (!isConnectionFailure(ex) || attempt == 3) {
                    throw ex;
                }
                long baseMs = 100L * (1L << (attempt - 1));
                long jitterMs = ThreadLocalRandom.current().nextLong(50);
                Thread.sleep(baseMs + jitterMs);
            }
        }
        throw last;
    }

    private static boolean isConnectionFailure(SQLException ex) {
        for (SQLException next = ex; next != null;
             next = next.getNextException()) {
            String sqlState = next.getSQLState();
            if (sqlState != null && sqlState.startsWith("08")) return true;
            if (next instanceof SQLTransientConnectionException) return true;
        }
        return false;
    }
}
~~~

**Giới hạn cố ý:**

- Chỉ `SELECT 1`; **không** dùng làm wrapper vô điều kiện quanh `INSERT/UPDATE/COMMIT`.
- Các lỗi Hikari pool-acquisition có thể được ném ra với cause/SQLState riêng; production classifier phải inspect toàn bộ cause chain.
- Có tối đa **3 attempts tổng cộng**, không retry vô hạn; caller phải có deadline lớn hơn/sát business SLO.
- Thread interruption phải được giữ; `InterruptedException` được propagate cho caller, không swallow.
- Khi chạm failover, nhiều pods cùng retry có thể gây reconnect storm: kết hợp **per-service bulkhead, global rate budget và jitter**.

### 8.3. Retry với Spring `@Transactional`: thứ tự interceptor rất quan trọng

- `@Transactional` chạy qua Spring AOP proxy. **Self-invocation** `this.doWork()` có thể không kích hoạt transactional advice.
- Nếu `@Retryable`/Resilience4j Retry nằm **bên trong** transaction advice, retries có thể dùng **cùng transaction/persistence context đã lỗi**.
- Ưu tiên **một retry orchestrator bean bên ngoài một transaction service bean**; mỗi call tạo transaction mới.
- Nếu dùng `TransactionTemplate`, mỗi `execute` attempt cần một **transaction boundary mới**, không phải được gọi trong outer transaction đã có `REQUIRED`; có thể cần `REQUIRES_NEW` khi business semantics yêu cầu.
- Với Hibernate/JPA sau `PersistenceException` nghiêm trọng, bỏ persistence context/EntityManager đã bị lỗi.
- Test wiring/traces thay vì tin rằng chỉ cần gắn hai annotations là xong.

~~~java
// PSEUDOCODE cấu trúc hai Spring beans khác nhau.
// Retry layer bên ngoài TX. Không dùng làm code production nếu thiếu
// idempotency, classifier và transaction-boundary tests.
@Service
class OrderTxService {
    @Transactional
    public void performOneAttempt(CreateOrderCommand cmd) {
        // INSERT with unique tenant + business idempotency key.
        // No external network calls that cannot be rolled back.
    }
}

@Service
class OrderRetryFacade {
    private final OrderTxService txService;

    OrderRetryFacade(OrderTxService txService) {
        this.txService = txService;
    }

    public void submit(CreateOrderCommand cmd) {
        // Check previously committed order first by stable business key.
        // On error, classify SQLState and UNKNOWN commit outcome.
        // Then, if safe, call txService.performOneAttempt(cmd) again.
        // Every call goes through @Transactional proxy in separate bean.
    }
}
~~~

`CreateOrderCommand` là **type nghiệp vụ minh họa**, không có sẵn trong Spring/Alibaba SDK; code cố tình không implement retry mutating để tránh gợi ý không an toàn.

### 8.4. Ma trận quyết định retry

| Operation | Có thể retry sau reconnect? | Điều kiện |
| --- | --- | --- |
| `SELECT 1` | Có | Bounded attempts/new connection |
| `GET /courses` SELECT từ primary | Thường có | Cân nhắc snapshot/consistency |
| `SELECT ... FOR UPDATE` | Chỉ transaction mới | Lock/transaction cũ đã mất |
| `INSERT order` với stable idempotency key | Có sau tra state | DB unique constraint ngăn duplicate |
| `UPDATE balance = balance - 100` | Không retry mù | Có thể thực thi hai lần |
| CAS `UPDATE ... WHERE version=n` | Có điều kiện | Atomic optimistic locking + expected version |
| `COMMIT` response lost | **UNKNOWN** | Tra authoritative primary/ledger |
| DB migration DDL | Không auto-retry request | DBA schema state/lock analysis |
| External payment API | Không do JDBC retry | Payment provider idempotency/lookup |
| ApsaraMQ publish | Outbox dispatcher retry | Event ID cố định, consumer idempotent |

### 8.5. Backoff + deadline và tính nhân bội retries

~~~text
On DB connection loss:
  1. Reject/admit work according to business priority
  2. One retry owner, no gateway + app + DAO triple retry
  3. New connection and new transaction on each safe attempt
  4. Exponential backoff with bounded jitter
  5. Total request deadline checked before every attempt
  6. Unknown COMMIT -> verify business state; never assume rollback
  7. Max attempts exhausted -> PENDING / RETRY_LATER / incident
~~~

Nếu ba tầng **client/gateway/DAO** mỗi tầng có **3 attempts tổng**, một business request có thể tạo **3×3×3=27** attempts cuối cùng. Nếu **3 retries sau lần đầu**, là **4×4×4=64 attempts** trong worst-case. Khi RDS đang promote primary mới, retry storm có thể làm thời gian phục hồi **dài hơn** thay vì ngắn hơn.

## 9. Lỗi mất ACK của `COMMIT`: an toàn dữ liệu là ưu tiên cao nhất

### 9.1. Vì sao không thể kết luận rollback từ timeout?

~~~mermaid
sequenceDiagram
  participant A as Java order-service
  participant OLD as RDS old primary
  participant HA as RDS HA controller
  participant NEW as RDS new primary
  A->>OLD: BEGIN; INSERT order
  A->>OLD: COMMIT
  OLD->>OLD: May durably commit
  OLD--xA: Response lost / socket reset
  HA->>NEW: Promote and recover
  Note over A: Outcome UNKNOWN, not automatically ROLLED_BACK
  A->>NEW: New connection; SELECT by stable business key
  NEW-->>A: Row found / not found / temporarily unavailable
~~~

Nếu DB chưa nhận COMMIT thì session mất có thể dẫn đến rollback. Nếu COMMIT đã được DB ghi nhưng response thất lạc, row **đã có**. Cả hai trường hợp có thể xuất hiện dưới dạng `SQLState 08xxx`/socket reset. **Ứng dụng không được tự tạo `orderId` hoặc paymentAttempt mới khi retry mà chưa xác minh.**

### 9.2. Schema business idempotency cho đơn hàng

~~~sql
-- Dành cho MySQL lab, chạy sau approval, không trên production.
CREATE TABLE orders (
  order_id VARCHAR(64) NOT NULL PRIMARY KEY,
  tenant_id VARCHAR(64) NOT NULL,
  idempotency_key VARCHAR(128) NOT NULL,
  course_id VARCHAR(64) NOT NULL,
  request_hash BINARY(32) NOT NULL,
  status VARCHAR(24) NOT NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  UNIQUE KEY uq_tenant_request (tenant_id, idempotency_key)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
~~~

Quy tắc:

1. Client gửi **Idempotency-Key ổn định cho một business attempt**; server scope key theo **tenant đã xác thực**, không theo raw header.
2. Server tính request fingerprint trên **canonical payload**; key giống nhưng payload khác thì trả **409** hoặc policy error.
3. Trong một transaction RDS, insert row `orders` với unique `tenant_id,idempotency_key` và local business data.
4. Nếu `COMMIT` response mất, **reconnect rồi SELECT** row theo key trên **current writable primary**, không dùng eventual replica làm kết luận cuối.
5. Khi row hiện hữu và payload khớp: trả current `order_id/status`, không insert order mới.
6. Nếu chưa thấy row nhưng DB/replica/cutover vẫn không ổn định: **PENDING / RETRY_LATER** và reconciliation, không tạo key mới.
7. Nếu quyết định retry insert cùng key, DB **unique constraint** là hàng rào chống ghi trùng; handler phải xử lý duplicate key bằng **lookup**, không return 500 mãi.
8. Với side effects payment/email, phải có **idempotency key riêng của external provider** hoặc durable outbox.

### 9.3. Hành vi `@Transactional` khi connection biến mất

- Spring có thể rollback khi method ném exception, nhưng nếu connection đã bị cắt, **rollback cũng có thể thất bại**.
- Lỗi ở commit thường xuất hiện **sau khi method business logic đã return nội bộ**, tại transaction interceptor. Catch ở trong method chưa chắc thấy commit exception.
- Vì vậy retry/unknown outcome handling đặt ở **vòng ngoài transaction proxy**.
- Không gắn `@Transactional(noRollbackFor=SQLException.class)` để “giữ connection”; khi physical session chết, rollback/commit status không được sửa bằng annotation.
- Với JPA, discard EntityManager/session lỗi, không `flush()` rồi retry trên cùng persistence context.
- Đừng coi RDS failover là mất dữ liệu chắc chắn; phải kiểm authoritative state/HA contract.

### 9.4. Từ RDS commit tới ApsaraMQ: transactional outbox

Khi order được tạo phải phát `OrderCreated`:

~~~mermaid
sequenceDiagram
  participant API as Spring Boot
  participant DB as RDS MySQL
  participant PUB as Outbox dispatcher
  participant MQ as ApsaraMQ
  participant CON as Enrollment consumer
  API->>DB: BEGIN; insert order + outbox event
  DB-->>API: COMMIT (may lose ACK)
  API->>DB: Reconcile key if unknown
  PUB->>DB: Claim PENDING outbox rows
  PUB->>MQ: Publish stable event_id
  MQ-->>PUB: ACK or timeout UNKNOWN
  PUB->>DB: Mark SENT after ACK
  MQ->>CON: Deliver at least once
  CON->>CON: processed_event unique key + business DB commit
  CON-->>MQ: ACK after DB commit
~~~

**Outbox** trong cùng local transaction bảo vệ event intent không bị mất giữa RDS commit và publish MQ. Nếu broker ACK mất hoặc dispatcher crash trước mark SENT, có thể publish **duplicate message**; consumer inbox/unique business key ngăn **duplicate business effect**.

Đừng tạo `event_id` mới mỗi lần retry. Với thanh toán ngoài hệ thống, provider charge đã xảy ra **không thể rollback bằng RDS rollback**; dùng provider idempotency/transaction lookup và reconciliation.

### 9.5. Bảng phân loại tình huống

| Failover point | DB order state | Response caller | Hành động |
| --- | --- | --- | --- |
| Trước BEGIN | Chưa tạo | Error | Safe retry same key |
| Sau BEGIN, trước DML | Chưa tạo | Error | Safe retry same key |
| Sau DML nhưng trước commit | Có thể rollback khi connection mất | Error | Query by key nếu trạng thái chưa chắc |
| Commit processed, ACK lost | **Có row** | Timeout/503 | Lookup, trả kết quả cũ, không double insert |
| Commit + outbox done | Order/event intent bền | HTTP timeout | Query by key, resume dispatcher |
| Consumer xử lý xong, ACK lost | Business effect có thể đã commit | Redelivery | Durable consumer dedupe |
| DR Region B behind Region A | Row có thể chưa replicate | No row in B | **Không** suy ra chưa từng commit ở A; RPO/replay |

### 9.6. Kết luận nghiệp vụ

**Connection pool có thể phục hồi sau failover nhưng không thể trả lời “khách hàng đã bị trừ tiền chưa”.** Muốn bảo đảm:

- Stable business keys, unique constraints, ledger.
- Read authoritative state sau unknown outcomes.
- Transactional outbox/inbox cho events.
- Retry budgets, operator alerts và reconciliation sau một khoảng thời gian.
- RPO/RTO theo HA/DR product scope, không hứa zero-RPO mọi fault model.

## 10. RDS MySQL database proxy: persistent connection không giữ mọi transaction

### 10.1. Frontend socket và backend session là hai thứ khác nhau

Một **database proxy** đứng giữa ứng dụng và RDS database:

~~~mermaid
flowchart LR
  APP["Spring Boot / HikariCP"] --> FRONT["Proxy frontend JDBC/TCP session"]
  FRONT --> PROXY["RDS MySQL Database Proxy"]
  PROXY --> BACK["Proxy-to-database backend connection"]
  BACK --> OLD["Old primary"]
  FAIL["Failover"] -.-> PROXY
  PROXY --> NEW["New primary"]
  FRONT -.-> KEEP["Frontend socket may survive if eligible"]
  TX["Active TX / session state"] -.-> RISK["Not guaranteed to survive"]
~~~

Tài liệu **Configure persistent connections** cập nhật **12/10/2026** giải thích proxy có thể giữ **frontend connection** khi backend chuyển node trong một số trường hợp. Nhưng **persist TCP frontend không đồng nghĩa persist transaction state trên MySQL server**.

### 10.2. Hạn chế quan trọng theo tài liệu chính thức

RDS MySQL persistent connections có giới hạn theo **engine version, RDS edition, storage type, proxy type và proxy version**:

- Với **planned switchovers**, các loại proxy đủ điều kiện có thể cung cấp persistent frontend connections.
- Với **failovers khi primary thực sự lỗi**, tài liệu phân biệt: **dedicated database proxy** hỗ trợ persistent connections cho cả switchovers và failovers trong product matrix; **general-purpose proxy** chỉ hỗ trợ switchovers.
- **Active/uncommitted transactions** không được bảo toàn qua backend switch: nếu còn transaction khi hết blocking period, proxy có thể terminate connection và DB rollback uncommitted work.
- **Incomplete result sets**, connections có temporary tables, `LOAD DATA`, `change user`, binlog subscription và một số session functions có thể không được bảo toàn hoặc có semantics khác.
- User-defined session variables có thể thành **invalid** khi proxy tái lập backend session.
- `CONNECTION_ID()`/thread ID có thể thay đổi dù frontend connection chưa bị close; đừng dùng MySQL thread ID làm durable business identity.
- **Write requests không được bảo đảm thành công trong failover**, kể cả khi proxy tính năng persistent connection đang bật; vẫn cần idempotency/reconciliation.

**Không thể chọn “bật proxy persistent = 0 SQL failures”**. Phải đọc feature matrix/limitations của **chính edition/proxy version** đang vận hành.

### 10.3. Proxy có thể giữ socket nhưng làm mất session state

Ví dụ transaction:

~~~sql
START TRANSACTION;
UPDATE account_balance SET balance_minor=balance_minor-1000
WHERE account_id='learner-lab-7' AND balance_minor>=1000;
-- Proxy/primary failover xảy ra ngay đây.
COMMIT;
~~~

Nếu backend session không còn, không có đảm bảo phía ứng dụng rằng `COMMIT` được thực thi hoặc rollback. Frontend socket còn sống **không** làm transaction trước đó tiếp tục trên primary mới. Cần xử lý theo **unknown outcome/unique ledger** như Mục 9.

Tránh dựa vào state cố định chỉ có trong session như `SET @tenant_id=...` hoặc temporary table có lifecycle kéo qua transaction boundaries. Nếu cần session properties (time zone, isolation, charset), dùng **connectionInitSql** hoặc ORM/Hikari init/transaction settings đúng mục đích và kiểm behavior với proxy; không chạy arbitrary init SQL để “reset” mọi trạng thái.

### 10.4. Khi nào nên dùng proxy?

| Trường hợp | Proxy có thể giúp | Việc ứng dụng vẫn phải làm |
| --- | --- | --- |
| HA switchover được hỗ trợ | Giảm frontend disconnects | Handle active TX failure/unknown outcome |
| Read/write splitting | Phân phối reads, có mức consistency | Read-after-write routing, replica lag policy |
| Nhiều client connections | Pool/proxy connection management | Giới hạn số Hikari pools/pods, DB max_connections |
| Credential rotation | Thay đổi backend/connection orchestration (tùy tính năng) | Rà soát auth, session reauth |
| Cross-AZ database availability | Giảm coupling vào node IP | Test AZ failure và application RTO |
| Cross-Region DR | **Không thay thế DR replication** | RPO/RTO, endpoint orchestration, data reconciliation |

Một số proxy general-purpose có cấu trúc giá khác dedicated proxy; **không khẳng định mọi proxy miễn phí**. Kiểm Cost Center/edition/number of proxy nodes và region-specific billing.

### 10.5. Kiểm tra proxy thực tế trong Console

1. Vào **ApsaraDB RDS Console → instance → Database Proxy** trên instance được ủy quyền.
2. Ghi **proxy type (general-purpose/dedicated)**, version, endpoint, edition, storage engine và tính năng **Persistent Connection**.
3. Đối chiếu prerequisites của product docs (planned switchover vs failover khác nhau).
4. Kiểm ứng dụng dùng **proxy endpoint thật** hay **RDS direct endpoint**; bật proxy nhưng app vẫn dùng direct endpoint sẽ không có tác dụng.
5. Kiểm read/write routing, session consistency và connections limits.
6. Không bật/tắt proxy trên production chỉ để thử failover; dùng lab và approved change window.
7. Trong lab, thử **transaction active**, connection idle và incomplete result separately để thấy hạn chế.
8. Ghi root cause/recovery evidence, không chỉ quan sát "client TCP never disconnected".

## 11. Read/write splitting, replica lag và trạng thái sau promote

### 11.1. “Read succeeded” không có nghĩa “đã thấy latest write”

Trong RDS read-only replicas hoặc PolarDB cluster endpoint read/write splitting, đọc có thể đến replica. Sau failover:

- New primary có thể được promote; read-only nodes cần sync hoặc bị đổi vai trò.
- Một read request có thể đọc **stale state** nếu routing/consistency không được xác định.
- Với saga/order workflow, query replica để xác minh `Idempotency-Key` **có thể không thấy order vừa commit** dù primary đã có.
- Ứng dụng có thể tạo duplicate nếu dựa vào “read không thấy row” từ lagged replica rồi phát thêm charge.
- Không suy từ `@Transactional(readOnly=true)` rằng proxy sẽ đọc “đúng replica, đúng thời điểm và không mất write” trong mọi sản phẩm.

### 11.2. Sơ đồ inconsistency và cách khắc phục

~~~mermaid
sequenceDiagram
  participant API as Order service
  participant P as RDS current primary
  participant R as Read replica
  API->>P: INSERT order; COMMIT
  P-->>API: Connection response lost
  P-->>R: Replication delayed
  API->>R: SELECT by idempotency key
  R-->>API: No row yet (stale)
  Note over API: Danger: false "not committed" conclusion
  API->>P: Query authoritative primary
  P-->>API: Row exists
  Note over API: Return existing order, no duplicate payment
~~~

**Để reconcile unknown commit, ưu tiên current primary/strong-consistency path** và durable uniqueness constraints. Nếu primary unavailable, trả PENDING hoặc có delayed state-check thay vì khẳng định chắc chắn missing.

### 11.3. RDS direct endpoint hay proxy read/write?

| Loại workload | Route ưu tiên cân nhắc | Lý do |
| --- | --- | --- |
| Create/Update payment/order | Primary/write-capable endpoint | Stronger correctness; unique keys/transactions |
| Read order ngay sau write | Primary hoặc documented session/strong consistency | Tránh replica lag |
| Catalog search có thể stale vài giây | Read replica/cluster endpoint read splitting | Scale reads, giảm primary load |
| Reconciliation after COMMIT timeout | Authoritative primary | Không dựa vào stale replicas |
| Heavy analytics export | Dedicated read-only endpoint hoặc warehouse | Không làm nghẽn transaction primary |
| Background polling metadata | Cache/replicas theo TTL | Giảm DB operations |
| Schema migrations | DBA-managed primary path | Không chạy DDL qua route chỉ đọc |

Với **PolarDB cluster endpoint**, tài liệu **Read/write splitting** nêu proxy tự route writes tới primary và reads theo selected nodes/consistency settings. Cần kiểm **session consistency/strong consistency** theo edition/mode, không tự gán toàn bộ “đọc từ cluster endpoint luôn causal-consistent”.

### 11.4. Application routing không phải role election

Nếu ứng dụng tự tạo hai DataSources `writeDS`/`readDS`:

- DataSources dùng **documented endpoints**, không cấu hình IP primary/read-only node tùy tiện.
- Khi primary đổi, ứng dụng vẫn route write tới **write endpoint**, không tự đoán node mới từ `SHOW SLAVE STATUS`.
- Read-after-write hoặc transaction bất biến nên dùng write DataSource; đừng chuyển giữa two connections trong cùng logical transaction mà không có consistency model.
- Đừng dùng SQL string parsing để tự quyết định read/write: `SELECT ... FOR UPDATE` là **locking read** phải đi primary; stored procedures cũng có thể ghi dữ liệu.
- Replica lag, consistency policy và request priority phải được metric hóa.

### 11.5. Recovery của read replicas không đồng nghĩa data loss

Một replica chậm theo catch-up có thể không trả row mới nhất; không kết luận primary đã mất dữ liệu. Khi DR Region B được promote sau sự cố Region A, **RPO gap thực sự có thể tồn tại** nếu replication bất đồng bộ. Phân biệt **lag trong một hệ HA đang đồng bộ** với **RPO của DR đã chuyển nguồn thật**; cần đo từng loại theo product contract.

## 12. Spring Boot/ACK resilience: tránh reconnect storm

### 12.1. RDS phục hồi không có nghĩa ứng dụng đã phục hồi

Giả sử RDS failover 20 giây. Tại thời điểm primary mới nhận connections, 12 Spring Boot pods mỗi pod có max 30 Hikari connections có thể cùng lúc cố lập lại **tối đa 360 sockets**, thêm jobs và traffic retries. Nếu **max_connections, CPU, memory, TLS handshake capacity** của DB nhỏ hơn burst đó, cluster có thể bị quá tải **ngay khi vừa phục hồi**.

Giải pháp kết hợp:

- **Bounded pool size** mỗi pod với **headroom cho DBA/batch/other services**.
- `minimumIdle`/startup warm-up phù hợp, không cố mở max pool đồng loạt nếu DB fragile.
- **Circuit breaker** ở service dependency để fail fast khi DB chưa khỏe.
- **Bulkhead** giới hạn số threads/requests đang chờ DB.
- **Exponential backoff + jitter** để retries không đồng loạt.
- **Queue/outbox** nhận công việc dài hoặc eventual, với bounded backlog và admission.
- **Application-level deadline** nhỏ hơn user-facing timeout; không để request đã bị client bỏ mà vẫn giữ connection lâu.
- Monitoring DB+pool theo cả **node/pod và cluster aggregate**.

### 12.2. Little's Law để định lượng áp lực pool

\[
L = \lambda W
\]

- `L`: số queries/work units in flight trung bình.
- `λ`: throughput accepted work/giây.
- `W`: thời gian DB operation trung bình (giây).

Ví dụ app bình thường gửi **150 DB operations/s** với mean latency **120ms**:

\[
L_{\text{normal}}=150\times0.12=18.
\]

Trong failover/DB overload, mean latency thành **1.5 giây** nhưng hệ vẫn cố nhận 150/s:

\[
L_{\text{degraded}}=150\times1.5=225.
\]

Nếu 6 pods×12 Hikari connections chỉ có **72 connections** tổng, ngoài các service khác, yêu cầu concurrency 225 sẽ tạo **pending pool waits, timeouts và retries**. Vì vậy chỉ tăng `connectionTimeout` từ 3 lên 30 giây làm queue chờ dài hơn; cần **admission control**, giảm arrival rate và phục hồi gradual.

**Little's Law là công thức trung bình** cho hệ ổn định, không phải p99/connections exact. RDS row locks, transaction durations, batch jobs, HPA distribution cần thử nghiệm trên staging.

### 12.3. Bounded DB access và load shedding

~~~java
// Synchronous Spring MVC/Spring Boot pseudocode, KHÔNG phải
// distributed limiter. Mỗi pod có 12 slots cho operation nặng.
import java.util.concurrent.Semaphore;

public final class DbAdmissionGate {
    private final Semaphore slots = new Semaphore(12, true);

    public <T> T withSlot(java.util.concurrent.Callable<T> work)
        throws Exception {
        if (!slots.tryAcquire()) {
            throw new IllegalStateException("DB_BUSY_RETRY_LATER");
        }
        try {
            return work.call();
        } finally {
            slots.release();
        }
    }
}
~~~

Đây là **pseudocode hướng cấu trúc**, không nên đưa exception `IllegalStateException` trực tiếp cho client thành HTTP 500. Trong production, map thành **503 Service Unavailable**/429 theo API contract, thêm `Retry-After` và bounded retry. Semaphore ở đây **per JVM/pod**, không phải global; tổng capacity tăng khi HPA scale. Nếu dùng reactive R2DBC, không chặn event-loop bằng semaphore blocking hoặc JDBC synchronous call.

### 12.4. Kubernetes liveness/readiness khi DB failover

- **Liveness** nên kiểm service process không bị deadlock; **không làm probe gọi DB nặng mỗi 5 giây** để tránh crash/restart storms.
- **Readiness** có thể phụ thuộc DB nếu service không thể phục vụ requests; thêm hysteresis/rate limiting, tránh toàn bộ replicas flapping vì cùng một RDS.
- Nếu có cached read-only catalog, có thể vẫn phục vụ một số endpoints khi DB write path down; readiness/gateway route phải phản ánh **degraded mode**.
- **Startup probe** phù hợp khi ứng dụng cần warm up/DB migrations; không giả vờ DB healthy bằng startup bypass.
- **Graceful shutdown** trên ACK scale-down: ngừng nhận traffic, cho in-flight finish trong budget và release pool connections.
- Khi một AZ lỗi, dùng pod anti-affinity/topology distribution để các services còn replicas ở AZ khác, nhưng RDS failover vẫn cần reconnect.

### 12.5. Circuit breaker không giúp nếu retry bên dưới vô hạn

Một circuit breaker mở khi DB connection failure tỷ lệ cao có thể giảm áp lực RDS. Nhưng nếu các callers đang có **SQL commands retry 30 lần trong JDBC wrapper**, breaker đặt trên HTTP route không thể thấy toàn bộ retry load. Đặt **một retry owner**, đo attempts, cung cấp half-open probes giới hạn và backoff. Với payment/order khi DB down, **không trả success giả**; trả 503/202 chỉ nếu **ý định xử lý đã được lưu bền** ở một hệ khác theo design.

### 12.6. Tối ưu timeout theo operation class

| Operation | Policy gợi ý | Vì sao |
| --- | --- | --- |
| Simple read/status | Connect/read ngắn, retry bounded | Ít side effects, dễ thử lại |
| Order insert/commit | Idempotency, query/status, no blind retry | Unknown commit outcome |
| Long report SELECT | Query timeout riêng, pool isolation | Không chiếm hết threads/DB |
| Batch job | Longer budget, queue/backoff, checkpoint | Không giữ HTTP client chờ dài |
| Admin migration | DBA-run, separate connection/maintenance | Không auto-retry DDL trong web request |
| Payment provider callback | Durable ledger, provider idempotency | Không thể rollback external side effect |

## 13. Observability: biết chính xác đã phục hồi ở lớp nào

### 13.1. Tối thiểu 4 dashboard

| Lớp | Metric | Mục đích |
| --- | --- | --- |
| **Alibaba RDS** | Role/switchover logs, connections, QPS/TPS, CPU, IOPS, disk, replication lag | Xem DB failover tiến triển, còn bottleneck không |
| **HikariCP per pod** | Active/idle/pending connections, max pool, connection acquire p95, timeout count | Xem pool stale/full hay đã replenish |
| **JDBC/Spring** | SQLState `08` errors, connect/socket read timeouts, TX rollback/commit unknown, retry attempts | Phân biệt network với business SQL |
| **Business/E2E** | Order completion, duplicate charge count, outbox oldest pending, enrollment lag, reconciliation count | Chứng minh người dùng được xử lý đúng |

Mở rộng theo hệ thống:

- **CoreDNS/JVM DNS cache:** re-resolution timing, hostname/IP đến current primary.
- **VPC/NAT/SG:** egress drops, DNS/resolver issues, AZ network path.
- **Spring API:** accepted RPS, 503/504, p95/p99, circuit open, bulkhead rejected.
- **Proxy:** frontend/backend connections, proxy node health, persistent eligibility.
- **PolarDB:** primary role, read/write routing, replica lag, PolarProxy failover.
- **CloudMonitor/SLS/APM:** kết hợp requestId/traceId, Region, DB instance/endpoint và thời điểm primary change.
- **Cost Center:** RDS instance/proxy, ACK/ECS nodes, logs, cross-AZ traffic và backup.

### 13.2. Structured log không được làm lộ dữ liệu

~~~json
{
  "trace_id": "trace-lab-44ad",
  "service": "order-service",
  "db_product": "ApsaraDB RDS for MySQL",
  "db_instance": "rds-lab-instance-alias",
  "endpoint_type": "instance-private",
  "pool": "order-rds-lab",
  "operation": "CreateOrder",
  "attempt": 2,
  "jdbc_sqlstate": "08006",
  "db_failure_stage": "commit_response_unknown",
  "business_key_hash": "sha256-redacted",
  "action": "RECONCILE_ON_PRIMARY",
  "retryable": false,
  "eventual_status": "PENDING"
}
~~~

**Đây là schema log tham khảo**, không phải output tự động Hikari/Alibaba. Không log **raw DB password, access tokens, full JDBC URL có credentials, SQL bind parameters PII, payment details hoặc outbox payload nhạy cảm**. Có thể log hashed key/sanitized statement ID; giữ logs theo retention và truy cập tối thiểu.

### 13.3. SLO có thể đo được

| SLO/KPI | Giá trị minh họa | Bằng chứng |
| --- | --- | --- |
| DB reconnect first successful query | < 60 giây từ event switchover | Probe & switchover timeline |
| HTTP request failure spike | < 1 phút | 5xx, accepted RPS |
| Hikari pending connection age | < 3 giây lúc khỏe | Pool metrics p95 |
| Reconnect storm attempts | Không vượt DB capacity/quota | New connections/s + RDS CPU |
| Unknown commits unresolved | 0 sau reconciliation window | Business idempotency ledger |
| Duplicate payment/order effects | **0** | Unique constraints/payment ledger |
| Outbox oldest pending event | < 30 giây lúc khỏe | RDS outbox monitor |
| Replica read lag | Theo product consistency SLO | Replication metric |
| DR RPO/RTO | Theo design đã được phê duyệt | Drill + checkpoint evidence |

**Những số 60s/3s/30s chỉ là ví dụ** để dạy cách đặt mục tiêu, không phải bảo đảm của Alibaba Cloud. SLO phải được thống nhất theo workload và edition; failover hiếm gặp nhưng phải có incident drills và đo đúng end-to-end.

### 13.4. Cần chụp cả trước, trong, sau failover

- **T−5 phút:** pool connections, DB role/endpoint, healthy baseline, open transactions.
- **T=0:** event/time switch được RDS Console/CloudMonitor ghi nhận.
- **T+1..N:** connection failures/validation, DNS re-resolution, retries, new primary status.
- **T+N:** first successful query, first successful write, p95 hồi phục, circuit half-open→closed.
- **T+N+reconcile:** unknown commits resolved, outbox drained, no duplicate effects.
- **Postmortem:** RTO measured, impacted users, error budget, cost, actions.

Không chỉ kết luận “RDS Running” là **business đã bình thường**: một pool có thể vẫn dùng stale sockets hoặc event consumer chưa catch up.

## 14. Lab A — mô phỏng connection loss và unknown COMMIT trên máy local

### 14.1. Mục tiêu và an toàn

**Không cần Alibaba credentials, không đụng RDS production.** Lab A dùng **fake repository** và **business idempotency key** để chứng minh hai nhánh **“không commit”** và **“đã commit nhưng mất phản hồi”** có thể tạo cùng một exception ở caller. Đây là **mô phỏng nghiệp vụ**, không giả vờ mô phỏng chính xác InnoDB replication/HA protocol.

Mục tiêu:

1. Hai attempts sau lost response dùng **cùng business key**.
2. Nếu data đã committed trước exception, hệ thống **không tạo row thứ hai**.
3. Nếu lần đầu chưa commit, retry có thể tạo row mới **một lần**.
4. Không đánh dấu “rollback thành công” chỉ vì catch `SQLException`.
5. Mọi test độc lập, deterministic, không gọi cloud API.
6. Dựa trên concept lab, tích hợp tiếp với **Hikari/Connector/J** trong staging.

### 14.2. Java test double để thấy hai failure windows

~~~java
import java.sql.SQLException;
import java.util.HashMap;
import java.util.Map;

public final class CommitAckLossSimulation {
    enum FailureMode { BEFORE_COMMIT, AFTER_COMMIT_RESPONSE_LOST }

    static final class FakeDatabase {
        private final Map<String, String> committedOrders = new HashMap<>();

        String create(String idempotencyKey, String orderId, FailureMode mode)
            throws SQLException {
            // In DB thật: UNIQUE(tenant_id, idempotency_key).
            String existing = committedOrders.get(idempotencyKey);
            if (existing != null) return existing;

            if (mode == FailureMode.BEFORE_COMMIT) {
                throw new SQLException("network dropped before commit", "08006");
            }

            // Fake "DB commit" happened.
            committedOrders.put(idempotencyKey, orderId);
            // Simulate lost COMMIT ACK.
            throw new SQLException("COMMIT ACK lost", "08007");
        }

        String findByKey(String key) {
            return committedOrders.get(key);
        }

        int rowCount() {
            return committedOrders.size();
        }
    }

    static String recover(FakeDatabase db, String key, String orderId,
                          FailureMode mode) throws SQLException {
        try {
            return db.create(key, orderId, mode);
        } catch (SQLException uncertain) {
            // NEW CONNECTION + SELECT BY BUSINESS KEY in real RDS.
            String found = db.findByKey(key);
            if (found != null) return found;

            // Fake DB is deterministically available here. In production:
            // wait for PRIMARY recovery and do not conclude from stale replica.
            return db.create(key, orderId, FailureMode.AFTER_COMMIT_RESPONSE_LOST);
        }
    }

    public static void main(String[] args) throws Exception {
        for (FailureMode mode : FailureMode.values()) {
            FakeDatabase db = new FakeDatabase();
            String key = "tenant-lab-1/enroll-attempt-1001";
            try {
                recover(db, key, "order-lab-1001", mode);
            } catch (SQLException retryAckLost) {
                // Simulate retry also committed but ACK lost: reconcile again.
                if (db.findByKey(key) == null) throw retryAckLost;
            }
            if (db.rowCount() != 1) {
                throw new AssertionError("Expected exactly one committed order");
            }
            System.out.println(mode + ": one business order (PASS)");
        }
    }
}
~~~

**Đây là pure Java in-memory test double**, không là production JDBC code. `HashMap` không bền và không thread-safe; **DB thật cần unique constraint**, transaction, authentication/tenant scope và database lookup sau failover. Lab giúp chứng minh **“SQLException tại COMMIT” không chứa đủ thông tin để tự quyết định nhân đôi operation hay không**.

### 14.3. Test cases bổ sung

| Test | Fault injected | Kết quả cần chứng minh |
| --- | --- | --- |
| A1 | Exception trước transaction commit | Retry cùng key tạo tối đa một row |
| A2 | Commit thành công, response ACK lost | Lookup thấy row, không tạo row thứ hai |
| A3 | Hai concurrent attempts cùng key | Unique DB constraint đảm bảo một winner; fake HashMap đơn giản **không đủ** |
| A4 | Same key, different payload | 409/semantic error, không trả order sai |
| A5 | Read-only SELECT timeout | Bounded retry với new connection |
| A6 | Connection fails on validation | Pool evicts socket và health metrics tăng |
| A7 | Read replica stale | Không kết luận “order chưa tồn tại” từ replica |
| A8 | Outbox publisher ACK lost | Consumer dedupe theo event ID |
| A9 | Client request cancelled after DB commit | Operation vẫn có thể tồn tại, phải query status |
| A10 | Retry budget exhausted | Trả RETRY_LATER/PENDING, không fake business success |

### 14.4. Vì sao fake test chưa đủ?

Nó không kiểm **MySQL Connector/J TCP/read timeout**, **HikariCP pool eviction**, **RDS DNS cutover**, **proxy persistent connection**, **XA/Seata** hoặc **actual DB isolation**. Cần một integration test **trên database lab thật** và **authorized switchover** để chứng minh những tầng này. Không chạy fault injection trên production.

## 15. Lab B — RDS MySQL failover có phê duyệt và quan sát HikariCP

### 15.1. Điều kiện tiên quyết

| Thành phần | Yêu cầu |
| --- | --- |
| RDS | **RDS MySQL HA/Cluster lab instance** có feature manual switchover; **không phải Basic Edition** |
| Network | ECS/ACK app lab trong private VPC, Security Group/whitelist đúng |
| JDBC | MySQL Connector/J + Spring Boot/HikariCP phiên bản đã xác minh |
| Credentials | DB account **least privilege** trên schema lab, được cấp qua Secrets |
| Schema | Bảng idempotent orders/outbox thuộc **database lab** |
| Switchover | Chỉ DBA/authorized operator trong change window và instance **dedicated lab** |
| Load | 1–5 read-only queries/s hoặc số được phê duyệt, không stress |
| Monitoring | RDS switchover logs, connections, Hikari active/idle/pending, error counters |
| Rollback | Kế hoạch stop test, restore connections, đối soát dữ liệu lab |
| Budget | RDS/ACK/ECS/SLS/CloudMonitor/DB proxy nếu bật, alerts và cleanup |

**Không thực hiện trên shared database**: manual switchover có thể làm gián đoạn các ứng dụng khác, ngay cả nếu database name của chúng khác trong cùng RDS instance.

### 15.2. Bước 1 — Kiểm endpoint/primary

1. Mở RDS Console chọn **Region** và đúng **lab instance**.
2. Ghi **RDS private endpoint hostname và port**, edition, storage type, primary AZ, secondary AZ, proxy disabled/enabled.
3. Đảm bảo app JDBC URL dùng **hostname**, không một IP cố định.
4. Kiểm `DriverManager`/Hikari pool settings và JDK DNS cache policy.
5. Trên DB lab, có thể dùng các SQL **read-only**:

~~~sql
SELECT 1 AS alive;
SELECT @@server_uuid AS server_uuid;
SELECT @@read_only AS read_only;
SELECT NOW(6) AS db_time;
~~~

**`@@server_uuid`/`@@read_only` là bằng chứng bổ trợ**, không phải nguồn duy nhất về HA role, nhất là nếu connection đi qua proxy/read-write splitting. Kiểm **RDS Console topology** trước khi diễn giải kết quả.

### 15.3. Bước 2 — Warm pool và đo baseline

Khởi động service, cho **nhóm requests nhỏ, có pacing** (ví dụ 1–5/s), đo:

- Time-to-acquire JDBC connection và successful `SELECT 1` latency.
- Hikari active/idle/pending counts và total physical connections.
- SQLState/SocketTimeout/connection validation warnings (nếu có).
- JVM threads, CPU, memory/FD; RDS active connections.
- RDS endpoint hostname và resolved IP (chỉ làm chứng cứ, **không thay JDBC URL sang IP**).
- Số orders và unique idempotency keys trước fault test.

### 15.4. Bước 3 — Manual switchover theo Console, không dùng script phá DB

Sau khi DBA xác nhận lab instance không có user khác, theo product Console:

1. **RDS → Instances → target lab instance → Service Availability**.
2. Chọn **Switch Primary/Secondary Instance** (tên menu phụ thuộc Console/edition) với maintenance schedule được duyệt.
3. Ghi **event initiation, switchover log, new primary info**.
4. **Không dùng `kill -9`/`iptables drop` hay stop database production** để mô phỏng.
5. Trong thời gian chuyển, app tiếp tục gửi **read-only health queries đã giới hạn** và thu thập errors.
6. Khi RDS báo Running, tiếp tục quan sát **first new successful connection/query**, Hikari pending và error rate.
7. Nếu có deadline quá lâu, ngừng test và kích hoạt incident runbook thay vì tăng tải.

**Điều kiện cần:** thao tác Console thực hiện bằng người có quyền, trong môi trường lab. STEP 4 chỉ tạo hướng dẫn bài học, **không thực hiện live switchover**.

### 15.5. Bước 4 — Test write idempotency có kiểm soát

Sau khi DB đã healthy, một test worker có thể ghi một order **lab** với stable key theo schema Mục 9. Trong một kịch bản test khác, cần **injected fault tại repository/commit boundary** qua test harness để tạo unknown ACK, không bắt buộc timing failover đúng 1ms giữa COMMIT và response.

~~~sql
-- Chỉ schema lab; không dùng payment/order production data.
INSERT INTO orders (
  order_id, tenant_id, idempotency_key, course_id, request_hash, status
) VALUES (
  'order-lab-1001', 'tenant-lab-1', 'enroll-attempt-1001',
  'course-lab-java', UNHEX(SHA2('canonical-request-lab', 256)), 'CREATED'
);

SELECT order_id, status FROM orders
WHERE tenant_id='tenant-lab-1'
  AND idempotency_key='enroll-attempt-1001';
~~~

Nếu chạy lại INSERT cùng `tenant_id,idempotency_key`, unique constraint phải chặn duplicate; handler kiểm payload hash rồi trả order cũ. **Không chạy lại SQL INSERT và xem duplicate-key error là thành công tự động** nếu business payload khác nhau.

### 15.6. Bước 5 — Đo kết quả trước/sau

| Phép đo | Trước | Trong switchover | Sau | PASS condition |
| --- | --- | --- | --- | --- |
| DB endpoint hostname | Ghi | Ghi | Ghi | Endpoint đúng, không IP hardcode |
| New primary/role | Ghi | Thay đổi | Ghi | Role được xác minh |
| Query success p95 | Đo | Đo | Đo | Hồi phục theo SLO |
| SQLState `08`/socket failures | 0/baseline | Tăng có thể | Về baseline | Có bounded outage |
| Hikari pool active/idle/pending | Đo | Đo | Đo | No stuck pending |
| First successful new connection | Đo | Đo | Đo | RTO được tính |
| Reconnect attempts | Đo | Đo | Đo | Không bão kết nối RDS |
| Orders duplicated | 0 | 0 | 0 | Unique business effect |
| Unknown outcomes unresolved | 0 | Có thể >0 | 0 sau đối soát | Reconciliation PASS |
| Outbox backlog | Đo | Có thể tăng | Drain | Không mất event intent |

**Không điền kết quả giả.** Nếu chỉ có một request lỗi và app chạy lại, không đủ kết luận “chịu được production failover ở mọi trường hợp”: phải test pooling, long transactions, role routing, DNS caching, startup during outage và DR separately.

### 15.7. Bước 6 — Cleanup

Đóng test app/load generator, chỉ xóa **test orders, test schemas, test pods, lab RDS/proxy instances** theo resource owner approval. Không xóa RAM roles, VPC, RDS instance, Nacos namespace hoặc SLS project **dùng chung**. Kiểm Billing/Cost Center và giữ reports logs đã redacted. Nếu manual switchover đặt thay đổi HA scheduling, xác nhận cấu hình bình thường/auto-failover sau test.

## 16. Troubleshooting: nhận diện đúng lỗi sau failover

### 16.1. Bảng triệu chứng thực tế

| Triệu chứng | Nguyên nhân khả dĩ | Bước kiểm tra |
| --- | --- | --- |
| `Communications link failure` | RDS failover, network reset, stale JDBC connection | RDS switchover log, SQLState, host, Hikari eviction |
| `Connection is not available` từ Hikari | Pool full, DB down, JDBC leak, long TX | Active/idle/pending, RDS connections, slow queries |
| `connect timed out` | IP/route/SG/whitelist/DNS/proxy | Endpoint/VPC/DNS, driver `connectTimeout` |
| `SocketTimeoutException: Read timed out` | Old socket hung, RDS unresponsive, slow SQL | Driver `socketTimeout`, query/lock wait, DB status |
| DNS resolves old IP | JVM/security DNS cache/CoreDNS TTL | Resolve from same pod/runtime, TTL evidence |
| `UnknownHostException` | Endpoint typo, DNS outage, negative cache | Console endpoint, CoreDNS, JDK security properties |
| TLS handshake failed | CA/SNI/cert rotation/hostname mismatch | Truststore, sslMode, endpoint; **không disable TLS** |
| After failover only writes fail | Read-only endpoint/role or proxy routing | Current primary, `@@read_only`, Console |
| Reads old data from replica | Replication lag/consistency | Query primary, replication lag dashboard |
| Pool recovers but orders duplicated | Blind retries/new idempotency keys | Business ledger, unique constraints |
| Order exists but event missing | Dual-write DB → MQ not atomic | Outbox; reconcile pending events |
| RDS proxy frontend alive, transaction lost | Persistent connection limitation | Uncommitted TX restrictions, proxy version |
| Persistent connections not available in Console | Edition/proxy type/engine unsupported | Product feature matrix |
| DB recovers but app does not | Pool stale, DNS cache, auth rotation, connection leak | JVM/pod logs, Hikari metrics, DNS/client config |
| App pod restarts every 5s | Liveness probe depends on DB | Separate readiness/liveness |
| Too many connections right after recovery | Pods×pool restart storm | RDS max_connections, HPA, admission controls |
| Requests hang > gateway timeout | Driver `socketTimeout` longer than caller deadline | Query timeout/cancel/async handling |
| `Access denied` after role change | Account permissions/secret rotated | DB users, RDS whitelist, credential provider |
| Transaction rollback unclear | Connection lost during COMMIT | Query by stable key on primary |
| Proxy appears healthy, SQL errors persist | Backend session state lost or read/write mode | Proxy logs/connection type, transaction state |
| Failover moved primary Region but data missing | Async DR replication RPO gap | Check replication checkpoint, reconcile |
| Repeated deadlocks after switch | Contention/batch retry storm | SQL locks, transaction sizes, retry budgets |
| Billing spikes | Proxy/extra nodes/log volume/retries | Resource inventory, SLS/CloudMonitor/billing |

### 16.2. SQL read-only diagnostic snippets

~~~sql
-- On the RIGHT lab endpoint/primary after access approval:
SELECT @@hostname AS node_host;
SELECT @@server_uuid AS server_uuid;
SELECT @@read_only AS is_read_only;
SELECT @@global.max_connections AS max_connections;
SHOW GLOBAL STATUS LIKE 'Threads_connected';
SHOW GLOBAL STATUS LIKE 'Threads_running';

-- Lệnh slow query/replication/status khác theo RDS engine/version.
-- Không dùng KILL PROCESSLIST hoặc thay đổi global server variables
-- trên production chỉ để kiểm connection failover.
~~~

`@@hostname` có thể không phải DNS endpoint, và proxy có thể thay đổi cách trình bày backend session; **không đọc một biến như nguồn sự thật duy nhất**. Với PostgreSQL sẽ cần SQL khác (`pg_is_in_recovery()`, `pg_stat_activity` tùy quyền), không chạy MySQL snippet lên RDS PG.

### 16.3. Nguyên tắc phân biệt connectivity vs correctness

- **Connectivity recovered:** `SELECT 1` qua new connection thành công.
- **Write path recovered:** Có thể thực thi **một idempotent write** trên current writable primary.
- **Transaction state resolved:** Các unknown commits có authoritative status.
- **Business recovered:** Payment/order/enrollment/outbox reconciliation hoàn tất và SLO trở lại baseline.
- **DR recovered:** Region/replication state/RPO/failback được đo và duyệt.

Một dashboard “RDS Running” chỉ chứng minh service-level status, **không chứng minh các dòng sau đã đúng**.

## 17. Runbook khôi phục database failover cho Java services

### 17.1. Giai đoạn A — phát hiện và bảo vệ hệ thống

1. **Xác định incident scope:** Region, RDS/PolarDB instance/cluster, edition, proxy type, primary AZ, ứng dụng/pods bị ảnh hưởng.
2. Thu thập **RDS/PolarDB switchover logs**, planned maintenance events, HA status, timestamps; không giả định ngay mọi lỗi là failover.
3. **Đo user impact:** affected requests, 503/504, p95, orders/charges chưa rõ outcome, outbox backlog.
4. Giới hạn incoming DB work bằng **bulkhead/route throttling**; không để mọi client retry vô hạn.
5. Tách **read-only/cacheable traffic** khỏi writes quan trọng; nếu có cached read được chấp thuận thì degrade rõ ràng thay vì success giả.
6. Bảo toàn incident evidence/Request IDs/SQLState/root causes với redaction, không log credentials.
7. Tránh **manual restart tất cả pods/RDS cùng lúc**; có thể tạo reconnect storm và làm mất forensic evidence.

### 17.2. Giai đoạn B — xác định tại sao kết nối chưa phục hồi

8. Kiểm **RDS endpoint từ Console**, hostname/port/VPC/whitelist và DNS resolution từ cùng pod/VM.
9. Xác nhận **new primary/role** đã sẵn sàng, kiểm read-only mode/replication delay, proxy endpoint và eligibility persistent connections.
10. Phân loại lỗi **Hikari pool acquire** hay **JDBC connect/socket timeout**. Đo active/idle/pending; không chỉ dựa một log line.
11. Kiểm JVM DNS cache, CoreDNS/NodeLocal DNS, networking, TLS/cert, credential rotation, DB max_connections và RDS CPU.
12. Nếu connections stale, để Hikari **evict/replenish** theo validation/exception; chỉ soft-evict pool-wide sau khi có bằng chứng và đã duyệt.
13. Nếu các pods mở quá nhiều sockets, giảm **concurrent admission** và stagger recovery/backoff; không tăng pool-size vô hạn.
14. Đừng disable TLS hoặc dùng IP primary để “tạm fix”; hai giải pháp này phá security/HA contract.

### 17.3. Giai đoạn C — phục hồi dữ liệu và nghiệp vụ

15. Đợi **first successful read** và **first safe write**; ghi chính xác application RTO từ event bắt đầu.
16. Với transaction failures, phân loại **safe retry / unknown commit / permanent failure** và mở reconciliation cho unknown.
17. Query **authoritative primary** theo stable key, không dùng read replica lagged để suy "row chưa tồn tại".
18. Drain **pending outbox**, kiểm MQ lag, consumer inbox và tránh duplicate payment/enrollment effects.
19. Đối soát orders, seat inventory, charges, grants và external provider ledger; **không trả business complete** trước bằng chứng.
20. Kiểm RDS/proxy/replica topology đã ổn định, cũng như DNS TTL, pool state và circuit closed.
21. Ghi postmortem: timeline, fault reason, RTO, RPO/data loss nếu có, unknown outcomes, retries, errors, cost và preventive actions.

### 17.4. Việc không được làm trong incident

- Không `DROP TABLE`/delete `orders` để dọn “unknown state”.
- Không bật `autoReconnect=true` rồi xem như rollback đúng.
- Không tăng `socketTimeout` lên vô hạn khiến Java threads bị kẹt lâu hơn.
- Không retry `POST /payments`/`INSERT order` bằng key mới.
- Không tắt auth/TLS hoặc mở public RDS endpoint vì VPC failover.
- Không xóa Hikari pool/khởi động lại toàn bộ app theo phản xạ khi một connection trả lỗi business.
- Không failover Region B khi chưa xác minh replication checkpoint/split-brain risk.
- Không xóa outbox pending/consumer DLQ để dashboard xanh.
- Không làm manual switchover/làm hỏng DB shared production để “kiểm tra độ bền”.
- Không thông báo “đã hồi phục 100%” chỉ vì `SELECT 1` thành công.

## 18. HA, DR, bảo mật và chi phí

### 18.1. HA failover ≠ backup/PITR ≠ cross-Region DR

| Cơ chế | Mục tiêu | Không bảo đảm |
| --- | --- | --- |
| **RDS HA primary/secondary** | Phục hồi availability khi một node lỗi | Transaction không bao giờ nhận exception; tránh mọi data loss fault models |
| **PolarDB cluster failover** | Promote new primary trong cùng cluster topology | Không có gián đoạn, mọi session/TX sống sót |
| **Database proxy** | Frontend availability, routing, pooling, tính năng persistent connections có điều kiện | Preservation của uncommitted TX hoặc exact-once write |
| **Backup/PITR** | Khôi phục dữ liệu sau deletion/corruption tại point-in-time được hỗ trợ | Instant failover không downtime |
| **Cross-Region DR** | Phục hồi khi cả Region gặp sự cố | Zero-RPO nếu replication async hoặc source/target thiếu đồng bộ |
| **Business ledger/outbox** | Đối soát giao dịch sau response loss và phát events an toàn | Tự sửa data corruption nếu không có backup/audit |

**RPO** là lượng dữ liệu tối đa có thể mất trong fault model; **RTO** là thời gian khôi phục được chấp nhận. RTO đo từ **user/business service**, không chỉ Cloud Console hiển thị Running. RPO không thể được suy trực tiếp từ “primary changed successfully”.

### 18.2. Kế hoạch cross-AZ và cross-Region

- Đặt ACK pods ở nhiều Availability Zones nếu workload/capacity cho phép, tránh cùng AZ với một điểm lỗi.
- Dùng RDS HA/cluster edition phù hợp và **private endpoint** qua VPC.
- Đánh giá DB proxy type/HA bằng feature matrix, không tự xây one-node proxy choke point.
- Với cross-Region, xây **replication/checkpoint observability, DNS/gateway switch, writer fencing, split-brain avoidance**.
- Khi chuyển write authority sang DR Region B, các services phải **ngừng ghi A** theo failover protocol; không mở hai writable primaries tự phát trên dữ liệu chung.
- Reconcile DB orders/outbox với ApsaraMQ, payment provider và application ledgers sau failover; điều kiện **failback** cần có runbook riêng.
- Định kỳ diễn tập, không chờ thực sự mất Region mới biết transaction recovery assumptions sai.

### 18.3. Bảo mật cho JDBC và RDS

1. **Private VPC endpoint** khi ứng dụng ACK/ECS truy cập RDS; Security Groups, DB whitelist và network policies theo least privilege.
2. **TLS/hostname verification** theo engine/endpoint; không `sslMode=DISABLED`/`trustServerCertificate=true` để chữa timeout.
3. **DB account** chỉ quyền cần (SELECT/INSERT/UPDATE trên schema cụ thể); không dùng root/admin credentials cho application.
4. **Secrets Manager/Kubernetes Secrets** với quyền truy cập phù hợp; không log `DB_PASSWORD` hay query parameters nhạy cảm.
5. **Rotate secrets** có kế hoạch chuyển connections/pools; password đổi có thể làm **new connections fail** trong khi old sessions chưa expire.
6. **JDBC URL** không được xây từ hostname do client gửi (SSRF/data exfiltration/credential leakage). Endpoint lấy từ trusted configuration.
7. **Session state và tenant context** không được tin khi proxy tái tạo backend; dùng authorization ở application và row-level tenant scopes.
8. **Audit operations:** ai bật/tắt proxy, failover RDS, thay endpoint, đổi Security Groups/whitelist, sửa pool configs.
9. **Logs/traces** phải redacted, có retention và quyền truy cập tối thiểu; chứa trace ID/business key hash thay raw PII.
10. **DR credentials/network** phải được chuẩn bị trước; không mở công khai DB Region B chỉ để khôi phục nhanh.

### 18.4. Cost model cho HA và recovery

\[
C_{\text{monthly}} \approx
C_{\text{RDS edition/storage/backup}}+
C_{\text{proxy if billed}}+
C_{\text{ACK/ECS capacity}}+
C_{\text{cross-AZ/Region traffic}}+
C_{\text{monitoring+logs}}+
C_{\text{DR/operations}}.
\]

Đây là **mô hình hoạch định**, không phải công thức bill chính thức. Pool-size 12→40 không nhất thiết tăng **phí RDS trực tiếp trên mỗi socket**, nhưng có thể tăng **required DB instance capacity, CPU/memory, number of proxies, blocked threads và cloud network resources**. Bật dedicated proxies, multi-AZ, DR replication hay SLS retention đều có thể phát sinh phí tùy product/Region.

**Hiệu năng và chi phí:** một read-only cache giúp giảm DB queries, một global rate limit giúp tránh connection storm, còn outbox tăng disk/index writes nhưng bảo vệ event intent. Cần so **cost per successful business transaction** và incident impact, không chỉ giá instance một giờ.

### 18.5. Checklist GO/NO-GO

| Câu hỏi | Điều kiện GO |
| --- | --- |
| App dùng managed endpoint đúng? | Có, hostname không bị pin IP |
| TCP/TLS/DNS từ mỗi AZ hoạt động? | Đã test với private VPC |
| Driver/Hikari timeout hợp SLA? | Connection acquire, connect, read, query và deadline tách biệt |
| Pool capacity hợp DB max connections? | Pods×pool tính cả HPA headroom |
| Hikari detects dead connections? | Staging failover chứng minh evict/new connection |
| Retry bounded & fresh TX? | Không retry trong transaction đã hỏng |
| Unknown COMMIT được xử lý? | Stable idempotency key + primary lookup |
| MQ/order/event đúng sau failover? | Outbox/inbox/reconciliation tests PASS |
| RDS proxy persistent feature understood? | Edition/type/limitations đã xác minh |
| Read replica lag accounted? | Critical read-after-write đi correct endpoint |
| Monitoring/alert đủ? | Pool+SQLState+RDS logs+business effects |
| Liveness/readiness an toàn? | DB outage không gây pod restart storm |
| Security/VPC/TLS/Secrets đúng? | Auth least privilege, không exposure ngoài |
| Manual switchover/DR drill được duyệt? | Chỉ trên lab/staging, không trên shared prod |
| Runbook/owner/rollback có? | RTO/RPO, unknown reconciliation và failback rõ |
| Cost có kiểm soát? | Budget alerts và cleanup plan |

## 19. Case study: Enrollment chưa hoàn tất sau RDS failover

### 19.1. Bối cảnh

Một nền tảng học Java trên Alibaba Cloud:

- 10 pods `order-service` trên ACK, mỗi pod Hikari `maximumPoolSize=30`.
- RDS MySQL High-availability Edition, app kết nối private instance endpoint.
- API `POST /orders` có SLO p95 **400ms** ở trạng thái bình thường.
- Peak 300 incoming requests/s, 40% gọi DB write; nhiều người chung khóa học.
- Khi planned switchover, primary chuyển AZ, Hikari logs báo `Communications link failure` và `Connection is not available`.
- Client nhận HTTP 504 một số requests nên retry với **order ID mới**.
- `read-service` query read replica ngay sau failover, không thấy một số committed orders.
- Spring Boot liveness probe kiểm `SELECT 1` mỗi 5 giây, khiến nhiều pods cùng restart.
- Một nhóm ops bật `autoReconnect=true` và tăng `socketTimeout=120000ms` nhưng không xử lý unknown COMMIT.
- Outbox hiện tại chỉ được insert sau call `KafkaProducer.send()`, nên có dual-write window.
- Monitoring chỉ hiển thị CPU của RDS và DB state Running, không có pool pending/unknown business effects.

Tất cả số liệu là **đầu vào giả định để dạy kiến trúc**, không phải kết quả đo Alibaba Cloud.

### 19.2. Xác định các failure modes

1. Tổng maximum theoretical app pool connections = **10×30=300**, chưa gồm batch/other apps.
2. Chuyển primary khiến old sockets mất giá trị; endpoint stable không cứu session.
3. Hikari acquire failures có thể do **RDS unavailable**, **pool saturation** hoặc **restart storm**; phải đo.
4. `autoReconnect=true` không khôi phục atomic transaction sau COMMIT timeout.
5. Read replica có thể stale sau switch; reconciliation phải đọc **current writable primary**.
6. Client dùng order ID/idempotency key mới có thể tạo duplicate dù retry một request logic.
7. Liveness có DB phụ thuộc làm pods bị kill/restart trong khi RDS đang hồi phục, khiến attempts tăng.
8. Dual-write DB→MQ không có outbox đúng transaction làm mất event nếu crash giữa commit và publish.
9. 120s socket timeout có thể giữ threads quá lâu so với HTTP deadline.
10. Không có status lookup nên client/app không xác định được unknown outcomes.

### 19.3. Kiến trúc cải tiến

~~~mermaid
flowchart TD
  CLIENT["Client with stable Idempotency-Key"] --> GW["Gateway bounded retries/deadline"]
  GW --> ORDER["order-service on ACK"]
  ORDER --> GATE["Bulkhead / circuit breaker / controlled retry"]
  GATE --> HIKARI["HikariCP / MySQL Connector/J"]
  HIKARI --> EP["RDS private HA endpoint"]
  EP --> PRIMARY["Current writable primary"]
  ORDER --> TX["Order + outbox in one DB TX"]
  TX --> PRIMARY
  TX --> PUB["Outbox dispatcher"]
  PUB --> MQ["ApsaraMQ"]
  MQ --> ENROLL["Idempotent enrollment consumer"]
  ORDER -.-> OBS["Pool+RDS+business metrics"]
  PRIMARY -.-> OBS
~~~

**Điểm thay đổi quan trọng:**

- Không hardcode RDS IP, kiểm DNS cache/driver; Hikari tự thay physical connections khi phát hiện broken.
- Chọn pool max dựa trên **RDS max_connections/replicas count**; nếu giảm pool 30→12 trên 10 pods thì max theoretical còn **120** thay vì 300, nhưng phải **load test** vì có thể tăng pool waits.
- Bounded retry 2–3 attempts cho safe reads; writes có **unique key và primary status query**.
- Gộp order+outbox trong một RDS transaction; MQ publisher retry/dedupe.
- Tách liveness khỏi DB; readiness có hysteresis/degraded mode.
- Cache/queue cho tasks dài, expose 503/Retry-After khi không thể nhận thêm work.
- Canary release connection settings qua 1–2 pods trước khi áp toàn cluster.
- SLO gồm **application connection RTO** và **business reconciliation**, không chỉ RDS Running.

### 19.4. Bài toán định lượng

Tại peak 300 incoming RPS, 40% requests gọi DB write ⇒ **120 write requests/s**. Nếu mean DB transaction duration bình thường 0.08s, concurrency trung bình 120×0.08 = **9.6**. Khi failover/lock contention làm mean tăng 2s, nhu cầu in-flight trung bình (nếu vẫn nhận 120/s) là 120×2 = **240**. Không thể xem Hikari pool 120 sockets là đủ cho 240 in-flight mà **không có queue/admission**.

Nếu mỗi pod 30 pool slots và HPA scale 10→20 pods, theoretical capacity có thể lên **600 connections** trong khi **RDS max_connections không tăng**, làm failover đổ vỡ. Cần sizing tổng và circuit/bulkhead.

**Little's Law chỉ là xấp xỉ steady-state**, không kết luận p99 hay throughput khi hệ mất cân bằng. Mọi con số trong case là giả định; kết quả phải đo bằng load test/incident drill.

### 19.5. Nhiệm vụ thiết kế cho người học

1. Vẽ timeline client call → JDBC transaction → RDS switch → COMMIT response loss.
2. Viết bảng phân biệt Hikari `connectionTimeout`, Connector/J `connectTimeout/socketTimeout` và Spring TX timeout.
3. Giải thích vì sao pool không tự giữ được session transaction cũ sau failover.
4. Chọn RDS instance endpoint, proxy endpoint hoặc PolarDB primary/cluster endpoint cho từng operation.
5. Tìm nguy cơ stale DNS và cách kiểm TTL trên JVM/CoreDNS.
6. Phân loại SQLState `08`, deadlock `40001`, auth error và duplicate-key.
7. Đề xuất bounded retry owner/budget có jitter, không nhân retry qua 3 tầng.
8. Tạo schema order với unique tenant+idempotency key và request hash.
9. Giải thích cách xử lý COMMIT ACK lost và tra primary trước retry.
10. Thay dual-write bằng transactional outbox, consumer inbox/dedupe.
11. Thiết kế RDS proxy persistent strategy và nêu trường hợp active TX không survive.
12. Sửa liveness/readiness để tránh pod restart storm.
13. Lập dashboard pool active/idle/pending, SQLState errors, RDS role và outbox lag.
14. Lập staging switchover drill có approval, không tác động production.
15. Viết runbook khôi phục với app RTO, reconciliation RTO và business correctness.
16. Tính connections/headroom khi HPA scale, xác định NO-GO khi RDS max connections thiếu.
17. Nêu cách xác nhận không duplicate charge dù client retry.
18. Lập kế hoạch DR Region B với RPO và chống split brain.
19. So sánh chi phí dedicated proxy/HA/backup với impact của downtime.
20. Chuẩn bị strategy rollback nếu cấu hình `socketTimeout` quá ngắn làm false timeouts.

### 19.6. Rubric nghiệm thu

| Tiêu chí | Bằng chứng |
| --- | --- |
| Connection architecture | Managed hostname, no IP pinning |
| Pool lifecycle | Evict broken, reconnect, metrics |
| Timeout semantics | JDBC vs Hikari vs business deadline |
| Transaction correctness | Unknown COMMIT never assumed rollback |
| Idempotency | Unique key/fingerprint and primary lookup |
| Retries | New TX, bounded backoff/jitter, one owner |
| Read consistency | Replica lag not used to prove missing committed row |
| Proxy | Persistent connection restrictions understood |
| ACK resiliency | Liveness/readiness/bulkhead, no restart storm |
| E2E messaging | Outbox/inbox and reconciliation |
| Security | VPC/TLS/credentials least privilege |
| Observability | App RTO + unknown outcomes + business state |
| Cost/DR | RPO/RTO and SKU/proxy economics |
| Safety | Tests only in authorized lab |

## 20. Câu hỏi tự kiểm tra

1. RDS primary/secondary switchover có giữ nguyên hostname endpoint không?
2. Nếu endpoint vẫn giữ, vì sao JDBC connection đang mở có thể hỏng?
3. Có nên đặt IP primary của RDS trực tiếp trong JDBC URL không?
4. RDS Basic Series có cùng cơ chế primary/secondary HA như High-availability Edition không?
5. PolarDB cluster endpoint khác primary endpoint như thế nào?
6. Thời gian gián đoạn PolarDB khi bật hot standby có luôn bằng 0 không?
7. Java security property nào ảnh hưởng caching DNS lookups thành công?
8. Giảm DNS TTL có làm socket JDBC đang mở tự kết nối lại không?
9. Hikari `connectionTimeout` giới hạn gì?
10. Connector/J `connectTimeout` có cùng phạm vi với Hikari `connectionTimeout` không?
11. `socketTimeout` của Connector/J dùng đơn vị gì và chặn gì?
12. `validationTimeout` phải có quan hệ nào với `connectionTimeout`?
13. Hikari `keepaliveTime` kiểm connections idle hay active?
14. `maxLifetime` có cưỡng chế cắt transaction đang chạy không?
15. Hikari `minimumIdle` có ảnh hưởng số connections khi HPA scale không?
16. Vì sao không khuyến nghị `autoReconnect=true`?
17. SQLState bắt đầu bằng `08` thường chỉ nhóm lỗi gì?
18. Có thể retry mọi `SQLException` vô hạn sau failover không?
19. Khi JDBC connection thất bại trong transaction, có nên reuse cùng EntityManager không?
20. `@Retryable` nằm trong một `@Transactional` có rủi ro gì?
21. Vì sao retry phải ở **ngoài transaction boundary**?
22. Nếu RDS đã commit nhưng response `COMMIT` mất, client nhìn thấy gì?
23. Tại sao timeout không chứng minh DB rollback?
24. Stable `Idempotency-Key` có ngăn một business operation tạo hai orders không, cần constraint nào?
25. Vì sao cùng key mà payload khác phải bị từ chối?
26. Khi reconnect sau unknown commit, nên query primary hay stale read replica?
27. Nếu replica chưa có row ngay sau failover, có thể kết luận primary chưa commit không?
28. RDS proxy persistent connections có giữ active/uncommitted transactions không?
29. Proxy general-purpose và dedicated có giống nhau về hỗ trợ failover persistent không?
30. Nếu frontend socket proxy còn sống, server session variables có chắc còn không?
31. Chỉ gọi `SELECT 1` thành công có đủ báo business recovered không?
32. Khi 10 pods mỗi pod max 30 Hikari, theoretical pool cap bao nhiêu?
33. HPA scale gấp đôi mà RDS max_connections giữ nguyên có rủi ro gì?
34. Liveness probe phụ thuộc RDS và restart pod liên tục có tác hại gì?
35. Circuit breaker + retries không giới hạn có tự giảm load storm không?
36. Outbox publisher có thể tạo duplicate message nếu MQ ACK mất không?
37. Consumer phải làm gì để không cấp quyền hai lần?
38. Cross-Region DR có thể mất data khi replication async không?
39. Backup/PITR khác HA failover thế nào?
40. Khi nào nên chủ động load shed thay vì tăng JDBC socketTimeout?
41. Tại sao không bỏ TLS hostname verification để “fix” connection timeout?
42. Lỗi `Access denied` nên giải bằng gì?
43. Metric nào cho biết Hikari pool đang thiếu slots?
44. Dùng physical IP của RDS khi failover có nguy cơ gì?
45. Một manual switchover lab có thể ảnh hưởng database khác cùng instance không?
46. Khi nào dùng dedicated database proxy hơn general-purpose, cần kiểm feature gì?
47. RPO và RTO khác nhau thế nào ở database và business layer?
48. Tại sao việc xóa pending outbox records để dọn dashboard là nguy hiểm?
49. Làm sao biết failover đã kết thúc đối với **user business transactions**?
50. Những yếu tố nào khiến pool reconnect đúng mà ứng dụng vẫn trả 503?

**Gợi ý đáp án:** 1 Có; 2 socket/session cũ gắn physical node; 3 Không; 4 Không; 5 proxy read/write split vs direct primary; 6 Không, có transient downtime; 7 `networkaddress.cache.ttl`; 8 Không; 9 chờ pool slot; 10 Không, driver TCP connect; 11 milliseconds và socket read; 12 validation nhỏ hơn connectionTimeout; 13 idle; 14 Không; 15 Có, tổng pods×connections; 16 session/transaction correctness; 17 connection exception; 18 Không; 19 Không; 20 retries có thể cùng TX hỏng; 21 new TX mỗi attempt; 22 lỗi/timeout, outcome unknown; 23 COMMIT có thể đã ghi; 24 PK/unique tenant+key; 25 tránh trả kết quả sai; 26 current primary; 27 Không; 28 Không; 29 Không, theo product matrix; 30 Không; 31 Không; 32 300; 33 reconnect storm/DB capacity; 34 liveness cascading restarts; 35 Không; 36 Có; 37 durable inbox/idempotent effects; 38 Có; 39 data recovery vs service availability; 40 khi queue/pool full/throttling; 41 MITM/credential risk; 42 permissions/credentials/whitelist; 43 active/pending/acquire timeouts; 44 IP cũ sau role switch; 45 Có; 46 kiểm planned vs failover persistent, cost; 47 data-loss budget vs recovery time; 48 mất event intent; 49 reconciliation + E2E SLO; 50 replica stale, missing credentials, proxy state, app circuit, DB locks, event backlog.

## 21. Tổng kết và tài liệu tham khảo chính thức

### 21.1. Nguyên tắc cốt lõi

**Khôi phục kết nối là điều kiện cần, không đủ cho khôi phục giao dịch nghiệp vụ.**

1. **Dùng managed endpoint** của RDS/PolarDB, không pin IP; primary role và DNS backend có thể thay đổi.
2. **TCP/JDBC sessions cũ có thể chết** sau failover dù hostname endpoint ổn định; pool phải evict/reconnect.
3. **Tách JDBC driver `connectTimeout/socketTimeout` khỏi Hikari `connectionTimeout/validationTimeout`** và overall transaction deadline.
4. **Không dùng `autoReconnect=true` làm giải pháp transaction**; không tiếp tục một transaction đã mất connection.
5. **Retry bounded với transaction mới** và jitter; không retry mọi SQL/POST mù, không nhân retry nhiều tầng.
6. **COMMIT ACK lost ⇒ outcome UNKNOWN**, dùng unique business key + authoritative lookup trên primary để tránh duplicate.
7. **Outbox/inbox** giúp không mất event sau RDS commit và tránh duplicate side effects khi ApsaraMQ delivery lặp.
8. **RDS proxy persistent connections có giới hạn**: frontend TCP survival không bảo toàn active transactions.
9. **Replica lag/DR async** khiến read không thấy row chưa chắc là data chưa từng commit; phân biệt consistency và RPO.
10. Trên ACK, **HPA×pool size, readiness/liveness, backpressure, DNS cache và credentials rotation** đều ảnh hưởng recovery.
11. **Đo business RTO** bằng success và reconciliation sau outage, không chỉ RDS status Running.
12. Thử chaos/failover **trên lab được ủy quyền**, có rollback và billing cleanup; không phá DB production.

### 21.2. Alibaba Cloud — ApsaraDB RDS

- [RDS MySQL — Manage primary/secondary switchover, stable endpoint, reconnect and timeout guidance (28/09/2026)](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/switch-workloads-over-between-primary-and-secondary-apsaradb-rds-for-mysql-instances)
- [RDS MySQL — Persistent database proxy connections, eligibility and limitations (12/10/2026)](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-persistent-connection-feature)
- [RDS MySQL — Dedicated proxy: failover persistent connection support and restrictions](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/the-dedicated-database-proxy-supports-persistent-connections-during-a-passive-primary-secondary-switchover)
- [RDS MySQL — Database endpoints and ports](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/view-and-change-the-internal-and-public-endpoints-and-port-numbers-of-an-apsaradb-rds-for-mysql-instance)
- [RDS MySQL — Why primary/secondary switchovers occur](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/reasons-for-primary-or-secondary-switchovers)
- [RDS MySQL — Troubleshoot database connection failures, DNS and endpoint usage](https://www.alibabacloud.com/help/en/rds/support/what-do-i-do-if-i-fail-to-connect-to-an-apsaradb-rds-instance)
- [RDS MySQL — GAD cross-Region DR promotion and possible data loss](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/perform-primary-secondary-role-switchover-for-disaster-recovery)
- [RDS PostgreSQL — Automatic/manual failover, endpoint continuity (28/09/2026)](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/switch-workloads-over-between-primary-and-secondary-apsaradb-rds-for-postgresql-instances)

### 21.3. Alibaba Cloud — PolarDB for MySQL

- [PolarDB MySQL — Automatic and manual failover, hot standby and transient disconnections (15/09/2026)](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/automatic-failover-and-manual-failover)
- [PolarDB MySQL — Cluster and primary endpoints (08/10/2026)](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/apply-for-a-cluster-endpoint-or-a-primary-endpoint)
- [PolarDB MySQL — Read/write splitting and consistency modes](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/read-or-write-splitting-2)
- [PolarDB MySQL — Endpoint behavior and failover](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/connection-connection-endpoints)

### 21.4. Java/MySQL/HikariCP/Spring Boot

- [MySQL Connector/J — Networking properties (connectTimeout, socketTimeout, tcpKeepAlive)](https://dev.mysql.com/doc/connector-j/en/connector-j-reference-configuration-properties.html)
- [MySQL Connector/J — High Availability/Clustering: why autoReconnect is not recommended](https://dev.mysql.com/doc/connector-j/en/connector-j-connp-props-high-availability-and-clustering.html)
- [HikariCP — Official configuration documentation (pool limits, validation, lifetime, keepalive)](https://github.com/brettwooldridge/HikariCP)
- [Spring Boot — Common application properties (spring.datasource.hikari.*)](https://docs.spring.io/spring-boot/appendix/application-properties/)
- [Java networking properties — DNS address cache TTL](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/doc-files/net-properties.html)
- [pgJDBC — Connection parameters and multi-host handling](https://jdbc.postgresql.org/documentation/use/)
- [Spring Framework — Transaction management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html)

### 21.5. Vận hành Alibaba Cloud

- [Container Service for Kubernetes (ACK)](https://www.alibabacloud.com/help/en/ack/)
- [CloudMonitor](https://www.alibabacloud.com/help/en/cloudmonitor/)
- [Simple Log Service (SLS)](https://www.alibabacloud.com/help/en/sls/)
- [Resource Access Management (RAM)](https://www.alibabacloud.com/help/en/ram/)
- [ApsaraDB RDS documentation](https://www.alibabacloud.com/help/en/rds/)

**Khi áp dụng vào production**, xác minh lại **RDS/PolarDB edition, actual primary/proxy endpoint, driver/Hikari/Spring versions, DNS/TLS, switchover constraints, SQL/transaction retry semantics, read consistency, quotas và billing**. Chỉ triển khai sau **authorized staging failover drill, measured RTO và reconciled business invariants**. Bài này là tài liệu kiến thức STEP 4, **không phải bằng chứng đã thực thi fault injection hay kiểm thử production**.
