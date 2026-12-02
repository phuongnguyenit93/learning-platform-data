# Retry sau timeout khi chưa biết yêu cầu đã thành công hay chưa trong Elasticsearch

Ứng dụng gửi một lệnh ghi document tới Elasticsearch. Request bị timeout trước khi client nhận được response. Điều đó **không chứng minh document chưa được ghi**: node có thể đã xử lý và lưu dữ liệu, nhưng response bị mất trên đường về. Nếu ứng dụng gửi lại một thao tác không an toàn, document có thể bị nhân đôi hoặc phép cập nhật có thể được áp dụng hai lần.

Đây là tình huống **ambiguous outcome** — client không biết thao tác đã thành công hay chưa. Cách xử lý đúng bắt đầu bằng việc thiết kế thao tác có thể retry an toàn, dùng định danh ổn định, đối chiếu trạng thái sau timeout và giới hạn retry. Elasticsearch cung cấp các cơ chế như document ID, create semantics, optimistic concurrency control và thông tin sequence number; ứng dụng cần kết hợp chúng với idempotency key và chính sách retry phù hợp.

Bài học thuộc chương **Tính đúng đắn** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng tới lập chỉ mục, tìm kiếm toàn văn và phân tích document, từ mapping, analyzer, Query DSL, relevance scoring đến aggregation và vector search; đồng thời thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java/Spring Data Elasticsearch. Nội dung tập trung vào bảo toàn tính đúng đắn khi ghi dữ liệu qua mạng không ổn định và khi client phải retry một thao tác có kết quả chưa rõ.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao timeout không đồng nghĩa với write thất bại.
2. Phân biệt timeout ở client với tham số timeout của Elasticsearch API.
3. Nhận diện thao tác ghi idempotent và non-idempotent.
4. Dùng document ID ổn định để tránh tạo document trùng khi retry.
5. Phân biệt Index API, Create API, Update API và Delete API trong tình huống retry.
6. Hiểu giới hạn của retry_on_conflict và optimistic concurrency control.
7. Xử lý timeout của Bulk API và lỗi từng item.
8. Dùng GET để đối chiếu kết quả sau một lần ghi không rõ trạng thái.
9. Thiết kế exponential backoff, jitter, retry budget và dead-letter handling.
10. Tích hợp retry an toàn bằng Java API Client hoặc Spring Data Elasticsearch.

## 2. Vì sao timeout tạo ra kết quả không rõ?

Một write request đi qua nhiều bước:

1. Client gửi request qua mạng.
2. Elasticsearch nhận request và chọn shard primary.
3. Primary thực hiện thao tác ghi.
4. Thay đổi được chuyển tới replica theo cơ chế replication.
5. Elasticsearch tạo response.
6. Response đi qua mạng về client.

Timeout có thể xảy ra ở nhiều thời điểm. Ví dụ, primary đã ghi document nhưng kết nối bị ngắt trước khi response về client. Client chỉ nhìn thấy timeout, không biết primary đã xử lý tới đâu.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Primary shard
    participant R as Replica shard
    C->>P: Index document
    P->>P: Apply write
    P->>R: Replicate operation
    R-->>P: Acknowledge
    P--xC: Response lost / client timeout
    Note over C: Client không biết write đã hoàn tất
    C->>P: Retry request
~~~

Có hai khả năng sau timeout:

- Request chưa tới Elasticsearch hoặc chưa được thực hiện.
- Request đã được thực hiện, nhưng client không nhận được response.

Vì client không phân biệt được hai trường hợp chỉ từ timeout, retry phải được thiết kế sao cho không làm sai trạng thái dữ liệu nếu thao tác trước đã thành công.

## 3. Phân biệt các loại timeout

Không phải mọi tham số mang tên timeout đều có cùng ý nghĩa.

| Loại | Nơi phát sinh | Ý nghĩa |
|---|---|---|
| Client/network timeout | HTTP client, proxy, load balancer | Client ngừng chờ response sau thời hạn |
| Elasticsearch API timeout | Tham số API cụ thể | Giới hạn thời gian chờ cho một điều kiện hoặc hoạt động được API quy định |
| Search timeout | Search request | Giới hạn thời gian xử lý tìm kiếm; response có thể đánh dấu timed_out |
| wait_for_active_shards | Index/create request | Số shard copies cần active trước khi thao tác ghi tiếp tục |

Với Index API, tham số timeout liên quan đến việc chờ shard copies cần thiết hoạt động theo wait_for_active_shards. Nó không phải bằng chứng rằng client đã nhận được kết quả ghi. Client có thể hết thời gian chờ ở tầng HTTP trong khi Elasticsearch vẫn đang xử lý.

Ví dụ:

~~~http
PUT /orders/_doc/order-100?wait_for_active_shards=all&timeout=5s
{
  "order_id": "order-100",
  "status": "accepted",
  "amount": 250000
}
~~~

Request yêu cầu các shard copies cần thiết active trước khi tiến hành ghi và chờ tối đa theo tham số timeout cho điều kiện đó. Cấu hình này không thay thế timeout của HTTP client và không biến write thành thao tác exactly-once.

### 3.1. Refresh không phải cơ chế xác nhận retry

Index API có thể dùng refresh=wait_for để đợi document có thể tìm thấy qua search sau refresh. Điều đó liên quan đến search visibility, không giải quyết việc response bị mất.

GET document theo ID là realtime mặc định và thường phù hợp để đối chiếu trạng thái sau timeout. Nếu cần xác minh bằng search query, hãy hiểu refresh behavior và tránh ép refresh sau mỗi document vì có thể làm giảm hiệu năng.

## 4. Idempotency: nền tảng của retry an toàn

Một thao tác idempotent có cùng kết quả trạng thái cuối khi thực hiện một hoặc nhiều lần với cùng đầu vào. Ví dụ đặt status thành accepted nhiều lần vẫn cho trạng thái accepted.

Một thao tác non-idempotent có thể thay đổi kết quả mỗi lần chạy. Ví dụ tăng counter thêm 1; nếu request đầu đã thành công nhưng client retry, counter sẽ tăng hai lần.

| Thao tác | Có thể retry an toàn? | Điều kiện |
|---|---|---|
| Index document bằng ID cố định và cùng nội dung | Thường có, về trạng thái document | Nội dung và pipeline phải ổn định, không tạo side effect |
| POST document với ID tự sinh | Không mặc định | Mỗi lần retry có thể tạo ID mới |
| Create với ID cố định | Cần đối chiếu khi nhận conflict | Lần đầu có thể đã tạo thành công |
| Update gán một giá trị cố định | Thường có | Cùng giá trị và cùng logic |
| Script tăng counter | Không | Retry có thể tăng hai lần |
| Delete cùng ID | Trạng thái cuối thường idempotent | Xem xét side effect và ý nghĩa response |
| Bulk chứa thao tác hỗn hợp | Phụ thuộc từng item | Phải giữ ID và phân loại từng operation |

Idempotency cần được xét ở cả tầng Elasticsearch và tầng nghiệp vụ. Một request có thể ghi document cùng ID nhưng vẫn tạo side effect ngoài Elasticsearch như gửi email, tính tiền hoặc phát event. Các side effect đó cần cơ chế idempotency riêng.

## 5. Dùng ID ổn định thay cho ID tự sinh

Với Index API, ứng dụng có thể cung cấp document ID:

~~~http
PUT /orders/_doc/order-100
{
  "order_id": "order-100",
  "event_id": "evt-7f31",
  "status": "accepted",
  "amount": 250000
}
~~~

Nếu client timeout và gửi lại đúng request với cùng ID và cùng nội dung, Elasticsearch ghi vào cùng document ID. Trạng thái cuối của document vẫn là nội dung đó thay vì tạo thêm một document mới.

So sánh với ID tự sinh:

~~~http
POST /orders/_doc
{
  "order_id": "order-101",
  "event_id": "evt-7f32",
  "status": "accepted",
  "amount": 300000
}
~~~

Nếu retry POST này, Elasticsearch có thể sinh một ID mới cho lần gửi lại và tạo document thứ hai. Vì vậy, với event cần deduplicate, hãy tạo ID ổn định từ khóa nghiệp vụ hoặc event ID trước khi gửi.

### 5.1. ID ổn định phải đại diện cho một sự kiện

Không dùng một ID cố định cho nhiều sự kiện khác nhau của cùng một entity nếu mỗi sự kiện cần được lưu riêng. Ví dụ:

- Order document đại diện trạng thái hiện tại có thể dùng order ID.
- Event ledger có thể dùng event ID duy nhất.
- Lịch sử thay đổi có thể dùng ID kết hợp entity ID và sequence nghiệp vụ.

Chọn khóa theo semantics dữ liệu, không chỉ để tránh duplicate.

### 5.2. Pipeline cũng phải được xem xét

Retry cùng ID và cùng source thường cho cùng trạng thái document nếu pipeline có tính xác định. Nếu ingest pipeline tạo timestamp mới, random value hoặc tính field phụ thuộc thời điểm chạy, lần retry có thể ghi nội dung khác.

Với thao tác cần idempotency chặt, hãy tạo các giá trị như event_time, event_id và request timestamp ở phía ứng dụng trước lần gửi đầu tiên; giữ nguyên chúng trong mọi lần retry. Tránh dùng ingest timestamp hiện tại làm dữ liệu nghiệp vụ cần ổn định.

## 6. Index API và Create API khi retry

Hai thao tác này có semantics khác nhau.

### 6.1. Index với ID cố định

Index API tạo document nếu chưa có hoặc thay thế nội dung document cùng ID nếu đã có. Ví dụ:

~~~http
PUT /orders/_doc/order-100
{
  "order_id": "order-100",
  "event_id": "evt-7f31",
  "status": "accepted",
  "amount": 250000
}
~~~

Gửi lại cùng request có thể ghi lại cùng trạng thái source. Đây là lựa chọn đơn giản cho kiểu dữ liệu biểu diễn trạng thái hiện tại, khi ứng dụng có thể gửi toàn bộ nội dung mong muốn.

Không dùng Index API retry mù nếu payload được tạo lại khác nhau ở mỗi lần gửi hoặc nếu document chứa field được tính theo thời điểm hiện tại.

ID cố định không tự bảo vệ trước writer khác. Nếu một writer khác cập nhật document sau lần ghi đầu, retry PUT cũ có thể ghi đè trạng thái mới hơn. Khi có nhiều writer đồng thời, kết hợp ID ổn định với if_seq_no/if_primary_term hoặc external versioning để ngăn thao tác cũ ghi đè dữ liệu mới.

### 6.2. Create chỉ tạo nếu ID chưa tồn tại

Create API từ chối nếu document ID đã tồn tại:

~~~http
PUT /orders/_create/order-100
{
  "order_id": "order-100",
  "event_id": "evt-7f31",
  "status": "accepted",
  "amount": 250000
}
~~~

Nếu lần đầu đã thành công nhưng response bị mất, lần retry có thể trả HTTP 409 vì ID đã tồn tại. Không nên coi 409 này là thất bại nghiệp vụ ngay lập tức. Hãy GET document và xác minh event_id hoặc nội dung có đúng sự kiện đang retry hay không.

Nếu ID đã tồn tại nhưng thuộc một event khác, đây là xung đột thực sự cần xử lý, không được ghi đè một cách tự động.

### 6.3. Quy trình reconcile sau Create timeout

1. Gửi Create với ID ổn định.
2. Nếu nhận response thành công, hoàn tất.
3. Nếu timeout, đánh dấu kết quả chưa rõ.
4. GET document theo ID.
5. Nếu document tồn tại và event_id/payload hash khớp, coi thao tác đã hoàn tất.
6. Nếu document không tồn tại, retry Create theo retry policy.
7. Nếu ID tồn tại nhưng nội dung khác, đưa vào luồng conflict/manual review.

GET có thể trả chưa tìm thấy nếu request đầu chưa được thực hiện hoặc vẫn chưa hoàn tất. Có thể retry Create với cùng ID; nếu request đầu hoàn tất trong lúc đó, lần Create tiếp theo sẽ trả conflict và ứng dụng phải GET/đối chiếu lại. Nếu GET gặp lỗi tạm thời, tiếp tục retry reconciliation với giới hạn thay vì vội gửi một thao tác ghi mới.

## 7. Update API: retry_on_conflict không giải quyết timeout

Update API hỗ trợ retry_on_conflict để Elasticsearch thử lại thao tác update khi gặp xung đột phiên bản nội bộ giữa lúc đọc và ghi. Tham số này không phải cơ chế deduplication cho một request bị timeout ở client.

### 7.1. Update gán giá trị cố định

~~~http
POST /orders/_update/order-100
{
  "doc": {
    "status": "paid"
  }
}
~~~

Nếu gửi lại cùng update, status vẫn là paid. Với phép gán cố định, trạng thái cuối có tính idempotent nếu không có side effect khác.

### 7.2. Script tăng giá trị

~~~http
POST /orders/_update/order-100
{
  "script": {
    "source": "ctx._source.retry_count += params.increment",
    "params": {
      "increment": 1
    }
  }
}
~~~

Nếu request đầu đã tăng retry_count nhưng response bị mất, gửi lại script có thể tăng thêm lần nữa. Đây là thao tác non-idempotent.

### 7.3. retry_on_conflict

~~~http
POST /orders/_update/order-100?retry_on_conflict=3
{
  "script": {
    "source": "ctx._source.status = params.status",
    "params": {
      "status": "paid"
    }
  }
}
~~~

retry_on_conflict xử lý xung đột khi Elasticsearch thực thi update trên document bị thay đổi đồng thời. Nó không biết client đã nhận response hay chưa, không nhận diện hai request là cùng một nghiệp vụ và không ngăn script tăng counter chạy lại do client retry.

Chỉ dùng retry_on_conflict khi logic update có thể chạy lại an toàn trước xung đột. Với script không idempotent, cần thiết kế deduplication theo event ID hoặc thay đổi mô hình dữ liệu.

## 8. Optimistic concurrency control

Elasticsearch cung cấp _seq_no và _primary_term để kiểm soát cập nhật dựa trên phiên bản document. Khi đọc document, client có thể lưu hai giá trị này rồi gửi write với điều kiện tương ứng.

### 8.1. Đọc document và lấy token phiên bản

~~~http
GET /orders/_doc/order-100
~~~

Response chứa metadata như _seq_no và _primary_term. Ví dụ giả định:

~~~json
{
  "_id": "order-100",
  "_seq_no": 12,
  "_primary_term": 3,
  "_source": {
    "order_id": "order-100",
    "status": "accepted"
  }
}
~~~

### 8.2. Ghi với điều kiện phiên bản

~~~http
PUT /orders/_doc/order-100?if_seq_no=12&if_primary_term=3
{
  "order_id": "order-100",
  "status": "paid"
}
~~~

Nếu document đã bị thay đổi sau lần đọc, Elasticsearch trả conflict thay vì ghi đè thay đổi mới hơn.

### 8.3. Retry sau timeout với điều kiện phiên bản

Nếu client timeout sau request trên, không nên lấy token mới rồi gửi lại cùng thay đổi một cách mù quáng. Hãy GET document:

- Nếu source đã thể hiện thay đổi mong muốn, thao tác trước có thể đã thành công.
- Nếu source vẫn ở trạng thái cũ và token chưa thay đổi, có thể retry với token cũ.
- Nếu token đã thay đổi nhưng source không đúng trạng thái mong muốn, một writer khác có thể đã cập nhật; cần đọc lại, hợp nhất nghiệp vụ và tạo thao tác mới.

Optimistic concurrency control bảo vệ trước lost update. Nó không tự biến một thao tác nghiệp vụ thành exactly-once.

## 9. External versioning và event sequence

Khi dữ liệu có version do hệ thống nguồn quản lý, có thể dùng external versioning để Elasticsearch chỉ nhận phiên bản mới hơn.

Ví dụ:

~~~http
PUT /orders/_doc/order-200?version=42&version_type=external
{
  "order_id": "order-200",
  "source_version": 42,
  "status": "shipped"
}
~~~

Với version_type=external, version mới phải lớn hơn version hiện tại. Nếu retry cùng version sau khi lần đầu đã thành công, request có thể bị conflict. Hãy GET document và xác minh source_version.

Elasticsearch cũng hỗ trợ external_gte, cho phép version bằng hoặc lớn hơn version đang lưu. Cơ chế này có thể giúp retry cùng version, nhưng chỉ an toàn khi cùng một version luôn đại diện cho cùng một payload. Nếu hai payload khác nhau dùng cùng version, request đến sau có thể ghi đè dữ liệu cùng version.

Không dùng timestamp có độ phân giải thấp làm version nếu nhiều event có thể phát sinh trong cùng khoảng thời gian. Dùng sequence đơn điệu hoặc version do hệ thống nguồn quản lý.

## 10. Bulk API và timeout không rõ kết quả

Bulk API xử lý nhiều thao tác trong một request. Nếu response nhận được, từng item có trạng thái riêng. Nếu toàn request timeout và không có response, client có thể không biết item nào đã được ghi.

### 10.1. Bulk có response

Ví dụ:

~~~http
POST /_bulk
{"index":{"_index":"orders","_id":"order-301"}}
{"order_id":"order-301","event_id":"evt-301","status":"accepted"}
{"create":{"_index":"orders","_id":"order-302"}}
{"order_id":"order-302","event_id":"evt-302","status":"accepted"}
{"update":{"_index":"orders","_id":"order-303","retry_on_conflict":2}}
{"doc":{"status":"paid"}}
~~~

Khi nhận response, kiểm tra:

- errors ở cấp bulk response.
- items theo đúng thứ tự request.
- status của từng item.
- result và error của từng item.

Chỉ retry item thất bại có thể retry an toàn. Không gửi lại toàn bộ bulk nếu một số item đã thành công, trừ khi mọi operation trong bulk được thiết kế idempotent.

### 10.2. Bulk timeout và mất response

Nếu client timeout trước khi nhận bulk response:

1. Lưu lại danh sách operation cùng ID, event ID và payload gốc.
2. Đánh dấu toàn batch là trạng thái chưa rõ, không đánh dấu tất cả là thất bại.
3. Reconcile theo ID hoặc operation key nếu có thể.
4. Với operation có ID ổn định và semantics idempotent, retry các operation chưa xác minh.
5. Với update script không idempotent, không replay mù; cần kiểm tra trạng thái hoặc dùng deduplication.
6. Ghi lại kết quả từng operation để không mất dấu batch.

### 10.3. Không suy luận từ HTTP status của bulk một cách đơn giản

Bulk response có thể có HTTP status thành công trong khi errors=true và một số item thất bại. Ngược lại, nếu client không nhận được response, không có dữ liệu để phân loại item theo status.

Ứng dụng phải đọc body bulk response và lưu trạng thái item. Đừng chỉ kiểm tra exception hoặc HTTP status ở cấp request.

## 11. Phân loại lỗi trước khi retry

Không phải lỗi nào cũng nên retry.

| Tình huống | Hướng xử lý |
|---|---|
| Client timeout, connection reset, response bị mất | Kết quả ghi chưa rõ; reconcile hoặc retry idempotent |
| HTTP 429 / rejection do quá tải | Retry có backoff và jitter; giảm concurrency nếu kéo dài |
| Lỗi tạm thời 502/503/504 từ proxy hoặc hạ tầng | Xác minh trạng thái nếu write có thể đã tới server; retry theo policy |
| HTTP 400 do mapping/validation/parse | Không retry cùng payload; sửa dữ liệu hoặc mapping |
| HTTP 401/403 | Sửa authentication/authorization; không retry liên tục |
| HTTP 409 do create/version conflict | Đọc lại và xử lý theo semantics nghiệp vụ |
| Lỗi script hoặc pipeline xác định | Sửa script/dữ liệu; không retry mù |
| Cluster unavailable | Retry có giới hạn sau khi dịch vụ hồi phục; giữ operation key |

Một response lỗi cụ thể thường cung cấp thêm thông tin hơn timeout ở tầng transport. Tuy nhiên, với write quan trọng và response 5xx từ proxy/hạ tầng, hãy cân nhắc khả năng request đã được chuyển tiếp và được xử lý một phần; reconciliation vẫn là lựa chọn an toàn.

## 12. Exponential backoff, jitter và retry budget

Retry liên tục ngay sau lỗi có thể làm cluster quá tải hơn. Dùng exponential backoff với jitter:

\[
delay_n = random(0, \min(cap,\ base \times 2^n))
\]

Ví dụ base 100 ms, cap 5 giây:

| Lần retry | Khoảng delay tối đa trước jitter |
|---:|---:|
| 1 | 200 ms |
| 2 | 400 ms |
| 3 | 800 ms |
| 4 | 1.600 ms |
| 5 | 3.200 ms |
| 6 trở đi | Tối đa 5.000 ms |

Jitter giúp nhiều client không cùng retry tại một thời điểm. Chính sách thực tế nên có:

- Số lần retry tối đa.
- Tổng thời gian retry tối đa.
- Backoff tăng dần và cap.
- Jitter ngẫu nhiên.
- Retry budget theo service hoặc queue.
- Circuit breaker khi lỗi kéo dài.
- Giảm concurrency khi nhận nhiều rejection.

Tránh retry ở nhiều tầng cùng lúc. Nếu HTTP client, repository và service đều retry ba lần, một thao tác có thể tạo nhiều request hơn dự kiến. Chọn một tầng điều phối retry chính và truyền deadline còn lại qua các tầng.

## 13. Idempotency key và deduplication ở tầng ứng dụng

Với thao tác nghiệp vụ không thể biểu diễn an toàn bằng ghi đè cùng ID, ứng dụng nên có idempotency key hoặc event ID ổn định.

Ví dụ một payment event:

~~~json
{
  "event_id": "payment-evt-9001",
  "order_id": "order-9001",
  "operation": "capture",
  "amount": 250000,
  "created_at": "2026-11-29T10:30:00Z"
}
~~~

Thiết kế:

1. Tạo event_id một lần trước lần gửi đầu.
2. Lưu operation trong outbox hoặc durable queue.
3. Mọi lần retry dùng lại event_id và payload bất biến.
4. Dùng event_id làm document ID hoặc khóa deduplication phù hợp.
5. Khi nhận duplicate/conflict, đọc lại trạng thái và xác minh event_id.
6. Chỉ đánh dấu outbox/queue hoàn tất sau khi đã xác minh kết quả.

Nếu nghiệp vụ cần cộng dồn nhiều event, lưu event ledger theo ID riêng rồi xây trạng thái tổng hợp bằng consumer idempotent. Không chỉ dùng một script increment trên document tổng hợp nếu client có thể retry sau timeout.

Exactly-once processing không được bảo đảm chỉ bằng retry của HTTP request. Thực tế thường dùng at-least-once delivery kết hợp idempotent consumer, deduplication và durable operation state.

## 14. Read-after-timeout: cách đối chiếu trạng thái

Sau một lần ghi timeout, GET theo ID là cách đơn giản để kiểm tra trạng thái document:

~~~http
GET /orders/_doc/order-100
~~~

So sánh:

- _id có đúng operation đang retry không?
- event_id hoặc idempotency key có khớp không?
- source có chứa trạng thái nghiệp vụ mong muốn không?
- source_version có bằng version sự kiện không?
- Payload hash có khớp nếu ứng dụng lưu hash không?

Không chỉ kiểm tra document có tồn tại. Một ID có thể đã được dùng cho thao tác khác hoặc một writer khác đã cập nhật document sau request đầu.

Nếu document không tồn tại:

- Có thể request chưa được thực hiện.
- Có thể request vẫn đang xử lý hoặc chưa tới primary.
- GET có thể thất bại do cluster đang không ổn định.

Vì vậy hãy dùng retry budget cho reconciliation và ghi lại trạng thái chưa rõ nếu không thể kết luận trong deadline. Không biến một lần GET 404 đơn lẻ thành bằng chứng tuyệt đối rằng không có write nào đang diễn ra.

## 15. Java API Client: xử lý timeout có đối chiếu

Với Java API Client, một lỗi IOException ở tầng transport có thể xảy ra khi client không nhận được response. Khi đó không được mặc định request thất bại. Ví dụ dưới đây minh họa ghi với ID ổn định, sau đó GET để đối chiếu.

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.GetResponse;
import co.elastic.clients.elasticsearch.core.IndexResponse;
import java.io.IOException;

public class OrderWriteService {
    private final ElasticsearchClient client;

    public OrderWriteService(ElasticsearchClient client) {
        this.client = client;
    }

    public void save(OrderDocument order) throws IOException {
        try {
            IndexResponse response = client.index(request -> request
                    .index("orders")
                    .id(order.orderId())
                    .document(order));

            // Inspect response.result() and persist operation completion.
        } catch (IOException transportFailure) {
            // No reliable response was received. The write outcome is unknown.
            GetResponse<OrderDocument> current = client.get(request -> request
                    .index("orders")
                    .id(order.orderId()),
                    OrderDocument.class);

            if (current.found()
                    && current.source() != null
                    && order.eventId().equals(current.source().eventId())) {
                // The intended event is already present; mark it completed.
                return;
            }

            // If absent, retry the same deterministic ID and immutable payload
            // using a bounded retry policy. If another event owns the ID,
            // raise a conflict for business reconciliation.
            throw transportFailure;
        }
    }
}
~~~

Đây là khung xử lý để minh họa nguyên tắc, không phải retry framework hoàn chỉnh. Trong production, cần phân biệt lỗi transport với Elasticsearch error response, xử lý IOException cả ở lần GET reconciliation, dùng backoff/jitter và lưu trạng thái operation bền vững.

Không catch mọi exception rồi retry. Lỗi mapping, validation, authorization hoặc conflict nghiệp vụ cần được phân loại theo response cụ thể.

## 16. Spring Data Elasticsearch

Spring Data Elasticsearch cung cấp repository và ElasticsearchOperations để lưu document. Retry thường được tổ chức ở service/application layer để service kiểm soát:

- Document ID ổn định.
- Event ID/idempotency key.
- Payload bất biến giữa các lần retry.
- Loại exception và trạng thái chưa rõ.
- Đối chiếu document sau timeout.
- Retry budget và logging.

Không đặt retry vô điều kiện quanh mọi lời gọi repository. Nếu repository gọi Index API với ID tự sinh, retry có thể tạo duplicate. Nếu repository chạy update script tăng giá trị, retry có thể áp dụng phép tăng hai lần.

Với thao tác quan trọng, có thể dùng Elasticsearch Java API Client trực tiếp khi cần kiểm soát rõ Index/Create/Update request, sequence number, primary term hoặc response metadata; vẫn có thể dùng Spring Data cho mapping và các thao tác CRUD thông thường.

## 17. Quan sát và ghi log retry

Mỗi operation nên có thông tin để truy vết:

- operation_id hoặc event_id.
- document ID và index/data stream đích.
- attempt number.
- thời điểm gửi và deadline.
- loại lỗi/exception.
- HTTP status nếu có response.
- trạng thái reconciliation.
- kết quả cuối: completed, retrying, conflict hoặc dead-letter.

Không log toàn bộ document nếu có dữ liệu nhạy cảm. Log đủ metadata để xác định cùng một operation qua nhiều lần retry.

Các metric nên theo dõi:

- Tỷ lệ timeout write.
- Tỷ lệ retry thành công.
- Số attempt trung bình và percentile.
- Tỷ lệ 429/rejected execution.
- Số operation ở trạng thái outcome unknown.
- Số duplicate/conflict được reconciliation.
- Độ dài queue và số operation dead-letter.

Nếu retry tăng cùng lúc với CPU, thread pool rejection hoặc indexing pressure, giảm concurrency và kiểm tra sức khỏe cluster thay vì chỉ tăng số lần retry.

## 18. Quy trình kiểm thử tình huống timeout

Tạo test có thể tái hiện các trạng thái:

1. Gửi index request với ID cố định và xác nhận document tồn tại.
2. Giả lập client mất response sau khi server đã xử lý write.
3. Retry cùng request và kiểm tra chỉ có một document ID.
4. Gửi POST với ID tự sinh, giả lập timeout sau xử lý và quan sát nguy cơ duplicate.
5. Thử Create cùng ID: retry nhận conflict rồi GET xác minh event ID.
6. Thử update script increment: chứng minh retry mù có thể áp dụng hai lần.
7. Thử update gán giá trị cố định và so sánh.
8. Thử if_seq_no/if_primary_term với một writer đồng thời.
9. Gửi Bulk request có nhiều item, giả lập mất response và reconcile từng item.
10. Gây 429 trong môi trường kiểm thử tải và quan sát backoff/jitter.
11. Kiểm tra deadline và retry budget không bị vượt quá.
12. Xác minh trạng thái operation được lưu bền vững sau khi ứng dụng restart.

Không dùng môi trường production để cố ý làm mất response hoặc gây overload. Thực hiện fault injection trên cluster thử nghiệm với dữ liệu có thể xóa.

## 19. Những lỗi thường gặp

**Lỗi 1 — Coi timeout là write thất bại.** Request có thể đã được primary xử lý; phải coi kết quả là chưa rõ.

**Lỗi 2 — Retry POST dùng ID tự sinh.** Mỗi lần gửi có thể tạo document mới.

**Lỗi 3 — Dùng timestamp mới ở mỗi lần retry.** Cùng operation có thể ghi source khác nhau; tạo timestamp/event ID trước lần gửi đầu.

**Lỗi 4 — Retry script increment mù.** Một lần ghi đã thành công có thể bị áp dụng lần thứ hai.

**Lỗi 5 — Nghĩ retry_on_conflict xử lý timeout.** Tham số này xử lý xung đột nội bộ của Update API, không phải deduplication.

**Lỗi 6 — Retry mọi HTTP 4xx.** Mapping, validation và authorization cần sửa nguyên nhân, không retry cùng payload.

**Lỗi 7 — Chỉ kiểm tra HTTP status của Bulk API.** Phải đọc errors và kết quả từng item.

**Lỗi 8 — Retry toàn bộ bulk khi đã nhận response một phần.** Chỉ retry item thất bại có thể retry an toàn.

**Lỗi 9 — Coi GET 404 đơn lẻ là kết luận cuối cùng.** Request có thể chưa hoàn tất hoặc cluster vẫn đang không ổn định.

**Lỗi 10 — Retry ở nhiều tầng.** Retry lồng nhau có thể nhân số request và làm quá tải cluster.

**Lỗi 11 — Không giới hạn retry.** Retry vô hạn giữ tài nguyên, tạo backlog và làm lỗi kéo dài.

**Lỗi 12 — Chỉ dùng document ID mà bỏ qua nghiệp vụ.** Cùng ID không bảo đảm các side effect bên ngoài Elasticsearch chỉ xảy ra một lần.

## 20. Bài tập thực hành

### Bài 1 — Index với ID cố định

Index cùng một document hai lần với cùng ID và payload. Đọc lại document.

**Kết quả mong đợi:** trạng thái cuối vẫn nằm ở một document ID.

### Bài 2 — ID tự sinh

Gửi hai POST request cùng nội dung nhưng không chỉ định ID. So sánh số document.

**Kết quả mong đợi:** nhận biết rủi ro duplicate khi retry request dùng ID tự sinh.

### Bài 3 — Create và reconciliation

Create document với ID cố định, sau đó gửi lại. Khi nhận conflict, GET document và kiểm tra event_id.

**Kết quả mong đợi:** phân biệt duplicate cùng event với xung đột ID thật.

### Bài 4 — Update idempotent và non-idempotent

So sánh update gán status với script tăng counter. Gửi lặp mỗi request.

**Kết quả mong đợi:** thấy phép gán cố định có thể retry an toàn hơn phép tăng.

### Bài 5 — Optimistic concurrency

GET document, lấy _seq_no/_primary_term, cập nhật với hai giá trị đó. Thay đổi document ở writer khác rồi thử lại.

**Kết quả mong đợi:** nhận conflict và biết cần đọc lại/hợp nhất.

### Bài 6 — Bulk item failures

Gửi bulk gồm nhiều item hợp lệ và một item sai mapping. Đọc errors và từng item response.

**Kết quả mong đợi:** chỉ xử lý lại item thất bại phù hợp.

### Bài 7 — Backoff và jitter

Mô phỏng lỗi 429 ở môi trường test. Ghi lại thời gian retry và giới hạn số lần thử.

**Kết quả mong đợi:** retry có khoảng nghỉ, không tạo vòng lặp request dồn dập.

### Bài 8 — Java reconciliation

Viết service lưu order với ID và event ID ổn định. Giả lập IOException sau write, sau đó GET để đối chiếu.

**Kết quả mong đợi:** service không đánh dấu thất bại hoặc gửi lại mù khi outcome chưa rõ.

## 21. Câu hỏi tự kiểm tra

1. Vì sao client timeout không chứng minh Elasticsearch chưa ghi document?
2. Ambiguous outcome là gì?
3. Client timeout khác tham số timeout của Index API thế nào?
4. wait_for_active_shards có vai trò gì?
5. refresh=wait_for giải quyết vấn đề nào?
6. Idempotent operation là gì?
7. Vì sao POST với ID tự sinh nguy hiểm khi retry?
8. Index cùng ID và cùng payload có semantics gì?
9. Create retry có thể trả 409 trong trường hợp nào?
10. Sau Create timeout nên xác minh field nào?
11. Vì sao script increment không an toàn khi retry mù?
12. retry_on_conflict xử lý loại conflict nào?
13. if_seq_no và if_primary_term giúp bảo vệ điều gì?
14. External versioning giúp xử lý event theo thứ tự ra sao?
15. Vì sao external_gte cần payload ổn định theo version?
16. Bulk response cần kiểm tra những field nào?
17. Khi bulk timeout và không có response, trạng thái item là gì?
18. Exponential backoff và jitter có tác dụng gì?
19. Retry budget giúp tránh vấn đề nào?
20. Vì sao exactly-once không thể chỉ dựa vào HTTP retry?

## 22. Ghi nhớ

Timeout ở client chỉ nói rằng client không nhận được response đúng hạn; thao tác ghi có thể đã thành công. Hãy coi write timeout là **outcome chưa rõ**, dùng ID/event ID ổn định, payload bất biến và reconciliation trước khi quyết định retry. Index với ID cố định thường phù hợp cho trạng thái document; Create cần xử lý conflict bằng cách đối chiếu; update script tăng giá trị không được retry mù.

retry_on_conflict xử lý xung đột nội bộ của Update API, còn if_seq_no/if_primary_term bảo vệ optimistic concurrency. Với Bulk API, đọc trạng thái từng item nếu có response; nếu mất toàn response, reconcile từng operation. Dùng exponential backoff, jitter, retry budget và durable operation state. Thiết kế idempotency ở tầng nghiệp vụ để retry không tạo duplicate hoặc áp dụng side effect nhiều lần.
