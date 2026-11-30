# Retry có chọn lọc, exponential backoff và tính lũy đẳng

## 1. Bối cảnh và mục tiêu

Bulk API của Elasticsearch giúp gửi nhiều thao tác ghi trong một HTTP request. Cách này giảm overhead mạng và tăng throughput, nhưng một Bulk request **không phải transaction nguyên tử**: từng item được xử lý độc lập, nên một request có thể vừa thành công vừa thất bại.

Khi một item lỗi, retry toàn bộ batch theo thói quen có thể gây ghi lặp, tăng tải cluster hoặc ghi đè dữ liệu mới bằng payload cũ. Ngược lại, bỏ qua mọi lỗi khiến document bị thiếu mà hệ thống không biết. Vì vậy, ingestion worker cần ba năng lực đi cùng nhau:

- **Retry có chọn lọc:** chỉ gửi lại thao tác thất bại có khả năng thành công sau khi điều kiện tạm thời được khắc phục.
- **Exponential backoff:** tăng thời gian chờ giữa các lần thử và thêm jitter để nhiều worker không cùng retry một lúc.
- **Idempotency (tính lũy đẳng):** thiết kế thao tác sao cho retry không tạo thêm hiệu ứng nghiệp vụ ngoài ý muốn.

Bài thuộc chương **Thao tác hàng loạt** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module học cách lập chỉ mục, tìm kiếm toàn văn và phân tích document, từ mapping, analyzer, Query DSL, relevance scoring đến aggregation, vector search; đồng thời thực hành shard, tối ưu truy vấn, bảo mật, sao lưu và tích hợp Java/Spring Data Elasticsearch. Trong các luồng nạp dữ liệu, retry đúng giúp giữ tính đầy đủ mà không làm cluster quá tải.

Sau bài học, bạn có thể:

1. Đọc Bulk response ở cả cấp HTTP request và từng item.
2. Phân loại lỗi tạm thời, lỗi dữ liệu vĩnh viễn, conflict và kết quả chưa xác định.
3. Tạo retry batch chỉ gồm item phù hợp, giữ nguyên metadata và payload cần thiết.
4. Tính exponential backoff có jitter, giới hạn số lần thử và tổng thời gian retry.
5. Phân biệt thao tác có thể retry an toàn với thao tác có thể tạo hiệu ứng lặp.
6. Dùng ID ổn định, source version và deduplication để xây ingestion idempotent.
7. Thiết kế dead-letter queue, quan sát backpressure và kiểm thử luồng retry.

> **Phạm vi:** Các ví dụ sử dụng Bulk API của Elasticsearch qua Kibana Dev Tools Console. Status code và thông báo lỗi cụ thể phụ thuộc phiên bản, loại operation, mapping và tình trạng cluster. Hãy phân loại theo **nguyên nhân thực tế** trong response, không chỉ dựa vào một danh sách status cố định.

## 2. Bulk API không phải một transaction

### 2.1. Một request, nhiều item độc lập

Bulk API dùng định dạng **NDJSON** (newline-delimited JSON). Mỗi thao tác có một dòng metadata; các thao tác có body như `index`, `create` hoặc `update` có thêm dòng JSON source/doc. `delete` chỉ cần dòng metadata.

~~~http
POST /_bulk
{ "index": { "_index": "products", "_id": "P-101" } }
{ "name": "Máy xay cà phê", "price_vnd": 950000 }
{ "create": { "_index": "products", "_id": "P-102" } }
{ "name": "Hạt cà phê", "price_vnd": 180000 }
{ "delete": { "_index": "products", "_id": "P-103" } }
~~~

Các dòng trên là một ví dụ minh họa. Request thực tế phải có **newline ở cuối cùng**, không bọc toàn bộ nội dung trong một JSON array. Dùng header phù hợp, thường là `Content-Type: application/x-ndjson`. Kibana Dev Tools Console tự xử lý định dạng khi bạn nhập các dòng Bulk API.

Bulk API có thể trả HTTP thành công dù một số item thất bại. Vì vậy, **HTTP 200 không đồng nghĩa mọi thao tác đều thành công**.

### 2.2. Cấu trúc response

Response thường có dạng:

~~~json
{
  "took": 18,
  "errors": true,
  "items": [
    {
      "index": {
        "_index": "products",
        "_id": "P-101",
        "status": 201,
        "result": "created"
      }
    },
    {
      "create": {
        "_index": "products",
        "_id": "P-102",
        "status": 409,
        "error": {
          "type": "version_conflict_engine_exception",
          "reason": "document already exists"
        }
      }
    },
    {
      "delete": {
        "_index": "products",
        "_id": "P-103",
        "status": 200,
        "result": "deleted"
      }
    }
  ]
}
~~~

Các giá trị trong response là ví dụ. Hãy đọc ba thành phần:

- `errors`: cho biết có ít nhất một item bị lỗi hay không.
- `items`: kết quả theo từng operation, **cùng thứ tự với các thao tác gửi lên**.
- Mỗi item chứa operation name (`index`, `create`, `update`, `delete`), status, metadata và có thể có `error`.

Trong ví dụ, item thứ hai thất bại với `409`; item thứ nhất và thứ ba đã thành công. Nếu worker retry cả ba, nó sẽ gửi lại những thao tác vốn đã hoàn thành.


### 2.3. Đơn vị retry là item, không phải mặc định cả batch

Luồng xử lý:

~~~mermaid
flowchart TD
    A["Gửi Bulk NDJSON"] --> B["Nhận HTTP response"]
    B --> C{"Có response parse được?"}
    C -->|"Có"| D["Ghép items theo thứ tự request"]
    D --> E["Phân loại từng item"]
    E --> F["Thành công"]
    E --> G["Retry queue<br/>lỗi tạm thời"]
    E --> H["Conflict cần giải quyết"]
    E --> I["Dead-letter / sửa dữ liệu<br/>lỗi vĩnh viễn"]
    C -->|"Không / timeout"| J["Kết quả chưa xác định"]
    J --> K["Kiểm tra hoặc replay<br/>chỉ khi an toàn"]
    G --> L["Backoff + jitter"]
    L --> A
~~~

Đối với response đầy đủ, worker có thể xây một retry batch chỉ chứa item cần thử lại. Phải giữ đúng action metadata, document ID, routing, pipeline, version hoặc concurrency token cần thiết. Không nên chỉ giữ mỗi JSON source rồi tự tạo lại action một cách thiếu thông tin.

Nếu response bị mất do timeout hoặc kết nối bị ngắt, worker có thể **không biết item nào đã commit**. Đây là tình huống khác với response có `errors=true` và từng item rõ ràng. Khi đó cần idempotency hoặc kiểm tra trạng thái trước khi replay.

## 3. Phân loại lỗi trước khi retry

### 3.1. Ba nhóm quyết định chính

| Nhóm | Ví dụ | Hướng xử lý |
|---|---|---|
| **Tạm thời / retryable** | HTTP 429, rejection do quá tải, một số lỗi shard tạm unavailable, gateway 502/503/504 | Backoff, giảm áp lực, retry có giới hạn |
| **Vĩnh viễn / không retry nguyên trạng** | Mapping parse error, field sai type, document vượt giới hạn, request sai cú pháp, thiếu quyền | Đưa DLQ, sửa dữ liệu/cấu hình/quyền rồi xử lý lại |
| **Conflict / cần logic nghiệp vụ** | Create trùng ID 409, optimistic concurrency conflict 409 | Đọc lại, deduplicate, merge hoặc xác nhận version; không retry mù |

Không có quy tắc “mọi 5xx đều retry” hay “mọi 4xx đều bỏ”. Một số lỗi 5xx phản ánh vấn đề cấu hình hoặc mapping ở phía server; một số lỗi 404 có thể do index/alias sai, trong khi delete document không tồn tại có thể là kết quả chấp nhận được tùy contract. Hãy dùng error type, operation, nguyên nhân và trạng thái hệ thống để quyết định.

### 3.2. HTTP 429: tín hiệu backpressure quan trọng

Khi Elasticsearch quá tải, item có thể bị từ chối với `429 Too Many Requests` và error type như `es_rejected_execution_exception`. Đây là trường hợp phổ biến cần retry sau khi chờ.

Không chỉ tăng thời gian chờ: worker cũng nên **giảm áp lực tạo tải**:

- Giảm số Bulk request đang chạy đồng thời.
- Giảm số action hoặc tổng byte trong mỗi batch.
- Điều chỉnh tốc độ consumer/producer.
- Tôn trọng giới hạn tài nguyên và queue.
- Theo dõi tỷ lệ 429, latency, CPU, heap, thread pool và indexing pressure.

Nếu giữ concurrency quá cao rồi retry liên tục, worker có thể tạo vòng lặp tự khuếch đại: cluster càng quá tải, càng nhiều request retry, tải càng tăng.

### 3.3. Lỗi mapping và parse thường không tự hết

Ví dụ field `price_vnd` có mapping `long` nhưng payload gửi chuỗi không thể parse:

~~~json
{
  "price_vnd": "khong-phai-so"
}
~~~

Nếu item trả `mapper_parsing_exception` với status 400, gửi lại đúng payload sau 1 giây, 10 giây hay 10 phút vẫn thất bại. Cần:

1. Ghi lại ID, action, index, error type và payload đã được kiểm soát.
2. Đưa item vào dead-letter queue (DLQ) hoặc hàng chờ lỗi.
3. Sửa transform/nguồn dữ liệu/mapping theo quy trình.
4. Replay có kiểm soát sau khi đã sửa và kiểm thử.

Không được âm thầm bỏ field lỗi hoặc ép thành giá trị mặc định nếu điều đó làm sai nghĩa nghiệp vụ.

### 3.4. Conflict 409 không phải một lỗi tạm thời chung

Hai trường hợp dễ gặp:

- **Create trùng ID:** document đã tồn tại. Nếu đây là event trùng, kiểm tra event ID/payload/version rồi có thể đánh dấu đã xử lý. Nếu payload khác, cần điều tra.
- **Optimistic concurrency conflict:** document bị writer khác thay đổi sau khi worker đọc. Cần đọc trạng thái mới nhất và merge/recompute hoặc bỏ bản cũ theo version; retry với token cũ sẽ tiếp tục conflict.

Đừng đưa mọi 409 vào retry queue với cùng request. Cần phân biệt `version_conflict_engine_exception` do create-only và conflict do `if_seq_no`/`if_primary_term` hoặc update concurrency.

### 3.5. Một số tình huống cần cách xử lý riêng

| Tình huống | Phân tích | Hành động gợi ý |
|---|---|---|
| HTTP 413 / request entity too large | Batch quá lớn ở proxy/server | Chia batch nhỏ hơn; không gửi lại nguyên batch |
| HTTP 401/403 | Xác thực/phân quyền | Dừng hoặc mở circuit, sửa credentials/role; không retry liên tục |
| HTTP 404 | Sai index/alias, resource chưa có hoặc delete missing | Xác định theo endpoint và operation |
| HTTP 408 / gateway timeout | Client/proxy không nhận kết quả đúng hạn | Kết quả có thể chưa xác định; cần idempotency/đối soát |
| HTTP 502/503/504 | Lỗi gateway/service tạm thời có thể xảy ra | Retry có backoff; kiểm tra hệ thống và giới hạn tổng thời gian |
| Shard unavailable | Có thể tạm thời trong recovery | Retry có giới hạn và theo dõi cluster health |
| Script error / validation error | Logic hoặc dữ liệu sai | DLQ và sửa nguyên nhân |
| Version conflict | Dữ liệu đổi cạnh tranh hoặc ID trùng | Resolve theo nghiệp vụ/version |

Một request Bulk thường chứa nhiều item. Lỗi ở một item không có nghĩa toàn bộ các item khác thất bại; ngược lại, timeout không cho biết chắc item nào đã thành công. Phải giữ hai trường hợp này tách biệt trong code.


## 4. Exponential backoff và jitter

### 4.1. Vì sao không retry ngay lập tức?

Giả sử cluster đang quá tải và trả 429 cho nhiều worker. Nếu tất cả worker lập tức gửi lại, chúng cùng tranh tài nguyên trong lúc cluster chưa kịp phục hồi. Đây là **retry storm**.

Exponential backoff làm khoảng chờ tăng dần theo số lần thử:

\[
d_n = \min(d_{\max}, d_0 \times 2^n)
\]

Trong đó `d_0` là thời gian chờ cơ sở, `n` là số lần retry đã thực hiện (bắt đầu từ 0), và `d_max` là thời gian chờ tối đa.

Ví dụ với base 200 ms và cap 5 giây:

| Lần retry | Khoảng chờ trước jitter |
|---:|---:|
| 1 | 200 ms |
| 2 | 400 ms |
| 3 | 800 ms |
| 4 | 1.600 ms |
| 5 | 3.200 ms |
| 6 trở đi | Tối đa 5.000 ms |

Nếu chỉ dùng công thức cố định, các worker cùng lỗi ở một thời điểm vẫn có thể retry đồng bộ. Vì vậy nên thêm **jitter** (nhiễu ngẫu nhiên).

### 4.2. Full jitter

Một cách thông dụng là **full jitter**:

\[
wait_n \sim Uniform(0, d_n)
\]

Mỗi lần thử chọn ngẫu nhiên thời gian chờ từ 0 đến giới hạn exponential tương ứng. Ví dụ giới hạn lần retry thứ ba là 800 ms, một worker có thể chờ 123 ms, worker khác 690 ms.

Một số hệ thống dùng equal jitter hoặc decorrelated jitter. Điều quan trọng là tránh việc hàng trăm worker cùng phát lại request ở đúng một mốc.

### 4.3. Đặt giới hạn retry

Backoff không được kéo dài vô hạn. Cần định nghĩa:

- `max_attempts`: số lần thử tối đa sau lần đầu.
- `max_elapsed_time`: tổng thời gian item được phép ở retry loop.
- `max_delay`: thời gian chờ mỗi lần.
- **Deadline nghiệp vụ:** ví dụ một cập nhật tồn kho phải đến search index trong một SLA cụ thể.
- **Queue retention:** sau khi hết hạn retry, item chuyển sang DLQ hoặc trạng thái cần can thiệp.

Không nên chỉ đặt số lần thử mà bỏ deadline: một item có thể chờ quá lâu dù số lần retry ít. Ngược lại, chỉ đặt deadline mà không giới hạn số lần có thể tạo retry dồn dập khi lỗi phản hồi nhanh.

Nếu response có header `Retry-After` từ proxy/gateway hoặc lớp trung gian, client có thể cân nhắc tôn trọng giá trị hợp lệ đó, đồng thời áp dụng deadline và giới hạn của mình. Không giả định mọi Bulk item response đều có header retry riêng.

### 4.4. Giảm concurrency khi bị 429

Retry queue không phải cơ chế duy nhất. Worker nên điều tiết nguồn tạo tải:

1. Giảm số request bulk đang chạy song song.
2. Giảm kích thước batch (theo byte và số action).
3. Tạm dừng hoặc giảm tốc độ consume message.
4. Tăng dần concurrency sau một khoảng ổn định, có giới hạn.
5. Theo dõi rejection, indexing pressure, thread pool, CPU, heap, disk và latency.

Nếu chỉ thêm delay mà vẫn giữ hàng nghìn request in-flight, cluster vẫn có thể quá tải do request đang chờ. Một bộ điều khiển tải thích nghi hoặc semaphore giới hạn concurrency thường hữu ích hơn một vòng retry độc lập.

### 4.5. Phân biệt retry ở client và retry nội bộ API

Một số thao tác như Update API có tham số `retry_on_conflict` để Elasticsearch thử lại cập nhật khi xảy ra version conflict trong quá trình xử lý update. Đây là **cơ chế nội bộ của Update API**, không tương đương việc client gửi lại một Bulk request sau timeout hoặc 429.

Không đặt `retry_on_conflict` cao rồi coi mọi lỗi item đã được giải quyết. Mapping error, script error, lỗi quyền và nhiều loại lỗi khác không thể được sửa bằng cách retry conflict.

## 5. Idempotency: retry không tạo hiệu ứng lặp

### 5.1. Định nghĩa theo hiệu ứng nghiệp vụ

Một thao tác có tính lũy đẳng nếu thực hiện một lần hay lặp lại nhiều lần vẫn cho **cùng trạng thái cuối cùng** theo hợp đồng đã định nghĩa.

Ví dụ:

~~~text
SET product P-101 price = 950000
SET product P-101 price = 950000
~~~

Nếu cả hai lần ghi đều đặt cùng trạng thái đầy đủ cho cùng ID, kết quả cuối không thay đổi.

Ngược lại:

~~~text
INCREMENT product P-101 sold_count by 1
INCREMENT product P-101 sold_count by 1
~~~

Nếu retry lần thứ hai vì client không nhận được response đầu, counter có thể tăng hai lần. Đây là thao tác **không lũy đẳng** nếu không có event ID/deduplication.

Idempotency phải được đánh giá ở **mức nghiệp vụ**, không chỉ ở cú pháp HTTP.

### 5.2. Hành vi retry theo Bulk action

| Bulk action | Tính chất khi replay | Điều kiện và rủi ro |
|---|---|---|
| `index` với ID ổn định, cùng full source | Thường idempotent về trạng thái cuối | Bản cũ đến sau có thể ghi đè bản mới; cần version/ordering |
| `create` với ID ổn định | Không ghi đè; replay sau khi lần đầu thành công thường trả 409 | Phải xác minh conflict là cùng event/payload, không mặc định mọi 409 là đã xử lý |
| `delete` với ID ổn định | Xóa lặp thường không làm document sống lại | Delete trễ có thể xóa nhầm phiên bản được tạo mới; cần ordering/version |
| `update` đặt field thành giá trị cố định | Có thể idempotent nếu cùng logic và không phụ thuộc trạng thái cũ | Script, upsert và concurrent update có thể thay đổi ngữ nghĩa |
| `update` tăng số/append phần tử | Thường không idempotent | Replay có thể tăng/append nhiều lần |
| `POST /_doc` tự sinh ID | Không idempotent với retry | Mỗi lần gửi có thể tạo document mới |

Bảng này là nguyên tắc thiết kế, không phải bảo đảm chung cho mọi pipeline. Routing, alias, version, ingest pipeline và tác động phụ bên ngoài cũng phải được xét.

### 5.3. ID ổn định cho event và entity

Một chiến lược phổ biến:

- **Entity state:** dùng khóa nghiệp vụ ổn định làm `_id`, ví dụ `product_id`. Worker gửi full document snapshot.
- **Event log:** dùng `event_id` bất biến làm `_id`, Create API giúp phát hiện cùng event đã được ghi.
- **Tenant-scoped entity:** ID có thể ghép tenant và business ID hoặc dùng routing theo tenant; phải thống nhất ở mọi thao tác.
- **Phiên bản lịch sử:** ID có thể chứa entity ID và source version nếu mỗi phiên bản là một document độc lập.

Không dùng ID tự sinh khi yêu cầu dedupe dựa trên ID nghiệp vụ. Tuy nhiên, ID ổn định cũng chưa đủ ngăn **ghi lùi phiên bản**.

### 5.4. External versioning chống event đến sai thứ tự

Giả sử database nguồn cấp version tăng đơn điệu:

~~~text
P-101 version 104: price_vnd = 950000
P-101 version 105: price_vnd = 920000
~~~

Nếu version 105 được index trước, rồi retry cũ version 104 đến sau, worker có thể dùng external version:

~~~http
PUT /products/_doc/P-101?version=105&version_type=external
{
  "product_id": "P-101",
  "price_vnd": 920000,
  "source_version": 105
}
~~~

Với `version_type=external`, Elasticsearch chỉ chấp nhận version ngoài lớn hơn version đang lưu. Event 104 đến sau sẽ conflict thay vì ghi đè 105. Đây là cách bảo vệ trạng thái entity khi có version nguồn đáng tin cậy.

Cần kiểm tra cách xử lý retry cùng version, delete, bulk action metadata và phiên bản Elasticsearch cụ thể. `external_gte` cho phép version bằng nhau nhưng có thể ghi đè payload cùng version; chỉ dùng khi cùng version được đảm bảo mang cùng nội dung.

### 5.5. Deduplication cho Update script không lũy đẳng

Một script tăng counter:

~~~json
{
  "script": {
    "source": "ctx._source.sold_count += params.amount",
    "params": {
      "amount": 1
    }
  }
}
~~~

Nếu cùng event chạy hai lần, giá trị tăng hai lần. Một phương án là ghi nhận event ID đã xử lý trong trạng thái document và chỉ áp dụng khi chưa thấy ID đó. Nhưng cách này làm tăng kích thước document, chi phí đọc/ghi và có giới hạn lưu giữ lịch sử; với event stream lớn, nên cân nhắc deduplication ở tầng stream/database hoặc xây lại aggregate từ event có khóa.

Một lựa chọn khác là **tính lại giá trị tuyệt đối** từ nguồn chuẩn rồi Index API full source với external version, thay vì gửi lệnh “tăng thêm một”. Dữ liệu trạng thái thường dễ retry an toàn hơn command mang tính cộng dồn.

### 5.6. Create conflict có thể là duplicate hợp lệ hoặc dữ liệu sai

Khi Create API trả 409 sau timeout, có ít nhất hai khả năng:

1. Request đầu đã thành công, response bị mất, retry gặp document cùng event ID.
2. Một event khác hoặc payload khác đã dùng cùng ID.

Cách xử lý đáng tin cậy:

- GET document bằng đúng index/routing.
- So sánh `event_id`, source version hoặc checksum payload đã chuẩn hóa.
- Nếu cùng event và cùng nội dung, có thể đánh dấu retry là đã được xử lý.
- Nếu cùng ID nhưng nội dung khác, đưa vào conflict/DLQ và điều tra.

Không nên coi mọi 409 là “thành công idempotent” nếu chưa xác minh.


## 6. Thuật toán retry có chọn lọc

### 6.1. Lưu đủ thông tin cho mỗi item

Trước khi gửi Bulk request, worker nên giữ một envelope cho mỗi operation:

~~~text
RetryEnvelope
  operation       index | create | update | delete
  target          index hoặc alias
  document_id     _id nếu có
  routing         routing nếu có
  source/action   metadata và body nguyên bản đã chuẩn hóa
  source_version  version nghiệp vụ nếu có
  attempt         số lần retry
  first_seen_at   thời điểm nhận item
  deadline        thời điểm hết hạn xử lý
  correlation_id  khóa đối chiếu log/queue
~~~

Response `items` cùng thứ tự với request. Vì vậy, worker phải giữ một danh sách request item tương ứng và ghép theo **index trong batch** trước khi lọc thành công/thất bại. Không sort response hoặc retry list theo ID rồi ghép theo vị trí cũ.

Với Bulk API, một logical operation có thể gồm hai dòng NDJSON (metadata và source). Khi tạo retry batch, phải tái tạo đúng số dòng và đúng action, không gửi thiếu source line của `index`/`create`/`update`.

### 6.2. Pseudocode xử lý response

~~~text
function handleBulkResponse(requestItems, response):
    if response has no usable item list:
        handleUnknownBatchOutcome(requestItems, response)
        return

    assert response.items.length == requestItems.length

    retryItems = []
    conflictItems = []
    deadLetterItems = []

    for i from 0 to requestItems.length - 1:
        item = requestItems[i]
        result = response.items[i][item.operation]

        if result.status is success for this operation:
            markCompleted(item)
            continue

        decision = classify(item, result)

        if decision == RETRYABLE and item.withinDeadline:
            retryItems.add(item.withAttemptIncremented())
        else if decision == CONFLICT:
            conflictItems.add(item.withError(result.error))
        else:
            deadLetterItems.add(item.withError(result.error))

    enqueueRetry(retryItems)
    resolveConflicts(conflictItems)
    writeDeadLetter(deadLetterItems)
~~~

Đây là pseudocode mô tả luồng. Khi triển khai thật, cần xử lý response thiếu item, malformed JSON, HTTP error ở cấp request, cancellation và lỗi khi ghi retry queue/DLQ.

### 6.3. Không coi status thành công giống nhau cho mọi operation

Các status thường gặp:

- `200` hoặc `201` cho item thành công; `result` có thể là `created`, `updated`, `deleted` hoặc `noop` tùy operation.
- Delete document không tồn tại có thể trả kết quả `not_found` mà vẫn là một phản hồi operation được xử lý; ứng dụng cần quyết định “đã ở trạng thái mong muốn” có được xem là hoàn tất không.
- Create trùng ID trả `409` và phải xử lý theo contract create-only.
- Update có thể trả `404` nếu document không tồn tại và không có upsert phù hợp.
- Item lỗi có trường `error.type` và `error.reason`; phân loại theo chúng thay vì chỉ status.

Với Bulk API, action `delete` có thể có kết quả `not_found` mà không nhất thiết phải coi là retryable failure. Nếu mục tiêu nghiệp vụ là “document không còn tồn tại”, thao tác đã đạt trạng thái mong muốn. Nhưng nếu delete phải chứng minh đúng ID/tenant/routing hoặc phát sinh audit event, vẫn cần kiểm tra điều kiện liên quan.

### 6.4. Pseudocode tính backoff

~~~text
function retryDelay(attempt):
    exponential = min(maxDelay, baseDelay * (2 ^ attempt))
    return randomDuration(0, exponential)   // full jitter

function scheduleRetry(item, now):
    if item.attempt >= maxAttempts:
        sendToDeadLetter(item, "retry limit exceeded")
        return

    delay = retryDelay(item.attempt)

    if now + delay > item.deadline:
        sendToDeadLetter(item, "deadline exceeded")
        return

    enqueueAt(item, now + delay)
~~~

Ví dụ cấu hình ban đầu để thử nghiệm (không phải giá trị bắt buộc cho mọi cluster):

| Tham số | Giá trị minh họa |
|---|---:|
| `baseDelay` | 200 ms |
| `maxDelay` | 5 giây |
| `maxAttempts` | 6 lần retry sau lần đầu |
| `maxElapsedTime` | 2 phút |
| `batchMaxBytes` | 5 MB |
| `maxConcurrentBulk` | Theo tải/cluster, giới hạn bằng semaphore |

Nếu có `Retry-After` hợp lệ, client có thể điều chỉnh thời điểm thử lại nhưng vẫn phải tôn trọng deadline và chính sách giới hạn. Không dùng các con số mẫu này mà không benchmark và quan sát tỷ lệ lỗi.

### 6.5. Chỉ retry phần lỗi và giữ nguyên metadata

Giả sử request ban đầu có ba action:

~~~text
0: index P-101 -> 201 thành công
1: index P-102 -> 429 tạm thời
2: create P-103 -> 409 conflict
~~~

Retry queue chỉ nhận P-102. Khi dựng NDJSON retry, phải giữ lại `_index`, `_id`, routing, pipeline, version hoặc các điều kiện cần thiết của action ban đầu. Không đưa P-101 vào retry vì nó đã thành công; không tự retry P-103 vì create conflict không phải lỗi tạm thời.

Nếu action là `update` và payload có script cộng dồn, trước khi retry cần chứng minh operation idempotent hoặc có event dedupe. Chỉ lọc item lỗi đúng status vẫn chưa đủ để đảm bảo replay an toàn.

### 6.6. Xử lý batch quá lớn

Nếu server/proxy trả `413`, giảm kích thước batch:

1. Chia batch thành các phần nhỏ hơn theo **tổng byte**, không chỉ số lượng document.
2. Nếu một document riêng lẻ vẫn quá lớn, chuyển item đó sang xử lý riêng hoặc DLQ theo giới hạn nghiệp vụ.
3. Ghi nhận kích thước, số item và nguyên nhân để điều chỉnh batch target.
4. Không gửi lại nguyên batch 413 không thay đổi.

Một batch 500 document nhỏ có thể nhẹ hơn batch 20 document chứa payload rất lớn. Do đó, nên theo dõi cả action count và byte count.

## 7. Kết quả chưa xác định: timeout, disconnect và retry an toàn

### 7.1. Vì sao timeout nguy hiểm hơn response 429?

Với response có `items` đầy đủ, worker biết item nào thành công và item nào thất bại. Nhưng khi client timeout hoặc kết nối bị đóng trước khi nhận response:

- Server có thể chưa nhận request.
- Server có thể đã nhận và xử lý một phần.
- Server có thể đã ghi tất cả item nhưng response bị mất trên đường về.
- Proxy có thể ngắt kết nối dù Elasticsearch vẫn đang xử lý.

Bulk API không rollback các item đã thành công chỉ vì client không nhận response. Vì vậy, timeout là **ambiguous outcome** (kết quả chưa xác định), không đồng nghĩa “không có item nào được ghi”.

### 7.2. Quyết định theo idempotency

| Operation/payload | Replay sau timeout |
|---|---|
| Index full source với ID ổn định, cùng payload/version | Có thể an toàn về trạng thái cuối; cần chặn bản cũ ghi đè bản mới |
| Create với event ID ổn định | Có thể gặp 409 nếu lần đầu đã thành công; GET/đối chiếu để xác nhận cùng event |
| Delete với ID/routing ổn định | Có thể an toàn về trạng thái tồn tại, nhưng phải kiểm soát delete cũ không xóa document mới |
| Update đặt giá trị tuyệt đối | Có thể an toàn nếu không có script phụ thuộc trạng thái và có kiểm soát version |
| Update tăng counter/append | Không replay mù; có thể áp dụng hiệu ứng hai lần |
| POST auto-generated ID | Không replay mù; có thể tạo document trùng |

Nếu operation không idempotent, cần kiểm tra trạng thái nguồn/đích, dùng idempotency key, dedup event hoặc thiết kế lại thao tác trước khi replay.

### 7.3. Kiểm tra trạng thái không phải lúc nào cũng đủ

GET theo ID có thể giúp xác nhận một item đã được ghi, nhưng:

- Cần đúng index/alias và routing.
- Một document hiện tại có thể đã bị writer khác thay đổi sau thao tác ban đầu.
- Payload bằng nhau không chứng minh event ID/owner/version đúng nếu thiếu metadata nghiệp vụ.
- GET thành công không chứng minh các tác động phụ bên ngoài (gửi email, thanh toán, phát event) chỉ xảy ra một lần.

Nên lưu event ID, source version hoặc hash payload chuẩn hóa trong document/metadata phù hợp để đối chiếu. Không log toàn bộ dữ liệu nhạy cảm chỉ để phục vụ retry.

### 7.4. Hợp đồng version hóa cho trạng thái entity

Một cách thiết kế tốt cho search read model là:

1. Nguồn giao dịch phát event có `entity_id` và `source_version` tăng đơn điệu.
2. Worker dựng **full snapshot** cho trạng thái mới nhất.
3. Index API ghi với ID ổn định và external version.
4. Nếu event cũ đến sau, Elasticsearch từ chối version thấp hơn.
5. Worker phân biệt conflict do version cũ với lỗi khác; có thể xác minh rằng đích đã chứa version cao hơn.
6. Delete được biểu diễn bằng event có version và cơ chế tombstone/retention đủ để không bị UPSERT cũ hồi sinh.

Đây là một pattern cần thiết kế cho vòng đời dữ liệu; chỉ thêm trường `source_version` vào JSON mà không dùng nó trong quy tắc ghi thì chưa tạo bảo đảm.

## 8. Dead-letter queue và khả năng replay

### 8.1. Khi nào đưa item vào DLQ?

DLQ (dead-letter queue) lưu item không thể xử lý tự động trong chính sách hiện tại. Ví dụ:

- Hết số lần retry hoặc vượt deadline.
- Mapping/parse/validation error cần sửa dữ liệu.
- Conflict chưa thể tự giải quyết.
- Thiếu quyền hoặc index/alias sai cần người vận hành.
- Payload quá lớn hoặc không tương thích schema.
- Kết quả timeout không thể xác minh an toàn.

Không nên đẩy mọi 429 vào DLQ ngay lần đầu; lỗi tạm thời nên vào retry queue trước. Ngược lại, không giữ lỗi mapping vĩnh viễn trong retry queue vì nó chiếm tài nguyên mà không có khả năng tự hết.

### 8.2. Thông tin nên lưu

Một DLQ envelope có thể chứa:

| Field | Mục đích |
|---|---|
| `event_id` / `correlation_id` | Nhận diện và đối chiếu item |
| Operation + target | Biết action/index/alias ban đầu |
| `_id` + routing | Replay đúng document/shard |
| Payload hoặc tham chiếu payload | Có thể dựng lại request |
| Error type/status/reason | Chẩn đoán nguyên nhân |
| Attempt count + timestamps | Biết lịch sử retry và deadline |
| Source version | Phát hiện bản cũ/bản mới |
| Schema/transform version | Biết logic đã tạo payload |
| Replay status/owner | Kiểm soát thao tác khắc phục |

Bảo vệ DLQ như dữ liệu production: payload có thể chứa PII, token hoặc thông tin nhạy cảm. Dùng encryption, access control, retention và masking phù hợp. Nếu payload quá lớn, lưu tham chiếu tới object store có quyền kiểm soát thay vì nhân bản nhiều lần.

### 8.3. Replay cần có kiểm soát

Trước khi replay DLQ:

1. Xác định và sửa nguyên nhân gốc.
2. Xác minh mapping, alias, quyền và schema đích.
3. Kiểm tra item còn hợp lệ hay đã bị thay thế/xóa ở nguồn.
4. So sánh source version để không ghi lùi.
5. Chọn đúng action: create, index, update hoặc delete.
6. Chạy thử trên một tập nhỏ, kiểm tra từng item response.
7. Theo dõi kết quả và đánh dấu item đã replay.

Không replay toàn bộ DLQ cùng lúc ngay khi cluster vừa phục hồi; có thể tạo thêm một đợt quá tải mới. Dùng rate limit và batch sizing như ingestion thông thường.


## 9. Lab REST API: quan sát partial failure và tạo retry batch

Lab dùng index mới `bulk_retry_demo`. Cần quyền tạo index, ghi, tìm kiếm và quản lý document trong môi trường thực hành. Các lỗi được tạo có chủ đích chỉ để học; không chạy trên index production.

### 9.1. Bước 1 — Tạo mapping có field số

~~~http
PUT /bulk_retry_demo
{
  "mappings": {
    "properties": {
      "event_id": { "type": "keyword" },
      "product_id": { "type": "keyword" },
      "price_vnd": { "type": "long" },
      "source_version": { "type": "long" }
    }
  }
}
~~~

### 9.2. Bước 2 — Tạo trước một ID để kiểm tra create conflict

~~~http
PUT /bulk_retry_demo/_create/P-200?refresh=wait_for
{
  "event_id": "evt-P-200-v1",
  "product_id": "P-200",
  "price_vnd": 160000,
  "source_version": 1
}
~~~

Document P-200 đã tồn tại. Lần bulk create cùng ID sau đây sẽ trả conflict.

### 9.3. Bước 3 — Gửi một Bulk request có thành công và lỗi

Trong Dev Tools, gửi đúng NDJSON:

~~~http
POST /bulk_retry_demo/_bulk?refresh=wait_for
{ "index": { "_id": "P-100" } }
{ "event_id": "evt-P-100-v1", "product_id": "P-100", "price_vnd": 950000, "source_version": 1 }
{ "index": { "_id": "P-101" } }
{ "event_id": "evt-P-101-v1", "product_id": "P-101", "price_vnd": "not-a-number", "source_version": 1 }
{ "create": { "_id": "P-200" } }
{ "event_id": "evt-P-200-v2", "product_id": "P-200", "price_vnd": 140000, "source_version": 2 }
{ "index": { "_id": "P-102" } }
{ "event_id": "evt-P-102-v1", "product_id": "P-102", "price_vnd": 220000, "source_version": 1 }
~~~

Kết quả dự kiến:

| ID | Kết quả | Phân loại |
|---|---|---|
| P-100 | Thành công | Hoàn tất, không retry |
| P-101 | Lỗi parse số, thường là 400 | Lỗi dữ liệu, DLQ/sửa payload |
| P-200 | Create trùng, 409 | Conflict; kiểm tra event/payload |
| P-102 | Thành công | Hoàn tất, không retry |

Response Bulk thường có `errors: true` và `items` cho cả bốn action. HTTP request vẫn có thể là 200. Đọc từng item để xác nhận kết quả thực tế của phiên bản đang chạy.

### 9.4. Bước 4 — Chỉ tạo retry batch từ item retryable

Trong batch vừa rồi **không có item 429 được tạo ra**, nên không gửi lại P-100 hoặc P-102. P-101 có lỗi dữ liệu vĩnh viễn và P-200 là conflict, cũng không retry nguyên trạng.

Giả sử trong môi trường có tải, item khác trả 429 với metadata:

~~~json
{
  "index": {
    "_index": "bulk_retry_demo",
    "_id": "P-103",
    "status": 429,
    "error": {
      "type": "es_rejected_execution_exception",
      "reason": "rejected execution due to temporary load"
    }
  }
}
~~~

Khi đó retry batch chỉ gồm P-103:

~~~http
POST /bulk_retry_demo/_bulk?refresh=wait_for
{ "index": { "_id": "P-103" } }
{ "event_id": "evt-P-103-v1", "product_id": "P-103", "price_vnd": 320000, "source_version": 1 }
~~~

Đây là response giả định để minh họa nhánh retry. Không cố tình làm cluster production quá tải để tạo 429. Trong worker thực tế, retry batch còn phải giữ routing, pipeline, version và metadata khác của action ban đầu.

### 9.5. Bước 5 — Đối chiếu document sau xử lý

~~~http
GET /bulk_retry_demo/_search
{
  "query": {
    "match_all": {}
  },
  "sort": [
    { "product_id": "asc" }
  ]
}
~~~

Kiểm tra:

- P-100 và P-102 đã có.
- P-101 chưa có do payload sai kiểu.
- P-200 vẫn là document ban đầu có `evt-P-200-v1` và `price_vnd=160000`; create v2 không ghi đè.
- P-103 chỉ xuất hiện sau khi retry action giả định thành công.

Không khẳng định retry thành công chỉ dựa vào việc request gửi lại không ném exception; phải đọc response item và đối chiếu trạng thái.

### 9.6. Bước 6 — Thực hành tạo DLQ record

Một record DLQ minh họa cho P-101:

~~~json
{
  "event_id": "evt-P-101-v1",
  "target": "bulk_retry_demo",
  "operation": "index",
  "document_id": "P-101",
  "source_version": 1,
  "error_type": "mapper_parsing_exception",
  "status": 400,
  "attempt": 1,
  "resolution": "pending_data_correction"
}
~~~

Record này chỉ là ví dụ cấu trúc, không phải API bắt buộc của Elasticsearch. DLQ thường được triển khai bằng Kafka topic, message queue, database hoặc kho lưu trữ vận hành riêng. Sau khi sửa giá thành số hợp lệ, replay item bằng ID/version ban đầu và kiểm tra item response.

### 9.7. Bước 7 — Thử tính lũy đẳng bằng cùng ID

Gửi lại cùng Index API full source cho P-100:

~~~http
PUT /bulk_retry_demo/_doc/P-100?refresh=wait_for
{
  "event_id": "evt-P-100-v1",
  "product_id": "P-100",
  "price_vnd": 950000,
  "source_version": 1
}
~~~

Trạng thái cuối của P-100 vẫn là cùng payload, dù thao tác index lại có thể tăng version nội bộ. Đây là ví dụ lũy đẳng **về trạng thái cuối** khi payload giống nhau. Nếu một event version 2 đã được ghi trước rồi version 1 replay sau, kết quả có thể bị ghi lùi nếu không có external version/ordering.

## 10. Ví dụ triển khai ở worker ứng dụng

### 10.1. Pseudocode end-to-end

~~~text
while worker is running:
    batch = collectUntil(maxItems, maxBytes, flushInterval)

    try:
        response = bulkClient.send(batch)
    catch timeoutOrDisconnect:
        for item in batch:
            if item.isSafeToReplay:
                scheduleWithBackoff(item)
            else:
                enqueueForReconciliation(item)
        continue

    retryItems = []
    conflictItems = []
    failedItems = []

    for position, itemResult in response.items:
        original = batch[position]

        if isSuccessful(original.operation, itemResult):
            markDone(original)
        else:
            decision = classify(original, itemResult)

            if decision == RETRYABLE:
                retryItems.add(original.withAttemptIncremented())
            else if decision == CONFLICT:
                conflictItems.add(original.withError(itemResult.error))
            else:
                failedItems.add(original.withError(itemResult.error))

    scheduleRetryWithJitter(retryItems)
    resolveConflictByBusinessRule(conflictItems)
    writeToDeadLetterQueue(failedItems)
~~~

Đây là khung logic, không phải code có thể copy nguyên xi. Thư viện Java API Client, Spring Data Elasticsearch hoặc framework message consumer có kiểu response và cơ chế retry khác nhau. Hãy kiểm tra item result, không chỉ bắt exception của toàn request.

### 10.2. Giữ retry queue tách khỏi queue chính

Một mô hình hữu ích:

- **Main queue:** sự kiện mới theo thứ tự nguồn.
- **Retry queue:** item lỗi tạm thời, có thời điểm được phép thử lại.
- **Conflict queue:** item cần đọc lại/merge/đối chiếu version.
- **DLQ:** item không thể tự xử lý hoặc đã hết retry budget.

Nếu item của cùng một entity cần thứ tự tuyệt đối, retry item cũ có thể phải chặn item mới cùng key hoặc dùng source version để bảo vệ thứ tự. Không phải mọi hệ thống đều cần FIFO toàn cục; thường cần thứ tự **theo entity key** hoặc một quy tắc version tương đương.

### 10.3. Đừng để retry làm mất thứ tự

Ví dụ:

~~~text
Event P-101 v10: price = 100
Event P-101 v11: price = 90

v10 bị 429, vào retry queue.
v11 thành công ngay.
v10 retry thành công sau đó.
~~~

Nếu dùng Index API không version, trạng thái cuối quay lại price 100. Những cách xử lý:

- External versioning với version nguồn tăng đơn điệu.
- Chỉ index snapshot mới nhất khi retry, thay vì payload event cũ.
- Serialize xử lý theo entity key.
- Bỏ qua event đã lỗi thời sau khi kiểm tra version hiện tại.

Chọn phương án theo yêu cầu ordering và throughput; không giả định exponential backoff tự bảo vệ thứ tự dữ liệu.

### 10.4. Observability cho retry pipeline

Nên đo ít nhất:

| Metric/log | Dùng để |
|---|---|
| Bulk request count, actions/request, bytes/request | Theo dõi batch size và throughput |
| Item success/failure theo operation/status/error type | Tìm lỗi dữ liệu hay lỗi cluster |
| 429 rate, rejection, retry queue depth | Nhận diện backpressure |
| Retry attempts và elapsed time | Biết item bị kẹt bao lâu |
| DLQ count/age và replay result | Theo dõi lỗi cần can thiệp |
| Timeout/unknown outcome count | Đo mức rủi ro replay |
| Version conflict và duplicate create | Kiểm tra ordering/deduplication |
| Indexing latency và end-to-end lag | Đánh giá SLA search freshness |

Log cần có correlation ID, event ID, index/alias, operation, ID/routing khi được phép, status và error type. Mask hoặc loại bỏ PII, credentials, payload nhạy cảm. Không dùng document ID hoặc event ID làm metric label có cardinality không giới hạn; lưu chi tiết ở log/tracing, metric nên dùng nhãn có kiểm soát.


## 11. Thiết kế retry policy theo workload

### 11.1. Bảng quyết định mẫu

| Tín hiệu | Quyết định mặc định | Điều kiện cần kiểm tra |
|---|---|---|
| Item thành công 2xx | Mark complete | Operation result có đạt trạng thái mong muốn không |
| Item 429/rejected | Retry với backoff + jitter | Giảm concurrency/batch, deadline còn hiệu lực |
| 502/503/504 ở request | Kết quả có thể chưa xác định | Idempotency, trạng thái commit, retry budget |
| Timeout/disconnect | Unknown outcome | Không replay operation không an toàn khi chưa reconcile |
| 400 mapping/parse | DLQ | Sửa source/transform/mapping trước replay |
| 401/403 | Dừng retry tự động hoặc circuit break | Credential, role, target |
| 409 create duplicate | Resolve conflict | GET và so sánh event ID/version/payload |
| 409 optimistic concurrency | Đọc lại và merge/recompute | Token mới và quy tắc ghi nghiệp vụ |
| 413 payload too large | Split batch/điều chỉnh payload | Theo byte, xử lý riêng document quá lớn |
| Delete not found | Có thể hoàn tất theo trạng thái mong muốn | Có cần audit hoặc xác minh owner/routing không |

Đây là policy khởi đầu. Hệ thống thực tế nên cho phép cấu hình theo operation, error type và mục tiêu SLA. Không nên chỉ viết một hàm `if status >= 500 then retry` cho tất cả item.

### 11.2. Retry budget và circuit breaker

**Retry budget** giới hạn tổng tài nguyên dành cho retry, ví dụ tỷ lệ request retry so với request mới hoặc số byte retry trong một khoảng thời gian. Khi cluster đang có sự cố, retry không nên chiếm toàn bộ capacity và làm queue mới không thể tiến lên.

**Circuit breaker** ở phía client/worker có thể tạm ngừng gửi request khi tỷ lệ lỗi hoặc latency vượt ngưỡng, chờ một khoảng rồi thử lại có kiểm soát. Đây là cơ chế bảo vệ client và cluster; không nhầm với Elasticsearch circuit breaker nội bộ bảo vệ heap.

Một policy tốt kết hợp:

- Per-item max attempts và deadline.
- Giới hạn retry queue và số item đang chờ.
- Rate limit/concurrency cho cả request mới và retry.
- Circuit breaker khi lỗi diện rộng.
- Cơ chế mở lại từng bước để tránh dồn tải sau phục hồi.

### 11.3. Batch sizing và retry granularity

Bulk size nên được điều chỉnh dựa trên throughput, byte, thời gian xử lý và tỷ lệ lỗi:

- Batch quá nhỏ: overhead HTTP và metadata tăng.
- Batch quá lớn: memory/heap pressure, latency cao, timeout và chi phí retry lớn.
- Batch có document rất lớn: byte size tăng dù action count nhỏ.
- Retry nguyên batch: có thể nhân lại các thao tác đã thành công.

Một cách triển khai là gom item đến khi chạm một trong các ngưỡng `maxActions`, `maxBytes` hoặc `flushInterval`. Khi lỗi 413, chia batch; khi 429 tăng, giảm concurrency hoặc batch size. Theo dõi kết quả theo workload thật thay vì cố định một con số cho mọi cluster.

### 11.4. Giữ thứ tự theo entity khi nghiệp vụ yêu cầu

Không phải item nào cũng độc lập. Nếu hai event cùng cập nhật một sản phẩm, retry event cũ sau event mới có thể ghi lùi trạng thái. Một số cách xử lý:

- Partition message theo entity ID để giữ thứ tự trong partition.
- External versioning theo version nguồn.
- Bỏ event lỗi thời và index snapshot mới nhất từ nguồn.
- Chặn xử lý event sau của cùng entity cho tới khi event trước được giải quyết.

Giữ thứ tự toàn bộ stream có thể giảm throughput; thường chỉ cần thứ tự theo **aggregate/entity key**. Chọn cách phù hợp với yêu cầu nhất quán, không tạo khóa toàn cục không cần thiết.

## 12. Bài tập tự kiểm tra

### Bài 1 — Chọn item cần retry

Một Bulk response có bốn item:

| Item | Operation | Status | Error |
|---|---|---:|---|
| A | index | 201 | Không |
| B | index | 429 | rejection tạm thời |
| C | create | 409 | document đã tồn tại |
| D | index | 400 | mapper parsing error |

**Câu hỏi:** Item nào đưa vào retry queue ngay?

**Đáp án:** B. A đã thành công. C cần xác minh duplicate/conflict. D cần sửa payload hoặc mapping rồi mới replay.

### Bài 2 — Vì sao không retry cả batch?

Một batch có 100 item, 97 thành công và 3 item 429. Nếu gửi lại toàn bộ 100 item, có rủi ro gì?

**Đáp án:** Gửi lại các item đã thành công, tăng tải và có thể tạo hiệu ứng lặp với update/create/delete hoặc ghi lùi version. Chỉ retry 3 item lỗi tạm thời khi response item đầy đủ.

### Bài 3 — Tính backoff

Cấu hình `baseDelay=250ms`, `maxDelay=4s`. Hãy tính giới hạn delay trước jitter cho bốn lần retry đầu.

**Đáp án:** 250 ms, 500 ms, 1.000 ms và 2.000 ms. Full jitter chọn ngẫu nhiên trong khoảng 0 tới giới hạn tương ứng. Lần sau giới hạn là 4.000 ms do cap.

### Bài 4 — Timeout sau Bulk request

Worker gửi 50 item nhưng timeout trước khi nhận response. Có nên gửi lại toàn bộ ngay không?

**Đáp án:** Không tự động. Kết quả có thể là chưa xử lý, xử lý một phần hoặc đã xử lý hết. Cần dựa vào ID ổn định/version/idempotency; với thao tác không an toàn phải reconcile trạng thái trước khi replay.

### Bài 5 — Create trả 409 sau timeout

Event `evt-900` được gửi bằng Create API với `_id=evt-900`. Client timeout, retry nhận 409.

**Câu hỏi:** Có thể đánh dấu event hoàn tất ngay không?

**Đáp án:** Chưa. GET document bằng index/routing đúng, so sánh event ID, source version và payload/checksum. Chỉ xem là duplicate hợp lệ nếu xác nhận đúng cùng event; nếu khác payload, chuyển conflict/DLQ.

### Bài 6 — Update counter

Một script cộng `sold_count += 1` được gửi lại do timeout. Vì sao có thể tăng hai lần? Hãy đề xuất một cách làm an toàn hơn.

**Đáp án:** Lần đầu có thể đã commit dù client không nhận response. Dùng event ID/deduplication, version và kiểm tra đã áp dụng; hoặc tính lại giá trị tuyệt đối từ nguồn chuẩn và ghi full snapshot có version.

### Bài 7 — Retry làm ghi lùi

Version 21 của sản phẩm đã vào Elasticsearch. Retry version 20 sau đó thành công vì không có version check.

**Đáp án:** Trạng thái đã bị ghi lùi. Dùng external versioning hoặc quy tắc thứ tự theo entity, từ chối event cũ và theo dõi conflict như một nhánh xử lý riêng.

### Bài 8 — 413 khác 429 như thế nào?

**Đáp án:** 429 thường là backpressure/từ chối tạm thời, có thể retry sau backoff và giảm tải. 413 cho biết request/payload quá lớn; phải chia batch hoặc xử lý document lớn riêng. Gửi lại nguyên request 413 không thay đổi thường không giúp ích.

## 13. Checklist trước khi đưa retry pipeline vào production

- [ ] Đọc `errors` và từng `items`, không dựa riêng HTTP 200.
- [ ] Ghép item response với request theo đúng thứ tự.
- [ ] Chỉ retry lỗi tạm thời đã phân loại; conflict đi qua logic nghiệp vụ.
- [ ] Retry batch giữ nguyên operation metadata, ID, routing, version và payload cần thiết.
- [ ] Có exponential backoff, jitter, max attempts và deadline.
- [ ] Giảm concurrency/batch khi 429; không tạo retry storm.
- [ ] Dùng ID ổn định hoặc idempotency key cho thao tác có thể replay.
- [ ] Có version/ordering để retry cũ không ghi đè trạng thái mới.
- [ ] Phân biệt timeout/unknown outcome với response có item errors.
- [ ] Có retry queue, DLQ, quy trình sửa và replay.
- [ ] Bảo vệ payload, credentials và thông tin nhạy cảm trong log/DLQ.
- [ ] Đo tỷ lệ 429, lỗi theo item, queue age, retry attempts, DLQ, indexing lag và latency.
- [ ] Kiểm thử các trường hợp partial success, duplicate create, timeout, out-of-order event và mapping failure.

## 14. Ghi nhớ trọng tâm

Bulk API xử lý nhiều thao tác trong một request nhưng **không tạo transaction nguyên tử cho toàn bộ batch**. Một response có thể chứa item thành công, item thất bại và conflict cùng lúc. Do đó, worker phải phân loại từng item, chỉ retry phần có thể phục hồi và giữ nguyên metadata cần thiết.

**Exponential backoff + jitter** giảm áp lực khi cluster quá tải; **retry budget, deadline và concurrency limit** ngăn worker tự tạo retry storm. **Idempotency, ID ổn định và versioning** bảo vệ dữ liệu khi request bị lặp, timeout hoặc đến sai thứ tự. **Conflict resolution và DLQ** giúp những trường hợp không thể tự retry được xử lý minh bạch.

Một pipeline đáng tin cậy không phải pipeline retry nhiều nhất; đó là pipeline biết **item nào đã xong, item nào cần thử lại, item nào phải sửa, và item nào chưa thể xác định đã commit hay chưa**.

## Tài liệu tham khảo chính thức

- [Elasticsearch — Bulk API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-bulk): NDJSON, action metadata và response theo từng item.
- [Elasticsearch — Tune for indexing speed](https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/indexing-speed): batch size, concurrency và tối ưu indexing.
- [Elasticsearch — Index API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-index): ID, versioning và thao tác ghi document.
- [Elasticsearch — Create API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-create): create-only và xung đột khi ID tồn tại.
- [Elasticsearch — Optimistic concurrency control](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/optimistic-concurrency-control): sequence number và primary term.
- [Elasticsearch — Update API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-update): partial update và retry_on_conflict.
- [Elasticsearch — Error handling in clients](https://www.elastic.co/docs/reference/elasticsearch/clients): hướng dẫn client và xử lý lỗi theo thư viện.
