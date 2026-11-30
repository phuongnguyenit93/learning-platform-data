# Tính lũy đẳng của thao tác nạp, cập nhật và xóa

**Chương:** Tính đúng đắn  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Phạm vi:** Thiết kế thao tác ghi có thể retry an toàn trong Elasticsearch; phân biệt index/create/update/delete; dùng deterministic document ID, idempotency key và external versioning; kiểm soát ghi đồng thời bằng optimistic concurrency control; xử lý Bulk API, update_by_query, delete_by_query và ingest pipeline; xây dựng consumer Java/Spring có khả năng chịu duplicate delivery.

## 1. Vì sao tính lũy đẳng quan trọng?

Elasticsearch thường nằm sau một message broker, CDC connector, batch importer hoặc service đồng bộ dữ liệu. Những hệ thống này có thể gửi lại một thao tác khi gặp timeout, mất kết nối hoặc không nhận được response.

Một tình huống phổ biến:

1. Ứng dụng gửi yêu cầu index một document.
2. Primary shard ghi document thành công.
3. Response bị mất trên đường truyền.
4. Ứng dụng không biết thao tác đã thành công hay chưa.
5. Ứng dụng retry cùng yêu cầu.
6. Nếu retry tạo document mới hoặc chạy lại một phép cộng, dữ liệu có thể bị trùng hoặc sai.

Đây là vấn đề của hệ thống phân tán: client không thể luôn phân biệt request chưa tới server với request đã được xử lý nhưng response bị mất.

**Idempotency (tính lũy đẳng)** là thuộc tính cho phép thực hiện cùng một thao tác nhiều lần mà trạng thái cuối cùng vẫn giống như thực hiện một lần.

Với trạng thái document `S` và thao tác `f`, tính lũy đẳng có thể biểu diễn:

\[
f(f(S)) = f(S)
\]

Trong bài này, `f` là thao tác áp dụng cùng một ý định nghiệp vụ lên document. Nếu gửi lại cùng thao tác mà trạng thái document tiếp tục thay đổi, thao tác đó không lũy đẳng.

Ví dụ:

- Gán `status = "paid"` nhiều lần: trạng thái cuối vẫn là paid.
- Tăng `counter = counter + 1` nhiều lần: counter tiếp tục tăng.
- Ghi đè document có ID ổn định bằng cùng payload: source cuối cùng giống nhau.
- Gửi document với ID tự sinh nhiều lần: tạo nhiều document khác nhau.

Tính lũy đẳng giúp xây dựng consumer theo mô hình at-least-once delivery: message có thể được giao nhiều lần, nhưng consumer vẫn hội tụ về trạng thái đúng.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích idempotency và vì sao retry tạo duplicate hoặc double-apply.
- Phân biệt idempotent state với việc request không tạo thêm side effect.
- Chọn document ID ổn định theo entity hoặc event.
- Phân biệt Index API, Create API, Update API và Delete API.
- Thiết kế partial update, upsert và scripted update có thể retry.
- Dùng optimistic concurrency control với `_seq_no` và `_primary_term`.
- Dùng external versioning khi nguồn dữ liệu có version tăng đơn điệu.
- Xử lý Bulk API theo từng item và retry có chọn lọc.
- Kiểm soát update_by_query và delete_by_query khi có version conflict.
- Nhận diện ingest pipeline hoặc script làm mất tính lũy đẳng.
- Thiết kế event deduplication, outbox và consumer Java/Spring.
- Kiểm thử duplicate delivery, timeout, concurrent update và partial failure.

## 2. Idempotent state khác exactly-once delivery

Idempotency không có nghĩa message chỉ được gửi một lần. Một message broker có thể giao cùng event nhiều lần, và client có thể retry sau timeout. Mục tiêu là mỗi lần nhận lại cùng một ý định không làm sai trạng thái.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| At-most-once delivery | Message có thể mất nhưng không giao lại | Consumer xác nhận trước khi xử lý |
| At-least-once delivery | Message được giao lại cho tới khi xác nhận | Consumer có thể nhận duplicate |
| Exactly-once effect | Hiệu ứng nghiệp vụ chỉ được áp dụng một lần | Event ID được deduplicate |
| Idempotent operation | Gửi lại cùng thao tác không đổi trạng thái cuối | Gán cùng status |
| Deduplication | Nhận diện event đã xử lý | Lưu event_id đã áp dụng |

Không nên tuyên bố hệ thống có exactly-once chỉ vì Elasticsearch có document ID. Cần xác định:
- Event nào được xem là cùng một event?
- ID nào đại diện cho event hoặc entity?
- Event version được tạo ở đâu?
- Retry có giữ nguyên ID, payload và routing không?
- Consumer xác nhận message vào thời điểm nào?
- Nếu Elasticsearch ghi thành công nhưng consumer chết trước khi ACK thì điều gì xảy ra?

Một consumer thực tế thường dùng at-least-once delivery kết hợp deterministic ID, version check hoặc deduplication để đạt exactly-once effect trong phạm vi projection document.

### 2.1. Hai lớp idempotency

**Idempotency của trạng thái:** document sau nhiều lần thực hiện có cùng _source hoặc cùng trạng thái nghiệp vụ.

**Idempotency của thao tác:** ngoài trạng thái cuối, thao tác lặp lại không tạo thêm tác động cần tránh, chẳng hạn tăng version, ghi audit event, phát notification hoặc kích hoạt pipeline có timestamp mới.

Elasticsearch Index API có thể giữ cùng _source khi gửi lại cùng ID và payload, nhưng mỗi lần index vẫn tạo version mới. Vì vậy, đó là idempotent ở mức trạng thái document khi payload xác định, nhưng không phải một no-op hoàn toàn ở mức metadata/chi phí.

### 2.2. Phạm vi của một thao tác idempotent

Một thao tác chỉ được xem là lũy đẳng trong phạm vi các đầu vào giữ nguyên:
- Target index hoặc data stream.
- Document ID.
- Routing value nếu dùng custom routing.
- Payload và pipeline behavior.
- Version/event sequence.
- Điều kiện concurrency.
- Ý nghĩa nghiệp vụ của event.

Nếu retry cùng payload nhưng đổi index, routing hoặc event ID, thao tác có thể tác động lên document khác.

## 3. Chọn document ID ổn định

Document ID là nền tảng của retry an toàn. Nếu cùng một entity luôn được ghi vào cùng một ID, Index API có thể thay thế source của document đó thay vì tạo document mới.

### 3.1. ID theo entity

Ví dụ catalog có product_id:

~~~http
PUT products/_doc/SKU-1001
{
  "product_id": "SKU-1001",
  "name": "Wireless Keyboard",
  "price": 1299.5,
  "status": "active"
}
~~~

Gửi lại cùng request:

~~~http
PUT products/_doc/SKU-1001
{
  "product_id": "SKU-1001",
  "name": "Wireless Keyboard",
  "price": 1299.5,
  "status": "active"
}
~~~

Cả hai lần đều ghi vào document có ID SKU-1001. Source cuối cùng giống nhau, nên retry không tạo duplicate entity.

Nếu dùng ID tự sinh:

~~~http
POST products/_doc
{
  "product_id": "SKU-1001",
  "name": "Wireless Keyboard",
  "price": 1299.5
}
~~~

Mỗi request có thể tạo ID khác nhau. Khi response đầu tiên bị mất và client retry, index có thể chứa hai document cùng product_id.

### 3.2. ID theo event

Với event log bất biến, ID nên đại diện cho event chứ không phải entity:

~~~http
PUT order-events/_create/evt-7d5a9f
{
  "event_id": "evt-7d5a9f",
  "order_id": "ORD-1001",
  "event_type": "payment_confirmed",
  "occurred_at": "2026-11-29T08:30:00Z"
}
~~~

Nếu event được gửi lại, Create API trả conflict vì ID đã tồn tại. Conflict là tín hiệu để consumer kiểm tra event đã được ghi trước đó hay chưa.

Không nên dùng Create conflict như bằng chứng tuyệt đối payload giống nhau. Có thể có lỗi producer tái sử dụng event ID cho payload khác. Nên lưu payload hash hoặc các trường định danh để xác minh khi gặp duplicate.

### 3.3. Tạo deterministic ID

Các cách thường dùng:

- Dùng primary key từ database nguồn.
- Dùng event UUID do producer tạo một lần và lưu bền vững trước khi gửi.
- Tạo UUIDv5 từ namespace và business key ổn định.
- Tạo ID tổng hợp từ tenant_id và entity_id nếu ID chỉ duy nhất trong tenant.

Không tạo UUID ngẫu nhiên mới ở mỗi lần retry. ID phải được tạo một lần cho logical operation và được lưu cùng outbox/event record.

### 3.4. Entity ID và event ID có mục đích khác nhau

| Mục đích | ID phù hợp | Kết quả |
|---|---|---|
| Đồng bộ trạng thái sản phẩm | product_id | Một document đại diện trạng thái hiện tại |
| Lưu lịch sử trạng thái đơn hàng | event_id | Mỗi event có một document |
| Projection theo khách hàng | customer_id | Một document tổng hợp theo khách hàng |
| Deduplicate webhook | provider_event_id | Một document cho mỗi webhook event |
| CDC row projection | primary key nguồn | Một document cho mỗi row hiện tại |

Không dùng event ID để ghi đè trạng thái entity nếu muốn giữ lịch sử. Ngược lại, không dùng entity ID để index mọi event nếu muốn lưu toàn bộ event log.

## 4. Index API: ghi đè bằng ID cố định

Index API tạo document nếu ID chưa tồn tại, hoặc thay thế toàn bộ source nếu ID đã tồn tại.

### 4.1. PUT với ID xác định

~~~http
PUT products/_doc/SKU-1001
{
  "product_id": "SKU-1001",
  "name": "Wireless Keyboard",
  "price": 1299.5,
  "status": "active"
}
~~~

Đây là full document replacement. Nếu document cũ có field description nhưng payload mới không có, field description sẽ bị loại khỏi source mới.

Lặp lại cùng request tạo cùng source cuối cùng. Tuy nhiên:
- _version tăng.
- _seq_no thay đổi.
- Replication/indexing work vẫn diễn ra.
- Ingest pipeline có thể tạo output khác nếu dùng dữ liệu không xác định.

Index API không có detect_noop để so sánh source cũ với source mới. Nếu cần bỏ qua ghi khi source không đổi, cân nhắc Update API với doc và detect_noop.

### 4.2. POST với ID cố định

POST /products/_doc/SKU-1001 cũng có thể ghi vào ID xác định. Khi ID được chỉ rõ, operation mặc định là index, nghĩa là ghi đè nếu document đã tồn tại.

Dùng PUT theo convention cho document ID cố định giúp ý định dễ đọc. Dùng POST không tự biến thao tác thành create-only nếu path đã có ID.

### 4.3. Full replacement có thể làm mất field

Giả sử document cũ:

~~~json
{
  "product_id": "SKU-1001",
  "name": "Wireless Keyboard",
  "price": 1299.5,
  "description": "Mechanical keyboard",
  "tags": ["wireless", "office"]
}
~~~

Client gửi lại source thiếu description:

~~~http
PUT products/_doc/SKU-1001
{
  "product_id": "SKU-1001",
  "name": "Wireless Keyboard",
  "price": 1299.5,
  "tags": ["wireless", "office"]
}
~~~

Sau thao tác, description không còn. Nếu payload của producer là snapshot đầy đủ thì đây là hành vi mong muốn. Nếu producer chỉ gửi thay đổi một phần, dùng Update API.

### 4.4. Khi nào Index API phù hợp?

- Nguồn gửi snapshot đầy đủ của entity.
- Có document ID ổn định.
- Payload có thể tái tạo giống nhau khi retry.
- Chấp nhận version tăng dù source không đổi.
- Có chiến lược tránh event cũ ghi đè state mới.

## 5. Create API: chỉ tạo nếu ID chưa tồn tại

Create API chỉ tạo document khi ID chưa được sử dụng. Nếu ID đã tồn tại, Elasticsearch trả version conflict.

~~~http
PUT order-events/_create/evt-7d5a9f
{
  "event_id": "evt-7d5a9f",
  "order_id": "ORD-1001",
  "event_type": "payment_confirmed",
  "amount": 1299.5
}
~~~

Request có thể dùng dạng index với op_type=create:

~~~http
PUT order-events/_doc/evt-7d5a9f?op_type=create
{
  "event_id": "evt-7d5a9f",
  "order_id": "ORD-1001",
  "event_type": "payment_confirmed",
  "amount": 1299.5
}
~~~

### 5.1. Retry sau khi Create thành công nhưng response bị mất

Lần đầu:
- Elasticsearch tạo document.
- Response bị mất.
- Client retry cùng ID.

Lần hai:
- Elasticsearch trả 409 conflict.
- Document vẫn tồn tại.

Client cần phân loại conflict:
1. GET document theo ID.
2. So sánh event_id và payload hash/immutable fields.
3. Nếu cùng logical event và nội dung tương đương, coi retry đã được xử lý.
4. Nếu cùng ID nhưng payload khác, đưa vào dead-letter hoặc cảnh báo data contract violation.

Không nên bỏ qua mọi HTTP 409. Conflict cũng có thể do ID collision hoặc dữ liệu sai.

### 5.2. Create không phải upsert

Create không cập nhật document đã tồn tại. Nếu mục tiêu là tạo hoặc cập nhật trạng thái hiện tại, dùng Index API với ID ổn định hoặc Update API có upsert.

### 5.3. Data stream và append-only

Data stream được thiết kế cho dữ liệu append-only và yêu cầu create operation khi index. Index API không cho ghi đè document đã tồn tại trong data stream như một index thông thường; Update API cũng không dùng để sửa document hiện có trực tiếp qua tên data stream. Nếu nghiệp vụ cần sửa/xóa dữ liệu đã ghi, hãy xác định cách quản lý backing index và các giới hạn của data stream trong phiên bản Elasticsearch đang dùng; với event log, thường nên ghi correction event mới thay vì sửa lịch sử.

## 6. Update API: cập nhật một phần document

Update API đọc source hiện tại, áp dụng partial document hoặc script, rồi index lại document đã sửa. Nó phù hợp khi producer chỉ biết các field cần thay đổi.

### 6.1. Partial doc gán giá trị xác định

~~~http
POST products/_update/SKU-1001
{
  "doc": {
    "price": 1299.5,
    "status": "active"
  }
}
~~~

Gửi lại cùng doc nhiều lần sẽ đưa các field đó về cùng giá trị. Đây là thao tác idempotent ở mức source nếu:
- Payload không đổi.
- Không có pipeline/script khác tạo side effect.
- Không có writer khác xen vào với state mới hơn.
- Field được gán là giá trị tuyệt đối.

Update API mặc định có detect_noop true. Nếu partial update không thay đổi source, response có thể trả result=noop và không tạo một document version mới.

### 6.2. Partial update và full replacement khác nhau

| API | Cách cập nhật | Field không có trong payload |
|---|---|---|
| Index API | Thay toàn bộ _source | Bị loại khỏi source mới |
| Update API với doc | Merge partial document vào source hiện tại | Được giữ lại |
| Update API với script | Script quyết định thay đổi | Được giữ nếu script không xóa |

Nếu cần xóa field, dùng script xóa field hoặc gửi cấu trúc update phù hợp. Không giả định bỏ field khỏi partial doc sẽ xóa field đó.

### 6.3. detect_noop

~~~http
POST products/_update/SKU-1001
{
  "doc": {
    "status": "active"
  },
  "detect_noop": true
}
~~~

detect_noop mặc định là true. Elasticsearch so sánh source sau cập nhật với source hiện tại; nếu không có thay đổi, kết quả là noop.

Đây là tối ưu cho partial update lặp lại cùng giá trị. Nó không biến một script tăng counter hoặc append list thành idempotent.

### 6.4. Upsert

Upsert cập nhật document nếu tồn tại, hoặc tạo document từ nội dung upsert nếu chưa tồn tại:

~~~http
POST products/_update/SKU-2001
{
  "doc": {
    "price": 49.9,
    "status": "active"
  },
  "upsert": {
    "product_id": "SKU-2001",
    "name": "USB-C Hub",
    "price": 49.9,
    "status": "active"
  }
}
~~~

doc_as_upsert cho phép dùng nội dung doc làm upsert:

~~~http
POST products/_update/SKU-2001
{
  "doc": {
    "product_id": "SKU-2001",
    "name": "USB-C Hub",
    "price": 49.9,
    "status": "active"
  },
  "doc_as_upsert": true
}
~~~

Cùng payload có thể đưa document về cùng state nếu nội dung xác định. Lưu ý: dùng ingest pipeline với doc_as_upsert không được hỗ trợ. Nếu cần pipeline, thiết kế request/index flow phù hợp thay vì dựa vào doc_as_upsert.

### 6.5. Script update có thể lũy đẳng hoặc không

Script gán giá trị tuyệt đối:

~~~http
POST products/_update/SKU-1001
{
  "script": {
    "lang": "painless",
    "source": "ctx._source.status = params.status; ctx._source.price = params.price;",
    "params": {
      "status": "active",
      "price": 1299.5
    }
  }
}
~~~

Gửi lại cùng params sẽ đặt status và price về cùng giá trị. Đây là dạng script dễ retry.

Script tăng counter:

~~~http
POST products/_update/SKU-1001
{
  "script": {
    "lang": "painless",
    "source": "ctx._source.view_count += params.delta;",
    "params": {
      "delta": 1
    }
  }
}
~~~

Mỗi lần chạy đều tăng view_count. Nếu client gửi lại request sau khi response bị mất, counter bị tăng hai lần.

Script append phần tử:

~~~http
POST products/_update/SKU-1001
{
  "script": {
    "lang": "painless",
    "source": "ctx._source.tags.add(params.tag);",
    "params": {
      "tag": "featured"
    }
  }
}
~~~

Mỗi lần chạy thêm một phần tử, kể cả tag đã có. Đây không phải thao tác idempotent.

### 6.6. Biến append thành thao tác có điều kiện

Nếu tags có semantics là tập hợp và không cần giữ duplicate:

~~~http
POST products/_update/SKU-1001
{
  "script": {
    "lang": "painless",
    "source": "if (ctx._source.tags == null) { ctx._source.tags = []; } if (!ctx._source.tags.contains(params.tag)) { ctx._source.tags.add(params.tag); }",
    "params": {
      "tag": "featured"
    }
  }
}
~~~

Script kiểm tra trước khi thêm. Gửi lại cùng tag không tạo phần tử trùng trong cùng document.

Tuy vậy, nếu hai request đồng thời cùng đọc một source cũ, Elasticsearch có thể phát sinh version conflict. Cần để Update API xử lý conflict hoặc dùng concurrency control phù hợp. Tính lũy đẳng không thay thế xử lý ghi đồng thời.

## 7. Retry_on_conflict không phải deduplication

Update API hỗ trợ retry_on_conflict để thử lại thao tác khi có version conflict.

~~~http
POST products/_update/SKU-1001?retry_on_conflict=3
{
  "doc": {
    "status": "active"
  }
}
~~~

Ý nghĩa:
- Hai writer có thể cùng đọc một version.
- Một writer cập nhật trước.
- Writer còn lại gặp conflict.
- Elasticsearch thử lại update trên version mới theo số lần cho phép.

retry_on_conflict giải quyết xung đột nội bộ trong lúc thực hiện update. Nó không nhận diện một request mới là duplicate của request trước.

Ví dụ:
1. Client gửi script counter += 1.
2. Elasticsearch cập nhật thành công.
3. Response bị mất.
4. Client gửi lại cùng request.
5. Request mới vẫn có thể tăng counter thêm lần nữa.

retry_on_conflict không ngăn trường hợp này vì request thứ hai là một logical request mới từ góc nhìn Elasticsearch. Muốn deduplicate, cần event ID, version nguồn hoặc logic kiểm tra đã áp dụng event.

## 8. Delete API: xóa theo ID

Delete API xóa document theo ID:

~~~http
DELETE products/_doc/SKU-1001
~~~

Lần đầu có thể trả result=deleted. Gửi lại cùng request khi document không còn có thể trả 404/not_found.

Về trạng thái, cả hai lần đều hướng đến kết quả document không tồn tại. Ứng dụng có thể xem not_found là trạng thái mong muốn nếu nghiệp vụ là “đảm bảo document đã bị xóa”.

### 8.1. Retry delete và document được tạo lại

Có một tình huống nguy hiểm:

1. Delete SKU-1001 thành công.
2. Một event mới tạo lại SKU-1001.
3. Client cũ retry delete do response đầu tiên bị mất.
4. Document mới có thể bị xóa nhầm.

Do đó, delete theo ID chỉ lũy đẳng nếu ID vẫn đại diện cùng một generation/entity và không có thao tác tạo lại chen giữa. Nếu ID có thể tái sử dụng, cần version/sequence guard hoặc business generation ID.

### 8.2. Delete với optimistic concurrency

Có thể dùng if_seq_no và if_primary_term để chỉ xóa version đã đọc:

~~~http
DELETE products/_doc/SKU-1001?if_seq_no=12&if_primary_term=3
~~~

Nếu document đã thay đổi kể từ lúc đọc, thao tác trả version conflict thay vì xóa state mới hơn. Client phải đọc lại và quyết định có còn cần xóa không.

### 8.3. Routing phải nhất quán

Nếu index sử dụng custom routing, delete phải dùng cùng routing value đã dùng khi index. Thiếu hoặc khác routing có thể khiến Elasticsearch tìm ở shard khác và trả not_found dù document vẫn tồn tại ở shard được route đúng.

Routing vì vậy là một phần của định danh thao tác. Lưu routing cùng event hoặc entity metadata để retry chính xác.

## 9. Optimistic concurrency control với seq_no và primary_term

Elasticsearch gán sequence number cho operation trên primary shard. Primary term thay đổi khi primary shard được promote. Cặp _seq_no và _primary_term giúp client đảm bảo một thao tác chỉ áp dụng nếu document vẫn ở version mà client đã đọc.

### 9.1. Đọc document và lấy metadata

~~~http
GET products/_doc/SKU-1001
~~~

Response có thể chứa:

~~~json
{
  "_index": "products",
  "_id": "SKU-1001",
  "_version": 7,
  "_seq_no": 12,
  "_primary_term": 3,
  "found": true,
  "_source": {
    "product_id": "SKU-1001",
    "price": 1299.5,
    "status": "active"
  }
}
~~~

### 9.2. Conditional update

Client dùng đúng cặp metadata vừa đọc:

~~~http
PUT products/_doc/SKU-1001?if_seq_no=12&if_primary_term=3
{
  "product_id": "SKU-1001",
  "price": 1399.5,
  "status": "active"
}
~~~

Nếu không có thao tác nào thay đổi document kể từ lúc đọc, update có thể thành công. Nếu một writer khác đã cập nhật trước, Elasticsearch trả 409 version conflict.

### 9.3. Conditional delete

~~~http
DELETE products/_doc/SKU-1001?if_seq_no=12&if_primary_term=3
~~~

Chỉ xóa document nếu version hiện tại vẫn khớp.

### 9.4. OCC giải quyết điều gì?

OCC ngăn một writer cũ ghi đè thay đổi mới hơn do đọc stale state. Nó không tự nhận diện event duplicate.

| Vấn đề | OCC có giải quyết? | Cơ chế bổ sung |
|---|---|---|
| Writer ghi đè version mới bằng source cũ | Có, nếu dùng seq_no/primary_term | Đọc lại và merge |
| Hai request cùng cập nhật một version | Một request có thể conflict | Retry có kiểm soát |
| Client gửi lại event đã áp dụng | Không tự động | Event ID/version dedup |
| Script tăng counter chạy lại sau timeout | Không | Event ledger hoặc absolute state |
| Event cũ đến sau event mới | Không nếu không kiểm tra version nguồn | External versioning |

### 9.5. Xử lý 409 đúng cách

Khi nhận 409:
1. Đọc document mới nhất.
2. Xác định thay đổi nào đã xảy ra.
3. Kiểm tra event/version hiện tại.
4. Tính lại update dựa trên source mới.
5. Gửi conditional update với seq_no/primary_term mới.
6. Giới hạn số lần retry và ghi log khi không hội tụ.

Không retry vô hạn cùng payload stale. Làm vậy có thể tạo vòng lặp conflict và làm tăng tải cluster.

## 10. External versioning cho đồng bộ từ database nguồn

Khi database nguồn có version tăng đơn điệu cho từng row, có thể gửi version đó cùng Index API.

Ví dụ database có product version 42:

~~~http
PUT products/_doc/SKU-1001?version=42&version_type=external
{
  "product_id": "SKU-1001",
  "name": "Wireless Keyboard",
  "price": 1399.5,
  "source_version": 42
}
~~~

Với version_type=external, Elasticsearch chỉ chấp nhận version gửi lên lớn hơn version đang lưu.

### 10.1. Event đến sai thứ tự

Giả sử:
- Version 41 được phát trước nhưng đến Elasticsearch muộn.
- Version 42 đến trước và được index.
- Version 41 đến sau.

Elasticsearch từ chối version 41 vì version hiện tại đã cao hơn. State không bị quay ngược về dữ liệu cũ.

### 10.2. Retry cùng version

Với version_type=external, gửi lại cùng version sẽ conflict vì version phải lớn hơn version đã lưu. Client có thể:
- GET document.
- So sánh source_version và payload hash.
- Nếu version và payload tương đương, coi thao tác đã hoàn thành.
- Nếu cùng version nhưng payload khác, báo lỗi nguồn dữ liệu.

### 10.3. external_gte

version_type=external_gte chấp nhận version mới bằng hoặc lớn hơn version hiện tại.

~~~http
PUT products/_doc/SKU-1001?version=42&version_type=external_gte
{
  "product_id": "SKU-1001",
  "name": "Wireless Keyboard",
  "price": 1399.5,
  "source_version": 42
}
~~~

Cách này có thể giúp retry cùng version không conflict. Tuy nhiên, nếu hai payload khác nhau dùng cùng version, payload đến sau có thể ghi đè payload đến trước. Elasticsearch cảnh báo external_gte chỉ nên dùng cho trường hợp được kiểm soát chặt; dùng sai có thể làm mất dữ liệu.

Chỉ dùng external_gte khi hợp đồng nguồn bảo đảm cùng một version luôn biểu diễn cùng một state xác định.

### 10.4. External version và OCC khác nhau

- External version kiểm soát thứ tự theo version do hệ thống nguồn cung cấp.
- OCC dùng sequence number và primary term do Elasticsearch cấp.
- External version phù hợp đồng bộ CDC từ database có row version.
- OCC phù hợp cập nhật tương tác dựa trên document đã đọc từ Elasticsearch.

Không dùng version number tự tạo ngẫu nhiên hoặc timestamp không có tính đơn điệu nếu cần bảo vệ thứ tự update.

## 11. Bulk API: retry theo từng item

Bulk API gom nhiều operation trong một request để tăng throughput. Một Bulk request không phải transaction nguyên tử: mỗi item được xử lý độc lập.

~~~http
POST products/_bulk
{"index":{"_id":"SKU-1001"}}
{"product_id":"SKU-1001","price":1299.5,"status":"active"}
{"create":{"_id":"evt-1001"}}
{"event_id":"evt-1001","event_type":"product_created"}
{"update":{"_id":"SKU-1002"}}
{"doc":{"status":"active"}}
{"delete":{"_id":"SKU-1003"}}
~~~

Response có trường errors và kết quả riêng cho từng item. HTTP status tổng thể thành công không có nghĩa tất cả operation đều thành công.

### 11.1. Phân loại kết quả

| Operation | Kết quả | Cách xử lý |
|---|---|---|
| index với ID cố định | created/updated | Có thể retry cùng payload nếu state replacement là ý định |
| create với ID cố định | created | Retry conflict cần xác minh duplicate |
| update gán giá trị tuyệt đối | updated/noop | Có thể retry cùng payload khi không có side effect |
| update script increment | updated | Không retry mù sau timeout |
| delete | deleted/not_found | Xem not_found là hoàn tất nếu không có generation mới |
| bất kỳ item nào | 409 conflict | Đọc/reconcile hoặc dùng version policy |
| bất kỳ item nào | 429/5xx tạm thời | Backoff rồi retry item phù hợp |

### 11.2. Không retry toàn bộ batch một cách mù quáng

Giả sử Bulk có 100 items:
- 92 items thành công.
- 5 items bị 429.
- 2 items conflict.
- 1 item lỗi mapping.

Nếu gửi lại toàn bộ 100 items:
- 92 items thành công có thể bị ghi lại.
- Script update có thể chạy lần nữa.
- Create item có thể trả 409.
- Mapping error vẫn thất bại.

Client nên đọc items trong response, phân loại lỗi và chỉ retry những operation được xác định là retryable. Với operation không idempotent, phải reconcile trước khi gửi lại.

### 11.3. Backoff cho lỗi tạm thời

Với 429 hoặc lỗi từ chối tạm thời:
- Dùng exponential backoff.
- Thêm jitter để các worker không retry đồng loạt.
- Giới hạn số lần retry.
- Giảm concurrency hoặc batch size nếu cluster quá tải.
- Theo dõi retry count và dead-letter items.

Không retry ngay liên tục vì có thể làm cluster quá tải nặng hơn.

### 11.4. Ví dụ response cần kiểm tra

~~~json
{
  "took": 12,
  "errors": true,
  "items": [
    {
      "index": {
        "_id": "SKU-1001",
        "status": 200,
        "result": "updated"
      }
    },
    {
      "create": {
        "_id": "evt-1001",
        "status": 409,
        "error": {
          "type": "version_conflict_engine_exception"
        }
      }
    },
    {
      "update": {
        "_id": "SKU-1002",
        "status": 429,
        "error": {
          "type": "es_rejected_execution_exception"
        }
      }
    }
  ]
}
~~~

Trong ví dụ:
- SKU-1001 đã được xử lý.
- evt-1001 có thể là duplicate event; cần xác minh.
- SKU-1002 bị từ chối tạm thời; có thể retry sau backoff nếu update có semantics an toàn.

## 12. Update by query và Delete by query

Hai API này thực hiện thao tác trên nhiều document thỏa query. Chúng dùng snapshot ban đầu và internal versioning để phát hiện document thay đổi trong lúc request đang chạy.

### 12.1. Update by query với gán giá trị tuyệt đối

~~~http
POST products/_update_by_query?conflicts=proceed
{
  "query": {
    "term": {
      "category": "keyboard"
    }
  },
  "script": {
    "lang": "painless",
    "source": "ctx._source.catalog_version = params.version; ctx._source.review_required = true;",
    "params": {
      "version": 3
    }
  }
}
~~~

Script gán cùng catalog_version và review_required. Chạy lại cùng thao tác sẽ đưa document về cùng giá trị nếu không có writer khác thay đổi state.

### 12.2. Script increment không an toàn khi chạy lại

~~~http
POST products/_update_by_query
{
  "query": {
    "term": {
      "category": "keyboard"
    }
  },
  "script": {
    "lang": "painless",
    "source": "ctx._source.migration_count += 1;"
  }
}
~~~

Nếu request chạy một phần rồi lỗi, gửi lại toàn bộ có thể tăng migration_count lần nữa trên document đã thành công ở batch trước. Update by query không rollback các batch đã hoàn thành.

Không dùng increment để đánh dấu một migration có thể được retry toàn cục. Hãy gán migration_version cố định hoặc query chỉ các document chưa được đánh dấu.

### 12.3. Query chỉ chọn document chưa xử lý

~~~http
POST products/_update_by_query?conflicts=proceed
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "category": "keyboard"
          }
        }
      ],
      "must_not": [
        {
          "term": {
            "migration_version": 3
          }
        }
      ]
    }
  },
  "script": {
    "lang": "painless",
    "source": "ctx._source.migration_version = params.version;",
    "params": {
      "version": 3
    }
  }
}
~~~

Query loại document đã có migration_version=3. Nếu chạy lại, các document đã được xử lý không còn nằm trong tập kết quả.

Tuy nhiên, nếu có writer khác thay đổi migration_version hoặc tạo document mới phù hợp query trong lúc job chạy, vẫn cần đánh giá concurrency và chạy kiểm tra sau migration.

### 12.4. conflicts=proceed không có nghĩa mọi document đều thành công

Update by query và delete by query mặc định abort khi gặp version conflict. Với conflicts=proceed, request tiếp tục và đếm conflict thay vì dừng ngay.

Cần đọc response:
- total.
- updated/created/deleted.
- noops.
- version_conflicts.
- failures.
- retries.
- timed_out.

Nếu có version conflict, document tương ứng có thể chưa được cập nhật/xóa. Không tuyên bố migration hoàn tất chỉ vì request trả response 200.

### 12.5. Delete by query

~~~http
POST products/_delete_by_query?conflicts=proceed
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "status": "deleted"
          }
        },
        {
          "range": {
            "deleted_at": {
              "lt": "2026-01-01T00:00:00Z"
            }
          }
        }
      ]
    }
  }
}
~~~

Delete by query có thể retry ở mức trạng thái nếu query xác định và document đã xóa không còn match. Nhưng nếu document được tạo lại hoặc cập nhật để match query, lần chạy tiếp theo có thể xóa document mới. Cần dùng generation/version hoặc điều kiện nghiệp vụ rõ khi ID có thể tái sử dụng.

### 12.6. Chạy bất đồng bộ và theo dõi task

Với tập dữ liệu lớn, có thể chạy wait_for_completion=false và nhận task ID:

~~~http
POST products/_update_by_query?wait_for_completion=false&requests_per_second=500
{
  "query": {
    "term": {
      "status": "pending_review"
    }
  },
  "script": {
    "source": "ctx._source.status = 'reviewed';"
  }
}
~~~

Theo dõi task:

~~~http
GET _tasks?detailed=true&actions=*byquery
~~~

Có thể đọc task cụ thể, throttle hoặc cancel theo Task API. Cancel không rollback các batch đã hoàn thành. Khi resume/retry, phải thiết kế query và script có thể chạy lại an toàn.

## 13. Ingest pipeline có thể phá tính lũy đẳng

Ingest pipeline chạy lại mỗi lần document được gửi qua pipeline. Pipeline chỉ an toàn khi transformation xác định hoặc được thiết kế để xử lý lặp lại.

### 13.1. Transformation xác định

Các bước thường có thể lặp lại nếu input giống nhau:
- Convert chuỗi numeric thành số.
- Chuẩn hóa tên field.
- Set field về giá trị cố định.
- Parse timestamp đầu vào có format và timezone xác định.
- Remove field tạm.

Ví dụ:

~~~json
{
  "set": {
    "field": "source_system",
    "value": "catalog-v1"
  }
}
~~~

Cùng input sẽ tạo cùng output.

### 13.2. Giá trị không xác định

Ví dụ set timestamp theo thời gian ingest:

~~~json
{
  "set": {
    "field": "ingested_at",
    "value": "{{{_ingest.timestamp}}}"
  }
}
~~~

Mỗi lần retry có thể tạo timestamp mới. Nếu ingested_at chỉ là metadata “lần xử lý gần nhất”, điều này có thể chấp nhận. Nếu field được dùng làm thời điểm nghiệp vụ hoặc hash payload, nó phá tính lũy đẳng.

### 13.3. Script và random values

Pipeline có script sinh UUID ngẫu nhiên, append vào array hoặc tăng counter sẽ tạo output khác nhau khi chạy lại. Nếu cần ID ổn định, producer nên cung cấp event ID cố định hoặc pipeline phải dùng một đầu vào xác định.

### 13.4. Rename và remove khi retry

Rename có thể thất bại nếu field nguồn đã bị di chuyển trong một lần xử lý trước hoặc target đã tồn tại. Remove có thể thất bại nếu field đã bị xóa mà ignore_missing không bật.

Thiết kế pipeline cho retry:
- Quy định rõ schema đầu vào.
- Chỉ bật ignore_missing cho field thực sự tùy chọn.
- Xác định xử lý target collision.
- Không trộn document raw và normalized mà không có schema version.
- Test chạy pipeline nhiều lần trên cùng payload và trên output đã chuẩn hóa.

### 13.5. Deterministic pipeline và event time

Nếu event có occurred_at do producer tạo, dùng giá trị đó làm timestamp nghiệp vụ. ingested_at có thể thay đổi theo lần ingest và nên được tách riêng.

Không dùng thời gian ingest thay cho thời gian event khi cần deduplication hoặc thứ tự nghiệp vụ.

## 14. Mẫu thiết kế idempotency cho các loại workload

### 14.1. Đồng bộ trạng thái entity từ database

Nguồn gửi snapshot đầy đủ của một row:
- _id = primary key nguồn.
- Dùng Index API.
- Dùng external versioning theo row_version nếu event có thể đến sai thứ tự.
- Payload phải biểu diễn toàn bộ state.
- Retry cùng version/payload phải được reconcile khi conflict.

Đây là mô hình phù hợp với CDC projection.

### 14.2. Event log bất biến

Nguồn phát event:
- event_id được tạo và lưu bền vững một lần.
- _id = event_id.
- Dùng Create API hoặc op_type=create.
- Conflict cần kiểm tra duplicate payload.
- Không cập nhật event cũ; correction được ghi thành event mới.

Mô hình này giữ lịch sử và ngăn event trùng theo ID.

### 14.3. Counter hoặc aggregate

Counter là phép cộng nên không idempotent nếu chỉ gửi delta:
- Không retry mù một script increment sau timeout.
- Lưu event_id đã áp dụng hoặc sequence/version.
- Hoặc để database nguồn tính aggregate tuyệt đối rồi ghi đè state bằng ID ổn định.
- Giới hạn kích thước dedup ledger nếu lưu event IDs trong document.

Với số lượng event lớn, lưu toàn bộ processed_event_ids trong một document có thể làm document tăng vô hạn và trở thành điểm nóng. Cân nhắc event ledger riêng hoặc projection từ event log.

### 14.4. Webhook consumer

- Dùng provider event ID làm document ID hoặc dedup key.
- Tạo record xử lý bằng Create.
- Nếu nhận 409, xác minh event đã được lưu.
- Chỉ ACK webhook sau khi Elasticsearch hoặc durable outbox xác nhận.
- Có dead-letter path cho event ID trùng nhưng payload khác.

### 14.5. Search projection

Nếu Elasticsearch là read model từ database:
- Database là source of truth.
- Ghi thay đổi vào database và outbox trong cùng transaction.
- Outbox publisher gửi event ít nhất một lần.
- Consumer index với deterministic ID và source version.
- Reconciliation job so sánh database với Elasticsearch.

Elasticsearch không thay thế transaction phân tán giữa database và broker. Outbox giải quyết khoảng trống giữa commit database và publish event; idempotent consumer xử lý duplicate delivery.

## 15. Java và Spring Data Elasticsearch

### 15.1. Java API Client: index với ID ổn định

~~~java
// PSEUDOCODE: kiểm tra builder theo Elasticsearch Java API Client version.
IndexRequest<ProductDocument> request = IndexRequest.of(i -> i
    .index("products")
    .id(product.getProductId())
    .document(product)
);

IndexResponse response = client.index(request);
~~~

ID được lấy từ business key ổn định. Retry cùng product snapshot không tạo document mới.

### 15.2. Java API Client: create-only event

~~~java
// PSEUDOCODE: opType/Create builder tùy phiên bản client.
IndexRequest<OrderEvent> request = IndexRequest.of(i -> i
    .index("order-events")
    .id(event.getEventId())
    .opType(OpType.Create)
    .document(event)
);

IndexResponse response = client.index(request);
~~~

Nếu event đã tồn tại, xử lý version conflict như duplicate candidate và xác minh payload.

### 15.3. Update có upsert

~~~java
// PSEUDOCODE: typed UpdateRequest builder tùy phiên bản client.
UpdateRequest<ProductDocument, ProductDocument> request =
    UpdateRequest.of(u -> u
        .index("products")
        .id(productId)
        .doc(partialProduct)
        .docAsUpsert(true)
    );

client.update(request, ProductDocument.class);
~~~

Dùng partial document với giá trị tuyệt đối khi có thể. Đừng dùng script increment nếu request có thể bị gửi lại mà không có event deduplication.

### 15.4. Spring Data Elasticsearch

Spring Data Elasticsearch cung cấp repository và ElasticsearchOperations:
- Entity nên có @Id ánh xạ tới deterministic document ID.
- save thường có semantics index/replace cho document được xác định ID.
- UpdateQuery/operations.update phù hợp partial update khi abstraction hỗ trợ.
- Với OCC, external versioning hoặc request option nâng cao, có thể cần Java API Client trực tiếp.
- Không để entity ID được tạo ngẫu nhiên mỗi lần consumer deserialize cùng event.
- Phân biệt save snapshot với update partial; không dùng nhầm một phương thức thay cho phương thức còn lại.

Pseudocode consumer:

~~~java
@Service
public class ProductProjectionConsumer {
    private final ElasticsearchOperations operations;

    public ProductProjectionConsumer(ElasticsearchOperations operations) {
        this.operations = operations;
    }

    public void onProductChanged(ProductChanged event) {
        ProductDocument document = ProductDocument.from(event);
        document.setId(event.productId());
        operations.save(document);
    }
}
~~~

Đoạn code minh họa ý tưởng. Kiểm tra cách khai báo @Id, mapping, index coordinates và client version thực tế. Nếu event có source version, bổ sung external versioning/OCC qua API phù hợp thay vì giả định save tự xử lý event ordering.

### 15.5. ACK message sau khi ghi

Một thứ tự phổ biến:
1. Nhận event.
2. Validate event ID và schema.
3. Ghi hoặc xác minh document trong Elasticsearch.
4. Xử lý duplicate conflict nếu có.
5. Chỉ ACK message sau khi đã xác định trạng thái durable theo yêu cầu.
6. Nếu lỗi tạm thời, không ACK để broker retry hoặc chuyển qua retry topic.

Cần quyết định rõ timeout không rõ kết quả: trước khi retry, dùng deterministic ID/version để request tiếp theo hội tụ an toàn.

## 16. Lab 1 — Chứng minh Index/Create/Update/Delete có semantics khác nhau

### Bước 1 — Tạo index lab

~~~http
PUT /idempotency-lab
{
  "mappings": {
    "properties": {
      "entity_id": { "type": "keyword" },
      "event_id": { "type": "keyword" },
      "version": { "type": "long" },
      "status": { "type": "keyword" },
      "counter": { "type": "integer" },
      "tags": { "type": "keyword" }
    }
  }
}
~~~

### Bước 2 — Gửi Index API hai lần

~~~http
PUT idempotency-lab/_doc/product-1
{
  "entity_id": "product-1",
  "status": "active",
  "counter": 0,
  "tags": ["office"]
}
~~~

Gửi lại cùng request. So sánh:
- _id và _source giữ nguyên.
- _version tăng.
- _seq_no tăng.

Kết luận: state replacement ổn định nhưng mỗi write vẫn là một operation mới.

### Bước 3 — Gửi Create API hai lần

~~~http
PUT idempotency-lab/_create/event-1
{
  "event_id": "event-1",
  "status": "created"
}
~~~

Gửi lại cùng request. Lần thứ hai trả 409 vì ID đã tồn tại. GET document và xác minh event_id/payload.

### Bước 4 — Gửi partial update hai lần

~~~http
POST idempotency-lab/_update/product-1
{
  "doc": {
    "status": "active"
  }
}
~~~

Gửi lại. Lần sau có thể trả noop vì source không đổi.

### Bước 5 — Thử script increment

~~~http
POST idempotency-lab/_update/product-1
{
  "script": {
    "source": "ctx._source.counter += 1;"
  }
}
~~~

Gửi hai lần và quan sát counter tăng hai lần. Giải thích vì sao retry mù không an toàn.

### Bước 6 — Thử Delete API hai lần

~~~http
DELETE idempotency-lab/_doc/product-1
DELETE idempotency-lab/_doc/product-1
~~~

Quan sát deleted ở lần đầu và not_found ở lần sau. Xác định vì sao consumer có thể coi document absent là trạng thái hoàn thành nếu ID không được tái sử dụng.

## 17. Lab 2 — OCC và external versioning

### Bước 1 — Đọc document

~~~http
GET idempotency-lab/_doc/product-2
~~~

Nếu chưa có document, tạo trước bằng Index API. Ghi lại _seq_no và _primary_term.

### Bước 2 — Conditional update

~~~http
PUT idempotency-lab/_doc/product-2?if_seq_no=0&if_primary_term=1
{
  "entity_id": "product-2",
  "status": "active",
  "version": 1
}
~~~

Dùng đúng seq_no/primary_term nhận từ response thực tế. Không copy số minh họa nếu document đã thay đổi.

### Bước 3 — Gửi lại metadata cũ

Gửi lại request với seq_no/primary_term cũ. Kỳ vọng version conflict nếu thao tác đầu đã thay đổi document.

### Bước 4 — Thử external version

~~~http
PUT idempotency-lab/_doc/product-3?version=10&version_type=external
{
  "entity_id": "product-3",
  "version": 10,
  "status": "active"
}
~~~

Gửi version 9 sau đó. Kỳ vọng conflict vì version 9 cũ hơn version 10.

Gửi lại version 10 với external strict sẽ conflict. Đọc document để xác minh state đã được ghi.

### Bước 5 — Thử external_gte trong index lab riêng

~~~http
PUT idempotency-lab/_doc/product-4?version=10&version_type=external_gte
{
  "entity_id": "product-4",
  "version": 10,
  "status": "active"
}
~~~

Gửi lại đúng payload/version. Sau đó thử gửi payload khác nhưng vẫn version 10 và quan sát rủi ro overwrite. Không áp dụng external_gte nếu nguồn không bảo đảm cùng version có cùng payload.

## 18. Lab 3 — Bulk retry và update_by_query

### Bước 1 — Gửi Bulk nhiều operation

~~~http
POST idempotency-lab/_bulk
{"index":{"_id":"product-10"}}
{"entity_id":"product-10","status":"active","counter":0}
{"create":{"_id":"event-10"}}
{"event_id":"event-10","status":"created"}
{"update":{"_id":"product-10"}}
{"doc":{"status":"active"}}
~~~

### Bước 2 — Đọc response item-level

Kiểm tra errors và từng phần tử trong items. Ghi lại item nào thành công, conflict hoặc lỗi tạm thời.

### Bước 3 — Retry có chọn lọc

Chỉ gửi lại operation cần retry. Với create conflict, GET event và so sánh payload. Với update status assignment, có thể gửi lại cùng giá trị. Không replay script increment nếu chưa có deduplication.

### Bước 4 — Update by query với assignment

~~~http
POST idempotency-lab/_update_by_query?conflicts=proceed
{
  "query": {
    "term": {
      "status": "active"
    }
  },
  "script": {
    "source": "ctx._source.version = params.version;",
    "params": {
      "version": 2
    }
  }
}
~~~

Chạy lại và kiểm tra source vẫn ở version 2. Đọc version_conflicts và failures trong response.

### Bước 5 — Delete by query

~~~http
POST idempotency-lab/_delete_by_query?conflicts=proceed
{
  "query": {
    "term": {
      "status": "obsolete"
    }
  }
}
~~~

Chạy lại cùng query. Nếu không có document mới phù hợp được tạo ra, lần sau sẽ không xóa thêm document cũ đã biến mất.

### Bước 6 — Dọn index lab

~~~http
DELETE /idempotency-lab
~~~

Chỉ xóa index do bạn tạo sau khi xác nhận không còn dữ liệu cần giữ.

## 19. Kiểm thử tính lũy đẳng trong hệ thống thực

Một test tốt phải mô phỏng failure window, không chỉ gọi API hai lần trong điều kiện bình thường.

### 19.1. Duplicate delivery

- Gửi cùng event ID nhiều lần.
- Xác minh chỉ có một event document.
- Nếu Create trả 409, xác minh payload hash.
- Kiểm tra consumer ACK đúng thời điểm.

### 19.2. Lost response

- Cho Elasticsearch nhận và xử lý request.
- Làm client timeout hoặc bỏ response.
- Retry cùng request.
- Xác minh state cuối và version behavior.

### 19.3. Concurrent writers

- Hai worker cùng đọc một seq_no/primary_term.
- Cả hai gửi conditional update.
- Xác minh một request conflict.
- Worker conflict đọc lại và reconcile.

### 19.4. Event đến sai thứ tự

- Gửi version 12 trước version 11.
- Xác minh version 11 không ghi đè state 12.
- Thử duplicate version 12 và xử lý conflict/reconcile.

### 19.5. Partial Bulk failure

- Tạo batch có item thành công, 429 và mapping error.
- Xác minh client không retry toàn bộ batch.
- Xác minh retry chỉ item retryable.
- Đưa lỗi vĩnh viễn vào dead-letter queue.

### 19.6. Pipeline không xác định

- Chạy cùng input nhiều lần qua pipeline có timestamp hiện tại.
- So sánh output.
- Thay bằng event timestamp cố định.
- Xác minh output ổn định.

### 19.7. Delete và entity recreation

- Xóa entity.
- Tạo generation mới cùng business key.
- Retry delete cũ.
- Xác minh generation mới không bị xóa nhầm khi thiết kế dùng version/generation guard.

## 20. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Retry tạo document trùng | POST với ID tự sinh | Dùng deterministic ID |
| Create retry trả 409 | Event có thể đã được ghi | GET và xác minh event/payload |
| PUT cùng payload vẫn tăng version | Index API ghi operation mới | Dùng Update API detect_noop nếu cần tránh no-op write |
| Field cũ biến mất sau retry | Dùng Index API với payload không đầy đủ | Dùng partial Update API |
| Counter tăng gấp đôi | Script increment được gửi lại | Event dedup/version hoặc absolute state |
| Array có phần tử trùng | Script append không kiểm tra | Check contains trước khi add hoặc model dạng set |
| Writer cũ ghi đè writer mới | Không có OCC/version ordering | seq_no/primary_term hoặc external version |
| 409 bị bỏ qua sai cách | Nhầm conflict với duplicate | GET và xác minh state/payload |
| retry_on_conflict không ngăn double increment | Client gửi lại request mới sau timeout | Deduplicate logical event |
| Bulk batch bị chạy lại toàn bộ | Không đọc errors/items | Retry từng item |
| Bulk HTTP 200 nhưng item lỗi | Không kiểm tra item-level status | Phân loại items |
| update_by_query chạy lại làm tăng số | Script không idempotent và batch trước đã commit | Gán version cố định, query loại document đã xử lý |
| delete retry xóa entity mới | Business ID được tái sử dụng | Generation ID hoặc conditional delete |
| Delete trả not_found | Document đã vắng mặt hoặc routing sai | Xác minh routing và state |
| Event cũ ghi đè event mới | Không dùng source version | External versioning |
| external_gte ghi payload sai | Hai payload khác nhau cùng version | Bảo đảm version duy nhất cho state hoặc dùng external strict |
| Pipeline output đổi sau retry | Dùng ingest timestamp/random/append | Dùng input xác định |
| Consumer ACK quá sớm | ACK trước khi ghi bền vững | ACK sau khi ghi/xác minh thành công |
| Dedup ledger tăng vô hạn | Lưu mọi event ID trong một document | Ledger riêng có retention hoặc version checkpoint |

## 21. Checklist production

- [ ] Đã xác định thao tác đại diện entity state hay immutable event.
- [ ] Document ID ổn định và được tạo một lần cho logical operation.
- [ ] Producer retry giữ nguyên ID, payload, routing và version.
- [ ] Index API chỉ dùng khi payload là full snapshot.
- [ ] Create API dùng cho event cần create-only/dedup theo ID.
- [ ] Update API dùng partial doc khi chỉ thay một phần source.
- [ ] detect_noop được hiểu đúng.
- [ ] Script không dùng increment/append khi chưa có deduplication.
- [ ] Upsert semantics được kiểm tra.
- [ ] OCC dùng seq_no/primary_term cho stale-write protection.
- [ ] External version lấy từ nguồn có tính đơn điệu.
- [ ] external_gte chỉ dùng khi cùng version bảo đảm cùng payload.
- [ ] Delete retry xử lý not_found đúng nghiệp vụ.
- [ ] Delete có generation/version guard nếu ID có thể tái sử dụng.
- [ ] Bulk client đọc errors và từng item.
- [ ] Retry có backoff, jitter, retry limit và dead-letter handling.
- [ ] update_by_query/delete_by_query được kiểm tra conflicts/failures.
- [ ] Pipeline transformation xác định hoặc được thiết kế cho retry.
- [ ] Consumer ACK sau khi xác định thao tác durable.
- [ ] Có test lost response, duplicate delivery, out-of-order và concurrency.
- [ ] Có reconciliation giữa source of truth và Elasticsearch projection.

## 22. Câu hỏi tự kiểm tra

1. Tính lũy đẳng được biểu diễn bằng công thức nào?
2. Vì sao idempotency không đồng nghĩa exactly-once delivery?
3. Idempotent state khác idempotent operation như thế nào?
4. Vì sao POST với ID tự sinh nguy hiểm khi retry?
5. Index API với deterministic ID có tạo version mới khi source không đổi không?
6. Create API xử lý duplicate ID thế nào?
7. Khi Create trả 409, vì sao cần so sánh payload?
8. Index API khác Update API về field không có trong payload ra sao?
9. detect_noop có tác dụng gì?
10. Vì sao script counter += 1 không lũy đẳng?
11. retry_on_conflict giải quyết loại lỗi nào?
12. Vì sao retry_on_conflict không deduplicate request của client?
13. Delete API retry có thể trả kết quả gì?
14. Vì sao retry delete có thể xóa nhầm entity được tạo lại?
15. seq_no và primary_term bảo vệ update như thế nào?
16. OCC có ngăn duplicate event không?
17. external versioning xử lý event đến sai thứ tự ra sao?
18. external_gte có rủi ro gì?
19. Vì sao Bulk API cần retry từng item?
20. update_by_query có rollback các batch đã thành công không?
21. Vì sao conflicts=proceed không đồng nghĩa tất cả document được xử lý?
22. Ingest timestamp có thể làm pipeline mất idempotency thế nào?
23. Outbox pattern giải quyết khoảng trống nào?
24. Consumer nên ACK message ở thời điểm nào?
25. Cần kiểm thử những failure window nào trước production?

### Bài tập tình huống

Một hệ thống thương mại điện tử đồng bộ Product và Order từ PostgreSQL sang Elasticsearch qua Kafka. Producer có thể gửi event ít nhất một lần; event có thể đến sai thứ tự; một Bulk request có thể thành công một phần; client có thể timeout sau khi primary shard đã ghi.

Hãy thiết kế:

1. Document ID cho Product state và Order event.
2. Quy tắc tạo event_id ổn định và payload hash.
3. Index API hoặc Create API cho từng loại dữ liệu.
4. External versioning theo row_version của Product.
5. Update API và upsert khi cần cập nhật partial state.
6. OCC cho thao tác người dùng cập nhật document dựa trên state đã đọc.
7. Cách xử lý 409 create conflict và version conflict.
8. Bulk retry từng item với exponential backoff.
9. Deduplication cho event tăng counter hoặc append lịch sử.
10. Delete semantics khi Product bị xóa và sau đó được tạo lại.
11. Outbox, ACK timing, retry topic và dead-letter queue.
12. Reconciliation job để phát hiện projection lệch nguồn.

Giải thích vì sao deterministic ID, external versioning và OCC giải quyết ba vấn đề khác nhau; thiết kế test chứng minh cùng event được gửi lại không làm sai trạng thái cuối.

## 23. Tài liệu tham khảo

- [Index API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-index) — ghi hoặc thay thế document, document ID, op_type và external versioning.
- [Create API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-create) — create-only và xử lý ID đã tồn tại.
- [Update API](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/update-document) — partial update, detect_noop, upsert và scripted update.
- [Delete API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-delete) — xóa document theo ID.
- [Optimistic concurrency control](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/optimistic-concurrency-control) — seq_no, primary_term và conditional writes.
- [Bulk API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-bulk) — bulk operations, versioning và item-level response.
- [Update by query](https://www.elastic.co/docs/api/elasticsearch/operation/operation-update-by-query) — version conflicts, retries, slicing và task execution.
- [Delete by query](https://www.elastic.co/docs/api/elasticsearch/operation/operation-delete-by-query) — snapshot semantics, conflict handling và partial success.
- [Update by query examples](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/update-by-query-api) — script update, noop, task monitoring và cancellation.

**Tiêu chí hoàn thành:** Người học phân biệt được state idempotency và exactly-once effect; chọn đúng document ID và Index/Create/Update/Delete semantics; thiết kế partial update và script an toàn khi retry; dùng OCC hoặc external versioning để bảo vệ thứ tự ghi; xử lý Bulk API theo từng item; kiểm soát update_by_query/delete_by_query và ingest pipeline; đồng thời xây dựng consumer Java/Spring có deduplication, ACK timing, backoff, dead-letter và reconciliation rõ ràng.
