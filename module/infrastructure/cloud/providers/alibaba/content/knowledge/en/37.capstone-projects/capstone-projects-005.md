# Xây luồng đơn hàng bất đồng bộ với RocketMQ và outbox trên Alibaba Cloud

## 1. Đề bài capstone và kết quả mong đợi

Trong module `CLOUD_PROVIDERS_ALIBABA`, người học đã tìm hiểu việc xây dựng và vận hành ứng dụng trên **Alibaba Cloud**: tài khoản, RAM, VPC, ECS, OSS, cơ sở dữ liệu, ACK, tích hợp sự kiện, giám sát, bảo mật, sao lưu và chi phí. Dự án tổng hợp này kết nối các mảnh kiến thức đó thành một hệ thống có thể kiểm thử **hành vi bất đồng bộ và tính đúng dữ liệu**.

**Đề bài:** xây dựng `order-platform` bằng **Java 21 + Spring Boot 3**, lưu đơn hàng trong **ApsaraDB RDS for MySQL**, lưu sự kiện cần phát trong **transactional outbox** cùng giao dịch đơn hàng, và phát **normal messages** qua **ApsaraMQ for RocketMQ 5.x**. Một consumer xử lý `order.created`, tạo hồ sơ thực hiện đơn hàng (fulfillment/shipment) **idempotent** và có thể khởi tạo bước sinh hóa đơn qua một outbox tiếp theo. Ứng dụng chạy trên **ACK** hoặc ECS, được quan sát bằng **ARMS, SLS và CloudMonitor**, sử dụng IAM/RAM tối thiểu và có runbook khi backlog tăng.

Câu hỏi phải chứng minh bằng thí nghiệm: **“API đã ghi thành công đơn hàng nhưng tiến trình chết trước khi gửi message, hoặc message được gửi/nhận nhiều lần, liệu hệ thống có mất đơn hoặc tạo shipment trùng không?”**

**Sau dự án, người học phải chứng minh được:**

1. `POST /api/orders` tạo **order và outbox event trong cùng một local DB transaction**. Không tồn tại order committed mà thiếu outbox record tương ứng.
2. API trả về **`202 Accepted`** sau khi database commit, không tuyên bố shipment/email/payment đã hoàn tất.
3. **Relay** tìm các outbox records chưa publish, gửi RocketMQ, sau đó cập nhật trạng thái bền vững; có retry, concurrency control và recovery khi worker chết.
4. Consumer xử lý message **at-least-once nhưng side effect nội bộ idempotent** nhờ ledger/unique constraints; ACK chỉ sau khi transaction xử lý thành công.
5. Hệ thống chống **duplicate API request** qua `Idempotency-Key` và chống **duplicate message** qua `business event ID`; không nhầm hai lớp này.
6. Có **event contract/version**, trace IDs, correlation, data reconciliation và cách xử lý poison messages/DLQ.
7. Có bằng chứng đo backlog, độ trễ end-to-end, retry amplification, rate xử lý, lỗi dependency, alert và chi phí.
8. Có demo fault injection an toàn cho ít nhất ba cửa sổ lỗi và một báo cáo nghiệm thu theo tiêu chí cuối bài.

**Ngoài phạm vi bản tối thiểu:** thanh toán thật, xử lý PII khách hàng thật, orchestration nhiều microservice, exactly-once trên hệ thống ngoài, kiến trúc active-active đa region, hoặc triển khai sản xuất không qua quy trình phê duyệt. Các phần mở rộng được đánh dấu riêng.

> **Ràng buộc an toàn:** toàn bộ ID, IP, số tiền, mức tải, endpoint và token minh họa đều dành cho lab. Không tạo bản ghi thanh toán thật, không mở RDS/RocketMQ ra Internet bừa bãi và không lưu AccessKey, mật khẩu, payload nhạy cảm trong Git/log. Giá, quota, tính năng RocketMQ phụ thuộc region, edition và SDK; phải đối chiếu console/tài liệu khi thực hiện.

## 2. Yêu cầu nghiệp vụ và phi chức năng

### 2.1. User stories

| ID | Với vai trò | Tôi muốn | Điều kiện đạt |
| --- | --- | --- | --- |
| US-01 | Client | Gửi yêu cầu tạo đơn có idempotency key | Nhận một `orderId` ổn định; retry không tạo đơn thứ hai |
| US-02 | Client | Tra trạng thái đơn | Xem `ACCEPTED`, `FULFILLMENT_PENDING`, `FULFILLED` hoặc `FAILED_REVIEW` tùy luồng |
| US-03 | Order service | Ghi đơn và sự kiện vào RDS nguyên tử | Không có trạng thái order committed nhưng không có outbox |
| US-04 | Relay | Phát các outbox events chưa giao thành công | Không bỏ sót sau crash; lỗi tạm thời được thử lại có giới hạn |
| US-05 | Fulfillment consumer | Nhận `order.created` và tạo shipment logic | Giao lặp không tạo shipment thứ hai |
| US-06 | Ops | Tìm nguồn gốc message theo `eventId/orderId/traceId` | Có dữ liệu quan sát và audit, không cần đọc payload cá nhân |
| US-07 | Ops | Khôi phục khi broker/RDS/consumer lỗi | Backlog giảm sau sửa, không skip event và không mất data integrity |
| US-08 | QA | Chạy lại failure scenarios | Tests chứng minh semantics, không dựa vào demo “một lần chạy may mắn” |

### 2.2. Invariants quan trọng

- **I1 — Atomicity nội bộ:** mỗi order được chấp nhận phải có các dòng `order_items` hợp lệ và một outbox `order.created` trong cùng transaction RDS.
- **I2 — HTTP idempotency:** cùng `(clientId, idempotencyKey)` với cùng payload chuẩn hóa trả cùng order ID; cùng key nhưng payload khác phải báo conflict.
- **I3 — Single logical shipment:** một order có nhiều delivery attempts vẫn chỉ có một shipment logic, theo business key đã định nghĩa.
- **I4 — ACK sau commit:** không đánh dấu message đã hoàn tất ở RocketMQ khi DB transaction chưa commit.
- **I5 — Event identity:** `eventId` do hệ thống nghiệp vụ sinh và giữ ổn định qua các lần relay send; **RocketMQ message ID** có thể khác giữa các lần gửi.
- **I6 — No false success:** trạng thái `ACCEPTED` không bị đánh đồng với `FULFILLED`; khi OSS/payment/external service thất bại phải thể hiện `PENDING/FAILED_REVIEW` rõ.
- **I7 — Observability:** không coi backlog bằng 0 là thành công nếu còn đơn không được fulfillment hoặc DLQ bị bỏ quên.
- **I8 — Recoverability:** mọi record `PENDING/CLAIMED` có đường phục hồi hoặc quarantine có owner, không bị rơi vào trạng thái im lặng vĩnh viễn.

### 2.3. SLO minh họa cho staging

| SLI | SLO thực hành | Cách đo |
| --- | --- | --- |
| `POST /api/orders` phản hồi hợp lệ | ≥ 99,5% request trong lab | HTTP 202/200/409 đúng contract; không tính request sai |
| Độ trễ accept API | p95 ≤ 400 ms ở tải mục tiêu | Gateway/ARMS |
| Thời gian `ACCEPTED → FULFILLMENT_PENDING` | p95 ≤ 10 giây khi broker/RDS khỏe | `event.createdAt` → `shipment.createdAt` |
| Duplicated shipment | **0** trong toàn bộ kịch bản thử | Unique key + reconciliation |
| Mất order/outbox event | **0** | Anti-join/reconciliation theo nguồn dữ liệu |
| Outbox oldest pending age | < 30 giây bình thường | Truy vấn RDS + dashboard |
| RocketMQ consumer lag age | < 60 giây bình thường | CloudMonitor |
| Recovery sau lỗi broker 2 phút | Backlog về baseline theo năng lực đã đo | Time-series + invariant checks |

Tất cả là **giả định đào tạo**, không phải SLA Alibaba Cloud. Nếu payload, tải, edition hoặc RDS tier khác, phải đo lại. Cần thu thập lượng mẫu đủ để percentile có ý nghĩa.

## 3. Kiến trúc tổng thể

### 3.1. Luồng dữ liệu

```mermaid
flowchart LR
    C["Client / ALB"] --> API["order-api trên ACK"]
    API -->|"TX: order + outbox"| DB[("RDS MySQL")]
    RELAY["Outbox Relay trên ACK/ECS"] -->|"poll/lease"| DB
    RELAY -->|"normal message"| MQ["ApsaraMQ for RocketMQ 5.x"]
    RELAY -->|"mark PUBLISHED"| DB
    MQ -->|"PushConsumer"| WORK["fulfillment-worker trên ACK/ECS"]
    WORK -->|"TX: inbox dedupe + shipment + next outbox"| DB
    DB --> READ["GET /api/orders/{id}"]
    WORK -.-> OBS["ARMS + SLS + CloudMonitor"]
    API -.-> OBS
    RELAY -.-> OBS
    MQ -.-> OBS
    NEXT["Optional invoice dispatcher"] --> OSS["OSS / external provider"]
    DB --> NEXT
```

**Hai ranh giới giao dịch:**

1. RDS transaction của `order-api` bao gồm **order + outbox**, không bao gồm RocketMQ send.
2. RDS transaction của `fulfillment-worker` bao gồm **consumer dedupe + shipment + outbox tiếp theo**, không bao gồm RocketMQ ACK hoặc OSS API.

Bởi vậy toàn hệ thống **không có một distributed transaction** xuyên RDS, RocketMQ và OSS. Transactional outbox thay thất bại “DB commit rồi chưa publish” thành một record **có thể phát lại**; consumer idempotency thay thất bại “DB commit rồi chưa ACK” thành **redelivery vô hại ở lớp dữ liệu nội bộ**.

### 3.2. Tại sao dùng outbox, không publish trực tiếp?

| Trình tự đơn giản | Cửa sổ lỗi | Hậu quả |
| --- | --- | --- |
| `INSERT order → COMMIT → send RocketMQ` | Process chết giữa commit và send | Order có thật nhưng không có message |
| `send RocketMQ → INSERT order → COMMIT` | Broker nhận message, DB rollback | Consumer thấy event cho order không tồn tại |
| `INSERT order + outbox cùng DB TX → relay send` | Relay chết | Outbox còn để retry, không mất sự kiện |
| `relay send → mark PUBLISHED` | Relay chết giữa send và mark | Có thể gửi lặp, consumer phải idempotent |

**Không nhầm với RocketMQ Transactional Message.** RocketMQ 5.x có loại **transactional message** và transaction-check callback, nhưng nó là **một thiết kế khác**. Bài này chủ ý chọn **normal message + RDS transactional outbox** để chứng minh tính nguyên tử của dữ liệu và outbox trong một local transaction. Không kết hợp hai cơ chế một cách vô điều kiện hoặc suy broker transaction bao trọn mọi local DB operation.

### 3.3. Hệ thống dùng các dịch vụ nào?

| Thành phần | Vai trò | Gợi ý triển khai |
| --- | --- | --- |
| **ACK managed cluster** hoặc ECS | Chạy API, relay, worker | Namespace staging riêng, limit/requests, readiness |
| **ApsaraDB RDS for MySQL** | Orders, outbox, inbox, shipments | InnoDB, backup/PITR theo khả năng, private endpoint |
| **ApsaraMQ for RocketMQ 5.x** | Asynchronous delivery | Topic **Normal**, consumer group riêng, gRPC SDK |
| **ACR** | Registry image bất biến | Pin digest, không dùng `latest` để nghiệm thu |
| **VPC/vSwitch/Security Groups** | Kết nối private | Chỉ mở cổng cần thiết từ workload tới RDS/RocketMQ |
| **RAM / Secrets Manager / KMS** | Identity và credentials | Least privilege, secret rotation, encryption |
| **ALB/SLB** | Expose HTTP API | TLS, health checks, không expose worker/relay |
| **CloudMonitor, ARMS, SLS** | Metrics, tracing, logs | Correlation ID; alert backlog/outbox/retries |
| **Cloud Backup/RDS backup** | Recovery | Test restore, retention, DR theo yêu cầu |
| **OSS** (mở rộng) | File hóa đơn | Deterministic object key, checksum, retry riêng |

**Phạm vi tối thiểu:** nếu không có tài khoản cloud, có thể thực hành **MySQL + RocketMQ 5.x ở môi trường container/local** và giữ API/SQL/contract tương đương; báo cáo phải nêu rõ **mô phỏng**, không khẳng định đã xác minh ACK/RDS/ApsaraMQ thật.

## 4. Các bước chuẩn bị và phân công triển khai

### 4.1. Preflight cloud

1. Chọn region, tài khoản sandbox, budget, tên `environment`, owner và thời hạn xóa tài nguyên lab.
2. Tạo VPC/vSwitch, security groups/private connectivity và RDS MySQL staging; xác nhận database account quyền `SELECT/INSERT/UPDATE` vào schema lab.
3. Tạo RocketMQ 5.x instance trong region được hỗ trợ; lấy **đúng gRPC endpoint** và cấu hình mạng/identity theo loại instance.
4. Tạo topic `order-events` với **MessageType = Normal**, group `fulfillment-staging`, cấu hình retry và **bật Retain Dead-letter Messages nếu cần giữ thất bại**.
5. Tạo ACK namespace hoặc ECS, image registry ACR và identity để workload đọc secrets, kết nối RDS/broker.
6. Bật CloudMonitor/SLS/ARMS theo khả năng; kiểm tra logger không ghi SQL passwords, request PII và message payload nhạy cảm.
7. Bật RDS backup/retention phù hợp, xác minh restore plan; không dùng một DB chứa dữ liệu thật làm thử nghiệm poison event.
8. Chốt baseline giá/quotas và một **cleanup plan có allowlist IDs**, không xóa wildcard resource tên gần giống.

### 4.2. Người và vai trò

| Vai trò | Trách nhiệm |
| --- | --- |
| Backend developer | REST contract, order/outbox transaction, relay, consumer, tests |
| Cloud/platform owner | VPC/ACK/ECS/ACR, secrets, infrastructure code, CI/CD |
| DBA | InnoDB schemas/indexes, isolation, backup, unique constraints, performance |
| SRE/observability | SLI/SLO, alert, dashboard, chaos/fault drills và runbook |
| Security reviewer | RAM, database account, secret handling, audit và public exposure |
| Business/QA owner | Quy tắc duplicate/fulfillment, data reconciliation, nghiệm thu |

### 4.3. Bố cục mã nguồn gợi ý

```text
order-platform/
  docs/
    architecture.md
    event-contract.md
    runbooks.md
    acceptance-report.md
  migrations/
    V1__create_orders_outbox.sql
    V2__create_inbox_shipments.sql
  services/
    order-api/
      src/main/java/.../OrderController.java
      src/main/java/.../OrderService.java
    outbox-relay/
      src/main/java/.../OutboxClaimRepository.java
      src/main/java/.../RocketMqPublisher.java
      src/main/java/.../RelayScheduler.java
    fulfillment-worker/
      src/main/java/.../FulfillmentHandler.java
      src/main/java/.../RocketMqConsumer.java
  deploy/
    kustomize/base/
    kustomize/overlays/staging/
    kustomize/overlays/production/
  tests/
    integration/
    failure-injection/
    load/
```

Đây là **cấu trúc đề xuất**, không phải các file sẽ được tạo bởi bước viết bài học này. Có thể dùng **monorepo** nhưng deploy API/relay/worker như các Deployment độc lập để scale/rollback theo bottleneck.

## 5. Thiết kế HTTP và event contract

### 5.1. HTTP endpoints

**Tạo đơn:**

```http
POST /api/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: cart-7c93-request-01
X-Request-Id: req-lab-001

{
  "clientId": "lab-client-01",
  "items": [{"sku": "SKU-001", "quantity": 2}],
  "currency": "VND"
}
```

Khi order và outbox đã commit:

```http
HTTP/1.1 202 Accepted
Location: /api/orders/ord-lab-101
Content-Type: application/json

{
  "orderId": "ord-lab-101",
  "status": "ACCEPTED",
  "fulfillmentStatus": "PENDING",
  "statusUrl": "/api/orders/ord-lab-101"
}
```

**Tra cứu:**

```http
GET /api/orders/ord-lab-101 HTTP/1.1

HTTP/1.1 200 OK
Content-Type: application/json

{
  "orderId": "ord-lab-101",
  "status": "FULFILLMENT_PENDING",
  "shipmentId": "ship-lab-501",
  "updatedAt": "2026-11-29T08:30:00Z"
}
```

**HTTP semantics:**

- `202 Accepted` nghĩa là **yêu cầu đã được chấp nhận và lưu bền vững**, không phải shipment đã xong.
- Khi retry với **cùng key và cùng canonical payload**, trả cùng `orderId`, thường có thể trả `200 OK` hoặc `202 Accepted` theo contract nhất quán; **không tạo đơn mới**.
- Cùng key nhưng payload khác phải trả `409 Conflict` (hoặc mã được API contract quy định), không tái sử dụng đơn cũ âm thầm.
- Nếu DB commit outcome **không rõ do timeout**, client retry **cùng key** và đọc trạng thái, không tạo key mới.
- Không tin `clientId` do request body bất kỳ gửi khi có auth: lấy từ **authenticated principal** và không để client mạo danh tenant khác. Ví dụ body chỉ thể hiện ý tưởng lab.

### 5.2. Event envelope bền vững

```json
{
  "eventId": "evt-lab-0001",
  "eventType": "order.created",
  "eventVersion": 1,
  "aggregateType": "order",
  "aggregateId": "ord-lab-101",
  "occurredAt": "2026-11-29T08:29:59Z",
  "correlationId": "req-lab-001",
  "producer": "order-api",
  "data": {
    "orderId": "ord-lab-101",
    "clientRef": "lab-client-01",
    "currency": "VND",
    "totalAmount": "120000.00"
  }
}
```

- `eventId` **ổn định qua mọi lần send** của cùng outbox row; sinh một lần **trước khi commit**.
- `aggregateId` dùng map theo order; `eventType` và `eventVersion` hỗ trợ consumer backward/forward compatibility.
- Với số tiền, dùng **DECIMAL ở DB** và **chuỗi định dạng cố định** trong JSON; không chuyển tùy tiện sang floating-point.
- Payload giữ **dữ liệu tối thiểu**; không đưa số thẻ, secret hoặc PII không cần thiết.
- Dùng `correlationId/traceId`, nhưng **không dùng trace ID làm idempotency key** nếu một nghiệp vụ trải nhiều trace.
- Broker `messageId` là chứng cứ truyền tin, **không thay thế event ID nghiệp vụ**; event ID được đưa vào RocketMQ message key/custom properties.

## 6. RDS MySQL: schema đầy đủ cho transactional outbox

### 6.1. DDL mẫu MySQL 8.0/InnoDB

Các câu lệnh sau dùng **database lab mới**, không chạy trên schema production đang có. Quy tắc tiền, định danh và nghiệp vụ là giả định:

```sql
CREATE TABLE orders (
    id CHAR(36) NOT NULL,
    client_id VARCHAR(80) NOT NULL,
    idempotency_key VARCHAR(128) NOT NULL,
    request_sha256 CHAR(64) NOT NULL,
    status VARCHAR(32) NOT NULL,
    currency CHAR(3) NOT NULL,
    total_amount DECIMAL(18,2) NOT NULL,
    created_at TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    updated_at TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3)
        ON UPDATE CURRENT_TIMESTAMP(3),
    PRIMARY KEY (id),
    UNIQUE KEY uk_order_client_key (client_id, idempotency_key)
) ENGINE=InnoDB;

CREATE TABLE order_items (
    order_id CHAR(36) NOT NULL,
    line_no INT NOT NULL,
    sku VARCHAR(80) NOT NULL,
    quantity INT NOT NULL,
    unit_price DECIMAL(18,2) NOT NULL,
    PRIMARY KEY (order_id, line_no),
    KEY ix_order_items_sku (sku),
    CONSTRAINT fk_item_order FOREIGN KEY (order_id) REFERENCES orders(id),
    CONSTRAINT chk_item_quantity CHECK (quantity > 0),
    CONSTRAINT chk_item_price CHECK (unit_price >= 0)
) ENGINE=InnoDB;

CREATE TABLE outbox_events (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    event_id CHAR(36) NOT NULL,
    aggregate_type VARCHAR(48) NOT NULL,
    aggregate_id VARCHAR(80) NOT NULL,
    event_type VARCHAR(120) NOT NULL,
    event_version SMALLINT NOT NULL,
    payload_json JSON NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    attempt_count INT NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    lease_owner VARCHAR(120) NULL,
    lease_token CHAR(36) NULL,
    lease_until TIMESTAMP(3) NULL,
    rocketmq_message_id VARCHAR(160) NULL,
    last_error_code VARCHAR(80) NULL,
    published_at TIMESTAMP(3) NULL,
    created_at TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    PRIMARY KEY (id),
    UNIQUE KEY uk_outbox_event_id (event_id),
    KEY ix_outbox_pending (status, next_attempt_at, id),
    KEY ix_outbox_lease (status, lease_until)
) ENGINE=InnoDB;

CREATE TABLE processed_events (
    consumer_name VARCHAR(80) NOT NULL,
    event_id CHAR(36) NOT NULL,
    processed_at TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    PRIMARY KEY (consumer_name, event_id)
) ENGINE=InnoDB;

CREATE TABLE shipments (
    id CHAR(36) NOT NULL,
    order_id CHAR(36) NOT NULL,
    status VARCHAR(32) NOT NULL,
    created_at TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    updated_at TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3)
        ON UPDATE CURRENT_TIMESTAMP(3),
    PRIMARY KEY (id),
    UNIQUE KEY uk_shipment_order (order_id),
    CONSTRAINT fk_shipment_order
      FOREIGN KEY (order_id) REFERENCES orders(id)
) ENGINE=InnoDB;
```

**Giới hạn:** nếu order service và fulfillment service có database **riêng**, không thể dùng foreign key vật lý từ shipment DB tới order DB; lúc đó cần saga/state projection, kiểm soát lỗi và eventual consistency. Capstone cơ bản dùng **một RDS schema** để tập trung vào cơ chế outbox, sau đó có thể tách database ở bài mở rộng.

### 6.2. Ý nghĩa các constraints

| Bảng/trường | Bảo vệ điều gì? |
| --- | --- |
| `orders.uk_order_client_key` | Ngăn HTTP retry tạo hai orders khi cùng authenticated client/key |
| `orders.request_sha256` | Phát hiện cùng key nhưng payload khác |
| `outbox_events.uk_outbox_event_id` | Một sự kiện logic không có hai outbox records cùng ID |
| `outbox_events.status/lease` | Điều phối nhiều relay workers, phát hiện lease hết hạn |
| `processed_events (consumer_name,event_id)` | Dedupe theo consumer group/nghiệp vụ |
| `shipments.uk_shipment_order` | Phòng tuyến thứ hai nếu producer tạo event ID khác cho cùng order |
| `outbox_events.next_attempt_at` | Retry backoff, tránh gửi bão |
| `outbox_events.published_at/message_id` | Quan sát trạng thái broker send được xác nhận |

**Không dùng một flag `published=true` trong database trước khi gọi broker.** Làm như vậy có thể mất message khi process chết ngay sau khi đánh dấu.

### 6.3. Chính sách lưu trữ

- Giữ processed-event ledger đủ dài so với **RocketMQ message retention, retry và DLQ replay window**; nếu ledger bị xóa trong khi message cũ còn replay được, shipment vẫn cần unique constraint bảo vệ.
- Outbox records `PUBLISHED` có thể archive theo retention/audit policy, **không purge `PENDING/CLAIMED` chỉ vì đã cũ**.
- Payload có thể chứa dữ liệu nghiệp vụ; mã hóa RDS/backup và phân quyền theo account. Không lưu raw payment credentials.
- Schema migration Flyway/Liquibase được chạy **một lần theo pipeline có quyền**, không để tất cả Pods tự chạy DDL production đồng thời.

## 7. Giao dịch tạo đơn: atomic order + outbox

### 7.1. Chỉ một local database transaction

```mermaid
sequenceDiagram
    participant C as Client
    participant A as order-api
    participant D as RDS InnoDB
    C->>A: POST /orders + Idempotency-Key
    A->>D: BEGIN
    A->>D: INSERT orders
    A->>D: INSERT outbox_events
    A->>D: COMMIT
    D-->>A: Committed
    A-->>C: 202 Accepted + orderId
    Note over A,D: Chưa gọi RocketMQ trong DB TX
```

Một exception trước commit phải rollback **cả hai insert**. Nếu HTTP connection đứt sau DB commit, idempotency key cho phép client tra lại order thay vì mất khả năng biết kết quả. **Không mở transaction giữ connection trong khi chờ RocketMQ**.

### 7.2. Java: TransactionTemplate và duplicate HTTP requests

Ví dụ rút gọn cho Spring Boot 3 + Spring JDBC. Một số lớp/helper (DTO, encoder, exception mapping) cần được định nghĩa trong project thực; pseudocode/khung mã không thay unit/integration tests.

```java
@Service
public class OrderApplicationService {
    private final TransactionTemplate tx;
    private final JdbcTemplate jdbc;
    private final ObjectMapper json;

    public OrderApplicationService(TransactionTemplate tx,
                                   JdbcTemplate jdbc,
                                   ObjectMapper json) {
        this.tx = tx;
        this.jdbc = jdbc;
        this.json = json;
    }

    public OrderAccepted accept(String authenticatedClientId,
                                String requestKey,
                                CreateOrderRequest req) {
        String digest = sha256OfCanonicalRequest(req);
        try {
            return tx.execute(status -> {
                String orderId = UUID.randomUUID().toString();
                String eventId = UUID.randomUUID().toString();
                List<PricedItem> lines = priceAndValidateItems(req);
                BigDecimal total = lines.stream()
                    .map(line -> line.unitPrice().multiply(
                        BigDecimal.valueOf(line.quantity())))
                    .reduce(BigDecimal.ZERO, BigDecimal::add);

                jdbc.update("""
                  INSERT INTO orders
                    (id, client_id, idempotency_key, request_sha256,
                     status, currency, total_amount)
                  VALUES (?, ?, ?, ?, 'ACCEPTED', ?, ?)
                  """,
                  orderId, authenticatedClientId, requestKey,
                  digest, req.currency(), total);

                for (int i = 0; i < lines.size(); i++) {
                    PricedItem line = lines.get(i);
                    jdbc.update("""
                      INSERT INTO order_items
                        (order_id, line_no, sku, quantity, unit_price)
                      VALUES (?, ?, ?, ?, ?)
                      """, orderId, i + 1, line.sku(),
                        line.quantity(), line.unitPrice());
                }

                String payload = serializeOrderCreated(
                    json, eventId, orderId, total, req.currency());

                jdbc.update("""
                  INSERT INTO outbox_events
                    (event_id, aggregate_type, aggregate_id, event_type,
                     event_version, payload_json, status)
                  VALUES (?, 'order', ?, 'order.created', 1, ?, 'PENDING')
                  """, eventId, orderId, payload);

                return new OrderAccepted(orderId, true);
            });
        } catch (DuplicateKeyException duplicate) {
            // Tra cứu SAU khi transaction insert bị rollback.
            // Nếu key trùng nhưng payload khác: HTTP 409.
            ExistingOrder prev = findByClientAndRequestKey(
                authenticatedClientId, requestKey);
            if (prev == null || !prev.requestDigest().equals(digest)) {
                throw new IdempotencyConflictException();
            }
            return new OrderAccepted(prev.orderId(), false);
        }
    }

    // sha256OfCanonicalRequest, priceAndValidateItems/PricedItem,
    // serializeOrderCreated và findByClientAndRequestKey là helpers
    // phải được triển khai, validate và test trong bài làm.
}
```

**Các lưu ý để mã an toàn khi phát triển thật:**

1. `sha256OfCanonicalRequest` phải chuẩn hóa **cùng quy tắc** giữa các lần retry (JSON key order, item order nếu không quan trọng, currency, quantities) và không cho người dùng giả giá.
2. `Idempotency-Key` phải có định dạng/độ dài/TTL, cùng authenticated tenant scope. Không đặt unique key trên request ID do gateway thay mỗi lần.
3. Unique constraint giải quyết race khi hai HTTP requests cùng key vào hai Pods. **Đừng dùng logic SELECT rồi INSERT không có unique constraint**.
4. Nếu unique conflict xảy ra vì một constraint **khác**, chỉ xem như request đã xử lý khi tìm thấy order cùng key **và đúng hash**; nếu không phải báo lỗi để điều tra.
5. Khi timeouts khiến kết quả commit không rõ, client retry cùng key; không tạo order ID mới phía client.
6. Không tính trạng thái `ACCEPTED` là đã thanh toán/ship.

### 7.3. REST controller contract

```java
@PostMapping("/api/orders")
ResponseEntity<OrderAccepted> accept(
    @RequestHeader("Idempotency-Key") String key,
    @Valid @RequestBody CreateOrderRequest body,
    Authentication authentication
) {
    String clientId = authentication.getName();
    OrderAccepted result = service.accept(clientId, key, body);
    return ResponseEntity
        .status(result.created() ? HttpStatus.ACCEPTED : HttpStatus.OK)
        .location(URI.create("/api/orders/" + result.orderId()))
        .body(result);
}
```

Lớp `IdempotencyConflictException` cần `@ControllerAdvice` chuyển thành HTTP 409; validate key/quantity/currency và giới hạn request size phải được bổ sung. Endpoint đọc phải giới hạn bằng **client ownership**, không cho người dùng truy cập đơn của tenant khác.

## 8. Relay: trạng thái và chiến lược không làm rơi sự kiện

### 8.1. Vòng đời một outbox record

```mermaid
stateDiagram-v2
    [*] --> PENDING: Order TX commits
    PENDING --> CLAIMED: Relay acquires lease
    CLAIMED --> PUBLISHED: Broker ACK + DB status update
    CLAIMED --> PENDING: Send failure + retry scheduled
    CLAIMED --> PENDING: Lease expired, recovery sweep
    PENDING --> QUARANTINED: Invalid schema / repeated permanent failure
    QUARANTINED --> PENDING: Reviewed fix + controlled replay
    PUBLISHED --> [*]
```

**`PUBLISHED` nghĩa là broker đã nhận message theo send receipt**, không có nghĩa fulfillment consumer đã hoàn tất business logic. Cần thêm `shipment.status` và consumer metrics riêng.

### 8.2. Quy tắc quan trọng

- Relay chỉ lấy outbox records **đến hạn retry** hoặc **lease đã hết**.
- Nhiều replicas phải **claim** theo transaction/locking, tránh hai relay cùng lấy một row khi có thể.
- **Không giữ DB transaction/row lock suốt thao tác RocketMQ network send** vì sẽ kéo dài lock, nghẽn pool.
- Sau claim, gửi ngoài transaction; đánh dấu `PUBLISHED` bằng điều kiện **id + lease_token** để worker đã mất lease không ghi đè trạng thái mới.
- Khi send thất bại, tăng attempts và đặt `next_attempt_at` theo backoff + jitter; phân biệt transient với permanent.
- Khi send **unknown outcome** (network timeout sau broker đã nhận), **không tự kết luận message chưa gửi**; relay retry có thể tạo **hai broker message IDs**, nhưng cùng `eventId`.
- Giới hạn batch, concurrency, RAM/connection pool và tốc độ gửi để không gây message storm. Tạo/reuse **một producer** per process, không khởi tạo producer trên mỗi event.
- Sau restart, sweep các `CLAIMED` lease expired. Nếu worker cũ vẫn gửi muộn, duplicate vẫn có thể xuất hiện: idempotent consumer là yêu cầu thiết kế.

### 8.3. SQL claim/recovery có kiểm soát

Dùng MySQL 8 hỗ trợ `FOR UPDATE SKIP LOCKED` trong **giao dịch ngắn**. Mã sau là **SQL minh họa quy trình** cho repository, không phải một script độc lập có thể copy chạy nguyên vẹn:

```sql
-- Trong transaction claim ngắn, giữ một kết nối tới RDS.
START TRANSACTION;

SELECT id, event_id, payload_json
FROM outbox_events
WHERE
    (status = 'PENDING' AND next_attempt_at <= UTC_TIMESTAMP(3))
    OR (status = 'CLAIMED' AND lease_until < UTC_TIMESTAMP(3))
ORDER BY id
LIMIT 50
FOR UPDATE SKIP LOCKED;

-- Đối với từng ID đã SELECT (parameter binding):
UPDATE outbox_events
SET status = 'CLAIMED',
    lease_owner = :relay_instance_id,
    lease_token = :new_uuid,
    lease_until = DATE_ADD(UTC_TIMESTAMP(3), INTERVAL 30 SECOND),
    attempt_count = attempt_count + 1
WHERE id = :claimed_id;

COMMIT;
-- Sau COMMIT mới gọi RocketMQ.
```

**Cần dùng transaction/repository và bind parameters**, không nối chuỗi SQL có giá trị từ event. SQL trên mô tả claim một batch: cần bảo đảm các rows và lease tokens đã trả về đúng worker; `SKIP LOCKED` có giới hạn về isolation, index và query plan. Với outbox lớn, cân nhắc **tách hai truy vấn/partition statuses hoặc index truy vấn tốt hơn** thay vì OR rộng. Thời gian lease phải dài hơn bình thường của send+status update hoặc có renewal giới hạn. Dùng giờ server/UTC, không phụ thuộc clock drift của Pod.

### 8.4. Chỉ cập nhật khi vẫn sở hữu lease

```sql
-- Sau khi RocketMQ trả SendReceipt thành công:
UPDATE outbox_events
SET status = 'PUBLISHED',
    rocketmq_message_id = :broker_message_id,
    published_at = UTC_TIMESTAMP(3),
    lease_owner = NULL,
    lease_token = NULL,
    lease_until = NULL
WHERE id = :id
  AND status = 'CLAIMED'
  AND lease_token = :claim_token;

-- Nếu updateCount = 0, đã mất lease/race.
-- KHÔNG khẳng định row đã PUBLISHED; kiểm tra trạng thái mới.

-- Khi send lỗi tạm thời và vẫn sở hữu lease:
UPDATE outbox_events
SET status = 'PENDING',
    next_attempt_at = :next_retry_at_utc,
    last_error_code = :safe_error_code,
    lease_owner = NULL,
    lease_token = NULL,
    lease_until = NULL
WHERE id = :id
  AND status = 'CLAIMED'
  AND lease_token = :claim_token;
```

**Giới hạn thiết kế:** một worker có thể gửi thành công nhưng **mất lease trước khi ghi `PUBLISHED`**. Đây là hành vi có thể dẫn tới gửi lại, nhưng **không mất business event**. Không cố tạo bảo đảm exactly-once khi gửi bằng cách mark trước send. Nếu lỗi không thể sửa tự động (event schema sai, payload oversize), chuyển sang trạng thái `QUARANTINED` **có audit/alert/replay**, không xóa row im lặng.

## 9. RocketMQ 5.x SDK: producer gửi normal message từ outbox

### 9.1. Chọn protocol và topic đúng

Alibaba Cloud phân biệt Java SDK theo protocol:

- **`rocketmq-client-java` (gRPC)** là SDK được khuyến nghị cho dự án RocketMQ 5.x mới.
- **`rocketmq-client` (Remoting)** phù hợp hệ thống cũ, API và consumer semantics khác.
- Spring Boot starter gRPC tương ứng là **`rocketmq-v5-client-spring-boot-starter`**, không tự dùng ví dụ 4.x/ONS với import gRPC.
- Topic phải được tạo với **`MessageType=Normal`** cho message bình thường; không gửi normal message vào transactional topic và ngược lại.
- Cấu hình endpoint, credentials theo **đúng instance, VPC/public access và edition**. Không giả định VPC luôn miễn xác thực cho mọi phiên bản/môi trường.

Đọc [Version guide](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/release-notes-10) và [Normal messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/normal-messages) trước khi pin phiên bản.

### 9.2. Producer Java gRPC tham khảo

Ví dụ skeleton khởi tạo **một producer tái sử dụng**, trích theo cấu trúc SDK 5.x (bổ sung imports/quản lý lifecycle và error handling trong bài làm):

```java
import java.nio.charset.StandardCharsets;
import org.apache.rocketmq.client.apis.ClientConfiguration;
import org.apache.rocketmq.client.apis.ClientServiceProvider;
import org.apache.rocketmq.client.apis.message.Message;
import org.apache.rocketmq.client.apis.producer.Producer;
import org.apache.rocketmq.client.apis.producer.SendReceipt;

// Được khởi tạo 1 lần qua Spring configuration với endpoint/topic
// lấy từ config/secret. Không new Producer cho mỗi message.
ClientServiceProvider provider = ClientServiceProvider.loadService();
ClientConfiguration clientConfig = ClientConfiguration.newBuilder()
    .setEndpoints(approvedEndpoint)
    .build();

Producer producer = provider.newProducerBuilder()
    .setClientConfiguration(clientConfig)
    .setTopics("order-events")
    .build();

Message msg = provider.newMessageBuilder()
    .setTopic("order-events")
    .setTag("order-created")
    .setKeys(outboxEvent.eventId())
    .setBody(outboxEvent.payloadJson()
        .getBytes(StandardCharsets.UTF_8))
    .build();

SendReceipt receipt = producer.send(msg);

// Chỉ sau send thành công mới mark outbox PUBLISHED
// bằng id + lease token; failure/timeout có thể unknown outcome.
outboxRepo.markPublishedIfOwned(
    outboxEvent.id(), leaseToken, receipt.getMessageId().toString());

// Producer shutdown trong lifecycle quản lý của Spring bean.
```

**Không copy đoạn trên thành một method chạy độc lập**: `approvedEndpoint`, `outboxEvent`, `leaseToken`, `outboxRepo` là biến/hợp đồng do project cung cấp, còn authentication theo product setup cần cấu hình riêng. Dùng `try-with-resources` hoặc lifecycle bean/`@PreDestroy` để đóng producer khi process dừng, nhưng đừng đóng sau mỗi send. Trong production, dùng tên topic cấu hình được, không hardcode multi-env.

### 9.3. Retry không bảo đảm broker chỉ nhận một bản

SDK có **sending retries** và các mức throttling. Khi một send timeout hoặc result unknown, broker có thể **đã lưu message**. Relay gửi lại cùng event có thể tạo message vật lý mới. Vì thế:

- Không đánh dấu `PUBLISHED` trên exception.
- Không tăng `eventId` qua retries.
- Không coi `receipt.getMessageId()` là unique business dedupe key.
- Đo `send attempts`, `send receipts`, `outbox pending age` và broker rate để phát hiện retry storm.
- Nếu outbox lỗi kéo dài, giới hạn concurrency/rate và cảnh báo; không tạo infinite tight loop.
- Dùng error code, tracing và request ID để tìm nguyên nhân auth/endpoint/quota vs transient.

### 9.4. Tiêu chí của relay test

- **T1:** DB vừa commit, process API chết: outbox `PENDING` vẫn được relay đọc và gửi.
- **T2:** broker chưa nhận do network loss: outbox vẫn pending/được retry, không đánh dấu published.
- **T3:** broker đã nhận, relay chết trước mark: có thể gửi hai message IDs nhưng **cùng eventId**, consumer chỉ tạo một shipment.
- **T4:** hai relay đồng thời claim: chỉ một lease sở hữu row trong cùng thời điểm; lease timeout có thể gây gửi lại, xử lý đúng.
- **T5:** event lỗi schema liên tục: chuyển quarantine và alert, không tự xóa dữ liệu.
- **T6:** relay tắt 5 phút: backlog outbox tăng; sau restart, oldest pending age giảm và tất cả events được drain hoặc ghi nhận ngoại lệ.

## 10. Consumer: chỉ ACK sau commit và xử lý idempotent

### 10.1. Phân biệt PushConsumer và SimpleConsumer

Với **RocketMQ 5.x**:

- **PushConsumer:** SDK quản lý fetch/concurrency, listener trả `ConsumeResult.SUCCESS` sau khi nghiệp vụ hoàn thành, `FAILURE` nếu cần retry.
- **SimpleConsumer:** ứng dụng gọi `ReceiveMessage` và `AckMessage`; phải quản lý `InvisibleDuration`, gia hạn bằng `ChangeInvisibleDuration` nếu xử lý lâu.
- PushConsumer có thể **timeout và nộp failure** trong khi listener thread vẫn đang chạy; idempotency bắt buộc khi retry song song.
- Tài liệu retry quy định max retry theo group (mặc định thường **16** với PushConsumer), thay đổi theo consumer type/protocol/edition.

Capstone cơ bản chọn **PushConsumer** để triển khai đơn giản; phần nâng cao có thể chuyển SimpleConsumer cho workflow dài và đo invisible duration. Không kết hợp ví dụ `AckMessage` của SimpleConsumer vào listener PushConsumer.

### 10.2. Sequence diagram cho duplicate-safe processing

```mermaid
sequenceDiagram
    participant MQ as RocketMQ broker
    participant W as fulfillment-worker
    participant DB as RDS MySQL
    MQ->>W: order.created(eventId E1)
    W->>DB: BEGIN
    W->>DB: INSERT processed_events(E1)
    W->>DB: INSERT shipment(orderId O1)
    W->>DB: COMMIT
    DB-->>W: committed
    W--xMQ: SUCCESS reply lost / process crash
    MQ->>W: redelivery E1
    W->>DB: BEGIN + INSERT processed_events(E1)
    DB-->>W: Duplicate key
    W->>DB: Confirm E1 already processed
    W-->>MQ: SUCCESS (safe no-op)
```

**Tác động đảm bảo:** cùng `E1` chỉ commit shipment một lần trong ví dụ; nếu producer phát `E2` khác ID nhưng cùng `O1`, unique constraint `uk_shipment_order` ngăn shipment thứ hai, nhưng handler cần **phân loại lỗi/business reconciliation**, không tự ACK mọi DuplicateKeyException.

### 10.3. Khung xử lý RDS transaction

```java
@Service
public class FulfillmentHandler {
    private final TransactionTemplate tx;
    private final JdbcTemplate jdbc;

    public FulfillmentHandler(TransactionTemplate tx,
                              JdbcTemplate jdbc) {
        this.tx = tx;
        this.jdbc = jdbc;
    }

    public void handle(OrderCreated e) {
        validateSchemaAndBusinessId(e);
        try {
            tx.executeWithoutResult(status -> {
                jdbc.update("""
                  INSERT INTO processed_events(consumer_name, event_id)
                  VALUES (?, ?)
                  """, "fulfillment", e.eventId());

                jdbc.update("""
                  INSERT INTO shipments(id, order_id, status)
                  VALUES (?, ?, 'REQUESTED')
                  """, UUID.randomUUID().toString(), e.orderId());

                // Nếu phát shipment.requested, ghi outbox mới
                // trong CÙNG local transaction, không gọi MQ tại đây.
            });
        } catch (DuplicateKeyException duplicate) {
            // Phân biệt duplicate EVENT đã commit với lỗi unique
            // shipment.order_id do event ID khác gây ra.
            if (!hasCommittedEvent("fulfillment", e.eventId())) {
                throw duplicate;
            }
        }
    }

    // validateSchemaAndBusinessId, hasCommittedEvent
    // được triển khai bằng validation + SELECT từ RDS.
}
```

**Cần hoàn thiện trước production:** kiểm tra `orderId` tồn tại/thuộc tenant, trạng thái business, duplicate input với payload khác, exception/rollback semantics, isolation/locking, retry deadlocks và output events. Nếu shipments ở **DB riêng**, phải thay foreign key bằng saga/inbox local. Trong bài học này **không gọi OSS/email/payment trong transaction RDS**, vì network side effect không rollback cùng DB.

### 10.4. Listener PushConsumer gRPC

```java
PushConsumer consumer = provider.newPushConsumerBuilder()
    .setClientConfiguration(clientConfig)
    .setConsumerGroup("fulfillment-staging")
    .setSubscriptionExpressions(
        Collections.singletonMap("order-events",
                                 FilterExpression.SUB_ALL))
    .setMessageListener(messageView -> {
        try {
            OrderCreated e = decodeAndValidate(messageView);
            fulfillmentHandler.handle(e); // RDS COMMIT
            return ConsumeResult.SUCCESS; // broker ACK semantics
        } catch (Exception ex) {
            logErrorWithEventIdOnly(ex);
            return ConsumeResult.FAILURE; // retry / DLQ policy
        }
    })
    .build();
```

Đây là **fragment Spring bean initialization**, cần import `PushConsumer`, `ConsumeResult`, `FilterExpression` và `Collections` theo SDK version, inject provider/config/handler, quản lý shutdown và error classification. **Không trả SUCCESS khi chỉ đã nhận message vào RAM hoặc bắt đầu async task**. Nếu công việc dài, chuyển sang một **durable work item** được commit trước ACK, hoặc dùng SimpleConsumer với invisible duration và workflow quản lý.

**Không trả `FAILURE` vô hạn với dữ liệu sai schema mà không cấu hình DLQ:** khi vượt retry limit mà chưa bật **Retain Dead-letter Messages**, message có thể bị discard. Điều này quan trọng với event đơn hàng cần audit.

## 11. At-least-once không có nghĩa exactly-once toàn bộ nghiệp vụ

### 11.1. Bảng các cửa sổ lỗi

| Điểm lỗi | Tình trạng DB | Tình trạng broker | Xử lý an toàn |
| --- | --- | --- | --- |
| Trước order commit | Không có order/outbox | Không có message | Retry HTTP cùng key |
| Sau order commit, trước relay send | Order + PENDING outbox | Chưa có hoặc chưa biết | Relay gửi lại |
| Sau send, trước mark PUBLISHED | Outbox chưa marked, broker có thể đã nhận | Có thể duplicate send | Relay retry + consumer dedupe |
| Sau consumer commit, trước SUCCESS reply | Shipment + ledger đã có | Broker có thể redeliver | Duplicate no-op rồi SUCCESS |
| Sau insert ledger nhưng trước shipment | Transaction rollback toàn bộ | Broker retry | Không ghi ledger mồ côi |
| Same order, eventId khác | Unique shipment.order_id ngăn trùng | Hai events | Phân tích producer/business conflict |
| OSS upload xong nhưng worker mất response | File có thể tồn tại | Replay task | Head/checksum/version + key idempotent |
| App API trả timeout sau commit | Order/outbox đã lưu | Relay sẽ gửi | Client retry Idempotency-Key cũ |

### 11.2. Vì sao external side effects khó hơn?

Một payment provider hay email gateway **không tham gia transaction RDS**. Kể cả có `processed_events`, nếu consumer:

1. Gọi provider gửi email và provider đã nhận.
2. Worker chết trước khi commit ledger.
3. Broker redeliver; worker gọi email lần nữa.

thì hai email có thể được gửi. **Không nói “outbox bảo đảm exactly-once email/payment”.** Cần thiết kế thêm: downstream idempotency key (nếu provider hỗ trợ), status query, business workflow `PENDING/SENT/UNKNOWN`, reconciliation và compensation khi cần.

### 11.3. Idempotency ở ba ranh giới

- **HTTP:** `(authenticatedClientId, requestKey)` → một order.
- **Message consumer:** `(consumerName, eventId)` → một lần commit side effect nội bộ.
- **Business resource:** `orderId` hoặc `(orderId,shipmentSequence)` → một shipment logic; bảo vệ cả khi event IDs khác nhau.

Các khóa này **không thay thế nhau**. Dedupe cache chỉ trong JVM không đủ, vì nhiều Pods/cold restart và DLQ replay vẫn tồn tại.

## 12. Trạng thái nghiệp vụ và eventual consistency

### 12.1. State machine cho order

```mermaid
stateDiagram-v2
    [*] --> ACCEPTED: POST committed
    ACCEPTED --> FULFILLMENT_PENDING: order.created processed
    FULFILLMENT_PENDING --> FULFILLED: shipment confirmed
    FULFILLMENT_PENDING --> FAILED_REVIEW: permanent business failure
    FAILED_REVIEW --> FULFILLMENT_PENDING: approved replay / compensation
    FULFILLED --> [*]
```

**Không dùng một trường `status=SUCCESS` chung cho toàn bộ luồng**. API commit, event publish, consumer processing và fulfillment đều có trạng thái khác nhau. Đặc biệt:

- Order `ACCEPTED` vẫn có thể chờ relay/broker/consumer.
- Outbox `PUBLISHED` **chỉ** nói send receipt thành công, không nói fulfillment xong.
- Shipment `REQUESTED` chưa chắc có hóa đơn/đã giao hàng.
- Nếu bất kỳ bước nào thất bại vĩnh viễn, lưu `FAILED_REVIEW` hoặc trạng thái có thể điều tra; không để “PENDING” vô thời hạn.

### 12.2. Query status nên lấy từ dữ liệu bền vững

`GET /api/orders/{id}` có thể join orders/shipments hoặc dùng read model cập nhật bất đồng bộ. Khi một order vừa được tạo, shipment chưa có là **hợp lệ**, không nên trả 404 toàn bộ đơn. Có thể trả các trường:

```json
{
  "orderId": "ord-lab-101",
  "orderStatus": "ACCEPTED",
  "fulfillmentStatus": "PENDING",
  "lastTransitionAt": "2026-11-29T08:30:01Z",
  "retryAfterSeconds": 3
}
```

Không tạo polling quá dày; nếu cần push update có thể dùng WebSocket/SSE với cơ chế authentication và backpressure phù hợp.

## 13. Mở rộng hóa đơn OSS và luồng tiếp theo

### 13.1. Tiếp tục dùng outbox thay vì gọi OSS trong DB transaction

Sau khi consumer tạo shipment, có thể ghi tiếp outbox `shipment.requested`. Một worker `invoice-worker` tiêu thụ event để tạo invoice object ở OSS theo khóa xác định, ví dụ:

```text
bucket: order-invoice-lab-private
objectKey: invoices/<tenant-id>/<order-id>/invoice-v1.pdf
idempotencyKey: invoice:<order-id>:v1
expectedChecksum: <sha256-of-canonical-rendered-pdf>
```

**Không giả định OSS `PUT` nằm trong cùng transaction với RDS**. Nếu upload timeout sau khi OSS đã nhận bytes, trước khi retry hãy kiểm tra object metadata/version/checksum với quyền được duyệt và quy tắc ghi đè. Chỉ đánh dấu invoice `READY` sau khi xác minh tồn tại và gắn business reference. Nếu object key dùng chung và nhiều retries race, cần conditional operations/locking hoặc versioning phù hợp; tránh upload hai bản có nội dung khác nhau vào cùng key mà không phát hiện.

### 13.2. Phân biệt lỗi có thể retry và lỗi vĩnh viễn

| Lỗi | Xử lý |
| --- | --- |
| OSS 503/timeout tạm | Retry backoff + jitter, cùng business key, verify object outcome |
| OSS 403/RAM denied | Không retry bão; alert credential/permission, remediation |
| PDF template sai schema | Quarantine với payload/event ID, sửa code rồi replay |
| Đã có invoice version đúng | Idempotent success/no-op, không tạo bản thứ hai |
| Đã có object cùng key nhưng checksum khác | Conflict cần điều tra, không tự overwrite |
| RDS/queue down | Dừng side effects an toàn, giữ work item bền vững |
| Payment outcome unknown | Query trạng thái qua provider idempotency key, không charge lại mù quáng |

**Mở rộng nâng cao** có thể xây saga đặt hàng, payment và shipment qua nhiều topic/service, nhưng phải có ownership và compensation logic. Đừng biến capstone cơ bản thành distributed transaction không có mô hình rõ ràng.

## 14. Event versioning, ordering và lựa chọn partition

### 14.1. Contract tương thích khi nâng phiên bản

Không publish một POJO Java qua Java serialization rồi bắt mọi consumer phải có cùng version class. Dùng JSON/protobuf/Avro với contract version, schema registry hoặc quy trình review tương đương. Với `order.created`:

- Producer V1 có `eventId`, `orderId`, `occurredAt`, `totalAmount`.
- V2 có thể bổ sung `currency`, `sourceChannel` như **optional/additive fields** nếu V1 consumer bỏ qua unknown fields.
- **Không tự đổi ngữ nghĩa** `totalAmount` từ đơn vị tiền sang xu hoặc đổi tên required field mà không có migration plan.
- Consumer phải phân biệt missing required data, supported version, unknown optional fields và malformed payload.
- Khi rollout, **triển khai consumer đọc được cả V1/V2 trước**, rồi mới cho producer phát V2; rollback về V1 consumer sau khi đã xuất V2 có thể không còn an toàn.

Ví dụ event versioning trong JSON:

```json
{
  "eventId": "evt-lab-0002",
  "eventType": "order.created",
  "eventVersion": 2,
  "aggregateId": "ord-lab-102",
  "occurredAt": "2026-11-29T08:45:00Z",
  "data": {
    "orderId": "ord-lab-102",
    "totalAmount": "150000.00",
    "currency": "VND",
    "sourceChannel": "mobile"
  }
}
```

Lưu source event version vào `outbox_events.event_version`. Quarantine khi version không hỗ trợ; không ACK và bỏ qua im lặng vì không biết semantics nghiệp vụ.

### 14.2. Normal messages không bảo đảm FIFO toàn hệ thống

RocketMQ **normal topic** phù hợp bài cơ bản, nhưng nhiều outbox rows được relay song song có thể **đến consumer khác thứ tự**. Không được giả định rằng `order.created` luôn tới trước `order.cancelled` chỉ vì chúng được ghi ở cùng bảng. Giải pháp:

1. Consumer idempotent và **business state machine** cho phép xử lý bất đồng bộ theo trạng thái/counter.
2. Thêm **aggregate version/sequence** vào event, kiểm tra expected transition và giữ pending khi thấy event đến trước dữ liệu phụ thuộc.
3. Nếu thật sự cần FIFO trên cùng aggregate, cân nhắc **RocketMQ ordered topic** và `MessageGroup=orderId` với trade-off throughput/head-of-line blocking, đồng thời xác minh loại message/topic và SDK theo cấu hình được hỗ trợ.
4. Không hứa **global ordering** giữa mọi orders, nhiều topics hoặc nhiều producer.

### 14.3. Một event không nhất thiết chỉ có một consumer group

Cùng `order.created` có thể được **fulfillment**, **analytics** và **notification** groups nhận độc lập. Mỗi group cần **ledger namespace riêng** và SLO riêng; duplicate suppression của fulfillment không nên chặn analytics. Nếu dùng một RDS `processed_events`, primary key `(consumer_name,event_id)` cho phép nhiều consumer responsibilities mà không xung đột.

## 15. Cấu hình Spring Boot và bảo vệ connection pools

### 15.1. Các dependency tối thiểu

Ví dụ Maven declarations, **không pin bừa version**: Spring Boot BOM, MySQL Connector/J và phiên bản RocketMQ Java SDK được chọn theo tài liệu hỗ trợ:

```xml
<!-- Trích phần dependencies của một project Spring Boot 3.
     Spring Boot BOM và RocketMQ SDK version phải được pin riêng. -->
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
  </dependency>
  <dependency>
    <groupId>com.mysql</groupId>
    <artifactId>mysql-connector-j</artifactId>
    <scope>runtime</scope>
  </dependency>
  <dependency>
    <groupId>org.apache.rocketmq</groupId>
    <artifactId>rocketmq-client-java</artifactId>
    <version>${rocketmq.sdk.version}</version>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>
</dependencies>
```

Nếu chọn `rocketmq-v5-client-spring-boot-starter`, không đồng thời tạo client beans trùng lặp mà không kiểm soát ownership. Kiểm tra JDK/SDK support và Maven dependency tree trước khi build. Tài liệu chính thức khuyến nghị **gRPC SDK cho dự án mới**, nhưng cluster/version/endpoint phải khớp.

### 15.2. Application config mẫu

```yaml
spring:
  datasource:
    url: ${ORDERS_JDBC_URL}
    username: ${ORDERS_DB_USER}
    password: ${ORDERS_DB_PASSWORD}
    hikari:
      maximum-pool-size: 16
      minimum-idle: 2
      connection-timeout: 3000
      validation-timeout: 2000
  jpa:
    hibernate:
      ddl-auto: none

order:
  outbox:
    poll-interval-ms: 1000
    batch-size: 50
    lease-seconds: 30
    max-attempts-before-review: 20
  mq:
    endpoint: ${ROCKETMQ_GRPC_ENDPOINT}
    topic: order-events
    group: fulfillment-staging

management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
```

**Giải thích:**

- `${...}` trong template này sẽ là cú pháp **Spring environment placeholder** trong file thực tế; không đặt mật khẩu thật trong file.
- Các giá trị Hikari, relay interval, batch size và max attempts là **mẫu staging**; phải đo tổng kết nối của API+relay+worker so với limit RDS.
- Với Spring JDBC không dùng JPA, `spring.jpa.hibernate.ddl-auto` không điều khiển migration. Nếu dùng Flyway, schema migration chỉ chạy trong pipeline được phê duyệt.
- Đường actuator chỉ expose trong private network hoặc có authentication; cấu hình **liveness** phản ánh process còn sống, **readiness** có thể phản ánh khả năng nhận traffic nhưng không restart app liên tục vì RocketMQ tạm outage.
- Khi có TLS/SASL/instance authentication, SDK phải cấu hình theo endpoint và chính sách secret đúng sản phẩm, không hardcode root AccessKey trong YAML.

### 15.3. Connection budget cho ACK

Giả định RDS cho phép **300 app connections khả dụng**, 6 API Pods + 4 workers + 2 relays, mỗi process `maximumPoolSize=16`:

```text
upper_bound_connections =
  (6 + 4 + 2) × 16 = 192

Nếu HPA tăng API lên 14 và workers lên 10:
  (14 + 10 + 2) × 16 = 416
  => vượt budget RDS của ví dụ trước overhead khác.

Không tăng worker replicas để rút backlog trước khi
kiểm tra giới hạn RDS, slow SQL, pool pending và locks.
```

Thực tế không phải Pod nào cũng dùng full pool, nhưng **maximum potential demand** là guardrail quan trọng. Cần reserved connections cho DBA/backup/migrations, database proxy nếu dùng và headroom khi failover.

## 16. Triển khai trên ACK/ECS và quản lý trạng thái

### 16.1. Gợi ý Kubernetes deployment cho relay

Đây là fragment **Deployment chỉ để học**, đã có ServiceAccount và image trong cluster staging. Cần điền namespace, images và secret bindings đúng môi trường:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: outbox-relay
  namespace: order-staging
  labels: {app: outbox-relay}
spec:
  replicas: 2
  selector:
    matchLabels: {app: outbox-relay}
  template:
    metadata:
      labels: {app: outbox-relay}
    spec:
      serviceAccountName: outbox-relay
      terminationGracePeriodSeconds: 40
      containers:
        - name: relay
          image: <approved-acr-repo>/outbox-relay@sha256:<digest>
          imagePullPolicy: IfNotPresent
          env:
            - name: ROCKETMQ_GRPC_ENDPOINT
              valueFrom:
                secretKeyRef:
                  name: order-runtime-config
                  key: rocketmq-endpoint
            - name: ORDERS_JDBC_URL
              valueFrom:
                secretKeyRef:
                  name: order-runtime-config
                  key: jdbc-url
          resources:
            requests: {cpu: "200m", memory: "256Mi"}
            limits: {cpu: "1000m", memory: "768Mi"}
          startupProbe:
            httpGet: {path: /actuator/health/liveness, port: 8080}
            failureThreshold: 30
            periodSeconds: 3
          readinessProbe:
            httpGet: {path: /actuator/health/readiness, port: 8080}
            periodSeconds: 10
          livenessProbe:
            httpGet: {path: /actuator/health/liveness, port: 8080}
            periodSeconds: 10
          ports:
            - containerPort: 8080
```

**Fragment này chưa áp dụng được nguyên xi:** tên registry/digest là placeholder, secret objects chưa được cấp, read-only root filesystem/network policy/PodSecurityContext cần bổ sung, và application phải có actuator HTTP server. **Không lưu giá trị DB password trong plain Git Secret manifest**; cấp qua Secrets Manager/operator và IAM/RAM role phù hợp. Nếu không có actuator trong relay, định nghĩa probes phản ánh process riêng, không “copy” readiness API một cách máy móc.

### 16.2. Mỗi thành phần scale khác nhau

| Workload | Scale theo | Không nên làm |
| --- | --- | --- |
| `order-api` | HTTP RPS/p95, CPU, memory và RDS connection budget | Scale tới vô hạn vì response latency do RDS |
| `outbox-relay` | Oldest pending age, due pending count, send success/second | Tăng quá mức gây broker throttling hoặc DB lock contention |
| `fulfillment-worker` | RocketMQ lag/lag age, processing throughput và DB/OSS capacity | HPA CPU khi bottleneck là IO; scale vượt queue/MessageGroup parallelism |
| `invoice-worker` | Outbox age, OSS throughput và external rate limits | Retry PUT/email không có idempotency |
| `RDS` | IOPS, QPS, CPU, locks, storage và connections | Nâng tier như giải pháp đầu tiên cho query/index lỗi |

HPA/KEDA/external metrics adapter chỉ scale theo **RocketMQ lag** khi đã có metrics integration hợp lệ; không coi đây là native HPA metric mặc định. Với production, chốt min replicas/multi-AZ, PodDisruptionBudget và rollout headroom phù hợp SLO.

### 16.3. Liveness, readiness và shutdown

- **Liveness:** process/event loop không bị deadlock; không gắn trực tiếp với trạng thái mỗi downstream dependency.
- **Readiness:** API có thể tạm rời ALB nếu không nhận request an toàn. Worker/relay không nhất thiết cần một Service public.
- **Graceful shutdown:** dừng nhận task mới, cho transaction hiện tại commit/rollback, attempt ACK phù hợp timeout; relay ngừng claim mới, release/expire lease hợp lý.
- **Pod bị SIGKILL:** mất ACK hoặc lease có thể tạo duplicate; thiết kế phải đúng ngay cả khi không có graceful shutdown.
- **Multi-zone:** ưu tiên phân tán replicas nếu yêu cầu độ tin cậy, nhưng không tuyên bố một RDS instance đơn là DR đa vùng.

## 17. CI/CD và các gate chất lượng

### 17.1. Pipeline gợi ý

```mermaid
flowchart TD
    PR["Pull Request + schema/event review"] --> TEST["Unit + integration + idempotency tests"]
    TEST --> SCAN["SCA/container scan/secret scan"]
    SCAN --> BUILD["Build Java + ACR image by digest"]
    BUILD --> STAGE["Deploy ACK staging"]
    STAGE --> FAULT["Crash-window + broker outage drills"]
    FAULT --> GATE{"SLO + invariants pass?"}
    GATE -->|No| FIX["Fix/retest, no promotion"]
    GATE -->|Yes| APPROVE["Approval + backup/rollback"]
    APPROVE --> CANARY["Canary production rollout"]
    CANARY --> VERIFY["Observe outbox/lag/DB/business"]
```

### 17.2. Review đặc biệt khi sửa schema/event

1. Thay đổi DDL có được chạy **trước** version consumer/producer yêu cầu field mới không?
2. Event V2 có được consumer V1 xử lý theo policy, hoặc đã rollout consumer trước?
3. Dedupe/unique constraints có bị bỏ trong migration không?
4. Relay `lease_until` và `retry` có bị đổi khiến double-send/poison storm?
5. ACK autoscaling/maxPoolSize có vượt RDS connection limit?
6. Rollback app cũ vẫn đọc schema mới hoặc cần fix-forward?
7. DLQ retention, audit và data reconciler có chạy sau rollout không?

**Không đảo rollback bằng cách xóa outbox pending** hoặc chạy `DROP TABLE processed_events` để “reset” bài demo. Điều này làm mất bảo vệ và gây lỗi khó phát hiện khi broker redeliver sau đó.

## 18. Observability: một event đi qua bốn lớp

### 18.1. Instrumentation tối thiểu

Một event đi từ HTTP đến fulfillment nên có:

- `requestId` ở gateway.
- `orderId`, `eventId` và `aggregateId` trong DB/outbox.
- `messageId` broker của từng send attempt (có thể nhiều ID cho một `eventId`).
- `consumerName`, `attempt/retryCount`, `processingLatencyMs` và kết quả transaction.
- `traceId/spanId` khi dùng OpenTelemetry/ARMS; không coi mọi async span là cùng trace nếu propagation chưa được cấu hình.
- `shipmentId` hoặc external idempotency key ở downstream.
- `environment, region, instance/topic/group, imageDigest` cho điều tra.

### 18.2. Structured log ví dụ

```json
{
  "timestamp": "2026-11-29T10:15:00Z",
  "environment": "staging",
  "service": "fulfillment-worker",
  "topic": "order-events",
  "consumerGroup": "fulfillment-staging",
  "eventId": "evt-lab-0001",
  "orderId": "ord-lab-101",
  "brokerMessageId": "redacted-example",
  "outcome": "deduplicated",
  "dbCommitted": true,
  "brokerAckIntent": "SUCCESS",
  "processingMs": 28,
  "traceId": "sample-trace",
  "errorCode": null
}
```

**Đừng khẳng định log `brokerAckIntent=SUCCESS` chứng minh broker nhận ACK**; ở đó chỉ nói listener **định trả** SUCCESS. Dùng RocketMQ message trace/delivery stats để kiểm tra broker thực nhận kết quả. Log không chứa request body/payment/AccessKey/DB credentials.

### 18.3. Các metrics bắt buộc

| Metric tự đo/CloudMonitor | Ý nghĩa và nguồn | Điều tra khi |
| --- | --- | --- |
| `order_requests_total{status}` | API success/conflict/error rate | 5xx hoặc duplicate key mismatch tăng |
| `order_accept_latency_seconds` | HTTP accept p95/p99 từ ARMS | DB chậm, pool full |
| `outbox_due_pending_count` | SQL query theo status/next_attempt | Relay ngừng hoặc broker lỗi |
| `outbox_oldest_unpublished_age_seconds` | Thời gian từ event tạo tới PUBLISHED/quarantine | Message bị kẹt lâu |
| `outbox_publish_attempts_total{result}` | Gửi thành công/lỗi/unknown | Broker throttling/auth/network |
| `outbox_lease_expired_total` | Số claim hết hạn | Relay crash/hung hoặc lease quá ngắn |
| `rocketmq_consumer_lag` | ConsumerLag/ready+inflight | Consumer processing không theo kịp |
| `rocketmq_consumer_lag_time` | Oldest unprocessed age | SLO delivery đang hỏng |
| `consumer_attempts_total{result}` | Success/retry/deduplicated/quarantined | Lỗi code/retry storm |
| `shipment_duplicates_prevented_total` | Unique ledger/business-key collisions | Redelivery tăng hoặc producer phát lặp |
| `shipments_created_total` | Completed valid business work | Lag về 0 mà vẫn không có fulfillment |
| `dlq_incoming_total` | Message vào DLQ | Poison event, retry policy |
| `hikaricp_connections_pending` | RDS connection saturation | Scale worker quá mức |

**Cách đo outbox age đúng:** lọc `PENDING` và `CLAIMED`, loại `PUBLISHED` nhưng **đếm `QUARANTINED` riêng**. Khi only pending age về 0 nhưng quarantine có 100 events, không được kết luận mọi order đã được giao.

### 18.4. SQL queries chỉ đọc cho SRE

```sql
SELECT status, COUNT(*) AS rows_count
FROM outbox_events
GROUP BY status
ORDER BY status;

SELECT MIN(created_at) AS oldest_created_at,
       TIMESTAMPDIFF(SECOND, MIN(created_at), UTC_TIMESTAMP()) AS oldest_age_s
FROM outbox_events
WHERE status IN ('PENDING', 'CLAIMED');

SELECT COUNT(*) AS accepted_without_event
FROM orders o
LEFT JOIN outbox_events e
  ON e.aggregate_type = 'order'
 AND e.aggregate_id = o.id
 AND e.event_type = 'order.created'
WHERE e.id IS NULL;

SELECT COUNT(*) AS orders_without_shipment
FROM orders o
LEFT JOIN shipments s ON s.order_id = o.id
WHERE s.id IS NULL
  AND o.created_at < DATE_SUB(UTC_TIMESTAMP(), INTERVAL 5 MINUTE);
```

**Lưu ý:** query cuối là **phát hiện ứng viên** bị trễ, không khẳng định bug nếu workflow cho phép chờ hơn 5 phút; cần xét order status, event contract và business SLA. Các query trên có thể tốn IO khi bảng lớn: thêm indexes, dùng read replica/aggregated metrics và tối ưu scan interval theo RDS capacity. Bảng `orders` ở ví dụ chỉ có một event `order.created`; khi tích hợp event types khác phải chỉnh reconciliation rõ type/version.

### 18.5. Alert mẫu cho lab

| Điều kiện | Ngưỡng minh họa | Người nhận |
| --- | --- | --- |
| Oldest outbox chưa publish | > 60 s trong 3 lần đo | Backend + SRE |
| RocketMQ lag age | > 120 s khi có ingress | Messaging + SRE |
| Relay publish error | > 5% trong 5 phút có đủ mẫu | SRE |
| Quarantine hoặc DLQ tăng | > 0 cho event tạo đơn quan trọng | Business + developer |
| Shipment duplicate xác nhận | **Bất kỳ lỗi business duplicate nào** | Incident commander |
| API accepted nhưng không có outbox | **Bất kỳ bản ghi nào** | On-call DBA + backend |
| RDS pool pending | Liên tục trên threshold baseline | DBA/SRE |
| Missing telemetry | Không có heartbeat từ relay/worker | SRE, vì mất khả năng quan sát |

Ngưỡng là giả định đào tạo, **không phải default Alibaba Cloud**. Kết hợp dashboard RocketMQ với **SLS structured logs, ARMS traces và CloudMonitor metrics** để xác định broker/consumer/app/database nào đang lỗi.

## 19. Kịch bản fault injection để chứng minh thiết kế

### 19.1. Bài test bắt buộc

| Case | Cách tạo lỗi trên test | Kỳ vọng | Chứng cứ |
| --- | --- | --- | --- |
| **F1 — API rollback trước commit** | DB constraint/exception trong transaction tạo order | 0 order, 0 outbox | SQL và integration test |
| **F2 — API chết sau DB commit** | Fault hook chỉ trong staging trước HTTP response | 1 order, 1 outbox; retry cùng key trả order cũ | RDS rows, HTTP retry |
| **F3 — Broker unavailable** | Test proxy tạm chặn broker send chỉ ở relay staging | Outbox còn pending và retry backoff, không biến mất | Outbox age/attempt/error |
| **F4 — Broker nhận, relay chưa mark** | Test hook crash **ngay sau send receipt** | Có thể hai broker messages nhưng 1 shipment | RocketMQ message IDs + ledger |
| **F5 — Consumer DB commit, ACK mất** | Listener staging trả FAILURE một lần **sau khi handler commit** | Message redeliver, shipment/ledger chỉ 1 | Retry count + DB |
| **F6 — Hai API POST cùng key** | Client đồng thời gửi cùng payload | Một order ID, conflict không tạo thêm order | Unique constraint + HTTP |
| **F7 — Same key khác payload** | HTTP retry với item khác | 409, dữ liệu cũ không bị sửa | Order hash + HTTP |
| **F8 — Producer duplicate event IDs** | Publish E1 và E2 cùng orderId trong lab | Shipment unique constraint chặn business duplicate | DB errors/review |
| **F9 — Poison schema** | Event version unsupported vào topic test | Retry/quarantine/DLQ có audit, không im lặng discard | DLQ trace/counter |
| **F10 — Worker scale/restart** | Rolling restart một Pod trong ACK staging | Không mất order, có thể redelivery nhưng không tạo shipment trùng | ACK events + metrics |
| **F11 — Relay lease timeout** | Relay A dừng giữa send; B claim sau expiry | Duplicate tolerated, không stuck `CLAIMED` | Lease tokens + messages |
| **F12 — RDS slow** | Fake repository/DB staging giới hạn lock/IO | API/worker fail bounded, backlog có thể tăng nhưng recover | Pool/latency/age |

**Không thực hiện các fault hooks trên production có dữ liệu thật**. Chỉ bật bằng test-only flag, namespace, account và identity rõ ràng; hạn chế TTL, số lần, mức tải và có kill switch. Không yêu cầu tắt/đập broker/RDS toàn region để kiểm chứng.

### 19.2. Demo chi tiết F4: broker ACK thành công nhưng relay chưa cập nhật DB

1. Seed order O-101, outbox E-101 trong RDS staging.
2. Relay claim E-101, gửi RocketMQ và nhận `SendReceipt`.
3. **Tại test hook**, giả lập process crash trước câu `UPDATE outbox_events SET status='PUBLISHED'`.
4. Xác nhận outbox vẫn `CLAIMED`, sau lease expiry chuyển lại eligible.
5. Relay mới gửi **cùng eventId** E-101, có thể nhận broker message ID khác.
6. Consumer nhận một hoặc hai deliveries; xem `processed_events` có **một row** và `shipments` có **một row** cho order.
7. Khi relay mark thành công, outbox `PUBLISHED`; hệ thống báo duplicate attempt chứ không báo business corruption.
8. Ghi lại timestamps, request IDs và data checks.

**Kết luận mong đợi:** không thể đảm bảo chỉ một lần gửi network bằng mô hình này, nhưng đảm bảo **một trạng thái nghiệp vụ đúng** trong DB nhờ idempotent processing.

### 19.3. Demo F5: commit rồi mất ACK

1. Consumer xử lý E-101 và **commit RDS**.
2. Test-only listener trả `FAILURE` một lần hoặc giả lập kết nối mất trước khi trả SUCCESS.
3. RocketMQ redeliver theo retry policy; callback có thể ở Pod khác.
4. Bản redelivery chạm unique ledger, xác minh `processed_events` đã có và **return SUCCESS** như một no-op.
5. SQL chứng minh một shipment, một outbox tiếp theo; không có commit trùng.
6. Kiểm tra Dashboard/Message Trace phản ánh lần retry và successful consumption sau đó.

### 19.4. Unit tests và integration tests bắt buộc

- **JUnit 5:** canonical request hash, validate event version, status transitions, retry delay/backoff.
- **Spring Boot + MySQL Testcontainers:** atomic commit/rollback, unique HTTP key, concurrent API requests, transaction rollback khi outbox insert thất bại.
- **Repository concurrency test:** hai relay claim cùng batch, lease expire/renew, fencing token, stale worker update count = 0.
- **RocketMQ test instance/local broker:** send/receive, retry, consumer dedupe; không giả định Mockito test đủ chứng minh broker semantics.
- **Data reconciliation test:** anti-join orders-outbox; verify processed_events/shipments; khi DLQ có rows, dashboard phải cảnh báo.
- **Contract test:** consumer V1 đọc V2 additive event hoặc fail/quarantine có kiểm soát.
- **Load test:** API và relay/worker khi λ tăng, đảm bảo RDS và RocketMQ quota.

**Không bắt buộc có quyền cloud để viết unit/integration tests**, nhưng nếu chỉ chạy local broker/DB thì phải ghi mức kiểm thử là **local**, không “end-to-end trên Alibaba Cloud”.

## 20. Tính throughput, backlog và capacity

### 20.1. Công thức cơ sở

```text
lambda = số business events mới mỗi giây
mu = số business events được consumer COMMIT + ACK thành công mỗi giây

backlog_growth_rate ≈ max(0, lambda - mu)
# Đây là mô hình giản lược, chưa xét inflight/retry/ordered groups.

Nếu lambda = 120 event/s, mu = 90 event/s:
  backlog tăng ≈ 30 event/s
  sau 10 phút ≈ 18,000 event

Khi lỗi được sửa, mu = 180 event/s, lambda = 120 event/s:
  net drain ≈ 60 event/s
  lý thuyết cần 18,000 / 60 = 300 s = 5 phút.
```

Cần đo **successful business event completions** thay vì chỉ receive attempts. Với 100 events nhưng mỗi event retry 10 lần, broker delivery rate có thể 1.000 attempts mà số đơn hoàn thành vẫn chỉ 100.

### 20.2. Kế hoạch thử tải

1. Bắt đầu 10 event/s trong 10 phút, ghi baseline p95 và chi phí.
2. Tăng 30 → 60 → 120 event/s; đo `outbox_pending_age`, `RocketMQ ConsumerLag` và RDS connection pool.
3. Tạm tắt relay test-only 2 phút; tính outbox backlog tăng, rồi bật lại và đo catch-up.
4. Giảm throughput fulfillment để tạo broker backlog, quan sát lag age/ready/inflight.
5. Tăng worker replicas **từng bước** sau khi kiểm tra partition/queue parallelism, RDS/OSS QPS và resource limits.
6. Khi broker/RDS không khỏe, giữ producer rate/backpressure có kiểm soát; không nhân retries vô giới hạn.
7. Theo dõi SLO business, không chỉ HTTP accept p95.

### 20.3. Điểm nghẽn thường gặp

| Triệu chứng | Khả năng | Cách điều tra |
| --- | --- | --- |
| Outbox tăng, broker lag thấp | Relay/publisher chậm, RDS polling hoặc send lỗi | Pending age, send error, lease, RDS index |
| Outbox gần 0, broker lag tăng | Consumer chậm hoặc downstream lỗi | Consumer group metrics, RDS/OSS latency |
| Consumer CPU thấp, lag cao | Chờ DB/network, FIFO ordering hoặc group không online | Thread dumps, group status, connection pools |
| ACK rate tăng nhưng business count không tăng | Duplicate delivery/retry storm | Unique ledger, distinct event IDs |
| Gửi lặp ngay sau scale | Lease expiry và publisher concurrency | Lease token, send time, publish attempts |
| RDS connections tăng sau HPA | Pool size × Pods vượt budget | Hikari pending, RDS max connections |
| Oldest age cao nhưng lag count thấp | Một số event bị kẹt | Trace/message group head, poison event |
| HTTP 202 ổn nhưng fulfillment bị trễ | Không có async SLI/alert | Outbox/broker/worker metrics, status polling |

## 21. Quản lý lỗi, retry và Dead Letter Queue

### 21.1. Hai cơ chế retry độc lập

**Outbox relay retry** áp dụng khi **chưa nhận được send receipt hợp lệ** hoặc mark state thất bại; dữ liệu vẫn nằm trong RDS. **RocketMQ consumption retry** áp dụng sau khi broker đã nhận message và consumer trả failure/timeout. Không để cả hai cơ chế tạo retry storm bằng cách giảm delay về 0.

| Lỗi | Relay | Consumer |
| --- | --- | --- |
| RocketMQ endpoint unreachable | Retry bounded/backoff từ outbox | Không có gì để nhận |
| RDS down ở publisher | Không claim/mark được, job cảnh báo | Consumer cũng có thể không commit và trả failure |
| Consumer RDS timeout | Outbox có thể đã published | Return FAILURE, broker retry |
| Unsupported event version | Không nên publish event sai ngay từ đầu; quarantine nếu phát hiện | Fail/quarantine, DLQ retention và alert |
| Network timeout sau send | Retry cùng eventId vì unknown outcome | Dedupe nếu message được giao lặp |
| External service 503 | Không ảnh hưởng order.created relay trực tiếp | Work item/publisher riêng retry theo idempotency |

### 21.2. Dead-letter retention phải được bật đúng chủ đích

Theo tài liệu **ApsaraMQ for RocketMQ 5.x** cập nhật tháng 6/2026, **mặc định dead-letter messages không được lưu**, vượt retry count có thể bị discard; khi bật retention, message vào **một DLQ topic riêng** dưới dạng message mới với **message ID mới**. **User-defined payload/properties** vẫn giữ để truy eventId theo contract. Cần:

- Bật **Retain Dead-letter Messages** ở đúng consumer group nếu muốn quản lý thất bại sau retry.
- Không dùng chính topic gốc làm dead-letter topic, tránh vòng lặp.
- Dùng **consumer group riêng** cho DLQ audit/replay, không dùng group fulfillment chính.
- Mỗi DLQ record có owner, attempt history, eventId, lỗi, deadline và phương án replay.
- Test cách SDK/edition áp dụng retry policy, không dùng giá trị default 16 như bảo đảm cho mọi client/protocol.
- Khi replay, gửi **eventId cũ** theo policy để ledger có thể dedupe, hoặc dùng correction event **mới** nếu nghiệp vụ thật sự yêu cầu một hành động khác và có review.

### 21.3. Poison message workflow

```mermaid
flowchart TD
    M["Receive event"] --> V{"Schema/version/business valid?"}
    V -->|Yes| P["Process transaction idempotently"]
    P -->|Success| ACK["Return SUCCESS"]
    P -->|Transient failure| RETRY["Return FAILURE, broker retry"]
    V -->|No| QUAR{"Durable quarantine possible?"}
    QUAR -->|Yes| KEEP["Store metadata/payload securely + owner + audit"]
    KEEP --> ACK
    QUAR -->|No| RETRY
    RETRY --> DLQ["DLQ after policy if retention enabled"]
    DLQ --> FIX["Fix event/consumer, reviewed replay"]
```

Không trả SUCCESS cho invalid event nếu **quarantine chưa commit bền vững**. Nếu poison event bị bỏ qua có thể làm fulfillment thiếu vĩnh viễn; phải có reporting để business owner chấp nhận hoặc sửa/replay. Không replay DLQ hàng loạt vào production khi chưa xử lý root cause.

## 22. Bảo mật và kiểm soát quyền

### 22.1. Ba loại credentials không được trộn

1. **Database credentials:** `order-api`/relay/consumer có các quyền SQL tối thiểu; tài khoản migration/DBA tách khỏi ứng dụng.
2. **RocketMQ credentials:** endpoint, instance permissions, topic send/consume group và cơ chế auth theo loại instance/đường VPC/public. Không đưa username/password/AccessKey vào message hoặc image.
3. **Alibaba Cloud IAM/RAM:** quyền ACK/ECS/ACR/KMS/Secrets Manager, SLS/CloudMonitor, quyền vận hành. Dùng RAM roles/temporary credentials hoặc RRSA trên ACK khi khả thi.

### 22.2. Security checklist

- VPC private connectivity giữa ECS/ACK, RDS và RocketMQ; Security Groups hẹp, không mở MySQL public `0.0.0.0/0`.
- TLS/credential provider đúng SDK và instance mode, không giả định “VPC thì luôn không cần credentials”.
- RDS backup encryption/retention, KMS key access và recovery plan; secrets xoay được mà không làm relay mất kết nối đột ngột.
- Topic/consumer group, DLQ và data visibility phân quyền; bảo vệ payload, message traces, SLS logs, dashboards theo least privilege.
- Dedupe/Idempotency-Key phải nằm trong tenant scope, giới hạn request rate và key entropy/length.
- SQL queries dùng parameterized statements, validate JSON payload/schema, không deserialise đối tượng tùy ý từ message.
- ACR image scan, image digest pinning, non-root/container security, NetworkPolicy và ACK RBAC.
- Rate limit/quota chống message flood, tránh attacker đẩy quá nhiều events qua public HTTP.
- ActionTrail/Git/audit: ai sửa topic retry, DLQ retention, RAM policies, RDS accounts hoặc ACK deployment.
- DLQ retention phải tương thích yêu cầu bảo vệ dữ liệu; không lưu PII vô thời hạn chỉ để debug.

## 23. Độ tin cậy, backup, rollback và phục hồi

### 23.1. Backup nào bảo vệ được điều gì?

| Nguồn | Backup/DR | Điều không bảo đảm |
| --- | --- | --- |
| **RDS** | Data backup + PITR theo engine/config | RDS recovery không tự dựng RocketMQ group/topic hoặc restore ACK |
| **RocketMQ** | Retention/retry/DLQ theo service/edition | Queue retention không thay thế backup business database |
| **OSS invoice** | Versioning/Cloud Backup tùy nhu cầu | Object backup không tự rollback order DB |
| **Application** | Git SHA, ACR digest, Kubernetes manifests | Git không chứa bytes RDS/outbox |
| **Secrets/KMS** | Quản lý key/identity recovery | Có ciphertext mà thiếu key có thể không restore được |
| **Logs/metrics** | SLS/CloudMonitor/ARMS retention | Trace không phải bản sao transaction nghiệp vụ |

Đặc biệt, khi restore RDS về thời điểm cũ, có thể **outbox rows trở lại trạng thái PENDING dù message đã được gửi trước đó**. Điều này tạo replay, nhưng consumer ledger cũng có thể bị rollback về thời điểm cũ. Vì thế **RPO/RTO và restore checkpoint** của data layer phải được thiết kế cùng với **business reconciliation**, external side effects, message retention và idempotency phía provider. Không thể hứa exactly-once sau PITR chỉ bằng bảng ledger.

### 23.2. Rollback ứng dụng không phải rollback dữ liệu

Nếu một bản consumer mới sai, có thể **rollback code** qua GitOps khi schema/event còn tương thích và **giữ RDS/outbox data**. Không reset consumer progress hoặc xóa processed-events ledger. Nếu một migration thay schema không backward compatible, cần **expand–migrate–contract** và bản release tương thích trong rollback window.

### 23.3. Kế hoạch ứng cứu khi mất broker lâu

1. Giữ order API ở chế độ chấp nhận **chỉ khi RDS/outbox đủ sức lưu an toàn**, giới hạn rate theo budget/capacity.
2. Theo dõi disk/DB storage và oldest pending age, vì outbox backlog có thể tăng hàng triệu rows.
3. Dừng relay retry storm bằng exponential backoff và circuit breaker; không mark published giả.
4. Kiểm tra broker endpoint, RAM/auth/quotas, VPC connectivity, region.
5. Sau khi broker hồi phục, ramp relay slowly, đo throttling, consumer lag và RDS/OSS downstream.
6. Đối soát business event IDs với orders và shipments; review DLQ.
7. Nếu backlog đe dọa hết storage/retention, kích hoạt incident và kế hoạch data retention/capacity, không xóa pending outbox.

## 24. Chi phí và FinOps cho kiến trúc asynchronous

### 24.1. Các hạng mục chi phí

- **ACK/ECS:** API/relay/consumer Pods/nodes, cluster management fee nếu loại cluster có tính phí.
- **RDS:** orders/outbox/ledger/shipment storage, IO, query polling/index, backups và log retention.
- **RocketMQ:** instance edition/spec, messages/throughput/storage/requests, trace và DLQ theo pricing hiện hành.
- **VPC/network:** ALB/NAT/EIP/egress, dữ liệu cross-zone/region nếu có.
- **Observability:** SLS ingest/index/storage, ARMS spans, CloudMonitor paid features.
- **OSS:** invoice objects, request charges, versioning và storage classes.
- **SRE/DR:** staging, load tests, fault drills, backups, on-call và reconciliation.

### 24.2. Công thức unit cost

```text
monthly_TCO =
  broker_bill + compute_bill + RDS_bill
  + network + observability + backup_and_security
  + allocated_operations_cost

unit_cost_per_1000_valid_orders =
  monthly_TCO / valid_completed_orders × 1000

retry_amplification =
  delivery_attempts / distinct_business_event_ids

net_backlog_drain =
  successful_business_event_processing_rate - new_business_event_rate
```

Không dùng số request/receive attempts làm denominator duy nhất vì duplicate traffic có thể làm cost/request **đẹp giả** hoặc làm hóa đơn tăng mà không tạo doanh thu. Kiểm tra bill trong **Expenses and Costs**, dùng resource tags/financial units và báo cáo **planned vs actual**; không tự khẳng định đơn giá USD khi chưa có báo giá theo region/edition.

### 24.3. Guardrails khi scale

- Max replicas/node pool, per-process RDS pool, relay batch size/concurrency, broker quota.
- Rate limits của producer, backoff, DLQ size và lưu lượng replay.
- SLS log sampling/retention đã review, không log raw payload.
- Budget alerts và inventory cleanup TTL cho test resources.
- Kiểm tra **consumer lag age và SLA** trước khi mua thêm nodes; nếu một ordered MessageGroup bị kẹt, scale có thể không hiệu quả.

## 25. Runbook vận hành thường gặp

### 25.1. R1 — API 202 nhưng đơn không có shipment

1. Lấy `orderId`, `eventId`, UTC time và release SHA từ API/DB, không thu raw PII.
2. Kiểm tra order và outbox tồn tại trong cùng RDS schema, `status`/`attempt_count`/`next_attempt_at`.
3. Nếu outbox `PENDING` lâu: kiểm tra relay Pod, RDS connection, broker send errors, lease expiry.
4. Nếu `PUBLISHED`: tìm RocketMQ message trace bằng message ID hoặc event key; xem group/consumer lag/DLQ.
5. Nếu consumer nhận nhưng shipment không có: xem lỗi RDS/validation, transaction rollback hoặc poison version.
6. Nếu ledger có processed event nhưng shipment không có: nghi invariant violation, kiểm tra transaction design, restore/reconciliation, escalate.
7. Sửa nguyên nhân, cho retry/replay theo ticket, xác minh một shipment và trạng thái order nhất quán.

### 25.2. R2 — Consumer tạo shipment trùng hoặc side effect ngoài lặp

1. **Containment:** dừng đúng worker/consumer group liên quan nếu duplicate ảnh hưởng khách hàng/chi phí; không xóa broker data.
2. Thu `eventId, orderId, brokerMessageId, consumer attempt, imageDigest` và transactions liên quan.
3. Xác định producer gửi nhiều events hay broker redeliver cùng event.
4. Kiểm tra `processed_events`, unique key shipment, commit order/ACK, external idempotency status.
5. Với side effect đã xảy ra ở ngoài DB, tính compensation/refund/contact theo business policy, không giả định rollback SQL có thể thu hồi email/thanh toán.
6. Triển khai fix có test F4/F5, replay theo batch nhỏ, xác minh không có side effect trùng mới.

### 25.3. R3 — Backlog outbox tăng sau broker outage

1. Xem `outbox_oldest_unpublished_age_seconds` và pending/claimed/quarantine counts.
2. Kiểm tra RocketMQ endpoint, network, authentication, quota và SDK errors.
3. Kiểm tra relay workers online, RDS/lock contention, claim batch và backoff.
4. Sau khi broker ổn định, tăng relay throughput **theo bậc**, đo send receipts và RDS/network.
5. Theo dõi RocketMQ consumer group lag; **không đẩy ồ ạt** khi consumers/downstream còn lỗi.
6. Reconcile toàn bộ `order.created` thiếu delivery/shipments theo cutoff đã xác định.

### 25.4. R4 — Poison event trong DLQ

1. Không reset offset/delete DLQ; xác minh **retention và owner**.
2. Xem event contract/schema version, business ID, exception, retry count và payload được bảo vệ.
3. Sửa consumer/transform event theo change ticket và chạy integration tests.
4. Replay **một event canary**, giữ eventId nếu vẫn là cùng logical event; ledger quyết định skip hay process.
5. Theo dõi shipment/invoice ledger và alert; mở rộng batch khi kết quả đúng.
6. Lưu mapping original DLQ message ID → replay message ID → eventId để audit.

### 25.5. R5 — Scale-out khiến DB lỗi

1. Xem tổng Pods, `HikariCP maximumPoolSize`, RDS sessions và lock/query time.
2. Giảm tốc độ retry/relay/concurrency, bảo vệ DB thay vì chỉ tăng Pods.
3. Kiểm tra indexes của outbox queries và processed-events lookup, DB CPU/IOPS.
4. Tối ưu SQL/batch/transaction duration; tăng RDS capacity nếu có bằng chứng cần thiết.
5. Đo lại throughput **successful business events**, oldest age và cost/order.

## 26. Kế hoạch thực hiện capstone theo mốc

### Mốc 1 — Thiết kế và tạo nền tảng

**Đầu vào:** đề bài, sandbox account, bộ dữ liệu giả. **Việc làm:** architecture diagram, event contract, threat model, RDS schema migrations, network/credential plan, CI pipeline và skeleton. **Sản phẩm:** ADR giải thích vì sao chọn outbox, resource inventory và test plan F1–F12.

**Gate:** review được contract, credentials không hardcode, broker topic Normal và group đúng, schema unique/index đầy đủ.

### Mốc 2 — API + local transaction

**Việc làm:** triển khai `POST/GET`, idempotency key/hash và atomic order/outbox. Chạy F1, F2, F6, F7 cùng load nhỏ. **Sản phẩm:** API demo và DB snapshots/report có một order + một event.

**Gate:** 0 order committed không có outbox; retry cùng key không tạo order trùng, conflict trả đúng response.

### Mốc 3 — Relay + consumer

**Việc làm:** claim/lease/retry/mark, RocketMQ normal message gRPC, PushConsumer, processed ledger, unique shipment. Chạy F3, F4, F5, F8, F11. **Sản phẩm:** message traces, logs và báo cáo chứng minh duplicate business count = 0.

**Gate:** restart, broker outage và lost ACK đều không làm mất logical order hoặc tạo shipment trùng.

### Mốc 4 — Vận hành và nghiệm thu

**Việc làm:** deploy ACK/ECS staging, cấu hình ARMS/SLS/CloudMonitor, kiểm thử F9/F10/F12, load 10–120 event/s, DLQ và replay, runbooks R1–R5, backup/DR tabletop, cost report.

**Gate:** các SLO lab đạt hoặc có finding/known limitation được ghi rõ; runbook khôi phục có evidence; có cleanup và owner.

## 27. Bộ sản phẩm phải nộp và thang điểm đánh giá

### 27.1. Artifacts

| Artifact | Yêu cầu tối thiểu |
| --- | --- |
| **Kiến trúc & ADR** | Sơ đồ, ranh giới transaction, lý do chọn outbox/normal message và điểm có thể duplicate |
| **Mã ứng dụng** | Order REST API, outbox relay và fulfillment consumer, xác thực/validation |
| **Migrations** | DDL RDS MySQL + indexes/unique constraints và schema evolution plan |
| **Event contract** | Envelope JSON, versioning, IDs, backward compatibility |
| **Test report** | F1–F12 với PASS/FAIL/INCONCLUSIVE, dữ liệu test, timestamps và proof |
| **Observability** | Metrics outbox/lag/retry/DLQ/shipments, structured logs/traces, alerts |
| **Deploy** | ACK/ECS staging manifests/IaC, secret handling, image digest và rollback |
| **Operations** | Runbook R1–R5, DLQ replay, cleanup/DR và incident ownership |
| **FinOps** | Resource inventory, giả định tải, pricing nguồn, cost/valid order và budgets |
| **Demo/video/README** | Các bước chạy lại, thông tin version, môi trường thử và giới hạn |

### 27.2. Rubric 100 điểm

| Nhóm | Điểm | Yêu cầu |
| --- | ---: | --- |
| Architecture + event contract | 10 | Transaction boundary, producer/consumer roles, envelope/version |
| RDS schema và HTTP idempotency | 15 | Unique keys, atomic order/outbox, 409 conflict, tests |
| Relay reliability/concurrency | 20 | Lease/fencing, retry, unknown outcome, safe restart |
| Consumer idempotency | 20 | DB transaction + ACK after commit, duplicate prevention |
| Fault injection và test evidence | 15 | F1–F12 ưu tiên F2/F4/F5, report có measured proof |
| Observability + runbooks | 10 | Backlog/lag age, DB health, DLQ/replay/alerts |
| Security + deployment + cost | 10 | Private network, secrets, resource limits, billing/cleanup |
| **Tổng** | **100** | |

**Điều kiện không thể bỏ qua:** dù tổng điểm cao, bài **không đạt yêu cầu độ tin cậy** nếu có lỗi xác nhận đơn không lưu outbox, consumer ACK trước DB commit dẫn tới mất dữ liệu, hoặc duplicate side effects nguy hiểm trong kịch bản được yêu cầu. Chỉ được báo “end-to-end trên Alibaba Cloud” nếu đã thực sự chạy với tài nguyên đó; local demo phải ghi local.

### 27.3. Báo cáo nghiệm thu mẫu

```yaml
# Dữ liệu minh họa, KHÔNG phải kết quả đã đo.
project: order-platform-outbox
module: CLOUD_PROVIDERS_ALIBABA
environment: staging
runtime: ACK
db: RDS-MySQL
broker: ApsaraMQ-RocketMQ-5x
sdk_protocol: grpc
git_sha: "<approved-commit>"
image_digest: "<approved-sha256>"
test_data: "synthetic-only"
scenarios:
  F1_atomic_rollback: NOT_RUN
  F2_commit_then_api_crash: NOT_RUN
  F3_broker_unavailable: NOT_RUN
  F4_broker_ack_then_relay_crash: NOT_RUN
  F5_db_commit_then_consumer_ack_lost: NOT_RUN
  F6_concurrent_idempotency_key: NOT_RUN
  F7_key_payload_conflict: NOT_RUN
  F8_two_events_same_order: NOT_RUN
  F9_poison_and_DLQ: NOT_RUN
  F10_ack_restart: NOT_RUN
  F11_lease_expiry: NOT_RUN
  F12_rds_slow: NOT_RUN
measured:
  valid_orders: null
  accepted_without_outbox: null
  duplicate_shipments: null
  max_outbox_pending_age_seconds: null
  max_rocketmq_lag_age_seconds: null
  recovery_seconds: null
status: "DRAFT - MUST REPLACE WITH ACTUAL EVIDENCE"
approvers: [backend-owner, database-owner, sre]
```

Chỉ chuyển `NOT_RUN` thành `PASS` khi có log/SQL/test report tương ứng. Không tự suy **“0 duplicate”** nếu chưa có đủ sự kiện, concurrency và fault injection.

## 28. Câu hỏi bảo vệ đồ án

1. Tại sao API không publish RocketMQ trực tiếp sau commit?
2. Một order được lưu nhưng relay chết: bằng chứng nào chứng minh event không bị mất?
3. Broker đã nhận, relay chưa cập nhật `PUBLISHED`: vì sao không thể bảo đảm chỉ một message vật lý?
4. `eventId` và `messageId` khác nhau thế nào, dùng ID nào để idempotency?
5. Nếu cùng `Idempotency-Key` nhưng payload khác, API phải xử lý thế nào?
6. Tại sao cần unique constraint ở cả `processed_events` và `shipments.order_id`?
7. Khi consumer đã commit shipment rồi broker ACK thất bại, chuyện gì xảy ra sau redelivery?
8. Một email đã gửi nhưng worker chết trước commit ledger: vì sao outbox/DB transaction chưa đủ bảo đảm exactly-once email?
9. Hai relay claim một row trong lúc lease của worker đầu vừa hết: điều gì ngăn mất message, điều gì gây duplicate?
10. Vì sao không giữ `SELECT ... FOR UPDATE` lock trong suốt RocketMQ network call?
11. Normal topic khác ordered topic thế nào và khi nào cần MessageGroup?
12. Một bản event V2 thêm field mới có thể phá consumer V1 trong trường hợp nào?
13. Làm sao đo độ trễ end-to-end nếu consumer chỉ thấy message khi broker giao?
14. Vì sao outbox pending count = 0 không đủ khẳng định mọi order được fulfillment?
15. Nếu DLQ retention mặc định tắt, điều gì xảy ra sau khi vượt retry limit?
16. Khi backlog tăng, nên scale relay hay consumer? Cần nhìn metric gì để quyết định?
17. Có thể đạt zero RPO khi RDS được PITR tới điểm cũ nhưng broker vẫn giữ message mới hơn không?
18. Cần những dữ liệu nào để tính cost/1.000 đơn hàng **hoàn tất hợp lệ**?
19. Vì sao không dùng một biến cache trong mỗi Pod để chống duplicate HTTP requests?
20. Những thông tin nào buộc phải ghi trong báo cáo để phân biệt demo staging, local và production?

## 29. Nguồn tài liệu chính thức để triển khai

- [Alibaba Cloud RocketMQ 5.x — Version guide, gRPC vs Remoting](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/release-notes-10): chọn SDK `rocketmq-client-java` và starter tương ứng.
- [RocketMQ 5.x — Normal messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/normal-messages): message type, topic, gRPC producer/consumer examples.
- [RocketMQ 5.x — Java SDK samples](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/sample-code): links tới ví dụ producer/PushConsumer/SimpleConsumer.
- [RocketMQ 5.x — Consumer types](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumer-types): ACK semantics, SDK-managed retries và invisible duration.
- [RocketMQ 5.x — Message sending retry/throttling](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/sending-retry-and-throttling): send errors/unknown outcomes và quota.
- [RocketMQ 5.x — Consumption retries](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumption-retries): retry state machine, group policy, max retry.
- [RocketMQ 5.x — Dead-letter messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/dead-letter-messages): retention mặc định, DLQ topic và nguyên tắc replay.
- [RocketMQ 5.x — Message traces](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/message-traces): send/consume attempts, outcome và tracing IDs.
- [RocketMQ 5.x — Observability](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/observability/): metrics, traces và logs.
- [RocketMQ 5.x — Best practices for SLA](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/use-cases/best-practices-for-cloud-message-queue-rocketmq-5-x-based-on-sla): producer retry, consumer idempotency và message retention.
- [ApsaraDB RDS for MySQL — Documentation](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/): database, connections, backup và performance.
- [ACK — Documentation](https://www.alibabacloud.com/help/en/ack/): deployments, node pools, security và networking.
- [CloudMonitor — Overview](https://www.alibabacloud.com/help/en/cms/product-overview/what-is-cloudmonitor): alarms, product metrics.
- [ARMS — Product overview](https://www.alibabacloud.com/help/en/arms/product-overview/what-is-arms): Java tracing/monitoring và observability.
- [Simple Log Service — Documentation](https://www.alibabacloud.com/help/en/sls/): structured logs, retention và analysis.
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): local transaction và propagation.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): environment variables/config và secrets.
- [MySQL 8.0 — InnoDB Locking Reads](https://dev.mysql.com/doc/refman/8.0/en/innodb-locking-reads.html): `FOR UPDATE SKIP LOCKED` và concurrency caveats.
- [Testcontainers — MySQL module](https://java.testcontainers.org/modules/databases/mysql/): integration test local database.

*Tài liệu capstone này thuộc module `CLOUD_PROVIDERS_ALIBABA`, tham khảo các nguồn Alibaba Cloud và thư viện liên quan đến **29/11/2026**. Những đoạn Java/YAML/SQL là ví dụ có giải thích giới hạn, chưa thay thế một repository ứng dụng đã build/test; khi làm thật phải pin version SDK, bảo mật credentials và xác minh region/edition/billing. Đây là bước tạo nội dung học liệu; Content QA học thuật và việc triển khai hệ thống là các bước riêng.*


