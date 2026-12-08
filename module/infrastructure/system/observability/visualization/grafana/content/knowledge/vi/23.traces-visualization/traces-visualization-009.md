# Dùng TraceQL metrics để trực quan hóa kết quả tổng hợp từ trace

## 1. Mục tiêu bài học

Trong chương **Hiển thị trace** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**, Grafana kết nối với Tempo để truy vấn distributed traces, đọc span và phân tích quan hệ giữa các service. Một trace riêng lẻ giúp hiểu đường đi của một request; khi cần biết **xu hướng của cả nhóm spans**, ta có thể dùng **TraceQL metrics** để tổng hợp trực tiếp dữ liệu trace thành các chuỗi số liệu theo thời gian.

TraceQL metrics mở rộng truy vấn TraceQL bằng các hàm tổng hợp như `rate()`, `count_over_time()`, `avg_over_time()`, `quantile_over_time()` và `histogram_over_time()`. Nhờ đó người vận hành có thể trả lời:

- Tốc độ các server spans có lỗi tăng ở service nào?
- Endpoint nào có p95 duration cao trong 30 phút vừa qua?
- Các downstream services nào nhận nhiều calls nhất từ một endpoint?
- Phân bố duration thay đổi ra sao sau khi deploy?
- Nhóm spans có thuộc tính nào khác thường so với baseline?

Sau bài học, người học có thể:

1. Giải thích TraceQL metrics khác TraceQL trace search và PromQL như thế nào.
2. Xác định span selection đúng trước khi áp dụng hàm metrics.
3. Dùng các hàm rate, count, sum, min, max, average, quantile, histogram và compare.
4. Nhóm kết quả bằng `by()` theo resource/span attributes và giới hạn series bằng `topk`/`bottomk`.
5. Tạo error ratio hoặc metric dẫn xuất bằng phép toán số học, giữ tử số/mẫu số cùng population.
6. Phân biệt range query, instant query và `step`; chọn khoảng thời gian và độ hạt phù hợp.
7. Trực quan hóa kết quả trong Grafana Explore/dashboard bằng Time series, Stat, Table hoặc Heatmap khi phù hợp.
8. Hiểu giới hạn thời gian truy vấn, chi phí xử lý, sampling, exemplars và những trường hợp cần metrics-generator/Prometheus.
9. Kiểm chứng một spike metric bằng cách mở trace cụ thể, thay vì coi chuỗi tổng hợp là bằng chứng đầy đủ về nguyên nhân.

> **Phạm vi:** tên resource attributes, span attributes và dữ liệu trong các truy vấn là ví dụ. Truy vấn chỉ trả kết quả nếu ứng dụng đã instrument, trace đã được gửi và Tempo lưu các spans có thuộc tính tương ứng. Cú pháp và giới hạn phụ thuộc phiên bản Tempo/Grafana; đối chiếu tài liệu của phiên bản đang triển khai.

## 2. TraceQL metrics là gì?

**TraceQL** là ngôn ngữ truy vấn trace của Tempo. Một truy vấn TraceQL thông thường chọn spans/traces thỏa điều kiện, ví dụ service, status, duration hoặc quan hệ parent/child. **TraceQL metrics** lấy kết quả chọn đó và áp dụng hàm tổng hợp để trả về metric, thường là chuỗi thời gian Prometheus-like.

Ví dụ TraceQL search:

~~~traceql
{ resource.service.name = "checkout" && span:status = error }
~~~

Truy vấn trên tìm các spans lỗi thuộc service checkout. Nó trả về các trace/span phù hợp để điều tra.

Thêm hàm metrics:

~~~traceql
{ resource.service.name = "checkout" && span:status = error } | rate()
~~~

Truy vấn này tính **số spans khớp điều kiện mỗi giây** theo thời gian. Kết quả là chuỗi số liệu để trực quan hóa xu hướng lỗi.

### 2.1. Mô hình xử lý

~~~mermaid
flowchart TD
    A[Trace data trong Tempo] --> B[TraceQL span selection]
    B --> C[Metrics function]
    C --> D[Grouping / by attributes]
    D --> E[Time range + step]
    E --> F[Metric time series]
    F --> G[Grafana Time series / Stat / Table / Heatmap]
    G --> H[Exemplar hoặc trace drilldown]
~~~

Hàm metrics không tạo một metric cố định mới trong Prometheus. Tempo tính toán trên trace data khi query được chạy; Grafana nhận kết quả tổng hợp để hiển thị.

### 2.2. TraceQL metrics phù hợp với câu hỏi nào?

| Câu hỏi | TraceQL metrics có thể giúp gì? |
|---|---|
| Error spans tăng lúc nào? | Tính rate/count theo thời gian, nhóm theo service hoặc route |
| Endpoint nào có p95 cao? | Tính quantile duration theo route |
| Service downstream nào nhận nhiều calls? | Đếm/rate spans theo service và span kind |
| Duration phân bố ra sao? | Tạo histogram theo thời gian hoặc nhóm |
| Một nhóm lỗi khác baseline thế nào? | Dùng compare() để đối chiếu selection với baseline |
| Một spike có trace nào đại diện? | Dùng exemplars khi đã cấu hình và có hỗ trợ |

TraceQL metrics đặc biệt hữu ích khi câu hỏi phát sinh từ một tập trace và cần tổng hợp theo những thuộc tính có sẵn trong spans, thay vì phải định nghĩa trước từng metric riêng.

## 3. Phân biệt TraceQL metrics, TraceQL search và metrics-generator

Tempo có hai con đường phổ biến để tạo metric từ trace data: **TraceQL metrics** và **metrics-generator**. Chúng giải quyết nhu cầu khác nhau.

| Tiêu chí | TraceQL trace search | TraceQL metrics | Tempo metrics-generator |
|---|---|---|---|
| Mục tiêu | Tìm spans/traces cụ thể | Tổng hợp spans thành metric tại thời điểm query | Tạo metrics liên tục khi ingest spans |
| Kết quả | Danh sách trace/span và chi tiết | Chuỗi thời gian hoặc kết quả tổng hợp | Metric được ghi vào Prometheus-compatible TSDB |
| Ngôn ngữ | TraceQL | TraceQL + metrics functions | PromQL khi truy vấn TSDB |
| Cần định nghĩa metric trước? | Không | Không | Cấu hình processors/dimensions |
| Kho lưu metric riêng | Không cần cho trace search | Không cần TSDB riêng cho TraceQL metrics | Có, ví dụ Prometheus/Mimir |
| Phù hợp | RCA một trace, tìm lỗi cụ thể | Phân tích ad hoc, nhóm spans, điều tra nhanh | Dashboard dài hạn, alerting và lưu metric |
| Giới hạn nổi bật | Phụ thuộc trace retention/search limits | Mặc định tối đa 24 giờ theo cấu hình Tempo | Phụ thuộc cấu hình, cardinality và retention TSDB |

### 3.1. TraceQL metrics khác PromQL

PromQL thường tính trên time series đã được scrape/ghi vào Prometheus-compatible backend. TraceQL metrics tính trên **spans trong Tempo**. Cú pháp có điểm tương đồng nhưng không phải hai ngôn ngữ thay thế hoàn toàn cho nhau:

- TraceQL chọn spans theo resource/span attributes và có thể dùng quan hệ giữa spans.
- TraceQL metrics áp hàm tổng hợp trực tiếp lên tập spans khớp.
- PromQL thao tác trên metric series đã lưu, có hệ sinh thái functions, recording rules và alerting riêng.
- Một span không nhất thiết tương ứng một request; một trace có thể chứa nhiều spans.

### 3.2. Khi nào dùng metrics-generator?

Chọn metrics-generator và Prometheus/Mimir khi cần:

- Metric liên tục cho dashboard vận hành dài hạn.
- Alerting và recording rules trên metric đã lưu.
- Phân tích time range dài hơn giới hạn TraceQL metrics.
- Lưu metric theo retention và chi phí của TSDB.
- Tạo span metrics/service graph metrics theo dimensions đã định nghĩa trước.

TraceQL metrics phù hợp hơn cho **điều tra linh hoạt theo câu hỏi đang phát sinh**. Không cần tạo trước một metric family cho mọi thuộc tính span muốn thử phân tích.

## 4. Điều kiện sử dụng và cấu hình

Để chạy TraceQL metrics trong Grafana:

1. Tempo phải hỗ trợ và đã bật TraceQL metrics.
2. Grafana phải có Tempo data source trỏ tới đúng Tempo backend.
3. Dùng Grafana Cloud hoặc Grafana phiên bản hỗ trợ; tài liệu hiện hành nêu Grafana 10.4 trở lên.
4. Trace data phải có đủ spans và attributes mà truy vấn yêu cầu.
5. Người dùng phải có quyền truy vấn đúng tenant/data source.

Trong Grafana, không cần tạo thêm một Prometheus datasource cho TraceQL metrics. Query chạy qua **Tempo data source**. Nếu muốn lưu kết quả lâu dài hoặc alert, hãy xuất metrics qua metrics-generator sang Prometheus-compatible backend.

### 4.1. Kiểm tra Tempo datasource

1. Mở **Connections → Data sources** hoặc trang Data sources theo giao diện phiên bản.
2. Chọn Tempo data source.
3. Xác nhận URL/backend, authentication và tenant headers đúng môi trường.
4. Dùng chức năng **Save & test** nếu có.
5. Mở **Explore**, chọn đúng Tempo datasource.
6. Chạy một trace search đơn giản trước khi thử metrics.

Nếu TraceQL search không tìm được dữ liệu, cần kiểm tra datasource, tenant, time range và ingest trước. TraceQL metrics không thể tổng hợp những spans chưa có trong Tempo.

### 4.2. Cấu hình Tempo ở backend

Khối cấu hình metrics của Tempo nằm trong query frontend. Một số tham số đáng biết:

| Tham số | Ý nghĩa |
|---|---|
| `query_frontend.metrics.max_duration` | Khoảng thời gian tối đa của metrics query; mặc định tài liệu hiện hành nêu 24 giờ |
| `query_frontend.metrics.query_backend_after` | Mốc phân chia truy vấn live-store và backend/object storage |
| `query_frontend.metrics.concurrent_jobs` | Số jobs metrics có thể chạy đồng thời |
| `query_frontend.metrics.target_bytes_per_job` | Mục tiêu dung lượng dữ liệu xử lý mỗi job |
| `query_frontend.metrics.max_exemplars` | Số exemplars tối đa trả về cho metrics query khi được cấu hình |

Không sao chép giá trị tuning từ một deployment khác. Cấu hình cần căn cứ volume trace, backend storage, concurrency, timeout và tài nguyên thực tế.

### 4.3. Timeout và chi phí

TraceQL metrics có thể đọc và tổng hợp nhiều spans; truy vấn rộng có thể chạy lâu. Khi cần điều chỉnh timeout, kiểm tra cả:

- Reverse proxy/load balancer phía trước Grafana.
- Grafana Tempo datasource/proxy timeout.
- Tempo query timeout và HTTP read/write timeout.
- Queue/concurrency của query frontend và tải object storage.

Tăng timeout không làm query hiệu quả hơn. Hãy thu hẹp span selector, time range, grouping dimensions và step trước khi tăng timeout.

## 5. Chọn đúng spans trước khi tổng hợp

Kết quả metric chỉ có ý nghĩa nếu tập spans đầu vào đúng với câu hỏi.

### 5.1. Resource attributes và span attributes

Trong TraceQL:

- **Resource attributes** mô tả nguồn phát span hoặc service/process, ví dụ `resource.service.name`, `resource.deployment.environment`.
- **Span attributes** mô tả thao tác cụ thể, ví dụ `span.http.route`, `span.http.status_code`, `span.http.target`.
- **Span fields** có thể gồm name, duration, status, kind và các thuộc tính chuẩn hóa.

Ví dụ chọn spans từ checkout production:

~~~traceql
{
  resource.service.name = "checkout"
  && resource.deployment.environment = "production"
}
~~~

Tên thuộc tính phụ thuộc instrumentation/semantic conventions. Nếu dữ liệu dùng deployment.environment hoặc tên khác, hãy xác minh bằng trace details và schema thực tế.

### 5.2. Chọn lỗi

~~~traceql
{
  resource.service.name = "checkout"
  && span:status = error
}
~~~

Đây là selection của spans có status error thuộc service checkout. Nó chưa chắc là số HTTP requests lỗi:

- Một request có thể sinh nhiều spans lỗi.
- Một trace có thể có lỗi ở client span và server span.
- Retry có thể tạo nhiều child spans.
- Sampling có thể khiến tập spans không đại diện toàn bộ traffic.

Muốn dùng kết quả làm request error rate, cần chọn loại span đại diện cho request (thường là server spans) và xác định rõ population.

### 5.3. Chọn server spans để gần với request rate

Ví dụ minh họa:

~~~traceql
{
  resource.service.name = "checkout"
  && span:kind = server
}
~~~

Chỉ dùng điều kiện này nếu spans đã được instrument với span kind phù hợp và mỗi server span đại diện cho một request theo quy ước ứng dụng. Với RPC, messaging hoặc background jobs, định nghĩa event cần đếm có thể khác.

### 5.4. Chọn endpoint bằng route template

~~~traceql
{
  resource.service.name = "checkout"
  && span.http.route = "/checkout"
}
~~~

Ưu tiên route template hoặc tên operation ổn định. Nếu dùng URL đầy đủ chứa ID động, kết quả grouping có thể tạo quá nhiều series và khó diễn giải.

## 6. Các hàm TraceQL metrics

TraceQL metrics hiện hỗ trợ các hàm tổng hợp chính sau. Hàm được thêm sau một TraceQL query, sau dấu pipeline `|`.

| Hàm | Kết quả | Câu hỏi phù hợp |
|---|---|---|
| `rate()` | Số spans khớp mỗi giây | Tốc độ spans đang tăng/giảm? |
| `count_over_time()` | Số spans khớp trong mỗi interval | Có bao nhiêu spans trong từng bước thời gian? |
| `sum_over_time(attribute)` | Tổng giá trị attribute số trong interval | Tổng response bytes hoặc custom numeric attribute? |
| `min_over_time(attribute)` | Giá trị nhỏ nhất trong interval | Duration nhỏ nhất? |
| `max_over_time(attribute)` | Giá trị lớn nhất trong interval | Duration lớn nhất? |
| `avg_over_time(attribute)` | Giá trị trung bình trong interval | Average span duration? |
| `quantile_over_time(attribute, q...)` | Quantile của attribute trong interval | p50/p90/p99 duration? |
| `histogram_over_time(attribute)` | Phân bố giá trị theo buckets trong interval | Phân bố duration? |
| `compare(selection)` | So sánh nhóm selection với baseline | Attributes nào khác nhau giữa spans lỗi và bình thường? |

Ngoài ra, có thể dùng `by(...)` để nhóm theo attributes, `topk(k)`/`bottomk(k)` để giới hạn số series, comparison operators để lọc metric points theo ngưỡng và arithmetic operators để tính metric dẫn xuất.

### 6.1. Rate — số spans mỗi giây

~~~traceql
{ resource.service.name = "checkout" } | rate()
~~~

Kết quả là số spans khớp mỗi giây. Nếu query chọn đúng server span đại diện request, có thể diễn giải gần với request rate; nếu chọn tất cả spans, kết quả là **span rate**, không phải request rate.

### 6.2. Count over time — số spans mỗi interval

~~~traceql
{ resource.service.name = "checkout" } | count_over_time()
~~~

Hàm này đếm số spans khớp trong từng interval được quyết định bởi `step`. Không nhầm nó với tổng số spans của toàn bộ trace store hoặc tổng requests của hệ thống.

### 6.3. Sum, min, max và average

Ví dụ tổng response size:

~~~traceql
{ resource.service.name = "checkout" }
| sum_over_time(span.http.response.size)
~~~

Ví dụ average duration theo status code:

~~~traceql
{ span:name = "GET /:endpoint" }
| avg_over_time(span:duration) by (span.http.status_code)
~~~

Các hàm này yêu cầu attribute được chọn có giá trị số và tồn tại trên spans khớp. Span thiếu attribute có thể không đóng góp vào phép tổng hợp; không mặc định coi giá trị thiếu là 0.

### 6.4. Quantile — p50, p90, p95 và p99

~~~traceql
{ span:name = "GET /:endpoint" }
| quantile_over_time(span:duration, .99, .95, .50)
~~~

Ví dụ trên tính p99, p95 và p50 của duration cho các spans khớp theo từng interval. Có thể nhóm theo route hoặc service:

~~~traceql
{ resource.service.name = "checkout" && span:kind = server }
| quantile_over_time(span:duration, .95) by (span.http.route)
~~~

Quantile mô tả phân vị của **tập spans được chọn**, không tự động là percentile của end-user requests. Cần chọn đúng span population và hiểu sampling trước khi dùng làm SLI.

### 6.5. Histogram over time — phân bố duration

~~~traceql
{ resource.service.name = "checkout" && span:kind = server }
| histogram_over_time(span:duration) by (span.http.route)
~~~

Histogram giúp quan sát phân bố span duration trong từng interval và theo route. Nó hữu ích khi một quantile duy nhất không đủ để nhận ra đuôi phân bố hoặc sự thay đổi hình dạng.

### 6.6. Compare — selection so với baseline

~~~traceql
{
  resource.service.name = "checkout"
  && span.http.route = "/checkout"
}
| compare({ span:status = error })
~~~

`compare()` chia spans thành **selection** (thỏa filter truyền vào) và **baseline** (các spans còn lại trong tập đầu vào), rồi trả về các thuộc tính để so sánh. Có thể dùng để tìm xem nhóm spans lỗi có attributes nào khác nhóm bình thường.

`compare()` thường được chạy dưới dạng **instant query** để nhận một kết quả tại cuối time range; range query có thể tạo payload rất lớn. Hàm có tham số tùy chọn như top N và thời gian selection. Không coi kết quả compare là bằng chứng nhân quả; đây là khác biệt mô tả giữa hai nhóm spans.

## 7. Grouping bằng by()

Không có `by()`, hàm metrics thường tổng hợp tất cả spans khớp thành một chuỗi/kết quả chung. Thêm `by()` để tách kết quả theo một hoặc nhiều span/resource attributes.

### 7.1. Nhóm theo service

~~~traceql
{} | rate() by (resource.service.name)
~~~

Mỗi service có một series riêng. Dùng khi muốn biết service nào tạo nhiều spans nhất hoặc có tốc độ tăng bất thường.

### 7.2. Nhóm theo route

~~~traceql
{
  resource.service.name = "checkout"
  && span:kind = server
}
| rate() by (span.http.route)
~~~

Kết quả cho biết server span rate theo route. Nếu route không được chuẩn hóa, có thể xuất hiện nhiều series theo URL động; hãy chuẩn hóa instrumentation trước khi dùng grouping.

### 7.3. Nhóm theo status

~~~traceql
{ span:name = "GET /:endpoint" }
| count_over_time() by (span.http.status_code)
~~~

Ví dụ này cho biết số spans theo HTTP status code trong từng interval. Nếu cần chỉ error spans, có thể filter `span:status = error` trước khi group; status code và span status là hai khái niệm khác nhau.

### 7.4. Nhiều dimensions làm tăng số series

Grouping theo service, route, region, version và status cùng lúc có thể tạo rất nhiều series. Mỗi tổ hợp giá trị tạo một nhóm riêng; cardinality cao làm kết quả khó đọc, query chậm và tăng payload.

Chỉ thêm dimension khi nó trả lời câu hỏi cụ thể. Ưu tiên service/route/status; tránh group theo request ID, trace ID, user ID hoặc URL thô.

## 8. Top K, Bottom K và threshold filters

### 8.1. Top K

~~~traceql
{} | rate() by (resource.service.name) | topk(10)
~~~

Chỉ giữ 10 series có giá trị cao nhất theo kết quả metrics. Đây là cách rút gọn dashboard khi có nhiều service. Xác nhận đơn vị và ý nghĩa metric trước khi diễn giải “top”.

### 8.2. Bottom K

~~~traceql
{} | rate() by (resource.service.name) | bottomk(5)
~~~

Giữ các series có giá trị thấp nhất. Bottom K chỉ hữu ích nếu giá trị thấp có ý nghĩa trong câu hỏi; service không có traffic có thể không xuất hiện vì không có spans, chứ không phải service hoạt động tốt.

### 8.3. Comparison operators

~~~traceql
{} | rate() by (resource.service.name) > 10
~~~

Chỉ giữ các data points có rate lớn hơn 10 spans/giây. Các điểm không thỏa điều kiện bị loại khỏi kết quả; nếu toàn bộ điểm của một series bị loại, series có thể biến mất.

Có thể so sánh với duration:

~~~traceql
{ resource.service.name = "checkout" }
| max_over_time(span:duration) > 1s
~~~

Ngưỡng phải cùng đơn vị với attribute; `span:duration` là duration nên có thể dùng giá trị như 500ms hoặc 1s. Không so duration với một số không có đơn vị nếu dễ gây nhầm.

## 9. Tính error ratio từ TraceQL metrics

Một trong những ứng dụng phổ biến là tính tỷ lệ spans lỗi trên tổng spans trong cùng population.

~~~traceql
100 * ({ span:status = error } | rate()) / ({} | rate())
~~~

Đây là mẫu tính phần trăm **error span rate / all span rate**. Để diễn giải thành request error ratio, cần chọn cùng loại span đại diện request ở cả tử số và mẫu số, ví dụ server spans nếu instrumentation đảm bảo một server span cho mỗi request:

~~~traceql
100 *
(
  { span:kind = server && span:status = error } | rate()
)
/
(
  { span:kind = server } | rate()
)
~~~

### 9.1. Giữ cùng population và grouping

Nếu tử số lọc server spans còn mẫu số gồm mọi span kinds, ratio sẽ không còn là error ratio của cùng population. Tương tự, nếu tử số group theo service nhưng mẫu số không group hoặc group theo dimension khác, cần kiểm tra phép toán có ghép series đúng như mong muốn.

Ví dụ group cùng service:

~~~traceql
100 *
(
  { span:kind = server && span:status = error }
  | rate() by (resource.service.name)
)
/
(
  { span:kind = server }
  | rate() by (resource.service.name)
)
~~~

### 9.2. Kiểm tra ý nghĩa trước khi đặt tên panel

Không đặt tên **HTTP request error rate** cho query đếm tất cả error spans nếu một request có thể tạo nhiều spans. Nếu chưa chắc instrumentation, dùng tên chính xác hơn như **Error span rate**.

Nếu có sampling, missing spans hoặc retry, ratio từ trace data có thể khác metric được tạo từ counters ở ứng dụng. Hãy mô tả nguồn và population trong panel description.

## 10. Step, time range và loại query

TraceQL metrics trả kết quả theo thời gian. Độ hạt và khoảng thời gian ảnh hưởng trực tiếp đến số điểm, chi phí và cách đọc.

### 10.1. Step là gì?

`step` là khoảng cách giữa các điểm dữ liệu trong range query. Ví dụ:

- `step=15s`: một điểm mỗi 15 giây.
- `step=1m`: một điểm mỗi phút.
- `step=5m`: một điểm mỗi 5 phút.

Nếu không chỉ định, Tempo/Grafana có thể chọn step động dựa trên start/end và cấu hình query. Trong Grafana Explore, mở **Metrics options** để xem hoặc thay đổi Step khi giao diện hỗ trợ.

Step nhỏ giúp nhìn biến động nhanh hơn nhưng làm tăng số điểm và công việc truy vấn. Step lớn làm xu hướng mượt hơn nhưng có thể che spike ngắn.

### 10.2. Range query

Range query trả chuỗi dữ liệu qua toàn bộ time range đã chọn. Ví dụ:

~~~traceql
{ resource.service.name = "checkout" } | rate()
~~~

Chọn 30 phút và step 1 phút sẽ cho các điểm rate theo từng interval trong khoảng đó. Đây là dạng phù hợp cho **Time series** hoặc panel xu hướng.

### 10.3. Instant query

Instant query trả một kết quả tại cuối time range đã chọn, phù hợp với một số hàm/so sánh hoặc Stat hiện tại. `compare()` thường được khuyến nghị chạy instant vì kết quả range có thể lớn và vượt giới hạn payload.

Không nhầm instant query với một trace search đơn lẻ. Đây vẫn là kết quả metrics được đánh giá tại mốc cuối của khoảng truy vấn.

### 10.4. Giới hạn time range

Theo cấu hình mặc định hiện hành của Tempo, metrics query có **maximum time range 24 giờ** qua `query_frontend.metrics.max_duration`. Giới hạn này khác TraceQL trace search, mặc định có thể lên tới 168 giờ (7 ngày).

Nếu dashboard cần 7 ngày, 30 ngày hoặc lịch sử dài hơn, không nên chỉ tăng time range trên panel và giả định Tempo sẽ chấp nhận. Cân nhắc metrics-generator ghi metric vào Prometheus/Mimir/TSDB để truy vấn bằng PromQL và retention phù hợp.

## 11. Sampling, exemplars và độ tin cậy

### 11.1. Trace sampling ảnh hưởng kết quả

TraceQL metrics tổng hợp các spans đã được lưu trong Tempo. Nếu hệ thống chỉ giữ một mẫu trace, kết quả đếm/rate/quantile từ dữ liệu được giữ có thể không bằng traffic thực tế. Sampling theo head/tail hoặc theo chính sách ưu tiên cũng có thể làm population bị lệch.

Trước khi dùng metric như SLI:

- Xác định sampling policy và tỷ lệ giữ.
- Kiểm tra spans nào bị loại.
- So sánh với request counters/metrics độc lập nếu có.
- Ghi rõ metric là thống kê từ sampled traces hay từ toàn bộ spans.

Không coi số spans được lưu là số requests thực tế nếu pipeline sampling hoặc instrumentation có thể bỏ/nhân spans.

### 11.2. Exemplars

Exemplar có thể liên kết một điểm metric với trace cụ thể đã góp phần tạo nên giá trị đó. Khi được cấu hình, đây là cách hữu ích để đi từ spike tổng hợp sang trace đại diện và xem spans chi tiết.

TraceQL metrics hỗ trợ exemplars cho range queries. Cần cấu hình `query_frontend.metrics.max_exemplars` ở query frontend hoặc dùng query hint phù hợp nếu tenant/phiên bản cho phép. Nếu không thấy exemplar, kiểm tra cấu hình và phiên bản trước khi kết luận trace không tồn tại.

### 11.3. Exemplars không đại diện cho toàn bộ population

Một exemplar là trace tham chiếu cho một điểm metric, không phải danh sách mọi trace tạo nên giá trị đó. Dùng nó làm điểm bắt đầu điều tra; sau đó chạy trace search theo điều kiện/time range để xem các trường hợp khác.

## 12. Trực quan hóa TraceQL metrics trong Grafana

Kết quả metrics từ Tempo có thể hiển thị như time series hoặc dạng tổng hợp phù hợp. Chọn visualization theo loại kết quả và câu hỏi.

| Câu hỏi | Visualization | Cấu hình cần chú ý |
|---|---|---|
| Span rate theo service | Time series | Unit spans/sec, legend service |
| Error ratio | Time series hoặc Stat | Percent (0–100), cùng population |
| p95 duration theo route | Time series | Unit seconds/milliseconds đúng dữ liệu |
| Duration distribution | Heatmap nếu format/query trả histogram phù hợp | Bucket/time interpretation |
| Top services theo span rate | Bar chart hoặc Table | Top K, sort, legend |
| Một giá trị compare | Table/Stat hoặc view phù hợp | Instant query, selection vs baseline |

### 12.1. Tạo query trong Explore

1. Mở **Explore**.
2. Chọn Tempo data source.
3. Chọn TraceQL editor/query type trong giao diện hiện có.
4. Chuyển sang metrics query mode nếu UI hiển thị lựa chọn đó; nhập TraceQL selector và metrics function.
5. Mở Metrics options, xem `step` và query type (range/instant) nếu có.
6. Chạy query và kiểm tra kết quả/labels.
7. Chọn visualization phù hợp và lưu thành dashboard panel nếu cần.

Tên tab và vị trí editor có thể thay đổi theo Grafana version. Dùng đúng Tempo datasource; TraceQL metrics không chạy qua Prometheus datasource.

### 12.2. Tạo panel Time series

1. Thêm visualization mới vào dashboard.
2. Chọn Tempo datasource và query TraceQL metrics.
3. Dùng `by()` để tách series theo service/route nếu cần.
4. Đặt Unit theo output: spans/sec, percent, seconds hoặc unit của attribute.
5. Đặt legend rõ ràng theo dimension group.
6. Kiểm tra query step và time range.
7. Đặt title có scope và population, ví dụ **Checkout — server span p95 by route**.

### 12.3. Unit và title

| Query output | Unit gợi ý |
|---|---|
| `rate()` | spans/sec |
| `count_over_time()` | spans per step interval |
| `quantile_over_time(span:duration, .95)` | seconds hoặc duration unit được Grafana hỗ trợ |
| `avg_over_time(span.http.response.size)` | bytes nếu attribute là byte |
| Error ratio đã nhân 100 | Percent (0–100) |

Grafana Unit chỉ định dạng giá trị; nó không tự đổi đơn vị hoặc thay đổi phép tính. Nếu query trả seconds mà muốn hiển thị milliseconds, phải chuyển đổi số liệu hoặc chọn formatter có conversion đúng theo datasource/field settings.

## 13. Ví dụ TraceQL metrics cho điều tra RED

Giả sử instrumentation tạo server spans với resource attribute service name, deployment environment và span attributes route/status/duration.

### 13.1. Rate theo service

~~~traceql
{ span:kind = server } | rate() by (resource.service.name)
~~~

Đếm số server spans mỗi giây theo service. Chỉ diễn giải thành request rate khi mỗi request tạo đúng một server span trong population đã chọn.

### 13.2. Error span rate

~~~traceql
{ span:kind = server && span:status = error }
| rate() by (resource.service.name)
~~~

Theo dõi tốc độ error server spans theo service. Có thể so với rate tổng và mở trace đại diện khi có exemplar.

### 13.3. Error ratio theo service

~~~traceql
100 *
(
  { span:kind = server && span:status = error }
  | rate() by (resource.service.name)
)
/
(
  { span:kind = server }
  | rate() by (resource.service.name)
)
~~~

Kết quả là phần trăm error server spans trên tổng server spans trong cùng service grouping. Đặt Unit **Percent (0–100)**.

### 13.4. p95 duration theo route

~~~traceql
{
  resource.service.name = "checkout"
  && span:kind = server
}
| quantile_over_time(span:duration, .95) by (span.http.route)
~~~

Kết quả cho p95 duration của server spans theo route. Nếu span không có route attribute, nhóm đó có thể không xuất hiện; kiểm tra semantic conventions và instrumentation.

### 13.5. Top downstream services theo rate

~~~traceql
{
  resource.service.name = "frontend"
  && span:kind = client
}
| rate() by (span.peer.service)
| topk(10)
~~~

Ví dụ này giả định `span.peer.service` có mặt và mô tả downstream peer. Nếu dữ liệu dùng peer.service, server.address hoặc một attribute khác, thay bằng field thực. Để hiểu quan hệ nhân quả giữa service, trace search với structural operators hoặc service graph có thể phù hợp hơn.

## 14. Lab: tạo dashboard tổng hợp từ trace

### 14.1. Chuẩn bị

Cần:

- Grafana có Tempo datasource đã kết nối.
- Tempo đã bật TraceQL metrics.
- Trace data trong time range lab có resource/service attributes, span kind, status và duration.
- Quyền Explore và tạo/sửa dashboard lab.

Nếu không có traces thực, dùng môi trường demo có dữ liệu giả lập. Không giả định các tên attributes trong ví dụ có sẵn.

### 14.2. Bước 1 — Xác minh spans

Trong Explore, chọn Tempo và chạy trace search:

~~~traceql
{ resource.service.name = "checkout" }
~~~

Mở một kết quả, xác nhận resource service name, span kind, status, duration và route attributes. Ghi lại đúng tên attribute thực tế.

### 14.3. Bước 2 — Tạo span rate

~~~traceql
{ resource.service.name = "checkout" && span:kind = server }
| rate()
~~~

Chọn khoảng 30 phút và step hợp lý, ví dụ 1 phút. Xác nhận kết quả có đơn vị spans/sec. Nếu không có dữ liệu, kiểm tra span kind và resource attributes trước.

### 14.4. Bước 3 — Nhóm theo route

~~~traceql
{ resource.service.name = "checkout" && span:kind = server }
| rate() by (span.http.route)
~~~

So sánh các routes. Nếu có quá nhiều series, xem lại route cardinality hoặc lọc một số endpoint cần điều tra.

### 14.5. Bước 4 — Thêm error ratio

~~~traceql
100 *
(
  { resource.service.name = "checkout" && span:kind = server && span:status = error }
  | rate()
)
/
(
  { resource.service.name = "checkout" && span:kind = server }
  | rate()
)
~~~

Xác minh numerator/denominator cùng service, span kind và time range. Đặt Unit Percent (0–100). Nếu không có error spans, xem cách UI hiển thị No data/0 và không tự diễn giải thiếu series là không có lỗi.

### 14.6. Bước 5 — Thêm p95

~~~traceql
{ resource.service.name = "checkout" && span:kind = server }
| quantile_over_time(span:duration, .95) by (span.http.route)
~~~

Chọn Time series, đặt unit duration và legend theo route. So sánh p95 theo thời gian và tìm route có biến động.

### 14.7. Bước 6 — Trực quan hóa

Tạo ba panel:

| Panel | Query | Visualization |
|---|---|---|
| Server span rate | rate() by service | Time series |
| Server error ratio | Error rate / total rate | Time series hoặc Stat |
| p95 by route | quantile_over_time() | Time series |

Đặt title nói rõ service, span population và đơn vị. Ghi trong description rằng số liệu được tính từ spans đã lưu trong Tempo và có thể chịu ảnh hưởng sampling.

### 14.8. Bước 7 — Drilldown

Nếu metrics range query có exemplars và đã cấu hình, mở exemplar tại điểm p95/error rate tăng để xem trace cụ thể. Nếu không có, dùng TraceQL search với cùng service, route, status và time range để tìm trace đại diện.

Đối chiếu trace start time và duration, parent/child spans, dependency/client spans, error status/events và attributes có liên quan tới release/environment.

**Kết quả mong đợi:** dashboard cho thấy xu hướng tổng hợp; người học có thể mở một trace thật để giải thích một điểm bất thường và nêu giới hạn do sampling/retention.

## 15. Hiệu năng và giới hạn truy vấn

TraceQL metrics có thể đắt vì phải đọc và tổng hợp spans theo khoảng thời gian và dimensions đã chọn.

### 15.1. Cách giảm chi phí

1. Giới hạn time range; bắt đầu bằng 15–30 phút.
2. Thêm resource/span selectors cụ thể trước metrics function.
3. Chỉ group theo dimensions cần thiết.
4. Tránh group theo attributes cardinality cao.
5. Chọn step phù hợp độ phân giải panel.
6. Dùng `topk()` để giảm số series khi cần.
7. Kiểm tra query timeout, query frontend queue và backend load.
8. Chỉ dùng sampling khi hiểu rõ sai số và không dùng kết quả sampled làm SLI chính xác nếu chưa đánh giá.

### 15.2. Sampling không đồng nghĩa với dữ liệu đầy đủ

Sampling có thể giảm thời gian xử lý trên trace volume lớn, nhưng làm thay đổi tính đại diện của kết quả. Nếu cần so sánh giữa services hoặc versions, bảo đảm sampling policy không tạo bias giữa các nhóm.

### 15.3. Khi nào chuyển sang metrics-generator?

| Nhu cầu | Hướng phù hợp |
|---|---|
| Điều tra ad hoc một endpoint trong 30 phút | TraceQL metrics |
| Thử group theo một span attribute mới | TraceQL metrics |
| Dashboard RED liên tục, lưu 90 ngày | Metrics-generator → Prometheus/Mimir |
| Alerting cho error budget | SLI metric trong TSDB/alerting stack |
| Truy vấn 7 ngày hoặc 30 ngày | Metric đã lưu trong TSDB nếu vượt giới hạn TraceQL metrics |
| Xem trace đại diện cho spike | TraceQL metrics + exemplars/trace search |

## 16. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| TraceQL search có dữ liệu nhưng metrics query lỗi | TraceQL metrics chưa bật hoặc Tempo version/config không hỗ trợ | Kiểm tra query frontend metrics config |
| Metrics query trả No data | Selector dùng sai attribute, span chưa ingest, time range không có dữ liệu | Mở trace details và xác minh field |
| Rate thấp hơn request counter | Span sampling, span population khác request population | So sampling và chọn server spans |
| Error ratio lớn bất thường | Tử số/mẫu số khác span kinds hoặc grouping | Đảm bảo cùng selector/population |
| p95 thay đổi khi đổi route grouping | Population/grouping khác nhau | Xác nhận route field và số spans từng nhóm |
| Query timeout | Time range rộng, nhiều spans, cardinality cao | Thu hẹp selector/range/grouping, xem timeout/backend |
| Range query trả quá nhiều dữ liệu | Step quá nhỏ hoặc compare output lớn | Tăng step, dùng instant cho compare |
| Dashboard chỉ hiện một series | Không có by() hoặc attribute grouping thiếu | Kiểm tra query và attribute tồn tại |
| topk trả ít hơn k series | Không đủ nhóm có dữ liệu sau filter | Kiểm tra selection và time range |
| Exemplar không hiện | Chưa cấu hình max_exemplars, không có exemplar hoặc UI/datasource không hỗ trợ | Kiểm tra query frontend và range query |
| Metrics query quá 24h bị từ chối | Chạm max_duration mặc định/cấu hình | Dùng TSDB/metrics-generator cho lịch sử dài |
| Kết quả khác metrics-generator | Khác pipeline, sampling, dimensions, timing và retention | So sánh cùng span population và cấu hình |
| Duration unit sai | Attribute/formatter dùng khác đơn vị | Kiểm tra span duration và Grafana Unit |
| Service name không khớp | Resource attribute name/value khác | Xem trace details và semantic conventions |

### 16.1. Quy trình điều tra khi metric bất thường

~~~mermaid
flowchart TD
    A[Metric spike / dip] --> B[Kiểm tra query, time range và step]
    B --> C[Kiểm tra span selection và grouping]
    C --> D[Kiểm tra sampling, retention và ingest]
    D --> E{Có exemplar?}
    E -->|Có| F[Mở trace đại diện]
    E -->|Không| G[TraceQL search cùng service/route/time]
    F --> H[Đọc parent-child spans và attributes]
    G --> H
    H --> I[Đối chiếu metrics-generator / Prometheus nếu cần]
~~~

## 17. Bài tập tự kiểm tra

### Bài tập A — TraceQL search hay TraceQL metrics?

Bạn cần tìm một trace cụ thể có lỗi timeout. Một đồng nghiệp muốn xem số error spans mỗi giây theo service trong 30 phút.

**Đáp án:** trace cụ thể dùng TraceQL search; xu hướng error span rate dùng TraceQL metrics với `rate()` và `by(resource.service.name)`.

### Bài tập B — Span rate có phải request rate?

Một trace có 1 server span, 2 client spans và 4 internal spans. Query `{} | rate()` trả 7 spans mỗi trace trong population đó. Có thể gọi là 7 requests không?

**Đáp án:** không. Đây là số spans; một trace/request có thể chứa nhiều spans. Chọn server spans đại diện request nếu instrumentation bảo đảm semantics đó.

### Bài tập C — Viết query p95

Tính p95 duration của server spans service checkout theo route.

**Đáp án:**

~~~traceql
{ resource.service.name = "checkout" && span:kind = server }
| quantile_over_time(span:duration, .95) by (span.http.route)
~~~

### Bài tập D — Error ratio sai population

Tử số là error spans mọi kind; mẫu số là server spans. Vì sao kết quả không phải request error ratio?

**Đáp án:** tử/mẫu khác population và số lượng spans mỗi request không giống nhau. Cả hai phải chọn cùng loại span đại diện request.

### Bài tập E — Step quá nhỏ

Dashboard 24 giờ dùng step 1 giây, query trả quá nhiều điểm và timeout. Cách xử lý?

**Đáp án:** tăng step theo độ phân giải cần thiết, thu hẹp time range hoặc dùng metrics-generator/TSDB nếu cần lịch sử dài và truy vấn liên tục.

### Bài tập F — Quantile và sampling

TraceQL metrics p99 giảm sau khi sampling policy thay đổi. Có thể kết luận hệ thống nhanh hơn không?

**Đáp án:** chưa. Sampling có thể làm population thay đổi; so sánh sampling policy, span count, instrumentation và metric độc lập trước khi kết luận.

### Bài tập G — TraceQL metrics hay metrics-generator?

Nhóm cần alert khi error ratio vượt SLO trong 30 ngày và lưu lịch sử 13 tháng. Nên dùng gì?

**Đáp án định hướng:** metrics-generator ghi metrics vào Prometheus/Mimir/TSDB, sau đó dùng PromQL/recording rules/alerting với retention phù hợp. TraceQL metrics phù hợp điều tra ad hoc trong giới hạn time range.

### Bài tập H — Exemplar không có

Time series p95 hiển thị bình thường nhưng không có exemplar. Nêu các nguyên nhân cần kiểm tra.

**Đáp án:** query frontend chưa cấu hình max_exemplars, exemplar không được trả về, query là instant thay vì range, tenant/version/UI không hỗ trợ hoặc không có trace phù hợp trong điểm dữ liệu.

### Checklist hoàn thành

- [ ] Phân biệt TraceQL search, TraceQL metrics và metrics-generator.
- [ ] Chọn đúng spans trước khi áp dụng metrics function.
- [ ] Biết rate/count/sum/min/max/avg/quantile/histogram/compare.
- [ ] Dùng by() và topk() để nhóm/giảm số series.
- [ ] Tính error ratio với cùng span population.
- [ ] Giải thích step, range query và instant query.
- [ ] Biết giới hạn mặc định 24 giờ của TraceQL metrics.
- [ ] Hiểu tác động sampling và giới hạn exemplars.
- [ ] Chọn visualization và Unit đúng.
- [ ] Mở trace cụ thể để kiểm chứng metric spike.
- [ ] Biết khi nào chuyển sang metrics-generator và Prometheus-compatible TSDB.

## 18. Tài liệu tham khảo chính thức

- [Grafana Tempo — TraceQL metrics](https://grafana.com/docs/tempo/latest/metrics-from-traces/metrics-queries/).
- [Grafana Tempo — Configure TraceQL metrics](https://grafana.com/docs/tempo/latest/metrics-from-traces/metrics-queries/configure-traceql-metrics/).
- [Grafana Tempo — TraceQL metrics functions](https://grafana.com/docs/tempo/latest/metrics-from-traces/metrics-queries/functions/).
- [Grafana Tempo — Metrics from traces](https://grafana.com/docs/tempo/latest/metrics-from-traces/).
- [Grafana Tempo — Solve problems with TraceQL metrics queries](https://grafana.com/docs/tempo/latest/solutions-with-traces/solve-problems-metrics-queries/).
- [Grafana — Write TraceQL queries in Grafana](https://grafana.com/docs/grafana/latest/datasources/tempo/query-editor/traceql-editor/).
- [Grafana — TraceQL query examples](https://grafana.com/docs/grafana/latest/datasources/tempo/query-editor/traceql-query-examples/).
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/).
- [Grafana Tempo — Metrics-generator](https://grafana.com/docs/tempo/latest/metrics-from-traces/metrics-generator/).

**Ghi nhớ:** TraceQL metrics biến một **span selection có ý nghĩa** thành metric tổng hợp để quan sát xu hướng, grouping và phân vị ngay trên dữ liệu Tempo. Kết quả chỉ đúng với population spans đã chọn; span rate không tự động là request rate, và sampling có thể làm số liệu khác traffic thực. Chọn step/time range hợp lý, kiểm tra giới hạn 24 giờ và dùng metrics-generator khi cần lưu dài hạn hoặc alerting. Khi thấy spike, hãy mở exemplar hoặc chạy trace search để kiểm chứng bằng spans cụ thể.
