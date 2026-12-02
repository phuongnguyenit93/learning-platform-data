# Xác định SLO, độ trễ p95/p99 và tải tìm kiếm thực tế

Tối ưu Elasticsearch bắt đầu bằng việc xác định **dịch vụ tìm kiếm cần đáp ứng điều gì, ở tải nào và đo bằng cách nào**. Một truy vấn chạy nhanh trong Dev Tools chưa chứng minh hệ thống đáp ứng production. Khi có nhiều request đồng thời, dữ liệu lớn, shard fan-out, cache lạnh, aggregation và indexing chạy cùng lúc, độ trễ của một phần nhỏ request có thể tăng mạnh dù độ trễ trung bình vẫn đẹp.

Bài học thuộc chương **Tối ưu tìm kiếm** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Nội dung hướng dẫn xác định SLI/SLO cho search API, đọc p50/p95/p99, phân biệt thời gian phía client với `took` của Elasticsearch, mô tả workload thật, thu thập số liệu node/index, theo dõi queue/rejection, xây dựng benchmark có tải ổn định và dùng kết quả để ra quyết định tối ưu.

Mục tiêu là tạo được một đường cơ sở có thể lặp lại: **SLO rõ ràng → workload đại diện → phép đo đáng tin → tìm nút thắt → thay đổi có kiểm soát → đo lại**. Khi chưa có đường cơ sở, việc tăng shard, replica, heap hoặc thread pool thường chỉ chuyển vấn đề sang một tài nguyên khác.

## 1. Vì sao phải xác định SLO trước khi tối ưu?

Elasticsearch có thể trả lời một truy vấn trong vài mili giây ở môi trường thử nghiệm nhưng chậm hàng trăm mili giây khi chạy đồng thời với hàng trăm request. Hai kết quả không mâu thuẫn: chúng mô tả hai workload khác nhau.

Nếu chỉ nói “search phải nhanh”, nhóm phát triển và vận hành không có tiêu chí chung để đánh giá. Cần cụ thể hóa:

- Người dùng gọi endpoint nào và nhận kết quả nào?
- Bao nhiêu request mỗi giây ở giờ bình thường và giờ cao điểm?
- Tỷ lệ truy vấn đơn giản, truy vấn nhiều điều kiện, aggregation và autocomplete là bao nhiêu?
- p95 và p99 tối đa được phép là bao nhiêu?
- Bao nhiêu lỗi, timeout hoặc HTTP 429 được chấp nhận?
- Mốc đo nằm ở ứng dụng, gateway hay Elasticsearch?
- SLO được đánh giá trong cửa sổ thời gian nào?

SLO làm rõ điều kiện thành công của dịch vụ. Workload làm rõ điều kiện tải mà hệ thống phải chịu. Percentile cho thấy phần đuôi độ trễ, nơi những request chậm nhất thường làm trải nghiệm người dùng xấu đi.

### 1.1. Đường đi của một search request

Một request từ trình duyệt hoặc service thường đi qua nhiều lớp:

~~~mermaid
flowchart LR
    U["Client"] --> G["API Gateway"]
    G --> A["Application"]
    A --> Q["Client queue / connection pool"]
    Q --> C["Elasticsearch coordinator"]
    C --> S["Shard query and fetch"]
    S --> C
    C --> A
    A --> G
    G --> U
~~~

Độ trễ người dùng quan sát được có thể gồm:

- Thời gian mạng từ client đến gateway và quay lại.
- Thời gian chờ ở gateway, application queue hoặc connection pool.
- Thời gian ứng dụng xác thực, tạo Query DSL và serialize request.
- Thời gian Elasticsearch tiếp nhận, xếp hàng và xử lý search.
- Thời gian các shard thực thi query/fetch.
- Thời gian coordinator gộp kết quả và serialize response.
- Thời gian ứng dụng chuyển đổi kết quả và trả response.

Nếu SLO được định nghĩa ở API mà dashboard chỉ đo `took` từ Elasticsearch, hai bên đang đo hai đại lượng khác nhau.

## 2. SLI, SLO và SLA

Ba thuật ngữ có quan hệ nhưng không đồng nghĩa:

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| SLI (Service Level Indicator) | Chỉ số đo chất lượng thực tế | Tỷ lệ request search hoàn thành dưới 200 ms |
| SLO (Service Level Objective) | Mục tiêu đặt cho SLI trong một cửa sổ | Ít nhất 95% request search dưới 200 ms trong 30 ngày |
| SLA (Service Level Agreement) | Cam kết dịch vụ với khách hàng, có thể kèm hệ quả thương mại | Cam kết availability và điều khoản service credit |

SLO thường là mục tiêu nội bộ để điều hành sản phẩm và kỹ thuật. SLA là cam kết chính thức; không nên tự động biến mọi SLO nội bộ thành SLA.

### 2.1. Chọn SLI phù hợp cho search

Một search API thường cần ít nhất các nhóm SLI sau:

| Nhóm | SLI có thể đo | Điều cần phản ánh |
| --- | --- | --- |
| Latency | p50, p95, p99 client-side | Thời gian người dùng chờ |
| Availability | Tỷ lệ request thành công | Dịch vụ có trả kết quả hay không |
| Correctness | Tỷ lệ kết quả hợp lệ theo kiểm tra nghiệp vụ | Kết quả có đáp ứng hợp đồng API không |
| Saturation | Queue, active tasks, CPU, heap, breaker | Hệ thống còn dư địa chịu tải không |
| Throughput | Request/second và số query theo loại | Hệ thống đang phục vụ bao nhiêu công việc |
| Rejection | HTTP 429, search thread-pool rejected | Tải vượt khả năng tiếp nhận hay không |

Không phải mọi metric đều là SLI người dùng. CPU, heap và queue thường là tín hiệu chẩn đoán hoặc cảnh báo sớm; latency, availability và correctness gần với chất lượng dịch vụ hơn.

### 2.2. Định nghĩa request nào được tính

Trước khi tính SLI, hãy định nghĩa mẫu số và mẫu số thành công:

- Request nào thuộc search service?
- Health check, warm-up và internal maintenance có được tính không?
- Client retry có được tính thành một request hay một logical operation?
- HTTP 4xx do input không hợp lệ có tính là lỗi dịch vụ không?
- HTTP 429, timeout, shard failure và partial result được phân loại ra sao?
- Request bị hủy khi người dùng đổi trang có tính vào latency không?

Ví dụ, với API tìm kiếm sản phẩm, có thể tính request hợp lệ từ gateway đến response cuối cùng. Request 400 do người dùng gửi sai cú pháp được tách khỏi lỗi hệ thống; request 429, 5xx và timeout được tính là request không thành công. Nếu search trả HTTP 200 nhưng có shard failure và API yêu cầu dữ liệu đầy đủ, ứng dụng nên phân loại kết quả đó là partial/failure theo hợp đồng nghiệp vụ.

### 2.3. Ví dụ một SLO có thể kiểm chứng

Giả sử API `GET /catalog/search` có mục tiêu ban đầu:

| SLI | SLO ví dụ | Cửa sổ |
| --- | --- | --- |
| Latency p95 | ≤ 180 ms | 30 ngày |
| Latency p99 | ≤ 450 ms | 30 ngày |
| Successful request ratio | ≥ 99,9% | 30 ngày |
| Search rejection | Theo dõi, không để tăng kéo dài | 5 phút và 1 giờ |

Đây chỉ là ví dụ minh họa, không phải ngưỡng mặc định cho Elasticsearch. Mức SLO phải xuất phát từ trải nghiệm người dùng, ngân sách hạ tầng, dependency và số liệu baseline. Nếu ứng dụng có endpoint autocomplete cần phản hồi rất nhanh và endpoint báo cáo aggregation có thể chờ lâu hơn, hãy định nghĩa SLO riêng cho từng nhóm request.

## 3. Hiểu p50, p95 và p99

Percentile mô tả phân phối latency. Với p95 = 180 ms, khoảng 95% request trong tập mẫu có latency không vượt quá 180 ms; 5% còn lại chậm hơn. Với p99 = 450 ms, khoảng 99% request không vượt quá 450 ms; 1% còn lại nằm ở phần đuôi chậm.

| Percentile | Cách đọc | Câu hỏi nó giúp trả lời |
| --- | --- | --- |
| p50 | Trung vị; một nửa request nhanh hơn hoặc bằng mốc này | Trải nghiệm của request điển hình ra sao? |
| p95 | 95% request nằm dưới hoặc bằng mốc này | Nhóm request chậm hơn bắt đầu ảnh hưởng ra sao? |
| p99 | 99% request nằm dưới hoặc bằng mốc này | Phần đuôi rất chậm có đang làm hỏng trải nghiệm không? |
| p99.9 | 99,9% request nằm dưới hoặc bằng mốc này | Có tail latency cực đoan không? |

### 3.1. Ví dụ đọc phân phối

Giả sử một cửa sổ có 10.000 request:

| Chỉ số | Giá trị |
| --- | ---: |
| p50 | 35 ms |
| p95 | 160 ms |
| p99 | 620 ms |
| p99.9 | 2.400 ms |
| Average | 78 ms |

Average 78 ms có vẻ ổn, nhưng p99 = 620 ms và p99.9 = 2.400 ms cho thấy một nhóm người dùng đang chờ lâu. Nếu chỉ nhìn average, nhóm request chậm bị che khuất bởi phần lớn request nhanh.

Khoảng cách giữa p50 và p99 cũng là tín hiệu. p50 ổn nhưng p99 tăng mạnh thường gợi ý một vấn đề chỉ xuất hiện trong điều kiện nhất định: query hiếm nhưng nặng, cache miss, shard nóng, queue backlog, GC, disk I/O hoặc fan-out lớn.

### 3.2. Percentile không phải average

Không tính p99 bằng cách lấy trung bình các p99 của nhiều node, nhiều route hoặc nhiều khoảng thời gian. Percentile không có tính chất cộng gộp như counter. Ví dụ p99 của hai nhóm có thể khác nhau rất xa; average của hai con số p99 không phải p99 của toàn bộ request.

Muốn gộp đúng, cần histogram bucket có thể cộng gộp hoặc tập quan sát latency đủ chi tiết. Với Prometheus histogram, có thể tính percentile từ tổng bucket theo các chiều cần thiết:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(search_request_duration_seconds_bucket[5m])
  )
)
~~~

Ví dụ p99:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, route) (
    rate(search_request_duration_seconds_bucket[5m])
  )
)
~~~

Tên metric và label là ví dụ; ứng dụng cần phát histogram phù hợp. Nếu hệ thống chỉ lưu summary percentile tính ở từng instance, không thể đơn giản cộng hoặc lấy trung bình percentile để tạo percentile toàn cụm.

### 3.3. Cần đủ mẫu để đọc p99

p99 là ước lượng từ phần 1% request chậm nhất. Nếu chỉ có 100 request trong cửa sổ, p99 gần như phụ thuộc một quan sát cuối. Nếu có 10.000 request, phần đuôi 1% có khoảng 100 quan sát, giúp kết quả ổn định hơn nhưng vẫn cần xem phân phối và biến động theo thời gian.

Quy tắc thực hành:

- Luôn hiển thị request count cùng percentile.
- Tránh diễn giải p99 từ cửa sổ có rất ít request.
- Với endpoint lưu lượng thấp, dùng cửa sổ dài hơn hoặc bổ sung phân tích từng request.
- Không dùng p99.9 khi số mẫu quá ít; con số rất cao có thể chỉ là một outlier.
- Giữ histogram bucket đủ mịn quanh ngưỡng SLO.

### 3.4. Theo dõi cả latency và số lượng request

Một dashboard có p99 giảm từ 500 ms xuống 100 ms nhưng traffic giảm từ 1.000 RPS xuống 10 RPS không chứng minh hệ thống đã tối ưu. Luôn đặt latency cạnh throughput, concurrency, error rate và tải node để hiểu bối cảnh.

## 4. Định nghĩa latency ở đúng ranh giới

Có nhiều loại thời gian cần phân biệt:

| Đại lượng | Đo ở đâu | Bao gồm |
| --- | --- | --- |
| Client end-to-end latency | Client hoặc API gateway | Mạng, queue, application, Elasticsearch và response |
| Application processing time | Ứng dụng | Thời gian xử lý nội bộ theo instrumentation |
| Elasticsearch `took` | Search response | Thời gian Elasticsearch báo đã xử lý request |
| Rally `service_time` | Load generator | Thời gian gửi request đến khi nhận response |
| Rally `latency` | Load generator | Có thể bao gồm cả thời gian chờ theo lịch phát request |
| Shard slow-log duration | Elasticsearch shard | Thời gian query hoặc fetch phase tại shard |
| Profile timings | Search Profile API | Thời gian chi tiết các thành phần query execution |

### 4.1. `took` không phải thời gian người dùng chờ

Search response có trường `took`, ví dụ:

~~~json
{
  "took": 42,
  "timed_out": false,
  "_shards": {
    "total": 8,
    "successful": 8,
    "skipped": 0,
    "failed": 0
  },
  "hits": {
    "total": {
      "value": 120,
      "relation": "eq"
    },
    "hits": []
  }
}
~~~

`42` là thời gian Elasticsearch báo đã xử lý request theo đồng hồ server, tính bằng milliseconds. Client còn phải gửi request qua mạng và nhận response; ứng dụng có thể còn chờ queue, xử lý JSON hoặc thực hiện logic bổ sung. Vì vậy client latency thường lớn hơn `took`, nhưng không nên giả định chênh lệch luôn cố định.

Rally cũng phân biệt `took`, `service_time` và `latency`. Trong throughput mode, request tiếp theo được phát ngay sau response nên latency và service time có thể trùng nhau. Với lịch phát request, latency còn phản ánh thời gian request phải chờ trước khi được phục vụ. Hãy đọc đúng định nghĩa metric của công cụ đang dùng.

### 4.2. Đo ở hai đầu

Nên đo đồng thời:

1. Client-side histogram để biết trải nghiệm API.
2. Elasticsearch `took` hoặc query log để biết thời gian server.
3. Shard-level slow log để xác định query/fetch chậm.
4. Queue và node metrics để phát hiện thời gian chờ hoặc tài nguyên bão hòa.

Nếu client latency tăng nhưng server duration không đổi, điều tra mạng, gateway, connection pool, app queue, retry và response processing. Nếu cả client latency và server duration cùng tăng, đi sâu vào Elasticsearch query, shard fan-out, queue, CPU, heap, disk và cache.

## 5. Mô tả tải tìm kiếm thực tế

Benchmark chỉ có giá trị khi phản ánh workload production. Không thể mô tả tải bằng một con số RPS duy nhất.

### 5.1. Lập danh mục query classes

Phân nhóm request theo chức năng và chi phí:

| Query class | Ví dụ | Đặc điểm cần ghi nhận |
| --- | --- | --- |
| Exact lookup | Tra cứu mã đơn hàng hoặc ID | Một document, filter theo keyword |
| Full-text search | Tìm tên sản phẩm hoặc bài viết | Analyzer, scoring, nhiều kết quả |
| Autocomplete | Gợi ý khi nhập ký tự | Request rất thường xuyên, yêu cầu latency thấp |
| Filtered listing | Lọc theo category, price, availability | Bool/filter, sort và pagination |
| Faceted search | Đếm category, brand, range giá | Aggregation và cardinality |
| Reporting | Tổng hợp theo thời gian hoặc nhóm | Nhiều bucket, dữ liệu lớn |
| Nested search | Tìm trong nested objects | Join-like work ở mức document |
| Vector/hybrid search | KNN kết hợp lexical query | Vector compute và candidate selection |
| Multi-index search | Tìm qua nhiều index hoặc data stream | Fan-out và coordinator merge |

Không gộp mọi query vào một nhãn `search`. Một endpoint autocomplete có thể chiếm phần lớn RPS nhưng chỉ truy vấn một prefix; endpoint báo cáo có thể rất ít request nhưng tiêu thụ phần lớn CPU.

### 5.2. Tỷ lệ query mix

Ví dụ workload catalog:

| Query class | Tỷ trọng request |
| --- | ---: |
| Full-text search | 35% |
| Filtered listing | 30% |
| Autocomplete | 20% |
| Faceted search | 10% |
| Product lookup | 5% |

Các tỷ trọng phải lấy từ log/trace production đã loại bỏ thông tin nhạy cảm, không tự chọn chỉ để benchmark dễ hơn. Nếu query mix thay đổi theo giờ hoặc chiến dịch, ghi lại các profile khác nhau.

### 5.3. Traffic pattern

Ghi nhận:

- RPS trung bình, p95 và peak theo phút.
- Burst ngắn trong vài giây hoặc vài phút.
- Số request đồng thời và thời gian giữ kết nối.
- Tính mùa vụ theo giờ, ngày, ngày lễ hoặc chiến dịch.
- Số client, tenant, user session và tỷ lệ cache hit.
- Retry rate và timeout của client.
- Tỷ lệ request bị hủy khi người dùng chuyển trang.

Một workload 500 RPS ổn định khác với workload trung bình 100 RPS nhưng tăng vọt lên 1.000 RPS trong 20 giây.

### 5.4. Kích thước request và response

Với mỗi query class, lưu các đặc điểm:

- Kích thước JSON request.
- Số field trả về và `_source` filtering.
- `size`, `from`, `search_after` hoặc PIT.
- Số lượng aggregation và bucket.
- Sort field và chiều sort.
- `track_total_hits` và yêu cầu đếm chính xác.
- Highlight, suggest, script hoặc runtime fields.
- Kích thước response trung vị và phần đuôi.
- Số index, shard và data stream được truy vấn.

Một request trả 10 hit nhỏ khác đáng kể request trả 500 hit với `_source` lớn.

### 5.5. Dữ liệu và topology

Benchmark phải gần với dữ liệu thật về:

- Tổng số document và dung lượng primary data.
- Số primary shard, replica và shard size.
- Cardinality của keyword fields.
- Tỷ lệ document thiếu field, array dài và nested objects.
- Phân phối timestamp và độ mới của dữ liệu.
- Số index/backing index được truy vấn.
- Hot/warm/cold tier và node role.
- Mapping, analyzer, ingest pipeline và index settings.

Dữ liệu tổng hợp quá đồng đều thường tạo kết quả tốt giả tạo: cache hiệu quả hơn, term distribution khác và ít trường hợp biên hơn production.

### 5.6. Hoạt động đồng thời

Search không chạy trong môi trường trống. Cần mô tả hoạt động diễn ra cùng lúc:

- Bulk indexing hoặc ingest pipeline.
- Refresh và segment merges.
- Rollover, ILM hoặc snapshot.
- Recovery/relocation shard.
- Aggregation/reporting theo lịch.
- Các workload khác trên cùng node hoặc storage.
- Query cache và filesystem cache warm/cold.

Nếu production vừa ingest log vừa phục vụ dashboard, benchmark chỉ có search traffic sẽ bỏ sót cạnh tranh CPU, disk và filesystem cache.

## 6. Dùng dữ liệu production để xây workload đại diện

Đường cơ sở tốt nhất thường bắt đầu từ access log, distributed trace, gateway metrics và Elasticsearch monitoring.

### 6.1. Thu thập metadata đủ dùng

Một record đo lường có thể gồm:

~~~json
{
  "timestamp": "2026-11-29T10:15:30.123Z",
  "route": "/catalog/search",
  "query_class": "filtered_listing",
  "duration_ms": 142,
  "status_code": 200,
  "request_bytes": 920,
  "response_bytes": 18400,
  "result_count": 24,
  "retry_count": 0,
  "es_took_ms": 57,
  "tenant_tier": "standard"
}
~~~

Đây là schema minh họa. Không ghi raw query có dữ liệu cá nhân, access token, email, từ khóa nhạy cảm hoặc document source vào telemetry nếu không có cơ sở và biện pháp bảo vệ phù hợp.

### 6.2. Dùng query class thay cho raw query label

Không gắn mỗi chuỗi query thành một metric label vì cardinality có thể tăng không giới hạn. Thay vào đó, phân loại theo route, query template, operation name hoặc nhóm tính năng. Có thể lưu query fingerprint ở log/tracing có kiểm soát, còn metric label nên có số lượng giá trị hữu hạn.

### 6.3. Phân biệt request gốc và retry

Nếu client retry một request ba lần, dashboard có thể thấy ba HTTP attempts nhưng người dùng chỉ thấy một logical operation. Theo dõi riêng:

- Logical request count.
- Attempt count.
- Retry count.
- Thời gian tổng của logical operation.
- Số lần retry do 429, timeout hoặc network error.

Retry không giới hạn có thể làm quá tải nặng hơn. Dùng exponential backoff với jitter và giới hạn retry; không retry các lỗi input hoặc query không hợp lệ.

### 6.4. Xác định query template đại diện

Với mỗi query class, chọn một số template tiêu biểu theo tần suất và chi phí. Giữ phân phối tham số thực tế như category phổ biến, tenant lớn, range thời gian ngắn/dài, query có/không có kết quả và sort khác nhau. Một truy vấn chỉ tìm thấy một document không đại diện cho truy vấn trả hàng nghìn kết quả.

## 7. Đo latency và throughput ở ứng dụng

Ứng dụng nên phát histogram duration và counter request/error. Ví dụ tên metric trung lập:

- `search_requests_total{route,query_class,status}`
- `search_request_duration_seconds_bucket{route,query_class,le}`
- `search_request_retries_total{route,reason}`
- `search_response_bytes_bucket{route,le}`
- `search_inflight_requests{route}`

Không thêm user ID, raw search term hoặc document ID vào label. Dùng trace/log có quyền truy cập phù hợp cho dữ liệu có cardinality cao.

### 7.1. Ví dụ tính p95 theo route

~~~promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(search_request_duration_seconds_bucket[5m])
  )
)
~~~

### 7.2. Ví dụ tính request rate

~~~promql
sum by (route) (
  rate(search_requests_total[5m])
)
~~~

### 7.3. Ví dụ tính tỷ lệ lỗi server

~~~promql
sum(rate(search_requests_total{status=~"5.."}[5m]))
/
sum(rate(search_requests_total[5m]))
~~~

Trong production cần định nghĩa chính xác status nào được tính là lỗi SLI, tránh coi mọi 4xx là lỗi hạ tầng. Nếu metric counter có reset do process restart, dùng hàm `rate()` hoặc `increase()` phù hợp thay vì lấy chênh lệch thô.

## 8. Thu thập search metrics từ Elasticsearch

Elasticsearch cung cấp Node Stats và Index Stats. Các bộ đếm này thường là cumulative counters kể từ khi node/index khởi động; hãy lấy delta trong một khoảng thời gian để suy ra rate hoặc average.

### 8.1. Node Stats

~~~http
GET /_nodes/stats/indices/search,thread_pool,jvm,breaker,fs
~~~

Các nhóm đáng quan sát:

| Nhóm | Chỉ số | Ý nghĩa |
| --- | --- | --- |
| `indices.search` | `query_total`, `query_time_in_millis` | Số query-phase operations và tổng thời gian |
| `indices.search` | `fetch_total`, `fetch_time_in_millis` | Số fetch-phase operations và tổng thời gian |
| `indices.search` | `query_current`, `fetch_current` | Số thao tác đang chạy |
| `indices.search` | `open_contexts` | Search contexts đang mở |
| `thread_pool.search` | `active`, `queue`, `rejected`, `completed` | Tình trạng search thread pool |
| `jvm` | heap used, GC count/time | Áp lực heap và garbage collection |
| `breaker` | estimated/limit, tripped | Circuit breaker pressure |
| `fs` | disk read/write, available bytes | Áp lực và dung lượng storage |

Tên và cấu trúc response có thể khác theo version. Kiểm tra API reference của cluster trước khi viết dashboard cố định.

### 8.2. Index Stats

~~~http
GET /products/_stats/search,query_cache,request_cache
~~~

Index Stats cho phép xem số liệu theo index và shard. Có thể dùng:

- Query/fetch count và thời gian.
- Query cache hit, miss, eviction và memory.
- Request cache hit, miss, eviction và memory.
- Open search contexts.
- Sự khác nhau giữa các shard hoặc index.

Không lấy tổng `query_time_in_millis / query_total` rồi gọi đó là p95. Đây chỉ là trung bình tổng hợp ở mức counter, không cho biết phân phối request.

### 8.3. Tính trung bình từ counter

Nếu `query_time_in_millis` tăng 12.000 ms và `query_total` tăng 600 trong cùng cửa sổ, average query-phase time theo counter xấp xỉ 20 ms. Con số này không phải end-to-end latency vì mỗi search có thể fan-out tới nhiều shard, và counter được cộng từ các shard operations.

Dùng counter để quan sát xu hướng và so sánh node/shard. Dùng client histogram hoặc query logs để đánh giá latency request.

### 8.4. Xem search thread pool

~~~http
GET /_cat/thread_pool/search?v&h=node_name,name,active,queue,rejected,completed
~~~

- `active`: worker đang chạy task.
- `queue`: task đang chờ.
- `rejected`: task bị từ chối vì không thể nhận thêm.
- `completed`: task đã hoàn tất.

Queue tăng kéo dài có thể làm request chờ lâu trước khi xử lý. Rejected tăng cho thấy search pressure đã vượt khả năng tiếp nhận tại thời điểm đó. Queue size lớn hơn không tự tạo thêm CPU; tăng queue có thể chỉ kéo dài thời gian chờ và giữ nhiều công việc trong bộ nhớ.

### 8.5. Kiểm tra circuit breaker và hot threads

~~~http
GET /_nodes/stats/breaker
~~~

~~~http
GET /_nodes/hot_threads?threads=3
~~~

Breaker trips, CPU nóng và hot threads có thể giúp tìm nguyên nhân như aggregation nặng, script, fetch lớn hoặc tác vụ khác. Chụp hot threads khi vấn đề đang xảy ra; kết quả sau khi tải đã hết có thể không phản ánh bottleneck.

## 9. Theo dõi slow query và query logs

Có hai cơ chế logging cần phân biệt:

| Cơ chế | Phạm vi thời gian | Phù hợp |
| --- | --- | --- |
| Search slow logs | Query/fetch phase ở từng shard | Tìm shard và phase thực thi chậm |
| Query logging | End-to-end duration do Elasticsearch đo cho search request | Tìm request search chậm ở cấp request |

Slow logs có thể không bao gồm toàn bộ thời gian client quan sát, ví dụ network delay, queue wait hoặc thời gian coordinator gộp kết quả. Query logging cung cấp góc nhìn end-to-end phía Elasticsearch cho các query operations trên những version/deployment hỗ trợ. Kiểm tra tính năng của bản Elasticsearch đang dùng.

### 9.1. Search slow log

Mặc định các threshold slow log thường tắt. Khi cần điều tra, bật có giới hạn trên index cụ thể:

~~~http
PUT /products/_settings
Content-Type: application/json

{
  "index.search.slowlog.threshold.query.warn": "2s",
  "index.search.slowlog.threshold.query.info": "800ms",
  "index.search.slowlog.threshold.fetch.warn": "1s",
  "index.search.slowlog.threshold.fetch.info": "500ms"
}
~~~

Threshold trên chỉ là ví dụ để minh họa cấu hình. Chọn ngưỡng dựa trên baseline và bật trong thời gian cần thiết. Log quá nhiều query có thể tăng I/O, dung lượng log và chi phí ingest. Không bật `0ms` trên toàn cluster trong production nếu chưa đánh giá tác động.

### 9.2. Query logging

Khi version và deployment hỗ trợ, query logging ghi thời gian request search ở coordinator. Tài liệu Elastic hiện khuyến nghị query logging như một lựa chọn thống nhất cho search operations; slow logs vẫn hữu ích cho indexing và phân tích shard-level.

Query logging có thể áp dụng cho Query DSL và các query languages được hỗ trợ bởi phiên bản tương ứng. Kiểm tra schema log, threshold và quyền cấu hình theo deployment.

### 9.3. Gắn request ID

Gửi `X-Opaque-Id` từ ứng dụng để liên kết request giữa log ứng dụng và log Elasticsearch:

~~~http
GET /products/_search
X-Opaque-Id: catalog-search-req-7f12
Content-Type: application/json

{
  "query": {
    "match": {
      "name": "wireless keyboard"
    }
  }
}
~~~

Dùng ID không chứa thông tin cá nhân. Đặt ID có thể truy vết qua gateway, application và Elasticsearch để tìm một request cụ thể mà không phải ghi raw user query vào mọi metric.

## 10. Dùng Profile API đúng mục đích

Profile API cung cấp timing chi tiết của các thành phần trong query execution:

~~~http
GET /products/_search
Content-Type: application/json

{
  "profile": true,
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": "wireless keyboard"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "available": true
          }
        }
      ]
    }
  }
}
~~~

Profile giúp xem query tree, collector, rewrite, scorer và timing của từng shard. Đây là công cụ debug để hiểu query tốn thời gian ở đâu.

Profile API có overhead đáng kể và không đo network latency, thời gian request chờ trong queue hoặc toàn bộ thời gian coordinator merge shard responses. Vì vậy:

- Không bật `profile: true` cho toàn bộ traffic production.
- Chạy trên request tái hiện được trong môi trường kiểm thử.
- Dùng query profile sau khi metrics/log đã xác định query class đáng nghi.
- So sánh profile của các phiên bản query trên cùng dữ liệu và điều kiện.
- Đọc cùng node stats, shard distribution và client latency.

Profile không thay thế SLO monitoring hoặc load testing.
## 11. Xây dựng benchmark phản ánh tải thật

Benchmark cần trả lời câu hỏi cụ thể, ví dụ: “Cluster này phục vụ được bao nhiêu search RPS với p95 dưới 180 ms, p99 dưới 450 ms và error rate dưới 0,1% khi indexing chạy ở mức bình thường?”

### 11.1. Chuẩn bị môi trường

Ghi lại:

- Elasticsearch version và JVM.
- Số node, role, CPU, RAM, disk và network.
- Primary/replica count và shard size.
- Mapping, analyzer, index settings và templates.
- Dung lượng data và số document.
- Refresh interval và indexing workload.
- Cache warm/cold condition.
- Query mix, request rate và concurrency.
- Load generator CPU/network để chắc chắn nó không thành bottleneck.

Không so sánh hai benchmark nếu hardware, data, query mix hoặc cache condition khác nhau mà không ghi lại khác biệt.

### 11.2. Các giai đoạn test

| Giai đoạn | Mục đích | Cách thực hiện |
| --- | --- | --- |
| Warm-up | Nạp class, mở connection và làm nóng cache | Chạy workload trước khi lấy mẫu |
| Ramp-up | Tăng tải có kiểm soát | Tăng RPS theo từng mức |
| Steady state | Đo hệ thống khi tải ổn định | Giữ RPS/concurrency đủ lâu |
| Burst | Kiểm tra spike ngắn | Tăng tải đột ngột theo kịch bản |
| Soak | Phát hiện suy giảm theo thời gian | Giữ tải hàng chục phút hoặc nhiều giờ |
| Recovery | Xem khả năng hồi phục | Giảm tải và theo dõi queue/latency trở lại bình thường |

Không lấy vài giây đầu sau khi khởi động làm kết quả đại diện. Cũng không chỉ đo một lần; lặp lại để hiểu độ biến động.

### 11.3. Open-loop và closed-loop

**Closed-loop**: load generator gửi request tiếp theo sau khi request trước hoàn tất. Khi hệ thống chậm, tốc độ phát request tự giảm. Cách này hữu ích để đo throughput tại concurrency cố định, nhưng có thể che giấu overload nếu mục tiêu production là arrival rate độc lập với response time.

**Open-loop**: load generator phát request theo lịch hoặc arrival rate định trước, bất kể request trước đã hoàn tất chưa. Cách này mô phỏng tốt hơn hệ thống có traffic đến liên tục. Khi Elasticsearch chậm, backlog và latency tăng thay vì tự động giảm offered load.

Nếu dùng closed-loop, cần hiểu coordinated omission: khi hệ thống chậm, generator cũng chậm phát request nên thiếu mẫu ở giai đoạn lẽ ra phải có request đến. Điều này có thể làm tail latency trông tốt hơn thực tế. Với workload cần đảm bảo RPS đến, hãy dùng lịch phát request phù hợp và theo dõi cả scheduled latency, service time và queue.

### 11.4. Không để load generator trở thành nút thắt

Theo dõi CPU, memory, network và số connection của máy chạy benchmark. Nếu generator không phát đủ request theo lịch, kết quả không chứng minh Elasticsearch đã đạt mục tiêu tải. Nên chạy generator tách khỏi cluster và kiểm tra offered RPS so với achieved RPS.

## 12. Dùng Elasticsearch Rally

Elasticsearch Rally là công cụ benchmark có thể chạy workload theo track và challenge. Track mô tả dữ liệu, operation và schedule; challenge xác định các task được thực thi.

Một quy trình sử dụng Rally:

1. Chọn track gần với schema và quy mô dữ liệu production hoặc tạo custom track.
2. Chọn query operations tương ứng từng query class.
3. Thiết lập target throughput hoặc concurrency theo traffic profile.
4. Chạy warm-up và đo steady state.
5. Thu thập latency percentiles, service time, throughput và error rate.
6. Lưu race parameters để lần sau chạy lại trong điều kiện tương tự.
7. So sánh baseline và candidate bằng cùng track, data, hardware và load.

Rally có thể báo latency, service time và `took`. Latency trong scheduled mode có thể tính cả thời gian chờ đến lịch phát request; service time đo vòng gửi/nhận request; `took` là thời gian Elasticsearch báo đã xử lý ở server. Đọc FAQ của Rally theo version để hiểu chính xác metric và mode đang chạy.

Không lấy benchmark công khai của Elastic làm cam kết hiệu năng cho cluster của mình. Benchmark công khai dùng môi trường, dữ liệu và mục tiêu cụ thể; giá trị chính của nó là tham khảo phương pháp và phát hiện thay đổi hiệu năng trong cùng điều kiện.

## 13. Đánh giá tải, concurrency và capacity

RPS không cho biết toàn bộ mức tải. Cần kết hợp arrival rate, thời gian xử lý và số request đang in-flight.

### 13.1. Little's Law

Trong một hệ thống ổn định, Little's Law mô tả:

\[
L = \lambda W
\]

Trong đó:

- `L`: số request trung bình đang ở trong hệ thống.
- `λ`: arrival rate trung bình (request/giây).
- `W`: thời gian trung bình một request ở trong hệ thống (giây).

Ví dụ API nhận 800 RPS và latency trung bình 120 ms (0,12 giây):

\[
L = 800 \times 0.12 = 96
\]

Trung bình có khoảng 96 request đang in-flight trong hệ thống. Đây là ước lượng cho toàn bộ ranh giới đo; không phải số thread Elasticsearch hoặc số shard task.

Không dùng p99 thay cho W trong công thức Little's Law. Công thức mô tả trung bình ở trạng thái ổn định; p95/p99 dùng để mô tả tail latency.

### 13.2. Offered load và achieved load

- **Offered load**: tốc độ load generator hoặc client dự định gửi.
- **Achieved throughput**: số request thực sự hoàn tất trong một đơn vị thời gian.
- **In-flight**: request đã gửi nhưng chưa hoàn tất.
- **Queue backlog**: request/task chờ được xử lý.
- **Rejection**: request bị từ chối khi hệ thống không thể nhận thêm.

Nếu offered load tăng nhưng achieved throughput đứng yên, trong khi queue và latency tăng, hệ thống đang tiến gần hoặc đã vượt điểm bão hòa. Tăng thêm RPS không nhất thiết tăng throughput.

### 13.3. Fan-out theo shard

Một search request có thể được gửi tới nhiều shard. Coordinator phải điều phối query, thu kết quả và merge. Khi số shard tham gia tăng, chi phí coordination và network có thể tăng; một shard chậm cũng có thể kéo dài response tổng.

Ghi nhận số shard được truy vấn, số shard skipped, thời gian query/fetch, shard failures và sự phân bố tải giữa các node. Đừng chỉ đếm tổng shard trong cluster; điều quan trọng là mỗi query chạm bao nhiêu shard và các shard đó đang phân bố thế nào.

## 14. Đọc dấu hiệu bottleneck từ metric

Dùng tổ hợp triệu chứng thay vì một metric đơn lẻ:

| Triệu chứng | Khả năng cần kiểm tra |
| --- | --- |
| p50 ổn, p99 tăng mạnh | Một nhóm query nặng, shard nóng, cache miss, GC pause hoặc queue |
| Client latency tăng, `took` ổn | Network, gateway, application queue, connection pool, retry hoặc response processing |
| `took` tăng cùng CPU | Query/aggregation nặng, script, scoring, fan-out hoặc cạnh tranh CPU |
| Search queue tăng và rejected tăng | Search thread pool bão hòa; xem query mix, node capacity và hotspot |
| Fetch time tăng | Nhiều hit, `_source` lớn, stored fields/highlight hoặc disk I/O |
| Query phase tăng | Query DSL, analyzer, scoring, filter, aggregation hoặc shard fan-out |
| Heap/GC tăng cùng p99 | Allocation pressure, aggregation buckets, fielddata, request payload hoặc query contexts |
| Breaker trip | Request tiêu thụ bộ nhớ vượt giới hạn an toàn |
| Một node chậm hơn rõ rệt | Shard skew, hot node, phần cứng khác biệt hoặc workload không đều |
| CPU thấp nhưng latency cao | Disk I/O, network, queue, lock/contention hoặc downstream wait |
| Cache miss tăng sau deploy | Query shape, routing/preference hoặc cache warm-up thay đổi |
| Rejections tăng cùng 429 | Client cần backoff; cluster cần giảm/điều tiết tải hoặc tăng năng lực |

### 14.1. Tính delta cho counter

Các counter như `query_total`, `query_time_in_millis` và `rejected` thường tích lũy. Lấy hai snapshot ở thời điểm t1 và t2:

\[
rate = \frac{counter(t2)-counter(t1)}{t2-t1}
\]

Nếu node restart giữa hai lần đọc, counter có thể reset; xử lý reset trước khi tính rate. Không lấy counter tích lũy từ lúc khởi động để so sánh node có uptime khác nhau.

### 14.2. Queue và 429

Khi search thread pool queue tăng kéo dài, request mới phải chờ. Khi không thể nhận thêm task, Elasticsearch có thể trả HTTP 429 `TOO_MANY_REQUESTS`. Client nên retry có giới hạn với exponential backoff và jitter, nhưng điều tra nguyên nhân gốc: query quá đắt, traffic spike, capacity thiếu hoặc node hotspot.

Tăng queue size đơn thuần thường chỉ làm backlog dài hơn. Trước tiên giảm work không cần thiết, điều tiết concurrency, sửa query hoặc bổ sung capacity sau khi xác định bottleneck.

## 15. Tối ưu query theo mục tiêu SLO

Khi đã biết query class nào vi phạm SLO, tối ưu theo thứ tự từ ít rủi ro đến thay đổi kiến trúc.

### 15.1. Giảm công việc không cần thiết

- Chỉ trả field mà client dùng; cân nhắc `_source` filtering.
- Chọn `size` phù hợp, tránh trả hàng trăm hoặc hàng nghìn hit nếu UI chỉ hiển thị một trang.
- Dùng `track_total_hits: false` hoặc ngưỡng khi không cần exact count.
- Tránh deep pagination bằng `from`/`size`; dùng PIT kết hợp `search_after` cho duyệt sâu.
- Tránh script scoring/sort nếu query chuẩn đáp ứng được yêu cầu.
- Giới hạn số bucket aggregation và thời gian range.
- Chọn đúng field mapping cho exact match, sort và aggregation.

### 15.2. Cache đúng workload

Elasticsearch có filesystem cache, query cache và shard request cache. Chúng không phải một cache duy nhất:

- Filesystem cache giữ page dữ liệu index trong OS cache.
- Query cache lưu kết quả một số filter query trên segment.
- Request cache lưu kết quả shard-level của các request phù hợp; mặc định chủ yếu cache search có `size: 0`.

Cache hit phụ thuộc query shape, shard, node và dữ liệu thay đổi. Có thể dùng `preference` ổn định theo user/session cho các chuỗi truy vấn tương tự để tăng cơ hội dùng cache cùng shard copies. Đo hit/miss/eviction và latency trước/sau thay đổi; không giả định bật cache sẽ cải thiện mọi query.

### 15.3. Shard và index layout

Số shard ảnh hưởng fan-out, parallelism, memory và filesystem cache. Quá nhiều shard nhỏ làm tăng overhead; quá ít shard lớn có thể hạn chế song song hoặc tạo shard hotspot. Hãy benchmark với dữ liệu gần production và đo phân bố shard trên node.

### 15.4. Aggregation và cardinality

Aggregation trên field cardinality cao hoặc nhiều bucket có thể tốn CPU và heap. Đo số bucket, response size và breaker. Với terms aggregation, cân nhắc `size`, `shard_size`, composite aggregation cho phân trang bucket hoặc pre-aggregate nếu nghiệp vụ phù hợp.

### 15.5. Không tối ưu bằng cách làm sai kết quả

Đừng tắt exact hit count, bỏ filter, thay analyzer hoặc giảm số bucket nếu điều đó phá vỡ semantics sản phẩm. Mỗi tối ưu cần có kiểm tra correctness: cùng input phải đáp ứng hợp đồng kết quả trước và sau thay đổi.

## 16. Xây dashboard và alert cho SLO

Một dashboard tìm kiếm nên có các lớp:

| Panel | Metric | Phân đoạn |
| --- | --- | --- |
| User experience | p50/p95/p99 client latency | Route, query class, region |
| Traffic | RPS, concurrency, request count | Route, tenant tier |
| Reliability | Error ratio, timeout, 429, partial results | Status, failure class |
| Elasticsearch | `took`, query/fetch time, query count | Index, node, shard khi cần |
| Saturation | Search queue, active, rejected | Node |
| Resources | CPU, heap, GC, breaker, disk I/O | Node |
| Cache | Query/request cache hit, miss, eviction | Index/node |
| Data layout | Shard count/size, open contexts | Index/data stream |

### 16.1. Alert theo SLO

Alert chính nên phản ánh trải nghiệm người dùng:

- p95 hoặc p99 vượt ngưỡng trong một cửa sổ đủ mẫu.
- Error budget burn rate tăng nhanh.
- Tỷ lệ timeout hoặc HTTP 429 tăng.
- Search API trả partial results ngoài chính sách.

Alert chẩn đoán có thể theo queue backlog, rejected, breaker trips, heap/GC và node imbalance. Một metric đơn lẻ tăng không nhất thiết cần page; kết hợp với SLO impact để giảm cảnh báo nhiễu.

### 16.2. Error budget

Nếu SLO successful request ratio là 99,9%, error budget là 0,1% request trong cửa sổ đánh giá. Với 10 triệu request trong 30 ngày, ngân sách lý thuyết là 10.000 request không thành công theo định nghĩa SLI.

Error budget giúp cân bằng thay đổi và độ ổn định. Khi budget tiêu thụ nhanh, ưu tiên giảm rủi ro và xử lý nguyên nhân gây lỗi/latency trước khi triển khai thay đổi hiệu năng lớn.

### 16.3. Multi-window burn rate

Dùng cửa sổ ngắn để phát hiện sự cố nhanh và cửa sổ dài để tránh alert do spike thoáng qua. Ví dụ theo dõi error ratio trong 5 phút và 1 giờ, so với error budget rate. Ngưỡng cụ thể phụ thuộc SLO, volume và mức độ quan trọng của dịch vụ.

## 17. Quy trình tối ưu có kiểm soát

Một vòng tối ưu nên có hồ sơ trước/sau:

1. Chọn một SLO và query class đang vi phạm.
2. Xác nhận đủ số mẫu và đúng ranh giới đo.
3. Thu thập workload, query fingerprint và node/index metrics.
4. Tái hiện trong benchmark với data và concurrency tương tự.
5. Profile một request đại diện nếu cần tìm thành phần query tốn thời gian.
6. Đưa ra một giả thuyết cụ thể, ví dụ giảm `track_total_hits` hoặc giới hạn fetch fields.
7. Thay đổi một nhóm biến có thể quy kết được.
8. Chạy lại benchmark cùng workload, cache condition và hardware.
9. So sánh p50/p95/p99, RPS, errors, queue, CPU, heap và correctness.
10. Canary hoặc rollout theo giai đoạn, tiếp tục theo dõi SLO production.

Không thay đổi đồng thời shard count, replica count, query DSL, refresh interval và heap rồi kết luận một trong số đó đã cải thiện latency. Thay đổi nhiều biến làm mất khả năng xác định nguyên nhân.

## 18. Lab: xác định SLO và dựng baseline cho catalog search

Lab này mô phỏng cách một nhóm kỹ thuật xây baseline cho API tìm kiếm sản phẩm. Các con số mục tiêu là giả định để luyện quy trình; hãy thay bằng số liệu và yêu cầu của hệ thống thực tế.

### Bước 1. Viết SLO

Chọn phạm vi API:

| Thành phần | Giá trị lab |
| --- | --- |
| Route | `GET /catalog/search` |
| Window | 30 ngày |
| Latency p95 | ≤ 180 ms |
| Latency p99 | ≤ 450 ms |
| Successful request ratio | ≥ 99,9% |
| Traffic peak | 600 RPS |
| Query classes | Full-text, filter listing, autocomplete, facets |

Ghi rõ latency được đo tại gateway hoặc application. Không dùng Elasticsearch `took` làm SLI thay cho client latency.

### Bước 2. Xác định query mix

~~~json
{
  "query_mix": {
    "full_text": 0.35,
    "filtered_listing": 0.30,
    "autocomplete": 0.20,
    "facets": 0.10,
    "lookup": 0.05
  },
  "peak_rps": 600,
  "burst_rps": 900,
  "steady_state_minutes": 30
}
~~~

Tạo workload từ query template đã ẩn dữ liệu nhạy cảm. Giữ phân phối category, price range, kết quả rỗng, query phổ biến và query hiếm.

### Bước 3. Ghi client metrics

Ứng dụng cần histogram duration và counter request. Ghi route/query class, status, retry và response size. Xác nhận histogram có bucket quanh 180 ms và 450 ms để đánh giá SLO.

### Bước 4. Thu thập Elasticsearch stats

~~~http
GET /_nodes/stats/indices/search,thread_pool,jvm,breaker,fs
~~~

~~~http
GET /products/_stats/search,query_cache,request_cache
~~~

~~~http
GET /_cat/thread_pool/search?v&h=node_name,name,active,queue,rejected,completed
~~~

Lưu snapshot trước, trong và sau steady state. Tính delta counter theo cửa sổ; so sánh từng node để tìm hotspot.

### Bước 5. Chạy warm-up và steady load

- Warm-up workload trong vài phút.
- Tăng tải theo các nấc, ví dụ 100, 250, 400 và 600 RPS.
- Giữ mỗi nấc đủ lâu để latency ổn định.
- Chạy burst 900 RPS trong thời gian ngắn để xem queue và rejection.
- Chạy soak test để phát hiện suy giảm theo thời gian.
- Ghi offered RPS và achieved RPS ở mỗi nấc.

Nếu dùng Rally, chọn track/custom track chứa query mix tương tự và đọc riêng latency, service time cùng `took`.

### Bước 6. Lập bảng baseline

Ghi kết quả thực tế vào bảng:

| Load | Offered RPS | Achieved RPS | p50 | p95 | p99 | Error % | Search queue/rejected |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Warm-up | — | — | — | — | — | — | — |
| 100 RPS | — | — | — | — | — | — | — |
| 250 RPS | — | — | — | — | — | — | — |
| 400 RPS | — | — | — | — | — | — | — |
| 600 RPS | — | — | — | — | — | — | — |
| 900 RPS burst | — | — | — | — | — | — | — |

Không điền số dự đoán vào kết quả đo. Ghi thêm version, hardware, data size, shard layout và cache condition để lần sau có thể tái lập.

### Bước 7. Phân tích vi phạm

Giả sử tại 600 RPS, p50 = 55 ms, p95 = 210 ms, p99 = 800 ms và search queue tăng. Kiểm tra:

- Query class nào tạo phần đuôi chậm.
- Node nào có queue hoặc rejected cao.
- Query/fetch time và số shard tham gia.
- CPU, GC, breaker và disk.
- Cache hit/miss.
- Request/response size và số hit.
- Client connection pool, retry và gateway queue.

Không kết luận nguyên nhân chỉ từ bảng tổng. Drill down theo route/query class và node/shard.

### Bước 8. Thử một thay đổi

Ví dụ, nếu query listing đang đếm chính xác hàng triệu hit nhưng UI chỉ cần hiển thị trang kết quả, thử thay đổi `track_total_hits` sang ngưỡng phù hợp. Chạy lại cùng workload, kiểm tra correctness theo hợp đồng UI và so sánh p95/p99, RPS, CPU cùng response.

### Bước 9. Quyết định rollout

Chỉ đưa thay đổi vào production khi:

- SLO được cải thiện hoặc giữ trong ngưỡng.
- Error rate và correctness không xấu đi.
- Không tạo queue, heap hoặc breaker pressure mới.
- Benchmark có đủ mẫu và tái lập được.
- Có canary/rollback plan và dashboard theo dõi.

## 19. Lỗi thường gặp khi đo và tối ưu

| Sai lầm | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Chỉ nhìn average latency | Che khuất phần đuôi chậm | Theo dõi p50/p95/p99 và sample count |
| Lấy trung bình p99 của các node | Percentile không cộng gộp như counter | Dùng histogram bucket hoặc raw samples |
| Dùng `took` làm client SLO | Bỏ qua network, gateway và application | Đo end-to-end ở client/gateway |
| Chạy một query đơn lẻ trong Dev Tools | Không phản ánh concurrency và query mix | Benchmark workload đại diện |
| Chỉ test warm cache | Bỏ sót cache cold hoặc cache churn | Đo warm/cold theo hành vi production |
| Dùng closed-loop cho arrival-rate workload | Load tự giảm khi hệ thống chậm | Dùng scheduled/open-loop test khi phù hợp |
| Load generator không đủ năng lực | Offered RPS thấp hơn mục tiêu | Giám sát và scale generator |
| Dùng dữ liệu quá nhỏ hoặc đồng đều | Cache và term distribution khác production | Dùng corpus gần quy mô và phân phối thật |
| Gộp mọi query vào một percentile | Query class nặng bị che bởi query nhẹ | Phân đoạn theo route/query class |
| Ghi raw query hoặc user ID thành metric label | Cardinality và rủi ro dữ liệu nhạy cảm | Dùng nhãn hữu hạn, trace/log được kiểm soát |
| Bật slow log threshold quá thấp | Tăng log volume và I/O | Bật theo index, threshold có chọn lọc |
| Profile mọi request | Profile có overhead đáng kể | Profile request tái hiện trong môi trường kiểm thử |
| Tăng search queue để hết 429 | Backlog và thời gian chờ có thể dài hơn | Tìm query đắt, điều tiết tải hoặc tăng capacity |
| Retry không giới hạn khi 429 | Khuếch đại overload | Exponential backoff, jitter và retry budget |
| Thay nhiều setting cùng lúc | Không biết thay đổi nào có tác dụng | Thay từng nhóm biến và benchmark lại |
| Coi benchmark công khai là cam kết cluster | Phần cứng và workload khác nhau | Benchmark bằng data, topology và traffic của mình |

## 20. Checklist trước khi công bố SLO hoặc benchmark

- [ ] Đã xác định route và logical operation thuộc search service.
- [ ] Đã định nghĩa request thành công, lỗi, timeout, retry và partial result.
- [ ] Đã chọn ranh giới đo latency phù hợp với người dùng.
- [ ] Đã ghi nhận p50, p95, p99 cùng request count.
- [ ] Đã dùng histogram hoặc raw samples để tổng hợp percentile.
- [ ] Đã chia query class theo tính năng và chi phí.
- [ ] Đã đo RPS bình thường, peak, burst và concurrency.
- [ ] Đã mô tả request/response size, pagination, sort và aggregation.
- [ ] Đã dùng data volume, mapping, shard layout gần production.
- [ ] Đã tính đến indexing, refresh, merge và workload đồng thời.
- [ ] Đã theo dõi client latency song song với Elasticsearch `took`.
- [ ] Đã thu thập Node Stats, Index Stats và search thread pool.
- [ ] Đã kiểm tra 429, rejected, queue, breaker, CPU, heap, GC và disk.
- [ ] Đã dùng slow logs/query logs và Profile API đúng mục đích.
- [ ] Đã kiểm tra load generator không phải bottleneck.
- [ ] Đã chạy warm-up, ramp-up, steady, burst và soak.
- [ ] Đã ghi lại version, hardware, data và benchmark parameters.
- [ ] Đã kiểm tra correctness sau mỗi thay đổi.
- [ ] Đã có dashboard, alert, error budget và rollback plan.

## 21. Bài tập tự kiểm tra

1. Phân biệt SLI, SLO và SLA trong một API tìm kiếm.
2. Vì sao SLO phải xác định ranh giới đo và request nào được tính?
3. p95 = 200 ms có nghĩa gì? 5% request còn lại được mô tả thế nào?
4. Vì sao average latency có thể đẹp trong khi p99 rất xấu?
5. Tại sao không thể lấy trung bình p99 của từng node để tính p99 toàn cluster?
6. Cần bao nhiêu mẫu để p99 có ý nghĩa và vì sao phải hiển thị sample count?
7. Phân biệt client latency, Elasticsearch `took`, Rally service time và shard slow-log duration.
8. Những yếu tố nào cần ghi nhận để mô tả query mix thực tế?
9. Vì sao workload có cùng RPS nhưng query mix khác có thể tạo tải hoàn toàn khác?
10. Phân biệt open-loop và closed-loop load testing.
11. Coordinated omission có thể làm kết quả tail latency sai lệch thế nào?
12. Node Stats và Index Stats cung cấp những search metrics nào?
13. Vì sao `query_time_in_millis / query_total` không phải p95?
14. Search thread pool queue và rejected tăng cho biết điều gì?
15. Khi nào nên dùng slow logs, query logs và Profile API?
16. Vì sao Profile API không thay thế client-side latency measurement?
17. Little's Law giúp ước lượng concurrency trung bình như thế nào?
18. Khi nào cần chia SLO theo query class?
19. Thiết kế benchmark cho catalog search có 600 RPS peak, 5 query classes và indexing chạy đồng thời.
20. Nếu p50 ổn nhưng p99 tăng gấp ba, bạn sẽ kiểm tra những dữ liệu nào trước khi thay đổi cấu hình?

## 22. Tổng kết

SLO cho search phải mô tả chất lượng người dùng nhận được ở một tải xác định. Dùng SLI latency, availability và correctness; đặt p95/p99 cùng error rate và cửa sổ đánh giá. Percentile mô tả tail latency, còn average chỉ cho biết giá trị trung bình. Luôn đọc percentile cùng sample count và không lấy trung bình percentile giữa các node.

Đo client-side latency để đánh giá API, đồng thời dùng `took`, query logs, slow logs, Profile API và Node/Index Stats để tìm nguyên nhân trong Elasticsearch. Mô tả workload bằng query mix, RPS, concurrency, burst, request/response size, dữ liệu, shard layout, cache và indexing đồng thời. Benchmark cần có warm-up, ramp-up, steady state, burst và soak; chọn open-loop hoặc closed-loop theo mô hình traffic, và bảo đảm load generator đủ năng lực.

Khi tối ưu, chọn một SLO và query class cụ thể, tái hiện tải, xác định bottleneck, thay đổi có kiểm soát rồi đo lại latency, throughput, error, resource usage và correctness. Quy trình này giúp phân biệt vấn đề ở query, queue, shard, cache, storage hay application path và biến tối ưu tìm kiếm thành công việc có thể đo lường, lặp lại.

### Tài liệu tham khảo

- [Google SRE Workbook – Monitoring](https://sre.google/workbook/monitoring/)
- [Elasticsearch – Tune for search speed](https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/search-speed)
- [Elasticsearch – Node Stats API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-nodes-stats)
- [Elasticsearch – Index Stats API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-stats)
- [Elasticsearch – Query logging](https://www.elastic.co/docs/deploy-manage/monitor/logging-configuration/query-logs)
- [Elasticsearch – Slow query and index logging](https://www.elastic.co/docs/deploy-manage/monitor/logging-configuration/slow-logs)
- [Elasticsearch – Profile search requests](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile)
- [Elasticsearch – Thread pool settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/thread-pool-settings)
- [Elasticsearch – Rejected requests](https://www.elastic.co/docs/troubleshoot/elasticsearch/rejected-requests)
- [Elasticsearch – Paginate search results](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/paginate-search-results)
- [Elasticsearch – The shard request cache](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/shard-request-cache)
- [Elasticsearch Rally – FAQ](https://esrally.readthedocs.io/en/stable/faq.html)