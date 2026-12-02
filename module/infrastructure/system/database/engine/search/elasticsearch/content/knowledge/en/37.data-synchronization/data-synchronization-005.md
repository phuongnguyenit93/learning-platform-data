# Thứ tự sự kiện, external version và cập nhật đến muộn

Trong hệ thống đồng bộ dữ liệu, thứ tự một sự kiện đến Elasticsearch không nhất thiết là thứ tự sự kiện được tạo hoặc commit ở hệ thống nguồn. Consumer có thể xử lý song song, mạng có thể retry, một batch cũ có thể được phát lại sau khi batch mới đã hoàn tất. Nếu chỉ dùng cách ghi document thông thường, một sự kiện cũ đến sau có thể ghi đè trạng thái mới hơn.

Elasticsearch hỗ trợ external versioning để dùng phiên bản do hệ thống nguồn quản lý làm điều kiện ghi. Khi mỗi document có một số phiên bản tăng đơn điệu theo từng entity, Elasticsearch chỉ chấp nhận thao tác có phiên bản mới hơn. Cơ chế này phù hợp với đồng bộ các bản chụp trạng thái đầy đủ (full-state snapshot), kể cả khi sự kiện đến trễ hoặc không đúng thứ tự.

Tuy nhiên, external versioning không tự sắp xếp lại mọi loại event. Nếu message chỉ chứa một delta như “trừ tồn kho 2 đơn vị”, bỏ qua một event cũ có thể làm mất một phần thay đổi nghiệp vụ. Bài này giải thích cách chọn version, phân biệt event time với source version, xử lý duplicate/late event, quản lý delete tombstone và chọn cơ chế concurrency phù hợp.

## 1. Vì sao sự kiện đến không đúng thứ tự?

Một luồng đồng bộ thường đi qua nhiều thành phần:

~~~mermaid
flowchart LR
    DB["Database nguồn"] --> CDC["CDC / Outbox"]
    CDC --> Q["Message broker"]
    Q --> C1["Consumer A"]
    Q --> C2["Consumer B"]
    C1 --> ES["Elasticsearch"]
    C2 --> ES
    C2 -. "retry / batch cũ" .-> ES
~~~

Ví dụ một sản phẩm có ba trạng thái liên tiếp:

| Phiên bản nguồn | Giá | Thời điểm phát sinh |
|---:|---:|---|
| 41 | 100 | 10:00:00 |
| 42 | 120 | 10:00:02 |
| 43 | 135 | 10:00:03 |

Consumer có thể nhận phiên bản 41, 42, 43 theo đúng thứ tự. Nhưng khi retry hoặc xử lý song song, Elasticsearch có thể nhận:

~~~text
version 41  ---------------------> đến sau
version 42       -----------> đến trước
version 43            -----> đến trước nhất
~~~

Nếu ghi không có điều kiện version, thao tác phiên bản 41 đến cuối cùng có thể thay giá 135 thành 100. Đây là lỗi stale write: một trạng thái cũ ghi đè trạng thái mới.

Các nguyên nhân thường gặp:

- Consumer chạy nhiều thread hoặc nhiều instance.
- Message broker phân phối lại message sau timeout hoặc consumer restart.
- Retry của một batch cũ chạy song song với batch mới.
- Snapshot ban đầu và CDC chạy đồng thời.
- Job backfill hoặc replay phát lại dữ liệu lịch sử.
- Mạng hoặc node Elasticsearch chậm làm response đến client không theo thứ tự gửi.

**Thứ tự nhận message không phải nguồn chân lý về thứ tự nghiệp vụ.** Hệ thống phải mang theo một version đáng tin cậy từ nguồn hoặc duy trì thứ tự xử lý theo entity.

## 2. Phân biệt event time, source version và ingestion time

Ba loại thời gian/thứ tự thường xuất hiện trong event:

| Thuộc tính | Ý nghĩa | Dùng để quyết định trạng thái mới nhất? |
|---|---|---|
| `event_time` / `occurred_at` | Thời điểm sự kiện nghiệp vụ xảy ra | Chỉ khi miền nghiệp vụ bảo đảm timestamp có thứ tự và độ phân giải phù hợp |
| `source_version` / `revision` | Phiên bản tăng theo từng thay đổi của entity ở hệ thống nguồn | **Nên dùng** để kiểm soát stale write |
| `ingested_at` | Thời điểm consumer nhận hoặc ghi event vào Elasticsearch | Không; event cũ có thể được ingest sau event hiện tại |

Không nên dùng thời điểm consumer nhận message làm version. Một event cũ được retry lúc 10:10 sẽ có `ingested_at` mới hơn event hiện tại dù nội dung cũ hơn.

Cũng không nên mặc định dùng timestamp nghiệp vụ làm version. Hai thay đổi có thể xảy ra trong cùng một millisecond, đồng hồ giữa các service có thể lệch, timestamp có thể bị nhập lại hoặc chỉnh sửa. Nếu dùng timestamp, cần bảo đảm nó thực sự tăng đơn điệu và duy nhất theo từng entity; điều này thường khó hơn dùng revision do database quản lý.

### Chọn một source version tăng đơn điệu

Các nguồn version phù hợp:

- Cột `row_version` hoặc `revision` được tăng trong cùng transaction mỗi khi entity thay đổi.
- Sequence/commit position của hệ thống CDC, nếu được chuyển thành một số có thứ tự rõ ràng cho từng entity.
- Aggregate version do event store quản lý.
- Sequence riêng theo khóa entity trong pipeline đồng bộ.

Ví dụ bảng nguồn:

~~~sql
CREATE TABLE products (
    id           BIGINT PRIMARY KEY,
    name         VARCHAR(200) NOT NULL,
    price        DECIMAL(12, 2) NOT NULL,
    row_version  BIGINT NOT NULL DEFAULT 1,
    updated_at   TIMESTAMP NOT NULL
);
~~~

Khi cập nhật sản phẩm, transaction tăng `row_version` cùng lúc với dữ liệu:

~~~sql
UPDATE products
SET price = 135.00,
    row_version = row_version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = 42;
~~~

Event được tạo từ transaction đó phải mang cùng `row_version`. Consumer không tự tăng version khi nhận message; version phải được xác định ở nơi có thẩm quyền về trạng thái nguồn.

Nếu có nhiều database hoặc nhiều hệ thống cùng ghi một entity, cần một quy tắc phân xử duy nhất. Hai số revision độc lập từ hai nguồn không thể so sánh trực tiếp. Hãy chọn một writer có thẩm quyền, cấp version tập trung, hoặc thiết kế epoch và quy tắc merge rõ ràng. Không ghép tùy tiện timestamp và source ID rồi giả định đó là thứ tự toàn cục.

## 3. Internal versioning và external versioning

Elasticsearch mặc định dùng internal versioning. Document bắt đầu từ version 1 và version nội bộ tăng sau mỗi lần ghi thành công hoặc xóa. Đây là cơ chế quản lý phiên bản của Elasticsearch, không phải phiên bản nghiệp vụ từ database.

Với external versioning, client gửi một số version do hệ thống nguồn quản lý:

~~~http
PUT /products/_doc/42?version=43&version_type=external
{
  "id": 42,
  "name": "City Bicycle",
  "price": 135.00,
  "source_version": 43,
  "updated_at": "2026-11-29T03:00:03Z"
}
~~~

Elasticsearch chỉ chấp nhận thao tác nếu version được gửi **lớn hơn** version hiện lưu cho document. Nếu version mới nhỏ hơn hoặc bằng version đang lưu, thao tác bị từ chối bằng HTTP `409` version conflict.

Ví dụ document hiện có version 43:

| Event nhận được | Version đang lưu | Kết quả với `external` |
|---:|---:|---|
| 44 | 43 | Chấp nhận |
| 43 | 43 | Từ chối, trùng version |
| 42 | 43 | Từ chối, sự kiện cũ |
| 50 | 43 | Chấp nhận |

Nhờ vậy, nếu event 44 được ghi trước rồi event 42 đến muộn, event 42 không thể ghi đè document.

### Luôn gửi version trong mỗi thao tác liên quan

Khi dùng external versioning, mọi request index/delete thuộc luồng đồng bộ phải gửi đúng `version` và `version_type`. Nếu một nhánh code quên tham số và ghi theo internal versioning, một event cũ vẫn có thể ghi đè trạng thái mới.

`version` phải là số nguyên dạng signed 64-bit, không âm và nằm trong giới hạn Elasticsearch cho phép. Một cột `BIGINT` tăng đơn điệu từ nguồn thường phù hợp.

### Internal versioning không bảo vệ thứ tự nguồn

Giả sử document đang có internal version 7. Event nguồn revision 43 đến trước và được ghi thành internal version 8. Sau đó event revision 42 đến muộn vẫn được Elasticsearch chấp nhận và trở thành internal version 9 nếu không có điều kiện khác. Internal version chỉ biết thao tác nào vừa được Elasticsearch nhận; nó không biết revision 42 cũ hơn revision 43.

Vì vậy, internal versioning phù hợp cho vòng đời document do Elasticsearch quản lý, còn external versioning phù hợp khi nguồn dữ liệu bên ngoài quyết định trạng thái mới nhất.

## 4. external và external_gte khác nhau thế nào?

Elasticsearch hỗ trợ hai chế độ external thường được nhắc đến:

| Chế độ | Điều kiện chấp nhận | Hành vi khi version bằng nhau |
|---|---|---|
| `external` | Incoming version phải lớn hơn version hiện tại | Từ chối bằng 409 |
| `external_gte` | Incoming version lớn hơn hoặc bằng version hiện tại | Chấp nhận và ghi lại document |

Mặc định nên chọn `external` vì nó làm rõ rằng một revision chỉ được áp dụng một lần. Message trùng version được xem là duplicate hoặc stale và không thể ghi lại nội dung khác.

`external_gte` có ích trong một số pipeline replay cần cho phép cùng revision được ghi lại. Tuy nhiên, nếu hai payload khác nhau dùng cùng version, payload đến sau có thể ghi đè payload trước. Điều này làm mất dữ liệu hoặc khiến kết quả phụ thuộc thứ tự giao hàng.

Chỉ dùng `external_gte` khi hệ thống bảo đảm mọi payload có cùng version là tương đương hoặc được tạo ra theo cách deterministic. Không dùng nó để “chữa” lỗi 409 mà chưa hiểu vì sao version trùng.

Ví dụ:

~~~http
PUT /products/_doc/42?version=43&version_type=external_gte
{
  "id": 42,
  "name": "City Bicycle",
  "price": 135.00,
  "source_version": 43
}
~~~

Nếu một event khác cũng mang version 43 nhưng giá 120, `external_gte` có thể cho phép payload thứ hai ghi lại document. Với `external`, thao tác thứ hai bị từ chối vì version không lớn hơn.

## 5. Cập nhật đến muộn bằng full-state snapshot

External versioning hoạt động tốt nhất khi mỗi event chứa trạng thái đầy đủ của entity tại revision tương ứng.

Ví dụ event version 43 chứa toàn bộ trạng thái sản phẩm:

~~~json
{
  "event_id": "evt-43",
  "entity_id": "42",
  "source_version": 43,
  "event_time": "2026-11-29T03:00:03Z",
  "operation": "UPSERT",
  "data": {
    "name": "City Bicycle",
    "price": 135.00,
    "status": "ACTIVE"
  }
}
~~~

Consumer gửi `data` tới Index API với `version=43&version_type=external`. Nếu event version 42 đến sau, Elasticsearch từ chối vì version 42 nhỏ hơn 43.

### Minh họa thứ tự bất kỳ, trạng thái cuối vẫn đúng

~~~mermaid
sequenceDiagram
    participant DB as Source DB
    participant Q as Event Queue
    participant C as Consumer
    participant ES as Elasticsearch
    DB->>Q: Snapshot v41
    DB->>Q: Snapshot v42
    DB->>Q: Snapshot v43
    Q->>C: Deliver v43 first
    C->>ES: Index v43 external
    ES-->>C: Accepted
    Q->>C: Deliver v41 late
    C->>ES: Index v41 external
    ES-->>C: 409 stale version
    Q->>C: Deliver v42 late
    C->>ES: Index v42 external
    ES-->>C: 409 stale version
~~~

Kết quả cuối cùng vẫn là version 43. Consumer không cần giữ tất cả message trong bộ nhớ để sắp xếp lại nếu event chứa full-state snapshot và version có thứ tự đáng tin cậy.

### Ví dụ Bulk API

Bulk request cho phép gửi version ngay trên action metadata:

~~~http
POST /_bulk
{ "index": { "_index": "products", "_id": "42", "version": 43, "version_type": "external" } }
{ "id": 42, "name": "City Bicycle", "price": 135.00, "source_version": 43 }
{ "index": { "_index": "products", "_id": "77", "version": 12, "version_type": "external" } }
{ "id": 77, "name": "Road Helmet", "price": 65.00, "source_version": 12 }
~~~

Bulk API có thể trả HTTP 200 trong khi một số item thất bại. Consumer phải kiểm tra `errors` và kết quả của từng item, đặc biệt là status 409. Không xem toàn bộ batch thành công chỉ vì HTTP status là 200.

## 6. Delta event không giống full-state snapshot

Không phải event nào cũng chứa toàn bộ trạng thái. Một số event chỉ mô tả thay đổi:

~~~json
{
  "event_id": "evt-stock-102",
  "entity_id": "42",
  "source_version": 102,
  "operation": "DECREMENT_STOCK",
  "quantity": 2
}
~~~

Giả sử version 102 đến trước version 101:

- Version 102 trừ tồn kho 2 đơn vị.
- Version 101 trừ tồn kho 5 đơn vị.
- Nếu external version chấp nhận 102 và từ chối 101, tác động của version 101 bị mất.

External versioning chỉ biết 102 mới hơn 101; nó không thể tự cộng gộp hai delta. Cần chọn một trong các chiến lược:

1. **Materialize full state ở nguồn:** consumer đọc trạng thái hiện tại từ database và ghi một snapshot mang row version mới nhất.
2. **Giữ thứ tự theo entity:** partition message theo entity ID và xử lý tuần tự trong từng partition/key.
3. **Phát hiện sequence gap:** chỉ áp dụng delta khi nhận đủ sequence tiếp theo; giữ message sau trong buffer hoặc yêu cầu replay phần thiếu.
4. **Dùng phép biến đổi giao hoán/idempotent:** thiết kế phép cập nhật sao cho thứ tự và duplicate không làm thay đổi kết quả ngoài ý muốn.
5. **Dùng event-sourced projector:** áp dụng các event theo thứ tự vào state store, sau đó ghi snapshot mới vào Elasticsearch.

Không được bỏ qua event cũ chỉ vì nó có version nhỏ hơn nếu event đó chứa một phần thay đổi chưa có trong snapshot mới hơn.

### Bảng quyết định

| Loại event | Có thể bỏ qua event version cũ? | Chiến lược phù hợp |
|---|---|---|
| Full-state snapshot | Có, nếu version phản ánh đúng thứ tự trạng thái | External versioning |
| Delta cộng/trừ số lượng | Không nếu delta chưa được áp dụng | Ordered processing hoặc materialize state |
| Event append vào lịch sử | Thường không; mỗi event là một bản ghi riêng | Event ID duy nhất và append-only |
| Lệnh nghiệp vụ không idempotent | Không thể bỏ qua hoặc retry tùy tiện | Idempotency key và state machine |
| Event xóa entity | Cần giữ thứ tự với các upsert trước/sau | External version và tombstone |

## 7. Phân biệt external versioning với optimistic concurrency control

Elasticsearch có thêm optimistic concurrency control (OCC) bằng `_seq_no` và `_primary_term`. Đây là cơ chế bảo vệ cập nhật đồng thời dựa trên trạng thái hiện tại của document trong Elasticsearch.

Khi đọc document, response trả về `_seq_no` và `_primary_term`:

~~~http
GET /products/_doc/42
~~~

Ví dụ response:

~~~json
{
  "_index": "products",
  "_id": "42",
  "_seq_no": 362,
  "_primary_term": 2,
  "found": true,
  "_source": {
    "id": 42,
    "name": "City Bicycle",
    "price": 135.00
  }
}
~~~

Client có thể ghi lại chỉ khi document vẫn ở đúng sequence number và primary term đã đọc:

~~~http
PUT /products/_doc/42?if_seq_no=362&if_primary_term=2
{
  "id": 42,
  "name": "City Bicycle",
  "price": 140.00
}
~~~

Nếu một writer khác đã cập nhật document, thao tác sẽ nhận 409 conflict. Ứng dụng cần đọc lại trạng thái, áp dụng thay đổi trên phiên bản mới và thử lại theo logic nghiệp vụ.

| Tiêu chí | External versioning | OCC (`if_seq_no`, `if_primary_term`) |
|---|---|---|
| Nguồn thứ tự | Hệ thống nguồn hoặc event store | Primary shard của Elasticsearch |
| Mục tiêu | Chặn event cũ ghi đè event mới | Chặn writer ghi dựa trên snapshot đã lỗi thời |
| Giá trị gửi | `version`, `version_type` | `_seq_no`, `_primary_term` |
| Phù hợp | CDC, đồng bộ database, replay event | Read-modify-write, cập nhật đồng thời từ nhiều client |
| Conflict | Incoming source version không đủ mới | Document đã thay đổi kể từ lần đọc |
| Có thay thế nhau không? | Không | Không |

`_seq_no` tăng theo thứ tự operation trên shard và `_primary_term` xác định term của primary. Đây không phải version nghiệp vụ toàn cục và không nên dùng làm source version cho CDC. Sequence number của các shard khác nhau không thể so sánh như một thứ tự chung.

Nếu index được tạo với `index.disable_sequence_numbers`, OCC bằng `if_seq_no` và `if_primary_term` không khả dụng. Kiểm tra setting này trước khi thiết kế luồng dựa vào OCC.

## 8. Xử lý duplicate và HTTP 409

Trong hệ thống giao hàng at-least-once, một event có thể được gửi nhiều lần. Với `external`, lần đầu version 43 được ghi thành công; lần giao lại version 43 sẽ nhận 409 vì version không lớn hơn version đang lưu.

Đây có thể là duplicate hợp lệ, nhưng không nên bỏ qua mọi lỗi 409. Hãy kiểm tra error type/reason và phân biệt:

- External version conflict: event cũ hoặc duplicate.
- OCC conflict: document đã thay đổi sau lần đọc.
- Create conflict: document ID đã tồn tại.
- Conflict do script hoặc logic nghiệp vụ.

Quy tắc xử lý cho consumer:

| Kết quả | Xử lý |
|---|---|
| 2xx | Đánh dấu event đã được áp dụng |
| 409 do external version thấp/bằng | Đánh dấu stale/duplicate theo policy; ghi metric |
| 409 do OCC | Đọc lại và xử lý lại theo logic nghiệp vụ |
| 400 mapping/parse | Đưa vào dead-letter hoặc sửa schema; không retry vô hạn |
| 401/403 | Sửa quyền hoặc credential |
| 429/5xx/timeout | Retry có backoff và giới hạn |
| Timeout không rõ kết quả | Kiểm tra trạng thái/version trước khi retry nếu thao tác không idempotent |

Nên lưu `event_id` trong log hoặc audit metadata để truy vết. External version chống ghi đè trạng thái, nhưng không thay thế toàn bộ cơ chế deduplication của message broker hoặc nghiệp vụ.

## 9. Xử lý delete và tombstone

Delete là trường hợp đặc biệt. Sau khi document bị xóa, hệ thống vẫn cần nhớ một thời gian ngắn version của thao tác xóa để từ chối các update cũ đến muộn.

Có thể xóa bằng external version:

~~~http
DELETE /products/_doc/42?version=44&version_type=external
~~~

Nếu một upsert version 43 đến trong khoảng Elasticsearch còn giữ version của delete, thao tác cũ sẽ bị từ chối. Tuy nhiên, version của document đã xóa chỉ được giữ trong khoảng thời gian cấu hình `index.gc_deletes`, mặc định là 60 giây.

Điều này có nghĩa hard delete không phải tombstone vĩnh viễn. Nếu một event cũ được replay sau thời gian đó, Elasticsearch có thể không còn thông tin version của document đã xóa và một thao tác index cũ có thể tạo lại document.

### Dùng tombstone document khi cần bảo vệ lâu dài

Một cách phổ biến là giữ lại một document tombstone với source version và cờ xóa:

~~~http
PUT /products/_doc/42?version=44&version_type=external
{
  "id": 42,
  "source_version": 44,
  "is_deleted": true,
  "deleted_at": "2026-11-29T03:00:04Z"
}
~~~

Các truy vấn sản phẩm đang hoạt động phải lọc `is_deleted = false` hoặc loại bỏ document có cờ xóa. Khi một upsert hợp lệ version 45 đến, nó có thể ghi trạng thái mới và đặt `is_deleted = false`.

Tombstone vẫn mang external version 44 nên event version 43 bị từ chối, kể cả khi replay sau nhiều giờ hoặc nhiều ngày. Chỉ xóa vật lý tombstone khi đã qua thời hạn replay tối đa, retention của CDC, khả năng khôi phục queue và các quy trình backfill liên quan.

### Chọn hard delete hay tombstone

| Điều kiện | Hướng xử lý |
|---|---|
| Không có event cũ sau một cửa sổ ngắn đã được kiểm soát | Hard delete với external version có thể đủ |
| Có retry/replay kéo dài hơn `index.gc_deletes` | Giữ tombstone lâu dài |
| Cần audit lịch sử xóa | Giữ tombstone hoặc delete ledger riêng |
| Có khả năng restore CDC từ backup cũ | Giữ version/tombstone đến khi replay horizon đã qua |
| Entity có thể được tạo lại hợp lệ | Cho phép upsert version mới hơn tombstone |

Không tăng `index.gc_deletes` vô hạn để thay cho thiết kế tombstone. Setting này kiểm soát thời gian giữ version của delete, không phải kho lưu lịch sử xóa bền vững.

## 10. Kết hợp snapshot ban đầu với CDC

Một quy trình đồng bộ database sang Elasticsearch thường cần tải snapshot ban đầu rồi tiếp tục theo CDC. Nếu không xác định watermark của snapshot, có thể bỏ sót hoặc áp dụng trùng các thay đổi xảy ra trong lúc export.

Một quy trình có thể kiểm chứng:

1. Mở consistent snapshot ở database và ghi lại CDC position/LSN tương ứng.
2. Export các row từ snapshot, mỗi row kèm `row_version` tại thời điểm snapshot.
3. Bulk index các row vào Elasticsearch bằng external version.
4. Bắt đầu tiêu thụ CDC từ vị trí ngay sau watermark đã ghi.
5. Ghi mỗi change bằng source version của entity.
6. Nếu CDC cũ đến sau snapshot hoặc một event mới đã được ghi, external version loại bỏ thao tác stale.
7. Theo dõi lag, conflict, số row đã đồng bộ và chạy reconciliation.

~~~mermaid
flowchart TD
    A["Mở consistent DB snapshot"] --> B["Ghi CDC watermark"]
    B --> C["Export snapshot rows + row_version"]
    C --> D["Bulk index bằng external version"]
    B --> E["Consume CDC sau watermark"]
    E --> F["Index/Delete với source version"]
    D --> G["Elasticsearch index"]
    F --> G
    G --> H["Reconciliation và kiểm tra lag"]
~~~

Watermark phải gắn với snapshot nhất quán. Nếu export snapshot tại thời điểm T nhưng bắt đầu CDC từ vị trí không liên quan, có thể mất update giữa hai giai đoạn. External version giúp xử lý thứ tự ghi, nhưng không tự sửa một khoảng CDC bị bỏ sót.

Nếu có thể, dùng transactional outbox: ghi thay đổi nghiệp vụ và outbox event trong cùng database transaction. Một publisher đọc outbox và gửi tới broker; consumer index vào Elasticsearch. Cách này tránh dual-write trực tiếp giữa database và message broker, nơi database commit thành công nhưng publish thất bại hoặc ngược lại.

## 11. Data stream có phù hợp với cập nhật cùng ID không?

Data stream được thiết kế chủ yếu cho dữ liệu append-only như log, metric và event. Các thao tác trực tiếp ghi vào data stream chỉ hỗ trợ tạo document mới (`create`); không thể dùng `PUT /<data-stream>/_doc/<id>` để ghi đè document đã tồn tại hoặc gửi delete trực tiếp vào stream.

Nếu thường xuyên gửi nhiều snapshot cùng `_id` và mong muốn last-write-wins bằng external version, hãy cân nhắc index thông thường hoặc index alias có write index. Data stream vẫn phù hợp khi mỗi event là một bản ghi độc lập, có event ID duy nhất và không cần sửa bản ghi cũ.

Có thể update/delete document của data stream thông qua backing index hoặc update-by-query/delete-by-query, nhưng đó là thao tác quản trị khác với mô hình ghi event append-only thông thường. Cần lưu ý rollover có thể làm backing index thay đổi; không tự suy ra backing index từ tên hoặc ngày của event.

## 12. Refresh và tính nhìn thấy của document

Version check của Elasticsearch là real-time và không phụ thuộc cơ chế near-real-time search. Một thao tác ghi có thể được kiểm tra version ngay lập tức, nhưng document mới chưa chắc đã xuất hiện ngay trong kết quả Search API vì search cần refresh.

Điều này dẫn đến hai khái niệm khác nhau:

- **Write/version state:** thao tác được primary chấp nhận và version đã cập nhật.
- **Search visibility:** document đã được refresh và có thể tìm thấy qua search.

Không dùng việc search chưa thấy document ngay lập tức làm lý do gửi lại một event cũ. Điều đó có thể tạo retry không cần thiết. Nếu nghiệp vụ cần đọc ngay sau ghi, dùng GET theo ID hoặc lựa chọn refresh policy phù hợp; không bật `refresh=true` cho mọi event vì có thể làm giảm hiệu năng indexing.

## 13. Thiết kế consumer có khả năng chịu lỗi

Một consumer tốt cần kiểm soát cả thứ tự, retry và trạng thái xử lý:

~~~mermaid
flowchart TD
    A["Nhận event"] --> B{"Validate entity ID và source version"}
    B -->|"Không hợp lệ"| DLQ["Dead-letter / cảnh báo"]
    B -->|"Hợp lệ"| C{"Event là full snapshot?"}
    C -->|"Có"| D["Index bằng external version"]
    C -->|"Không, delta"| E["Ordered projector / materialize state"]
    E --> D
    D --> F{"Kết quả"}
    F -->|"2xx"| ACK["Commit offset / ACK"]
    F -->|"409 stale"| STALE["Ghi nhận duplicate hoặc stale"]
    STALE --> ACK
    F -->|"429 / 5xx / timeout"| RETRY["Backoff có giới hạn"]
    RETRY --> A
    F -->|"400 / lỗi vĩnh viễn"| DLQ
~~~

Các nguyên tắc triển khai:

- Validate version trước khi gọi Elasticsearch; từ chối version âm, thiếu hoặc sai định dạng.
- Dùng khóa document ổn định theo entity ID.
- Partition message theo entity ID nếu cần giữ thứ tự delta trong broker.
- Giới hạn số request đồng thời và kích thước Bulk request.
- Retry lỗi tạm thời với exponential backoff và jitter.
- Không retry vô hạn lỗi mapping, authorization hoặc payload không hợp lệ.
- Phân loại 409 để biết đó là stale event, duplicate hay OCC conflict.
- Chỉ ACK/commit offset sau khi thao tác được xác nhận thành công hoặc được xử lý theo policy stale/duplicate.
- Nếu consumer bị timeout nhưng request có thể đã được Elasticsearch áp dụng, dùng external version để gửi lại an toàn.
- Lưu event ID, source version, entity ID và correlation ID trong log/trace.

Nếu consumer commit offset trước khi ghi Elasticsearch rồi crash, event có thể bị mất khỏi quá trình xử lý. Nếu ghi Elasticsearch trước rồi crash trước khi commit offset, event có thể được giao lại. External versioning giúp trường hợp giao lại trở nên an toàn với full-state snapshot vì version trùng sẽ bị từ chối.

## 14. Giám sát và reconciliation

Không chỉ đo số message đã consume. Cần biết trạng thái trong Elasticsearch có khớp nguồn hay không.

Các metric hữu ích:

| Metric | Mục đích |
|---|---|
| CDC/broker lag | Thời gian hoặc số offset chưa xử lý |
| Applied events | Số event được ghi thành công |
| External version conflicts | Số event stale/duplicate bị từ chối |
| Conflict ratio | Phát hiện consumer xử lý trễ hoặc duplicate tăng bất thường |
| Dead-letter count | Số event không thể tự xử lý |
| Retry count và retry age | Theo dõi backlog và lỗi kéo dài |
| Source-vs-ES version gap | Đo độ trễ trạng thái theo entity |
| Tombstone count/age | Đảm bảo delete state còn được giữ đủ lâu |
| Reconciliation mismatch | Số entity hoặc field khác nhau giữa nguồn và Elasticsearch |

Có thể kiểm tra một document và version đang lưu:

~~~http
GET /products/_doc/42
~~~

Nếu lưu thêm `source_version` trong `_source`, reconciliation job có thể so sánh với row version từ database. Version nội bộ Elasticsearch trong response và field `source_version` trong source có mục đích khác nhau; hãy dùng đúng field khi đối chiếu với hệ thống nguồn.

Reconciliation nên chạy theo batch hoặc theo phân vùng khóa, có giới hạn tải và ghi nhận mismatch. Nếu phát hiện Elasticsearch cũ hơn nguồn, phát lại snapshot mới nhất với external version. Nếu Elasticsearch có version cao hơn nguồn, kiểm tra nguồn version bị reset, event từ nguồn khác hoặc dữ liệu đã bị ghi nhầm; không tự động ghi đè xuống version thấp hơn.

## 15. Các tình huống cần xử lý cẩn thận

| Tình huống | Rủi ro | Hướng xử lý |
|---|---|---|
| Event cũ đến sau event mới | Stale write | External versioning |
| Duplicate cùng version | 409 hoặc ghi lại nếu dùng external_gte | Ưu tiên external; phân loại conflict |
| Hai payload khác nhau cùng version | Kết quả không xác định nếu cho phép bằng version | Đảm bảo version duy nhất theo entity |
| Timestamp trùng hoặc lệch đồng hồ | Chọn nhầm trạng thái mới nhất | Dùng source revision/sequence |
| Delta event đến sai thứ tự | Mất một phần thay đổi khi bỏ event cũ | Ordered processing hoặc projector |
| Delete rồi event cũ replay muộn | Document bị tạo lại sau khi delete tombstone hết hạn | Tombstone bền vững hoặc delete ledger |
| Source version bị reset | Event cũ bị từ chối mãi hoặc event mới bị hiểu là cũ | Thêm epoch/migration strategy |
| Nhiều nguồn ghi cùng entity | Không có thứ tự chung | Chọn authority hoặc merge rule |
| Snapshot và CDC chồng lấn | Ghi đè hoặc bỏ sót update | Consistent snapshot + CDC watermark |
| Data stream nhận nhiều lần cùng ID | Không thể overwrite trực tiếp qua stream | Index alias cho mutable state hoặc event ID riêng |

### Version reset khi migrate nguồn

Nếu chuyển database và cột revision bắt đầu lại từ 1, document Elasticsearch có thể đang có version 900. Mọi event mới từ database mới sẽ bị từ chối vì version thấp hơn.

Cần có kế hoạch chuyển đổi: tạo index mới, sử dụng version epoch/generation mới được ánh xạ thành một số tăng đơn điệu, hoặc xây dựng một version authority tập trung. Không xóa version trong Elasticsearch để “bắt đầu lại” nếu chưa có snapshot/replay plan, vì event cũ có thể lại được chấp nhận.

### Một entity có nhiều writer

Nếu hai hệ thống đều có thể sửa một sản phẩm, version 10 của hệ thống A không nhất thiết mới hơn version 9 của hệ thống B. Cần xác định quyền sở hữu field hoặc entity, ví dụ hệ thống A sở hữu giá, hệ thống B sở hữu mô tả. Có thể tách document/index theo nguồn hoặc dùng projector hợp nhất field theo quy tắc nghiệp vụ. Một con số version duy nhất chỉ có ý nghĩa khi mọi writer cùng tuân theo một thứ tự.

## 16. Checklist triển khai

- [ ] Xác định nguồn có thẩm quyền và khóa định danh entity.
- [ ] Có `source_version` tăng đơn điệu mỗi khi entity thay đổi.
- [ ] Không dùng ingestion timestamp làm version.
- [ ] Đảm bảo version là số nguyên trong giới hạn signed 64-bit.
- [ ] Dùng `version_type=external` cho full-state index operations.
- [ ] Gửi version và version_type trong mọi nhánh index/delete của pipeline.
- [ ] Dùng `external_gte` chỉ khi payload cùng version luôn deterministic.
- [ ] Phân biệt full-state snapshot với delta event.
- [ ] Giữ thứ tự theo entity hoặc materialize state nếu event là delta.
- [ ] Dùng `_seq_no` và `_primary_term` cho OCC, không dùng chúng làm source revision.
- [ ] Xử lý HTTP 409 theo nguyên nhân, không retry mù quáng.
- [ ] Dùng Bulk API và kiểm tra kết quả từng item.
- [ ] Có chính sách tombstone cho delete và replay horizon.
- [ ] Không dựa vào `index.gc_deletes` mặc định 60 giây cho replay dài hạn.
- [ ] Xác định data stream hay index alias phù hợp với mutable state.
- [ ] Đồng bộ snapshot ban đầu với CDC bằng watermark nhất quán.
- [ ] Dùng transactional outbox hoặc CDC đáng tin cậy để tránh dual-write gap.
- [ ] Theo dõi CDC lag, stale conflicts, DLQ, retry và version gap.
- [ ] Có reconciliation job để so sánh nguồn và Elasticsearch.
- [ ] Kiểm thử duplicate, out-of-order, late delete, replay dài hạn và version reset.

## Tài liệu tham khảo

- [Elastic: Create or update a document — external versioning](https://www.elastic.co/docs/api/elasticsearch/v8/operation/operation-index)
- [Elastic: Optimistic concurrency control](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/optimistic-concurrency-control)
- [Elastic: Delete a document and version retention](https://www.elastic.co/docs/api/elasticsearch/operation/operation-delete)
- [Elastic: Index settings — index.gc_deletes](https://www.elastic.co/docs/reference/elasticsearch/index-settings/index-modules)
- [Elastic: Bulk API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-bulk)
- [Elastic: Data streams](https://www.elastic.co/docs/manage-data/data-store/data-streams)
- [Elastic: Use a data stream](https://www.elastic.co/docs/manage-data/data-store/data-streams/use-data-stream)
- [Elastic: Reindex documents](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-reindex)
- [Elastic: Update a document](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-update)

