# Optimistic concurrency control và xử lý lost update

## 1. Vì sao cập nhật đồng thời có thể làm mất dữ liệu?

Một document Elasticsearch có thể được đọc và cập nhật bởi nhiều request cùng lúc. Ví dụ, hai nhân viên cùng mở một sản phẩm có số lượng tồn kho là 10. Cả hai đọc giá trị 10. Nhân viên A trừ 2 và ghi lại 8; nhân viên B trừ 3 dựa trên bản dữ liệu cũ và ghi lại 7. Kết quả cuối là 7, trong khi giá trị đúng phải là 5.

Đây là lỗi **lost update**: một thay đổi hợp lệ bị ghi đè bởi một thay đổi khác vì cả hai thao tác đều dựa trên cùng một trạng thái cũ.

**Optimistic concurrency control (OCC)** giải quyết tình huống này bằng cách kiểm tra document có còn ở đúng phiên bản mà client đã đọc hay không trước khi chấp nhận ghi. Nếu document đã thay đổi, Elasticsearch từ chối request cũ bằng version conflict để ứng dụng có thể đọc lại, hợp nhất hoặc yêu cầu người dùng giải quyết.

Elasticsearch hỗ trợ OCC dựa trên cặp sequence number và primary term. Với thao tác đọc-sửa-ghi, client gửi lại hai giá trị này qua `if_seq_no` và `if_primary_term`.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích lost update bằng một tình huống cập nhật đồng thời.
2. Phân biệt pessimistic locking và optimistic concurrency control.
3. Hiểu vai trò của `_seq_no` và `_primary_term`.
4. Lấy concurrency token bằng GET API hoặc Search API.
5. Dùng `if_seq_no` và `if_primary_term` với index, update và delete.
6. Nhận diện HTTP 409 version conflict và xử lý đúng.
7. Phân biệt client-side OCC với `retry_on_conflict`.
8. Dùng scripted update cho các phép biến đổi nguyên tử trên một document.
9. Kiểm tra conflict trong Bulk API và Update By Query.
10. Hiểu external versioning khi đồng bộ dữ liệu từ hệ thống nguồn.
11. Tích hợp OCC bằng Elasticsearch Java API Client và Spring Data Elasticsearch.
12. Thiết kế retry, idempotency và kiểm thử race condition.

## 2. Lost update xảy ra như thế nào?

Giả sử document tồn kho ban đầu:

```json
{
  "product_id": "keyboard-01",
  "stock": 10,
  "reserved": 0
}
```

Hai client đọc cùng một trạng thái:

- Client A muốn giảm stock 2 đơn vị.
- Client B muốn giảm stock 3 đơn vị.

Nếu cả hai cùng đọc stock = 10 rồi tự tính giá trị mới ở application:

```mermaid
sequenceDiagram
    participant A as Client A
    participant ES as Elasticsearch
    participant B as Client B
    A->>ES: GET stock = 10
    B->>ES: GET stock = 10
    A->>A: Tính 10 - 2 = 8
    B->>B: Tính 10 - 3 = 7
    A->>ES: PUT stock = 8
    ES-->>A: Thành công
    B->>ES: PUT stock = 7
    ES-->>B: Thành công
    Note over ES: Giá trị cuối = 7, mất cập nhật của A
```

Hai request đều có thể thành công vì thao tác ghi thông thường không biết rằng client B đã tính dữ liệu từ một snapshot cũ. Request ghi sau cùng ghi đè toàn bộ document.

### 2.1. Lost update khác với duplicate request

Lost update xảy ra khi hai thao tác độc lập cùng đọc một phiên bản và ghi đè kết quả của nhau.

Duplicate request xảy ra khi một thao tác bị gửi lại nhiều lần, ví dụ client timeout nhưng server đã xử lý thành công. OCC không tự động ngăn duplicate business operation. Ứng dụng cần idempotency key, event ID hoặc cơ chế deduplication nếu việc thực hiện lặp lại gây sai dữ liệu.

### 2.2. Vì sao Elasticsearch cần concurrency control?

Elasticsearch là hệ thống phân tán. Primary shard điều phối thao tác ghi và replicate kết quả sang các bản sao. Các request replication có thể đến node đích không theo đúng thứ tự ban đầu. Elasticsearch cần metadata để nhận biết thứ tự thao tác và ngăn thay đổi cũ ghi đè thay đổi mới.

Sequence number và primary term hỗ trợ cả replication ordering lẫn OCC ở tầng ứng dụng.

## 3. Pessimistic locking và optimistic concurrency control

Hai cách tiếp cận phổ biến:

| Tiêu chí | Pessimistic locking | Optimistic concurrency control |
| --- | --- | --- |
| Giả định | Xung đột có thể xảy ra thường xuyên | Xung đột tương đối ít |
| Cách làm | Khóa tài nguyên trước khi sửa | Ghi kèm điều kiện phiên bản đã đọc |
| Khi có cạnh tranh | Request khác phải chờ hoặc bị khóa | Request dùng phiên bản cũ bị từ chối |
| Chi phí | Có thể giữ lock và làm giảm throughput | Không giữ lock trong thời gian người dùng chỉnh sửa |
| Xử lý conflict | Điều phối quyền truy cập | Đọc lại, merge, retry hoặc báo người dùng |
| Phù hợp | Tác vụ cần điều phối khóa rõ ràng | Nhiều client cập nhật document độc lập |

Elasticsearch không cung cấp transaction lock kiểu database relational để giữ khóa document trong suốt thời gian người dùng chỉnh sửa. OCC phù hợp với mô hình đọc-sửa-ghi không giữ kết nối hoặc lock trong thời gian dài.

### 3.1. OCC không khóa document

Client đọc document và nhận concurrency token. Khi ghi, Elasticsearch so sánh token với metadata hiện tại. Nếu trùng, thao tác được thực hiện; nếu khác, request bị từ chối.

Hai client có thể cùng đọc một document mà không phải chờ nhau. Chỉ thao tác ghi dùng token cũ mới thất bại.

### 3.2. Conflict là kết quả nghiệp vụ cần xử lý

HTTP 409 không nhất thiết là lỗi hệ thống. Nó báo rằng giả định của client về phiên bản document đã không còn đúng.

Ứng dụng cần quyết định:

- Đọc lại và tính lại thay đổi.
- Hợp nhất field nếu hai thay đổi không xung đột về nghiệp vụ.
- Trả conflict cho người dùng để họ xem và chọn.
- Bỏ qua thao tác nếu thay đổi đã được thực hiện bởi một request khác.
- Đưa sự kiện vào hàng đợi xử lý lại nếu có quy trình retry.

Không tự động retry vô hạn.

## 4. Sequence number là gì?

Mỗi thao tác thay đổi document được primary shard gán một sequence number (`_seq_no`). Sequence number tăng theo thứ tự thao tác trên shard.

Ví dụ response khi tạo document:

```http
PUT /products/_doc/1567
{
  "product": "r2d2",
  "details": "A resourceful astromech droid"
}
```

Response minh họa:

```json
{
  "_index": "products",
  "_id": "1567",
  "_version": 1,
  "_seq_no": 362,
  "_primary_term": 2,
  "result": "created"
}
```

`_seq_no` là số thứ tự của thao tác được primary shard cấp. Nó không phải số thứ tự toàn cluster và cũng không phải một bộ đếm riêng tăng liên tục cho từng document.

### 4.1. Sequence number của document

Elasticsearch lưu sequence number của thao tác cuối cùng đã thay đổi từng document. Khi đọc document, client nhận sequence number tương ứng với lần sửa gần nhất của document đó.

Nếu document được cập nhật, thao tác mới nhận sequence number mới. Client dùng token cũ sẽ không thể ghi đè thay đổi vừa xảy ra.

### 4.2. Sequence number không phải _version

`_version` là metadata version nội bộ của document, thường bắt đầu từ 1 và tăng khi document được cập nhật hoặc xóa. `_seq_no` thuộc thứ tự operation trên shard.

Không dùng hai giá trị này thay thế cho nhau. Với OCC theo hướng dẫn Elasticsearch hiện hành, dùng cặp `_seq_no` và `_primary_term`.

## 5. Primary term là gì?

`_primary_term` là generation number của primary shard. Giá trị này tăng khi primary shard được giao cho một node khác, ví dụ sau khi primary cũ gặp sự cố và replica được thăng cấp.

Primary term giúp phân biệt các thế hệ primary shard. Nó ngăn thao tác từ một primary generation cũ được xem như thao tác hợp lệ trong generation mới.

Ví dụ:

- Primary shard ban đầu có term 1.
- Một replica được thăng cấp làm primary mới.
- Primary term tăng lên 2.
- Các thao tác mới được điều phối trong primary generation mới.

### 5.1. Vì sao cần cả seq_no và primary_term?

Sequence number thể hiện thứ tự thao tác; primary term thể hiện thế hệ primary điều phối thao tác.

Cặp này xác định phiên bản thao tác cuối của document mà client đã đọc. Khi gửi điều kiện ghi, phải cung cấp cả hai giá trị.

### 5.2. Không tự tăng primary term trong ứng dụng

Ứng dụng chỉ đọc và gửi lại giá trị Elasticsearch trả về. Không tự tính primary term, không lưu một bộ đếm riêng rồi giả định nó tương đương với metadata của shard.

### 5.3. Điều kiện để dùng OCC

OCC dựa trên sequence number. Nếu index được cấu hình để tắt sequence number theo một setting đặc thù của phiên bản, các tham số `if_seq_no` và `if_primary_term` sẽ không khả dụng. Với index thông thường, hãy giữ cơ chế sequence number mặc định và xác minh setting theo phiên bản cluster trước khi thay đổi các tùy chọn consistency.

## 6. Đọc concurrency token

Có hai cách thông dụng để lấy token.

### 6.1. GET API

GET theo document ID trả về `_seq_no` và `_primary_term`:

```http
GET /products/_doc/1567
```

Response minh họa:

```json
{
  "_index": "products",
  "_id": "1567",
  "_version": 1,
  "_seq_no": 362,
  "_primary_term": 2,
  "found": true,
  "_source": {
    "product": "r2d2",
    "details": "A resourceful astromech droid",
    "tags": []
  }
}
```

GET theo ID là lựa chọn thuận tiện khi ứng dụng cần đọc một document để chỉnh sửa. GET API của Elasticsearch là realtime mặc định, nên không phải chờ refresh mới đọc được thao tác ghi vừa hoàn tất.

### 6.2. Search API

Nếu ứng dụng tìm document bằng query rồi cho phép chỉnh sửa kết quả, bật tham số `seq_no_primary_term`:

```http
POST /products/_search?seq_no_primary_term=true
{
  "query": {
    "term": {
      "product": "r2d2"
    }
  }
}
```

Mỗi hit có thể chứa:

```json
{
  "_index": "products",
  "_id": "1567",
  "_seq_no": 362,
  "_primary_term": 2,
  "_source": {
    "product": "r2d2",
    "details": "A resourceful astromech droid"
  }
}
```

Search là near-real-time và chỉ thấy dữ liệu đã refresh. Token trong hit vẫn dùng để phát hiện thay đổi xảy ra sau snapshot search. Nếu cần đọc mới nhất của một document cụ thể, GET theo ID thường phù hợp hơn.

### 6.3. Giữ token cùng với dữ liệu

Khi trả document cho frontend hoặc service khác để chỉnh sửa, giữ cặp token đi cùng payload. Khi client gửi thay đổi, server phải dùng đúng token mà client đã đọc.

Không bỏ token ở tầng API rồi lấy token mới ngay trước khi ghi mà không kiểm tra trạng thái người dùng đã chỉnh sửa. Làm như vậy sẽ che mất conflict giữa lúc người dùng đọc và lúc gửi cập nhật.

## 7. Conditional index bằng if_seq_no và if_primary_term

Index API có thể chỉ thực hiện ghi nếu document vẫn có sequence number và primary term đã đọc.

Ví dụ:

```http
PUT /products/_doc/1567?if_seq_no=362&if_primary_term=2
{
  "product": "r2d2",
  "details": "A resourceful astromech droid",
  "tags": [
    "droid"
  ]
}
```

Nếu document vẫn ở cặp token 362/2, Elasticsearch chấp nhận thao tác. Nếu một request khác đã thay đổi document, Elasticsearch trả version conflict với HTTP 409.

### 7.1. Index API thay thế toàn bộ _source

Index API ghi document source mới. Nếu request bỏ qua field cũ, field đó có thể bị loại khỏi document sau khi thay thế.

Vì vậy, khi dùng index API trong flow OCC, ứng dụng cần có document hoàn chỉnh đã merge đúng với dữ liệu mới nhất.

Nếu chỉ muốn thay đổi một vài field, cân nhắc Update API hoặc script update.

### 7.2. Cả hai điều kiện đều cần thiết

Cần gửi cả `if_seq_no` và `if_primary_term`. Không tự đặt một giá trị mặc định nếu client không có token.

### 7.3. Kết quả thành công trả token mới

Response ghi thành công có `_seq_no` và `_primary_term` mới. Client nên cập nhật token của bản ghi sau khi lưu thành công để lần chỉnh sửa tiếp theo dùng đúng phiên bản.

## 8. Conditional update cho partial document

Update API cũng hỗ trợ điều kiện OCC:

```http
POST /products/_update/1567?if_seq_no=362&if_primary_term=2
{
  "doc": {
    "details": "Updated product description"
  }
}
```

`doc` là partial document được merge vào document hiện tại. Nếu token đã cũ, thao tác bị từ chối.

### 8.1. Update API thực hiện những bước nào?

Update API:

1. Lấy document hiện tại trên shard.
2. Áp dụng partial document hoặc chạy script.
3. Index kết quả mới.

API giúp giảm round trip từ ứng dụng so với việc GET source, sửa ở client rồi PUT toàn bộ source. Tuy nhiên, document vẫn phải được reindex nội bộ sau khi update.

### 8.2. Partial update không tự giải quyết mọi xung đột nghiệp vụ

Nếu hai request cập nhật hai field khác nhau, Update API có thể giảm nguy cơ một request ghi đè toàn bộ source của request còn lại. Nhưng nếu hai request cùng sửa một field, ứng dụng vẫn phải xác định thay đổi nào được chấp nhận.

Ví dụ, hai request cùng đặt status thành hai giá trị khác nhau. Partial update không biết trạng thái nào đúng về mặt nghiệp vụ.

## 9. Conditional delete

Delete API có thể bảo đảm ứng dụng chỉ xóa document nếu nó vẫn là phiên bản đã đọc.

```http
DELETE /products/_doc/1567?if_seq_no=362&if_primary_term=2
```

Nếu document đã thay đổi sau lần đọc, delete bị từ chối với HTTP 409.

Điều này quan trọng trong giao diện quản trị: người dùng mở một bản ghi để xóa, nhưng trong lúc đó một người khác cập nhật trạng thái hoặc thông tin của bản ghi. OCC giúp tránh xóa dựa trên một snapshot cũ mà không có quyết định rõ ràng.

## 10. Xử lý HTTP 409 version conflict

Khi token không còn khớp, Elasticsearch trả lỗi conflict. Response có thể chứa loại lỗi `version_conflict_engine_exception` và thông tin sequence number/primary term hiện tại.

Ví dụ dạng response rút gọn:

```json
{
  "error": {
    "type": "version_conflict_engine_exception",
    "reason": "current document has changed"
  },
  "status": 409
}
```

Nội dung reason cụ thể phụ thuộc phiên bản và ngữ cảnh request.

### 10.1. Quy trình xử lý conflict

Một flow đọc-sửa-ghi nên thực hiện:

1. Nhận HTTP 409.
2. Đọc lại document và token hiện tại.
3. So sánh dữ liệu mới với thay đổi ban đầu.
4. Merge các field nếu nghiệp vụ cho phép.
5. Tính lại thay đổi dựa trên trạng thái mới nhất.
6. Gửi conditional write bằng token mới.
7. Giới hạn số lần retry và ghi log khi conflict kéo dài.

### 10.2. Không gửi lại payload cũ với token mới một cách mù quáng

Giả sử client đọc stock = 10, tính thành 7. Một client khác đã thay đổi stock thành 8. Nếu client đầu chỉ đọc token mới rồi gửi lại payload stock = 7, nó vẫn ghi đè giá trị 8 và làm mất ý nghĩa của thay đổi kia.

Đọc lại phải đi kèm tính lại nghiệp vụ. Với phép giảm số lượng 3 đơn vị, tính lại từ 8 thành 5. Với các field có thể merge, thực hiện merge rõ ràng. Với field không thể merge tự động, yêu cầu người dùng chọn.

### 10.3. Giới hạn retry

Đặt giới hạn retry, ví dụ 3–5 lần tùy workload, kết hợp backoff có jitter khi cần. Nếu document liên tục bị cập nhật, trả conflict hoặc chuyển sang hàng đợi thay vì retry vô hạn.

## 11. Hai chiến lược khác nhau: client OCC và retry_on_conflict

Elasticsearch có tham số `retry_on_conflict` trên Update API. Cần hiểu nó khác với việc client gửi lại một payload stale.

| Cơ chế | Kiểm tra | Khi conflict | Dùng khi |
| --- | --- | --- | --- |
| `if_seq_no` + `if_primary_term` | So sánh với token client đã đọc | Trả 409 để client đọc lại và quyết định | Chỉnh sửa từ UI, read-modify-write, cập nhật cần kiểm tra giả định |
| `retry_on_conflict` | Update operation bị cạnh tranh trong lúc Elasticsearch xử lý | Elasticsearch retry update operation theo số lần cho phép | Script hoặc partial update có thể áp dụng lại an toàn lên source mới |

`retry_on_conflict` mặc định bằng 0. Tăng giá trị chỉ khi logic update có thể được thực thi lại an toàn.

### 11.1. Retry nội bộ không phải merge nghiệp vụ

Elasticsearch có thể chạy lại script trên source mới nhất. Nó không biết người dùng muốn giữ thay đổi nào khi hai người cùng chỉnh sửa cùng một field.

Ví dụ script tăng counter có thể chạy lại hợp lý. Script đặt status thành approved không tự giải quyết trường hợp một request khác đã chuyển status sang rejected.

### 11.2. Không trộn hai cơ chế như một phép chữa tự động

Nếu client đã gửi token cũ để yêu cầu compare-and-set, conflict có nghĩa là snapshot của client không còn hợp lệ. Hãy đọc lại và quyết định. Nếu mục tiêu là một phép biến đổi server-side có thể áp dụng lại, dùng Update API với retry_on_conflict phù hợp.

## 12. Script update cho phép biến đổi nguyên tử

Với các phép toán tương đối như tăng counter, giảm số lượng hoặc thêm một giá trị vào tập hợp, script update thường an toàn hơn việc client đọc số hiện tại rồi gửi giá trị tuyệt đối.

Ví dụ tăng số lượt thích:

```http
POST /articles/_update/article-42?retry_on_conflict=5
{
  "script": {
    "source": "ctx._source.likes += params.delta",
    "params": {
      "delta": 1
    }
  }
}
```

Nếu có xung đột trong quá trình xử lý, Elasticsearch có thể retry update theo cấu hình. Script được áp dụng trên source hiện tại ở lần thử tiếp theo.

### 12.1. Vì sao script increment tốt hơn read-modify-write ở client?

Giả sử counter là 10 và hai request cùng tăng 1.

- Client-side read-modify-write có thể để cả hai cùng ghi 11.
- Script update chạy trên shard có thể áp dụng lần lượt hai phép tăng và tạo kết quả 12.

### 12.2. Chỉ dùng script có semantics rõ ràng

Script phải mô tả phép biến đổi dựa trên trạng thái hiện tại. Không dùng script để che giấu một quy tắc nghiệp vụ phức tạp chưa được xác định.

Với thao tác trừ tồn kho, script cần kiểm tra điều kiện đủ hàng và xử lý trường hợp không đủ tồn. Nếu nghiệp vụ yêu cầu giữ hàng cùng lúc ở nhiều document hoặc nhiều hệ thống, cần một quy trình điều phối rộng hơn.

### 12.3. Retry nội bộ không chống duplicate request

Nếu client gửi request tăng counter, timeout trước khi nhận response rồi gửi lại toàn bộ request, counter có thể tăng hai lần. `retry_on_conflict` chỉ giải quyết conflict nội bộ khi thực thi; nó không nhận diện hai HTTP request là cùng một business event.

Dùng event ID hoặc idempotency key để phát hiện request trùng.

## 13. External versioning cho dữ liệu từ hệ thống nguồn

Có tình huống ứng dụng có version đáng tin cậy từ hệ thống nguồn, ví dụ database quan hệ có cột revision, event stream có sequence number hoặc hệ thống đồng bộ có version tăng đơn điệu.

Elasticsearch hỗ trợ external versioning qua `version` và `version_type`.

Ví dụ nguồn gửi version 42:

```http
PUT /products/_doc/1567?version=42&version_type=external
{
  "product": "r2d2",
  "price": 129.99,
  "source_revision": 42
}
```

Với `version_type=external`, thao tác chỉ được chấp nhận khi version gửi vào lớn hơn version đang lưu, hoặc document chưa tồn tại.

### 13.1. External versioning giúp gì?

Nếu event version 42 đến trước event version 41, Elasticsearch đã lưu 42 sẽ từ chối event cũ 41. Điều này giúp bảo vệ dữ liệu khỏi event đến sai thứ tự.

### 13.2. external_gte cần dùng thận trọng

`external_gte` chấp nhận version bằng hoặc lớn hơn version đang lưu. Nó có thể hữu ích trong một số pipeline có retry cùng source version, nhưng nếu hai payload khác nhau dùng cùng version, payload đến sau vẫn có thể ghi đè payload trước.

Chỉ dùng `external_gte` khi hệ thống nguồn bảo đảm cùng version luôn đại diện cùng một nội dung. Nếu không, ưu tiên `external` và xử lý duplicate event theo quy tắc rõ ràng.

### 13.3. External version không phải seq_no/primary_term

| Metadata | Nguồn | Mục đích |
| --- | --- | --- |
| `_seq_no` | Elasticsearch primary shard | Thứ tự thao tác trong shard |
| `_primary_term` | Elasticsearch | Generation của primary shard |
| `_version` nội bộ | Elasticsearch | Version nội bộ của document |
| External version | Hệ thống nguồn | Bảo vệ thứ tự cập nhật do nguồn xác định |

Không lấy version của database nguồn rồi gán vào `if_seq_no`. Hai cơ chế có semantics khác nhau.

## 14. Bulk API và conflict theo từng item

Bulk API có thể gửi nhiều thao tác trong một request. Với từng action index, update hoặc delete, có thể truyền điều kiện OCC tương ứng.

Ví dụ index document có điều kiện:

```http
POST /_bulk
{"index":{"_index":"products","_id":"1567","if_seq_no":362,"if_primary_term":2}}
{"product":"r2d2","details":"Updated details"}
{"delete":{"_index":"products","_id":"1568","if_seq_no":55,"if_primary_term":3}}
```

Bulk response có cờ `errors` và danh sách `items` theo đúng thứ tự action gửi lên.

### 14.1. HTTP 200 không có nghĩa mọi item thành công

Bulk API có thể trả HTTP 200 nhưng một số item vẫn thất bại, ví dụ conflict 409. Ứng dụng phải kiểm tra:

- `errors` có phải true không.
- Trạng thái từng item.
- `status` và loại lỗi của từng action.
- Document ID và index tương ứng.

### 14.2. Retry riêng item bị conflict

Không gửi lại toàn bộ batch nếu chỉ một vài item bị conflict. Với mỗi item:

1. Ghi nhận ID và token cũ.
2. Đọc lại document nếu cần.
3. Tính lại thay đổi.
4. Gửi lại item bằng token mới.
5. Giữ nguyên các item đã thành công để tránh duplicate side effect.

Với update action trong Bulk API, `retry_on_conflict` có thể dùng cho logic update có thể chạy lại an toàn.

### 14.3. Kiểm soát thứ tự sự kiện

Nếu nhiều event cho cùng document được gửi vào các batch song song, thứ tự arrival có thể không phản ánh thứ tự nghiệp vụ. Cân nhắc partition theo document ID, external versioning hoặc cơ chế ordering ở tầng event consumer.

## 15. Update By Query và version conflict

Update By Query lấy snapshot của index/data stream khi request bắt đầu, sau đó cập nhật các document phù hợp theo internal versioning. Nếu document thay đổi giữa lúc snapshot được tạo và lúc update được xử lý, thao tác có thể gặp version conflict.

Ví dụ:

```http
POST /products/_update_by_query?conflicts=proceed
{
  "query": {
    "term": {
      "status": "pending"
    }
  },
  "script": {
    "source": "ctx._source.status = 'archived'"
  }
}
```

### 15.1. abort và proceed

- `conflicts=abort`: dừng khi gặp version conflict; đây là mặc định.
- `conflicts=proceed`: tiếp tục xử lý document khác và đếm các conflict đã gặp.

`proceed` không merge document bị conflict và cũng không tự retry logic nghiệp vụ của document đó.

### 15.2. Thao tác thành công không bị rollback

Update By Query xử lý theo batch. Nếu một batch có một số update thành công rồi một lỗi không thể phục hồi xảy ra, các thao tác đã thành công vẫn được giữ. Đây không phải transaction toàn index.

### 15.3. Theo dõi response

Kiểm tra `version_conflicts`, `updated`, `noops`, `failures`, `batches`, `retries` và `timed_out`. Nếu dùng `conflicts=proceed`, phải có quy trình xử lý các document bị bỏ qua sau đó.

## 16. Java API Client

Elasticsearch Java API Client hỗ trợ các thuộc tính `ifSeqNo` và `ifPrimaryTerm` trong Index Request. Ví dụ dưới đây minh họa flow đọc rồi conditional index; kiểu dữ liệu và builder có thể điều chỉnh theo model của ứng dụng.

```java
GetResponse<Product> current = client.get(
    g -> g.index("products").id("1567"),
    Product.class
);

Product updated = current.source();
updated.setDetails("Updated product description");

IndexResponse saved = client.index(
    i -> i.index("products")
          .id("1567")
          .ifSeqNo(current.seqNo())
          .ifPrimaryTerm(current.primaryTerm())
          .document(updated)
);
```

Nếu một request khác thay đổi document giữa GET và index, Elasticsearch trả conflict. Ứng dụng cần bắt lỗi tương ứng với HTTP 409, đọc lại document, merge và thử lại theo giới hạn.

### 16.1. Không lấy token từ một object khác

Token phải thuộc đúng document, đúng index và đúng lần đọc mà payload được xây dựng từ đó. Không tái sử dụng token của document khác hoặc giữ token vô thời hạn trong cache.

### 16.2. Xử lý conflict ở tầng service

Một service method có thể đọc document và token, áp dụng command nghiệp vụ, gửi conditional index, rồi nếu conflict thì đọc lại và quyết định merge hoặc trả lỗi.

Không nên tự động retry mọi exception. Lỗi mapping, authorization hoặc cluster unavailable cần xử lý khác version conflict.

## 17. Spring Data Elasticsearch

Spring Data Elasticsearch cung cấp record `SeqNoPrimaryTerm` để hỗ trợ optimistic locking cho full-update scenario.

Khi entity có field kiểu `SeqNoPrimaryTerm`:

- Giá trị được tự động điền khi đọc entity bằng các thao tác như get hoặc search.
- Nếu field có sequence number và primary term hợp lệ, các giá trị được gửi lại khi index entity.
- Nếu cặp token đã thay đổi, thao tác index ném `OptimisticLockingFailureException`.
- Field này được xem là transient và không tạo mapping field tương ứng trong Elasticsearch.

Ví dụ entity:

```java
@Document(indexName = "products")
public class Product {

    @Id
    private String id;

    private String name;

    private String details;

    private SeqNoPrimaryTerm seqNoPrimaryTerm;

    // getters and setters
}
```

Ví dụ service:

```java
@Service
public class ProductService {

    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    public Product updateDetails(String id, String details) {
        Product product = repository.findById(id)
            .orElseThrow(() -> new NoSuchElementException(id));

        product.setDetails(details);

        // SeqNoPrimaryTerm đã được Spring Data điền khi đọc.
        // Nếu document đã thay đổi, save có thể ném
        // OptimisticLockingFailureException.
        return repository.save(product);
    }
}
```

Kiểu package và hành vi tích hợp cần đối chiếu phiên bản Spring Data Elasticsearch đang dùng. Đảm bảo entity được đọc từ Elasticsearch trước khi save để token có giá trị.

### 17.1. Bắt OptimisticLockingFailureException

Nếu có conflict, tầng service có thể chuyển exception thành HTTP 409 cho API hoặc thực hiện một quy trình đọc lại/merge. Không bỏ qua exception rồi báo thành công cho người dùng.

### 17.2. Full update và partial update

`SeqNoPrimaryTerm` hỗ trợ flow đọc entity rồi reindex nội dung mới. Nếu dùng các API partial update hoặc script update trực tiếp, kiểm tra API tương ứng có truyền điều kiện token hoặc retry semantics theo yêu cầu.

## 18. Chọn chiến lược theo loại nghiệp vụ

| Nghiệp vụ | Chiến lược gợi ý | Lý do |
| --- | --- | --- |
| Người dùng sửa hồ sơ | if_seq_no + if_primary_term | Không ghi đè thay đổi của người khác |
| Chỉnh sửa mô tả sản phẩm | OCC và merge field | Bảo vệ chỉnh sửa đồng thời |
| Tăng view/like counter | Script update + retry_on_conflict | Phép biến đổi tương đối trên trạng thái mới |
| Trừ tồn kho | Script có kiểm tra điều kiện và idempotency key | Giữ invariant của số lượng |
| Đồng bộ CDC từ database | External versioning | Tôn trọng revision từ nguồn |
| Bulk import | Bulk item OCC hoặc external version | Kiểm tra từng item và ordering |
| Cập nhật hàng loạt theo query | Update By Query + xử lý conflicts | Theo dõi snapshot conflict |
| Xóa bản ghi qua UI | Conditional delete | Tránh xóa một phiên bản đã thay đổi |

### 18.1. OCC chỉ bảo vệ document được điều kiện hóa

OCC không tự đảm bảo invariant trải trên nhiều document. Ví dụ chuyển tiền giữa hai tài khoản cần cập nhật hai document và đảm bảo tổng tiền không thay đổi. Conditional write riêng lẻ cho mỗi document không tạo transaction atomic giữa chúng.

Với invariant nhiều document, cân nhắc lưu aggregate trong một document, dùng database giao dịch làm nguồn sự thật, hoặc xây dựng workflow/saga có trạng thái và bù trừ rõ ràng.

### 18.2. Phân biệt conflict kỹ thuật và conflict nghiệp vụ

Một HTTP 409 cho biết token cũ. Ứng dụng vẫn phải hiểu hai thay đổi có thể merge hay không. Ví dụ hai client sửa hai field độc lập có thể merge; hai client cùng duyệt và từ chối một yêu cầu thì cần quy tắc nghiệp vụ quyết định.

## 19. Idempotency và retry an toàn

Retry có thể xuất hiện ở nhiều tầng:

- Elasticsearch retry nội bộ do version conflict.
- HTTP client retry vì timeout hoặc lỗi mạng.
- Message consumer retry vì process restart.
- Người dùng bấm nút nhiều lần.

Mỗi tầng có nguyên nhân khác nhau.

### 19.1. Dùng idempotency key

Với business command như đặt hàng hoặc trừ kho, tạo request/event ID duy nhất. Lưu ID đã xử lý hoặc thiết kế document event để một ID không thể được áp dụng hai lần.

### 19.2. Phân biệt timeout với conflict

Nếu client timeout, không biết server đã xử lý hay chưa. Đọc lại trạng thái hoặc kiểm tra idempotency key trước khi gửi lại command.

Nếu server trả 409 do OCC, biết request không được áp dụng theo token cũ; đọc lại và xử lý theo trạng thái mới.

### 19.3. Backoff và giới hạn tải

Khi conflict liên tục trên một document nóng, retry ngay lập tức có thể làm contention tăng thêm. Dùng giới hạn retry, backoff có jitter và theo dõi tỷ lệ conflict. Nếu một document trở thành điểm nóng, cân nhắc thay đổi mô hình dữ liệu hoặc gom thao tác vào một command processor.

## 20. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Không gửi token khi ghi read-modify-write | Có thể ghi đè thay đổi mới | Dùng if_seq_no và if_primary_term |
| Chỉ gửi if_seq_no | Thiếu generation của primary | Gửi cả cặp token |
| Dùng _version thay cho seq_no/primary_term | Nhầm semantics versioning | Dùng đúng cơ chế OCC |
| Tự tăng primary_term | Token không còn phản ánh shard | Chỉ dùng giá trị Elasticsearch trả về |
| Gặp 409 rồi gửi lại payload cũ | Vẫn có thể ghi đè thay đổi mới | Đọc lại và tính lại/merge |
| Dùng retry_on_conflict cho logic không an toàn | Script có thể áp dụng lại sai nghiệp vụ | Chỉ retry phép biến đổi có semantics rõ |
| Nghĩ retry_on_conflict chống duplicate HTTP | Counter có thể tăng hai lần | Dùng idempotency key |
| Không kiểm tra Bulk items | Bỏ sót conflict từng document | Kiểm tra errors và từng item |
| Dùng conflicts=proceed như auto-merge | Document conflict bị bỏ qua | Theo dõi version_conflicts và xử lý lại |
| Coi Update By Query là transaction | Một phần update có thể đã commit | Thiết kế xử lý batch và failure |
| Dùng external_gte tùy tiện | Payload cùng version có thể ghi đè nhau | Chỉ dùng khi nguồn bảo đảm version semantics |
| Dùng OCC per-document cho invariant nhiều document | Không bảo đảm atomicity toàn nghiệp vụ | Dùng aggregate/workflow/transaction phù hợp |
| Retry vô hạn | Tăng tải và không kết thúc | Giới hạn retry, backoff, quan sát contention |
| Bỏ token sau khi đọc qua Spring Data | Save không kiểm tra đúng phiên bản | Giữ SeqNoPrimaryTerm trên entity |

## 21. Lab: tái hiện và ngăn lost update

Lab sử dụng một index nhỏ và hai client giả lập.

### Bài A — Tạo index và document

```http
PUT /occ-lab
{
  "mappings": {
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "stock": {
        "type": "integer"
      },
      "reserved": {
        "type": "integer"
      }
    }
  }
}

PUT /occ-lab/_doc/item-1
{
  "product_id": "item-1",
  "stock": 10,
  "reserved": 0
}
```

### Bài B — Đọc cùng một phiên bản

Mở hai client A và B. Cả hai đọc document:

```http
GET /occ-lab/_doc/item-1
```

Ghi lại `_seq_no` và `_primary_term`. Hai client phải dùng cùng cặp token này để mô phỏng cùng snapshot.

### Bài C — Ghi từ client A

Giả sử client A muốn giảm stock 2 đơn vị. Thay `SEQ_A` và `TERM_A` bằng giá trị thực vừa đọc:

```http
PUT /occ-lab/_doc/item-1?if_seq_no=SEQ_A&if_primary_term=TERM_A
{
  "product_id": "item-1",
  "stock": 8,
  "reserved": 0
}
```

Ghi lại response và token mới.

### Bài D — Ghi từ client B bằng token cũ

Client B muốn giảm stock 3 đơn vị, vẫn sử dụng token cũ đã đọc ở bài B:

```http
PUT /occ-lab/_doc/item-1?if_seq_no=SEQ_B&if_primary_term=TERM_B
{
  "product_id": "item-1",
  "stock": 7,
  "reserved": 0
}
```

Request này phải bị từ chối nếu client A đã thay đổi document sau lần đọc chung. Quan sát HTTP 409.

### Bài E — Đọc lại và merge

Client B đọc document mới nhất:

```http
GET /occ-lab/_doc/item-1
```

Tính lại stock từ giá trị hiện tại 8, trừ tiếp 3 đơn vị thành 5. Gửi PUT bằng token mới vừa đọc. Kiểm tra giá trị cuối là 5.

### Bài F — Thử scripted increment

Tạo counter:

```http
PUT /occ-lab/_doc/counter-1
{
  "count": 0
}
```

Gửi nhiều lần update script:

```http
POST /occ-lab/_update/counter-1?retry_on_conflict=5
{
  "script": {
    "source": "ctx._source.count += params.delta",
    "params": {
      "delta": 1
    }
  }
}
```

Chạy đồng thời nhiều request và quan sát kết quả. Để kiểm thử concurrency thực sự, dùng client script hoặc load test có nhiều request song song; chạy tuần tự trong Dev Tools không tạo ra race condition.

### Bài G — Kiểm tra conditional delete

Đọc document và lưu token. Sau đó cập nhật document bằng một request khác. Thử delete với token cũ và xác nhận conflict.

### Bài H — Ghi kết quả

| Thử nghiệm | Kết quả cần ghi |
| --- | --- |
| Token ban đầu của A/B | seq_no, primary_term |
| Ghi conditional của A | HTTP status, token mới |
| Ghi của B với token cũ | HTTP 409 |
| Đọc lại và merge của B | Giá trị stock cuối |
| Script increment đồng thời | Số request, count cuối |
| Conditional delete cũ | HTTP status |
| Bulk item conflict | errors và item status |

Ghi response thực tế từ cluster; không giả định sequence number cố định giữa các lần chạy.

## 22. Checklist trước khi triển khai

- [ ] Xác định thao tác nào có nguy cơ lost update.
- [ ] Chọn conditional write cho read-modify-write.
- [ ] Đọc và giữ cả _seq_no lẫn _primary_term.
- [ ] Dùng đúng token của document và index đã đọc.
- [ ] Dùng GET khi cần đọc realtime theo document ID.
- [ ] Bật seq_no_primary_term cho Search API khi cần chỉnh sửa từ search hit.
- [ ] Xử lý HTTP 409 riêng với lỗi mạng, mapping và authorization.
- [ ] Khi conflict, đọc lại và tính lại thay đổi.
- [ ] Không retry payload stale với token mới mà không merge.
- [ ] Dùng retry_on_conflict cho script/partial update có thể áp dụng lại an toàn.
- [ ] Thiết kế idempotency key cho command có side effect.
- [ ] Kiểm tra từng item trong Bulk API response.
- [ ] Theo dõi version_conflicts của Update By Query.
- [ ] Chọn external versioning khi nguồn có revision đơn điệu đáng tin cậy.
- [ ] Không dùng external_gte nếu chưa kiểm soát payload cùng version.
- [ ] Không kỳ vọng OCC một document tạo transaction nhiều document.
- [ ] Đặt giới hạn retry và backoff.
- [ ] Đo conflict rate và tìm document nóng.
- [ ] Kiểm tra API/client version và hỗ trợ của Spring Data Elasticsearch.

## 23. Câu hỏi tự kiểm tra

1. Lost update là gì?
2. Vì sao hai client có thể cùng đọc một giá trị rồi ghi đè kết quả của nhau?
3. Optimistic concurrency control khác pessimistic locking thế nào?
4. Sequence number được cấp bởi thành phần nào?
5. Primary term thay đổi trong tình huống nào?
6. Vì sao cần cả _seq_no và _primary_term?
7. Cặp token được trả về bởi API nào?
8. Search API dùng tham số nào để trả token cho từng hit?
9. if_seq_no và if_primary_term dùng để làm gì?
10. Conditional index khác partial update thế nào?
11. Khi nào Elasticsearch trả HTTP 409?
12. Vì sao không nên gửi lại payload cũ sau conflict?
13. retry_on_conflict khác client-side OCC ra sao?
14. Vì sao script increment phù hợp với retry nội bộ?
15. retry_on_conflict có chống duplicate HTTP request không?
16. Bulk API biểu diễn OCC theo từng item thế nào?
17. Vì sao phải kiểm tra errors và items dù HTTP status là 200?
18. Update By Query dùng snapshot và versioning ra sao?
19. conflicts=proceed có tự merge document không?
20. External versioning bảo vệ thứ tự event như thế nào?
21. external và external_gte khác nhau ở đâu?
22. Spring Data Elasticsearch dùng SeqNoPrimaryTerm như thế nào?
23. Vì sao OCC một document không bảo đảm transaction nhiều document?
24. Cần thiết kế retry và idempotency ra sao?

**Ghi nhớ:** Lost update xảy ra khi client ghi dựa trên snapshot cũ. Elasticsearch cung cấp cặp _seq_no và _primary_term để conditional write bằng if_seq_no và if_primary_term. Khi token không khớp, request nhận HTTP 409; ứng dụng phải đọc lại và merge hoặc yêu cầu quyết định nghiệp vụ. retry_on_conflict phù hợp với update script có thể áp dụng lại an toàn, còn external versioning dùng khi hệ thống nguồn có revision đáng tin cậy. Luôn kiểm tra từng Bulk item, thiết kế idempotency và nhớ rằng OCC bảo vệ từng document chứ không tạo transaction nhiều document.

## Tài liệu tham khảo

- [Optimistic concurrency control — Elasticsearch Reference](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/optimistic-concurrency-control)
- [Update a document — Elasticsearch API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-update)
- [Bulk API — Elasticsearch API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-bulk)
- [Update By Query API — Elasticsearch API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-update-by-query)
- [Index API and external versioning — Elasticsearch API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-index)
- [SeqNoPrimaryTerm — Spring Data Elasticsearch API](https://docs.spring.io/spring-data/elasticsearch/docs/current/api/org/springframework/data/elasticsearch/core/query/SeqNoPrimaryTerm.html)

Một số tên builder, exception và hành vi có thể khác giữa các phiên bản Elasticsearch Java API Client và Spring Data Elasticsearch. Hãy kiểm tra dependency của dự án trước khi áp dụng code tích hợp.
