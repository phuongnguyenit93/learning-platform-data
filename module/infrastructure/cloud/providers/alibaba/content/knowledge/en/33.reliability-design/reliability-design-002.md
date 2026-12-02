# Thiết kế stateless và tách trạng thái khỏi compute

## 1. Vấn đề: một Pod bị thay thế, dữ liệu nghiệp vụ có còn không?

Trong mô-đun **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud từ tài khoản, RAM, VPC, ECS, OSS, RDS/PolarDB cho tới ACK, container, serverless, tích hợp sự kiện và quan sát hệ thống. Ở chương **Thiết kế độ tin cậy**, một nguyên tắc quan trọng là **không để tính đúng đắn hoặc tính liên tục của nghiệp vụ phụ thuộc vào một process, Pod hay ECS instance cụ thể**.

Giả sử `orders-api` được viết bằng Java/Spring Boot, triển khai thành ba replica trên **Container Service for Kubernetes (ACK)**. Phía trước là **Application Load Balancer (ALB)**; ứng dụng xử lý giỏ hàng, tạo đơn qua **ApsaraDB RDS/PolarDB**, lưu hóa đơn ở **Object Storage Service (OSS)** và phát sự kiện tới **ApsaraMQ**. Khi ACK tự động thay thế một Pod, hoặc HPA tăng từ 3 lên 8 Pod, điều gì xảy ra với phiên đăng nhập, giỏ hàng, file đang tải lên, thông điệp chưa được xác nhận và giao dịch đang xử lý?

Một dịch vụ **stateless** không có nghĩa là *không có dữ liệu*. Nó có nghĩa là **mỗi replica có thể tiếp nhận request hợp lệ mà không cần đọc trạng thái độc quyền nằm trong RAM hoặc filesystem của replica trước đó**. Trạng thái cần bền vững hoặc cần chia sẻ được quản lý bởi hệ thống có hợp đồng về tính nhất quán, khả dụng và vòng đời riêng: database, distributed cache/session store, object storage, message broker hoặc persistent storage thích hợp.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **stateless compute**, trạng thái tạm thời trong request và trạng thái phải sống lâu hơn vòng đời instance.
2. Phân loại **session, cart, order, upload, job progress, event và cache** để chọn nơi lưu trên Alibaba Cloud.
3. Giải thích tại sao **ALB sticky session** chỉ giải quyết định tuyến tạm thời, không thay thế external session store.
4. Dùng **Spring Session + Redis/Tair** để chia sẻ `HttpSession` giữa các replica; hiểu lựa chọn token stateless và các đánh đổi bảo mật.
5. Thiết kế **idempotency, concurrency control, database transaction, transactional outbox và consumer deduplication** khi có retry/failover.
6. Tách file khỏi disk của Pod bằng **OSS** hoặc sử dụng **NAS/PVC** đúng mục đích; quản lý upload chưa hoàn tất.
7. Cấu hình **ACK Deployment, readiness, graceful shutdown, rolling update, HPA** để Pod có thể bị thay thế an toàn.
8. Đánh giá HA, backup/restore, failure domain, SLI/SLO, chi phí và thử các tình huống Pod mất đột ngột.

Ví dụ dùng **Java 17/21, Spring Boot 3.x, ACK, ALB, Tair (Redis OSS-compatible), RDS/PolarDB và OSS**. Các tính năng, billing, network và quota cần xác minh theo region, edition, runtime phiên bản cụ thể; tên tài nguyên, giá trị SLO và số replica trong bài chỉ là ví dụ phục vụ thực hành.

## 2. Stateless đúng nghĩa: state tồn tại ở đâu và sống bao lâu?

Một **instance state** là dữ liệu chỉ có ý nghĩa khi một process tồn tại; một **shared/authoritative state** là dữ liệu mọi replica phải nhìn thấy và/hoặc có trách nhiệm giữ bền vững.

| Loại trạng thái | Ví dụ | Mức bền vững | Vị trí nên lưu | Có được mất khi Pod chết? |
| --- | --- | --- | --- | --- |
| **Request-local** | Biến Java cục bộ, trace span, request validation | Một lần gọi | Stack/heap hiện tại | **Có**, nếu request fail và client retry an toàn. |
| **Reusable cache** | Product catalog snapshot, metadata từ DB | Có thể tái tạo | Local cache hoặc Tair/Redis | Có, nếu cache miss được xử lý và nguồn gốc còn. |
| **User session** | Session ID → trạng thái đăng nhập, CSRF context | Trong thời hạn phiên | Tair/Redis-backed Spring Session, hoặc token có kiểm soát | **Không** nên mất chỉ vì replica chết. |
| **Shopping cart** | Các mặt hàng và số lượng chưa checkout | Theo cam kết nghiệp vụ | RDS/PolarDB là nguồn bền vững; Tair có thể cache hoặc lưu tạm theo yêu cầu | Tùy contract; thường **không** nên mất khi Pod bị thay thế. |
| **Domain transaction** | Order ID, payment status, inventory reservation | Bền vững, có kiểm soát giao dịch | RDS/PolarDB (source of truth) | **Không** sau khi transaction đã commit. |
| **File/object** | Invoice PDF, ảnh sản phẩm, tài liệu đính kèm | Bền vững theo retention | OSS; NAS nếu cần POSIX/shared filesystem | **Không** sau khi upload được xác nhận thành công. |
| **Job/workflow progress** | Job ID, trạng thái ETL/fulfillment | Bền vững qua retry/restart | RDS/PolarDB + ApsaraMQ/queue | **Không**, nếu đã nhận công việc. |
| **Processing lease/lock** | Quyền đang xử lý job, leader election | Ngắn hạn, có expiry/fencing | Queue lease, DB lock hoặc distributed coordinator phù hợp | Có thể mất; phải có recovery, fencing và timeout. |
| **Logs/traces/metrics** | Request logs, exception stack, spans | Theo retention/audit policy | SLS, ARMS, Managed Prometheus | Không chỉ lưu ở local disk. |
| **Secrets/config** | DB credential, RAM role, feature flags | Theo chính sách bảo mật | KMS Secrets Manager, RAM/STS, ConfigMap chứa **non-secret** | Không phụ thuộc disk/ENV cố định của một Pod. |

**Lưu local không hoàn toàn sai.** Buffer trong bộ nhớ, connection pool, L1 cache, temporary file là bình thường nếu mất chúng **không vi phạm hợp đồng nghiệp vụ** và hệ thống có thể tạo lại. Điều cần tránh là trạng thái **duy nhất** của giỏ hàng hoặc đơn đã cam kết chỉ tồn tại trong `static Map`, `HttpSession` mặc định của Tomcat hoặc `/tmp` của một Pod.

### 2.1. Phân biệt ba nghĩa dễ lẫn

- **Stateless service:** request có thể đến bất kỳ replica khỏe mạnh nào. Replica không cần truy cập RAM hoặc local disk của replica xử lý request trước.
- **Stateless protocol/authentication:** client gửi thông tin đủ xác thực mỗi request, chẳng hạn bearer token đã ký. Không đồng nghĩa **toàn bộ ứng dụng** không có business state.
- **Stateful storage/service:** RDS, Tair, OSS, broker... chịu trách nhiệm quản lý dữ liệu. **Tách state khỏi compute không loại bỏ state**; nó chuyển state sang hệ thống có khả năng HA, consistency, retention và backup thích hợp.

Một token JWT ký hợp lệ có thể làm tầng **xác thực request** ít cần session store hơn, nhưng nếu cần vô hiệu hóa phiên ngay, kiểm tra account disabled, xoay khóa hoặc giới hạn thiết bị, vẫn phải có state bổ sung hoặc thời hạn token ngắn. Đừng tuyên bố “dùng JWT là không cần backend state” trong mọi chính sách bảo mật.

### 2.2. Kiểm tra bất biến (invariant) để quyết định

Trước khi đưa một biến vào Redis hay database, hỏi:

1. Nếu Pod chết **ngay sau thao tác**, người dùng có chấp nhận dữ liệu bị mất không?
2. Hai request đồng thời trên **hai replica khác nhau** có cần nhìn cùng giá trị không?
3. Trạng thái cần tồn tại bao lâu: mili-giây, 30 phút, 7 ngày hay 7 năm?
4. Có thao tác cập nhật nguyên tử, optimistic locking hoặc unique constraint không?
5. Có cần backup/restore, audit, retention và encryption không?
6. Chi phí lưu/đọc/tác động khi store không khả dụng là gì?

Nếu câu trả lời liên quan đến **tiền, tồn kho, quyền truy cập hoặc cam kết giao dịch**, thường không phù hợp để Redis cache hoặc in-memory map làm **nguồn sự thật duy nhất**, trừ khi sản phẩm Redis/Tair và cấu hình persistence/consistency đã được thiết kế cụ thể và rủi ro được chấp thuận.

## 3. Kiến trúc tham khảo trên Alibaba Cloud

```mermaid
flowchart TB
    C["Web / mobile / external clients"] --> A["ALB / API Gateway<br/>health-aware routing"]
    A --> S["ACK Service / Ingress"]
    S --> P1["orders-api Pod A<br/>stateless compute"]
    S --> P2["orders-api Pod B<br/>stateless compute"]
    S --> P3["orders-api Pod C<br/>stateless compute"]
    P1 --> T["Tair Redis-compatible<br/>session / cache / short TTL"]
    P2 --> T
    P3 --> T
    P1 --> R["RDS / PolarDB<br/>orders, carts, outbox"]
    P2 --> R
    P3 --> R
    P1 --> O["OSS private bucket<br/>documents / images"]
    P2 --> O
    P3 --> O
    P1 --> Q["ApsaraMQ<br/>durable async delivery"]
    P2 --> Q
    P3 --> Q
    Q --> W["worker replicas<br/>idempotent consumers"]
    W --> R
    P1 -. "telemetry" .-> L["ARMS / Prometheus / SLS"]
    P2 -. "telemetry" .-> L
    P3 -. "telemetry" .-> L
    W -. "telemetry" .-> L
```

Trong kiến trúc này:

- **ALB** phân phối request đến một Pod khỏe mạnh; session data không buộc request trở lại Pod cũ.
- **ACK Deployment** có thể scale, restart hoặc dời Pod giữa node/zone mà không mất đơn hàng hay session được chia sẻ.
- **Tair** phù hợp cho session/cache có thời hạn, nhưng vẫn có failure modes, eviction, timeouts và failover; lựa chọn HA phù hợp.
- **RDS/PolarDB** là nguồn giao dịch bền vững với atomicity/isolation theo cấu hình database; mỗi replica có pool riêng nên cần sizing tổng số connection.
- **OSS** giữ object bền vững, có API theo key chứ không phải ổ đĩa gắn với một container.
- **ApsaraMQ** tách công việc bất đồng bộ khỏi request và hỗ trợ retry; consumer phải xử lý duplicate an toàn.
- **SLS/ARMS/Prometheus** tập trung telemetry để mất Pod không làm mất toàn bộ chứng cứ cần điều tra.

Một **stateless API tier** vẫn có thể phụ thuộc một Tair instance hoặc một RDS cluster: đây là **new shared dependency**. Thiết kế HA/backup, connection/retry/backpressure của các state stores là phần bắt buộc của độ tin cậy, không được bỏ qua vì Pod đã stateless.

## 4. Sticky session: giải pháp chuyển tiếp, không phải lớp lưu state

**ALB session persistence** (sticky session) chuyển những request từ cùng client về cùng backend theo cookie, thay vì để bộ cân bằng tải chọn tự do. Tài liệu ALB hiện hành có lựa chọn **insert cookie** hoặc **rewrite cookie**, với các giới hạn theo edition/server group. Đây là một cách giảm thay đổi cho ứng dụng legacy đang giữ `HttpSession` trong bộ nhớ Pod, nhưng **không bảo vệ state khi Pod chết, bị drain hoặc scale-in**.

### 4.1. Điều gì xảy ra khi dùng sticky session?

```mermaid
sequenceDiagram
    participant U as Browser
    participant A as ALB sticky routing
    participant P1 as Pod A (local session)
    participant P2 as Pod B (local session)
    U->>A: Login + cookie
    A->>P1: Route session to Pod A
    P1-->>U: Logged in
    Note over P1: Pod A terminated / replaced
    U->>A: Next request with cookie
    A->>P2: Route to healthy Pod B
    P2-->>U: Local HttpSession missing
    Note over U,P2: User appears logged out / cart disappears
```

| Cơ chế | Khi Pod A còn khỏe | Khi Pod A mất | Khi scale-out |
| --- | --- | --- | --- |
| Tomcat local `HttpSession` + ALB sticky | Có vẻ ổn | Session có thể mất hoặc cần login lại | Client cũ vẫn dồn vào Pod A, tải lệch. |
| Shared session store qua Tair | Mọi Pod đọc cùng session | Pod B tiếp tục đọc session (nếu Tair còn sẵn sàng) | Pod mới xử lý request của client cũ. |
| Bearer token ngắn hạn đã ký | Các Pod verify bằng cùng trust keys | Pod B verify được token | Dễ chia tải; vẫn phải xử lý revoke/refresh/authorization. |

**Sticky không phải luôn vô dụng.** Nó có thể hữu ích như tối ưu routing/cache locality hoặc bước chuyển tiếp cho ứng dụng legacy, kể cả các kết nối nâng cấp lâu dài. Tuy nhiên **không dùng sticky làm cơ chế bảo đảm correctness**, và phải test hậu quả khi backend bị thay thế. Theo tài liệu ALB cập nhật 2026, tính năng session persistence **không hỗ trợ trên ALB Extensible Edition**, và có những điều kiện khác cho server group/zone; cần kiểm tra edition thực tế thay vì mặc định có sẵn. [ALB Session Persistence](https://www.alibabacloud.com/help/en/slb/application-load-balancer/configure-session-persistence-1).

### 4.2. Bài test để phát hiện phụ thuộc sticky

1. Có hai Pod A/B chạy cùng version với các trace IDs khác nhau.
2. Client đăng nhập hoặc thêm giỏ hàng rồi giữ session cookie.
3. Tắt session persistence tại ALB **trong môi trường test**, gửi luân phiên request tới cả A/B.
4. Nếu bị logout, mất cart hoặc trả dữ liệu khác nhau, service có **replica-local state**.
5. Kill/drain Pod vừa phục vụ client để kiểm chứng khả năng tiếp tục ở replica còn lại.

Đừng test bằng cách tắt sticky trên production khi chưa có change plan; hành động này có thể gây logout diện rộng.

## 5. Chọn kho lưu trữ cho từng loại state

| Công nghệ | Dữ liệu phù hợp | Consistency/availability cần xét | Không nên lạm dụng |
| --- | --- | --- | --- |
| **Tair (Redis OSS-compatible)** | Shared session, TTL cache, counter/rate limiting tạm thời, ephemeral coordination có điều kiện | HA master-replica, failover/reconnect, TTL/eviction, Redis transaction/atomic commands | Nguồn sự thật duy nhất cho đơn hàng thanh toán nếu không có thiết kế durability đã được chứng minh. |
| **RDS / PolarDB** | Orders, payments, inventory reservation, user profile, persistent cart, outbox/idempotency records | ACID transactions, constraints, locks/replication/failover, backup/PITR | Lưu session hàng chục MB hoặc binary files lớn không cần thiết. |
| **OSS** | Image, invoice PDF, uploads, reports, model artifacts | Atomic object operations, strong read-after-write sau PUT thành công, versioning/retention | Thay database giao dịch nhiều record; update một phần bytes như shared POSIX file. |
| **File Storage NAS/PVC** | Legacy app cần shared POSIX filesystem, file locks, thư mục được dùng từ nhiều Pod | RWX support theo storage class/CSI, NFS semantics và coordination | Mọi state chỉ vì muốn giữ đường dẫn `/data`; chia sẻ file không tự giải quyết transaction race. |
| **ApsaraMQ** | Work queued, integration events, deferred processing | At-least-once delivery, consumer retries/DLQ, ordering theo mode, duplicate handling | Coi message broker là database truy vấn trạng thái đơn hàng. |
| **Local memory/EmptyDir** | Buffer, temporary extracted files, cache có thể tái tạo, scratch | Mất khi Pod bị xóa (EmptyDir); memory còn có thể mất khi container restart | Session/carts/orders đã cam kết hoặc upload đã trả success. |
| **KMS + RAM/STS** | Secret và workload identity | Secret rotation/refresh, permissions và audit | Lưu plaintext bí mật trong image/env của mọi replica. |

### 5.1. Tair/Redis không có nghĩa “không bao giờ mất dữ liệu”

Tair có loại **high availability** dùng master và replica, cũng có loại/triển khai khác như standalone. **Failover có độ trễ, có thể ngắt connection, làm client phải retry hoặc phát sinh timeout**. Replication có thể bất đồng bộ tùy edition nên cần xem RPO và persistence thực tế. TTL, `maxmemory`/eviction, expiring keys và thao tác xóa nhầm đều có thể làm mất session/cache.

Theo tài liệu Tair, nên kết nối qua **instance endpoint** (DNS) thay vì pin VIP/IP, vì VIP có thể thay đổi khi maintenance hoặc resize. [Tair endpoints](https://www.alibabacloud.com/help/en/redis/user-guide/view-endpoints), [Tair high availability](https://www.alibabacloud.com/help/en/redis/product-overview/standard-master-replica-instances).

Không mặc định cache hit là dữ liệu đúng: với product price, cart hoặc inventory phải xác định **source of truth, TTL, invalidation và versioning**. Cấu hình cache-aside cũng cần xét thundering herd, stale data và transaction commit.

### 5.2. RDS/PolarDB vẫn có giới hạn công suất

Mỗi Pod có connection pool `maximumPoolSize` riêng. Nếu HPA tăng 4 → 20 Pod với Hikari `maximumPoolSize=20`, số connection tiềm năng của **API tier** tăng từ 80 lên **400**, chưa tính workers và admin tasks. RDS không tự tăng connection limit chỉ vì ACK scale nhanh. Cần sizing pool, backpressure, HPA max, DB connection limits và timeout.

Với RDS High-availability Edition, primary/secondary hỗ trợ failover nhưng client vẫn có thể gặp **ngắt kết nối tạm**, transaction phải retry có kiểm soát, và HA edition không đồng nhất với read scaling. Theo tài liệu chính thức, RDS HA secondary chủ yếu là **standby** chứ không tự trở thành read replica cho client. Xem [RDS High-availability Edition](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/rds-high-availability-edition).

## 6. Spring Boot: chuyển `HttpSession` sang Tair/Redis

Khi ứng dụng dùng servlet `HttpSession`, mặc định phiên có thể nằm trong memory của servlet container. **Spring Session** thay lớp lưu này bằng repository Redis: sau khi một Pod tạo session, Pod khác có thể đọc cùng session từ Tair (Redis OSS-compatible) nếu dùng cùng namespace, serialization và credential.

### 6.1. Dependency Maven với Spring Boot BOM

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-session-data-redis</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
</dependencies>
```

Trong Spring Boot 3.x, starter Spring Session Redis và auto-configuration thay `HttpSession` bằng Redis-backed repository. **Không** cần đồng thời thêm `@EnableRedisHttpSession` nếu dùng auto-configuration mặc định; việc thêm annotation có thể thay cách cấu hình và cần kiểm tra. [Spring Boot: Spring Session](https://docs.spring.io/spring-boot/reference/web/spring-session.html).

### 6.2. `application.yml`: secret giữ bên ngoài artifact

```yaml
spring:
  application:
    name: orders-api
  data:
    redis:
      host: ${TAIR_HOST}
      port: 6379
      username: ${TAIR_USERNAME:default}
      password: ${TAIR_PASSWORD}
      timeout: 2s
      ssl:
        enabled: true
  session:
    timeout: 30m
    data:
      redis:
        namespace: orders:session:prod
        flush-mode: on_save

server:
  servlet:
    session:
      cookie:
        name: ORDERS_SESSION
        http-only: true
        secure: true
        same-site: lax
        path: /
```

**Đây là cấu hình ví dụ:** dùng endpoint Tair thật từ console, xác minh port/username/TLS theo instance/proxy/edition. `TAIR_PASSWORD` ở đây là runtime env placeholder để minh họa wiring, **không** khuyến nghị lưu plaintext trong ConfigMap/manifest hoặc CI logs; production nên dùng **KMS Secrets Manager + RAM role/ACK RRSA** qua cơ chế inject/reload được phê duyệt. `server.servlet.session.cookie.secure=true` yêu cầu HTTPS từ phía client; ALB có thể terminate TLS nên cần cấu hình và tin cậy forwarded headers/proxy chain phù hợp.

Nếu instance Tair không hỗ trợ TLS tại endpoint đang dùng hoặc thông số SSL khác theo phiên bản driver, cần thay kết nối được phê duyệt trong private VPC, **không** tắt kiểm tra TLS mà vẫn gửi dữ liệu nhạy cảm qua public network.

Spring Session Redis có thể dùng mặc định **Java serialization** cho attributes; điều này gây vấn đề khi nâng version class hoặc triển khai canary hai versions đồng thời. Hạn chế session attrs thành **ID/primitive/DTO có version**, hoặc cấu hình JSON serializer tương thích có allowlist types và thử deserialize cẩn thận. Không cất toàn bộ JPA entity, object graph lớn, security secrets hay file nhị phân trong session.

### 6.3. Controller demo: cùng phiên đi qua nhiều Pod

```java
import jakarta.servlet.http.HttpSession;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import java.util.Map;

@RestController
public class SessionDemoController {

    @PostMapping("/demo/cart")
    public ResponseEntity<Void> rememberCart(
            @RequestParam String cartId,
            HttpSession session) {
        // Chỉ lưu ID, dữ liệu cart bền vững nên ở RDS/PolarDB.
        session.setAttribute("cartId", cartId);
        return ResponseEntity.noContent().build();
    }

    @GetMapping("/demo/cart")
    public Map<String, String> currentCart(HttpSession session) {
        Object value = session.getAttribute("cartId");
        return Map.of(
                "cartId", value == null ? "" : value.toString()
        );
    }
}
```

**Demo chỉ minh họa session behavior**, không có authentication/authorization, không được đưa public trực tiếp. Trong ứng dụng thật, `cartId` phải được kiểm tra **thuộc user đang đăng nhập** trong database trước khi đọc/chỉnh cart. Nếu chỉ tin vào `cartId` trong cookie/session mà không kiểm tra ownership, có thể tạo IDOR.

Một kiểm thử thủ công ở staging, với endpoint HTTPS và cookie jar:

```bash
curl --fail-with-body -c cookies.txt -b cookies.txt \
  -X POST "https://staging.example.invalid/demo/cart?cartId=test-123"
curl --fail-with-body -c cookies.txt -b cookies.txt \
  "https://staging.example.invalid/demo/cart"
```

Đặt endpoint staging có **chứng chỉ TLS hợp lệ** trước khi thử; không dùng `curl -k` để bỏ qua kiểm tra certificate. File `cookies.txt` có session cookie nhạy cảm; tránh commit/upload file, dùng thư mục tạm và xóa sau test. Tùy cookie policy, HTTP client và SameSite/Secure, endpoint cần HTTPS và forwarded header chính xác.

Kết quả mong đợi: request sau đọc lại `cartId=test-123` **dù backend Pod đã đổi**. Một bài test đầy đủ phải xác định Pod đã thay đổi thật (qua traces/service metadata) chứ không chỉ gọi hai lần vào cùng Pod. **Tắt sticky session** ở ALB test để tránh che lỗi, và thử xóa một Pod sau khi POST để xác minh session nằm trong Tair.

### 6.4. Session auth và cookie security

- Cookie session ID là bearer credential; dùng `HttpOnly`, `Secure`, `SameSite` phù hợp, TLS, CSRF protection với cookie-based auth, rotate session ID sau đăng nhập.
- Không đặt password, access token của hệ thống khác, dữ liệu nhạy cảm không cần thiết trong session attrs.
- Dùng TTL vừa đủ và chính sách **logout/invalidate**; khi account disabled/role đổi, cần cơ chế thu hồi quyền được áp dụng ở tất cả replicas.
- Một Tair outage có thể ảnh hưởng toàn bộ session-based login. Chọn hành vi **fail closed** cho thao tác nhạy cảm; không tự fallback sang anonymous hoặc local session mà làm quyền không nhất quán.
- Nếu dùng JWT, cân nhắc token ngắn hạn, refresh token server-side hoặc revocation lists; JWT không tự vô hiệu khi user logout nếu verifier không kiểm tra trạng thái tương ứng.

## 7. Tách domain state: order, cart, idempotency và giao dịch

Session store hỗ trợ liên tục phiên, **không thay thế database nghiệp vụ**. Với đơn hàng, giá trị đúng sau khi tạo đơn phải tồn tại sau khi API Pod chết, database instance failover hoặc worker restart.

### 7.1. Nguyên tắc source of truth

- `orders`, `order_items`, `inventory_reservations` nằm trong RDS/PolarDB, có transactions và constraints.
- `cart` có thể ở RDS để không mất qua TTL/eviction; Tair lưu snapshot cache có version/TTL nếu throughput yêu cầu.
- `idempotency_keys` gắn user/operation/request fingerprint/status/result để xử lý retry mà không tạo hai đơn.
- `outbox_events` nằm cùng database với thay đổi đơn, giúp thu hồi publish MQ bị gián đoạn.
- `session` lưu ID và trạng thái web ngắn hạn trong Tair, không thành nơi lưu giao dịch.

### 7.2. Retry là chắc chắn xảy ra, nên thao tác phải idempotent

Giả sử client gửi `POST /api/orders`, API commit đơn vào RDS nhưng response bị mất do ALB timeout. Client retry đến **Pod khác**. Nếu service chỉ dùng in-memory `processedRequests` trên Pod A, Pod B không biết request đã xử lý và có thể tạo **hai đơn/trừ tiền hai lần**.

Giải pháp: client cung cấp **Idempotency-Key** trong phạm vi nghiệp vụ, server lưu trong database với **unique constraint** theo tenant/user và operation. Những request cùng key và cùng nội dung trả **cùng kết quả** hoặc trạng thái phù hợp; cùng key nhưng payload khác phải bị từ chối.

```sql
CREATE TABLE order_requests (
    tenant_id        VARCHAR(64) NOT NULL,
    idempotency_key  VARCHAR(128) NOT NULL,
    request_hash     CHAR(64) NOT NULL,
    status           VARCHAR(20) NOT NULL,
    order_id         BIGINT NULL,
    created_at       TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, idempotency_key)
);

CREATE TABLE orders (
    id             BIGINT PRIMARY KEY,
    tenant_id      VARCHAR(64) NOT NULL,
    user_id        VARCHAR(64) NOT NULL,
    status         VARCHAR(32) NOT NULL,
    total_cents    BIGINT NOT NULL,
    version        BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE outbox_events (
    event_id       VARCHAR(64) PRIMARY KEY,
    aggregate_id   BIGINT NOT NULL,
    event_type     VARCHAR(64) NOT NULL,
    payload_json   TEXT NOT NULL,
    published_at   TIMESTAMP NULL,
    created_at     TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Đây là schema **minh họa MySQL-compatible**, cần migration tool, index, payload validation, timestamp precision, partition/retention và primary-key generation thực. `request_hash` không được chứa secrets hay PII; hash phải được tính trên canonical request representation và ngữ cảnh đúng để tránh false matches.

**Một unique constraint không tự hoàn thành toàn bộ idempotency protocol**. Cần transaction xử lý đồng thời:

1. Claim key **một lần** bằng insert có unique constraint; hai Pods cùng insert → một thắng, một nhận duplicate-key.
2. Trong cùng transaction, xác nhận idempotency record, ghi order và outbox; đảm bảo không commit order mà thiếu record kết quả.
3. Request duplicate phải lấy trạng thái/kết quả đã commit; nếu bản gốc còn chạy thì trả `409/202` hoặc chờ có deadline, không tự thực hiện business side effect lần thứ hai.
4. Cùng key nhưng khác `request_hash` phải trả lỗi hợp đồng; không coi là retry tương đương.
5. Có retention policy; xóa idempotency record quá sớm có thể cho phép request cũ tạo thêm order.

Không trả idempotent response dựa trên Redis cache **duy nhất** khi Redis có thể evict keys giữa hai request. Cache có thể giúp lookup nhanh, nhưng database constraint là lớp bảo vệ cuối cho giao dịch tài chính.

### 7.3. Concurrency: lock local chỉ khóa một Pod

Một đoạn `synchronized` trong Java hoặc `ReentrantLock` chỉ đồng bộ threads **trong cùng JVM**. Hai Pods có hai JVM, nên cùng lúc có thể cập nhật một tồn kho hoặc cùng gọi payment provider.

Các lựa chọn:

| Mục đích | Kỹ thuật phù hợp | Lưu ý |
| --- | --- | --- |
| Cập nhật record không bị lost update | SQL transaction + `SELECT ... FOR UPDATE` hoặc optimistic locking/`@Version` | Chọn isolation và retry deadlock/optimistic conflict an toàn. |
| Đảm bảo không tạo bản ghi trùng | Unique index/constraint + transaction | App lock không thay unique index. |
| Chỉ một worker nhận một job | MQ consumer protocol/lease và idempotent handler | Ack sau side effect đã commit, retry/visibility timeout hợp lý. |
| Tác vụ batch leader | Lease có TTL và **fencing token** hoặc DB coordination | Distributed lock có thể hết hạn khi worker vẫn chạy; fencing chống stale holder. |
| Đếm rate limit | Redis atomic counter/Lua phù hợp hoặc dịch vụ rate limiter | TTL, clock skew, shard/tenant, consistency và outage policy. |

**Không** dùng distributed lock như giải pháp mặc định cho mọi thao tác: network partition, GC pause và lease expiry có thể khiến hai holders cùng tin mình đang giữ lock. Với dữ liệu giao dịch, DB constraints/version checks giúp kiểm tra correctness rõ ràng hơn.

## 8. Transactional outbox: tránh dual write giữa database và MQ

Ví dụ một request phải **tạo order ở RDS** và **phát sự kiện OrderCreated tới ApsaraMQ**. Nếu thực hiện:

```text
save(order) to RDS
publish(OrderCreated) to ApsaraMQ
```

thì có một khoảng lỗi giữa hai tác vụ: DB commit rồi Pod chết trước publish → order không có event. Nếu publish trước commit rồi DB rollback → consumer nhận event của order không tồn tại. Hai hệ thống **không** nằm chung một transaction RDS mặc định.

### 8.1. Ghi order + outbox atomically

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Any orders-api Pod
    participant D as RDS/PolarDB
    participant P as Outbox publisher
    participant Q as ApsaraMQ
    participant W as Worker
    C->>A: POST /orders with Idempotency-Key
    A->>D: BEGIN
    A->>D: INSERT order + outbox event + idempotency result
    A->>D: COMMIT
    A-->>C: orderId / accepted result
    P->>D: Poll unpublished outbox rows
    D-->>P: event IDs and payloads
    P->>Q: Publish OrderCreated
    Q-->>P: ACK
    P->>D: Mark published
    Q->>W: Deliver event (may repeat)
    W->>D: Idempotently apply fulfillment
    W-->>Q: ACK after commit
```

Nếu Pod chết sau DB commit, outbox record vẫn tồn tại; publisher có thể xử lý sau. Nếu publisher gửi xong nhưng chết trước khi đánh dấu `published`, có thể **gửi lại**, nên consumer vẫn phải idempotent.

### 8.2. Mẫu Java service với transaction local

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderApplicationService {
    private final OrderRepository orders;
    private final OutboxRepository outbox;

    public OrderApplicationService(
            OrderRepository orders, OutboxRepository outbox) {
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public long createOrder(CreateOrderCommand command) {
        // Idempotency key claim/lookup phải nằm trong cùng DB transaction
        // và có UNIQUE constraint như phần 7.2.
        Order order = orders.save(Order.from(command));
        outbox.save(OutboxEvent.orderCreated(order));
        // Không publish tới MQ trực tiếp bên trong transaction này.
        return order.getId();
    }
}
```

Các kiểu `OrderRepository`, `OutboxRepository`, `CreateOrderCommand`, `Order`, `OutboxEvent` là **domain interfaces/classes giả định**. Đây là **khung kiến trúc**, không phải code chạy nguyên vẹn. Khi triển khai phải bổ sung xử lý idempotency tranh chấp, transaction isolation, event schema/version, outbox batch claiming, retries, DLQ, dedupe và cleanup.

Alibaba Cloud **ApsaraMQ for RocketMQ** có semantics **at-least-once**, nghĩa là message có thể được phát lại khi ACK thất lạc hoặc consumer restart. Không hứa “exactly once” chỉ vì có broker; **hiệu quả exactly-once ở business level** phải được thiết kế bằng idempotency, transaction và constraints. [ApsaraMQ duplicate delivery](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-4-x-series/getting-started/can-apsaramq-for-rocketmq-ensure-that-no-duplicate-messages-are-sent-to-consumers).

## 9. File và upload: chuyển khỏi `/tmp` sang OSS hoặc shared storage

Một anti-pattern thường gặp là API nhận file, lưu vào `/tmp/uploads` của Pod, trả về `201 Created` và chỉ lưu đường dẫn local trong RDS. Khi Pod bị reschedule sang node khác, file không tồn tại nữa; dù request tạo object đã thành công, người dùng không thể tải về.

### 9.1. Chọn OSS, NAS hay ephemeral disk

| Nhu cầu | Lựa chọn | Vì sao |
| --- | --- | --- |
| Lưu hóa đơn PDF, ảnh sản phẩm, attachment đã hoàn tất | **OSS private bucket** | Object bền vững theo key/retention, độc lập compute; API upload/download phù hợp. |
| Cần POSIX directories, file locking hay shared workspace legacy | **File Storage NAS**, dùng CSI/PVC phù hợp trên ACK | Các Pods có thể mount cùng filesystem, nhưng phải xử lý concurrent writes và permission. |
| Tạm giải nén ảnh, chuyển đổi PDF, mã hóa chunk | `emptyDir` hoặc local temporary disk | Có thể tái tạo; xóa khi Pod bị xóa, giới hạn dung lượng/quota. |
| File lớn upload từ browser | OSS **presigned PUT URL**, form upload policy hoặc multipart upload | Browser upload trực tiếp mà không cần giữ payload dài trong Java Pod. |
| Metadata và trạng thái file | **RDS/PolarDB** | Lưu object key, owner, checksum, trạng thái upload, kích cỡ và link với đơn hàng. |

Tài liệu OSS xác nhận các thao tác object có **atomicity** và **strong consistency**: sau khi OSS trả PUT thành công, object có thể được đọc ngay. Tuy nhiên, **OSS PUT và RDS INSERT không tự tạo thành một transaction phân tán duy nhất**. Nếu RDS commit nhưng OSS upload chưa thành công hoặc ngược lại, cần state machine và reconciliation. [OSS consistency](https://www.alibabacloud.com/help/en/oss/terms-2).

### 9.2. Luồng upload trực tiếp từ client

```mermaid
sequenceDiagram
    participant U as Browser
    participant A as Any Java API Pod
    participant D as RDS
    participant O as OSS private bucket
    U->>A: Request upload slot (name,size,type)
    A->>D: Create PENDING upload (owner, generated object key)
    A-->>U: Short-lived presigned PUT URL + uploadId
    U->>O: PUT object directly with signed constraints
    O-->>U: Success / object ETag
    U->>A: Complete uploadId
    A->>O: HEAD object and validate size/checksum/ownership
    A->>D: Mark COMPLETED with object key
    A-->>U: File available
```

Những điểm cần chú ý:

1. **Backend tạo object key không đoán được** và gắn với tenant/user/record. Không tin nguyên `filename` từ client để tạo OSS key.
2. Presigned URL có **TTL ngắn**, method/path/policy và quyền hạn tối thiểu; tránh để URL có chữ ký trong logs, browser analytics hoặc thông báo công khai.
3. URL dạng PUT có thể **được dùng lại trong thời gian hiệu lực** và có thể overwrite nếu không có điều kiện chống ghi đè; dùng unique keys, kiểm soát `x-oss-forbid-overwrite` nếu phù hợp và xác minh yêu cầu ký.
4. Sau upload, dùng `HEAD`/metadata/checksum để xác thực object thật sự tồn tại và phù hợp với **upload record thuộc user**. Không cho client chỉ truyền một object key bất kỳ rồi claim đã upload.
5. Có cleanup cho trạng thái `PENDING` quá hạn và **incomplete multipart uploads**; object orphan sau DB rollback cần reconciliation.
6. Bucket để private, bảo vệ bằng RAM roles/STS, OSS bucket policy, TLS, SSE/KMS phù hợp; không nhúng AccessKey dài hạn vào frontend.

Khi thiết kế callback, kiểm tra tải concurrency và upload size; một request upload 4 GB không nên giữ kết nối JVM/ALB hàng chục phút nếu OSS direct upload có thể xử lý. Với multipart, theo dõi upload ID, part numbers, complete/abort và retry có checksum. [OSS presigned upload](https://www.alibabacloud.com/help/en/oss/user-guide/upload-files-using-presigned-urls).

### 9.3. Vì sao NAS không tự làm ứng dụng stateless?

NAS cho phép nhiều Pods cùng đọc/ghi thư mục, nhưng **share filesystem không tương đương share transaction/lock semantics của RDS**. Nếu hai Pods cùng append vào một JSON file chứa cart, dữ liệu có thể bị race hoặc corruption nếu không có locking/atomic operations đúng. NAS thích hợp cho workload cần filesystem, nhưng **business state cần transaction** thì RDS/PolarDB thường rõ ràng hơn.

Với ACK, chọn StorageClass/CSI phù hợp và access mode `ReadWriteMany` khi cần; kiểm tra edition/zone/VPC/mount targets và thực tế NFS behavior. Một số storage types chỉ hỗ trợ `ReadWriteOnce` cho một node, không thể coi mọi PVC đều mount trên mọi Pod. [ACK NAS volume overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/nas-volume-overview-2/).

## 10. ACK Deployment: Pods thay thế được mà không làm rơi request

Alibaba Cloud ACK mô tả **Deployment** là workload Kubernetes phổ biến cho ứng dụng **stateless**; nó duy trì số replica mong muốn và thay Pods khi cần. **Stateless compute** giúp Deployment hoạt động hiệu quả, nhưng để đạt availability cao còn cần probes, placement, graceful shutdown, quota và store HA. [ACK stateless Deployment](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/create-a-stateless-application-by-using-a-deployment).

### 10.1. Deployment minh họa

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: orders
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      terminationGracePeriodSeconds: 45
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: orders-api
      containers:
        - name: orders-api
          image: registry.example.invalid/team/orders-api@sha256:<approved-digest>
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: "500m"
              memory: "512Mi"
            limits:
              cpu: "2"
              memory: "1Gi"
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            periodSeconds: 5
            failureThreshold: 24
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            periodSeconds: 10
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 5
          lifecycle:
            preStop:
              exec:
                command: ["/bin/sh", "-c", "sleep 10"]
```

Đây là **template**, không thể áp nguyên vẹn: thay image digest, namespace, ServiceAccount, KMS secret integration, probe paths/ports, requests/limits và storage. `registry.example.invalid` là placeholder. `preStop` yêu cầu image có `/bin/sh` và `sleep`; với distroless image có thể không có shell, nên dùng cơ chế drain từ ứng dụng/sidecar hoặc hook khác được hỗ trợ.

`topologySpreadConstraints` với `ScheduleAnyway` chỉ **ưu tiên** phân bố giữa zones, không bảo đảm mỗi zone có một Pod. Cần kiểm tra node pool đặt trong nhiều zones, topology keys thật, capacity/quota, PDB và scheduling events. Một cluster chỉ có nodes trong một zone vẫn có failure domain một zone dù Deployment có 3 replica.

### 10.2. Spring Boot graceful shutdown

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s

management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
```

Ý nghĩa:

- **Startup probe** cho process đủ thời gian khởi động (JVM class loading, readiness setup) trước khi liveness probe bắt đầu xử lý.
- **Liveness** trả lời process có cần restart không; không nên đánh fail toàn bộ Pod chỉ vì Tair/RDS chập chờn, kẻo tạo **restart storm**.
- **Readiness** xác định Pod đã sẵn sàng nhận request; nếu phải kiểm tra dependency, dùng logic có timeout và tránh mọi Pod đồng loạt NotReady gây outage toàn bộ.
- **Termination grace** cho in-flight requests hoàn tất, đóng connections/cancel công việc an toàn trước khi SIGKILL.
- **preStop sleep** trong ví dụ cho endpoint propagation/drain một khoảng ngắn nhưng **không bảo đảm zero downtime**; phải đo thực với ALB target deregistration và ACK readiness gates.

Tài liệu ACK cập nhật tháng 11/2026 hướng dẫn dùng **readiness probes, readinessGates, preStop và SLB connection draining** để giảm gián đoạn khi rollout. Đây là quá trình có nhiều bước bất đồng bộ; giữ `maxUnavailable: 0` **không tự bảo đảm** request đang chạy không bị hủy nếu grace period quá ngắn. [ACK zero-downtime rolling updates](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/achieve-zero-downtime-rolling-deployments).

### 10.3. Một request dở dang khi Pod chết

Ngay cả graceful shutdown tốt, Pod vẫn có thể chết do node failure, OOM hoặc mất điện. Vì vậy:

- Với **GET** idempotent, client có thể retry theo deadline, rate limit và circuit breaker.
- Với **POST có side effect**, client gửi `Idempotency-Key` và server có dedupe DB.
- Nếu DB transaction **chưa commit**, rollback; nếu đã commit nhưng response mất, retry phải trả kết quả của giao dịch trước.
- Nếu event đang xử lý, broker có thể redeliver; worker phải idempotent và xác nhận sau khi side effect commit.
- Nếu đang upload file, OSS multipart/checkpoint/abort và upload state cho phép resume/cleanup.

Không thể dựa hoàn toàn vào `SIGTERM` để cứu một process bị kill bất ngờ: **idempotency và persistence** là thứ tạo độ tin cậy khi graceful path không hoạt động.

### 10.4. PodDisruptionBudget và zone placement

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-api
  namespace: orders
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: orders-api
```

Với 3 replica, PDB minAvailable 2 giúp **giới hạn voluntary disruptions** (ví dụ node drain qua Eviction API), nhưng **không ngăn** node hỏng đột ngột, OOMKilled, pod liveness restart hoặc mọi loại thay đổi Deployment. Cần đủ node capacity để scheduler đặt Pod còn lại và **kiểm thử zone outage**, không hứa PDB chặn mọi sự cố.

### 10.5. Một số lệnh xác minh từ ACK test

```bash
kubectl -n orders get deploy orders-api -o wide
kubectl -n orders get pods -l app=orders-api -o wide
kubectl -n orders get pdb
kubectl -n orders rollout status deployment/orders-api --timeout=5m
kubectl -n orders get events --sort-by=.lastTimestamp

# Xem image digest thực tế, không chỉ tag trong Deployment.
kubectl -n orders get pods -l app=orders-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.status.containerStatuses[*].imageID}{"\n"}{end}'
```

Các lệnh trên là **read-only**, chỉ dùng sau khi xác minh kubeconfig đúng cluster/namespace. Nếu Pod bị thay thế, kiểm tra session/cart/order ở tầng nghiệp vụ, không chỉ nhìn `Ready=3/3`. Không dùng `kubectl delete pod` trên production để thử nếu chưa có change approval.

## 11. Horizontal scaling: compute tăng mà state không bị chia mảnh

Khi traffic tăng, HPA có thể tăng Pod count. Nếu mỗi Pod giữ một giỏ hàng độc quyền trong local memory thì **thêm Pod tạo thêm vùng state rời rạc**, có thể làm user trải nghiệm lỗi hơn thay vì cải thiện. Khi state đã được externalize, HPA chủ yếu tăng **compute capacity**; nhưng state stores trở thành nơi nhận nhiều connection và throughput hơn.

### 11.1. HPA ví dụ

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: orders-api
  namespace: orders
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
  behavior:
    scaleDown:
      stabilizationWindowSeconds: 300
```

YAML trên yêu cầu Pod có CPU `requests` và metrics-server/monitoring tương ứng. CPU utilization không đủ để dự báo saturation do RDS/Redis/MQ: theo dõi **RED/USE** và queue age, pending Hikari, `Tair used_memory`, network RTT/timeout, Redis evictions và DB connection count.

### 11.2. Tính hạn mức dependency trước khi tăng replicas

Ví dụ:

```text
replicas tối đa = 12
Hikari maximumPoolSize mỗi Pod = 15
Worker pool kết nối RDS = 30
Các hệ thống khác và headroom = 40

Connections tiềm năng = 12 × 15 + 30 + 40 = 250
```

Nếu RDS instance chỉ cho phép thấp hơn 250 connections thì **HPA max=12 có thể gây outage database** ngay cả khi Java Pod CPU vẫn thấp. Cần đo RDS max_connections thật, connection leaks, query duration và authentication/DB failover behavior. Các thông số chỉ minh họa, không phải quotas của Alibaba Cloud.

Với Tair, mỗi Pod cũng mở connection pool, có thể tạo hotspot keys, network saturation hoặc memory pressure; nếu dùng **sticky session**, tải client cũ bị lệch về Pod đã quen, làm lợi ích scale-out giảm. Scale cả **state tier**/sharding hoặc tối ưu data access khi yêu cầu, thay vì chỉ tăng compute.

### 11.3. Tính số replicas sơ bộ

Nếu load test cho thấy một Pod đạt **35 QPS ở p95 mong muốn**, và nhóm chỉ muốn vận hành ở **70% công suất đo được**:

```text
QPS an toàn một Pod = 35 × 0,70 = 24,5 QPS
Peak = 140 QPS
Replicas tối thiểu lý thuyết = ceil(140 / 24,5) = 6
```

Đây là ước lượng ban đầu, **chưa bao gồm** uneven load, zone outage, retry storms, cluster/node quota, CPU throttling, startup latency hoặc DB saturation. Đặt min/max replicas sau khi **load test toàn bộ dependency path** và kiểm tra SLO ở burst, không chỉ test một service trả static JSON.

## 12. Sự cố của shared state: HA không có nghĩa zero downtime

Khi state chuyển khỏi Pod, độ tin cậy phụ thuộc vào Tair, database, OSS và broker. Phải chấp nhận một sự thật: **có thể scale API vô hạn về mặt logic nhưng nếu Redis/RDS down, những request cần state có thể thất bại**. Mục tiêu là giảm blast radius, có fallback hợp lý, xác định RPO/RTO và không làm hỏng dữ liệu.

| Kịch bản | Ứng dụng stateless nên làm gì? | Điều không nên làm |
| --- | --- | --- |
| Một API Pod OOMKilled | Chuyển request mới sang Pod khỏe, retry có key nếu cần | Tin rằng Pod mất thì cart/order phải mất. |
| ALB drain một backend | Hoàn thành in-flight trong deadline, chuyển request sau tới Pod khác | Buộc client đến IP Pod cũ trong database/session. |
| Tair failover/timeout | Reconnect và retry giới hạn, kiểm tra session expiry, alert; fail closed cho auth | Tự tạo local session mới rồi đánh dấu user vẫn authenticated. |
| Tair cache evicts product price | Fallback đọc RDS/source, recompute cache có TTL/invalidation | Trả giá 0 vì cache key không còn. |
| RDS failover | Recreate DB connections, retry **chỉ** giao dịch an toàn, bảo toàn idempotency | Retry không giới hạn POST payment làm charge hai lần. |
| OSS PUT thành công, DB commit fail | Đánh dấu orphan và cleanup/reconciliation | Coi file chưa ghi hoặc mất object đã tồn tại. |
| MQ redelivery sau ACK lost | Dedupe theo event ID/business invariant, rồi ACK | Gửi email/thanh toán lại do message duplicate. |
| Region outage | Kích hoạt DR plan theo RPO/RTO, điều phối cutover và state consistency | Chỉ redeploy Pod sang region khác mà giả định data tự tồn tại ở đó. |

### 12.1. Multi-zone và multi-region không giống nhau

Với một ACK Deployment trải qua nhiều **availability zones**, một zone lỗi có thể được bù bởi Pods/node ở zones khác **nếu** ALB, network, quotas và dependencies vẫn hoạt động. Tuy nhiên:

- RDS instance HA có thể có primary/secondary nhiều zones tùy edition và cấu hình; failover vẫn có latency và connection resets.
- Tair multi-zone/HA cải thiện availability, nhưng ứng dụng vẫn cần kết nối bằng hostname, reconnect, kiểm soát retry và cache loss policy.
- OSS có data durability riêng, nhưng data residency/bucket region và replication cross-region cần được cấu hình theo mục tiêu DR.
- MQ replication/retention/recovery phụ thuộc edition/instance; client cần bảo toàn offset, deduplication và replay semantics.

**Multi-region failover cần thiết kế dữ liệu trước compute:** chọn nguồn ghi chủ đạo, replication lag, conflict resolution, DNS/ALB cutover, secret/role và quan sát. Session có thể cho phép user đăng nhập lại sau DR, trong khi **orders/payments không được mất hoặc ghi trùng**.

### 12.2. RPO/RTO theo loại state

| State | RPO minh họa | RTO minh họa | Cần test |
| --- | --- | --- | --- |
| Orders/payment ledger | Gần 0 theo yêu cầu nghiệp vụ | Dưới 60 phút | DB PITR/failover, reconciliation, payment idempotency. |
| Session login | Có thể yêu cầu login lại trong DR | Dưới vài phút | Re-auth flow và không làm lộ session/hủy logic CSRF. |
| Product catalog cache | Có thể mất toàn bộ cache | Thời gian refill theo SLO | Cache miss fallback, thundering herd, rate limits. |
| Upload PENDING | Chấp nhận phải upload lại trong ngưỡng thời gian | Theo retry/resume | Reconcile DB/object/multipart parts. |
| MQ job progress | Không mất job đã accepted | Theo backlog recovery objective | Redelivery, dedupe và DLQ replay. |

Các số trên **không phải SLA của Alibaba Cloud**. Với dữ liệu tài chính RPO gần 0 cần cơ chế đồng bộ/durable transaction và kiểm chứng end-to-end, không đơn giản chọn checkbox “High Availability”. Backup/PITR và bài kiểm tra restore phải dựa theo edition, retention và region.

## 13. Distributed consistency: tránh lỗi khi nhiều replica cùng xử lý

Tách state khỏi compute giúp replica thay thế được, nhưng tạo ra **shared concurrency** và **distributed partial failure**. Các vấn đề quan trọng:

### 13.1. Lost update và optimistic concurrency

Hai Pods cùng đọc `inventory.available=10`. Pod A trừ 4, Pod B trừ 7. Nếu cả hai ghi giá trị mới mà không có kiểm soát, có thể bị lost update hoặc bán âm kho. Dùng transaction/constraint hoặc optimistic version check:

```sql
UPDATE inventory
SET available = available - :qty,
    version = version + 1
WHERE sku = :sku
  AND available >= :qty
  AND version = :observed_version;
```

Nếu số dòng cập nhật bằng 0, có tranh chấp hoặc không đủ hàng; ứng dụng phải đọc lại/trả lỗi hợp lý, **không** coi là thành công. Đối với JPA, `@Version` hỗ trợ optimistic locking khi entity được quản lý đúng, cần xử lý `OptimisticLockException` và retry trong giới hạn. Unique constraint vẫn cần cho các invariant khác.

### 13.2. Cache invalidation sau transaction

Đừng ghi cache `product:price` **trước** khi commit DB rồi để commit fail: người dùng có thể đọc giá chưa bao giờ tồn tại ở source. Một phương án cơ bản:

1. Ghi/commit DB trước.
2. Invalidate cache sau commit hoặc phát event cập nhật cache qua outbox.
3. Reader cache miss → đọc DB → populate với TTL và metadata version.
4. Theo dõi stale cache, race giữa invalidate và refill; với dữ liệu nhạy phải có version/locking hoặc đọc nguồn chuẩn.

Với dữ liệu có yêu cầu consistency mạnh (giá lúc checkout, tồn kho, quyền truy cập), **validate tại database trong transaction**, không tin cache snapshot làm quyết định cuối.

### 13.3. Rate limiting và distributed counters

Một local `AtomicInteger` trong Pod tính rate limit cho **chính Pod đó**; nếu HPA tăng từ 2 lên 10, client có thể được gấp nhiều lần quota tổng. Dùng gateway rate limiting hoặc counter/shared coordination có thao tác atomic trên Tair/Redis, phân vùng theo tenant và TTL/window. Đánh giá **thời gian server, key skew, fail-open/fail-closed** và tác động khi Redis unavailable.

Lưu ý: Redis atomic increment giải quyết tranh chấp ở **một key**, không tự đảm bảo transaction đa hệ thống hoặc đúng tuyệt đối khi replication/failover. Với chống gian lận hoặc quota thanh toán cần xác định consistency requirement nghiêm ngặt hơn.

### 13.4. WebSocket/SSE và job dài vẫn có connection-local state

Một WebSocket TCP connection luôn gắn với một backend cụ thể trong lúc tồn tại. “Stateless service” ở đây có nghĩa là **khả năng khôi phục ở mức ứng dụng sau reconnect**, không phải di chuyển live socket từ Pod A sang Pod B mà giữ nguyên mọi byte.

- Lưu **user presence, room membership, last event offset/cursor** trong shared store khi nghiệp vụ cần, với TTL/lease.
- Khi Pod chết, client reconnect qua ALB, xác thực lại và gửi resume cursor; server replay hoặc gửi snapshot từ durable source.
- Với SSE, dùng event ID/resume protocol nếu yêu cầu không bỏ sự kiện.
- Với job kéo dài, lưu job ID/progress/checkpoints vào RDS/OSS/queue thay vì giữ thread bất tận trên API Pod; user nhận job ID và poll/webhook kết quả.

Không dùng local `Map<sessionId, WebSocketSession>` làm nguồn sự thật duy nhất của room state trên nhiều Pods; nó chỉ nên là danh sách kết nối đang gắn với **Pod hiện tại**, kết hợp pub/sub/broker để fan-out.

## 14. Bảo mật và phân quyền khi externalize state

Lưu trạng thái ở dịch vụ quản lý tăng tính sẵn sàng nhưng cũng làm dữ liệu trở thành mục tiêu tập trung. Một số kiểm soát bắt buộc:

| Lớp | Kiểm soát | Nguy cơ nếu thiếu |
| --- | --- | --- |
| **RAM/STS** | Dùng ECS RAM role hoặc ACK RRSA theo Pod, resource-scoped policies | Pod bị chiếm quyền có thể đọc OSS/bucket hoặc các secrets không liên quan. |
| **Tair** | Kết nối trong VPC, whitelist, TLS/auth theo instance, key namespace và TTL | Lộ session IDs, cache poisoning hoặc truy cập dữ liệu tenant khác. |
| **RDS/PolarDB** | DB users quyền tối thiểu, TLS, SQL parameters, transaction isolation | Ghi trái phép, lỗi race, SQL injection hoặc credential reuse. |
| **OSS** | Private bucket, presigned URLs TTL thấp, scope object key, policy, versioning khi cần | Download/upload object của user khác, overwrite file ngoài ý muốn. |
| **MQ** | Producer/consumer roles, topic/queue policy, mTLS/TLS theo provider | Publish giả, replay sai topic, consume dữ liệu không được phép. |
| **KMS** | Secrets Manager cho DB/Redis password, rotation, audit | Password cố định nằm trong image, CI logs hoặc Pod env. |
| **Kubernetes** | ServiceAccount, non-root, NetworkPolicy, RBAC, image scan, signed digest | Pod lateral movement, truy cập state tier ngoài phạm vi. |
| **Observability** | Log redaction, trace sampling và quyền SLS/ARMS | Dữ liệu session/PII/authorization headers lọt vào logs. |

### 14.1. Multi-tenant data isolation

Một Redis key `cart:123` có thể vô tình đụng giữa các tenants. Khi dùng key prefix, xác định **tenant scope** và verify quyền mỗi request; key name không phải cơ chế authorization. Trong RDS, có `tenant_id` và filter/constraints theo nghiệp vụ, không để một client tự truyền tenant ID rồi truy vấn dữ liệu người khác.

Với OSS, object key nên được backend cấp và ghi owner trong DB; signed URL phải đúng bucket/prefix/object, không cho client chọn path để đọc của user khác. Mọi API download cần kiểm tra quyền người dùng trước khi tạo presigned GET URL.

### 14.2. Đường mạng riêng và secrets

Tair/RDS/OSS access từ ACK nên ưu tiên private VPC endpoints hoặc đường liên kết được phép, chặn Internet ingress không cần thiết. Đặt network security groups/NetworkPolicy và RAM permission đúng phạm vi; private VPC **không thay thế authentication**. Sử dụng KMS Secrets Manager/short-lived roles thay vì ghi AccessKey vào Docker image, Helm values hoặc Kubernetes ConfigMap.

## 15. Quan sát, chi phí và SLO cho kiến trúc stateless

Một hệ thống stateless phải được đánh giá bằng **trải nghiệm sau scale/failover**, không chỉ số replica.

### 15.1. Dashboard quan trọng

| Nhóm | Metrics | Câu hỏi |
| --- | --- | --- |
| **API RED** | QPS, 5xx, p95/p99 latency, retry count | Pod replacement có gây lỗi người dùng không? |
| **Session store** | Tair latency, hits/misses, used memory, evictions, reconnect, key expiry | Phiên bị logout, cache miss hay outage? |
| **Domain storage** | RDS/PolarDB QPS, connection count, slow SQL, locks, transaction errors | Tăng Pod có làm DB nghẽn không? |
| **MQ async** | Producer publish failures, consumer lag, DLQ, duplicate/dedupe ratio | Event bị tồn đọng/được xử lý lại không? |
| **OSS** | PUT/GET 4xx/5xx, upload finalize failures, orphan count | File được tạo nhưng DB metadata thiếu? |
| **ACK lifecycle** | Ready/desired Pod, restarts/OOM, HPA desired replicas, CPU throttling | Pod mới có sẵn sàng và Pod cũ drain an toàn? |
| **Business SLI** | Tạo đơn thành công, order-to-fulfillment time, duplicate order incidents | Có vi phạm nghiệp vụ dù HTTP 200? |
| **Cost** | Tair memory/requests, DB tier/connection headroom, OSS storage/egress, ACK nodes | Chi phí shared storage tăng theo traffic thế nào? |

Theo dõi **trace ID** trong SLS/ARMS để nối HTTP request với DB/MQ/OSS, nhưng **không dùng trace ID, session ID, user ID hoặc object key không giới hạn làm Prometheus labels** vì cardinality và rủi ro lộ dữ liệu. Tair cache/session metrics nên phân vùng theo service/environment ít labels; chỉ gửi dữ liệu đã che bí mật.

### 15.2. SLO cụ thể

Ví dụ hợp đồng dịch vụ `POST /api/orders`:

- **Availability SLI:** tỷ lệ request hợp lệ được xử lý thành công, loại trừ client errors theo hợp đồng.
- **Latency SLI:** 99% request hợp lệ hoàn tất trong 800 ms ở tải mục tiêu (hoặc SLO theo tỷ lệ ≤800 ms; không lẫn với percentile).
- **Correctness SLI:** không tạo duplicate order khi cùng idempotency key; trạng thái DB và MQ nhất quán theo quy trình reconciliation.
- **Recovery target:** khi một API Pod bị kill, p99/error budget không vượt ngưỡng cho phép; không bị logout hàng loạt khi session store còn khỏe.

Một mục tiêu 99,9% availability cho 1 triệu request tương ứng khoảng **1.000 bad requests** trong cửa sổ đo. Đây là error budget **theo request**, không đổi trực tiếp thành downtime phút khi traffic phân bố không đều.

### 15.3. Chi phí và hiệu quả

Tách state giúp **compute scale độc lập**, nhưng tạo chi phí cố định/biến đổi ở shared stores:

- Tair: memory size, HA architecture, sharding, bandwidth/QPS; session TTL dài làm memory tăng.
- RDS/PolarDB: instance tier, storage/backup, số connections, slow queries; nhiều API Pods không giải quyết bottleneck SQL.
- OSS: object storage, versions, requests, egress/cross-region data transfer; lifecycle/retention.
- MQ: message traffic, storage/retention, DLQ và consumer compute.
- ACK/ALB: node capacity, idle replicas, data transfer, monitoring, log volume.

Đánh giá **cost per successful order** hoặc cost per 1.000 requests, không chỉ CPU sử dụng. Không tối ưu chi phí bằng cách giảm session TTL quá thấp làm logout nhiều hoặc bỏ DB constraints để bớt I/O.

## 16. Lộ trình chuyển một ứng dụng stateful trong memory sang stateless

Thay đổi cần từng bước; tắt sticky hoặc xóa local session ngay trên production khi chưa chuẩn bị có thể gây lỗi người dùng diện rộng.

### Bước 1 — Inventory trạng thái

Tìm:

- `static Map`, singleton mutable fields, local `ConcurrentHashMap` giữ user/cart/operation.
- Tomcat `HttpSession`, Spring Security context, CSRF token, temporary upload files.
- Local disk paths `/tmp`, `/app/uploads`, mounted PVC/NAS, local cache.
- Scheduled tasks / in-process queues / `@Scheduled` tự chạy trên mọi Pod.
- Locks `synchronized`, `ReentrantLock` và file locks.
- Secrets/certificates/log files trong container, PID-dependent state và startup migration scripts.

Phân loại từng state theo bảng mục 2: **ephemeral** hay **shared/persistent**, thời gian sống, owner, backup/restore và hành vi khi mất.

### Bước 2 — Chọn authoritative stores và SLA

Chuyển cart/orders sang RDS, sessions sang Tair khi dùng servlet session, objects sang OSS, jobs sang durable MQ/DB. Chọn region/zone, edition HA, TTL/retention, encryption, RAM permissions và backup. Ghi **source of truth** và tình huống store unavailable cho từng loại.

### Bước 3 — Tương thích dữ liệu và migration

- Khi chuyển `HttpSession` local sang Redis, phải chấp nhận **session migration/login lại** cho phiên cũ nếu không có cách chuyển; không giả định có thể đọc local session cũ từ Pod mới.
- Giữ compatibility giữa app v1/v2 cùng sử dụng session schema, event schema và database schema trong canary. Version DTO/session attrs nếu cần.
- Migrate cart đến DB bằng background process có reconciliation và unique keys, không chỉ copy rồi xóa cache.
- Chuyển local upload sang OSS với một thời gian **dual-read** có kiểm soát, sửa các bản ghi path cũ, xác minh checksum và dọn orphan sau khi nghiệm thu.

### Bước 4 — Thử multi-replica không sticky

Ở staging:

1. Chạy ≥2 Pods trên các nodes/zones nếu có.
2. Tắt ALB sticky session; gửi request cùng cookie xen kẽ tới các Pods.
3. Kill Pod trong lúc có **session/cart/order creation**; quan sát SLO và correctness.
4. Chạy hai request đồng thời cùng idempotency key; phải có **một** order được ghi.
5. Retry/duplicate MQ event; business side effect không được nhân đôi.
6. Upload file trực tiếp OSS, kill API Pod trước finalization, verify orphan/recovery behavior.

### Bước 5 — Rolling deploy và quan sát

Bật readiness/liveness/startup, graceful shutdown, rolling update và HPA với min/max phù hợp. Canary một phần traffic, theo dõi Redis latency/evictions, DB pool, outbox backlog, OSS orphan count. Kiểm tra lần rollout mới không làm session deserialize lỗi do thay class phiên.

### Bước 6 — Dừng phụ thuộc local state

Sau khi telemetry cho thấy requests có thể vào bất kỳ Pod:

- Gỡ sticky session nếu không còn lý do công nghệ và edition hỗ trợ.
- Loại bỏ local unique state và scheduled job trùng lặp.
- Giảm quyền filesystem, xóa legacy upload path sau migration.
- Update runbook/ADR, backup/DR và tiêu chí rollback; không xóa dữ liệu cũ trước khi chứng minh không còn client phụ thuộc.

## 17. Case study: một Pod chết giữa lúc tạo đơn

### Thiết kế ban đầu

- `orders-api` có hai replica A và B.
- Cart nằm trong `ConcurrentHashMap` local của mỗi Pod, ALB bật sticky.
- Sau khi RDS commit đơn, app gọi MQ trực tiếp.
- Có cron dọn giỏ chạy trong `@Scheduled` ở **cả hai** Pods.

**Sự cố:** Pod A commit một order nhưng chết trước khi publish event. ALB đưa client sang B; B không có cart, client retry và tạo thêm order vì idempotency key chỉ được giữ local. Đơn đầu tiên không có OrderCreated event nên worker không biết để fulfill.

### Cải tiến

1. Session ID được chia sẻ qua Spring Session/Tair, còn cart bền vững trong RDS.
2. Order và idempotency record lưu chung transaction với unique constraint.
3. OrderCreated event được ghi trong outbox cùng DB transaction; publisher độc lập gửi với retry.
4. Consumer ApsaraMQ dedupe theo event ID và transactionally update fulfillment state.
5. Cron dọn cart chuyển thành **một** workload job có lease/scheduler hoặc thao tác idempotent; không giả định `@Scheduled` trong nhiều Pods chỉ chạy một lần.
6. Tài liệu runbook cho tình huống RDS/Tair/MQ outage, monitoring duplicate count và queue lag.

### Bằng chứng sau thay đổi

| Kiểm thử | Mong đợi | Dấu hiệu PASS |
| --- | --- | --- |
| Kill Pod đang giữ session | Client vẫn giữ phiên, nếu Tair healthy | Session trên Pod khác đọc được cùng cartId và auth state. |
| Gửi đồng thời 20 POST cùng idempotency key | Một order | DB có đúng một order, các response nhất quán theo contract. |
| Kill API sau DB commit | Không mất outbox | Order tồn tại, event được publisher gửi sau. |
| Kill publisher sau MQ ACK trước mark sent | Event có thể gửi lại | Consumer dedupe, không fulfill/charge lần hai. |
| Scale 2→8→2 Pods | Không mất cart/orders | Không có logout bất thường, HPA và DB pool nằm trong SLO. |
| Tair failover test | Timeout/reconnect có giới hạn | Session behavior đúng theo fallback policy, không fail-open auth. |

**Kết luận:** thiết kế stateless chỉ thực sự thành công khi **client có thể tiếp tục thao tác chính xác** sau khi bất kỳ compute replica nào bị thay thế. Đếm Pods Ready là cần nhưng chưa đủ.

## 18. Bài thực hành

Chỉ chạy ở **ACK, Tair, RDS/PolarDB, OSS, MQ test** trong tài khoản được phép; không gây Pod kill, DB outage hoặc giả lập message duplicate trên production. Kiểm tra billing/quota và dọn tài nguyên lab sau khi hoàn thành.

### Bài A — Phát hiện phụ thuộc session local

1. Tạo ứng dụng Spring Boot đơn giản dùng `HttpSession` mặc định và endpoint `/demo/cart`.
2. Chạy hai Pods trên ACK, không cấu hình session store; giả lập requests luân phiên với cùng cookie.
3. Ghi các kết quả khi sticky bật/tắt trên ALB **test**; nếu session biến mất, giải thích nguyên nhân.
4. Bật Spring Session/Tair qua cấu hình mục 6; lặp lại và kill Pod xử lý request đầu tiên.
5. Đo session retrieval p95, Tair errors và SLO sau Pod kill.

### Bài B — Chuyển upload local sang OSS

1. Lập hai luồng: upload vào `/tmp/uploads` của Pod và upload trực tiếp OSS private bucket.
2. Với local, tạo file rồi thay Pod; xác nhận file không tự xuất hiện ở Pod mới.
3. Với OSS, tạo upload record `PENDING`, presigned URL TTL ngắn, upload file giả và gọi finalize khi HEAD/checksum hợp lệ.
4. Giả lập API Pod chết sau OSS PUT trước RDS finalize; kiểm tra orphan cleanup/retry.
5. Bảo vệ object ownership, không log signed URL; xác nhận object đã hoàn tất được đọc dù Pod khác xử lý request.

### Bài C — Idempotency và outbox

1. Tạo schema `orders`, `order_requests`, `outbox_events` có unique constraints.
2. Viết flow transactional ghi order + idempotency result + outbox.
3. Dùng load test gửi 20 requests đồng thời cùng key và cùng payload; kỳ vọng một order.
4. Dùng cùng key nhưng payload khác; kỳ vọng lỗi theo contract, không thực hiện side effect mới.
5. Giả lập publisher bị kill sau khi gửi event; retry event và kiểm tra consumer dedupe.
6. Ghi bằng chứng DB row count, event IDs và business state cuối; không dựa vào request HTTP 200 đơn thuần.

### Bài D — Graceful shutdown, HPA và Pod disruption

1. Triển khai 3 replica, Pod readiness/startup/liveness và `terminationGracePeriodSeconds` như mục 10.
2. Tạo request test có thời gian xử lý 2–5 giây, ghi tỷ lệ request thành công khi rolling update.
3. So sánh rollout khi `server.shutdown=graceful` và khi không cấu hình, kiểm tra ALB/Service endpoints.
4. Kích hoạt HPA tải CPU trong namespace test, quan sát replicas và RDS pool connections; không chỉ nhìn CPU.
5. Thử voluntary Pod drain trong giới hạn PDB; sau đó mô phỏng một Pod bị kill đột ngột và đối chiếu sự khác nhau.

### Bài E — Tair outage và failover contract

1. Định nghĩa hành vi khi Tair unavailable cho **session-based login**, cached product metadata và rate limiter.
2. Dùng proxy/fault injector ở môi trường test để tạo timeout ngắn; đo retry/backoff, cache miss và 5xx.
3. Chứng minh request cần auth **không fail-open** thành user chưa xác thực hoặc quyền cao hơn khi mất session store.
4. Kiểm tra application reconnect khi endpoint Tair thay đổi VIP qua failover theo tài liệu/diễn tập được phép.
5. Viết runbook triage Tair/TLS/VPC/eviction/DB fallback, có ngưỡng SLO để escalation.

### Bài F — Thiết kế multi-zone và recovery

1. Vẽ ACK node pool/Pools ở các zones, ALB, Tair, RDS/PolarDB, OSS và MQ theo failure domains.
2. Xác định các thành phần có **một zone hoặc một instance** và single point of failure.
3. Thiết kế RPO/RTO cho orders, session, cache và uploads riêng; giải thích vì sao mục tiêu khác nhau.
4. Thử RDS restore/PITR trên instance cô lập và OSS object version restore, không động tới production data.
5. Diễn tập user journey sau khôi phục: login, tạo/đọc đơn, upload invoice, fulfill event; ghi measured RTO/RPO.

### Checklist nghiệm thu

- [ ] Xác định được request-local, cache, session, domain state, file, event và secret; có source of truth cho từng loại.
- [ ] Không có business state duy nhất trong Pod-local `Map`, `HttpSession` local, `/tmp` hoặc mutable tag.
- [ ] Có thể xử lý session từ hai Pods khác nhau khi sticky session tắt; Pod kill không làm mất session ngoài policy.
- [ ] Cart/order có DB constraints và idempotency; request retry trên Pod khác không tạo duplicate.
- [ ] Outbox và consumer dedupe xử lý được kill/retry giữa commit, publish và ACK.
- [ ] Upload hoàn tất nằm trong OSS; upload chưa hoàn tất có state/cleanup, không dựa vào disk Pod.
- [ ] ACK có startup/readiness/liveness, graceful termination, rolling update, zone spread/PDB được kiểm thử.
- [ ] HPA có headroom cho Tair, DB connection pool, MQ, OSS và node quota, không chỉ CPU.
- [ ] SLO/metrics theo dõi API, store, MQ, session failures, consistency và chi phí.
- [ ] RAM/RBAC/KMS/TLS/tenant access được kiểm soát; không hardcode secrets hoặc log session token.
- [ ] Có chaos/game-day test Pod replacement/Tair outage/DB failover ở staging, có runbook và measured RPO/RTO.
- [ ] Resources lab được dọn, artifacts/bằng chứng chỉ chứa dữ liệu giả và không ghi plaintext credentials.

## 19. Câu hỏi tự kiểm tra

1. “Stateless” có nghĩa hệ thống không có database hay không? Vì sao?
2. Nếu cart chỉ nằm trong `static ConcurrentHashMap` của mỗi Pod, lỗi gì xảy ra khi ALB route request sang Pod mới?
3. Tại sao ALB sticky session không bảo đảm giữ session khi Pod đang dính client bị xóa?
4. Khi dùng Spring Session Redis/Tair, dữ liệu gì nên ở session và dữ liệu gì nên ở RDS?
5. Khi Tair failover, client phải xử lý lỗi kết nối ra sao? Có thể bảo đảm zero downtime tuyệt đối không?
6. Vì sao một cart đã checkout không nên chỉ có trong Redis cache với eviction policy không được kiểm soát?
7. HPA tăng 4 lên 20 Pods, mỗi Pod mở tối đa 20 kết nối DB: tổng số kết nối tiềm năng tăng thế nào?
8. Vì sao một request đã commit order vào RDS nhưng response bị mất có thể gây duplicate khi client retry?
9. `synchronized` và `ReentrantLock` của JVM có ngăn hai Pods tạo order trùng không? Công cụ nào bảo vệ business invariant?
10. Transactional outbox giải quyết khoảng lỗi nào? Vì sao consumer vẫn phải deduplicate?
11. Nếu Pod chết giữa khi OSS PUT thành công và DB update, cần cơ chế reconciliation nào?
12. Vì sao strong consistency của OSS không có nghĩa RDS và OSS có một transaction atomic chung?
13. Khi dùng presigned URL, người dùng có thể upload lại vào cùng URL không? Cần giảm rủi ro overwrite bằng cách nào?
14. Kubernetes `emptyDir` sống qua container restart trong cùng Pod nhưng mất khi nào? Điều đó ảnh hưởng file tạm ra sao?
15. `maxUnavailable: 0` và PDB có tự đảm bảo không một request nào bị gián đoạn khi node failure không?
16. Tại sao liveness probe không nên buộc Pod restart mỗi khi RDS timeout vài giây?
17. Với WebSocket, điều gì thật sự stateful trong connection và trạng thái nào phải lưu để client resume?
18. Dùng JWT có tự giải quyết revoke ngay lập tức khi user bị khóa tài khoản không?
19. Khi xây DR đa region, vì sao chỉ copy Docker image sang region B chưa đủ cho order service?
20. Làm sao chứng minh một kiến trúc stateless đúng: kiểm tra trạng thái Ready hay chạy chaos test và kiểm tra business invariants?

## 20. Tài liệu tham khảo

Các nguồn dưới đây được đối chiếu theo tài liệu chính thức đến **tháng 11/2026**; cần kiểm tra edition/region/phiên bản SDK khi làm thực:

1. [Alibaba Cloud ACK — Create a stateless Deployment](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/create-a-stateless-application-by-using-a-deployment) — replicas, stateless workload và deployment lifecycle.
2. [Alibaba Cloud ACK — Zero-downtime rolling deployments](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/achieve-zero-downtime-rolling-deployments) — readiness probes, graceful termination và connection draining.
3. [Alibaba Cloud ALB — Configure session persistence](https://www.alibabacloud.com/help/en/slb/application-load-balancer/configure-session-persistence-1) — stickiness, cookies, edition limits và risks.
4. [Alibaba Cloud ALB — Create and manage server groups](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-a-server-group) — balancing, target health và sticky traffic distribution.
5. [Spring Session — Spring Boot with Redis](https://docs.spring.io/spring-session/reference/guides/boot-redis.html) — externalizing `HttpSession`, Redis repository và cookie.
6. [Spring Boot — Spring Session](https://docs.spring.io/spring-boot/reference/web/spring-session.html) — starter, servlet session auto-configuration.
7. [Spring Session — Redis configurations](https://docs.spring.io/spring-session/reference/configuration/redis.html) — serialization, namespaces và session expiration.
8. [Alibaba Cloud Tair — Standard master-replica architecture](https://www.alibabacloud.com/help/en/redis/product-overview/standard-master-replica-instances) — HA, failover và deployment modes.
9. [Alibaba Cloud Tair — View endpoints](https://www.alibabacloud.com/help/en/redis/user-guide/view-endpoints) — connect via endpoint DNS thay vì IP/VIP.
10. [Alibaba Cloud RDS — High-availability Edition](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/rds-high-availability-edition) — primary/secondary, failover và connection impact.
11. [Alibaba Cloud RDS — HA and disaster recovery](https://www.alibabacloud.com/help/en/rds/product-overview/high-availability-and-disaster-recovery) — multi-zone, backup, PITR, cross-region recovery.
12. [Alibaba Cloud OSS — Terms, atomicity and strong consistency](https://www.alibabacloud.com/help/en/oss/terms-2) — object consistency sau PUT.
13. [Alibaba Cloud OSS — Upload using presigned URLs](https://www.alibabacloud.com/help/en/oss/user-guide/upload-files-using-presigned-urls) — direct uploads, signatures và expiry.
14. [Alibaba Cloud OSS — Recover overwritten/deleted objects](https://www.alibabacloud.com/help/en/oss/can-i-recover-an-oss-object-after-the-object-is-deleted-or-overwritten) — versioning, lifecycle và protection.
15. [Alibaba Cloud ACK — NAS volume overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/nas-volume-overview-2/) — shared filesystem, PVC và file access.
16. [Alibaba Cloud ApsaraMQ — Message duplicate delivery](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-4-x-series/getting-started/can-apsaramq-for-rocketmq-ensure-that-no-duplicate-messages-are-sent-to-consumers) — at-least-once và idempotent consumption.
17. [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — rolling updates, Pod replacement và rollout.
18. [Kubernetes — Pod lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — termination grace và container lifecycle.
19. [Kubernetes — Disruptions and PodDisruptionBudgets](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/) — voluntary vs involuntary disruptions.
20. [Kubernetes — EmptyDir volumes](https://kubernetes.io/docs/concepts/storage/volumes/#emptydir) — temporary files và lifecycle.
