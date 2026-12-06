# Kiểm tra định dạng metric và phát hiện nhãn hoặc loại dữ liệu không nhất quán

## Mục tiêu bài học

Một exporter có thể trả HTTP 200 cho `/metrics` nhưng Prometheus vẫn không scrape được. Ngược lại, một endpoint có thể được scrape thành công và hiện `up=1`, trong khi dữ liệu chứa nhãn đổi bất thường, metric tên `_total` nhưng thực chất là gauge, histogram thiếu bucket, hoặc cùng một chỉ số ở hai phiên bản ứng dụng bị đổi đơn vị. Những vấn đề này cần **nhiều lớp kiểm thử khác nhau**: kiểm tra định dạng (parse), lint theo quy ước, kiểm tra ngữ nghĩa và quan sát behavior qua nhiều chu kỳ scrape.

Đây là bài **Kiểm thử** thuộc mô-đun `OBSERVABILITY_METRICS_PROMETHEUS`, hướng đến vận hành Prometheus từ metric time-series, scrape/discovery/relabeling tới PromQL, recording/alerting rules, TSDB, Grafana và kiểm soát cardinality/hiệu năng. Chủ đề trực tiếp là **kiểm tra định dạng metric và phát hiện nhãn hoặc loại dữ liệu không nhất quán**, không phải chỉ viết một query để xác nhận metric tồn tại.

Sau khi học, bạn có thể:

1. Phân biệt Prometheus text exposition, OpenMetrics text và protobuf exposition; đọc đúng `Content-Type` và phiên bản giao thức.
2. Viết/đọc một snapshot `/metrics` hợp lệ, với `# HELP`, `# TYPE`, labels, sample values, timestamps và newline.
3. Dùng `promtool check metrics` qua stdin, `--extended` và `--lint=all|none` mà không nhầm với `promtool check config` hoặc `promtool test rules`.
4. Tách bốn loại lỗi: **HTTP/protocol**, **parse/format**, **lint/style**, **ngữ nghĩa và vận hành**.
5. Phát hiện duplicate series, duplicate label keys, nhãn không escape, tên sai chuẩn, cùng tên nhưng đơn vị khác, type/HELP drift.
6. Kiểm chứng Counter, Gauge, classic Histogram, Summary, Info và native Histogram theo format/backend thực tế.
7. So sánh snapshots qua nhiều scrape để phát hiện counter giảm bất thường, label churn, histogram buckets không nhất quán, target identity collision.
8. Hiểu vì sao `NaN`, `+Inf`, `-Inf` có thể hợp lệ cú pháp mà vẫn đáng nghi ngờ về dữ liệu.
9. Phân biệt lỗi exposition gốc với lỗi do target relabeling/metric relabeling và cấu hình scrape limits.
10. Đưa contract tests vào CI, canary trước deploy, và dùng Targets/PromQL/self-metrics để xác minh runtime.
11. Đánh giá cardinality/chi phí khi thêm một nhãn hoặc đổi schema của histogram.
12. Chẩn đoán tình huống có kết quả thực tế, làm bài tập và dùng checklist để tránh regression.

**Nguyên tắc:** Một tool báo “PASS” chỉ chứng minh **những điều tool đó kiểm được**. Parse PASS không chứng minh Counter đúng semantics; lint PASS không chứng minh các stream dùng cùng đơn vị; `up=1` không chứng minh business metrics vẫn xuất hiện.

## 1. Bốn lớp kiểm thử không được đánh đồng

### 1.1. Luồng dữ liệu từ exporter đến PromQL

~~~mermaid
flowchart LR
  I["Ứng dụng / SDK"] --> E["Exporter GET /metrics"]
  E --> H["HTTP status, Content-Type, encoding"]
  H --> P["Parser exposition"]
  P --> L["Metric relabel / scrape limits"]
  L --> T["TSDB ingestion"]
  T --> Q["PromQL, rules, Grafana"]
  C["promtool lint / CI contract tests"] -. "Kiểm tra trước deploy" .-> E
  O["Targets, up, logs và self-metrics"] -. "Quan sát runtime" .-> T
~~~

**Lớp 1 — HTTP và protocol:** Server trả đúng status, content type, negotiated format, encoding, kết thúc response đầy đủ, nằm trong timeout/body limit.

**Lớp 2 — Parse/exposition:** Các dòng `HELP/TYPE`/sample đúng grammar, labels được escape đúng, không có duplicate metric/label identity bất hợp lệ, histogram family thể hiện đúng format yêu cầu.

**Lớp 3 — Lint/metric contract:** Tên phù hợp quy ước, unit rõ ràng, Counter dùng đúng kiểu, HELP/TYPE hợp lý, labels có ý nghĩa và ổn định, không lẫn seconds với milliseconds hoặc gauges với counters.

**Lớp 4 — Runtime/integration:** Nhiều targets, nhiều thời điểm, relabeling, limits, PromQL và rule outputs đúng; không đếm đôi, không mất metric, không thay meaning khi upgrade.

### 1.2. Minh họa một lỗi lọt qua parser

~~~text
# HELP queue_depth_total Current jobs in queue.
# TYPE queue_depth_total counter
queue_depth_total 12
~~~

Các dòng có thể **hợp lệ về định dạng**. Nhưng độ sâu hàng đợi có thể giảm, nên là **Gauge**, không phải Counter. Hậu tố `_total` và `# TYPE counter` tạo lời hứa về ngữ nghĩa sai. Nếu `rate(queue_depth_total[5m])` thấy giá trị 12→8, nó có thể hiểu như counter reset thay vì 4 jobs rời hàng đợi.

### 1.3. Một metric biến mất không phải lỗi parse chắc chắn

Đôi khi exporter thay đổi nhãn hoặc metric relabeling drop tất cả samples của một family. `/metrics` vẫn hợp lệ, `promtool check metrics` PASS, target `up=1`, nhưng dashboard dùng nhãn cũ trả rỗng.

Cần một **contract test** kiểm tra tên và các labels bắt buộc, và một **integration test** truy vấn metric sau ingest, không chỉ parse một snapshot.

### 1.4. Ma trận mức độ và công cụ

| Loại lỗi | Bằng chứng | Công cụ đầu tiên |
|---|---|---|
| HTTP 500/404/timeout | Target `lastError`, HTTP status | `curl -i`, Targets API |
| Unsupported `Content-Type` | Response header và scrape log | `curl -i`, config `scrape_protocols` |
| Sample line sai grammar | Parser error/`promtool check metrics` | Promtool với đúng format |
| `# TYPE` xung đột/malformed | Family metadata trong exposition | Promtool/parser |
| Metric không theo naming convention | Warning lint | `promtool check metrics` |
| Counter giảm vì không phải counter | So giá trị qua thời gian | Contract test/`resets()`, raw snapshots |
| Cùng family nhưng hai units | Naming+HELP contract, app instrumentation | CI snapshot diff |
| Duplicated series/labels | Label sets sau normalize/relabel | Parser/ingestion/TSDB debug |
| Nhãn `user_id` làm bùng cardinality | Series per target, TSDB, label stats | `--extended`, TSDB status |
| Histogram bucket không đồng bộ | Bucket/count samples, raw client behavior | Semantic fixture/histogram test |
| Business metric biến mất nhưng `up=1` | Query raw metric, scrape sample counters | PromQL/targets |
| Lỗi chỉ xảy ra trên một instance | Per-instance `/metrics` và labels | Canary nhiều replicas |

**Kết luận:** Đừng khởi đầu bằng việc đổi `scrape_interval`/`relabel_configs` khi chưa biết lỗi nằm trước hay sau parser.

## 2. Prometheus text exposition 0.0.4: hợp đồng cơ bản

### 2.1. Nội dung HTTP mong đợi

Exporter kiểu Prometheus text có thể phục vụ:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain; version=0.0.4; charset=utf-8

# HELP api_http_requests_total Total HTTP requests processed.
# TYPE api_http_requests_total counter
api_http_requests_total{method="GET",code="200"} 128
api_http_requests_total{method="POST",code="500"} 3
~~~

Đây là **mô tả response** trong tài liệu, không phải một HTTP transaction được chạy. Body thực phải kết thúc bằng ký tự line feed `\n`, kể cả dòng sample cuối. Trong Prometheus text, các dòng trống được bỏ qua; comments bắt đầu bằng `#`.

Tài liệu Prometheus Exposition Formats định nghĩa text protocol version `0.0.4` với UTF-8/LF. Prometheus v3 kiểm tra `Content-Type` chặt hơn trước: response thiếu/không phân tích được/không thuộc media type hỗ trợ có thể làm scrape thất bại, trừ những cấu hình fallback được cho phép theo phiên bản.

### 2.2. `# HELP`

~~~text
# HELP api_http_requests_total Total HTTP requests processed.
~~~

`HELP` mô tả metric family, chỉ một dòng HELP cho mỗi tên family trong một exposition, và phải phù hợp nghĩa của metric. Với nội dung HELP chứa xuống dòng hoặc backslash, cần escape `\n` và `\\` theo định dạng.

Một HELP kiểu “Requests” quá mơ hồ có thể không bị parser từ chối nhưng làm mất khả năng review unit/aggregation. Nên ghi **what, unit, aggregation horizon** khi cần.

### 2.3. `# TYPE`

~~~text
# TYPE api_http_requests_total counter
~~~

Trong text 0.0.4 các type cơ bản là `counter`, `gauge`, `histogram`, `summary` và `untyped`. Chỉ có **một** dòng TYPE cho mỗi family, TYPE phải xuất hiện trước sample đầu tiên của family đó. Không có TYPE thì family được xem là `untyped` theo đặc tả text, nhưng không nên cố ý bỏ metadata cho metric production có contract rõ ràng.

TYPE cho family histogram/summary được viết trên **tên gốc**, không phải từng time series `_bucket`, `_sum` hay `_count`.

### 2.4. Sample lines

~~~text
api_http_requests_total{method="GET",code="200"} 128
api_http_requests_total{method="POST",code="500"} 3
queue_depth 12
~~~

Một sample gồm metric name, có thể có nhãn, giá trị số và optional timestamp. Thứ tự nhãn trong văn bản không tạo series mới nếu tập key/value tương đương; series identity dựa vào **tên metric và toàn bộ label pairs**.

Nếu ghi explicit timestamp trong Prometheus text `0.0.4`, đơn vị là **Unix milliseconds**, không phải seconds như nhiều API query Prometheus dùng. Trong phần lớn exporters thông thường, để Prometheus gắn scrape timestamp theo cơ chế mặc định sẽ ít gặp lỗi stale/out-of-order hơn.

### 2.5. Float values hợp lệ

Prometheus text có thể chứa:

~~~text
process_temperature_celsius 28.5
worker_backlog 0
floating_point_debug NaN
floating_point_limit +Inf
floating_point_negative_limit -Inf
~~~

`NaN`, `+Inf` và `-Inf` là cú pháp số **hợp lệ** trong exposition; chúng không tự chứng minh exporter lỗi parse. Nhưng một request-duration SLI bất ngờ trả `+Inf` hoặc một gauge bị `NaN` liên tục có thể cho thấy phép tính chia 0/không có dữ liệu, cần policy riêng.

Đừng sửa `NaN` thành 0 vô điều kiện: 0 biểu thị một quan sát thật và có thể làm dashboard/alerts kết luận sai.

### 2.6. Dấu escape trong label values

~~~text
# HELP export_error_info Exporter error information.
# TYPE export_error_info gauge
export_error_info{path="C:\\DATA\\metrics.txt",message="line 1\n\"bad input\""} 1
~~~

Trong **label value**:

- Backslash thực `\` cần serialize thành `\\`.
- Double quote `"` bên trong chuỗi cần serialize thành `\"`.
- Newline thực cần serialize thành `\n`.

Đừng nối string bằng tay mà không escape, đặc biệt với file paths, exception messages và external labels. Những thông tin này còn có thể chứa dữ liệu nhạy cảm và là high-cardinality values.

### 2.7. Một snapshot hợp lệ cho ba loại cơ bản

~~~text
# HELP checkout_requests_total Total completed checkout HTTP requests.
# TYPE checkout_requests_total counter
checkout_requests_total{method="GET",status="200"} 100
checkout_requests_total{method="POST",status="500"} 2

# HELP checkout_queue_depth Current jobs waiting in queue.
# TYPE checkout_queue_depth gauge
checkout_queue_depth{queue="urgent"} 4
checkout_queue_depth{queue="normal"} 12

# HELP checkout_build_info Build identity of checkout service.
# TYPE checkout_build_info gauge
checkout_build_info{version="2.4.1",commit="a1b2c3"} 1
~~~

`checkout_build_info` dùng `gauge=1` làm mẫu info ở legacy Prometheus text. **Không mặc định** OpenMetrics Info type có cùng wire representation: hãy phân biệt exposition format.

## 3. OpenMetrics, Content-Type và tên UTF-8 trong Prometheus hiện đại

### 3.1. Không trộn `text/plain` và OpenMetrics một cách ngẫu nhiên

Hai ví dụ HTTP response headers:

~~~http
Content-Type: text/plain; version=0.0.4
~~~

~~~http
Content-Type: application/openmetrics-text; version=1.0.0
~~~

OpenMetrics text 1.0 yêu cầu marker kết thúc:

~~~text
# EOF
~~~

Marker `# EOF` là phần của OpenMetrics text, **không phải yêu cầu của Prometheus text 0.0.4**. Nếu exporter khai báo OpenMetrics 1.0 nhưng quên EOF, scrape có thể fail vì payload không đúng hợp đồng. Nếu khai báo text/plain mà gửi body chỉ tương thích với cú pháp OpenMetrics, không được suy parser sẽ tự nhận diện “dù gì cũng text”.

OpenMetrics có thêm metadata `# UNIT`, start/created timestamps, exemplars và types như Info/StateSet/GaugeHistogram theo đặc tả tương ứng. **OpenMetrics 2.0** đang ở trạng thái draft trong tài liệu được tham chiếu; không mặc định client/server production dùng 2.0.

### 3.2. Content negotiation: `Accept` và `Content-Type`

Prometheus gửi yêu cầu scrape với những giao thức ưu tiên trong `Accept`, phụ thuộc `scrape_protocols` và feature settings. Exporter phải trả đúng media type thực tế được chọn qua `Content-Type`.

Khi debug, dùng:

~~~bash
curl -i -H 'Accept: text/plain;version=0.0.4' \
  'http://127.0.0.1:9102/metrics'
~~~

Nếu application xuất OpenMetrics có thể thử:

~~~bash
curl -i -H 'Accept: application/openmetrics-text;version=1.0.0' \
  'http://127.0.0.1:9102/metrics'
~~~

Các lệnh trên chỉ áp dụng **endpoint lab**, không gửi auth token/headers nhạy cảm vào output công khai. Một `curl` không nhất thiết tái tạo đầy đủ negotiated `Accept` hoặc relabeling behavior của Prometheus; so thêm actual target scrape config và headers khi cần.

### 3.3. Prometheus v3 và `Content-Type`

Theo tài liệu hiện hành, từ Prometheus 3.0, target phải trả **Content-Type parse được và được hỗ trợ**. Một exporter trước đây trả HTML/plain JSON hoặc thiếu header nhưng tình cờ được scrape ở Prometheus cũ có thể fail sau upgrade.

Một số versions hỗ trợ cấu hình fallback như `fallback_scrape_protocol` khi target có Content-Type thiếu/không hợp lệ, nhưng đó là **biện pháp tương thích có chủ đích**, không nên che lỗi exporter mãi mãi. Khi có thể, sửa exporter trả media type đúng ngay tại nguồn.

### 3.4. UTF-8 names và escaping schemes

Prometheus hỗ trợ **UTF-8 metric/label names** theo scheme/protocol, không chỉ bộ ký tự legacy. Tên chứa dấu chấm như `http.server.duration` không nên bị gọi là “luôn sai cú pháp” trên mọi Prometheus v3 setup.

Tuy nhiên:

- Legacy names thường dùng mẫu `[a-zA-Z_:][a-zA-Z0-9_:]*` cho metric, và labels giới hạn ký tự phù hợp (không tự dùng prefix double underscore).
- Những tên không hợp legacy có thể phải dùng cú pháp **quoted metric name** trong exposition và escape scheme đúng.
- `metric_name_validation_scheme` và `metric_name_escaping_scheme` trong scrape config, client negotiation, exporter và phiên bản backend cần tương thích.
- Schemes như `allow-utf-8`, `underscores`, `dots`, `values` có thể đổi **metric identity**, làm dashboards/recording rules query tên mới.
- Một phép thay mọi dấu chấm thành underscore không bảo đảm injective: `a.b` và `a_b` có thể đụng tên sau translation.

**Khuyến nghị cho contract CI:** cố định scheme/translation strategy, kiểm tra xem có collision sau escape hay không; đừng hardcode parser legacy cho một endpoint đã cố ý phục vụ UTF-8 names.

### 3.5. Protobuf exposition và native histogram

Prometheus vẫn hỗ trợ protobuf exposition theo `io.prometheus.client.MetricFamily` với Content-Type/encoding phù hợp, có thể chứa **native histograms** dưới dạng composite samples. Dữ liệu binary **không phải văn bản để pipe thẳng** sang `promtool check metrics` như text snapshot.

Nếu bật native histogram/scrape protobuf, cần client library và tool hỗ trợ wire protocol thực, test parse round-trip, histogram schema/zero bucket/count/sum và TSDB/PromQL behavior. Không khẳng định mọi native histogram có các dòng `_bucket{le=...}`; đó là representation của **classic histogram**.

### 3.6. Một bảng phân biệt định dạng

| Hạng mục | Prometheus text 0.0.4 | OpenMetrics text 1.0 | Protobuf exposition |
|---|---|---|---|
| Content-Type | `text/plain;version=0.0.4` | `application/openmetrics-text;version=1.0.0` | `application/vnd.google.protobuf` với proto/encoding params |
| Body readable | Có | Có | Không, binary |
| EOF marker | Không yêu cầu `# EOF` | Bắt buộc | Không dùng text marker |
| HELP/TYPE | Có | Có, cùng metadata mở rộng | Trong schema |
| Histogram classic | `_bucket`/`_sum`/`_count` | Có theo spec | Có |
| Native histogram composite | Không như text classic | Support phụ thuộc spec/version | Có theo schema |
| UTF-8 names | Phụ thuộc phiên bản/scheme, quoted syntax | Hỗ trợ chuẩn spec | UTF-8 fields |
| Validation | Parser/linter tương ứng | OpenMetrics parser/spec checker | Protobuf decoder/semantic checker |

## 4. Kiểm tra metric type: parser thấy gì và người vận hành phải kiểm gì

### 4.1. Counter

~~~text
# HELP jobs_completed_total Total jobs completed since process start.
# TYPE jobs_completed_total counter
jobs_completed_total{queue="critical"} 150
~~~

**Bất biến ngữ nghĩa:** Không giảm trong cùng một epoch, trừ reset/restart. `rate()`/`increase()` giả định counter semantics, không thể được sửa bằng một dòng TYPE nếu instrumentation thực xuất delta mỗi phút.

Cần test **nhiều snapshots**, vì từ một sample 150 không thể biết metric có giảm về 140 ở lần sau hay không.

### 4.2. Gauge

~~~text
# HELP jobs_running Currently running jobs.
# TYPE jobs_running gauge
jobs_running{queue="critical"} 8
~~~

Gauge được phép tăng/giảm và có thể âm khi có ý nghĩa (chênh lệch nhiệt độ, balance...). Không vì thấy giá trị giảm mà gán lỗi, cũng không dùng `rate(jobs_running[5m])` như counter throughput.

### 4.3. Classic histogram

~~~text
# HELP api_request_duration_seconds Request latency in seconds.
# TYPE api_request_duration_seconds histogram
api_request_duration_seconds_bucket{le="0.1"} 3
api_request_duration_seconds_bucket{le="0.5"} 8
api_request_duration_seconds_bucket{le="+Inf"} 10
api_request_duration_seconds_sum 2.4
api_request_duration_seconds_count 10
~~~

Đây là **một metric family**, nhưng nó sinh nhiều time series. Với count=10:

- Bucket `le="0.1"` có 3 observations ≤0.1 s.
- Bucket `le="0.5"` có 8 observations ≤0.5 s, đã **bao gồm** 3 observations của bucket 0.1.
- Bucket `+Inf` có 10 observations, phải bằng `_count`.

Không cộng các giá trị 3+8+10 để tính count; các buckets là **cumulative theo ngưỡng**. Qua thời gian, các bucket/count của một classic counter histogram còn là counter tăng trừ reset.

### 4.4. Summary

~~~text
# HELP api_request_duration_seconds_summary Request latency summary in seconds.
# TYPE api_request_duration_seconds_summary summary
api_request_duration_seconds_summary{quantile="0.5"} 0.15
api_request_duration_seconds_summary{quantile="0.9"} 0.40
api_request_duration_seconds_summary_sum 24.5
api_request_duration_seconds_summary_count 200
~~~

Các quantile label values phải trong `[0,1]`, và theo quy ước samples sắp tăng numerically. `_count` là tổng observations, `_sum` là tổng values; quantiles thể hiện ước lượng trên cửa sổ ứng dụng quyết định, **không có tính cộng giữa các instance** như histogram bucket counters.

Một parser có thể chấp nhận số `quantile=0.9` mà vẫn không xác minh thuật toán ước lượng percentile đúng; cần kiểm thử instrumentation/series bằng dữ liệu có phân phối biết trước.

### 4.5. Untyped và type metadata drift

Trong Prometheus text, nếu thiếu `# TYPE`, metric là `untyped` theo đặc tả. Một exporter được deploy bản A có `# TYPE cache_hits_total counter` nhưng bản B có `# TYPE cache_hits_total gauge` sẽ tạo **contract conflict** theo tên chung, ngay cả khi cả hai payload có thể parse riêng.

Đáng chú ý: Prometheus TSDB **không luôn lưu type metadata tĩnh cho mọi float series**; việc một target xuất gauge và target khác xuất counter cùng tên chưa chắc bị ingestion từ chối tức thì. Người dùng có thể query chung và tạo sai số.

### 4.6. Bảng loại dữ liệu và query đúng

| Loại | Giá trị có thể giảm? | PromQL thường dùng | Lỗi cần tìm |
|---|---|---|---|
| Counter cumulative | Chỉ khi reset | `rate`, `increase`, `resets` | Giá trị là delta/gauge trá hình |
| Gauge | Có | `avg_over_time`, `max_over_time` | Đặt `_total`/TYPE counter sai |
| Classic Histogram | Bucket/count counters | `rate(_bucket)`, `histogram_quantile` | Thiếu +Inf, bucket không monotonic |
| Native Histogram | Composite sample, counter/gauge flavor | `rate(metric)` và histogram functions khi tương thích | Schema/count/reset/mixed sample kinds |
| Summary | Quantile gauges + cumulative sum/count | `rate(_sum/_count)`, đọc quantile trực tiếp | Aggregate quantiles qua instances như bucket |
| Untyped | Không có cam kết | Phụ thuộc contract | Thiếu HELP/TYPE và semantics mơ hồ |

**Ranh giới:** Với histogram có observations âm, `_sum` có thể giảm dù count tăng; khi dùng `rate(_sum)` phải kiểm tra assumption về dấu quan sát. Native histogram còn có semantics counter/gauge samples riêng, không tự đánh đồng với float series.


## 5. Lỗi định dạng nào cần bắt trước khi deploy?

### 5.1. Thiếu newline cuối response

Trong Prometheus text format 0.0.4, **dòng cuối phải kết thúc LF**. Đây là lỗi dễ xuất hiện khi tự viết exporter bằng string concatenation và chỉ xuất một sample. Một trình duyệt vẫn hiển thị text bình thường, nhưng parser theo format có thể từ chối.

Không suy rằng nhìn “có xuống dòng” trong terminal đồng nghĩa byte cuối chắc chắn `0x0A`. CI nên kiểm tra cả bytes/encoding, không chỉ regular expression tìm metric names.

### 5.2. TYPE sau sample

Ví dụ sai thứ tự:

~~~text
checkout_requests_total 42
# TYPE checkout_requests_total counter
~~~

Theo đặc tả, `TYPE` của một metric phải xuất hiện **trước sample đầu tiên** trong exposition. Có thể bắt bằng parser/contract test; không sửa bằng cách chỉ đổi comment HELP khi exporter vẫn đang stream samples trước metadata.

### 5.3. TYPE trùng lặp hoặc xung đột

~~~text
# TYPE queue_depth gauge
# TYPE queue_depth counter
queue_depth 12
~~~

Một family không được có nhiều dòng TYPE. Một code path tạo metric Gauge và path khác tạo Counter cùng name trong một registry cũng là thiết kế sai, ngay cả khi framework bắt lỗi lúc đăng ký.

Sửa **tên/loại instrumentation tại nguồn**; không dùng metric relabel để đổi `__name__` và giả vờ hai ngữ nghĩa là một.

### 5.4. HELP nhiều lần hoặc mô tả trôi theo request

~~~text
# HELP task_errors_total Errors counted so far.
# HELP task_errors_total Number of errors in latest minute.
# TYPE task_errors_total counter
task_errors_total 7
~~~

Hai HELP cho cùng tên vi phạm format. Vấn đề nghiêm trọng hơn: hai descriptions mâu thuẫn về **cumulative vs time window**, phải được thống nhất trong metric contract.

### 5.5. Label value không được quote/escape

Sai:

~~~text
checkout_requests_total{method=GET,status="200"} 7
~~~

Cần label value trong dấu quote:

~~~text
checkout_requests_total{method="GET",status="200"} 7
~~~

Sai khi có dấu quote trong value nhưng không escape:

~~~text
exporter_error{message="file "abc" not found"} 1
~~~

Đúng:

~~~text
exporter_error{message="file \"abc\" not found"} 1
~~~

Nếu metric name/label name chứa non-legacy characters, phải dùng **quoted syntax/escaping scheme đúng** thay vì coi mọi ký tự Unicode đều có thể đặt trong field unquoted.

### 5.6. Duplicate label key

Ví dụ có vấn đề:

~~~text
http_requests_total{method="GET",method="POST"} 9
~~~

Cùng một sample không thể có hai giá trị khác nhau cho cùng label key mà vẫn giữ identity rõ ràng. Sửa emitter tạo nhãn một lần; không tùy tiện chọn “giá trị cuối” vì tool/runtime có thể áp logic khác.

### 5.7. Duplicate metric name + label set

~~~text
http_requests_total{method="GET",code="200"} 9
http_requests_total{code="200",method="GET"} 10
~~~

Hai dòng có **cùng identity** bất chấp thứ tự labels, nhưng giá trị khác nhau. Đặc tả yêu cầu một unique combination của metric name và labels cho mỗi sample; ingestion behavior có thể không xác định/khác theo parser.

Một nguyên nhân thường gặp là hai collectors được ghép text exposition vào cùng endpoint mà không tách target identity. Không sửa bằng cách đổi thứ tự labels; cần đặt ownership/registration đúng.

### 5.8. Family bị tách nhóm không nhất quán

~~~text
# HELP worker_jobs_total Completed jobs.
# TYPE worker_jobs_total counter
worker_jobs_total{queue="a"} 5

# HELP worker_queue_depth Current queue.
# TYPE worker_queue_depth gauge
worker_queue_depth 2

worker_jobs_total{queue="b"} 7
~~~

Đặc tả Prometheus text yêu cầu **các dòng của một family tập trung vào một nhóm**. Đừng dùng stream generator phát các dòng của family A, rồi family B, rồi quay lại family A. Các client libraries chuẩn đã xử lý nhóm; tự build text nên có test ordering.

### 5.9. Sai giá trị số hoặc timestamp

Sai:

~~~text
worker_jobs_total{queue="a"} "12"
~~~

Sample value phải là floating-point syntax, không phải string JSON. Timestamp explicit (nếu có) phải là số nguyên Unix **milliseconds** trong Prometheus text 0.0.4; gửi seconds timestamp có thể đặt mẫu cách hiện tại hàng chục năm hoặc bị từ chối theo ingest rules.

Ví dụ hợp lệ về grammar:

~~~text
worker_jobs_total{queue="a"} 12 1735689600000
~~~

Nhưng timestamp mẫu minh họa này không nên được copy vào exporter runtime: dữ liệu cổ có thể bị drop vì out-of-bounds/staleness. Với exporters chuẩn, **không gắn timestamp nếu không thật sự cần**.

### 5.10. HTTP response HTML/JSON thay vì text/protobuf

Một reverse proxy có thể trả trang login HTML với status 200, hoặc exporter handler trả JSON error trong khi `Content-Type: text/plain`. `curl` nhìn thấy nội dung, nhưng Prometheus parser không tìm thấy sample hợp lệ.

Cần kiểm tra **status, Content-Type và body**; nếu client bị redirect đến login, xem auth/Ingress. Không chỉ grep một metric name để kết luận endpoint đúng protocol.

### 5.11. Tổng hợp lỗi định dạng

| Ví dụ | Tầng lỗi | Cách sửa |
|---|---|---|
| Thiếu LF cuối | Wire/format | Emit newline |
| `# TYPE` sau sample | Exposition grammar | Đưa TYPE trước samples |
| Hai TYPE/HELP cho một family | Metadata | Đăng ký một metric definition |
| Label value không quote | Sample grammar | Escape/serialize chuẩn |
| Trùng label key | Identity/grammar | Sửa emitter |
| Hai samples cùng identity | Uniqueness | Một owner cho một sample |
| Trộn family A/B/A | Grouping | Serialize theo metric family |
| Giá trị là JSON string | Sample grammar | Số float |
| Timestamp nhầm seconds/milliseconds | Temporal semantics | Không emit hoặc dùng đúng ms |
| Header OpenMetrics nhưng thiếu EOF | Protocol | Emit EOF đúng format |
| HTTP 200 body là HTML | Content negotiation/proxy | Sửa endpoint/auth |

## 6. Nhãn và tên metric: phát hiện bất nhất identity

### 6.1. Một time series được định danh thế nào?

Theo Prometheus data model, series identity là **metric name + tập nhãn key/value**. Ví dụ:

~~~text
api_http_requests_total{service="checkout",method="GET",status="200"} 120
api_http_requests_total{service="checkout",method="POST",status="200"} 32
~~~

Đây là **hai time series hợp lệ** của một family. Nhưng:

~~~text
api_http_requests_total{method="GET",service="checkout",status="200"} 120
api_http_requests_total{status="200",method="GET",service="checkout"} 122
~~~

nếu xuất cùng một lần scrape là **duplicate identity**, không phải hai series vì labels đổi vị trí.

### 6.2. Label key vắng vs label có giá trị rỗng

Một metric family có thể có:

~~~text
api_http_requests_total{method="GET",status="200"} 120
api_http_requests_total{method="GET",status="200",zone="a"} 40
~~~

Parser có thể coi đây là hai series khác nhau theo labels; việc không phải tất cả series có label `zone` **không nhất thiết lỗi cú pháp**. Nhưng nếu dashboard query `sum by(zone)` và một nhóm không có zone, bạn có thể đánh mất cách phân vùng mong muốn.

Một label vắng và label tồn tại với giá trị chuỗi rỗng có semantics PromQL đặc biệt: matcher `zone=""` thường chọn cả series thiếu `zone` theo quy tắc matching labels rỗng. Không dùng string empty như một giá trị định danh giả rồi tưởng tách được nguồn có nhãn và nguồn thiếu nhãn.

### 6.3. Schema drift qua versions

Bản A:

~~~text
http_requests_total{method="GET",status="200"} 100
~~~

Bản B:

~~~text
http_requests_total{method="GET",status_code="200"} 110
~~~

Cả hai hợp lệ nhưng một query `sum by(status)(rate(http_requests_total[5m]))` có thể làm nhóm `status` thiếu ở B. Đây là **contract regression** cần test qua nhiều instance/versions. Migration nên có dual-read hoặc recording rules tương thích trong thời gian chuyển đổi, không tự “tạo alias” bằng copy samples hai lần gây đếm đôi.

### 6.4. Không trộn units cùng metric name

Sai ngữ nghĩa:

~~~text
# Instance A: unit seconds
checkout_latency_seconds 0.25

# Instance B: unit milliseconds nhưng cùng name
checkout_latency_seconds 250
~~~

Parser từng instance có thể PASS; PromQL `avg(checkout_latency_seconds)` trộn hai đơn vị và không còn ý nghĩa. Sửa B đổi sang seconds ở nguồn hoặc dùng tên/translation nhất quán. Quy ước tên `_seconds`, `_bytes`, `_ratio` làm hành vi dễ kiểm toán, không phải cơ chế ép kiểu tự động.

### 6.5. Chọn tên thể hiện quantity/type

| Đại lượng | Tên/loại hợp lý | Lỗi dễ gặp |
|---|---|---|
| Số request kể từ khởi tạo | `api_requests_total` Counter | `api_requests_current` nhưng vẫn Counter |
| Số request đang thực thi | `api_requests_in_flight` Gauge | Gắn `_total` dù có giảm |
| Bộ nhớ đang sử dụng | `process_resident_memory_bytes` Gauge | Giá trị MB nhưng suffix bytes |
| Tổng CPU seconds tiêu thụ | `process_cpu_seconds_total` Counter | Lấy gauge CPU% rồi đặt tên total |
| Duration distribution | `api_request_duration_seconds` Histogram | Chỉ xuất sum/count nhưng ghi TYPE gauge |
| Tỷ lệ lỗi dạng fraction | `api_error_ratio` Gauge/recorded expression | 85 thay vì 0.85 mà ghi ratio |
| Kích thước phản hồi | `api_response_size_bytes` Histogram | Trộn KiB với bytes |
| Build/revision | `api_build_info` gauge=1 hoặc Info | Label commit chứa dữ liệu không giới hạn |

Tên có suffix chỉ là **hợp đồng dễ đọc**; test phải so với phép đo thật, không coi tên đẹp là giá trị đúng.

### 6.6. Nhãn reserved và target labels

Những label names bắt đầu bằng `__` thường dành cho hệ thống nội bộ của Prometheus (ví dụ `__name__`, `__address__`, `__meta_*`); tránh xuất hoặc relabel vào chúng ở exporter ngoài ngữ cảnh kỹ thuật được hỗ trợ.

`job` và `instance` thường được Prometheus gắn theo target. Nếu exporter xuất labels cùng tên hoặc bật `honor_labels`, identity có thể bị thay đổi/collision. Một test chỉ pipe raw `/metrics` không kiểm tra **labels sau target/metric relabeling**, vì thế cần staging scrape/Targets và TSDB labels.

### 6.7. Dynamic labels dẫn đến series explosion

Một nhãn như `request_id` trên `api_requests_total` tạo series mới cho gần như mỗi request:

~~~text
api_requests_total{request_id="r-001"} 1
api_requests_total{request_id="r-002"} 1
api_requests_total{request_id="r-003"} 1
~~~

Exposition hoàn toàn có thể parse và lint PASS, nhưng cardinality tăng theo traffic. Thay bằng dimensions có giới hạn như `method`, `route` (template `/users/:id` thay vì raw `/users/123`), `status_class`. Đưa request IDs sang logs/traces.

### 6.8. Kiểm tra nhãn theo hợp đồng

Với mỗi metric family quan trọng, thống nhất:

~~~text
Metric: api_http_requests_total
Type: Counter
Unit: requests
Mandatory labels: service, method, status_class
Optional labels: region
Forbidden labels: user_id, email, request_id, raw_path
Allowed values:
  method in GET/POST/PUT/DELETE/OTHER
  status_class in 2xx/3xx/4xx/5xx
Owner: checkout-observability
Query contract: sum by (service, status_class) (rate(...[5m]))
~~~

Việc giữ danh sách nhãn bắt buộc và forbidden làm CI có thể bắt **data contract drift** mà promtool lint đơn lẻ không thể biết.

### 6.9. Không tự tạo metric bằng xóa labels

Nếu hai raw series khác nhau:

~~~text
api_requests_total{pod="a",method="GET"} 100
api_requests_total{pod="b",method="GET"} 80
~~~

rồi `metric_relabel_configs` drop label `pod`, cả hai có thể trở thành `api_requests_total{method="GET"}` trong **một target** và gây collision/duplicate samples. Phải hiểu target identity/labels sau relabeling, không “giảm cardinality” bằng cách gộp labels không có aggregation.

Aggregation nên làm bằng PromQL/recording rules khi có ngữ nghĩa rõ, ví dụ rate từng counter rồi sum, không xóa nhãn phân biệt nguồn trước ingest.

## 7. Kiểm thử ngữ nghĩa qua nhiều scrape

### 7.1. Một snapshot không đủ chứng minh Counter

Giả sử exporter là:

~~~text
t=00:00 jobs_processed_total 100
t=00:30 jobs_processed_total 130
t=01:00 jobs_processed_total 119
~~~

Nếu process **không** restart và số jobs xử lý không thể bị giảm, điểm 119 là dấu hiệu counter semantics bị vi phạm. Nếu process restart ở 00:45, counter reset hợp lệ và giá trị sau restart có thể nhỏ hơn trước.

Cần test kèm **process start time/epoch metadata**, không báo lỗi Counter mỗi khi thấy reset. Với native histogram counter, reset semantics còn liên quan buckets/schema.

### 7.2. Test một Gauge giảm hợp lệ

~~~text
t=00:00 queue_depth 10
t=00:30 queue_depth 5
t=01:00 queue_depth 12
~~~

Nếu TYPE gauge và dữ liệu diễn tả queue depth, đây là hành vi bình thường. Nếu TYPE counter, đó là lỗi contract, dù cả ba số đều non-negative.

### 7.3. Counter = raw delta trá hình

Một exporter xuất `requests_total` bằng số requests **trong 30 giây vừa qua**:

~~~text
t=00:30 requests_total 8
t=01:00 requests_total 5
t=01:30 requests_total 12
~~~

Exporter có thể parse PASS. Nhưng `rate(requests_total[5m])` diễn giải giảm 8→5 là reset, dẫn tới throughput sai. Đây là lỗi **temporal aggregation/metric type**, không phải format.

Sửa instrumentation xuất cumulative Counter; nếu pipeline OTel sử dụng delta, cần conversion/backend query semantics đúng. Không đổi tên `_total` để “che” vấn đề.

### 7.4. Counter reset không đồng nghĩa exporter hỏng

Các nguyên nhân giảm Counter cần phân biệt:

- Process restart/rollout hợp lệ.
- State bị mất do exporter tự lập tổng không bền.
- Một endpoint/load balancer gửi scrapes xen kẽ hai replica có counter value khác nhau.
- Nhãn `instance`/`pod` bị xóa khiến hai sources trộn identity.
- Exporter xuất delta nhưng gắn TYPE Counter.
- Application bug dùng `set(value)` trên Counter nội bộ.
- Mẫu out-of-order hoặc timestamp explicit sai.

Đừng kết luận nguyên nhân từ `resets()` đơn lẻ. So `process_start_time_seconds`, Pod lifecycle, target endpoint, raw samples và relabel config.

### 7.5. Consistency của HELP/TYPE qua nhiều replicas

Release A:

~~~text
# HELP api_payload_bytes Size of most recent payload in bytes.
# TYPE api_payload_bytes gauge
api_payload_bytes 512
~~~

Release B:

~~~text
# HELP api_payload_bytes Total payload bytes sent since process start.
# TYPE api_payload_bytes counter
api_payload_bytes 123456
~~~

Cùng metric name nhưng khác quantity/type; mỗi target độc lập có thể scrape được. Query trên cả hai tạo dữ liệu vô nghĩa. Một CI contract test phải so **metric family metadata giữa tất cả versions đang cùng tồn tại**, không chỉ build HEAD trên một Pod.

### 7.6. Consistency qua thời gian và across labels

Cùng family có thể có values khác nhau cho các nhãn như status/method, nhưng **đơn vị và metric kind** phải giống nhau. Không nên dùng `result="duration"` và `result="size"` để nhét hai quantities khác nhau vào một family. Nếu `sum()`/`avg()` qua mọi label values trở nên vô nghĩa về quantity, có thể đã thiết kế sai family.

### 7.7. Detect chênh lệch dữ liệu trước/sau deploy

Ghi baseline:

~~~text
Metric family present?:
HELP/TYPE/unit unchanged?:
Mandatory label keys unchanged?:
Cardinality per metric family:
Active targets and expected job labels:
Sample counts after metric relabeling:
Counter reset frequency:
Histogram buckets/count/sum:
Business PromQL canaries and alerting rules:
~~~

Nếu chỉ so số lượng metrics tổng cộng, một family quan trọng có thể biến mất trong khi một debug family mới tăng số series và tổng vẫn “không đổi”.

## 8. Histogram/Summary: kiểm thử cấu trúc và các bất biến toán học

### 8.1. Histogram buckets phải tăng theo ngưỡng

Một classic histogram đúng cho 10 observations:

~~~text
api_duration_seconds_bucket{le="0.1"} 3
api_duration_seconds_bucket{le="0.5"} 8
api_duration_seconds_bucket{le="+Inf"} 10
api_duration_seconds_sum 2.4
api_duration_seconds_count 10
~~~

Trong cùng label set khác `le`, bucket values phải thỏa:

\[
0 \le b_{0.1} \le b_{0.5} \le b_{+\mathrm{Inf}} = \mathrm{count}.
\]

Và nếu là classic counter histogram, values của mỗi `_bucket`/`_count` phải không giảm **qua thời gian** trừ reset. Cả hai trục (threshold, time) đều cần test.

### 8.2. Histogram thiếu `+Inf` hoặc khác `_count`

Ví dụ lỗi semantics:

~~~text
api_duration_seconds_bucket{le="0.1"} 3
api_duration_seconds_bucket{le="0.5"} 8
api_duration_seconds_count 10
~~~

Thiếu bucket `+Inf` trong representation classic histogram. Hoặc:

~~~text
api_duration_seconds_bucket{le="+Inf"} 9
api_duration_seconds_count 10
~~~

sai invariant `+Inf == _count`. Parser/linter có thể bắt được một số cấu trúc, nhưng **không mặc định mọi tool đều kiểm đủ toán học của mọi histogram**. Viết test có fixture expectations.

### 8.3. Bucket values giảm khi le tăng

~~~text
api_duration_seconds_bucket{le="0.1"} 8
api_duration_seconds_bucket{le="0.5"} 3
api_duration_seconds_bucket{le="+Inf"} 10
~~~

Không hợp ngữ nghĩa bucket cumulative theo ngưỡng: tại `0.5` không thể ít observations hơn ở `0.1`. `histogram_quantile()` có thể sửa/điều chỉnh nhẹ monotonicity theo implementation, nhưng đó không phải giấy phép exporter phát dữ liệu sai.

### 8.4. Các dimensions phải nhóm đúng

~~~text
api_duration_seconds_bucket{service="checkout",le="0.5"} 8
api_duration_seconds_bucket{service="billing",le="+Inf"} 10
api_duration_seconds_count{service="checkout"} 10
~~~

Không thể so bucket của billing với count của checkout. Test invariants phải **group theo tất cả labels ngoài `le`**. Những labels được copy từ Kubernetes/OTel resource phải có schema thống nhất cho các components của cùng family.

### 8.5. Schema bucket drift giữa replicas

Replica A dùng bounds `[0.1,0.5,1.0]`, Replica B dùng `[0.2,0.6,2.0]`. Cả hai có histogram hợp lệ, nhưng khi aggregate classic histogram buckets theo `le`, những series khác boundaries có thể bị thiếu/không thể so chính xác.

Cần thống nhất bucket policy trước deploy, hoặc chuyển sang native histograms có merge semantics phù hợp nếu ecosystem hỗ trợ. Không drop nhãn `le` để “gộp buckets”.

### 8.6. Summary quantiles không cộng được

~~~text
# TYPE checkout_latency_seconds summary
checkout_latency_seconds{quantile="0.5",instance="a"} 0.2
checkout_latency_seconds{quantile="0.5",instance="b"} 0.4
checkout_latency_seconds_sum{instance="a"} 10
checkout_latency_seconds_sum{instance="b"} 20
checkout_latency_seconds_count{instance="a"} 50
checkout_latency_seconds_count{instance="b"} 50
~~~

`0.2+0.4=0.6` **không phải median tổng hợp**. Một Summary có thể parse hợp lệ nhưng PromQL `sum by(service)(metric{quantile="0.5"})` sai ngữ nghĩa. Có thể dùng `sum(rate(_sum))/sum(rate(_count))` tính **mean** khi observations phù hợp, nhưng không khôi phục quantile toàn hệ thống từ riêng các quantiles.

### 8.7. Quantile bounds và count consistency

Summary quantile labels phải đại diện tỷ lệ trong `[0,1]`; `quantile="1.2"` là bất thường/sai contract. Một Summary với `_count=0` có thể không có quantile values hoặc biểu diễn missing/NaN theo implementation. Không gán “0th percentile = 0 giây” khi không có observations.

Count và sum qua snapshots cũng có thể reset; nếu instrument duration âm, `_sum` có thể giảm dù `_count` tăng.

### 8.8. Native histogram khác classic histogram

Native histogram là **composite sample** có schema, zero bucket, positive/negative buckets và count/sum, thường qua protobuf exposition. Test cần đúng client library/protocol; không áp test “có `_bucket{le=...}`” vào native hist.

Những vấn đề có thể xảy ra:

- Counter histogram đổi schema/zero threshold không được merge tương thích.
- Số count/buckets không đồng bộ.
- Đồng nhất name bị trộn float samples và native histogram samples theo thời gian.
- Backend/query version không hỗ trợ native hist đầy đủ.
- Chuyển từ classic sang native làm thay đổi query contracts (ví dụ `histogram_quantile(rate(...))`).

Test end-to-end cần xem sample type trên backend và PromQL functions, không chỉ grep raw `/metrics`. Hãy xác minh content negotiation/`scrape_native_histograms` và version của client/server.

### 8.9. Bộ invariants để đưa vào CI

| Metric family | Invariant | Bối cảnh |
|---|---|---|
| Counter | Không giảm trừ reset hợp lệ | Theo một series qua thời gian |
| Gauge | Có thể tăng/giảm | Test quantity/unit, không chỉ monotonic |
| Classic histogram | Bucket theo `le` không giảm | Trong một snapshot, cùng labels |
| Classic histogram | `+Inf == _count` | Mỗi label group |
| Classic histogram | `_count`/buckets tăng theo thời gian trừ reset | Cùng target/epoch |
| Histogram | Bounds/schema ổn định hoặc migration có plan | Qua versions/replicas |
| Summary | `0≤quantile≤1` | Nhãn quantile |
| Summary | Không cộng quantiles giữa instances | Query contract |
| Tất cả | Unit/name/type nhất quán | Cross-version/tenant |
| Tất cả | Không có duplicate identity | Mỗi scrape + sau relabeling |


## 9. Sử dụng `promtool check metrics` đúng mục đích

### 9.1. Đây là công cụ kiểm tra **exposition**, không phải test rules

Theo Prometheus command-line documentation, `promtool check metrics` đọc **metrics qua standard input** và lint tính nhất quán/quy ước, có tùy chọn phân tích cardinality.

Một ví dụ trên máy lab có file snapshot:

~~~bash
cat metrics.prom | promtool check metrics
~~~

Lấy response text từ một exporter đã được phép truy cập:

~~~bash
curl -fsS 'http://127.0.0.1:9102/metrics' \
  | promtool check metrics
~~~

Xem thêm thông tin cardinality:

~~~bash
curl -fsS 'http://127.0.0.1:9102/metrics' \
  | promtool check metrics --extended
~~~

Tạm tắt **lint quy ước** để tập trung vào mức parsing mà công cụ hỗ trợ:

~~~bash
cat metrics.prom | promtool check metrics --lint=none
~~~

**Không hiểu `--lint=none` là “bỏ toàn bộ parse/validity checks”**; nó chủ yếu tắt rule lint, parser vẫn phải đọc được dữ liệu. Mặt khác, parser PASS **không** bao hàm mọi semantic/type/identity invariants trên nhiều snapshots.

### 9.2. `--extended` kiểm tra cardinality gì?

`promtool check metrics --extended` in các thống kê liên quan metric series/cardinality của payload đã được cung cấp. Nó giúp phát hiện một exporter sau deploy tăng từ 500 lên 50.000 series.

Nhưng:

- Một snapshot không phản ánh tất cả series từng tồn tại trong retention.
- Một exporter ở một target không đại diện cho 200 replicas.
- Các labels bị relabel drop/rename sau scrape có thể làm TSDB cardinality khác raw exposition.
- Một metric có 2 labels mỗi label 100 values không luôn tạo đúng 10.000 series; đó là **upper-bound tổ hợp** nếu mọi cặp đều xuất hiện.
- Công cụ không biết series nào là “đúng theo SLO contract”; cần baseline được review.

### 9.3. `--lint=all|none` và exit code

`--lint=all` là lựa chọn kiểm tra lint được docs hỗ trợ; `none` tắt lint. CI nên thu **exit status + stderr/stdout**, và quy định warnings nào làm build fail theo version thực. Không hardcode “mọi warning luôn exit 1” hoặc “mọi không tuân convention đều là lỗi parser”.

Ví dụ CI shell:

~~~bash
set -euo pipefail
curl --fail --silent --show-error \
  'http://127.0.0.1:9102/metrics' \
  | promtool check metrics --extended
~~~

`set -o pipefail` giúp lệnh curl thất bại không bị che bởi pipeline cuối thành công. Một snapshot rỗng vẫn có thể không vi phạm một số parser checks: thêm **contract assertions** về những family bắt buộc.

### 9.4. Đừng nhầm các câu lệnh promtool

| Câu lệnh | Kiểm cái gì? | Không bảo đảm |
|---|---|---|
| `promtool check metrics` | Exposition text qua stdin và lint | SLO semantics, thời gian, nhiều targets |
| `promtool check metrics --extended` | Thống kê cardinality trên payload | TSDB retention cardinality toàn hệ thống |
| `promtool check config prometheus.yml` | Syntax/config references của Prometheus | Exporter đang trả /metrics đúng |
| `promtool check rules rules.yml` | Syntax rules | Rules khớp metric contract thực |
| `promtool test rules tests.yml` | Rule evaluation theo input giả lập | Exporter HTTP/content type đúng |
| `promtool tsdb analyze <db-path>` | Series/churn trong TSDB thực | Exposition mới trước deploy |
| `promtool check service-discovery ...` | Discovery/relabeling cho job | Exporter instrumentation thật |

Các subcommand và options có thể thay đổi theo version. Xác minh:

~~~bash
promtool --version
promtool check metrics --help
~~~

Đừng dùng một promtool version quá cũ để kết luận một UTF-8 naming scheme mới sai. Version trong CI nên tương thích cụm Prometheus đang chạy.

### 9.5. Không test binary protobuf như plain text

Nếu exporter trả `application/vnd.google.protobuf`, pipe binary body vào text-oriented `promtool check metrics` **không phải thử nghiệm đúng protocol**. Dùng parser/protobuf decoder được hỗ trợ hoặc kiểm thử qua Prometheus scrape thực tế trong lab, cùng client library tests.

Với OpenMetrics text, cần xác minh phiên bản `promtool` có xử lý format cụ thể đúng cách. Một lệnh dùng để lint Prometheus text 0.0.4 không tự chứng minh payload OpenMetrics 1.0 có đúng `# EOF`/UNIT/exemplar semantics.

### 9.6. HTTP header cũng phải được test riêng

`promtool check metrics` đọc **body qua stdin**, nên nếu bạn dùng `curl -s` thông thường, tool **không nhìn thấy Content-Type**. Một body Prometheus text parse PASS nhưng production trả `Content-Type: application/json` vẫn có thể fail scrape.

Quy trình kiểm thử chuẩn gồm hai việc:

~~~bash
curl -fsSI 'http://127.0.0.1:9102/metrics'
~~~

~~~bash
curl -fsS 'http://127.0.0.1:9102/metrics' \
  | promtool check metrics
~~~

Một số exporter không hỗ trợ HTTP HEAD; nếu `curl -I` báo 405, dùng GET cùng `--dump-header` vào một file tạm **ở lab** hoặc `curl -i` với output đã giới hạn/được redact. Không kết luận endpoint hỏng chỉ vì HEAD không được hỗ trợ.

### 9.7. Kiểm thử snapshot có expected failures

Một chiến lược CI hữu ích lưu cả **good fixtures** và **bad fixtures**:

- Good: Counter/Gauge/Histogram/Summary có metadata và labels hợp lệ.
- Bad parse: TYPE trùng, quote sai, duplicate label key, Content-Type body mismatch.
- Bad lint: HELP mơ hồ, tên thiếu suffix/type theo policy.
- Bad semantic: Counter xuất delta, unit mismatch, histogram bucket/count sai, dynamic request_id labels.
- Bad runtime: missing target, identity collision sau relabeling, sample limit exceeded.

Đặc biệt, bad semantic fixtures có thể **PASS ở promtool**. CI phải có **test riêng** để phát hiện đúng lỗi. Đừng dựng một test kỳ vọng promtool báo lỗi cho tình huống không nằm trong phạm vi promtool.

## 10. Quan sát trên Prometheus: từ target đến TSDB

### 10.1. Một lỗi scrape cần được định vị

Dòng kiểm tra:

~~~text
Target discovery
   → HTTP response/negotiation
   → Exposition parser
   → Metric relabeling
   → Scrape/label/sample limits
   → TSDB append
   → PromQL/rules/Grafana
~~~

Một lỗi ở bước 2 có thể hiển thị `up=0`. Một lỗi ở bước 4 có thể làm business metric vắng nhưng `up=1`. Nếu target bị drop **trước scrape**, có thể không có `up` series để query. Vì vậy debug bắt đầu từ **Targets/Service Discovery**, không chỉ PromQL.

### 10.2. Bước 1 — Kiểm tra target từ API

~~~bash
curl -fsS \
  'http://127.0.0.1:9090/api/v1/targets?state=any'
~~~

Trong response, xem:

- `activeTargets` và `droppedTargets` (nếu Prometheus giữ dropped targets).
- `scrapeUrl` / `discoveredLabels` / `labels`.
- `health`, `lastScrape`, `lastError`.
- Job/instance/namespace và những relabel rules đã tác động.

`/api/v1/targets` là API Prometheus, **không phải exporter**. Nếu không có job mong đợi, lỗi có thể ở `scrape_configs`, ServiceMonitor/PodMonitor selection hoặc target relabeling, chứ chưa thể quy cho `/metrics` sai format.

### 10.3. Bước 2 — Xem response thật ở exporter

~~~bash
curl --fail --silent --show-error --include \
  'http://127.0.0.1:9102/metrics'
~~~

Kiểm tra status/Content-Type/body; dùng credential và TLS phù hợp. Với Prometheus 3.x, một endpoint trả `Content-Type: text/html` do proxy login là vấn đề protocol dù content có vẻ “chứa metric”.

Nếu dùng Kubernetes, target endpoint có thể là Pod IP:port, không phải ClusterIP Service theo cách bạn đoán. Đọc `scrapeUrl` và network policy của Prometheus Pod; một `curl` từ laptop không phải bằng chứng Prometheus Pod có quyền reach target.

### 10.4. Bước 3 — Xem self-metrics scrape

~~~promql
up{job="checkout-api"}
~~~

~~~promql
scrape_samples_scraped{job="checkout-api"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="checkout-api"}
~~~

~~~promql
scrape_duration_seconds{job="checkout-api"}
~~~

`up=1` báo lần scrape thành công theo engine; `up=0` phản ánh target scrape fail (HTTP, parser, limit, timeout...). Sample count trước/sau metric relabeling giúp nhận biết data bị drop có chủ đích.

Nếu một metric bị drop bởi `metric_relabel_configs`, `up` không nhất thiết mất vì self-metrics của scrape được sinh bởi Prometheus, không qua cùng metric relabeling như application samples. Không dùng `up=1` để xác nhận business metric còn tồn tại.

### 10.5. Bước 4 — Xem nhãn thực đã ingest

~~~promql
api_http_requests_total
~~~

~~~promql
count by (job, instance) (api_http_requests_total)
~~~

~~~promql
count by (method, status) (api_http_requests_total)
~~~

Nếu sau deploy label `status` đổi thành `status_code`, query thứ ba không còn nhóm như kỳ vọng. Trước khi chỉnh Grafana, cần đọc **raw series labels** trong Prometheus để biết metric contract mới đang là gì.

Không chạy selector quá rộng `{__name__=~".*"}` trên TSDB lớn chỉ để khám phá: query có thể tốn CPU/memory. Ưu tiên biết family/job cụ thể và dùng `/api/v1/series` với matchers/time range giới hạn nếu cần.

### 10.6. Bước 5 — So điểm dữ liệu theo thời gian

~~~promql
resets(api_http_requests_total[1h])
~~~

~~~promql
rate(api_http_requests_total[5m])
~~~

~~~promql
changes(checkout_build_info[1h])
~~~

`resets()` chỉ giúp quan sát Counter giảm theo mẫu; không xác định nguyên nhân. `changes()` với build info gauge có thể gợi ý rollout hoặc label/version changes nhưng chỉ phù hợp nếu series identity không đổi và value thay đổi; nếu build info đưa version vào label, một version mới là **series mới**, và hàm changes trên series cũ có thể không thấy version switch.

Nên kết hợp Kubernetes rollout events, process start time, raw samples, exporter logs để suy nguyên nhân chính xác.

### 10.7. Bước 6 — Chẩn đoán từ Prometheus logs

Khi parser lỗi hoặc sample limit exceeded, Targets `lastError` và logs Prometheus có thể ghi thông tin cụ thể. Không đoán chuỗi thông báo cố định theo version. Cần ghi:

~~~text
Prometheus version:
Target scrapeUrl, job, instance:
HTTP status/content type:
Last scrape and lastError:
Prometheus log message:
Sample before/after metric relabeling:
Problematic metric line/family (redacted):
Observed impact on rules/dashboard:
~~~

Không đính kèm toàn bộ `/metrics` nếu chứa nhãn nhạy cảm, bearer tokens hoặc internal topology; trích mẫu nhỏ đã redact.

## 11. Scrape limits và cấu hình: lỗi không nằm ở parser

### 11.1. Các giới hạn được Prometheus hỗ trợ

Trong `scrape_configs` có những fields:

~~~yaml
scrape_configs:
  - job_name: checkout-api
    scrape_interval: 30s
    scrape_timeout: 10s
    sample_limit: 20000
    label_limit: 30
    label_name_length_limit: 128
    label_value_length_limit: 512
    body_size_limit: 8MB
    static_configs:
      - targets: ["checkout-exporter:9102"]
~~~

**Các ngưỡng chỉ để minh họa**, không phải best default. Khi một scrape vượt `sample_limit` hoặc các label limits tương ứng, Prometheus có thể coi **toàn bộ scrape là thất bại** (không chỉ drop vài series) theo đặc tả config. `sample_limit` và label limits được áp sau metric relabeling theo docs.

`body_size_limit` là giới hạn kích thước response body đã giải nén; nếu exporter phát khối metrics quá lớn, HTTP status 200 và grammar đúng vẫn không cứu được scrape.

### 11.2. Số labels khác độ dài labels

- `label_limit`: tổng số labels trên một sample.
- `label_name_length_limit`: tối đa độ dài **bytes** của label name.
- `label_value_length_limit`: tối đa độ dài **bytes** của label value.
- `sample_limit`: số samples được chấp nhận mỗi scrape.
- `body_size_limit`: kích thước body.
- `target_limit`: số targets sau target relabeling ở một scrape config (thường không phải lỗi từng exporter).

Với UTF-8, một ký tự có thể nhiều bytes, nên không dùng `String.length` theo code units hoặc số ký tự hiển thị để đo giới hạn bytes mà không encode.

### 11.3. Parse PASS nhưng vượt limit

Ví dụ exporter mới thêm 50.000 label combinations, `promtool check metrics` vẫn parse được body. Nhưng `sample_limit: 20000` gây scrape fail sau deploy.

Khắc phục đúng là:
1. Tìm metric family gây tăng.
2. Kiểm tra label cardinality (request ID, raw path, tenant ID).
3. Điều chỉnh instrumentation/labels hoặc lọc các metrics không cần.
4. Dự toán ingestion/TSDB cost.
5. Chỉ nới limit khi có bằng chứng capacity và được phê duyệt.

Không tăng limit vô hạn chỉ để đưa target trở lại UP; việc đó có thể khiến Prometheus OOM/disk đầy.

### 11.4. Relabeling làm metric biến mất

~~~yaml
scrape_configs:
  - job_name: checkout-api
    static_configs:
      - targets: ["checkout-exporter:9102"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'debug_.*'
        action: drop
~~~

Ví dụ trên cố ý drop debug metrics. `promtool check metrics` chạy trực tiếp trên exporter vẫn thấy chúng, nhưng TSDB không chứa. Nếu label selector sai và regex ăn vào business metrics, sẽ có no-data mà parser vẫn PASS.

**Thứ tự quan trọng:** target relabeling ảnh hưởng endpoints/target labels trước scrape; metric relabeling ảnh hưởng scraped samples trước ingest; self-metrics như `up` được sinh riêng. Test cần so raw exposition và TSDB labels thực.

### 11.5. Dùng sample limits làm kiểm soát blast radius, không làm linter

Limit giúp bảo vệ ingestion nhưng không biết “Counter đang sai đơn vị” hoặc “histogram buckets có cấu trúc sai”. Kiểm tra định dạng/semantic vẫn phải ở producer/CI. Ngược lại, lint PASS không thể thay scrape limits khi exporter bất ngờ phát hàng triệu series.

### 11.6. Dự báo ảnh hưởng label mới

Giả sử endpoint có:

~~~text
methods = 4
status_classes = 5
regions = 3
instances = 20
~~~

Trần tổ hợp lý tưởng là:

\[
4 \times 5 \times 3 \times 20 = 1200\text{ series},
\]

nếu mọi combination xuất hiện cho cùng một metric family. Thêm `user_id` với 10.000 giá trị có thể nâng trần lên 12 triệu series. Số thực có thể thấp hơn/cao hơn do metrics families, endpoints và churn; đo `--extended` và TSDB status trước/sau.

## 12. Trùng series do relabeling/target identity, không do exporter text

### 12.1. Hai exporters hợp lệ nhưng ingestion collisions

Exporter A:

~~~text
# TYPE requests_total counter
requests_total{method="GET"} 100
~~~

Exporter B:

~~~text
# TYPE requests_total counter
requests_total{method="GET"} 50
~~~

Hai endpoints có raw payload tương tự là **bình thường** nếu Prometheus gắn target labels `job`/`instance` khác nhau. Nhưng nếu config/relabel xóa mất labels phân biệt nguồn, cả hai có thể trở thành một logical series bị ghi bởi nhiều writers; time series values đan xen, tạo counter resets giả hoặc duplicate timestamp conflicts.

### 12.2. `honor_labels` và collision nguồn

Nếu exporter cố ý phát `job="prod-payment"`, trong khi target thực là `job="staging-debug"`, `honor_labels`/conflict policy quyết định nhãn nào được ưu tiên/đổi tên. Trong môi trường multi-tenant, không dùng `honor_labels: true` tùy tiện với exporters chưa tin cậy vì có nguy cơ giả mạo identity.

Test phải đọc **final target labels và series labels** sau relabeling, không chỉ text body. Kubernetes ServiceMonitor/PodMonitor có thể sinh additional relabel rules do Operator tạo; cần xem loaded Prometheus config tương ứng.

### 12.3. Labeldrop sai có thể làm trùng series

~~~yaml
metric_relabel_configs:
  - action: labeldrop
    regex: "pod"
~~~

Nếu hai metrics trong cùng target trước đây chỉ khác `pod`, thao tác này có thể tạo cùng identity. Không có phép `sum` tự động tại ingestion; muốn aggregate cần PromQL hoặc instrumentation-side aggregation đúng nghĩa.

### 12.4. Khi hai metrics đều có label keys nhưng different conventions

Team A dùng `status="200"`, team B dùng `status_code="200"`. Một query tổng quát không thể group theo cả hai như một dimension mà không có normalization có chủ đích.

Tốt hơn: quy ước schema metadata và enforce trong CI; nếu đang migration, có recording rules mới/dual-query với giai đoạn chuyển, tránh emit hai series cùng data và vô tình double count.

### 12.5. Cardinality “chưa vượt limit” vẫn có thể churn nghiêm trọng

Một exporter luôn chỉ có 100 active series mỗi scrape nhưng label `build_id` thay theo mỗi deploy và `session_id` thay mỗi phút, khiến TSDB tạo nhiều series identities theo retention window. `promtool --extended` ở một snapshot có thể thấy 100, nhưng TSDB head/cardinality và churn counters cho thấy áp lực lớn hơn.

Cần so **nhiều snapshots** và TSDB metrics/trends; một snapshot đơn lẻ không đủ đánh giá churn.

## 13. Kiểm thử qua phiên bản, SDK/Collector và định dạng thương lượng

### 13.1. Một nhóm cần ít nhất ba mức compatibility

1. **Wire format:** Content-Type/Accept/encoding/protobuf schema của endpoints tương thích Prometheus version.
2. **Metric family contract:** HELP/TYPE/units/labels và histogram bucket representation ổn định.
3. **Runtime behavior:** scrape labels, query naming, recording rules/alerts và downstream Grafana/remote storage còn hợp nghĩa.

Một upgrade từ client library/OTel Collector có thể đổi **metric names và labels** dù HTTP exporter vẫn trả 200. Tương tự chuyển từ classic histogram sang native histogram có thể đổi sample type/query form mà linter text không bắt đầy đủ.

### 13.2. Contract kiểm thử mixed-version rollout

Một mô hình rollout canary:

~~~text
Replica A version 1.9:
  api_requests_total{method,code}
  api_duration_seconds_bucket{le,...}

Replica B version 2.0:
  api_requests_total{method,status_code}
  api_duration_seconds (native histogram)
~~~

Không được kết luận “cả hai UP” là đủ. Cần mapping schema và dashboard/rule compatibility, biết khi nào hai versions cùng tồn tại và tránh aggregate classic/native bừa bãi.

### 13.3. UTF-8 translation/escaping collision

Prometheus 3.x cho phép scheme UTF-8 nhưng các backends/older tooling có thể chuyển tên sang legacy. Ví dụ `my.metric` và `my_metric` có thể trùng nếu dùng `underscores` escaping; phải test tên **sau translation** trước khi lưu.

Đừng đổi `metric_name_escaping_scheme` hoặc `translation_strategy` mà không có migration plan: tất cả alert/rule/dashboard selectors dùng tên cũ có thể trả rỗng.

### 13.4. Collector thay đổi temporality

Nếu OTel Collector xuất delta Sum/Histo rồi translator phía sau gắn vào Prometheus cumulative Counter format mà không convert, `promtool check metrics` có thể PASS vì sample line là số. Tuy nhiên `rate()`/`increase()` dùng ngữ nghĩa sai.

Test phải kiểm **temporality ở producer/OTLP payload** và dạng series cuối TSDB; không chỉ tin suffix `_total` của translator.

### 13.5. Client libraries tốt hơn tự nối strings

Một client library Prometheus chuẩn giúp:

- Register metric family và tránh duplicate names/HELP/TYPE xung đột.
- Serialize escape/metadata đúng.
- Gắn labels theo schema.
- Tạo histogram/summary components theo format.
- Hỗ trợ content negotiation và protobuf/native histogram theo version.

Nhưng library cũng không biết queue depth phải là Gauge nếu bạn đã đăng ký nhầm Counter, và không biết unit thực của SDK là ms hay s. **Unit test instrumentation logic** vẫn bắt buộc.

### 13.6. Hợp đồng versioned schema và migration

Một bản contract có thể gồm:

~~~yaml
metric: api_http_requests_total
type: counter
unit: requests
required_labels: [service, method, status_class]
forbidden_labels: [user_id, request_id, raw_path]
allowed_label_values:
  status_class: ["2xx", "3xx", "4xx", "5xx"]
exposition_protocols: ["PrometheusText0.0.4"]
compatibility:
  previous_name: null
  previous_label_mapping: null
owner: observability-checkout
~~~

Đây là **mẫu schema do team tự quản lý**, không phải một `promtool` input hoặc CRD Prometheus có sẵn. CI cần code hoặc policy engine chuyên biệt để kiểm tra fields. Giữ contract trong source control cùng code instrumentation để reviewers nhìn thấy thay đổi ngữ nghĩa.


## 14. Thiết kế kiểm thử tự động cho exporter

### 14.1. Kết hợp golden snapshot với semantic assertions

Một snapshot cố định hữu ích để bắt lỗi serializer, nhưng dễ thất bại giả khi PID, process start time, timestamps hoặc build versions thay đổi. Ngược lại, chỉ grep `requests_total` không xác nhận được metric type, label keys hay đơn vị.

Một suite hợp lý có bảy lớp:

1. **HTTP protocol:** status, Content-Type, encoding, body boundaries và EOF.
2. **Parser/lint:** `promtool check metrics` hoặc parser đúng wire format.
3. **Family contract:** tên, `# HELP`, `# TYPE`, unit, required/forbidden labels.
4. **Semantic invariants:** Counter/Gauge, histogram buckets/count, Summary quantiles.
5. **Cardinality/size budget:** sample count, series per family, body bytes.
6. **Cross-time/version:** reset, schema/label drift giữa replicas, unit change.
7. **Integration:** Prometheus staging scrape, relabeling, PromQL/rules canaries.

### 14.2. Một fixture tốt

~~~text
# HELP checkout_requests_total Total checkout requests since process start.
# TYPE checkout_requests_total counter
checkout_requests_total{method="GET",status_class="2xx"} 10
checkout_requests_total{method="POST",status_class="5xx"} 2
# HELP checkout_queue_depth Number of jobs currently waiting.
# TYPE checkout_queue_depth gauge
checkout_queue_depth{queue="default"} 3
~~~

Đối với fixture này, hãy yêu cầu: parser PASS; chỉ một HELP/TYPE cho mỗi family; Counter/Gauge đúng; `method`/`status_class` xuất hiện trên request counter; không có `user_id`/`request_id`; không có duplicate identity; series count phù hợp.

Không hardcode số requests thật của production bằng 10/2. Test số liệu sử dụng fake clock, fake workload và metric registry riêng; runtime contract test kiểm shape/labels/limits.

### 14.3. Chạy parser test qua stdin trong CI

~~~bash
cat <<'PROM_METRICS' | promtool check metrics
# HELP demo_events_total Total events since startup.
# TYPE demo_events_total counter
demo_events_total{kind="success"} 4
# HELP demo_queue_depth Current queue depth.
# TYPE demo_queue_depth gauge
demo_queue_depth 2
PROM_METRICS
~~~

Đây là fixture hợp lệ. Có thể thêm fixtures lỗi để kỳ vọng diagnostic hoặc exit code không thành công, nhưng **không hardcode toàn bộ error text** giữa các promtool versions. Test semantic riêng có thể FAIL dù promtool trên từng snapshot PASS.

### 14.4. Thu response trong staging và kiểm headers riêng

~~~bash
set -euo pipefail

curl --fail --silent --show-error \
  --dump-header /tmp/checkout-metrics.headers \
  --output /tmp/checkout-metrics.prom \
  'http://127.0.0.1:9102/metrics'

promtool check metrics --extended \
  < /tmp/checkout-metrics.prom
~~~

Kiểm tra `Content-Type`/version/encoding và LF cuối bằng test riêng. Đừng pipe binary protobuf vào text linter. Những lệnh trên chỉ mô tả **lab**, không được chạy vào production khi soạn bài; raw metrics artifacts có thể nhạy cảm, cần cleanup/retention phù hợp.

### 14.5. Ma trận fixtures đúng và sai

| Fixture | Parser/lint | Contract/semantic |
|---|---|---|
| Good Counter + Gauge | PASS | PASS |
| Duplicate TYPE | FAIL/diagnostic | FAIL |
| Label value quote sai | FAIL/diagnostic | FAIL |
| HTTP Content-Type sai | Body có thể parse | HTTP contract FAIL |
| Gauge queue depth gắn `_total`/counter | Có thể parse | FAIL semantic |
| Counter giảm 100→80 không restart | Hai snapshots có thể parse | FAIL temporal |
| Counter có reset do restart | Có thể parse | PASS nếu epoch xác nhận |
| Histogram `+Inf != _count` | Parser/version-dependent | FAIL invariant |
| Summary `quantile="1.2"` | Parser/version-dependent | FAIL bounds |
| Label `request_id` mỗi event | Có thể parse | FAIL cardinality/policy |
| Hai replicas khác unit | Mỗi payload có thể parse | FAIL shared contract |
| Relabeling xóa source identity | Raw exporter parse | FAIL integration |
| Nhiều series vượt `sample_limit` | Text có thể parse | Scrape FAIL |

**Không ép promtool có trách nhiệm bắt mọi lỗi ngữ nghĩa**; gắn expectation với lớp test tương ứng.

### 14.6. Snapshot diff thông minh

- Normalize những fields thay đổi hợp lệ (PID/start time/build version).
- Giữ sự khác biệt về **tên, TYPE, unit và label keys**.
- Bắt buộc một tập families chính xuất hiện sau upgrade.
- So histogram bucket boundaries và representation.
- So cardinality per family ở workload tương đương.
- Chạy query/rule canaries với một Prometheus staging thực sự.
- Kiểm tra version A/B cùng tồn tại trước khi hoàn thành rollout.

Nếu SDK tự tạo metric lazy (chỉ sau request đầu), test phải **tạo event có chủ đích** trước khi lấy snapshot, không tự coi một family chưa xuất hiện ở zero-traffic là bug.

### 14.7. Bảo mật và release gate

Không upload raw `/metrics` ra public CI artifacts nếu có IDs/topology nhạy cảm; không lưu Basic Auth passwords trong logs, không dùng `curl -k` cho production. Contract nên cấm raw path, email/user IDs và request IDs ở metric labels.

Release gate mẫu:

~~~text
HTTP/protocol: PASS
Promtool parser/lint: PASS
Required type/unit/family: PASS
Label keys/identity: PASS
Counter/histogram tests: PASS
Cardinality budgets: PASS
Multi-replica/version comparison: PASS
Staging scrape + PromQL/alerts: PASS
Known exceptions documented: YES
~~~

Nếu chưa kiểm một mục, ghi `UNKNOWN`; không gộp các mục đó thành PASS chỉ vì HTTP 200.


## 15. Lab thực hành: kiểm tra exporter mà không sửa production

### 15.1. Điều kiện tiên quyết

Giả sử trong **môi trường thử nghiệm**, exporter ở `127.0.0.1:9102` cung cấp `lab_jobs_total` Counter, `lab_queue_depth` Gauge và `lab_request_duration_seconds` classic Histogram. Người học có `promtool`, quyền đọc endpoint và tùy chọn Prometheus lab riêng.

Không cần bật TSDB Admin API, không restart production, không patch ConfigMap, không gửi dữ liệu người dùng thật vào exporter lab.

### 15.2. Bước A — HTTP status, Content-Type và EOF

~~~bash
curl --fail --silent --show-error --include \
  'http://127.0.0.1:9102/metrics'
~~~

Ghi:

~~~text
HTTP status:
Content-Type:
Content-Encoding:
Body protocol:
HELP/TYPE present?:
Last line ends with LF?:
Has login HTML or JSON error?:
~~~

Nếu body là OpenMetrics 1.0, kiểm tra `# EOF`. Với Prometheus text 0.0.4, marker này **không phải yêu cầu**. Nếu body là protobuf binary, cần decoder tương ứng thay vì grep những sample lines.

### 15.3. Bước B — Dùng promtool lint và extended

~~~bash
curl -fsS 'http://127.0.0.1:9102/metrics' \
  | promtool check metrics --extended
~~~

Ghi warnings, exit code, series per family. Nếu lỗi naming, xác định sửa convention hay có exception rõ lý do; không tắt `--lint` mặc định cho toàn dự án.

### 15.4. Bước C — Kiểm invariant histogram

Một snapshot được cho:

~~~text
# HELP lab_request_duration_seconds Lab request duration histogram.
# TYPE lab_request_duration_seconds histogram
lab_request_duration_seconds_bucket{le="0.1"} 2
lab_request_duration_seconds_bucket{le="0.5"} 7
lab_request_duration_seconds_bucket{le="+Inf"} 10
lab_request_duration_seconds_sum 2.6
lab_request_duration_seconds_count 10
~~~

Bài toán:

1. `2 ≤ 7 ≤ 10`: bucket monotonic theo ngưỡng.
2. `+Inf=10` bằng `_count=10`.
3. `_sum=2.6s` cho 10 quan sát có mean `0.26s`, hợp lý với buckets minh họa.
4. Ở snapshot sau, `_count`/buckets không được giảm trừ reset nếu đây là classic counter histogram.

Nếu `service` labels khác nhau giữa buckets và count, phải nhóm từng family theo labels ngoài `le` rồi mới so.

### 15.5. Bước D — Cố tình tạo fixture sai semantics

~~~text
# HELP lab_queue_depth_total Current queue depth.
# TYPE lab_queue_depth_total counter
lab_queue_depth_total 8
~~~

Sau đó số jobs chờ còn 3 nhưng process không restart. Đây là lỗi **type/meaning**: queue depth là Gauge và có thể giảm, không phải Counter. Parser nhìn từng snapshot vẫn có thể PASS; cần test nhiều thời điểm và xác minh instrumentation.

### 15.6. Bước E — Cố tình tạo duplicate identity

~~~text
# TYPE lab_jobs_total counter
lab_jobs_total{queue="critical",result="ok"} 10
lab_jobs_total{result="ok",queue="critical"} 11
~~~

Hai dòng có cùng metric name + label pairs; đổi thứ tự labels không tạo series mới. Test phải phát hiện/loại duplicate; sửa tại emitter/registry chứ không đổi thứ tự nhãn.

### 15.7. Bước F — Xác minh Prometheus staging scrape

Nếu có Prometheus lab:

~~~bash
curl -fsS \
  'http://127.0.0.1:9090/api/v1/targets?state=active'
~~~

Truy vấn:

~~~promql
up{job="lab-exporter"}
~~~

~~~promql
scrape_samples_scraped{job="lab-exporter"}
~~~

~~~promql
lab_jobs_total
~~~

~~~promql
rate(lab_jobs_total[5m])
~~~

Tên job do lab thiết lập, không phải Prometheus default. `rate()` cần đủ samples trong cửa sổ; một lần scrape có thể khiến kết quả rỗng.

### 15.8. Bước G — Thay đổi nhãn và so cardinality

Giả sử thêm `route` với ba route **templates** cố định, không dùng raw paths. So `promtool --extended` và `prometheus_tsdb_head_series`/series creation trend nếu có. Kiểm tra metric labels mới, dashboard/rule grouping, và tác động khi version cũ/v2 cùng tồn tại.

### 15.9. Biên bản lab

~~~text
Exporter version/client library:
Prometheus/promtool versions:
Endpoint / HTTP status / Content-Type:
Negotiated format and EOF:
Parser/lint result:
Expected/found metric families:
Counter/Gauge semantic tests:
Histogram buckets/count/sum:
Required/forbidden label keys:
Duplicate identities:
Cardinality/body/sample counts:
Staging Target health/lastError:
PromQL/rules verification:
PASS / FAIL / UNKNOWN:
~~~

Lab đạt khi có bằng chứng **định dạng + nhãn/loại + hành vi**, không chỉ screenshot PromQL trả một số.

## 16. Runbook: exporter có /metrics nhưng Grafana không thấy dữ liệu

### 16.1. Thu thập bằng chứng đầu tiên

Khi dashboard no-data sau deploy, ghi:

- UTC time window của sự cố.
- Exporter/Prometheus/Operator/client versions.
- Target `scrapeUrl` và job/instance labels.
- Raw exporter status/Content-Type và một phần body đã redact.
- `promtool check metrics` output/exit status.
- Prometheus Targets `health`/`lastError`.
- Raw `up`/`scrape_samples_scraped` và business metric.
- Những thay đổi về metric names, label schema, histogram buckets, units hoặc relabeling.
- Ảnh hưởng alerts/recording rules và các replicas khác.

### 16.2. Bước 1 — Có target để scrape hay chưa?

~~~bash
curl -fsS \
  'http://127.0.0.1:9090/api/v1/targets?state=any'
~~~

**Không thấy target:** ưu tiên debug Service Discovery/ServiceMonitor/PodMonitor/target relabel/permissions. Chưa thể kết luận exporter format sai.

**Target có nhưng DOWN:** xem lastError, protocol/status, limits. **Target UP:** tiếp tục kiểm business metrics, schema và relabeling.

### 16.3. Bước 2 — Xác định đúng loại lỗi

| Quan sát | Hướng kiểm |
|---|---|
| Connection refused | Exporter listener/port |
| Timeout | NetworkPolicy/timeout/scrape duration |
| 404 | `metrics_path` |
| 401/403 | Auth/TLS/permissions |
| Unsupported Content-Type | Response header/`scrape_protocols` |
| Parse failure | HELP/TYPE/label escaping/sample lines |
| Duplicate samples | Same name/labels sau serializer/relabel |
| Sample/label/body limit | Cardinality, config limits |
| Out-of-order timestamp | Explicit timestamps, multi-writer, clock |
| `up=1` nhưng missing metric | Metric relabel/schema/query/datasource |

Không tăng `scrape_timeout` để chữa lỗi TYPE, không bật `honor_labels` để “chữa” parser, và không vô hiệu `sample_limit` ngay khi thấy một target fail.

### 16.4. Bước 3 — Khi target UP nhưng metric không có

Kiểm:

1. Metric có được export trong snapshot sau khi workload tạo event?
2. Metric bị lazy init nên trước event chưa xuất?
3. `metric_relabel_configs` drop/rename?
4. Label `status` đổi thành `status_code`?
5. Metric name bị UTF-8 escaping/OTel translation đổi?
6. Dashboard query sai `job`/`instance`/namespace/tenant?
7. Có duplicated scrape/identity bị trộn không?
8. `rate()` range có đủ samples hay query quá gần thời điểm rollout?
9. Remote storage/Grafana datasource có đang đọc khác local Prometheus?

### 16.5. Bước 4 — Khi metric có nhưng số liệu sai

Đối chiếu:

- Counter có phải cumulative và không reset bất thường?
- Gauge có được gắn đúng TYPE không?
- Units seconds/ms, bytes/KiB, ratio 0–1 có nhất quán?
- Histogram `+Inf/_count`, buckets và bounds có đúng?
- Summary có bị cộng percentiles giữa replicas không?
- Dữ liệu có duplicate do labeldrop hoặc hai jobs scrape same endpoint?
- Recording rules đang `sum(rate(...))` hay `rate(sum(...))` sai trong reset scenario?
- Có labels không giới hạn làm series churn và query “vắng” vì filters cũ?

Một synthetic workload có count biết trước giúp xác minh throughput tốt hơn là so hai dashboards với nhau.

### 16.6. Bước 5 — Phục hồi đúng tầng

- Sửa serializer/instrumentation ở exporter khi grammar/type sai.
- Sửa Content-Type/Accept negotiation khi lỗi protocol.
- Giữ rollback bản exporter và client library đã được kiểm chứng.
- Khi schema thay đổi ngoài ý muốn, dùng migration contract, không tự tạo alias hai copies và đếm đôi.
- Giảm unbounded label values trước khi tăng sample limits.
- Canary đa replica và test alerting queries.
- Xác minh `promtool`, raw `/metrics`, Targets/`up` và business metric sau sửa.

Không tự backfill các samples chưa từng thu; ghi data gaps và alert/SLO impact trong incident.

### 16.7. Mẫu biên bản incident

~~~text
Incident ID / UTC:
Affected exporters and versions:
Content-Type/exposition format:
Promtool parse/lint:
Metric family/type/unit drift:
Labels before/after relabeling:
Target health/lastError:
Sample/cardinality/limit effect:
Counter/histogram semantic findings:
Business SLI/rule/dashboard impact:
Fix at source and rollback version:
Regression tests added:
Owner and next actions:
~~~

Đừng đóng incident chỉ vì HTTP 200. Điều kiện hoàn thành gồm **metric contract hợp lệ, sample freshness và downstream query/rules đúng nghĩa**.


## 17. Tình huống chẩn đoán thực tế và lỗi dễ bỏ sót

### 17.1. A — Exporter HTTP 200, Prometheus 3.x báo invalid Content-Type

**Hiện tượng:** `curl` hiển thị nhiều dòng metrics, nhưng Targets `up=0` sau upgrade Prometheus.

**Khả năng:** Proxy/exporter trả `Content-Type: application/octet-stream` hoặc thiếu header, trong khi Prometheus 3.x yêu cầu media type hỗ trợ. Một text linter qua stdin chỉ thấy body nên vẫn PASS.

**Kiểm tra:** GET response headers, `scrape_protocols`/fallback policy, Prometheus lastError. Sửa header ở exporter; chỉ dùng fallback có review khi cần tương thích chuyển tiếp.

### 17.2. B — Một metric có hai TYPE khác nhau

~~~text
# TYPE jobs_total counter
# TYPE jobs_total gauge
jobs_total 5
~~~

**Hiện tượng:** Parser/lint báo lỗi hoặc registry collector thất bại.

**Khả năng:** Hai modules dùng chung metric name nhưng đăng ký types khác nhau, hoặc ghép text của nhiều exporters không qua registry chuẩn.

**Sửa:** Đặt tên riêng cho hai quantities, thống nhất metric contract; không chỉ xóa một dòng TYPE khi values vẫn có semantics khác.

### 17.3. C — Metric biến mất khi thêm một label

Bản trước `requests_total{method,status}`, bản mới `requests_total{method,status_code}`. Target vẫn UP và sample count bình thường.

**Nguyên nhân:** Dashboard/recording rule filter `status` không còn match. Đây là **label schema migration**, không phải parser error.

**Sửa:** Thêm contract tests, thực hiện query/rule migration, ghi owner và compatibility window.

### 17.4. D — Counter reset giả vì load balancer

Prometheus scrape qua một Service/load balancer luân phiên hai Pods, mỗi Pod có `requests_total` riêng. Nếu target label không phân biệt Pod, values có thể là `100,55,140,65` theo từng scrape.

**Nguyên nhân:** Một logical series có nhiều writers; `rate()` có thể hiểu các lần giảm là reset.

**Sửa:** Scrape per Pod/endpoint riêng và giữ `instance`/`pod` identity; tổng hợp rates ở PromQL. Không đặt load balancer trước exporter Counter như một nguồn cumulative duy nhất nếu không có aggregation có state chuẩn.

### 17.5. E — Histogram P95 bất thường sau deploy

Bản cũ dùng bounds `0.1,0.5,1`, bản mới `0.2,0.6,2`; hai replicas cùng tồn tại.

**Nguyên nhân:** Classic histogram bucket schema drift; aggregation theo `le` thiếu sự tương thích.

**Sửa:** Chốt bucket policy hoặc migration sang native histogram khi stack tương thích, so output/canary SLI. Không drop `le` để tạo một series giả.

### 17.6. F — `promtool` PASS nhưng `sample_limit` làm target DOWN

Exporter mới thêm `request_id` khiến một scrape từ 3.000 lên 80.000 samples; `sample_limit` chỉ 20.000.

**Nguyên nhân:** Parser đọc được nội dung, nhưng Prometheus từ chối scrape do limit. **Sửa instrumentation/cardinality**, không chỉ tăng ngưỡng.

### 17.7. G — Gauge bị ghi thành Counter vì tên hậu tố

Metric `worker_tasks_running_total` TYPE Counter nhưng đại diện số tasks đang hoạt động, lần sau 20→15.

**Nguyên nhân:** Nhầm phép đo “current” với “total events”. Có thể làm `rate()`/`increase()` trả kết quả vô nghĩa.

**Sửa:** Gauge như `worker_tasks_running`, dùng `tasks_started_total`/`tasks_completed_total` nếu cần throughput.

### 17.8. H — Exposition trùng series vì đổi thứ tự labels

~~~text
jobs_total{queue="a",status="ok"} 100
jobs_total{status="ok",queue="a"} 102
~~~

Hai dòng cùng một identity dù serialization khác thứ tự. **Sửa:** gom về một nguồn đăng ký metric; test uniqueness dựa trên normalized labels map chứ không so literal string.

### 17.9. I — Metric mặc định không xuất khi zero events

`http_5xx_total` được đăng ký/khởi tạo khi có lần lỗi đầu tiên, nên ở môi trường xanh `/metrics` không có dòng 5xx.

**Không nhất thiết** exporter sai format. Nhưng alert/query muốn tính zero error rate cần data contract rõ. Với labels hữu hạn có thể pre-initialize expected series hoặc dùng recording rule/absence policy có kiểm thử. Không `or vector(0)` cho mọi missing-data case vì có thể che scrape outage.

### 17.10. J — Ở một instance duration là milliseconds

Một instance xuất `request_duration_seconds_sum 1000` nhưng thực tế source là ms; instance khác xuất 1.0s.

**Nguyên nhân:** Unit drift sau SDK/translation; parser không biết quantity. **Sửa:** Normalization ở source, thống nhất metric name/unit và thử latency SLI.

### 17.11. K — Summary median của hai Pod bị cộng

Team dùng `sum(checkout_latency_seconds{quantile="0.5"})` và gọi kết quả là toàn hệ thống P50.

**Nguyên nhân:** Summary quantiles là ước lượng theo từng stream và không cộng được. **Sửa:** Dùng histogram buckets/native histogram để aggregate quantiles; hoặc lấy mean từ `sum(rate(_sum))/sum(rate(_count))` khi phù hợp, không gọi mean là P50.

### 17.12. L — Exporter phát metric name có dấu chấm, older tool báo lỗi

`http.server.duration` hợp lệ với scheme mới trên stack hỗ trợ UTF-8/quoted names; promtool cũ hoặc backend legacy có thể chưa hiểu.

**Nguyên nhân:** Validator/escaping mismatch, không hẳn instrumentation sai. **Sửa:** Fix version matrix, protocol/escaping scheme, test translation collisions và query contract, không tự loại Unicode trên mọi dự án.

### 17.13. M — `NaN` xuất hiện nhưng endpoint vẫn UP

Một phép tính error ratio khi denominator=0 xuất `NaN` trong exporter; grammar cho phép.

**Nguyên nhân:** Instrumentation/zero-denominator semantics, không phải parser failure. **Sửa:** Thiết kế metric loại nguyên thủy (numerator/denominator) và xử lý no-data trong recording rule/query phù hợp; không đổi NaN thành 0 tùy tiện.

### 17.14. N — Source labels và target labels cùng tên

Exporter gửi `job="prod"`; Prometheus target thực `job="staging"`. `honor_labels` và relabeling quyết định series identity.

**Rủi ro:** Metric bị gắn nhãn lừa hoặc collision nếu cấu hình không có trust boundary. **Sửa:** So raw và ingested labels, policy về exporter-controlled labels, hạn chế quyền sửa scrape config.

### 17.15. O — Rule quan trọng mất tín hiệu do metric bị drop

`metric_relabel_configs` drop pattern `debug_.*` đúng như thiết kế, nhưng một family mới được đặt tên `debug_business_slo_total` lại bị drop.

**Nguyên nhân:** Quy ước tên/regex filter xung đột với business contract. **Sửa:** Kiểm raw exposition → post relabel samples → rules; đưa tên metric vào acceptance tests và review regex.

### 17.16. Bảng xử lý nhanh

| Triệu chứng | Nhóm vấn đề | Xác minh |
|---|---|---|
| Endpoint GET trả 200 nhưng scrape DOWN | Content-Type/body parser | Headers, lastError |
| Lint báo HELP/TYPE không đúng | Metric family definition | Registry/source code |
| Label key xuất hiện hai lần | Malformed sample | Serializer/library |
| Hai samples cùng metric name + label set | Duplicate identity | Normalize label sets |
| `up=1`, business metric mất | Lazy init/relabel/schema drift | Raw vs ingested metric |
| `resets()` tăng sau rollout | Counter reset/multi-writer | Process start, target identity |
| Số samples tăng gấp nhiều lần | Cardinality/duplicate scrape | `--extended`, target jobs |
| `_bucket +Inf` khác `_count` | Histogram invalid | Group by non-le labels |
| Bản v2 P95 lệch | Buckets/units/native migration | Schema diff/query |
| Parser PASS, target DOWN | Scrape limit/body/timeouts | Config/lastError |
| Metric names thay sau UTF-8 escaping | Translation/collision | Accept/Content-Type/config |
| Grafana chỉ sai một cluster | Labels/units/config drift | Per-instance snapshots |
| `NaN`/`+Inf` nhiều | Numerical semantics | Raw inputs/zero denominator |
| TSDB series churn cao, snapshot nhỏ | Dynamic labels qua thời gian | Trends/TSDB status |
| Query giá trị tăng đôi | Duplicate scrape/aggregation | Jobs/instances/series labels |

### 17.17. Tám câu hỏi đầu tiên khi trực ca

1. Target có được discover và scrape hay không?
2. HTTP response có `Content-Type`/protocol phù hợp không?
3. `promtool check metrics` báo parse/lint gì?
4. Family nào đã đổi type, unit, HELP hoặc label keys?
5. Lỗi có trên một replica hay mọi instances?
6. Số series/samples có vượt giới hạn/cardinality baseline không?
7. Raw exporter khác TSDB sau relabeling như thế nào?
8. Recording/alerting rules và Grafana chịu ảnh hưởng ra sao?

Ghi **UNKNOWN** khi thiếu bằng chứng; không kết luận “đã đúng” chỉ vì body của một exporter có dòng text chứa giá trị số.


## 18. Bài tập có đáp án

### Bài A — HTTP 200 nhưng Content-Type là HTML

Exporter trả `HTTP 200` với `Content-Type: text/html` và body gồm các dòng metrics Prometheus text. Sau nâng Prometheus 3.x, target DOWN. Có thể coi parser/linter body PASS nghĩa endpoint đúng không?

**Đáp án:** Không. `Content-Type` phải phù hợp wire protocol. Prometheus 3.x yêu cầu header media type hợp lệ; kiểm tra header/lastError và sửa exporter/proxy. `promtool` chỉ đọc body qua stdin không xác nhận header.

### Bài B — Thiếu LF cuối

Payload Prometheus text 0.0.4 có một sample đúng số/nhãn nhưng byte cuối không phải LF. Có phù hợp đặc tả không?

**Đáp án:** Không. Prometheus text format yêu cầu dòng cuối kết thúc `\n`. Cần test bytes/output của serializer, không dựa vào giao diện terminal.

### Bài C — OpenMetrics thiếu EOF

Exporter trả `application/openmetrics-text;version=1.0.0` nhưng body không có `# EOF` cuối. Kết luận?

**Đáp án:** Không hợp OpenMetrics text 1.0. Đây là lỗi format/protocol, khác với Prometheus text 0.0.4 không yêu cầu marker ấy.

### Bài D — TYPE sau sample

~~~text
jobs_total 10
# TYPE jobs_total counter
~~~

Có đúng format 0.0.4 không?

**Đáp án:** Không. TYPE phải xuất hiện **trước sample đầu** của family đó.

### Bài E — Hai HELP

~~~text
# HELP jobs_total Completed jobs.
# HELP jobs_total Jobs in last 5 minutes.
# TYPE jobs_total counter
jobs_total 10
~~~

Điều gì sai?

**Đáp án:** Một family chỉ được có một HELP trong cùng exposition. Hai mô tả còn xung đột về cumulative vs 5-minute window; phải sửa metric contract và serializer.

### Bài F — Trùng series dù khác thứ tự labels

~~~text
jobs_total{queue="a",result="ok"} 10
jobs_total{result="ok",queue="a"} 20
~~~

Có bao nhiêu time series identities?

**Đáp án:** **Một**. Thứ tự label pairs không tạo identity mới; hai dòng này là duplicate sample identity và không nên cùng xuất hiện trong một scrape.

### Bài G — Duplicate label keys

Một sample có `{method="GET",method="POST"}`. Nên lấy giá trị GET hay POST?

**Đáp án:** Không tự lấy một giá trị. Đây là label encoding không hợp lệ/ambiguous; sửa exporter để mỗi key xuất đúng một lần.

### Bài H — Timestamp explicit dùng giây?

Exporter đưa timestamp `1735689600` vì tưởng đó là Unix seconds. Trong Prometheus text 0.0.4 timestamp cần đơn vị nào?

**Đáp án:** **Milliseconds**. Dùng seconds sẽ đặt mẫu sai thời gian; nếu không có yêu cầu đặc biệt, để Prometheus gắn scrape timestamp là lựa chọn đơn giản hơn.

### Bài I — NaN là lỗi parser?

~~~text
temperature_celsius NaN
~~~

Có phải cứ có NaN là promtool báo invalid syntax?

**Đáp án:** Không. `NaN` là một giá trị float hợp lệ trong text format. Nó có thể là vấn đề instrumentation/semantic, cần xem nguyên nhân và missing-data policy.

### Bài J — UTF-8 name có dấu chấm

Một exporter trong stack Prometheus v3 dùng tên `http.server.duration` với escaping scheme đúng. Có thể khẳng định tên này luôn invalid vì legacy regex không cho dấu chấm?

**Đáp án:** Không. Prometheus hiện đại hỗ trợ UTF-8/quoted name/escaping schemes; phải kiểm negotiation/version/validator phù hợp. Trên backend cũ hoặc policy legacy, tên có thể cần escape/translation.

### Bài K — Công cụ kiểm /metrics

Chọn câu lệnh đúng để lint body text đã lưu trong `metrics.prom`:

~~~bash
cat metrics.prom | promtool check metrics
~~~

Nó có kiểm syntax recording rules không?

**Đáp án:** Nó lint/parse metrics exposition qua stdin; recording/alerting rule files dùng `promtool check rules` và `promtool test rules` cho unit testing.

### Bài L — `--extended` đo gì?

`promtool check metrics --extended` chạy trên một snapshot của exporter. Nó có đo chính xác total unique series tạo trong retention 30 ngày không?

**Đáp án:** Không. Nó phân tích cardinality liên quan payload tại thời điểm đó; TSDB long-term churn, all targets và relabeling có thể khác.

### Bài M — Parser PASS, sample limit FAIL

Exporter có 60.000 valid samples sau metric relabeling, trong khi `sample_limit=20000`. Scrape có được coi thành công vì grammar hợp lệ không?

**Đáp án:** Không. Vượt `sample_limit` khiến toàn scrape bị coi là thất bại theo config. Cần giảm cardinality/mẫu hoặc capacity-plan trước khi thay limit.

### Bài N — `up=1` và metric bị drop

`metric_relabel_configs` drop `api_debug_.*`. Trong raw exporter có `api_debug_total`, nhưng TSDB không có; `up=1`. Đây là lỗi parser không?

**Đáp án:** Không. Drop do metric relabeling là bước sau scrape parser và trước ingest; `up` được Prometheus tự sinh. Kiểm raw vs post relabel sample counters và loaded config.

### Bài O — Queue depth giảm

`queue_depth_total` TYPE Counter có values 20→15, process không restart. Đây là gì?

**Đáp án:** Sai semantic/type. Queue depth là Gauge, không dùng Counter `_total`. Các snapshots đơn lẻ có thể vẫn parse PASS.

### Bài P — Counter giảm sau process restart

`requests_total` từ 200 giảm còn 8, đồng thời `process_start_time_seconds` chỉ ra process vừa restart. Có chắc exporter sai?

**Đáp án:** Không. Counter reset khi process restart là bình thường. Cần phân biệt reset hợp lệ với delta trá hình, load-balancer multi-writer hoặc mất state.

### Bài Q — Histogram monotonicity

Histogram có `le="0.1":8`, `le="0.5":3`, `le="+Inf":10`. Có hợp lý không?

**Đáp án:** Không. Classic histogram buckets tích lũy theo ngưỡng, nên `b_0.1 ≤ b_0.5 ≤ b_+Inf`. Dữ liệu trên vi phạm 8≤3.

### Bài R — Histogram +Inf/count

Histogram có `_bucket{le="+Inf"} 12` và `_count 13`, cùng label group. Có chấp nhận không?

**Đáp án:** Không theo classic histogram contract; `+Inf` bucket phải bằng `_count`.

### Bài S — Summary quantile aggregation

Hai replicas có summary P50 lần lượt 0.2s và 0.4s. Tính `sum(P50)=0.6s` có phải P50 toàn hệ thống?

**Đáp án:** Không. Summary quantiles không cộng được qua instances. Cần histogram/mergeable distribution để tính aggregated quantile, hoặc chỉ tính mean từ count/sum nếu mean là mục tiêu.

### Bài T — Missing label là lỗi format?

Một sample `requests_total{method="GET"}`, sample khác `requests_total{method="POST",region="apac"}`. Parser phải fail vì không đồng nhất label keys?

**Đáp án:** Không nhất thiết. Đây có thể là hai series hợp lệ với label sets khác nhau. Nhưng nếu contract yêu cầu `region` trên mọi series, semantic/schema test phải FAIL.

### Bài U — Schema drift

Version A dùng `status`, version B dùng `status_code` cho cùng `requests_total`. Nếu cả hai scrape UP, có nên cho production SLI PASS ngay?

**Đáp án:** Chưa. Query/rules theo `status` có thể bỏ sót version B. Cần kiểm contract/mixed-version migration và query compatibility.

### Bài V — Unit mismatch

Replica A xuất `http_latency_seconds=0.25`; B xuất `http_latency_seconds=250` nhưng B thực đo milliseconds. Dữ liệu có đúng nếu parser PASS?

**Đáp án:** Không. Cùng family phải có cùng quantity/unit, B phải đổi 250ms thành 0.25s hoặc dùng metric name/translation thống nhất.

### Bài W — Tăng cardinality

Metric có 4 methods, 5 status classes và 20 pods (mọi combination có thật). Có bao nhiêu series? Nếu thêm 1000 users làm label mới thì upper-bound là bao nhiêu?

**Đáp án:** `4×5×20=400` series; thêm 1000 users tạo trần `400.000` series cho một family. Không dùng user IDs làm metric labels; dời sang logs/traces.

### Bài X — Chọn thứ tự xử lý khi `up=0`

Sau rollout, target DOWN với `lastError` liên quan invalid Content-Type. Một người muốn tăng `scrape_timeout`, người khác muốn đổi `rate()` thành `sum_over_time()`. Bước hợp lý?

**Đáp án:** Đọc response headers/body và sửa **protocol/exposition mismatch**, kiểm parser/`promtool` và xác minh target UP; chưa có bằng chứng timeouts hoặc temporality sai để đổi timeout/PromQL. Sau khi scrape thành công, vẫn phải kiểm labels/type/semantic/SLIs.


## 19. Checklist production: kiểm tra định dạng, nhãn và loại metric

### 19.1. HTTP và exposition protocol

- [ ] Exporter `/metrics` trả status HTTP đúng, không phải HTML/JSON error hoặc redirect login.
- [ ] `Content-Type` thực khớp format đang xuất và Prometheus version/scrape protocol negotiation.
- [ ] Prometheus text `0.0.4` có UTF-8 và LF cuối dòng/EOF đúng quy tắc.
- [ ] OpenMetrics text `1.0` có `application/openmetrics-text` và marker `# EOF` kết thúc.
- [ ] Nếu dùng protobuf, parser/tester hiểu wire schema; không pipe bytes vào text linter.
- [ ] `Accept`/`Content-Type`, `scrape_protocols` và preference đã kiểm tra trên target thật.
- [ ] Các UTF-8 metric/label names có escaping scheme/version phù hợp.
- [ ] Không có name collisions sau UTF-8 escaping/OTel translation.
- [ ] Timeout, TLS/auth, body size và gzip/encoding đã được kiểm tra.
- [ ] Không dựa vào một `curl` từ laptop nếu Prometheus Pod có network/auth khác.

### 19.2. Parsing và metadata

- [ ] Mỗi metric family có tên, HELP và TYPE phù hợp khi instrumenting contract yêu cầu.
- [ ] `# HELP` và `# TYPE` không lặp trong một family.
- [ ] `# TYPE` xuất hiện trước samples của family.
- [ ] Các lines của một family không bị xen kẽ không đúng định dạng.
- [ ] Label values escape chính xác dấu `"`, `\` và newline.
- [ ] Không có duplicate label keys trong một sample.
- [ ] Không có duplicate metric name + normalized label pairs trong cùng scrape.
- [ ] Sample values là floats hợp lệ; `NaN/±Inf` được review về meaning.
- [ ] Explicit sample timestamps, nếu được dùng, đúng đơn vị/epoch/ingestion policy.
- [ ] Không lộ credentials/PII qua HELP/labels/timestamps hoặc debug fixtures.
- [ ] `promtool check metrics` chạy với version tương thích và kết quả được lưu ở CI.
- [ ] Warnings parser/lint không bị bỏ qua bằng `--lint=none` không có lý do.

### 19.3. Metric type và semantic contract

- [ ] Counter dùng cumulative data, có `_total` và TYPE phù hợp với quy ước được chọn.
- [ ] Counter chỉ giảm khi có reset hợp lệ; có kiểm tra cross-snapshot/instance.
- [ ] Gauge không được instrument thành Counter nếu đại lượng có thể giảm.
- [ ] Cùng một metric family chỉ có **một quantity và unit** trên mọi replicas/versions.
- [ ] `_seconds`, `_bytes`, `_ratio` được kiểm tra với giá trị nguồn thực.
- [ ] Labels bắt buộc, optional và forbidden được khai báo bằng versioned contract.
- [ ] Không trộn `status` vs `status_code`, `route` vs raw `path` khi không migration.
- [ ] Nhãn định danh target `job`/`instance`/`pod` không bị xóa gây multi-writer collision.
- [ ] `honor_labels` và target/metric relabeling được review với nguồn không đáng tin.
- [ ] Lazy-initialized metrics có test tạo sự kiện hoặc absence policy phù hợp.
- [ ] Metric name/label schema changes có kiểm tra dashboards/recording/alerting rules.
- [ ] Không dùng `up=1` làm bằng chứng duy nhất của business metric correctness.

### 19.4. Histogram, Summary và native histogram

- [ ] Classic histogram có `_bucket`, `_sum`, `_count` theo contract.
- [ ] `le="+Inf"` có trong mỗi label group của classic histogram.
- [ ] Giá trị `+Inf` bằng `_count` cùng label group.
- [ ] Bucket values không giảm khi upper bound `le` tăng.
- [ ] Các bucket/count series tăng theo thời gian trừ reset hợp lệ.
- [ ] Histogram bounds/units nhất quán giữa các versions/replicas, hoặc migration có chứng cứ.
- [ ] `histogram_quantile()` dùng đúng classic/native query representation.
- [ ] Summary quantile labels nằm trong `[0,1]` và không bị cộng giữa instances.
- [ ] Summary `_sum/_count` semantics hợp lệ, lưu ý observations âm khi rate sum.
- [ ] Native histogram có schema/count/sum/zero bucket compatible với backend.
- [ ] Không dùng test chỉ tìm `_bucket{le}` để kết luận native histogram bị thiếu.
- [ ] OTel delta/cumulative temporality được chuyển và truy vấn đúng.

### 19.5. Cardinality và giới hạn scrape

- [ ] Có baseline series per family từ `promtool check metrics --extended`.
- [ ] Có budgets cho sample count, response body size, target count, label count và lengths.
- [ ] Không dùng dynamic `request_id`/`email`/`raw_path`/`session_id` trong labels.
- [ ] Label values thay theo user/request có được đưa sang logs/traces.
- [ ] `sample_limit` và label limits được tính theo **post metric relabeling**.
- [ ] Khi vượt limit, xem nguyên nhân instrumentation trước khi nới ngưỡng.
- [ ] `body_size_limit`, `target_limit` và discovery topology được review.
- [ ] TSDB head series, churn và storage cost được đo qua nhiều thời điểm.
- [ ] Số series tăng sau rollout có owner và giải thích hợp lệ.
- [ ] Không drop label phân biệt nguồn làm collision trước TSDB.

### 19.6. CI, canary và runtime verification

- [ ] Có good/bad fixtures cho parsing, duplicate TYPE/labels, histogram và unit drift.
- [ ] Có contract tests ngoài `promtool` cho semantics/nhiều snapshots.
- [ ] CI chạy `promtool check metrics` với stderr/stdout/exit status theo policy.
- [ ] Có test HTTP Content-Type riêng vì promtool qua stdin không thấy headers.
- [ ] Rule unit tests và `promtool check rules` chạy khi metric name/labels đổi.
- [ ] Có canary/mixed-release test trên tất cả phiên bản cùng tồn tại.
- [ ] Prometheus Targets API được kiểm tra health/lastError/discovered/active labels.
- [ ] `up`, `scrape_samples_scraped` và `scrape_samples_post_metric_relabeling` được đối chiếu.
- [ ] Raw exporter payload được so với series cuối TSDB sau relabeling.
- [ ] PromQL rates/SLIs/histogram quantiles đúng theo workload biết trước.
- [ ] Grafana datasource, alerts và recording rules được xác minh trước full rollout.
- [ ] Có rollback plan và ghi data gaps nếu đã mất scrapes.
- [ ] Không ghi `PASS` cho các lớp chưa có evidence; dùng `UNKNOWN`.
- [ ] Raw metrics artifacts/logs được redact, giới hạn retention và phân quyền.

### 19.7. Bảng quyết định nhanh

| Nếu thấy… | Làm gì đầu tiên? |
|---|---|
| HTTP 200 nhưng target DOWN | Kiểm tra Content-Type, body parse, lastError |
| Promtool báo lỗi TYPE/HELP | Sửa registry/serializer của exporter |
| Promtool PASS nhưng Counter giảm | So nhiều snapshots và process restart |
| Promtool PASS nhưng `sample_limit` exceeded | Giảm unbounded labels/samples và capacity-plan |
| `up=1` nhưng metric mất | Kiểm metric relabeling, lazy init, label/name drift |
| Histogram P95 khác thường | Test buckets/+Inf/count/units/schema và query |
| Summary P50 tổng sai | Không cộng quantiles; xem histogram |
| Hai versions cùng metric name nhưng khác TYPE/unit | Versioned metric contract/migration |
| TSDB churn cao, một snapshot ít series | Test labels qua thời gian, không chỉ `--extended` |
| Dashboard mất sau UTF-8/OTel migration | Kiểm escaped names/translation/collision và query |

**Tổng kết:** Để kiểm thử metric đúng, phải đi từ **wire response → parser/lint → family type/unit/label contract → nhiều snapshots → relabeling/limits/TSDB → PromQL/rules**. `promtool check metrics` rất hữu ích nhưng không thay semantic testing; `up=1` xác nhận một phần scrape thành công nhưng không thay contract test; naming conventions không tự sửa histogram, Counter hay cardinality. Một thay đổi exporter chỉ nên vào production khi các tầng này có bằng chứng rõ ràng.

## Tài liệu tham khảo chính thức

1. [Prometheus — Exposition formats: text 0.0.4, OpenMetrics, protobuf và Content-Type](https://prometheus.io/docs/instrumenting/exposition_formats/)
2. [Prometheus — Command-line promtool: check metrics, lint, extended cardinality](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
3. [Prometheus — UTF-8 metric and label escaping schemes](https://prometheus.io/docs/instrumenting/escaping_schemes/)
4. [Prometheus — Content negotiation của scrape protocols](https://prometheus.io/docs/instrumenting/content_negotiation/)
5. [Prometheus — Metric and label naming, units và cardinality](https://prometheus.io/docs/practices/naming/)
6. [Prometheus — Metric types: Counter, Gauge, Histogram, Summary, native Histogram](https://prometheus.io/docs/concepts/metric_types/)
7. [Prometheus — Data model: series identity và label semantics](https://prometheus.io/docs/concepts/data_model/)
8. [Prometheus — Histograms and summaries: aggregation, count/sum và quantiles](https://prometheus.io/docs/practices/histograms/)
9. [Prometheus — Native Histograms Specification](https://prometheus.io/docs/specs/native_histograms/)
10. [Prometheus — Writing Exporters](https://prometheus.io/docs/instrumenting/writing_exporters/)
11. [Prometheus — Writing Client Libraries](https://prometheus.io/docs/instrumenting/writing_clientlibs/)
12. [Prometheus — Configuration: scrape_protocols, relabeling, sample/body/label limits](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
13. [Prometheus — HTTP API: targets, series, query và status](https://prometheus.io/docs/prometheus/latest/querying/api/)
14. [Prometheus — PromQL functions: rate, resets, changes, histogram functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
15. [Prometheus — Querying basics: selectors, lookback và staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
16. [Prometheus — Query operators: aggregation và vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
17. [Prometheus — Storage: TSDB series/churn và retention](https://prometheus.io/docs/prometheus/latest/storage/)
18. [Prometheus — Unit testing recording and alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/)
19. [Prometheus — Instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/)
20. [Prometheus — Prometheus command-line flags và scrape features](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/)
21. [Prometheus — Using Prometheus as an OpenTelemetry backend](https://prometheus.io/docs/guides/opentelemetry/)

**Ghi chú phiên bản:** Bài dựa trên tài liệu Prometheus, OpenMetrics và các công cụ hiện hành được đối chiếu tại ngày 06/12/2026. Prometheus 3.x thay đổi cách yêu cầu Content-Type, hỗ trợ UTF-8/escaping schemes và protobuf/native histogram theo version/config; promtool có các lint flags và phạm vi parser khác nhau theo release. Trước khi áp dụng, ưu tiên kiểm tra **Prometheus version, promtool --help, client library, negotiated Content-Type, loaded scrape config, parser/runtime diagnostics và metric contract của đội ngũ**. Các endpoints, metrics và lệnh trong bài là dữ liệu minh họa cho lab; không có thay đổi hay thao tác thử nghiệm nào được thực thi trên một hệ thống Prometheus production khi viết bài.
