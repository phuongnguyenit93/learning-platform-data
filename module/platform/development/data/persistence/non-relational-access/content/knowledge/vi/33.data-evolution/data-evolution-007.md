# Ghi vào hai nơi và nguy cơ kết quả chỉ thành công một phần

> **Chương: Tiến hóa dữ liệu.** Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java truy cập các kho NoSQL như MongoDB (document), Redis (key-value), Cassandra (wide-column) và Neo4j (graph). Khi thay đổi mô hình dữ liệu, di chuyển kho hoặc tạo các mô hình đọc chuyên biệt, một yêu cầu nghiệp vụ có thể phải cập nhật **hai nơi trở lên**. Bài này phân tích vì sao thao tác đó có thể thành công một phần, cách chọn ranh giới giao dịch và cách thiết kế luồng đồng bộ có khả năng phục hồi.

## 1. Vấn đề xuất hiện ngay cả khi mỗi kho hoạt động đúng

Giả sử API Java nhận yêu cầu xác nhận đơn hàng `O-42`. MongoDB giữ trạng thái đơn hàng chính; Redis lưu cache tra cứu nhanh; Cassandra lưu lịch sử sự kiện; Neo4j phục vụ quan hệ khách hàng–đơn hàng. Một cách triển khai ban đầu có thể là:

```java
// Minh họa cách triển khai dễ gây lỗi, không phải mã đề xuất.
void confirmOrder(String tenantId, String orderId) {
    mongoOrders.updateStatus(tenantId, orderId, "CONFIRMED");
    redisOrderCache.put(tenantId, orderId, "CONFIRMED");
}
```

MongoDB trả thành công, nhưng Redis timeout. Khi đó database gốc đã lưu `CONFIRMED`, trong khi cache vẫn ghi `PENDING`. Nếu Java ném exception, client có thể coi **cả yêu cầu thất bại** và gửi lại. Lần retry có thể tạo tác động phụ trùng lặp nếu nghiệp vụ còn xuất hóa đơn, tăng counter hoặc phát thông báo.

Đổi thứ tự gọi Redis trước MongoDB không giải quyết vấn đề: cache có thể chứa `CONFIRMED` dù database gốc từ chối cập nhật. Thêm `try/catch` hay tăng timeout cũng không biến hai lệnh gửi tới hai hệ thống thành **một giao dịch nguyên tử**.

**Ghi vào hai nơi (dual write)** là việc cùng một hành động logic tạo hiệu ứng ghi ở hai hệ lưu trữ hay hai đích có khả năng lỗi độc lập. Đó có thể là MongoDB + Redis, MongoDB + Cassandra, MongoDB + Neo4j, database + event broker hoặc **bảng cũ + bảng mới ngay trong một hệ** nếu phạm vi giao dịch không bao phủ cả hai.

**Thành công một phần (partial success)** xảy ra khi ít nhất một hiệu ứng đã bền vững/hiển thị nhưng hiệu ứng khác thất bại, chưa hoàn tất hoặc không xác định đã hoàn tất hay chưa. Điều này khác với lỗi kết nối đơn giản và cần hợp đồng nghiệp vụ cụ thể.

### Hợp đồng của một lần xác nhận đơn hàng

Trước khi viết code, phân biệt ba kết quả:

| Khía cạnh | Điều kiện đúng | Phạm vi bảo đảm |
|---|---|---|
| Trạng thái nguồn | Đơn `O-42` chuyển từ `PENDING` sang `CONFIRMED` **một lần về mặt nghiệp vụ** | Tại nguồn ghi có thẩm quyền |
| Dữ liệu dẫn xuất | Cache, lịch sử sự kiện và graph cuối cùng phản ánh trạng thái mới | Trong ngân sách đồng bộ được công bố |
| Phản hồi API | Client biết yêu cầu đã được ghi nhận, bị từ chối hay chưa rõ kết quả | Cần xử lý idempotency và kết quả commit mơ hồ |

Nếu yêu cầu đòi tất cả hệ phải thấy cùng một trạng thái *ngay khi HTTP trả về*, hệ thống cần cơ chế mạnh hơn, chi phí cao hơn và có thể phải thay đổi kiến trúc. Không được ngầm biến cam kết **eventual consistency** thành **atomic consistency** chỉ vì gọi hai API liên tiếp.

## 2. Dòng thời gian và những cửa sổ xảy ra lỗi

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Java API
    participant M as MongoDB
    participant R as Redis
    C->>A: Confirm O-42
    A->>M: Update order to CONFIRMED
    M-->>A: Commit acknowledged
    Note over A,R: Tiến trình có thể chết tại đây
    A->>R: Update cache
    R--xA: Timeout
    A-->>C: 500 / kết quả không rõ
    Note over M,R: Nguồn đã đổi, cache chưa chắc đã đổi
```

Ngay cả với một lời gọi ghi đơn lẻ, timeout không khẳng định server đã bỏ qua ghi: server có thể commit rồi mất phản hồi. Với hai đích, trạng thái thực tế còn khó suy ra hơn.

| Trạng thái A (nguồn) | Trạng thái B (đích) | Tình huống thường gặp | Điều phải làm |
|---|---|---|---|
| Chưa ghi | Chưa ghi | Validate lỗi hoặc thất bại trước ghi | Trả lỗi phù hợp, không phát sự kiện giả |
| Đã ghi | Chưa ghi | Crash sau commit A, lỗi mạng tới B | Ghi nhận việc còn phải đồng bộ, thử lại từ nguồn tin cậy |
| Chưa ghi | Đã ghi | Ghi B trước, sau đó A thất bại | Đính chính/đảo hiệu ứng B theo hợp đồng, không coi dữ liệu B là sự thật |
| Đã ghi | Đã ghi | Cả hai thành công | Vẫn phải xét thứ tự ghi, phiên bản và phạm vi kiểm tra |
| **Chưa rõ** | Chưa rõ/đã ghi | Timeout ở bước commit hoặc phản hồi bị mất | Tra cứu bằng idempotency key, không retry mù |

Còn các trường hợp không thể hiện hết trong bảng: B chỉ ghi **một phần batch**, event được phát hai lần, consumer xử lý sai thứ tự, một replica chưa hội tụ, giao dịch A commit nhưng callback sau commit của Java chưa chạy, hoặc index/schema ở B chưa sẵn nên thao tác chuyển đổi lỗi.

### Không có rollback tự động giữa hai database

`@Transactional` của Spring thường bao phủ **một transaction manager** tương ứng với một nguồn tài nguyên. Đặt `@Transactional` lên phương thức gọi MongoDB và Redis không tạo một transaction chung cho cả hai.

MongoDB hỗ trợ giao dịch nhiều tài liệu theo điều kiện triển khai/phiên bản phù hợp. Cassandra dùng mô hình partition, batch và lightweight transaction (LWT) với bảo đảm riêng; một `BATCH` không trở thành giao dịch ACID tùy ý giữa nhiều kho. Redis `MULTI/EXEC` chỉ xử lý lệnh trong phạm vi Redis, không bao gồm MongoDB. Neo4j transaction bao phủ database Neo4j tương ứng chứ không commit đồng thời với Redis hay Cassandra.

**2-phase commit (2PC/XA)** chỉ là lựa chọn khi *mọi bên tham gia và coordinator* thực sự hỗ trợ giao thức, chịu được chi phí và chế độ lỗi. Không giả định các driver Java NoSQL trong module có thể đưa vào một giao dịch XA chung. Với các mô hình dẫn xuất, lưu thay đổi tại một nguồn rồi đồng bộ có kiểm soát thường đơn giản và đáng tin cậy hơn.

## 3. Phân loại hai nơi ghi trước khi chọn giải pháp

Không phải mọi dual write đều phải được xử lý giống nhau.

| Tình huống | Ví dụ | Tính chất | Hướng xử lý ưu tiên |
|---|---|---|---|
| Nguồn chính + cache | MongoDB orders + Redis page cache | Cache có thể tái tạo; stale read chấp nhận trong giới hạn | Commit nguồn rồi invalidation/sync qua outbox; kiểm soát TTL/version |
| Nguồn chính + projection | MongoDB orders + Neo4j graph | Graph được xây từ nguồn, có độ trễ | Outbox/CDC + consumer idempotent + reconciliation |
| Nguồn chính + lịch sử dẫn xuất | MongoDB order + Cassandra read model | Có thể replay nếu đủ event bền vững | Outbox/CDC, checkpoint và quy tắc version |
| Hai kho cùng giữ dữ liệu gốc | MongoDB order + Cassandra payment ledger riêng | Mất một trong hai không thể rebuild đơn giản | Xác định lại ranh giới nghiệp vụ, saga/compensation, audit |
| Dữ liệu cũ + dữ liệu mới | Collection `orders_v1` và `orders_v2` | Di trú schema/kho; khả năng rollback | Expand–migrate–contract, backfill có version và shadow read |
| Database + broker | MongoDB update + publish event | Có khoảng trống giữa commit và publish | Transactional outbox hoặc CDC phù hợp |

**Quyết định quan trọng nhất là “nguồn sự thật” (source of truth).** Nếu một kho chỉ là cache/projection, có thể tái tạo nó và chấp nhận hội tụ theo ngân sách. Nếu cả hai là nguồn sự thật độc lập, cần một **quy trình nghiệp vụ nhiều bước** có trạng thái trung gian, cách xử lý thất bại và khả năng bù trừ; các bản ghi không đơn giản thay thế được cho nhau.

Một ví dụ chuyển kho: ứng dụng Java muốn di chuyển dữ liệu phiên từ Redis sang MongoDB. Nếu phiên chỉ tồn tại ở Redis, giai đoạn backfill chưa xong thì Redis vẫn phải là nguồn có thẩm quyền; nếu đổi đường đọc sang MongoDB quá sớm, phiên chưa được copy có thể biến mất đối với người dùng.

## 4. Vì sao dual-write đồng bộ không đủ an toàn?

Một phiên bản có xử lý lỗi có thể trông khá ổn:

```java
Order updated = mongoOrders.confirm(request);
try {
    neo4jProjection.upsert(updated);
} catch (RuntimeException e) {
    log.warn("Projection update failed for operation {}", request.idempotencyKey());
}
return updated;
```

Code này tách được phản hồi nghiệp vụ khỏi lỗi projection, nhưng có ba vấn đề:

1. Nếu tiến trình chết **sau khi MongoDB commit nhưng trước khi gọi Neo4j**, không có bằng chứng bền vững nào bắt buộc thao tác projection sẽ được thực hiện về sau.
2. Log lỗi không phải hàng đợi bền vững; khó replay và xác nhận đủ các bản ghi bị bỏ.
3. Nếu Neo4j nhận lệnh và ghi thành công nhưng phản hồi bị mất, retry không có kiểm soát có thể nhân bản node/relationship.

Đổi `log.warn` thành `retry(3)` chỉ làm tăng xác suất thành công trong một số lỗi tạm thời; nó không vá cửa sổ crash. Retry đồng bộ còn tăng độ trễ API, giữ thread/connection lâu và có thể gây bão retry khi đích bị quá tải.

Nếu phải chấp nhận dual write tạm thời trong migration ngắn, tối thiểu cần một bảng/collection theo dõi trạng thái cho mỗi operation, idempotency key, phiên bản dữ liệu và job đối soát. Tuy nhiên, nếu **trạng thái cần đồng bộ** được ghi tách rời khỏi cập nhật gốc, lại xuất hiện một dual write mới. Vì vậy, nên đặt ý định đồng bộ **trong cùng transaction với nguồn ghi** khi có thể.

## 5. Transactional outbox: chốt nguồn và ý định đồng bộ cùng lúc

Mẫu **transactional outbox** ghi cả thay đổi nghiệp vụ và một bản ghi sự kiện vào **cùng một transaction tại nguồn có thẩm quyền**. Một publisher riêng đọc outbox, đẩy event tới broker hoặc consumer, sau đó đánh dấu đã phát. Đích xử lý trùng lặp một cách an toàn.

```mermaid
flowchart LR
    C["Client"] --> A["Java command handler"]
    subgraph M["MongoDB transaction"]
      O["orders"]
      X["outbox"]
    end
    A --> O
    A --> X
    X --> P["Publisher / CDC"]
    P --> B["Event stream / broker"]
    B --> R["Redis cache"]
    B --> K["Cassandra history"]
    B --> N["Neo4j projection"]
    R --> Q["Reconciliation"]
    K --> Q
    N --> Q
    Q --> O
```

Lưu ý: sơ đồ là kiến trúc **logic**. Một transaction MongoDB bao phủ `orders` và `outbox` khi được cấu hình đúng; nó **không bao gồm** thao tác publish ra broker hay ghi ở các kho đích.

### 5.1. Dữ liệu outbox nên mang gì?

Ví dụ một document outbox:

```json
{
  "eventId": "a75dfb6b-3e80-45ac-a35f-8252e76f9b6c",
  "tenantId": "T7",
  "aggregateType": "Order",
  "aggregateId": "O-42",
  "aggregateVersion": 8,
  "eventType": "OrderConfirmed",
  "eventSchemaVersion": 2,
  "occurredAt": "2026-11-29T10:00:00Z",
  "payload": {
    "status": "CONFIRMED",
    "customerId": "C42"
  },
  "publishState": "PENDING"
}
```

- `eventId` là định danh bất biến cho **một sự kiện**, hữu ích cho deduplication.
- `tenantId + aggregateId` xác định đối tượng thuộc phạm vi tenant; không dùng riêng `aggregateId` nếu ID có thể trùng giữa tenant.
- `aggregateVersion` hoặc sequence cho phép đích từ chối ghi lùi.
- `eventSchemaVersion` hỗ trợ consumer đọc nhiều phiên bản payload.
- Thời điểm và trạng thái publish phục vụ retry/quan sát, không thay thế thứ tự theo aggregate.
- Không nên nhét token, secret hoặc dữ liệu cá nhân không cần thiết vào event.

Sự kiện nên diễn đạt thay đổi **đã commit tại nguồn**. Với cập nhật có nhiều bước, một transaction có thể chứa thay đổi domain và nhiều bản ghi outbox được tạo từ cùng nguồn.

### 5.2. Ví dụ Spring Data MongoDB (khung triển khai)

Đoạn dưới minh họa cấu trúc transaction. `Order`, `OutboxEvent` và repository là kiểu của ứng dụng; MongoDB phải chạy trong cấu hình hỗ trợ transaction, Spring phải có `MongoTransactionManager` được khai báo và service được gọi qua Spring proxy.

```java
import java.time.Instant;
import java.util.UUID;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ConfirmOrderHandler {
    private final MongoTemplate mongoTemplate;
    private final OrderStore orderStore;

    public ConfirmOrderHandler(MongoTemplate mongoTemplate, OrderStore orderStore) {
        this.mongoTemplate = mongoTemplate;
        this.orderStore = orderStore;
    }

    @Transactional(transactionManager = "mongoTransactionManager")
    public ConfirmResult confirm(ConfirmCommand command) {
        // Idempotency và ràng buộc phiên bản được OrderStore áp dụng tại nguồn.
        Order updated = orderStore.confirmOnce(
            command.tenantId(),
            command.orderId(),
            command.idempotencyKey()
        );

        if (updated.isNewTransition()) {
            OutboxEvent event = new OutboxEvent(
                UUID.randomUUID().toString(),
                updated.tenantId(),
                updated.id(),
                updated.version(),
                "OrderConfirmed",
                2,
                Instant.now(),
                updated.toEventPayload(),
                "PENDING"
            );
            mongoTemplate.insert(event, "outbox");
        }

        return new ConfirmResult(updated.id(), updated.version());
    }
}
```

**Điều kiện còn phải triển khai:** `confirmOnce` phải xử lý trạng thái chuyển hợp lệ, idempotency key, optimistic concurrency/conditional update và trường hợp request đã được xử lý trước đó. Bài học không định nghĩa toàn bộ model, wiring hoặc error mapping nên đoạn code là **khung có chủ đích**, không phải project độc lập đã biên dịch. Nếu transaction retry toàn bộ lambda do lỗi transient, logic tạo event phải phù hợp với idempotency của nguồn để không sinh hai event cho cùng một chuyển trạng thái.

Chỉ mục gợi ý để bảo vệ các ID:

```javascript
// Mẫu mongosh; cần điều chỉnh nếu aggregateId không phải duy nhất theo tenant.
db.orders.createIndex(
  { tenantId: 1, orderId: 1 },
  { unique: true }
);
db.outbox.createIndex(
  { eventId: 1 },
  { unique: true }
);
db.outbox.createIndex(
  { publishState: 1, occurredAt: 1 }
);
```

Để chống client retry, cần thêm một ràng buộc bền vững theo `tenantId + idempotencyKey` (trong collection yêu cầu hoặc command log) và lưu **kết quả của operation** để trả lại. Một unique index trên `orderId` chỉ ngăn tạo hai đơn có cùng ID; nó không tự ngăn ghi trùng hiệu ứng thanh toán hoặc phát thông báo.

### 5.3. Publisher không thể tránh hoàn toàn lặp lại

Các bước publish thông dụng:

1. Tìm outbox `PENDING`, claim có lease/owner bằng thao tác nguyên tử để tránh nhiều worker đẩy cùng lúc.
2. Publish event; đợi acknowledgement theo cơ chế broker.
3. Đánh dấu đã phát. Nếu publisher chết sau bước 2 nhưng trước bước 3, event có thể được publish lại.
4. Nếu publish lỗi, retry có giới hạn với backoff/jitter; ghi nguyên nhân. Với lỗi không thể xử lý, chuyển sang trạng thái cần can thiệp hoặc dead-letter theo chính sách, không xóa âm thầm.

**Outbox thường hướng tới at-least-once delivery, không hứa exactly-once end-to-end.** Mỗi consumer phải idempotent. Publisher cần quan tâm đến **thứ tự event theo aggregate**: nếu một event version 9 được phát trước version 8, consumer cần so version và cơ chế bù/đồng bộ để không bỏ mất biến đổi quan trọng.

Một lựa chọn khác là dùng **MongoDB Change Streams/CDC** để phát hiện thay đổi đã commit. CDC có thể giảm code polling nhưng cần xử lý resume token, retention/oplog window, đổi schema, restarts và chế độ lỗi. Nếu stream bị ngắt quá lâu, có thể cần chụp lại snapshot/backfill; CDC không tự giải quyết consumer duplicate hoặc idempotency.

## 6. Idempotency: retry nhiều lần nhưng tác động nghiệp vụ một lần

**Idempotent operation** cho kết quả trạng thái tương đương khi áp dụng lặp cùng một ý định, miễn là các điều kiện ràng buộc không đổi. Trong thực tế phải xét cả side effect bên ngoài, không chỉ trạng thái bản ghi.

### 6.1. Idempotency key tại API

Một command nên có `Idempotency-Key` ổn định cho *cùng* ý định, được tạo ở client/cổng gọi, gắn tenant và được lưu bền vững. Khi nhận lại key:

- Nếu payload trùng và operation đã hoàn thành: trả lại kết quả đã lưu.
- Nếu đang xử lý: trả trạng thái phù hợp (hoặc cho phép tra cứu kết quả), không khởi tạo hiệu ứng mới.
- Nếu key trùng nhưng payload khác: từ chối vì xung đột, không tự coi là request mới.
- Nếu chưa biết kết quả commit: tra cứu bền vững theo key rồi quyết định retry.

Ví dụ: `POST /orders/O-42/confirm` với cùng key được gọi ba lần do client timeout; database chỉ ghi một chuyển trạng thái và outbox chỉ có một event nghiệp vụ tương ứng. Thông tin idempotency cần có chính sách TTL/retention đủ dài so với cửa sổ retry và điều kiện nghiệp vụ; xóa key quá sớm có thể cho phép lặp lại tác động cũ.

### 6.2. Idempotency tại consumer

Giả sử Neo4j nhận `OrderConfirmed(version=8)` hai lần. Truy vấn ghi nên:

- Match node theo `tenantId, orderId` với constraint/index phù hợp.
- Không tạo quan hệ trùng vì `CREATE` lặp khi chưa kiểm tra; dùng `MERGE` có ràng buộc khóa tương ứng và đọc lại dữ liệu khi cần.
- Chỉ cập nhật bản ghi nếu version mới hợp lệ.
- Ghi `eventId`/inbox marker nếu cần bảo vệ những side effect không thể suy ra từ trạng thái đích.

Ví dụ Cypher với khóa nghiệp vụ và kiểm tra version (đòi hỏi constraint uniqueness trên cặp thuộc tính):

```cypher
// Minh họa upsert trạng thái Order trong một transaction Neo4j.
MERGE (o:Order {tenantId: $tenantId, orderId: $orderId})
ON CREATE SET o.version = -1
WITH o
WHERE o.version < $version
SET o.version = $version,
    o.status = $status,
    o.updatedAt = datetime()
RETURN o.orderId, o.version;
```

Lưu ý: câu Cypher chỉ minh họa cập nhật state trên node; **không** quản lý mọi side effect hay mọi tình huống cạnh tranh của toàn graph. Một consumer có thể cần transaction ghi có kiểm soát, constraint, khóa/version precondition và inbox event ID. Nếu dùng version-gate, khi event version 9 đến trước version 8, việc bỏ event 8 chỉ đúng nếu event 9 biểu diễn **đầy đủ trạng thái cuối (snapshot)**. Nếu event chỉ chứa delta như “tăng số dư 20”, bỏ version 8 có thể làm mất dữ liệu.

### 6.3. Khi đích là Redis

Với cache-aside, cách đơn giản thường là phát sự kiện để **vô hiệu hóa key** rồi để request sau tự nạp từ nguồn. Nhưng vẫn phải xử lý race `read giá trị cũ → nguồn đổi → invalidation → cache fill giá trị cũ`. Dùng version hoặc token/fencing và quy trình nạp an toàn khi freshness quan trọng.

Nếu consumer cập nhật giá trị cache theo event, đặt `version` cùng payload và áp dụng **compare-and-update nguyên tử** (ví dụ Lua, transaction phù hợp hoặc primitive điều kiện). Đừng tách `GET version` và `SET payload` thành hai lệnh không bảo vệ concurrency. Redis Cluster có quy tắc cùng hash slot đối với lệnh nguyên tử nhiều key.

TTL cần dựa vào `expiresAt` hợp đồng, không mặc định cấp lại TTL từ thời điểm event được replay. Một event đến muộn sau khi phiên hết hạn không được hồi sinh phiên; với xóa, cần tombstone hoặc checkpoint/version bền vững để event cũ không tái tạo đối tượng đã xóa.

### 6.4. Khi đích là Cassandra

Cassandra phù hợp mô hình ghi theo partition key và clustering key đã thiết kế cho truy vấn. Consumer cần xác định:

- `PRIMARY KEY` có chứa thông tin tenant và event/aggregate ID phù hợp hay không.
- Insert với cùng `eventId` có tạo hàng mới hay ghi đè cùng khóa?
- `TIMESTAMP`, TTL, tombstone và xung đột last-write-wins có ảnh hưởng thứ tự/version?
- Khi cần so-sánh-trước-khi-ghi ở một partition, **lightweight transaction (LWT)** có phù hợp chi phí không?

`BATCH` Cassandra không bao phủ MongoDB, broker hay Neo4j; nó không thay thế idempotency của luồng. Các event theo thời gian có thể lưu theo khóa `(tenantId, orderId, eventId)` để tránh tạo dòng trùng cho cùng ID, nhưng cách ấy không tự đảm bảo thứ tự nghiệp vụ; vẫn cần sequence và kiểm tra side effect.

## 7. Thứ tự cập nhật, phiên bản và ngữ nghĩa sự kiện

Một lỗi khó thấy hơn partial success là **cả hai ghi cuối cùng đều thành công nhưng sai thứ tự**.

```text
MongoDB:
  10:00:00  Order v8 = CONFIRMED
  10:00:01  Order v9 = CANCELLED

Consumer:
  10:00:02  Nhận event v9 -> cache CANCELLED
  10:00:03  Nhận event v8 -> cache CONFIRMED (ghi lùi sai)
```

Kể cả khi không có exception, người dùng thấy trạng thái sai. Hãy định nghĩa version tăng đơn điệu **theo aggregate** trong cùng ranh giới transaction với cập nhật nguồn; mỗi event gắn version đó.

| Cơ chế | Giải quyết | Không tự giải quyết |
|---|---|---|
| Event ID + inbox dedupe | Cùng event giao lại nhiều lần | Hai event khác nhau đến sai thứ tự |
| Aggregate version gate | Ngăn ghi lùi state | Event delta bị thiếu; side effect đã chạy trước check |
| Partition/broker key theo aggregate | Giảm đảo thứ tự trong luồng có cùng key | Các luồng độc lập, replay, retry, nhiều writer |
| Outbox transaction | Không mất ý định phát khi nguồn đã commit | Consumer delivery/processing đúng một lần |
| Reconciliation | Phát hiện divergence tồn đọng | Cửa sổ sai trước khi quét và tính đúng tức thì |
| End-to-end transaction toàn hệ | Atomicity thật nếu có hỗ trợ và cấu hình | Chi phí/độ sẵn sàng; không mặc nhiên tồn tại |

Có hai loại event:

- **State-transfer event:** chứa trạng thái cuối cùng ở version mới; consumer có thể thay projection bằng trạng thái mới khi version cao hơn.
- **Delta event:** chứa hiệu ứng cộng/trừ hoặc thay đổi từng phần; thường cần đủ chuỗi, đúng thứ tự, hoặc chiến lược rebuild khi thiếu sequence.

Không tự đặt quy tắc `incomingVersion > currentVersion` cho mọi loại event. Với chuỗi delta phải kiểm tra **version kế tiếp là current + 1**, giữ lại hoặc yêu cầu bù các event thiếu; với event xóa phải duy trì tombstone đủ lâu để chặn resurrection.

## 8. Di chuyển dữ liệu bằng Expand–Migrate–Contract

Dual-write thường xuất hiện khi muốn chuyển từ `orders_v1` sang `orders_v2`, hoặc từ MongoDB sang một mô hình truy cập chuyên dụng. Cách làm hiệu quả là chia migration thành các pha rõ ràng và đo độ hội tụ.

```mermaid
flowchart TD
  A["Expand: thêm schema/đích mới"] --> B["Backfill dữ liệu lịch sử"]
  B --> C["Catch up từ outbox / CDC"]
  C --> D["Shadow read + diff + đo lag"]
  D --> E{"Đủ điều kiện chuyển đọc?"}
  E -- "Chưa" --> C
  E -- "Đạt" --> F["Chuyển đọc theo canary/feature flag"]
  F --> G{"Đúng dữ liệu và SLO?"}
  G -- "Không" --> H["Rollback route đọc, sửa/replay"]
  H --> C
  G -- "Đạt" --> I["Chuyển quyền ghi/nguồn theo kế hoạch"]
  I --> J["Contract: gỡ đường cũ sau cửa sổ rollback"]
```

### Pha 1 – Expand

Tạo schema đích, index, constraint, cấu hình driver, quyền và migration version mà không đổi ngay luồng đọc/ghi của người dùng. Cho code mới đọc được cả format cũ và mới nếu có dữ liệu lịch sử. Với Cassandra, chọn partition/clustering key theo query mới; với MongoDB, xác định kiểu field; với Redis, thống nhất key prefix/serializer; với Neo4j, xác định uniqueness constraint và cạnh quan hệ.

### Pha 2 – Backfill và catch-up

Backfill dữ liệu lịch sử theo batch có checkpoint, tránh quét không giới hạn hoặc làm nghẽn nguồn. Trong thời gian backfill, dữ liệu mới vẫn được cập nhật; do đó cần **mốc cắt (cutover watermark)** và khả năng replay mọi thay đổi sau mốc.

Một chiến lược:

1. Ghi nhận snapshot point/CDC resume token phù hợp với hệ nguồn.
2. Bắt đầu thu sự kiện thay đổi bền vững từ mốc đó.
3. Backfill các đối tượng lịch sử với version; mọi ghi vào đích phải có guard tránh ghi đè version mới bằng snapshot cũ.
4. Replay event và đợi lag về ngưỡng cho phép; xử lý xóa/tombstone và schema version.
5. Chạy reconciliation trước khi chuyển traffic.

Mục tiêu là không có **khoảng mất cập nhật** giữa backfill và luồng realtime. Một câu lệnh `SELECT *` hoặc `find()` tại một thời điểm không thay thế snapshot boundary/cursor và quy tắc CDC chính xác.

### Pha 3 – Shadow read, canary và cutover

Trong shadow read, API vẫn trả dữ liệu từ nguồn cũ, đồng thời gửi bản sao truy vấn sang đích mới để so kết quả. Chuẩn hóa khác biệt có chủ đích như thứ tự không được bảo đảm, precision timestamp hoặc eventual lag trước khi kết luận mismatch. Shadow query phải dùng tenant/filter giống đường chính và tránh tạo tải lớn; ghi tỷ lệ diff, độ trễ và số mẫu theo quy mô.

Chỉ đổi đọc khi **độ đúng và hiệu năng** đạt tiêu chí. Nếu cutover cần chuyển quyền ghi sang kho mới, cần một quy trình riêng bảo đảm chỉ có **một nguồn có thẩm quyền** tại mỗi giai đoạn, xử lý các ghi dở dang và cách rollback. Rollback đọc thường dễ hơn rollback ghi; sau khi ghi vào nguồn mới, chuyển ngược về nguồn cũ có thể mất dữ liệu nếu chưa đối soát/đồng bộ ngược.

### Pha 4 – Contract

Chỉ xóa đường ghi cũ, legacy schema, old index hoặc consumer sau khi qua cửa sổ rollback, đã đo không còn traffic, và có bằng chứng dữ liệu/offset đã hội tụ. Xóa đường cũ quá sớm làm mất khả năng sửa sai khi phát hiện edge case. Giữ cơ chế tái chạy migration và phiếu kiểm chứng cho từng pha.

## 9. Reconciliation: phát hiện và sửa kết quả thành công một phần

Dù thiết kế outbox/CDC tốt, vẫn có thể có bug consumer, event cũ, mất checkpoint, sai schema hoặc dữ liệu được sửa thủ công. Vì vậy cần **đối soát định kỳ** và khả năng repair.

### 9.1. Đối soát dựa trên khóa, phiên bản và invariant

Ví dụ so MongoDB nguồn với Neo4j projection:

```text
Nguồn MongoDB:
tenant=T7, order=O-42, version=9, status=CANCELLED

Projection Neo4j:
tenant=T7, order=O-42, version=8, status=CONFIRMED

Kết luận:
Projection tụt phiên bản; đợi trong ngưỡng lag cho phép,
quá hạn thì đưa vào danh sách cần replay/rebuild.
```

Không đánh dấu mọi khác biệt ngay lập tức là lỗi: một projection eventual có cửa sổ trễ hợp lệ. Kết quả đối soát phải ghi **watermark/độ trễ quan sát**, không đọc hai nơi ở thời điểm hoàn toàn khác mà kết luận không nhất quán.

Ưu tiên phân trang theo khóa hoặc partition, chỉ lấy field cần so, hạn chế tải và dùng snapshot/cursor phù hợp. Có thể so count/digest theo batch rồi drill-down vào bản ghi sai; **count bằng nhau không chứng minh dữ liệu giống nhau**.

### 9.2. Tự sửa hay cần can thiệp?

| Sai lệch | Xử lý gợi ý | Điều kiện an toàn |
|---|---|---|
| Redis thiếu key cache | Rebuild từ nguồn có thẩm quyền khi request tiếp theo | Key chứa tenant, filter, serializer đúng |
| Neo4j projection cũ | Replay event hoặc snapshot upsert theo version | Có version guard, không xóa dữ liệu độc lập |
| Cassandra read model thiếu event | Replay từ offset/checkpoint hoặc backfill theo khóa | Event ID idempotent, partition đúng |
| Đích có dữ liệu “mồ côi” | Xác nhận nghiệp vụ/xóa mềm/tombstone trước khi dọn | Không xóa dữ liệu gốc độc lập |
| Hai nguồn tài chính độc lập mâu thuẫn | Gắn cờ và điều tra/điều chỉnh có audit | Không tự chọn bên thắng bằng last-write-wins |

Repair cần idempotent, có audit, giới hạn tốc độ, chỉ chạy trong phạm vi tenant và version đủ căn cứ. Đối soát có thể là batch nền nhưng cũng cần on-demand cho một incident cụ thể. Thống kê số record lag, backlog lâu nhất và tỷ lệ sửa thành công để biết lúc nào có vấn đề hệ thống.

### 9.3. API xử lý kết quả “chưa đồng bộ”

Ngữ nghĩa HTTP nên gắn với **nguồn có thẩm quyền**. Nếu đơn hàng đã commit tại nguồn và việc cập nhật projection là bất đồng bộ, API có thể trả thành công theo hợp đồng command, kèm `operationId` hoặc version để client tra cứu trạng thái đọc. **Không** tự trả `500` vì một projection chậm trong khi command gốc đã thành công; nhưng cũng không hứa các màn hình đọc eventual thấy ngay nếu chưa bảo đảm.

Nếu chính thao tác commit nguồn bị timeout và chưa rõ kết quả, trả trạng thái phù hợp với API contract, cho phép client query theo idempotency key hoặc thử lại cùng key. Không báo “đã rollback” nếu không có bằng chứng rollback thực tế. Tách lỗi **business rejection** khỏi lỗi **delivery lag** và lỗi **commit ambiguous** khi theo dõi.

## 10. Thiết kế kiểm thử cho các điểm lỗi khó

Một bài test chỉ cho các thao tác thành công trên môi trường local chưa kiểm được dual write. Hãy thử lỗi **tại từng cửa sổ**, đặc biệt trong lúc chuyển giao giữa commit nguồn và publish.

### Ma trận fault injection

| Tình huống tiêm lỗi | Kỳ vọng | Bằng chứng |
|---|---|---|
| Nguồn từ chối ghi | Không có event thay đổi đã commit, không trả thành công | Trạng thái nguồn và outbox không đổi |
| Crash trước commit transaction nguồn | Không có business write và outbox riêng lẻ | Đọc lại sau restart |
| Crash ngay sau commit nguồn | Business write + outbox bền vững; relay phục hồi | Outbox được tìm thấy và publish sau restart |
| Publisher timeout trước nhận ACK | Retry; event có thể lặp | Consumer effect chỉ xuất hiện một lần |
| Crash sau publish, trước mark sent | Event có thể publish lại | Dedupe/version bảo vệ đích |
| Consumer gặp lỗi tạm thời | Retry/backoff; queue giữ event | Lag giảm sau khi hệ hồi phục |
| Consumer nhận v9 trước v8 | Không ghi lùi state; delta được xử lý đúng thứ tự | Final version + dữ liệu đúng |
| Cache được invalidation trước stale fill | Không duy trì cache giá trị cũ quá SLO | Query cuối đọc đúng version |
| Migration backfill chồng lên update mới | Snapshot cũ không ghi đè event mới | Đích chứa version mới nhất |
| Event xóa đến trước event tạo cũ | Không hồi sinh bản ghi đã xóa | Tombstone/version kiểm chứng |
| Hết thời gian chờ hội tụ | Test fail có bằng chứng/độ trễ, không chờ vô hạn | Timeout + observed state |
| Hai tenant có ID trùng | Không ghi/đọc chéo tenant | Query và idempotency key có tenant |

Có thể dùng **JUnit 5**, **Testcontainers**, **Toxiproxy** hoặc một fault-injection layer trong test để dừng kết nối, tăng latency, giết relay/consumer và khởi động lại. Cần thử trên engine thật khi bảo đảm phụ thuộc MongoDB transaction, Redis TTL/Lua, Cassandra CL/partition hay Neo4j constraint; mock chỉ phù hợp để kiểm tra nhánh nghiệp vụ.

### 10.1. Unit test cho hành vi idempotent

Một reducer thuần hàm có thể kiểm tra rằng event cũ không ghi lùi một **state-transfer projection**:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

record OrderState(long version, String status) {}
record OrderEvent(long version, String status) {}

class ProjectionRuleTest {
    static OrderState apply(OrderState current, OrderEvent incoming) {
        if (incoming.version() <= current.version()) {
            return current;
        }
        return new OrderState(incoming.version(), incoming.status());
    }

    @Test
    void duplicateAndOlderEventsDoNotOverwriteNewState() {
        OrderState current = new OrderState(8, "CONFIRMED");

        current = apply(current, new OrderEvent(9, "CANCELLED"));
        current = apply(current, new OrderEvent(8, "CONFIRMED"));
        current = apply(current, new OrderEvent(9, "CANCELLED"));

        assertEquals(9, current.version());
        assertEquals("CANCELLED", current.status());
    }
}
```

Phép thử trên chỉ hợp lệ khi event mang **state đầy đủ**. Nó không thể chứng minh transaction/atomicity của database thật và không áp dụng trực tiếp cho event delta. Cần integration test để xác minh cùng quy tắc được triển khai nguyên tử dưới concurrent writers.

### 10.2. Integration test cho outbox – một trạng thái nguồn, một ý định phát

Ví dụ trình tự test với MongoDB replica set (đã cấu hình transaction), broker/relay và một projection:

```text
given
  order O-42 v7, idempotencyKey=req-123 chưa xử lý
when
  gọi confirm(req-123), chặn relay ngay sau source commit
then
  orders O-42 là v8 CONFIRMED
  outbox có event OrderConfirmed v8
  projection vẫn có thể ở v7 (chấp nhận tạm thời)
when
  restart relay; giả lập publish ACK bị mất và giao event hai lần
then
  projection eventually là v8 CONFIRMED trong deadline đã đặt
  không xuất hiện side effect nghiệp vụ trùng
  gọi lại confirm(req-123) trả cùng kết quả v8
```

Phải phân biệt **số bản ghi event thực tế trong outbox** (một ý định nghiệp vụ) và **số lần broker giao event** (có thể nhiều lần). Không assert “event chỉ được giao đúng một lần” nếu pipeline được thiết kế at-least-once. Kết thúc test cần dọn đúng namespace/tenant fixture và không chạy phá kết nối trên cluster dùng chung.

### 10.3. Kiểm thử hội tụ với thời gian chờ có giới hạn

```java
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;

await("projection reaches committed order version")
    .pollInterval(Duration.ofMillis(100))
    .atMost(Duration.ofSeconds(5))
    .untilAsserted(() -> {
        ProjectedOrder order = projectionPort.find("T7", "O-42")
            .orElseThrow(() -> new AssertionError("not projected"));
        assertEquals(8L, order.version());
        assertEquals("CONFIRMED", order.status());
    });
```

`ProjectedOrder` và `projectionPort` là adapter của integration test. `5s` chỉ là ví dụ, cần lấy từ **SLO lan truyền**; timeout của mỗi lệnh đọc driver nên ngắn hơn budget tổng. Nếu test fail, ghi version cuối, event ID, lag, số lần poll, trạng thái outbox/consumer và timestamp. Đừng dùng `Thread.sleep(5000)` cố định hoặc chờ vô hạn.

## 11. Vận hành: chỉ số nào báo partial success?

Một dual-write pipeline khỏe mạnh phải quan sát được **tình trạng chưa đồng bộ**, không chỉ tỷ lệ HTTP 200.

| Tín hiệu | Ý nghĩa | Hành động khi vượt ngưỡng |
|---|---|---|
| Outbox pending count | Số ý định chưa publish | Kiểm tra publisher, broker, lỗi schema |
| Oldest pending age | Event lâu nhất chưa được phát | Cảnh báo nếu vượt SLO |
| Consumer lag/offset | Độ trễ đích so với nguồn | Kiểm tra backlog, throughput, partition |
| Retry attempts và DLQ | Lỗi xử lý hoặc poison event | Phân loại retryable/không retryable, sửa consumer |
| Divergence by version | Nguồn và projection lệch nhau | Chạy reconciliation có giới hạn |
| Projection freshness percentile | Phân phối `tVisible - tCommit` | Đối chiếu SLO freshness |
| Deduplication hits | Event bị giao lại và được xử lý an toàn | So với retry/broker, tránh cảnh báo sai |
| Write conflicts | Concurrent update/optimistic lock | Kiểm tra hot aggregate và chính sách retry |
| API ambiguous outcomes | Request timeout không xác định commit | Tra cứu idempotency, xử lý thông báo client |
| Cache stale/invalidations | Giá trị cache cũ hoặc race | Kiểm tra key/version/TTL, luồng rebuild |

Không gắn `orderId`, `tenantId`, raw payload hay token vào nhãn metric vì tăng cardinality và rò rỉ dữ liệu. Dùng label thấp cardinality (store, operation, outcome, event type) và correlation/trace ID ở log có quyền truy cập phù hợp. Tránh log toàn bộ event chứa dữ liệu cá nhân.

### Runbook sự cố: nguồn đúng, projection chậm

1. Xác nhận một `tenantId + aggregateId` đã ẩn danh và version tại nguồn, cùng khoảng thời gian commit.
2. Kiểm tra outbox có bản ghi cho version đó; nếu **không có**, điều tra transaction/source write và ràng buộc tạo event.
3. Nếu có outbox mà chưa publish, xem lease, retry, oldest pending, broker connection.
4. Nếu broker đã nhận, xem consumer offset, DLQ, schema version, idempotency và version guard.
5. Nếu consumer báo thành công mà đích vẫn sai, kiểm tra đường đọc (cache/replica), tenant key, serializer và index/constraint.
6. Repair bằng replay/rebuild được kiểm soát; đối chiếu dữ liệu và SLO sau sửa. Lưu nguyên nhân, khoảng ảnh hưởng, số event phải xử lý và biện pháp phòng tái diễn.

Nếu nguồn và đích **đều là authoritative** hoặc liên quan thanh toán, không tự replay/cộng bù theo suy đoán. Cần quy trình đối soát nghiệp vụ, audit và trạng thái thủ công được xác nhận.

## 12. Bài thực hành tổng hợp: chuyển luồng đọc đơn hàng từ MongoDB sang Neo4j

**Bối cảnh:** hệ thống Java đang lưu đơn hàng ở MongoDB, cung cấp API tìm các đơn có quan hệ với khách hàng. Nhóm phát triển muốn tạo read model ở Neo4j để truy vấn graph và cache một phần kết quả ở Redis; Cassandra vẫn giữ lịch sử event. Một bước chuyển tiếp cũ gọi đồng bộ cả MongoDB và Neo4j, thỉnh thoảng báo lỗi 500 sau khi đơn đã ghi thành công.

**Nhiệm vụ:**

1. Vẽ failure timeline cho ba điểm: trước MongoDB commit, sau commit nhưng trước Neo4j write, và sau Neo4j commit nhưng trước Java nhận ACK. Với mỗi điểm, ghi trạng thái có thể có và phản hồi API đúng.
2. Xác định MongoDB là source of truth cho đơn hàng hay chưa; nếu Cassandra chứa sự kiện nghiệp vụ độc lập, ghi rõ trường nào không thể tái tạo từ MongoDB.
3. Thiết kế document outbox `OrderCreated/OrderConfirmed/OrderCancelled` có `eventId`, `tenantId`, `aggregateVersion`, `eventSchemaVersion`. Đưa domain write + outbox vào cùng MongoDB transaction hỗ trợ.
4. Xây publisher at-least-once và một consumer Neo4j idempotent; tạo constraint `(tenantId, orderId)` cho `Order`, version guard và xử lý deletion/tombstone.
5. Thực hiện backfill các đơn lịch sử, lưu watermark/cursor, replay sau điểm cắt; mô tả cách ngăn bản ghi version cũ ghi đè bản ghi mới.
6. Chạy shadow reads, so dữ liệu theo tenant, version, trạng thái và quan hệ. Chỉ bật canary khi mismatch không vượt ngưỡng chấp nhận và latency ổn định.
7. Tiêm lỗi relay và gửi event trùng/sai thứ tự. Dùng Awaitility đợi projection hội tụ trong deadline, rồi chứng minh HTTP retry cùng idempotency key không tạo đơn hay hiệu ứng phụ trùng.
8. Viết một báo cáo reconciliation: số record so, số mismatch ngoài cửa sổ eventual, nguyên nhân, số record repair thành công và thời gian hội tụ.

### Mẫu báo cáo kỹ thuật

```text
Incident / migration ID:
Tài nguyên nguồn và đích:
Aggregate + tenant (đã ẩn danh):
Source of truth, version, recovery point:
Business operation / idempotency key:
Outbox event ID / schema version:
Publish state / broker offset / consumer checkpoint:
Observed source state / projected state:
Failure window và bằng chứng (trace ID):
Retry và deduplication:
TTL / delete / tombstone / ordering considerations:
Reconciliation outcome:
Freshness SLO / lag thực tế:
Canary / rollback conditions:
Kết luận và action items:
```

## 13. Checklist thiết kế trước khi bật dual-write trong production

- [ ] Có chủ sở hữu rõ ràng cho từng loại dữ liệu; biết dữ liệu nào là nguồn gốc, dữ liệu nào tái tạo được.
- [ ] Có hợp đồng nhất quán và SLO lan truyền; client không bị hứa đọc ngay ở đường eventual.
- [ ] Không tồn tại khoảng crash khiến nguồn commit nhưng ý định đồng bộ bị mất mà không thể phát hiện/repair.
- [ ] Command/API có idempotency key bền vững; timeout commit mơ hồ được xử lý đúng.
- [ ] Consumer chịu được event giao lại, sai thứ tự và schema version khác nhau.
- [ ] Đã tính đến TTL, xóa, tombstone, tenant isolation, cache fill race và những side effect không thể bù.
- [ ] Migration có snapshot boundary, backfill/checkpoint, replay, shadow read, canary, rollback và cửa sổ contract.
- [ ] Có kiểm thử fault injection, reconciliation, metric backlog/lag, DLQ và runbook sửa lệch.
- [ ] Có tiêu chí cụ thể để tắt đường cũ, giữ bản backup và audit phù hợp.

## 14. Kết quả học tập mong đợi

Sau bài học, người học có thể giải thích vì sao hai thao tác ghi NoSQL thành công độc lập **không tạo một giao dịch chung**; phân tích các trường hợp thành công một phần, mất ACK và crash sau commit; lựa chọn transactional outbox/CDC hoặc saga theo ranh giới dữ liệu; triển khai idempotency và quy tắc version phù hợp với Redis, MongoDB, Cassandra, Neo4j; tổ chức migration theo Expand–Migrate–Contract; và kiểm chứng bằng fault injection, reconciliation cùng độ trễ hội tụ thực tế.

Điều cần lưu ý khi thay đổi kiến trúc dữ liệu: **sự nhất quán không đến từ việc gọi hai lệnh liên tiếp**, mà đến từ việc xác định rõ nguồn có thẩm quyền, lưu bền vững ý định đồng bộ, và có cơ chế phát hiện–sửa sai khi một phần của hệ thống không theo kịp.
