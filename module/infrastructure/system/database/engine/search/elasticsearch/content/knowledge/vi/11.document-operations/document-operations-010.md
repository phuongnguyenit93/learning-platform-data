# Xử lý xung đột, timeout và yêu cầu được gửi lại

**Chương:** Thao tác document  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Phạm vi bài học:** Xử lý an toàn các lệnh lập chỉ mục, cập nhật và xóa document qua REST API Elasticsearch khi nhiều tác nhân ghi đồng thời, mạng bị gián đoạn, client hết thời gian chờ hoặc yêu cầu được thử lại. Kết nối các khái niệm optimistic concurrency control, `_seq_no`/`_primary_term`, `retry_on_conflict`, idempotency, Bulk API, near real-time search và tích hợp Java/Spring Data Elasticsearch.

## 1. Vì sao thành công, xung đột và timeout không thể xử lý giống nhau?

Giả sử dịch vụ đồng bộ sản phẩm gửi yêu cầu giảm tồn kho:

~~~text
Sản phẩm SKU-42: stock = 10
Ứng dụng gửi thao tác: giảm stock đi 1
Elasticsearch xử lý thành công nhưng mạng đứt trước khi ứng dụng nhận response
Ứng dụng không biết thao tác đã được thực hiện và gửi lại
Nếu gửi lại phép trừ: stock có thể trở thành 8 thay vì 9
~~~

Trong tình huống khác, hai dịch vụ cùng đọc phiên bản document cũ rồi đồng thời ghi những giá trị mới. Nếu cả hai ghi không có điều kiện, thao tác đến sau có thể ghi đè dữ liệu của thao tác trước.

Hai vấn đề cần giải quyết:

1. **Xung đột ghi đồng thời:** Có người đã thay đổi document kể từ khi ứng dụng đọc nó. Cần nhận diện điều kiện ghi không còn đúng, lấy trạng thái mới và quyết định cách xử lý.
2. **Trạng thái kết quả chưa xác định:** Request có thể đã đến server và được áp dụng nhưng response bị mất. Cần biết gửi lại có an toàn không, và làm thế nào đối soát kết quả.

Một **HTTP 409** cho biết một điều kiện xung đột không được thỏa mãn; không có nghĩa Elasticsearch chậm hoặc cần đợi ngẫu nhiên rồi gửi lại cùng payload. Một **client timeout** lại không chứng minh thao tác thất bại; không nên xem nó tương đương với lỗi `409`.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt `index`, `create`, `update`, `delete` và các thao tác Bulk về nguy cơ ghi đè/lặp lại.
- Dùng `if_seq_no` và `if_primary_term` để bảo vệ ghi có điều kiện.
- Giải thích đúng `retry_on_conflict` của Update API và những điều nó **không** đảm bảo.
- Phân loại connect timeout, response timeout, giới hạn `timeout` phía Elasticsearch và yêu cầu đã được xử lý nhưng mất response.
- Thiết kế request idempotent, dùng `_id` ổn định, mã thao tác và phiên bản nguồn khi phù hợp.
- Đọc lỗi từng item của Bulk API, chỉ retry phần cần thiết và tránh tạo document trùng.
- Xây lớp Java/Spring Data Elasticsearch có deadline, backoff, observability và kiểm thử các tình huống lỗi.

## 2. Vòng đời một thao tác ghi document

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Java / Spring API
    participant H as HTTP client / gateway
    participant P as Elasticsearch primary shard
    participant R as Replica shard
    C->>H: PUT /catalog/_doc/SKU-42
    H->>P: Chuyển request
    P->>P: Kiểm tra điều kiện ghi và áp dụng thao tác
    P->>R: Replicate thao tác
    R-->>P: Phản hồi theo cơ chế replication
    P-->>H: Kết quả ghi + metadata
    H-->>C: HTTP response hoặc bị mất/timeout
~~~

Sơ đồ khái niệm, không diễn tả mọi bước nội bộ của Elasticsearch. Phản hồi có thể bị mất **sau khi** primary đã áp dụng ghi; một số lỗi replica còn được phản ánh qua metadata của thao tác ghi. Vì vậy cần phân biệt rõ:

- **Request chưa thiết lập được kết nối:** thường chưa gửi qua kết nối đó, nhưng phải kiểm tra client có retry ngầm hoặc đường mạng khác không.
- **Request đã được gửi nhưng chưa nhận response:** kết quả **chưa biết**.
- **Nhận HTTP 2xx kèm phản hồi hợp lệ:** Elasticsearch đã chấp nhận thao tác theo hợp đồng API; vẫn cần xem các trường kết quả và tình trạng shard.
- **Nhận HTTP lỗi có payload:** kiểm tra mã, loại lỗi và thao tác; không phải lỗi nào cũng có thể retry.

### Đừng đồng nhất ghi và tìm kiếm

Elasticsearch là hệ thống tìm kiếm near real-time. Ghi document thành công **không bảo đảm** một `_search` ngay sau đó đã thấy thay đổi: search cần refresh phù hợp. Ngược lại, `GET /{index}/_doc/{id}` thường hỗ trợ realtime GET mặc định và hữu ích khi kiểm tra trạng thái một document.

`refresh=wait_for` chờ thay đổi có thể nhìn thấy đối với search; nó **không** biến một yêu cầu ghi thành thao tác exactly-once và cũng không phải cơ chế backup hay giao dịch với cơ sở dữ liệu bên ngoài.

## 3. Những thao tác document có tính chất retry khác nhau

| API/thao tác | Ý nghĩa | Gửi lại cùng request khi response bị mất | Rủi ro |
|---|---|---|---|
| `PUT /index/_doc/{id}` | Index/thay thế nội dung document theo `_id` | Có thể hội tụ về cùng nội dung nếu không có writer khác, payload không thay đổi | Retry muộn có thể ghi đè một phiên bản mới hơn |
| `PUT /index/_create/{id}` | Chỉ tạo khi `_id` chưa tồn tại | Retry có thể trả `409` nếu lần đầu đã tạo | `409` cũng có thể do bản ghi khác đã tồn tại; cần đối chiếu |
| `POST /index/_doc` | Tạo document với ID tự sinh | **Không nên retry mù quáng** nếu không có ID/khóa dedup | Dễ tạo nhiều document giống nhau |
| `POST /index/_update/{id}` với `doc` | Áp dụng cập nhật một phần | Có thể cùng trạng thái cuối trong một số trường hợp | Có thể ghi đè thay đổi đồng thời; thao tác không mặc nhiên idempotent |
| `POST /index/_update/{id}` với script tăng/giảm | Read-modify-write ở server | **Không an toàn khi gửi lại nguyên request sau timeout** | Tăng/giảm hai lần nếu lần đầu đã áp dụng |
| `DELETE /index/_doc/{id}` | Xóa document theo ID | Lặp lại thường hội tụ về trạng thái không tồn tại | Nếu có writer tạo lại giữa hai lần, retry có thể xóa dữ liệu mới |
| Bulk `index`, `create`, `update`, `delete` | Nhiều thao tác trong một HTTP request | Phải xét **từng item** và độ an toàn từng loại thao tác | Phản hồi có thể thành công một phần; mất toàn bộ response tạo trạng thái không chắc chắn |

**Idempotent** nghĩa là áp dụng cùng thao tác nhiều lần cho ra trạng thái đích tương đương một lần, trong điều kiện giả định cụ thể. Nó **không** đồng nghĩa với việc Elasticsearch bảo đảm xử lý request đúng một lần, không ghi log trùng hay không có thay đổi trung gian.

## 4. Xung đột phiên bản và optimistic concurrency control

Một document có thể được nhiều tác nhân cập nhật: dịch vụ đồng bộ dữ liệu, người quản trị, tác vụ nền, webhook từ hệ thống khác. Nếu hai người đọc cùng một giá trị rồi ghi lại, hệ thống có thể xuất hiện **lost update**.

Ví dụ:

~~~text
T0: Product SKU-42 có price_cents=100000 và stock=10
T1: Worker A đọc SKU-42
T2: Worker B đọc SKU-42
T3: Worker A ghi price_cents=90000
T4: Worker B gửi nguyên document cũ, chỉ sửa stock=9
Kết quả nếu không bảo vệ: price_cents có thể trở lại 100000
~~~

Elasticsearch cung cấp **optimistic concurrency control (OCC)** bằng hai metadata:

- `_seq_no` (**sequence number**): thứ tự thao tác được primary shard gán trong cơ chế quản lý ghi.
- `_primary_term`: thế hệ primary shard, thay đổi khi có chuyển đổi primary liên quan.

Kết hợp `if_seq_no` và `if_primary_term` giúp yêu cầu ghi được thực hiện **chỉ khi document vẫn ở phiên bản mà client đã quan sát**. Nếu document đã đổi, Elasticsearch trả **version conflict**, thường là HTTP `409 Conflict`.

### 4.1. Đọc metadata trước khi ghi

~~~http
GET /catalog-operations-lab/_doc/SKU-42
~~~

Response minh họa rút gọn:

~~~json
{
  "_index": "catalog-operations-lab",
  "_id": "SKU-42",
  "_version": 1,
  "_seq_no": 7,
  "_primary_term": 1,
  "found": true,
  "_source": {
    "sku": "SKU-42",
    "price_cents": 100000,
    "stock": 10
  }
}
~~~

**Số 7 và 1 chỉ là dữ liệu minh họa.** Khi thực hành, phải lấy `_seq_no` và `_primary_term` thực tế từ response; không copy các giá trị này sang một cluster khác.

### 4.2. Ghi có điều kiện

~~~http
PUT /catalog-operations-lab/_doc/SKU-42?if_seq_no=7&if_primary_term=1
{
  "sku": "SKU-42",
  "price_cents": 90000,
  "stock": 10
}
~~~

Nếu phiên bản hiện tại vẫn khớp điều kiện, thao tác được chấp nhận. Nếu writer khác đã thay đổi document, Elasticsearch trả conflict; client phải **đọc lại phiên bản mới và quyết định nghiệp vụ** chứ không đơn giản thay `if_seq_no` bằng một số tùy ý.

### 4.3. `_version` khác gì `_seq_no`/`_primary_term`?

`_version` phản ánh version của document và có vai trò ở một số cơ chế cập nhật, nhưng với API ghi đồng thời hiện đại, cặp `_seq_no` + `_primary_term` là cơ chế OCC được hướng dẫn cho các thao tác có điều kiện.

Đối với luồng dữ liệu nguồn có số phiên bản tăng đơn điệu, Elasticsearch còn có **external versioning** trong một số Index API. Chỉ dùng khi hiểu rõ thứ tự sự kiện, chính sách phiên bản và điều kiện API. Không đồng nhất external version của MySQL/kafka với sequence number nội bộ của Elasticsearch.

### 4.4. Khi conflict xảy ra, xử lý thế nào?

| Nghiệp vụ | Hành động phù hợp |
|---|---|
| Người quản trị sửa thông tin sản phẩm | Đọc lại, hiển thị xung đột hoặc hợp nhất trường có kiểm soát |
| Đồng bộ snapshot đầy đủ từ nguồn dữ liệu | So phiên bản nguồn; bỏ sự kiện cũ hoặc nạp lại trạng thái mới nhất |
| Cập nhật một phần không ghi đè các trường khác | Cân nhắc Update API, OCC và quy tắc merge rõ ràng |
| Tăng bộ đếm không yêu cầu exactly-once | Có thể dùng script/atomic update kết hợp quy tắc retry phù hợp |
| Trừ tồn kho, thanh toán, hạn mức | Dùng nguồn dữ liệu giao dịch có bảo đảm phù hợp; không dựa chỉ vào retry Elasticsearch |

Conflict có thể là tín hiệu hệ thống đang **bảo vệ dữ liệu** chứ không phải sự cố hạ tầng. Một luồng có tỷ lệ 409 tăng cao cho thấy nhiều writer tranh chấp, nhưng không nên che nó bằng retry vô hạn.

## 5. `retry_on_conflict` của Update API: hữu ích nhưng có giới hạn

Update API thường đọc trạng thái hiện hành, áp dụng thay đổi và ghi lại document. Nếu có xung đột trong khoảng thời gian đó, Elasticsearch có thể retry thao tác **trong server** theo tham số `retry_on_conflict`.

~~~http
POST /catalog-operations-lab/_update/SKU-42?retry_on_conflict=3
{
  "script": {
    "source": "ctx._source.views += params.increment",
    "lang": "painless",
    "params": {
      "increment": 1
    }
  }
}
~~~

Truy vấn trên giả định `views` là trường số đã tồn tại. `retry_on_conflict=3` cho phép Elasticsearch thử lại cập nhật khi gặp conflict do ghi đồng thời, trong giới hạn chỉ định. Nó **không** có nghĩa:

- Client có quyền gửi lại request này vô hạn sau timeout.
- Elasticsearch khử trùng lặp hai HTTP request có cùng nội dung.
- Mỗi increment chỉ được tính đúng một lần nếu response đầu tiên bị mất.
- Lỗi mạng, thiếu quyền, mapping sai hoặc cluster quá tải đều được giải quyết.

**Ranh giới rất quan trọng:**

- *Retry nội bộ vì xung đột:* một request Update API đang được xử lý có thể phải đọc phiên bản mới rồi chạy lại phép cập nhật để tránh ghi trên dữ liệu cũ.
- *Retry từ client do không nhận response:* đó là **một request mới**. Nếu request trước đã áp dụng, script cộng 1 có thể được thực thi **lần thứ hai**.

Nếu nghiệp vụ cần exactly-once cho một sự kiện, phải có **cơ chế nhận diện và ghi nhận sự kiện đã xử lý** theo một hợp đồng bền vững; không chỉ thêm `retry_on_conflict`.

### 5.1. Cập nhật từng phần và nguy cơ lost update

~~~http
POST /catalog-operations-lab/_update/SKU-42
{
  "doc": {
    "price_cents": 90000
  }
}
~~~

Một partial update chỉ thay những field chỉ định (theo ngữ nghĩa merge của Update API), phù hợp hơn gửi lại toàn bộ document khi chỉ đổi giá. Tuy nhiên hai tác nhân cập nhật **cùng field** vẫn cần chính sách xung đột, kiểm tra thời điểm và phiên bản.

Trường hợp dùng `doc_as_upsert` hay `upsert` khi document không tồn tại cần được thiết kế riêng: nó có thể biến sự cố thiếu document thành hành vi tạo document, không phải cách chữa conflict chung.

### 5.2. Bảng phân biệt hai tầng retry

| Loại retry | Ai thực hiện? | Khi nào phù hợp? | Không giải quyết |
|---|---|---|---|
| `retry_on_conflict` | Elasticsearch trong một Update API | Tranh chấp ghi vào cùng document và phép cập nhật có thể chạy lại trên bản mới | Request HTTP được gửi trùng sau timeout |
| Retry HTTP của Java client | Ứng dụng/transport | Lỗi tạm thời, thao tác an toàn để lặp, còn deadline | Exactly-once cho script có side effect |
| Retry item trong Bulk | Ứng dụng sau khi đọc item response | Một số item lỗi tạm thời và có thể thử lại | Item chưa rõ trạng thái do cả response Bulk bị mất |
| Retry từ gateway/message broker | Hạ tầng ngoài ứng dụng | Theo contract của hệ thống | Có thể nhân số lần gọi nếu không phối hợp |

## 6. Timeout phía client và timeout phía Elasticsearch

Có nhiều đồng hồ hoạt động trên đường ghi:

~~~mermaid
flowchart LR
    A["Business deadline"] --> B["Gateway timeout"]
    B --> C["HTTP client: connect/response timeout"]
    C --> D["Elasticsearch write API: ?timeout=..."]
    D --> E["Shard availability / cluster coordination"]
~~~

Các đồng hồ này không tương đương:

| Cơ chế | Đang giới hạn điều gì? | Sau khi hết hạn |
|---|---|---|
| Connect timeout của client | Thời gian thiết lập kết nối tới endpoint | Client báo lỗi kết nối |
| Read/response timeout của client | Thời gian chờ dữ liệu phản hồi theo ngữ nghĩa thư viện | Client không nhận response; trạng thái ghi có thể chưa biết |
| Total deadline ở ứng dụng | Tổng thời gian người dùng/nghiệp vụ có thể chờ | Ngừng tiếp tục/không retry khi hết ngân sách |
| Gateway/load-balancer timeout | Thời gian trung gian chờ upstream | Có thể trả HTTP 504 hoặc đóng kết nối |
| `timeout` của Index/Update/Delete API | Thời gian chờ những điều kiện cụ thể ở phía server, ví dụ shard active hoặc cluster metadata theo API | Có thể trả lỗi; **không phải** hạn tổng xử lý từng byte của request |
| `wait_for_active_shards` | Số bản sao shard cần active trước khi bắt đầu thao tác ghi | Chờ theo `timeout` hoặc báo lỗi nếu điều kiện không đạt |
| `refresh=wait_for` | Chờ refresh làm thay đổi searchable | Có thể khiến request chờ lâu hơn; không thay thế transaction/dedup |

Với Search API, `timeout` còn có ngữ nghĩa liên quan đến thực thi search và có thể ảnh hưởng kết quả một phần. **Không lấy ngữ nghĩa timeout của `_search` áp dụng cho `PUT /_doc` hoặc Bulk API.**

### 6.1. Ví dụ dùng curl

~~~bash
curl --silent --show-error \
  --connect-timeout 2 \
  --max-time 5 \
  -X PUT \
  -H 'Authorization: ApiKey <API_KEY>' \
  -H 'Content-Type: application/json' \
  'https://es.example.internal:9200/catalog-operations-lab/_doc/SKU-42?timeout=3s&wait_for_active_shards=1' \
  --data '{"sku":"SKU-42","price_cents":100000,"stock":10,"views":0}'
~~~

Trong ví dụ:

- `--connect-timeout 2` và `--max-time 5` thuộc **curl**, không thuộc Elasticsearch.
- `timeout=3s` là **tham số phía Elasticsearch của thao tác ghi**, không phải tổng hard deadline của toàn bộ HTTP request.
- `wait_for_active_shards=1` yêu cầu primary shard active trước khi xử lý; không có nghĩa toàn bộ replica đã hoàn tất thành công hoặc dữ liệu đã được backup.
- Nếu curl kết thúc vì timeout, **không kết luận** document chắc chắn chưa được tạo/ghi đè.

`<API_KEY>` và domain là placeholder. Dùng xác thực/TLS phù hợp, không ghi API key thật vào lịch sử shell hoặc log.

### 6.2. Thao tác ghi trả thành công nhưng một replica thất bại

Index API có thể trả metadata `_shards` mô tả số shard copy thành công/thất bại. Khi nhận response, kiểm tra `result`, `_seq_no`, `_primary_term` (khi có) và `_shards` để đánh giá tình trạng theo API.

Một primary ghi thành công và một replica có sự cố **không tự đồng nghĩa** với document chưa ghi vào primary. Việc khôi phục replica và mức độ đảm bảo durability/sẵn sàng phải được theo dõi riêng với trạng thái lệnh ghi.

## 7. Trạng thái chưa xác định khi response bị mất

Đây là tình huống nguy hiểm nhất đối với client có retry tự động:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant E as Elasticsearch
    C->>E: POST _update/SKU-42 (views += 1)
    E->>E: Đã cập nhật views thành 11
    E--xC: Response bị mất trên mạng
    Note over C,E: Client timeout, không biết đã ghi hay chưa
    C->>E: Retry cùng script (views += 1)
    E->>E: views thành 12
    E-->>C: HTTP 200
    Note over C,E: Hai lần tác động từ một ý định của người dùng
~~~

Ứng dụng phải coi kết quả là **UNKNOWN**, không mặc định `FAILED`. Dưới đây là ba cách thiết kế khác nhau:

### 7.1. Ghi lại trạng thái đầy đủ với `_id` ổn định

Khi bản ghi của Elasticsearch là projection của một nguồn dữ liệu đáng tin cậy, mỗi lần đồng bộ nên gửi **snapshot trạng thái hiện hành** với `_id` ổn định:

~~~http
PUT /catalog-operations-lab/_doc/SKU-42
{
  "sku": "SKU-42",
  "price_cents": 90000,
  "stock": 10,
  "views": 11
}
~~~

Nếu không có writer khác và nội dung không đổi, gửi lại thường đưa document về cùng trạng thái mong muốn. Nhưng nếu một thao tác mới đã cập nhật `views=12` trong khoảng giữa, retry payload cũ có thể **ghi lùi dữ liệu**. Do đó snapshot idempotency cần kết hợp **thứ tự/phiên bản dữ liệu nguồn** hoặc cơ chế OCC thích hợp.

### 7.2. Dùng `op_type=create` hoặc `_create` cho sự kiện bất biến

Khi mỗi sự kiện có ID duy nhất và không được ghi đè, dùng `_create`:

~~~http
PUT /catalog-operations-lab/_create/event-2026-001
{
  "sku": "SKU-42",
  "event_type": "PRICE_CHANGED",
  "price_cents": 90000
}
~~~

Nếu response đầu tiên bị mất, retry cùng ID có thể trả HTTP 409 do document đã tồn tại. **Đây có thể là tín hiệu sự kiện đã được ghi**, nhưng phải xác nhận document hiện có thực sự thuộc cùng event (hoặc so hash/payload/operation ID), không coi mọi 409 là thành công.

Document event bất biến có thể dùng cho audit hoặc dedup ở một mức nào đó, nhưng việc tạo event trong Elasticsearch không tự tạo giao dịch nguyên tử với MySQL, broker hay hệ thống bên ngoài.

### 7.3. Truy vấn đối soát sau timeout

~~~http
GET /catalog-operations-lab/_doc/SKU-42
~~~

Realtime GET thường có thể quan sát trạng thái mới sớm hơn search. Tuy nhiên kiểm tra field `stock=9` không chứng minh tuyệt đối **chính request timeout** đã ghi giá trị đó: một request đồng thời khác cũng có thể tạo cùng giá trị. Với yêu cầu mạnh, cần bổ sung **operation ID**, source version hoặc audit record bền vững.

Một bản thiết kế phù hợp cho đồng bộ:

~~~json
{
  "sku": "SKU-42",
  "price_cents": 90000,
  "stock": 10,
  "source_revision": 184,
  "last_sync_event_id": "product-42-rev-184"
}
~~~

Các field `source_revision` và `last_sync_event_id` do **ứng dụng định nghĩa**, không phải metadata tự động của Elasticsearch. Chúng cho phép phân tích khi request bị gửi lại, nhưng vẫn cần ràng buộc ghi và luật thứ tự để không cho bản ghi cũ ghi đè bản mới.

## 8. Thiết kế retry theo loại lỗi, không theo cảm tính

| Tín hiệu | Ý nghĩa điển hình | Hành vi khuyến nghị |
|---|---|---|
| HTTP 2xx hợp lệ | Thao tác được chấp nhận theo response | Kiểm tra `result`, metadata và `_shards` khi cần |
| HTTP 400 | Request, mapping hoặc kiểu dữ liệu không hợp lệ | Sửa request/dữ liệu; không retry cùng payload vô hạn |
| HTTP 401/403 | Chưa xác thực hoặc không có quyền | Khắc phục xác thực/phân quyền; không tăng số lần gửi |
| HTTP 404 | Ví dụ Update/Delete nhắm document không tồn tại | Phân biệt hành vi nghiệp vụ: thiếu, đã xóa, sai index/ID |
| HTTP 409 | Conflict của `_create` hoặc OCC/version | Đối soát ID/version; đọc lại dữ liệu, merge/resolve nếu cần |
| HTTP 429 | Bị giới hạn tài nguyên/từ chối do quá tải tùy endpoint | Retry có giới hạn, backoff/jitter, giảm concurrency; chỉ nếu thao tác an toàn |
| HTTP 5xx | Lỗi server/gateway tạm thời **hoặc** lỗi khác | Xem loại lỗi và trạng thái; không mặc nhiên retry mọi 5xx |
| HTTP 502/503/504 tại gateway | Upstream lỗi hoặc hết thời gian chờ | Có thể đã đến Elasticsearch; xác minh idempotency trước retry |
| Connect/response timeout | Client không nhận kịp phản hồi | Phân biệt mức chắc chắn request đã gửi; coi tình huống không rõ là UNKNOWN |
| Bulk HTTP 200 nhưng `errors=true` | Một số item trong Bulk thất bại | Xem `items`, phân loại từng item, retry có chọn lọc |

**Quy trình ba câu hỏi trước mỗi retry:**

1. **Có an toàn nếu thao tác đã chạy rồi không?** Đặc biệt quan trọng với increment, decrement, script có tác dụng phụ hoặc ghi auto-generated ID.
2. **Lỗi có khả năng tự phục hồi không?** Mapping sai, thiếu quyền và conflict nghiệp vụ không tự hết khi chờ thêm.
3. **Có còn deadline và ngân sách retry không?** Nếu không, dừng và trả trạng thái rõ ràng, đồng thời ghi nhận phục vụ đối soát.

### 8.1. Backoff, jitter và giới hạn số lần

Một chính sách minh họa cho request **đã được chứng minh có thể gửi lại an toàn**:

- Tối đa 2–3 lần thử bao gồm lần đầu, tùy deadline và mức ưu tiên.
- Backoff tăng dần với jitter nhằm tránh hàng loạt client gửi lại cùng thời điểm.
- Giới hạn số request đồng thời, connection pool và số item Bulk đang bay.
- Không retry ở **cả gateway, HTTP client, service và message broker** mà không tính tổng số lần thực tế.
- Nếu server có chỉ dẫn chờ phù hợp, áp dụng trong giới hạn chính sách ứng dụng.

Ví dụ 3 tầng mỗi tầng retry 3 lần có thể tạo nhiều lần gọi thực tế hơn rất nhiều so với dự kiến. Cần có **retry budget ở điểm điều phối**.

### 8.2. Pseudocode cho ứng dụng Java

~~~java
// PSEUDOCODE: không phải code hoàn chỉnh hay API của một version client cụ thể.
WriteOutcome writeWithBoundedRetry(WriteCommand command, Deadline deadline) {
    int maxAttempts = 3;
    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        if (deadline.expired()) {
            return WriteOutcome.deadlineExceeded();
        }

        try {
            WriteResponse response = client.send(command, deadline.remaining());
            if (response.isSuccess()) {
                return WriteOutcome.applied(response.metadata());
            }

            if (response.status() == 409) {
                return WriteOutcome.conflict(response.error());
            }

            if (!response.isTransientFailure() || !command.isSafeToReplay()) {
                return WriteOutcome.failed(response.error());
            }
        } catch (ResponseTimeoutOrConnectionLost ex) {
            // Có thể server đã áp dụng thao tác rồi.
            if (!command.isSafeToReplay()) {
                return WriteOutcome.unknown(ex);
            }
        }

        if (attempt < maxAttempts) {
            backoffWithJitterWithinDeadline(attempt, deadline);
        }
    }
    return WriteOutcome.retryBudgetExhausted();
}
~~~

`Deadline`, `WriteCommand`, `isSafeToReplay` và `WriteOutcome` là **kiểu minh họa do ứng dụng tự thiết kế**. Không copy nguyên ví dụ để biên dịch. Trong mã thật cần xử lý lỗi đã phân tích theo transport, mã HTTP, API, JSON response và cơ chế cancel của thư viện.

Điểm kiến trúc: **an toàn để retry là thuộc tính của thao tác và hợp đồng dữ liệu**, không phải một cờ mặc định của HTTP client.

## 9. Bulk API: kiểm tra từng item, không chỉ HTTP status

Bulk được dùng để lập chỉ mục số lượng lớn, thường qua Java client, pipeline ingest hoặc quy trình reindex. Một Bulk request **không phải giao dịch all-or-nothing** trên nhiều document.

Ví dụ:

~~~http
POST /_bulk
{"index":{"_index":"catalog-operations-lab","_id":"SKU-42"}}
{"sku":"SKU-42","price_cents":90000,"stock":10,"views":11}
{"create":{"_index":"catalog-operations-lab","_id":"SKU-99"}}
{"sku":"SKU-99","price_cents":220000,"stock":3,"views":0}
{"update":{"_index":"catalog-operations-lab","_id":"SKU-42","retry_on_conflict":2}}
{"doc":{"price_cents":89000}}
{"delete":{"_index":"catalog-operations-lab","_id":"SKU-old"}}
~~~

Payload Bulk là **NDJSON**; mỗi action cần dòng metadata và, trừ `delete`, dòng source/update tương ứng. Payload thực gửi phải kết thúc bằng newline và dùng Content-Type `application/x-ndjson` ở REST client thích hợp. Mỗi item có thể thành công hoặc thất bại độc lập.

Response minh họa rút gọn:

~~~json
{
  "took": 18,
  "errors": true,
  "items": [
    {
      "index": {
        "_index": "catalog-operations-lab",
        "_id": "SKU-42",
        "status": 200,
        "result": "updated"
      }
    },
    {
      "create": {
        "_index": "catalog-operations-lab",
        "_id": "SKU-99",
        "status": 409,
        "error": {
          "type": "version_conflict_engine_exception",
          "reason": "Document đã tồn tại; nội dung chỉ để minh họa"
        }
      }
    },
    {
      "update": {
        "_index": "catalog-operations-lab",
        "_id": "SKU-42",
        "status": 200,
        "result": "updated"
      }
    },
    {
      "delete": {
        "_index": "catalog-operations-lab",
        "_id": "SKU-old",
        "status": 404,
        "result": "not_found"
      }
    }
  ]
}
~~~

**Đây là JSON giả lập để học cách đọc từng item**, không phải kết quả bảo đảm của payload trên. Trạng thái `404` của Delete có thể được diễn giải là đã đạt trạng thái đích “không còn document” trong một số workflow, nhưng vẫn phải xét khả năng có writer khác tái tạo document.

### 9.1. Quy tắc retry Bulk

1. **Có response Bulk hợp lệ:** đọc `errors` rồi duyệt `items`, kết hợp thứ tự action/payload gốc để biết item nào lỗi.
2. **Lỗi 429/503 tạm thời tại item:** chỉ retry item có thể lặp an toàn, dùng backoff và giới hạn concurrency.
3. **Lỗi 400 do mapping:** cách sửa là thay dữ liệu/mapping, không gửi lại cùng item vô hạn.
4. **Lỗi 409 trên `create`:** đối soát xem document đã tồn tại do lần gửi trước hay một ID không hợp lệ/đụng ID.
5. **Script update không idempotent:** không tự động đưa vào retry queue chỉ vì lỗi tạm thời nếu chưa có cơ chế dedup hoặc xác định trạng thái.
6. **Mất toàn bộ Bulk response:** không biết item nào đã thành công; cần đối soát bằng ID/version/operation metadata hoặc dựng lại snapshot trạng thái nguồn.

### 9.2. Không trộn ngữ nghĩa retry vào một batch tùy ý

Một batch có thể chứa lệnh `index` snapshot tương đối an toàn, `create` immutable event, `update` increment và `delete`. Khi response mất, **mỗi nhóm cần chiến lược đối soát khác nhau**. Trong hệ thống quan trọng, nên tách batch theo loại thao tác và khả năng retry, hoặc ghi metadata nghiệp vụ đủ để phân biệt.

### 9.3. `retry_on_conflict` trong Bulk update

Trong Bulk, tham số `retry_on_conflict` được đặt trên **dòng action metadata** của `update`, ví dụ:

~~~http
POST /_bulk
{"update":{"_index":"catalog-operations-lab","_id":"SKU-42","retry_on_conflict":3}}
{"doc":{"stock":9}}
~~~

Nó giải quyết conflict khi xử lý Update API item; nó không tự đảm bảo toàn bộ Bulk request idempotent sau timeout.

## 10. Retry ở các thao tác quy mô lớn: `_update_by_query` và `_delete_by_query`

Hai API này duyệt nhiều document rồi áp dụng cập nhật/xóa theo kết quả truy vấn. Trong thời gian xử lý, document có thể bị writer khác cập nhật, tạo version conflict.

Ví dụ chỉ thực hiện trên môi trường thử:

~~~http
POST /catalog-operations-lab/_update_by_query?conflicts=proceed
{
  "query": {
    "term": {
      "status": "legacy"
    }
  },
  "script": {
    "source": "ctx._source.status = 'archived'",
    "lang": "painless"
  }
}
~~~

`conflicts=proceed` có nghĩa là **bỏ qua document gặp version conflict và tiếp tục những document khác**, không phải tự retry cho đến khi tất cả document thành công. Cần kiểm tra `version_conflicts`, `failures`, `updated`, `noops`, `total` và các thống kê thích hợp của response.

Với `_delete_by_query`, nguyên tắc tương tự: nếu dùng `conflicts=proceed`, một số document có thể không bị xóa do version conflict. Không coi một HTTP 200 là bằng chứng mọi document dự định xóa đã được xử lý.

Nếu client hết thời gian chờ trong tác vụ chạy lâu, cần kiểm tra cơ chế async task, task ID và trạng thái công việc theo API tương ứng. Tránh bấm chạy lại toàn bộ job khi chưa biết tiến trình trước đã làm đến đâu. Với tác vụ bất đồng bộ, quản lý thời gian sống của task result và quyền truy cập task API theo chính sách.

## 11. Lab: tạo xung đột và kiểm tra hành vi retry an toàn

**Môi trường:** Elasticsearch phát triển/staging có quyền tạo và xóa một index thử nghiệm; dùng Kibana Dev Tools hoặc REST client. Không dùng hệ thống production để ép conflict, timeout hoặc làm mất kết nối.

### Bước 1 — Tạo index kiểm thử

~~~http
PUT /catalog-operations-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "sku": { "type": "keyword" },
      "price_cents": { "type": "long" },
      "stock": { "type": "integer" },
      "views": { "type": "long" },
      "status": { "type": "keyword" },
      "source_revision": { "type": "long" },
      "last_sync_event_id": { "type": "keyword" }
    }
  }
}

PUT /catalog-operations-lab/_doc/SKU-42?refresh=wait_for
{
  "sku": "SKU-42",
  "price_cents": 100000,
  "stock": 10,
  "views": 0,
  "status": "active",
  "source_revision": 1,
  "last_sync_event_id": "init-1"
}
~~~

Tham số một primary/không replica là cấu hình lab đơn node, không phải mặc định nên dùng trong production.

### Bước 2 — Đọc cặp `_seq_no`/`_primary_term`

~~~http
GET /catalog-operations-lab/_doc/SKU-42
~~~

Ghi lại giá trị **thật** của `_seq_no` và `_primary_term` từ response, gọi là `S` và `T`. Đây là phiên bản tham chiếu của thử nghiệm.

### Bước 3 — Mô phỏng hai writer dùng cùng phiên bản

Đầu tiên, dùng giá trị `S`/`T` thật thay vào URL bên dưới:

~~~http
PUT /catalog-operations-lab/_doc/SKU-42?if_seq_no=<S>&if_primary_term=<T>
{
  "sku": "SKU-42",
  "price_cents": 90000,
  "stock": 10,
  "views": 0,
  "status": "active",
  "source_revision": 2,
  "last_sync_event_id": "price-2"
}
~~~

`<S>`/`<T>` là placeholder, **không gửi nguyên chữ**. Request đầu dự kiến thành công nếu chưa có writer khác ghi. Sau đó gửi **lại cùng cặp S/T** nhưng dùng nội dung khác:

~~~http
PUT /catalog-operations-lab/_doc/SKU-42?if_seq_no=<S>&if_primary_term=<T>
{
  "sku": "SKU-42",
  "price_cents": 100000,
  "stock": 9,
  "views": 0,
  "status": "active",
  "source_revision": 3,
  "last_sync_event_id": "stock-3"
}
~~~

Request thứ hai dự kiến **409 version conflict**, vì phiên bản S/T không còn là phiên bản hiện hành. Không sửa request thứ hai thành ghi vô điều kiện nếu mục tiêu là bảo vệ giá trị `price_cents=90000`.

### Bước 4 — Xử lý conflict có chủ đích

~~~http
GET /catalog-operations-lab/_doc/SKU-42
~~~

Lấy phiên bản mới, kiểm tra giá hiện hành, stock và `source_revision`. Quyết định nghiệp vụ là muốn giảm tồn kho trên **trạng thái mới** hay từ chối thay đổi; sau đó dùng OCC mới hoặc Update API với điều kiện phù hợp.

**Không copy một bản `_source` cũ rồi ghi lại toàn document** nếu không muốn làm mất thay đổi của writer khác.

### Bước 5 — Thử Update API và `retry_on_conflict`

~~~http
POST /catalog-operations-lab/_update/SKU-42?retry_on_conflict=3
{
  "script": {
    "source": "ctx._source.views += params.delta",
    "lang": "painless",
    "params": {
      "delta": 1
    }
  }
}

GET /catalog-operations-lab/_doc/SKU-42
~~~

Quan sát `views` tăng 1. Nếu gửi lại chính request một lần nữa, `views` có thể tăng thêm 1: **đó là minh họa tính không idempotent của phép cộng**, không phải lỗi Elasticsearch.

### Bước 6 — Kiểm thử `_create` với ID ổn định

~~~http
PUT /catalog-operations-lab/_create/event-demo-001
{
  "sku": "SKU-42",
  "status": "active",
  "last_sync_event_id": "event-demo-001"
}
~~~

Gửi lại đúng request một lần nữa. Kỳ vọng lần thứ hai trả **409** vì ID đã tồn tại. Dùng:

~~~http
GET /catalog-operations-lab/_doc/event-demo-001
~~~

Đối chiếu event ID và nội dung nguồn. Trong thiết kế idempotency thực tế, một xung đột `_create` được chấp nhận như “sự kiện đã có” **chỉ khi xác thực** rằng document đó tương ứng đúng cùng một ý định.

### Bước 7 — Thực nghiệm client timeout an toàn

Trong REST client của môi trường staging, đặt một deadline client đủ ngắn để mô phỏng việc không nhận phản hồi, hoặc dùng fault injection ở tầng mạng. **Không giả định một truy vấn rất nhỏ sẽ luôn timeout nếu đặt `timeout=1ms` trong Elasticsearch.**

Với mục tiêu quan sát, dùng request ghi snapshot theo `_id` ổn định (tránh script cộng/trừ trong bài kiểm thử mất response). Sau timeout:

1. Ghi nhận loại lỗi client: connect, read, total deadline hay gateway.
2. Gọi `GET /catalog-operations-lab/_doc/SKU-42` để đối chiếu nội dung và `last_sync_event_id`.
3. Phân loại `UNKNOWN` nếu không thể xác nhận, thay vì tự báo `FAILED`.
4. Chỉ retry khi thao tác đã được thiết kế an toàn trong bối cảnh nhiều writer.
5. Giữ correlation ID để tìm log của request trước.

### Bước 8 — Thử Bulk và kiểm tra item response

~~~http
POST /_bulk
{"index":{"_index":"catalog-operations-lab","_id":"SKU-50"}}
{"sku":"SKU-50","price_cents":50000,"stock":4,"views":0}
{"create":{"_index":"catalog-operations-lab","_id":"event-demo-001"}}
{"sku":"SKU-42","last_sync_event_id":"event-demo-001"}
{"update":{"_index":"catalog-operations-lab","_id":"SKU-42","retry_on_conflict":2}}
{"doc":{"status":"active"}}
~~~

Kỳ vọng item `create` có thể conflict vì ID `event-demo-001` đã được tạo ở bước 6, trong khi item `index` và `update` có thể thành công. Kiểm tra `errors`, từng `items[].status` và `items[].error`; không kết luận Bulk thất bại toàn bộ chỉ vì một item lỗi.

### Bước 9 — Dọn tài nguyên thử nghiệm

~~~http
DELETE /catalog-operations-lab
~~~

Chỉ xóa index lab do bạn tạo, sau khi xác nhận không có dữ liệu nghiệp vụ cần giữ. Không áp dụng các lệnh phá dữ liệu hoặc giả lập mất node cho cluster production.

## 12. Thiết kế tích hợp Java và Spring Data Elasticsearch

Tại tầng Java, nên có một **lớp adapter ghi** thống nhất để phân biệt:

- **Business conflict:** ví dụ bản ghi đã được người khác sửa. Trả lỗi có nghĩa nghiệp vụ hoặc merge theo điều kiện; không giấu 409 bằng retry vô hạn.
- **Transport uncertainty:** request có thể đã được áp dụng nhưng response bị mất. Trả trạng thái `UNKNOWN`, tạo nhiệm vụ đối soát hoặc thực hiện retry có điều kiện.
- **Transient overload:** có thể chờ và thử lại nếu thao tác có thể lặp an toàn, trong deadline cho phép.
- **Permanent invalid request:** mapping sai, validation/permission lỗi. Ghi nhận và sửa dữ liệu hoặc cấu hình.

### 12.1. Tách DTO từ nguồn dữ liệu và lệnh Elasticsearch

Một API sản phẩm cần tránh tình trạng request bị gửi lại thay đổi state ngoài ý muốn:

~~~json
{
  "operation_id": "catalog-sync-184",
  "document_id": "SKU-42",
  "source_revision": 184,
  "expected_result": {
    "sku": "SKU-42",
    "price_cents": 90000,
    "stock": 10
  }
}
~~~

Đây là **hợp đồng ứng dụng minh họa**, không phải payload trực tiếp của Index API. Adapter chuyển thành request Elasticsearch theo chính sách OCC và lưu metadata cần đối soát.

### 12.2. Khi nào Java client nên bật retry tự động?

Kiểm tra **phiên bản và hành vi cụ thể của transport/client**:

- Có retry mặc định ở lớp HTTP, load balancer hoặc gateway không?
- Retry lỗi connection nào? Có thể request đã gửi đi chưa?
- Có truyền cùng một body vào lần retry và body có được lặp lại an toàn không?
- Có áp dụng deadline tổng không?
- Có xử lý `429`/backpressure từ Elasticsearch hay không?

Không dựa vào tên phương thức `retry()` của một thư viện để kết luận nó hiểu tính idempotent nghiệp vụ. Với Spring Data Elasticsearch, các abstraction như `ElasticsearchOperations` và repository giúp thao tác document, nhưng **không tự giải quyết xung đột khi nguồn dữ liệu bên ngoài đã thay đổi**.

### 12.3. Đồng bộ từ DB quan hệ và message broker

Elasticsearch thường phù hợp làm **read/search projection**, không phải nguồn dữ liệu giao dịch cuối cùng cho tồn kho, thanh toán hoặc số dư.

Một thiết kế đáng cân nhắc:

~~~mermaid
flowchart LR
    DB["CSDL giao dịch"] --> O["Outbox / CDC event có ID và revision"]
    O --> W["Indexing worker"]
    W --> V{"Event mới hơn phiên bản đã áp dụng?"}
    V -- Không --> S["Bỏ qua/ghi nhận duplicate hoặc sự kiện cũ"]
    V -- Có --> E["Elasticsearch index theo _id ổn định"]
    E --> A["Search alias"]
    A --> API["Spring Search API"]
~~~

Để thực thi nhánh kiểm tra revision an toàn khi nhiều writer, cần có **điều kiện ghi nguyên tử** hoặc điều phối thứ tự theo key; một lần `GET` rồi `PUT` vô điều kiện **không đủ**, vì một sự kiện khác có thể chen vào giữa hai thao tác.

Nên ưu tiên một pipeline có thứ tự theo document ID, đồng thời cân nhắc ngoại lệ retry muộn và cơ chế versioning phù hợp. Khi cần bảo vệ nguồn dữ liệu giao dịch, hãy kiểm chứng quy tắc đó ở hệ thống nguồn, không dựa duy nhất vào indexing Elasticsearch.

## 13. Observability: đo đúng loại sự cố

| Tên metric ứng dụng gợi ý | Ý nghĩa |
|---|---|
| `es_document_write_total{outcome="applied"}` | Số thao tác nhận phản hồi thành công |
| `es_document_conflict_total` | Số lần gặp xung đột 409 có phân loại |
| `es_document_unknown_total` | Số thao tác chưa biết kết quả do mất response/timeout |
| `es_document_retry_total{reason="..."}` | Số lần retry theo nguyên nhân |
| `es_document_request_duration_ms` | Độ trễ quan sát từ ứng dụng |
| `es_bulk_item_failure_total{status="..."}` | Lỗi từng item Bulk |
| `es_reconciliation_pending` | Số thao tác chờ đối soát |

Đây là **tên metric ứng dụng đề xuất**, không phải metric tích hợp sẵn của Elasticsearch.

Nên log có cấu trúc các thông tin không nhạy cảm:

- Correlation/request ID, operation ID, loại thao tác `index`/`update`/`delete`/`bulk`.
- Index/alias, document ID (khi phù hợp quy định dữ liệu), source revision hoặc key đã băm.
- Thời điểm gửi, deadline, thời gian chờ, số lần thử, kết quả HTTP và loại lỗi.
- Metadata `_seq_no`/`_primary_term` hoặc tình trạng `_shards` khi có.
- Trong Bulk: tổng số item, số thành công, số thất bại theo nguyên nhân, tổng retry và số thao tác UNKNOWN.

Elasticsearch có thể hỗ trợ header `X-Opaque-Id` để tương quan request với log/trace khi được cấu hình và quyền cho phép. Không ghi API key, nguyên văn document chứa thông tin nhạy cảm, mật khẩu hoặc dữ liệu cá nhân vào metric labels.

**Chỉ số cần cảnh báo:** tỷ lệ 409 tăng đột biến, 429/rejections, lượng request UNKNOWN chưa được đối soát, số lần retry bình quân, p95/p99 write latency, lỗi Bulk theo loại, tình trạng replication/shard và tồn đọng đồng bộ từ nguồn.

## 14. Các bẫy thường gặp

| Ngộ nhận | Vì sao nguy hiểm? | Cách làm đúng |
|---|---|---|
| “HTTP timeout là ghi thất bại” | Server có thể đã xử lý xong | Phân loại UNKNOWN, đối soát và replay an toàn |
| “HTTP 409 thì cứ retry nguyên request” | Điều kiện/version đã đổi | Đọc lại, resolve conflict, kiểm tra luật nghiệp vụ |
| “`retry_on_conflict=3` cho phép client retry vô hạn” | Không khử trùng lặp các HTTP request | Tách retry nội bộ của Update với replay phía client |
| “`PUT` cùng ID luôn idempotent trong mọi trường hợp” | Retry muộn có thể ghi đè thay đổi mới | Dùng revision/OCC hoặc điều phối thứ tự |
| “Script increment chạy hai lần vẫn là một hành động” | Có thể cộng/trừ hai lần | Dùng operation ID và hệ thống kiểm soát exactly-once phù hợp |
| “Bulk HTTP 200 nghĩa là mọi item thành công” | Mỗi item có status/error riêng | Duyệt `errors` và `items` |
| “Có một item lỗi thì phải gửi lại cả Bulk” | Có thể nhân bản các item đã thành công | Chọn item retry theo loại và tính idempotent |
| “`create` conflict luôn nghĩa là request trước đã ghi” | Có thể ID đã tồn tại từ trước với nội dung khác | Đối chiếu event ID/hash và nguồn sự thật |
| “`conflicts=proceed` đảm bảo mọi document được update” | Nó bỏ qua document conflict | Kiểm tra `version_conflicts` và đối soát |
| “`refresh=wait_for` đảm bảo exactly-once” | Refresh chỉ liên quan search visibility | Tách visibility, durability và dedup |
| “Tăng timeout là đủ để sửa mọi lỗi ghi” | Mapping, quyền và tranh chấp vẫn tồn tại | Phân loại lỗi rồi sửa nguyên nhân |
| “DELETE retry luôn vô hại” | Có thể xóa bản được writer khác tái tạo | Dùng OCC/điều phối khi có concurrency |
| “GET sau timeout chứng minh request của tôi đã chạy” | Writer khác có thể tạo cùng trạng thái | Dùng operation ID, source revision và audit khi cần |

## 15. Câu hỏi tự kiểm tra

1. Vì sao client timeout không đủ để kết luận thao tác ghi đã thất bại?
2. Điểm khác nhau giữa `PUT /_doc/{id}` và `PUT /_create/{id}` về kết quả khi retry là gì?
3. Vì sao `POST /_doc` dùng ID tự sinh có nguy cơ tạo document trùng khi response bị mất?
4. `_seq_no` và `_primary_term` phối hợp bảo vệ thao tác ghi như thế nào?
5. Tại sao conflict 409 thường nên dẫn đến việc đọc lại document thay vì chỉ tăng retry count?
6. `retry_on_conflict` của Update API khác retry HTTP ở client ra sao?
7. Nếu script `views += 1` bị gửi hai lần do mất response, chuyện gì có thể xảy ra?
8. Khi nào một lệnh `DELETE` được lặp lại có thể gây sai kết quả dù xóa document được coi là idempotent về trạng thái đích?
9. Tại sao `timeout=3s` của Index API không đồng nghĩa hard deadline 3 giây của curl?
10. Vì sao `wait_for_active_shards=1` không bảo đảm tất cả replica khỏe mạnh hoặc snapshot đã an toàn?
11. Trong Bulk HTTP 200, vì sao phải xem cả `errors` lẫn từng `items[].status`?
12. Khi nhận `409` của một `create` với event ID cố định, cần kiểm tra gì trước khi xem là duplicate hợp lệ?
13. `conflicts=proceed` trong `_update_by_query` có thực hiện retry xung đột không?
14. Vì sao một luồng CDC có revision tăng dần vẫn cần điều kiện ghi nguyên tử hoặc xử lý thứ tự theo key?
15. Những metric và trường log nào giúp tách conflict nghiệp vụ, overload và network timeout?

### Bài tập tình huống

Một hệ thống thương mại điện tử dùng PostgreSQL làm nguồn sự thật, Elasticsearch làm chỉ mục tìm kiếm. Message broker giao sự kiện ít nhất một lần (*at-least-once delivery*); worker có thể khởi động lại bất cứ lúc nào. Có những sự kiện đến không đúng thứ tự, và một số Bulk request kết thúc bằng client timeout. Doanh nghiệp không chấp nhận sản phẩm cũ ghi đè giá mới, không muốn có duplicate sản phẩm và cần xuất báo cáo tỷ lệ đồng bộ thành công.

Hãy thiết kế:

1. Cấu trúc event có `event_id`, `sku`, `source_revision` và snapshot trạng thái tương ứng.
2. Cách chọn Elasticsearch `_id` ổn định, xử lý sự kiện cũ và sự kiện gửi trùng.
3. Cơ chế OCC hoặc điều phối thứ tự đủ mạnh để tránh retry muộn ghi lùi dữ liệu.
4. Chiến lược Bulk per-item retry cho `429`, `409`, mapping error và mất toàn bộ response.
5. Chính sách deadline, backoff, jitter, giới hạn concurrency và hàng đợi đối soát.
6. Bộ metric, log/correlation ID, dashboard và cảnh báo khi nhiều thao tác ở trạng thái UNKNOWN.
7. Bộ kiểm thử cho concurrent writers, lost response, stale revision, duplicate event và recovery sau restart.

**Tiêu chí hoàn thành bài học:** Người học có thể phân biệt đúng xung đột phiên bản, lỗi hạ tầng và thao tác có kết quả chưa xác định; dùng `if_seq_no`/`if_primary_term` để ngăn lost update; nêu chính xác giới hạn `retry_on_conflict`; và thiết kế lại yêu cầu một cách có điều kiện, kiểm tra Bulk từng item, đối soát an toàn sau timeout. Mọi ví dụ cần được thử trên phiên bản Elasticsearch/Java client thực tế trước khi triển khai.
