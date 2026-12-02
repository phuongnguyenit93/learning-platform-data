# Backfill dữ liệu ban đầu song song với luồng cập nhật

Khi đưa Elasticsearch vào một hệ thống đã có dữ liệu, thường phải nạp hàng triệu document ban đầu trong khi ứng dụng vẫn tiếp tục tạo, sửa và xóa dữ liệu nguồn. Công việc nạp lịch sử này gọi là **backfill**. Luồng thay đổi phát sinh sau đó thường được chuyển qua Change Data Capture (CDC), transactional outbox hoặc một cơ chế đồng bộ tương đương.

Thách thức chính là giữ đúng trạng thái mới nhất của từng document trong lúc hai luồng cùng hoạt động. Nếu backfill ghi một bản chụp cũ sau khi CDC đã ghi bản cập nhật mới, dữ liệu mới có thể bị ghi đè. Nếu chỉ bắt đầu CDC sau khi backfill kết thúc, các thay đổi phát sinh trong thời gian nạp lịch sử có thể bị bỏ sót. Cần xác định một điểm nhất quán chung, duy trì thứ tự thay đổi theo từng thực thể, xử lý lặp an toàn và chỉ chuyển ứng dụng sang index mới khi đã kiểm chứng độ đầy đủ.

## 1. Kiến trúc backfill kết hợp luồng cập nhật

Một mô hình phổ biến có các thành phần:

- **Nguồn dữ liệu chuẩn:** database hoặc hệ thống nghiệp vụ đang sở hữu dữ liệu.
- **Snapshot/backfill reader:** đọc trạng thái dữ liệu tại một thời điểm nhất quán và chia thành các batch.
- **CDC/outbox reader:** thu thập insert, update và delete phát sinh sau điểm snapshot.
- **Durable checkpoint:** lưu vị trí đã đọc và trạng thái xử lý để có thể tiếp tục sau sự cố.
- **Elasticsearch bulk writer:** ghi document theo batch vào index đích.
- **Validation và cutover:** so sánh dữ liệu, chờ CDC bắt kịp rồi chuyển alias hoặc cấu hình đọc.

```mermaid
flowchart TD
    DB[(Database nguồn)] -->|consistent snapshot tại T0| BF[Backfill reader]
    DB -->|CDC bắt đầu từ log position T0| CDC[CDC capture]
    BF --> BQ[Backfill batches]
    CDC --> CQ[Durable CDC log / queue]
    BQ -->|bulk + source version| ES[(Elasticsearch index v2)]
    CQ -->|ordered events + source version| ES
    BQ --> CP[Checkpoint store]
    CQ --> CP
    ES --> V[Validation và lag check]
    CP --> V
    V -->|đủ dữ liệu, lag gần 0| CUT[Atomic alias cutover]
    CUT --> APP[Application đọc index mới]
```

Sơ đồ thể hiện hai luồng cùng hướng đến index đích. Để tránh backfill ghi đè cập nhật mới, phải có một trong hai cơ chế: giữ CDC trong durable queue rồi phát lại sau khi backfill xong, hoặc áp dụng source version/ordering guard để mọi lần ghi đều được so sánh theo phiên bản dữ liệu. Chỉ chạy hai writer song song mà không có cơ chế này là không an toàn.

## 2. Xác định điểm nhất quán T0

Trước khi đọc snapshot, cần xác định **watermark T0**: vị trí trong transaction log hoặc change stream mà tại đó snapshot nguồn có thể được xem là nhất quán. Tùy công nghệ, watermark có thể là database log sequence number (LSN), binlog file/position, SCN, offset hoặc checkpoint token.

Trình tự khái quát:

1. Khởi động CDC capture và ghi nhận vị trí log nhất quán T0 theo cơ chế snapshot của connector/database.
2. Tạo consistent snapshot phản ánh trạng thái nguồn tại cùng điểm T0.
3. Bắt đầu backfill từ snapshot đó.
4. Tiếp tục lưu bền vững mọi CDC event sau T0 trong khi backfill chạy.
5. Sau khi backfill hoàn tất, phát lại CDC từ T0 để đưa index đến trạng thái mới nhất; hoặc xử lý song song với backfill nếu có source version guard đáng tin cậy.

Không được tự suy ra T0 bằng cách đọc đồng hồ ứng dụng rồi lấy thời gian hiện tại làm ranh giới. Đồng hồ máy, transaction đang mở và độ trễ commit có thể khiến snapshot và CDC bị hở hoặc chồng lấn. Hãy dùng cơ chế consistent snapshot được connector/database hỗ trợ.

### Nếu nguồn không hỗ trợ snapshot gắn với log position

Có thể cần một phương án khác:

- Tạm dừng ghi trong khoảng thời gian ngắn để chụp snapshot và ghi nhận watermark.
- Dùng transactional outbox được ghi cùng transaction nghiệp vụ, sau đó backfill và replay outbox theo sequence.
- Dùng snapshot isolation/repeatable read cùng CDC protocol được tài liệu hóa cho database.
- Chấp nhận một lần đối soát/catch-up bổ sung, nhưng phải xác định rõ cách phát hiện mọi thay đổi bị bỏ lỡ.

Không nên coi một câu lệnh `SELECT` thông thường kéo dài nhiều giờ là snapshot nhất quán nếu database không bảo đảm isolation tương ứng.

## 3. Chuẩn bị index đích trước khi backfill

Tạo index đích với mapping, analyzer, shard/replica và lifecycle policy đã được xác định trước. Tránh để dynamic mapping suy luận kiểu từ những document đầu tiên vì batch đầu có thể không đại diện cho toàn bộ dữ liệu.

Ví dụ tạo index mới:

```http
PUT products-v2
{
  "settings": {
    "number_of_shards": 3,
    "number_of_replicas": 1,
    "refresh_interval": "30s"
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "product_id": { "type": "keyword" },
      "name": {
        "type": "text",
        "fields": {
          "keyword": { "type": "keyword" }
        }
      },
      "price": { "type": "scaled_float", "scaling_factor": 100 },
      "status": { "type": "keyword" },
      "source_version": { "type": "long" },
      "updated_at": { "type": "date" },
      "deleted": { "type": "boolean" }
    }
  }
}
```

Các giá trị shard, replica và refresh interval chỉ là ví dụ; chọn theo dung lượng, throughput, khả năng chịu lỗi và yêu cầu search visibility. `source_version` là số phiên bản do nguồn cấp, dùng để so sánh thứ tự thay đổi của cùng một document. Không lấy Elasticsearch `_seq_no` thay cho version nguồn vì `_seq_no` chỉ phản ánh thứ tự thao tác trong shard Elasticsearch.

Tạo alias ổn định cho ứng dụng, ví dụ `products-read` và `products-write`. Ban đầu có thể để alias hiện tại trỏ đến index cũ; chỉ chuyển alias sau validation. Nếu cần ghi trực tiếp vào index v2 trong giai đoạn backfill, writer phải dùng tên index đích hoặc write alias riêng đã cấu hình rõ.

## 4. Thiết kế khóa document và source version

Mỗi bản ghi nguồn cần ánh xạ đến một `_id` Elasticsearch ổn định. Ví dụ `product_id` từ database được dùng làm `_id`. Không tạo ID ngẫu nhiên mỗi lần backfill hoặc CDC phát lại, vì một thay đổi của cùng thực thể sẽ tạo nhiều document khác nhau.

Ngoài ID, cần một version có thể so sánh:

| Trường | Yêu cầu |
|---|---|
| Document ID | Ổn định và duy nhất cho thực thể trong index đích |
| Source version | Tăng đơn điệu theo mỗi thay đổi của cùng thực thể |
| Event ID | Duy nhất cho một sự kiện CDC/outbox để phát hiện duplicate và audit |
| Event operation | Phân biệt insert, update và delete |
| Source timestamp | Thời điểm thay đổi ở nguồn; hữu ích cho quan sát, không luôn đủ để quyết định thứ tự |
| CDC checkpoint | Vị trí đã xử lý trong log/partition; dùng để tiếp tục luồng |

Thứ tự event nên dựa trên revision/sequence có ngữ nghĩa rõ. Timestamp không phải khóa thứ tự đáng tin cậy nếu nhiều event có cùng độ chính xác thời gian, clock lệch hoặc event được phát lại. Với Kafka nhiều partition, offset của hai partition không so sánh được như một sequence toàn cục; cần bảo đảm event của cùng entity đi cùng partition và có version per-entity, hoặc dùng một cơ chế ordering khác.

Nếu nguồn không có revision per-row, có thể dùng log sequence có thể so sánh cho mọi thay đổi của cùng entity. Điều kiện là snapshot và CDC cùng dùng một hệ thứ tự, đồng thời version backfill phải đại diện chính xác cho trạng thái snapshot tại T0.

## 5. Hai cách chạy backfill song song với CDC

### Cách A: Buffer CDC rồi replay sau backfill

Đây là cách dễ hiểu khi có durable log đủ dung lượng:

1. Bắt đầu capture CDC tại T0 và ghi event vào queue/log bền vững.
2. Chạy backfill snapshot vào index v2.
3. Trong thời gian backfill, chưa áp dụng CDC vào cùng index; chỉ buffer và checkpoint capture an toàn.
4. Khi backfill hoàn tất, phát lại CDC theo thứ tự từ T0.
5. Khi consumer bắt kịp tail của log, tiếp tục xử lý event mới theo thời gian thực.

Ưu điểm là backfill không thể ghi đè một event CDC đã áp dụng trước đó vì CDC chỉ được replay sau. Nhược điểm là queue phải giữ được toàn bộ thay đổi trong thời gian backfill và replay; cần giám sát retention, dung lượng và tốc độ catch-up.

### Cách B: Áp dụng đồng thời với source version guard

Khi CDC backlog lớn hoặc cần giảm thời gian catch-up, có thể cho backfill và CDC ghi song song nếu mỗi thao tác mang source version và Elasticsearch chỉ chấp nhận phiên bản mới hơn phiên bản hiện tại.

Ví dụ bulk index action dùng external version:

```http
POST _bulk
{"index":{"_index":"products-v2","_id":"p-100","version":42,"version_type":"external_gte"}}
{"product_id":"p-100","name":"Keyboard","price":129.90,"source_version":42}
```

Nếu CDC update version 43 đến trước, thao tác backfill version 42 đến sau sẽ bị từ chối do version cũ. Nếu backfill đến trước, CDC version 43 sẽ ghi đè đúng trạng thái mới hơn. `external_gte` chấp nhận version bằng nhau, hữu ích khi replay cùng một phiên bản; nếu muốn từ chối cả version trùng, cân nhắc `external` và thiết kế retry phù hợp.

Chỉ dùng cách này khi version nguồn có thứ tự đơn điệu và chính xác theo từng document. Không dùng timestamp dạng milliseconds nếu hai thay đổi có thể xảy ra trong cùng một millisecond. Không dùng Kafka offset giữa các partition như một version toàn cục. Nếu không có version đủ tin cậy, dùng cách buffer/replay hoặc tuần tự hóa xử lý theo entity key.

## 6. Backfill theo batch và checkpoint

Không nên tải toàn bộ bảng vào bộ nhớ hoặc gửi một bulk request khổng lồ. Chia dữ liệu thành các batch có kích thước và concurrency được kiểm soát.

### Dùng keyset pagination

Với bảng lớn, keyset pagination thường ổn định hơn `OFFSET` sâu:

```sql
SELECT product_id, name, price, status, row_version, updated_at
FROM products
WHERE product_id > :last_seen_id
ORDER BY product_id
LIMIT :batch_size;
```

Sau khi batch được ghi thành công, lưu `last_seen_id` vào checkpoint store. Primary key cần có thứ tự ổn định và query cần chạy trên cùng snapshot đã chọn. Nếu khóa là composite, checkpoint phải lưu đầy đủ các thành phần sort key.

`OFFSET` lớn thường khiến database phải bỏ qua nhiều row trước khi trả trang tiếp theo; khi dữ liệu nguồn biến động, offset pagination còn có thể bỏ sót hoặc đọc lặp tùy isolation và cách sắp xếp. Với nguồn hỗ trợ snapshot cursor hoặc streaming cursor, có thể dùng cơ chế đó theo đúng hướng dẫn database.

### Cấu trúc checkpoint

Checkpoint backfill có thể lưu:

```json
{
  "job": "products-backfill-v2",
  "snapshot_id": "snapshot-at-T0",
  "snapshot_watermark": "source-position-1000",
  "last_key": "p-100000",
  "processed_count": 100000,
  "failed_count": 0,
  "updated_at": "2026-11-29T10:30:00Z"
}
```

Đây là ví dụ cấu trúc; checkpoint thực tế nên được lưu trong database/metadata store bền vững, không chỉ trong memory hoặc log. Chỉ tiến checkpoint sau khi mọi item trong batch đã được xác nhận thành công hoặc lỗi đã được ghi nhận vào durable retry/DLQ theo chính sách. Nếu checkpoint tiến trước khi ghi Elasticsearch xong, restart có thể làm mất document.

### Batch size và concurrency

Kích thước batch phụ thuộc document size, mapping, cluster capacity, network và bulk response. Bắt đầu bằng batch vừa phải, đo thời gian, heap, CPU, disk và rejection rồi tăng dần. Nhiều batch đồng thời có thể cải thiện throughput nhưng cũng làm tăng áp lực lên database và Elasticsearch.

Một chiến lược điều tiết:

- Giới hạn số batch đang chạy đồng thời.
- Đặt giới hạn byte/bulk request thay vì chỉ đếm document.
- Giảm concurrency khi nhận `429` hoặc queue/rejection tăng.
- Tăng dần khi cluster ổn định và CDC lag không tăng mất kiểm soát.
- Tách tải backfill khỏi luồng truy vấn người dùng nếu có thể, bằng node pool hoặc lịch chạy phù hợp.

## 7. Xử lý Bulk response và retry từng item

Bulk API có thể trả HTTP 200 nhưng một số item thất bại. Vì vậy, writer phải kiểm tra trường `errors` và từng phần tử trong `items`.

Ví dụ response rút gọn:

```json
{
  "errors": true,
  "items": [
    { "index": { "_id": "p-100", "status": 201 } },
    { "index": { "_id": "p-101", "status": 429, "error": { "type": "es_rejected_execution_exception" } } },
    { "index": { "_id": "p-102", "status": 400, "error": { "type": "mapper_parsing_exception" } } }
  ]
}
```

Phân loại xử lý:

| Loại lỗi | Hành động |
|---|---|
| `429` hoặc lỗi tạm thời | Retry item thất bại với exponential backoff, jitter và giới hạn số lần |
| `502`, `503`, `504` hoặc network timeout | Retry có kiểm soát; xác minh idempotency/version trước khi gửi lại |
| `400` mapping/parse error | Không retry nguyên trạng; đưa vào DLQ, sửa schema hoặc dữ liệu |
| `401` / `403` | Dừng retry; sửa credential/privilege |
| Version conflict | Đánh giá event có cũ hơn document hiện tại hay không; không coi mọi conflict là lỗi cần retry |

Chỉ checkpoint batch khi các item đã được xử lý theo chính sách. Nếu item lỗi đã được ghi vào DLQ, checkpoint có thể tiến nhưng phải lưu đủ event ID, document ID, source version và nguyên nhân để replay sau. Nếu không có DLQ bền vững, cần giữ batch trong trạng thái chưa hoàn tất.

## 8. Xử lý update, delete và tombstone

Insert và update thường có thể biểu diễn bằng thao tác `index` với cùng `_id`, ghi đè document bằng trạng thái mới. Delete cần được xử lý cẩn thận hơn vì một event delete cũ có thể đến sau backfill hoặc update mới.

Ví dụ delete có external version:

```http
POST _bulk
{"delete":{"_index":"products-v2","_id":"p-100","version":44,"version_type":"external"}}
```

External version giúp Elasticsearch từ chối delete cũ hơn version hiện tại trong phạm vi cơ chế versioning được hỗ trợ. Tuy nhiên, Elasticsearch giữ metadata delete tombstone trong một khoảng thời gian hữu hạn (`index.gc_deletes`). Nếu một backfill cũ đến rất muộn sau khi tombstone đã được thu hồi, document có thể được tạo lại. Vì vậy:

- Không chạy backfill cũ sau khi đã hoàn tất delete replay nếu không có version guard đáng tin cậy.
- Dùng source revision và bảo đảm thứ tự cho mọi thao tác của cùng entity.
- Với quy trình replay kéo dài, có thể biểu diễn delete bằng soft-delete/tombstone document có `deleted=true` và source version, giữ đến khi chắc chắn không còn event cũ có thể đến.
- Chỉ dọn tombstone sau khi checkpoint, retention và replay horizon đã được xác nhận.

Ví dụ tombstone:

```json
{
  "product_id": "p-100",
  "source_version": 44,
  "deleted": true,
  "deleted_at": "2026-11-29T10:40:00Z"
}
```

Ứng dụng đọc cần lọc `deleted=false` hoặc dùng alias/filter phù hợp. Tombstone cho phép lưu version delete như một document thông thường, giúp chống phục hồi nhầm từ event cũ trong thời gian replay. Cần có chính sách cleanup sau khi các luồng cũ đã hết khả năng phát lại.

## 9. Transactional outbox và tránh dual-write không nhất quán

Một cách phổ biến để phát change event là ứng dụng ghi đồng thời database và Elasticsearch trong cùng request. Tuy nhiên, hai hệ thống không chia sẻ một transaction ACID thông thường. Có thể xảy ra:

1. Database commit thành công nhưng Elasticsearch ghi thất bại.
2. Elasticsearch ghi thành công nhưng database rollback.
3. Request timeout khiến ứng dụng không biết hệ thống nào đã hoàn tất.

Transactional outbox giảm khoảng trống này: trong cùng transaction nghiệp vụ, ứng dụng ghi thay đổi vào bảng chính và thêm một outbox event. Một publisher/CDC connector đọc outbox rồi chuyển event đến Elasticsearch. Vì bản ghi outbox commit cùng transaction, thay đổi nghiệp vụ và event được lưu bền vững cùng nhau.

```mermaid
flowchart LR
    A[Business transaction] --> B[(Source table)]
    A --> C[(Outbox table)]
    C --> D[CDC / Outbox publisher]
    D --> E[Durable event stream]
    E --> F[Elasticsearch consumer]
    F --> G[(Elasticsearch index)]
```

Outbox event nên có event ID, aggregate/document ID, operation, source version, payload hoặc thông tin đủ để đọc lại trạng thái nguồn. Consumer cần idempotency vì broker/CDC thường cung cấp at-least-once delivery. Nếu dùng event chứa full state, việc áp dụng có thể đơn giản hơn; nếu event chỉ chứa delta, cần bảo toàn thứ tự và xử lý gap.

## 10. Theo dõi CDC lag và backfill progress

Hai chỉ số cần phân biệt:

- **Backfill progress:** đã đọc/ghi bao nhiêu bản ghi snapshot, checkpoint đang ở đâu và còn bao nhiêu dữ liệu.
- **CDC lag:** khoảng cách giữa vị trí event mới nhất ở nguồn và vị trí consumer đã áp dụng thành công vào Elasticsearch.

Không chỉ đo lag bằng số event; event rate có thể thay đổi. Nên theo dõi cả thời gian trễ (ví dụ giây), log position/offset, queue depth, throughput và tuổi của event cũ nhất đang chờ.

Metric gợi ý:

| Metric | Mục đích |
|---|---|
| `backfill_documents_total` | Tổng số document đã xử lý |
| `backfill_documents_failed_total` | Số document lỗi |
| `backfill_last_key` hoặc checkpoint | Tiến độ theo khóa; thường phù hợp log/metadata hơn metric label |
| `backfill_batch_duration` | Thời gian mỗi batch |
| `cdc_consumer_lag_seconds` | Độ trễ của luồng CDC |
| `cdc_queue_depth` | Số event đang chờ |
| `cdc_events_applied_total` | Số event đã áp dụng |
| `cdc_events_retried_total` | Số event được retry |
| `cdc_events_dead_letter_total` | Số event chuyển DLQ |
| `elasticsearch_bulk_item_failures_total` | Lỗi từng item trong bulk |

Đặt cảnh báo khi lag tăng liên tục, queue gần đầy, checkpoint không tiến, DLQ tăng hoặc lỗi mapping xuất hiện. Nếu CDC lag vượt retention của log nguồn, connector có thể không còn đọc được dữ liệu cũ và cần snapshot/recovery lại.

## 11. Validation trước khi cutover

Không chuyển ứng dụng sang index mới chỉ vì backfill job báo 100%. Cần xác nhận cả snapshot lẫn luồng thay đổi:

1. **Đếm dữ liệu:** so sánh số record nguồn tại snapshot với số document đích, điều chỉnh cho delete/tombstone và filter có chủ đích.
2. **Đối soát khóa:** kiểm tra các ID mẫu hoặc partition/hash để tìm document bị thiếu/trùng.
3. **Đối soát nội dung:** so sánh field quan trọng, source version, trạng thái và timestamp.
4. **Kiểm tra delete:** bảo đảm bản ghi đã xóa không xuất hiện lại sau backfill/replay.
5. **Kiểm tra lỗi:** không còn bulk item lỗi chưa xử lý; DLQ đã được phân loại và có quyết định rõ.
6. **Kiểm tra CDC lag:** consumer đã bắt kịp hoặc nằm trong ngưỡng được chấp nhận.
7. **Kiểm tra mapping/query:** chạy truy vấn nghiệp vụ, sort, aggregation và kiểm tra analyzer.
8. **Kiểm tra tải:** đo latency và error rate khi có cả backfill/CDC workload.

Có thể dùng count API để đối chiếu sơ bộ:

```http
GET products-v2/_count
{
  "query": {
    "term": { "deleted": false }
  }
}
```

Count không chứng minh nội dung mọi document đều đúng. Nên kết hợp checksum/hash theo partition hoặc đối chiếu mẫu khóa có tính đại diện. Nếu dữ liệu nguồn có filter, soft-delete hoặc join/enrichment, phép so sánh phải áp dụng cùng quy tắc biến đổi ở hai phía.

## 12. Cutover bằng alias và kế hoạch rollback

Khi index mới đã được xác thực:

1. Giữ CDC tiếp tục chạy để index v2 luôn cập nhật.
2. Đợi consumer lag về ngưỡng cutover và xác nhận không có event lỗi chưa xử lý.
3. Nếu cần consistency nghiêm ngặt, tạm khóa ghi trong một khoảng ngắn, chờ event cuối cùng được áp dụng rồi mới chuyển alias.
4. Chuyển alias đọc bằng một request atomic.
5. Chuyển write alias nếu kiến trúc cho phép ghi trực tiếp vào Elasticsearch; nếu database vẫn là source of truth, tiếp tục ghi database và CDC cập nhật index.
6. Theo dõi lỗi, latency, kết quả truy vấn và chênh lệch dữ liệu sau cutover.

Ví dụ chuyển read alias:

```http
POST _aliases
{
  "actions": [
    { "remove": { "index": "products-v1", "alias": "products-read" } },
    { "add": { "index": "products-v2", "alias": "products-read" } }
  ]
}
```

Alias update được áp dụng nguyên tử trong cluster state. Tuy vậy, alias cutover không tự giải quyết consistency giữa database và Elasticsearch; cần bảo đảm CDC đã bắt kịp và luồng ghi tiếp tục hoạt động đúng.

Giữ index cũ trong thời gian rollback. Nếu phải quay lại, xác định cách đồng bộ các thay đổi đã phát sinh sau cutover để tránh đọc dữ liệu cũ. Không xóa index v1 ngay khi chuyển alias thành công.

## 13. Sự cố thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Thiếu thay đổi phát sinh trong lúc backfill | CDC bắt đầu sau snapshot hoặc T0 không nhất quán | Kiểm tra snapshot protocol và log position; nếu có gap, chạy đối soát/catch-up hoặc backfill lại |
| Dữ liệu mới bị ghi đè bởi bản cũ | Hai writer chạy song song không có version guard | Dùng source version, buffer/replay sau backfill hoặc tuần tự hóa theo key |
| Document bị trùng | ID đích không ổn định hoặc mỗi lần retry sinh ID mới | Dùng source primary key làm `_id` |
| Document đã xóa xuất hiện lại | Delete event bị bỏ lỡ hoặc backfill cũ chạy sau delete | Replay delete, dùng version/tombstone và kiểm tra replay horizon |
| Backfill chậm, CDC lag tăng | Batch/concurrency thấp hoặc Elasticsearch quá tải | Điều chỉnh batch, concurrency, bulk byte size và throttle |
| Bulk API báo 200 nhưng dữ liệu thiếu | Một số bulk item thất bại | Kiểm tra `errors` và từng item; retry hoặc DLQ |
| Checkpoint tiến nhưng thiếu document | Lưu checkpoint trước khi xác nhận ghi thành công | Chỉ commit checkpoint sau xử lý bền vững; replay từ checkpoint an toàn |
| Mapping exception tăng | Mapping không khớp dữ liệu hoặc dynamic inference sai | Chuẩn hóa schema, sửa mapping và xử lý DLQ |
| CDC queue gần đầy | Backfill kéo dài hoặc consumer không theo kịp | Tăng năng lực consumer có kiểm soát, giảm backfill load hoặc tăng retention |
| Cutover xong nhưng kết quả search lệch | Validation chưa đủ hoặc alias/read path sai | So sánh dữ liệu, query và alias; rollback theo runbook nếu cần |

## 14. Checklist triển khai

- [ ] Xác định nguồn dữ liệu chuẩn và index đích có version.
- [ ] Có consistent snapshot và watermark T0 được ghi nhận.
- [ ] CDC capture bắt đầu từ T0 và log/queue đủ retention trong thời gian backfill.
- [ ] Mỗi document có `_id` ổn định và source version có thể so sánh.
- [ ] Chọn rõ chiến lược buffer/replay hoặc concurrent apply với version guard.
- [ ] Backfill dùng keyset/cursor và checkpoint bền vững.
- [ ] Checkpoint chỉ tiến sau khi batch được xử lý hoặc lỗi được lưu DLQ.
- [ ] Bulk writer kiểm tra từng item và retry có giới hạn.
- [ ] Insert/update/delete có ordering, idempotency và tombstone strategy.
- [ ] Có throttle/backpressure để không làm quá tải database hoặc Elasticsearch.
- [ ] Theo dõi backfill progress, CDC lag, queue depth, retries và DLQ.
- [ ] Validation gồm count, key/hash, nội dung, delete, mapping và query.
- [ ] Chỉ cutover khi CDC bắt kịp và không còn lỗi chưa xử lý.
- [ ] Giữ index cũ và có rollback/catch-up plan.

Backfill và luồng cập nhật có thể chạy song song an toàn khi cả hai cùng dựa trên một điểm snapshot nhất quán, khóa document ổn định, source version có thứ tự và checkpoint bền vững. Nếu không thể bảo đảm version ordering, hãy buffer CDC rồi replay sau backfill. Kết hợp bulk item handling, tombstone cho delete, lag monitoring và validation trước alias cutover sẽ giúp index Elasticsearch phản ánh đầy đủ trạng thái nguồn trong suốt quá trình chuyển đổi.
