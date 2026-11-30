# Giới hạn giao dịch nhiều document và cách phối hợp với dữ liệu gốc

## Mục tiêu bài học

Trong chương **Tính đúng đắn** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, Elasticsearch thường đóng vai trò hệ thống tìm kiếm và phân tích dữ liệu document. Ứng dụng có thể cần cập nhật nhiều document cùng lúc: đơn hàng và trạng thái thanh toán, sản phẩm và tồn kho, hồ sơ khách hàng và lịch sử hoạt động, hoặc hàng nghìn document được tạo từ một event.

Điểm quan trọng là Elasticsearch bảo đảm thao tác ở mức document theo cơ chế riêng, nhưng không cung cấp giao dịch ACID nhiều document giống một relational database. Một request Bulk có thể ghi thành công một số document và thất bại ở những document khác. Các thao tác _update_by_query, _delete_by_query và _reindex cũng không phải một transaction duy nhất có rollback toàn bộ.

Vì vậy, hệ thống cần xác định dữ liệu nào là nguồn sự thật, dữ liệu nào là projection phục vụ tìm kiếm, cách truyền thay đổi sang Elasticsearch và cách phục hồi khi một phần quá trình thất bại.

Sau bài học, bạn có thể:

1. Phân biệt atomicity ở mức document với transaction nhiều document.
2. Hiểu vì sao Bulk API không phải transaction.
3. Kiểm tra từng item trong bulk response và retry có chọn lọc.
4. Dùng optimistic concurrency control với _seq_no và _primary_term.
5. Phân biệt conflict, retry và external versioning.
6. Hiểu refresh visibility và read-after-write trong search.
7. Nhận diện giới hạn của update-by-query, delete-by-query và reindex.
8. Thiết kế Elasticsearch như một read model/projection từ dữ liệu gốc.
9. Dùng transactional outbox hoặc CDC để chuyển thay đổi đáng tin cậy.
10. Xử lý duplicate, event đến sai thứ tự, retry và dead-letter.
11. Chọn denormalization hoặc aggregate document để giảm nhu cầu cập nhật nhiều document.
12. Dùng saga, reconciliation và rebuild để khôi phục tính nhất quán.
13. Tích hợp quy trình với Java/Spring Data Elasticsearch.

Các ví dụ sử dụng Elasticsearch REST API trong Kibana Dev Tools. Những thao tác phụ thuộc phiên bản cluster cần được đối chiếu với tài liệu của phiên bản đang triển khai. Các lệnh lab minh họa cách vận hành, không thay thế transaction của hệ thống dữ liệu gốc.

## 1. Tính đúng đắn trong hệ thống tìm kiếm

### 1.1. Một nghiệp vụ có thể chạm nhiều document

Giả sử người dùng đặt một đơn hàng. Nghiệp vụ có thể cần:
- Tạo document đơn hàng.
- Giảm số lượng tồn kho của sản phẩm.
- Cập nhật tổng doanh thu.
- Ghi nhận thanh toán.
- Cập nhật trạng thái giao hàng.
- Tạo event cho hệ thống thông báo.

Nếu tất cả dữ liệu nằm trong một relational database, ứng dụng có thể dùng một transaction để kiểm tra điều kiện, cập nhật nhiều bảng và commit hoặc rollback cùng nhau.

Nếu các bản ghi được lưu trong nhiều document Elasticsearch, một loạt lệnh index/update không tự trở thành một transaction. Có thể document đơn hàng được ghi thành công nhưng cập nhật tồn kho thất bại. Hệ thống phải biết trạng thái một phần đó và có chiến lược tiếp tục hoặc bù trừ.

### 1.2. Atomicity ở mức document

Elasticsearch xử lý thao tác ghi trên từng document. Một document được thay thế hoặc cập nhật như một đơn vị logic. Với Update API, Elasticsearch đọc phiên bản hiện tại, áp dụng partial document hoặc script rồi index phiên bản mới.

Tuy nhiên, thao tác trên document A và document B là hai thao tác độc lập. Không có transaction bao trùm cả hai để bảo đảm:
- Cả A và B cùng commit.
- Nếu B lỗi thì A tự rollback.
- Các reader không bao giờ quan sát trạng thái chỉ có A mới và B cũ.

Nếu nghiệp vụ cần invariant giữa nhiều thực thể, hãy giữ invariant đó ở hệ thống có transaction phù hợp hoặc thiết kế workflow có trạng thái và bù trừ.

### 1.3. Bulk không phải transaction

Bulk API gom nhiều thao tác trong một HTTP request để giảm overhead và tăng throughput. Nó không cung cấp all-or-nothing semantics.

Ví dụ một bulk request có ba item:
- Item 1 index thành công.
- Item 2 lỗi mapping.
- Item 3 update bị version conflict.

Response có thể báo errors=true, trong khi item 1 vẫn đã được ghi. Elasticsearch không tự hoàn tác item 1 vì item 2 hoặc item 3 thất bại.

```mermaid
flowchart TD
    A["Bulk request: 3 actions"] --> B["Action 1: index"]
    A --> C["Action 2: update"]
    A --> D["Action 3: delete"]
    B --> E["Success"]
    C --> F["Mapping error"]
    D --> G["Success"]
    E --> H["Partial success"]
    F --> H
    G --> H
```

Vì vậy, caller phải kiểm tra response ở cấp request và cấp item. Không được chỉ nhìn HTTP status 200 rồi kết luận toàn bộ batch thành công.

### 1.4. Không có rollback tự động cho nhiều document

Nếu một phần batch đã thành công, các lựa chọn thường là:
- Retry những item thất bại do lỗi tạm thời.
- Sửa dữ liệu hoặc mapping rồi gửi lại item lỗi.
- Ghi nhận trạng thái một phần và tiếp tục workflow.
- Chạy thao tác bù trừ nếu nghiệp vụ yêu cầu.
- Rebuild projection từ nguồn dữ liệu chuẩn nếu trạng thái không thể đối soát an toàn.

Không nên gửi lại toàn bộ batch một cách mù quáng. Một số thao tác có thể không idempotent, ví dụ script tăng counter thêm 1; retry sẽ tăng lần thứ hai.

## 2. Phân biệt các loại bảo đảm

### 2.1. Atomicity, consistency, isolation và durability

ACID là tập thuộc tính transaction quen thuộc trong database:
- Atomicity: toàn bộ transaction thành công hoặc không có thay đổi nào được commit.
- Consistency: transaction giữ các invariant đã định nghĩa.
- Isolation: transaction đồng thời không tạo ra trạng thái trung gian trái quy tắc.
- Durability: thay đổi đã commit được bảo vệ theo cơ chế durability của hệ thống.

Elasticsearch không cung cấp transaction ACID bao trùm nhiều document hoặc nhiều index. Nó có các cơ chế khác để bảo vệ thao tác document, phát hiện xung đột và sao chép dữ liệu.

### 2.2. Những bảo đảm Elasticsearch cung cấp

| Cơ chế | Phạm vi | Ý nghĩa |
|---|---|---|
| Document write | Một document | Ghi một phiên bản document như một đơn vị |
| Optimistic concurrency control | Một document | Phát hiện document đã đổi kể từ lần đọc |
| Bulk API | Nhiều item độc lập | Gom request; mỗi item có kết quả riêng |
| Refresh | Index/search visibility | Làm thay đổi có thể được search nhìn thấy |
| Replication/translog | Shard và cluster | Bảo vệ dữ liệu theo cấu hình cluster |
| Snapshot | Backup/recovery | Tạo bản sao có thể khôi phục |

Không nên suy rộng bảo đảm của một hàng trong bảng thành transaction nhiều document.

### 2.3. Invariant nghiệp vụ phải có chủ sở hữu

Ví dụ invariant: số lượng tồn kho không được âm. Nếu hai request đồng thời cùng đọc số lượng 1 rồi mỗi request bán một sản phẩm, một thiết kế không có transaction hoặc concurrency guard có thể bán vượt tồn kho.

Elasticsearch có thể dùng OCC để bảo vệ cập nhật một document tồn kho khỏi ghi đè lẫn nhau. Nhưng nếu cùng nghiệp vụ còn phải cập nhật document đơn hàng, payment và ledger, OCC ở document tồn kho không tạo transaction cho toàn bộ các document đó.

Hãy xác định hệ thống nào có trách nhiệm bảo vệ invariant. Với giao dịch tiền, tồn kho hoặc trạng thái pháp lý, nguồn dữ liệu chuẩn thường là database nghiệp vụ có transaction; Elasticsearch nhận projection sau đó.

### 2.4. Tính nhất quán cuối cùng

Eventual consistency nghĩa là sau khi nguồn dữ liệu thay đổi, các projection và reader phụ thuộc sẽ hội tụ về trạng thái mới nếu event được xử lý thành công và không còn lỗi chưa giải quyết.

Trong khoảng thời gian đồng bộ:
- Database nguồn có thể đã commit.
- Event có thể đang nằm trong queue.
- Elasticsearch có thể vẫn trả projection cũ.
- Dashboard hoặc search API có thể hiển thị độ trễ cập nhật.

Ứng dụng cần chấp nhận, hiển thị hoặc giảm ảnh hưởng của độ trễ này theo yêu cầu nghiệp vụ.

## 3. Bulk API và xử lý partial failure

### 3.1. Cấu trúc Bulk API

Bulk API dùng NDJSON: mỗi action metadata chiếm một dòng; action có body như index, create hoặc update thường có dòng dữ liệu tiếp theo.

Ví dụ:

```http
POST /_bulk
{"index":{"_index":"orders-search","_id":"order-100"}}
{"order_id":"order-100","status":"created","total":1250000}
{"index":{"_index":"orders-search","_id":"order-101"}}
{"order_id":"order-101","status":"paid","total":890000}
```

Mỗi action độc lập. Một item có thể thành công trong khi item khác thất bại.

### 3.2. Đọc response đúng cách

Response bulk có:
- errors: cho biết có item lỗi hay không.
- items: kết quả từng action theo đúng thứ tự request.
- Status và error detail của từng item.

Caller nên:
1. Kiểm tra HTTP-level error.
2. Đọc errors.
3. Duyệt từng items[].
4. Ghép kết quả với item đầu vào bằng thứ tự hoặc metadata correlation.
5. Phân loại lỗi tạm thời và lỗi vĩnh viễn.
6. Retry riêng item được phép retry.
7. Ghi lại item không thể xử lý để điều tra.

### 3.3. Lỗi tạm thời và lỗi vĩnh viễn

| Nhóm lỗi | Ví dụ | Hành động |
|---|---|---|
| Tạm thời | 429, shard unavailable, 502/503 hoặc timeout | Backoff, jitter, retry có giới hạn |
| Xung đột | 409 version conflict | Đọc lại, so version và quyết định retry |
| Dữ liệu | Field sai kiểu, document thiếu field bắt buộc | Sửa payload hoặc mapping |
| Cấu hình | Index/pipeline/model không tồn tại | Sửa cấu hình, không retry vô hạn |
| Quyền | 401/403 | Sửa credential/role, không retry mù |
| Kích thước | Document/request vượt giới hạn | Chia batch hoặc giảm payload |

Một timeout không luôn chứng minh thao tác chưa được ghi. Nếu client không nhận được response, request có thể đã được xử lý một phần hoặc toàn bộ. Vì vậy retry phải an toàn nhờ ID ổn định và semantics idempotent.

### 3.4. Không retry toàn bộ batch nếu không cần

Giả sử batch có 500 item và chỉ 7 item bị lỗi do 429. Retry cả 500 item:
- Tăng tải cluster.
- Có thể ghi lặp hoặc chạy script nhiều lần.
- Làm tăng latency cho các batch khác.
- Khó xác định trạng thái cuối cùng nếu response tiếp tục bị mất.

Hãy giữ trạng thái theo từng item và retry có chọn lọc. Với lỗi không rõ kết quả do timeout, cần thiết kế idempotency để gửi lại không tạo sai lệch.

### 3.5. Bulk không cung cấp thứ tự nghiệp vụ toàn cục

Các action trong một bulk request được xử lý như các thao tác độc lập. Không dùng thứ tự dòng NDJSON để thay thế transaction hoặc cơ chế khóa nghiệp vụ.

Nếu nhiều action cùng cập nhật một document, cần hiểu concurrency/version semantics và tránh phụ thuộc vào việc action nào chắc chắn chạy trước.

### 3.6. Idempotent indexing

Dùng _id xác định theo khóa nghiệp vụ giúp cùng một lần xử lý ghi vào cùng document:

```http
PUT /orders-search/_doc/order-100
{
  "order_id": "order-100",
  "status": "paid",
  "source_version": 12
}
```

Nếu gửi lại cùng payload và cùng ID, thao tác index sẽ thay thế document đó bằng cùng nội dung logic. Đây thường là cách đơn giản để retry projection.

Ngược lại, thao tác script tăng số lượng:

```http
POST /metrics-search/_update/metric-1
{
  "script": {
    "source": "ctx._source.count += params.delta",
    "params": {
      "delta": 1
    }
  }
}
```

không idempotent nếu chạy lại cùng event. Count sẽ tăng hai lần. Với counter projection, hãy ghi giá trị tuyệt đối từ nguồn hoặc lưu event/version đã áp dụng để loại duplicate.

## 4. Optimistic Concurrency Control

### 4.1. Vấn đề lost update

Hai worker cùng đọc một document có available = 10. Worker A trừ 3, worker B trừ 4. Nếu cả hai ghi lại toàn bộ document dựa trên bản đọc cũ, một kết quả có thể ghi đè kết quả kia.

Đây là lost update.

### 4.2. _seq_no và _primary_term

Elasticsearch gắn sequence number và primary term cho các thao tác ghi trên shard. Khi đọc document, response có thể trả:
- _seq_no: sequence number của phiên bản được đọc.
- _primary_term: primary term của shard tại thời điểm đó.

Client gửi lại hai giá trị này khi cập nhật để yêu cầu thao tác chỉ thành công nếu document vẫn ở phiên bản đã đọc.

### 4.3. Đọc document và lấy concurrency token

```http
GET /orders-search/_doc/order-100
```

Response có thể chứa metadata dạng:

```json
{
  "_index": "orders-search",
  "_id": "order-100",
  "_version": 4,
  "_seq_no": 17,
  "_primary_term": 2,
  "found": true,
  "_source": {
    "order_id": "order-100",
    "status": "created",
    "source_version": 10
  }
}
```

Các con số trong ví dụ chỉ minh họa. Hãy dùng đúng _seq_no và _primary_term nhận được từ response thực tế.

### 4.4. Cập nhật có điều kiện

Dùng token đã đọc:

```http
POST /orders-search/_update/order-100?if_seq_no=17&if_primary_term=2
{
  "doc": {
    "status": "paid"
  }
}
```

Nếu document chưa đổi kể từ lúc đọc, update có thể thành công. Nếu một worker khác đã ghi trước, thao tác trả version conflict (HTTP 409).

Conflict không có nghĩa cluster hỏng. Nó cho biết giả định của client về phiên bản document không còn đúng.

### 4.5. Xử lý conflict

Khi nhận 409:
1. Đọc lại document mới nhất.
2. Kiểm tra trạng thái và version nghiệp vụ.
3. Xác định thao tác có còn hợp lệ không.
4. Tính lại thay đổi dựa trên dữ liệu mới.
5. Gửi update mới với concurrency token mới.

Không tự động retry vô hạn bằng token cũ; token đó đã lỗi thời.

### 4.6. retry_on_conflict

Update API hỗ trợ retry_on_conflict cho một số trường hợp cập nhật đồng thời. Elasticsearch có thể thử lại update sau khi đọc phiên bản mới.

Ví dụ:

```http
POST /inventory-search/_update/product-42?retry_on_conflict=3
{
  "script": {
    "source": "ctx._source.available -= params.quantity",
    "params": {
      "quantity": 1
    }
  }
}
```

Cần thận trọng: script được thực thi lại trên phiên bản mới. Điều đó hữu ích khi phép biến đổi có thể áp dụng lại an toàn, nhưng không thay thế kiểm tra invariant. Nếu available không được âm, script phải kiểm tra điều kiện trước khi trừ và xử lý trường hợp không đủ hàng.

### 4.7. OCC không phải transaction nhiều document

OCC bảo vệ một document khỏi ghi đè dựa trên phiên bản cũ. Nó không khóa hoặc commit các document liên quan cùng lúc.

Ví dụ OCC có thể bảo vệ inventory/product-42, nhưng không bảo đảm orders/order-100 và payments/payment-100 được cập nhật cùng transaction.

## 5. External versioning và event ordering

### 5.1. Vì sao event có thể đến sai thứ tự?

Event được phát từ nhiều producer hoặc đi qua queue có retry. Một event version 12 có thể đến Elasticsearch trước event version 11.

Nếu worker chỉ index theo thứ tự nhận được, event cũ có thể ghi đè projection mới.

### 5.2. Dùng version từ hệ thống nguồn

Nếu database nguồn có revision tăng đơn điệu cho từng aggregate, có thể gửi revision đó làm external version của document Elasticsearch.

Ví dụ ghi version 10:

```http
PUT /orders-search/_doc/order-200?version=10&version_type=external
{
  "order_id": "order-200",
  "status": "created",
  "source_version": 10
}
```

Sau đó ghi version 12:

```http
PUT /orders-search/_doc/order-200?version=12&version_type=external
{
  "order_id": "order-200",
  "status": "paid",
  "source_version": 12
}
```

Nếu event version 11 đến muộn:

```http
PUT /orders-search/_doc/order-200?version=11&version_type=external
{
  "order_id": "order-200",
  "status": "processing",
  "source_version": 11
}
```

Elasticsearch từ chối version cũ vì version 11 không lớn hơn version hiện tại 12. Nhờ vậy event cũ không ghi đè projection mới.

### 5.3. external và external_gte

- external: version mới phải lớn hơn version đang lưu.
- external_gte: version mới phải lớn hơn hoặc bằng version đang lưu.

external_gte có thể hữu ích khi retry cùng revision, nhưng payload khác nhau với cùng version sẽ làm kết quả phụ thuộc thứ tự đến. Chỉ dùng khi nguồn bảo đảm một version luôn đại diện cùng một trạng thái nội dung.

### 5.4. Version nghiệp vụ và _version

source_version trong _source là field nghiệp vụ do ứng dụng quản lý. _version là metadata version của Elasticsearch.

Không nhầm lẫn hai loại:
- Source version giúp sắp thứ tự event và đồng bộ projection.
- Elasticsearch version hỗ trợ cơ chế ghi/concurrency của Elasticsearch.
- _seq_no và _primary_term là token OCC theo shard.

Chọn một quy ước rõ ràng và ghi lại trong event contract.

### 5.5. Version phải tăng theo aggregate

Nếu dùng external version, revision cần tăng theo document/aggregate được cập nhật. Một số sequence toàn cục của hệ thống có thể dùng được nhưng cần bảo đảm tính đơn điệu cho mọi update của cùng document.

Không dùng timestamp millisecond làm version nếu nhiều thay đổi có thể xảy ra trong cùng millisecond hoặc đồng hồ giữa producer lệch nhau.

## 6. Refresh và khả năng đọc sau khi ghi

### 6.1. Ghi thành công chưa đồng nghĩa search thấy ngay

Index request được Elasticsearch xác nhận không có nghĩa search API lập tức nhìn thấy document mới. Search đọc dữ liệu đã được refresh thành searchable segments.

Vì vậy có hai khái niệm:
- Write acknowledgement: thao tác ghi được xác nhận theo cơ chế cluster.
- Search visibility: thay đổi đã xuất hiện trong kết quả search sau refresh.

Một request có thể ghi thành công nhưng truy vấn _search ngay sau đó vẫn chưa thấy document.

### 6.2. GET theo ID và search

GET document theo _id thường là realtime và có thể thấy thay đổi mới trước khi refresh. Search query phụ thuộc refresh để nhìn thấy document.

Ví dụ:

```http
GET /orders-search/_doc/order-100

GET /orders-search/_search
{
  "query": {
    "term": {
      "order_id": "order-100"
    }
  }
}
```

Hai request có thể tạm thời trả kết quả khác nhau ngay sau khi ghi.

### 6.3. refresh=wait_for

Khi cần search nhìn thấy thay đổi trước khi request hoàn tất, có thể dùng:

```http
PUT /orders-search/_doc/order-103?refresh=wait_for
{
  "order_id": "order-103",
  "status": "created"
}
```

wait_for đợi lần refresh tiếp theo làm thay đổi có thể được search nhìn thấy. Nó không tạo transaction, không khóa document khác và không bảo đảm các hệ thống ngoài Elasticsearch đã cập nhật.

### 6.4. refresh=true

refresh=true yêu cầu refresh ngay sau thao tác. Nó có thể làm tăng chi phí và giảm indexing throughput nếu lạm dụng.

Với bulk ingestion lớn, thường nên để refresh theo lịch của index hoặc dùng wait_for có chọn lọc cho luồng cần read-after-write.

### 6.5. Refresh không phải commit transaction

Refresh chỉ điều khiển search visibility. Nó không:
- Biến nhiều document thành một transaction.
- Rollback thao tác đã ghi.
- Đợi database nguồn commit.
- Đảm bảo event trong queue đã được xử lý.
- Thay thế replication, translog hoặc snapshot.

Đừng dùng refresh=wait_for như giải pháp cho dual-write consistency.

## 7. Những API nhiều document không có atomicity

### 7.1. _update_by_query

_update_by_query tìm các document phù hợp rồi cập nhật chúng theo batch. Trong lúc chạy:
- Một số document có thể đã được cập nhật.
- Một số document khác có thể thất bại.
- Document có thể thay đổi sau khi search snapshot được tạo.
- Version conflict có thể xảy ra.
- Task có thể bị hủy hoặc hết thời gian.

Không có rollback toàn bộ nếu một phần update thất bại.

Ví dụ:

```http
POST /orders-search/_update_by_query?conflicts=proceed&wait_for_completion=false
{
  "query": {
    "term": {
      "status": "pending"
    }
  },
  "script": {
    "lang": "painless",
    "source": "ctx._source.status = params.next_status",
    "params": {
      "next_status": "expired"
    }
  }
}
```

Với wait_for_completion=false, response trả task ID để theo dõi. conflicts=proceed cho phép tiếp tục qua version conflicts, nhưng không biến các document conflict thành thành công.

### 7.2. Theo dõi task

```http
GET /_tasks/<task_id>
```

Đọc các thông tin:
- completed.
- total.
- updated.
- version_conflicts.
- failures.
- batches.

Nếu task hoàn tất nhưng có failures hoặc version conflicts, cần đánh giá những document chưa được cập nhật và có kế hoạch xử lý tiếp.

### 7.3. _delete_by_query

Delete By Query cũng tìm document rồi xóa theo batch. Nếu một phần xóa thành công và phần còn lại lỗi, không có rollback tự động khôi phục các document đã xóa.

Trước khi chạy:
- Kiểm tra query bằng _search với cùng filter.
- Ước lượng số document bị ảnh hưởng.
- Xác nhận index/tenant/time range.
- Có snapshot hoặc nguồn phục hồi nếu dữ liệu quan trọng.
- Chạy trên phạm vi nhỏ trước.

### 7.4. _reindex

Reindex sao chép document từ source index sang destination index. Nó không tạo transaction nguyên tử giữa hai index.

Nếu reindex thất bại giữa chừng:
- Destination có thể đã chứa một phần dữ liệu.
- Source vẫn giữ dữ liệu ban đầu.
- Một số document có thể bị conflict hoặc lỗi mapping.
- Các update mới phát sinh trong lúc reindex cần được đồng bộ riêng.

Đối với migration cần chuyển traffic an toàn, tạo index mới, nạp và xác minh, replay thay đổi phát sinh rồi đổi alias. Alias swap là thao tác metadata nguyên tử cho alias, nhưng không làm quá trình reindex trước đó trở thành transaction.

### 7.5. Tasks và cancellation

Các thao tác dài có thể chạy bất đồng bộ và được theo dõi qua Tasks API. Hủy task chỉ dừng công việc còn lại; nó không rollback những document đã được xử lý.

Luôn kiểm tra kết quả cuối cùng và reconciliation sau khi task kết thúc hoặc bị hủy.

## 8. Chọn mô hình dữ liệu để giảm cập nhật nhiều document

### 8.1. Denormalize theo nhu cầu truy vấn

Elasticsearch thường được thiết kế để lưu document có đủ dữ liệu cần cho truy vấn. Ví dụ một order search document có thể chứa:
- Order ID.
- Customer ID và tên hiển thị.
- Danh sách sản phẩm và số lượng.
- Tổng tiền.
- Trạng thái đơn hàng.
- Timestamp.
- Source version.

Khi thông tin sản phẩm đổi, có thể cần cập nhật nhiều order documents nếu tên sản phẩm được denormalize vào mỗi đơn. Đây là trade-off giữa tốc độ truy vấn và chi phí đồng bộ.

### 8.2. Một aggregate document

Nếu dữ liệu có quan hệ chặt chẽ và kích thước giới hạn, lưu một aggregate trong một document có thể giảm nhu cầu transaction nhiều document.

Ví dụ order document chứa các order lines:

```json
{
  "order_id": "order-100",
  "status": "paid",
  "items": [
    {
      "product_id": "product-42",
      "name": "Keyboard",
      "quantity": 2,
      "unit_price": 450000
    },
    {
      "product_id": "product-73",
      "name": "Mouse",
      "quantity": 1,
      "unit_price": 250000
    }
  ],
  "total": 1150000,
  "source_version": 12
}
```

Cập nhật trạng thái và các dòng của một đơn hàng trong cùng document có thể được thực hiện như một thao tác document. Điều này không có nghĩa tồn kho của hai sản phẩm và payment ledger cũng tự động cùng commit.

### 8.3. Nested fields

Mapping nested cho phép truy vấn các object con trong một document theo quan hệ cùng phần tử. Nó không tạo transaction riêng cho từng nested object.

Khi cập nhật một nested item, Elasticsearch vẫn index lại document cha như một đơn vị logic. Điều này hữu ích khi tập con có kích thước hợp lý và thường được đọc cùng aggregate.

### 8.4. Parent-child không phải transaction

Join field và parent-child có thể biểu diễn quan hệ giữa document cha và con trong cùng index, nhưng không cung cấp transaction nhiều document. Child update và parent update vẫn là các thao tác riêng.

Parent-child còn có yêu cầu routing và chi phí truy vấn. Chỉ chọn khi quan hệ và workload thực sự phù hợp.

### 8.5. Khi nào nên tách document?

Tách thành document độc lập khi:
- Dữ liệu con rất lớn hoặc tăng không giới hạn.
- Mỗi phần tử có vòng đời riêng.
- Cần truy vấn độc lập trên phần tử.
- Update một phần tử thường xuyên và không muốn rewrite aggregate lớn.
- Dữ liệu được sở hữu bởi bounded context khác.

Khi tách, chấp nhận rằng các projection có thể cập nhật lệch thời điểm và cần event/version/reconciliation.

## 9. Dữ liệu gốc và Elasticsearch projection

### 9.1. Xác định source of truth

Trong nhiều hệ thống, relational database hoặc domain service là nguồn dữ liệu chuẩn. Elasticsearch là read model được xây dựng để tìm kiếm, lọc, aggregation và hiển thị.

Ví dụ:
- Database quản lý đơn hàng, payment và inventory.
- Outbox/CDC phát thay đổi đã commit.
- Worker xây document tìm kiếm order trong Elasticsearch.
- Search API đọc Elasticsearch.
- Lệnh nghiệp vụ quan trọng vẫn kiểm tra database nguồn.

Khi Elasticsearch mất index, projection có thể được rebuild từ nguồn chuẩn.

### 9.2. Vì sao không dual-write tùy tiện?

Một cách dễ viết nhưng rủi ro:

1. Ghi order vào database.
2. Ghi order vào Elasticsearch.
3. Trả response thành công.

Nếu bước 1 commit nhưng bước 2 lỗi, hai hệ thống lệch nhau. Nếu đảo thứ tự, Elasticsearch có thể ghi thành công nhưng database rollback. Không có transaction phân tán tự động giữa hai hệ thống chỉ vì hai lệnh nằm trong cùng method Java.

### 9.3. Transactional outbox

Transactional outbox giải quyết khoảng trống giữa database commit và publish event:
1. Trong một database transaction, cập nhật domain tables.
2. Cùng transaction đó, thêm một record vào outbox.
3. Commit database transaction.
4. Publisher đọc outbox và gửi event tới message broker.
5. Consumer nhận event và cập nhật Elasticsearch.
6. Đánh dấu event đã publish/processed theo cơ chế retry.

```mermaid
flowchart TD
    A["Business command"] --> B["Database transaction"]
    B --> C["Update domain tables"]
    B --> D["Insert outbox event"]
    C --> E["Commit"]
    D --> E
    E --> F["Outbox publisher"]
    F --> G["Message broker"]
    G --> H["Projection consumer"]
    H --> I["Elasticsearch document"]
    H --> J["Retry / dead-letter"]
```

Domain update và outbox record được commit cùng nhau trong database. Elasticsearch được cập nhật bất đồng bộ sau đó. Đây là eventual consistency có thể phục hồi, không phải distributed transaction.

### 9.4. CDC

Change Data Capture có thể đọc transaction log của database để phát thay đổi. CDC giảm nhu cầu tự polling outbox, nhưng consumer vẫn cần:
- Xử lý duplicate.
- Giữ thứ tự theo key/aggregate khi cần.
- Retry khi Elasticsearch lỗi.
- Ghi nhận offset/checkpoint.
- Reconcile khi projection lệch.

CDC không tự làm Elasticsearch thành source of truth.

### 9.5. Event contract

Event nên chứa đủ thông tin để consumer xây projection mà không phải đoán:
- event_id: ID duy nhất của event.
- aggregate_id: ID thực thể/aggregate.
- aggregate_version: version tăng theo aggregate.
- event_type: loại thay đổi.
- occurred_at: thời điểm nghiệp vụ.
- Payload hoặc dữ liệu cần thiết để dựng projection.
- Schema/event version.

Nếu event chỉ mang delta, consumer cần xử lý đúng thứ tự và không được áp dụng cùng delta hai lần. Nếu event mang snapshot trạng thái đầy đủ, consumer có thể index lại document theo version dễ idempotent hơn.

### 9.6. Projection có thể rebuild

Projection nên có thể tạo lại từ nguồn chuẩn hoặc event log đủ đầy. Điều đó cho phép:
- Sửa mapping.
- Thêm field tìm kiếm.
- Đổi analyzer.
- Thay cách denormalize.
- Phục hồi index bị xóa hoặc hỏng logic.
- Đối soát sau một giai đoạn consumer lỗi.

Không để dữ liệu duy nhất của nghiệp vụ quan trọng chỉ tồn tại trong Elasticsearch nếu hệ thống cần transaction nhiều thực thể.

## 10. Idempotency, duplicate và event ordering

### 10.1. At-least-once delivery

Queue và outbox publisher thường ưu tiên at-least-once delivery: event có thể được gửi lại nếu publisher không nhận được xác nhận hoặc consumer lỗi sau khi xử lý nhưng trước khi commit offset/ack.

Consumer phải coi duplicate là tình huống bình thường.

### 10.2. Idempotent projection

Một projection handler idempotent có thể chạy lại cùng event mà không tạo sai lệch.

Cách thường dùng:
- Dùng aggregate ID làm Elasticsearch _id.
- Ghi trạng thái đầy đủ từ event snapshot.
- Lưu source_version.
- Từ chối event có version cũ hơn.
- Dùng event ID để trace và deduplicate khi cần.
- Tránh script cộng/trừ delta nếu không có event deduplication.

### 10.3. Event snapshot và event delta

Snapshot event:

```json
{
  "event_id": "evt-10012",
  "aggregate_id": "order-100",
  "aggregate_version": 12,
  "event_type": "OrderUpdated",
  "payload": {
    "status": "paid",
    "total": 1150000
  }
}
```

Consumer có thể dựng lại trạng thái hiện tại của order document từ payload đầy đủ.

Delta event:

```json
{
  "event_id": "evt-10013",
  "aggregate_id": "inventory-product-42",
  "aggregate_version": 8,
  "event_type": "StockReserved",
  "payload": {
    "quantity_delta": -2
  }
}
```

Delta cần thứ tự và deduplication chính xác. Nếu event được áp dụng hai lần, tồn kho có thể bị trừ hai lần.

### 10.4. Kiểm soát thứ tự theo aggregate

Có thể partition message broker theo aggregate_id để event của cùng aggregate được xử lý tuần tự trong một partition. Tuy nhiên, consumer vẫn nên kiểm tra aggregate_version, vì replay, retry hoặc nhiều luồng xử lý có thể tạo tình huống bất ngờ.

### 10.5. Ghi external version vào Elasticsearch

Với snapshot event, có thể dùng aggregate_version làm external version:

```http
PUT /orders-search/_doc/order-100?version=12&version_type=external
{
  "order_id": "order-100",
  "status": "paid",
  "total": 1150000,
  "source_version": 12,
  "last_event_id": "evt-10012"
}
```

Nếu event version 11 đến sau version 12, Elasticsearch từ chối ghi cũ. Consumer cần phân loại version conflict là event stale/duplicate hoặc xung đột cần điều tra, không tự động coi mọi 409 là lỗi hệ thống.

### 10.6. Delete event và tombstone

Khi nguồn xóa entity, event delete cần mang aggregate ID và version. Nếu chỉ xóa document theo ID mà không giữ dấu vết version, một event update cũ đến muộn có thể tạo lại document đã xóa.

Có thể dùng tombstone document trong projection hoặc lưu deletion/version registry để từ chối event cũ. Khi dùng Elasticsearch delete API, hiểu rằng metadata version của deleted document có giới hạn retention; không dựa vào delete tombstone nội bộ như một kho lịch sử vĩnh viễn.

## 11. Saga và thao tác bù trừ

### 11.1. Khi workflow đi qua nhiều hệ thống

Một quy trình đặt hàng có thể bao gồm:
1. Tạo order.
2. Reserve inventory.
3. Authorize payment.
4. Xác nhận order.
5. Gửi event để cập nhật Elasticsearch.

Nếu bước payment thất bại sau khi inventory đã reserve, workflow cần hành động bù trừ như release inventory. Đây là saga: một chuỗi local transactions cùng các compensating actions.

### 11.2. Elasticsearch thường là projection cuối luồng

Trong ví dụ này, Elasticsearch nhận event sau khi trạng thái nghiệp vụ đã được quyết định. Nếu consumer lỗi, retry/rebuild projection thường hợp lý hơn việc rollback payment hoặc inventory chỉ vì search index chậm.

Không nên dùng Elasticsearch projection để quyết định một invariant tài chính quan trọng nếu database nguồn mới là nơi quản lý giao dịch.

### 11.3. Compensating action không phải rollback vật lý

Một compensation là nghiệp vụ ngược tương ứng, ví dụ:
- Reserve stock → release stock.
- Authorize payment → void authorization.
- Create shipment → cancel shipment nếu carrier cho phép.

Compensation có thể thất bại hoặc không hoàn tác hoàn toàn tác động đã xảy ra. Saga cần trạng thái, retry, timeout và xử lý thủ công cho trường hợp không thể tự phục hồi.

### 11.4. Trạng thái workflow

Nên lưu trạng thái saga/workflow trong hệ thống điều phối:
- PENDING.
- INVENTORY_RESERVED.
- PAYMENT_AUTHORIZED.
- COMPLETED.
- COMPENSATING.
- FAILED_REQUIRES_ACTION.

Elasticsearch có thể index trạng thái này để tìm kiếm/quan sát, nhưng state machine chuẩn nên nằm trong hệ thống có quyền sở hữu workflow.

## 12. Reconciliation và rebuild projection

### 12.1. Vì sao cần reconciliation?

Ngay cả khi dùng outbox/CDC, vẫn có thể có:
- Consumer bug.
- Event schema incompatibility.
- Mapping conflict.
- Dead-letter chưa được xử lý.
- Event ordering sai.
- Projection bị xóa thủ công.
- Index migration bỏ sót thay đổi.

Reconciliation so sánh nguồn chuẩn với projection để phát hiện sai lệch.

### 12.2. Đối soát theo version và hash

Có thể lưu trong Elasticsearch:
- source_version.
- source_updated_at.
- projection_hash.
- last_event_id.

Job đối soát đọc source record và so sánh version/hash với projection. Nếu lệch:
- Rebuild document từ trạng thái nguồn hiện tại.
- Đưa ID vào repair queue.
- Ghi audit kết quả.
- Đếm số document đã sửa và lỗi còn lại.

Không nhất thiết so sánh toàn bộ payload trong mỗi chu kỳ; có thể dùng partition, watermark hoặc hash để giảm tải.

### 12.3. Full rebuild

Khi projection schema thay đổi lớn:
1. Tạo index generation mới với mapping mới.
2. Chụp snapshot/watermark của nguồn hoặc event log.
3. Đọc dữ liệu nguồn và dựng projection.
4. Replay event phát sinh sau watermark.
5. Đối soát count/version/hash.
6. Chuyển alias đọc sang index mới.
7. Giữ index cũ trong thời gian rollback.
8. Dọn index cũ khi cutover ổn định.

```mermaid
flowchart TD
    A["Source of truth + event log"] --> B["Build index-v2"]
    B --> C["Replay events after watermark"]
    C --> D["Reconcile count/version/hash"]
    D --> E["Atomic alias switch"]
    E --> F["Read traffic uses v2"]
    E --> G["Keep v1 for rollback"]
```

Alias switch thay đổi đích đọc trong một thao tác metadata. Nó không đồng bộ write tự động; event mới vẫn phải được gửi tới generation đang build cho tới khi cutover hoàn tất.

### 12.4. Backfill và live updates

Nếu vừa backfill vừa xử lý event live, cần tránh event cũ ghi đè snapshot mới. Dùng source version hoặc watermark để quyết định bản nào thắng.

Một cách:
- Backfill ghi snapshot version hiện tại.
- Consumer replay event với version lớn hơn.
- External versioning từ chối event cũ hơn.
- Đối soát sau replay.

Không dựa vào thời điểm request đến Elasticsearch để quyết định bản ghi nào mới hơn.

## 13. Kiểm thử tính đúng đắn

### 13.1. Kiểm thử từng lớp

Nên kiểm tra:
- Domain transaction ở database nguồn.
- Outbox event được tạo cùng transaction.
- Publisher retry không làm mất event.
- Consumer chịu duplicate.
- Event cũ không ghi đè event mới.
- Bulk partial failure được phân loại.
- Mapping conflict được đưa vào xử lý.
- Search visibility phù hợp với SLA.
- Reconciliation sửa được projection lệch.

### 13.2. Fault injection

Chủ động mô phỏng:
- Elasticsearch unavailable sau khi database commit.
- Bulk response có một item lỗi.
- Consumer bị dừng sau index nhưng trước ack.
- Duplicate event.
- Event version 11 đến sau version 12.
- Mapping mới không tương thích payload.
- Reindex task bị cancel.
- Alias cutover trong khi có event mới.

Kiểm thử phục hồi quan trọng hơn chỉ kiểm tra đường đi thành công.

### 13.3. Metrics cần theo dõi

| Metric | Ý nghĩa |
|---|---|
| Outbox backlog | Số event đang chờ publish |
| Consumer lag | Độ trễ xử lý event |
| Projection lag | Chênh lệch thời gian giữa nguồn và Elasticsearch |
| Bulk item failure rate | Tỷ lệ item lỗi trong bulk |
| Version conflict count | Số update bị conflict |
| Retry count | Số lần retry |
| Dead-letter count | Event không thể xử lý tự động |
| Reconciliation mismatch | Số projection sai version/hash |
| Reindex task failures | Số document/task migration lỗi |

### 13.4. Correlation và audit

Mỗi thao tác nên có correlation ID, event ID, aggregate ID, source version và Elasticsearch document ID. Nhờ đó có thể lần theo một thay đổi từ command, database transaction, outbox, broker, consumer đến projection.

Không log payload nhạy cảm nếu không cần; lưu metadata trace đủ để điều tra.

## 14. Thực hành: Bulk partial failure, OCC và external version

Bài lab dùng Kibana Dev Tools Console. Tạo index riêng correctness-orders-009. Nếu tên đã tồn tại, chọn tên khác và thay nhất quán trong mọi request. Không xóa index đang có dữ liệu của hệ thống khác.

### 14.1. Tạo index và mapping

```http
PUT /correctness-orders-009
{
  "mappings": {
    "properties": {
      "order_id": { "type": "keyword" },
      "customer_id": { "type": "keyword" },
      "status": { "type": "keyword" },
      "total": { "type": "double" },
      "source_version": { "type": "long" },
      "last_event_id": { "type": "keyword" },
      "updated_at": { "type": "date" },
      "items": {
        "type": "nested",
        "properties": {
          "product_id": { "type": "keyword" },
          "quantity": { "type": "integer" },
          "unit_price": { "type": "double" }
        }
      }
    }
  }
}
```

Mapping khai báo kiểu tường minh để các ví dụ số và date không phụ thuộc dynamic mapping.

### 14.2. T01 — Index một document

```http
PUT /correctness-orders-009/_doc/order-100
{
  "order_id": "order-100",
  "customer_id": "customer-7",
  "status": "created",
  "total": 1150000,
  "source_version": 10,
  "last_event_id": "evt-10010",
  "updated_at": "2026-11-29T10:00:00Z",
  "items": [
    {
      "product_id": "product-42",
      "quantity": 2,
      "unit_price": 450000
    },
    {
      "product_id": "product-73",
      "quantity": 1,
      "unit_price": 250000
    }
  ]
}
```

Đọc document:

```http
GET /correctness-orders-009/_doc/order-100
```

Ghi lại _seq_no và _primary_term trong response để dùng ở T03.

### 14.3. T02 — Bulk với một item lỗi

```http
POST /correctness-orders-009/_bulk
{"index":{"_id":"order-101"}}
{"order_id":"order-101","customer_id":"customer-8","status":"paid","total":890000,"source_version":1}
{"index":{"_id":"order-102"}}
{"order_id":"order-102","customer_id":"customer-9","status":"paid","total":"not-a-number","source_version":1}
{"index":{"_id":"order-103"}}
{"order_id":"order-103","customer_id":"customer-10","status":"pending","total":320000,"source_version":1}
```

Expected:
- order-101 được index.
- order-102 thất bại vì total không chuyển được sang double.
- order-103 được index.
- Bulk response có errors=true.

Kiểm tra từng items[]; không giả định toàn bộ batch rollback.

### 14.4. T03 — Cập nhật bằng OCC

Đọc lại document để lấy concurrency token:

```http
GET /correctness-orders-009/_doc/order-100
```

Giả sử response hiện tại có _seq_no: 17 và _primary_term: 2, gửi:

```http
POST /correctness-orders-009/_update/order-100?if_seq_no=17&if_primary_term=2
{
  "doc": {
    "status": "paid",
    "source_version": 11,
    "last_event_id": "evt-10011"
  }
}
```

Thay số giả định bằng token thực tế của document. Nếu update thành công, thử gửi lại cùng request với token cũ; Elasticsearch phải trả version conflict vì document đã đổi.

### 14.5. T04 — Đọc lại và quan sát refresh

Đọc theo ID:

```http
GET /correctness-orders-009/_doc/order-100
```

Sau đó search:

```http
GET /correctness-orders-009/_search
{
  "query": {
    "term": {
      "order_id": "order-100"
    }
  }
}
```

Tùy thời điểm refresh, search có thể chưa thấy thay đổi mới ngay lập tức. Để chờ search visibility trong thao tác lab tiếp theo, dùng refresh=wait_for:

```http
PUT /correctness-orders-009/_doc/order-104?refresh=wait_for
{
  "order_id": "order-104",
  "customer_id": "customer-11",
  "status": "created",
  "total": 500000,
  "source_version": 1
}
```

Search sau khi request hoàn tất phải thấy document mới. Đây là visibility guarantee cho thao tác đó, không phải transaction nhiều document.

### 14.6. T05 — External version và event đến sai thứ tự

Ghi snapshot version 10:

```http
PUT /correctness-orders-009/_doc/order-200?version=10&version_type=external
{
  "order_id": "order-200",
  "status": "created",
  "source_version": 10,
  "last_event_id": "evt-20010"
}
```

Ghi version 12:

```http
PUT /correctness-orders-009/_doc/order-200?version=12&version_type=external
{
  "order_id": "order-200",
  "status": "paid",
  "source_version": 12,
  "last_event_id": "evt-20012"
}
```

Thử ghi version 11 đến muộn:

```http
PUT /correctness-orders-009/_doc/order-200?version=11&version_type=external
{
  "order_id": "order-200",
  "status": "processing",
  "source_version": 11,
  "last_event_id": "evt-20011"
}
```

Expected: version 11 bị từ chối; document vẫn ở version 12. Đọc lại bằng GET để xác nhận.

### 14.7. T06 — Update by query là thao tác nhiều document

Chạy update bất đồng bộ trên một tập nhỏ:

```http
POST /correctness-orders-009/_update_by_query?conflicts=proceed&wait_for_completion=false
{
  "query": {
    "term": {
      "status": "pending"
    }
  },
  "script": {
    "lang": "painless",
    "source": "ctx._source.status = params.next_status",
    "params": {
      "next_status": "expired"
    }
  }
}
```

Lấy task ID từ response rồi kiểm tra:

```http
GET /_tasks/<task_id>
```

Quan sát updated, version_conflicts và failures. Nếu một số document không cập nhật, cần xử lý phần còn lại; không có rollback tự động cho document đã đổi.

### 14.8. T07 — Kiểm tra source version và projection

```http
GET /correctness-orders-009/_search
{
  "size": 20,
  "sort": [
    { "order_id": "asc" }
  ],
  "_source": [
    "order_id",
    "status",
    "source_version",
    "last_event_id",
    "total"
  ]
}
```

Đối chiếu version và event ID với nguồn dữ liệu chuẩn của lab. Trong hệ thống thật, consumer nên log correlation/event ID và có job reconciliation để sửa document sai lệch.

### 14.9. T08 — Kiểm tra mapping

```http
GET /correctness-orders-009/_mapping
```

Xác nhận:
- total là double.
- source_version là long.
- updated_at là date.
- items là nested.
- Các field dùng để filter/sort có kiểu phù hợp.

### 14.10. Bảng kết quả lab

| Test | Mục tiêu | Kết quả cần xác nhận |
|---|---|---|
| T01 | Index document | Có _seq_no và _primary_term |
| T02 | Bulk partial failure | Item hợp lệ thành công, item sai mapping thất bại |
| T03 | OCC | Token cũ trả 409 |
| T04 | Refresh visibility | GET và search có thể khác thời điểm; wait_for chờ refresh |
| T05 | External version | Version cũ không ghi đè version mới |
| T06 | Update by query | Theo dõi task và partial results |
| T07 | Projection version | Đối chiếu source version/event ID |
| T08 | Mapping | Field có kiểu tường minh |

## 15. Tích hợp Java / Spring Data Elasticsearch

Trong Java, nên tách command xử lý nghiệp vụ khỏi projection consumer. Command service cập nhật nguồn dữ liệu chuẩn và outbox trong transaction. Consumer chịu trách nhiệm ghi projection Elasticsearch.

### 15.1. Luồng xử lý đề xuất

- OrderCommandService: xác thực và thực hiện transaction nghiệp vụ.
- OrderRepository: cập nhật order/inventory/payment theo transaction của database nguồn.
- OutboxRepository: ghi event trong cùng transaction.
- OutboxPublisher: chuyển event sang broker.
- OrderProjectionConsumer: nhận event và dựng search document.
- ElasticsearchOrderRepository: index document bằng ID/version ổn định.
- ProjectionReconciliationJob: phát hiện và sửa sai lệch.

Không đặt hai lệnh ghi database và Elasticsearch trong một method rồi coi chúng là một transaction ACID.

### 15.2. Event DTO

Một event có thể chứa:

```java
public record OrderUpdatedEvent(
    String eventId,
    String orderId,
    long aggregateVersion,
    Instant occurredAt,
    String status,
    BigDecimal total
) {}
```

Đây là ví dụ rút gọn. Production cần schema version, tenant/security metadata nếu cần và quy tắc tương thích event.

### 15.3. Consumer idempotent

Pseudo flow:

```java
void handle(OrderUpdatedEvent event) {
    OrderSearchDocument document =
        projectionMapper.fromSnapshot(event);

    elasticsearchClient.index(request -> request
        .index("orders-search")
        .id(event.orderId())
        .version(event.aggregateVersion())
        .versionType(VersionType.External)
        .document(document)
    );
}
```

Ví dụ dùng snapshot đầy đủ cho projection. Nếu Elasticsearch báo version conflict, consumer cần phân biệt event cũ/duplicate với tình huống version không nhất quán cần điều tra.

Tên enum và builder phụ thuộc phiên bản Elasticsearch Java API Client. Đây là pseudo code định hướng; kiểm tra compile theo dependency thực tế.

### 15.4. Outbox trong transaction nguồn

Pseudo flow Spring:

```java
@Transactional
public void markOrderPaid(String orderId) {
    Order order = orderRepository.findForUpdate(orderId);

    order.markPaid();
    orderRepository.save(order);

    outboxRepository.save(
        OrderUpdatedEvent.from(order)
    );
}
```

Domain update và outbox record cùng commit hoặc rollback trong database transaction. Publisher gửi event sau commit. Nếu publisher gửi thành công nhưng chưa đánh dấu outbox đã publish do crash, event có thể được gửi lại; consumer phải idempotent.

### 15.5. Bulk indexing từ consumer

Khi xử lý nhiều event, consumer có thể gom document thành bulk request. Cần:
- Dùng ID xác định.
- Gửi source version.
- Kiểm tra từng bulk item.
- Retry lỗi tạm thời.
- Đưa lỗi dữ liệu vào dead-letter.
- Chỉ ack message theo semantics của broker sau khi đã lưu trạng thái xử lý phù hợp.

Nếu bulk có item thành công và item thất bại, không ack toàn batch như thể tất cả đã thành công trừ khi trạng thái item lỗi đã được lưu để retry riêng.

### 15.6. Integration tests cần có

- Database transaction rollback thì outbox record cũng rollback.
- Database commit nhưng Elasticsearch unavailable: event vẫn còn để retry.
- Publisher gửi duplicate không làm projection sai.
- Event cũ đến sau event mới không ghi đè.
- Bulk partial failure được phát hiện theo item.
- OCC conflict được xử lý theo business rule.
- Search visibility đáp ứng SLA sau khi projection index.
- Reconciliation sửa document thiếu hoặc sai version.
- Reindex/rebuild không làm mất event phát sinh trong lúc chạy.
- Saga compensation cập nhật nguồn chuẩn và projection sau đó hội tụ.

## 16. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Một số document thiếu sau bulk | Bulk có partial failures | Kiểm tra errors và từng items[] |
| Retry làm counter tăng gấp đôi | Script delta không idempotent | Dùng snapshot tuyệt đối hoặc dedupe event |
| Update bị ghi đè | Lost update do đọc/ghi không OCC | Dùng _seq_no và _primary_term |
| 409 liên tục | Nhiều writer hoặc token stale | Đọc lại, tính lại và giới hạn retry |
| Event cũ ghi đè trạng thái mới | Không kiểm tra aggregate version | Dùng external version hoặc version guard |
| GET thấy mới nhưng search chưa thấy | Chưa refresh | Dùng refresh=wait_for khi thật sự cần |
| Bulk trả HTTP 200 nhưng dữ liệu thiếu | Item-level errors | Duyệt response từng item |
| Update by query chỉ sửa một phần | Conflict/task failure | Kiểm tra task result và chạy repair có kiểm soát |
| Reindex thiếu update mới | Event phát sinh trong lúc migration | Capture/replay change log trước cutover |
| Database và Elasticsearch lệch | Dual-write không có outbox/CDC | Dùng transactional outbox hoặc CDC |
| Consumer xử lý lặp | At-least-once delivery | Idempotent projection và event ID |
| Delete rồi event cũ tạo lại document | Không có tombstone/version guard | Giữ deletion version và từ chối event stale |
| Projection không thể rebuild | Elasticsearch đang giữ dữ liệu duy nhất | Xác định source of truth và lưu event/source bền vững |
| Saga bị kẹt | Compensation lỗi hoặc timeout | Theo dõi workflow state và có manual recovery |
| Nested document quá lớn | Aggregate không có giới hạn | Tách child documents và chấp nhận eventual consistency |

### Checklist thiết kế tính đúng đắn

```text
[ ] Đã xác định source of truth cho từng loại dữ liệu?
[ ] Invariant nghiệp vụ được bảo vệ trong hệ thống có transaction phù hợp?
[ ] Không coi Bulk API là transaction all-or-nothing?
[ ] Caller kiểm tra HTTP status, errors và từng bulk item?
[ ] Retry chỉ áp dụng cho lỗi phù hợp và có backoff?
[ ] Retry không làm chạy lặp side effect?
[ ] Có deterministic document ID và event ID?
[ ] Có source/aggregate version để chống event cũ?
[ ] Dùng OCC cho cập nhật dựa trên document đã đọc?
[ ] Hiểu refresh visibility khác write acknowledgement?
[ ] Không giả định update-by-query/delete-by-query/reindex có rollback toàn bộ?
[ ] Có outbox hoặc CDC cho database-to-Elasticsearch projection?
[ ] Consumer xử lý duplicate và event ordering?
[ ] Có dead-letter và quy trình replay?
[ ] Projection có thể rebuild từ nguồn chuẩn?
[ ] Có reconciliation theo version/hash?
[ ] Migration có watermark, replay và alias cutover?
[ ] Có metrics về lag, retry, conflict và partial failures?
```

## 17. Câu hỏi tự kiểm tra

1. Elasticsearch bảo đảm atomicity ở phạm vi nào?
2. Vì sao Bulk API không phải transaction nhiều document?
3. Response bulk cần được kiểm tra ở những cấp nào?
4. Vì sao không nên retry toàn bộ batch một cách mù quáng?
5. Lost update xảy ra khi nào?
6. _seq_no và _primary_term được dùng để làm gì?
7. HTTP 409 trong OCC có ý nghĩa gì?
8. retry_on_conflict khác việc client tự đọc lại và tính lại như thế nào?
9. OCC một document có bảo vệ hai document cùng lúc không?
10. external khác external_gte ở điểm nào?
11. Vì sao event version 11 đến sau version 12 có thể gây lỗi?
12. Write acknowledgement khác search visibility như thế nào?
13. refresh=wait_for có tạo transaction không?
14. Vì sao update-by-query có thể để lại kết quả một phần?
15. Reindex có tự đồng bộ các write mới phát sinh trong lúc chạy không?
16. Khi nào nên denormalize dữ liệu vào một aggregate document?
17. Transactional outbox giải quyết vấn đề dual-write như thế nào?
18. Vì sao consumer phải idempotent?
19. Saga và compensation dùng khi nào?
20. Reconciliation và full rebuild giúp khôi phục projection ra sao?

**Đáp án định hướng:**

1. Ở mức thao tác document, không phải transaction nhiều document.
2. Mỗi item được xử lý độc lập và có thể thành công/thất bại riêng.
3. HTTP-level response, errors và từng phần tử items[].
4. Vì item đã thành công có thể bị ghi lại hoặc side effect bị áp dụng hai lần.
5. Hai writer cùng đọc phiên bản cũ rồi ghi đè kết quả của nhau.
6. Xác nhận document chưa đổi kể từ lúc client đọc.
7. Concurrency token không còn khớp với phiên bản hiện tại.
8. retry_on_conflict retry update nội bộ; client tự retry có thể đọc lại và áp dụng business rule mới.
9. Không; OCC chỉ bảo vệ document mục tiêu.
10. external yêu cầu version lớn hơn; external_gte cho phép bằng hoặc lớn hơn.
11. Event cũ có thể ghi đè trạng thái mới nếu không có version guard.
12. Write được xác nhận không đồng nghĩa search đã nhìn thấy thay đổi.
13. Không; nó chỉ đợi refresh để search visibility.
14. Vì xử lý theo batch và không có rollback toàn bộ.
15. Không; cần capture/replay thay đổi đồng thời.
16. Khi aggregate có kích thước giới hạn và thường được đọc/cập nhật cùng nhau.
17. Domain update và outbox event được commit trong cùng database transaction.
18. Vì message có thể được giao lại.
19. Khi workflow đi qua nhiều local transaction/hệ thống cần hành động bù trừ.
20. Chúng phát hiện projection lệch và dựng lại từ source of truth hoặc event log.

## 18. Ghi nhớ

**Elasticsearch xử lý thao tác ghi ở mức document; Bulk API chỉ gom nhiều thao tác chứ không tạo transaction nhiều document.** Hãy kiểm tra từng bulk item, dùng deterministic ID và thiết kế retry idempotent. _seq_no cùng _primary_term giúp phát hiện lost update ở một document; external version giúp projection từ chối event cũ. Refresh điều khiển thời điểm search nhìn thấy dữ liệu, không phải transaction commit.

Với nghiệp vụ có invariant giữa nhiều thực thể, giữ dữ liệu chuẩn và transaction ở database/domain service phù hợp. Dùng transactional outbox hoặc CDC để chuyển thay đổi sang Elasticsearch, thiết kế consumer chống duplicate và sai thứ tự, theo dõi partial failure, dead-letter và projection lag. Denormalize aggregate khi kích thước hợp lý; dùng saga cho workflow nhiều hệ thống; dùng reconciliation và rebuild để đưa projection về đúng trạng thái. Trong Java/Spring Data Elasticsearch, tách command transaction khỏi projection consumer và coi Elasticsearch là read model có thể tái tạo từ dữ liệu gốc.

