# Kiểm tra dashboard bằng một kịch bản lỗi có kết quả đã biết

## 1. Mục tiêu: dashboard phải cho kết quả kiểm chứng được

Trong chương **Dashboard ứng dụng** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**, Grafana được dùng để truy vấn và trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Một dashboard nhìn đẹp vẫn có thể sai nếu query dùng nhầm labels, đơn vị, time range, aggregation hoặc datasource. Cách kiểm tra đáng tin cậy là chạy một **kịch bản có đầu vào và kết quả mong đợi đã biết**, sau đó xác minh từng panel và đường liên kết điều tra.

Bài học này dùng service checkout trong môi trường staging. Kịch bản tạo tải ổn định, sau đó chủ động làm tăng tỷ lệ HTTP 5xx và latency trong một khoảng thời gian. Người học biết trước số requests, số lỗi và phân bố latency được phát ra; từ đó có thể tính kết quả kỳ vọng độc lập với Grafana.

Dashboard được coi là đúng khi:

- Query chọn đúng service, environment, version và time range.
- Request rate, error rate/error ratio và p95/p99 có giá trị, đơn vị và khoảng thời gian đúng.
- Annotation đánh dấu đúng thời điểm bắt đầu/kết thúc lỗi thử nghiệm.
- Logs cho thấy các lỗi có chủ đích và có trace ID khi instrumentation hỗ trợ.
- Tempo trace thể hiện downstream span chậm hoặc lỗi như kịch bản đã thiết kế.
- Variables, time picker, refresh, No data và query error không làm người xem hiểu sai.
- Các con số trên panel khớp với kết quả tính độc lập trong giới hạn của scrape, histogram và PromQL extrapolation.

**Đây là bài kiểm thử có kiểm soát trong staging/lab.** Không chạy fault injection trên production để “thử xem dashboard có đúng không”. Nếu không có môi trường staging, dùng fixture/synthetic datasource và ghi rõ dữ liệu mô phỏng.

## 2. Mô hình kiểm thử: một lỗi đã biết, nhiều tín hiệu

### 2.1. Bối cảnh dịch vụ

Service checkout nhận HTTP requests và gọi inventory cùng orders. Dashboard cần cho biết:

- Có bao nhiêu requests đi vào checkout?
- Bao nhiêu requests trả 5xx và tỷ lệ là bao nhiêu?
- Latency tail thay đổi thế nào?
- Lỗi bắt đầu và kết thúc lúc nào?
- Có log error và trace span tương ứng để kiểm tra downstream không?

Môi trường kiểm thử dùng:

| Thành phần | Vai trò | Nguồn |
| --- | --- | --- |
| Grafana | Dashboard, Explore, annotations | UI truy vấn |
| Prometheus | Request counters, histogram, service health | Metrics |
| Loki | Structured application/access logs | Logs |
| Tempo | Distributed traces | Traces |
| Checkout staging | Endpoint thử nghiệm | Application |
| Test driver | Gửi số lượng request đã định trước | Lab/load generator |

Dùng labels nhất quán: service=checkout, environment=staging, version=v-test-1. Nếu tên labels thật khác, mapping phải được xác minh trong Explore trước khi kiểm thử.

### 2.2. Kịch bản lỗi đã biết

Kịch bản kéo dài 10 phút, chia thành hai cửa sổ 5 phút:

- **Baseline (10:00–10:05 UTC):** 500 requests, 5 requests trả 5xx, latency thấp.
- **Fault window (10:05–10:10 UTC):** 500 requests, 95 requests trả 5xx, latency tăng do downstream inventory chậm và một phần requests lỗi.
- **Tổng:** 1.000 requests, 100 requests 5xx, error ratio 10%.

Đặt annotation ở 10:05 UTC với text TEST fault-start checkout inventory delay; annotation kết thúc ở 10:10 UTC với text TEST fault-end. Đây là mốc thử nghiệm, không phải deployment production.

### 2.3. Kết quả tổng hợp phải biết trước

| Chỉ số | Baseline 5 phút | Fault window 5 phút | Toàn bộ 10 phút |
| --- | ---: | ---: | ---: |
| Requests | 500 | 500 | 1.000 |
| HTTP 2xx | 485 | 395 | 880 |
| HTTP 4xx | 10 | 10 | 20 |
| HTTP 5xx | 5 | 95 | 100 |
| Error ratio 5xx | 1% | 19% | 10% |
| Request rate trung bình | 1,6667 req/s | 1,6667 req/s | 1,6667 req/s |
| 5xx rate trung bình | 0,0167 req/s | 0,3167 req/s | 0,1667 req/s |

Công thức:

\[
\text{Error ratio} = \frac{\text{HTTP 5xx}}{\text{Tổng HTTP requests}}
\]

\[
\text{Request rate} = \frac{\text{Requests}}{300\text{ giây}}
\]

Fault window giữ nguyên request volume để chứng minh dashboard phân biệt **tỷ lệ lỗi** với **lưu lượng**. Nếu chỉ nhìn số lỗi tuyệt đối, không thể đánh giá khi tải thay đổi.

### 2.4. Kết quả latency đã biết

Kịch bản phát ra 500 observations trong mỗi cửa sổ. Classic histogram dùng cumulative bucket counts như sau:

| Bucket le (seconds) | Baseline 5 phút | Fault window 5 phút |
| --- | ---: | ---: |
| 0.1 | 400 | 100 |
| 0.3 | 470 | 300 |
| 0.5 | 490 | 450 |
| 1.0 | 500 | 500 |
| +Inf | 500 | 500 |
| _count | 500 | 500 |

Đây là số lượng **cumulative observations** ở mỗi bucket. Ví dụ baseline có 470 observations duration ≤ 0,3s và 490 observations duration ≤ 0,5s. Histogram ghi duration cho tất cả requests hoàn tất trong fixture, kể cả các requests trả 5xx.

Với histogram_quantile() và nội suy tuyến tính theo classic buckets:

- Baseline p95: rank 475 nằm giữa bucket 0,3s (470) và 0,5s (490), kết quả **0,35s**.
- Baseline p99: rank 495 nằm giữa 0,5s (490) và 1,0s (500), kết quả **0,75s**.
- Fault p95: rank 475 nằm giữa 0,5s (450) và 1,0s (500), kết quả **0,75s**.
- Fault p99: rank 495 nằm giữa 0,5s (450) và 1,0s (500), kết quả **0,95s**.

Đây là quantile được tính từ histogram fixture có buckets đã biết, không phải percentile lấy từ một trace. Khi dùng dữ liệu Prometheus thực, rate()/increase() extrapolate theo sample boundaries và histogram buckets có độ phân giải hữu hạn; kết quả có thể lệch nhẹ. Acceptance criteria nên dùng tolerance hợp lý, ví dụ ±5% cho rate ở fixture đã căn chỉnh scrape, và sai số nhỏ theo bucket resolution cho quantile.

## 3. Chuẩn bị môi trường và phạm vi kiểm thử

### 3.1. Kiểm tra datasource

Trước khi chạy scenario, mở Grafana Connections / Data sources hoặc phần cấu hình datasource tương ứng với phiên bản đang dùng:

- Prometheus datasource truy vấn được metric của checkout staging.
- Loki datasource truy vấn được logs của checkout staging.
- Tempo datasource mở được trace ID của test request.
- Datasource UID và tenant đúng với dashboard.
- Service account/user có quyền đọc các nguồn cần thiết.
- Đồng hồ Prometheus, application, Collector và backend được đồng bộ; timestamp được so sánh theo UTC.

Không dùng datasource production cho bài lab tạo lỗi. Nếu một nguồn chưa được cài, đánh dấu phần liên kết tương ứng là **chưa kiểm thử**; không tạo dữ liệu giả rồi báo là backend thật đã hoạt động.

### 3.2. Xác minh metric names và labels

Trong Prometheus Explore, tìm các metric đang thực sự được export. Ví dụ bài dùng:

- http_requests_total với labels service, environment, version, code — counter HTTP requests.
- http_server_request_duration_seconds_bucket với labels service, environment, version, le — classic histogram bucket.
- http_server_request_duration_seconds_count với labels service, environment, version — histogram count.
- up với job=checkout — scrape health của target.

Tên metric và label là giả định cho fixture. Nếu ứng dụng dùng http_server_requests_total, status_code, service_name hoặc OpenTelemetry resource labels, điều chỉnh query theo schema thật. Không đổi instrumentation chỉ để làm ví dụ khớp tên.

### 3.3. Điều kiện chạy test

Ghi lại trước khi chạy:

| Thuộc tính | Giá trị fixture |
| --- | --- |
| Service | checkout |
| Environment | staging |
| Version | v-test-1 |
| Scrape interval | 15s |
| Baseline | 10:00–10:05 UTC |
| Fault window | 10:05–10:10 UTC |
| Tổng requests | 1.000 |
| Expected 5xx | 100 |
| Annotation start/end | 10:05 / 10:10 UTC |
| Histogram type | Classic cumulative buckets |
| Query range dùng để đối chiếu | 5m |

Đảm bảo dashboard time picker bao phủ ít nhất 09:55–10:15 UTC để thấy baseline, fault và recovery/flush. Chọn absolute time range trong lúc kiểm thử; relative range như Last 15 minutes có thể trượt trong khi người học đang so sánh.

### 3.4. Chạy fault injection an toàn

Nếu có staging app, tạo lỗi có kiểm soát qua test-only configuration hoặc mock dependency:

- Đặt một tỷ lệ request cố định trả 5xx trong fault window.
- Thêm delay có giới hạn vào mock inventory để tăng latency.
- Giữ request rate và payload class ổn định giữa baseline và fault.
- Ghi test run ID vào logs và trace attributes.
- Tắt fault flag ở cuối scenario và xác nhận service hồi phục.
- Đặt timeout, rate limit và giới hạn thời gian; có người quan sát và nút dừng.

Không dùng lệnh xóa dữ liệu, kill workload production, làm cạn connection pool hoặc cố ý làm hỏng dependency dùng chung. Nếu test driver không thể bảo đảm đúng 500 requests mỗi cửa sổ, ghi actual counts và tính expected values từ số đã thực sự gửi/nhận.

### 3.5. Nếu không có staging backend

Có thể dùng fixture cố định từ datasource thử nghiệm hoặc dữ liệu bảng/CSV đã chuẩn bị. Giữ nguyên timestamp, counts, bucket values và expected result trong bài. Khi báo cáo, ghi **synthetic fixture validated**; không ghi **Prometheus/Loki/Tempo integration passed** nếu chưa query backend thật.

## 4. Tạo fixture metrics và tính kết quả độc lập

### 4.1. Request counter theo status code

Counter là giá trị tích lũy. Bảng sau ghi **giá trị counter tại ranh giới cửa sổ**:

| Metric series | 10:00 | 10:05 | 10:10 | Delta baseline | Delta fault |
| --- | ---: | ---: | ---: | ---: | ---: |
| code=200 | 0 | 485 | 880 | 485 | 395 |
| code=400 | 0 | 10 | 20 | 10 | 10 |
| code=500 | 0 | 5 | 100 | 5 | 95 |
| **Tổng** | **0** | **500** | **1.000** | **500** | **500** |

Trong fixture, counter được cập nhật đều theo thời gian và Prometheus scrape mỗi 15 giây. Delta dùng để tính expected result; panel rate được kiểm tra ở các cửa sổ 5 phút tương ứng. Nếu scrape bị gián đoạn hoặc counter reset, phải điều tra scrape/series trước khi so sánh con số.

### 4.2. Classic histogram cumulative counters

| Series | 10:00 | 10:05 | 10:10 | Delta baseline | Delta fault |
| --- | ---: | ---: | ---: | ---: | ---: |
| _bucket le=0.1 | 0 | 400 | 500 | 400 | 100 |
| _bucket le=0.3 | 0 | 470 | 770 | 470 | 300 |
| _bucket le=0.5 | 0 | 490 | 940 | 490 | 450 |
| _bucket le=1.0 | 0 | 500 | 1.000 | 500 | 500 |
| _bucket le=+Inf | 0 | 500 | 1.000 | 500 | 500 |
| _count | 0 | 500 | 1.000 | 500 | 500 |

Buckets phải cumulative theo le: giá trị tại 0.3 không nhỏ hơn giá trị tại 0.1; +Inf bằng tổng observations. Nếu dữ liệu thật vi phạm điều này, kiểm tra instrumentation/exporter/schema trước khi tin quantile.

### 4.3. Tính bằng tay trước khi mở dashboard

Baseline:

\[
500/300 = 1.6667\text{ requests/s}
\]

\[
5/500 = 0.01 = 1\%
\]

Fault:

\[
500/300 = 1.6667\text{ requests/s}
\]

\[
95/500 = 0.19 = 19\%
\]

Toàn bộ 10 phút:

\[
1000/600 = 1.6667\text{ requests/s}
\]

\[
100/1000 = 0.10 = 10\%
\]

Tính rate 5xx fault:

\[
95/300 = 0.3167\text{ errors/s}
\]

Việc request rate giữ nguyên trong khi 5xx ratio tăng từ 1% lên 19% là dấu hiệu quan trọng: lỗi không phải do panel chỉ hiển thị traffic nhiều hơn.

### 4.4. Tính p95/p99 từ buckets

Classic histogram quantile dùng rank q × observations và nội suy trong bucket chứa rank đó:

| Cửa sổ | Quantile | Rank | Bucket chứa rank | Kết quả |
| --- | ---: | ---: | --- | ---: |
| Baseline | p95 | 475 | 0,3–0,5s: 470→490 | 0,35s |
| Baseline | p99 | 495 | 0,5–1,0s: 490→500 | 0,75s |
| Fault | p95 | 475 | 0,5–1,0s: 450→500 | 0,75s |
| Fault | p99 | 495 | 0,5–1,0s: 450→500 | 0,95s |

Đây là kết quả theo interpolation của fixture. Với classic histogram, quantile không thể chính xác hơn độ phân giải buckets và giả định phân bố trong bucket. Không so p95 từ histogram với duration của một trace rồi đòi chúng bằng nhau.

## 5. Xây các panel cần kiểm thử

### 5.1. Request rate

Query minh họa trong test dashboard, với cửa sổ cố định 5 phút để đối chiếu:

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      service="checkout",
      environment="staging",
      version="v-test-1"
    }[5m]
  )
)
~~~

Kỳ vọng baseline và fault đều xấp xỉ **1,6667 requests/s**. Panel dùng Time series, unit requests/sec. Sau khi test fixture đạt, dashboard dùng chung có thể thay selector cố định bằng variables và $__rate_interval; lưu ý query step/range có thể làm kết quả khác nhẹ.

### 5.2. Error ratio 5xx

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      service="checkout",
      environment="staging",
      version="v-test-1",
      code=~"5.."
    }[5m]
  )
)
/
sum by (service) (
  rate(
    http_requests_total{
      service="checkout",
      environment="staging",
      version="v-test-1"
    }[5m]
  )
)
~~~

Kỳ vọng:

- Baseline: **0,01**, tương đương **1%**.
- Fault: **0,19**, tương đương **19%**.

Đặt Grafana Unit **Percent (0.0–1.0)**; không nhân thêm 100. Đặt threshold ví dụ 5% chỉ là ngưỡng minh họa của bài lab, không phải ngưỡng production/SLO mặc định.

### 5.3. Error rate tuyệt đối

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      service="checkout",
      environment="staging",
      version="v-test-1",
      code=~"5.."
    }[5m]
  )
)
~~~

Kỳ vọng baseline **0,0167 errors/s**, fault **0,3167 errors/s**. Unit requests/sec hoặc errors/sec theo naming convention dashboard. Đặt panel cạnh error ratio để người xem phân biệt tốc độ lỗi với tỷ lệ lỗi.

### 5.4. p95 và p99 latency

p95:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(
      http_server_request_duration_seconds_bucket{
        service="checkout",
        environment="staging",
        version="v-test-1"
      }[5m]
    )
  )
)
~~~

p99:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, service) (
    rate(
      http_server_request_duration_seconds_bucket{
        service="checkout",
        environment="staging",
        version="v-test-1"
      }[5m]
    )
  )
)
~~~

Đơn vị raw là **seconds**. Kỳ vọng baseline p95 **0,35s**, p99 **0,75s**; fault p95 **0,75s**, p99 **0,95s**. Query giữ le trong aggregation. Nếu metric là native histogram, query classic _bucket không áp dụng nguyên xi; kiểm tra Prometheus/Grafana version và native histogram support.

### 5.5. Scrape health và sample count

Kiểm tra up để tránh hiểu missing data là zero:

~~~promql
up{job="checkout", environment="staging"}
~~~

Đếm số observations trong cửa sổ:

~~~promql
sum by (service) (
  increase(
    http_server_request_duration_seconds_count{
      service="checkout",
      environment="staging",
      version="v-test-1"
    }[5m]
  )
)
~~~

Kỳ vọng khoảng **500 observations/5m** ở mỗi cửa sổ. increase() là ước lượng có extrapolation; đối chiếu với actual event counts và scrape health. Nếu up=0 hoặc sample count thiếu, không kết luận dashboard đang cho zero latency/error.

## 6. Thêm annotations và xác minh mốc thời gian

### 6.1. Tạo hai mốc thử nghiệm

Dùng hai point annotations hoặc một region annotation nếu phiên bản Grafana hỗ trợ:

| Event time UTC | Text | Tags |
| --- | --- | --- |
| 10:05 | TEST fault-start checkout inventory delay | test, service:checkout, env:staging, run:known-failure-01 |
| 10:10 | TEST fault-end checkout inventory delay | test, service:checkout, env:staging, run:known-failure-01 |

Annotation có thể tạo thủ công trong dashboard hoặc nạp qua Grafana Annotations API. Nếu dùng API, trường time thường yêu cầu Unix milliseconds; xác minh schema theo Grafana version. Với 10:05 UTC của ngày test, dùng timestamp được tính từ event time thực tế, không tự điền giờ địa phương như UTC.

### 6.2. Kiểm tra annotation

- Marker start nằm tại ranh giới giữa baseline và fault window.
- Marker end nằm tại ranh giới kết thúc fault window.
- Hai marker có cùng test run ID, service và environment.
- Khi đổi dashboard timezone từ UTC sang Asia/Ho_Chi_Minh, marker vẫn biểu diễn cùng instant.
- Marker không bị lọc mất bởi annotation query hoặc dashboard variables.
- Annotation không xuất hiện trên dashboard production nếu nguồn sự kiện chỉ dành cho staging.

Nếu annotation chỉ được ghi lúc pipeline gửi request thay vì event time, độ trễ mạng/retry có thể làm marker lệch. Ghi cả event time và ingestion time trong nguồn dữ liệu nếu cần audit.

### 6.3. Marker là điểm tham chiếu, không phải expected signal

Không yêu cầu error ratio nhảy đúng tại pixel của marker. Rate query dùng cửa sổ trượt, Prometheus scrape theo chu kỳ và test driver phân phối requests theo thời gian. Dùng marker để xác định vùng cần so sánh; đọc panel cùng query step và scrape cadence.

## 7. Kiểm thử logs và traces đã biết

### 7.1. Structured logs trong fixture

Để kiểm tra liên kết Loki, mỗi failed response trong fixture phát một log event có các trường:

| Field | Giá trị ví dụ | Mục đích |
| --- | --- | --- |
| timestamp | 10:07:12 UTC | Thời điểm lỗi |
| test_run_id | known-failure-01 | Nhận diện lần chạy |
| service | checkout | Service phát log |
| environment | staging | Môi trường |
| version | v-test-1 | Phiên bản |
| request_id | req-000731 | Request cụ thể |
| trace_id | trace ID hợp lệ nếu tracing giữ lại | Liên kết Tempo |
| status_code | 500 | Kết quả HTTP |
| error_type | inventory_timeout | Nhóm lỗi đã cài |
| message | inventory request timed out | Diễn giải ngắn |

Ví dụ LogQL lọc log lỗi theo test run:

~~~logql
{service_name="checkout", environment="staging"}
| json
| test_run_id="known-failure-01"
| status_code="500"
~~~

Tên stream labels và JSON fields phải khớp log schema thật. Nếu environment hoặc service chỉ nằm trong JSON body chứ không phải Loki stream labels, selector đầu tiên cần thay đổi phù hợp.

**Kết quả biết trước:** fixture có 100 HTTP 5xx responses và đúng một error log event cho mỗi response, nên query trả 100 events khi không sampling/filter log. Trong production, log lines có thể nhiều hơn hoặc ít hơn requests do retries, batching, sampling và log level; không dùng số log lines làm request denominator.

### 7.2. Trace fixture và sampling

Với bài test có tracing, bật sampling 100% trong staging và giới hạn tải để có thể kiểm tra từng trace. Mỗi request có một trace ID, root SERVER span tại checkout và client span gọi inventory. Trong fault window, các request lỗi hoặc chậm có downstream span mang error/status hoặc duration theo test design.

Kỳ vọng trong fixture:

- Có 1.000 root traces nếu mỗi request tạo đúng một root trace và pipeline giữ 100%.
- Có 100 traces gắn với response 5xx nếu instrumentation ghi trạng thái lỗi.
- Các trace thuộc fault window có inventory client/server spans dài hơn baseline theo cấu hình delay.
- Log có trace_id mở được trace trong Tempo.
- Span IDs khác nhau giữa caller CLIENT và callee SERVER; hai spans cùng trace context nếu propagation đúng.

Nếu sampling dưới 100%, không yêu cầu Tempo phải có đủ 1.000 traces. Ghi rõ sampling ratio và số trace thực tế; Prometheus counters vẫn là nguồn kiểm tra request/error counts.

### 7.3. Tìm trace bằng ID và kiểm tra waterfall

1. Chọn một log event lỗi có trace_id.
2. Mở Tempo datasource trong Explore và lookup trực tiếp bằng ID.
3. Xác minh service, root span, span kind, parent ID, status và thời gian.
4. So client span của checkout với server span của inventory.
5. Kiểm tra duration của inventory và các events/error attributes.
6. So một trace baseline với một trace trong fault window.
7. Nếu không có trace, kiểm tra sampling, tenant, retention, Collector/exporter và context propagation trước khi kết luận request không tồn tại.

Trace duration là elapsed time của span, không phải CPU time. Trace có thể chỉ đại diện một request; dùng metrics để kiểm tra tổng population.

Nếu cần tìm nhiều trace của service trong Explore, có thể dùng TraceQL selector cơ bản:

~~~traceql
{ resource.service.name = "checkout" }
~~~

Nếu instrumentation ghi test_run_id như resource attribute, thêm điều kiện tương ứng theo schema thực tế. TraceQL search giúp tìm traces phù hợp; trace ID lấy từ log vẫn là cách lookup rõ ràng cho một request cụ thể.

### 7.4. Kết nối logs và traces

Trong Grafana, cấu hình Loki derived fields/data links để trường trace_id mở Tempo nếu datasource mapping hỗ trợ. Kiểm tra link giữ đúng Tempo datasource UID và trace ID. Nếu không có link UI, copy ID và lookup thủ công để kiểm tra nội dung trace.

Không tạo link từ request_id sang trace ID bằng cách ghép chuỗi nếu không có mapping thật. Khi thiếu trace ID, đối chiếu service/environment/version/time range chỉ là tương quan theo phạm vi.

## 8. Quy trình chạy test và đọc dashboard

### 8.1. Chụp trạng thái ban đầu

Trước khi fault injection:

- Chọn dashboard và datasource staging.
- Chọn service=checkout, environment=staging, version=v-test-1.
- Chọn absolute time range bao phủ baseline và fault.
- Kiểm tra panel request rate, 5xx ratio, p95/p99, scrape health.
- Ghi actual counter values và histogram samples tại thời điểm bắt đầu.
- Xác nhận annotation test run cũ không lẫn trong time range.

### 8.2. Chạy baseline

Gửi đúng 500 requests trong 5 phút, giữ tải và payload class ổn định. Sau khi scrape/flush:

- Tổng request delta khoảng 500.
- 5xx delta bằng 5.
- Error ratio khoảng 1%.
- Request rate khoảng 1,6667 req/s.
- p95 khoảng 0,35s và p99 khoảng 0,75s.
- Loki logs có 5 error events theo fixture.
- Tempo có trace theo sampling policy đã công bố.

Ghi kết quả trước khi bật fault flag. Đây là control/baseline để so sánh.

### 8.3. Chạy fault window

Bật test-only fault ở mock inventory, tiếp tục gửi 500 requests trong 5 phút. Tạo annotation fault-start tại 10:05 UTC. Sau khi scrape/flush:

- Request delta khoảng 500; request rate vẫn khoảng 1,6667 req/s.
- 5xx delta bằng 95; error ratio khoảng 19%.
- 5xx rate khoảng 0,3167 errors/s.
- p95 khoảng 0,75s; p99 khoảng 0,95s.
- Logs thể hiện error_type đã cài.
- Traces trong fault window thể hiện downstream inventory span chậm/lỗi theo thiết kế.

Nếu request rate thay đổi mạnh, test chưa giữ tải cố định; không dùng expected ratio/latency trước khi kiểm tra actual counts.

### 8.4. Kết thúc và kiểm tra recovery

Tắt fault flag và tạo annotation fault-end tại 10:10 UTC. Chạy thêm một cửa sổ recovery riêng nếu bài lab yêu cầu. Không gộp recovery vào fault window 5 phút khi tính expected values.

Xác minh:

- Error ratio trở về baseline hoặc mức recovery đã định.
- p95/p99 giảm sau khi sliding window không còn chứa fault samples.
- Logs không còn phát sinh error_type thử nghiệm.
- Traces mới không còn downstream delay đã cài.
- Test run ID và annotations được giữ để người khác có thể tái hiện.

Một rate panel có thể giảm từ từ vì cửa sổ trượt vẫn còn chứa samples của fault window. Không coi sự chậm trễ đó là dashboard lỗi.

### 8.5. Kiểm tra Query Inspector

Với từng panel quan trọng, mở Query Inspector và xem:

- Query cuối sau khi Grafana thay variables/macros.
- Datasource UID và query type.
- Start/end time, step và range selector.
- Response series, labels, timestamps và raw values.
- Query warnings/errors, timeout và số điểm trả về.

Nếu expected query dùng 5m nhưng dashboard macro nội suy thành 1m hoặc 10m, giá trị không còn so trực tiếp với bảng fixture. Trong bài test, cố định 5m để đối chiếu; sau đó kiểm tra macro ở dashboard production-like.

## 9. Kiểm tra dashboard variables, time picker và panel settings

### 9.1. Service/environment/version variables

Kiểm tra lần lượt:

| Test | Input | Kết quả mong đợi |
| --- | --- | --- |
| Default | checkout / staging / v-test-1 | Có dữ liệu fixture |
| Service sai | payment / staging | No data hoặc series payment; không hiện checkout |
| Environment sai | checkout / production | Không lấy dữ liệu staging |
| Version sai | checkout / staging / v-old | No data nếu version không tồn tại |
| Multi-value | checkout và service khác | Series tách đúng service, không gộp nhầm |
| All | All services trong staging | Chỉ hiện dữ liệu thuộc staging |

Kiểm tra biến multi-value được escape đúng theo datasource. Với Prometheus, regex selector và macro variable format regex thường phù hợp; không copy cú pháp này sang SQL/LogQL mà chưa xác minh.

### 9.2. Time picker và query step

- 5 phút baseline phải hiển thị cửa sổ baseline.
- 5 phút fault phải hiển thị cửa sổ fault.
- 10 phút tổng phải cho tổng 1.000 requests và 100 lỗi theo fixture.
- Khoảng không có dữ liệu phải hiện No data theo thiết kế.
- Đổi timezone chỉ đổi nhãn thời gian, không đổi dữ liệu event.
- Query step phải đủ độ phân giải; không dùng step quá lớn khiến spike bị bỏ qua.
- Refresh interval không được ngắn hơn mức cần thiết nếu backend không chịu nổi.

Khi dùng rate, mỗi điểm là ước lượng trên range window kết thúc tại evaluation time. Một điểm tại 10:07 với rate[5m] phản ánh khoảng gần 10:02–10:07, không chỉ requests xảy ra đúng 10:07.

### 9.3. Unit, legend, threshold và tooltip

- Request rate: requests/sec.
- 5xx rate: errors/sec hoặc requests/sec theo naming rõ.
- Error ratio raw 0–1: Percent (0.0–1.0).
- Latency histogram: seconds hoặc milliseconds theo raw value.
- Request counts: requests, không phải requests/sec.
- Legend có service/version/environment khi so sánh nhóm.
- Threshold 5% trong lab chỉ để minh họa; không coi là SLO mặc định.
- Tooltip hiển thị timestamp, raw value và series labels đủ để điều tra.

Kiểm tra panel không nhân 100 hai lần, không gắn unit ms cho giá trị seconds và không gắn requests/s cho increase/count.

### 9.4. No data, zero và query error

| Kết quả | Diễn giải | Test cần chạy |
| --- | --- | --- |
| Giá trị 0 | Có series/samples hợp lệ và giá trị thực bằng 0 | Gửi traffic không lỗi |
| No data | Không có series hoặc không đủ samples/range | Chọn version không tồn tại hoặc time range rỗng |
| Query error | Datasource/query không thực thi được | Dùng datasource test không khả dụng hoặc query sai trong môi trường lab |
| Stale value | Stat/transform giữ giá trị cũ | Kiểm tra Last not null, refresh và thời điểm sample cuối |

Không cấu hình biến mọi No data thành zero để panel trông đẹp. Một scrape target down hoặc metric chưa được export không phải zero errors.

## 10. Test cases và acceptance criteria

### 10.1. Ma trận kiểm thử chính

| ID | Tình huống | Kết quả mong đợi | Pass khi |
| --- | --- | --- | --- |
| DB-01 | Baseline 500 requests | 5xx=5, ratio=1%, p95=0,35s, p99=0,75s | Panel khớp fixture trong tolerance |
| DB-02 | Fault window 500 requests | 5xx=95, ratio=19%, p95=0,75s, p99=0,95s | Panel cho thấy lỗi và latency tăng |
| DB-03 | So request rate | 1,6667 req/s ở cả hai cửa sổ | Volume không bị hiểu nhầm là nguyên nhân |
| DB-04 | 10 phút tổng | 1.000 requests, 100 5xx, ratio=10% | Tổng counts và ratio đúng |
| DB-05 | Annotation start/end | 10:05 và 10:10 UTC | Marker đúng thời gian, service, environment |
| DB-06 | Loki logs | 5 error events baseline, 95 fault | Filter test run và status đúng |
| DB-07 | Tempo trace | Trace ID mở được, downstream span theo fault design | Parent-child, status, duration hợp lý |
| DB-08 | Variable sai | No data/series khác | Không rò dữ liệu checkout staging |
| DB-09 | Time range rỗng | No data | Không hiển thị stale value như hiện tại |
| DB-10 | Scrape target down | up=0 hoặc missing | Dashboard thể hiện telemetry health |
| DB-11 | Recovery | Error/latency giảm sau fault window | Sliding window được diễn giải đúng |
| DB-12 | Query Inspector | Query/step/range/labels đúng | Có thể tái hiện kết quả |

### 10.2. Tolerance và cách chấm

Với fixture đã căn chỉnh scrape interval 15s, có thể đặt tolerance ban đầu:

- Request rate/error rate: ±5% so với expected values.
- Error ratio: ±0,5 percentage point nếu fixture phân phối request không hoàn toàn đều.
- Histogram p95/p99: khớp giá trị nội suy theo bucket; cho phép sai số theo resolution và sample boundaries.
- Counts: so actual counter delta với test driver counts; không dùng rate đã extrapolate làm số nguyên chính xác.
- Timestamp: annotation phải đúng event time; UI display có thể đổi timezone nhưng instant không đổi.

Nếu vượt tolerance, kiểm tra actual request counts, scrape gaps, counter resets, query range, step, bucket monotonicity, labels và instrumentation. Không nới tolerance chỉ để dashboard pass.

### 10.3. Điều kiện PASS toàn dashboard

Dashboard đạt khi:

1. Tất cả panel bắt buộc truy vấn đúng datasource và đúng scope.
2. Baseline/fault values khớp fixture trong tolerance đã ghi.
3. Error ratio, error rate và request rate có semantics/unit khác nhau rõ ràng.
4. p95/p99 giữ đúng histogram labels/buckets và unit.
5. Annotations nằm đúng event times và được lọc theo service/environment.
6. Logs/traces được liên kết bằng IDs thật; nếu chưa có thì giới hạn được ghi rõ.
7. Variables/time picker/No data/query error không tạo kết luận sai.
8. Kết quả có thể tái hiện từ test run ID, query, time range và fixture version.

## 11. Lỗi thường gặp khi dashboard không khớp kịch bản

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Request rate bằng 0 | Sai metric/label, time range rỗng, target không scrape | Kiểm tra raw series, up, Query Inspector và scrape health |
| Error ratio luôn bằng 0 | Label status không khớp regex, metric chỉ đếm success, numerator sai scope | Xem series code/status thực tế và so raw counter deltas |
| Error ratio lớn hơn 100% | Numerator và denominator khác population hoặc unit đã nhân 100 hai lần | Dùng cùng service/environment/version/window; kiểm tra raw ratio |
| Request rate tăng nhưng request count không khớp | Query step/range, scrape gap hoặc counter reset | Kiểm tra samples, resets và actual test driver counts |
| p95/p99 không khớp fixture | Bucket labels thiếu, aggregation sai, quantile interpolation, observations khác population | Kiểm tra cumulative buckets, le, _count và query range |
| p95 thấp hơn mong đợi dù trace chậm | Trace là một request, histogram tổng hợp nhiều requests; sampling/route mix | So đúng population, route và status; không ép quantile bằng trace duration |
| Annotation lệch thời gian | Unix seconds/milliseconds hoặc UTC/local time nhầm | Đối chiếu event timestamp tuyệt đối |
| Marker không hiện | Annotation query tắt, time range hoặc filter loại marker | Kiểm tra dashboard settings, tags, query và panel visualization |
| Logs nhiều hơn số 5xx | Retry, nhiều log events mỗi request, parser/filter | Correlate request_id; không lấy log lines làm denominator |
| Tempo thiếu trace | Sampling, propagation, Collector/exporter, tenant hoặc retention | Kiểm tra sampling, trace ID, pipeline và backend |
| Variable All làm query nặng | Regex rộng, high cardinality, thiếu giới hạn scope | Kiểm tra variable query, labels và query inspector |
| Dashboard pass với staging nhưng fail production | Metric schema/labels/version khác, scrape interval khác, permissions khác | So datasource config và instrumentation; không sao chép fixture assumptions |
| Stat vẫn hiện số cũ khi backend mất kết nối | Last not null hoặc stale data handling | Kiểm tra refresh, null handling và sample timestamp |
| Fault marker đúng nhưng metrics không đổi | Fault flag không kích hoạt, test driver không gửi đúng traffic, panel sai datasource | Kiểm tra application state, actual requests và query raw |

### 11.1. Kiểm tra theo thứ tự để tránh sửa sai chỗ

1. Xác minh test driver thực sự gửi số requests đã định.
2. Kiểm tra application response counts và structured logs.
3. Kiểm tra raw Prometheus counters/histogram samples.
4. Kiểm tra scrape health và counter resets.
5. Kiểm tra query selector, time range, range vector, step và aggregation.
6. Kiểm tra unit/format/threshold/transformations.
7. Kiểm tra annotations và timezone.
8. Kiểm tra Loki/Tempo bằng request ID/trace ID.
9. Chỉ sau khi xác minh các tầng trên mới sửa panel/dashboard.

Không sửa threshold để ép chart giống expected result nếu dữ liệu đầu vào hoặc query sai.

## 12. Bài thực hành A — tính expected values trước khi xem dashboard

### 12.1. Đề bài

Một checkout staging nhận 500 requests trong baseline và 500 requests trong fault window. Baseline có 485 HTTP 2xx, 10 HTTP 4xx, 5 HTTP 5xx. Fault window có 395 HTTP 2xx, 10 HTTP 4xx, 95 HTTP 5xx. Mỗi cửa sổ dài 300 giây.

Classic histogram cumulative counts:

| Bucket | Baseline | Fault |
| --- | ---: | ---: |
| le=0.1 | 400 | 100 |
| le=0.3 | 470 | 300 |
| le=0.5 | 490 | 450 |
| le=1.0 | 500 | 500 |
| le=+Inf | 500 | 500 |

### 12.2. Câu hỏi

1. Tính request rate của mỗi cửa sổ.
2. Tính error rate 5xx theo requests/second.
3. Tính error ratio của baseline, fault và tổng 10 phút.
4. Tính p95/p99 theo nội suy classic histogram.
5. Nếu Grafana hiển thị fault error ratio 0,19 nhưng Unit Percent (0–100) làm nó hiện 0,19%, điều gì sai?
6. Nếu query p95 bỏ le trong aggregation, kết quả có đáng tin không?
7. Nếu dashboard có 19% error ratio nhưng Tempo chỉ tìm thấy 40 traces, có thể kết luận metric sai không?

### 12.3. Đáp án

- Request rate mỗi cửa sổ: 500/300 = **1,6667 requests/s**.
- Baseline 5xx rate: 5/300 = **0,0167 errors/s**.
- Fault 5xx rate: 95/300 = **0,3167 errors/s**.
- Baseline error ratio: 5/500 = **1%**.
- Fault error ratio: 95/500 = **19%**.
- Tổng error ratio: (5+95)/(500+500) = **10%**.
- Baseline p95/p99: **0,35s / 0,75s**.
- Fault p95/p99: **0,75s / 0,95s**.
- Raw ratio 0,19 cần Unit Percent (0.0–1.0) để hiển thị 19%; Unit Percent (0–100) phù hợp khi query đã nhân 100 và trả raw 19.
- Classic histogram cần giữ label le trong aggregation. Bỏ le làm mất bucket boundaries và quantile không còn tính đúng.
- 40 traces có thể do sampling hoặc pipeline drop; Prometheus request counters và Tempo trace population khác nhau. Kiểm tra sampling/ingest, không tự kết luận metric sai.

**Tiêu chí đạt:** tính đúng counts/rates/ratios/quantiles, nêu được đơn vị và giải thích vì sao trace count không bằng request count.

## 13. Bài thực hành B — kiểm thử dashboard hiện có

### 13.1. Bối cảnh

Một dashboard checkout có bốn panel: Request rate, 5xx error ratio, p95 latency và Recent errors. Dashboard có biến service/environment/version và annotation query đọc test events.

Bạn được cung cấp fixture known-failure-01 ở các phần trước. Hãy kiểm tra dashboard mà không sửa ngay query khi thấy kết quả khác expected.

### 13.2. Nhiệm vụ

1. Ghi datasource UID và scope của từng panel.
2. Chọn absolute time range 10:00–10:10 UTC và xác minh hai annotations.
3. Chạy query baseline/fault riêng với cùng cửa sổ 5m.
4. So request rate và error ratio với expected values.
5. Mở Query Inspector và ghi query cuối, step, range và labels.
6. Đổi service sang payment; xác nhận checkout không còn xuất hiện.
7. Đổi environment sang production; xác nhận dữ liệu staging không bị trộn.
8. Mở một log lỗi và dùng trace ID để lookup Tempo.
9. Kiểm tra No data bằng time range rỗng.
10. Viết kết luận dashboard PASS/FAIL kèm evidence.

### 13.3. Mẫu báo cáo kiểm thử

| Trường | Nội dung cần ghi |
| --- | --- |
| Test run ID | known-failure-01 |
| Dashboard UID | UID dashboard thực tế |
| Datasource UIDs | Prometheus, Loki, Tempo |
| Service/environment/version | checkout / staging / v-test-1 |
| Absolute time range | 10:00–10:10 UTC |
| Expected | 1.000 requests, 100 5xx, 10%, p95 fault 0,75s |
| Actual | Số đọc từ panel/Explore |
| Query evidence | Query Inspector output hoặc query đã lưu |
| Log/trace evidence | request_id, trace_id, error_type |
| Result | PASS / FAIL / NOT TESTED |
| Limitation | Sampling, missing datasource, scrape gap hoặc fixture only |

Không điền PASS nếu chưa chạy test; nếu chỉ dùng fixture offline, ghi rõ fixture-only.

## 14. Checklist trước khi chấp nhận dashboard

- [ ] Kịch bản có đầu vào, thời gian và kết quả mong đợi được ghi rõ.
- [ ] Fault injection chỉ chạy trong staging/lab có kiểm soát.
- [ ] Test driver counts khớp request counter deltas.
- [ ] Service, environment, version và datasource scope đúng.
- [ ] Request rate, 5xx rate và error ratio được phân biệt.
- [ ] Numerator/denominator cùng population và time window.
- [ ] Counter được rate trước khi aggregate.
- [ ] Histogram buckets cumulative, giữ le và có _count tương ứng.
- [ ] p95/p99 được tính từ histogram, unit đúng và tolerance được nêu.
- [ ] Annotations dùng event time UTC và hiển thị đúng timezone.
- [ ] Loki logs có test run ID/request ID; không dùng log line count làm request count.
- [ ] Tempo traces được kiểm tra bằng trace ID; sampling policy được ghi rõ.
- [ ] Variables, multi-value, All và invalid values được kiểm tra.
- [ ] Time picker, query step, refresh và range vector được kiểm tra.
- [ ] No data, zero, stale value và query error được phân biệt.
- [ ] Query Inspector xác nhận query cuối, labels, step và datasource.
- [ ] Dashboard có thể tái hiện từ fixture/test run ID.
- [ ] Kết quả PASS/FAIL có evidence và giới hạn được ghi lại.
- [ ] Dashboard provisioning/permissions được kiểm tra nếu có quản lý bằng code.
- [ ] Không tuyên bố integration thật đã PASS khi chỉ kiểm tra synthetic fixture.

## 15. Tài liệu tham khảo chính thức

- Grafana — Dashboards: https://grafana.com/docs/grafana/latest/dashboards/
- Grafana — Explore: https://grafana.com/docs/grafana/latest/explore/
- Grafana — Query Inspector: https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/
- Grafana — Annotations: https://grafana.com/docs/grafana/latest/dashboards/annotations/
- Grafana — Prometheus data source: https://grafana.com/docs/grafana/latest/datasources/prometheus/
- Grafana — Loki data source: https://grafana.com/docs/grafana/latest/datasources/loki/
- Grafana — Tempo data source: https://grafana.com/docs/grafana/latest/datasources/tempo/
- Prometheus — Query functions: https://prometheus.io/docs/prometheus/latest/querying/functions/
- Prometheus — Histograms and summaries: https://prometheus.io/docs/practices/histograms/
- Prometheus — Querying basics: https://prometheus.io/docs/prometheus/latest/querying/basics/
- OpenTelemetry — Traces: https://opentelemetry.io/docs/concepts/signals/traces/
- OpenTelemetry — Sampling: https://opentelemetry.io/docs/concepts/sampling/

Tên menu, datasource settings và query behavior phụ thuộc Grafana, Prometheus, Loki, Tempo và plugin versions. Ví dụ trong bài là **fixture giả định**; chỉ xác nhận integration thật khi đã truy vấn backend được cấu hình và lưu evidence từ môi trường kiểm thử. STEP 4 chỉ ghi nội dung; vòng Content QA chuyên môn thuộc STEP 6 NEW.



