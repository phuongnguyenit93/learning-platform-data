# Phân biệt cập nhật, xóa và hết hạn khi đồng bộ sang hệ thống khác

Giả sử nền tảng học tập lưu tiến độ của người dùng trong MongoDB, dùng Redis để cache tiến độ, Cassandra để lưu sự kiện hoạt động, Neo4j để xây đồ thị kỹ năng và một chỉ mục tìm kiếm để hiển thị nội dung. Người học vừa đổi tên khóa học, rồi yêu cầu xóa một lịch sử học tập. Cùng lúc, một khóa cache Redis tự hết hạn sau 10 phút và một document MongoDB bị TTL monitor dọn sau thời hạn lưu trữ. Nếu tất cả đều được biến thành một sự kiện `DELETE` chung, có thể xảy ra ba lỗi nghiêm trọng:

- Redis cache hết hạn nhưng consumer hiểu là **xóa tiến độ nghiệp vụ**, khiến bản ghi nguồn bị xóa ngoài ý định.
- Tài liệu đã bị **xóa có chủ đích** lại xuất hiện vì một sự kiện `UPDATE` cũ được phát lại sau `DELETE`.
- MongoDB/DynamoDB/Cassandra xóa vật lý do TTL mà hệ đích **không nhận được sự kiện**, để lại dữ liệu nhạy cảm hoặc chỉ mục tìm kiếm không còn hợp lệ.

Vấn đề không chỉ là nhận diện lệnh database. Một hệ đa kho phải phân biệt **ý định nghiệp vụ**, **thay đổi logic**, **thay đổi vật lý**, **thời điểm hiệu lực**, **cách quan sát sự kiện** và **mức bảo đảm giao nhận**. Khi đồng bộ, “không tìm thấy bản ghi” không đủ để kết luận nó đã bị người dùng xóa; “có `expiresAt` trong quá khứ” cũng không chứng minh engine đã phát một sự kiện xóa đáng tin cậy.

Bài thuộc chương **Thay đổi và đồng bộ**, module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Module khảo sát cách ứng dụng Java truy cập các kho document, key–value, wide-column và graph, với MongoDB, Redis, Cassandra, Neo4j, đồng thời đánh giá driver, đọc/ghi, chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi. Bài sử dụng thêm DynamoDB và Kafka/Debezium để minh họa các bẫy TTL và CDC. Mục tiêu là thiết kế **hợp đồng đồng bộ có thể kiểm toán**, không giả mọi sản phẩm có cùng API hay cùng semantics.

> **Quy tắc:** `UPDATE`, `DELETE` và `EXPIRE` phải có **ngữ nghĩa riêng trong domain event**. Thao tác dọn dữ liệu vật lý và cache eviction không tự được coi là quyết định xóa nghiệp vụ. Consumer chỉ áp thay đổi khi xác minh được **đúng đối tượng, đúng tenant, đúng phiên bản và đúng chính sách**.

## 1. Mục tiêu học tập và tình huống xuyên suốt

Sau bài này, người học có thể:

1. Giải thích khác nhau giữa **cập nhật**, **xóa có chủ đích**, **xóa mềm**, **TTL hết hạn**, **eviction** và **compaction**.
2. Thiết kế domain event `UPSERTED`/`DELETED`/`EXPIRED` với `aggregateId`, `version`, `operationId`, thời gian và nguyên nhân.
3. Dùng **tombstone/version gate** để tránh sự kiện đến trễ hồi sinh dữ liệu đã xóa.
4. Phân biệt **CDC** phát sinh từ log thay đổi với **transactional outbox** ghi rõ ý định nghiệp vụ.
5. Hiểu quan sát thực tế ở MongoDB Change Streams, Redis keyspace notifications, Cassandra TTL, Neo4j và DynamoDB TTL/Streams.
6. Triển khai Java publisher/consumer có **checkpoint, idempotency, retry, DLQ, reconciliation** và quyền tenant.
7. Kiểm thử đồng bộ khi sự kiện lặp, đảo thứ tự, TTL dọn trễ, mất stream hoặc thay đổi schema.

**Dữ liệu xuyên suốt:** `LearningProgress` có khóa `tenantId=t1, userId=u42, lessonId=l03`, `state=COMPLETED`, `version=7`. Nguồn chuẩn ở MongoDB; Redis lưu bản sao có TTL 10 phút, Neo4j lưu cạnh `(User)-[:COMPLETED]->(Lesson)`, Cassandra lưu event history. Một sự kiện mới `v8` sửa trạng thái; `v9` xóa progress; sau đó retry cũ `v8` đến lại.

```mermaid
flowchart LR
    U["Java command API"] --> M["MongoDB source of truth"]
    M --> O["Outbox / CDC"]
    O --> B["Durable event stream"]
    B --> R["Redis cache projection"]
    B --> C["Cassandra activity history"]
    B --> N["Neo4j relation projection"]
    B --> S["Search / read model"]
    O -. "checkpoint + reconcile" .-> B
```

Sơ đồ cho thấy **một nguồn chuẩn** và nhiều projections; không ám chỉ một transaction chung giữa bốn kho.

## 2. Bản đồ thuật ngữ: sáu hiện tượng không tương đương

| Hiện tượng | Ai quyết định? | Tín hiệu có thể quan sát | Tác động đúng ở hệ đích |
| --- | --- | --- | --- |
| **UPDATE** | Lệnh nghiệp vụ hoặc một thay đổi dữ liệu | CDC update/replace, outbox `UPDATED` | Cập nhật đúng field/version và invalidation cần thiết |
| **DELETE có chủ đích** | Người dùng hoặc nghiệp vụ có quyền | Domain event `DELETED`; CDC delete nếu nguồn đã xóa | Ẩn/xóa projection, giữ bằng chứng chống hồi sinh |
| **SOFT DELETE** | Nghiệp vụ đặt `deletedAt/status` | Thường là **update** ở mức CDC | Consumer phải diễn giải trạng thái logic thành xóa khỏi kết quả đọc |
| **EXPIRATION** | Chính sách `expiresAt`/TTL | Có thể là event nghiệp vụ có chủ đích hoặc dọn vật lý chậm | Chỉ xóa domain projection nếu hợp đồng nói expiration có nghĩa đó |
| **EVICTION** | Engine cache dọn do áp lực bộ nhớ/chính sách | Redis evicted event nếu được cấu hình và quan sát | Thường cache miss/refresh, **không xóa nguồn chuẩn** |
| **COMPACTION/garbage collection** | Engine lưu trữ dọn dấu vết/vùng dữ liệu | Không nhất thiết có CDC event cho mỗi cleanup | Không coi là command mới; đảm bảo tombstone/replay semantics |

**Bẫy lớn:** một thao tác `SET deletedAt=...` ở MongoDB là `update` theo CDC, nhưng là `delete` theo **domain**. Ngược lại, Redis `expired` có thể là xóa **cache vật lý** nhưng **không** có ý nghĩa người học đã xóa tiến độ.

### 2.1. Xóa logic và xóa vật lý

- **Logical deletion:** đối tượng được đánh dấu không còn hợp lệ/không được trả cho người dùng; có thể giữ tombstone, audit và version.
- **Physical deletion:** bản ghi/bytes bị engine dọn khỏi một vị trí lưu trữ; có thể có delay, replica, snapshots, backup và retention riêng.
- **Privacy erasure:** yêu cầu bảo vệ dữ liệu có thể đòi xóa khỏi nhiều projections, logs và vòng đời backup theo chính sách; “ẩn khỏi API” chưa chứng minh bytes đã được dọn ở mọi nơi.
- **Expire:** có thể chỉ là thay đổi điều kiện hợp lệ tại thời điểm T, sau đó tiến trình nền mới dọn bytes vào lúc T+Δ.

**Một hệ thống có thể đã xóa logic nhưng chưa xóa vật lý; hoặc đã mất bản ghi cache vật lý trong khi business record vẫn hợp lệ.**

## 3. Hai trục cần tách: domain intent và storage observation

Cùng một delete physical có thể sinh ra từ:

```text
A. User requests deletion    -> DELETE requested by user
B. Retention expires         -> background TTL worker removes record
C. Operator runs cleanup     -> maintenance removes old records
D. Cache evicts LRU key      -> Redis drops cached item
E. Schema migration          -> replace collection/table/read model
```

Một CDC record chỉ có `operationType=delete` (ví dụ MongoDB Change Stream) **không đủ** để chứng minh nguyên nhân A hay B trong mọi cấu hình. Tương tự, một event `REMOVE` trong DynamoDB Streams phải được giải thích theo `userIdentity`/source details khi đủ thông tin và theo vùng/phiên bản; nó không tự là “user requested delete”.

### 3.1. Phân loại từ ứng dụng trước khi từ database

Thiết kế đúng ưu tiên **domain event có chủ đích**:

```json
{
  "eventType": "PROGRESS_DELETED",
  "reason": "USER_REQUEST",
  "aggregateType": "LearningProgress",
  "aggregateId": "t1/u42/l03",
  "tenantId": "t1",
  "version": 9,
  "operationId": "evt-991/progress-delete",
  "occurredAt": "2026-11-29T08:00:00Z"
}
```

So với một sự kiện hạ tầng:

```json
{
  "eventType": "CACHE_KEY_EXPIRED",
  "cacheKey": "progress:t1:u42:l03",
  "observedAt": "2026-11-29T08:10:03Z"
}
```

Sự kiện thứ hai chỉ cho biết cache key không còn ở thời điểm engine thực sự loại nó (nếu event được nhận), **không** cho phép consumer xóa MongoDB progress hay Cassandra audit.

### 3.2. Khi nào `EXPIRED` là sự kiện nghiệp vụ?

Ví dụ: quyền truy cập khóa học có `validUntil`. Khi hết hạn, business rule quy định `ACCESS_EXPIRED`; đây có thể là domain event cần cập nhật graph/search/notification. Nhưng để đảm bảo hành vi tại deadline, **authorization query phải kiểm tra `validUntil`** ngay cả khi event hết hạn chưa được phát. Một expiry scheduler có thể phát event có version khi đã đối chiếu state; không nên trông chờ TTL cleanup vật lý xảy ra đúng giây để chặn quyền truy cập.

## 4. State machine: cập nhật, xóa, hết hạn không phải một cờ Boolean

Giả sử một tiến độ có các trạng thái:

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: CREATE v1
    ACTIVE --> ACTIVE: UPDATE v2...
    ACTIVE --> DELETED: DELETE vN
    ACTIVE --> EXPIRED: DOMAIN_EXPIRE vN
    DELETED --> ACTIVE: RESTORE vN+1 (nếu chính sách cho phép)
    EXPIRED --> ACTIVE: RENEW vN+1 (nếu chính sách cho phép)
    DELETED --> [*]: purge physical later
    EXPIRED --> [*]: purge physical later
```

**`DELETED` và `EXPIRED` có thể cùng khiến đối tượng không hiển thị**, nhưng khác lý do, khả năng khôi phục, trách nhiệm kiểm toán và retention:

- User delete thường có `deletedBy`, `reason`, mốc yêu cầu và chính sách quyền riêng tư.
- Domain expire thường có `expiresAt`, lý do policy, khả năng gia hạn.
- Cache TTL không làm đổi state domain.
- Restore/Renew **không được** đơn thuần replay một `UPDATE` cũ; cần command mới, quyền phù hợp và **version cao hơn**.

### 4.1. Không xem `null` như một loại xóa phổ quát

Các payload sau không giống nhau:

```json
{"operation":"PATCH","set":{"displayName":"An"}}
```

```json
{"operation":"PATCH","unset":["avatarUrl"]}
```

```json
{"operation":"DELETE","aggregateId":"t1/u42/l03"}
```

Một `PATCH` bỏ qua `avatarUrl` không có nghĩa xóa ảnh. `unset` một field không đồng nghĩa xóa cả document. Một event `REPLACE`/snapshot có thể chủ động thay toàn entity; khi đó field không có trong snapshot có thể phải xóa khỏi projection nếu hợp đồng là **full replacement**. Nếu không định nghĩa rõ patch vs replace, consumers sẽ giữ field cũ hoặc xóa nhầm field còn hợp lệ.

## 5. Event envelope đủ thông tin để cập nhật và chống hồi sinh

Một hợp đồng sự kiện nên có:

| Field | Vai trò |
| --- | --- |
| `eventId` / `operationId` | Định danh giao nhận/idempotency của thao tác |
| `tenantId` + `aggregateType` + `aggregateId` | Định danh đối tượng, phạm vi quyền và key ordering |
| `aggregateVersion` | Thứ tự logic do nguồn chuẩn cấp cho một aggregate |
| `eventType` | `UPSERTED`, `PATCHED`, `DELETED`, `DOMAIN_EXPIRED`, `RESTORED`... |
| `reason` | User request, retention policy, access policy, maintenance nếu phù hợp |
| `occurredAt` | Khi lệnh nghiệp vụ được commit/hiệu lực theo domain |
| `effectiveAt` | Khi trạng thái bắt đầu có hiệu lực, có thể khác thời điểm ghi |
| `expiresAt` | Thời điểm hết hiệu lực theo chính sách, **không tự là thời điểm dọn vật lý** |
| `schemaVersion` | Định dạng event và hướng nâng cấp consumer |
| `payload` hoặc `patch` | Dữ liệu projection được phép nhận |
| `sourceCheckpoint` / `traceId` | Đối soát, quan sát và khôi phục (không dùng làm domain version) |

Ví dụ hai sự kiện cùng aggregate:

```json
{
  "eventId": "evt-990",
  "eventType": "PROGRESS_UPDATED",
  "tenantId": "t1",
  "aggregateType": "LearningProgress",
  "aggregateId": "t1/u42/l03",
  "aggregateVersion": 8,
  "occurredAt": "2026-11-29T07:55:00Z",
  "schemaVersion": 1,
  "payload": {
    "state": "IN_PROGRESS",
    "completionPercent": 80
  }
}
```

```json
{
  "eventId": "evt-991",
  "eventType": "PROGRESS_DELETED",
  "tenantId": "t1",
  "aggregateType": "LearningProgress",
  "aggregateId": "t1/u42/l03",
  "aggregateVersion": 9,
  "occurredAt": "2026-11-29T08:00:00Z",
  "reason": "USER_REQUEST",
  "schemaVersion": 1
}
```

Nếu consumer nhận `v9 DELETE` trước `v8 UPDATE`, nó phải giữ watermark/tombstone version 9 để **không áp v8**, dù bản ghi đích đã bị xóa vật lý.

### 5.1. Domain version khác thời gian hệ thống

Dùng timestamp `occurredAt` một mình để so thứ tự có rủi ro: clock skew, sự kiện đến muộn, retry từ node khác, độ phân giải thời gian và source update đồng thời. **Aggregate version tăng đơn điệu theo key** là cách đáng tin hơn khi được quản lý dưới điều kiện ghi/CAS hoặc transaction tại nguồn.

Nếu có nhiều nguồn đồng thời viết cùng aggregate mà không thể cấp version chung, cần mô hình xử lý xung đột khác: single writer, vector clock/CRDT thích hợp, CAS theo nguồn chuẩn hoặc explicit conflict resolution. Không gắn `version` là một số ngẫu nhiên rồi giả nó bảo đảm thứ tự.

### 5.2. `expiresAt` không được dùng thay tombstone version

Một cache entry có `expiresAt=08:00`, tới 08:05 Redis dọn key. Nếu consumer mất cả payload **và version 9 của sự kiện xóa**, một event v8 replay có thể `SET` lại key và hồi sinh dữ liệu. Vì vậy **version/tombstone gate phải sống đủ lâu và đủ bền** qua cửa sổ replay; không đặt toàn bộ bằng chứng xóa ở cùng key TTL ngắn rồi giả đã an toàn.

## 6. Ma trận hành vi khi đồng bộ giữa các kho

| Source event / thay đổi | MongoDB nguồn chuẩn | Redis cache | Cassandra history/read model | Neo4j graph | Search/index |
| --- | --- | --- | --- | --- | --- |
| **UPDATE v8** | Commit state v8 | Invalidate/replace cache nếu version cho phép | Append event v8 hoặc update projection theo version | Sửa node/property/cạnh theo domain | Update document/index v8 |
| **DELETE v9** | Mark deleted hoặc delete theo chính sách; giữ version gate | Delete/invalidate cache, không để v8 tái tạo | Ghi deletion event/tombstone cho projection | Remove/soft-delete node/cạnh đúng scope | Remove/mark inaccessible ngay theo quyền |
| **DOMAIN_EXPIRE v10** | Mark expired, update entitlement/status | Invalidate cache | Append domain expiration event | Remove access relation nếu quy tắc yêu cầu | Ẩn tài liệu hết hạn |
| **Redis TTL expiry** | **Không thay đổi** | Cache miss là bình thường | **Không thay đổi** | **Không thay đổi** | **Không thay đổi** |
| **Redis eviction vì memory** | **Không thay đổi** | Cache miss và refill có quyền | **Không thay đổi** | **Không thay đổi** | **Không thay đổi** |
| **TTL cleanup ở source** | Physical delete theo engine, không đúng giờ tuyệt đối | Cần authoritative delete event nếu phải xóa | Chỉ xóa nếu có hợp đồng rõ/đối soát | Tương tự | Tương tự |

**Nguyên tắc tương thích:** nguồn chuẩn tạo **sự kiện ý định**; các kho đích có thể áp dụng bằng xóa vật lý, tombstone logic, invalidation cache hoặc update quan hệ. Không bắt mọi kho giữ cùng một cách biểu diễn deletion.

### 6.1. Không xóa dữ liệu audit chỉ vì một cache đã hết hạn

Cassandra event history có thể giữ dấu vết nghiệp vụ theo retention/audit policy. Một cache Redis hết TTL không phải tín hiệu xóa Cassandra rows. Với yêu cầu xóa dữ liệu cá nhân, phải có **erasure workflow** được ủy quyền với scope/retention rõ, không dựa vào cache expiration.

### 6.2. TTL là chính sách ở từng tầng

`expiresAt` trong một cache key có thể 10 phút; MongoDB có retention 90 ngày; Cassandra events giữ 1 năm; Neo4j graph có retention theo quan hệ. Mỗi TTL phục vụ một mục tiêu khác nhau. Hết TTL của Redis không nên được sao chép sang TTL Cassandra hoặc delete MongoDB, trừ khi domain policy xác định rõ.

## 7. Bẫy thời gian: xảy ra lúc nào và được quan sát lúc nào?

Định nghĩa bốn timestamp:

- `occurredAt`: thời điểm thay đổi nghiệp vụ được chấp nhận/commit.
- `effectiveAt`: thời điểm thay đổi có hiệu lực logic; có thể trong tương lai.
- `expiresAt`: thời điểm hết hạn logic theo chính sách.
- `observedAt`: thời điểm một consumer/CDC/TTL monitor nhìn thấy sự thay đổi.

```text
08:00:00  access validUntil đã qua -> domain không còn hợp lệ
08:00:05  Java API vẫn phải từ chối truy cập theo validUntil
08:02:00  expiry scheduler mới phát ACCESS_EXPIRED v12
08:12:00  storage TTL worker mới xóa physical record
08:13:00  CDC consumer mới nhận log deletion
```

Không đồng bộ bằng cách giả `observedAt == expiresAt`. Với tài nguyên phải hết quyền lúc 08:00, **check quyền tại read/access path** theo dữ liệu có thẩm quyền, kể cả khi expiration event hoặc physical cleanup trễ.

### 7.1. Dùng UTC cho thời điểm tuyệt đối

`expiresAt` nên là instant có timezone rõ (ISO 8601 UTC hoặc epoch theo contract). Java ưu tiên `Instant`, `OffsetDateTime` để tránh so ngày địa phương sai. Với chính sách “hết hạn cuối ngày tại Asia/Ho_Chi_Minh”, chuyển **ngày lịch địa phương → instant UTC** trước khi lưu. Không lấy một chuỗi `"2026-11-29 23:59"` không múi giờ rồi để từng consumer diễn giải khác nhau.

### 7.2. Grace period và late processing

Đối với domain expiration, có thể có grace period/gia hạn. Sự kiện `EXPIRED` chỉ nên được phát khi điều kiện tại thời điểm phát vẫn đúng và **đúng version**. Nếu người dùng gia hạn quyền ở v11, một job quét lịch hết hạn cũ v10 không được phát expiry v12 dựa trên state stale mà không kiểm tra điều kiện. Dùng CAS/transaction và idempotent scheduler.
## 8. CDC khác transactional outbox ở điều gì?

**Change Data Capture (CDC)** ghi nhận những thay đổi đã xảy ra trong database qua change log/stream (hoặc kỹ thuật khác tùy sản phẩm). **Transactional outbox** ghi một domain event trong **cùng transaction** với thay đổi nghiệp vụ, sau đó một publisher chuyển outbox đến broker/kho đích.

| Tiêu chí | CDC thuần theo database | Transactional outbox |
| --- | --- | --- |
| Nguồn event | Log/thông báo thay đổi dữ liệu | Bản ghi event do ứng dụng tạo |
| Biết lý do “user delete” hay “TTL cleanup”? | Không chắc, thường chỉ thấy operation type/metadata | Có thể ghi rõ `reason` và command intent |
| Gắn `aggregateVersion`/`operationId` | Chỉ nếu có cột/field hoặc enriched metadata | Chủ động đưa vào schema event |
| Đồng bộ state và event | Theo thay đổi nguồn đã commit | Có thể cùng transaction nguồn nếu hỗ trợ |
| Cần connector/publisher? | Có: change stream/log reader | Có: outbox poller hoặc CDC trên outbox |
| Giao nhận trùng lặp | Có thể xảy ra khi replay/restart | Có thể xảy ra khi publish rồi mất ACK |
| Bảo đảm exactly once đa kho? | **Không mặc định** | **Không mặc định** |

Một chiến lược rất phổ biến là **outbox + CDC trên collection/table outbox**. Khi đó database transaction đảm bảo state và outbox cùng được commit, còn CDC làm nhiệm vụ chuyển các domain events đã định nghĩa rõ ra broker. Điều này giảm nguy cơ quên publish sự kiện sau commit nhưng **không** tự tạo atomic commit giữa nguồn, Kafka, Redis, Cassandra và Neo4j.

### 8.1. Vì sao dual write trực tiếp dễ mất đồng bộ?

```java
// Pseudocode sai về bảo đảm atomicity:
mongo.updateProgress(command); // Commit nguồn thành công
kafka.publish("PROGRESS_DELETED", event); // Có thể timeout
```

Khi ứng dụng crash ở giữa hai lệnh, nguồn đã thay đổi nhưng broker không có sự kiện. Đảo thứ tự cũng sai: publish trước rồi MongoDB update thất bại khiến các projections áp sự kiện không đúng nguồn. Cần **outbox trong cùng transaction nguồn**, hoặc mô hình CDC được xác minh có thể tái dựng đúng ý định.

### 8.2. Sequence outbox + CDC + projector

```mermaid
sequenceDiagram
    participant API as Java command handler
    participant DB as MongoDB source
    participant OUT as Outbox
    participant CDC as CDC publisher
    participant BUS as Durable event stream
    participant PROJ as Redis/Neo4j/Cassandra consumer
    API->>DB: Transaction: update progress v9
    API->>OUT: Transaction: insert PROGRESS_DELETED v9
    Note over DB,OUT: Commit trong cùng MongoDB transaction
    CDC->>OUT: Read committed outbox entries
    CDC->>BUS: Publish domain event
    BUS-->>CDC: Ack
    Note over CDC,BUS: Publisher crash có thể làm event giao lại
    BUS->>PROJ: At-least-once delivery
    PROJ->>PROJ: Check version/eventId, apply idempotently
    PROJ-->>BUS: Ack sau khi áp hoặc handoff bền vững
```

**Điều kiện thực tế:** MongoDB multi-document transactions yêu cầu cấu hình triển khai hỗ trợ (replica set hoặc sharded cluster phù hợp). Khi dùng transactions, cần hiểu session, write concern, giới hạn thời gian, retry và outcome commit không rõ nếu mất kết nối. Không tạo external side effects trong transaction callback có thể bị driver retry.

## 9. Initial snapshot + change stream: tránh mất thay đổi ở ranh giới

Khi dựng một projection mới từ 0, cần:

1. Lấy **snapshot ban đầu** ở thời điểm/checkpoint đã xác định.
2. Thu nhận **mọi thay đổi phát sinh trong khi snapshot đang quét**.
3. Áp snapshot/change events theo một quy tắc thứ tự/version nhất quán.
4. Duy trì checkpoint durable và cơ chế rebuild/reconcile.

**Bẫy:** “scan hết MongoDB rồi mới subscribe change stream” có thể bỏ mất bản ghi được tạo rồi xóa trong khoảng giữa hai bước. “subscribe trước rồi scan” cũng phải quản lý buffer/ordering: scan có thể đọc bản mới trong khi stream đã có event phiên bản cũ, nên không thể áp theo thứ tự arrival tùy ý.

### 9.1. Quy trình có ranh giới kiểm chứng

```text
T0: establish source stream position / high-water mark
T1: start durable capture/buffer from that position
T2: snapshot source entities in bounded pages
T3: write snapshot projection with source version
T4: replay buffered changes ordered per aggregate key
T5: switch to continuous CDC consumption
T6: retain checkpoint and monitor lag
```

Cơ chế chính xác lấy checkpoint và snapshot consistent phụ thuộc MongoDB/DynamoDB/Cassandra/connector; không lấy thời gian trên máy Java làm resume token của database. **Version gate** giúp chống snapshot cũ ghi đè event mới, nhưng không tự giải quyết event deletion đã xảy ra trước khi bắt đầu capture nếu snapshot không nhất quán và thiếu tombstone.

### 9.2. Phải hiểu khoảng giữ log

CDC stream có **retention hữu hạn**. Nếu consumer dừng lâu hơn cửa sổ lưu log, cursor/resume token cũ có thể không dùng được. Khi đó cần:

- Dừng áp dữ liệu dựa trên assumption đã xem đủ events.
- Tái snapshot hoặc dùng cơ chế resync được thiết kế.
- Giữ trạng thái “projection stale/incomplete”, không tuyên bố đã đồng bộ.
- Đối soát những đối tượng đã xóa, không chỉ upsert những đối tượng hiện còn.
- Tách rollout của projector mới ra khỏi đường online cho đến khi bắt kịp lag.

**Một backfill chỉ ghi các đối tượng còn tồn tại sẽ không xóa các document đã mất khỏi projection.** Muốn rebuild đúng, cần mark-and-sweep trong phạm vi tenant/partition, tombstone ledger hoặc rebuild một index/version mới rồi cutover an toàn.

## 10. MongoDB Change Streams: operation type không mô tả trọn nguyên nhân

MongoDB Change Streams trên deployment hỗ trợ có thể phát các thay đổi như `insert`, `update`, `replace` và `delete`. Một event có `_id` dạng **resume token**, `documentKey`, `ns`, `clusterTime`; dữ liệu bổ sung tùy `operationType` và tùy options/cấu hình.

| `operationType` | Phản ánh | Consumer phải làm rõ |
| --- | --- | --- |
| `insert` | Tài liệu mới được tạo | Upsert/insert projection với source version |
| `update` | Một số field thay đổi | Dùng `updateDescription.updatedFields` và `removedFields` hoặc lấy snapshot theo hợp đồng |
| `replace` | Một document bị thay thế | Xử lý như **full replacement**, chú ý field bị bỏ khỏi snapshot |
| `delete` | Document bị xóa vật lý | Xóa/ẩn projection; nguyên nhân user/TTL/maintenance không tự biết |
| invalidate/DDL-related | Stream có thể bị invalidate khi drop/rename hoặc DDL | Resume/rebuild theo cơ chế phù hợp, không giả là item delete bình thường |

### 10.1. Update patch khác replace snapshot

Giả sử MongoDB document:

```json
{
  "_id": "t1/u42/l03",
  "state": "COMPLETED",
  "note": "Đã học",
  "version": 7
}
```

Khi chạy `$unset: {note: ""}`, một change event `update` có thể báo `removedFields=["note"]`. Nếu consumer chỉ đọc `updatedFields` và bỏ qua `removedFields`, Redis/Search projection vẫn giữ note cũ. Với `replace`, những field không nằm trong document mới cần xử lý theo **full-snapshot semantics**; không dùng blind merge khiến field đã bỏ vẫn còn.

### 10.2. `fullDocument=updateLookup` không phải before/after tại cùng một thời điểm

Với `FullDocument.UPDATE_LOOKUP`, MongoDB có thể **lookup bản document mới nhất** sau update lúc phục vụ change stream, không nhất thiết đúng snapshot chính xác của riêng thay đổi đó nếu có các update khác diễn ra ngay sau. Document có thể không còn tồn tại khi lookup. Nếu cần pre/post images với ràng buộc chặt hơn, phải đánh giá tính năng **change stream pre/post images**, cấu hình collection và retention của phiên bản MongoDB tương ứng.

**Đừng phân loại business event bằng cách suy từ fullDocument hiện tại** mà không có version/operation ID. Nếu nguồn có chuỗi v8→v9 nhanh, fullDocument của event v8 có thể mang state v9; consumer mù có thể publish nhầm `UPDATED v8` với payload v9.

### 10.3. MongoDB TTL monitor xóa document bất đồng bộ

TTL index dọn documents khi chúng đã vượt ngưỡng thời gian **theo chu kỳ xử lý nền**, không đúng hẹn tuyệt đối tại `expiresAt`. Thao tác xóa bởi TTL có thể xuất hiện như `delete` trong Change Streams, nhưng change event delete **không phải một domain event `EXPIRED` có lý do đã chuẩn hóa** cho mọi deployment.

Nếu cần thông báo `ACCESS_EXPIRED` chính xác, nên **scheduler nghiệp vụ** cập nhật trạng thái cùng outbox dưới CAS trước khi cleanup TTL, hoặc lưu event ở một nguồn durable riêng. Không dựa vào việc đọc lại document *sau khi TTL đã xóa* để lấy `version`/`reason`: lúc đó nó có thể không còn.

### 10.4. Resume token và commit điểm đọc

`ChangeStreamDocument.getResumeToken()` là token do MongoDB phát, không phải một số offset có thể tự cộng. Consumer phải lưu token theo cơ chế có thể khôi phục và chỉ advance **sau khi** event/projection đã được áp hoặc handoff bền vững.

Nếu publish tới Kafka thành công nhưng crash trước khi lưu token, event sẽ được đọc lại — **at-least-once**. Nếu lưu token trước publish rồi crash, event có thể bị mất. Giải pháp là at-least-once + idempotent consumer hoặc outbox checkpoint transaction phù hợp, **không** lưu token mù trước side effect.

### 10.5. Java Sync Driver: consume change events có checkpoint

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoChangeStreamCursor;
import com.mongodb.client.model.changestream.ChangeStreamDocument;
import com.mongodb.client.model.changestream.FullDocument;
import org.bson.Document;

interface DurableHandoff {
    void submit(ChangeStreamDocument<Document> event);
    void checkpoint(org.bson.BsonDocument resumeToken);
}

static void pumpChanges(
        MongoCollection<Document> collection,
        DurableHandoff handoff) {

    try (MongoChangeStreamCursor<ChangeStreamDocument<Document>> cursor =
             collection.watch()
                 .fullDocument(FullDocument.UPDATE_LOOKUP)
                 .cursor()) {

        while (cursor.hasNext()) {
            ChangeStreamDocument<Document> change = cursor.next();

            // submit phải hoàn tất hoặc lưu bền vững công việc
            // trước khi checkpoint token.
            handoff.submit(change);
            handoff.checkpoint(change.getResumeToken());
        }
    }
}
```

**Đây là skeleton có chủ đích**, chưa gồm reconnect, resume token lúc restart, backpressure, shutdown, retry, xử lý invalidate, network errors, auth và retention. Khi restart, dùng checkpoint đã lưu với `resumeAfter`/cơ chế tương ứng sau khi kiểm tra loại event/token. Với `invalidate`, khả năng dùng `startAfter` phụ thuộc API/version; không lấy token bất kỳ áp mù cho mọi trạng thái collection.

Điểm cần kiểm thử là thứ tự: **handoff durable → checkpoint**. Hai bước không nằm chung transaction với broker, nên crash có thể tạo duplicate; consumer phải idempotent.

## 11. Java MongoDB: transactional outbox ghi cùng business update

Một command xóa logic an toàn phải cập nhật aggregate version và thêm outbox event trong **cùng transaction MongoDB**, trên deployment hỗ trợ transactions. Đoạn mã minh họa Java Sync Driver, không phải controller đầy đủ:

```java
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import java.time.Instant;
import java.util.Date;

final class ProgressDeletionService {
    private final MongoClient client;
    private final MongoCollection<Document> progress;
    private final MongoCollection<Document> outbox;

    ProgressDeletionService(
            MongoClient client,
            MongoCollection<Document> progress,
            MongoCollection<Document> outbox) {
        this.client = client;
        this.progress = progress;
        this.outbox = outbox;
    }

    void delete(
            String authorizedTenant,
            String userId,
            String lessonId,
            long expectedVersion,
            String stableEventId) {

        String key = authorizedTenant + "/" + userId + "/" + lessonId;
        long nextVersion = Math.addExact(expectedVersion, 1L);
        Instant now = Instant.now();

        // Event ID và nội dung intent được tạo TRƯỚC callback
        // vì driver có thể retry transaction callback.
        Document event = new Document("_id", stableEventId)
            .append("eventType", "PROGRESS_DELETED")
            .append("reason", "USER_REQUEST")
            .append("tenantId", authorizedTenant)
            .append("aggregateId", key)
            .append("aggregateVersion", nextVersion)
            .append("occurredAt", Date.from(now))
            .append("schemaVersion", 1);

        try (ClientSession session = client.startSession()) {
            session.withTransaction(() -> {
                UpdateResult result = progress.updateOne(
                    session,
                    Filters.and(
                        Filters.eq("_id", key),
                        Filters.eq("version", expectedVersion),
                        Filters.eq("lifecycleState", "ACTIVE")
                    ),
                    Updates.combine(
                        Updates.set("lifecycleState", "DELETED"),
                        Updates.set("deletedAt", Date.from(now)),
                        Updates.set("version", nextVersion)
                    )
                );

                if (result.getMatchedCount() != 1L) {
                    throw new IllegalStateException(
                        "Stale version, deleted, or not found");
                }

                outbox.insertOne(session, event);
                return null;
            });
        }
        // Bây giờ mới trả ACK business command theo transaction
        // result/commit semantics mà driver xác nhận.
    }
}
```

**Giải thích thận trọng:**

1. `authorizedTenant` phải đến từ xác thực; `userId`/`lessonId` phải được kiểm tra quyền và mã hóa theo schema canonical, tránh collision/tenant mismatch.
2. `expectedVersion` được cấp từ state đã kiểm tra; CAS giúp ngăn một request xóa cũ ghi đè state mới.
3. `stableEventId` phải ổn định nếu caller thử lại cùng business intent. `_id` unique của outbox hỗ trợ phát hiện duplicate; cần đối soát khi retry có outcome chưa rõ, không đổi event ID rồi tạo delete mới.
4. MongoDB transaction callback có thể được retry theo nhãn lỗi/driver semantics; không gửi email, ACK Kafka hoặc publish Redis **trong callback**.
5. Transaction có thể trả lỗi/unknown commit outcome; không mặc định rollback chắc chắn chỉ vì client không nhận ACK. Đọc lại state/outbox theo event ID/version để đối soát.
6. Ví dụ giữ **soft delete/tombstone** và version tại nguồn, không xóa vật lý ngay. Dọn vật lý phải có policy riêng sao cho projector/replay không hồi sinh.
7. Nếu deployment không hỗ trợ MongoDB transactions, phải dùng một mẫu write model khác có tính nguyên tử phù hợp (ví dụ embed event intent cùng document nguồn) và cơ chế publish/reconcile riêng; **không** giả hai `updateOne/insertOne` độc lập là atomic.

### 11.1. Sửa nội dung là cùng ý tưởng, nhưng phải định nghĩa patch

Một update v8 có thể thực hiện `Updates.set("state",...)`, `Updates.unset("note")` và ghi event `PROGRESS_UPDATED` trong cùng transaction. Event cần chỉ rõ **patch set/unset** hoặc **full new snapshot**, `aggregateVersion` và phạm vi dữ liệu. Consumer không được coi mọi property không có trong patch là property cần xóa.

### 11.2. Xóa vật lý sau soft delete

Một cleanup job có thể dọn document đã bị xóa logic sau khi retention/audit/replay horizon phù hợp. Nếu xóa luôn dấu `version=9`, nguồn khác phát lại `v8` có thể tạo mới vào projection chưa có version gate. Cần giữ tombstone/operation ledger ở nơi durable đủ lâu hoặc bảo đảm toàn bộ lộ trình replay đã vượt qua v9 trước khi dọn và không còn restore/old event có thể xuất hiện.

## 12. Domain expiration: scheduler có điều kiện, không bắt TTL dọn vật lý làm bộ phát sự kiện

Giả sử quyền truy cập có `expiresAt`. Một worker có thể quét những quyền còn `ACTIVE` và `expiresAt <= now`. Nhưng **không** được gửi event trước rồi mới kiểm tra state: người dùng có thể vừa gia hạn quyền.

Cách đúng:

1. Chọn candidate đang có `expiresAt` quá hạn.
2. Dùng atomic condition/CAS kiểm tra **version hiện tại**, `ACTIVE`, `expiresAt` và quyền liên quan.
3. Chuyển thành `EXPIRED`, tăng version, ghi `ACCESS_EXPIRED` vào outbox **trong cùng transaction/aggregate atomic boundary**.
4. Consumer nhận event và cập nhật Redis/Neo4j/search theo version.
5. Physical TTL cleanup (nếu có) chạy **sau** và không được là kênh sự kiện duy nhất.
6. Tại đường đọc/quyền, check `expiresAt <= now` ngay cả trước khi scheduler bắt kịp.

```mermaid
flowchart TD
  A["Candidate expiresAt <= now"] --> C{"CAS: vẫn ACTIVE, đúng version/expiry?"}
  C -->|Sai| S["Skip: đã renew/update/delete"]
  C -->|Đúng| T["Transaction: EXPIRED vN + outbox event"]
  T --> B["Publish durable change event"]
  B --> P["Projection versioned update/invalidate"]
  P --> D["Physical cleanup theo retention"]
```

**Race quan trọng:** Nếu job lấy candidate `expiresAt=08:00`, nhưng command gia hạn v11 đổi thành `expiresAt=12:00`, CAS trên version/expiry cũ phải thất bại. Không “tạo EXPIRED v12” dựa trên một snapshot 08:00 đã lỗi thời.

## 13. Java event consumer: đích cần dùng stable key và version

Một consumer không nên biến every stream event thành `delete by key` vô điều kiện. Mô hình Java:

```java
import java.time.Instant;
import java.util.Map;

enum ChangeKind {
    UPSERTED,
    PATCHED,
    DELETED,
    DOMAIN_EXPIRED,
    RESTORED
}

record ChangeEnvelope(
    String eventId,
    String tenantId,
    String aggregateId,
    long version,
    ChangeKind kind,
    Instant occurredAt,
    Instant effectiveAt,
    Instant expiresAt,
    int schemaVersion,
    Map<String, Object> payload
) {}

record ProjectorResult(
    boolean applied,
    boolean alreadyProcessed,
    boolean conflict,
    long observedVersion
) {}
```

**Không** đưa `CACHE_KEY_EXPIRED` vào enum domain này rồi xử lý như `DELETED`. TTL/eviction là sự kiện hạ tầng; muốn dùng cho observability thì có pipeline riêng.

### 13.1. Projector algorithm theo phiên bản

```text
for each ChangeEnvelope event in durable stream:
    validate schemaVersion, tenant, key, event kind
    verify that this projection is authorized to hold this data

    current = read durable projection state (including tombstone/version)

    if event.version < current.version:
        classify STALE, ACK only after a safe decision
    if event.version == current.version:
        same eventId + same payload hash => DUPLICATE
        otherwise => CONFLICT / alert
    if event.version > current.version:
        atomically apply projection + update version gate
        record eventId/outcome
        ACK message only after commit or durable handoff

    if state becomes DELETED/EXPIRED:
        hide/remove content from public reads
        preserve enough tombstone/version to reject older updates
```

**Đây là mô hình logic**, không phải lời hứa atomic giữa Redis, MongoDB, Cassandra, Neo4j và Kafka. Muốn bảo đảm không có crash window giữa dữ liệu projection và version gate, cần dùng primitive **atomic ở chính kho đích** (MongoDB transaction/update có condition, Redis Lua/Function cùng hash slot, Cassandra LWT khi phù hợp, Neo4j transaction có CAS, v.v.), hoặc reconciliation/durable inbox.

### 13.2. Tại sao “compare timestamp” không đủ?

Một event v8 mang `occurredAt=08:01` nhưng được giao sau v9 DELETE mang `occurredAt=08:02`. Dùng `lastArrivalAt` có thể coi v8 mới hơn vì nó đến lúc 09:00. Điều kiện đúng là **source aggregate version 8 < 9**, nên v8 phải bị bỏ qua. `occurredAt` dùng audit/freshness, **không làm khóa ordering thay version**.
## 14. Redis: `EXPIRE`, `DEL`, eviction và keyspace notifications là bốn chuyện

Redis thường đóng vai trò **cache/read model**, không phải nguồn quyết định liệu người học đã xóa tiến độ. Các lệnh và thông báo phổ biến:

| Tình huống | Ý nghĩa trong Redis | Diễn giải cho hệ đồng bộ |
| --- | --- | --- |
| `SET key value EX 600` | Ghi giá trị và đặt TTL 600 giây | Dữ liệu cache hết hạn sau một khoảng; **không** là domain delete |
| `EXPIRE key 600` | Đặt/thay TTL trên một key hiện có | Tương lai cache key có thể bị dọn, chưa phải delete |
| `DEL key` | Xóa key có chủ đích ở Redis | Có thể là invalidation cache, chưa phải xóa nguồn chuẩn |
| `UNLINK key` | Gỡ key khỏi keyspace, giải phóng bộ nhớ bất đồng bộ | Semantics cache invalidation, không đồng nghĩa domain delete |
| `expired` keyevent | Server đã loại key vì TTL expiry | Sự kiện hạ tầng best-effort; không đúng giây bảo đảm |
| `evicted` keyevent | Server loại key do chính sách bộ nhớ | Cache pressure, không phải `EXPIRED` và càng không phải user delete |
| `SET` không có `KEEPTTL`/expiry options | Thường loại TTL cũ và ghi key mới | Có thể vô tình biến cache 10 phút thành không hết hạn |

### 14.1. Redis không xóa chính xác ngay khi đồng hồ chạm TTL

Redis có cơ chế **passive expiration** (khi truy cập key) và **active expiration** nền. Nếu key đạt mốc TTL nhưng chưa bị kiểm tra/dọn, event `expired` chưa chắc đã được phát. Một cache getter sẽ coi key hết hạn là không còn sử dụng được theo logic Redis, nhưng thời gian **keyevent notification** có thể muộn hơn `expiresAt`.

Khi dùng Redis làm cache, đây thường là hành vi chấp nhận được: **cache miss → đọc nguồn chuẩn → refill**. Khi dùng event `expired` để kích hoạt quy trình nghiệp vụ có deadline hoặc đếm chính xác từng record, đây là thiết kế thiếu bảo đảm.

### 14.2. Keyspace notifications: hữu ích để quan sát, không phải hàng đợi bền vững

Redis có thể cấu hình notifications, ví dụ chọn keyevent channel và loại expired:

```text
CONFIG SET notify-keyspace-events Ex

# Subscription ví dụ:
SUBSCRIBE __keyevent@0__:expired
```

Cấu hình ví dụ chỉ để hiểu Redis: `E` cho keyevent notifications, `x` cho expired events. Cấu hình production có thể do quản trị kiểm soát hoặc không cho phép thay trực tiếp; không chạy `CONFIG SET` tùy tiện trên cụm production.

**Các giới hạn quan trọng:**

1. Notifications sử dụng semantics **Pub/Sub**, không phải log bền vững có offset/replay tích hợp.
2. Subscriber ngắt kết nối có thể **bỏ lỡ** event.
3. Event phát khi Redis **thực sự loại key**, không bảo đảm phát đúng thời gian hết hạn logic.
4. Nếu cache key bị xóa thủ công thì event loại khác; evicted do memory cũng là loại khác.
5. Cluster cần hiểu phạm vi node và cách subscribe phù hợp; không giả tất cả notifications đến một server chung.
6. Không đưa mật khẩu, khóa user nhạy cảm và raw payload vào event channel/log theo cách vượt chính sách dữ liệu.

**Kết luận:** `expired` notification có thể giúp metric, cache-cleanup phụ hoặc best-effort workflow; **không nên là nguồn duy nhất của một sự kiện xóa nghiệp vụ bắt buộc giao nhận**.

### 14.3. `SET` có thể vô tình xóa TTL trước đó

```text
SET progress:t1:u42:l03 "{...}" EX 600
TTL progress:t1:u42:l03         -> khoảng 600

SET progress:t1:u42:l03 "{...}"  # không có EX/PX/KEEPTTL
TTL progress:t1:u42:l03         -> -1 (không TTL)
```

Tình huống này khiến cache giữ dữ liệu lâu hơn dự kiến. Với update cache, hãy định nghĩa TTL mới có được làm tươi không; một số cache muốn **sliding expiration**, một số muốn **absolute expiration** theo source `expiresAt`. `KEEPTTL` bảo toàn TTL đang có trong Redis khi phù hợp, nhưng không tự thay domain expire logic.

## 15. Java/Redis Lua: version gate tách khỏi key dữ liệu có TTL

Nếu consumer nhận `UPDATE v8`, `DELETE v9` rồi lại nhận `UPDATE v8`, chỉ `DEL cache-key` không đủ để ngăn v8 tái ghi. Cần giữ **version gate** độc lập với giá trị cache. Redis Lua/Functions có thể thực hiện compare-and-update atomically **trên các key cùng một Redis node/hash slot**.

Ví dụ Lua áp dụng cho một aggregate, với:

- `KEYS[1]`: metadata chứa version (không TTL ngắn).
- `KEYS[2]`: cache payload có TTL.
- `KEYS[3]`: metadata operation ID (không TTL ngắn).
- `ARGV[1]`: incoming version.
- `ARGV[2]`: `UPSERT`/`DELETE`/`EXPIRE`.
- `ARGV[3]`: operation ID.
- `ARGV[4]`: payload string khi UPSERT.
- `ARGV[5]`: TTL milliseconds dương khi UPSERT.

```lua
local oldVersion = tonumber(redis.call('GET', KEYS[1]) or '-1')
local newVersion = tonumber(ARGV[1])
local kind = ARGV[2]
local operationId = ARGV[3]

if not newVersion or newVersion < 0 then
  return redis.error_reply('INVALID_VERSION')
end
if kind ~= 'UPSERT' and kind ~= 'DELETE' and kind ~= 'EXPIRE' then
  return redis.error_reply('INVALID_KIND')
end

-- Ignore stale events.
if newVersion < oldVersion then
  return -1
end

-- Same version: only same operationId is an idempotent replay.
if newVersion == oldVersion then
  if redis.call('GET', KEYS[3]) == operationId then
    return 0
  end
  return redis.error_reply('VERSION_CONFLICT')
end

if kind == 'UPSERT' then
  local ttlMs = tonumber(ARGV[5])
  if not ttlMs or ttlMs <= 0 then
    return redis.error_reply('INVALID_TTL')
  end
  redis.call('SET', KEYS[2], ARGV[4], 'PX', ttlMs)
else
  -- Logical DELETE and DOMAIN_EXPIRE both invalidate cache.
  -- The durable metadata survives data cache TTL.
  redis.call('DEL', KEYS[2])
end

redis.call('SET', KEYS[1], tostring(newVersion))
redis.call('SET', KEYS[3], operationId)
return 1
```

**Quy ước return:** `1` đã áp version mới, `0` replay cùng version/op ID, `-1` event cũ bị bỏ qua; lỗi version conflict phải điều tra. Tại production cần thêm validation `aggregateId/tenant`, một dấu payload hash/intent để phát hiện cùng op ID khác payload, authorization và timeouts.

### 15.1. Vấn đề khó: metadata không TTL sẽ tăng kích thước

Nếu metadata version/operation ID được giữ mãi cho mọi key từng xuất hiện, Redis có thể phình rất lớn. Nhưng nếu version gate **hết hạn cùng payload**, consumer có thể hồi sinh một state đã xóa do replay cũ.

Các cách thiết kế:

- Giữ tombstone/version **bền vững ở nguồn chuẩn hoặc inbox ledger**, Redis chỉ là cache. Trước khi refill theo cache miss, đọc lại nguồn chuẩn và xác minh version/lifecycle.
- Đặt metadata TTL dài hơn **max retry/replay horizon** và đảm bảo mọi nguồn cũ không thể quay lại sau khi metadata được dọn; nếu không có giới hạn replay hữu hạn, cách này không đủ.
- Tách Redis cache khỏi durable state projector: sau restart/bulk replay, reconstruct qua nguồn chuẩn đã có tombstones.
- Đối với data bắt buộc không hồi sinh, áp version CAS ở kho durable chứ không đặt bảo đảm duy nhất trong một cache có eviction.

**Cache miss refill đặc biệt:** nếu metadata đang ở version 8 và payload đã hết TTL, một event `UPSERT v8` replay sẽ bị Lua trả `0` mà không ghi lại payload. Đây có thể là **chủ ý** để tránh duplicate event. Đường **rehydrate cache từ nguồn chuẩn** phải là thao tác khác: đọc state ACTIVE/version hiện tại, kiểm tra quyền và dùng primitive atomic không ghi lùi khi metadata đã lên v9 DELETE. Không coi “replay sự kiện cũ” là cache refill đáng tin.

**Giới hạn số nguyên trong Lua:** `tonumber` thường dùng biểu diễn số double, không thể biểu diễn chính xác mọi `long` 64-bit nếu version quá lớn. Bản demo giả định version nằm trong miền số nguyên an toàn; ở production dùng representation/compare được kiểm chứng (ví dụ decimal fixed-width, hoặc giao cho durable store hỗ trợ integer 64-bit và CAS), không âm thầm làm tròn version rồi coi chúng bằng nhau.

### 15.2. Redis Cluster: key script phải nằm cùng hash slot

Với Redis Cluster, Lua atomic trên nhiều keys đòi các keys được định tuyến theo quy tắc cluster, thường cần cùng **hash slot**. Ví dụ:

```text
progress:{t1:u42:l03}:version
progress:{t1:u42:l03}:payload
progress:{t1:u42:l03}:operation
```

Phần trong `{...}` làm Redis Cluster hash tags có cùng slot. Không giả Lua script đa khóa sẽ atomically cập nhật các keys trải trên nhiều slots/nodes. Nếu tách metadata durable ra MongoDB và payload ở Redis, **không có atomic transaction cross-store**; phải dùng reconciliation/version checks tại read path.

## 16. Cassandra: TTL tạo tombstone, không tự phát domain expiry event

Apache Cassandra có `USING TTL` cho cell/lần ghi. Khi TTL qua, giá trị không còn được xem là live theo semantics của read path và dữ liệu được quản lý bằng tombstone/compaction theo quy tắc storage engine. Đây là **cơ chế vòng đời lưu trữ**, không phải một API đăng ký sự kiện `DOMAIN_EXPIRED` bền vững cho từng row.

```cql
-- Ví dụ CQL, giả định schema có partition key tenant_id, event_id.
INSERT INTO learning_activity (
    tenant_id, event_id, lesson_id, state
) VALUES (
    't1',
    11111111-1111-1111-1111-111111111111,
    'l03',
    'COMPLETED'
) USING TTL 86400;
```

Sau 24 giờ kể từ thời điểm ghi phù hợp, cell được ghi với TTL này hết hiệu lực. Thời điểm dọn bytes khỏi SSTables phụ thuộc compaction, gc_grace_seconds và tình trạng replica/repair theo phiên bản/cấu hình. **Không** dùng lúc SSTable được compact làm event-time nghiệp vụ.

### 16.1. Explicit DELETE khác TTL expiry

```cql
DELETE FROM learning_activity
WHERE tenant_id = 't1'
  AND event_id = 11111111-1111-1111-1111-111111111111;
```

Lệnh `DELETE` là một mutation có chủ đích ở Cassandra, thường tạo tombstone. TTL expiry cũng có thể dẫn tới tombstone tại storage, nhưng một consumer ngoài hệ thống **không** mặc nhiên nhận hai loại event rõ ràng từ Cassandra. Muốn cập nhật Neo4j/Redis khi quyền hết hạn, hãy dùng **event nghiệp vụ/outbox/CDC product-specific** có hợp đồng rõ, không dựa vào compaction.

### 16.2. Tombstone compaction và nguy cơ hồi sinh dữ liệu

Cassandra tombstones cần tồn tại đủ lâu để các replica từng vắng mặt còn có cơ hội biết dữ liệu đã bị xóa. Nếu một replica cũ quay lại sau khi tombstone đã bị dọn mà chưa repair thích hợp, có rủi ro **zombie data** do dữ liệu cũ còn sống ở replica. Các quy tắc `gc_grace_seconds`, repair cadence, tombstone purge và đặc điểm bản phân phối phải được cấu hình có chủ đích.

**Phân biệt:** Cassandra zombie là vấn đề replication/compaction **bên trong storage**; “hồi sinh projection do UPDATE v8 đến sau DELETE v9” là vấn đề **ordering/idempotency giữa các hệ**. Cả hai cần tombstone, nhưng giải pháp và vòng đời khác nhau.

### 16.3. Không dùng write timestamp như business version nếu chưa hiểu semantics

Cassandra có cell timestamps và last-write-wins; việc tự đặt timestamp/TTL không tự biến event sequence theo aggregate version. Nếu một delete mutation có timestamp thấp hơn một write cũ hoặc có xung đột clock, kết quả có thể sai kỳ vọng. Cần định nghĩa nguồn version/order và cách materialize vào read model; một CDC feed của bản phân phối Cassandra cụ thể cũng cần được đánh giá khả năng theo dõi TTL/expiration events.

## 17. Neo4j: xóa node/cạnh khác với hết hạn quyền truy cập

Neo4j lưu node và relationship. Một sự kiện `PROGRESS_DELETED` có thể yêu cầu:

- Xóa hoặc ẩn cạnh `(User)-[:COMPLETED]->(Lesson)`.
- Đánh dấu node progress không còn hiệu lực.
- Giữ audit/tombstone sync version để chặn một event cũ tạo lại cạnh.
- Không tự xóa `User`, `Lesson` hoặc toàn bộ graph xung quanh.

### 17.1. `DELETE` và `DETACH DELETE` không hoán đổi

- `DELETE r` xóa một relationship cụ thể.
- `DELETE n` với node còn relationships có thể bị từ chối nếu chưa xóa các cạnh liên quan.
- `DETACH DELETE n` xóa node cùng mọi relationship kề nó — **nguy hiểm** nếu một sự kiện xóa progress chỉ muốn xóa một cạnh.
- `SET n.deletedAt=...` là soft delete property update, không phải physical delete node.
- Neo4j không nên được giả có **TTL xóa node nghiệp vụ tự động chuẩn chung** giống một cache; muốn expiry cần job/domain model cụ thể.

### 17.2. Cypher xóa đúng cạnh, echo operation ID

```cypher
UNWIND $events AS event
OPTIONAL MATCH
  (u:User {tenantId: event.tenantId, userId: event.userId})
  -[rel:COMPLETED]->
  (l:Lesson {tenantId: event.tenantId, lessonId: event.lessonId})
WITH event, collect(rel) AS matchingRelationships
FOREACH (r IN matchingRelationships | DELETE r)
RETURN
  event.operationId AS operationId,
  size(matchingRelationships) AS removedCount;
```

**Điều kiện:** indexes/constraints phải đảm bảo khóa User/Lesson có ngữ nghĩa đúng. Nếu có nhiều cạnh cùng loại hợp lệ (ví dụ cùng user đã học lại một lesson nhiều lần), lệnh này sẽ xóa **tất cả cạnh khớp**; muốn xóa một session cụ thể, relationship phải có session/event ID trong pattern. `removedCount=0` có thể nghĩa cạnh vốn không tồn tại, không nhất thiết là lỗi.

**Cảnh báo về thứ tự:** sau khi lệnh xóa cạnh ở v9 hoàn tất, một `MERGE` từ UPDATE v8 đến muộn có thể tạo lại cạnh nếu không kiểm tra tombstone/version. Vì node/cạnh đã xóa vật lý không còn giữ version, phải có **SyncState** theo aggregate hoặc inbox/ledger bền vững giữ `lastAppliedVersion` và cập nhật atomically với mutation graph trong cùng transaction. Không dựa vào việc `MERGE` là idempotent để chống event **khác version**.

### 17.3. Domain expiration phải diễn giải theo quan hệ

Một quyền truy cập `ACCESS_EXPIRED` có thể yêu cầu xóa `[:CAN_ACCESS]` nhưng **không** xóa `[:COMPLETED]` vì lịch sử học tập vẫn đúng. Một `PROGRESS_DELETED` có thể cần gỡ progress relation nhưng giữ graph khuyến nghị kỹ năng; từng loại quan hệ có policy riêng. Không chạy một câu `DETACH DELETE user` khi chỉ nhận sự kiện hết hạn khóa học.

## 18. DynamoDB: TTL và Streams `REMOVE` không là đồng hồ nghiệp vụ

DynamoDB TTL sử dụng một attribute kiểu **Number** chứa Unix epoch **seconds** để đánh dấu thời điểm item đủ điều kiện bị service xóa. TTL deletion là **bất đồng bộ**, có thể diễn ra sau mốc TTL một khoảng thời gian đáng kể (AWS mô tả dọn trong vài ngày trong nhiều trường hợp). Trong khoảng chờ, item hết hạn **có thể còn được Query/Scan/GetItem trả về** nếu ứng dụng không tự lọc theo expiry logic.

```json
{
  "PK": {"S": "TENANT#t1#USER#u42"},
  "SK": {"S": "PROGRESS#l03"},
  "version": {"N": "9"},
  "expiresAtEpochSeconds": {"N": "1795940000"}
}
```

Ví dụ chỉ minh họa dạng attribute; khi cấu hình DynamoDB TTL phải chọn đúng tên attribute và dùng epoch seconds, không nhầm milliseconds.

### 18.1. DynamoDB Streams: phân biệt domain và service deletion

DynamoDB Streams ghi events như `INSERT`, `MODIFY`, `REMOVE` theo cấu hình stream view; có thể kèm OldImage/NewImage tùy `StreamViewType`. Khi **TTL service xóa item** tại vùng nơi deletion xảy ra, stream record có thể mang thông tin `userIdentity` chỉ ra service principal. Nhưng:

- Không phải mọi `REMOVE` đều do TTL; một application delete cũng tạo `REMOVE`.
- Thông tin nhận diện TTL service deletion có quy tắc riêng; với **global tables/replicated TTL deletes**, tại các vùng replica khác không nên giả có cùng `userIdentity` metadata.
- `REMOVE` do TTL xảy ra **khi service thực sự xóa**, không đúng thời điểm `expiresAt`.
- Stream giữ dữ liệu một thời gian hữu hạn (DynamoDB Streams thường **24 giờ**); projector dừng lâu có thể mất khả năng replay liên tục và cần resync.
- Không dựa vào một TTL `REMOVE` ở replica để kích hoạt nghiệp vụ cần chính xác tại thời điểm hết quyền.

### 18.2. Mô hình đúng cho quyền hết hạn

Nếu quyền không còn hợp lệ từ `expiresAt=08:00`, Java API phải **kiểm tra expiresAt** khi đọc/ủy quyền. Một scheduler/outbox có thể phát `ACCESS_EXPIRED` theo version để cập nhật Neo4j/search và gửi thông báo. TTL trong DynamoDB dùng để dọn dữ liệu vật lý **sau khi** các trách nhiệm domain đã được ghi rõ, không là hệ thống thông báo bắt buộc duy nhất.

### 18.3. `MODIFY` trên item có expired TTL nhưng chưa bị xóa

Item đã đủ điều kiện TTL có thể vẫn tồn tại và được cập nhật trong khoảng chờ dọn. Nếu application gia hạn TTL đúng lúc, item có thể không bị xóa bởi TTL worker tùy timing/cơ chế; nhưng yêu cầu business gia hạn phải có CAS/version và event `RENEWED`. Không dùng may rủi về thời gian background cleanup làm cách giải quyết cạnh tranh giữa gia hạn và hết hạn.
## 19. Kafka/Debezium: delete event khác Kafka compaction tombstone

Khi dùng Kafka Connect/Debezium để mang CDC ra topic, có thể gặp hai kiểu bản ghi khiến người mới tưởng là một:

1. **Change event mô tả xóa**: payload có metadata cho biết thao tác `delete`, key của bản ghi, phần `before`/`after` nếu connector và cấu hình hỗ trợ.
2. **Kafka tombstone record**: một record có **key** nhưng **value bằng null**, phục vụ ngữ nghĩa **log compaction** để những bản ghi cũ cho cùng key có thể được dọn khỏi compacted topic.

Với Debezium relational CDC envelope, các mã `op` thường gồm `c` (create), `u` (update), `d` (delete), `r` (snapshot read) theo connector và kiểu sự kiện. Một delete CDC có thể được theo sau bởi record tombstone null nếu tính năng tombstones được bật. **Không** tự suy “null value” là một domain `USER_REQUEST_DELETE` có `aggregateVersion` được cung cấp đầy đủ.

### 19.1. Ví dụ dễ nhầm

```text
key=tenant-t1/progress-u42-l03
value={op:"u", after:{version:8,state:"COMPLETED"}}

key=tenant-t1/progress-u42-l03
value={op:"d", before:{version:8,...}, after:null}

key=tenant-t1/progress-u42-l03
value=null  # Kafka compaction tombstone, không phải JSON
```

Một consumer phải biết đây là **Debezium CDC topic** hay **domain outbox topic**. Nếu có domain event `PROGRESS_DELETED v9` trong outbox, consumer nên xử lý **event có version và lý do** rồi sử dụng Kafka tombstone chỉ theo chính sách compacted state topic của nó.

### 19.2. Không trộn tombstone của Kafka với tombstone của Cassandra

| Loại tombstone | Được lưu ở đâu? | Mục đích |
| --- | --- | --- |
| Business tombstone | Domain source/ledger/projection | Giữ lifecycle state và last version để chống hồi sinh |
| Kafka tombstone | Compacted topic record có null value | Chỉ thị dọn old values theo cùng Kafka key |
| Cassandra tombstone | Storage engine mutation/TTL expiration | Làm giá trị không còn live và phối hợp replica/compaction |
| MongoDB soft delete | Document có `deletedAt/status` | Đánh dấu logic, giữ metadata |
| DynamoDB TTL cleanup | Background physical remove | Dọn item đã đủ điều kiện, không là business version |

**Tombstone retention horizons cũng khác nhau.** Kafka `delete.retention.ms` ảnh hưởng cơ hội consumer quan sát delete markers trong các pha log compaction; Cassandra có `gc_grace_seconds`/repair; business ledger cần giữ đủ lâu trước mọi replay từ broker, backup hoặc batch import. Không thể chọn một TTL 24 giờ và mặc định nó bảo vệ tất cả các cơ chế.

### 19.3. Partition key bảo vệ thứ tự trong phạm vi nào?

Khi publish, dùng **aggregate key** làm Kafka message key để cùng aggregate thường được đưa tới **cùng partition**, giúp duy trì thứ tự trong topic/partition theo producer và broker semantics. Tuy nhiên:

- Các topics khác nhau không tự có tổng thứ tự.
- Concurrent producers có thể tranh thứ tự; version phải được quản lý tại source.
- Consumer rebalances, retries và DLQ có thể tạo đường đến đích khác thứ tự ban đầu.
- Một batch worker xử lý nhiều messages song song có thể hoàn tất version 9 trước version 8.
- Sau replay từ snapshot hoặc topic khác, thứ tự global không được suy từ arrival time.

**Version gate ở consumer vẫn cần thiết** ngay cả khi source đã dùng Kafka key đúng.

## 20. Versioned projector: UPSERT, DELETE và EXPIRED phải cùng CAS

Một projector tốt giữ **state của aggregate và version cuối** trong một ranh giới nguyên tử. Đối với một MongoDB projection, có thể lưu:

```json
{
  "_id": "t1/u42/l03",
  "tenantId": "t1",
  "lastVersion": 9,
  "lastEventId": "evt-991",
  "lifecycleState": "DELETED",
  "payload": null,
  "deletedAt": "2026-11-29T08:00:00Z"
}
```

Một sự kiện `PROGRESS_UPDATED v8` đến sau phải bị từ chối vì `8 < 9`. Một restore hợp lệ phải được phát từ nguồn với **version 10 hoặc lớn hơn** theo chính sách và chuyển `DELETED → ACTIVE`; chỉ replay update v8 không phải restore.

### 20.1. Java Sync Driver: conditional upsert giữ version

```java
import com.mongodb.MongoWriteException;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.UpdateOptions;
import com.mongodb.client.model.Updates;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;
import org.bson.conversions.Bson;

import java.util.Date;

enum ApplyStatus {
    APPLIED,
    STALE,
    DUPLICATE,
    CONFLICT,
    NEEDS_RECONCILIATION
}

static ApplyStatus applyToMongoProjection(
        MongoCollection<Document> projection,
        ChangeEnvelope event) {

    // Hợp đồng: aggregateId đã là canonical key "t1/u42/l03".
    String key = event.aggregateId();
    if (!key.startsWith(event.tenantId() + "/")) {
        throw new IllegalArgumentException("Tenant/key mismatch");
    }
    Bson eligible = Filters.and(
        Filters.eq("_id", key),
        Filters.or(
            Filters.exists("lastVersion", false),
            Filters.lt("lastVersion", event.version())
        )
    );

    String state = switch (event.kind()) {
        case DELETED -> "DELETED";
        case DOMAIN_EXPIRED -> "EXPIRED";
        case UPSERTED, PATCHED, RESTORED -> "ACTIVE";
    };

    // Demo chỉ cập nhật metadata, không xây patch/full snapshot.
    Bson change = Updates.combine(
        Updates.set("tenantId", event.tenantId()),
        Updates.set("lastVersion", event.version()),
        Updates.set("lastEventId", event.eventId()),
        Updates.set("lifecycleState", state),
        Updates.set("lastChangedAt",
            Date.from(event.occurredAt())),
        (state.equals("ACTIVE")
            ? Updates.set("payload", new Document(event.payload()))
            : Updates.unset("payload"))
    );

    try {
        UpdateResult result = projection.updateOne(
            eligible, change, new UpdateOptions().upsert(true));

        if (result.getMatchedCount() > 0 ||
            result.getUpsertedId() != null) {
            return ApplyStatus.APPLIED;
        }
    } catch (MongoWriteException error) {
        // Một event cũ với filter không match có thể khiến
        // upsert(true) thử insert cùng _id -> duplicate key.
        if (error.getCode() != 11000) {
            // Không tự coi mọi exception là conflict chắc chắn.
            return ApplyStatus.NEEDS_RECONCILIATION;
        }
    }

    // Đọc lại để phân biệt stale, replay và conflict.
    Document stored = projection.find(Filters.eq("_id", key)).first();
    if (stored == null) return ApplyStatus.NEEDS_RECONCILIATION;

    long version = stored.getLong("lastVersion");
    if (version > event.version()) return ApplyStatus.STALE;
    if (version == event.version() &&
        event.eventId().equals(stored.getString("lastEventId"))) {
        return ApplyStatus.DUPLICATE;
    }
    return ApplyStatus.CONFLICT;
}
```

**Mục tiêu của ví dụ** là minh họa `lastVersion`/`lastEventId` và tránh upsert cũ tạo lại dữ liệu. Đây **không phải implementation hoàn chỉnh**:

- `aggregateId` đã chứa tenant theo hợp đồng event; không nối tenant thêm lần nữa. Trong production dùng **canonical compound key** có validation chặt chẽ, không coi `startsWith` ở ví dụ là phép kiểm quyền đầy đủ.
- `PATCHED` ở đây đang xử lý như snapshot payload, **chưa đúng nếu event chứa patch set/unset**. Phải áp riêng `PATCHED` bằng các thay đổi có khai báo hoặc lấy full snapshot tại source; không dùng nguyên hàm này cho patch production.
- Với `DELETED`/`DOMAIN_EXPIRED`, `Updates.unset("payload")` loại dữ liệu khỏi projection document nhưng giữ tombstone/version. Việc xóa dữ liệu ở index/caches còn phải được thực hiện tại những projector tương ứng.
- `getLong` chỉ hợp lệ nếu field lưu dạng `Long`; với dữ liệu cũ/kiểu `Integer`, mapping phải hỗ trợ chuẩn hóa schema.
- Một lỗi duplicate key có thể đến từ unique constraint **khác** chứ không chỉ `_id`; phải phân loại theo index/constraint và đọc lại state an toàn.
- `NEEDS_RECONCILIATION` không xác nhận operation thất bại; cần retry policy theo loại lỗi, read concern và durable inbox/checkpoint.
- Kể cả khi `APPLIED` đã được trả, **ACK message** chỉ sau khi write concern/các yêu cầu durability được đáp ứng; nếu mất response, đối soát theo version/event ID.

### 20.2. Một điểm dễ sai trong Java: full update khác patch

Để triển khai đúng, có thể dùng event kind rõ:

```text
UPSERTED/RESTORED:
    payload là full allowed snapshot -> thay payload của projection.

PATCHED:
    payload chứa set/unset -> áp từng field tương ứng;
    không xóa những field ngoài patch.

DELETED/DOMAIN_EXPIRED:
    remove hoặc ẩn payload theo quyền,
    giữ tombstone và lastVersion.
```

**Không** map một `PATCH` sang `REPLACE` rồi làm mất field chưa nhắc tới. Và không áp `DOMAIN_EXPIRED` như `USER_DELETED` nếu audit/restore/retention khác nhau.

## 21. Chống hồi sinh: tombstone phải sống lâu hơn nguồn thay đổi cũ

Tình huống kinh điển:

```text
T0: Update v8 -> projector có ACTIVE v8
T1: Delete v9 -> projector xóa dữ liệu, giữ tombstone v9
T2: Worker restart, replay Update v8
T3: Nếu tombstone v9 còn -> ignore stale v8
T4: Nếu tombstone đã bị TTL dọn -> projector rỗng
T5: Blind upsert của v8 -> ACTIVE v8 bị hồi sinh
```

**Tombstone cũng là dữ liệu trạng thái**, không phải “rác” cần dọn ngay khi payload bị xóa. Thời gian giữ phải xét:

- Max replay retention của Kafka/queue.
- Snapshot/backfill lịch sử có thể chạy lại trong bao lâu.
- Durability/backup restore, disaster recovery và reindex.
- Số consumer/workers có thể offline dài ngày.
- Thời gian xử lý DLQ và thao tác phục hồi thủ công.
- Thứ tự source versions và cơ chế cấp generation/epoch khi dữ liệu được tạo lại.

### 21.1. Nếu không thể giữ tombstone vô hạn?

Có thể dùng:

1. **Source-of-truth version gate:** mọi yêu cầu rehydrate/rebuild phải lấy phiên bản hiện hành từ nguồn.
2. **Generation/epoch:** mỗi lần tạo mới hợp lệ sau deletion có một generation cao hơn, tránh trộn event của vòng đời cũ.
3. **Rebuild new namespace:** dựng projection mới từ snapshot + CDC có ranh giới rồi cutover, không tiếp tục replay old events vô hạn vào index cũ.
4. **Durable delete ledger:** lưu `aggregateId + deletedVersion` ở nơi có retention phù hợp (có thể compact theo key/version), với kế hoạch GC chỉ khi đã chứng minh safety.
5. **Bounded replay horizon:** nếu kiến trúc có giới hạn thật sự và có thể kiểm toán, tombstone TTL phải **vượt** các giới hạn đó cộng safety margin.

Không dùng “đặt Redis TTL của tombstone 24h” như một phép chứng minh an toàn khi hệ có backup restore hoặc DLQ có thể được replay một tháng sau.

### 21.2. “Recreate” hợp lệ không được nhầm với resurrection

Người dùng có thể xóa progress v9 rồi tạo một progress mới v10, với `eventType=PROGRESS_RESTORED/CREATED` theo chính sách. Nó được phép vì **source** cấp version/generation mới. Không bỏ qua mọi event sau delete; chỉ bỏ qua những event cũ hoặc không có quyền restore.

## 22. Reconciliation: sửa các lỗi mà stream không thể bù bằng retry đơn lẻ

Retry có thể bị giới hạn bởi retention CDC, lỗi schema hay thao tác xóa không có domain event. Vì vậy cần **đối soát định kỳ**:

1. Chọn phạm vi tenant/partition/time window có budget.
2. Lấy watermark/checkpoint của source và projector.
3. So source versions, state, tombstones và content hashes (nếu phù hợp).
4. Với source đang ACTIVE mà projection thiếu/cũ, upsert theo version.
5. Với projection có record **không còn hợp lệ** ở source, xác minh deletion/expiry/version rồi remove/tombstone.
6. Với `UNKNOWN_OUTCOME`, đối chiếu operation ID/aggregate version trước khi retry.
7. Chỉ tăng checkpoint đã đối soát khi state được ghi bền vững.
8. Ghi conflict/DLQ nếu không thể suy đúng nguồn.

### 22.1. Anti-entropy không chỉ là “upsert toàn bộ bản ghi còn sống”

Giả sử MongoDB nguồn có 9.000 active documents, Search index vẫn có 9.100 documents vì 100 documents đã bị xóa khi CDC subscriber offline. Chạy backfill 9.000 active documents **không tự xóa 100 orphan documents**.

Cần một trong các chiến lược:

- Dựng **index generation mới** từ snapshot xác định, replay CDC, rồi atomic cutover.
- Dùng **mark-and-sweep** theo snapshot generation cho phạm vi đã đóng băng; chỉ xóa những index documents không được đánh dấu mà không có update mới hơn.
- Giữ **delete log/tombstone ledger** và chạy replay các delete còn thiếu.
- Đối soát hai chiều bằng IDs/versions khi có cách enumerate key của projection.

**Thận trọng:** mark-and-sweep trên dataset đang biến đổi có thể xóa một document mới được tạo sau snapshot nếu không kiểm tra high-water mark/generation và version. Đối soát phải có watermark rõ, không dùng “không thấy trong một lần scan” như bằng chứng delete tuyệt đối.

### 22.2. Checkpoint là bằng chứng tới đâu, không là thứ tự business

Một checkpoint CDC cho biết consumer đã xử lý/handoff đến vị trí nào trong source log. Nó **không** thay cho `aggregateVersion` khi sự kiện của một key đi qua các partition/worker khác nhau; cũng không tự chứng minh Redis, Neo4j, Cassandra đều có cùng trạng thái nếu mỗi projector giữ checkpoint riêng.

Nên theo dõi:

```text
sourceVersion / sourceLogPosition
outboxPublishedCheckpoint
redisProjectorAppliedCheckpoint
cassandraProjectorAppliedCheckpoint
neo4jProjectorAppliedCheckpoint
searchProjectorAppliedCheckpoint
lastReconciliationAt
```

Mỗi checkpoint có **scope, partition, retention và transaction semantics** riêng; không so số offset của Kafka partition 0 trực tiếp với MongoDB clusterTime hoặc DynamoDB sequence number để suy hệ nào “mới hơn” nếu chưa có mapping.
## 23. Race conditions: UPDATE, DELETE, EXPIRE, RENEW có thể đổi thứ tự

Một hệ chạy nhiều consumer instances hoặc retry workers không thể chỉ tin rằng event đến theo thời gian nguồn. Với mỗi `aggregateId`, hãy đánh giá các thứ tự sau:

| Thứ tự sự kiện nhận | Source intent thật | Kết quả projector đúng |
| --- | --- | --- |
| `UPDATE v8 → DELETE v9` | V9 xóa sau v8 | State cuối DELETED v9 |
| `DELETE v9 → UPDATE v8` | V8 đến muộn | Giữ DELETED v9; không hồi sinh |
| `EXPIRED v9 → RENEWED v10` | Gia hạn hợp lệ sau expiry | ACTIVE v10 nếu source cho phép |
| `RENEWED v10 → EXPIRED v9` | Expiry v9 đến muộn | Giữ ACTIVE v10 |
| `DELETE v9 → RESTORED v10` | Restore có thẩm quyền | ACTIVE v10, generation đúng |
| `DELETE v9 → UPDATE v10` | Đáng ngờ nếu UPDATE không phải restore | Xác thực state machine/domain intent, có thể CONFLICT |
| `UPDATE v8 → UPDATE v8` | Duplicate delivery | Ignore khi cùng eventId/payload hash |
| `UPDATE v8a → UPDATE v8b` | Hai sự kiện khác nhau cùng version | Conflict, không chọn event đến sau |
| `CACHE EXPIRED` | Chỉ key cache hết TTL | Không thay domain version/source |
| `TTL REMOVE` đến sau `RENEWED` | Cleanup có thể lẫn với lifecycle mới | Không dùng TTL REMOVE cũ làm domain delete mới |

### 23.1. Thứ tự source version là cần nhưng chưa đủ

Nếu event v10 là `PATCHED` nhưng payload chỉ chứa một field, consumer vẫn cần biết có được patch trên `DELETED v9` hay không. Nếu domain quy định **không được sửa bản ghi đã xóa nếu chưa restore**, version cao hơn không tự khiến lệnh `PATCHED` hợp lệ.

Do đó projector cần **hai hàng rào**:

1. **Version gate:** event phải mới hơn event đã áp hoặc là duplicate có thể xác minh.
2. **Transition gate:** chuyển `DELETED → ACTIVE` chỉ với event type/điều kiện được phép, ví dụ `RESTORED` cùng generation/version hợp lệ.

Nếu không định nghĩa state machine, “last higher version wins” có thể làm tài liệu đã xóa sống lại khi một worker tạo nhầm `UPDATED v10` mà không được quyền restore.

### 23.2. Java pure function quyết định sự kiện có thể áp dụng

Tách logic đánh giá khỏi driver để unit-test được:

```java
enum Decision {
    APPLY,
    STALE,
    DUPLICATE,
    CONFLICT,
    ILLEGAL_TRANSITION
}

record AppliedState(
    long version,
    String eventId,
    ChangeKind lifecycleEvent
) {}

static Decision evaluateChange(
        AppliedState current,
        ChangeEnvelope incoming) {

    if (current == null) return Decision.APPLY;

    if (incoming.version() < current.version()) {
        return Decision.STALE;
    }

    if (incoming.version() == current.version()) {
        return incoming.eventId().equals(current.eventId())
            ? Decision.DUPLICATE
            : Decision.CONFLICT;
    }

    boolean terminal =
        current.lifecycleEvent() == ChangeKind.DELETED ||
        current.lifecycleEvent() == ChangeKind.DOMAIN_EXPIRED;

    boolean invalidResume =
        terminal && (incoming.kind() == ChangeKind.PATCHED ||
                     incoming.kind() == ChangeKind.UPSERTED);

    if (invalidResume) {
        return Decision.ILLEGAL_TRANSITION;
    }

    return Decision.APPLY;
}
```

Đây là pure function **minh họa**, không phải phép kiểm quyền hoàn chỉnh. Nó thiếu `payloadHash` để xác minh duplicate cùng event ID, generation khi tạo lại, transition rule chi tiết cho `RESTORED`/`RENEWED`, và khả năng source cho phép một `UPSERTED` có mục đích khởi tạo lại. Production phải pin state machine theo domain và sử dụng CAS atomic trong storage; một hàm pure Java không thay transaction khi nhiều consumers ghi cùng projection.

### 23.3. JUnit 5 kiểm chứng hai race cơ bản

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;
import java.time.Instant;
import java.util.Map;

class ChangeOrderingTest {
    private static ChangeEnvelope event(
            String id, long version, ChangeKind kind) {
        return new ChangeEnvelope(
            id, "t1", "u42/l03",
            version, kind,
            Instant.parse("2026-11-29T08:00:00Z"),
            null, null, 1, Map.of()
        );
    }

    @Test
    void staleUpdateCannotResurrectDeletedProgress() {
        AppliedState deleted = new AppliedState(
            9L, "evt-991", ChangeKind.DELETED);

        assertEquals(
            Decision.STALE,
            evaluateChange(
                deleted,
                event("evt-990", 8L, ChangeKind.UPSERTED))
        );
    }

    @Test
    void duplicateIsNotANewBusinessChange() {
        AppliedState current = new AppliedState(
            9L, "evt-991", ChangeKind.DELETED);

        assertEquals(
            Decision.DUPLICATE,
            evaluateChange(
                current,
                event("evt-991", 9L, ChangeKind.DELETED))
        );
    }

    @Test
    void patchCannotRestoreWithoutExplicitCommand() {
        AppliedState current = new AppliedState(
            9L, "evt-991", ChangeKind.DELETED);

        assertEquals(
            Decision.ILLEGAL_TRANSITION,
            evaluateChange(
                current,
                event("evt-992", 10L, ChangeKind.PATCHED))
        );
    }
}
```

Các test chạy với types đã định nghĩa ở ``13` và ``23.2` trong cùng module test; chúng chỉ chứng minh transition logic. Cần integration tests cho MongoDB transaction, Redis Lua, Kafka ordering, các tình huống concurrent CAS và TTL thực.

## 24. Bảo mật, quyền riêng tư và xóa dữ liệu có kiểm chứng

Khi người dùng yêu cầu xóa lịch sử học tập, không chỉ có dữ liệu chính trong MongoDB. Thông tin có thể xuất hiện ở:

- Redis cache và các phiên bản keys cũ.
- Cassandra event/activity history.
- Neo4j nodes/relationships.
- Search index, vector embeddings và source snippets.
- Outbox topic, Kafka event log và DLQ.
- Logs/tracing/metrics có payload hoặc user ID.
- Backup, replicas, exports, offline analytics.

**Xóa khỏi API không tự bằng xóa vật lý trên mọi lớp.** Cần phân biệt policy nghiệp vụ, nghĩa vụ pháp lý, thời hạn lưu trữ hợp lệ và cách giải quyết yêu cầu xóa dữ liệu. Nếu hệ buộc giữ audit record, phải quy định rõ nội dung tối thiểu và cơ sở giữ, thay vì giữ nguyên payload nhạy cảm vì “tombstone cần version”.

### 24.1. Minimize tombstone: giữ version mà không giữ PII thừa

Một tombstone tối thiểu có thể chứa:

```json
{
  "aggregateId": "pseudonymous-stable-key",
  "lastVersion": 9,
  "lastEventId": "evt-991",
  "lifecycleState": "DELETED",
  "deletedAt": "2026-11-29T08:00:00Z",
  "reasonCode": "USER_REQUEST"
}
```

Không cần giữ `displayName`, raw text, email, địa chỉ IP hoặc toàn bộ document chỉ để từ chối v8. Tuy nhiên `aggregateId`/event ID có thể vẫn là dữ liệu cá nhân nếu liên kết được về người học; cần chính sách retention, mã hóa và kiểm soát truy cập.

### 24.2. Authorization là đường nóng, không chờ CDC

Khi user bị thu hồi quyền truy cập lúc 08:00, vector search/Neo4j read model trễ 2 phút có thể vẫn chứa dữ liệu. Dịch vụ phải kiểm tra **quyền hiện hành** tại một nguồn đáng tin, hoặc có cơ chế revocation đồng bộ đủ mạnh cho hợp đồng. Không được trả nội dung private chỉ vì Search index có `published=true` nhưng nguồn đã đánh dấu `DELETED`.

**Không** gửi nội dung private vào model reranker/LLM rồi mới lọc ở UI; dữ liệu đã vượt qua một boundary trước khi người dùng thấy response.

### 24.3. Xóa đúng scope, không xóa đồ thị lân cận

Một lệnh `PROGRESS_DELETED` cho `tenant=t1,user=u42,lesson=l03` không phải yêu cầu xóa node `Lesson l03` mà những user khác vẫn tham chiếu. Một graph delete/Redis wildcard purge thiếu tenant filter có thể gây mất dữ liệu chéo tenant. Domain events phải mang full stable identity và consumer phải áp guardrails/key constraints; không dùng `delete all where lessonId=l03` khi đây là progress của một user.

### 24.4. TTL không là cam kết tuân thủ về thời gian dọn bytes

Một TTL đặt 30 ngày không bảo đảm mọi replica/backup/log đã xóa dữ liệu đúng thời điểm hết 30 ngày. Muốn chứng minh xóa dữ liệu theo yêu cầu, cần retention/backup lifecycle, job status, durable erasure workflow và audit bằng chứng đến mức sản phẩm hỗ trợ. Không dựa vào keyspace expired Pub/Sub hoặc DynamoDB TTL Streams như biên bản pháp lý duy nhất.

## 25. Failure taxonomy: không biến mất kết quả thành một sự kiện delete

| Trường hợp | Ý nghĩa | Hành động |
| --- | --- | --- |
| `UPDATE v8` đầy đủ | State mới có version lớn | Áp đúng patch/snapshot theo schema |
| `DELETE v9` explicit | Domain quyết định xóa | Ẩn/remove projection và giữ tombstone |
| `EXPIRED v9` domain | Hết hiệu lực theo policy | Cập nhật quyền/projection theo version |
| Redis key missing | Cache miss/TTL/eviction/DEL hoặc key chưa từng có | Đọc nguồn chuẩn; không xóa domain |
| Cassandra `SELECT` trả empty | Row không live/không tồn tại/CL data | Không suy người dùng đã yêu cầu xóa |
| MongoDB `fullDocument=null` | Snapshot lookup không sẵn/đã xóa | Không tự bịa event payload; dùng operation metadata/nguồn |
| Mongo CDC `delete` | Có physical deletion | Không tự suy cause USER_REQUEST |
| DynamoDB Streams `REMOVE` | Item bị remove | Phân loại nguồn và metadata theo region/version |
| Kafka key + null value | Log compaction tombstone | Xử lý theo contract của topic, không tự thêm reason |
| Consumer timeout sau target write | Outcome không chắc | Đối soát eventId/version, replay idempotent |
| Event schema không hỗ trợ | Không giải mã an toàn | Quarantine/DLQ; không skip rồi checkpoint im lặng |
| Stream retention đã mất | Không còn đủ log để replay liên tục | Rebuild/resync, không tuyên bố caught up |
| Domain `EXPIRED` sau `RENEWED` | Event cũ hoặc race | CAS/version gate và state-machine check |
| Unpublish chưa tới index | Projection stale, rủi ro lộ dữ liệu | Kiểm quyền nguồn tin cậy, ưu tiên revoke |
| Outbox publish rồi mất ACK | Có thể duplicate delivery | Stable eventId, idempotent projector |
| Snapshot và CDC overlap | Có thể thấy version cũ/mới chồng nhau | Version gate, snapshot boundary, checkpoint |

### 25.1. Unknown outcome không phải event `DELETE`

Nếu Java gọi `DEL` Redis hoặc `deleteOne` MongoDB rồi mất kết nối, **không** được kết luận:

- Lệnh chắc chắn chưa chạy; hoặc
- Lệnh chắc chắn chạy; hoặc
- Hệ thống nghiệp vụ có sự kiện delete mới.

Trạng thái đúng là **không có bằng chứng hoàn tất** cho attempt đó. Đối soát theo `operationId`, source version, unique key, write concern và phương thức truy cập an toàn trước retry. Với `DELETE` idempotent về mặt key, vẫn phải xét object có bị tạo lại ở version mới giữa hai attempts hay không.

### 25.2. Throttling và retry amplification

Nếu source phát 10.000 updates/giây và projector bị chậm, việc retry tất cả events với backoff cố định có thể tăng backlog và làm lỗi nặng hơn. Áp:

1. Backpressure, giới hạn in-flight và batch size.
2. Exponential backoff + jitter cho lỗi transient.
3. Deadlines và max attempts; bàn giao retry bền vững.
4. Poison events vào DLQ với trace đầy đủ để xử lý.
5. Không retry lỗi schema/authorization y nguyên vô hạn.
6. Không ACK offset vượt qua event chưa được áp hoặc handoff durable.
7. Có bulkhead cho các projector theo store để lỗi Redis không làm sập ingestion nguồn.
8. Có reconciliation khi replay horizon đã hết hoặc side effect unknown.

### 25.3. “Exactly once” chỉ có ý nghĩa khi chỉ rõ biên giao dịch

Kafka connector/stream processor có thể có giao dịch hoặc exactly-once semantics **trong phạm vi của chính nó**, nhưng điều đó không tự tạo atomic commit ở MongoDB, Redis, Cassandra và Neo4j. Trong đa số kiến trúc, thực tế triển khai là **at-least-once delivery + stable event ID + idempotent target write + checkpoint**; những thao tác không idempotent (counter increments, notifications) cần outbox/inbox hoặc condition để tránh side effects trùng.
## 26. Observability: biết projection đang cập nhật, xóa trễ hay bỏ lỡ expiration

Một hệ có 99% events xử lý thành công vẫn có thể sai nếu **1% events bị mất là các sự kiện xóa**, vì dữ liệu không còn quyền truy cập có thể vẫn xuất hiện trong hệ đích. Cần theo dõi chất lượng đồng bộ theo **loại thay đổi**.

| Chỉ số | Trả lời câu hỏi nào? |
| --- | --- |
| `sourceEventsByType`: UPDATED/DELETED/EXPIRED | Sự kiện nào đang đi qua pipeline? |
| `outboxPendingCount/Age` | Có business intent đã commit nhưng chưa publish? |
| `cdcLagSeconds` theo connector/partition | CDC cách nguồn bao lâu? |
| `projectorLagSeconds` theo target | Redis/Cassandra/Neo4j/Search chậm bao lâu? |
| `lastAppliedVersionGap` theo cohort | Projection có tụt version không? |
| `deletePropagationLatency` | Từ source delete đến khi không còn xuất hiện ở target |
| `expireEventLagSeconds` | Domain expiration event trễ so với effectiveAt bao lâu? |
| `physicalTtlCleanupLag` nếu quan sát được | Engine dọn bytes trễ ra sao, không là SLA quyền |
| `staleEventRejectedCount` | Version gate có đang chặn event cũ? |
| `resurrectionPreventionCount` | Bao nhiêu replay cũ bị tombstone chặn? |
| `sameVersionConflictCount` | Có hai intents khác nhau cùng version? |
| `unknownOutcomeCount` | Ghi đích/publish thiếu bằng chứng bao nhiêu? |
| `retryAttempts/BackoffMillis` | Có retry amplification không? |
| `deadLetterCount/Age` | Có events bị giữ lâu không? |
| `checkpointAge/StreamRetentionRemaining` | Có nguy cơ mất khả năng resume? |
| `redisExpired/EvictedCount` | Cache đang hết TTL hay áp lực bộ nhớ? |
| `tombstoneRetentionCoverage` | Tombstone có giữ đủ lâu so với replay? |
| `reconciliationMismatchRate` | Các projection đang lệch với source? |
| `orphanDocumentCount` | Có records ở target không còn hợp lệ ở nguồn? |
| `schemaDecodeErrorCount` | Consumer gặp format mới chưa hỗ trợ? |
| `unauthorizedResultBlockedCount` | Read path đã chặn projection cũ có thể lộ? |

**Không** gắn `userId`, `aggregateId`, `documentId`, raw `eventId` hoặc `tenantId` high-cardinality vào metric labels. Phân nhóm theo store, event type, error category, connector partition và cohort kích thước cho phép; log chi tiết có correlation ID, quyền đọc hạn chế và chính sách retention.

### 26.1. Một trace có thể kiểm toán

```json
{
  "changeType": "PROGRESS_DELETED",
  "operationId": "evt-991/progress-delete",
  "sourceVersion": 9,
  "sourceStore": "mongodb",
  "sourceCommitObservedAt": "2026-11-29T08:00:01Z",
  "outboxPublishedAt": "2026-11-29T08:00:02Z",
  "targetStore": "neo4j",
  "targetAppliedAt": "2026-11-29T08:00:03Z",
  "targetVersion": 9,
  "outcome": "APPLIED"
}
```

Các giá trị thời gian chỉ để minh họa. Một trace chỉ có thể nói **target Neo4j** đã xử lý theo xác nhận hiện có, không kết luận Cassandra/Redis/Search hoặc backups đã hoàn tất nếu chưa có checkpoint/bằng chứng riêng.

### 26.2. SLO phải tách business expire và physical cleanup

Ví dụ chính sách sản phẩm:

```text
Auth read path:
  enforce effectiveAt/expiresAt at read time.

Domain expiration:
  scheduler/outbox publishing target < 60s after expiry
  (SLO minh họa, có giám sát).

Deletion:
  public results blocked immediately by source authorization.
  async projections propagate within policy budget.
  physical erasure completed per retention/backup workflow.

Cache:
  Redis TTL may expire without durable notification;
  cache miss is normal, not a sync failure.
```

Nếu thiếu ngân sách đảm bảo kết quả đúng, trả lỗi/quyền từ chối hoặc fallback nguồn tin cậy, không tự tuyên bố event delay bằng 0 chỉ vì TTL được đặt.

## 27. Kiểm thử trạng thái, độ trễ và mất sự kiện

| Kịch bản | Setup | Kết quả bắt buộc |
| --- | --- | --- |
| Update đơn lẻ | `UPDATE v8` | Projection ACTIVE v8, đúng payload |
| Delete sau update | `UPDATE v8 → DELETE v9` | DELETED v9, payload ẩn |
| Update đến muộn | `DELETE v9 → UPDATE v8` | Vẫn DELETED v9, không hồi sinh |
| Duplicate delete | `DELETE v9` gửi 3 lần | Idempotent, một intent |
| Same version conflict | v9 eventId A vs v9 eventId B | CONFLICT, không chọn tùy arrival |
| Restore hợp lệ | `DELETE v9 → RESTORED v10` | ACTIVE v10 nếu domain cho phép |
| Update không phải restore | `DELETE v9 → PATCH v10` | Từ chối transition hoặc xử lý theo policy rõ |
| Patch bỏ field | `$unset note` ở MongoDB | Redis/Search không giữ `note` cũ |
| Replace bỏ field | Full snapshot v8 không có `note` | Projection không giữ `note` |
| Mongo change fullDocument | v8 rồi v9 update rất nhanh | Không nhầm fullDocument v9 là snapshot v8 |
| Mongo TTL delete | TTL monitor xóa trễ | Không suy cause là USER_REQUEST |
| Redis TTL timeout | Cache entry hết TTL | MongoDB/domain vẫn còn ACTIVE |
| Redis eviction | `maxmemory` đẩy key ra | Không phát domain DELETE |
| Redis notification subscriber offline | Pub/Sub không nhận event expired | Hệ thống không mất business delete |
| Redis `SET` quên TTL | Update cache làm TTL về -1 | Test phát hiện và sửa ttl options |
| Lua gate same version | UPSERT v8 lặp cùng eventId | Duplicate no-op, không tạo side effect mới |
| Lua gate stale | DELETE v9 rồi UPSERT v8 | Payload không được hồi sinh |
| Lua metadata GC quá sớm | Version gate mất khi replay v8 | Test phát hiện khả năng resurrection |
| Cache refill sau TTL | Payload missing, source ACTIVE v8 | Rehydrate từ nguồn hiện hành, không dùng v8 replay mù |
| Cassandra TTL hết | Cell không còn live | Không phát domain expiry giả |
| Cassandra replica offline | Tombstone purge/repair sai | Test vận hành nhận diện zombie risk |
| Neo4j delete relationship | Event progress DELETE | Chỉ đúng cạnh/aggregate bị xóa |
| Neo4j old MERGE | DELETE v9 sau đó UPDATE v8 | SyncState ngăn tạo lại cạnh |
| DynamoDB TTL dọn trễ | Item expired chưa bị remove | Java auth check expiresAt chặn truy cập |
| DynamoDB global table | TTL remove replicated | Không giả mọi region đều có service userIdentity |
| Kafka CDC delete + tombstone | `op=d` rồi key/null | Phân biệt domain/delete record và compaction tombstone |
| Snapshot/CDC overlap | Update trong lúc backfill | Không ghi lùi/không mất deletion |
| CDC retention exceeded | Consumer offline quá log retention | Rebuild/resync, không tự resume thành công |
| Outbox publish duplicate | Publish ACK mất rồi retry | Consumer dedupe theo eventId/version |
| Update source rồi crash trước publish | Có outbox cùng transaction | Poller/CDC lấy được event sau restart |
| Projection ACK mất | Write đích đã commit | Reconcile trước replay tạo side effect lặp |
| Expiry vs renewal race | Scheduler giữ snapshot cũ, user gia hạn | CAS chặn expiry sai |
| Index orphan sau delete | Source đã xóa, search còn document | Reconciliation loại orphan |
| GDPR/privacy request | Source và mọi projections | Erasure workflow theo policy, không chỉ cache DEL |
| Tenant isolation | T1/T2 có cùng userId/lessonId | Không xóa chéo tenant |
| Schema version unknown | Event schema v3, consumer chỉ hiểu v1/v2 | Quarantine, không skip im lặng |

### 27.1. Unit test về loại thay đổi

Với pure function `evaluateChange` ở ``23.2`, kiểm thử ít nhất:

```text
current        incoming            expected
null           UPSERTED v1         APPLY
ACTIVE v8      DELETED v9          APPLY
DELETED v9     UPSERTED v8         STALE
DELETED v9     DELETED v9 same ID  DUPLICATE
DELETED v9     DELETED v9 other ID CONFLICT
DELETED v9     PATCHED v10         ILLEGAL_TRANSITION
DELETED v9     RESTORED v10        APPLY (nếu có quyền)
EXPIRED v11    UPSERTED v10        STALE
```

Test unit chỉ kiểm tra decision policy. Phải kết hợp integration test **concurrent CAS**, nguồn stream, retries, retention và connector config để chứng minh không có race khi hai workers cùng ghi.

### 27.2. Fault injection: crash ở từng ranh giới

```mermaid
flowchart TD
  A["1. Source transaction commit"] --> B["2. Outbox publisher reads"]
  B --> C["3. Broker ACK publish"]
  C --> D["4. Projector receives event"]
  D --> E["5. Target write committed"]
  E --> F["6. Projector ACK/checkpoint"]
```

Thử crash **sau mỗi bước** rồi restart:

- Sau (1) trước (2): outbox vẫn tồn tại, event phải được publish.
- Sau (3) trước ghi publish-checkpoint: event có thể được publish lại, consumer không apply side effect lặp.
- Sau (5) trước (6): consumer sẽ đọc lại event, version/eventId giúp dedupe.
- Nếu xóa source physical giữa (1) và (2), outbox vẫn phải đủ payload/version để xóa projection đúng.
- Nếu projector offline quá stream retention, phải chuyển sang resync thay vì giả đã replay hết.

### 27.3. Kiểm thử reconciliation phải có record “mồ côi”

```text
Source:
  A: ACTIVE v8
  B: DELETED v9
  C: không còn live, tombstone v10

Search index:
  A: ACTIVE v7
  B: ACTIVE v8
  C: ACTIVE v7
  D: ACTIVE v4 (orphan)

Expected after safe reconcile:
  A updated to v8
  B hidden/removed and protected by v9
  C hidden/removed and protected by v10
  D removed only after authoritative absence proof
```

Nếu reconciler chỉ upsert A, nó không giải quyết B/C/D. Nếu nó chỉ thấy “không còn B/C ở source snapshot” rồi xóa không cần version, một restore hợp lệ mới có thể bị xóa nhầm. Cần snapshot boundary, watermark và các kiểm tra không ghi lùi.

## 28. Bài tập tình huống: đồng bộ 10.000 tiến độ người học

Hệ thống có:

- MongoDB là nguồn chuẩn, lưu `LearningProgress` có `version` và `lifecycleState`.
- Transactional outbox + CDC đưa sự kiện vào Kafka.
- Redis cache state với TTL 10 phút.
- Cassandra giữ lịch sử hoạt động với TTL khác.
- Neo4j có cạnh `COMPLETED` và `CAN_ACCESS`.
- Search engine chứa metadata tài liệu và trạng thái hiển thị.
- Một job expiration định kỳ xử lý quyền truy cập hết hiệu lực.

Một ngày, người dùng `u42` có chuỗi:

```text
08:00   Progress UPDATE v8
08:01   Progress DELETE v9
08:02   Redis cache key hết TTL
08:03   Kafka replays UPDATE v8 do consumer restart
08:04   Expiry scheduler quét candidate cũ
08:05   User RENEW ACCESS v11 theo lệnh hợp lệ
08:06   Domain EXPIRE v10 từ job cũ đến consumer
08:07   MongoDB TTL cleanup dọn document khác
08:08   Neo4j projector mới online sau khi offline dài
```

### 28.1. Câu hỏi thực hành

1. Phân biệt UPDATE, explicit DELETE và TTL expiry bằng ba ví dụ trên.
2. Vì sao Redis expired notification không được dùng để phát `PROGRESS_DELETED`?
3. Xác định domain state đúng sau khi v9 DELETE và v8 replay.
4. Khi có v11 RENEW, một event v10 EXPIRED đến muộn phải xử lý thế nào?
5. Nếu domain không cho phép UPDATE sau DELETE mà chưa RESTORE, v10 PATCH nên có kết quả gì?
6. Chỉ ra các field tối thiểu của `ChangeEnvelope` để tránh ghép nhầm tenant/key/version.
7. Phân biệt `eventId` với `aggregateVersion` và `resumeToken`.
8. Nếu một change stream `update` chỉ có `removedFields=["note"]`, consumer cần làm gì?
9. Vì sao `fullDocument=updateLookup` không chắc là snapshot riêng của từng event?
10. Vì sao một MongoDB `delete` change event không chắc do user yêu cầu?
11. Thiết kế transaction ghi soft delete + outbox event ở MongoDB.
12. Nếu nguồn MongoDB chỉ có một instance không hỗ trợ transaction, cần xem xét phương án nào?
13. Khi consumer lưu resume token trước publish rồi crash, lỗi gì xảy ra?
14. Khi publisher publish thành công nhưng mất ACK, làm sao tránh apply trùng?
15. Vì sao snapshot xong rồi mới subscribe có thể mất sự kiện?
16. Một backfill chỉ chép active records có xóa hết search orphans không? Vì sao?
17. Khi Redis `SET` quên `EX 600`, `TTL` có thể trở thành bao nhiêu?
18. Phân biệt `expired` và `evicted` trong Redis.
19. Vì sao keyspace notifications không thay Kafka/outbox durable?
20. Làm sao Redis Lua ngăn `UPSERT v8` hồi sinh sau `DELETE v9`?
21. Nếu Redis version key cùng TTL với payload, rủi ro gì xảy ra?
22. Làm sao refill cache sau TTL khi cùng source version không được replay?
23. Cassandra `USING TTL` có sinh domain `EXPIRED` event cho từng row mặc định không?
24. Giải thích Cassandra tombstone/compaction so với business tombstone.
25. Neo4j `DETACH DELETE User` có phù hợp để xóa một progress relation không?
26. Nếu Neo4j đã xóa cạnh, làm sao ngăn event cũ `MERGE` tạo lại?
27. DynamoDB TTL attribute dùng epoch seconds hay milliseconds?
28. DynamoDB TTL có xóa item đúng giây `expiresAt` và chặn mọi read trước khi cleanup không?
29. Tại sao `REMOVE` ở một global table replica không phải bằng chứng đủ để xác định TTL service deletion?
30. Phân biệt Debezium `op=d` với Kafka tombstone `value=null`.
31. Kafka partition key theo aggregate giúp gì, còn vấn đề ordering nào vẫn cần version gate?
32. Thiết kế `lastVersion` + `eventId` cho projector và giải thích stale/duplicate/conflict.
33. Một user delete yêu cầu xóa cá nhân: liệt kê các kho/projections/logs/backup cần xem xét.
34. Nếu consumer offline hơn thời gian giữ stream, giải pháp recovery nào phù hợp?
35. Với `Search index` còn orphan sau deletion, đề xuất một thuật toán reconciliation an toàn.
36. Đề xuất 5 chỉ số quan sát cho deletion propagation và expiry.
37. Viết tối thiểu 8 integration tests bao phủ out-of-order, missed notifications, TTL lag, reboot và tenant isolation.
38. Nếu event `DOMAIN_EXPIRED` đến chậm nhưng `expiresAt` đã qua, Java auth API phải quyết định gì?
39. Khi nào có thể dọn tombstone version v9 khỏi durable ledger?
40. Giải thích vì sao **physical cleanup** và **business authorization** phải được giám sát bằng hai SLO khác nhau.

### 28.2. Gợi ý đáp án và hướng thực hành

- **UPDATE v8 → DELETE v9 → UPDATE v8:** kết quả cuối DELETED v9. Version gate bỏ qua v8 lặp; cache TTL không làm đổi domain version.
- **RENEW v11 → EXPIRE v10:** với cùng aggregate version ordering, v10 stale; quyền hiện hành do nguồn chuẩn quyết định. Expiry scheduler phải CAS để không phát một domain event trái state.
- **MongoDB:** update state/version và ghi outbox cùng transaction; CDC chuyển outbox event có reason. Không dùng raw delete event để suy USER_REQUEST.
- **Redis:** TTL không có durable subscription guarantee. Dùng cache invalidation/reload từ nguồn chuẩn; nếu cần guard mạnh, giữ metadata lastVersion đủ bền và atomically apply với payload.
- **Cassandra:** TTL và DELETE biểu hiện thành storage tombstone, không mặc định là message `DOMAIN_EXPIRED` cho các hệ khác. Repair/compaction liên quan giữ bản xóa trong replica.
- **Neo4j:** xóa đúng quan hệ, giữ sync-state version; đừng DETACH DELETE node user chỉ vì progress delete.
- **DynamoDB:** TTL dọn bất đồng bộ, epoch seconds Number; read path phải kiểm `expiresAt`; stream REMOVE không phải một domain event có reason bảo đảm ở mọi region.
- **Kafka/Debezium:** `op=d` mô tả DB delete, null tombstone dùng compaction. Event lý do nghiệp vụ nằm trong outbox domain schema.
- **Reconciliation:** rebuild generation hoặc so two-way IDs/versions với checkpoint, không chỉ copy live records rồi tuyên bố deletes đã lan.
- **Quyền riêng tư:** chặn read theo quyền hiện hành, có workflow erasure/retention riêng cho từng store, queue, backup, logs.
- **Kiểm thử:** cùng key qua v8/v9/v10/v11, duplicate event, source delete + crash, stream retention expired, multi-tenant isolation, expired notification loss, index orphan.
## 29. Checklist triển khai và kết luận

Trước khi phát hành một pipeline đồng bộ nhiều kho, cần kiểm chứng từng mục:

1. **Nguồn chuẩn:** kho nào có quyền quyết định state, delete, restore và domain expiration?
2. **Phân loại:** đã tách UPDATE, PATCH, REPLACE, SOFT DELETE, HARD DELETE, DOMAIN EXPIRE, CACHE TTL và EVICTION?
3. **Event intent:** có reason/actor/aggregate ID rõ, không suy nguyên nhân nghiệp vụ chỉ từ physical change?
4. **Khóa:** tenant, aggregateId, source generation và operation ID được encode ổn định?
5. **Version:** version tăng đơn điệu trong một aggregate và được cập nhật dưới CAS/transaction?
6. **Payload semantics:** patch `set/unset` khác full replacement, không giữ lại field đã được xóa?
7. **Lifecycle:** restore/renew phải có event và transition hợp lệ, không cho update cũ hồi sinh?
8. **Tombstone:** payload đã xóa nhưng lastVersion/delete marker còn đủ lâu?
9. **Outbox:** thay đổi nguồn và event intent có được commit atomically theo khả năng của source?
10. **CDC:** biết operation type, resume token/checkpoint, event retention và trường hợp invalidate?
11. **Snapshot:** initial load có ranh giới CDC, replay catch-up và source version gate?
12. **Checkpoint:** chỉ advance sau apply hoặc durable handoff, chấp nhận duplicate replay an toàn?
13. **MongoDB:** `update`/`replace`/`delete` và `updateDescription`/`fullDocument` có được hiểu đúng?
14. **MongoDB TTL:** TTL monitor không phải job phát domain expiry đúng giờ?
15. **Redis:** `EXPIRE`/`expired`/`evicted` không bị đổi thành business delete?
16. **Redis Pub/Sub:** không dựa vào keyspace notifications làm nguồn event bắt buộc bền vững?
17. **Redis version:** cache TTL không tự dọn hết chứng cứ chặn stale replays?
18. **Cassandra:** TTL/tombstones/compaction/repair không bị nhầm với CDC domain event?
19. **Neo4j:** xóa đúng node/relationship; không dùng `DETACH DELETE` ngoài phạm vi?
20. **DynamoDB:** TTL epoch seconds Number, asynchronous remove, Streams retention/region identity được hiểu đúng?
21. **Kafka/Debezium:** CDC delete khác null-valued Kafka tombstone và khác business tombstone?
22. **Filter quyền:** read path kiểm trạng thái/quyền hiện hành khi projection chưa bắt kịp?
23. **Lateness:** UPDATE v8 sau DELETE v9 không thể làm sống lại, RENEW v11 chặn EXPIRE v10 cũ?
24. **Idempotency:** eventId/payload hash/version và stored outcome được xác minh khi retry?
25. **Failure:** timeout/unknown outcome không bị coi là delete chắc chắn hay failed chắc chắn?
26. **DLQ:** poison event, schema mismatch và version conflict được giữ để điều tra?
27. **Reconcile:** có thể phát hiện và loại orphan documents, không chỉ upsert live source?
28. **Retention:** có tính replay horizon, backups và thời gian consumer offline trước khi dọn tombstone?
29. **Privacy:** xóa/ẩn tại mọi kho có scope đúng, logs/queues/backups có vòng đời riêng?
30. **Metrics:** có delete propagation lag, domain expiry delay, stale reject, conflicts, CDC backlog và orphan count?
31. **Kiểm thử:** có tests cho duplicate, đảo thứ tự, stream retention expired, cache notification loss, cross-tenant, version CAS?
32. **Vận hành:** khi một projector offline lâu, có runbook rebuild/cutover/rollback và checkpoint kiểm toán?
33. **Phiên bản:** driver, MongoDB, Redis, Cassandra, Neo4j, DynamoDB, Kafka/Debezium được pin theo môi trường thực tế?
34. **SLO:** tách “quyền hết hiệu lực đúng lúc”, “sự kiện đã lan tới projection” và “bytes đã được xóa vật lý”?

**Kết luận:** Khi đồng bộ thay đổi từ Java sang nhiều kho dữ liệu, **cập nhật**, **xóa** và **hết hạn** không đồng nghĩa nhau. Một UPDATE có thể là patch hoặc replace; DELETE có thể là domain event có chủ đích hoặc chỉ một physical delete; EXPIRE có thể là thời điểm kết thúc hiệu lực logic trong khi TTL cleanup thực tế đến muộn. Redis cache eviction, Cassandra tombstone, MongoDB Change Stream delete, DynamoDB Streams REMOVE và Kafka compaction tombstone là **những tín hiệu ở các tầng khác nhau**, không thể hoán đổi.

Một kiến trúc đáng tin cậy đặt **domain event với reason và version** ở nguồn chuẩn, truyền qua outbox/CDC có checkpoint, rồi áp vào projections bằng **version gate + state-machine validation + idempotency**. Tombstone và reconciliation bảo vệ các trường hợp retry, mất stream và xóa “mồ côi” ở hệ đích. Đường đọc/quyền phải tôn trọng expiry và revocation theo nguồn có thẩm quyền, không chờ background TTL dọn vật lý. Trong hệ kết hợp MongoDB, Redis, Cassandra, Neo4j và những kho chuyên dụng khác, **một thao tác ghi được xác nhận ở một kho không đồng nghĩa toàn bộ các hệ đã đồng bộ xong**.

### Tài liệu tham khảo định hướng

- MongoDB Manual — Change Streams: https://www.mongodb.com/docs/manual/changeStreams/
- MongoDB Manual — TTL indexes và quy trình background deletion: https://www.mongodb.com/docs/manual/core/index-ttl/
- MongoDB Manual — Change Stream pre- and post-images: https://www.mongodb.com/docs/manual/changeStreams/#change-streams-with-document-pre--and-post-images
- MongoDB Java Sync Driver — Change Streams/transactions: https://www.mongodb.com/docs/drivers/java/sync/current/
- Redis — EXPIRE command và semantics: https://redis.io/docs/latest/commands/expire/
- Redis — Keyspace notifications, expired và evicted events: https://redis.io/docs/latest/develop/pubsub/keyspace-notifications/
- Redis — SET/KEEPTTL options: https://redis.io/docs/latest/commands/set/
- Apache Cassandra — CQL TTL, delete/tombstone/repair documentation theo phiên bản: https://cassandra.apache.org/doc/latest/
- Neo4j — Cypher DELETE và DETACH DELETE: https://neo4j.com/docs/cypher-manual/current/clauses/delete/
- Neo4j — Java Driver transactions và retries: https://neo4j.com/docs/java-manual/current/
- DynamoDB Developer Guide — Time to Live (TTL): https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/TTL.html
- DynamoDB Developer Guide — TTL and DynamoDB Streams: https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/time-to-live-ttl-streams.html
- DynamoDB Developer Guide — Streams retention and stream view types: https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Streams.html
- Debezium Documentation — Change events, deletion, tombstones, outbox pattern: https://debezium.io/documentation/
- Apache Kafka Documentation — Topic log compaction and tombstones: https://kafka.apache.org/documentation/
- AWS Prescriptive Guidance — Transactional outbox pattern: https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html













