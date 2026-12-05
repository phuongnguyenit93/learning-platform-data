# Bảo toàn thứ tự và tính lũy đẳng khi ghi trì hoãn

> **Học phần:** DATA_CACHING · **Chương:** Chiến lược ghi

**Ghi trì hoãn** (*write-behind* hay *write-back*) là chiến lược trong đó ứng dụng nhận và đệm thay đổi, rồi mới ghi chúng xuống nguồn dữ liệu chuẩn theo cơ chế bất đồng bộ. Cách này có thể giảm độ trễ phản hồi ghi, gom các cập nhật lặp và giảm tải nguồn dữ liệu. Đổi lại, giữa thời điểm ứng dụng xác nhận một thay đổi và thời điểm database lưu thay đổi đó tồn tại một **khoảng chưa đồng bộ**. Trong khoảng này, tác vụ ghi có thể đến sai thứ tự, được giao lại nhiều lần, bị trì hoãn, hoặc mất vì sự cố.

Hai thuộc tính quyết định sự đúng đắn của write-behind là:

- **Bảo toàn thứ tự (ordering):** bản cập nhật cũ không ghi đè trạng thái mới; những thao tác phụ thuộc nhau được xử lý theo thứ tự nghiệp vụ đã xác định.
- **Tính lũy đẳng (idempotency):** áp dụng lại cùng **một thao tác** do retry, redelivery hoặc worker khởi động lại không tạo thêm hiệu ứng nghiệp vụ.

Hai thuộc tính này bổ sung cho nhau. Xử lý các sự kiện đúng thứ tự vẫn có thể cộng tồn kho hai lần khi cùng một thông điệp được giao lại; chống xử lý trùng vẫn có thể làm dữ liệu ghi lùi nếu worker hoàn thành sai thứ tự.

Trong module **DATA_CACHING**, chúng ta thiết kế cache để giảm độ trễ và tải nguồn nhưng vẫn kiểm soát tính đúng đắn, độ mới và dung lượng. Bài này liên kết chiến lược ghi với cache key, TTL, eviction, invalidation, cache phân tán, Caffeine, Redis, Spring Cache và các phép đo hiệu quả vận hành.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Giải thích write-behind và phân biệt **đã tiếp nhận**, **đã ghi bền vững ý định** và **đã commit nguồn**.
2. Chọn phạm vi thứ tự phù hợp: theo object, aggregate hay nhiều đối tượng liên quan.
3. Dùng version tăng đơn điệu, ràng buộc tại DB và consumer theo key để ngăn ghi đè ngược.
4. Phân biệt snapshot, patch và delta; xác định khi nào có thể gộp nhiều lượt ghi.
5. Dùng operation ID và transaction để bảo đảm retry không tạo hiệu ứng trùng.
6. Lập kế hoạch xử lý crash, backlog, sự cố cache, replay và cách kiểm chứng bằng số liệu.

## 2. Vì sao không thể chỉ cập nhật cache rồi ghi DB sau?

Giả sử một sản phẩm có trạng thái:

~~~text
Version 101: name="Bàn phím A", status=ACTIVE
Version 102: name="Bàn phím B", status=ACTIVE
Version 103: name="Bàn phím B", status=HIDDEN
~~~

API ghi các trạng thái mới vào cache theo thứ tự 101 → 102 → 103 rồi đưa việc cập nhật DB vào queue. Nhưng các worker thực hiện:

~~~text
Worker A bắt đầu xử lý v101, bị chậm.
Worker B xử lý v103, commit DB thành công.
Worker A tiếp tục, ghi v101 lên DB.
DB cuối cùng có v101 trong khi cache đang ở v103.
~~~

Nếu queue chứa lệnh `quantity += 1` thay vì toàn bộ snapshot, một worker có thể commit thành công nhưng chết trước khi ACK message. Broker sẽ giao lại cùng lệnh và hệ thống có thể **cộng hai lần**. Do đó cần bảo vệ cả thứ tự lẫn việc áp dụng trùng.

### 2.1. So sánh chiến lược ghi

| Chiến lược | Hướng xử lý chính | Ưu điểm | Rủi ro cần quản lý |
| --- | --- | --- | --- |
| **Write-through** | Ghi cache và nguồn theo đường đồng bộ có kiểm soát | Có thể xác nhận nguồn trước khi trả thành công | Đường ghi chờ nguồn; lỗi giữa cache và DB |
| **Write-around** | Ghi nguồn trước; cache được làm mới ở đường đọc | Không nạp cache với dữ liệu chỉ ghi | Invalidation, cache miss sau ghi |
| **Cache-aside write + evict** | Ghi DB rồi xóa entry liên quan | Nguồn rõ ràng là dữ liệu chuẩn | Race với loader đang chạy, dữ liệu cũ tại các tầng cache |
| **Write-behind** | Đệm ý định ghi; worker ghi xuống nguồn sau | Có thể giảm độ trễ và gom các cập nhật | Ordering, duplicate, mất thao tác, backlog, eventual consistency |

**Spring Cache `@CachePut` không tự tạo một durable write queue.** Caffeine là cache cục bộ trong JVM và không mặc định flush dữ liệu sang DB. Redis có thể lưu cache hoặc message nhưng không tự tạo transaction nguyên tử với PostgreSQL. Cơ chế ghi trì hoãn tin cậy phải được thiết kế ngoài các thao tác cache đơn thuần.

## 3. Luồng ghi và ý nghĩa của ACK

~~~mermaid
sequenceDiagram
    participant Client
    participant API
    participant Cache
    participant Log as Durable log/queue
    participant Writer
    participant DB
    Client->>API: Gửi thao tác có operationId
    API->>API: Validate, authorize, cấp version
    API->>Log: Ghi ý định + version vào log
    Log-->>API: Xác nhận bền vững theo hợp đồng
    API->>Cache: Cập nhật/đánh dấu trạng thái pending
    API-->>Client: ACK đã tiếp nhận bất đồng bộ
    Log->>Writer: Giao sự kiện (có thể lặp)
    Writer->>DB: Transaction + version fence / dedupe
    DB-->>Writer: Commit thành công
    Writer-->>Log: ACK hoàn tất
    Writer->>Cache: Refresh/invalidate theo chính sách
~~~

Sơ đồ thể hiện **các trách nhiệm**, không ngụ ý thao tác ghi log, cập nhật cache và ACK client là một transaction. Nếu log thành công nhưng cập nhật cache thất bại, hệ thống phải có chính sách đáp ứng và khôi phục phù hợp. Nếu cache được cập nhật trước nhưng ghi log thất bại, không được xác nhận một thao tác có thể mất sau restart.

### 3.1. Ba mốc trạng thái khác nhau

1. **Đã nhận:** ứng dụng nhận request nhưng chưa có cam kết lưu ý định.
2. **Đã tiếp nhận bền vững:** ý định đã được queue/log xác nhận theo mức durability đã cấu hình, có thể replay khi worker lỗi trong failure model đã cam kết.
3. **Đã commit nguồn:** worker đã ghi xong và database xác nhận transaction.

Một API ACK ở mốc 2 nên thể hiện ngữ nghĩa **“đã tiếp nhận, còn chờ xử lý”**; `202 Accepted` là một lựa chọn HTTP thường gặp. ACK không được khiến client hiểu nhầm rằng dữ liệu đã được persist vào DB ở mốc 3. Hợp đồng cần có cách quan sát pending/success/failure nếu nghiệp vụ quan tâm thời điểm commit.

### 3.2. Vấn đề về độ bền của nơi đệm

~~~text
t0: API ghi state mới vào RAM hoặc cache Redis
t1: API trả thành công
t2: Process hoặc Redis mất dữ liệu chưa được ghi bền vững
t3: DB chưa hề nhận thay đổi, không còn sự kiện để replay
~~~

Việc `cache.put` hay Redis `SET` thành công **không tự chứng minh** ý định đã đạt mức bền vững yêu cầu. Redis có chính sách persistence/replication riêng và phải kiểm tra cấu hình, điểm ACK, khả năng failover; Caffeine local có thể mất toàn bộ dữ liệu khi process chết. Nếu nghiệp vụ không chấp nhận mất thao tác đã ACK (ví dụ thu tiền, giảm tồn kho có cam kết, cấp quyền), cần nơi lưu ý định đáng tin cậy hoặc ghi nguồn đồng bộ theo hợp đồng.

## 4. Bảo toàn thứ tự: định nghĩa phạm vi đúng

Trong hệ phân tán, yêu cầu một thứ tự **toàn cục** cho tất cả sự kiện thường làm giảm khả năng song song. Thực tế nhiều trường hợp chỉ cần **thứ tự theo một đối tượng hoặc aggregate**.

| Phạm vi | Ví dụ | Yêu cầu |
| --- | --- | --- |
| Theo key | `tenant:17:product:735` | Snapshot mới hơn không bị snapshot cũ ghi đè |
| Theo aggregate | `tenant:17:cart:9001` | Thêm/đổi/xóa item theo chuỗi thao tác giỏ |
| Theo đơn hàng | `order:456` | Các chuyển trạng thái phải đúng state machine |
| Nhiều aggregate | Chuyển hàng giữa hai kho | Cần transaction/ràng buộc nghiệp vụ xuyên đối tượng |

**Version tăng đơn điệu** nên được cấp bởi điểm có thẩm quyền trong phạm vi cần ordering, ví dụ một version trong DB, một sequence theo aggregate hoặc một log position phù hợp. Không dùng wall-clock từ nhiều instance làm thứ tự duy nhất: đồng hồ có thể lệch, trùng millisecond và thời điểm phát không phải thời điểm commit. UUID dùng để nhận diện, không tự cho biết sự kiện nào mới hơn.

### 4.1. Partition theo aggregate key

Với queue có bảo đảm thứ tự theo partition, một khóa phân vùng:

~~~text
partitionKey = tenantId + ":" + aggregateId
~~~

giúp các sự kiện cùng aggregate đi vào cùng partition, để consumer có thể xử lý tuần tự. Tuy nhiên cần xem xét producer gửi đồng thời, retry/rebalance, consumer tự chạy song song, và các đường cập nhật DB không qua queue. Partition ordering chỉ bảo đảm những gì hệ thống queue và cấu hình của nó cam kết; **version fence ở DB** vẫn là tuyến bảo vệ cuối cùng chống ghi lùi cho snapshot.

## 5. Snapshot, patch và delta có ngữ nghĩa khác nhau

### 5.1. Snapshot: đặt trạng thái đầy đủ

~~~json
{
  "eventId": "evt-103",
  "aggregateKey": "tenant:17:product:735",
  "version": 103,
  "kind": "PRODUCT_SNAPSHOT",
  "state": {
    "name": "Bàn phím B",
    "status": "HIDDEN"
  }
}
~~~

Nếu snapshot `103` chứa **đủ toàn bộ trạng thái** của projection, ta có thể cho phép bản 103 ghi ngay cả khi bản 102 chưa được nhận, rồi từ chối bản 102 đến muộn. Quy tắc:

~~~text
if incoming.version > stored.version:
    replace full stored snapshot
else:
    ignore stale/duplicate version, monitor unexpected conflicts
~~~

Các snapshot cùng key có thể được gộp (coalescing) để chỉ ghi trạng thái cuối **khi** mọi trạng thái trung gian không cần audit hoặc gây side effect. Cần xác nhận snapshot thực sự tự đủ và version được cấp có thẩm quyền.

### 5.2. Patch: sửa một phần trạng thái

~~~json
{"eventId":"evt-102","version":102,"kind":"PATCH","changes":{"name":"Bàn phím B"}}
~~~

Nếu bản 103 chỉ đổi `status`, bỏ qua patch v102 sẽ khiến DB có trạng thái cuối nhưng tên cũ. Với patch, việc nhảy từ version 101 thẳng 103 **có thể không an toàn**. Cần giữ đúng thứ tự hoặc tính lại snapshot đầy đủ từ nguồn tin cậy.

### 5.3. Delta: thực hiện một hiệu ứng nghiệp vụ

~~~json
{
  "eventId": "evt-456",
  "operationId": "order-456:item-1:decrease",
  "aggregateKey": "tenant:17:inventory:735",
  "sequence": 104,
  "kind": "STOCK_DELTA",
  "delta": -2
}
~~~

Delta `stock -= 2` **không lũy đẳng** nếu chạy nguyên xi hai lần. Mỗi delta cần được áp dụng đúng một lần về mặt hiệu ứng. Nếu thiếu sequence trước đó, không được tùy tiện bỏ qua thao tác chỉ vì sequence mới hơn đã tới.

| Loại payload | Có thể bỏ qua bản cũ nếu bản mới đến trước? | Bảo vệ chủ yếu |
| --- | --- | --- |
| Snapshot **đầy đủ** | Có thể, nếu chỉ cần trạng thái cuối | Version fence |
| Patch từng trường | Thường không nếu các patch phụ thuộc nhau | Sequence và expected version |
| Lệnh cộng/trừ tồn kho | Không nếu mỗi lệnh là một thay đổi nghiệp vụ | Operation ID, transaction dedupe, bất biến và ordering |
| State transition | Không nếu phải qua từng trạng thái hợp lệ | Expected state/version + transaction |

### 5.4. Không thể gộp mọi delta

~~~text
Snapshot v101: name=A
Snapshot v102: name=B
Snapshot v103: name=C
=> có thể chỉ giữ v103 nếu hợp đồng chỉ cần trạng thái cuối.

Event 201: thu tiền
Event 202: cấp quyền
Event 203: hoàn tiền
=> không thể xóa lịch sử 201/202 rồi chỉ ghi trạng thái "đã hoàn".
~~~

Coalescing giúp giảm lượt ghi DB, nhưng chỉ hợp lệ nếu không làm mất bất biến, lịch sử audit, thanh toán hoặc các side effects cần thiết.

## 6. Ngăn snapshot ghi lùi bằng version fence tại PostgreSQL

Giả sử bảng projection chỉ chứa một snapshot mới nhất cho mỗi sản phẩm và mọi event là snapshot **đầy đủ** của projection đó.

~~~sql
CREATE TABLE product_projection (
    tenant_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    version BIGINT NOT NULL,
    name TEXT NOT NULL,
    status TEXT NOT NULL,
    PRIMARY KEY (tenant_id, product_id)
);
~~~

Writer ghi có điều kiện ngay trong DB:

~~~sql
INSERT INTO product_projection
    (tenant_id, product_id, version, name, status)
VALUES
    (:tenantId, :productId, :version, :name, :status)
ON CONFLICT (tenant_id, product_id)
DO UPDATE SET
    version = EXCLUDED.version,
    name = EXCLUDED.name,
    status = EXCLUDED.status
WHERE product_projection.version < EXCLUDED.version;
~~~

| Version đang lưu | Version sự kiện | Kết quả |
| ---: | ---: | --- |
| 101 | 102 | Nhận và commit v102 |
| 103 | 102 | Từ chối cập nhật cũ |
| 103 | 103 | Không thay đổi |

Câu lệnh này tránh race của phương án `SELECT version` rồi cập nhật không có điều kiện. Với hai worker cùng cập nhật một hàng, DB kiểm tra điều kiện ở điểm ghi. Tuy nhiên:

- Hai sự kiện **cùng version nhưng payload khác nhau** là vi phạm hợp đồng cấp version. Không được coi chúng là duplicate hợp lệ; cần phát hiện bằng hash, event log hoặc kiểm tra phù hợp.
- Nếu sự kiện chỉ là patch, việc nhận v103 mà thiếu v102 có thể làm mất trường cần cập nhật.
- Bảo vệ một hàng không tự bảo đảm tính đúng đắn của giao dịch liên quan nhiều hàng.

### 6.1. Khi bắt buộc xử lý đủ từng sự kiện

Với delta hoặc state transition có chuỗi bắt buộc, có thể yêu cầu:

~~~text
if event.sequence == stored.sequence + 1:
    apply event atomically, advance sequence
elif event.sequence <= stored.sequence:
    check for legitimate duplicate / stale event
else:
    hold, retry or reconcile missing sequence
~~~

Điều kiện và cập nhật phải diễn ra **nguyên tử** ở nguồn. Nếu version được cấp không liên tục theo thiết kế, quy tắc “+1” phải được thay bằng mô hình thứ tự/điểm kiểm tra phù hợp. Không lẫn lộn “bản mới hơn thắng” với “đã áp dụng tất cả các thao tác”.

## 7. Tính lũy đẳng trước cơ chế retry và redelivery

Một kịch bản thường xảy ra:

~~~text
Queue giao event stock -= 2 cho Worker A.
Worker A commit DB thành công.
Worker A chết trước khi ACK queue.
Queue giao lại đúng event đó cho Worker B.
Nếu Worker B trừ tiếp => dữ liệu bị trừ hai lần.
~~~

Do đó, hệ thống thường chọn **at-least-once delivery + idempotent effect**, thay vì giả định queue sẽ không bao giờ giao trùng.

### 7.1. Operation ID phải ổn định qua các lần thử

Một mẫu tốt:

~~~text
tenant=17:stock-decrease:order=456:item=1
~~~

Cùng ý định nghiệp vụ phải giữ **cùng** operation ID khi client retry, producer phát lại, worker retry hoặc broker redeliver. Hai ý định hợp lệ khác nhau phải có ID khác. Một UUID mới được sinh **ở mỗi lần retry của worker** không thể dùng để chống duplicate. `eventId` dùng nhận dạng thông điệp có thể khác `operationId`: producer có thể phát nhiều message cho cùng một thao tác.

### 7.2. Transaction + unique constraint cho hiệu ứng cộng/trừ

Ví dụ dùng PostgreSQL, cùng một database chứa `inventory` và bảng dấu vết thao tác:

~~~sql
CREATE TABLE processed_operations (
    tenant_id BIGINT NOT NULL,
    operation_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, operation_id)
);
~~~

Pseudocode xử lý **trong một DB transaction**:

~~~text
BEGIN TRANSACTION
  marker = INSERT INTO processed_operations(tenant_id, operation_id)
           VALUES (:tenantId, :operationId)
           ON CONFLICT DO NOTHING
           RETURNING operation_id

  if marker was not inserted:
      COMMIT
      return ALREADY_APPLIED

  UPDATE inventory
     SET quantity = quantity + :delta
   WHERE tenant_id = :tenantId
     AND product_id = :productId
     AND quantity + :delta >= 0

  if update affected != 1 row:
      ROLLBACK
      return REJECTED_OR_RETRYABLE_BY_POLICY

COMMIT
return APPLIED
~~~

**Vì hai thao tác cùng transaction**, crash trước commit sẽ rollback marker và thay đổi tồn kho; crash sau commit khiến retry thấy marker và bỏ qua hiệu ứng. Unique constraint giúp chống hai worker đồng thời ghi cùng operation ID. Điều kiện `quantity + delta >= 0` là ví dụ về một bất biến cần bảo vệ nguyên tử; hệ thống thật còn phải xét đặt giữ hàng, state machine, kiểm soát phiên bản và các giới hạn nghiệp vụ.

Nếu phải thao tác với một **hệ thống bên ngoài DB** (gửi tiền, gọi API thanh toán, phát email), transaction PostgreSQL không bao trùm side effect đó. Cần thiết kế idempotency với hệ thống đích, transactional outbox/saga hoặc một giao thức phục hồi tương ứng.

### 7.3. Không xóa marker quá sớm

Marker dedupe phải tồn tại lâu hơn khoảng thời gian thao tác có thể xuất hiện lại, bao gồm retention/replay của broker, manual redrive từ DLQ, retry phía API và cửa sổ phục hồi sau sự cố. TTL 5 phút của cache **không phải** bằng chứng operation ID có thể xóa sau 5 phút. Nếu buộc phải giới hạn dung lượng, cần chiến lược checkpoint/partition/retention tương ứng với replay horizon thực tế.

## 8. Ordering và idempotency phối hợp

Ví dụ với snapshot:

~~~text
E101: snapshot price=100, version=101
E102: snapshot price=110, version=102
E103: snapshot price=120, version=103

Thứ tự hoàn tất: E103, E101, E102, E103 (duplicate).
Version fence => DB giữ price=120, version=103.
~~~

Kết quả đúng vì snapshot đủ thông tin và worker từ chối mọi version thấp hơn. Nhưng nếu E101/E102/E103 còn gửi thông báo, thanh toán hoặc tính phí mỗi lần xử lý thì **version fence trên bảng snapshot không ngăn được side effect lặp**.

Với delta tồn kho, operation ID và transaction bảo đảm một delta chỉ có một hiệu ứng; nếu thứ tự ảnh hưởng kết quả (tồn = 1, trừ 2 trước khi cộng 5 khác với cộng 5 rồi trừ 2), cần giữ sequence và bất biến. **Dedupe không quyết định thứ tự.**

| Khái niệm | Phạm vi bảo đảm |
| --- | --- |
| *At-most-once* delivery | Có thể mất event, không tự bảo đảm mọi thay đổi đều được ghi |
| *At-least-once* delivery | Có thể có duplicate; handler phải idempotent |
| *Exactly-once* trong broker/stream | Chỉ bảo đảm theo phạm vi sản phẩm và cấu hình cụ thể, không tự áp dụng vào DB ngoài |
| *Effectively once* tại DB | Dùng transaction, unique constraint, version fence để duplicate không tạo hiệu ứng lặp |
| *Per-key ordering* | Sự kiện liên quan một aggregate có thứ tự theo hợp đồng producer/queue/consumer |

Không nên tuyên bố “exactly once end-to-end” chỉ nhờ tính năng queue. Khi consumer chết sau commit DB nhưng trước ACK, hệ thống vẫn phải giải thích được vì sao redelivery không tạo hiệu ứng mới.

## 9. Chọn nơi đệm và điểm ghi bền vững

| Nơi lưu thay đổi | Điều có lợi | Điều chưa được bảo đảm |
| --- | --- | --- |
| Caffeine local | Ghi/đọc rất nhanh trong JVM | Restart hoặc eviction có thể làm mất pending change; instance khác không thấy |
| Redis shared | Nhiều instance có thể đọc cùng trạng thái | AOF/replica/eviction và ACK phải được cấu hình; không có transaction nguyên tử với DB |
| Durable queue/log | Có replay, tách tốc độ tiếp nhận khỏi tốc độ commit | Redelivery, backlog, ordering, worker lỗi và DB vẫn cần xử lý |
| Database + transactional outbox | Ý định và outbox có thể commit trong cùng DB transaction | Đường ACK phụ thuộc DB; gần event-driven/write-through hơn cache-only write-behind |

Một thiết kế an toàn cho thay đổi không được phép mất cần một **bản ghi ý định bền vững** độc lập với dữ liệu cache có thể bị TTL/eviction. Nếu cache bị xóa trước khi worker flush, ý định vẫn phải khôi phục được từ log. Nếu queue hỏng trước khi ACK, API không được hứa rằng thao tác đã được lưu.

## 10. Pipeline minh họa: snapshot theo sản phẩm

~~~mermaid
flowchart TD
    A["API nhận operationId"] --> B["Authorize và validate"]
    B --> C["Cấp sequence/version có thẩm quyền"]
    C --> D["Ghi durable event"]
    D --> E["ACK pending persistence"]
    D --> F["Consumer theo tenant:product"]
    F --> G{"Kiểu payload?"}
    G -->|"Full snapshot"| H["DB UPSERT có version fence"]
    G -->|"Delta/transition"| I["DB transaction: dedupe + sequence + invariants"]
    H --> J["DB commit"]
    I --> J
    J --> K["ACK queue/checkpoint"]
    J --> L["Invalidate/refresh cache đọc"]
    F --> M["Retry có backoff khi lỗi tạm"]
    M --> F
    F --> N["DLQ/điều tra cho lỗi không thể tự khắc phục"]
~~~

Một message tối thiểu có thể mang:

~~~json
{
  "eventId": "evt-104",
  "operationId": "edit-product-req-7041",
  "aggregateKey": "tenant:17:product:735",
  "sequence": 104,
  "schemaVersion": 2,
  "kind": "PRODUCT_SNAPSHOT",
  "occurredAt": "2026-01-12T09:30:00Z",
  "payload": {
    "name": "Bàn phím cơ",
    "status": "ACTIVE"
  }
}
~~~

`schemaVersion` xác định cách hiểu/giải mã payload; `sequence` thể hiện thứ tự nghiệp vụ; `operationId` giữ nguyên khi retry; `eventId` hỗ trợ truy vết bản message. `occurredAt` hữu ích cho observability nhưng không thay thế sequence. Nếu payload chỉ là patch, phải ghi đúng `kind` và xử lý theo hợp đồng patch.

### 10.1. Xử lý worker theo loại kết quả

| Kết quả khi xử lý | Hành động thích hợp |
| --- | --- |
| Commit thành công | ACK message; cập nhật/invalidate cache theo hợp đồng |
| Duplicate đã commit | Không áp dụng lại, ACK sau khi xác minh marker |
| Snapshot version cũ | Bỏ qua ở DB, ghi metric, ACK theo chính sách |
| Thiếu event sequence trước đó | Giữ chờ/retry/reconcile; không vượt qua delta bắt buộc |
| DB timeout/mất kết nối | Retry có backoff/jitter, giới hạn retry và concurrency |
| Payload sai schema hoặc poison message | Cô lập/DLQ và quy trình xử lý; không retry vô hạn |
| Vi phạm bất biến nghiệp vụ | Trả trạng thái reject/failure rõ; không ACK như đã áp dụng thành công |

Đối với queue có ordering theo partition, một poison message có thể chặn partition. Phải xác định khi nào được bỏ qua và cách khôi phục sự kiện thiếu; bỏ qua một delta bắt buộc rồi tiếp tục có thể làm dữ liệu sai vĩnh viễn.

## 11. Đọc trong lúc DB chưa ghi xong

Sau khi API nhận snapshot v104, tình trạng sau có thể tồn tại:

~~~text
Cache / trạng thái pending = version 104
Database projection     = version 103
~~~

Nếu request A đọc cache thấy v104, nhưng request B cache miss đọc DB thấy v103, hệ thống có thể trả về kết quả khác nhau trong một khoảng thời gian. Đây là **eventual consistency** và cần được mô tả thành hợp đồng:

- **Read-your-writes:** người vừa ghi có phải nhìn thấy thay đổi ngay không? Có thể dùng pending overlay, minVersion token hoặc đợi commit.
- **Monotonic reads:** người đã thấy v104 có được phép nhìn lại v103 không?
- **Source of truth:** cache đang giữ pending state hay chỉ giữ projection đã commit?
- **Error resolution:** nếu worker không bao giờ commit được, trạng thái pending được báo lỗi, hoàn tác hay bù trừ thế nào?
- **Thời hạn đồng bộ:** từ ACK đến DB commit có SLO bao lâu?

Cache-aside đọc DB v103 không được vô tình ghi đè pending v104 khi hợp đồng yêu cầu đọc mới hơn. Với quyền truy cập, thanh toán và tồn kho chính thức, thường cần bảo đảm mạnh hơn một pipeline write-behind thông thường.

### 11.1. Invalidation sau commit vẫn phải có

Ghi mới vào DB có thể ảnh hưởng object, query result, trang và tập hợp. Ví dụ đổi danh mục sản phẩm làm cả `product:735` lẫn các page/collection của danh mục cũ và mới bị sai. Khi DB commit, cần refresh hoặc invalidate đúng các biểu diễn liên quan.

Trong cache nhiều tầng Caffeine L1 → Redis L2, chỉ xóa Redis không tự xóa entry local trên mọi JVM. Phải thiết kế propagation/TTL/generation theo giới hạn độ mới. Giữ bản pending trong cache đòi hỏi phân biệt pending và committed version, tránh một evict/loader đến muộn ghi lùi trạng thái.

## 12. Caffeine, Redis và Spring Cache trong write-behind

**Caffeine:** phù hợp cache local rất nhanh và tối ưu read-path. Nó không tự đảm bảo một thay đổi pending đã được lưu bền vững; không được dùng eviction/TTL của Caffeine như cơ chế định kỳ flush duy nhất cho thay đổi nghiệp vụ bắt buộc không mất.

**Redis:** phù hợp cache shared, có thể dùng như một thành phần lưu trạng thái hoặc queue/stream. Nhưng Redis Streams, consumer group và pending list **không tạo transaction nguyên tử** với PostgreSQL. Cần thiết kế persistence, failover, message ACK, redelivery, dedupe và backpressure. Không mặc định `SET` thành công đồng nghĩa event đã fsync hoặc replica đủ cho failure model.

**Spring Cache:** là abstraction để dùng cache bằng annotation. Ví dụ:

~~~java
@CachePut(
    cacheNames = "productPublicViewV3",
    key = "#tenantId + ':' + #productId"
)
public ProductPublicViewV3 updateCachedView(
        long tenantId,
        long productId,
        ProductPublicViewV3 view) {
    return view;
}
~~~

Đoạn code **chỉ cập nhật cache theo cơ chế Spring Cache** khi phương thức được interceptor xử lý; nó không tự tạo log bền vững, cấp version, chống duplicate hay đảm bảo DB commit. Nếu muốn write-behind thật sự, cần xây các bước enqueue, worker, transaction, state pending và invalidation rõ ràng. Trong cấu hình proxy thông thường, self-invocation có thể bỏ qua cache interceptor.

## 13. Backpressure: ghi trì hoãn không xóa tải nguồn

Write-behind chuyển việc ghi sang thời điểm sau; nếu tốc độ event đến cao hơn khả năng commit lâu dài, backlog sẽ tăng.

Ví dụ hệ thống tiếp nhận 2.000 event/giây nhưng worker chỉ ghi được 1.600 event/giây:

~~~text
Backlog tăng = 2.000 - 1.600 = 400 event/giây
Sau 10 phút = 400 × 600 = 240.000 event
~~~

Nếu lúc đó **ngừng nhận thêm** và giữ throughput 1.600 event/giây, thời gian xả hết backlog tối thiểu khoảng `240.000 / 1.600 = 150 giây`. Nếu tiếp tục nhận 2.000 event/giây thì backlog không thể tự giảm với tốc độ xử lý hiện tại.

| Dấu hiệu | Hành động cần xem xét |
| --- | --- |
| Backlog và tuổi message tăng liên tục | Nâng công suất hợp lý, tối ưu batch/transaction hoặc giảm tốc tiếp nhận |
| DB CPU/lock cao | Giảm đồng thời, giới hạn batch, tối ưu truy vấn |
| Một key quá nóng | Giữ thứ tự theo key; cân nhắc gộp snapshot an toàn |
| Retry storm | Backoff+jitter, circuit breaker, phân loại lỗi, DLQ |
| Redis sắp hết RAM | Bảo đảm log độc lập cache eviction, backpressure |
| Pending vượt SLO | Hiển thị pending/failure, cảnh báo và cơ chế phục hồi |

Nếu DB hỏng kéo dài và queue sắp vượt ngân sách, hệ thống phải có khả năng **tạm ngừng hoặc từ chối thao tác mới** bằng trạng thái rõ ràng thay vì ACK thành công không giới hạn.

## 14. Kiểm thử đồng thời và phục hồi

| Ca kiểm thử | Thiết lập | Kỳ vọng |
| --- | --- | --- |
| Snapshot đảo thứ tự | Ghi v102 trước v101 | DB cuối cùng vẫn v102 |
| Giao trùng snapshot | Giao v102 hai lần | Không tạo hiệu ứng phụ ngoài quy định |
| Cùng version, payload khác | Hai sự kiện v102 khác nhau | Phát hiện vi phạm hợp đồng |
| Giao trùng delta | Giao lại `stock -= 2` cùng operation ID | Chỉ giảm tồn kho đúng một lần |
| Hai delta riêng | Hai operation ID khác nhau | Không bị dedupe nhầm |
| Delta thiếu sequence | Nhận 104 khi chưa nhận 103 | Không bỏ qua event bắt buộc |
| Crash trước DB commit | Dừng worker trong transaction | Không có marker thành công giả; có thể replay |
| Crash sau DB commit nhưng trước queue ACK | Giao lại message | Không cộng/trừ lần hai |
| Cache evict trước khi flush | Xóa entry cache đang pending | Ý định đã ACK vẫn còn trong log bền vững |
| Log/queue lỗi trước API ACK | Không ghi được event | API không báo tiếp nhận bền vững |
| DB lỗi dài hạn | Retry và backlog tăng | Backpressure, cảnh báo, không mất event đã ACK |
| Consumer rebalance | Chuyển partition khi có message chưa ACK | Không phá ordering/dedupe tại DB |
| Hai tầng cache khác version | Redis mới, Caffeine cũ | Không trả dữ liệu trái SLO về độ mới |

### 14.1. Timeline kiểm chứng version fence

~~~text
T0: DB đang ở v100.
T1: Worker A nhận snapshot v101, tạm dừng ngay trước DB write.
T2: Worker B nhận snapshot v102, commit thành công.
T3: Worker A tiếp tục, cố ghi v101.
T4: Assert DB.version == 102 và payload == snapshot v102.
T5: Giao lại v102, assert DB không thay đổi.
~~~

Đối với delta, viết bài test “commit rồi crash trước ACK”, sau đó replay và xác nhận tổng hiệu ứng đúng một lần. Kiểm tra với DB thật khi cần xác minh ràng buộc unique và transaction, thay vì chỉ kiểm tra mock.

## 15. Metrics và tiêu chí chấp nhận

| Metric logic | Ý nghĩa | Dấu hiệu bất thường |
| --- | --- | --- |
| `queue_backlog` | Số event chưa xử lý | Tăng mãi dù tải ổn định |
| `oldest_pending_age_seconds` | Tuổi event chưa commit lâu nhất | Vượt SLO ACK-to-commit |
| `commit_latency_seconds` p95/p99 | Thời gian để DB commit | Tăng do nghẽn nguồn |
| `redelivery_total`, `duplicate_skipped_total` | Mức retry và dedupe | Tăng đột biến |
| `stale_version_rejected_total` | Số snapshot cũ bị fence | Tăng sau đổi consumer/partition |
| `sequence_gap_total` | Delta bị thiếu version trước | Nguy cơ mất/đảo thứ tự |
| `dlq_depth`, `failed_writes_total` | Những event chưa thể commit | Cần can thiệp/replay |
| `cache_version_lag` | Cache và DB khác version bao lâu | Độ cũ vượt hợp đồng |
| DB CPU, locks, query/s | Tải nguồn thực tế | Batch hoặc retry gây bão hòa |
| Redis memory, eviction, hit | Chi phí cache | Thiếu tài nguyên và rủi ro pending nếu thiết kế sai |

Tên metric là minh họa. Không dùng event ID, user ID hoặc full cache key làm metric label vì cardinality lớn và nguy cơ lộ dữ liệu. Hãy dùng tracing/log có kiểm soát để điều tra từng event.

Ví dụ SLO giả định: p95 từ ACK log bền vững đến DB commit ≤ 2 giây ở tải thiết kế; không làm mất event đã ACK trong failure model đã công bố; duplicate có thể xảy ra ở queue nhưng **hiệu ứng trùng tại DB bằng 0**; backlog không tăng vô hạn. Con số 2 giây cần điều chỉnh theo yêu cầu sản phẩm.

## 16. Bài tập tình huống

Một ứng dụng thương mại điện tử dùng Redis làm cache trạng thái giỏ hàng, queue bền vững để chuyển thay đổi và PostgreSQL làm nguồn lưu dài hạn. Người dùng gửi nhanh:

~~~text
S1: thêm sản phẩm A, số lượng 1
S2: đổi số lượng A thành 3
S3: xóa sản phẩm A
~~~

Trong lúc queue đang xử lý:

- S3 được worker khác commit **trước** S2.
- Worker xử lý S2 chết sau DB commit nhưng trước ACK queue.
- Broker giao lại S2; Redis vẫn hiển thị giỏ trống theo S3 nhưng DB có thể bị ghi lùi thành “A số lượng 3”.

**Câu hỏi:** (1) Vì sao xử lý message theo thứ tự hoàn tất worker gây lỗi? (2) Với giỏ hàng chỉ cần trạng thái cuối, nên dùng snapshot hay delta? (3) Đặt `aggregateKey`, `sequence`, `operationId` như thế nào? (4) Chống duplicate khi S2 bị giao lại ra sao? (5) Checkout có thể chỉ tin trạng thái cache hay cần bảo đảm mạnh hơn? (6) Những bài kiểm thử nào bắt buộc trước rollout?

### Gợi ý giải

1. Thứ tự worker hoàn tất **không phải thứ tự ý định**; S2 đến muộn làm DB ghi lùi trạng thái sau S3.
2. Nếu chỉ trạng thái cuối quan trọng, gửi **snapshot đầy đủ** của giỏ với version tăng đơn điệu và áp dụng version fence; nếu mỗi thao tác cần audit/side effect, dùng chuỗi event với ordering và dedupe.
3. `aggregateKey` nên chứa tenant và cart ID; `sequence` được cấp có thẩm quyền theo giỏ; `operationId` giữ nguyên khi client retry cùng hành động.
4. Snapshot dùng version fence và phát hiện cùng version khác payload. Delta cần marker operation ID và transaction nguyên tử với cập nhật DB.
5. Checkout tạo đơn hàng, thu tiền và trừ tồn kho cần transaction/bất biến phù hợp ở nguồn; không mặc định rằng Redis hiển thị giỏ trống có nghĩa checkout đã commit.
6. Thử đảo thứ tự, duplicate, crash trước/sau DB commit, replay, queue lỗi, cache eviction, backlog, restart, rebalance và nhất quán giữa cache/DB.

## 17. Checklist review thiết kế

~~~text
Dữ liệu nào được phép eventual consistency và trong bao lâu?
API ACK ở mốc đã nhận, log bền vững hay DB commit?
Ý định ghi được lưu ở đâu để crash không làm mất?
Cache bị eviction/restart có làm mất pending change không?
Ordering theo aggregate key nào? Ai cấp sequence/version?
Payload là snapshot đầy đủ, patch hay delta?
Có được coalescing hay phải lưu từng thay đổi?
Version fence/expected version có được kiểm tra nguyên tử tại DB?
Operation ID có ổn định qua retry và replay không?
Dedupe marker có nằm cùng transaction với hiệu ứng DB không?
Retention marker có đủ dài cho DLQ redrive/broker replay?
Thiếu sequence hoặc poison message xử lý thế nào?
Worker chết sau commit trước queue ACK thì sao?
Side effect ở hệ thống ngoài DB chống trùng ra sao?
Reader có cần read-your-writes/monotonic reads không?
Những cache object/query/page/collection nào cần invalidate?
Queue backlog quá lớn hoặc DB lỗi dài hạn thì backpressure thế nào?
Metrics: backlog, oldest age, p95 commit, duplicate, version conflict, DLQ:
Đã thử ghi ngược, duplicate, crash, reboot, rebalance và recovery?
~~~

**Ghi nhớ:** Ghi trì hoãn chỉ đáng dùng khi hệ thống có thể giữ được **ý định ghi đã ACK**, quyết định chính xác **thứ tự có thẩm quyền** và bảo đảm **retry không tạo hiệu ứng trùng**. Snapshot đầy đủ thường dùng version fence để ngăn ghi lùi; delta cần operation ID, transaction dedupe và quy tắc sequence/bất biến. Redis, Caffeine và Spring Cache chỉ là những thành phần hỗ trợ; tính đúng đắn phải được chứng minh tại nguồn dữ liệu và qua kiểm thử crash, replay, mất kết nối và quá tải.
