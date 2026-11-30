# External versioning trong đồng bộ từ hệ thống dữ liệu gốc

## 1. Bài toán đồng bộ không đúng thứ tự

Trong module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, Elasticsearch được dùng để lập chỉ mục document, tìm kiếm toàn văn, xây dựng Query DSL, tính relevance score, chạy aggregation và vector search, đồng thời kết nối với Java hoặc Spring Data Elasticsearch. Trong nhiều hệ thống, Elasticsearch là nơi phục vụ tìm kiếm còn dữ liệu chuẩn nằm ở PostgreSQL, MySQL, SQL Server hoặc một dịch vụ nghiệp vụ. Dữ liệu thường được chuyển sang Elasticsearch qua CDC (Change Data Capture), transactional outbox, message broker hoặc tác vụ đồng bộ định kỳ.

Giả sử một đơn hàng thay đổi như sau:

1. Revision 10: trạng thái `created`.
2. Revision 11: trạng thái `paid`.
3. Revision 12: trạng thái `shipped`.

Consumer có thể nhận revision 12 trước revision 11 do retry, độ trễ mạng hoặc nhiều worker xử lý song song. Nếu Elasticsearch chỉ ghi đè theo thứ tự request đến, revision 11 có thể ghi đè revision 12 và làm kết quả tìm kiếm lùi về trạng thái cũ.

**External versioning** cho phép hệ thống nguồn gửi kèm revision của document. Elasticsearch chỉ chấp nhận thao tác khi version đầu vào thỏa điều kiện so với version đang lưu. Nhờ đó, bản cập nhật cũ đến muộn không ghi đè bản cập nhật mới hơn.

Sau bài học, người học có thể:

1. Phân biệt internal versioning, external versioning và optimistic concurrency control.
2. Thiết kế revision đơn điệu tăng từ hệ thống dữ liệu gốc.
3. Dùng `version` và `version_type` với Index API, Delete API và Bulk API.
4. Xử lý sự kiện đến trễ, gửi trùng, retry và HTTP 409.
5. Hiểu giới hạn của `external_gte` và thời gian lưu tombstone khi xóa.
6. Thiết kế luồng đồng bộ CDC/outbox có kiểm soát, xác minh kết quả và tránh phục hồi dữ liệu cũ.

## 2. Mô hình sự kiện từ hệ thống nguồn

Giả sử cơ sở dữ liệu nguồn là hệ thống chuẩn của đơn hàng. Mỗi đơn hàng có khóa chính `order_id` và trường `revision` tăng mỗi khi trạng thái nghiệp vụ thay đổi. Sự kiện đồng bộ nên có:

| Trường | Ý nghĩa |
| --- | --- |
| `order_id` | ID ổn định của thực thể, dùng làm Elasticsearch `_id`. |
| `revision` | Phiên bản số do nguồn cấp, tăng đơn điệu theo từng đơn hàng. |
| `operation` | Loại thay đổi: upsert hoặc delete. |
| `snapshot` | Trạng thái đầy đủ tại revision đó, nếu dùng chiến lược snapshot. |
| `event_id` | ID duy nhất để theo dõi retry và đối soát. |
| `occurred_at` | Thời điểm phát sinh để quan sát; không mặc nhiên dùng làm version. |

```mermaid
flowchart LR
    A["Database nguồn<br/>order + revision"] --> B["Transaction / Outbox / CDC"]
    B --> C["Message broker<br/>at-least-once delivery"]
    C --> D["Consumer đồng bộ"]
    D --> E["Index API<br/>version + external"]
    E --> F["Elasticsearch primary shard"]
    F --> G["Document mới nhất"]
    E -. "revision cũ hoặc trùng" .-> H["409 version conflict<br/>phân loại và đối soát"]
```

Luồng này giả định sự kiện mang **snapshot đầy đủ** của bản ghi tại revision tương ứng. Nếu sự kiện chỉ mang delta độc lập, chẳng hạn `tăng số lượng thêm 1`, bỏ qua sự kiện cũ có thể làm mất một phần thay đổi. Với delta, cần xử lý đúng thứ tự hoặc dựng lại snapshot hiện tại từ nguồn trước khi gửi sang Elasticsearch.

### 2.1. Yêu cầu đối với version nguồn

Version phải là số nguyên không âm trong phạm vi kiểu `long` Elasticsearch hỗ trợ và phải **tăng đơn điệu đối với cùng một document**. Có thể dùng cột `revision BIGINT` tăng trong mỗi lần cập nhật, sequence number từ CDC/database log nếu có thể ánh xạ an toàn, hoặc một bộ cấp revision tập trung.

Không nên mặc định lấy `updated_at` làm version. Timestamp có thể trùng do độ phân giải, đồng hồ giữa các node lệch nhau hoặc bản ghi được cập nhật qua nhiều hệ thống. Nếu hai thay đổi của cùng ID có cùng version, `external` sẽ từ chối một trong hai; `external_gte` có thể cho phép payload đến sau ghi đè payload đến trước.

Các nguyên tắc cần giữ:

- Cùng một thực thể nguồn phải ánh xạ tới cùng Elasticsearch `_id`.
- Revision không được quay về số nhỏ hơn sau khi xóa rồi tạo lại ID.
- Nếu nhiều hệ thống cùng sửa một document, phải có nguồn cấp version chung hoặc quy tắc hợp nhất rõ ràng.
- Nếu dùng custom routing, mọi index/get/delete của cùng thực thể phải dùng cùng routing key.
- Khi tạo lại index hoặc chuyển alias, phải phối hợp snapshot nền và CDC checkpoint để sự kiện cũ không đến trước dữ liệu mới nhất.

## 3. Internal versioning và external versioning

Elasticsearch mặc định sử dụng **internal versioning**. `_version` bắt đầu từ 1 và tăng theo các thao tác ghi/xóa. Cơ chế này phù hợp khi Elasticsearch tự quản lý vòng đời ghi hoặc ứng dụng không có version chuẩn từ nguồn.

Với external versioning, request gửi version do nguồn cấp:

```http
PUT /orders/_doc/order-42?version=12&version_type=external
{
  "order_id": "order-42",
  "status": "shipped"
}
```

Elasticsearch so sánh version 12 với version hiện tại của document. Nếu version đầu vào cao hơn, thao tác được chấp nhận và `_version` được đặt theo version bên ngoài. Nếu version đầu vào nhỏ hơn hoặc bằng version hiện tại, thao tác bị từ chối với HTTP 409.

| Cơ chế | Điều kiện chấp nhận | Mục đích |
| --- | --- | --- |
| `internal` | Elasticsearch tự tăng version nội bộ | Ghi thông thường khi không có version từ nguồn. |
| `external` | Version đầu vào **lớn hơn nghiêm ngặt** version đang lưu | Đồng bộ snapshot từ nguồn, loại bỏ bản cập nhật cũ/trùng. |
| `external_gte` | Version đầu vào **lớn hơn hoặc bằng** version đang lưu | Trường hợp đặc biệt cần chấp nhận cùng revision; phải bảo đảm payload cùng version luôn giống nhau. |

Ví dụ:

| Thao tác đến | Version đang lưu | Kết quả với `external` |
| --- | ---: | --- |
| Gửi version 10 lần đầu | Chưa có document | Chấp nhận, `_version = 10`. |
| Gửi version 12 | 10 | Chấp nhận, `_version = 12`. |
| Gửi version 11 đến muộn | 12 | Từ chối, HTTP 409. |
| Gửi lại version 12 | 12 | Từ chối vì version phải lớn hơn. |
| Gửi version 13 | 12 | Chấp nhận, `_version = 13`. |

Có thể lưu thêm trường `source_version` trong `_source` để quan sát và đối soát. Hai giá trị thường bằng nhau trong luồng này nhưng khác ý nghĩa: `source_version` là dữ liệu ứng dụng, còn `_version` là metadata tham gia kiểm soát ghi của Elasticsearch.

**Chú ý khi chuyển index đang dùng internal versioning sang external:** nếu document hiện có `_version = 8` nhưng nguồn gửi revision 5, request external sẽ bị từ chối. Cần bootstrap/reindex hoặc bảo đảm version nguồn lớn hơn version đang lưu; không giả định hai hệ thống đã có cùng thang version.

## 4. Index API với version từ nguồn

Index API ghi toàn bộ document theo ID. Nếu ID đã tồn tại, nội dung `_source` được thay thế bằng snapshot mới. Đây là cách phù hợp khi sự kiện nguồn chứa trạng thái đầy đủ.

### 4.1. Ghi bản ghi đầu tiên

Trong Kibana Dev Tools Console:

```http
PUT /lab_external_versioning_007/_doc/order-42?version=10&version_type=external&refresh=wait_for
{
  "order_id": "order-42",
  "source_version": 10,
  "status": "created",
  "amount": 150000
}
```

Response thành công thường có `_version: 10` và `result: "created"`. Tham số `refresh=wait_for` chỉ giúp bài lab tìm kiếm được dữ liệu ngay; external version check không phụ thuộc refresh vì versioning là kiểm soát ghi theo thời gian thực.

### 4.2. Ghi phiên bản mới hơn

```http
PUT /lab_external_versioning_007/_doc/order-42?version=12&version_type=external&refresh=wait_for
{
  "order_id": "order-42",
  "source_version": 12,
  "status": "shipped",
  "amount": 150000
}

GET /lab_external_versioning_007/_doc/order-42
```

Version 12 lớn hơn 10 nên được chấp nhận. Khi GET, kiểm tra `_version` và `_source.source_version` đều bằng 12.

### 4.3. Gửi sự kiện cũ đến muộn

Thử gửi revision 11 sau khi revision 12 đã được ghi:

```http
PUT /lab_external_versioning_007/_doc/order-42?version=11&version_type=external
{
  "order_id": "order-42",
  "source_version": 11,
  "status": "paid",
  "amount": 150000
}
```

Kỳ vọng HTTP **409 Version Conflict**. Trạng thái hiện tại vẫn là `shipped`, version 12. Đây là hành vi cần có khi consumer xử lý sự kiện bất đồng bộ và sự kiện cũ đến sau sự kiện mới.

### 4.4. Phân loại version conflict

409 có thể là tín hiệu sự kiện đã cũ hoặc đã được áp dụng trước đó, nhưng consumer không nên coi **mọi** HTTP 409 là thành công. Hãy kiểm tra:

- `error.type` có phải `version_conflict_engine_exception` hay không.
- ID, index và routing có đúng thực thể nguồn không.
- Version đang lưu có bằng hoặc lớn hơn revision sự kiện không.
- Sự kiện là snapshot đầy đủ hay delta cần được xử lý theo thứ tự.

Nếu version đang lưu lớn hơn revision đến, có thể ghi nhận sự kiện cũ đã được bỏ qua. Nếu version lưu thấp hơn bất thường hoặc document không tồn tại ngoài dự kiến, cần điều tra sai index, routing, bootstrap hoặc tombstone đã hết hạn.

## 5. `external_gte`: chấp nhận cùng version và rủi ro

`external_gte` chấp nhận revision bằng version hiện tại. Điều này hữu ích trong một số luồng retry khi cùng một revision luôn đại diện cho **một snapshot bất biến**.

```http
PUT /lab_external_versioning_007/_doc/order-99?version=5&version_type=external_gte
{
  "order_id": "order-99",
  "source_version": 5,
  "status": "paid"
}

PUT /lab_external_versioning_007/_doc/order-99?version=5&version_type=external_gte
{
  "order_id": "order-99",
  "source_version": 5,
  "status": "paid"
}
```

Hai request cùng version và cùng payload đều được chấp nhận. Nhưng nếu payload thứ hai có `status: "cancelled"` mà vẫn version 5, `external_gte` cũng cho phép ghi đè payload trước. Khi đó cùng một revision có hai nội dung khác nhau và kết quả phụ thuộc thứ tự đến.

**Quy tắc lựa chọn:** ưu tiên `external` khi muốn phát hiện cả sự kiện trùng version. Chỉ dùng `external_gte` khi có lý do rõ ràng, payload cùng version bất biến và đã kiểm thử retry/đến sai thứ tự. Dùng sai `external_gte` có thể dẫn tới mất dữ liệu.

## 6. Đồng bộ thao tác xóa

Giả sử đơn hàng có revision 20. Nguồn phát sự kiện xóa revision 21, nhưng sự kiện index revision 20 vẫn còn trong queue. Nếu sự kiện xóa được áp dụng trước, sự kiện index cũ đến sau không được phép làm document sống lại.

### 6.1. Xóa bằng version bên ngoài

```http
DELETE /lab_external_versioning_007/_doc/order-42?version=21&version_type=external
```

Trong khoảng thời gian Elasticsearch còn giữ metadata của thao tác xóa, request index cũ hơn sẽ bị từ chối:

```http
PUT /lab_external_versioning_007/_doc/order-42?version=20&version_type=external
{
  "order_id": "order-42",
  "source_version": 20,
  "status": "shipped",
  "amount": 150000
}
```

Kỳ vọng 409 do revision 20 cũ hơn revision xóa 21. Khi đọc theo ID, document không còn tồn tại.

### 6.2. Tombstone không được giữ vĩnh viễn

Elasticsearch giữ version của document đã xóa trong một khoảng thời gian để kiểm soát thao tác đồng thời. Thời gian này được điều khiển bởi setting `index.gc_deletes`, mặc định thường là **60 giây**. Sau khi metadata xóa được dọn, Elasticsearch không còn giữ version tombstone đó như một document thông thường.

Nếu một sự kiện index cũ bị treo trong queue hoặc được replay sau khi tombstone đã hết hạn, Elasticsearch có thể xem ID đó là chưa tồn tại và chấp nhận revision cũ. Document đã xóa có thể **sống lại**.

Không xem `version_type=external` trên DELETE là kho lưu lịch sử xóa vĩnh viễn. Với hệ thống có độ trễ đồng bộ dài, cần một trong các chiến lược:

1. **Soft delete:** index một tombstone document với `is_deleted: true` và `source_version` mới nhất. Truy vấn nghiệp vụ luôn lọc `is_deleted: false`; version của tombstone vẫn là version document bình thường cho tới khi được dọn có kiểm soát.
2. **Deletion ledger:** giữ revision xóa trong hệ thống nguồn hoặc một kho version riêng để kiểm tra sự kiện cũ trước khi ghi lại.
3. **Kiểm soát replay window:** bảo đảm consumer, retry và CDC không phát lại sự kiện cũ hơn thời gian tombstone được giữ; khi không thể bảo đảm, đối soát snapshot nguồn trước khi replay.

Tăng `index.gc_deletes` có thể hữu ích khi cần giữ tombstone lâu hơn, nhưng không thay thế thiết kế lưu dấu xóa bền vững. Không tùy tiện đặt thời gian giữ vô hạn mà chưa đánh giá chi phí bộ nhớ và vận hành.

### 6.3. Ví dụ soft delete

Thay vì DELETE vật lý ngay, có thể index snapshot tombstone bằng revision mới:

```http
PUT /lab_external_versioning_007/_doc/order-77?version=31&version_type=external
{
  "order_id": "order-77",
  "source_version": 31,
  "is_deleted": true,
  "deleted_at": "2026-11-29T10:00:00Z"
}

GET /lab_external_versioning_007/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "is_deleted": false } }
      ]
    }
  }
}
```

Để truy vấn này hoạt động ổn định, mapping nên khai báo `is_deleted` kiểu `boolean` và document đang hoạt động phải có giá trị `false` rõ ràng. Có thể dùng ingest pipeline hoặc ứng dụng để đặt mặc định. Tombstone chỉ được xóa vật lý sau khi đã bảo đảm không còn sự kiện cũ có thể được phát lại.

## 7. External versioning trong Bulk API

Bulk API phù hợp khi consumer đồng bộ nhiều sự kiện. Mỗi thao tác `index` hoặc `delete` có thể mang `version` và `version_type` trong dòng metadata.

Ví dụ NDJSON:

Gửi phần thân NDJSON tới endpoint:

```http
POST /_bulk
```

```ndjson
{"index":{"_index":"lab_external_versioning_007","_id":"order-51","version":8,"version_type":"external"}}
{"order_id":"order-51","source_version":8,"status":"paid","amount":200000}
{"index":{"_index":"lab_external_versioning_007","_id":"order-52","version":15,"version_type":"external"}}
{"order_id":"order-52","source_version":15,"status":"shipped","amount":320000}
{"delete":{"_index":"lab_external_versioning_007","_id":"order-53","version":6,"version_type":"external"}}
```

Lưu ý:

- Mỗi action `index` có một dòng source JSON theo sau.
- Action `delete` không có dòng source.
- File NDJSON phải kết thúc bằng newline.
- Dùng cùng `_id` và routing nhất quán với các lần ghi/xóa trước đó.
- Consumer phải kiểm tra từng phần tử trong `items`, không chỉ kiểm tra HTTP status của toàn request.

Một Bulk request có thể trả HTTP 200 nhưng một số item thất bại. Phản hồi có trường `errors` và từng item có status/error riêng; 409 có thể là xung đột version dự kiến, trong khi 400, 403, 429 hoặc lỗi mapping cần xử lý theo nguyên nhân.

**Giới hạn quan trọng:** Bulk action `update` không hỗ trợ `version` và `version_type`. Update API riêng dùng cơ chế optimistic concurrency như `if_seq_no`/`if_primary_term`, không cung cấp tham số `version_type` của Index API. Với external versioning, chiến lược đơn giản và rõ ràng nhất là gửi **full snapshot** bằng action `index`; nếu nguồn chỉ phát delta, cần thiết kế consumer áp dụng delta theo thứ tự hoặc dựng snapshot đầy đủ trước khi index.

## 8. External versioning và optimistic concurrency control

Hai cơ chế đều ngăn ghi đè dữ liệu mới bằng dữ liệu cũ nhưng phục vụ hai nguồn thứ tự khác nhau:

| Cơ chế | Version do ai cấp? | Phù hợp với |
| --- | --- | --- |
| `version_type=external` | Hệ thống dữ liệu gốc | CDC/outbox, đồng bộ snapshot từ database hoặc hệ thống nguồn. |
| `if_seq_no` + `if_primary_term` | Elasticsearch | Đọc document từ Elasticsearch, sửa dựa trên trạng thái đã đọc và chỉ ghi nếu document chưa bị thay đổi kể từ lần đọc. |
| `internal` | Elasticsearch | Các thao tác ghi thông thường không cần version từ nguồn. |

Ví dụ optimistic concurrency:

```http
GET /lab_external_versioning_007/_doc/order-51
```

Giả sử response cho `_seq_no: 40` và `_primary_term: 2`. Khi cập nhật theo trạng thái vừa đọc:

```http
PUT /lab_external_versioning_007/_doc/order-51?if_seq_no=40&if_primary_term=2
{
  "order_id": "order-51",
  "source_version": 8,
  "status": "delivered",
  "amount": 200000
}
```

Nếu writer khác đã thay đổi document sau lần GET, sequence number hoặc primary term không còn khớp và Elasticsearch trả 409. Cơ chế này không thay thế version từ database nếu consumer cần loại sự kiện nguồn cũ đến muộn; ngược lại, external versioning không thay thế optimistic concurrency khi ứng dụng thực hiện read-modify-write dựa trên trạng thái Elasticsearch.

## 9. Xây dựng consumer đồng bộ có khả năng retry

Một consumer an toàn cần quản lý cả dữ liệu lẫn trạng thái xử lý sự kiện:

1. Đọc event có `entity_id`, `source_version`, operation và snapshot.
2. Xác thực version là số hợp lệ, ID và routing đúng.
3. Gửi Index/Delete API với `version_type=external`.
4. Phân loại kết quả: thành công; version conflict vì event cũ/trùng; lỗi có thể retry; lỗi dữ liệu/quyền cần chuyển xử lý.
5. Chỉ đánh dấu event/offset đã xử lý sau khi thao tác được chấp nhận hoặc được xác nhận là đã lỗi thời an toàn.
6. Ghi metric và log gồm event ID, entity ID, source version, index, kết quả, loại lỗi và thời gian xử lý; tránh log toàn bộ dữ liệu nhạy cảm.

### 9.1. Quy tắc retry

| Kết quả | Hành động gợi ý |
| --- | --- |
| 2xx thành công | Ghi nhận event đã áp dụng. |
| 409 `version_conflict_engine_exception` và version hiện tại đã bằng/lớn hơn event | Xem như event cũ hoặc đã được áp dụng; ghi nhận metric và không retry vô hạn. |
| 409 nhưng không xác định được trạng thái | Đọc lại document/version hoặc kiểm tra tombstone, index và routing trước khi quyết định. |
| 429 hoặc 5xx/tạm thời | Retry có backoff và jitter, giữ nguyên version và event ID. |
| Timeout sau khi gửi request | Kết quả có thể đã được commit; retry cùng version rồi xác minh. Không tự tăng version để “làm cho request chạy”. |
| 400 mapping/parse/script | Chuyển lỗi dữ liệu sang dead-letter/quarantine; sửa mapping hoặc payload rồi phát lại có kiểm soát. |
| 401/403 | Kiểm tra credential và quyền; không retry liên tục như lỗi mạng. |

Với `external`, nếu lần gửi đầu đã thành công nhưng client timeout trước khi nhận response, retry cùng version thường nhận 409 vì version đã được lưu. Consumer cần xác minh version hiện tại trước khi đánh dấu duplicate/stale. Không bỏ qua mọi 409 một cách mù quáng, vì có thể nhầm sai index hoặc routing.

### 9.2. Bulk response cần xử lý theo từng item

Một request bulk có thể gồm 100 thao tác: 96 thành công, 3 conflict và 1 lỗi mapping. Consumer nên:

- Xác nhận action tương ứng với từng item theo đúng thứ tự trong request.
- Đánh dấu conflict là stale/duplicate chỉ sau khi xác minh điều kiện.
- Retry hoặc quarantine item lỗi mapping.
- Không gửi lại toàn bộ batch mà không hiểu item nào đã thành công; nếu gửi lại, external version giúp ngăn snapshot cũ ghi đè snapshot mới, nhưng vẫn phải theo dõi kết quả từng item.

### 9.3. Snapshot và delta không thể xử lý giống nhau

Giả sử nguồn phát hai delta:

- Revision 41: tăng `quantity` thêm 2.
- Revision 42: giảm `quantity` đi 1.

Nếu revision 42 đến trước và consumer bỏ revision 41 vì version thấp hơn, kết quả có thể sai. External versioning chỉ quyết định **phiên bản nào được phép ghi**, không tự hợp nhất delta. Hãy dùng event snapshot đầy đủ, consumer tuần tự hóa delta, hoặc đọc lại trạng thái mới nhất từ nguồn rồi index snapshot với revision hiện tại.

## 10. Thực hành REST API theo kịch bản out-of-order

Bài lab dùng index riêng `lab_external_versioning_007`. Trước khi tạo, kiểm tra tên chưa tồn tại. Nếu index này đã được người khác sử dụng, chọn một tên lab khác và thay nhất quán trong mọi request.

### Bước 1 — Tạo index

```http
HEAD /lab_external_versioning_007

PUT /lab_external_versioning_007
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "order_id": { "type": "keyword" },
      "source_version": { "type": "long" },
      "status": { "type": "keyword" },
      "amount": { "type": "long" },
      "is_deleted": { "type": "boolean" }
    }
  }
}
```

Nếu index chưa tồn tại, lệnh PUT tạo index. Một node lab dùng `number_of_replicas: 0`; production cần cấu hình replica theo yêu cầu khả dụng. Trường `source_version` chỉ để quan sát; version kiểm soát ghi vẫn được truyền qua query parameter hoặc bulk metadata.

### Bước 2 — Gửi revision 100, rồi 102

```http
PUT /lab_external_versioning_007/_doc/order-100?version=100&version_type=external&refresh=wait_for
{
  "order_id": "order-100",
  "source_version": 100,
  "status": "created",
  "amount": 500000
}

PUT /lab_external_versioning_007/_doc/order-100?version=102&version_type=external&refresh=wait_for
{
  "order_id": "order-100",
  "source_version": 102,
  "status": "shipped",
  "amount": 500000
}
```

Kỳ vọng response lần lượt có `_version` bằng 100 và 102.

### Bước 3 — Gửi revision 101 đến muộn

```http
PUT /lab_external_versioning_007/_doc/order-100?version=101&version_type=external
{
  "order_id": "order-100",
  "source_version": 101,
  "status": "paid",
  "amount": 500000
}

GET /lab_external_versioning_007/_doc/order-100
```

Kỳ vọng request ghi trả HTTP 409; GET vẫn cho `_version` và `source_version` bằng 102, `status` là `shipped`.

### Bước 4 — Thử duplicate cùng version

```http
PUT /lab_external_versioning_007/_doc/order-100?version=102&version_type=external
{
  "order_id": "order-100",
  "source_version": 102,
  "status": "shipped",
  "amount": 500000
}
```

Kỳ vọng HTTP 409 vì `external` yêu cầu lớn hơn nghiêm ngặt. Trong consumer, có thể xem đây là duplicate/stale sau khi xác minh document hiện có revision 102.

### Bước 5 — Kiểm tra `external_gte` trên ID riêng

```http
PUT /lab_external_versioning_007/_doc/order-200?version=5&version_type=external_gte
{
  "order_id": "order-200",
  "source_version": 5,
  "status": "paid"
}

PUT /lab_external_versioning_007/_doc/order-200?version=5&version_type=external_gte
{
  "order_id": "order-200",
  "source_version": 5,
  "status": "paid"
}
```

Hai lần gửi cùng payload đều được chấp nhận. Nếu thay payload lần thứ hai thành trạng thái khác nhưng vẫn version 5, Elasticsearch cũng có thể ghi đè. Giữ ví dụ ID riêng để không ảnh hưởng bài kiểm tra `external`.

### Bước 6 — Xóa bằng revision mới và thử sự kiện cũ

```http
DELETE /lab_external_versioning_007/_doc/order-100?version=103&version_type=external

PUT /lab_external_versioning_007/_doc/order-100?version=102&version_type=external
{
  "order_id": "order-100",
  "source_version": 102,
  "status": "shipped",
  "amount": 500000
}
```

Trong thời gian tombstone còn được giữ, request index cũ dự kiến bị từ chối bằng 409. Không đợi quá thời gian `index.gc_deletes` để thử stale event: sau khi tombstone hết hạn, điều kiện bảo vệ version của document đã xóa không còn được giữ vô thời hạn.

### Bước 7 — Kiểm tra và dọn lab

```http
GET /lab_external_versioning_007/_count
GET /lab_external_versioning_007/_mapping
GET /lab_external_versioning_007/_doc/order-200

DELETE /lab_external_versioning_007
```

Chỉ chạy DELETE khi đã xác nhận index chỉ chứa dữ liệu thực hành của mình và không còn cần đối chiếu. Lệnh này xóa toàn bộ index lab, document và mapping. Không dùng wildcard và không xóa index có dữ liệu ứng dụng.

## 11. Rủi ro khi rollover, reindex hoặc phục hồi index

External version được kiểm tra trong phạm vi document đang có ở index đích. Khi tạo một index trống mới rồi chuyển alias sang, Elasticsearch chưa biết version mới nhất của các document trong index cũ. Nếu event cũ tới trước snapshot nền, nó có thể được chấp nhận vì ID chưa tồn tại ở index mới.

Khi rollover/migration:

1. Tạo index mới với mapping/settings đúng.
2. Reindex hoặc nạp snapshot nền, giữ lại version nguồn khi cần.
3. Bắt và áp dụng thay đổi phát sinh sau snapshot bằng CDC/outbox.
4. Đối soát số lượng, ID, source version và trạng thái xóa.
5. Chặn ghi trong khoảng cutover hoặc dùng dual-write/delta sync có kiểm soát.
6. Chuyển alias sau khi xác minh và giữ phương án rollback.

Reindex API có tùy chọn `version_type: external` để bảo toàn version của document nguồn và chỉ ghi đích nếu version nguồn cao hơn version ở đích. Tuy nhiên, reindex không tự đồng bộ thay đổi mới phát sinh sau snapshot; cần CDC hoặc cơ chế delta riêng.

Nếu index đích đã có document được ghi bằng internal versioning, version nội bộ có thể không cùng thang với revision nguồn. Hãy kiểm tra trước khi bắt đầu reindex/sync bằng external versioning.

## 12. Checklist thiết kế production

| Nhóm | Câu hỏi cần trả lời |
| --- | --- |
| Nguồn version | Revision do database cấp có đơn điệu tăng, không trùng cho cùng thực thể và không reset sau khi tạo lại ID không? |
| Định danh | `_id` và routing có ổn định giữa index, delete, retry và reindex không? |
| Payload | Mỗi event là full snapshot hay delta? Nếu delta, consumer bảo đảm thứ tự và không bỏ mất thay đổi ra sao? |
| Duplicate | Cùng event được gửi nhiều lần có xử lý idempotent không? Dùng `external` hay `external_gte` và vì sao? |
| Delete | Tombstone tồn tại bao lâu? Queue/replay có thể trễ hơn `index.gc_deletes` không? Có soft-delete hoặc deletion ledger không? |
| Retry | Timeout mơ hồ, 409, 429, 5xx, mapping error và permission error được phân loại thế nào? |
| Bulk | Có kiểm tra từng item, `errors`, status và error type hay chỉ kiểm tra HTTP 200? |
| Offset/checkpoint | Consumer chỉ commit offset sau khi mọi item đã thành công hoặc được xác nhận là stale an toàn không? |
| Quan sát | Có metric cho conflict rate, stale event, retry, dead-letter, độ trễ CDC và lệch version nguồn/đích không? |
| Rebuild | Khi tạo index mới, snapshot nền và CDC delta được phối hợp để không chấp nhận sự kiện cũ trước dữ liệu mới như thế nào? |
| Bảo mật | Tài khoản đồng bộ chỉ có quyền cần thiết trên index/alias mục tiêu không? |

Metric hữu ích gồm tỷ lệ `version_conflict_engine_exception`, số sự kiện bị bỏ qua do revision thấp, số lỗi 429/5xx, độ trễ CDC, khoảng cách giữa revision nguồn và `source_version` trong Elasticsearch, cùng số tombstone/soft-delete chưa được đối soát.

Không coi conflict rate cao là luôn tốt hoặc luôn xấu. Conflict tăng có thể cho thấy consumer xử lý nhiều sự kiện sai thứ tự, duplicate delivery tăng hoặc nguồn phát sự kiện không đúng hợp đồng version.

## 13. Những hiểu lầm thường gặp

**“External versioning làm Elasticsearch tự lấy version từ database.”** Không đúng. Ứng dụng/consumer phải gửi `version` và `version_type` trong mỗi request thích hợp.

**“Version lớn hơn luôn có nghĩa dữ liệu mới hơn.”** Chỉ đúng nếu hệ thống nguồn bảo đảm revision tăng đơn điệu cho cùng thực thể và không reset tùy tiện.

**“External versioning làm mọi event đến sai thứ tự vẫn được áp dụng đầy đủ.”** Không đúng. Nó loại sự kiện cũ; với delta độc lập, cần xử lý thứ tự hoặc dựng snapshot đầy đủ.

**“409 luôn là lỗi phải retry.”** Không đúng. Với `external`, 409 có thể là event cũ/trùng đã được revision mới hơn thay thế. Cần phân loại và đối soát.

**“`external_gte` an toàn hơn vì cho phép bằng nhau.”** Không mặc nhiên. Cùng version nhưng payload khác nhau có thể ghi đè nhau; dùng sai có thể mất dữ liệu.

**“Delete version được giữ mãi nên không thể resurrect.”** Không đúng. Metadata delete được giữ trong khoảng thời gian `index.gc_deletes`, không phải tombstone vĩnh viễn.

**“Có thể dùng `version_type=external` trên mọi Update API.”** Không đúng. External versioning dùng với Index/Delete operations; Bulk `update` action không hỗ trợ `version`/`version_type`. Update API có cơ chế OCC riêng.

**“Chuyển alias sang index mới là đồng bộ xong.”** Không đúng. Cần snapshot nền, delta, xử lý ghi đồng thời và xác minh version trước cutover.

## 14. Bài tập củng cố

1. **Sự kiện đảo thứ tự:** lần lượt gửi version 30, 32, 31 cho cùng `_id`. Dự đoán response và xác minh `_source` cuối cùng.
2. **Duplicate delivery:** gửi lại version 32 với `external`, sau đó với `external_gte`. Giải thích sự khác nhau và rủi ro nếu payload của revision 32 không bất biến.
3. **Delete race:** index version 40, delete version 41, sau đó replay index version 40. Mô tả kết quả trong thời gian tombstone còn tồn tại và rủi ro sau khi tombstone bị dọn.
4. **Delta hay snapshot:** thiết kế hai event `tăng quantity` và `đổi status` đến ngược thứ tự. Vì sao chỉ dùng external versioning có thể làm mất thay đổi nếu event không chứa full snapshot?
5. **Bulk:** tạo một request gồm hai index action, một delete action và một action có version cũ. Viết logic phân loại từng phần tử `items` và chỉ commit offset khi đã xử lý an toàn.
6. **Rollover:** tạo index v2 trống trong khi queue còn event cũ. Thiết kế thứ tự snapshot, CDC catch-up và alias cutover để event cũ không được chấp nhận trước snapshot.
7. **Đối chiếu OCC:** mô tả một use case phù hợp với `if_seq_no`/`if_primary_term` và một use case phù hợp với external versioning.

**Tiêu chí hoàn thành:** người học thiết kế được version nguồn đơn điệu, dùng đúng Index/Delete/Bulk API, giải thích được `external` và `external_gte`, phân loại 409, xử lý delete tombstone và trình bày được quy trình snapshot + CDC + cutover không làm dữ liệu cũ ghi đè dữ liệu mới.

## 15. Tài liệu tham khảo chính thức

- [Elastic — Index API and external versioning](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-index)
- [Elastic — Delete API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-delete)
- [Elastic — Bulk API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-bulk)
- [Elastic — Update API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-update)
- [Elastic — Optimistic concurrency control](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/optimistic-concurrency-control)
- [Elastic — Reindex API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-reindex)
- [Elastic — Index settings: index.gc_deletes](https://www.elastic.co/docs/reference/elasticsearch/index-settings/index-modules)

Các hành vi versioning, tombstone, API và giá trị mặc định cần được đối chiếu với **phiên bản Elasticsearch đang chạy**. Với đồng bộ production, hãy thử nghiệm event đến trễ, gửi trùng, timeout mơ hồ, delete/replay và rebuild index trước khi triển khai.
