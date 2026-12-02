# Đồng bộ dữ liệu ban đầu rồi tiếp nối thay đổi mà không bỏ sót

## 1. Bài toán: sao chép 20 triệu bản ghi trong khi người dùng vẫn ghi dữ liệu

Một ứng dụng Java quản lý đơn hàng sử dụng **MongoDB** làm nguồn dữ liệu có thẩm quyền. Đội phát triển muốn dựng một **read model tìm kiếm** trên Elasticsearch/OpenSearch để tìm đơn theo trạng thái, khách hàng và từ khóa. Kho nguồn có hàng triệu tài liệu; việc sao chép lần đầu mất nhiều giờ. Trong khoảng đó, người dùng vẫn tạo, sửa, hủy và xóa đơn.

Nếu chỉ thực hiện:

~~~text
1. Query toàn bộ MongoDB.
2. Ghi tất cả vào search index.
3. Bật change stream / CDC.
~~~

thì một đơn được tạo **sau khi máy quét đã đi qua vị trí của nó nhưng trước khi CDC bắt đầu** có thể không được chuyển sang search index. Một đơn đã xóa có thể bị một bản snapshot cũ ghi lại, dẫn tới **hồi sinh dữ liệu**.

Đây là vấn đề **đồng bộ ban đầu (initial load / backfill / snapshot) và tiếp nối thay đổi (change data capture, CDC) không tạo khoảng trống**. Nó khác với bài toán đơn giản “đọc 100 documents rồi insert sang kho khác”.

Trong chương **Thay đổi và đồng bộ** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, người học đã có bối cảnh truy cập các mô hình NoSQL document, key–value, wide-column và graph bằng Java, đặc biệt MongoDB, Redis, Cassandra, Neo4j. Bài này kết nối các driver với nguyên lý **đúng dữ liệu, đúng thứ tự, có thể khôi phục và quan sát được** khi chuyển dữ liệu sang một kho dẫn xuất.

### 1.1. Mục tiêu học tập

Sau bài, bạn có thể:

- Giải thích tại sao **snapshot trước rồi mới bật CDC** có thể bỏ sót writes và vì sao CDC trước khi backfill cần buffer/retention phù hợp.
- Thiết kế mốc đồng bộ `W0`, source checkpoint, replay window và ranh giới cắt chuyển `Wcut`.
- Phân biệt **at-least-once**, **không bỏ sót**, **không ghi lùi revision** và **exactly-once end-to-end**.
- Triển khai phiên bản đơn điệu, idempotent projection và tombstone để chống dữ liệu cũ ghi đè dữ liệu mới.
- Dùng MongoDB change streams, resume token và Java driver ở các điểm phù hợp; hiểu giới hạn của `fullDocument=UPDATE_LOOKUP`.
- So sánh snapshot + CDC với outbox, Debezium/Kafka, Cassandra CDC, Neo4j CDC và change streams/feeds của các kho khác.
- Xây quy trình chạy lại sau crash, chống lỗ hổng checkpoint, phát hiện sự kiện xóa và cutover không mất writes.
- Viết test theo dòng thời gian cạnh tranh và có tiêu chí **GO/NO-GO** trước khi đổi read routing.

> **Bất biến quan trọng:** Sau khi backfill và catch-up tới một ranh giới nguồn đã xác minh, mọi thay đổi có thẩm quyền trong phạm vi ấy phải **được phản ánh đúng hoặc được ghi nhận là ngoại lệ cần sửa**, kể cả **INSERT, UPDATE, REPLACE và DELETE**. Kết quả đồng bộ không được chỉ dựa vào “hai kho có cùng số documents”.

## 2. Phân biệt snapshot, change stream, event log và read model

### 2.1. Các thành phần

| Thành phần | Vai trò | Điều không tự bảo đảm |
|---|---|---|
| **Source of truth** | Quyết định trạng thái có thẩm quyền của mỗi entity | Không tự đồng bộ các read models |
| **Initial snapshot** | Liệt kê trạng thái nền tại một giai đoạn | Không tự bao phủ writes phát sinh sau mốc |
| **CDC/change stream** | Phát sinh các thay đổi từ nguồn và vị trí có thể tiếp tục | Không mặc định giữ sự kiện vô hạn hay toàn cục một thứ tự |
| **Durable buffer/log** | Giữ các thay đổi khi snapshot đang chạy và cho replay | Không thay tính đúng của event schema |
| **Projector/indexer** | Áp dụng snapshot/delta sang kho đích | Không tự biết event mới/cũ nếu thiếu revision |
| **Checkpoint** | Vị trí nguồn đã xử lý bền vững | Không phải trạng thái đích nếu lưu sai thứ tự |
| **Read routing/alias** | Xác định kho đích đang phục vụ người dùng | Không tự bắt kịp lag hoặc sửa dữ liệu |

### 2.2. Kiến trúc mẫu

~~~mermaid
flowchart LR
    API["Java Order Service"]
    SRC[("MongoDB Orders\nnguồn có thẩm quyền")]
    SNAP["Snapshot reader\nphân trang ổn định"]
    CDC["Change stream / Outbox\nsource cursor"]
    LOG[("Durable change log\nretention đủ dài")]
    APPLY["Java Projector\nrevision guard + delete"]
    DST[("Search index v2\nread model")]
    READ["Search API\nread alias"]
    API --> SRC
    SRC --> SNAP --> APPLY
    SRC --> CDC --> LOG --> APPLY
    APPLY --> DST --> READ
~~~

Ở đây pipeline **snapshot** và pipeline **thay đổi** có thể chạy chồng nhau. Điều quan trọng là hai luồng phải cùng quy tắc áp dụng **document ID, source revision, deletes và idempotency** để một snapshot cũ không ghi đè một event mới.

### 2.3. Một event ví dụ

~~~json
{
  "eventId": "evt-9c71",
  "aggregateType": "Order",
  "tenantId": "t01",
  "aggregateId": "O-108",
  "sourceRevision": 42,
  "operation": "UPSERT",
  "occurredAt": "2026-11-29T09:10:00Z",
  "schemaVersion": 3,
  "snapshot": {
    "status": "PAID",
    "totalMinor": 255000,
    "customerId": "C-19"
  }
}
~~~

Các giá trị chỉ minh họa. `sourceRevision` phải do **nguồn nghiệp vụ phát hành** theo quy tắc đơn điệu cho mỗi aggregate (hoặc nguồn có quy tắc ordering tương đương); không lấy thời điểm consumer xử lý làm source revision.

Nếu một event chỉ chứa delta (như `INCREMENT` hoặc `ADD_TAG`), không được áp dụng thuật toán “giữ revision lớn nhất” một cách máy móc: thiếu revision trung gian có thể làm thiếu tác động. Phải xác định rõ event **full-state snapshot** hay **delta**.

## 3. Ba cuộc đua dữ liệu làm snapshot–CDC bị sai

### 3.1. Cuộc đua A: bắt đầu CDC quá muộn

~~~mermaid
sequenceDiagram
    participant S as Source DB
    participant B as Snapshot reader
    participant C as CDC consumer
    participant D as Destination
    B->>S: Quét các trang snapshot
    S-->>B: Trang chứa Order A
    S->>S: Tạo Order B (sau vùng đã quét)
    B->>D: Ghi Order A, ... vào đích
    Note over S,C: Snapshot đã kết thúc mới mở CDC
    C->>S: Start change stream từ hiện tại
    Note over D: Order B có thể bị bỏ sót vĩnh viễn
~~~

Hệ thống có thể chạy hoàn toàn không exception, số record chênh ít và không ai phát hiện ngay. Không được xem “snapshot job thành công, rồi CDC job thành công” là bằng chứng **không có khoảng trống**.

### 3.2. Cuộc đua B: bản sao cũ đến sau thay đổi mới

~~~text
t0: Source O-108 rev 41 = PENDING.
t1: Snapshot reader lấy rev 41, gửi chậm.
t2: Source commit rev 42 = PAID.
t3: CDC event rev 42 áp dụng vào đích.
t4: Snapshot rev 41 mới tới đích và ghi đè.

Kết quả sai nếu không có revision guard:
    Destination rev 41 = PENDING.
~~~

Không thể khắc phục cuộc đua B chỉ bằng việc “bắt đầu CDC trước” nếu snapshot và live events còn có thể ghi chung một đích. Chúng phải có **cùng quy tắc phân xử phiên bản** hoặc một protocol tách pha/backfill/catch-up chặt chẽ.

### 3.3. Cuộc đua C: xóa trong lúc quét

~~~text
t0: Snapshot đã lấy O-108 rev 41.
t1: Source DELETE O-108 ở rev 42.
t2: CDC xử lý DELETE ở đích.
t3: Snapshot cũ rev 41 ghi lại O-108.
~~~

Nếu không có **tombstone/version của DELETE**, một item đã bị xóa có thể “hồi sinh”. Thêm nữa, với delete ở nguồn, việc GET hiện tại trả “không tồn tại” không luôn cho biết **revision của lần xóa**; thiết kế cần lưu dấu vết xóa đủ lâu theo replay horizon.

### 3.4. Bảng phân loại các vấn đề

| Dấu hiệu | Nguyên nhân điển hình | Cách bảo vệ |
|---|---|---|
| Đơn mới thiếu ở đích | CDC bắt đầu sau khoảng snapshot | Capture-before-snapshot / snapshot watermark nhất quán |
| Trạng thái đích đi lùi | Snapshot/retry cũ ghi sau event mới | Source revision guard hoặc merge đúng semantics |
| Đơn đã xóa tái xuất hiện | DELETE không có tombstone/version guard | Durable deletion protocol |
| Trùng entity ở đích | Random ID mỗi lần replay | Stable destination ID và idempotent mutation |
| Snapshot đã đầy đủ nhưng đích vẫn lag | Consumer chưa tới checkpoint | Kiểm tra source/target watermarks và DLQ |
| Count bằng nhau nhưng dữ liệu khác | Một item thiếu, một item thừa, version sai | Reconciliation theo ID, version, hash, deletes |
| CDC ngừng sau nhiều ngày | Resume token/offset hết retention | Phát hiện gap, tái snapshot theo protocol |

**Mục tiêu của quy trình đúng là loại bỏ cả A, B và C**, không chỉ sửa một thời điểm khởi động.

## 4. Ngữ nghĩa của “không bỏ sót”

### 4.1. Không bỏ sót không có nghĩa chỉ xử lý mỗi thay đổi một lần

Với broker/CDC thực tế, mô hình **at-least-once + idempotency** thường thích hợp:

~~~text
Change E được phát hiện
  -> consumer ghi vào kho đích
  -> consumer chết trước khi checkpoint
  -> E được phát lại
  -> projector xử lý E an toàn như duplicate
~~~

Sự kiện có thể được **giao và thử áp dụng nhiều lần**, nhưng mục tiêu là trạng thái cuối ở đích **đúng một phiên bản nghiệp vụ**, không nhân đôi side effects. “Exactly-once” cần định nghĩa **ranh giới cụ thể**: một broker có thể có cơ chế transaction cho một số flows, nhưng không tự tạo một commit atomically chung cho MongoDB, Redis, Cassandra, Neo4j và search store.

### 4.2. Bốn tiêu chí riêng biệt

1. **Coverage (không bỏ sót):** các thay đổi trong ranh giới nguồn được chuyển hoặc ghi nhận ngoại lệ.
2. **Ordering/version correctness:** event cũ không ghi đè event mới; deltas không bị mất chuỗi.
3. **At-least-once recoverability:** crash/restart không khiến một sự kiện đã nhận biến mất trước khi đích ghi thành công.
4. **Visibility/freshness:** sau khi đích nhận write, người đọc có thấy ngay không, và lag nằm trong SLO hay không.

Một Elasticsearch Bulk API trả success nhưng search chưa refresh là vấn đề **visibility**, không tự chứng minh lỗi coverage. Ngược lại, một event bị mất từ ranh giới snapshot/CDC không thể sửa chỉ bằng `refresh=true`.

### 4.3. Các bất biến của read model

Một hợp đồng có thể viết:

~~~text
For every entity (tenantId, id):
  destination.sourceRevision must never regress;
  a confirmed source DELETE must not be undone
      by any older snapshot/event;
  duplicate event delivery must not duplicate effects;
  after target reaches watermark W,
      all applicable source changes <= W are reflected,
      subject to explicit and audited exceptions.
~~~

Với nhiều partitions/shards, `W` có thể là **vector checkpoints**, không phải một số toàn cục. Không so mốc LSN/offset của hai partitions như những số thuộc cùng một trật tự tổng quát.

## 5. Hai chiến lược đồng bộ ban đầu thường gặp

### 5.1. Chiến lược A — Chụp snapshot nhất quán tại W0 rồi phát CDC từ W0

~~~text
Source logical timeline:
      --- trước W0 ---|W0|--- thay đổi sau W0 --->

Initial snapshot:
      đọc trạng thái tại đúng W0

CDC:
      replay tất cả thay đổi sau W0

Destination:
      snapshot(W0) + CDC(>W0)
~~~

Đây là hình mẫu dễ suy luận nhất: có một **consistent snapshot tại một mốc commit** và một change log có thể đọc từ **cùng mốc ấy**. Nhưng nó chỉ đúng nếu cơ chế snapshot và cursor CDC của sản phẩm bảo đảm **mốc liên kết**. Một timestamp lấy từ đồng hồ Java và một câu `find()` thông thường không tự tạo snapshot tại cùng mốc.

Các công nghệ CDC connector có snapshot mode và handoff protocol riêng (ví dụ connector Debezium cho một số nguồn). Không được suy luận rằng tất cả MongoDB/Cassandra/Neo4j drivers hỗ trợ một transaction snapshot kéo dài nhiều giờ và tự gắn chặt vào log cursor.

### 5.2. Chiến lược B — Bắt thay đổi trước, rồi quét nguồn, sau đó replay phần chồng lấp

Một phương án ứng dụng thường dễ triển khai hơn là **capture-before-scan**:

~~~mermaid
sequenceDiagram
    participant S as Source
    participant C as CDC capture
    participant L as Durable log
    participant B as Snapshot backfill
    participant D as Destination v2
    C->>S: Đăng ký change feed từ mốc W0 hợp lệ
    S-->>C: Stream/offset đã sẵn sàng
    C->>L: Persist thay đổi ngay từ W0
    Note over C,L: Retention và checkpoint hoạt động
    B->>S: Quét các entities theo khóa ổn định
    S-->>B: Các rows từ nhiều thời điểm
    B->>D: Apply snapshot có sourceRevision
    L->>D: Replay changes sau W0 (kể cả DELETE)
    Note over D: Version guard bảo vệ overlap
~~~

Khi chọn B, điều kiện quan trọng:

- Capture/stream phải **thực sự hoạt động hoặc mốc có thể replay đã được chốt bền vững trước khi scan bắt đầu**. Chỉ khởi tạo một đối tượng Java `MongoChangeStreamCursor` mà không bảo đảm stream/offset hợp lệ thì chưa đủ để kết luận.
- Nguồn và change log phải **bao phủ mọi mutation liên quan**, kể cả xóa và đổi khóa/identity. Nếu có bảng phụ hoặc thao tác ngoài CDC scope, bản sao vẫn thiếu dữ liệu.
- Snapshot scan cần **bao phủ toàn tập khóa hợp lệ**: duyệt keyset theo ID bất biến, tránh `skip` trên tập đang thay đổi và cần kế hoạch cho bản ghi có khóa thay đổi.
- **Backfill và replay không được ghi không điều kiện ngược phiên bản**. Dù snapshot đọc sau khi event 50 đã commit, phần apply có thể tới trước/sau event 49 theo mạng.
- Durable CDC buffer phải đủ capacity/retention cho thời gian backfill cộng lag và thời gian khôi phục; nếu bị mất các thay đổi trước khi chúng được replay, **không thể tuyên bố không gap**.

Ưu điểm: không buộc khóa mọi hoạt động ghi trong vài giờ. Đánh đổi: phải có log bền, cơ chế phiên bản/tombstone, một khoảng chồng lấp và bước catch-up có thể kiểm toán.

### 5.3. Vì sao “scan trước rồi tìm max(updatedAt)” không đủ?

Một triển khai sai:

~~~text
Scan tất cả rows;
SELECT max(updatedAt) từ kết quả;
CDC WHERE changedAt > maxUpdatedAt.
~~~

Vấn đề:

1. Đồng hồ từ nhiều writers có thể lệch, timestamp trùng nhau.
2. `updatedAt` không nhất thiết được cập nhật trên mọi thao tác nghiệp vụ.
3. DELETE có thể không còn row để đọc timestamp.
4. Một row có `updatedAt` rất lớn nhưng được scan sớm có thể đẩy mốc vượt qua các mutations khác.
5. Nếu lấy dấu `>` thay vì `>=`, events cùng timestamp có thể bị bỏ sót; đổi dấu cũng không giải quyết gap không có ordering.

Dùng **log position, resume token, transaction commit marker hoặc protocol source-specific** làm mốc replay; timestamp có thể giúp quan sát nhưng không thay thế bảo đảm capture.

### 5.4. Không cần freeze writes nếu protocol đúng, nhưng phải định nghĩa giới hạn

Đôi khi nguồn không cung cấp change log có thể replay hoặc retention quá ngắn. Khi đó có ba lựa chọn có thể trung thực:

| Phương án | Đánh đổi | Điều kiện |
|---|---|---|
| Capture-before-scan + replay | Thêm log/consumer, không cần dừng toàn bộ writes | Log giữ đủ lâu, version/tombstone đúng |
| Consistent snapshot + CDC handoff do connector hỗ trợ | Protocol rõ ràng hơn, cần tính năng/phiên bản tương thích | Nguồn và connector hỗ trợ thật |
| Tạm dừng writes/dual writes có kiểm soát khi chuyển | Có ảnh hưởng availability hoặc phức tạp triển khai | Chấp nhận maintenance window hoặc routing policy |

Không quảng bá “zero downtime và zero missing writes” nếu thực tế chỉ chạy một lần full scan rồi bắt đầu change stream ở cuối.

## 6. Watermarks, replay horizon và checkpoints

### 6.1. Ba mốc có ý nghĩa khác nhau

| Mốc | Nghĩa | Ví dụ |
|---|---|---|
| `W0` | Vị trí nguồn mà CDC bắt đầu bao phủ trước snapshot | Resume token/LSN/offset hợp lệ |
| `WscanEnd` | Khi job quét nguồn đã hoàn tất | Thời điểm quan sát, **không** tự là commit position |
| `Wcut` | Source change frontier target phải áp dụng xong trước cutover | Offset vector hoặc mốc commit đã được xác nhận |

Nếu broker có 8 partitions, `Wcut` có thể là:

~~~json
{
  "topic": "orders-changes",
  "partitions": {
    "0": 1201,
    "1": 998,
    "2": 1510
  }
}
~~~

Chỉ hiển thị 3 partitions cho ngắn; thực tế phải ghi đầy đủ phạm vi. **Không so offset 1201 của partition 0 với offset 1510 của partition 2** để kết luận partition 0 “đi sau”.

### 6.2. Checkpoint phải chỉ đến vùng đã áp dụng bền vững

Đường xử lý an toàn cơ bản:

~~~text
Read CDC event E
  -> Validate schema/tenant/revision
  -> Apply to destination (or classify safe stale/duplicate)
  -> Confirm destination outcome at required guarantee
  -> Persist/commit checkpoint covering E
~~~

Nếu checkpoint được lưu **trước** khi đích ghi, crash tạo lỗ hổng vĩnh viễn. Nếu đích ghi rồi worker chết trước checkpoint, E có thể được replay: đó là lý do bắt buộc **idempotency**.

### 6.3. Unordered workers cần “contiguous ack frontier”

Giả sử một partition chứa offsets:

~~~text
100: APPLIED
101: APPLIED
102: RETRY_PENDING
103: APPLIED
104: APPLIED
~~~

Checkpoint an toàn theo prefix là **101**, không phải 104. Có thể giữ ack bitmap/ledger của 103–104, nhưng không “commit offset mới nhất đã thấy” khi 102 chưa được giải quyết.

Nếu commit của broker đại diện **offset tiếp theo sẽ được đọc**, cần chuyển quy ước cho đúng (ví dụ commit 102 nghĩa là 0..101 đã xử lý). Phải định nghĩa rõ “last processed” vs “next to process”, tránh lỗi off-by-one.

### 6.4. Backfill checkpoint khác CDC checkpoint

Một bảng trạng thái job có thể có:

~~~json
{
  "jobId": "orders-search-v2-rebuild",
  "snapshot": {
    "partition": "tenant-bucket-03",
    "lastScannedKey": "t01|O-24000",
    "completedPartitions": 17
  },
  "cdc": {
    "startedAt": "opaque-source-position-W0",
    "lastApplied": "opaque-source-position-W17",
    "bufferHealthy": true
  },
  "target": {
    "indexGeneration": "orders-v2",
    "schemaVersion": 3
  }
}
~~~

Chuỗi `opaque-source-position-W0` chỉ là **ký hiệu minh họa**, không phải resume token có thể dùng trực tiếp. Không serialize một MongoDB resume token thành chuỗi tự chế rồi chờ MongoDB hiểu lại; giữ cấu trúc BSON/offset và quy tắc bảo vệ token đúng theo driver.

**Snapshot cursor và CDC cursor phải được checkpoint riêng**: backfill đã quét xong không có nghĩa CDC đã áp dụng xong. Đồng thời, replay CDC có thể đã tiến rất xa trong khi backfill còn chưa hoàn tất.

### 6.5. Retention budget của source log

~~~text
Required replay horizon >
  expected snapshot duration
  + worst credible consumer interruption
  + catch-up time
  + operational recovery margin
~~~

Đây là bất đẳng thức lập kế hoạch, không phải công thức bảo đảm tuyệt đối. Nếu change stream dựa trên oplog và oplog churn trong giờ cao điểm làm token hết hiệu lực trước khi snapshot xong, phải tăng capacity/retention hoặc **persist sự kiện vào một durable buffer riêng** ngay khi capture. Consumer bị mất khoảng log không thể giải quyết bằng retry cùng resume token vô hạn.

### 6.6. Metadata nào cần giữ để khôi phục?

| Trường | Vai trò |
|---|---|
| Job/generation ID | Tránh ghi nhầm index cũ/mới |
| Source namespace & schema version | Phân biệt collection/table/topic |
| Source resume position/partition offsets | Tiếp tục không gap |
| Last completed snapshot key/chunk | Restart backfill an toàn |
| Applied revision/fingerprint của mỗi entity | Chặn stale/duplicate |
| Tombstone/version của deletes | Ngăn hồi sinh |
| Pending failures/DLQ references | Không che dữ liệu bị lỗi |
| Mapping/transformer version | Bảo đảm replay dùng cùng semantics |

Các checkpoint có thể chứa token nhạy cảm hoặc định danh nội bộ; cần phân quyền/mã hóa và tránh đưa toàn bộ vào application logs.

## 7. Đặt stable identity và source revision trước khi bắt đầu copy

### 7.1. ID đích phải cố định qua mọi lần chạy

~~~text
source business key: (tenantId="t01", orderId="O-108")
destination ID:    encode("t01", "O-108")
~~~

Hàm encode phải tránh collision giữa các thành phần. Đừng dùng nối chuỗi đơn giản nếu dữ liệu có ký tự phân cách không được escape; có thể dùng **length-prefix**, canonical encoding hoặc một hash có tên miền/đầu vào chuẩn hóa.

Nếu mỗi retry sinh một UUID mới, không có khả năng xác định event nào thay thế bản nào và khó đối soát dữ liệu.

### 7.2. Revision phải được tăng trong transaction nguồn hợp lệ

Ví dụ document:

~~~json
{
  "_id": "t01|O-108",
  "tenantId": "t01",
  "orderId": "O-108",
  "revision": 42,
  "status": "PAID"
}
~~~

Khi đổi status:

~~~text
WHERE _id = ... AND revision = 42
SET status = SHIPPED, revision = 43
~~~

Một **conditional update** ở nguồn bảo đảm hai writers không cùng tự nhận revision 43 với payload khác nhau. Nếu có outbox, bản thay đổi và event tương ứng cần được ghi trong **cùng ranh giới transaction phù hợp** hoặc dùng CDC từ mutation có thẩm quyền.

### 7.3. Không dùng phiên bản search engine làm phiên bản nguồn

| Loại | Tác dụng | Có ổn định qua rebuild index? |
|---|---|---|
| `sourceRevision` | Thứ tự nghiệp vụ theo aggregate | Có, nếu nguồn phát hành bền vững |
| Elasticsearch `_seq_no/_primary_term` | OCC trong một physical index | Không chuyển nguyên giá trị sang index mới |
| MongoDB change-stream resume token | Vị trí trong stream | Không là revision business của mọi entity |
| Kafka offset | Vị trí trong một partition | Không tự là revision đa entity/partition |
| Timestamp Java `System.currentTimeMillis` | Quan sát thời gian | Không bảo đảm thứ tự commit |

Trong trường hợp không thể sửa schema nguồn để có revision, có thể dùng một **ordering token do CDC/source cung cấp** cùng protocol single-writer/per-key đã kiểm chứng hoặc tái hydrate từ current source state. Nhưng việc so sánh token opaque như số tăng không phải lúc nào hợp lệ; cần đọc đúng tính chất của connector.

### 7.4. Một revision mới hơn không tự cho phép áp dụng delta có gap

~~~text
rev 42: SET status=PAID (full snapshot)
rev 43: ADD_TAG priority (delta)
rev 44: SET status=SHIPPED (delta)
~~~

Nếu projector chỉ thấy rev 42 rồi rev 44, việc “chọn revision 44 vì lớn hơn” có thể bỏ mất tag từ rev 43. Có ba hướng:

1. Chỉ phát **full snapshots** cho read model và áp latest-state có revision guard.
2. Giữ per-key event sequence, phát hiện gaps và replay đủ delta.
3. Khi gap xảy ra, lấy **canonical current state** từ nguồn và rebuild document theo revision tại thời điểm đọc.

Chọn một hướng và kiểm thử trước khi chạy backfill.

## 8. DELETE, tombstone và thao tác đổi định danh

### 8.1. Vì sao xóa khó hơn upsert?

Với UPSERT, snapshot mới thường chứa `revision`. Với DELETE vật lý, không còn document nguồn để đọc version của thao tác xóa. Nếu consumer cũ phát lại một UPSERT trước đó sau khi tombstone ở đích đã hết hạn, dữ liệu có thể tái xuất hiện.

Một hợp đồng event:

~~~json
{
  "eventId": "evt-9c72",
  "tenantId": "t01",
  "aggregateId": "O-108",
  "sourceRevision": 43,
  "operation": "DELETE",
  "schemaVersion": 3
}
~~~

Projector có thể lưu trạng thái:

~~~json
{
  "tenantId": "t01",
  "orderId": "O-108",
  "sourceRevision": 43,
  "deleted": true
}
~~~

và đảm bảo query người dùng lọc `deleted=false`. Một hệ khác có thể xóa physical index document nhưng giữ tombstone ở **durable source/ledger** đủ lâu để chống replay; quyết định phụ thuộc search/index semantics, privacy policy và retention.

### 8.2. “Đổi ID” thường là delete cũ + insert mới

Nếu nguồn cho phép đổi business key dùng làm destination ID (ví dụ chuyển order sang tenant khác theo policy), một mutation có thể:

~~~text
DELETE old destination ID
UPSERT new destination ID
~~~

Nếu CDC chỉ thấy document sau đổi mà không có old key, old destination ID có thể tồn tại vĩnh viễn. Cần capture đủ **before key / change semantics**, hoặc không cho đổi khóa chính và dùng một ID ổn định bất biến tách khỏi dữ liệu nghiệp vụ.

### 8.3. TTL và hard delete cũng là thay đổi cần bắt

Tài liệu có TTL có thể biến mất mà không đi qua Java application service. Nếu hệ đích phải phản ánh xóa, phải kiểm tra **CDC có phát được sự kiện delete từ TTL/compaction hay không** trong sản phẩm cụ thể; nếu không, cần tombstone/retention reconciliation hoặc cơ chế xóa tương ứng ở đích.

Với dữ liệu cần xóa theo quy định, tombstone có thể vẫn chứa metadata; phải thiết kế cho phép giữ dấu phiên bản tối thiểu mà không vi phạm chính sách xóa và lưu giữ.

### 8.4. Test DELETE giữa backfill và catch-up

~~~text
Given:
    Source A rev10 tồn tại, snapshot reader lấy rev10.
When:
    Source DELETE A rev11, CDC capture event.
    CDC delete áp dụng trước bản snapshot rev10.
    Snapshot rev10 đến đích sau.
Then:
    A không được hiển thị như active.
    Destination/ledger vẫn biết rev11 thắng rev10.
~~~

Chỉ kiểm tra rằng event delete được gửi thành công là chưa đủ; test phải cố tình đảo thứ tự **apply** của snapshot và CDC.

## 9. MongoDB Change Streams trong Java: theo dõi thay đổi có thể tiếp tục

### 9.1. Change stream cung cấp những gì?

MongoDB Change Streams theo dõi thay đổi trong collection/database/deployment theo phạm vi được hỗ trợ và có sự kiện như `insert`, `update`, `replace`, `delete`. Với replica set/sharded cluster được cấu hình phù hợp, Java Sync Driver hỗ trợ `watch()` và `resumeAfter(...)`.

Một change event có thể có cấu trúc:

~~~json
{
  "_id": {"_data": "opaque-resume-token-from-server"},
  "operationType": "update",
  "ns": {"db": "orders_db", "coll": "orders"},
  "documentKey": {"_id": "t01|O-108"},
  "updateDescription": {
    "updatedFields": {"status": "PAID", "revision": 42}
  }
}
~~~

JSON chỉ minh họa. **Resume token là opaque**: không tự tạo `_data` hoặc giả định thứ tự số học từ nội dung token. Với sharding, phải dùng ordering/stream semantics được MongoDB đảm bảo đúng scope, không tự phát minh một global integer offset.

### 9.2. `fullDocument=UPDATE_LOOKUP` không phải after-image tại đúng event

Với `update`, `ChangeStreamDocument.getFullDocument()` có thể null nếu không bật chế độ phù hợp. `FullDocument.UPDATE_LOOKUP` yêu cầu server lookup bản hiện hành sau update, nhưng nếu một mutation khác đã diễn ra thì full document được lookup **có thể mới hơn trạng thái lúc sự kiện phát sinh**, hoặc không còn tồn tại nếu đã bị xóa.

Vì vậy:

- Không gán cứng source revision của event 41 vào full document lookup đã mang revision 42.
- Nếu cần after-image đúng sự kiện, kiểm tra MongoDB **pre/post images** theo phiên bản, tùy chọn bật, retention và chi phí.
- Với current-state projection, có thể hydrate từ nguồn theo key và áp full snapshot mới nhất có revision guard.
- Với `delete`, dùng `documentKey` và tombstone/version protocol, không chờ `fullDocument` còn tài liệu.

### 9.3. Java code: capture sang durable journal

Ví dụ **MongoDB Java Sync Driver**. Mọi event được persist bền vững trước khi checkpoint nhảy qua token của event ấy.

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoChangeStreamCursor;
import com.mongodb.client.ChangeStreamIterable;
import com.mongodb.client.model.changestream.ChangeStreamDocument;
import com.mongodb.client.model.changestream.FullDocument;
import org.bson.BsonDocument;
import org.bson.Document;

import java.util.concurrent.TimeUnit;

public final class MongoChangeCapture {
    public interface DurableJournal {
        // Phải persist event/position bền vững:
        // checkpoint không được đi trước event đã durable.
        void appendThenCheckpoint(
                ChangeStreamDocument<Document> event
        ) throws Exception;

        BsonDocument lastSafeResumeToken();
    }

    private final MongoCollection<Document> source;
    private final DurableJournal journal;

    public MongoChangeCapture(
            MongoCollection<Document> source,
            DurableJournal journal
    ) {
        this.source = source;
        this.journal = journal;
    }

    public void capture() throws Exception {
        ChangeStreamIterable<Document> stream = source.watch()
                .fullDocument(FullDocument.UPDATE_LOOKUP)
                .maxAwaitTime(1, TimeUnit.SECONDS);

        BsonDocument token = journal.lastSafeResumeToken();
        if (token != null) {
            stream = stream.resumeAfter(token);
        }

        try (MongoChangeStreamCursor<
                ChangeStreamDocument<Document>> cursor =
                     stream.cursor()) {
            // W0 phải được thiết lập/ghi nhận hợp lệ
            // TRƯỚC khi snapshot reader bắt đầu.
            while (!Thread.currentThread().isInterrupted()) {
                ChangeStreamDocument<Document> event =
                        cursor.tryNext();
                if (event == null) {
                    continue;
                }
                journal.appendThenCheckpoint(event);
            }
        }
    }
}
~~~

**Đây chỉ là capture worker**, không tự thiết lập `W0`. Khi chưa có persisted token, ứng dụng phải dùng giao thức khởi động stream được MongoDB/connector hỗ trợ, xác nhận đã có **vị trí replay hợp lệ trước snapshot**. Tùy version/driver, có cơ chế post-batch resume token sau empty batch; phải kiểm tra API cụ thể và thử trên server. Không sinh token từ giờ Java hoặc ObjectId tự đoán.

`appendThenCheckpoint` an toàn chỉ nếu journal triển khai **durable append và checkpoint atomic hoặc checkpoint sau khi append đã bền**. Interface không tự tạo transaction. Append thành công rồi crash trước checkpoint có thể làm replay trùng—consumer phải idempotent; checkpoint trước append sẽ làm mất event.

### 9.4. Không để cursor nhàn rỗi suốt thời gian scan

Sai:

~~~text
Mở change stream cursor.
Để nó nhàn rỗi 6 giờ trong khi quét toàn bộ source.
Sau đó mới bắt đầu đọc events.
~~~

Cursor đang mở **không phải durable infinite buffer**. Event history còn phụ thuộc oplog/log retention, liveness và resume validity. Phải có capture loop **thực sự chạy và persist events** vào journal trước khi scan; hoặc dùng mechanism source/connector bảo đảm replay liên tục từ W0 trong cả khoảng quét.

Đo `CDC capture rate`, bytes/backlog của journal, oldest unapplied event age, snapshot pages/minute, retention horizon và thời gian catch-up. Nếu backlog tăng vô hạn, chỉ thêm vòng `while(true)` không giải quyết; phải mở rộng buffering/capacity, giảm thời gian scan hoặc thay đổi kế hoạch.

### 9.5. Resume sau restart và token hết hạn

~~~text
Crash:
  persisted journal event E with token T
  checkpoint T safely persisted

Restart:
  stream.resumeAfter(T)
  capture từ sau T
~~~

Nếu worker chết **trước khi** checkpoint token T nhưng đã persist E, resume từ token cũ phát lại E là duplicate có thể chấp nhận nếu journal/projector idempotent. Nếu checkpoint T được ghi **trước khi** E durable, E bị bỏ sót.

Khi resume token không còn trong oplog/history hoặc stream bị `invalidate` khiến `resumeAfter` không phù hợp, không retry vô hạn. Một số ngữ cảnh có thể dùng `startAfter` nếu được hỗ trợ, nhưng phải xác định phạm vi và consistency. Nếu không chứng minh được continuity: **đánh dấu GAP_DETECTED, dừng cutover và resnapshot/reconcile**.

### 9.6. Pre/post images và trường dữ liệu bị xóa

Một `updateDescription.updatedFields` không phải full snapshot. Nó có thể chỉ chứa vài fields; thay đổi có thể còn mang `removedFields` hoặc metadata khác. Nếu projection cần document đầy đủ, phải có after-image đúng, apply delta đúng sequence hoặc hydrate canonical source có guard.

Mọi event phải qua schema transformer versioned: MongoDB `ObjectId`, `Date`, `Decimal128`, null/missing và nested arrays có semantics không trùng với Redis, Neo4j, Cassandra hay search index. Không sao chép secrets/PII chỉ vì chúng có trong BSON.

## 10. Snapshot reader trong Java: quét theo khóa ổn định

### 10.1. Keyset scan với `_id` bất biến

Ví dụ collection có `_id` kiểu **String, bất biến, index phù hợp**. Thay vì dùng `skip` lớn:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Sorts;
import org.bson.Document;

import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

public final class OrderSnapshotReader {
    private final MongoCollection<Document> source;

    public OrderSnapshotReader(MongoCollection<Document> source) {
        this.source = source;
    }

    public void scanAll(
            Consumer<List<Document>> durableSink
    ) {
        String lastId = null;
        final int pageSize = 250;

        while (true) {
            var filter = lastId == null
                    ? new Document()
                    : Filters.gt("_id", lastId);

            List<Document> page = source.find(filter)
                    .sort(Sorts.ascending("_id"))
                    .limit(pageSize)
                    .into(new ArrayList<>());
            if (page.isEmpty()) {
                break;
            }

            // Trong ứng dụng thực: durable sink phải
            // apply version guard và commit checkpoint.
            durableSink.accept(page);
            lastId = page.get(page.size() - 1)
                    .getString("_id");
        }
    }
}
~~~

**Giới hạn của ví dụ:**

- Nhiều lần `find()` thông thường **không tạo một consistent snapshot tại cùng transaction timestamp**. Mẫu này chỉ phục vụ **capture-before-scan + replay overlap**.
- Document được insert với `_id` nhỏ hơn `lastId` sau khi scan đi qua có thể không được quét. **CDC từ W0 phải capture insert đó**.
- Nếu `_id` có nhiều kiểu hoặc thay đổi được, thứ tự so sánh và pagination có thể không thỏa giả định; cần codec và keyspace khác.
- Nếu `durableSink.accept(page)` thực ra chỉ enqueue vào RAM rồi return, việc nâng `lastId` có thể làm mất trang sau crash. Lưu **last durable page checkpoint** sau khi ghi đích có acknowledgement đúng.
- Khi restart và scan lại một trang, projector cần idempotent. Một `Consumer` không khai báo checked exception; production nên dùng interface xử lý exception/cancellation và backpressure.

### 10.2. Vì sao `skip/limit` gây lỗ hổng?

~~~text
Page 1: skip 0, limit 100
Page 2: skip 100, limit 100
~~~

Nếu một document trước vị trí 100 bị xóa giữa hai trang, dãy bị dịch và một document có thể bị bỏ qua. Insert mới ở đầu có thể khiến một document bị lặp. `skip` lớn còn gây chi phí duyệt bỏ qua nhiều records.

Keyset scan giảm lệch do vị trí, **không tự tạo consistent snapshot**. Coverage đúng phụ thuộc log replay từ W0 và phương pháp định danh source.

### 10.3. Chia dải quét song song

~~~text
Partition 0: ID trong [A, G)
Partition 1: ID trong [G, N)
Partition 2: ID trong [N, U)
Partition 3: ID trong [U, +infinity)
~~~

Mỗi dải có `lastScannedKey` và trạng thái riêng. Các dải phải bao phủ toàn keyspace **không gap** theo đúng collation/encoding. Chia theo hashed routing key không tự tương thích với range trên `_id`.

Một cutover chỉ được xem xét khi **mọi snapshot partitions** đã hoàn tất và được xác minh. Các mốc CDC vẫn là trạng thái độc lập.

### 10.4. Không kéo dài transaction snapshot vô hạn

Một số kho hỗ trợ snapshot isolation hoặc transaction consistent reads, nhưng quét nhiều giờ trong **một transaction** có thể vượt thời gian tối đa, giữ tài nguyên/old versions và ảnh hưởng hoạt động. Với MongoDB cần xác minh read concern, session/transaction lifetime, cursor behavior, sharding và phiên bản server.

Không coi `ClientSession` có `ReadConcern.SNAPSHOT` là một công thức phổ quát để bootstrap hàng trăm triệu documents. Hãy dùng protocol snapshot–CDC handoff thực sự được hỗ trợ hoặc capture-before-scan có overlap.

## 11. Replay overlap: dữ liệu cũ không được thắng dữ liệu mới

### 11.1. Phân xử theo source revision

Giả sử target có `sourceRevision=42`:

| Mutation đến | Hành động với full-state snapshot |
|---|---|
| `revision=43` | Có thể áp dụng nếu payload đúng schema/authorization |
| `revision=42`, cùng fingerprint | Duplicate có thể no-op |
| `revision=42`, payload khác | Integrity conflict, quarantine/điều tra |
| `revision=41` | Skip stale, không ghi lùi |
| `revision=50`, bỏ qua 44–49 | Có thể áp dụng **nếu 50 là full state**; nếu delta phải xử lý gap |

Không dùng timestamp của máy indexer để chọn winner. Nếu source có nhiều writers, revision phải được gán bằng một cơ chế atomic/serialized theo aggregate.

### 11.2. Bộ quyết định Java thuần

~~~java
import java.util.Objects;

public final class ProjectionRevisionPolicy {
    public enum Decision {
        APPLY_NEWER,
        DUPLICATE,
        STALE_SKIPPED,
        INTEGRITY_CONFLICT
    }

    public static Decision classify(
            long appliedRevision,
            String appliedFingerprint,
            long incomingRevision,
            String incomingFingerprint
    ) {
        if (appliedRevision < 0 || incomingRevision <= 0) {
            throw new IllegalArgumentException("invalid revision");
        }
        if (incomingRevision > appliedRevision) {
            return Decision.APPLY_NEWER;
        }
        if (incomingRevision < appliedRevision) {
            return Decision.STALE_SKIPPED;
        }
        return Objects.equals(
                appliedFingerprint, incomingFingerprint)
                ? Decision.DUPLICATE
                : Decision.INTEGRITY_CONFLICT;
    }
}
~~~

**Cảnh báo:** Hàm này là policy, **không phải OCC atomically**. Nếu hai consumers cùng đọc revision 41, một xử lý rev43 và một xử lý rev42, cả hai có thể quyết định `APPLY_NEWER`; write chậm hơn có thể ghi lùi nếu target không hỗ trợ conditional/versioned writes.

### 11.3. Đưa điều kiện xuống server đích

Với destination là Elasticsearch/OpenSearch, một full-state projection có thể dùng **external source version** theo API/version được hỗ trợ, hoặc **GET current revision + conditional `_seq_no/_primary_term`** kèm retry có hạn mức. Với một MongoDB destination có thể dùng conditional update/filter và unique ID; với DynamoDB dùng `ConditionExpression`, và với Neo4j dùng transaction/condition trong một Cypher statement.

Một pseudo-operation:

~~~text
APPLY_ATOMICALLY_IF(
    incoming.revision > stored.revision
):
    replace destination document with incoming full state
    store incoming.revision and payload fingerprint

ELSE IF incoming.revision == stored.revision:
    verify fingerprint, classify duplicate/integrity conflict

ELSE:
    reject stale mutation
~~~

**Không phải mọi kho có primitive như trên với cùng API**. Adapter phải chứng minh việc *so version và ghi state* cùng trong một ranh giới atomic phù hợp. “Java đọc trước rồi ghi sau” mà không có server guard vẫn race.

### 11.4. Trường hợp target dùng MongoDB conditional replace

Một cách đưa guard vào filter:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.ReplaceOptions;
import org.bson.Document;

import static com.mongodb.client.model.Filters.*;

public final class VersionGuardedMongoProjection {
    private final MongoCollection<Document> target;

    public VersionGuardedMongoProjection(
            MongoCollection<Document> target
    ) {
        this.target = target;
    }

    public void applyNewer(
            String stableId,
            long sourceRevision,
            Document fullSnapshot
    ) {
        if (sourceRevision <= 0) {
            throw new IllegalArgumentException("revision");
        }
        Document replacement = new Document(fullSnapshot);
        replacement.put("_id", stableId);
        replacement.put("sourceRevision", sourceRevision);

        var guardedFilter = and(
                eq("_id", stableId),
                or(
                        lt("sourceRevision", sourceRevision),
                        exists("sourceRevision", false)));

        // Có thể tạo nếu chưa tồn tại. Nếu cùng _id đã tồn tại
        // nhưng không thỏa guard, upsert có thể gây E11000.
        // Khi đó phải readback để phân loại stale/duplicate.
        target.replaceOne(
                guardedFilter,
                replacement,
                new ReplaceOptions().upsert(true));
    }
}
~~~

Yêu cầu để mẫu an toàn:

- **Unique `_id`** ở target, không tái sử dụng ID cho entity khác.
- Mọi projector (snapshot, CDC, repair) phải dùng **cùng guard**. Nếu một path dùng unconditional replace, toàn hệ vẫn có thể ghi lùi.
- Nếu một document đã có revision bằng/cao hơn, conditional filter không match; với `upsert(true)`, server có thể cố insert và nhận **duplicate key**. Adapter phải đọc lại với consistency phù hợp để phân loại **stale, duplicate hoặc integrity conflict**; không coi mọi E11000 là thành công và không retry vô hạn.
- Với revision 1 khi target có document thiếu sourceRevision, filter cho phép migration có kiểm soát; không để nguồn cũ với schema thiếu revision tùy tiện ghi đè.
- **Tombstone phải là document lưu revision** hoặc một ledger version bền vững: xóa physical document không kèm marker khiến old snapshot có thể insert lại.
- Ví dụ chưa triển khai toàn bộ retry/transaction, checksum hay chunking; nó minh họa *atomic server-side guard*.

### 11.5. Fingerprint phải tính từ canonical payload

Hai messages có cùng revision và cùng ý nghĩa nhưng JSON khác thứ tự fields, timezone format hoặc Decimal scale có thể tạo byte hash khác. Nếu dùng fingerprint:

1. Chốt một canonical data representation: field order, types, normalization, null/missing.
2. Hash chính xác những fields có ý nghĩa cho projection.
3. Gắn schema/transformer version vào fingerprint khi phù hợp.
4. Nếu hash giống nhưng sourceRevision khác, không suy rằng có thể bỏ qua revision và checkpoint.

Không dùng `hashCode()` của Java object làm fingerprint bền xuyên các ngôn ngữ hoặc deployment.

## 12. Source-to-destination snapshot protocol theo pha

### 12.1. Giao thức trạng thái đề xuất

~~~mermaid
stateDiagram-v2
    [*] --> PREPARED
    PREPARED --> CAPTURING: W0 hợp lệ + journal durable
    CAPTURING --> SCANNING: snapshot partitions bắt đầu
    SCANNING --> CATCHING_UP: mọi partition scan complete
    CATCHING_UP --> VERIFYING: applied frontier đạt Wcut
    VERIFYING --> READY: consistency/quality tests PASS
    VERIFYING --> REPAIRING: gaps/mismatch/DLQ
    REPAIRING --> CATCHING_UP: repair and replay
    READY --> CUTOVER: change read routing
    CUTOVER --> MONITORING: live projection tiếp tục
    MONITORING --> FINISHED: rollback window qua
    CAPTURING --> BLOCKED: history gap
    SCANNING --> BLOCKED: source coverage unknown
    CATCHING_UP --> BLOCKED: resume unavailable
~~~

Các trạng thái cần được lưu bền vững như metadata job/target generation, không chỉ là một boolean trong Java process. Một job restart phải biết index/schema đời nào, token/offset nào và các partitions scan nào đã hoàn thành.

### 12.2. Pha PREPARED

- Chọn **target physical index/table mới, trống hoặc generation cô lập**; tránh để records cũ không có tombstone lọt sang kết quả.
- Xác định source owner, stable ID codec, source revision, delete policy, schema mapping và fields được phép sao chép.
- Đặt mục tiêu size/time/capacity và retention cho snapshot, change log, retries.
- Chuẩn bị log/error budget, quyền đọc/ghi, TLS, metrics, DLQ và restore strategy.
- Tạo migration run ID, locks/ownership để hai deploy jobs không cùng switch target.

### 12.3. Pha CAPTURING

- Khởi động CDC với **vị trí source-replay hợp lệ** và persistence protocol đúng sản phẩm.
- Xác nhận journal đang nhận event và checkpoints không tiến trước durable writes.
- Ghi mốc `W0` cùng namespace/connector version.
- **Chỉ sau đó** mới khởi động snapshot scan.

Nếu chưa có cách tạo W0 an toàn, đánh dấu **BLOCKED** chứ không đoán bằng `Instant.now()`.

### 12.4. Pha SCANNING

- Đọc source theo một tập partitions/key ranges có coverage kiểm chứng.
- Áp full-state snapshot với source revision và target version guard.
- Checkpoint từng page/chunk **sau khi thành công bền vững**.
- Cho CDC capture chạy liên tục vào durable log; có thể áp live events song song nếu guard cùng semantics.
- Theo dõi backlog/retention, checksum/sample, tốc độ quét và failures.

Một page quét xong nhưng chứa item bị bỏ qua do mapping lỗi **không được đánh dấu hoàn tất im lặng**. Phải retry/quarantine với policy và giữ con trỏ đủ để repair.

### 12.5. Pha CATCHING_UP

- Replay từ W0, kể cả sự kiện từng đến trong lúc snapshot scan.
- Dùng per-aggregate revision + duplicate/delete policy khi apply.
- Retry transient failures có backoff; quarantine permanent schema errors và báo chưa đủ điều kiện cutover nếu có ảnh hưởng dữ liệu.
- Bắt kịp tới `Wcut` đã xác định và đủ tất cả partitions.
- Sau đó **tiếp tục live CDC**, không đóng log rồi chuyển alias trong khi source vẫn phát sinh thay đổi.

Không kết thúc CDC consumer ngay khi đạt Wcut; nếu đích được đưa vào phục vụ nhưng không còn nhận live changes, nó sẽ lại lạc hậu.

### 12.6. Pha VERIFYING và CUTOVER

Kiểm tra count/diff theo tenant buckets, sample revisions, delete tombstones, query correctness, security filters, lag, error rate và khả năng rollback. Khi PASS, chuyển read routing/alias theo phương thức atomic phù hợp **ở lớp routing**.

**Atomic alias switch không atomic với CDC writes in-flight**. Live consumer phải tiếp tục ghi target mới hoặc dùng dual-target/checkpoint protocol; một write đã route tới target cũ trước switch không tự được phát lại vào target mới.

### 12.7. Pha MONITORING và rollback

- Theo dõi freshness, data mismatch và source→target lag ít nhất qua cửa sổ traffic có ý nghĩa.
- Giữ target cũ nếu cần rollback, nhưng phải biết target cũ còn được cập nhật không.
- Không rollback sang target cũ đã bỏ lỡ writes mà không catch-up/reconcile trước.
- Sau khi hết rollback window, retire target cũ theo retention/privacy policy; dọn credentials/compute.

## 13. Outbox và Debezium/Kafka: giữ thay đổi qua nhiều lần chạy

### 13.1. Outbox tốt hơn dual-write HTTP không nguyên tử

Một thiết kế thường gặp:

~~~mermaid
flowchart LR
    API["Java Order Service"]
    TX["Commit Order + Outbox"]
    DB[("Authoritative MongoDB")]
    CDC["Source CDC connector"]
    BUS[("Kafka / Durable log")]
    IDX["Search indexer"]
    GRAPH["Graph projector"]
    CACHE["Redis invalidation"]
    API --> TX --> DB --> CDC --> BUS
    BUS --> IDX
    BUS --> GRAPH
    BUS --> CACHE
~~~

Một cập nhật Order tăng revision và ghi outbox event trong **cùng transaction nguồn khi được hỗ trợ đúng scope**. Nếu Java chết sau commit nhưng trước khi gọi search, outbox còn nguyên để CDC phát lại. Không được ghi Order và outbox bằng hai requests tách rời rồi tuyên bố “transactional outbox”.

Ví dụ event:

~~~json
{
  "_id": "evt-9801",
  "aggregateKey": "t01|O-108",
  "revision": 42,
  "type": "OrderChanged",
  "schemaVersion": 3,
  "occurredAt": "2026-11-29T09:10:00Z",
  "snapshot": {
    "tenantId": "t01",
    "orderId": "O-108",
    "status": "PAID"
  }
}
~~~

Outbox **không tự tạo snapshot hiện trạng**: nếu log chỉ giữ 30 ngày mà nguồn có 3 năm dữ liệu, rebuild cần initial backfill từ nguồn cộng replay từ W0. Một `eventId` chống phát lại cùng event, còn source revision dùng để tránh ghi lùi của aggregate.

### 13.2. Debezium snapshot là protocol của connector

Các connector Debezium có chế độ initial snapshot rồi chuyển sang streaming; một số connector/phiên bản hỗ trợ incremental snapshots với chunking, signaling và cơ chế xử lý xung đột snapshot–stream. Tính năng và cách chốt source offset **khác nhau theo DB/connector/version**.

~~~text
Initial snapshot:
    snapshot-read records từ trạng thái nền.

Streaming:
    create / update / delete sau source checkpoint.

Downstream:
    apply theo stable ID, source revision, delete policy.
~~~

Không tự suy rằng mọi connector trả cùng opcode `r/c/u/d`, cùng schema envelope, hay bảo đảm thứ tự toàn cầu giữa topics/partitions. Đặc biệt, khi snapshot record cũ va chạm streaming update mới của cùng key, phải dùng **protocol connector được hỗ trợ** và downstream version arbitration đúng ngữ nghĩa.

### 13.3. Source connector offset và sink consumer offset không giống nhau

~~~text
Connector:
    nguồn đã capture/produce tới DB position W9.

Sink consumer:
    đã apply bền vững tới Kafka partition offset K3.

Search index:
    có applied sourceRevision trên từng document.
~~~

Kafka connector RUNNING không chứng minh Elasticsearch/Neo4j đã bắt kịp W9. Kafka offset **không tự là business revision** của mọi aggregate. Một broker có thể phát lại record sau rebalance/crash; mỗi sink cần idempotency và checkpoint riêng.

DLQ/quarantine giúp phân loại poison records, nhưng nếu vẫn có document quan trọng chưa áp được thì không thể coi target đã **đủ dữ liệu** chỉ vì consumer đã chuyển qua offset lớn hơn.

### 13.4. Transactional outbox theo từng kho

MongoDB có thể ghi Order và outbox trong transaction khi thiết kế đúng ranh giới và server hỗ trợ. Cassandra, Redis và Neo4j có transaction/batch semantics khác nhau; cần thiết kế outbox hoặc event log **phù hợp với atomicity của nguồn**, không chuyển nguyên một transaction SQL sang một kho không hỗ trợ.

Với hệ đã ingest events vào Kafka trước khi tạo read models, một **durable event log** có thể là nguồn rebuild, miễn là retained data đủ full-state/sequence, bao gồm DELETE, và có checkpoint đúng. Nếu log thiếu một phần lịch sử, vẫn phải scan current authoritative state cùng capture changes.

## 14. Khả năng bắt thay đổi khác nhau giữa MongoDB, Redis, Cassandra, Neo4j

### 14.1. MongoDB

MongoDB Change Streams theo dõi các mutation trên replica set/sharded cluster đủ điều kiện, cung cấp resume token và event types có phạm vi. Initial scan có thể dùng keyset theo `_id` bất biến hoặc connector snapshot đã được hỗ trợ, kết hợp replay overlap.

Cần lưu ý oplog retention, stream invalidate, `fullDocument UPDATE_LOOKUP` không luôn là after-image đúng commit event, pre/post images theo version, xóa/TTL và writes phát sinh ngoài Java service. Nếu chỉ nhận domain events từ API chính mà scripts/admin jobs vẫn sửa collection, projection có thể bị thiếu.

### 14.2. Redis

Redis Streams có entries và consumer groups để dùng làm event log khi ứng dụng **chủ động ghi XADD** và cấu hình persistence/retention/recovery đúng:

~~~redis
XADD order-events * tenant t01 orderId O-108 revision 42 status PAID
~~~

Nhưng lệnh `SET order:t01:O-108 ...` **không tự phát sự kiện vào Stream**. Hai lệnh `SET` và `XADD` rời nhau có thể bị crash ở giữa; muốn kết hợp trong một phạm vi nguyên tử phải dùng cơ chế Redis được hỗ trợ (ví dụ script/transaction cùng slot trong Redis Cluster) và hiểu failure semantics. `MULTI/EXEC` không có rollback cho mọi runtime command error như SQL transaction.

**Redis keyspace notifications** phục vụ Pub/Sub/vấn đề invalidation phù hợp, không mặc định có durable replay và retention. Nếu subscriber offline, thông báo có thể mất. Không dùng notifications đơn độc làm CDC để chứng minh “không bỏ sót”.

Nếu Redis chỉ là cache, thường nên rebuild từ nguồn nghiệp vụ và dùng change events của nguồn để invalidate; không nên dựng source of truth từ một cache vốn có thể eviction.

### 14.3. Cassandra

Apache Cassandra có khả năng CDC dựa trên commit log theo phiên bản/cấu hình, nhưng cần agent/connector/processor để tiêu thụ và quản lý retention, lỗi, checkpoint. Không có một lệnh CQL `SELECT tất cả` kết hợp một timestamp Java thành snapshot + CDC protocol.

Vấn đề đặc trưng:

- Partition-based distribution, data changes có thể nằm ở nhiều nodes; không giả định một global ordering integer đơn giản.
- Timestamp reconciliation/last-write-wins, tombstones và TTL ảnh hưởng nghĩa của update/delete.
- Logged CQL BATCH không tự tạo snapshot cursor atomically với CDC offset.
- Nếu schema không lưu source revision/event ID, việc phân xử replay trở nên khó.
- Full table scan trong Cassandra có thể nặng; cần cách export/snapshot/backfill phù hợp hạ tầng.

Nếu source sử dụng Cassandra và ứng dụng cần rebuild search, cân nhắc thiết kế domain event log từ đường ghi hoặc CDC pipeline có chứng cứ về deletes/TTL và replay; có periodic reconciliation để phát hiện dữ liệu thiếu.

### 14.4. Neo4j

Neo4j CDC/transaction change capabilities phụ thuộc sản phẩm, phiên bản và môi trường. Khi dựng projection từ graph:

1. Xác định node/relationship types, property changes và DELETE phải theo dõi.
2. Dùng CDC cursor/change identifier **của API nguồn**, không tính thứ tự bằng đồng hồ Java.
3. Quét graph ban đầu theo key/range ổn định, có checkpoint; `UNWIND` không bảo đảm thứ tự rows.
4. Nếu relationship bị xóa, xóa/đánh dấu projection tương ứng, không chỉ upsert nodes còn hiện hữu.
5. Một thay đổi một cạnh có thể tác động hàng loạt kết quả multi-hop; phải tính fan-out/recompute scope.

Nếu Neo4j chỉ là read projection từ MongoDB, CDC phù hợp có thể đến **domain events của MongoDB**; không cần giả định Neo4j là nguồn chính cho mọi property.

### 14.5. Ma trận khả năng

| Nguồn | Thay đổi có thể theo dõi bằng | Hạn chế cần kiểm chứng |
|---|---|---|
| MongoDB | Change Streams/outbox | Resume token/oplog, UPDATE_LOOKUP, deletes |
| Redis | Chủ động XADD Streams/outbox | Keyspace Pub/Sub không durable replay |
| Cassandra | Commit-log CDC/connector hoặc domain events | Tombstone/TTL, ordering theo partition, retention |
| Neo4j | CDC/transaction changes theo version | Relationship deletes, graph fan-out, cursor |
| DynamoDB | DynamoDB Streams | Retention, shard sequencing, scan+stream overlap |
| Search index | Upstream event log và versioned projection | Reindex/alias, stale writes, NRT refresh |

Không tạo một interface chung `getChangesAfter(timestamp)` rồi giả định mọi kho có thể thực hiện với cùng bảo đảm. Adapter phải tôn trọng **source-specific checkpoint/ordering**.

## 15. DynamoDB Streams và search reindex: hai lưu ý bổ sung

### 15.1. DynamoDB Streams và nguồn có retention ngắn

Khi bảng DynamoDB là nguồn, `DynamoDB Streams` có stream records từ các thay đổi theo **stream view type** được cấu hình. Một giới hạn vận hành phổ biến là **thời gian giữ records 24 giờ**, cần đối chiếu tính năng/Region/version hiện hành trước khi thiết kế.

- Một `Scan` trên bảng đang có writes **không phải snapshot transaction nhất quán của toàn bảng**.
- Stream records có sequence/ordering theo shard; không giả định một total-order offset toàn bảng.
- Tùy view type, event có keys, old/new image; phải chọn đủ để phục vụ update/delete.
- Nếu backfill kéo dài hơn log retention và không có durable capture/buffer, initial load có nguy cơ bỏ sót những events trước đó.
- Parallel Scan có thể nhanh hơn nhưng mọi segments cần checkpoint/verify hoàn chỉnh.

Do đó vẫn dùng nguyên tắc **start capturing before scan**, hoặc mechanism export/snapshot có handoff được dịch vụ hỗ trợ, rồi replay changes cùng source version/tombstone.

### 15.2. Kho tìm kiếm là target, không tự là nguồn chính

~~~text
MongoDB canonical + CDC
   -> indexer version-aware
   -> Elasticsearch/OpenSearch orders-v2
   -> refresh / search visibility
   -> read alias cutover
~~~

`_reindex` nội bộ từ `orders-v1` sang `orders-v2` có thể sao chép document **đã sai/stale/missing** từ v1. Nếu cần khôi phục đúng read model, phải dựa vào canonical source/CDC hoặc một source log đủ để rebuild. Trường hợp v1 đã sai không được giải bằng cách nhân đôi v1.

Elasticsearch/OpenSearch có cơ chế optimistic concurrency, external versioning hoặc target-specific guard tùy phiên bản. **Một write thành công không đồng nghĩa `_search` đã thấy ngay**, vì refresh visibility và CDC lag là hai lớp khác nhau.

### 15.3. Alias cutover không bảo vệ in-flight writes

Giả sử một indexer request A đã resolve write alias tới v1, rồi read alias chuyển sang v2 trong lúc A vẫn đang chạy. Nếu A thành công ở v1 sau switch, v2 **không tự được áp dụng A**.

Các lựa chọn:

- Duy trì **dual-target projection** có checkpoint riêng trong cửa sổ cutover.
- Drain các requests in-flight theo một barrier có thể chứng minh.
- Cho indexer ghi physical v2 từ trước read cutover, replay từ source tới Wcut và tiếp tục live.

**Atomic alias update** chỉ thay routing metadata theo semantics engine, không commit đồng thời cùng source DB, Kafka và tất cả in-flight writes.

### 15.4. Giao dịch đa region / đa chủ cần protocol khác

Nếu có nhiều nguồn được phép ghi cùng entity ở các regions khác nhau, một cursor CDC duy nhất không cho biết bản nào thắng về mặt nghiệp vụ. Cần thiết kế ownership per key, conflict resolution, vector/version protocol hoặc domain transaction routing. Không dùng thời điểm message đến Region B làm “source revision” mặc định.

## 16. Điểm commit checkpoint: ba chuỗi thất bại thường gặp

### 16.1. Checkpoint trước ghi đích: mất dữ liệu

~~~mermaid
sequenceDiagram
    participant C as CDC consumer
    participant K as Checkpoint store
    participant D as Destination
    C->>K: Commit source position E
    K-->>C: ACK
    Note over C: Process crash
    Note over D: Event E chưa áp dụng
    Note over C,K: Restart từ sau E
~~~

Đây là lỗi nghiêm trọng: source position đã nhảy qua E nhưng target chưa ghi. Không thể sửa chỉ bằng cách tăng số lần retry, vì consumer **không còn biết cần retry E** nếu không lưu pending event.

### 16.2. Ghi đích trước checkpoint: duplicate an toàn nếu idempotent

~~~mermaid
sequenceDiagram
    participant C as CDC consumer
    participant D as Destination
    participant K as Checkpoint store
    C->>D: Apply event E (version guard)
    D-->>C: ACK
    Note over C: Process crash trước checkpoint
    Note over K: Position vẫn trước E
    C->>D: Replay E sau restart
    D-->>C: Duplicate/no-op an toàn
~~~

Đây là mẫu **at-least-once**: duplicate sẽ xảy ra trong một số lỗi và phải là trường hợp dự kiến. Với `INCR` hoặc append không có event ID ledger, không thể gọi nó an toàn.

### 16.3. Consumer song song không được nhảy qua lỗ hổng

~~~text
Source partition:
    offset 100 -> APPLIED
    offset 101 -> APPLIED
    offset 102 -> RETRY_PENDING
    offset 103 -> APPLIED

Safe last-processed frontier: 101
Unsafe: 103
~~~

Một hệ có thể lưu ack bitmap/ledger cho 103, nhưng không commit “last processed 103” khi 102 chưa được xử lý/quarantine theo policy. Nếu Kafka commit offset nghĩa là **next to read**, commit 102 đại diện 100..101 đã hoàn tất; phải định nghĩa thống nhất để tránh off-by-one.

### 16.4. Có cần transaction giữa target và checkpoint?

Nếu target và checkpoint thuộc cùng transactional system, một atomic commit có thể giúp đơn giản hóa. Khi target là Elasticsearch/Redis/Neo4j mà checkpoint nằm ở Kafka/MongoDB khác, không mặc định có transaction chung.

Protocol đơn giản đáng tin cậy thường là:

~~~text
Idempotent apply at target
  -> verify ACK and business outcome
  -> checkpoint source position
  -> on restart replay uncommitted events safely
~~~

Những errors không thể xử lý như schema mismatch, ACL conflict hoặc corrupted data phải có DLQ/quarantine và **được tính trong cutover readiness**, không chỉ lọc đi để consumer lag đẹp hơn.

## 17. Java: mô hình job state, checkpoint và ranh giới trách nhiệm

### 17.1. Interface tránh trộn source token với ID nghiệp vụ

~~~java
public record SyncJobId(String value) {}

public enum SyncPhase {
    PREPARED,
    CAPTURING,
    SCANNING,
    CATCHING_UP,
    VERIFYING,
    READY,
    CUTOVER,
    MONITORING,
    BLOCKED
}

public record EntityRef(String tenantId, String entityId) {}

public record VersionedSnapshot(
        EntityRef ref,
        long sourceRevision,
        String payloadFingerprint,
        boolean deleted
) {}
~~~

Khi đưa vào source code Java, các `public` top-level types ở trên cần tách thành file riêng hoặc đặt nested trong cùng một class. Đây là **hợp đồng minh họa**, không phải project biên dịch nguyên một file.

### 17.2. Một điểm áp dụng chung cho backfill và CDC

~~~java
public interface VersionedProjection {
    enum Outcome {
        APPLIED,
        DUPLICATE,
        STALE_SKIPPED,
        INTEGRITY_CONFLICT,
        RETRY_LATER
    }

    Outcome apply(VersionedSnapshot snapshot)
            throws Exception;
}
~~~

Adapter phải có logic thực hiện **compare-and-write atomically** ở target. Cả snapshot reader và CDC consumer gọi cùng interface/algorithm thay vì mỗi bên tự dùng `index/unconditional replace` khác nhau.

### 17.3. Phân biệt source checkpoint và snapshot checkpoint

~~~java
public interface SyncCheckpointStore {
    // Source position là opaque. Mỗi connector có codec
    // riêng: BSON resume token, Kafka partitions/offsets, ...
    byte[] lastDurableSourceCursor(SyncJobId job);

    void recordSourceCursorAfterApply(
            SyncJobId job,
            byte[] opaquePosition
    ) throws Exception;

    String lastCompletedSnapshotKey(
            SyncJobId job,
            String partition
    );

    void recordSnapshotPageAfterApply(
            SyncJobId job,
            String partition,
            String lastKey
    ) throws Exception;
}
~~~

Đây là interface **conceptual**. Không định dạng tất cả source cursors thành `String` tự chế; nếu serialized `byte[]` chứa BSON/token nội bộ, phải giữ version/namespace, bảo vệ tính toàn vẹn và kiểm tra compatibility lúc resume. Các API `record...AfterApply` phải lưu bền, có single-owner/compare-and-set hoặc fencing cho job generation để một worker cũ không ghi checkpoint mới lên trạng thái của worker đang chạy.

### 17.4. Điều phối không được đánh dấu READY chỉ vì task hết lỗi

~~~java
public record ReadinessEvidence(
        boolean sourceCaptureContinuous,
        boolean snapshotPartitionsComplete,
        boolean appliedThroughCutoverWatermark,
        boolean deletesVerified,
        boolean reconciliationPassed,
        boolean schemaAndAclTestsPassed,
        boolean liveConsumerHealthy
) {
    public boolean canCutover() {
        return sourceCaptureContinuous
                && snapshotPartitionsComplete
                && appliedThroughCutoverWatermark
                && deletesVerified
                && reconciliationPassed
                && schemaAndAclTestsPassed
                && liveConsumerHealthy;
    }
}
~~~

Một boolean chỉ là kết quả tổng hợp của các **bằng chứng được đo**, không tự chứng minh data coverage. Trong production, mỗi field cần checkpoint, timestamp, error budget, sample/diff hoặc audit record; các tiêu chí “đầy đủ” phải định nghĩa theo mục tiêu nghiệp vụ.

### 17.5. Java lifecycle của client

MongoDB `MongoClient`, Cassandra `CqlSession`, Neo4j `Driver`, Redis client/search HTTP client thường nên được quản lý ở application scope theo contract từng SDK. Nhưng các cursor/transactions/sessions có thể **không thread-safe** và phải có vòng đời riêng:

- MongoDB change stream cursor chạy trên một capture loop được kiểm soát; không chia sẻ cursor giữa nhiều threads.
- Java source scan dùng cursors và page bounds, đóng tài nguyên khi lỗi/cancel.
- Neo4j driver dùng chung nhưng session/transaction thường ngắn hạn theo operation.
- Redis pipeline không vô tình thay đổi flush mode của shared connection đang phục vụ nhiều requests.
- Consumer Kafka/connector giữ source assignment, heartbeat, rebalance và commit offsets đúng thứ tự.

Không dùng unbounded futures/queues hoặc tạo MongoDB client mới cho mỗi CDC event; cần pooling/backpressure, cancellation, retries và metrics.

## 18. So sánh ba chiến lược khi không có source revision

### 18.1. Giữ một writer theo key

Nếu nguồn không phát hành sourceRevision, một lựa chọn có kiểm soát là **serialize mọi mutation của cùng key** qua một log/partition và một writer tại một thời điểm, kèm fencing khi rebalance. Nhưng vẫn phải xử lý backfill overlap: snapshot cũ có thể đến sau các events. Có thể chỉ replay CDC **sau khi** backfill hoàn tất trong target generation riêng để tránh cạnh tranh, và dùng checkpoint chính xác từ W0.

Chiến lược này đòi nhiều giả định về ordering, resharding, crash recovery và delete; không tự tương đương source revision bền.

### 18.2. Re-hydrate current source state

Với một event bất kỳ, projector có thể đọc authoritative state mới nhất:

~~~text
On notification for key K:
  read current K with consistency requirement
  if exists:
      replace target with canonical snapshot
  else:
      delete/mark tombstone according to policy
~~~

Để tránh ghi lùi giữa hai parallel hydrate requests, cần version/conditional compare hoặc serial writer/fencing. Không coi “mỗi lần đều GET current” là đủ nếu request A đọc rev41 rồi chậm, request B đọc rev42 và apply trước.

### 18.3. Periodic full reconciliation

Nếu không có CDC feed đáng tin cậy, có thể chạy full diff định kỳ và sửa projection từ nguồn. Điều này giảm nguy cơ lệch dữ liệu nhưng **không cho bảo đảm không bỏ sót realtime**, đặc biệt với delete+recreate giữa hai lần scan. Phải công bố freshness/correctness SLA phù hợp và không tuyên bố “zero gap” khi thiếu log/revision.

| Phương án | Bảo đảm phù hợp | Giới hạn |
|---|---|---|
| Source revision + CDC log | Mạnh khi có coverage và compare-and-write đúng | Chi phí version/schema/ledger |
| Per-key ordered single writer | Có thể đảm bảo chuỗi xử lý trong scope đã khóa | Fencing/rebalance và backfill overlap phức tạp |
| Hydrate current source | Tốt cho current-state read model | N+1 reads, races, deletes và throughput |
| Periodic reconciliation | Phát hiện/sửa lệch eventual | Không thay CDC gap-free và tức thời |

## 19. Kiểm chứng kết quả: đừng chỉ đếm số documents

### 19.1. Count bằng nhau vẫn có thể sai

~~~text
Source ở watermark Wcut:
    {A rev10, B rev20, C rev30}

Destination:
    {A rev10, B rev19, D rev2}

Count source = 3
Count destination = 3

Nhưng:
    B bị stale
    C bị thiếu
    D là orphan (đã xóa/ngoài phạm vi)
~~~

Tổng record count là một chỉ số cần thiết nhưng **không đủ**. Cần so theo stable ID, source revision, trường dữ liệu có ý nghĩa và trạng thái delete.

### 19.2. Ba cấp xác minh

| Cấp | Bằng chứng | Điều vẫn chưa chắc chắn |
|---|---|---|
| Hạ tầng | CDC healthy, queues không mất, consumer không lỗi | Logic mapping có thể vẫn sai |
| Coverage | Mọi snapshot partitions complete và applied offsets đạt Wcut | Có thể map nhầm fields/ID hoặc thiếu delete |
| Correctness | ID/revision/hash diff, DELETE tests, query & ACL validation | Một bộ sample có thể bỏ sót trường hợp hiếm |

Với hệ quan trọng, có thể xây kiểm chứng **theo từng partition/bucket** toàn bộ keys hoặc kiểm kê hash Merkle-like, không chỉ lấy sample. Nếu hash khác, drill down theo range. Phải định nghĩa canonicalization/hashes để tránh khác byte nhưng cùng nghĩa dữ liệu.

### 19.3. So sánh tại cùng một ranh giới thời gian

Khi source vẫn ghi liên tục, đọc source giờ T1 và đích giờ T2 rồi so trực tiếp có thể kết luận sai vì sự kiện mới đang đến. Có thể:

- So tại một source watermark/changelog frontier đã biết.
- Dùng cùng snapshot consistency với target checkpoint tương ứng khi công nghệ hỗ trợ.
- Dùng per-key latest revision và chấp nhận bounded-lag window có bằng chứng.
- Tạm chặn một phạm vi writes trong cửa sổ rất ngắn để đối soát nếu business cho phép.

Không kết luận “thiếu” chỉ vì vừa tạo entity và search chưa refresh khi SLA cho phép eventual consistency.

### 19.4. Mẫu bản ghi đối soát

~~~json
{
  "jobId": "orders-v2-rebuild",
  "partition": "tenant-bucket-17",
  "watermark": "Wcut-partition-17",
  "sourceCount": 50780,
  "targetCount": 50779,
  "missingKeys": 1,
  "staleRevisions": 3,
  "unexpectedKeys": 0,
  "deleteMismatches": 0,
  "validationComplete": false
}
~~~

Các số là minh họa. Từ đó có thể lập danh sách repair theo ID và chỉ chuyển pha READY khi những sự cố thuộc hard gate được giải quyết. Không in toàn bộ PII trong error logs; dùng ID/hash đã được bảo vệ.

### 19.5. Kiểm tra truy vấn nghiệp vụ

Với search target, test:

1. Tìm order theo ID, status, date range và tenant.
2. Search tiếng Việt (có dấu/không dấu, sai chính tả) nếu có mapping/analyzer tương ứng.
3. Facet/aggregation đếm đúng không có duplicate.
4. Pagination ổn định và tie-breaker ID.
5. Kết quả không còn entity đã DELETE.
6. Source revision của sample documents không thấp hơn mốc kỳ vọng.
7. Quyền của các tenants/roles không bị ảnh hưởng bởi trường mới/mapping mới.
8. Query p95/p99 và error rate đạt SLA dưới tải thực.

Backfill đủ bytes không có nghĩa business query đúng nếu target mapping/ACL sai.

## 20. Đo tiến độ, backlog, source history và freshness

### 20.1. Nhóm metric cần có

| Metric | Mục tiêu |
|---|---|
| Snapshot partitions done/total | Biết coverage của scan |
| Snapshot rows read/written/rejected | Phát hiện mất dữ liệu/poison records |
| CDC captured offset/position | Nguồn đã được capture tới đâu |
| CDC durable journal bytes/lag | Có buffer đầy/chậm hơn source không |
| CDC applied frontier per partition | Đích đã áp dụng tới đâu |
| Source→target visibility lag p95/p99 | Đáp ứng độ mới dữ liệu |
| Retryable/permanent/unknown outcomes | Không che lỗi schema hoặc mất ACK |
| Stale/duplicate/integrity conflicts | Phân loại hợp lệ vs dữ liệu sai |
| Deletes/tombstones applied and verified | Không hồi sinh entity |
| Reconciliation stale/missing/orphan rates | Đo correctness |
| Oplog/log history headroom | Có đủ thời gian để resume không |
| Index write/query p95/p99, 429, pool/CPU/disk | Tránh backfill làm mất SLA production |
| Applied checkpoint vs read alias generation | Không switch sang target chưa bắt kịp |

Không tạo metric label chứa raw `orderId`, email, full resume token hoặc query text. Dùng job generation, partition bucket, operation type và outcome code đã chuẩn hóa để tránh rò dữ liệu/cardinality không kiểm soát.

### 20.2. Freshness có nhiều mốc

~~~text
Source commit at:          09:10:00.000
CDC event durable at:      09:10:00.400
Event applied to search:   09:10:03.000
Search visible after refresh: 09:10:03.600

Capture lag:               ~0.4 s
Apply lag:                 ~3.0 s
Search visibility lag:     ~3.6 s
~~~

Ví dụ chỉ minh họa. Nếu lấy timestamp từ nhiều máy với đồng hồ không đồng bộ, phép trừ có thể sai; cần đồng bộ time source, xác định semantics của source commit timestamp và kết hợp với positional lag/checkpoints. Một số API không cho phép đo từng mốc chính xác—trình bày đo được gì và ước lượng được gì.

### 20.3. Snapshot throughput không phải tốc độ catch-up

Nếu source thay đổi 10.000 events/s, CDC projector chỉ áp được 8.000 events/s thì sau khi quét xong, backlog **vẫn tiếp tục tăng**. Không thể đạt cutover chỉ bằng chờ lâu hơn.

~~~text
Source change rate       = 10,000 events/s
Target apply capacity    =  8,000 events/s
Backlog growth           =  2,000 events/s
~~~

Để catch-up, projector cần áp dụng nhanh hơn tốc độ source trong khoảng đủ dài, hoặc giảm tải nguồn/thay đổi scope/capacity. Đo thêm throughput hữu ích **sau dedup/errors**, không chỉ requests/s.

### 20.4. Alert cần phân biệt lỗi đúng và lỗi nguy hiểm

Một duplicate/stale event bị bỏ qua do revision guard có thể là **hành vi bảo vệ đúng**. Nhưng:

~~~text
ALERT: history headroom < recovery margin
    -> nguy cơ không resume được CDC.

ALERT: integrity conflicts same revision/diff payload
    -> nguy cơ source bug/mapping drift.

ALERT: applied frontier không tiến dù capture tăng
    -> DLQ, throttle, pending offset gap.

ALERT: deletes missing sau Wcut
    -> nguy cơ dữ liệu đã xóa hồi sinh.

ALERT: read alias v2 nhưng projector vẫn chỉ ghi v1
    -> cutover mất live changes.
~~~

Không đặt mục tiêu “tất cả retry/duplicate phải bằng 0” khi at-least-once có replay bình thường.

## 21. Runbook: CDC cursor không resume được

### 21.1. Triệu chứng

~~~text
Snapshot tiến tới 90%.
CDC consumer tạm ngừng 36 giờ vì hỏng worker.
Source log history chỉ giữ đủ một khoảng ngắn hơn.
Resume từ checkpoint cũ bị từ chối.
~~~

Nếu ứng dụng chỉ catch exception rồi gọi `watch()` từ hiện tại, **khoảng 36 giờ bị mất** và snapshot cũ không thể tái tạo các INSERT/DELETE trong đó.

### 21.2. Các bước xử lý

1. **Đánh dấu target NOT_READY/GAP_DETECTED**, không chuyển read routing sang nó.
2. Ghi lại job/generation, source namespace, last durable token/offset và thời gian downtime (không in raw secret tokens).
3. Kiểm tra source log retention, tình trạng journal durable, DLQ và kết quả capture trước khi mất kết nối.
4. Xác định có **một nguồn replay khác** đáng tin cậy như outbox/Kafka retention dài hơn không.
5. Nếu không thể chứng minh continuity, **tái thiết lập W0 hợp lệ và resnapshot/rebuild/repair** theo protocol, không silently nhảy tới now.
6. Đảm bảo target generation mới hoặc reset có kiểm soát, tránh orphan documents từ lần build cũ.
7. Test insert/update/delete qua cửa sổ recovery và so source revisions.
8. Chỉ cho phép cutover khi snapshot/CDC/reconciliation cùng PASS và live consumer healthy.

### 21.3. Không làm gì?

Không:

~~~text
Set lastAppliedPosition = currentTimestamp.
Delete error logs và ghi “success”.
Xóa đích rồi chạy scan một lần không CDC.
Chạy lại INSERT với random IDs.
Chỉ so count và bỏ qua DELETE.
Chuyển alias vì đã đến hạn release dù CDC gap chưa sửa.
~~~

Nếu SLA bắt buộc availability và không thể hoàn tất rebuild trong thời gian mong muốn, có thể giữ đường đọc cũ/degraded mode có thông báo, nhưng không coi kết quả bị thiếu là chính xác.

## 22. Runbook: sau cutover, search trả trạng thái cũ

### 22.1. Dữ liệu kiểm tra

~~~text
MongoDB source:
    O-108 revision 52, SHIPPED

Search v1:
    O-108 sourceRevision 52, SHIPPED

Search v2:
    O-108 sourceRevision 49, PAID

Read alias:
    orders-search-read -> v2
~~~

Cần phân biệt:

- Backfill từ rev49 đã ghi đè CDC rev52 ở v2.
- CDC không subscribe đúng collection/tenant.
- Source event rev50–52 được buffer nhưng target projector chưa xử lý.
- Event bị mapping rejection trong v2, DLQ còn pending.
- Read alias đã đổi nhưng live writer vẫn chỉ ghi v1.
- Search chưa refresh sau khi target mutation vừa được ack.

### 22.2. Chuỗi điều tra

~~~mermaid
flowchart TD
    A["Phát hiện stale search"]
    B["Xác nhận tenant, ID, query và read alias"]
    C["Đọc source revision và deleted state"]
    D["Đọc physical target revision / get-by-ID"]
    E{"Target đã đúng revision?"}
    R["Kiểm tra NRT refresh / query / ACL"]
    F["Kiểm tra CDC capture + applied offsets\nDLQ + retry + target write path"]
    G["Repair từ canonical source\nqua guard cùng semantics"]
    H["Reconcile partition và kiểm tra SLO"]
    A --> B --> C --> D --> E
    E -->|"Có"| R
    E -->|"Không"| F --> G --> H
~~~

Đừng sửa thủ công một document bằng unconditional update khi chưa biết bao nhiêu entities khác cũng bị stale. Nếu sửa khẩn từ source, vẫn dùng stable ID, full-state payload, revision/tombstone guard và tiếp tục đối soát hàng loạt.

### 22.3. Rollback cần source completeness

Nếu v2 đã nhận các updates sau cutover nhưng v1 đã dừng cập nhật, rollback read alias về v1 có thể trả dữ liệu **còn cũ hơn**. Trước rollback:

- Xác định v1 còn dual-target consumer hay replay path không.
- Catch-up v1 từ log/source tới watermark phù hợp nếu cần.
- Kiểm tra schema reader/app compatibility và data deletion policy.
- Ghi rõ degraded read semantics nếu buộc rollback khi chưa đủ dữ liệu.

**Đổi alias không phải rollback dữ liệu**. Rollback phải có kế hoạch cho source replay, live writers và đối soát.

## 23. Java MongoDB: ghi business state và outbox cùng transaction

### 23.1. Vì sao cần cùng ranh giới commit?

Sai:

~~~text
Update Order rev42 -> rev43 thành công.
Java process crash.
Insert Outbox OrderChanged rev43 chưa chạy.
~~~

Khi nguồn không có CDC khác theo dõi mutation này, read models không biết order đã đổi. Với MongoDB deployment hỗ trợ transactions, có thể đặt **Order update** và **Outbox insert** trong cùng một transaction.

### 23.2. Ví dụ Java Sync Driver

~~~java
import com.mongodb.MongoException;
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import org.bson.Document;

import java.time.Instant;
import java.util.Objects;

public final class MongoOrderOutboxWriter {
    private final MongoClient client;
    private final MongoCollection<Document> orders;
    private final MongoCollection<Document> outbox;

    public MongoOrderOutboxWriter(
            MongoClient client,
            MongoCollection<Document> orders,
            MongoCollection<Document> outbox
    ) {
        this.client = Objects.requireNonNull(client);
        this.orders = Objects.requireNonNull(orders);
        this.outbox = Objects.requireNonNull(outbox);
    }

    public void markPaid(
            String tenantId,
            String orderId,
            long expectedRevision,
            String stableEventId
    ) {
        if (expectedRevision < 1) {
            throw new IllegalArgumentException("revision");
        }
        long nextRevision = Math.addExact(
                expectedRevision, 1);
        String stableId = tenantId + "|" + orderId;

        // Event ID phải được cấp ổn định từ request/job,
        // không sinh lại trong transaction retry callback.
        Document event = new Document("_id", stableEventId)
                .append("aggregateId", stableId)
                .append("tenantId", tenantId)
                .append("revision", nextRevision)
                .append("type", "OrderChanged")
                .append("status", "PAID")
                .append("occurredAt", java.util.Date.from(
                        Instant.now()));

        try (ClientSession session = client.startSession()) {
            session.withTransaction(() -> {
                UpdateResult changed = orders.updateOne(
                        session,
                        Filters.and(
                                Filters.eq("_id", stableId),
                                Filters.eq("tenantId", tenantId),
                                Filters.eq("revision",
                                        expectedRevision),
                                Filters.eq("status", "PENDING")),
                        Updates.combine(
                                Updates.set("status", "PAID"),
                                Updates.set(
                                        "revision", nextRevision)));

                if (changed.getMatchedCount() != 1) {
                    throw new IllegalStateException(
                            "stale order or invalid transition");
                }

                outbox.insertOne(session, event);
                return null;
            });
        }
    }
}
~~~

**Lưu ý bắt buộc trước khi dùng:**

- Code là minh họa ranh giới transaction; production phải cấu hình transaction options/write concern/read concern, timeout, retry theo deployment. MongoDB transactions có yêu cầu môi trường và giới hạn vận hành.
- `tenantId` và `orderId` phải được validate/encode để `stableId` không collision; không tin tenant do HTTP client tự gửi.
- `stableEventId` được tạo **trước khi chạy** và không thay đổi qua retry. Outbox phải có unique ID/constraint phù hợp.
- Mẫu dùng một event chỉ có status, **chưa là full-state snapshot**. Consumer có thể hydrate current source hoặc source event schema phải chứa tất cả fields cần cho read model.
- `withTransaction` có thể retry callback/commit theo driver behavior. Không gửi email, publish HTTP hoặc tăng external counter bên trong callback vì side effects ấy không rollback theo MongoDB.
- Nếu commit xảy ra nhưng Java nhận unknown commit outcome/network error, phải đối soát source bằng ID, revision, event/request ID trước khi khởi tạo một mutation khác. Không tự chuyển status hai lần.
- `Instant.now()` trong event chỉ dành cho audit; ordering dựa trên `revision` và source log position. Timestamp này được tạo một lần trước callback, tránh biến đổi giữa retries.

### 23.3. Khi nào không dùng transaction đa document?

Nếu source update và event marker được gói trong một aggregate document theo mô hình hiện có, có thể có một cách atomically update trong một document mà không cần transaction hai collections. Nếu nguồn không hỗ trợ transaction phù hợp, phải chọn một protocol khác (ví dụ log là entry point có durable event IDs), không giả vờ hai operations rời nhau đã atomic.

Không cho một business API commit thành công khi invariant nghiệp vụ yêu cầu outbox có event mà transaction đã thất bại. Nếu một state transition bị conflict, consumer không được phát sự kiện tương ứng.

## 24. Ma trận kiểm thử bắt buộc cho snapshot–CDC handoff

### 24.1. Race conditions

| Trường hợp | Cách tạo | Kết quả đúng |
|---|---|---|
| INSERT giữa hai pages snapshot | Scan qua vùng ID rồi insert ID đã qua | CDC từ W0 đưa item vào đích |
| UPDATE sau khi snapshot đọc | Delay snapshot write, apply CDC revision mới trước | Snapshot cũ không ghi lùi |
| DELETE sau khi snapshot đọc | Delay snapshot, apply CDC delete trước | Tombstone revision cao hơn bảo vệ |
| UPDATE lookup tới revision mới | CDC event 41 nhưng lookup state 42 | Không gắn nhầm metadata revision 41 vào payload 42 |
| UPDATE và DELETE cùng key | Delete đến sau update, rồi retry update | Entity không hồi sinh |
| DELETE rồi RECREATE cùng business key | Nguồn có policy re-create | Revision/identity generation xử lý đúng, không reset version sai |
| Đổi key/tenant | Source có old/new key | Old projection được dọn; new projection đúng quyền |
| Full snapshot rev50 sau rev41 | Bỏ qua rev42–49 có chủ ý | Đích đúng rev50 nếu full-state |
| Delta rev50 thiếu rev49 | Inject gap | Không âm thầm bỏ mất delta, hydrate/replay |
| Backfill và live events cùng apply | Nhiều workers/batches | Version guard của target phân xử atomic |

### 24.2. Crash/restart và retention

| Trường hợp | Cách tạo | Kết quả đúng |
|---|---|---|
| Crash sau journal append, trước token checkpoint | Kill capture worker | Replay duplicate, không mất event |
| Crash sau checkpoint trước append | Fault injection vào journal implementation | Test phát hiện protocol sai; không dùng production |
| Crash sau target write trước sink checkpoint | Kill projector | Replay duplicate an toàn |
| Crash giữa snapshot page | Kill reader sau một nửa page | Page được retry, không mất/nhân đôi state |
| CDC buffer đầy | Dừng target, tăng source writes | Backpressure/alert, không mất capture |
| Source oplog/stream expired | Dừng capture quá retention | GAP_DETECTED, bắt buộc resnapshot/reconcile |
| Broker rebalance | Di chuyển partition assignment | Fencing/checkpoint không nhảy lùi hoặc vượt gap |
| Consumer 102 lỗi, 103 đã ACK | Chạy parallel workers | Last contiguous checkpoint chỉ tới 101 |
| DLQ có record quan trọng | Inject mapping/schema error | Cutover bị chặn hoặc có exception được duyệt |
| Target unavailable nhiều giờ | Tắt target test | Capture vẫn persist/log trong retention budget |

### 24.3. Chất lượng dữ liệu và cutover

| Kịch bản | Điều cần xác minh |
|---|---|
| Source/target cùng count nhưng khác IDs | Reconciliation phát hiện missing/orphan |
| Target revision thấp hơn nguồn | Báo stale và sửa đúng theo source |
| Tombstone bị compact/expire quá sớm | Replay cũ không hồi sinh item |
| Alias chuyển trong lúc write in-flight | Target mới vẫn bắt kịp sự kiện đó |
| Live writer chỉ ghi v1 sau cutover | Health/cutover gate phát hiện |
| Rollback về v1 đã dừng cập nhật | Chặn hoặc catch-up v1 trước |
| Search vừa index nhưng chưa refresh | Phân biệt visibility lag với missing CDC event |
| Test tenant boundary | Không truy cập chéo tenants qua IDs, index, result |
| Bản ghi cũ có null/missing/Decimal128 | Mapping đúng, không mất precision |
| Source không có version với delta events | Không hứa monotonic correctness nếu chưa có protocol |

### 24.4. Unit test cho revision policy

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

public final class ProjectionRevisionPolicyTest {
    @Test
    void newerSnapshotMayApply() {
        assertEquals(
                ProjectionRevisionPolicy.Decision.APPLY_NEWER,
                ProjectionRevisionPolicy.classify(
                        41, "old", 42, "new"));
    }

    @Test
    void staleSnapshotMustNotOverwriteNewer() {
        assertEquals(
                ProjectionRevisionPolicy.Decision.STALE_SKIPPED,
                ProjectionRevisionPolicy.classify(
                        42, "new", 41, "old"));
    }

    @Test
    void duplicateNeedsSameFingerprint() {
        assertEquals(
                ProjectionRevisionPolicy.Decision.DUPLICATE,
                ProjectionRevisionPolicy.classify(
                        42, "same", 42, "same"));
        assertEquals(
                ProjectionRevisionPolicy.Decision.INTEGRITY_CONFLICT,
                ProjectionRevisionPolicy.classify(
                        42, "same", 42, "changed"));
    }
}
~~~

Test này chỉ kiểm tra **quy tắc thuần**, không chứng minh atomicity khi nhiều writers đồng thời. Integration test phải dùng **server thực** với conditional update/version guard rồi cố tình đảo thứ tự requests.

### 24.5. Integration test timeline

~~~text
T0: Khởi động CDC capture với W0 hợp lệ, journal durable.
T1: Bắt đầu snapshot scan.
T2: Snapshot đọc O-108 revision 41, tạm giữ write.
T3: Source commit O-108 revision 42.
T4: CDC event 42 được lưu và apply vào target.
T5: Snapshot rev41 mới được gửi vào target.
T6: Source DELETE O-108 revision 43.
T7: CDC delete 43 apply và checkpoint.
T8: Worker crash/restart, replay event 42.
T9: Verify target tombstone rev43, no active result.
T10: Checkpoint phủ đúng mọi source events tới Wcut.
~~~

Đây là test quan trọng hơn một benchmark chỉ so số lượng hàng, vì nó đánh vào **ba cuộc đua** giữa snapshot, stream và delete.

### 24.6. Hạn chế của môi trường test

MongoDB local replica set có thể thử change streams/resume/cursors, nhưng không tái hiện mọi đặc tính production oplog churn, sharded change streams, failover, network partitions, source load và tài nguyên. Dùng staging cô lập hoặc test cluster có phiên bản/topology tương đương, giới hạn chi phí và dữ liệu không nhạy cảm.

Không xóa oplog, dừng replica set hoặc làm nghẽn production chỉ để thử nghiệm bài học.

## 25. Những anti-pattern thường làm mất dữ liệu khi đồng bộ

| Anti-pattern | Lỗi tiềm ẩn | Thiết kế thay thế |
|---|---|---|
| Scan xong mới bật CDC từ hiện tại | INSERT/UPDATE/DELETE giữa hai pha bị bỏ sót | Capture từ W0 hợp lệ trước snapshot hoặc consistent handoff |
| Lấy `Instant.now()` làm log cursor | Clock skew/trùng thời gian/không cùng commit order | Source resume token/LSN/offset do nguồn cấp |
| Mở cursor nhưng không consume trong lúc scan | Oplog/stream record hết retention | Durable capture buffer hoặc chứng cứ replay horizon |
| Dùng `skip` pagination trên tập đang sửa | Dịch vị trí, bỏ sót/trùng records | Keyset/partitioned scan cộng replay overlap |
| Backfill ghi không điều kiện | Snapshot cũ ghi đè event mới | Source revision guard cho cả hai paths |
| Chỉ xem update/insert, bỏ qua DELETE | Orphan/hồi sinh records | Tombstone, old key, durable delete event |
| Dùng UPDATE_LOOKUP như after-image của event | Event 41 mang payload đã ở revision 42 | Đọc đúng revision hoặc hydrate current state có guard |
| Dùng Kafka offset làm business revision | Offset chỉ có nghĩa trong một partition | Source aggregate revision / connector-specific semantics |
| Commit checkpoint trước write đích | Crash tạo lỗ hổng không replay | Apply → ACK → checkpoint, idempotent |
| Commit max offset đã hoàn tất | Bỏ qua offset thấp đang retry | Contiguous ack frontier hoặc ledger |
| Chỉ đo count source/target | Cùng count vẫn stale/missing/orphan | So ID/revision/hash/deletes theo partition |
| Dùng random ID cho mỗi retry | Duplicate documents và không reconcile | Stable ID codec |
| Chỉ lưu event ID, không có revision | Replay cũ có thể ghi lùi | Revision/conditional update hoặc serial writer protocol |
| Chỉ lưu revision, event là delta | Bỏ qua gaps làm mất tác động | Replay đầy đủ delta/ledger hoặc full snapshot |
| Bắt duplicate key rồi coi success | Cùng key nhưng payload sai | So fingerprint/nguồn, integrity conflict |
| Dùng keyspace notifications như durable CDC | Subscriber offline mất Pub/Sub messages | Redis Streams/outbox/durable change log |
| Coi Cassandra CQL BATCH là source CDC | Batch không tạo replayable log API | CDC connector/application events và tombstone policy |
| Coi CDC connector RUNNING là target READY | Sink consumer có thể lag/mapping lỗi | Check target-applied watermarks và data diff |
| Ghi cùng target từ snapshot và CDC với hai codecs | Different IDs/schema/versions, conflict | Một versioned projection contract dùng chung |
| Xóa target tombstone quá sớm | Old UPSERT replay hồi sinh item | Giữ deletion ledger theo replay horizon |
| Đổi read alias và dừng live stream | Đích không cập nhật sau cutover | Target writer path + checkpoint xuyên cutover |
| Rollback sang v1 bị bỏ đói CDC | Đọc dữ liệu còn stale hơn | Catch-up v1/dual-target hoặc degraded contract |
| Retry toàn bộ bulk không phân loại item errors | Duplicate/poison loops hoặc mất item | Per-item/unknown outcome với retry budget |
| Ghi raw resume token, PII vào metrics | Rò thông tin và tag cardinality cao | Opaque secure checkpoint store, redacted metrics |
| Dừng snapshot khi có một error rồi xóa v1 ngay | Mất khả năng khôi phục | BLOCKED, repair/backfill lại, giữ rollback window |

## 26. Sáu tình huống thực tế để chọn protocol

### 26.1. Case A — MongoDB sang search cho 20 triệu orders

**Yêu cầu:** MongoDB là nguồn; search index v2 phải có dữ liệu chính xác, chấp nhận freshness cuối cùng 10–20 giây và không ngừng writes.

**Thiết kế:**

1. Tạo index v2 riêng, schema/mapping được kiểm thử.
2. Bắt change stream trước scan, persist events vào journal hoặc dùng outbox/connector có source position hợp lệ.
3. Quét MongoDB theo `_id` bất biến thành snapshot có revision.
4. Replay từ W0, bao gồm DELETE, với version guard ở v2.
5. Checkpoint từng partition và so ID/revision/deletes tới Wcut.
6. Canary queries/ACL rồi switch read alias; giữ indexer ghi v2.

**Lý do:** Không thể dừng người dùng trong nhiều giờ; capture-before-scan giải quyết khoảng trống, revision guard giải quyết overlap.

### 26.2. Case B — Redis cache 500.000 sessions

**Yêu cầu:** Redis chỉ là cache; nguồn dữ liệu session có thể tái tạo từ một session service hoặc token validator.

**Thiết kế hợp lý:** Rebuild/cold-warm cache có rate limit, TTL và nguồn có thẩm quyền. Nếu cần invalidation, dùng source events; không cần copy mọi cache entry và làm CDC trên Redis chỉ để phục hồi nội dung vốn có thể hết hạn.

**Lý do:** Cache thường cho phép miss/rebuild; chi phí xây một replay protocol nghiêm ngặt có thể vượt giá trị, trong khi expired sessions phải được xử lý đúng.

### 26.3. Case C — Cassandra telemetry sang OLAP

**Yêu cầu:** hàng trăm nghìn events/s, báo cáo theo giờ, late arrivals và correction.

**Thiết kế:** Ingest events vào durable stream có stable IDs và event times, dùng bulk snapshot/import cho dữ liệu nền; stream changes cho raw/rollup; dedup fact identity và kế hoạch recompute late windows. Khi dùng Cassandra CDC, kiểm chứng connector và TTL/tombstone semantics.

**Lý do:** Một `SELECT` chạy hàng giờ không cung cấp log position tự nhiên; muốn no-gap cần event log/CDC contract rõ. Dữ liệu đến muộn có thể thay đổi aggregate đã tính.

### 26.4. Case D — Neo4j graph dẫn xuất từ MongoDB

**Yêu cầu:** tạo graph nodes/relationships cho các khách hàng và đơn hàng; một order có thể bị hủy/xóa.

**Thiết kế:** Domain events của MongoDB với `OrderChanged/OrderDeleted`, graph projector idempotent, uniqueness constraints và causal/revision policy. Snapshot tạo nodes trước, edges theo phase/khả năng transaction; replay DELETE/relationship changes.

**Lý do:** Graph là projection, không cần Neo4j làm source CDC thứ hai cho cùng trạng thái; thay đổi quan hệ và deletes phải có xử lý riêng. Lệnh `UNWIND` không bảo đảm order của rows.

### 26.5. Case E — Initial load dài hơn CDC retention

**Yêu cầu:** scan dữ liệu mất ba ngày, source change log chỉ giữ một ngày.

**Thiết kế:** Bắt capture trước scan và **ghi vào durable journal với retention đủ dài** hoặc tăng source history/đổi sang connector snapshot có proof, giảm scan duration/parallelize; nếu không thể, công bố không có phương án no-gap và chọn maintenance window/architecture khác.

**Lý do:** Resume token không còn lịch sử thay đổi thì không thể “retry cho đến khi đủ”. Cần resnapshot nếu đã xuất hiện gap.

### 26.6. Case F — Cutover search nhưng vẫn có request ghi vào index cũ

**Yêu cầu:** switch từ v1 sang v2; có asynchronous indexing requests chưa hoàn thành.

**Thiết kế:** Duy trì v2 live projection và replay watermark, drain/dual-target theo protocol, xác minh v2 catch-up sau những writes in-flight, rồi chuyển read routing. Rollback v1 chỉ khi v1 cũng được cập nhật hoặc có replay path.

**Lý do:** Alias switch atomically ở metadata không làm writes cũ tự di chuyển giữa indices.

### 26.7. Bảng quyết định ngắn

| Bài toán | Source of truth | Bootstrap path | Continuation |
|---|---|---|---|
| Orders → Search | MongoDB | Keyset scan + W0 capture | Change streams/outbox + revision guard |
| Redis cache | Session/Domain Service | Lazy warm/rebuild | TTL/invalidation events |
| Cassandra → OLAP | Event ingest/Cassandra | Partitioned bulk snapshot | Durable stream/verified CDC + dedup |
| Orders → Graph | MongoDB | Node/edge backfill | Domain events, graph upsert/delete |
| Search index upgrade | Canonical DB | New index from source | CDC catch-up + alias cutover |
| Archive/Data lake | Canonical DB/log | Snapshot/export with manifest | Incremental files/log offsets + reconciliation |

Không áp dụng một lựa chọn mặc định cho mọi dữ liệu. Đầu tiên phải xác định **ai là authority**, có log replay nào và người dùng chấp nhận freshness bao nhiêu.

## 27. Bài tập tình huống và đáp án định hướng

### Bài tập 1 — Khoảng trống giữa scan và stream

Job scan MongoDB từ 09:00 tới 10:00; Java gọi `watch()` lần đầu lúc 10:01. Order O-108 được tạo lúc 09:30 sau khi vùng ID của nó đã được quét. Có thể mất order không?

**Đáp án:** Có. Snapshot có thể không thấy; CDC khởi động quá muộn không phát sự kiện cũ. Chọn W0 hợp lệ và bắt capture trước scan, hoặc một connector snapshot + streaming có handoff được chứng minh.

### Bài tập 2 — Cursor đã mở nhưng không ai đọc

Worker mở change stream cursor trước scan, nhưng để nó nhàn rỗi 8 giờ; oplog chỉ còn lịch sử 2 giờ. Có bảo đảm không bỏ sót?

**Đáp án:** Không. Cursor không phải durable buffer. Cần capture thực sự và persist events trong lúc scan hoặc một replay horizon bảo đảm vượt toàn bộ cửa sổ phục hồi.

### Bài tập 3 — Snapshot và CDC tranh chấp

CDC rev42 đã ghi trạng thái PAID vào search; snapshot rev41 đến muộn rồi ghi PENDING. Sửa bằng `refresh=true`?

**Đáp án:** Không. Refresh chỉ tác động visibility của search. Cần revision guard/atomic compare-and-write hoặc một handoff protocol không cho snapshot cũ ghi sau sự kiện mới.

### Bài tập 4 — Xóa rồi hồi sinh

Source DELETE ở revision 43, snapshot UPSERT revision 41 đến sau. Nếu target đã xóa vật lý document mà không còn tombstone, điều gì xảy ra?

**Đáp án:** UPSERT cũ có thể tạo document lại. Dùng tombstone/source deletion revision bền hoặc một ledger/rebuild protocol kiểm tra authoritative current state.

### Bài tập 5 — Checkpoint trước apply

Consumer commit Kafka offset 102 rồi process chết trước khi ghi search document của offset 102. Có thể mất event?

**Đáp án:** Có, nếu commit đại diện vị trí sau event chưa áp dụng. Phải apply/ACK rồi checkpoint; replay duplicate phải an toàn.

### Bài tập 6 — Checkpoint sau apply

Consumer ghi search thành công, chưa commit offset thì chết. Restart phát lại cùng event. Có sai không?

**Đáp án:** Đây là duplicate thường gặp của at-least-once. Không sai nếu áp dụng idempotent/source revision guard và kết quả cuối vẫn đúng; không được nhân đôi counter hoặc email.

### Bài tập 7 — Offset có lỗ

Offsets 100,101,103 thành công, 102 đang retry. Có thể checkpoint 103 để đuổi kịp không?

**Đáp án:** Không với contiguous frontier. Last processed an toàn là 101 (hoặc next-to-read 102 theo quy ước), dù có thể giữ ack của 103 riêng.

### Bài tập 8 — Count bằng nhau

Source có A,B,C; destination có A,B,D. Cùng count là 3. Có thể cutover?

**Đáp án:** Không. Cần diff theo stable IDs, revisions và deleted state, không chỉ count. C có thể thiếu, D là orphan.

### Bài tập 9 — CDC UPDATE_LOOKUP

Change event revision 41 được nhận nhưng `UPDATE_LOOKUP` trả document revision 42. Có được đóng gói payload rev42 thành sự kiện rev41?

**Đáp án:** Không. Lookup có thể nhìn thấy state mới hơn. Phải dùng after-image đúng revision hoặc hydrate current-state rồi gắn revision từ payload và guard.

### Bài tập 10 — MongoDB resume token không còn

Sau một tuần outage, MongoDB báo token cũ không resume được. Java tự gọi watch từ thời điểm hiện tại và tiếp tục. Có còn no-gap không?

**Đáp án:** Không thể khẳng định. Có thể đã bỏ sót cả INSERT và DELETE. Đánh dấu gap, tìm durable replay source khác hoặc resnapshot/reconcile từ mốc an toàn.

### Bài tập 11 — Outbox rời giao dịch

Java ghi Order revision 18 thành công rồi process chết trước khi thêm outbox event. Có phải transactional outbox?

**Đáp án:** Không. Hai writes rời có crash gap. Cần cùng atomic transaction/single aggregate update hoặc một protocol đồng bộ sự kiện khác.

### Bài tập 12 — SourceRevision và Kafka offset

Order O-108 có sourceRevision=51 và Kafka offset=500. Order O-109 có sourceRevision=7 và offset=501. Có thể kết luận O-109 “mới hơn” O-108?

**Đáp án:** Không. Offset biểu diễn vị trí topic-partition; revisions chỉ có nghĩa theo aggregate. Không so số revision giữa các orders để quyết định business order.

### Bài tập 13 — Delta event bị mất

Các events: rev10 `ADD_TAG A`, rev11 `ADD_TAG B`. Consumer chỉ nhận rev11 và đặt appliedRevision=11. Có đúng không?

**Đáp án:** Không nếu events là delta độc lập: thiếu tag A. Cần replay rev10, phát hiện gap hoặc hydrate full-state snapshot nguồn.

### Bài tập 14 — Redis keyspace notification

Ứng dụng muốn migrate cache Redis bằng cách scan keys lúc 9 giờ rồi subscribe keyspace notifications sau scan. Có bảo đảm không bỏ sót key changes không?

**Đáp án:** Không. Notifications dạng Pub/Sub không có durable replay. Khi Redis là cache, thường nên rebuild từ source và dùng invalidation events đúng; nếu cần log thực, thiết kế Redis Streams/outbox với atomic write phù hợp.

### Bài tập 15 — Cassandra TTL

Raw telemetry trong Cassandra hết TTL. Search/OLAP projection giữ dữ liệu vĩnh viễn vì không có delete event. Có thể coi CDC đã đủ?

**Đáp án:** Không. TTL/tombstone/retention khác kho đích; phải có lifecycle tương ứng, CDC support đúng hoặc reconciliation theo retention policy. Không tự suy rằng TTL sinh một event giống CQL DELETE trong mọi connector.

### Bài tập 16 — Graph relationship đổi

Neo4j đang dẫn xuất quan hệ `Customer-[:OWNS]->Device`. Nguồn xóa relationship, nhưng projector chỉ xử lý node property updates. Hậu quả?

**Đáp án:** Cạnh cũ còn tồn tại gây query traversal sai. Event schema và projector phải xử lý relationship create/update/delete cũng như node deletes/fan-out liên quan.

### Bài tập 17 — Journal không đủ dung lượng

Snapshot dự kiến 30 giờ; durable buffer chỉ chịu 8 giờ peak change volume. Có thể bắt scan production?

**Đáp án:** Chưa đủ điều kiện. Tăng retention/capacity, cải tiến scan/chunking hoặc chọn protocol khác; nếu buffer overflow thì không có no-gap guarantee.

### Bài tập 18 — Cutover trước catch-up

Snapshot done 100%, CDC mới áp được 65% backlog. Đội sản phẩm muốn đổi alias vì đã hết giờ triển khai. Được không?

**Đáp án:** Không theo hợp đồng đầy đủ. Cần đạt Wcut của mọi partitions, verify dữ liệu và giữ live consumer healthy. Snapshot completion không bằng target readiness.

### Bài tập 19 — Unknown outcome của target write

Indexer gửi external-versioned UPSERT revision 40, server có thể đã áp dụng nhưng response timeout. Có được báo event đã failed hoàn toàn rồi sinh new ID để retry?

**Đáp án:** Không. Giữ stable ID, đọc/reconcile revision/fingerprint ở target hoặc retry an toàn theo versioning policy. Không thay ID và không coi timeout chắc chắn rollback.

### Bài tập 20 — Chọn protocol khi không thể tạo W0

Nguồn không hỗ trợ log replay/snapshot consistency, chỉ có full scan đang thay đổi. Có thể cam kết tuyệt đối không bỏ sót?

**Đáp án:** Không. Cần tạo durable event trail, giới hạn/dừng writes có kiểm soát, hoặc chấp nhận eventual reconciliation với SLO minh bạch; không bịa bảo đảm từ timestamps.

## 28. Checklist production trước khi bắt đầu đồng bộ lần đầu

1. **Authority:** Đã biết nguồn có thẩm quyền theo entity/field và business key bất biến?
2. **Scope:** Những collections/tables/relationships/tenants cần copy được liệt kê đủ?
3. **Deletes:** INSERT/UPDATE/REPLACE/DELETE/TTL/key rename đều có protocol theo dõi?
4. **W0:** Có source resume position hợp lệ **trước snapshot** hoặc consistent snapshot–CDC handoff được kiểm chứng?
5. **Capture:** CDC thực sự ghi vào durable journal/log, không chỉ mở cursor rồi để nhàn rỗi?
6. **Retention:** Source oplog/stream và durable buffer có replay horizon đủ cho snapshot, outage và catch-up?
7. **Snapshot coverage:** Quét đủ key ranges/segments, dùng immutable keys và pagination an toàn?
8. **Source revision:** Bản snapshot và change event có revision/ordering protocol đơn điệu đúng entity?
9. **Delta gaps:** Có phân biệt full snapshots với deltas và phát hiện chuỗi sự kiện thiếu?
10. **Stable IDs:** Destination IDs được encode ổn định, không collision và không sinh lại khi retry?
11. **Tombstones:** Deletes giữ revision/ledger đủ để chặn hồi sinh, kể cả sau reindex/replay muộn?
12. **Version guard:** Backfill, CDC và repair dùng **cùng** atomic compare-and-write rules?
13. **No-op/integrity:** Duplicate cùng revision được phân loại, payload khác cùng revision không silently ghi đè?
14. **Source connector:** Resume token/offset được bảo vệ, versioned, checkpoint đúng scope?
15. **Consumer ack:** Đã apply/ACK đích bền vững trước checkpoint và xử lý unknown outcomes?
16. **Partitions:** Checkpoint theo từng source partition/shard và chỉ tiến qua contiguous ACK frontier?
17. **Isolation:** Nhiều workers/batches có thể chạy chồng không phá ordering/version semantics?
18. **Error handling:** Retry/backoff có hạn mức; DLQ/quarantine và permanent errors không bị bỏ quên?
19. **Checkpoint ownership:** Fencing job generation, restart không cho worker cũ ghi đè checkpoint mới?
20. **Schema:** Có mapping/codec cho ObjectId/Date/Decimal128/null/nested fields và schema evolution?
21. **Security:** Source và target có tenant ACL, TLS, secrets, network isolation và data minimization?
22. **Privacy:** Delete/retention/anonymization được áp dụng ở tất cả projections/archives theo policy?
23. **Capacity:** Target apply throughput lớn hơn incoming change rate để catch-up, backlog/bytes bounded?
24. **Monitoring:** Có capture lag, apply lag, history headroom, stale/duplicate/delete metrics và p99?
25. **Verification:** Count + ID/revision/hash/delete diff, query correctness, ACL và sample theo skew?
26. **Cutover gate:** Snapshot complete, applied ≥ Wcut, no blocking DLQ, live writer path target mới healthy?
27. **In-flight writes:** Alias/read-routing switch có drain/dual-target/replay protection?
28. **Rollback:** Target cũ còn live/catch-up được, reader schema và quyền có compatibility?
29. **Fault tests:** Đã thử crash giữa journal append/checkpoint, lost ACK, expired token, delete-overlap và out-of-order?
30. **Operations:** Có owner/runbook cho GAP_DETECTED, rollback, resnapshot, remediation và retirement?

## 29. Tài liệu chính thức cần đối chiếu theo phiên bản

Các quy tắc CDC, offset, retention và client thay đổi theo sản phẩm, phiên bản và deployment. Khi triển khai thật, đối chiếu:

- [MongoDB Change Streams](https://www.mongodb.com/docs/manual/changeStreams/) — phạm vi change event, resume tokens, operation types và server requirements.
- [MongoDB Java Sync Driver — Watch for Changes](https://www.mongodb.com/docs/drivers/java/sync/current/usage-examples/watch/) — `watch()`, resume options và mẫu client.
- [MongoDB Change Streams with Document Pre- and Post-Images](https://www.mongodb.com/docs/manual/changeStreams/#change-streams-with-document-pre--and-post-images) — điều kiện và giới hạn after-images.
- [MongoDB Transactions](https://www.mongodb.com/docs/manual/core/transactions/) — session, atomic write với outbox và các giới hạn.
- [Debezium Documentation](https://debezium.io/documentation/reference/stable/) — snapshot modes, change event envelopes, incremental snapshots và connectors theo nguồn.
- [Apache Kafka Documentation](https://kafka.apache.org/documentation/) — topic partitions, offsets, consumer groups, transactional behavior và retention.
- [Redis Streams](https://redis.io/docs/latest/develop/data-types/streams/) — durable event stream data type/consumer groups và lifecycle.
- [Redis Keyspace Notifications](https://redis.io/docs/latest/develop/pubsub/keyspace-notifications/) — Pub/Sub không có replay durable như change log.
- [Apache Cassandra CDC](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/cdc.html) — thiết lập CDC, commit log và vận hành theo phiên bản.
- [Neo4j CDC](https://neo4j.com/docs/cdc/current/) — change identifiers, source transaction changes và API trong phiên bản được hỗ trợ.
- [AWS DynamoDB Streams](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Streams.html) — stream view types, sequence/shards và retention.
- [Elasticsearch Reindex API](https://www.elastic.co/guide/en/elasticsearch/reference/current/docs-reindex.html) — reindex, conflicts/tasks và giới hạn nguồn–đích.
- [Elasticsearch Aliases](https://www.elastic.co/guide/en/elasticsearch/reference/current/aliases.html) — cutover read/write routing.

Không xem một URL tài liệu là bằng chứng implementation đã có bảo đảm. Source connector version, cluster topology, transactions, oplog/stream retention, serializer và SDK dependency **phải được kiểm thử trong môi trường phù hợp**.

## 30. Kết luận: “snapshot + CDC” là một giao thức khôi phục, không phải hai lệnh gọi

Muốn đồng bộ dữ liệu ban đầu rồi tiếp nối thay đổi **mà không bỏ sót**, phải xử lý đồng thời ba điều:

~~~text
1. COVERAGE:
   Source changes được capture từ W0 hợp lệ
   trước khi bắt đầu scan hoặc nối trực tiếp
   bằng consistent snapshot–CDC handoff.

2. ORDERING / CORRECTNESS:
   Snapshot và CDC cùng dùng stable IDs,
   source revisions, version guard, tombstone.
   Bản cũ không thắng bản mới; delta không mất gap.

3. RECOVERY / CUTOVER:
   Event bền vững trước checkpoint,
   crash có thể replay duplicate an toàn,
   scan/catch-up/verify đều hoàn tất tới Wcut,
   live projection vẫn tiếp tục sau đổi read routing.
~~~

MongoDB Change Streams, outbox/Debezium, Redis Streams, Cassandra CDC, Neo4j CDC hay DynamoDB Streams đều là **những cơ chế khác nhau** để thu nhận thay đổi; không cơ chế nào tự biến một full scan bất đồng bộ thành snapshot nguyên tử trên mọi kho. Trong ứng dụng Java, thiết kế đáng tin cậy bắt đầu từ **source authority, stable identity và source position**, rồi dùng **durable capture, versioned apply, checkpoints, reconciliation và runbook** để có thể khôi phục sau lỗi.

**Dấu hiệu sẵn sàng cutover không phải “đã quét hết” mà là “đã chứng minh bao phủ dữ liệu và thay đổi tới một mốc nguồn xác định, không còn lỗi chặn, và tiếp tục nhận thay đổi mới”.** Đó là khác biệt giữa một script import chạy được và một hệ thống đồng bộ có thể vận hành lâu dài.
