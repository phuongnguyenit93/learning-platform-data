# Xử lý circuit_breaking_exception, rejected execution và lỗi 429

Khi Elasticsearch trả về HTTP 429, hệ thống đang từ chối một yêu cầu để bảo vệ tài nguyên hoặc kiểm soát tải. Mã 429 tự nó chưa cho biết nguyên nhân. Một request có thể bị chặn bởi circuit breaker do áp lực bộ nhớ, bị từ chối vì thread pool đã đầy, hoặc bị chặn ở indexing pressure khi lượng thao tác ghi đang chờ vượt giới hạn.

Cách xử lý hiệu quả là đọc error type và nội dung error reason, đối chiếu node phát sinh với breaker, thread pool và indexing pressure metrics, sau đó giảm đúng loại tải gây nghẽn. Retry có kiểm soát giúp xử lý lỗi tạm thời, nhưng retry dồn dập hoặc tăng queue/breaker limit thiếu căn cứ có thể làm cluster quá tải nặng hơn.

Bài này thuộc module DATABASE_ENGINE_SEARCH_ELASTICSEARCH, chương “Quan sát và xử lý lỗi”, tập trung vào ba biểu hiện thường gặp: circuit_breaking_exception, es_rejected_execution_exception và HTTP 429.

## 1. Phân biệt ba biểu hiện lỗi

| Biểu hiện | Ý nghĩa | Nguồn cần kiểm tra đầu tiên |
|---|---|---|
| circuit_breaking_exception | Một thao tác dự kiến dùng quá nhiều JVM heap theo bộ nhớ mà breaker theo dõi | Node Stats breakers, heap và loại breaker |
| es_rejected_execution_exception | Một tác vụ bị từ chối khi thread pool hoặc cơ chế indexing pressure không thể nhận thêm tải | Thread pool queue/rejected, indexing pressure |
| HTTP 429 Too Many Requests | Mã HTTP biểu thị request bị từ chối | Body response, error type, node/log và nơi phát sinh response |

Một circuit_breaking_exception thường được trả về với HTTP 429. es_rejected_execution_exception cũng thường được trả về với HTTP 429. Vì vậy, không nên viết logic xử lý chỉ dựa vào status code; cần đọc loại lỗi và nội dung nguyên nhân.

Một số hệ thống còn có proxy, load balancer hoặc dịch vụ quản lý đứng trước Elasticsearch. Nếu response không có cấu trúc lỗi Elasticsearch quen thuộc, hãy kiểm tra gateway, request ID và log ở lớp đó trước khi kết luận node Elasticsearch đã từ chối request.

~~~mermaid
flowchart TD
    A["Client nhận HTTP 429"] --> B{"Đọc error.type và error.reason"}
    B -->|"circuit_breaking_exception"| C["Kiểm tra breaker và JVM heap"]
    B -->|"es_rejected_execution_exception"| D{"Xác định nguồn rejection"}
    D -->|"queue đầy"| E["Kiểm tra thread pool"]
    D -->|"indexing pressure"| F["Kiểm tra coordinating / primary / replica"]
    B -->|"Không có kiểu lỗi Elasticsearch"| G["Kiểm tra proxy, gateway hoặc rate limit"]
    C --> H["Giảm bộ nhớ mỗi request và concurrency"]
    E --> I["Giảm burst, xử lý task chậm, cân bằng tải"]
    F --> J["Giảm bulk/concurrency và backpressure"]
    G --> K["Đối chiếu log và giới hạn ở lớp gateway"]
~~~

## 2. Đọc response và lưu bằng chứng trước khi xử lý

Trong lúc xảy ra lỗi, cần giữ lại một mẫu response nguyên vẹn cùng thời điểm và request liên quan. Tối thiểu hãy ghi:

- HTTP status, error.type, error.reason, root_cause và caused_by nếu có.
- Endpoint, index/data stream, loại thao tác (search, bulk, index, update, aggregation) và kích thước request.
- Thời điểm xảy ra, node hoặc shard được nêu trong lỗi, correlation/request ID nếu có.
- Số lần retry, số thao tác thành công và thất bại trong cùng cửa sổ.
- Phiên bản Elasticsearch và thay đổi workload/cấu hình gần thời điểm lỗi.

Ví dụ lỗi circuit breaker:

~~~json
{
  "error": {
    "root_cause": [
      {
        "type": "circuit_breaking_exception",
        "reason": "[parent] Data too large, data for [<http_request>] would be [123848638/118.1mb], which is larger than the limit of [123273216/117.5mb], real usage: [120182112/114.6mb], new bytes reserved: [3666526/3.4mb]"
      }
    ],
    "type": "circuit_breaking_exception",
    "reason": "[parent] Data too large",
    "bytes_wanted": 123848638,
    "bytes_limit": 123273216
  },
  "status": 429
}
~~~

Các trường bytes_wanted và bytes_limit cho biết lượng bộ nhớ dự kiến và giới hạn mà breaker áp dụng. Phần reason thường nêu tên breaker, loại request và lượng bộ nhớ ước tính. Dùng những thông tin này để tìm request hoặc workload tạo áp lực.

Ví dụ lỗi rejected execution:

~~~json
{
  "error": {
    "type": "es_rejected_execution_exception",
    "reason": "rejected execution of org.elasticsearch.common.util.concurrent.TimedRunnable on QueueResizingEsThreadPoolExecutor[name = node-a/search, ...]"
  },
  "status": 429
}
~~~

Tên pool như search trong reason giúp khoanh vùng loại công việc. Với indexing pressure, reason có thể mô tả coordinating, primary hoặc replica operation cùng các byte đang được tính vào áp lực ghi.

**Không xóa log, restart node hoặc thay breaker limit trước khi thu thập snapshot metrics.** Counter và dấu vết của sự cố có thể mất hoặc khó đối chiếu sau khi node khởi động lại.

## 3. Chẩn đoán circuit breaker

### Circuit breaker bảo vệ điều gì?

Elasticsearch dùng circuit breaker để ngăn một thao tác tiếp tục khi lượng bộ nhớ dự kiến vượt giới hạn. Một số breaker theo dõi các nhóm sử dụng khác nhau:

| Breaker | Phạm vi bảo vệ | Ví dụ workload |
|---|---|---|
| Parent / total | Tổng bộ nhớ được breaker theo dõi ở cấp node | Nhiều request nặng chạy đồng thời |
| Request | Cấu trúc dữ liệu tạm của một request | Aggregation, query cần nhiều bộ nhớ |
| Fielddata | Bộ nhớ fielddata cache | Sort/aggregation trên field text có fielddata |
| In-flight requests | Request HTTP/transport đang được xử lý | Nhiều request lớn đồng thời |
| EQL sequence / ML / breaker chuyên biệt | Một số workload có yêu cầu bộ nhớ riêng | Sequence query hoặc model inference |

Parent breaker xem xét mức sử dụng tổng thể. Trong cấu hình mặc định hiện hành, khi indices.breaker.total.use_real_memory là true, parent breaker dùng ngưỡng mặc định 95% JVM heap. Nếu dùng cách tính theo reservation thay vì real memory, giá trị mặc định được tài liệu cấu hình mô tả là 70%. Hãy xác nhận setting và phiên bản cụ thể của cluster.

Các giá trị mặc định phổ biến được tài liệu Elasticsearch hiện hành mô tả gồm:

| Setting | Giá trị mặc định tham khảo | Ý nghĩa |
|---|---:|---|
| indices.breaker.total.limit | 95% heap khi dùng real memory | Giới hạn parent breaker |
| indices.breaker.fielddata.limit | 40% heap | Giới hạn fielddata |
| indices.breaker.request.limit | 60% heap | Giới hạn cấu trúc request |
| network.breaker.inflight_requests.limit | 100% heap | Giới hạn in-flight request, vẫn chịu giới hạn parent |

Các breaker có thể có cách ước lượng và phạm vi sử dụng khác nhau; không cộng các phần trăm trong bảng thành một ngân sách heap có thể sử dụng độc lập. Circuit breaker cũng không theo dõi mọi loại bộ nhớ và không bảo đảm loại bỏ hoàn toàn nguy cơ OutOfMemoryError.

### Kiểm tra breaker statistics

Lấy số liệu trên toàn bộ node:

~~~http
GET /_nodes/stats/breaker
~~~

Hoặc chỉ lấy phần breaker để giảm kích thước response:

~~~http
GET /_nodes/stats?filter_path=nodes.*.breakers
~~~

Mỗi breaker có các trường quan trọng như:

- estimated_size_in_bytes: lượng bộ nhớ được ước lượng đang sử dụng.
- limit_size_in_bytes: giới hạn của breaker.
- tripped: số lần breaker đã kích hoạt kể từ khi node khởi động.
- overhead: hệ số nhân dùng trong ước lượng.

tripped là counter tích lũy. Hãy lấy hai snapshot và tính delta trong cửa sổ sự cố; giá trị lớn từ lâu không có nghĩa breaker vẫn đang trip ở thời điểm hiện tại.

Từ Elasticsearch 9.3 trở lên, có thể dùng API CAT riêng để xem nhanh:

~~~http
GET /_cat/circuit_breaker?v
~~~

Ở phiên bản thấp hơn, sử dụng Node Stats API.

### Đối chiếu với heap và tải node

~~~http
GET /_cat/nodes?v&h=name,ip,node.role,cpu,heap.percent,ram.percent,load_1m
GET /_nodes/stats/jvm
GET /_nodes/hot_threads
~~~

Tìm các dấu hiệu:

- Heap thường xuyên cao và tăng nhanh trong giờ có lỗi.
- Một node có heap hoặc CPU cao hơn hẳn các node cùng vai trò.
- Hot threads liên tục cho thấy aggregation, search, script hoặc indexing đang tiêu tốn CPU.
- Nhiều request lớn cùng chạy trên một coordinating node.
- GC thường xuyên hoặc thời gian GC tăng cùng lúc với breaker trip.

Tài liệu Elastic khuyến nghị xử lý memory pressure khi heap usage duy trì trên khoảng 85%, trước khi parent breaker mặc định có thể kích hoạt ở ngưỡng cao hơn. Đây là tín hiệu vận hành để điều tra, không phải ngưỡng bảo đảm mọi cluster đều an toàn.

### Xác định breaker nào bị kích hoạt

- **Parent breaker:** thường là tổng áp lực heap từ nhiều hoạt động. Kiểm tra concurrency, request nặng, cache và heap pressure toàn node.
- **Request breaker:** xem aggregation, cardinality, bucket count, query phức tạp, kích thước kết quả và số request đồng thời.
- **Fielddata breaker:** kiểm tra fielddata trên trường text, đặc biệt khi cardinality cao.
- **In-flight requests breaker:** xem kích thước HTTP/transport payload và số request lớn đang chạy đồng thời.

## 4. Khắc phục circuit_breaking_exception theo nguyên nhân

### Aggregation hoặc query tiêu tốn nhiều bộ nhớ

Aggregation trên field cardinality cao, nhiều bucket hoặc khoảng thời gian lớn có thể tạo cấu trúc tạm rất lớn. Cách xử lý:

- Giảm phạm vi thời gian bằng filter trước aggregation.
- Chỉ truy vấn các field thực sự cần thiết.
- Giảm số bucket, kích thước terms.size và số bucket lồng nhau.
- Dùng composite aggregation để phân trang qua các bucket lớn thay vì yêu cầu tất cả cùng lúc.
- Chia workload lớn thành các request nhỏ có giới hạn concurrency.
- Cân nhắc materialize hoặc tính trước số liệu thường xuyên được truy vấn.

Ví dụ, thay vì truy vấn toàn bộ dữ liệu nhiều tháng cùng lúc, hãy giới hạn theo khoảng thời gian và số bucket:

~~~http
POST /orders/_search
{
  "size": 0,
  "query": {
    "range": {
      "@timestamp": {
        "gte": "2026-11-01T00:00:00Z",
        "lt": "2026-11-08T00:00:00Z"
      }
    }
  },
  "aggs": {
    "by_status": {
      "terms": {
        "field": "status.keyword",
        "size": 20
      }
    }
  }
}
~~~

Ví dụ này giới hạn cửa sổ dữ liệu và số bucket. Giá trị phù hợp phải dựa trên cardinality thực tế và yêu cầu nghiệp vụ.

### Fielddata breaker

Fielddata trên trường text có thể sử dụng nhiều heap, nhất là khi trường có nhiều token hoặc cardinality cao. Với trường cần sort hoặc aggregation, thường nên dùng multi-field kiểu keyword có doc values.

Ví dụ mapping:

~~~http
PUT /products
{
  "mappings": {
    "properties": {
      "description": {
        "type": "text",
        "fields": {
          "keyword": {
            "type": "keyword"
          }
        }
      }
    }
  }
}
~~~

Truy vấn aggregation trên description.keyword:

~~~http
POST /products/_search
{
  "size": 0,
  "aggs": {
    "by_description": {
      "terms": {
        "field": "description.keyword",
        "size": 20
      }
    }
  }
}
~~~

Nếu index cũ chưa có multi-field, thêm mapping không tự tạo lại doc values cho các document đã tồn tại. Cần kế hoạch reindex hoặc cập nhật dữ liệu phù hợp.

Chỉ xóa fielddata cache như một biện pháp tình huống khi đã hiểu ảnh hưởng:

~~~http
POST /_cache/clear?fielddata=true
~~~

Thao tác này có thể ảnh hưởng các search đang dùng fielddata và cache sẽ phải được nạp lại. Không dùng nó như biện pháp xử lý định kỳ thay cho sửa mapping hoặc query.

### In-flight request breaker

Nếu request payload lớn hoặc có nhiều request lớn cùng lúc:

- Giảm kích thước batch trong Bulk API.
- Giảm số request đồng thời ở client.
- Tránh gửi source hoặc response field không cần thiết.
- Chia request lớn thành các phần có giới hạn.
- Dùng queue có giới hạn ở ứng dụng và backpressure khi queue đầy.

### Parent breaker và heap pressure toàn node

Nếu parent breaker trip do nhiều loại workload cộng dồn, hãy xác định node nào bị áp lực và request nào cùng chạy. Giảm concurrency, tối ưu request nặng, kiểm tra fielddata/cache và phân bố shard. Nếu heap không đủ cho workload hợp lý sau khi tối ưu, đánh giá lại heap sizing và tài nguyên RAM của node theo hướng dẫn vận hành Elasticsearch.

Không tăng indices.breaker.total.limit hoặc child breaker limit chỉ để che lỗi. Tăng giới hạn có thể cho phép request chiếm thêm heap và làm node tiến gần OutOfMemoryError. Thay đổi breaker chỉ nên được thực hiện khi đã hiểu rõ ngân sách bộ nhớ, thử nghiệm trong môi trường phù hợp và có kế hoạch rollback.

## 5. Chẩn đoán rejected execution

### Thread pool và queue hoạt động ra sao?

Mỗi node có các thread pool cho các nhóm công việc. Khi thread đang bận, task có thể chờ trong queue. Nếu pool và queue đều không thể nhận thêm task, Elasticsearch từ chối tác vụ.

~~~text
Request đến
    |
    v
Thread pool còn worker rảnh?
    | Có
    +------> Thực thi task
    |
    Không
    v
Queue còn chỗ?
    | Có
    +------> Đưa task vào queue
    |
    Không
    v
Reject task -> es_rejected_execution_exception
~~~

Các pool thường cần xem gồm search, write và write_coordination. Tên pool và cách phân chia công việc thay đổi theo phiên bản. Trong Elasticsearch 9.x hiện hành, write_coordination xử lý điều phối Bulk request; write xử lý write operations và ingest processors. Elasticsearch 9.0 và các bản cũ hơn còn dùng write cho bulk requests. Hãy đọc pool name từ response và CAT API của chính cluster thay vì giả định một tên pool cho mọi phiên bản.

### Kiểm tra thread pool

~~~http
GET /_cat/thread_pool?v&s=node_name,name&h=node_name,name,active,queue,queue_size,rejected,completed
~~~

Hoặc dùng Node Stats:

~~~http
GET /_nodes/stats/thread_pool
~~~

Ý nghĩa:

| Field | Loại số liệu | Cách đọc |
|---|---|---|
| active | Ảnh chụp tại thời điểm truy vấn | Số worker đang thực thi |
| queue | Ảnh chụp tại thời điểm truy vấn | Số task đang chờ |
| queue_size | Cấu hình/giới hạn tại thời điểm truy vấn | Số task tối đa queue có thể giữ |
| rejected | Counter tích lũy | Tổng task đã bị từ chối từ khi node khởi động |
| completed | Counter tích lũy | Tổng task hoàn tất từ khi node khởi động |

Lấy hai snapshot cách nhau một khoảng thời gian rồi tính:

~~~text
rejected_delta = rejected_end - rejected_start
completed_delta = completed_end - completed_start
rejection_ratio = rejected_delta / (rejected_delta + completed_delta)
~~~

Chỉ dùng công thức tỷ lệ khi hai counter được lấy từ cùng node và cùng thread pool, không có reset/restart giữa hai snapshot. Đây là tỷ lệ task được hoàn tất hoặc bị từ chối trong cửa sổ quan sát, không phải tỷ lệ document lỗi ở ứng dụng.

Queue tăng liên tục cho thấy tốc độ task đến lớn hơn tốc độ xử lý trong một khoảng thời gian. Một snapshot queue bằng 0 không chứng minh trước đó không có backlog; hãy theo dõi chuỗi số liệu theo thời gian.

### Tìm nguyên nhân queue bị đầy

~~~http
GET /_nodes/hot_threads
GET /_cat/nodes?v&s=cpu:desc
GET /_tasks?detailed=true&human=true
GET /_cat/pending_tasks?v
GET /_cat/shards?v
~~~

Đối chiếu các khả năng:

- CPU cao hoặc hot threads kéo dài: query, aggregation, script hoặc ingest processor tiêu tốn CPU.
- Một node có queue/rejected cao hơn nhiều node khác: hot spot, routing lệch hoặc shard phân bố không đều.
- Search pool bị reject: query đắt, fan-out nhiều shard, fetch response lớn hoặc search concurrency quá cao.
- Write pool bị reject: indexing rate vượt khả năng xử lý, ingest pipeline nặng hoặc nhiều bulk request cùng lúc.
- Write coordination bị reject: quá nhiều Bulk request đồng thời hoặc batch/coordinating workload quá lớn.
- Pending cluster tasks tăng: cluster state update hoặc tác vụ quản trị đang bị chậm.
- Recovery, relocation hoặc CCR cùng chạy: hoạt động nền tranh CPU, disk và network với traffic ứng dụng.

Dùng các bộ lọc task write hoặc search trong Task Management API để tìm task dài. Nếu task được đánh dấu cancellable và không còn giá trị, có thể cân nhắc hủy sau khi xác nhận tác động nghiệp vụ.

## 6. Indexing pressure và rejection ở giai đoạn ghi

Indexing pressure là cơ chế theo dõi lượng bộ nhớ gắn với các indexing request còn đang xử lý. Một request ghi có các giai đoạn:

1. **Coordinating:** node nhận request và chuẩn bị gửi thao tác đến primary shard.
2. **Primary:** primary shard thực hiện ghi và chuẩn bị replication.
3. **Replica:** các replica shard nhận và áp dụng thao tác.

Các giai đoạn có thể chạy trên nhiều node. Một node có thể từ chối công việc ở coordinating/primary khi lượng byte indexing còn outstanding vượt giới hạn. Ở replica stage, giới hạn rejection có ngưỡng riêng; cơ chế này giúp node ưu tiên hoàn tất các replica operation đang tồn tại.

Setting indexing_pressure.memory.limit mặc định là 10% heap theo tài liệu cấu hình hiện hành. Không nên tăng giới hạn chỉ vì nhìn thấy rejection; indexing còn cần bộ nhớ cho buffer, listener và các thành phần khác của Elasticsearch.

### Đọc indexing pressure stats

~~~http
GET /_nodes/stats/indexing_pressure
~~~

Có thể lọc phần liên quan:

~~~http
GET /_nodes/stats?filter_path=nodes.*.indexing_pressure
~~~

Theo dõi số byte đang outstanding và các counter rejection theo coordinating, primary, replica và tổng. Counter là tích lũy từ khi node khởi động, vì vậy tính delta giữa các snapshot.

Ví dụ lỗi từ indexing pressure:

~~~json
{
  "error": {
    "type": "es_rejected_execution_exception",
    "reason": "rejected execution of coordinating operation [coordinating_and_primary_bytes=..., replica_bytes=..., all_bytes=..., max_coordinating_and_primary_bytes=...]"
  },
  "status": 429
}
~~~

Reason nêu rõ loại operation và byte đang được tính. Nếu lỗi tập trung ở coordinating/primary, kiểm tra batch size, số bulk request đồng thời và node nhận request. Nếu replica pressure tăng, kiểm tra tốc độ replication, node replica chậm, disk/network và recovery.

### Biện pháp giảm indexing pressure

- Giảm số document và byte trong mỗi Bulk request.
- Giảm concurrency và dùng bounded queue phía ứng dụng.
- Điều chỉnh tốc độ producer theo thời gian phản hồi và tỷ lệ 429.
- Tối ưu ingest pipeline, đặc biệt processor gọi dịch vụ ngoài hoặc inference.
- Kiểm tra node nóng, shard routing và replica có tốc độ ghi chậm.
- Tránh chạy recovery, reindex, CCR và ingest burst cùng lúc nếu tài nguyên không đủ.
- Đánh giá thêm năng lực node sau khi đã xác định bottleneck là compute, heap, disk hay network.

Một bulk batch lớn có thể giữ bộ nhớ ở nhiều giai đoạn cho tới khi các bước downstream hoàn tất. Vì vậy, giảm số request nhưng tăng batch quá lớn không phải lúc nào cũng giảm áp lực; hãy benchmark cả kích thước payload và concurrency.

## 7. Xử lý HTTP 429 trong Bulk API

Bulk API có thể trả HTTP 200 nhưng một số item bên trong vẫn thất bại. Ứng dụng phải kiểm tra trường errors và từng kết quả trong items.

Ví dụ response một batch có item thành công, item bị từ chối và item lỗi mapping:

~~~json
{
  "took": 18,
  "errors": true,
  "items": [
    {
      "index": {
        "_id": "order-101",
        "status": 201
      }
    },
    {
      "index": {
        "_id": "order-102",
        "status": 429,
        "error": {
          "type": "es_rejected_execution_exception",
          "reason": "rejected execution"
        }
      }
    },
    {
      "index": {
        "_id": "order-103",
        "status": 400,
        "error": {
          "type": "mapper_parsing_exception",
          "reason": "failed to parse field"
        }
      }
    }
  ]
}
~~~

Cách xử lý:

- Item 2xx: ghi nhận thành công.
- Item 429: có thể retry có backoff vì đây thường là lỗi quá tải tạm thời.
- Item 400: sửa mapping hoặc payload; retry nguyên dữ liệu thường không giải quyết được.
- Item 409: xử lý theo semantics conflict/versioning của ứng dụng.
- Lỗi 5xx hoặc network timeout: xác định request đã được xử lý đến đâu trước khi retry để tránh ghi trùng.

Không retry cả batch nếu chỉ một vài item thất bại. Giữ lại action/source của các item lỗi và retry riêng chúng. Nếu request timeout, client có thể không biết server đã hoàn tất một phần hay toàn bộ; dùng document ID ổn định và semantics ghi phù hợp để kiểm soát tính lặp.

### Exponential backoff và jitter

Retry ngay lập tức làm tăng tải đúng lúc cluster đang quá tải. Dùng exponential backoff có jitter và giới hạn số lần thử:

~~~text
base_delay = 200 milliseconds
max_delay = 30 seconds

for attempt in 0..max_attempts:
    send request or failed bulk items

    if success:
        stop

    if error is permanent:
        send to failure handling
        stop

    if error is 429 or transient 503:
        delay_cap = min(max_delay, base_delay * 2^attempt)
        wait random(0, delay_cap)
        retry only failed operations
~~~

Các giá trị trong ví dụ là điểm bắt đầu để thiết kế, không phải thông số bắt buộc. Chọn số lần retry, delay cap và queue retention theo latency budget, throughput và khả năng lưu dữ liệu chờ của ứng dụng.

Đảm bảo retry không tạo tác dụng phụ lặp:

- Dùng document ID ổn định cho thao tác index khi phù hợp.
- Với thao tác create, xử lý conflict nếu lần thử trước có thể đã thành công.
- Với scripted update tăng số lượng hoặc cộng tiền, kiểm tra tính idempotent trước khi retry.
- Với optimistic concurrency control, xử lý conflict bằng cách đọc lại phiên bản và áp dụng logic nghiệp vụ.
- Lưu riêng item không thể retry để điều tra hoặc xử lý bằng dead-letter queue.

## 8. Quy trình xử lý sự cố theo từng bước

### Bước 1: Xác định phạm vi

Xác định 429 xảy ra với search, bulk, index, update, inference hay request quản trị. Kiểm tra lỗi trên một node hay nhiều node, một index hay nhiều index, xảy ra liên tục hay chỉ theo burst.

### Bước 2: Phân loại lỗi

- circuit_breaking_exception: đi theo nhánh breaker và memory pressure.
- es_rejected_execution_exception: kiểm tra thread pool, indexing pressure và reason cụ thể.
- HTTP 429 không có error type Elasticsearch: kiểm tra gateway hoặc rate limit bên ngoài.

### Bước 3: Chụp metrics đồng thời

~~~http
GET /_cat/nodes?v&h=name,node.role,cpu,heap.percent,ram.percent,load_1m
GET /_cat/thread_pool?v&h=node_name,name,active,queue,queue_size,rejected,completed
GET /_nodes/stats/breaker
GET /_nodes/stats/indexing_pressure
GET /_nodes/hot_threads
GET /_tasks?detailed=true&human=true
~~~

Ghi timestamp và lấy lại sau một khoảng thời gian ngắn để so sánh delta counter. Không chỉ xem một snapshot.

### Bước 4: Giảm tải có kiểm soát

- Hạ concurrency ở client hoặc producer.
- Giảm bulk byte size và search response size.
- Tạm dừng job reindex, backfill, aggregation hoặc batch không khẩn cấp nếu chúng đang chiếm tài nguyên.
- Bật retry backoff với jitter và queue hữu hạn.
- Giữ lại request lỗi để phân tích, không loại bỏ dữ liệu đầu vào.

### Bước 5: Xử lý bottleneck

Dựa trên số liệu, tối ưu query, mapping, pipeline, shard routing hoặc cân bằng workload. Nếu node thực sự thiếu năng lực, đánh giá tăng tài nguyên hoặc thêm node đúng data tier. Sau thay đổi, chạy lại workload đại diện để xác nhận queue, breaker và latency đã ổn định.

### Bước 6: Xác nhận phục hồi

Theo dõi ít nhất các cửa sổ liên tiếp:

- Không còn rejection mới hoặc rejection rate giảm về mức mục tiêu.
- Queue không tiếp tục tăng và có thể trở về mức nền.
- Heap, GC, CPU, disk và network ổn định.
- Search/write latency trở lại SLO.
- Client retry queue được xử lý hết mà không tạo duplicate hoặc mất dữ liệu.

## 9. Ma trận triệu chứng và hướng xử lý

| Triệu chứng | Nguyên nhân có thể | Việc cần làm |
|---|---|---|
| Parent breaker trip trên một node | Heap pressure hoặc nhiều request nặng đồng thời | Xác định request, concurrency, heap/GC và shard placement |
| Request breaker trip khi aggregation | Nhiều bucket, cardinality cao, cửa sổ dữ liệu lớn | Giới hạn bucket, filter, composite aggregation, giảm song song |
| Fielddata breaker trip | Sort/aggregation trên text field dùng fielddata | Dùng keyword/doc values, xem lại mapping và reindex |
| In-flight breaker trip | Payload lớn hoặc nhiều request lớn cùng lúc | Giảm batch bytes và số request đồng thời |
| Search queue/rejected tăng | Query đắt, fan-out lớn, CPU bão hòa | Optimize query, giảm concurrency, kiểm tra hot threads |
| Write queue/rejected tăng | Ingest rate vượt năng lực xử lý | Giảm producer rate, bulk size, pipeline cost |
| Write coordination rejected | Bulk coordination quá tải | Giảm số bulk request đồng thời, điều chỉnh batch |
| Indexing pressure rejection | Nhiều byte ghi còn outstanding, replica chậm | Giảm tải ghi, kiểm tra primary/replica, disk/network |
| Chỉ một node bị 429 | Hot shard, routing lệch hoặc node yếu | So sánh node stats, shard allocation và workload |
| 429 xuất hiện ở gateway, không có error type ES | Rate limit hoặc proxy overload | Kiểm tra gateway log, quota và upstream health |

## 10. Những cách xử lý dễ làm sự cố nặng hơn

- **Retry không giới hạn hoặc retry tức thì:** làm tăng request rate khi cluster đã quá tải.
- **Tăng thread pool queue_size ngay lập tức:** giữ nhiều task chờ hơn, tăng latency và có thể tăng áp lực bộ nhớ.
- **Tăng số thread tùy tiện:** thêm cạnh tranh CPU và context switching; không làm CPU hoặc disk có thêm năng lực.
- **Tăng breaker limit để hết 429:** có thể biến lỗi được bảo vệ thành OutOfMemoryError.
- **Tăng indexing pressure limit mà chưa hiểu workload:** lấy thêm bộ nhớ của các thành phần khác và có thể làm node mất ổn định.
- **Restart node ngay khi có breaker trip:** có thể làm mất bằng chứng, gây recovery/rebalance và tạo thêm tải cho các node còn lại.
- **Clear toàn bộ cache theo phản xạ:** có thể làm search chậm hơn khi cache phải nạp lại.
- **Retry cả Bulk request khi chỉ một số item thất bại:** có thể ghi lại item đã thành công hoặc gây conflict.
- **Chỉ nhìn HTTP status:** bỏ qua nguyên nhân chi tiết trong error body và item response.

Thread pool và breaker được thiết kế để bảo vệ node. Khi xuất hiện rejection, hãy xem đó là tín hiệu cần điều chỉnh tốc độ hoặc chi phí workload, sau đó mới cân nhắc thay đổi tài nguyên.

## 11. Checklist vận hành

- [ ] Thu thập response body, error type, reason, timestamp và request ID.
- [ ] Phân biệt circuit breaker, thread pool rejection, indexing pressure và gateway 429.
- [ ] Lấy breaker stats và heap/GC theo từng node.
- [ ] Lấy thread pool queue, active, rejected và completed theo từng node/pool.
- [ ] Tính delta counter thay vì kết luận từ số tích lũy.
- [ ] Kiểm tra indexing pressure khi lỗi liên quan đến coordinating/primary/replica operation.
- [ ] Kiểm tra hot threads, long-running tasks và shard hot spot.
- [ ] Giảm bulk bytes, query memory và concurrency theo đúng nguyên nhân.
- [ ] Dùng exponential backoff có jitter và giới hạn retry.
- [ ] Retry riêng item thất bại; giữ nguyên dữ liệu và xử lý lỗi vĩnh viễn riêng.
- [ ] Không tăng breaker/thread pool/pressure limit khi chưa có bằng chứng và kế hoạch kiểm thử.
- [ ] Xác nhận queue, latency, heap, error rate và retry backlog trở về mục tiêu.
- [ ] Ghi lại nguyên nhân gốc, biện pháp và ngưỡng cảnh báo để ngăn tái diễn.

## Tài liệu tham khảo

- [Elastic: Circuit breaker errors in Elasticsearch](https://www.elastic.co/docs/troubleshoot/elasticsearch/circuit-breaker-errors)
- [Elastic: Circuit breaker settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/circuit-breaker-settings)
- [Elastic: Rejected requests](https://www.elastic.co/docs/troubleshoot/elasticsearch/rejected-requests)
- [Elastic: Task queue backlog](https://www.elastic.co/docs/troubleshoot/elasticsearch/task-queue-backlog)
- [Elastic: Thread pool settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/thread-pool-settings)
- [Elastic: Indexing pressure settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/indexing-pressure-settings)
- [Elastic API: Get node statistics](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-nodes-stats)
- [Elastic API: Get thread pool statistics](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cat-thread-pool)

