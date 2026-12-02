# Quản lý connection pool, session và trạng thái khi mở rộng nhiều Pod

Chạy một ứng dụng Java/Spring Boot trên máy đơn lẻ thường khiến ta nghĩ rằng **một JVM có một connection pool, một bộ nhớ session và một bộ cache**. Khi đưa ứng dụng lên Kubernetes và tăng từ 1 lên 10 Pod, giả định đó không còn đúng: mỗi Pod thường chứa một JVM riêng, mỗi JVM khởi tạo pool, session trong RAM, scheduler nội bộ và cache của **chính nó**. Kubernetes Service phân phối request tới các Pod, nhưng không đồng bộ đối tượng Java, không bảo đảm các kết nối TCP cũ sẽ chuyển sang Pod mới và không tự mở rộng database hoặc Redis tương ứng.

Ví dụ ứng dụng `orders-api` dùng HikariCP kết nối PostgreSQL và lưu giỏ hàng trong `HttpSession`. Nếu mỗi Pod có 10 kết nối tối đa, 12 Pod cộng các Pod được tạo thêm khi rollout có thể vượt giới hạn kết nối database. Một người dùng đăng nhập qua Pod A, request sau lại tới Pod B có thể mất session nếu dữ liệu chỉ ở RAM. Khi HPA giảm replica, một tác vụ `@Scheduled` hoặc request đang xử lý có thể bị ngắt giữa chừng. **Tăng replica để tăng độ khả dụng có thể làm giảm tính ổn định nếu trạng thái và giới hạn tài nguyên không được thiết kế lại.**

Bài thuộc chương **Ứng dụng Java** của module Kubernetes, kết nối kiến thức Deployment, Service, networking, autoscaling, readiness và vận hành an toàn với cách quản lý **database/HTTP connection pool, session, cache và trạng thái nghiệp vụ** trong một hệ thống nhiều JVM. Sau bài này, bạn có thể tính ngân sách kết nối theo số Pod tối đa, thiết kế session tồn tại qua Pod replacement, giảm tải dependency khi scale, kiểm tra graceful shutdown và xây một runbook thử nghiệm trên cluster.

> **Phạm vi và an toàn:** ví dụ dùng PostgreSQL, HikariCP, Spring Boot và Redis để minh họa những nguyên tắc phổ biến; chi tiết cấu hình phụ thuộc version Spring Boot, Java, driver và hạ tầng thực. Các tên DNS, image và namespace chỉ là placeholder. Không phát tải, restart hoặc xóa Pod/PVC của production nếu chưa được cấp quyền và có kế hoạch đánh giá dữ liệu.

## 1. Một request khi có nhiều Pod sẽ đi đâu?

### 1.1. Service không chia sẻ heap, pool hoặc session

```mermaid
flowchart LR
    C["Browser / API client"] --> I["Ingress / Gateway"]
    I --> S["Service: orders-api"]
    S --> A["Pod A: JVM + Hikari pool + local cache"]
    S --> B["Pod B: JVM + Hikari pool + local cache"]
    S --> D["Pod C: JVM + Hikari pool + local cache"]
    A --> DB[("PostgreSQL")]
    B --> DB
    D --> DB
    A --> R[("Redis: HTTP session / cache nếu có")]
    B --> R
    D --> R
    H["HPA / Deployment rollout"] -.-> A
    H -.-> B
    H -.-> D
```

Các Pod có thể nhận request khác nhau theo Service/Ingress/mesh và cấu hình kết nối. Với HTTP keep-alive hoặc WebSocket, một kết nối có thể ở lại cùng backend trong một khoảng thời gian; **không được giả định** mỗi request phân phối ngẫu nhiên hoặc luôn tới cùng Pod. Khi Pod bị thay, socket tới Pod cũ có thể mất; Service DNS ổn định không duy trì được tiến trình Java đã chết.

| Thành phần trong một JVM | Khi nhân thành nhiều Pod | Rủi ro điển hình |
| --- | --- | --- |
| HikariCP pool | **Mỗi Pod tạo pool riêng**, trừ thiết kế đặc biệt | Tổng số kết nối DB vượt `max_connections` |
| HTTP client connection pool | Mỗi Pod giữ các kết nối tới API bên ngoài | Bùng nổ kết nối, rate limit, stale socket |
| `HttpSession` trong RAM | Chỉ Pod đã nhận request nhìn thấy state | Mất đăng nhập/giỏ hàng khi request đổi Pod |
| `ConcurrentHashMap`/cache local | Mỗi JVM giữ một bản khác nhau | Cache lệch, quyết định nghiệp vụ sai |
| `synchronized`/`ReentrantLock` | Chỉ khóa trong **một JVM** | Hai Pod cùng sửa một tài nguyên |
| `@Scheduled` trong app | Mỗi Pod có thể chạy lịch của riêng nó | Job chạy trùng nhiều lần |
| Thread pool/Executor | Mỗi Pod có worker riêng | Tải tổng lên DB/Redis/message broker tăng |
| Log/context request | Chỉ thuộc một process nếu không tập trung | Khó lần theo request qua các Pod |
| Dữ liệu trên writable layer/`emptyDir` | Gắn với vòng đời container/Pod | Mất khi Pod bị thay hoặc bị xóa |

**Câu hỏi kiến trúc quan trọng:** state này là **tạm thời có thể tái tạo**, là **session cần chia sẻ**, hay là **dữ liệu nghiệp vụ có side effect phải bền vững**? Không nên đưa tất cả vào Redis; cũng không thể để mọi thứ trong RAM của Pod.

### 1.2. Scale-out khác scale-up

- **Scale-up một Pod:** CPU/memory cho JVM lớn hơn có thể giảm contention hoặc tăng throughput của **một** process, nhưng không giải quyết single point of failure.
- **Scale-out nhiều Pod:** tăng số JVM/worker và khả năng nhận tải, nhưng nhân các tài nguyên kết nối và concurrency phía backend.
- **HPA:** điều chỉnh số Pod theo metric/policy; không tự tăng `max_connections` của database.
- **Node autoscaler:** thêm máy để Pod Pending được scheduling; không tự tăng giới hạn Redis, DB hoặc hệ thống đối tác.

Khi tài nguyên backend đã bão hòa, tăng Pod có thể khiến timeout nhiều hơn. Cần thiết kế ngân sách **toàn hệ thống**, không chỉ cấu hình đẹp cho một Pod.

## 2. Hiểu connection pool trong Java trước khi tính số Pod

### 2.1. HikariCP quản lý kết nối gì?

Với Spring Boot + JDBC/JPA, một `DataSource` kiểu HikariCP thường giữ các JDBC connection để ứng dụng mượn và trả lại. Thao tác logic:

```mermaid
sequenceDiagram
    participant U as HTTP request
    participant T as Java thread
    participant P as HikariCP pool
    participant DB as PostgreSQL
    U->>T: GET /orders/42
    T->>P: getConnection() / bắt đầu transaction
    alt Có connection rảnh
        P-->>T: Cho mượn connection
    else Không còn connection rảnh
        P-->>T: Chờ tối đa connectionTimeout
    end
    T->>DB: SQL query / transaction
    DB-->>T: Kết quả
    T->>P: close() để trả connection vào pool
    T-->>U: Response
```

`Connection.close()` trên connection được pool cấp thường là **trả connection vào pool**, không phải đóng socket vật lý ngay lúc đó. Pool có thể duy trì các connection idle, loại bỏ connection quá hạn hoặc tạo kết nối mới khi cần theo cấu hình.

Các tham số quan trọng:

| HikariCP setting | Mục đích | Lỗi diễn giải thường gặp |
| --- | --- | --- |
| `maximumPoolSize` | Tối đa connection pool được duy trì đồng thời (idle + in-use) | Tưởng mỗi Pod chỉ dùng 1 pool tổng toàn cluster |
| `minimumIdle` | Số connection idle mục tiêu, theo chính sách pool | Đặt quá cao khiến nhiều Pod cùng mở connection khi startup |
| `connectionTimeout` | Tối đa thời gian ứng dụng chờ **mượn** connection khi pool hết | Tưởng nó giới hạn toàn bộ thời gian SQL query |
| `idleTimeout` | Thời gian idle trước khi connection vượt nhu cầu có thể bị loại | Không có ý nghĩa như mong đợi nếu pool luôn giữ kích thước cố định |
| `maxLifetime` | Tuổi tối đa mục tiêu của connection trong pool | Không chặn cứng truy vấn đang chạy; không thay thế server/network timeout |
| `keepaliveTime` | Khoảng kiểm tra/keepalive connection idle theo cấu hình | Không cứu được mọi socket bị network cắt giữa truy vấn |
| `validationTimeout` | Ngân sách kiểm tra connection có còn hợp lệ | Không đồng nghĩa business request deadline |
| `leakDetectionThreshold` | Cảnh báo connection bị giữ lâu vượt ngưỡng | Cảnh báo có thể là transaction dài hợp lệ; không tự đóng leak |

Các cấu hình này không thay thế giới hạn truy vấn ở database, JDBC driver socket timeout hoặc timeout của HTTP request. Phải đo xem request đang **chờ pool**, đang **thực thi SQL** hay đang **đợi dependency khác**.

### 2.2. Vì sao không tăng pool vô hạn?

Giả sử một DB tối ưu được throughput khi có số tác vụ SQL đồng thời vừa phải. Nếu mỗi Pod mở hàng chục connection rồi gửi nhiều query nặng, DB có thể tăng CPU scheduling, lock contention, memory, I/O wait và p99 latency. Pool lớn khiến nhiều request cùng vượt qua hàng đợi ứng dụng rồi xếp hàng bên trong database.

Pool là **giới hạn concurrency**, không phải “số connection càng lớn càng nhanh”. Khi pool hết, request chờ trong thời gian `connectionTimeout` rồi lỗi; đây là tín hiệu phải điều tra SQL chậm, transaction dài, concurrency hoặc giới hạn backend. Tăng pool chỉ hợp lý khi DB thực sự có năng lực xử lý thêm và đã đo được nguyên nhân.

Nếu ứng dụng có **nhiều DataSource** (read/write, multi-tenant, batch, health-check riêng), mỗi DataSource có thể có một pool. Phải tính **tổng tất cả pool** tới cùng backend, không chỉ `spring.datasource.hikari.maximum-pool-size` của datasource mặc định.

### 2.3. Transaction scope quyết định thời gian giữ connection

Một transaction bắt đầu trước khi gọi HTTP sang đối tác và chỉ commit sau 20 giây có thể giữ connection DB suốt quá trình, khiến pool cạn dù SQL chỉ chạy vài mili giây. Với JPA/Hibernate:

- Hạn chế đặt cả chuỗi HTTP call, gửi email hoặc chờ hàng đợi trong cùng transaction DB.
- Kiểm tra `@Transactional` ở service layer và propagation thực tế; không giả định connection luôn được trả sớm khi có exception.
- Dùng timeout cho transaction và SQL theo chuẩn ứng dụng; phân biệt rollback, retry và side effect ngoài database.
- Tắt hoặc đánh giá cẩn thận mô hình **Open Session in View** nếu nó kéo dài persistence context qua tầng web và dẫn đến lazy query không dự kiến.
- Chú ý stream kết quả, cursor, batch và các chỗ không đóng `ResultSet`/`Statement`/`Connection` đúng; Hikari leak detection chỉ là tín hiệu điều tra.
- Kết nối DB cần được trả lại dù request bị hủy do timeout/disconnect; framework, thư viện và cancellation behavior phải được kiểm thử.

Một pool nhỏ với query được tối ưu thường đáng tin hơn pool lớn nhưng mỗi request giữ transaction quá lâu.

## 3. Tính ngân sách kết nối PostgreSQL theo số Pod đỉnh

### 3.1. Công thức dự toán

Không lấy `replicas: 3` hiện tại làm giới hạn cho toàn bộ vòng đời. Phải tính HPA, rolling update (`maxSurge`), Pod terminating vẫn giữ kết nối, việc chạy song song nhiều phiên bản và các client DB khác.

Gọi:

- `C_db`: tổng slot DB có thể phục vụ theo cấu hình và điều kiện thực tế.
- `C_reserved`: phần dành cho quản trị, monitoring, failover và các cơ chế reserve của DB.
- `C_other`: các ứng dụng, worker, Job, migration, scheduler hoặc pool khác dùng chung backend.
- `N_peak`: số **JVM/Pod có khả năng mở kết nối đồng thời** trong kịch bản đỉnh.
- `P_per_pod`: giới hạn pool của mỗi JVM tới DB đó.

Điều kiện tối thiểu:

\[
N_{\text{peak}} \times P_{\text{perPod}} + C_{\text{other}} + C_{\text{reserved}} \le C_{\text{db}}
\]

Với nhiều DataSource trên cùng Pod, thay `P_perPod` bằng **tổng hạn mức các pool tới cùng DB**. Công thức là một **upper-bound budget**, chưa tính tải query, backend CPU/IO, mạng hoặc tình huống bất thường. Cần chừa headroom vì slot hữu dụng thực tế có thể thấp hơn tham số danh nghĩa.

### 3.2. Ví dụ tính ngân sách rõ ràng

Giả sử:

- PostgreSQL được cấu hình tổng tối đa **150 connection**; đây là giới hạn ví dụ, cần kiểm tra quota/slot dành riêng của DB thật.
- Dành **25 connection** cho quản trị, giám sát và cơ chế dự phòng.
- Các service khác dùng tối đa **25 connection**.
- HPA của `orders-api` có `maxReplicas: 12`.
- Deployment dùng `maxSurge: 25%`; tại 12 replica, số Pod tăng thêm theo surge có thể là **3**.
- Dành thêm **1 JVM tạm thời** cho trường hợp Pod cũ chưa ngừng kết nối khi đang thay thế. Đây là dự phòng vận hành, không phải công thức nội tại của mọi phiên bản Deployment controller.

Khi đó dự toán `N_peak = 12 + 3 + 1 = 16` và phần connection dành cho `orders-api` là `150 - 25 - 25 = 100`. Nếu để mặc định ví dụ `maximumPoolSize=10`, áp lực lý thuyết là `16 × 10 = 160` connection, **vượt ngân sách 100** ngay cả trước khi tính các pool phụ.

Chọn giới hạn **5 connection/Pod** sẽ có upper bound `16 × 5 = 80`, chừa **20 slot** trong phần 100 để chịu sai số hoặc tải phát sinh. Nhưng 5 không tự động là giá trị tốt về throughput: phải benchmark thời gian SQL, concurrency, p95/p99 và queue trong Hikari. Nếu pool 5 làm request chờ quá nhiều, giải pháp có thể là tối ưu SQL, tách read/write, điều chỉnh HPA/pool/headroom hoặc nâng năng lực backend, không phải tăng mọi con số đồng thời.

| Thành phần ngân sách | Số connection giả định |
| --- | ---: |
| Cấu hình tối đa PostgreSQL | 150 |
| Dành cho quản trị/giám sát/dự phòng | 25 |
| Dành cho service và worker khác | 25 |
| Còn cho `orders-api` | 100 |
| Đỉnh tạm tính: 16 Pod × pool 10 | **160 — vượt** |
| Đỉnh tạm tính: 16 Pod × pool 5 | **80 — trong ngân sách** |
| Headroom còn lại trong phần 100 | 20 |

Lưu ý `maxSurge` và số Pod terminating có thể được thống kê khác tùy hành vi Deployment/cluster; **hãy đo số JVM thực tế** trong rollout/scale và cộng biên an toàn. Nếu có hai Deployment cùng kết nối DB, mỗi nhóm phải có ngân sách riêng. Khi database failover, read replica mất hoặc traffic tập trung về primary, `C_db` thực tế có thể thay đổi.

### 3.3. Kiểm chứng từ phía database

Với PostgreSQL, tài khoản được cấp quyền phù hợp có thể chạy lệnh **chỉ đọc**:

```sql
SHOW max_connections;

SELECT
    application_name,
    state,
    COUNT(*) AS connections
FROM pg_stat_activity
GROUP BY application_name, state
ORDER BY connections DESC;
```

`application_name` là nhãn giúp phân loại client, không phải bằng chứng duy nhất về owner. Theo dõi session active/idle/idle in transaction, thời gian query, lock waits, connection errors, CPU/IO và giới hạn riêng của managed PostgreSQL. Một số trường trong `pg_stat_activity` có thể bị ẩn do quyền; không cấp superuser chỉ vì muốn xem hết.

Để gắn dấu vết ứng dụng, có thể cấu hình driver gửi `ApplicationName` hoặc property tương đương theo driver/version, và gắn deployment/env/pool name đủ phân biệt mà **không** tạo cardinality quá cao.

### 3.4. Connection storm khi nhiều Pod khởi động

Một rollout tạo nhiều JVM cùng lúc; mỗi Pod có thể khởi tạo `minimumIdle` connection hoặc mở thêm khi request bắt đầu tới. DB phải xử lý nhiều TCP/TLS handshake và authentication cùng thời điểm. Nếu mỗi Pod sẵn sàng nhận traffic trước khi DB ổn định, client retry lại khuếch đại lỗi.

Biện pháp:

1. Giữ `minimumIdle` phù hợp, tránh prewarm quá nhiều connection không cần thiết.
2. Giới hạn tốc độ rollout, `maxSurge`, `maxUnavailable` và Pod startup/readiness theo khả năng backend.
3. Sử dụng jitter/backoff cho reconnect khi database lỗi; không để tất cả Pod retry trong cùng một chu kỳ ngắn.
4. Cấu hình concurrency/backpressure khi request vào tăng; đừng cho tất cả web threads chờ connection vô hạn.
5. Theo dõi số Pod khởi động, connection opens/s, DB authentication latency, Hikari pending và error rate.
6. Nếu dùng pooling proxy như PgBouncer, tính thêm **hai tầng pool** và các giới hạn của proxy.

### 3.5. PgBouncer và proxy kết nối không phải phép màu

PgBouncer hoặc database proxy có thể giảm số **server-side connections** khi nhiều client cần kết nối, nhưng phải hiểu chế độ pooling:

- **Session pooling:** client giữ server connection trong một session; khả năng multiplex thấp hơn.
- **Transaction pooling:** server connection được trả sau transaction; tăng khả năng chia sẻ, nhưng ứng dụng không được giả định state riêng của session DB luôn đi theo cùng server connection.
- **Statement pooling:** hạn chế lớn hơn, chỉ phù hợp khi đã xác nhận khả năng tương thích.

Với transaction pooling, những tính năng như session-scoped `SET`, temporary table, session advisory lock, hoặc một số dạng prepared statement có thể yêu cầu xử lý riêng theo phiên bản proxy/driver. Không bật PgBouncer transaction pooling chỉ bằng thay JDBC URL mà chưa kiểm thử Hibernate/JPA, transaction semantics và driver behavior. Proxy cũng cần HA, metrics, timeouts và ngân sách riêng; nó không làm database xử lý được vô hạn SQL đồng thời.

## 4. Cấu hình HikariCP và Spring Boot theo ngân sách

### 4.1. Ví dụ `application.yaml`

Đây là cấu hình **minh họa** cho workload đã được tính budget; các số phải điều chỉnh theo hiệu năng, mạng và cấu hình DB thật. Dùng biến môi trường/Secret cho URL và mật khẩu; không lưu credential trong Git.

```yaml
spring:
  datasource:
    hikari:
      pool-name: orders-db
      maximum-pool-size: 5
      minimum-idle: 1
      connection-timeout: 2000       # ms: chờ lấy connection
      validation-timeout: 1000       # ms: kiểm tra connection
      idle-timeout: 600000           # ms: 10 phút
      max-lifetime: 1500000          # ms: 25 phút
      keepalive-time: 300000         # ms: 5 phút, nếu môi trường cần
  lifecycle:
    timeout-per-shutdown-phase: 30s

server:
  shutdown: graceful
```

Nếu biết server/database/proxy đóng idle connection sau thời gian ngắn, chọn `maxLifetime` nhỏ hơn timeout ở hạ tầng với biên an toàn, và dùng keepalive khi phù hợp. `keepaliveTime` phải nằm trong các ràng buộc HikariCP của phiên bản đang chạy (thường nhỏ hơn `maxLifetime`); nó tác động đến connection idle, **không** bảo đảm một kết nối đang in-use sẽ không bao giờ bị ngắt.

Thời gian chờ Hikari lấy connection `2000 ms` không có nghĩa SQL query hay HTTP response sẽ luôn hoàn tất sau 2 giây; cấu hình **connect/query/socket/transaction/request deadline** phải được xem riêng.

### 4.2. Truyền thông tin database bằng Secret

Spring Boot có thể nhận cấu hình datasource qua environment variables. Minh họa phần container của Deployment:

```yaml
containers:
  - name: api
    image: registry.example.com/orders-api:1.2.3
    env:
      - name: SPRING_DATASOURCE_URL
        value: jdbc:postgresql://postgres.platform.svc.cluster.local:5432/orders
      - name: SPRING_DATASOURCE_USERNAME
        valueFrom:
          secretKeyRef:
            name: orders-db-credentials
            key: username
      - name: SPRING_DATASOURCE_PASSWORD
        valueFrom:
          secretKeyRef:
            name: orders-db-credentials
            key: password
```

Đoạn trên **chỉ là phần `containers`**, không phải một Deployment manifest hoàn chỉnh; DNS/Secret giả định có sẵn và không chứa credential thật. Nếu DB ở managed cloud, URL/TLS trust/identity phải phù hợp mô hình của provider. Kubernetes Secret cần RBAC và mã hóa/backup đúng chính sách; Secret dưới dạng environment variable không tự cập nhật giá trị bên trong process khi Secret thay đổi — phải có kế hoạch rotation/restart hoặc integration thích hợp.

### 4.3. Theo dõi metric pool trước khi đổi kích thước

Nếu ứng dụng có Spring Boot Actuator, Micrometer và exporter Prometheus phù hợp, một số metric thường có tên hoặc ý nghĩa:

- Số connection active, idle, total, pending/waiting của pool.
- Thời gian acquire, creation, usage và số lần timeout khi lấy connection.
- JDBC query duration/error, transaction duration, DB CPU/locks, số session trong backend.
- HTTP request p95/p99 latency, connection refusals và thread pool queue.

Tên metric cụ thể phụ thuộc phiên bản Actuator/Micrometer/exporter. Các chuỗi như `hikaricp_connections_active` hoặc `hikaricp_connections_pending` là **ví dụ định hướng**, không khẳng định cluster đã expose chúng.

**Mô hình chẩn đoán:**

| Quan sát | Khả năng cần xem | Điều không nên làm ngay |
| --- | --- | --- |
| `active≈maximumPoolSize`, pending tăng, DB SQL chậm | Query, lock, transaction giữ connection, DB saturation | Tăng maxPoolSize của mọi Pod |
| Pending cao, DB còn dư năng lực, query nhanh | Pool quá nhỏ so với concurrency được phép | Scale vô hạn mà không tính tổng budget |
| Active thấp nhưng nhiều request 5xx | HTTP client pool, Redis, DNS, thread starvation hoặc app bug | Quy tất cả cho DB |
| DB `idle in transaction` nhiều | Transaction không đóng đúng hoặc giữ connection trong chờ ngoài | Chỉ tăng connectionTimeout |
| Connection timeout xuất hiện ngay sau scale-out | Vượt budget, connection storm, network/authentication | Retry nóng ở mọi tầng |
| Hikari active bình thường nhưng p99 tăng | DB I/O, JVM GC, HTTP downstream, cache miss, Node saturation | Chỉ nhìn Hikari dashboard |

Một biểu đồ **per-Pod** có thể trông bình thường trong khi **tổng active + idle connection của tất cả Pod** đã vượt quota DB; dashboard phải có cả góc nhìn tổng.

## 5. HTTP client pool và các dependency ngoài database

### 5.1. Java HTTP client cũng có tài nguyên kết nối

Ứng dụng thường gọi API thanh toán, inventory, Redis, Kafka, search, cloud storage hoặc một microservice khác. Nếu mỗi request tạo một HTTP client/connection pool mới, ứng dụng có thể gây:

- Nhiều DNS lookup và TCP/TLS handshake.
- Tăng latency, số file descriptor và ephemeral port.
- Kết nối idle không được thu hồi đúng.
- Vượt connection concurrency/rate limit của hệ thống đối tác.
- Retry storm khi Pod thay thế, endpoint cũ không còn hoặc dependency trở nên chậm.

Nên **tái sử dụng client được cấu hình vòng đời dài**, thường dưới dạng Bean/singleton thread-safe theo hợp đồng thư viện. Phân biệt HTTP/1.1 keep-alive với HTTP/2 multiplexing và giới hạn stream/connection. Client pool có thể đặt giới hạn theo **remote host/route**, không chỉ tổng toàn JVM.

### 5.2. Mẫu Spring Bean cho HTTP client

Ví dụ tối giản dựa trên Java `java.net.http.HttpClient`, không phụ thuộc vào pool-specific API:

```java
import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OutboundHttpConfig {
    @Bean
    HttpClient outboundHttpClient() {
        return HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
    }
}
```

Bean này có thể được dùng lại giữa nhiều request của **một Pod**. Nó không chia sẻ connection pool với JVM ở Pod khác. `connectTimeout` chỉ áp cho giai đoạn kết nối; đặt timeout cho **từng request** và deadline tổng ở nơi gọi, kiểm soát cancellation và xử lý response body theo API. Các giới hạn pool chi tiết của `java.net.http.HttpClient` không giống Apache HttpClient/Reactor Netty/OkHttp; khi cần kiểm soát `maxConnections` hoặc per-route, chọn thư viện/config đúng version.

Ví dụ HTTP request có deadline:

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.time.Duration;

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://inventory.example.net/health"))
        .timeout(Duration.ofSeconds(3))
        .GET()
        .build();
```

Đây là ví dụ kiểm tra **read-only endpoint**. Với POST gây side effect, retry phải có operation ID/idempotency key và policy rõ; timeout không chứng minh backend chưa xử lý.

### 5.3. Tổng connection tới downstream cũng phải được budget

Giả sử mỗi Pod mở tối đa 20 HTTP connection tới inventory, 12 Pod có thể tạo tới 240 kết nối client-side, chưa tính rollout surge, service khác hoặc HTTP/2. Downstream có thể chỉ cho phép 100 concurrent requests. Cần:

- Giới hạn per-Pod và tổng concurrency hợp lý.
- Timeout connect/read/request, deadline tổng và max attempts.
- Exponential backoff có jitter, tôn trọng `429`/`503` hoặc `Retry-After` nếu API cung cấp.
- Circuit breaker, bulkhead và queue giới hạn để bảo vệ thread/heap.
- Retry chỉ cho operation an toàn hoặc có idempotency key.
- Theo dõi success/error/p99, connection pending và rate-limit theo **từng downstream**.

HPA dựa trên CPU có thể scale thêm Pod khi dependency đang chậm; nếu mỗi Pod tạo nhiều request hơn thì dependency bị quá tải nặng hơn. Điều chỉnh autoscaling cùng với **backpressure** và capacity thực.

### 5.4. DNS, Service và stale connection

Service DNS ổn định không “chuyển” socket cũ khi Pod đối tác bị terminate. Một client HTTP keep-alive có thể thấy EOF, `Connection reset`, `Broken pipe` hoặc timeout dù DNS vẫn trả IP Service bình thường. Với gRPC/WebSocket, session/stream dài phải có heartbeat, reconnect, resume token hoặc offset nếu cần tiếp tục không mất sự kiện.

Các tầng liên quan gồm Java DNS cache, HTTP client connection reuse, Ingress, service mesh, kube-proxy/eBPF dataplane và EndpointSlice. Khi điều tra, phân biệt **DNS resolution failure**, **connect failure**, **read timeout**, **server overload** và **business error** thay vì retry tất cả bằng một policy duy nhất.

## 6. Quản lý HTTP session khi request có thể sang Pod khác

### 6.1. Điều gì xảy ra với session trong RAM?

Mẫu Java servlet:

```java
// Đoạn minh họa khi ứng dụng có HTTP servlet session.
var session = request.getSession(true);
session.setAttribute("cartId", "cart-123");
```

Nếu `HttpSession` dùng container-memory store mặc định, chỉ JVM hiện tại giữ `cartId`. Request đầu:

1. Browser gửi login tới Pod A.
2. Pod A tạo session trong RAM, đặt cookie session ID.
3. Lần sau gateway gửi browser tới Pod B.
4. Pod B không tìm thấy session ID trong RAM, có thể tạo session mới hoặc coi người dùng chưa đăng nhập.

Nếu Pod A bị xóa vì rollout/scale-down, session của Pod A có thể biến mất dù routing sticky trước đó từng hoạt động.

### 6.2. So sánh ba chiến lược session

| Chiến lược | Hoạt động | Ưu điểm | Hạn chế |
| --- | --- | --- | --- |
| **Pod-local HTTP session** | Mỗi servlet container giữ trong heap | Đơn giản, không cần store ngoài | Không đảm bảo qua Pod replacement; scale-out gây mất session |
| **Sticky/affinity session** | LB cố gửi cùng client về cùng backend | Giảm di chuyển session tạm thời | Pod chết/rollout vẫn mất; phân bố tải lệch; không giải quyết state bền |
| **Distributed session store** | Session ID là khóa trỏ tới Redis/datastore chung | Các Pod truy cập cùng state, hỗ trợ failover tốt hơn | Redis HA/TTL/serialization/network/security trở thành dependency |
| **Stateless token/session** | Client gửi token đã ký; server xác thực mà không tra session chính | Giảm phụ thuộc session store ở hot path | Revoke, refresh, TTL, quyền thay đổi và token bị lộ cần thiết kế riêng |

Không có chiến lược “đúng cho mọi app”. Với web app dùng Spring Security/session đăng nhập, distributed store thường là đường chuyển tiếp dễ hiểu. Với API machine-to-machine, token ngắn hạn hoặc kiến trúc không lưu session server-side có thể hợp lý hơn. Dù dùng stateless authentication, **giỏ hàng, thanh toán và workflow nghiệp vụ vẫn cần state bền vững** ở DB/dịch vụ thích hợp.

### 6.3. Sticky session không phải high availability

Kubernetes Service có `sessionAffinity: ClientIP` cho một số trường hợp, nhưng điều đó không có nghĩa bảo đảm cùng **người dùng** khi nhiều client đi qua proxy/NAT hoặc mọi request qua Ingress/Gateway đều tôn trọng cùng cơ chế affinity. Nhiều ingress có cookie affinity riêng; timeout và backend lifecycle cũng khác nhau.

Ví dụ:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: app
spec:
  selector:
    app: orders-api
  sessionAffinity: ClientIP
  ports:
    - name: http
      port: 80
      targetPort: http
```

Đây là ví dụ cách khai báo affinity của **Service**; không nên áp dụng chỉ để giấu lỗi mất session. Dù affinity có hiệu lực, khi Pod bị thay, Node mất mạng hoặc traffic chuyển đường, người dùng vẫn có thể tới Pod khác. Affinity có thể tạo hot spot và gây khó cân tải khi HPA hoạt động.

### 6.4. Spring Session với Redis: nguyên lý và phạm vi

Spring Session có thể thay servlet session store cục bộ bằng Redis. Các Pod dùng cùng Redis cluster/namespace và cùng quy tắc serializer/TTL; cookie chỉ chứa session identifier, không giữ toàn bộ nội dung session.

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as Orders Pod A
    participant R as Redis session store
    participant C as Orders Pod C
    B->>A: POST /login
    A->>R: Lưu session SID-7 + user identity
    A-->>B: Set-Cookie session ID
    Note over A: Pod A bị thay hoặc không còn nhận request
    B->>C: GET /cart + cookie SID-7
    C->>R: Đọc session SID-7
    R-->>C: Dữ liệu session hợp lệ
    C-->>B: Trả giỏ hàng/trạng thái tiếp theo
```

Để triển khai Spring Session Redis với Spring Boot, thường cần dependency Spring Session Data Redis và Spring Data Redis phù hợp với BOM/version đang dùng. Ví dụ đoạn `build.gradle`:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-data-redis'
    implementation 'org.springframework.session:spring-session-data-redis'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
}
```

Với những phiên bản Spring Boot phù hợp, auto-configuration có thể kết nối session store Redis khi dependency/config có mặt; phiên bản khác hoặc cấu hình tùy biến có thể cần `@EnableRedisHttpSession` / `SessionRepository` và cấu hình serializer rõ ràng. **Kiểm tra đúng tài liệu version**, không copy một annotation từ ví dụ cũ mà vô tình tạo hai cơ chế session hoặc đổi serializer.

Ví dụ các thuộc tính ứng dụng phổ biến:

```yaml
spring:
  data:
    redis:
      host: redis-session.platform.svc.cluster.local
      port: 6379
      ssl:
        enabled: true
  session:
    redis:
      namespace: "session:orders"
server:
  servlet:
    session:
      timeout: 30m
      cookie:
        secure: true
        http-only: true
        same-site: lax
```

DNS, TLS, CA trust, authentication và namespace chỉ là ví dụ; môi trường thật phải có credential được cấp qua Secret/identity an toàn, Redis HA/failover và network policy phù hợp. Cookie `Secure` phù hợp khi client truy cập HTTPS; với TLS termination ở ingress, phải cấu hình trusted forwarded headers để ứng dụng hiểu đúng scheme theo mô hình đã duyệt. `SameSite` phải được chọn theo luồng login/SSO của ứng dụng; `lax` không phù hợp cho mọi cross-site flow.

### 6.5. Session không nên là một “database trong RAM của Redis”

Các nguyên tắc quan trọng:

- Lưu **ID/thông tin nhỏ cần thiết**, không lưu toàn bộ entity JPA hay object graph lớn.
- Thiết lập TTL/idle timeout, chính sách gia hạn session, logout/invalidate và chống session fixation.
- Tránh serialize object Java bằng định dạng không đáng tin cậy; chọn serializer có kiểm soát type, tương thích giữa các app version và có kế hoạch migration.
- Trong rolling upgrade, Pod v1 và v2 có thể cùng đọc session. Thay class name/field/schema đột ngột có thể khiến Pod mới không deserialize được session cũ.
- Redis có thể mất kết nối hoặc failover; định nghĩa ứng xử rõ (tạm từ chối, yêu cầu login lại, fail-closed cho xác thực) thay vì âm thầm cho phép truy cập khi chưa có state hợp lệ.
- TTL của session không tự động bằng TTL của refresh token, CSRF token hoặc cookie ở browser; phải đồng bộ theo hợp đồng bảo mật.
- Bảo vệ session ID/token khỏi log, query string, URL và trace có thể truy cập công khai.

**Distributed session tăng khả năng tiếp tục sử dụng khi Pod đổi, nhưng Redis trở thành thành phần cần availability, capacity và quan sát riêng.** Nếu Redis chỉ có một instance ở một Node, kiến trúc multi-Pod của Java vẫn có single point of failure.

### 6.6. Stateless token cũng có state cần quản lý

JWT hoặc access token ký hợp lệ giúp mỗi Pod xác thực mà không cần xem cùng bộ nhớ session, nhưng vẫn có những câu hỏi:

- Thu hồi token trước hạn bằng cách nào?
- Refresh token được lưu/luân chuyển và chống replay ra sao?
- Thay đổi role/quyền của người dùng khi token còn hiệu lực được áp dụng thế nào?
- Key signing/rotation có đồng bộ giữa các Pod và các phiên bản đang rollout?
- Người dùng mất thiết bị/token bị lộ thì response của hệ thống là gì?
- Tài nguyên nghiệp vụ (cart, order, payment) vẫn được lưu tại đâu?

Đừng gọi kiến trúc “stateless hoàn toàn” chỉ vì không còn servlet session. **Authentication state**, **business state** và **transport connection state** là các lớp khác nhau.

## 7. Cache và trạng thái nghiệp vụ: điều gì được phép chỉ ở trong Pod?

### 7.1. Tách cache có thể mất khỏi nguồn sự thật

| Loại trạng thái | Có thể giữ riêng trong JVM? | Quy tắc cần áp dụng |
| --- | --- | --- |
| Cache metadata có thể tái tạo | Có, nếu chấp nhận cache miss/staleness ngắn | TTL, size cap, eviction, metrics, warmup |
| HTTP session quan trọng | Không nên chỉ ở RAM nếu cần nhiều Pod/failover | Redis/session store hoặc token phù hợp |
| Giỏ hàng, đơn hàng, thanh toán, tồn kho | Không | DB/transaction và idempotency |
| Connection pool | Có, vì thuộc process | Ngân sách tổng, timeout, startup/shutdown |
| Pending request/inflight work | Tạm thời, nhưng không được là bản duy nhất | Retry/queue/checkpoint/idempotency |
| Distributed lock/leader identity | Không thể dùng `synchronized` để khóa toàn cluster | DB lock/lease/fencing và quy trình nhất quán |
| Scheduled jobs | Không được giả định chỉ một Pod chạy | CronJob/leader election/queue với idempotency |
| File upload, báo cáo đang xử lý | Không chỉ trong writable layer/`emptyDir` | Object storage/PVC phù hợp và checkpoint |

### 7.2. Cache local và chuyện hai Pod trả kết quả khác nhau

Giả sử giá sản phẩm đổi từ 100 thành 120:

- Pod A cập nhật giá trong cache RAM của nó.
- Pod B vẫn giữ giá 100 đến khi TTL hết.
- Client đi qua Service có thể thấy hai giá khác nhau ở hai request.

Nếu chỉ dùng cache cho hiển thị và chấp nhận eventual consistency, có thể đặt TTL ngắn, version key và invalidation. Nếu giá dùng để **quyết định số tiền thanh toán**, nguồn dữ liệu có quyền quyết định phải được đọc/kiểm soát tại transaction nghiệp vụ, không tin tuyệt đối vào cache từng Pod.

Các chiến lược:

- **Cache-aside:** đọc DB khi cache miss, đặt TTL và invalidate khi thay đổi.
- **Distributed cache:** chia sẻ cache qua Redis, nhưng Redis cache vẫn khác database of record.
- **Event-driven invalidation:** phát sự kiện có version, các Pod làm invalidation; phải xử lý event mất/trùng và replay.
- **Immutable/versioned cache keys:** gắn version vào key để tránh trộn dữ liệu cũ/mới.

JPA/Hibernate first-level cache thuộc `EntityManager`/persistence context, **không tự được chia sẻ giữa Pod**. Second-level cache có thể là local hoặc distributed tùy provider; không tự đồng bộ an toàn chỉ vì Hibernate được bật.

### 7.3. Lock trong Java không khóa nhiều Pod

`synchronized`, `ReentrantLock` hoặc một `AtomicInteger` chỉ đồng bộ các thread trong một JVM. Khi có 5 Pod, bạn có thể có 5 “leader” tự phong hoặc 5 thread cùng quyết định trừ tồn kho.

Với thao tác cập nhật tài nguyên chung, cân nhắc:

- Transaction database cùng unique constraint, locking/optimistic version hoặc serializable isolation khi thích hợp.
- Idempotency key gắn với **một thao tác logic** và unique index để chặn request lặp.
- Lease/leader election cho tác vụ được chỉ định một leader, nhưng vẫn phải thiết kế idempotent khi failover.
- Fencing token hoặc điều kiện ghi có version nếu có rủi ro process cũ vẫn ghi sau khi mất lease.
- Queue với consumer group và ack/checkpoint theo semantic của broker.

Một distributed lock có TTL nhưng **không có fencing** chưa chắc bảo vệ dữ liệu nếu lock holder bị pause hoặc mất kết nối rồi tiếp tục ghi sau khi lease đã hết.

### 7.4. `@Scheduled` trong nhiều Pod: chạy trùng như thế nào?

Giả sử:

```java
@Scheduled(cron = "0 0 * * * *")
public void sendHourlyReport() {
    // Tạo báo cáo mỗi giờ
}
```

Khi tăng từ 1 lên 6 Pod, có thể có **sáu** lần thực thi gần cùng thời điểm nếu không có cơ chế phối hợp. Các hướng xử lý:

1. Tách lịch khỏi web app và dùng Kubernetes `CronJob` có chính sách concurrency, nhưng hiểu rằng CronJob có thể tạo Job lỡ lịch, retry hoặc tạo trùng trong một số tình huống; **không bảo đảm exactly once**.
2. Dùng leader election/distributed scheduler được thiết kế đúng cho nhiều Pod.
3. Dùng database transaction/idempotency key theo `report-period + report-type` để chỉ lưu một báo cáo logic.
4. Với queue, chia message tới consumer group và dedup theo message ID.
5. Quan sát số lần bắt đầu/thành công/thất bại, không chỉ số Pod chạy.

Ví dụ CronJob minh họa:

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: hourly-report
  namespace: app
spec:
  schedule: "0 * * * *"
  concurrencyPolicy: Forbid
  jobTemplate:
    spec:
      template:
        spec:
          restartPolicy: OnFailure
          containers:
            - name: report
              image: registry.example.com/reporter:1.2.3
              args: ["--report=hourly"]
```

`concurrencyPolicy: Forbid` ngăn hai Job do **cùng CronJob** tạo chạy đồng thời trong phạm vi controller policy, không ngăn một CronJob khác hoặc Java `@Scheduled` gửi cùng báo cáo. Vẫn cần idempotency và chính sách xử lý Job thất bại.

## 8. Retry, idempotency và transaction khi Pod bị thay thế

### 8.1. Timeout không chứng minh thao tác chưa thành công

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Service
    participant A as Java Pod A
    participant DB as Database
    participant B as Java Pod B
    C->>S: POST /orders Idempotency-Key=K7
    S->>A: Forward request
    A->>DB: Ghi order và operation K7
    DB-->>A: Commit OK
    Note over A: Pod bị terminate trước khi trả response
    C--xA: Timeout / connection reset
    C->>S: Retry cùng key K7
    S->>B: Forward request
    B->>DB: Tra operation K7
    DB-->>B: Đã thành công, orderId=42
    B-->>C: Trả kết quả cũ
```

Nếu client tạo idempotency key **mới ở mỗi lần retry**, Pod B có thể tạo một đơn khác. Nếu server lưu key trong `ConcurrentHashMap` của Pod A, Pod B không thấy. Khóa chống lặp cần gắn với một operation và được lưu **bền vững/chia sẻ**, đồng thời có unique constraint hoặc cơ chế atomicity.

### 8.2. Mẫu lưu operation an toàn

Một bảng tối giản:

```sql
CREATE TABLE idempotent_operations (
    tenant_id       TEXT NOT NULL,
    operation_key   TEXT NOT NULL,
    request_hash    TEXT NOT NULL,
    state           TEXT NOT NULL,
    result_id       TEXT,
    created_at      TIMESTAMP NOT NULL,
    PRIMARY KEY (tenant_id, operation_key)
);
```

Trong cùng database, cố gắng ghi business state và operation result trong **một transaction**. Hai request đồng thời dùng cùng key phải được xử lý qua unique constraint/locking và policy cho trạng thái `PROCESSING`, không chỉ “kiểm tra xem key tồn tại rồi insert” mà không có ràng buộc atomic.

Nếu gọi hệ thống ngoài (thanh toán, email, broker), transaction DB nội bộ không bao phủ external side effect. Dùng idempotency của đối tác, transactional outbox, reconciliation và trạng thái `UNKNOWN/PENDING` theo hợp đồng. Không khẳng định “exactly once” chỉ vì dùng queue hoặc Redis lock.

### 8.3. Retry có giới hạn

Một chính sách HTTP/client thường cần:

- Per-attempt connect/read/request timeout.
- Tổng deadline cho toàn operation.
- Max attempts hoặc retry budget.
- Exponential backoff kèm jitter, không retry nóng.
- Chỉ retry side effect khi có idempotency hoặc quy tắc xác minh kết quả.
- Cân nhắc `429`, `503`, `Retry-After` và các trạng thái có khả năng tạm thời.
- Tránh retry đồng thời ở SDK, gateway, service mesh và backend khiến 3 × 3 × 3 thành 27 yêu cầu.

Thất bại `connectionTimeout` của Hikari là thiếu connection trong pool, **không nhất thiết** là lỗi mạng tới DB nên không nên lặp lại vô điều kiện ngay trong từng web thread. Backpressure/load shedding thường cần thiết hơn khi pool đã bão hòa.

## 9. Startup, readiness và graceful shutdown cho JVM nhiều Pod

### 9.1. Vòng đời Java khi Deployment rolling update

```mermaid
sequenceDiagram
    participant D as Deployment controller
    participant K as Kubelet
    participant P as Java Pod cũ
    participant E as EndpointSlice / Gateway
    participant N as Java Pod mới
    D->>N: Tạo Pod thay thế
    N->>N: JVM start, initialize pool/cache
    N-->>E: Readiness true khi sẵn sàng
    D->>P: Yêu cầu terminate
    D-->>E: Endpoint cũ được đánh dấu terminating
    K->>P: preStop nếu có, rồi signal dừng (thường SIGTERM)
    P->>P: Dừng nhận request mới, hoàn thành in-flight
    P->>P: Commit/rollback, flush, trả connections
    P-->>K: Process thoát trong grace period
    Note over E,P: Cập nhật traffic và shutdown diễn ra bất đồng bộ
```

Kubernetes không bảo đảm Pod mới đã warm up cache hoặc DB pool, và việc cập nhật EndpointSlice/dataplane không xảy ra nguyên tử với SIGTERM. Ứng dụng phải xử lý cả request còn bay và kết nối bị cắt.

### 9.2. Ba probe phục vụ ba mục tiêu

| Probe | Ý nghĩa | Không nên làm |
| --- | --- | --- |
| `startupProbe` | Cho JVM có thời gian start class loading, Spring context, JIT/warmup cần thiết | Đặt thời gian quá ngắn dẫn đến restart loop |
| `readinessProbe` | Pod có nên nhận traffic mới từ Service hay không | Luôn trả 200 dù backend cần thiết chưa hoạt động |
| `livenessProbe` | Process có đang bị kẹt đến mức cần restart không | Gắn cứng DB/Redis vào liveness khiến tất cả Pod restart khi dependency chậm |

Spring Boot Actuator có thể cung cấp endpoint `/actuator/health/liveness` và `/actuator/health/readiness` khi probes được bật/cấu hình phù hợp với phiên bản. Cần kiểm tra chính xác readiness group gồm những health indicator nào; **đừng tự cho rằng readiness đã kiểm tra database chỉ vì Actuator tồn tại**.

Nếu database chậm toàn hệ thống, đánh dấu tất cả Pod NotReady có thể khiến Service không còn backend; liệu có đúng hay không phụ thuộc việc ứng dụng có thể phục vụ chức năng degraded/read-only. Chọn chính sách bằng SLO và hành vi thực, không bằng một mẫu cấu hình chung.

### 9.3. Graceful shutdown và ngân sách thời gian

Trong Spring Boot được cấu hình graceful shutdown, HTTP server có thể dừng nhận request mới và chờ request hiện hữu hoàn tất theo giới hạn của server/framework. Kubernetes cấp `terminationGracePeriodSeconds` cho Pod. Cần phối hợp:

- Thời gian chờ hoàn tất request/transaction ở Spring.
- Thời gian `preStop` nếu có.
- Thời gian ngừng consumer/worker và flush/checkpoint.
- Độ trễ cập nhật endpoint trên gateway/dataplane.
- Kubelet force-kill khi hết grace; Node chết bất ngờ có thể không gửi signal nào.

Đo p99 request/transaction duration rồi chọn grace có biên phù hợp; không tăng vô hạn để che transaction treo. Với tác vụ chạy vài phút, dùng queue, operation ID/checkpoint và idempotent restart thay vì giữ HTTP request mở xuyên nhiều đợt Pod replacement.

### 9.4. Deployment ví dụ có HPA, probes và shutdown

Manifest minh họa dưới đây giả định image `orders-api` chứa Actuator endpoints và đã cấu hình datasource/Redis bằng Secret hoặc env, test ở namespace `app`. Tên Secret và image **không tồn tại sẵn** trên mọi cluster.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: app
spec:
  replicas: 3
  minReadySeconds: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 25%
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: api
          image: registry.example.com/orders-api:1.2.3
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: "300m"
              memory: "512Mi"
            limits:
              memory: "1024Mi"
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            failureThreshold: 3
          env:
            - name: SPRING_DATASOURCE_URL
              value: jdbc:postgresql://postgres.platform.svc.cluster.local:5432/orders
            - name: SPRING_DATASOURCE_USERNAME
              valueFrom:
                secretKeyRef:
                  name: orders-db-credentials
                  key: username
            - name: SPRING_DATASOURCE_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: orders-db-credentials
                  key: password
---
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: app
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: orders-api
  namespace: app
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: orders-api
  minReplicas: 3
  maxReplicas: 12
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
```

Lưu ý:

- `maxReplicas=12` không đồng nghĩa số JVM thực tế tuyệt đối không bao giờ vượt 12 trong rollout; đã dự phòng surge và Pod terminating khi tính connection budget.
- HPA CPU utilization cần CPU requests và Metrics API phù hợp. Nếu nghẽn DB xảy ra khi CPU thấp, HPA CPU **không** tự giải quyết; tăng Pod đôi khi chỉ làm DB quá tải hơn.
- `minReadySeconds: 5` chỉ yêu cầu Ready duy trì một khoảng thời gian trước khi Deployment tính available, không đo nghiệp vụ.
- `terminationGracePeriodSeconds: 60` phải lớn hơn phần thời gian ứng dụng cần để drain; thời gian này cũng bao gồm `preStop`.
- Probe endpoints phải đúng cổng, hoạt động và không cần external authentication khiến kubelet bị từ chối. Nếu actuator dùng management port riêng, cần điều chỉnh path/port cho phù hợp và bảo vệ endpoint.
- Deployment không khai báo PDB, topology spread hay Redis credentials; production cần đánh giá chúng cùng zone/node capacity và Secret management.

### 9.5. Rolling update có thể làm DB tăng áp lực ngay lúc đổi version

Khi Pod mới tạo connection pool trước khi Pod cũ đóng, tổng connection tăng tạm thời. Nếu DB đã gần đạt `max_connections`, Pod mới có thể không start/readiness; Deployment kẹt và Pod cũ vẫn chạy. Cách xử lý có thể là giảm `maxSurge`, tăng capacity/DB headroom, điều chỉnh `minimumIdle` hoặc chủ động lên lịch rollout; không force delete Pod cũ nếu nó đang giữ request/dữ liệu quan trọng.

## 10. Theo dõi hệ thống từ Pod đến backend

### 10.1. Bằng chứng Kubernetes

```bash
kubectl config current-context
kubectl -n app get deployments,hpa,pods,services -o wide
kubectl -n app get pods -l app=orders-api -o wide
kubectl -n app get endpointslices \
  -l kubernetes.io/service-name=orders-api -o yaml
kubectl -n app get events --sort-by=.metadata.creationTimestamp
kubectl -n app describe hpa orders-api
kubectl -n app rollout status deployment/orders-api --timeout=120s
```

Chỉ chạy khi các resource thực sự tồn tại và bạn có quyền truy cập. Kiểm tra Pod nào ở Node nào, Pod `Ready`/`Terminating`, số replicas, `HPA.status.desiredReplicas`, Event scheduling, resource limits và OOMKilled. Không mặc định `kubectl top` có dữ liệu nếu Metrics Server không cài.

### 10.2. Thu thập metric ở cả hai phía

| Góc nhìn | Metric / sự kiện hữu ích |
| --- | --- |
| **Mỗi Java Pod** | Hikari active/idle/pending/timeout, JVM GC, threads, heap, HTTP request latency, outbound pool |
| **Tổng các Pod** | Tổng Hikari connections, pods × max pool, startup/termination frequency, HPA desired/current |
| **PostgreSQL** | `max_connections` hữu dụng, sessions active/idle, locks, slow SQL, CPU, IOPS, replication lag |
| **Redis/session store** | Connected clients, memory, evictions, hit/miss, latency, replication/failover, key TTL |
| **Ingress/Service** | Request/s, 4xx/5xx, connection reset, upstream timeout, endpoint readiness |
| **Job/queue** | Queue depth/age, unacked messages, duplicate suppressed, processing time, redelivery |
| **Trải nghiệm người dùng** | Session continuity, login failures, cart consistency, p95/p99 và tỷ lệ lỗi nghiệp vụ |

Nếu backend có lỗi và client retry, **số request tới DB/Redis có thể lớn hơn số request ban đầu từ người dùng**. Đừng chọn thông số chỉ bằng traffic vào ingress.

### 10.3. Mẫu timeline khi điều tra lỗi

```text
10:00:00 HPA desired replicas: 6 -> 12
10:00:08 Deployment tạo Pod mới, Hikari minimumIdle bắt đầu mở connection
10:00:11 PostgreSQL connections đạt ngưỡng cảnh báo
10:00:12 Java Pod báo SQLTransientConnectionException:
         HikariPool - Connection is not available (request timed out)
10:00:13 HTTP 503 tăng; gateway retry góp thêm request
10:00:20 Pod readiness dao động; HPA vẫn thấy CPU cao
```

Đây là **tình huống giả định**, không phải log từ cluster cụ thể. Cần gắn correlation ID, Pod UID, namespace, deployment version, DB pool name, downstream name và timestamp để xác định quan hệ nhân quả. Log không được chứa session cookie, token, password hay raw SQL với dữ liệu cá nhân.

## 11. Sự cố thường gặp khi mở rộng nhiều Pod

### Tình huống A: scale từ 2 lên 12 Pod làm PostgreSQL hết connection

**Triệu chứng:** HPA tăng replica; Pod mới Ready chậm; nhiều request nhận lỗi Hikari connection timeout; DB báo too many clients.

**Giả thuyết:** mỗi Pod giữ pool 10–20 connection, tổng pool vượt ngân sách DB sau khi cộng các Pod rollout và service khác.

**Điều tra:** xem HPA, số Pod thực, pool size mỗi DataSource, Hikari active/idle/pending, `pg_stat_activity`, `max_connections`, số connection của worker khác và Node/DB metrics.

**Giải pháp:** xác định DB budget tổng, đặt `maximumPoolSize`/`minimumIdle` phù hợp, giảm connection storm và concurrency, tối ưu SQL/transaction; điều chỉnh HPA/pool/rollout và capacity DB khi cần. Không chỉ tăng `max_connections` nếu DB CPU/IO đã bão hòa.

### Tình huống B: sau rolling update, người dùng đăng nhập lại

**Triệu chứng:** vài người dùng mất login/cart sau khi Pod cũ `Terminating` dù ứng dụng có nhiều replica.

**Giả thuyết:** `HttpSession` nằm trong RAM Pod hoặc sticky routing không còn backend cũ; phiên bản mới không đọc được serialized session cũ.

**Điều tra:** session store đang dùng, cookie/session ID, Pod xử lý request, Redis hit/miss, TTL, serializer/schema compatibility, redis failover và security config.

**Giải pháp:** dùng Spring Session Redis/store chia sẻ hoặc mô hình token phù hợp; kiểm chứng session continuity qua các Pod khi rollout, xử lý serializer migration và Redis HA. Không chỉ bật `sessionAffinity: ClientIP` rồi kết luận đã có HA.

### Tình huống C: giỏ hàng lúc đúng lúc sai giữa các Pod

**Triệu chứng:** người dùng refresh trang vài lần thấy số lượng sản phẩm khác nhau, nhất là khi HPA vừa tạo Pod.

**Giả thuyết:** mutable cart hoặc cache local được coi là nguồn sự thật, không có invalidation/version.

**Điều tra:** xác định state nằm trong `HttpSession`, Redis, DB hay `ConcurrentHashMap`; xem request routing và cache TTL, so sánh cùng cart ID ở hai Pod.

**Giải pháp:** lưu cart nghiệp vụ ở DB/shared store, dùng cache có TTL/version/invalidation, thao tác cập nhật atomic/idempotent. Không kỳ vọng Kubernetes tự đồng bộ heap.

### Tình huống D: một báo cáo được gửi sáu lần

**Triệu chứng:** ứng dụng 6 replicas; mỗi giờ có sáu email báo cáo giống nhau.

**Giả thuyết:** `@Scheduled` chạy độc lập ở mỗi Pod; `synchronized` chỉ khóa từng JVM.

**Điều tra:** số Pod/instance, lịch, job owner, operation ID, bảng kết quả report.

**Giải pháp:** tách CronJob/worker hoặc dùng distributed scheduler/leader lease đúng nghĩa, có unique operation key và idempotency. Nếu email đã được gửi, cần hòa giải thay vì chỉ xóa log trùng.

### Tình huống E: pool timeout dù PostgreSQL còn nhiều connection rảnh

**Triệu chứng:** `Hikari.pending` tăng, app chờ connection timeout, nhưng DB total connections còn xa max; CPU DB thấp.

**Giả thuyết:** pool per-Pod quá nhỏ với workload hiện tại, hoặc transaction giữ connection dài do HTTP gọi ngoài, JPA query/cursor chưa đóng.

**Điều tra:** active/idle/pending, Hikari usage histogram, thread dump, transaction duration, slow query, `idle in transaction`, CPU và HTTP client latency.

**Giải pháp:** sửa transaction scope, đóng tài nguyên, tối ưu query, giới hạn concurrency; sau khi đo mới điều chỉnh pool trong DB budget. Không kết luận chỉ từ `max_connections`.

### Tình huống F: Pod mới Ready nhưng tất cả request nhanh chóng quá tải Redis

**Triệu chứng:** khi rollout hoặc traffic spike, Redis latency tăng, login/cart timeout, các Pod vẫn đáp ứng health local.

**Giả thuyết:** mọi Pod mở Redis connections, session write lớn, key serialization nặng, thiếu Redis capacity/HA; failover làm client retry đồng loạt.

**Điều tra:** Redis connected clients, memory/evictions/latency, session payload size, TTL, connection pool metrics, app timeouts, P99 Redis và readiness contract.

**Giải pháp:** giới hạn kết nối, giảm payload/TTL phù hợp, cân bằng session read/write, Redis HA và backoff. Không giữ toàn bộ business object trong session; xử lý fail-closed với xác thực khi store không khả dụng.

### Tình huống G: WebSocket mất kết nối khi HPA scale-down

**Triệu chứng:** client stream dài bị ngắt khi Pod bị xóa, reconnect tới Pod khác nhưng mất hoặc lặp event.

**Giả thuyết:** state/sequence chỉ trong RAM Pod cũ; không có resume token, event retention hoặc dedup.

**Điều tra:** thời điểm HPA scale-down, SIGTERM logs, EndpointSlice terminating, connection closed reason, last received/committed sequence.

**Giải pháp:** heartbeat, reconnect backoff/jitter, sequence/offset bền vững, replay hoặc snapshot resync; graceful drain và bounded shutdown. Redis pub/sub không tự là log có thể replay dài hạn; chọn broker/event store theo yêu cầu.

### Tình huống H: tăng replica nhưng throughput không tăng

**Triệu chứng:** từ 3 lên 9 Pod, RPS chỉ tăng ít, p99 và DB lock waits tăng.

**Giả thuyết:** DB/backend là bottleneck, tranh chấp lock hoặc hot row, hoặc HTTP downstream rate limit. Số Pod nhiều hơn làm tăng concurrent requests vào cùng tài nguyên.

**Điều tra:** CPU mỗi Pod và DB, SQL p95, lock contention, pool pending, GC, external rate limit và Node/network saturation.

**Giải pháp:** tối ưu truy vấn, giảm lock contention, điều chỉnh pooling/backpressure, cache đúng đắn hoặc phân tách workload. HPA theo CPU đơn thuần không nhận ra bottleneck ở DB; cân nhắc metric/backpressure được kiểm soát.

### Tình huống I: đơn hàng bị tạo hai lần sau client timeout

**Triệu chứng:** Pod A đã commit rồi bị terminate; client retry POST qua Pod B với request ID mới; database có duplicate order.

**Giả thuyết:** idempotency không gắn với một operation logic, hoặc key chỉ nằm trong RAM.

**Điều tra:** correlation ID, operation ID, DB transaction, client retry policy, event/queue redelivery và thời điểm Pod bị xóa.

**Giải pháp:** dùng idempotency key nhất quán, unique constraint/transaction, query operation status và outbox khi có external side effects. Không retry mù lệnh thanh toán/đặt hàng.

## 12. Thực hành lab: tăng replica mà không làm mất session hoặc quá tải DB

Bài thực hành dành cho **staging/sandbox** có ứng dụng Java và database/Redis thử nghiệm, được cấp quyền quan sát metric. Không chạy synthetic load hoặc các lệnh thay đổi Deployment ở production nếu chưa phê duyệt.

### 12.1. Chuẩn bị baseline

```bash
kubectl config current-context
kubectl -n app get deployment orders-api -o wide
kubectl -n app get hpa orders-api -o yaml
kubectl -n app get pods -l app=orders-api -o wide
kubectl -n app get service orders-api
kubectl -n app get endpointslices \
  -l kubernetes.io/service-name=orders-api -o yaml
kubectl -n app get events --sort-by=.metadata.creationTimestamp
```

Xác định số Pod đang chạy, `maxReplicas`, `maxSurge`, connection budget của DB, Redis endpoint, session store và các health probe. Nếu thiếu owner hoặc không biết DB limit, **chưa tiến hành tăng replica**.

### 12.2. Đo connection budget

Ghi lại:

1. DB `max_connections` và phần reserved/admin/quota.
2. Số connection của các dịch vụ khác.
3. HPA maximum và rollout surge, Pod có thể còn giữ kết nối sau terminate.
4. Số DataSource và pool mỗi JVM.
5. Tổng upper bound và headroom.
6. Query latency, Hikari active/idle/pending trước thay đổi.

Ví dụ với tình huống ở mục 3, cần chứng minh `16 × 5 = 80` connection upper bound cho ứng dụng nằm trong phần budget đã dành **100**, đồng thời DB vẫn đáp ứng throughput ở mức đồng thời cho phép.

### 12.3. Kiểm thử session continuity trên nhiều Pod

Trong môi trường có endpoint test an toàn, thực hiện:

1. Đăng nhập bằng tài khoản thử và nhận session cookie; không đưa cookie vào log hay ticket.
2. Gọi endpoint test lưu một session attribute nhỏ hoặc tạo cart sandbox.
3. Gọi lại qua **Service/Ingress thật** với cùng cookie và kết nối mới ở nhiều lượt; xác nhận request thực sự tới các Pod khác nhau qua debug header/log đã được bảo vệ.
4. Kiểm tra session vẫn tồn tại và không bị deserialize lỗi khi một số Pod chạy phiên bản mới.
5. Trong lab, thay Pod một cách có kiểm soát; xác nhận cookie/session còn hợp lệ khi Pod ban đầu đã bị thay.
6. Nếu Redis bị ngắt trong một thử nghiệm cô lập được phê duyệt, ghi nhận cách app xử lý xác thực/session: không được vô tình cho phép quyền khi store không còn.

**Không dùng duy nhất `kubectl port-forward service/...` để chứng minh nhiều Pod chia sẻ session:** port-forward tới Service có thể chọn một Pod backend cho kết nối port-forward, vì vậy test đó có thể luôn chạm cùng Pod. Dùng client qua đường traffic thực sự có phân phối và chứng cứ Pod ID, hoặc phát request từ test Pod theo cách có kiểm soát, thay vì giả định round-robin.

### 12.4. Scale/load test theo ngân sách

Trên Deployment **lab**:

```bash
# Thao tác thay đổi: chỉ khi được phép và có headroom DB/Node.
kubectl -n app scale deployment/orders-api --replicas=6

# Quan sát:
kubectl -n app get pods -l app=orders-api -o wide
kubectl -n app get deployment orders-api -o wide
kubectl -n app get events --sort-by=.metadata.creationTimestamp
```

Nếu Deployment được HPA quản lý, `kubectl scale` có thể bị HPA điều chỉnh trở lại; tốt hơn là thử bằng traffic hợp lệ và quan sát policy HPA hoặc dùng Deployment lab không bị HPA chi phối. Tuyệt đối không đấu quyền điều khiển với HPA/GitOps trên production.

Tạo synthetic load theo giới hạn đã duyệt, theo dõi từng bước thay vì nhảy trực tiếp lên mức tải lớn. Đo Hikari pending/timeout, DB connection count, p95/p99 API, Redis latency và HPA reaction. Khi đạt ngưỡng dừng, **ngưng tăng tải** và thu thập bằng chứng.

### 12.5. Thử rolling replacement và graceful shutdown

Trong lab được phê duyệt:

```bash
# Thay đổi Pod template để rollout restart (lab only).
kubectl -n app rollout restart deployment/orders-api

# Quan sát quá trình.
kubectl -n app rollout status deployment/orders-api --timeout=180s
kubectl -n app get pods -l app=orders-api -o wide
kubectl -n app get endpointslices \
  -l kubernetes.io/service-name=orders-api -o yaml
```

Theo dõi số kết nối DB trước/trong/sau rollout, session vẫn còn khi request đổi Pod, HTTP 5xx/connection reset, in-flight transactions, queue lag và số operation duplicate. Nếu cần tạo gián đoạn mạng/Redis/DB để test, phải cô lập trong sandbox và có phương án rollback; không xóa dữ liệu để tạo lỗi.

### 12.6. Bảng kết quả thực hành

| Hạng mục | Baseline | Sau scale/rollout | Điều kiện đạt |
| --- | --- | --- | --- |
| Pod Ready/available | Số Pod và Node | Số Pod và Node | Đạt cấu hình và SLO |
| DB connection total | Tổng active/idle theo app | Peak trong rollout | Không vượt budget đã chừa |
| Hikari pending/timeout | Rate và latency | Rate và latency | Không vượt ngưỡng dịch vụ |
| Redis/session | Latency, TTL, lỗi serializer | Session qua nhiều Pod | Không mất session ngoài hợp đồng |
| HTTP request | Error rate, p95/p99 | Error rate, p95/p99 | Trong ngưỡng SLO |
| Outbound API | Connections, 429/503 | Connections, 429/503 | Không retry storm hoặc vượt quota |
| Job/queue | Dedupe và backlog | Dedupe và backlog | Không mất/trùng side effect |
| Shutdown | SIGTERM, thời gian drain | SIGTERM, thời gian drain | Hoàn tất an toàn trong grace |

Không tự đánh dấu `Pass` nếu chưa có phép đo. Nếu một test không thể thực hiện vì quyền hoặc không có client traffic thật, ghi “chưa kiểm chứng” và owner, không suy đoán từ Pod `Ready`.

## 13. Checklist production và các hiểu nhầm thường gặp

### 13.1. Checklist trước khi tăng số Pod

- **Connection budget:** số Pod đỉnh (HPA + surge + terminate overlap), các DataSource, reserved DB slots và các app dùng DB khác đã tính?
- **Pool lifecycle:** `maximumPoolSize`, `minimumIdle`, `connectionTimeout`, `maxLifetime`, keepalive và retry theo network/DB thực?
- **Transaction:** SQL query/lock và transaction scope có phù hợp, không giữ connection trong HTTP call dài?
- **Outbound:** HTTP client được tái sử dụng; có per-route limit, deadline, jitter, rate limit và circuit breaker?
- **Session:** login/cart state ở store chung hoặc token phù hợp; serializer/TTL/cookie bảo mật và rollback version tương thích?
- **Cache:** phân biệt local cache và nguồn sự thật; có TTL/invalidation/version, không dùng cache Pod để xử lý thanh toán?
- **Concurrency:** `@Scheduled`/worker/queue có thể nhân số lần chạy; có idempotency/leader/fencing nếu cần?
- **Resilience:** request có idempotency key, side effects bền vững; lỗi response mất không tạo duplicate?
- **Lifecycle:** startup/readiness/liveness có hợp đồng đúng; graceful SIGTERM và thời gian drain đã thử?
- **Autoscaling:** HPA metric phản ánh bottleneck; backend/Node/Redis có headroom, PDB/topology đủ?
- **Observability:** metric per-Pod và aggregate, DB/Redis/HTTP downstream, login/session continuity, queue lag, rollback triggers?
- **Security:** Secret/Redis TLS/DB auth, NetworkPolicy, cookie Secure/HttpOnly/SameSite, RBAC và rotation đúng?

### 13.2. Những hiểu nhầm nguy hiểm

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “HikariCP pool 10 nghĩa là cluster chỉ mở tối đa 10 connection.” | **Mỗi JVM/Pod** có pool riêng; nhân số Pod và nhiều DataSource |
| “HPA maxReplicas 12 nghĩa là không bao giờ có hơn 12 JVM.” | Rollout surge và Pod terminating vẫn có thể tạo overlap connection |
| “DB còn slot nên tăng pool luôn cải thiện hiệu năng.” | Query/lock/CPU/IO có thể bão hòa trước giới hạn số connection |
| “`connectionTimeout` giới hạn thời gian query SQL.” | Chủ yếu giới hạn thời gian chờ mượn connection từ Hikari |
| “Service phân phối request nên `HttpSession` tự chia sẻ.” | Service route traffic; không chia sẻ heap giữa JVM |
| “Bật sticky session là xong vấn đề HA.” | Pod chết/rollout vẫn mất local session; affinity còn có thể làm lệch tải |
| “JWT nghĩa là ứng dụng không có state.” | Vẫn có refresh/revocation/quyền và dữ liệu nghiệp vụ cần lưu trữ |
| “Lưu JPA entity vào Redis session rất tiện nên luôn tốt.” | Dễ gây payload lớn, serializer/version lỗi, thông tin nhạy cảm và stale data |
| “`synchronized` giúp chỉ một Pod chạy Job.” | Chỉ khóa thread trong cùng một JVM |
| “CronJob Forbid bảo đảm exactly once.” | Không bảo vệ hai nguồn cùng tác vụ hoặc duplicate side effect; cần idempotency |
| “Readiness True nghĩa là DB luôn khỏe.” | Readiness chỉ đúng nếu ứng dụng định nghĩa/triển khai kiểm tra cần thiết |
| “Retry timeout POST luôn an toàn.” | Server có thể commit rồi mất response; cần operation ID/idempotency |
| “Redis session store tự có HA.” | Phải thiết kế replication/failover/capacity/backup và bảo mật |
| “Scale thêm Java Pod sẽ sửa DB quá tải.” | Nhiều Pod có thể nhân connection và concurrent query khiến DB tệ hơn |

## 14. Câu hỏi tự kiểm tra

1. Vì sao mỗi Pod Java thường có HikariCP riêng và tổng kết nối PostgreSQL có thể tăng mạnh khi HPA scale-out?
2. Với DB tối đa 150 connection, 25 slot reserve, 25 slot dành app khác và 16 Pod đỉnh, tính giới hạn pool/Pod theo ngân sách còn lại. Vì sao giới hạn lý thuyết vẫn cần đo throughput?
3. Phân biệt `maximumPoolSize`, `minimumIdle`, `connectionTimeout` và `maxLifetime` của HikariCP.
4. Vì sao một transaction giữ JDBC connection trong lúc gọi API HTTP chậm có thể làm pool cạn dù SQL chạy nhanh?
5. HTTP keep-alive client giữ socket tới Pod cũ bị thay thế. Vì sao Service DNS vẫn đúng nhưng request có thể nhận `Connection reset`?
6. So sánh session trong RAM, sticky session, Spring Session Redis và stateless token khi Kubernetes thay Pod.
7. Với Spring Session Redis, những vấn đề nào xuất hiện khi Pod v1 và v2 serialize session khác định dạng trong rolling update?
8. Vì sao cache local ở hai Pod không được coi là nguồn giá thanh toán chính xác nếu có thao tác cập nhật đồng thời?
9. Một ứng dụng có `@Scheduled` chạy mỗi phút; từ 1 lên 5 replicas có thể xảy ra gì? Làm sao tránh side effect lặp?
10. Khi DB tạm lỗi, vì sao liveness probe phụ thuộc trực tiếp DB có thể khiến cluster rơi vào restart storm?
11. Client POST đặt hàng timeout sau khi server đã commit. Cần thiết kế gì để retry tới Pod khác không tạo đơn thứ hai?
12. Vì sao `kubectl port-forward service/...` không đủ để chứng minh session được chia sẻ đúng qua tất cả Pod?
13. HPA theo CPU tăng replicas trong khi DB connection count đã gần max. Bạn chọn những metric và hành động nào để giảm tác động?
14. Khi Pod shutdown, ứng dụng cần làm gì với request in-flight, transaction, job/consumer và connection pool?
15. Những phép đo nào chứng minh một đợt scale-out đã cải thiện độ khả dụng thay vì chỉ làm số Pod tăng?

**Kết quả cần đạt:** người học thiết kế Java trên Kubernetes với nhận thức rằng **mỗi Pod là một process có pool và bộ nhớ riêng**. Mở rộng Pod an toàn đòi hỏi tính connection budget ở mức cluster và backend, đặt timeout/concurrency có giới hạn, chuyển session và dữ liệu nghiệp vụ cần chia sẻ ra nguồn bền vững, giữ cache cục bộ như dữ liệu có thể tái tạo, xử lý idempotency khi request bị ngắt, và kiểm chứng graceful startup/shutdown cùng HPA. Kubernetes duy trì số Pod theo trạng thái mong muốn, còn **tính nhất quán dữ liệu và độ tin cậy khi nhiều JVM chạy song song phải được ứng dụng chủ động bảo đảm**.
