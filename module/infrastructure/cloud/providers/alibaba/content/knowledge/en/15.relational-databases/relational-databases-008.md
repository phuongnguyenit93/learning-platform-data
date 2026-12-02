# Connection limit, connection pool và database proxy

## 1. Tại sao nhiều Pod lại báo “Too many connections”?

Một hệ thống bán hàng trên **Alibaba Cloud** chạy Spring Boot trong **Container Service for Kubernetes (ACK)**, có API trên ECS, worker xử lý đơn hàng và một số **Function Compute** nhận sự kiện. Cơ sở dữ liệu là **ApsaraDB RDS for MySQL**; báo cáo riêng có thể chạy trên **ApsaraDB RDS for PostgreSQL**. Ngày thường mọi thứ hoạt động, nhưng lúc khuyến mãi HPA tăng số Pod và các function được invoke đồng thời. RDS bắt đầu trả lỗi `Too many connections`, dù CPU database chưa chắc đạt 100%.

Nguyên nhân có thể là:

- Mỗi process tạo quá nhiều connections; **số replica nhân với pool size** vượt connection limit của RDS.
- Không dùng pooling nên mỗi request lại TCP/TLS/authentication, gây connection churn.
- Connection leak: code mượn connection nhưng không trả về pool.
- SQL hoặc transaction lâu: connections bị giữ, queue của pool tăng.
- Proxy sai loại pooling; transaction/session features làm backend connection bị **pinned**.
- Read/write splitting định tuyến query đến một node có giới hạn hoặc độ trễ khác dự kiến.

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng Alibaba Cloud từ RAM/VPC/ECS/OSS/database tới container, serverless, event integration, security, monitoring và cost control. Bài thuộc chương **Cơ sở dữ liệu quan hệ** và tập trung vào quản trị kết nối database khi ứng dụng mở rộng.

### Mục tiêu học tập

1. Phân biệt connection, session, transaction, active query, pool và proxy endpoint.
2. Đọc connection limits RDS MySQL/PostgreSQL, giới hạn instance, DB user và app pool.
3. Ước tính connection budget khi nhiều ACK Pods, ECS/FC instances, rolling deployments.
4. Cấu hình HikariCP trong Spring Boot với pool max, acquire timeout, idle và max lifetime.
5. So sánh MySQL database proxy, PostgreSQL database proxy và PgBouncer.
6. Phân biệt session/transaction pooling và điều kiện pinning.
7. Áp dụng read/write splitting mà không đọc sai dữ liệu vừa ghi do replica lag.
8. Giám sát active/idle/queued connections, query time, failure và backend health.
9. Thực hành, xử lý lỗi và kiểm soát chi phí/HA bằng test có giới hạn.

**Phạm vi:** ví dụ dùng database sandbox, không tạo nhiều connection trên production. Thông số, instance type và địa chỉ đều minh họa; chọn tính năng theo RDS engine/edition/proxy version/Region hiện hành.

## 2. Khái niệm: một connection không phải một query

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **TCP connection** | Kênh mạng client tới DB hoặc proxy | JDBC socket TCP 3306/5432 |
| **Database session** | Ngữ cảnh DB gắn connection/phiên | User, schema, session variables |
| **Transaction** | Đơn vị ACID được commit/rollback | `BEGIN` → `UPDATE` → `COMMIT` |
| **Query** | SQL statement; chạy ngắn hoặc rất lâu | `SELECT`, `INSERT`, `CALL` |
| **Concurrent connections** | Số session đang mở | 320 client sessions |
| **Active queries** | Số query đang chạy, khác idle connections | 20 đang chạy trên 320 sessions |
| **Application-side pool** | Tập connections tái sử dụng trong một app instance/JVM | HikariCP max=10 |
| **Proxy frontend connection** | Client session đến proxy | 500 clients đang nối proxy |
| **Proxy backend connection** | Connection từ proxy tới RDS node | 60 backend connections |
| **Read replica** | Node phục vụ read, có thể trễ primary | RDS read-only instance |

Một DB có 500 connections mở nhưng chỉ 15 active statements vẫn có thể hết slots và từ chối request mới. Ngược lại 40 SQL nặng có thể làm CPU/IO/locks bão hòa dù còn hàng trăm slots.

~~~mermaid
flowchart TB
    USER["HTTP/Event requests"] --> APPS["ACK Pods / ECS / FC instances"]
    APPS --> POOL["Application pool: HikariCP"]
    POOL --> ROUTE{"Direct DB hay proxy?"}
    ROUTE -->|Direct| PRI["RDS primary: max_connections"]
    ROUTE -->|Proxy| FE["Proxy frontend sessions"]
    FE --> BE["Backend pooling, pinning, read/write rules"]
    BE --> PRI
    BE --> REPLICA["Read-only RDS nodes"]
    PRI --> DB["CPU / Memory / Locks / IO"]
    REPLICA --> DB
~~~

**Một Pod dùng 10 JDBC connections không có nghĩa toàn cluster chỉ mở 10.** Mỗi process có pool riêng; proxy còn có thể nhân connections sang nhiều backend nodes.

## 3. Ba kiến trúc phổ biến

### 3.1. Direct connection

~~~text
Spring Boot (Hikari pool 8) ─────────► RDS MySQL primary
                                      8 backend sessions từ process đó
~~~

Ưu điểm: ít thành phần, session semantics rõ; JDBC/Hibernate và migration tool tương thích. Nhược điểm: số client connections tăng theo replica count. **Direct + Hikari hợp lý khi số app instances đã được kiểm soát và workload cần session state ổn định.**

### 3.2. App pool → MySQL database proxy

~~~text
Pod A Hikari ──┐
Pod B Hikari ──┼─► Proxy endpoint ─► RDS primary: write
FC worker ─────┘                  └─► RDS read-only nodes: read
~~~

Proxy hỗ trợ read/write splitting, connection pooling, failover/persistent connections tùy edition và mode. **Đặt proxy vào giữa mà không chọn đúng pooling không tự bảo đảm giảm backend connections.** Tài liệu MySQL mô tả mô hình **1:N** nếu transaction-level pool tắt: một frontend session có thể có backend connection tới primary và các read-only nodes.

### 3.3. App → PgBouncer → PostgreSQL

~~~text
Spring Boot / Functions ─► PgBouncer endpoint (mặc định :6432)
                        └─► pooled backends ─► RDS PostgreSQL :5432
~~~

PgBouncer do RDS PostgreSQL cung cấp có port mặc định 6432, tách khỏi direct PostgreSQL 5432. RDS PostgreSQL còn có **Database Proxy** để read/write splitting và transaction-level pool (theo tính năng 2026). **PgBouncer và RDS Database Proxy là hai cấu hình/sản phẩm khác nhau**, không được dùng cùng tên và port trong hướng dẫn triển khai.

## 4. RDS MySQL: `max_connections` và giới hạn theo user

Hai tham số cần biết:

- **`max_connections`**: giới hạn số connections đồng thời của server/instance.
- **`max_user_connections`**: giới hạn của MySQL database user theo cơ chế phiên bản/cấu hình; không phải RAM user của Alibaba Cloud.

Tài liệu Alibaba Cloud cập nhật **19/08/2026** hướng dẫn chỉnh qua RDS Console/API trong giới hạn instance và cho biết các tham số có thể được áp dụng động. Điều đó **không** có nghĩa tăng trần vô hạn là an toàn: mỗi session cần memory/thread/file descriptors, nhiều query có thể gây OOM và latency.

### 4.1. Lệnh quan sát MySQL an toàn

~~~sql
SHOW VARIABLES LIKE 'max_connections';
SHOW VARIABLES LIKE 'max_user_connections';
SHOW GLOBAL STATUS LIKE 'Threads_connected';
SHOW GLOBAL STATUS LIKE 'Threads_running';
SHOW GLOBAL STATUS LIKE 'Max_used_connections';
SHOW GLOBAL STATUS LIKE 'Connections';
SHOW GLOBAL STATUS LIKE 'Aborted_connects';

-- Phụ thuộc quyền DB user; có thể thấy sessions của người dùng khác.
SHOW FULL PROCESSLIST;
~~~

| Metric | Ý nghĩa | Giới hạn khi suy luận |
| --- | --- | --- |
| `Threads_connected` | Connections đang mở, gồm idle/Sleep | Không bằng active query count |
| `Threads_running` | Threads đang xử lý, không Sleep | Không phải tổng connections |
| `Max_used_connections` | Đỉnh từng thấy | Không chứng tỏ sử dụng hiện tại |
| `Connections` | Tổng lần thử mở connection | Nếu tăng nhanh có thể do churn |
| `Aborted_connects` | Lỗi bắt tay/auth/network | Cần phân loại theo lỗi |

Với proxy endpoint, `SHOW PROCESSLIST` có thể tổng hợp từ nhiều backend nodes; không suy mọi dòng là một request hiện hoạt.

### 4.2. Những lỗi MySQL điển hình

| Lỗi | Nhóm nguyên nhân | Hướng đầu tiên |
| --- | --- | --- |
| `ERROR 1040 (HY000): Too many connections` | Hết slots DB | Xem max/threads/pools/idle |
| `ERROR 1203 (42000): ... max_user_connections ...` | Hết slots MySQL DB user | Kiểm user limit và workloads chia tài khoản |
| `ERROR 1045 (28000): Access denied for user` | Auth/whitelist/account host | Không tăng max_connections |
| `Communications link failure` | Network/failover/socket/TLS | Xem endpoint, VPC/SG, timeouts |
| Query timeout/deadlock | SQL/lock/IO | Xem SQL và transaction |

**Không `KILL` hàng loạt sessions production** để chữa biểu đồ Threads_connected; có thể rollback transactions và gây lỗi nghiệp vụ. Cần xác định nguồn và thay đổi được phê duyệt.

## 5. RDS PostgreSQL: process, memory và reserved slots

PostgreSQL thường dùng backend process gắn connection, nên quá nhiều idle sessions cũng tiêu tốn memory/overhead. Giới hạn theo RDS instance specifications, engine version, reserved slots và roles.

### 5.1. Quan sát PostgreSQL

~~~sql
SHOW max_connections;
SHOW superuser_reserved_connections;
SELECT current_setting('max_connections')::int AS configured_max;

SELECT state, count(*) AS sessions
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY state
ORDER BY sessions DESC;

SELECT application_name, usename, state, count(*) AS sessions
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY application_name, usename, state
ORDER BY sessions DESC;

SELECT pid, application_name, state,
       now() - xact_start AS tx_age,
       wait_event_type, wait_event
FROM pg_stat_activity
WHERE xact_start IS NOT NULL
ORDER BY xact_start ASC
LIMIT 20;
~~~

**`idle in transaction` là tín hiệu nguy hiểm**: transaction có thể giữ locks và cản vacuum, đồng thời pin connection. **`idle` thông thường** có thể là pool giữ sẵn physical connections; không tự coi mọi idle là leak.

### 5.2. Lỗi PostgreSQL

- `FATAL: sorry, too many clients already` hoặc `SQLSTATE 53300`: hết slots.
- `remaining connection slots are reserved ...`: user ứng dụng chạm reserved boundary.
- `canceling statement due to statement timeout`: SQL timeout, **khác** connection limit.
- DNS/connection refused: kiểm endpoint, VPC/SG, readiness, không vội sửa max.

Chỉnh thông số RDS PostgreSQL qua **RDS Parameters** có change/rollback; một số giá trị có thể cần restart theo engine/edition. Không dùng `ALTER SYSTEM` tùy ý trên managed RDS.

## 6. Connection budget: tính toàn bộ quá trình mở rộng

**Công thức trần frontend theo cấu hình:**

\[
\text{Max frontend} \approx
\sum_i \left(\text{replicas}_{i,\max}\times
                  \text{poolMax}_i\right)
+ \text{batch/admin/migrations}.
\]

Đây là **trần số connections các app có thể mở**, không có nghĩa toàn bộ đã mở. Transaction-level proxy có frontend khác backend, nhưng vẫn phải tính giới hạn của cả hai tầng.

| Nguồn kết nối | Replica/instances tối đa | Pool mỗi process | Trần frontend |
| --- | ---: | ---: | ---: |
| Spring Boot `shop-api` | 20 | 12 | 240 |
| `checkout-worker` | 8 | 10 | 80 |
| `catalog-api` | 10 | 8 | 80 |
| FC order processor | 30 | 3 | 90 |
| ETL/admin tools | Các phiên có hạn | Budget riêng | 30 |
| **Tổng** | | | **520** |

Nếu DB dành **700 slots cho ứng dụng** (giả định đã trừ reserves), trần 520 chiếm khoảng **74,3%**, còn 180 slots cho spike/bảo trì. Không đặt budget sát 100%; reconnect sau failover, HPA và rolling upgrades có thể làm tổng tăng.

### 6.1. Rolling surge

Nếu `shop-api` có 20 Pods và rollout tạo thêm **5 surge Pods**, số connection tối đa của nó là:

\[
(20+5)\times12=300,
\]

tăng **60** so với 240. Cần tính **HPA maxReplicas và rollout maxSurge cùng lúc**; không chỉ nhìn số replica hiện tại.

### 6.2. Vì sao backend budget khác khi bật proxy?

- **MySQL proxy không có transaction pool**: frontend có thể tạo backend connections ở **nhiều DB nodes**, nên backend áp lực có thể lớn.
- **Transaction pool**: nhiều frontend sessions lần lượt dùng ít backend nếu transactions ngắn, không pinned.
- **Session pool**: giảm overhead mở connection giữa các client sessions ngắn; session còn mở thường vẫn giữ một backend.
- **PgBouncer**: frontend maximum và backend pool size là hai giới hạn khác nhau, chịu pool mode/user/db.

Không suy số backend bằng một công thức cố định cho mọi proxy mode; phải theo dõi actual backend sessions trong load test.

## 7. Pool lớn hơn không mặc định nhanh hơn

Số connection lớn không đồng nghĩa SQL nhanh. Nếu DB đang bão hòa CPU/IO hoặc lock, mở thêm connection có thể làm queue **bên trong DB**, tăng p99 latency.

Mô hình Little's Law dự toán **số connections đang được mượn**:

\[
L \approx \lambda\times W,
\]

trong đó \(L\) là concurrency trung bình giữ connection, \(\lambda\) là operations/giây, \(W\) là thời gian mượn connection (giây).

**Ví dụ:** mỗi Pod xử lý 60 RPS, mỗi request giữ DB connection trung bình 40ms:

\[
60\times0.040=2.4.
\]

Trung bình khoảng **2,4 connections đang bận** trong Pod, trước headroom cho p95/p99 và burst. Một pool max 8 hoặc 10 có thể là điểm bắt đầu kiểm thử, **không phải một giá trị tối ưu chung**. Nếu transaction gọi API bên ngoài 3 giây, thời gian giữ connection tăng mạnh.

### 7.1. Đo hai thời gian riêng biệt

- **Pool acquisition/wait**: chờ lấy connection từ Hikari/PgBouncer.
- **SQL execution**: câu lệnh thực thi sau khi đã có connection.

Pool wait cao, SQL nhanh và DB dư capacity có thể gợi ý pool max quá nhỏ hoặc leak. Pool wait cao kèm DB CPU/lock/IO cao thường cần **tối ưu SQL và giảm concurrency**, không chỉ tăng pool.

~~~text
100 concurrent requests
  ├─ 10 borrow connections → chạy SQL
  └─ 90 chờ trong application với timeout/backpressure

Pool hạn chế số query cùng tác động vào DB,
nhưng queue application vẫn cần giới hạn riêng.
~~~

## 8. Connection pool trong Spring Boot: HikariCP

HikariCP giữ một tập **physical JDBC connections** trong từng JVM. Khi code mượn connection, pool cho dùng một kết nối sẵn có hoặc tạo mới nếu chưa đến max; khi code `close()` qua wrapper đúng cách, connection **được trả về pool**, không nhất thiết đóng TCP.

~~~mermaid
sequenceDiagram
    participant HTTP as HTTP request
    participant APP as Spring Service
    participant P as HikariCP
    participant DB as RDS / proxy endpoint
    HTTP->>APP: GET /orders
    APP->>P: Borrow
    alt Có idle connection
        P-->>APP: Reuse
    else Chưa đạt pool max
        P->>DB: TCP/TLS/auth
        DB-->>P: Physical connection
        P-->>APP: New connection
    else Pool đầy
        P-->>APP: Wait up to connectionTimeout
    end
    APP->>DB: SQL
    DB-->>APP: Result
    APP->>P: Return to pool
    APP-->>HTTP: Response
~~~

| Cấu hình Hikari | Ý nghĩa | Rủi ro |
| --- | --- | --- |
| `maximumPoolSize` | Trần idle + in-use connections của **một pool** | Mỗi Pod có pool, tăng replicas nhân slots |
| `minimumIdle` | Mức idle pool cố duy trì | Cao gây idle connection storm khi nhiều Pod start |
| `connectionTimeout` | Thời gian tối đa chờ borrow | Quá dài tích lũy pending requests |
| `idleTimeout` | Dọn idle khi pool có thể co | Không phải SQL query timeout |
| `maxLifetime` | Tuổi thọ tối đa của physical connection | Nên tránh lớn hơn giới hạn server/network phù hợp |
| `keepaliveTime` | Kiểm connection idle còn sống | Tốn traffic, phải nhỏ hơn maxLifetime |
| `validationTimeout` | Thời gian kiểm tra kết nối | Không thay socket/query timeout |
| `leakDetectionThreshold` | Cảnh báo connection bị giữ quá lâu | Chẩn đoán, không tự giải phóng leaked connection |

Không đặt `minimumIdle=maximumPoolSize=50` trong hàng trăm Pod nếu connection budget không cho phép. Pool là **công cụ giới hạn concurrency và tái sử dụng**, không phải yêu cầu mọi process giữ nhiều connections nhàn rỗi.

## 9. Spring Boot HikariCP: cấu hình có giới hạn

Ví dụ ứng dụng Spring Boot kết nối **MySQL private/proxy endpoint**, dùng biến môi trường thay vì hardcode secrets:

~~~yaml
spring:
  datasource:
    url: jdbc:mysql://${MYSQL_HOST}:${MYSQL_PORT:3306}/${MYSQL_DATABASE}?useUnicode=true&characterEncoding=utf8
    username: ${MYSQL_USER}
    password: ${MYSQL_PASSWORD}
    hikari:
      pool-name: shop-api-mysql
      maximum-pool-size: 10
      minimum-idle: 2
      connection-timeout: 3000
      validation-timeout: 1000
      idle-timeout: 600000
      max-lifetime: 1500000
      keepalive-time: 120000
      leak-detection-threshold: 0
  jpa:
    open-in-view: false
~~~

**Các số dùng để minh họa benchmark, không phải defaults khuyến nghị toàn cục.** Hikari dùng **milliseconds** cho các giá trị timeout/lifetime này. `maximum-pool-size: 10` là 10 connections tối đa **mỗi JVM**. Nếu một workload có 24 Pods ở peak, trần của workload là 240 trước cộng batch/admin.

### 9.1. TLS và credentials

- `MYSQL_HOST` phải là đúng **private RDS endpoint hoặc database proxy endpoint**, không phải EIP/public DB endpoint để “cho dễ”.
- Trong production bật **TLS server certificate/hostname verification** theo MySQL Connector/J và CA RDS (ví dụ `sslMode=VERIFY_IDENTITY` kèm trust configuration phù hợp); cấu hình ví dụ trên chưa chứa đầy đủ TLS options.
- Mật khẩu lấy từ secret được cấp quyền; **RAM role không tự cấp DB SQL permissions**.
- Database whitelist/SG/VPC/DNS phải thông trước. Pool không thể sửa lỗi private routing.

### 9.2. Spring/JPA và thời gian giữ connection

`spring.jpa.open-in-view=false` giúp tránh kéo dài persistence context theo chu kỳ render HTTP trong nhiều hệ thống, nhưng không tự sửa mọi connection leak. Transaction boundaries phải có chủ đích; không đặt `@Transactional` bao quanh lời gọi dịch vụ ngoài, xử lý ảnh/OSS hoặc chờ queue.

**Ví dụ không nên làm:**

~~~java
// Pseudocode: transaction có thể giữ JDBC connection trong lúc chờ HTTP.
@Transactional
public void checkout(Order order) {
    orderRepository.save(order);
    externalPaymentClient.charge(order); // Có thể chờ vài giây.
    orderRepository.markPaid(order.id());
}
~~~

**Hướng xử lý:** transaction ngắn ghi order trạng thái `PENDING_PAYMENT` và outbox; commit; worker gọi API thanh toán ngoài transaction; sau đó update kết quả trong transaction khác, có idempotency key để tránh charge lặp. Thiết kế phải xét rollback/business consistency, không chỉ tách method để giảm pool hold time.

### 9.3. Mẫu JDBC đóng resource

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import javax.sql.DataSource;

public final class OrderLookup {
    private final DataSource dataSource;

    public OrderLookup(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean exists(long orderId) throws Exception {
        String sql = "SELECT 1 FROM orders WHERE id = ?";
        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, orderId);
            ps.setQueryTimeout(3); // seconds, theo JDBC driver.
            try (ResultSet rs = ps.executeQuery()) {
                return rs.next();
            }
        }
    }
}
~~~

Khi dùng Spring TransactionManager, không trộn mở/đóng connection tùy tiện với transaction-bound connection; có thể dùng `JdbcTemplate`, Spring Data hoặc API chuẩn trong transaction do Spring quản lý.

## 10. HPA, rolling update và Function Compute tạo connection storm

HPA tăng Pod, Cluster Autoscaler/GOATScaler bổ sung ECS, rồi mỗi Spring Boot process tạo Hikari pool; đồng thời Function Compute tạo instances theo event burst. RDS **không tự tăng connection limit tuyến tính** theo số Pod.

~~~mermaid
flowchart TB
    PEAK["Flash sale / event burst"] --> HPA["HPA: 6 → 24 Pods"]
    HPA --> PODS["Spring Boot 24 pools × 10 = 240"]
    PEAK --> FC["FC 40 instances × 3 = 120"]
    PODS --> TOTAL["360 frontend connections có thể mở"]
    FC --> TOTAL
    TOTAL --> C{"DB/proxy capacity đủ?"}
    C -->|Có| DB["RDS primary / proxy"]
    C -->|Không| ERR["Pool wait / Too many connections / 5xx"]
~~~

**Nên bảo vệ bằng nhiều giới hạn cùng lúc:**

1. `maximumPoolSize` và `minimumIdle` vừa phải; hạn chế startup connection storm, có jitter nếu cần.
2. HPA `maxReplicas` và behavior theo CPU/RPS nhưng có **DB connection budget**.
3. FC maximum on-demand instances, per-instance concurrency và connection reuse được kiểm soát.
4. Readiness chỉ báo Ready khi dependencies cần thiết đạt điều kiện, không tạo lỗi cascade bằng quá nhiều DB checks.
5. Circuit breaker, backpressure, bounded retries và job idempotency.
6. Nếu DB đã giới hạn CPU/IO, tối ưu SQL/index, giảm transaction time hoặc bổ sung read replicas; không chỉ mở max connections.

## 11. Connection leak và long-running transactions

| Mẫu lỗi | Kết quả | Cách tìm |
| --- | --- | --- |
| JDBC `Connection` không đóng | `hikaricp.connections.active` cứ tăng, không giảm | Leak logs, code path, stack trace |
| Transaction bao quanh HTTP call | Mượn connection lâu, pool wait | Distributed tracing, transaction duration |
| SQL scan không có index | Query chiếm connection và CPU/IO | Slow query/SQL Explorer, EXPLAIN |
| PostgreSQL `idle in transaction` | Giữ locks, cản vacuum, pin backend | `pg_stat_activity` và transaction age |
| Retry không giới hạn | Mở nhiều kết nối khi DB failover | Request logs, retry metrics |
| Long-running migration cùng pool ứng dụng | Chặn request quan trọng | Pool/job riêng, lịch bảo trì |

`leakDetectionThreshold` của Hikari **chủ yếu phát cảnh báo**, không tự thu hồi connection. Một transaction hợp lệ dài cũng có thể bị gắn nhãn nghi leak; xác minh bằng trace và logic code trước khi sửa.

### 11.1. Trong production, ai được KILL session?

Việc kill SQL sessions có thể rollback transaction, phá thứ tự tác vụ và kích hoạt retry hàng loạt. Chỉ DBA/SRE được cấp quyền thực hiện trong quy trình incident, sau khi xác định user/application owner, state, runtime và ảnh hưởng. Lab này không yêu cầu `KILL CONNECTION` hay `pg_terminate_backend`.

## 12. ApsaraDB RDS for MySQL Database Proxy

MySQL database proxy là tầng giữa ứng dụng và RDS, có thể cung cấp **read/write splitting, connection pooling, persistent connections, transaction splitting, SSL và HA** tùy edition/proxy version. Tài liệu cập nhật 09/10/2026 nêu điều kiện engine/edition: **MySQL RDS Basic Edition không hỗ trợ feature này**, cần High-availability/Cluster Edition và minor version phù hợp.

~~~mermaid
flowchart LR
    APP["Spring Boot / worker / FC"] --> END["RDS MySQL proxy endpoint"]
    END --> PRIMARY["Primary: writes / consistent reads"]
    END --> R1["Read-only node A: reads"]
    END --> R2["Read-only node B: reads"]
    RULE["Weights / replication-lag threshold / splitting"] -.-> END
~~~

| Loại | Đặc điểm | Billing |
| --- | --- | --- |
| **General-purpose proxy** | Tầng proxy dùng chung, hỗ trợ tính năng cơ bản theo edition | Tài liệu ghi miễn phí proxy; primary/read-only RDS vẫn tính tiền |
| **Dedicated proxy** | Chọn proxy node CPU/spec theo nhu cầu, một số deployment/HA tùy chọn | Trả phí proxy riêng, chưa gồm backend RDS |

**Bật proxy nhưng ứng dụng vẫn dùng primary endpoint = ứng dụng không đi qua proxy.** Phải đổi `MYSQL_HOST`/JDBC URL thành đúng **proxy endpoint** rồi verify. Có thể có nhiều proxy endpoints với read/write attribute khác nhau; **thêm endpoint không tự tăng throughput**, vốn phụ thuộc proxy nodes và DB backends.

### 12.1. Read/write splitting và replica lag

| SQL | Route thường thấy | Lưu ý |
| --- | --- | --- |
| `INSERT/UPDATE/DELETE/DDL` | Primary | Transaction/write permissions |
| `SELECT` thông thường | Read replicas theo weights khi được phép | Có thể thấy dữ liệu cũ |
| Đọc trong transaction, nhất là sau write | Primary hoặc transaction-splitting logic | Không suy route cứng nếu policy/hint đặc biệt |
| `SELECT ... FOR UPDATE` | Primary do cần lock | Không dùng như read báo cáo |
| Báo cáo chấp nhận trễ | Read-only endpoint/replica | Monitor replication lag |

Ví dụ ghi order trạng thái `PAID` rồi đọc ngay bằng query tách riêng qua read/write proxy: read replica có thể chưa nhận kịp event replication và trả `PENDING`. **Không lấy một proxy endpoint làm cam kết read-after-write strong consistency.** Chọn primary endpoint/transaction phù hợp hoặc cơ chế nhất quán được sản phẩm hỗ trợ cho luồng quan trọng.

### 12.2. Transaction splitting

MySQL proxy có **transaction splitting**, cho phép một số read **trước thao tác write** trong transaction đi tới read-only node để bớt tải primary. Việc bật/tắt và hành vi mặc định phụ thuộc mode/version. Tính năng này **không tự biến eventual read replica thành strong consistency** cho mọi read; test thực tế với ORM, isolation level và replica lag.

### 12.3. Mức nhất quán của MySQL proxy phải được chọn có chủ đích

Tài liệu Alibaba Cloud **Configure a consistency level** (28/03/2026) nêu MySQL proxy có ba mức **eventual**, **session** và **global consistency** trên proxy version/engine được hỗ trợ (ví dụ proxy version **2.25.1 trở lên** theo điều kiện tài liệu). Mức **eventual** là mặc định nếu không cấu hình khác:

| Consistency level | Cam kết phạm vi | Đánh đổi |
| --- | --- | --- |
| **Eventual** | Replica sẽ bắt kịp về sau, chưa chắc đọc ngay giá trị mới | Tốc độ tốt, có nguy cơ stale read |
| **Session** | Đọc sau ghi **trong cùng session** theo tính năng hỗ trợ | Proxy có thể chờ GTID/replica hoặc route primary, thêm latency |
| **Global** | Yêu cầu nhất quán mạnh hơn qua nhiều sessions trong phạm vi tính năng | Chi phí latency và primary fallback cao hơn |

Các mức mạnh hơn sử dụng theo dõi vị trí replication/GTID và **có thể tăng thời gian chờ hoặc tải primary**; không mặc định bật global consistency trên mọi endpoint. Điều kiện phiên bản, read/write attribute, timeout và ngữ nghĩa phải được kiểm chứng bằng test write-then-read cụ thể; giao dịch thanh toán có thể vẫn chọn **direct primary** để kiểm soát rõ hơn.

### 12.4. Mô hình 1:N khi không có transaction pool

Tài liệu usage notes nêu khi **transaction-level connection pooling bị tắt**, một frontend connection có thể tương ứng connections trên primary và **tất cả read-only nodes** của endpoint, nên giới hạn có thể bị ràng buộc bởi **backend yếu nhất**. Vì vậy "proxy hỗ trợ nhiều frontend clients" không đồng nghĩa backend có vô hạn slots.

## 13. MySQL proxy session pool và transaction pool

Theo tài liệu Alibaba Cloud cập nhật **27/10/2026**, MySQL proxy có hai kiểu pooling. Chúng **không phải** một tính năng duy nhất:

| Tiêu chí | Session-level | Transaction-level |
| --- | --- | --- |
| Mượn backend | Khi client session cần kết nối, có thể reuse | Khi thực hiện transaction/request |
| Trả backend | Khi client session kết thúc | Sau transaction nếu không bị pinned |
| Giảm handshake short-lived | Có | Có |
| Giảm backend connection khi nhiều sessions idle | Không đáng kể | Có thể giảm rõ |
| Session state | Tương thích hơn | Bị hạn chế với temp table, PREPARE, vars |
| App có HikariCP lâu sống | Có thể không đem nhiều lợi ích | Chỉ bật sau compatibility tests |
| Use case | Short sessions cần session semantics | FC/PHP, nhiều short transactions |

**MySQL transaction pool có giới hạn pinning.** Tài liệu liệt kê `PREPARE`, tạo temporary table, thay user variables, xử lý large packets (ví dụ >=16 MB), `LOCK TABLE`, multi-statement query và stored procedure khiến backend connection bị giữ cho tới khi frontend session kết thúc. Các hàm `LAST_INSERT_ID`, `ROW_COUNT`, `FOUND_ROWS` có những hạn chế độ đúng theo proxy minor version.

### 13.1. Ví dụ tạo session state (chỉ chạy trong lab)

~~~sql
-- Các lệnh này có thể làm MySQL transaction pool không multiplex.
CREATE TEMPORARY TABLE session_items (id BIGINT);
SET @shop_tenant = 101;
PREPARE stmt FROM 'SELECT 1';
~~~

JDBC/ORM có thể dùng server-side prepared statements, session SQL variables, temp tables hoặc driver-specific state. Trong transaction pool, backend có thể thay đổi giữa transactions; không giả định session state của transaction trước còn ở backend tiếp theo.

### 13.2. Generated keys

Không mặc định `SELECT LAST_INSERT_ID()` sau một hành động được proxy multiplex sẽ trả đúng cho mọi proxy minor version và session pattern. Ưu tiên **JDBC generated keys qua driver/protocol**, kiểm chứng trên proxy version và transaction boundary thật; nếu ứng dụng cần session identity lâu dài, dùng direct/session pool khi cần.

### 13.3. Kết hợp với HikariCP

Alibaba Cloud hướng dẫn **không nhất thiết cần bật proxy pooling** khi ứng dụng đã có Hikari/Druid/DBCP/C3P0 với số connections ổn định. Proxy vẫn có thể hữu ích cho read/write splitting/HA; nhưng việc bật thêm transaction pooling cần kiểm thử ORM, prepared statements và SQL state.

## 14. RDS PostgreSQL: PgBouncer pool do Alibaba Cloud quản lý

Trong RDS PostgreSQL, **PgBouncer** được bật từ **Database Connection → Enable PgBouncer** nếu engine/edition/minor version đáp ứng điều kiện. Tài liệu cập nhật **28/03/2026** nêu PostgreSQL 11+ với minor engine version phù hợp và một số edition hỗ trợ; không suy PostgreSQL 10/edition bất kỳ tự bật được PgBouncer.

- Cổng **PostgreSQL direct** mặc định `5432`.
- Cổng **PgBouncer** mặc định `6432`, có thể đổi theo console.
- Client dùng **hostname hiện có với port PgBouncer**, các tham số user/password/DB được giữ tương ứng.
- Tính năng do RDS quản lý được tài liệu nêu **miễn phí**, nhưng DB instance, networking và các sản phẩm khác vẫn tính phí.
- Khi tắt PgBouncer, app còn trỏ port 6432 sẽ lỗi kết nối; cần cutover/rollback app connection config trước.

~~~text
JDBC PostgreSQL direct:
  jdbc:postgresql://rds-private-host:5432/shop

JDBC qua RDS PgBouncer:
  jdbc:postgresql://rds-private-host:6432/shop
~~~

**Lưu ý:** port ở trên chỉ là defaults. Luôn dùng giá trị hiển thị trong RDS Console; kết nối phải nằm trên VPC private path và TLS/auth settings được duyệt.

### 14.1. Các pool modes trong PgBouncer

| Mode | Trả backend về pool khi nào? | Phù hợp | Lưu ý |
| --- | --- | --- | --- |
| **`session`** | Client session disconnect | Workload cần session state, `LISTEN`, temp tables, advisory locks | Không multiplex nhiều idle sessions hiệu quả |
| **`transaction`** | Kết thúc transaction | API/worker giao dịch ngắn, nhiều client connections | Prepared statements, session GUC, temp tables, advisory locks có giới hạn |
| **`statement`** | Sau từng SQL statement | Autocommit-only workload đơn giản | Không hỗ trợ multi-statement transaction bình thường |

`transaction` là default được tài liệu RDS PgBouncer nêu khi bật tính năng. **Không mặc định mọi Hibernate/JDBC workload đều tương thích:** một driver có thể tạo server-side prepared statements hoặc thay `search_path`/session config, vốn không được bảo đảm khi backend được trả về pool giữa transactions.

### 14.2. Tham số connection budget của PgBouncer

| Tham số | Điều khiển | Ví dụ khái niệm |
| --- | --- | --- |
| `pgbouncer.max_client_conn` | Số client connections đầu vào PgBouncer chấp nhận | 100 |
| `pgbouncer.default_pool_size` | Số backend connections trong một pool theo cách phân nhóm user/database | 20 |
| `pgbouncer.min_pool_size` | Mức backend pool tối thiểu theo cấu hình | 0 |
| `pgbouncer.query_wait_timeout` | Giới hạn chờ backend connection | 120 giây là một default tài liệu nêu |
| `pgbouncer.pool_mode` | Session/transaction/statement | `transaction` |

**Phân biệt:** `max_client_conn=100` **không** có nghĩa RDS tối đa 100 backend; `default_pool_size=20` **không phải** trần toàn instance nếu PgBouncer có nhiều database/user pools hoặc các connections direct khác. Số backend tổng phải đo bằng actual metrics và còn chịu `max_connections` RDS.

### 14.3. JDBC prepared statements, session GUC và schema migrations

Transaction pooling không duy trì cùng PostgreSQL backend session giữa các transactions. Những workload phụ thuộc vào `PREPARE`, named statements, `SET search_path` ngoài transaction, `LISTEN/NOTIFY`, advisory locks, temp tables, cursors và session-level extensions có thể lỗi hoặc thay đổi ngữ nghĩa.

Với **PostgreSQL JDBC**, cấu hình `prepareThreshold=0` có thể giúp tránh việc driver tự chuyển sang server-side prepared statements trong một số kịch bản; **không** tự đảm bảo tương thích mọi ứng dụng/proxy version. Kiểm thử ORM/migrations trong staging trước khi bật. Với schema migrations (`Flyway/Liquibase`), `pg_dump`, long analytics hoặc logical replication, ưu tiên **direct endpoint** hoặc session mode theo yêu cầu.

### 14.4. Metrics PgBouncer do RDS cung cấp

Tài liệu RDS **Enhanced Monitoring** có metrics như:

- `db.pgbouncer.client_connections.active` / `waiting`
- `db.pgbouncer.server_connections.active` / `idle`
- `db.pgbouncer.total_pooled_connections`
- `db.pgbouncer.num_pools`

Nếu **waiting clients** tăng trong khi server connections đã chạm ngưỡng, cần xem SQL hold time, transaction pinning và backend capacity. Không chỉ nâng `max_client_conn`, vì như vậy nhiều clients có thể chờ lâu hơn mà throughput DB không tăng.

## 15. RDS PostgreSQL Database Proxy không đồng nhất với PgBouncer

Alibaba Cloud có **database proxy cho RDS PostgreSQL** phục vụ **read/write splitting, transaction splitting, proxy endpoint** và các tính năng HA tùy edition. Tài liệu cập nhật **13/10/2026** nêu yêu cầu PostgreSQL version/edition/cloud disk và proxy nodes. Đặc biệt, tài liệu ngày **23/09/2026** mô tả **transaction-level connection pool được bật có chọn lựa ở proxy endpoint**.

### 15.1. Vì sao tài liệu có vẻ mâu thuẫn?

Một FAQ cũ về RDS PostgreSQL database proxy nói “không hỗ trợ connection pooling”, trong khi tài liệu **Configure a transaction-level connection pool** mới hơn xác nhận **proxy có thể bật transaction-level pool**. Đây là tình huống tài liệu/product thay đổi theo phiên bản. Khi triển khai:

1. Xem **DB proxy minor version**, edition và điều kiện khu vực thực tế.
2. Kiểm trong **Database Proxy → Proxy Endpoint → Modify Configuration** có lựa chọn transaction-level pool hay không.
3. Nếu không có, **không** giả định feature hiện diện; dùng PgBouncer/connection pool ứng dụng theo tính năng được hỗ trợ.
4. Nếu có, thử SQL/ORM/staging compatibility trước khi bật production.

**Đừng viết quy tắc tuyệt đối rằng “PostgreSQL database proxy không bao giờ có pool”**, cũng đừng giả định mọi proxy endpoint đã bật pool mặc định. Tài liệu RDS mới cho biết pooling trên PostgreSQL proxy **tắt mặc định** và thay đổi cấu hình thường áp dụng cho connections mới.

### 15.2. Khi nào dùng tính năng nào?

| Tùy chọn | Chức năng chính | Điều nên kiểm tra |
| --- | --- | --- |
| PostgreSQL **direct** | Ngữ nghĩa session đầy đủ, không thêm tầng proxy | Application pool size và max_connections |
| **RDS PgBouncer** port 6432 | Reuse backend, xử lý nhiều client connections | pool_mode, max_client_conn, default_pool_size, driver |
| **RDS PostgreSQL Database Proxy** | Read/write split, proxy endpoint, HA; transaction pool khi được hỗ trợ | Endpoint policy, lag, transaction semantics, feature version |
| App-side **HikariCP** | Reuse JDBC connections trong mỗi JVM | Tổng pool qua replicas, timeouts, leaks |

Không kết luận “cứ xếp Hikari → PgBouncer → Database Proxy → RDS thì tốt hơn”. Nhiều tầng có thể tạo các queue/timeout khác nhau và phức tạp hóa session state, observability, TLS/credential và troubleshooting. Chỉ chọn layering sau khi có mục tiêu rõ và load test.

### 15.3. PostgreSQL proxy transaction pool cũng có pinning

Tài liệu RDS PostgreSQL proxy liệt kê `PREPARE`, large packets, Copy/Flush modes, temp tables, sequences, views, cursors và active transactions là các điều kiện có thể pin backend. Khi dùng `CANCEL`, advisory locks, `LISTEN/NOTIFY` hoặc holdable cursors, tài liệu cảnh báo về tương thích. `pg_backend_pid()` có thể thay đổi giữa transactions; không dùng backend PID làm ID bền vững cho một client session.

## 16. Ma trận chọn direct, Hikari, proxy và PgBouncer

| Workload | Lựa chọn ban đầu để kiểm thử | Vì sao |
| --- | --- | --- |
| Spring Boot API 8 Pods, queries ngắn | **Hikari → primary direct** hoặc proxy nếu cần splitting/HA | App có pool, dễ quản lý session semantics |
| Spring Boot 80 Pods nhiều short transactions | Hikari tối ưu + MySQL proxy transaction pool **nếu tương thích** | Giảm backend sessions khi frontend nhiều |
| PHP/FC nhiều kết nối rất ngắn vào MySQL | MySQL proxy session/transaction pool | Giảm handshake/churn, phụ thuộc session state |
| RDS MySQL cần nhiều read replicas | Database proxy read/write endpoint | Read weights/lag thresholds, consistency |
| PostgreSQL web/API cần pool trung gian | **PgBouncer** hoặc proxy transaction pool được hỗ trợ | Giảm backend sessions cho nhiều clients |
| PostgreSQL migration/replication tool | **Direct PostgreSQL** | Session features, prepared statements, long-running operations |
| Transaction nhiều locks/SQL chậm | Tối ưu SQL/transaction trước | Pool không giải quyết lock/CPU bottleneck |
| Compliance cần audit nguồn client thật | Direct hoặc cấu hình proxy audit tương thích | Processlist IP/PID có thể là proxy backend |

### 16.1. Những câu hỏi phải trả lời trước khi đổi endpoint

1. Vấn đề thực tế là **hết DB connection slots**, **connection churn**, **SQL latency** hay **read throughput**?
2. Đang có bao nhiêu frontend sessions và backend sessions? Peak/duration/active ratio?
3. App phụ thuộc **server-side prepared statements, session vars, temp tables, advisory locks** hoặc `LAST_INSERT_ID()` không?
4. Có read-after-write consistency yêu cầu ngay hay chấp nhận replica lag?
5. Mạng VPC, RDS whitelist, SG, TLS CA và database user có được duy trì khi đổi endpoint?
6. Có thể **canary** một tỷ lệ traffic và rollback bằng connection string config không?
7. Tăng thêm proxy nodes/read replicas có chi phí và giới hạn gì?

## 17. Thao tác bật MySQL database proxy trong RDS Console

Hướng dẫn **mô tả** theo tài liệu năm 2026; giao diện có thể đổi:

1. Vào **ApsaraDB RDS Console**, chọn Region và **primary RDS MySQL instance**.
2. Kiểm **engine version, instance edition, minor version** đáp ứng điều kiện proxy; xác nhận instance đang dùng VPC/private endpoint.
3. Mở **Database Proxy → Enable**, chọn **General-purpose** hoặc **Dedicated** phù hợp tính năng/budget.
4. Chọn proxy nodes/zone/specifications theo nhu cầu và hướng dẫn của Console; không mặc định general-purpose có HA/nearest access giống dedicated.
5. Tạo/xem **proxy endpoint**, kiểm endpoint ID, private hostname, port, **Read/Write Attributes** và read weights nếu dùng read-only instances.
6. Nếu cần pooling, vào **Modify Configuration** của proxy endpoint, chọn **Transaction-level**, **Session-level** hoặc **Disable**. Đọc limitations theo engine/proxy minor version.
7. Đảm bảo RDS **whitelist** và VPC/SG cho client. Theo docs, MySQL proxy **chia sẻ IP whitelist với primary**, nhưng endpoint nằm trong VPC/vSwitch riêng theo cấu hình proxy; không đổi VPC của primary rồi nghĩ proxy tự chuyển mạng.
8. Từ workload sandbox, thử **private DNS/TCP/TLS/MySQL auth**, sau đó `SELECT 1`, read/write transaction và application smoke tests.
9. Canary đổi `MYSQL_HOST` của một nhóm Pod sang proxy endpoint; theo dõi DB connections, pool waits, replica lag, query errors, p95, 5xx, throughput.
10. Chỉ migrate phần traffic còn lại khi đạt tiêu chí; giữ kế hoạch **rollback về endpoint cũ** với DB session draining.

**Quan trọng:** Các thay đổi endpoint policy có thể chỉ áp dụng với **new connections**, nên rolling restart/drain pool có kiểm soát để tránh giữ connection cũ theo policy cũ. Không ngắt toàn bộ RDS sessions đột ngột.

### 17.1. PostgreSQL: bật PgBouncer hoặc proxy theo mục đích

- Với **PgBouncer**, RDS PostgreSQL Console → **Database Connection → Enable PgBouncer**, xác nhận port và chế độ pool. Đổi JDBC port sang `6432` nếu đó là port mới, đo metrics trong Enhanced Monitoring.
- Với **RDS PostgreSQL Database Proxy**, vào **Database Proxy**, bật theo điều kiện edition/cloud disk/engine, tạo proxy endpoint, chọn read/write policy; nếu thấy **transaction-level connection pool** ở endpoint configuration thì mới cân nhắc bật.
- **Không tự động bật cả hai** cho cùng một JDBC path. Bảo đảm connection string trỏ đến đúng sản phẩm đang dùng.

## 18. Bảo mật: proxy không thay IAM, SQL auth hoặc TLS

Đường kết nối private nên đi **ECS/ACK/FC trong VPC → RDS private/proxy endpoint**. Có proxy không có nghĩa database public; cũng không có nghĩa user đã được cấp SQL permission.

| Lớp | Kiểm soát | Nhận xét |
| --- | --- | --- |
| VPC/vSwitch/SG | Private routing, inbound/outbound rules | Không mở DB public chỉ để benchmark |
| RDS IP whitelist | CIDR thực sự được client/FC dùng | MySQL proxy dùng whitelist primary theo tài liệu |
| Database user/role | GRANT `SELECT/INSERT/...` tối thiểu | RAM role không thay SQL account |
| TLS | Verify CA + hostname trên JDBC/client→proxy/DB | Kiểm riêng đường proxy→backend nếu sản phẩm cấu hình |
| Secrets | KMS Secrets Manager / injection + rotation | Không hardcode credentials vào manifest |
| SQL semantics | Transactions/constraints/idempotency | Proxy không sửa được lỗi double-charge |
| Audit | RDS SQL Explorer/Audit, CloudMonitor, SLS, ActionTrail | Proxy IP/PID khác client thật; dùng app correlation ID |

### 18.1. Đổi endpoint có thể đổi đối tượng TLS

Khi đổi từ primary hostname sang proxy hostname, kiểm tra **certificate SAN/hostname**, TLS policy, CA chain và driver. **Không** tắt SSL verification để vượt qua lỗi tên host; dùng CA, SNI và endpoint phù hợp theo tài liệu sản phẩm.

### 18.2. Chia quyền và tài nguyên theo workload

Không dùng một DB admin account cho tất cả API/worker; nếu mọi service chung MySQL user, `max_user_connections` và audit theo user khó phân biệt. Dùng DB users/roles tối thiểu và `application_name` cho PostgreSQL để dễ quan sát; giới hạn số migrations/analytics sessions riêng.

### 18.3. Least privilege khi bật proxy

Chỉ platform/DBA có quyền bật/tắt proxy, sửa endpoint/read weights/lag thresholds, DB whitelist hoặc parameters. Application service account chỉ cần connect/SQL quyền nghiệp vụ; không cấp toàn tài khoản `AdministratorAccess` chỉ vì `Too many connections`.

## 19. Metric và giám sát: phải nhìn cả application pool và RDS

**Không chỉ theo dõi số connection đang mở.** Cần quan sát **pool borrow/wait**, **DB backend sessions**, **query latency**, **proxy frontend/backend load**, **read replica lag** và **errors** trên cùng biểu đồ thời gian.

| Tầng | Metric/nguồn | Chẩn đoán |
| --- | --- | --- |
| HikariCP | `hikaricp.connections.active` | Connections app đang cho mượn |
| HikariCP | `hikaricp.connections.idle` | Connections sẵn có nhưng chưa dùng |
| HikariCP | `hikaricp.connections.pending` | App threads đang chờ mượn |
| HikariCP | `hikaricp.connections.max`/`min` | Pool capacity theo process |
| HikariCP | Acquire/usage/creation time metrics | Khác biệt pool wait và DB hold time |
| RDS MySQL | `Threads_connected`, `Threads_running`, `Max_used_connections` | Open sessions vs active load/peak |
| RDS PostgreSQL | `pg_stat_activity` theo state/user/app | Idle/active/idle in transaction |
| RDS SQL Explorer/slow query | SQL duration, locks, top queries | Tìm query giữ connection |
| MySQL/PostgreSQL proxy | Proxy connections, CPU, latency, backend load | Proxy có bottleneck riêng không |
| RDS PgBouncer | `client_connections.waiting`, `server_connections.active/idle` | Có thiếu backend pool slots |
| Read-only replicas | Replication lag, SQL latency, load | Read/write split có đang chọn replica phù hợp |
| VPC/SG/TLS | TCP timeout, reset, handshake failures | Không phải mọi lỗi connect là hết slots |

Với Spring Boot Actuator + Micrometer, có thể expose metrics Hikari ra Prometheus/Managed Service for Prometheus; tên metric khi export có thể được chuẩn hóa khác nhau (ví dụ `hikaricp_connections_active` dạng Prometheus). Xem **metrics endpoint thật**, không tự giả định mọi phiên bản có cùng tên.

### 19.1. Một dashboard nên có

~~~text
Time UTC → cùng time range

API p95 / 5xx       ───────────────┐
HPA replicas        ───────────────┤
Hikari active/pending/wait         ├─ tìm tương quan
DB max/connected/running           │
SQL p95 / lock wait                │
Proxy backend/client/pinning       │
Replica lag / proxy CPU            │
RDS CPU / memory / IO              ┘
~~~

Gắn `clusterId`, `namespace`, `deployment`, `pod`, `dbInstanceId`, `proxyEndpointId`, `application_name` và trace ID. Không log DB passwords, raw connection URLs chứa credentials, SQL literals chứa PII hoặc signed URLs.

### 19.2. Ví dụ alert có điều kiện

- MySQL `Threads_connected / max_connections` cao **và** tăng liên tục trong vài phút.
- Hikari `pending > 0` kéo dài cùng pool acquisition p95 vượt SLO.
- PostgreSQL `idle in transaction` tồn tại quá ngưỡng nghiệp vụ.
- PgBouncer `client_connections.waiting` tăng mà backend capacity không tăng.
- RDS proxy backend connections tăng sau bật pooling, trái kỳ vọng.
- Read replica lag tăng khi có read/write split, hoặc tỷ lệ đọc sai dữ liệu mới tăng.
- SQL latency/lock wait cao ngay cả khi `Threads_connected` thấp.
- FC burst/ACK HPA maxReplicas chạm giới hạn connection budget đã duyệt.

**Ngưỡng cụ thể** phải hiệu chỉnh từ baseline và SLO. Không dùng mặc định “connection >80% thì scale database” cho mọi hệ thống; phần lớn connections idle có thể có nguyên nhân khác với active queries quá tải.

## 20. Thời gian chờ và retry: bốn loại timeout khác nhau

| Timeout | Quy định | Rủi ro |
| --- | --- | --- |
| **TCP connect timeout** | Chờ thiết lập socket đến RDS/proxy | Quá dài che lỗi DNS/SG/VPC |
| **Pool acquisition timeout** | Chờ Hikari/PgBouncer cấp connection | Pending requests tích tụ |
| **Query/statement timeout** | Giới hạn thời gian SQL chạy | Có thể hủy query hoặc statement đang chạy |
| **Network/read/socket timeout** | Chờ đọc response mạng | Socket chết lâu; ảnh hưởng retry |
| **Transaction timeout** | Giới hạn toàn transaction | Nếu không rollback đúng, giữ locks |
| **Server idle timeout** | DB/proxy đóng session nhàn rỗi | App pool có thể giữ stale sockets |

Tạo **timeout budget** từ user SLO, ví dụ HTTP deadline 3 giây không thể dùng pool acquisition 5 giây + SQL timeout 10 giây mà vẫn kỳ vọng client được trả đúng hạn. Cần thiết kế ràng buộc tương thích giữa app, driver, proxy và database.

### 20.1. Không retry mọi lỗi giống nhau

| Lỗi | Có nên retry tự động? | Nguyên tắc |
| --- | --- | --- |
| Temporary network failover trước khi transaction chạy | Có thể | Backoff/jitter, giới hạn số lần |
| Pool acquisition timeout khi DB quá tải | Cẩn trọng | Backpressure, retry budget, tránh avalanche |
| Deadlock/serialization failure | Có thể ở **mức toàn transaction** | Idempotency và rollback rõ ràng |
| Invalid SQL, permission denied | Không | Sửa code/permissions |
| Timeout sau `COMMIT` mà client không biết kết quả | Không replay mù quáng | Kiểm idempotency key/trạng thái bền vững |
| Read replica stale result | Không giải quyết bằng random retry | Read primary khi cần consistency |

**Đặc biệt quan trọng với thanh toán/đặt hàng:** mất network response sau một `INSERT/COMMIT` không có nghĩa transaction chưa commit. Retry không có idempotency sẽ tạo double charge hoặc duplicate orders.

## 21. Tách connection pool theo mục đích nghiệp vụ

Trong ứng dụng lớn, cùng một pool xử lý cả checkout latency-sensitive, báo cáo SQL 30 giây và batch ETL có thể gây **head-of-line blocking**. Tách workload/pool hợp lý giúp bảo vệ ưu tiên, nhưng tổng số connection slots phải nằm trong budget.

~~~text
shop-api:
  primary DataSource (writes / consistent reads): max 8
  readonly DataSource (reports that tolerate lag): max 4

analytics-worker:
  readonly connection pool: max 3

DB connection budget =
  sum across all app instances and both pools
~~~

### 21.1. Read/write routing tại ứng dụng hay tại proxy?

| Chiến lược | Ưu điểm | Đánh đổi |
| --- | --- | --- |
| Một MySQL proxy endpoint read/write | App ít routing code | Cần hiểu transaction routing và replica lag |
| Hai DataSources primary và read-only | Ứng dụng chọn consistency rõ hơn | Code/transaction manager phức tạp; nhiều pools |
| Một PostgreSQL PgBouncer port | Multiplex nhiều short transactions | Không tự cung cấp read/write splitting |
| PostgreSQL database proxy endpoint | Có read/write policy theo sản phẩm | Cần kiểm minor version/transaction pool semantics |

**Không dùng annotation `@Transactional(readOnly=true)` như cam kết tự động chuyển sang replica** khi DataSource chỉ nối một direct primary endpoint. Muốn read routing cần cấu hình **proxy policy hoặc application routing** thực sự.

### 21.2. Lợi ích và giới hạn của bulkhead

Pool riêng cho batch có thể ngăn các báo cáo chiếm hết pool checkout; nhưng batch vẫn tranh **CPU, locks, IO và max_connections** trong cùng RDS. Với báo cáo nặng, cân nhắc read-only replica riêng, queue, rate limits hoặc khung giờ ngoài peak.

## 22. Lab 1: quan sát connection limit trên MySQL (chỉ đọc)

**Mục tiêu:** biết trần, số đang mở và nơi phát sinh sessions, không stress database. Điều kiện: một **RDS MySQL sandbox** với DB user có quyền đọc status phù hợp, CLI/SQL client được phép qua private VPC. Không chỉnh RDS parameters trong bài.

### 22.1. Tập lệnh lab

~~~sql
SELECT VERSION() AS mysql_version;
SHOW VARIABLES LIKE 'max_connections';
SHOW VARIABLES LIKE 'max_user_connections';
SHOW GLOBAL STATUS LIKE 'Threads_connected';
SHOW GLOBAL STATUS LIKE 'Threads_running';
SHOW GLOBAL STATUS LIKE 'Max_used_connections';
SHOW GLOBAL STATUS LIKE 'Connections';

-- Phụ thuộc quyền: chỉ xem các sessions bạn có quyền.
SHOW FULL PROCESSLIST;
~~~

Ghi vào bảng:

| Giá trị cần đo | Trước lab | Sau truy vấn bình thường |
| --- | --- | --- |
| `max_connections` | Người học ghi | Dự kiến không đổi |
| `Threads_connected` | Đo thực | Có thể chênh do session khác |
| `Threads_running` | Đo thực | Có thể tăng ngắn hạn |
| `Max_used_connections` | Đo thực | Giữ hoặc tăng, không tự giảm |
| CPU/SQL latency | Theo CloudMonitor | So cùng time range |

**Bài tập:** giả sử `max_connections=800`, hệ thống giữ 100 slots cho admin/other apps, bạn có 20 Pods và Hikari max=20: sử dụng tối đa 400 slots, còn khoảng 300 slots của ngân sách ứng dụng. Nếu tăng lên 35 Pods, 35×20=700, **vừa chạm ngân sách 700** và không còn margin. Giảm pool size, cap replicas hoặc dùng pooling phù hợp trước khi tăng max tùy tiện.

### 22.2. Không gây lỗi 1040 cố ý ở production

Lỗi 1040 có thể làm cả account khác mất kết nối. Muốn kiểm trong staging, dùng **fake DB/proxy simulator** hoặc một RDS sandbox cô lập có limit được thiết lập và budget rõ; không khởi tạo hàng nghìn TCP connections để tạo lỗi nhân tạo.

## 23. Lab 2: Spring Boot Hikari và ACK replica count

**Mục tiêu:** quan sát Hikari connections trong một Deployment sandbox, kiểm mối quan hệ giữa replica count và max pool. Có sẵn app demo do nhóm sở hữu, một RDS sandbox và quyền `kubectl` read-only/Deployment theo namespace.

### 23.1. Các bước

1. Triển khai app Spring Boot với `maximum-pool-size=5`, `minimum-idle=1`, connections tới RDS sandbox, expose **Actuator metrics** chỉ nội bộ/Prometheus.
2. Quan sát với **2 replicas**; ghi `active`, `idle`, `pending`, total connections từ hai Pods.
3. Giữ test HTTP rất nhẹ và có giới hạn; ghi pool acquisition p95 và SQL latency (không chạy SQL phá dữ liệu).
4. Nếu có phép thử trong sandbox, scale lên **4 replicas**; so tổng số connections và thời gian app startup.
5. Quan sát MySQL `Threads_connected` cùng thời điểm. Không kỳ vọng `2×5=10` hay `4×5=20` **luôn đã mở**, vì `minimumIdle` và mức dùng thực có thể thấp hơn max.
6. Thử `connection-timeout` nhỏ hơn SLO trong môi trường mô phỏng pool contention, quan sát exception/5xx; không tạo tải vượt budget.
7. Thu hẹp về baseline, dọn resources và ghi kết luận.

### 23.2. Lệnh quan sát (trong namespace lab)

~~~bash
kubectl -n db-pool-lab get deploy,pods -o wide
kubectl -n db-pool-lab get hpa
kubectl -n db-pool-lab get events --sort-by=.lastTimestamp
kubectl -n db-pool-lab logs deployment/shop-api --tail=100

# Chỉ trong sandbox được phê duyệt và đã kiểm ngân sách DB:
# kubectl -n db-pool-lab scale deployment/shop-api --replicas=4
~~~

Không log raw JDBC URL nếu chứa credentials. Trong multi-Pod logs, cần chỉ rõ Pod ID; `logs deployment/...` có thể không tự gom mọi replica theo cách bạn kỳ vọng.

### 23.3. Kỳ vọng

- **Mỗi Pod có pool riêng**; tổng pool max tăng cùng replicas.
- Peak `active` không vượt configured maximum của pool.
- Khi `pending` tăng, acquisition time tăng; lỗi pool timeout không nhất thiết là `Too many connections` phía RDS.
- Dù Hikari tổng tối đa cao, RDS `Threads_connected` còn chịu các ứng dụng khác và proxy settings.

## 24. Lab 3: so sánh direct endpoint với MySQL proxy

**Điều kiện:** RDS MySQL sandbox được hỗ trợ database proxy, có budget cho proxy/read-only instances, một script/app test **read-only** và quyền bật/sửa proxy. Không thay endpoint production.

### 24.1. Ma trận thí nghiệm

| Lượt | Connection path | Pooling | Traffic | Điều cần đo |
| --- | --- | --- | --- | --- |
| A | Direct primary | Hikari app-side | Read-only SQL nhẹ | DB threads/CPU, latency |
| B | MySQL proxy endpoint | **Proxy pooling disabled** | Cùng traffic | Frontend/backend connections, latency |
| C | MySQL proxy endpoint | **Session-level** | Short connections | Handshake rate, backend sessions |
| D | MySQL proxy endpoint | **Transaction-level** | Short transactions không dùng session state | Backend sessions, pinning, query correctness |
| E | MySQL proxy read/write | Theo policy được kiểm thử | Write + immediate read trên dữ liệu **giả** | Read-after-write behavior/replica lag |

**Không nhất thiết bật đủ mọi chế độ** nếu instance edition/minor version/chi phí không cho phép; có thể phân tích bằng bảng/kết quả mô phỏng.

### 24.2. Những kiểm thử compatibility cần có

1. Query đơn giản `SELECT 1`.
2. Transaction với `INSERT`/`SELECT` trên bảng sandbox, commit/rollback đúng.
3. Prepared statements qua driver/JPA.
4. Temporary tables/session variables nếu app dùng; quan sát pinning và reconnect.
5. Generated keys / `LAST_INSERT_ID()` trên proxy version được hỗ trợ.
6. Read-after-write consistency với read replicas có replica lag.
7. Failover/test switchover **chỉ khi có change được phê duyệt**, có retry/idempotency.

**Tiêu chí:** không regression nghiệp vụ, backend connection count/DB CPU/latency giảm hoặc giữ trong SLO, chi phí proxy/read replicas hợp lý. Nếu transaction pool không tương thích, rollback endpoint/pool mode bằng quy trình có kiểm soát.

## 25. Lab 4: PostgreSQL direct, PgBouncer và proxy transaction pool

**Mục tiêu:** hiểu khác biệt port 5432/6432 và kiểm tra session semantics. Dùng RDS PostgreSQL sandbox với quyền tạo test DB/user; không chạy trên production.

### 25.1. SQL chỉ đọc

~~~sql
SHOW max_connections;
SELECT current_database(), current_user;
SELECT state, count(*)
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY state;
SELECT pg_backend_pid();
~~~

### 25.2. Các bước

1. Kết nối **direct** qua port 5432, ghi backend PID và pool metrics.
2. Nếu edition hỗ trợ, bật **PgBouncer** và kết nối qua port 6432 với user/password/DB tương ứng; đặt pool mode `transaction`.
3. Chạy nhiều **giao dịch ngắn tuần tự** và xem backend count/pg_backend_pid; không suy PID giữ nguyên toàn bộ client lifecycle.
4. Thử tính năng session state trong sandbox (prepared statement, temp table hoặc `SET search_path`) để thấy sự khác biệt trước/sau transaction; không làm trên DB thật.
5. Ghi metrics `client_connections.waiting`, `server_connections.active/idle` qua Enhanced Monitoring.
6. Nếu RDS PostgreSQL **Database Proxy** thực sự có lựa chọn transaction pool theo minor version/edition, thử trên một **proxy endpoint riêng** với canary; không nhập nhằng với PgBouncer.
7. Đóng app connections rồi mới thay mode/port, tránh làm tất cả client lỗi cùng lúc.

**Kết quả mong muốn:** phân biệt được connection count phía client/proxy/DB và xác định tool nào cần **direct session** thay vì transaction pooling. Nếu thấy documentation trong console khác hướng dẫn năm 2026, ghi lại version và báo cho DBA thay vì cố bật option không có.

## 26. Runbook: khắc phục lỗi connection mà không làm gián đoạn dữ liệu

### 26.1. Runbook từ triệu chứng đến nguyên nhân

1. **Xác định phạm vi**: chỉ một service, một node, một AZ hay toàn bộ RDS? Ghi UTC timestamp, Region, RDS instance ID, endpoint type, error code và phiên bản ứng dụng.
2. **Phân loại lỗi**: MySQL 1040/1203, PostgreSQL 53300, Hikari acquisition timeout, network TCP timeout hay SQL query timeout? Không gọi tất cả là “database down”.
3. **Kiểm endpoint**: app đang dùng direct primary, proxy endpoint, read-only endpoint hay PostgreSQL PgBouncer port 6432? Sai host/port là một nhóm lỗi riêng.
4. **Đo số kết nối**: MySQL `Threads_connected/Threads_running/Max_used_connections`; PostgreSQL `pg_stat_activity`; Hikari active/idle/pending; proxy client/backend.
5. **Rà nguồn tạo connections**: HPA/ACK replicas, FC instances, cron/batch, rolling surge, app release mới, migrations, admin sessions. So với connection budget đã duyệt.
6. **Kiểm SQL/transaction**: slow queries, lock waits, `idle in transaction`, `@Transactional` gọi API bên ngoài, leak; xác định nếu DB đã CPU/IO saturated.
7. **Nếu có proxy**, kiểm loại pooling và pinning, proxy CPU, read weights, replica lag, consistency level, TLS, endpoint policy.
8. **Giảm áp lực an toàn**: throttle traffic, giới hạn worker/FC concurrency, dừng batch không quan trọng, giảm pool kích thước khi cần; không làm HPA/health check tạo retry storm.
9. **Khắc phục nguyên nhân gốc**: đóng connection đúng, transaction ngắn, tối ưu index/SQL, chỉnh pool theo budget, thêm read-only node nếu read-heavy, tăng RDS instance type nếu cần.
10. **Đổi tham số có kiểm soát**: chỉ khi có DBA change approval, theo guide RDS Console, backup/rollback plan, không đặt max_connections cao hơn instance supported spec.
11. **Xác minh phục hồi**: application p95/5xx, Hikari pending, DB connection ratio, proxy backend, read consistency và transaction correctness.
12. **Viết postmortem**: lưu bằng chứng, dashboard, request trace, root cause và action items (limits, load tests, alerts, code fix).

### 26.2. Cây quyết định nhanh

~~~mermaid
flowchart TB
    ERR["Ứng dụng lỗi DB connection"] --> TYPE{"Lỗi thuộc loại nào?"}
    TYPE -->|DNS/TCP/TLS| NET["Kiểm private endpoint, VPC/SG, CA, DNS"]
    TYPE -->|Auth/permission| AUTH["DB user, whitelist, password, grants"]
    TYPE -->|Hikari acquisition timeout| POOL["Đo active/pending, SQL hold time, leaks"]
    TYPE -->|DB Too many connections| LIMIT["Đo DB connected/limit và tổng pool replicas"]
    TYPE -->|SQL/lock timeout| SQL["Tối ưu query, locks, transactions"]
    POOL --> CAP{"DB còn throughput/capacity?"}
    LIMIT --> CAP
    CAP -->|Có| CFG["Rightsize pools, scale budgets"]
    CAP -->|Không| OPT["Giảm concurrency, SQL tuning, read replica/scale DB"]
    CFG --> CHECK["Smoke test + SLO + read consistency"]
    OPT --> CHECK
    NET --> CHECK
    AUTH --> CHECK
    SQL --> CHECK
~~~

### 26.3. Lỗi connection chỉ ở thời điểm deploy?

Đặt giả thuyết **rollout surge + minimumIdle + startup retry** tạo connection storm. So thời gian app start, Hikari creation attempts, RDS Connections delta và số Pod mới. Giảm startup stampede, pool min idle, dùng readiness phù hợp và rollout rate giới hạn; đừng chỉ nâng max connections mỗi lần deploy.

### 26.4. Lỗi chỉ xuất hiện sau switchover/failover?

Kiểm stale pooled sockets, DNS cache TTL, Hikari validation/keepalive, server wait timeout và JDBC driver retry behavior. Một proxy có persistent-connection feature **có thể** giảm gián đoạn ở một số tình huống, nhưng không đảm bảo transaction đang chạy luôn sống sót qua primary failover. Phải có idempotency/reconnect/transaction retry plan và SLO alert.

## 27. Kiểm thử nghiệm thu trước khi đổi pool hoặc endpoint

| ID | Điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| C01 | Ứng dụng direct MySQL kết nối private endpoint | SQL login/read chỉ bằng user đúng quyền |
| C02 | Đặt Hikari max=8, một Pod | `active <= 8`, pool wait được đo |
| C03 | Scale 4 Pods có pool max=8 | Trần app 32 frontend, không mặc định actual=32 |
| C04 | SQL chậm nhưng DB connections chưa đầy | Detect SQL latency/lock, không tăng max vô điều kiện |
| C05 | Hikari pool hết slots | Acquisition timeout được phân loại khác MySQL 1040 |
| C06 | MySQL `max_user_connections` thấp | Test mô phỏng phân biệt DB user cap và global cap |
| C07 | MySQL proxy bật nhưng app vẫn dùng primary endpoint | Không thay đổi proxy path; biết phải đổi JDBC host |
| C08 | MySQL proxy không transaction pool | Backend connections có thể theo 1:N, đo trên nodes |
| C09 | MySQL proxy transaction pool, short transactions | Backend reuse được quan sát nếu không pin |
| C10 | MySQL proxy `PREPARE`/temp table | Test pinning và semantics, không publish nếu mismatch |
| C11 | Read/write split, write rồi đọc ngay | Có thể stale theo eventual; chọn consistency phù hợp |
| C12 | Session/global consistency nếu version hỗ trợ | Đo GTID wait/primary fallback/latency |
| C13 | PostgreSQL direct 5432 | Phù hợp session-dependent tools |
| C14 | PostgreSQL PgBouncer 6432, transaction mode | Đo frontend vs backend, app compatible |
| C15 | PostgreSQL proxy có transaction pool option | Chỉ bật khi edition/minor version hỗ trợ |
| C16 | JDBC server-side prepared statements | Test migration/ORM correctness khi multiplex |
| C17 | RDS primary failover trong staging được phê duyệt | Reconnect/retry/idempotency không ghi trùng |
| C18 | FC burst/ACK HPA rollout | Tổng pool và DB connections trong budget |
| C19 | RDS password rotation | Pool refresh credentials, không leak secret |
| C20 | TLS hostname/CA thay đổi khi dùng proxy | Validation thành công, không tắt TLS verify |
| C21 | Giảm traffic sau peak | Pending/wait trở lại baseline, idle pool phù hợp |
| C22 | Tắt PgBouncer hoặc proxy (rollback) | App chuyển port/endpoint trước, không mất dữ liệu |

Nghiệm thu phải có **số liệu trước/sau**, không chỉ “request HTTP 200”: application p95, pool acquisition p95, DB active/connected, proxy CPU/backend count, read replica lag, SQL correctness, 5xx/timeout rate và chi phí.

## 28. Case study: flash sale trên ACK và Function Compute

**Bối cảnh giả định:** doanh nghiệp bán lẻ chạy `shop-api`/`checkout-worker` trên ACK, Function Compute xử lý `order.created` qua event bus, RDS MySQL private giữ đơn hàng. Có Redis/Tair làm cache và OSS lưu file; service giao tiếp qua VPC riêng. Mỗi process có Hikari/DB connections riêng.

### 28.1. Dự toán frontend connection budget

| Workload | Normal | Peak | Trần connections/instance | Tổng tại peak |
| --- | ---: | ---: | ---: | ---: |
| `shop-api` | 6 Pods | 30 Pods HPA max | 10 | 300 |
| `checkout-worker` | 3 Pods | 6 Pods | 5 | 30 |
| `order-event-fc` | 5 instances | 20 instances | 2 | 40 |
| Admin/migration/BI | 10 slots | 20 slots | Theo quyền riêng | 20 |
| **Tổng frontend peak** | | | | **390** |

Giả sử RDS có **400 application slots** trong budget sau khi trừ O&M/admin reserves. 390 gần như đầy (**97,5% budget**), không có margin cho extra rollback Pods, connection retries hoặc cron jobs. **Không được chọn cấu hình này cho production chỉ vì 390 nhỏ hơn 400.**

### 28.2. Phương án cải thiện

1. Profile `shop-api` cho thấy average 2 connections đang bận/Pod; hạ Hikari max từ 10 xuống **6** trong staging, giữ SLO và đủ burst.
2. Trần `shop-api`: \(30 \times 6 = 180\), giảm 120 slots lý thuyết.
3. Trần toàn bộ hệ thống: \(180+30+40+20=270\) slots, dùng **67,5%** budget 400; còn 130 slots dự phòng.
4. Nếu flash sale cần nhiều read throughput, cân nhắc **RDS MySQL database proxy + read-only instances** với read weights và consistency levels cho catalog/report, nhưng **checkout read-after-write** được đưa về primary hoặc mức nhất quán được hỗ trợ.
5. Với lượng short-lived FC invocations rất lớn, thử **transaction-level MySQL proxy pooling** sau khi xác nhận business code không phụ thuộc session variables/temp tables/prepared behavior.
6. Đặt alert pool pending + RDS connected/active + SQL p95; giới hạn FC event concurrency/ACK HPA max theo cả CPU và DB budget.
7. Đối chiếu connection count thực trên proxy primary/read-only nodes, không kết luận chỉ từ app pool configs.

### 28.3. Khi workload chậm, liệu mở pool lại có giúp?

Nếu checkout p95 tăng do **RDS row locks** trong lúc flash sale, dù pool giảm xuống 6 vẫn có thể tạo queue. Tối ưu transaction (row lock order, index, transaction time) và kiểm soát backpressure mới xử lý đúng nguyên nhân. Pool chỉ giữ số query cùng lúc trong khả năng DB; nó không tăng khả năng commit vốn bị ràng buộc CPU/IO/locks.

### 28.4. Read replicas và consistency

`catalog` có thể đọc từ replicas với eventual/session consistency tùy yêu cầu; `order payment status` cần dữ liệu tức thời. Chia read workloads theo độ nhạy nhất quán thay vì gửi tất cả `SELECT` đến read-only instances và tin rằng proxy luôn trả bản mới nhất.

## 29. Availability, failover và chi phí proxy

### 29.1. Proxy không thay HA của database

MySQL/PostgreSQL proxy có thể hỗ trợ reconnect/persistent sessions, load splitting và proxy-node HA theo edition. Nhưng:

- Primary RDS phải có **HA/backup/PITR** theo RPO/RTO được duyệt.
- Read replicas không thay một **backup có thể restore**; replication có thể nhân lỗi xóa dữ liệu.
- Một transaction đang commit khi failover có thể trả trạng thái không rõ; idempotent readback cần thiết.
- Proxy endpoint, AZ placement và VPC network có thể trở thành điểm khó điều tra nếu app không có direct fallback/runbook.
- Chính sách thay đổi read weights/replica removal cần drain active requests đúng hướng dẫn.

### 29.2. Mô hình chi phí

~~~text
Tổng chi phí data tier ≈
    RDS primary instance hours + storage + backups/snapshots
  + read-only RDS node hours/storage (nếu có)
  + Dedicated database proxy nodes (nếu chọn)
  + network/cross-zone traffic theo sản phẩm
  + logging, SQL Explorer/Audit, CloudMonitor/SLS
  + chi phí ứng dụng do connection failures/retries/latency
~~~

Tài liệu RDS MySQL/PostgreSQL nêu **General-purpose proxy miễn phí** và **Dedicated proxy trả phí** trong phạm vi tính năng được hỗ trợ. PostgreSQL **PgBouncer managed** được tài liệu nêu miễn phí, nhưng tổng hệ thống **không miễn phí** vì RDS/read replicas/network vẫn tính. Tính giá theo pricing/Region hiện hành, không tự suy con số từ ví dụ này.

### 29.3. Chi phí ẩn của “nhiều kết nối”

Connection churn tăng TCP/TLS/auth CPU; số kết nối quá lớn gây memory pressure/OOM; SQL backlog làm request retry kéo dài, tăng CPU của ECS/ACK và FC billing, cùng tỷ lệ thất bại nghiệp vụ. Một pool đúng kích thước có thể **tiết kiệm cả DB capacity và chi phí ứng dụng** mà không cần nâng instance ngay.

## 30. Những sai lầm phổ biến

| Sai lầm | Vì sao sai | Cách đúng |
| --- | --- | --- |
| “`max_connections` là số query đồng thời” | Bao gồm idle sessions | Đo `Threads_running`/SQL active riêng |
| “Pool max=20 là toàn cluster có 20” | Mỗi Pod/JVM có pool riêng | Nhân theo replicas + surge + FC |
| “Tăng `max_connections` lên cực lớn là xong” | Memory/CPU/lock vẫn hạn chế | Budget/SQL tuning/instance specs |
| “Idle connections luôn leak” | Pool có thể cố giữ idle | Phân biệt idle và borrowed/leaked |
| “Hikari timeout nghĩa RDS 1040” | Hikari có queue borrow riêng | Phân loại errors và metrics |
| “Pool càng lớn SQL càng nhanh” | Tăng DB contention | Benchmark với SLO/throughput |
| “Tất cả SQL chạy trong một @Transactional càng an toàn” | Giữ connection/locks xuyên HTTP/I/O | Transaction ngắn, outbox/idempotency |
| “Proxy mặc định giảm backend connections” | Không transaction pool có mô hình 1:N | Đọc proxy mode, đo backend |
| “Session pooling = transaction pooling” | Trả backend tại thời điểm khác nhau | Chọn theo session state |
| “Transaction pool không ảnh hưởng ORM” | Prepared/temp/session variables có thể pin/lỗi | Compatibility test trong staging |
| “MySQL proxy read/write split luôn đọc thấy write vừa xong” | Read replica lag và eventual consistency | Primary/session/global consistency nếu hỗ trợ |
| “Đổi endpoint mà app vẫn dùng primary được hưởng proxy” | Client phải thực sự đi qua proxy | Cập nhật JDBC host/port và xác minh |
| “PostgreSQL Database Proxy không bao giờ có pooling” | Tài liệu Sep 2026 có transaction pool | Kiểm version/endpoint options |
| “PgBouncer và RDS PostgreSQL Proxy là một” | Khác sản phẩm/endpoint/behavior | Phân biệt mục đích và port |
| “Dùng PgBouncer transaction mode cho mọi migration” | Session state/advisory locks có thể lỗi | Direct/session mode cho tools |
| “DB proxy làm vô hạn connections” | Backend DB còn max/CPU/IO giới hạn | Monitor client/backend/DB |
| “Chỉ cần nâng read replicas để cải thiện writes” | Writes vẫn về primary | Optimize primary writes/transactions |
| “Proxy free nghĩa toàn hệ thống free” | Read replicas, dedicated proxy, RDS có phí | Tính total cost |
| “Không cần TLS do VPC private” | VPC không thay encryption/auth | TLS verify + least privilege |
| “Mất response thì chắc chưa COMMIT” | Transaction có thể đã commit | Idempotency và state reconciliation |

## 31. Câu hỏi tự kiểm tra

**1. Ở MySQL, `Threads_connected` và `Threads_running` khác gì?** Connected là connections đang mở gồm cả idle; Running thể hiện threads đang xử lý.

**2. 20 Pods, Hikari max=15 tạo bao nhiêu connections?** Trần tối đa **300 frontend connections** của workload, trước khi cộng worker/surge/other apps; thực tế có thể thấp hơn.

**3. Hikari `connectionTimeout` kiểm soát gì?** Thời gian app chờ **mượn connection từ pool**, không trực tiếp là SQL query timeout.

**4. Vì sao DB 500 connections idle vẫn lỗi connection limit?** Idle sessions vẫn chiếm slots/resources, trần có thể bị đạt trước CPU.

**5. Vì sao tăng pool có thể làm latency tăng?** DB phải xử lý nhiều SQL đồng thời, tăng lock/IO/CPU contention.

**6. MySQL database proxy có luôn giảm connection count tới primary?** Không. Tùy transaction pool bật hay không và session pinning; mô hình không pool có thể 1:N.

**7. Session-level khác transaction-level thế nào?** Session pool trả backend khi **frontend session đóng**; transaction pool trả khi **transaction kết thúc**, nếu không pinned.

**8. `PREPARE`, temp table và session variables có liên quan gì tới pool?** Chúng có thể pin backend hoặc không tương thích với transaction multiplexing.

**9. RDS MySQL proxy có ba consistency levels gì?** Eventual, session và global ở proxy version/engine hỗ trợ; mặc định eventual theo tài liệu.

**10. PgBouncer port mặc định RDS PostgreSQL là gì?** Thường **6432**, trong khi direct PostgreSQL thường **5432**; kiểm trên console.

**11. PostgreSQL có vừa PgBouncer vừa database proxy không?** Có các tính năng riêng trong sản phẩm; tùy engine/edition/version, không coi chúng tương đương và không tự ghép hai tầng.

**12. PostgreSQL proxy có transaction pooling không?** Tài liệu mới Sep 2026 có, nhưng phải kiểm proxy minor version và endpoint thực, không giả định mọi instance đã bật.

**13. Khi nào nên kết nối direct thay vì transaction pool?** Schema migrations, long-lived session state, replication, advisory locks, prepared statements phức tạp hoặc ứng dụng chưa được kiểm chứng tương thích.

**14. Tại sao dùng read-only replica có thể đọc trạng thái cũ?** Replication là bất đồng bộ theo cấu hình và có lag; route đọc phải xem consistency requirement.

**15. Scale HPA/FC ảnh hưởng RDS thế nào?** Mỗi instance/pool bổ sung possible connections và query concurrency, phải có budget trước khi scale.

**16. Proxy có thay thế TLS, SQL grants và VPC SG không?** Không. Đây là các lớp bảo mật riêng.

**17. Khi quá tải nên `KILL` toàn bộ DB sessions không?** Không. Cần điều tra owner/transaction và hành động có phê duyệt.

**18. Ngay sau failover, retry `INSERT` có luôn an toàn không?** Không. Có thể commit thành công nhưng response mất; dùng idempotency key và đối soát state.

## 32. Tài liệu Alibaba Cloud và Kubernetes/Spring tham khảo

Các nguồn bên dưới thuộc tài liệu chính thức được dùng để xây bài; trạng thái sản phẩm/giá/điều kiện engine/proxy version có thể thay đổi sau ngày học. Các ngày trong chú thích nhằm nhấn mạnh những tính năng đã cập nhật vào năm **2026**.

1. [RDS MySQL – Modify maximum connection parameters](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/modify-the-parameters-that-specify-the-maximum-number-of-connections-to-an-apsaradb-rds-for-mysql-instance) – `max_connections`/`max_user_connections`; cập nhật 19/08/2026.
2. [RDS MySQL – Database proxy overview](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/what-are-database-proxies) – proxy modes, read/write split, persistent connections.
3. [RDS MySQL – Enable database proxy](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/enable-and-configure-the-dedicated-proxy-feature-for-an-apsaradb-rds-for-mysql-instance) – engine/edition, proxy nodes, billing; cập nhật 09/10/2026.
4. [RDS MySQL – Usage notes for database proxies](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/usage-notes-for-database-proxies) – 1:N connections, routing, processlist, whitelist.
5. [RDS MySQL – Configure connection pooling](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/set-the-connection-pool-type-of-an-apsaradb-rds-for-mysql-instance) – session-level/transaction-level, pinning, SQL limitations; cập nhật 27/10/2026.
6. [RDS MySQL – Configure proxy endpoint policies](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-access-policies-for-a-database-proxy-endpoint) – read/write attributes, pool type, latency threshold.
7. [RDS MySQL – Set read weights](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-read-write-attributes-and-read-weights) – read weight, primary and read replicas; cập nhật 16/09/2026.
8. [RDS MySQL – Configure consistency levels](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-consistency-levels) – eventual/session/global, GTID catch-up, version prerequisites.
9. [RDS MySQL – Connect through proxy endpoint](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-a-proxy-endpoint-to-connect-to-an-apsaradb-rds-for-mysql-instance) – tìm endpoint/port và chuyển client.
10. [RDS MySQL – Transaction splitting](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-transaction-splitting-feature-on-an-apsaradb-rds-for-mysql-instance) – read-before-write routing.
11. [RDS PostgreSQL – Enable PgBouncer](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/use-pgbouncer-to-enable-or-disable-connection-pooling) – port 6432, pool modes, metrics.
12. [RDS PostgreSQL – Enable Database Proxy](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/enable-and-configure-the-database-proxy-feature-for-an-apsaradb-rds-for-postgresql-instance) – read/write splitting, proxy editions, prerequisites; cập nhật 13/10/2026.
13. [RDS PostgreSQL – Configure proxy transaction-level pool](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/configure-a-transaction-scoped-connection-pool) – pooling support, pinning, endpoint-level config; cập nhật 23/09/2026.
14. [RDS PostgreSQL – Database proxy FAQ](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/faq-about-the-database-proxy-feature) – usage notes và các nội dung có thể cũ hơn guide transaction pool.
15. [RDS PostgreSQL – Excessive connections troubleshooting](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/how-to-handle-excessive-connections-of-an-apsaradb-rds-for-postgresql-instance) – connection limit, diagnostics.
16. [RDS PostgreSQL – Quotas and limits](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/quotas-and-limits) – instance-dependent limits.
17. [Kubernetes – Horizontal Pod Autoscaling](https://kubernetes.io/docs/concepts/workloads/autoscaling/horizontal-pod-autoscale/) – replica scale-out của workloads.
18. [Spring Boot – Data access properties](https://docs.spring.io/spring-boot/reference/data/sql.html) – DataSource/JDBC/Hikari configuration.
19. [HikariCP – Configuration reference](https://github.com/brettwooldridge/HikariCP#configuration-knobs-baby) – pool size, lifetime, keepalive, timeouts.
20. [PostgreSQL – Monitoring Database Activity](https://www.postgresql.org/docs/current/monitoring-stats.html) – `pg_stat_activity` và session states.

**Tổng kết:** xử lý lỗi database connection đòi hỏi nhìn cả **số process/replicas, pool ứng dụng, proxy frontend/backend, DB max connections, SQL hold time và consistency semantics**. **HikariCP** bảo vệ mỗi JVM khỏi mở quá nhiều connections; **RDS MySQL/PostgreSQL database proxy và PgBouncer** có thể hỗ trợ tái sử dụng backend/read splitting trong điều kiện phù hợp. Chọn pool size, proxy mode, endpoint và read consistency từ **số liệu thực**, bảo mật private/TLS, kiểm thử failover, hạn chế retries và có rollback. Không biến việc tăng `max_connections` thành cách mặc định để chữa mọi sự cố.
