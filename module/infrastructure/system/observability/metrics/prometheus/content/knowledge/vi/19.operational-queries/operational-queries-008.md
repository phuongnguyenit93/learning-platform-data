# Xây dựng chỉ báo SLI về tính sẵn sàng hoặc độ trễ từ metric

## 1. SLI không phải một đường metric bất kỳ trên dashboard

Người dùng báo rằng hệ thống checkout “không dùng được”, nhưng dashboard đang hiển thị `up{job="checkout"} = 1` và CPU thấp. Tại sao?

Vì `up=1` chỉ nói rằng **Prometheus scrape thành công endpoint metrics**. Một dịch vụ vẫn có thể trả HTTP 500, timeout, mất kết nối đến database hoặc mất nhiều giây để xử lý request, dù `/metrics` vẫn phản hồi bình thường.

**Service Level Indicator (SLI)** là một phép đo định lượng về **một khía cạnh chất lượng dịch vụ đối với người dùng**. Hai nhóm SLI thường dùng:

- **Tính sẵn sàng (availability):** trong số các yêu cầu được coi là hợp lệ, bao nhiêu yêu cầu **thành công** theo định nghĩa sản phẩm?
- **Độ trễ (latency):** trong số các yêu cầu hợp lệ, bao nhiêu yêu cầu **đáp ứng trong ngưỡng thời gian mong muốn**? Hoặc phân vị p95/p99 của phân bố độ trễ là bao nhiêu?

Một SLI được xây đúng phải trả lời đủ bốn câu hỏi: **đang đo sự kiện nào**, **đo ở đâu**, **thế nào là tốt/xấu**, **cửa sổ quan sát là bao lâu**. Công thức PromQL chỉ là bước sau cùng.

Bài thuộc chương **Truy vấn vận hành** trong module `OBSERVABILITY_METRICS_PROMETHEUS`, với phạm vi vận hành Prometheus từ time series, scrape/discovery/relabeling, thiết kế nhãn, PromQL đến rules, TSDB, Grafana và xử lý cardinality/hiệu năng. Bài sẽ xây chỉ báo từ các metric Counter và histogram, có lab thực hành và hướng dẫn giám sát dữ liệu thiếu.

Kết thúc bài, người học có thể:

1. Xác định tập sự kiện `valid`, `good`, `bad` cho một SLI cụ thể.
2. Viết availability SLI từ HTTP request Counters và hiểu giới hạn của `up`, `probe_success`.
3. Viết latency-threshold SLI từ classic histogram `_bucket` và `_count`.
4. Tính SLI “thành công **và** nhanh” mà không ghép hai tỷ lệ độc lập một cách sai.
5. So sánh latency threshold ratio, mean, p95 và p99.
6. Xử lý Counter reset, missing labels, zero traffic và mất telemetry.
7. Thiết kế recording rules, burn-rate alerts và bảng điều khiển Grafana theo SLO.
8. Kiểm tra kết quả bằng một lab có hai exporters với số liệu tổng hợp biết trước.

## 2. Định nghĩa good/valid/bad trước khi mở Prometheus

Giả sử luồng người dùng là `POST /api/checkout`. Một quy ước ban đầu:

| Tập | Định nghĩa minh họa | Ví dụ |
| --- | --- | --- |
| **Valid events** | Các requests thuộc tuyến checkout, được tính trong cam kết dịch vụ | Tất cả HTTP requests tới checkout server |
| **Good availability events** | Requests nhận phản hồi đáp ứng tiêu chuẩn “dịch vụ hoạt động” | Phản hồi không phải server-side failure, theo chính sách |
| **Bad availability events** | Valid requests không đạt định nghĩa good | HTTP 5xx, timeout đã instrument, lỗi proxy tương ứng |
| **Good latency events** | Valid requests có duration `≤ T` | Tổng thời gian phản hồi `≤300ms` |
| **Good combined events** | Requests vừa đạt availability vừa đạt latency | Thành công **và** `≤300ms` |

Đặt ký hiệu:

\[
N_{\mathrm{valid}}=\text{số yêu cầu hợp lệ},\qquad
N_{\mathrm{good}}=\text{số yêu cầu tốt}.
\]

Với `N_valid > 0`:

\[
\operatorname{SLI}_{\mathrm{good}}
=\frac{N_{\mathrm{good}}}{N_{\mathrm{valid}}},\qquad
\operatorname{SLI}_{\mathrm{bad}}
=\frac{N_{\mathrm{valid}}-N_{\mathrm{good}}}{N_{\mathrm{valid}}}.
\]

Hai tỷ lệ cộng thành 1 **chỉ khi** good/bad là hai tập không chồng lấp và phủ hết valid events. Nếu một số requests hoàn toàn **không được ghi nhận** hoặc cách phân loại không rõ, công thức không tự sửa được sai sót.

### 2.1. HTTP 4xx có phải lỗi availability?

Không có một đáp án đúng cho mọi dịch vụ:

- `404` cho một URL người dùng gõ sai thường có thể là **phản hồi đúng chức năng** từ dịch vụ.
- `401/403` khi xác thực/ủy quyền hoạt động bình thường có thể được coi là request **được xử lý thành công theo đặc tả**, dù status không là 2xx.
- `429` do rate limiting có thể là hành vi chính sách mong đợi hoặc dấu hiệu người dùng đang bị từ chối dịch vụ.
- `408`, client disconnect hoặc network timeout có thể cần cách phân loại riêng tùy tầng đo.
- `5xx` thường là ứng viên cho bad events, nhưng còn lỗi ngoài HTTP như timeout trước khi có status.

Vì vậy, có hai cách định nghĩa thường gặp:

**A. Server-side availability:** coi mọi request không nhận 5xx là good. Khi ấy `SLI = 1 - 5xx / all requests`. Trong định nghĩa này, 4xx được tính là **không phải lỗi phía server**.

**B. Functional success:** chỉ coi các responses 2xx/3xx (hoặc một tập business outcome cụ thể) là good. Khi ấy `SLI = good-status requests / valid requests`, phải xác định những 4xx/timeout nào thuộc valid và good.

Chọn và ghi rõ một định nghĩa trong tài liệu SLO. Không đổi từ A sang B giữa các dashboard rồi vẫn gọi cả hai là “availability”.

### 2.2. Một request được đo ở lớp nào?

~~~mermaid
flowchart LR
    U["Người dùng"] --> ING["Ingress / Gateway"]
    ING --> APP["Ứng dụng"]
    APP --> DB[("Database")]
    ING --> P["Gateway request Counter / histogram"]
    APP --> M["Application request Counter / histogram"]
    P --> PR["Prometheus scrape"]
    M --> PR
    PR --> Q["PromQL: good / valid"]
    Q --> S["SLI / SLO / Alert"]
~~~

Một lỗi DNS hoặc kết nối từ ngoài có thể **không tới ứng dụng**, nên application metrics không thấy request. Gateway có thể quan sát lỗi ấy, nhưng gateway cũng có thể bị lỗi đến mức không xuất metric.

**Chọn nguồn đo theo trải nghiệm muốn bảo vệ**, và không cộng Counter ở gateway với Counter ở ứng dụng nếu chúng mô tả cùng một request. Với hệ thống nghiêm trọng, kết hợp **white-box request SLI** với **black-box probing** từ bên ngoài để quan sát các failure modes mà ứng dụng không tự thấy.

## 3. Phân biệt availability SLI, uptime metric và khả năng thu thập metrics

### 3.1. `up` đo scrape, không đo trải nghiệm người dùng

~~~promql
up{job="checkout"}
~~~

| Giá trị | Ý nghĩa chính |
| --- | --- |
| `up = 1` | Target được Prometheus quản lý, lần scrape thành công |
| `up = 0` | Target được quản lý, lần scrape không thành công |
| Không có series `up` | Target có thể đã biến mất khỏi discovery, selector sai hoặc sample stale |

Một dịch vụ trả HTTP 503 cho 90% requests nhưng `/metrics` vẫn hoạt động hoàn toàn có thể có `up=1`. Đưa `up` vào **alert về khả năng quan sát**, không dùng nó làm request-based availability SLI.

### 3.2. `probe_success` đo thành công của một phép thăm dò

Nếu triển khai Blackbox Exporter:

~~~promql
probe_success{job="blackbox-http",target="https://example.invalid/health"}
~~~

`probe_success` là mẫu 0/1 cho kết quả của một phép probe được định nghĩa. Một biểu thức time-based kiểu:

~~~promql
avg_over_time(
  probe_success{job="blackbox-http"}[30d]
)
~~~

cho **trung bình các samples probe 0/1 trong 30 ngày** đối với từng series đang có dữ liệu. Nó **không tự bảo đảm** mỗi giây được đại diện đồng đều nếu lịch probe bị gián đoạn, sample vắng hoặc kết quả stale. Để gọi đây là availability theo thời gian, phải thừa nhận giả thiết **probe đều đặn**, định nghĩa rõ tần suất, điểm probe, hành vi timeout và cách xử lý missing observations.

Probe vào `/health` cũng không nhất thiết kiểm thử luồng thanh toán thật. Để đo trải nghiệm, chọn **synthetic transaction** hoặc endpoint thực sự phản ánh chức năng mà SLO cam kết; tránh tạo traffic gây tác dụng phụ ngoài ý muốn.

### 3.3. Request-based và time-based SLI không thể thay nhau

| Nhóm | Tử số | Mẫu số | Trọng số |
| --- | --- | --- | --- |
| Request-based availability | Số valid requests tốt | Tổng valid requests | **Mỗi request** |
| Request-based latency | Requests hoàn thành ≤T | Tổng valid requests | **Mỗi request** |
| Probe-based availability | Số probe thành công | Tổng số probe hợp lệ | **Mỗi phép probe** |
| Time-based availability | Thời gian được coi là sẵn sàng | Tổng thời gian trong cửa sổ | **Thời gian** |

Đừng đổi `99,9% requests thành công` thành “dịch vụ chỉ down 0,1% thời gian”: traffic không đều theo thời gian, nên hai SLI có trọng số khác.

## 4. Thiết kế metrics để có thể tính SLI

### 4.1. Counter cho HTTP outcomes

Giả sử instrumentation công bố:

~~~text
# HELP http_requests_total Total HTTP requests.
# TYPE http_requests_total counter
http_requests_total{service="checkout",environment="prod",route="/api/checkout",method="POST",status="200",instance="api-a:8000"} 10000
http_requests_total{service="checkout",environment="prod",route="/api/checkout",method="POST",status="500",instance="api-a:8000"} 120
http_requests_total{service="checkout",environment="prod",route="/api/checkout",method="POST",status="503",instance="api-b:8000"} 80
~~~

Đây là **số tích lũy** từ lần Counter bắt đầu, không phải số requests trong cửa sổ SLO. Để tính ratio của một khoảng, sử dụng `rate(...[W])` hoặc `increase(...[W])` theo từng series.

**Các nhãn tối thiểu hữu ích** thường là `service`, `environment`, `route` template, `method`, `status` và `instance`. Với nhiều tầng telemetry, có thể có `source` hoặc `job` để tránh đếm trùng. Nhãn động như raw URL, user ID hoặc transaction ID không phù hợp do cardinality và rủi ro lộ dữ liệu.

### 4.2. Histogram cho latency threshold SLI

Classic histogram cho metric `http_request_duration_seconds` có dạng:

~~~text
# TYPE http_request_duration_seconds histogram
http_request_duration_seconds_bucket{service="checkout",le="0.1"} 150
http_request_duration_seconds_bucket{service="checkout",le="0.3"} 280
http_request_duration_seconds_bucket{service="checkout",le="0.5"} 320
http_request_duration_seconds_bucket{service="checkout",le="1.0"} 345
http_request_duration_seconds_bucket{service="checkout",le="+Inf"} 350
http_request_duration_seconds_count{service="checkout"} 350
http_request_duration_seconds_sum{service="checkout"} 65.2
~~~

Các `_bucket` counts là **tích lũy theo upper bound `le`**. Nghĩa là `le="0.3"` đếm các observations có duration **≤0,3 giây**; `le="+Inf"` đếm toàn bộ observations, thường bằng `_count`.

Với SLO ≤300ms, phải có bucket `le="0.3"` nếu muốn tính **tỷ lệ đúng theo ngưỡng đó**. Nếu chỉ có `le="0.25"` và `le="0.5"`, không thể biết chính xác bao nhiêu requests nằm dưới 300ms.

### 4.3. Metric schema của framework không giống nhau

Spring Boot/Micrometer thường có `http_server_requests_seconds_count` và `http_server_requests_seconds_bucket` nếu histogram buckets được bật, với route label thường là `uri`. Một ứng dụng Go/Node/Python có thể xuất tên `http_requests_total` hoặc `http_request_duration_seconds_*` và label `route`. Proxy/ingress lại có tên metrics và labels riêng.

**Không copy query theo tên ví dụ mà không kiểm tra source**:

~~~promql
up

http_requests_total

http_server_requests_seconds_count

http_request_duration_seconds_bucket
~~~

Nếu query rỗng, xác định đúng metric name, labels, scrape job và trạng thái tạo meter ở framework. Một số frameworks chỉ khởi tạo series sau lần request đầu tiên; không có series 5xx chưa chắc là không có lỗi nếu data pipeline đang hỏng.

## 5. Availability SLI từ HTTP Counters: rate trước, tổng sau

### 5.1. Tổng valid requests theo service

Giả sử một SLI có **valid = tất cả requests** được instrument ở job `app-http`, môi trường prod:

~~~promql
sum by (service, environment) (
  rate(http_requests_total{
    job="app-http",
    environment="prod"
  }[5m])
)
~~~

`rate()` tính request rate/giây theo mỗi Counter series, xử lý reset của từng instance trước aggregation. `sum by(service,environment)` cộng qua methods/status/routes/instances để cho ra tổng request rate của service.

Tại sao không tính `rate(sum(counter))`? Vì một instance restart trong khi instance khác vẫn tăng có thể làm **che mất Counter reset**. Thứ tự tốt cho Counters luôn là **rate → sum → ratio**.

### 5.2. Server-side availability = 1 − 5xx ratio

Trong quy ước “mọi response không phải 5xx là good”:

\[
\operatorname{Availability}_{5m}
=1-\frac{\text{5xx RPS}_{5m}}{\text{All RPS}_{5m}}.
\]

PromQL:

~~~promql
1 -
(
  sum by (service, environment) (
    rate(http_requests_total{
      job="app-http",
      environment="prod",
      status=~"5.."
    }[5m])
  )
  /
  sum by (service, environment) (
    rate(http_requests_total{
      job="app-http",
      environment="prod"
    }[5m])
  )
)
~~~

Kết quả là **fraction** trong khoảng 0–1 với dữ liệu đầu vào nhất quán, traffic dương. Ví dụ `0.9992` = **99,92%**. Đây là SLI phía server theo quy ước không phải 5xx, **không phải uptime của máy**.

Nếu status 4xx cũng cần tính vào bad events theo hợp đồng, công thức phải thay đổi. Nếu HTTP timeout hoàn toàn không phát sinh một response metric, cần instrumentation/gateway metric bổ sung, vì `http_requests_total` ghi chỉ tại cuối request có thể **không thấy** request chưa hoàn tất hoặc kết nối bị mất trước handler.

### 5.3. Good-status ratio theo chính sách chặt hơn

Nếu `good` được định nghĩa rõ là phản hồi 2xx hoặc 3xx:

~~~promql
sum by (service, environment) (
  rate(http_requests_total{
    job="app-http",
    environment="prod",
    status=~"2..|3.."
  }[5m])
)
/
sum by (service, environment) (
  rate(http_requests_total{
    job="app-http",
    environment="prod"
  }[5m])
)
~~~

Mẫu số đang bao gồm 4xx và 5xx trong mọi requests. Điều này **coi các request 4xx là không good**, không phù hợp với mọi sản phẩm. Nếu muốn loại một số 4xx khỏi tập valid, phải lọc **nhất quán** ở cả numerator và denominator và ghi rõ chính sách.

Một biến thể cho endpoint checkout chỉ đo `POST /api/checkout`:

~~~promql
sum by (service) (
  rate(http_requests_total{
    job="app-http",
    environment="prod",
    route="/api/checkout",
    method="POST",
    status=~"2.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{
    job="app-http",
    environment="prod",
    route="/api/checkout",
    method="POST"
  }[5m])
)
~~~

**Tử số và mẫu số phải đo cùng tập requests**, cùng thời gian, cùng nguồn và có bộ nhãn ghép vector phù hợp sau aggregation.

### 5.4. Vì sao không average availability ratios theo instance?

Giả sử:

| Instance | Valid requests | Good requests | Availability riêng |
| --- | ---: | ---: | ---: |
| `api-a` | 100 | 99 | 99% |
| `api-b` | 10.000 | 9.000 | 90% |

Trung bình hai tỷ lệ riêng là `94,5%`, nhưng availability trên mọi requests:

\[
\frac{99+9000}{100+10000}
=\frac{9099}{10100}
\approx90{,}09\%.
\]

Trọng số phải là số requests. PromQL phải **cộng good events trước** và **cộng valid events trước**, rồi mới chia, không `avg by(service)(good_rate_per_instance/total_rate_per_instance)`.

### 5.5. Cửa sổ 5 phút và cửa sổ SLO 30 ngày

Với các counters được instrument đầy đủ, một tỷ lệ cho 30 ngày có thể dùng:

~~~promql
1 -
(
  sum by (service) (
    increase(http_requests_total{
      job="app-http",environment="prod",status=~"5.."
    }[30d])
  )
  /
  sum by (service) (
    increase(http_requests_total{
      job="app-http",environment="prod"
    }[30d])
  )
)
~~~

`increase` tính mức tăng Counter ước lượng qua resets và ngoại suy; đây là **xấp xỉ từ các samples đã scrape**, không bảo đảm đếm tuyệt đối từng request khi có mất scrape, thiếu labels, traffic trước instrumentation hoặc thời gian lưu không đủ 30 ngày.

Không lấy `avg_over_time(availability_ratio[30d:1m])` rồi coi đó là availability **theo request** của 30 ngày: các phút có lưu lượng rất khác nhau không có trọng số như nhau. Muốn tổng 30 ngày phải tính **tổng good / tổng valid trong 30 ngày**.

## 6. Latency SLI: tỷ lệ requests nhanh hơn một ngưỡng

### 6.1. Bucket cumulative cho biết số requests ≤T

Một classic histogram:

~~~text
http_request_duration_seconds_bucket{le="0.1"} 150
http_request_duration_seconds_bucket{le="0.3"} 280
http_request_duration_seconds_bucket{le="0.5"} 320
http_request_duration_seconds_bucket{le="1.0"} 345
http_request_duration_seconds_bucket{le="+Inf"} 350
http_request_duration_seconds_count 350
~~~

Khi đó:

\[
\operatorname{LatencySLI}_{T=300ms}
=\frac{\text{số valid requests có latency }\le0.3s}
{\text{tổng valid requests}}
=\frac{280}{350}
=0{,}8=80\%.
\]

Không cộng các buckets với nhau để lấy tổng requests: chúng là **cumulative counts**. Không lấy `_sum/_count` rồi coi đó là phần trăm đạt SLO: phép chia ấy là **mean latency**.

### 6.2. PromQL với classic histogram

~~~promql
# Tỷ lệ requests có thời gian không quá 300ms.
sum by (service, environment) (
  rate(http_request_duration_seconds_bucket{
    job="app-http",
    environment="prod",
    le="0.3"
  }[5m])
)
/
sum by (service, environment) (
  rate(http_request_duration_seconds_count{
    job="app-http",
    environment="prod"
  }[5m])
)
~~~

Đơn vị của `_bucket` và `_count` là số **quan sát**; sau `rate()` chúng trở thành observations/giây. Chia hai rates cùng cửa sổ cho một tỷ lệ không có đơn vị.

**Cẩn trọng:** mẫu số `_count` của histogram có thể không trùng `http_requests_total` nếu histogram chỉ instrument một tập routes, chỉ requests hoàn thành hoặc loại một số status. Không tự dùng Counter khác làm denominator nếu chưa kiểm chứng chúng đo **chính xác cùng tập events**.

### 6.3. Tỷ lệ requests chậm hơn ngưỡng

~~~promql
1 -
(
  sum by (service) (
    rate(http_request_duration_seconds_bucket{le="0.3"}[5m])
  )
  /
  sum by (service) (
    rate(http_request_duration_seconds_count[5m])
  )
)
~~~

Đây là **bad latency ratio**, tức tỷ phần quan sát có duration **>300ms** trong tập events được histogram ghi nhận. Với ví dụ 280/350, slow ratio = **20%**.

### 6.4. Tính SLI theo route/method hoặc user journey

~~~promql
sum by (service, route, method) (
  rate(http_request_duration_seconds_bucket{
    job="app-http",
    environment="prod",
    le="0.3"
  }[5m])
)
/
sum by (service, route, method) (
  rate(http_request_duration_seconds_count{
    job="app-http",
    environment="prod"
  }[5m])
)
~~~

Chỉ giữ `route` khi đã dùng **route template** như `/api/orders/{id}`, không phải raw URL chứa user/order ID. Nếu SLO chỉ cam kết tuyến checkout, lọc đúng route và method trước khi cộng; không để traffic của các tuyến nhanh khác làm “đẹp” SLI checkout.

### 6.5. Muốn SLI “thành công và nhanh” phải có dữ liệu giao nhau

Điều kiện **good = status thành công và duration ≤300ms** là **giao** của hai tập:

\[
G= \text{Success}\cap\text{Fast}.
\]

**Không nhân bừa** availability SLI với latency SLI. Tích của hai tỷ lệ chỉ tương ứng với xác suất giao trong những điều kiện xác suất đặc biệt (ví dụ độc lập), vốn không được phép mặc định cho lỗi và độ trễ. Cũng không lấy `min(availability, latency)` và coi đó là tỷ lệ good+fast thực tế.

Để đo chính xác giao trong classic histogram, giữ `status` hoặc `outcome` trên bucket series:

~~~promql
# Good = HTTP 2xx/3xx VÀ latency ≤300ms.
sum by (service) (
  rate(http_request_duration_seconds_bucket{
    job="app-http",
    environment="prod",
    status=~"2..|3..",
    le="0.3"
  }[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count{
    job="app-http",
    environment="prod"
  }[5m])
)
~~~

**Điều kiện triển khai:** histogram thực sự phải mang label `status` (hoặc phân loại kết quả tương đương) và việc chọn good status phải phù hợp SLO. Nếu instrumentation không giữ thông tin giao nhau, không thể khôi phục chính xác `Success ∩ Fast` từ hai Counters tổng riêng lẻ. Cần thiết kế telemetry ngay tại điểm phát sinh quan sát.

## 7. P95 và mean giúp điều tra, nhưng khác SLI theo ngưỡng

### 7.1. P95 từ histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket{
      job="app-http",
      environment="prod"
    }[5m])
  )
)
~~~

Đây là **ước lượng phân vị p95**, đơn vị giây. `histogram_quantile()` nội suy dựa trên cumulative bucket rates; không có từng duration gốc. Kết quả phụ thuộc bucket boundaries và độ phủ dữ liệu.

Quan trọng:

- `sum by(service,le)` giữ **le** khi gộp các instances.
- Không tính `avg(p95_per_instance)` để suy ra p95 toàn service: quantiles **không cộng tuyến tính**.
- Bucket `le="+Inf"` cần tồn tại để histogram classic hợp lệ.
- P95 từ buckets quá thưa có sai số lớn, đặc biệt quanh ngưỡng SLO.
- Khi histogram chưa có observations hoặc cấu trúc không hợp lệ, kết quả có thể `NaN`/rỗng; không ép nó thành `0s`.

### 7.2. Mean latency

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_sum{job="app-http"}[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count{job="app-http"}[5m])
)
~~~

Tử số là tốc độ tăng tổng duration (giây duration/giây), mẫu số là số observations/giây; thương là **giây/request**. Với duration không âm, `_sum` tăng như Counter và có thể dùng `rate()` để xử lý resets.

Nếu histogram đo đại lượng có thể âm, `_sum` có thể giảm, khi ấy không được mặc định `rate(_sum)` có ngữ nghĩa Counter. Với HTTP latency không âm, công thức trên thích hợp.

### 7.3. Ba số đo phục vụ ba câu hỏi

| Metric/SLI | Câu hỏi | Có thể dùng trực tiếp làm SLO? |
| --- | --- | --- |
| `p95 = 0.42s` | Vùng đuôi phân bố 95% nằm ở đâu? | Có thể theo một chính sách p95, nhưng khó cộng error budget theo events |
| `mean = 0.18s` | Một observation trung bình có duration bao nhiêu? | Có thể, nhưng dễ che đuôi latency |
| `fast_ratio=0.992` ở `T=0.3s` | Bao nhiêu **requests** đạt ngưỡng 300ms? | Phù hợp với request-based SLO và error budget |

Với một chính sách “99% requests ≤300ms”, **bucket threshold ratio** trực tiếp đo good/bad events. P95 vẫn hữu ích cho chẩn đoán, nhưng **p95 ≤300ms không tương đương** với “99% requests ≤300ms”.

### 7.4. Native histogram

Với native histogram samples ở metric gốc, công thức có thể khác:

~~~promql
# P95 từ native histogram.
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)

# Tỷ phần quan sát trong khoảng [0, 0.3] giây (ước lượng).
histogram_fraction(
  0,
  0.3,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

`histogram_fraction()` đối với native histograms trả **ước lượng phụ thuộc layout buckets**, không phải cumulative count chính xác ở bucket cổ điển `le="0.3"`. Khi cần bảo đảm SLO tại ngưỡng cụ thể, phải hiểu độ phân giải và sai số của histogram đang dùng.

Native histogram còn có các vấn đề tương thích schema/sample types; query có thể bỏ một số series kèm warning nếu trộn float và histogram trong cùng cửa sổ. Đọc HTTP API `warnings/infos` khi di trú instrumentation, không chỉ nhìn dashboard.

## 8. SLO và error budget: chuyển SLI thành quyết định vận hành

### 8.1. SLI, SLO và SLA không phải cùng một thứ

- **SLI:** phép đo, ví dụ availability ratio 30 ngày.
- **SLO:** mục tiêu nội bộ được cam kết cho SLI, ví dụ availability ≥99,9% trên 30 ngày rolling.
- **SLA:** thỏa thuận với khách hàng, có thể gắn trách nhiệm/hệ quả pháp lý và có phạm vi đo riêng.

Việc có một dashboard “99,95%” không tự tạo SLA. Trước tiên cần văn bản định nghĩa **valid events**, vị trí đo, khoảng đánh giá, đối tượng dịch vụ và chính sách xử lý missing data.

### 8.2. Request-based error budget

Giả sử SLO availability `99.9%` trong 30 ngày, error budget fraction là:

\[
B=1-0{,}999=0{,}001=0{,}1\%.
\]

Nếu cửa sổ có `N_valid=10.000.000` requests thì số bad events tối đa:

\[
N_{\mathrm{allowed\ bad}}
=10.000.000\times0{,}001=10.000.
\]

Nếu đã có 7.500 bad events, ngân sách còn 2.500 bad events **trong giả thiết tổng valid requests cuối kỳ vẫn là 10 triệu**. Với rolling window, tổng valid requests và phần bad trong cửa sổ thay đổi liên tục; không tính ngân sách còn lại một lần rồi dùng mãi.

**Không đổi 0,1% requests lỗi thành 43,2 phút downtime** nếu đang nói request-based SLI. Con số khoảng 43,2 phút là ngân sách **theo thời gian** của 30×24 giờ khi time-based availability là 99,9%, không phải kết quả suy trực tiếp từ 10 triệu requests.

### 8.3. Burn rate

Burn rate mô tả tốc độ tiêu thụ error budget so với tốc độ đều đặn được phép:

\[
\operatorname{BurnRate}(W)=
\frac{\operatorname{BadRatio}(W)}
{1-\operatorname{SLO}}.
\]

Với SLO 99,9%, budget fraction `0.001`:

| Bad ratio trong W | Burn rate | Cách đọc |
| --- | ---: | --- |
| 0,05% | 0,5 | Đang tiêu thụ nửa tốc độ được phép |
| 0,1% | 1 | Bằng tốc độ được phép |
| 0,6% | 6 | Gấp sáu lần tốc độ được phép |
| 1,44% | 14,4 | Gấp 14,4 lần tốc độ được phép |

Ví dụ PromQL burn rate availability 5m với bad = HTTP 5xx:

~~~promql
(
  sum by (service) (
    rate(http_requests_total{status=~"5.."}[5m])
  )
  /
  sum by (service) (
    rate(http_requests_total[5m])
  )
)
/
0.001
~~~

Burn rate trên 5m dễ phản ứng nhanh nhưng có thể nhiễu ở traffic thấp. Dùng **multiwindow burn-rate alerts** để ghép một cửa sổ ngắn và cửa sổ dài, đồng thời áp dụng chính sách đối với lượng quan sát tối thiểu.

### 8.4. Latency error budget

Với SLO “99% requests ≤300ms”, bad latency fraction là:

~~~promql
1 -
(
  sum by (service) (
    rate(http_request_duration_seconds_bucket{le="0.3"}[5m])
  )
  /
  sum by (service) (
    rate(http_request_duration_seconds_count[5m])
  )
)
~~~

Error budget fraction là `0.01`. Burn rate latency:

~~~promql
(
  1 -
  (
    sum by (service) (
      rate(http_request_duration_seconds_bucket{le="0.3"}[5m])
    )
    /
    sum by (service) (
      rate(http_request_duration_seconds_count[5m])
    )
  )
)
/
0.01
~~~

Chỉ so sánh các burn rates có **định nghĩa SLO và tập events cụ thể**. Không lấy 5xx errors ở numerator rồi chia cho histogram observations nếu hai metric ghi nhận tập requests khác nhau.

## 9. Recording rules: giữ cả tử số và mẫu số

### 9.1. Vì sao không chỉ lưu một tỷ lệ?

Nếu bạn lưu mỗi `availability_ratio=0.998` theo instance, thì khi muốn tổng hợp lên toàn service, **không thể tính đúng request-weighted availability bằng `avg` của các tỷ lệ ấy**. Cần giữ:

- **good count rate** hoặc **bad count rate**.
- **valid count rate**.
- Tỷ lệ dẫn xuất ở cấp service thích hợp.

Lưu tử và mẫu riêng giúp debug “ratio xấu vì lỗi tăng hay mẫu số giảm”, hỗ trợ gộp sang region/cluster nếu vẫn giữ labels cần thiết, và giảm lặp query nặng.

### 9.2. Bộ recording rules cho availability

Ví dụ sử dụng Counter `http_requests_total` và chính sách server-side availability (`bad=5xx`):

~~~yaml
groups:
  - name: checkout-availability-sli
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{job="app-http"}[5m])
          )

      - record: service:http_5xx:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{
              job="app-http",status=~"5.."
            }[5m])
          )

      - record: service:http_bad_ratio:rate5m
        expr: |
          (
            service:http_5xx:rate5m
            or on (service, environment)
            (
              0 * service:http_requests:rate5m
            )
          )
          /
          service:http_requests:rate5m

      - record: service:http_availability:rate5m
        expr: |
          1 - service:http_bad_ratio:rate5m
~~~

Trong cùng group, rules được đánh giá tuần tự, nên các recording metrics đã tạo ở trên có thể phục vụ các rules sau. Tuy nhiên, các giá trị recording là dữ liệu **theo cadence evaluation**, không phải samples Counter mới được scraper tạo.

**Điều kiện quan trọng:** fallback numerator `or on(...) (0 * denominator)` chỉ hợp lý khi **service có total request Counter đáng tin cậy**, nhưng Counter lỗi chưa được khởi tạo vì chưa có sự kiện. Nó **không chứng minh source metrics đã đầy đủ**; giám sát scrape/inventory phải độc lập.

### 9.3. Bộ recording rules cho latency

~~~yaml
groups:
  - name: checkout-latency-sli
    interval: 30s
    rules:
      - record: service:http_duration_total:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_request_duration_seconds_count[5m])
          )

      - record: service:http_duration_fast_300ms:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_request_duration_seconds_bucket{le="0.3"}[5m])
          )

      - record: service:http_latency_good_ratio:rate5m
        expr: |
          service:http_duration_fast_300ms:rate5m
          /
          service:http_duration_total:rate5m
~~~

Recording `service:http_latency_good_ratio:rate5m` phải đi kèm dữ liệu histogram và được xác nhận `le="0.3"` tồn tại ở mọi replica. Nếu cả hai rates bằng 0, ratio có thể là `NaN`; nếu một vế vắng, kết quả có thể rỗng.

**Không lấy `avg(service:http_latency_good_ratio:rate5m)` theo những time windows không đều traffic** rồi cho là SLI trên mọi requests của cả kỳ. Đối với kỳ dài, tính tổng numerator/denominator từ Counters gốc hoặc kiến trúc preaggregation có bảo toàn trọng số.

### 9.4. Recording rules có thể làm mất chiều phân tích

Nếu lưu `sum by(service,environment)`, bạn không còn nhãn `route`, `method` hoặc `instance` trong recording metric đó. Khi cần SLI riêng cho một route critical, tạo recording rule với `by(service,environment,route,method)` có kiểm soát, hoặc truy vấn từ raw metrics trong thời hạn retention.

Đừng giữ mọi labels (raw URL, user ID, exception text) chỉ để “có thể drill-down sau”; điều đó làm tăng series và nguy cơ rò rỉ dữ liệu. Dùng route template cùng các chiều có cardinality hữu hạn.

## 10. Alerting rules: SLO breach, burn rate và tính đầy đủ dữ liệu

### 10.1. Alert tỷ lệ lỗi 5xx cao

~~~yaml
groups:
  - name: checkout-sli-alerts
    rules:
      - alert: CheckoutAvailabilityDegraded
        expr: |
          (
            (
              sum by (service) (
                rate(http_requests_total{
                  job="app-http",service="checkout",status=~"5.."
                }[5m])
              )
              /
              sum by (service) (
                rate(http_requests_total{
                  job="app-http",service="checkout"
                }[5m])
              )
            ) > 0.01
          )
          and on (service)
          (
            sum by (service) (
              rate(http_requests_total{
                job="app-http",service="checkout"
              }[5m])
            ) > 1
          )
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Checkout HTTP 5xx vượt 1% trong cửa sổ 5m"
~~~

Ngưỡng **1%**, traffic **>1 request/giây** và `for: 5m` chỉ là **ví dụ vận hành**, không phải tiêu chuẩn chung hay SLO chính thức. Với SLO 99,9%, một burn rate alert có thể báo trước khi tỷ lệ lỗi vượt một mức tuyệt đối như vậy.

### 10.2. Alert latency threshold vi phạm

~~~yaml
groups:
  - name: checkout-latency-alerts
    rules:
      - alert: CheckoutSlowRequestFractionHigh
        expr: |
          (
            (
              sum by (service) (
                rate(http_request_duration_seconds_bucket{
                  service="checkout",le="0.3"
                }[5m])
              )
              /
              sum by (service) (
                rate(http_request_duration_seconds_count{
                  service="checkout"
                }[5m])
              )
            ) < 0.99
          )
          and on (service)
          (
            sum by (service) (
              rate(http_request_duration_seconds_count{
                service="checkout"
              }[5m])
            ) > 1
          )
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Tỷ lệ checkout ≤300ms thấp hơn 99%"
~~~

**Lưu ý:** một SLO 99% được đo trong 30 ngày không đồng nghĩa mọi cửa sổ 5 phút **phải** ≥99%. Rule này là cảnh báo tình trạng ngắn hạn, không phải báo cáo kết luận cả chu kỳ SLO đã bị vi phạm.

### 10.3. Multiwindow burn-rate

Một chiến lược phổ biến cho SLO 99,9% dùng hai điều kiện đồng thời: burn rate cao ở **cửa sổ ngắn 5m** và **cửa sổ dài 1h**. Ví dụ biểu thức nếu bạn đã có recording metrics đúng định nghĩa:

~~~promql
(
  service:http_bad_ratio:5m > (14.4 * 0.001)
)
and on (service, environment)
(
  service:http_bad_ratio:1h > (14.4 * 0.001)
)
~~~

**Hai tên recording `service:http_bad_ratio:5m` và `service:http_bad_ratio:1h` ở đây là điều kiện tiên quyết**, chưa được tạo bởi bộ rules `:rate5m` trong mục 9. Muốn dùng biểu thức này, hãy tạo riêng hai recording rules tính từ **cùng định nghĩa bad/valid**, lần lượt bằng cửa sổ `[5m]` và `[1h]`, sau đó mới áp dụng alert. Ngoài ra, cần kiểm tra traffic guard và xử lý missing data.

Ngưỡng burn rate 14,4 là ví dụ phương pháp multiwindow thường dùng cho SLO 30 ngày; thiết kế thật còn có các cặp như 30m/6h với ngưỡng 6, kết hợp severity và quy trình thông báo phù hợp. Không sao chép nguyên một cặp để thay thế hoàn toàn chính sách SRE của tổ chức.

### 10.4. Vì sao alert SLI có thể im lặng khi telemetry mất?

Nếu denominator rỗng, expression `bad/valid` có thể rỗng; alert ratio không có phần tử để firing. Vì vậy cần alerts riêng:

~~~yaml
groups:
  - name: monitoring-completeness
    rules:
      - alert: CheckoutScrapeFailed
        expr: up{job="app-http",service="checkout"} == 0
        for: 2m
        labels:
          severity: warning

      - alert: CheckoutTargetGroupMissing
        expr: absent(up{job="app-http",service="checkout"})
        for: 5m
        labels:
          severity: critical

      - alert: CheckoutRequestCounterMissing
        expr: absent_over_time(
          http_requests_total{job="app-http",service="checkout"}[10m]
        )
        for: 2m
        labels:
          severity: warning
~~~

Giới hạn: `absent(up{service="checkout"})` chỉ phát hiện **mất toàn bộ nhóm**, không phát hiện thiếu một trong nhiều replicas. Cần inventory hoặc expected target count độc lập; `up=0` chỉ nói scrape lỗi, không có nghĩa người dùng chắc chắn bị ảnh hưởng. Nếu Prometheus chết hoàn toàn, nó cũng không tự đánh giá các rule này; cần monitoring bên ngoài/HA.

## 11. Missing data, zero traffic và định nghĩa “không có quan sát”

### 11.1. Ba tình huống khác nhau

| Tình huống | Hình dạng query | Cách đọc |
| --- | --- | --- |
| Có samples, requests rate >0, errors rate =0 | Availability có thể bằng 1 | Có traffic và không ghi nhận bad events |
| Có samples nhưng requests rate =0 | Ratio `0/0` có thể là `NaN` | Không có requests để ước lượng tỷ lệ |
| Counter không có series hoặc range thiếu samples | Vector rỗng | Không đủ dữ liệu; **không tự là 100% availability** |

Mẫu số 0 khác mẫu số **không tồn tại**; tình trạng mất samples khác với Counter có sample giá trị 0. Tránh tô panel “No data” thành 100% chỉ để dashboard trông xanh.

### 11.2. Bù zero có điều kiện cho lỗi 5xx chưa khởi tạo

~~~promql
(
  sum by (service) (
    rate(http_requests_total{status=~"5.."}[5m])
  )
  or on (service)
  (
    0 * sum by (service) (
      rate(http_requests_total[5m])
    )
  )
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Vế phải của `or` chỉ tạo numerator 0 **cho service đang có series tổng requests**. Nó không bịa ra service đã biến mất. Nhưng nếu scraper đang thất bại mà còn samples cũ trong cửa sổ, biểu thức vẫn có thể tính số dựa trên dữ liệu chưa hoàn toàn mới; cần đo freshness/`up` riêng.

Một cách hỗ trợ tốt hơn ngay từ instrumentation là **pre-initialize** các Counter label combinations có tập giá trị biết trước (`status_class="5xx"` chẳng hạn), tránh tạo nhãn động theo user hoặc URL ID để sinh zero.

### 11.3. Traffic thấp tạo tỷ lệ cực đoan

Với một request duy nhất và một lỗi 5xx, error ratio =100%. Với 100.000 requests và 1 lỗi, error ratio =0,001%. Cả hai đúng về số học nhưng mức tin cậy thống kê và tác động vận hành khác nhau.

Trong alerting, cân nhắc:

- Traffic guard tối thiểu phù hợp SLO, không áp dụng chung một ngưỡng cho mọi service.
- Cửa sổ quan sát dài hơn nếu traffic quá thưa.
- Event-count threshold hoặc bộ đếm lỗi tuyệt đối bên cạnh ratio.
- Phân biệt dịch vụ có tính thời vụ/batch với API 24/7.
- Chế độ **No data / insufficient traffic** riêng thay vì tự gán SLI bằng 1.

### 11.4. Tối ưu data freshness

~~~promql
# Kiểm tra target còn scrape và sample up gần đây không.
up{job="app-http"}

time() - timestamp(up{job="app-http"})

# Đếm số samples của Counter trong 5 phút.
count_over_time(http_requests_total{job="app-http"}[5m])

# Tỷ lệ thành công của các samples up có mặt trong 10 phút.
avg_over_time(up{job="app-http"}[10m])
~~~

`count_over_time()` đếm **số samples** trong range, không đếm requests. `avg_over_time(up)` đo tỷ lệ scrape success của những samples 0/1 có mặt, **không tự phát hiện một replica hoàn toàn biến mất** khỏi discovery.

## 12. Labels, aggregation và vector matching

### 12.1. Giữ cùng scope ở numerator và denominator

Nếu muốn availability theo `(service, environment)`:

~~~promql
sum by (service, environment) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (service, environment) (
  rate(http_requests_total[5m])
)
~~~

Hai vế có cùng labels sau aggregation, nên phép chia vector-vector có cặp match. Nếu tử giữ `instance` nhưng mẫu chỉ giữ `service`, output thường rỗng vì labels không khớp; không tự hiểu rỗng là 0%.

Không dùng `group_left` để chữa aggregation sai nếu mục tiêu chỉ là service-level ratio. Đưa cả hai vế về **cùng độ phân giải group-by** trước khi chia.

### 12.2. Theo route và method

~~~promql
# HTTP 5xx ratio theo từng route template và method.
sum by (service, route, method) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (service, route, method) (
  rate(http_requests_total[5m])
)
~~~

Lưu ý route-level ratio của route ít traffic có thể rất nhiễu; dashboard nên hiện **total requests/s** cạnh tỷ lệ. Với SLO gắn trên một user journey, nên lọc đúng entrypoint và các trường hợp cần tính, không cộng tất cả endpoints nhanh/ít ảnh hưởng.

### 12.3. Các nhóm traffic không đều

Không lấy `avg by(service)(availability_ratio_by_instance)` nếu mục tiêu là tỷ lệ trên **tất cả requests**. Thực hiện:

\[
\operatorname{SLI}_{service}
=\frac{\sum_i \mathrm{good}_i}
{\sum_i \mathrm{valid}_i}.
\]

Đây là trung bình có trọng số với trọng số chính là số valid requests từng instance. Tương tự khi gộp qua route, region hay thời gian: **giữ good/valid counts hoặc rates riêng**, đừng chỉ giữ ratio rồi lấy trung bình số học.

### 12.4. Đừng trộn nhiều nguồn đếm trùng

Một request có thể được ghi tại ingress, app và service mesh. Nếu cùng metric name và chỉ khác `job`, phép `sum by(service)` không filter nguồn có thể cộng 2–3 lần. Khi đó SLI không còn phản ánh “mỗi request từ người dùng được tính một lần”. Hãy chọn source-of-truth và lọc `job/source` rõ ràng.

## 13. Lab thực hành: tính ba SLI từ hai exporters

Lab sinh **synthetic HTTP observations**, không gửi các requests kinh doanh thật. Hai Python exporters công bố:

- Counter `demo_http_requests_total` theo `route,method,status`.
- Classic histogram `demo_http_duration_seconds_bucket/_count/_sum` theo **cùng labels**, cho phép tính good+fast.
- Prometheus scrape ở `scrape_interval=10s`.

Tất cả file ví dụ dưới đây được người học tạo trong **thư mục lab riêng**, không phải các file mà worker được phép ghi trong module tài liệu.

### 13.1. Số liệu kỳ vọng trước khi chạy

Mỗi **5 giây**, exporters tạo các observations tổng hợp:

| Exporter | Route | Method | Status | Duration | Observations/tick |
| --- | --- | --- | --- | --- | ---: |
| `checkout-a` | `/api/orders/{id}` | GET | 200 | 0,08s | 80 |
| `checkout-a` | `/api/checkout` | POST | 200 | 0,20s | 19 |
| `checkout-a` | `/api/checkout` | POST | 500 | 0,05s | 1 |
| `checkout-b` | `/api/orders/{id}` | GET | 200 | 0,08s | 10 |
| `checkout-b` | `/api/checkout` | POST | 200 | 0,45s | 6 |
| `checkout-b` | `/api/checkout` | POST | 500 | 1,20s | 4 |

Định nghĩa của lab:

- **Valid** = mọi observations ở hai exporters.
- **Good availability** = HTTP 2xx/3xx, trong dữ liệu này chính là status 200.
- **Good latency** = duration `≤0,3s`, không phân biệt HTTP status.
- **Good combined** = status 2xx/3xx **và** duration `≤0,3s`.

Kiểm tra bằng số học trên 120 observations/tick:

| Đại lượng | Số quan sát/tick | Ratio |
| --- | ---: | ---: |
| Valid | 120 | 100% |
| Good availability (200) | 115 | **95,833%** |
| Bad 5xx | 5 | 4,167% |
| Good latency ≤300ms | 110 | **91,667%** |
| Good availability **và** fast ≤300ms | 109 | **90,833%** |

Lý do `fast=110` nhưng `success∩fast=109`: có **một response HTTP 500 rất nhanh (0,05s)** ở checkout-a. Phản hồi nhanh **không tự đồng nghĩa thành công**. Không thể suy ra `109/120` chỉ bằng cách nhân hai tỷ lệ 115/120 và 110/120.

### 13.2. File `app.py`

~~~python
import os
import time
from prometheus_client import Counter, Histogram, start_http_server

PROFILE = os.getenv("PROFILE", "checkout-a")

# route, method, status, duration_seconds, observations_per_tick
PROFILES = {
    "checkout-a": [
        ("/api/orders/{id}", "GET", "200", 0.08, 80),
        ("/api/checkout", "POST", "200", 0.20, 19),
        ("/api/checkout", "POST", "500", 0.05, 1),
    ],
    "checkout-b": [
        ("/api/orders/{id}", "GET", "200", 0.08, 10),
        ("/api/checkout", "POST", "200", 0.45, 6),
        ("/api/checkout", "POST", "500", 1.20, 4),
    ],
}
if PROFILE not in PROFILES:
    raise ValueError("PROFILE must be checkout-a or checkout-b")

requests = Counter(
    "demo_http_requests",
    "Synthetic HTTP requests, by route, method and status.",
    ["route", "method", "status"],
)
durations = Histogram(
    "demo_http_duration_seconds",
    "Synthetic HTTP request durations in seconds.",
    ["route", "method", "status"],
    buckets=(0.1, 0.3, 0.5, 1.0, 2.0),
)

observations = []
for route, method, status, seconds, quantity in PROFILES[PROFILE]:
    labels = dict(route=route, method=method, status=status)
    counter = requests.labels(**labels)
    histogram = durations.labels(**labels)
    observations.append((counter, histogram, seconds, quantity))

start_http_server(8000, addr="0.0.0.0")

while True:
    for counter, histogram, seconds, quantity in observations:
        counter.inc(quantity)
        for _ in range(quantity):
            histogram.observe(seconds)
    time.sleep(5)
~~~

`Counter("demo_http_requests")` xuất thành metric `demo_http_requests_total` trong Prometheus exposition. Histogram `demo_http_duration_seconds` xuất các classic series `_bucket`, `_sum`, `_count`, gồm `le="0.3"` cho ngưỡng latency SLO.

Từng lượt lặp tăng Counters và ghi 120 histogram observations tổng hợp, nhưng **không** phục vụ 120 HTTP business requests thật. Endpoint `/metrics` của exporters do `start_http_server` cung cấp. Trong lab, `rate()` sẽ xấp xỉ các tốc độ từ tick 5s; vì scheduling và scrape jitter, không yêu cầu số ra luôn trùng đến nhiều chữ số.

### 13.3. File `prometheus.yml`

~~~yaml
global:
  scrape_interval: 10s
  evaluation_interval: 30s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: app-http
    static_configs:
      - targets: ["checkout-a:8000", "checkout-b:8000"]
        labels:
          service: checkout
          environment: lab
~~~

Prometheus gắn `service="checkout"` và `environment="lab"` cho cả hai targets; `instance` nhận giá trị từ target address, nên có thể drill down theo replica.

### 13.4. File `compose.yaml`

~~~yaml
services:
  checkout-a:
    image: python:3.12-slim
    environment:
      PROFILE: checkout-a
    working_dir: /app
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  checkout-b:
    image: python:3.12-slim
    environment:
      PROFILE: checkout-b
    working_dir: /app
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  prometheus:
    image: prom/prometheus:latest
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    ports:
      - "127.0.0.1:9090:9090"
    depends_on:
      - checkout-a
      - checkout-b

volumes:
  prometheus-data:
~~~

Exporter ports chỉ có trong Docker network, không publish ra host. Port 9090 của Prometheus bind ở `127.0.0.1` cho máy chạy lab. Bản lab cần network lần đầu để tải image và package; trong production nên pin images/dependencies, build sẵn, bảo vệ metrics API bằng network controls, TLS/auth và quyền truy cập phù hợp.

### 13.5. Khởi động và chờ có samples

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=40 checkout-a
docker compose logs --tail=40 checkout-b
docker compose exec prometheus \
  promtool check config /etc/prometheus/prometheus.yml
~~~

Mở:

~~~text
http://127.0.0.1:9090/targets
http://127.0.0.1:9090/
~~~

Hai targets `checkout-a:8000` và `checkout-b:8000` cần UP. Vì exporters cài `prometheus-client` lúc khởi động, chúng có thể chưa sẵn sàng ở vài lần scrape đầu; kiểm tra logs và để tích lũy đủ samples cho cửa sổ `[1m]`.

### 13.6. Bài A — Đọc nguồn và tổng valid events

~~~promql
up{job="app-http"}

demo_http_requests_total{job="app-http"}

demo_http_duration_seconds_bucket{job="app-http",le="0.3"}

demo_http_duration_seconds_count{job="app-http"}

sum by (service) (
  rate(demo_http_requests_total{job="app-http"}[1m])
)
~~~

Tổng valid RPS kỳ vọng:

\[
\frac{120\ \text{requests/tick}}{5\ \text{giây/tick}}
=24\ \text{RPS}.
\]

Đừng nhầm `sum(demo_http_requests_total)` với RPS: số Counter thô tích lũy từ lúc exporter khởi động và reset khi restart.

### 13.7. Bài B — Availability SLI

~~~promql
# 2xx/3xx success RPS theo service.
sum by (service) (
  rate(demo_http_requests_total{
    job="app-http",status=~"2..|3.."
  }[1m])
)

# Success / all requests.
sum by (service) (
  rate(demo_http_requests_total{
    job="app-http",status=~"2..|3.."
  }[1m])
)
/
sum by (service) (
  rate(demo_http_requests_total{job="app-http"}[1m])
)
~~~

Kỳ vọng:

~~~text
Good RPS ≈ 115/5 = 23 RPS
Valid RPS ≈ 120/5 = 24 RPS
Availability SLI ≈ 23/24 = 0.958333 = 95.833%
~~~

Tính bad ratio thay thế:

~~~promql
sum by (service) (
  rate(demo_http_requests_total{
    job="app-http",status=~"5.."
  }[1m])
)
/
sum by (service) (
  rate(demo_http_requests_total{job="app-http"}[1m])
)
~~~

Vì lab chỉ có 200/500, tỷ lệ lỗi `5/120≈4,167%` và availability `1−4,167%≈95,833%`. Nếu dữ liệu có 4xx hoặc timeout, hai định nghĩa cần được xem xét lại theo chính sách.

### 13.8. Bài C — Latency threshold SLI

~~~promql
sum by (service) (
  rate(demo_http_duration_seconds_bucket{
    job="app-http",le="0.3"
  }[1m])
)
/
sum by (service) (
  rate(demo_http_duration_seconds_count{
    job="app-http"
  }[1m])
)
~~~

Kỳ vọng:

~~~text
Fast <=0.3s: 110 requests/tick
Valid:        120 requests/tick
Latency SLI:  110/120 = 0.916667 = 91.667%
~~~

Tại sao fast count 110 mà không phải 109? Vì một request **HTTP 500** ở checkout-a có duration 0,05s. Histogram latency độc lập với thành công nếu query không lọc status.

### 13.9. Bài D — Good combined: thành công và ≤300ms

~~~promql
sum by (service) (
  rate(demo_http_duration_seconds_bucket{
    job="app-http",
    status=~"2..|3..",
    le="0.3"
  }[1m])
)
/
sum by (service) (
  rate(demo_http_duration_seconds_count{
    job="app-http"
  }[1m])
)
~~~

Kỳ vọng:

~~~text
Good + fast: 109 requests/tick
Valid:       120 requests/tick
Combined:    109/120 = 0.908333 = 90.833%
~~~

So sánh với:

~~~text
Availability x LatencySLI ≈ 0.958333 x 0.916667 = 0.878472
Actual good-and-fast SLI = 0.908333
~~~

Hai giá trị khác nhau vì sự kiện nhanh và thành công **không độc lập** trong dữ liệu lab. Đó là lý do phải giữ nhãn `status` trên histogram bucket metric nếu SLO yêu cầu giao điều kiện.

### 13.10. Bài E — Mean và p95 từ cùng histogram

~~~promql
# Mean seconds/request.
sum by (service) (
  rate(demo_http_duration_seconds_sum[1m])
)
/
sum by (service) (
  rate(demo_http_duration_seconds_count[1m])
)

# P95 từ classic buckets, giữ le trước histogram_quantile.
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(demo_http_duration_seconds_bucket[1m])
  )
)
~~~

Mean từ số liệu synthetic:

~~~text
checkout-a:
  80*0.08 + 19*0.20 + 1*0.05 = 10.25 seconds/tick
checkout-b:
  10*0.08 + 6*0.45 + 4*1.20 = 8.30 seconds/tick
Global mean:
  (10.25 + 8.30) / 120 = 0.154583 s ≈154.6ms
~~~

Histogram cumulative buckets trên toàn lab có 110 observations ≤0.3s và 116 ≤0.5s. Vị trí p95 là 114/120, nằm trong bucket `(0.3,0.5]`. Nội suy classic histogram cho ước lượng:

\[
\widehat{p95}
\approx 0.3 + \frac{114-110}{116-110}\,(0.5-0.3)
\approx 0.4333\ \text{giây}.
\]

Giá trị này là **ước lượng theo buckets**, không nhất thiết bằng p95 của dữ liệu duration thô. Đó cũng là lý do không dùng p95 để suy ra tỷ lệ requests ≤300ms khi bạn có thể đọc bucket threshold trực tiếp.

### 13.11. Bài F — Per-instance và tác động khi mất exporter

~~~promql
# SLI availability theo từng instance.
sum by (instance) (
  rate(demo_http_requests_total{status=~"2..|3.."}[1m])
)
/
sum by (instance) (
  rate(demo_http_requests_total[1m])
)

# Tổng RPS theo từng instance.
sum by (instance) (
  rate(demo_http_requests_total[1m])
)
~~~

Sau đó thử trong **lab cô lập**:

~~~bash
docker compose stop checkout-b
~~~

Theo dõi:

~~~promql
up{job="app-http"}

sum by (service) (
  rate(demo_http_requests_total[1m])
)
~~~

Khi exporter b dừng, `up{instance="checkout-b:8000"}` có thể thành 0. Các request metrics của b sẽ stale; range functions có thể còn dùng samples cũ trong cửa sổ trước khi chúng ra khỏi range. Vì lab dừng nguồn synthetic thật, lưu lượng **mô phỏng** cũng giảm, nhưng trong production mất metrics **không chứng minh** lưu lượng người dùng đã giảm.

Khởi động lại:

~~~bash
docker compose start checkout-b
~~~

Counters reset là hành vi bình thường khi Python process restart; `rate()` theo từng series có thể xử lý reset, nhưng cần đủ samples. Không dùng kết quả của lab dừng exporter để kết luận một SLI ngắn luôn đo đúng mất kết nối từ góc nhìn người dùng.

### 13.12. Bài G — API response và kết thúc lab

~~~bash
curl --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=sum by (service) (rate(demo_http_requests_total[1m]))'
~~~

Đọc `data.result` để xem labels và values. Nếu empty, kiểm tra scrape/up, time window và metric names, không coi empty là 0. Nếu API có `warnings`/`infos`, đọc để biết các vấn đề types hoặc dữ liệu bị bỏ.

Kết thúc:

~~~bash
docker compose down
~~~

Lệnh này không xóa named volume theo mặc định; hãy chỉ xóa dữ liệu volume khi chắc chắn đó là lab riêng và không có dữ liệu cần giữ.

## 14. Grafana: hiển thị đủ dữ liệu để quyết định

Một dashboard SLI nên có:

| Panel | Biểu thức/đại lượng | Câu hỏi |
| --- | --- | --- |
| Availability SLI 5m | `1 - 5xx_RPS / total_RPS` | Bao nhiêu phần requests không có server error? |
| Latency threshold SLI 5m | `fast_bucket_RPS / duration_count_RPS` | Bao nhiêu requests đạt ngưỡng latency? |
| Good-and-fast SLI | `success_fast_bucket_RPS / valid_RPS` | Bao nhiêu requests vừa đúng chức năng vừa đủ nhanh? |
| SLO 30d progress | `sum(increase(good[30d])) / sum(increase(valid[30d]))` | SLI của cửa sổ SLO hiện tại? |
| Bad events/s | `sum(rate(5xx_count[5m]))` | Số lỗi tuyệt đối có tăng không? |
| Request throughput | `sum(rate(total_count[5m]))` | Mẫu số có traffic đáng kể không? |
| Latency p95 | `histogram_quantile(0.95, sum by(service,le)(rate(bucket[5m])))` | Đuôi latency đang thay đổi như thế nào? |
| Per-route SLI | `sum by(service,route)(...)/sum by(service,route)(...)` | User journey nào bị ảnh hưởng? |
| Scrape health | `up` và target inventory | Có mất nguồn quan sát không? |
| Error budget/burn | `bad_ratio/(1-SLO)` | Tốc độ tiêu thụ ngân sách đang là bao nhiêu? |

Các tên `5xx_RPS`, `fast_bucket_RPS`, `good` và `valid` trong bảng là **ký hiệu giải thích**, không phải tên metric có thể sao chép nguyên xi. Dùng các truy vấn đầy đủ ở mục 5–10 và xác nhận nguồn/labels của môi trường.

### 14.1. Units

| Số đo | Giá trị PromQL | Unit Grafana gợi ý |
| --- | --- | --- |
| Availability/latency ratio | `0.998` | Percent (0.0–1.0), hiển thị 99,8% |
| Request rate | `32.5` | Requests/s |
| Mean/p95 latency | `0.245` | Seconds, hoặc hiển thị tương đương 245ms |
| Burn rate | `14.4` | Không đơn vị hoặc `×` |
| Tổng requests trong window | `100000` | Requests |

Không nhân 100 trong PromQL rồi tiếp tục chọn percent fraction trong Grafana; biểu đồ có thể hiển thị 100 lần thực tế.

### 14.2. No data và null không phải SLI 100%

Grafana có thể cho phép hiển thị `No data` thành giá trị mặc định, nối nulls hoặc dùng transform điền 0. Đó chỉ thay đổi cách biểu diễn, **không phục hồi samples trong Prometheus**. Một SLI chart nên có trạng thái **data unavailable** hoặc chỉ báo completeness riêng thay vì tự thay missing data thành “khỏe”.

Kiểm tra query bằng Prometheus Table và HTTP API trước khi tùy chỉnh biểu đồ. Với alert evaluator Grafana, cấu hình chính sách No Data/Error rõ ràng theo mức rủi ro; không mặc định biến mọi lỗi truy vấn thành OK.

### 14.3. Grafana rate interval và recording rules

Trong panel Grafana có thể viết:

~~~promql
sum by (service) (
  rate(http_requests_total[$__rate_interval])
)
~~~

`$__rate_interval` được Grafana thay thành một cửa sổ đủ dài theo cấu hình scrape interval/độ phân giải. **Prometheus rule evaluator không hiểu biến Grafana**, vì vậy recording/alerting rules phải dùng cửa sổ tường minh như `[5m]`, `[1h]`.

Khi zoom từ 15 phút lên 30 ngày, Graph `step` đổi số mốc đánh giá, không thay đổi lịch scrape. Một đường mượt ở dashboard dài hạn không chứng minh các sự cố ngắn không từng xảy ra.

## 15. Những bẫy đo lường có thể làm sai SLI

### 15.1. Thiếu requests vì chỉ quan sát response hoàn tất

Một server-side Counter tăng **khi request kết thúc** có thể bỏ qua những requests chưa bao giờ tới handler hoặc bị disconnect trước instrumentation. Một histogram latency có thể chỉ đo requests hoàn tất, nên một hệ thống chậm đến mức requests treo lâu có thể trông **ít requests và p95 thấp** nếu các requests treo không được ghi nhận.

Cần so sánh nguồn gateway/ingress, timeout metrics, in-flight requests, queue, client-side errors hoặc synthetic probes khi SLO đại diện trải nghiệm đầu cuối. Không kết luận app healthy chỉ vì histogram không thấy độ trễ lớn.

### 15.2. Tập denominator khác nhau

Availability dùng Counter `http_requests_total`, latency dùng Timer count `http_request_duration_seconds_count`. Nếu Timer không instrument 404/500 hoặc chỉ ghi route cụ thể, hai mẫu số **không tương đương**. Khi muốn SLI combined, thiết kế histogram có status/outcome labels và cùng tập valid requests thay vì ghép số tổng khác nguồn.

### 15.3. Trộn production/staging, cluster/region

~~~promql
sum by (service) (rate(http_requests_total[5m]))
~~~

Nếu có cả prod/staging, biểu thức này cộng cả hai. Điều đó có thể khiến tỷ lệ success của production trông tốt hơn nhờ traffic staging, hoặc tạo những ratios ít ý nghĩa.

Lọc `environment="prod"` và giữ `by(service,environment)` khi cần. Khi SLO cam kết theo region, giữ chiều `region` hoặc báo cáo SLI từng vùng riêng; một region ít traffic nhưng down có thể bị tỷ lệ toàn cầu che khuất.

### 15.4. Counter reset và series churn

`rate()` xử lý Counter reset trên từng series, nhưng mất labels/targets hoặc đổi identity khi deploy có thể khiến contributions biến mất tạm thời. Không dùng `rate(sum(counter))`. Khi availability bất ngờ cải thiện sau rollout, kiểm tra target inventory và số series còn hiện diện; **thiếu telemetry thường trông giống ít lỗi**.

### 15.5. Histogram bucket mismatch và quantile

Nếu một replica có `le="0.3"` còn replica khác không có, `sum by(service,le)` không còn tổng cùng quần thể ở mọi upper bounds. Latency SLI lấy riêng bucket `0.3` chỉ đếm replicas có bucket ấy, nhưng mẫu số `_count` có thể đếm tất cả replicas: **tỷ lệ bị méo nghiêm trọng**.

Chuẩn hóa bucket boundaries và labels across replicas trước khi aggregate. Trong các đợt thay đổi bucket schema, queries lịch sử qua hai phiên bản cần được review; Prometheus không tự khôi phục bucket còn thiếu từ dữ liệu đã lưu.

### 15.6. Non-2xx không phải lúc nào cũng là lỗi người dùng

Định nghĩa good/valid phải có owner phía sản phẩm. Nếu checkout 401 là phản hồi đúng khi người dùng chưa đăng nhập, tính 401 như bad làm availability thấp giả. Ngược lại, một response 200 trả body báo lỗi business mà app chỉ instrument HTTP status sẽ khiến availability ảo cao. Với những user journeys phức tạp, dùng **business outcome Counter** hoặc synthetic checks ngoài HTTP status.

### 15.7. Không dùng kết quả p95 để suy ra tỷ lệ good

P95 từ histogram là ước lượng của một ngưỡng phân vị. Câu hỏi “99% requests ≤300ms?” nên hỏi trực tiếp `bucket{le="0.3"} / count`. Một p95 =290ms không chứng minh 99% requests ≤300ms; nó chỉ liên quan tới mức 95%.

## 16. Cardinality, hiệu năng và bảo mật

### 16.1. Độ lớn series khi instrument HTTP histogram

Giả sử 10 instances × 20 route templates × 4 methods × 5 status groups:

\[
10 \times 20 \times 4 \times 5
=4.000\ \text{bộ nhãn}.
\]

Classic histogram có 5 finite buckets và bucket `+Inf`, tức 6 `_bucket` series cộng `_sum`, `_count` = **8 series/bộ nhãn**. Ước lượng:

\[
4.000\times8=32.000\ \text{time series}
\]

chỉ cho một histogram. Nếu ứng dụng còn có request Counter với cùng bộ nhãn, có thể có thêm khoảng 4.000 series. Với scrape 15s và mọi series tồn tại liên tục, riêng 32.000 series tương ứng khoảng `32.000×4=128.000 samples/phút`.

Đây là **số lý thuyết**, chưa tính combinations không xuất hiện, `_created` tùy client, metadata, head/index và chi phí query. Bật mọi route và status code riêng biệt có thể tốn lớn hơn dùng status_class; quyết định phụ thuộc điều tra cần đến mức độ nào.

### 16.2. Quy tắc nhãn

- Dùng `route="/api/orders/{id}"`, không `route="/api/orders/782349"`.
- Không dùng `user_id`, email, request ID, session ID, token, raw URL/query string làm nhãn.
- Giữ `service`, `environment`, `route`, `method`, `status/outcome` có tập giá trị hữu hạn và được thống nhất trong tổ chức.
- Không thêm nhãn `result_detail` với exception messages hoặc SQL text.
- Cân nhắc đo good/outcome ngay tại instrumentation thay vì regex rất phức tạp trên label thiếu chuẩn hóa.
- Chọn histogram buckets tập trung quanh ngưỡng SLO; mọi replicas cùng boundaries.

### 16.3. Bảo vệ telemetry

Prometheus `/metrics`, query API, Grafana và alert annotations có thể tiết lộ topology, route names hoặc nhãn nghiệp vụ. Không log tokens, secrets, PII; giới hạn quyền, network, TLS/auth, retention và audit theo môi trường. Không bật endpoints công khai chỉ để chạy bài kiểm tra SLI.

### 16.4. Query performance

Một biểu thức `sum(rate(metric[30d]))` trên hàng trăm nghìn series có thể rất đắt, đặc biệt khi Graph query_range đánh giá ở nhiều steps. Để phục vụ SLO dài hạn:

- Đặt query scopes rõ ràng theo `job/environment/service`.
- Giữ cardinality thấp ngay từ instrumentation.
- Dùng recording rules cho numerators/denominators ở cadence hợp lý, hoặc hệ thống long-term storage/rollup đáng tin cậy khi cần.
- Đảm bảo rollups cho Counter xử lý reset chính xác và **giữ tổng good/valid**, không chỉ average các tỷ lệ.
- Đánh giá sample retention thực có đủ cửa sổ SLO hay không.
- Theo dõi query latency, TSDB memory, sample ingestion và annotation warnings khi nâng cấp kiểu histogram.

**Đừng đổi độ chính xác SLI lấy một đường biểu đồ đẹp.** Dashboard có thể downsample để hiển thị, nhưng đánh giá SLO cần định nghĩa đo đạc và aggregate phù hợp.

## 17. Runbook xử lý sự cố SLI

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra |
| --- | --- | --- |
| `up=1` nhưng người dùng báo lỗi | Metrics endpoint hoạt động, business/API vẫn lỗi | 5xx ratio, business outcomes, synthetic probe, gateway |
| Availability ratio rỗng | Thiếu numerator/denominator, thiếu samples, sai labels | Query từng vế, `up`, Counter raw, matching |
| Availability thành 100% khi không có traffic | Dashboard fallback điền 1 hoặc 0 sai | Kiểm tra denominator; 0/0 là NaN, empty không phải healthy |
| Availability quá thấp nhưng app có nhiều 401 đúng chức năng | Định nghĩa good status không phù hợp | Làm rõ good/valid với product owner |
| Availability quá cao nhưng khách hàng timeout | Request chưa tới app, proxy failures, client failures không được ghi | Kiểm tra ingress/blackbox/client telemetry |
| Latency good ratio thấp | Bucket threshold, slow requests, traffic mix | `_bucket{le=T}`, `_count`, by(route/method) |
| Latency good ratio sai hẳn sau deploy | Các replicas có bucket boundaries không giống nhau | So danh sách `le` theo instance |
| p95 khác latency ratio | Hai đại lượng khác nhau, p95 là quantile estimate | Đọc buckets, SLO threshold và window |
| Combined SLI khác tích availability×fast | Success và fast không độc lập | Giữ status trên histogram để đo giao thực |
| Burn rate tăng vọt khi traffic ít | Một vài bad events trên denominator thấp | Traffic guard, event-count/window, sensitivity |
| SLO 30d query rỗng | Retention ngắn hơn W, query quá nặng, mất samples | Kiểm tra retention, raw counters, long-term backend |
| Một region mất nhưng global SLI vẫn tốt | Region ấy ít traffic nên ảnh hưởng ít global | Panel và alert theo region/critical journey |
| 5xx ratio về 0 sau exporter failure | Thiếu metrics bị “điền zero” hoặc chỉ còn targets khỏe | `up`, expected replicas, freshness, recording |
| API success nhưng Grafana thiếu series | Type warnings/infos, transform, time step, labels | Prometheus Table, HTTP API, Grafana Query Inspector |
| Metric mất sau relabeling | Target bị drop hoặc metric_relabel xóa Counter | Targets, discovered labels, scrape config |
| Histogram query quá nặng | Bucket × route × method × status × instance cardinality | Head series, sample ingestion, label design |

### 17.1. Quy trình tám bước

1. **Đọc hợp đồng SLO:** valid/good/bad, entrypoint, region, source, mục tiêu, cửa sổ và exclusions.
2. **Xác minh điểm đo:** app, ingress, client, blackbox; request nào không thể xuất hiện trong telemetry hiện tại?
3. **Đọc raw metrics:** tên thật, labels, `up`, series availability, `_count/_bucket`, timestamps.
4. **Kiểm tra thời gian:** scrape interval, `rate[W]`, số samples, reset, retention và Graph step.
5. **Tách tử/mẫu:** chạy hai query `rate` riêng, xem labels match và numerator có thật sự là tập con valid?
6. **Kiểm tra zero/missing:** denominator 0, vector rỗng, stale samples, fallback và target inventory.
7. **Kiểm tra phân nhóm:** per-instance, route, method, region, traffic weights, bucket boundaries.
8. **Kiểm tra downstream:** recording rules, burn alerts, Grafana percent unit, No Data policy và API warnings.

Nguyên tắc: **không kết luận người dùng được phục vụ tốt chỉ vì dashboard không có điểm lỗi**. Đảm bảo nguồn quan sát hoạt động là một mục tiêu vận hành riêng.

## 18. Câu hỏi và bài tập tự kiểm tra

1. Vì sao `up=1` không chứng minh request-based availability là 100%?
2. Phân biệt **SLI**, **SLO** và **SLA** trong một ví dụ API checkout.
3. Cho ba kiểu 200, 404 và 503. Trong chính sách “bad là 5xx”, status nào là good? Định nghĩa này có nhược điểm gì?
4. Vì sao một 401 có thể là phản hồi đúng chức năng? Khi nào 429 đáng tính vào bad events?
5. Một request timeout trước khi tới handler có được Counter application ghi không? Cần đo ở đâu để bổ sung?
6. Định nghĩa numerator/denominator của availability SLI dựa trên HTTP 2xx/3xx.
7. Viết PromQL availability `1−5xx/total` theo `service,environment`, xử lý Counter resets đúng thứ tự.
8. Vì sao `avg(availability_by_instance)` thường sai khi các instances có traffic khác nhau?
9. Phân biệt request-based availability và time-based availability; vì sao 0,1% request errors không bằng 43,2 phút downtime?
10. `probe_success` đo điều gì? Tại sao trung bình samples probe không tự chứng minh time coverage liên tục?
11. Ý nghĩa `_bucket{le="0.3"}` là gì? `_bucket{le="+Inf"}` liên hệ `_count` ra sao?
12. Viết latency SLI ≤300ms bằng classic histogram buckets và count, trên hai replicas.
13. Nếu ngưỡng SLO là 300ms nhưng histogram không có bucket 0.3, có tính chính xác tỷ lệ ≤300ms được không?
14. Vì sao `histogram_quantile(0.95, ...)` không phải tỷ lệ requests ≤300ms?
15. Vì sao không lấy trung bình p95 của từng instance để suy ra p95 service?
16. Tại sao combined SLI “success AND ≤300ms” không bằng mặc định tích availability × latency ratio?
17. Trong lab, tính availability từ 115/120 requests và phần trăm 5xx từ 5/120.
18. Trong lab, vì sao có 110 fast nhưng chỉ có 109 success-and-fast? Tính hai tỷ lệ.
19. Tính mean và classic p95 ước lượng trong lab từ dữ liệu đã nêu.
20. SLO 99,9%, tổng valid requests 10 triệu. Error budget theo request bằng bao nhiêu bad events?
21. Với SLO 99,9% và bad ratio 1,44%, burn rate bằng bao nhiêu?
22. Vì sao một rule high error ratio có thể không firing khi metric đã biến mất?
23. Phân biệt denominator 0 và denominator vector rỗng trong phép chia PromQL.
24. Nếu service chuyển từ 1 instance sang 5 instances trong rollout, kiểm tra điều gì trước khi tin vào SLI vừa “cải thiện”?
25. Một histogram có 5 finite buckets, `+Inf`, `_sum` và `_count` trên 4.000 label combinations sinh bao nhiêu series lý thuyết?
26. Chỉ ra bốn chiều labels nên giữ trong latency SLI theo route và bốn kiểu labels không nên tạo.
27. Vì sao availability SLI từ app metrics và probe availability có thể khác nhau cùng một thời điểm?
28. Nêu một runbook để phân biệt “dịch vụ lỗi thật”, “metric pipeline hỏng” và “SLI formula sai”.

**Đáp án định hướng:**

- (1) `up` chỉ đo scrape. (2) Phép đo/mục tiêu/thỏa thuận. (3) 200 và 404 thuộc non-5xx, 503 bad; chưa xử lý timeout/business outcome và tính hợp lệ 4xx.
- (4) Auth từ chối đúng đặc tả; 429 có thể là thiếu capacity hoặc policy. (5) Có thể không; ingress/client/synthetic probe.
- (6) Tổng 2xx/3xx requests / tổng valid requests. (7) `1 - sum by(service,environment)(rate(5xx[W])) / sum by(...)(rate(total[W]))`.
- (8) Weight phải theo valid requests. (9) Một bên weighted by requests, một bên by duration. (10) Thành công của phép probe, missing samples làm sai coverage.
- (11) Count cumulative ≤0.3s; +Inf tương ứng tổng observations. (12) `sum by(service)(rate(bucket{le="0.3"}[W])) / sum by(service)(rate(count[W]))`.
- (13) Không; cần bucket boundary hoặc ước lượng có sai số. (14) Quantile location không phải fraction ở ngưỡng. (15) Quantile không tuyến tính.
- (16) Không có giả định độc lập; phải có joint instrumentation. (17) 95,833% và 4,167%. (18) Một 500 nhanh, fast 91,667%, combined 90,833%.
- (19) Mean `18.55/120≈0.1546s`, p95 classic ước lượng `0.4333s`. (20) `10.000` bad events. (21) `14,4`.
- (22) Empty vector không tạo alert instance; cần completeness alerts. (23) `0/0=NaN`, thiếu series tạo vector rỗng. (24) Expected inventory, status, label churn, Counter resets, missing samples.
- (25) `4.000×(6+2)=32.000` series. (26) Ví dụ service, environment, route template, method; không raw URL/user ID/token/request ID.
- (27) Khác vị trí và tần suất đo; app có thể không thấy request thất bại trước khi vào ứng dụng. (28) So SLO contract/source→up/targets→raw series→numerator/denominator→aggregation→Grafana.

## 19. Checklist vận hành trước khi công bố SLI

- [ ] Có **tài liệu định nghĩa SLI**: good, bad, valid, entrypoint, source-of-truth, unit và cửa sổ SLO.
- [ ] Phân biệt request-based, time-based và probe-based availability; `up` không bị dùng như user availability.
- [ ] Có chính sách rõ cho HTTP 4xx, 5xx, timeout, client disconnect và business errors.
- [ ] Mọi Counter tính `rate()/increase()` **trước khi sum()` để xử lý resets theo series.
- [ ] Numerator/denominator cùng population, labels, scope và cửa sổ quan sát.
- [ ] Latency threshold SLI có classic histogram bucket `le=T` đúng mục tiêu SLO.
- [ ] Nếu SLI yêu cầu success∩fast, metric có thể đo **giao của hai điều kiện**.
- [ ] Không nhầm p95/mean với tỷ lệ yêu cầu đạt ngưỡng; không average các p95 per-instance.
- [ ] Không avg ratios của instances/regions/time windows nếu mục tiêu là weighted-by-request ratio.
- [ ] Zero traffic, missing series, NaN và scrape failure được phân biệt trong dashboard/rules.
- [ ] Có monitoring completeness riêng: `up`, `absent()`, expected replicas và external/HA khi cần.
- [ ] Recording rules giữ numerator/denominator hoặc đủ dữ liệu để gộp SLI lại chính xác.
- [ ] Error budget và burn-rate alerts dùng mục tiêu/cửa sổ/traffic guard phù hợp thực tế.
- [ ] Grafana định dạng fraction 0–1 thành percent đúng; No Data không bị tự đổi thành SLO đạt.
- [ ] Labels route/method/status/outcome hữu hạn; tránh PII, token, raw URL và request ID.
- [ ] Histogram bucket schemas thống nhất giữa replicas; kiểm tra khi deploy/di trú native histograms.
- [ ] Sample retention/long-term rollup đủ để tính SLI cho cửa sổ SLO đã chọn.
- [ ] Đã thử raw PromQL, Prometheus HTTP API và đối chiếu số học bằng synthetic events.

## 20. Nguồn tham khảo chính thức và kết luận

Tài liệu cần đối chiếu với phiên bản Prometheus, SDK và môi trường đang dùng:

- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — instant/range selectors, timestamps, staleness, labels.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate`, `increase`, `histogram_quantile`, `histogram_fraction` và over-time functions.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/) — `sum by`, vector matching, `or`, `and`.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/) — cumulative buckets, mean, quantiles và Apdex/latency SLO.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) — expressions, `for` và nhãn alerts.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/) — recording syntax và evaluation semantics.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/) — query result, warnings, infos.
- [Google SRE — Service Level Objectives](https://sre.google/sre-book/service-level-objectives/) — góc nhìn người dùng và cách chọn SLI/SLO.
- [Google SRE Workbook — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/) — error budgets, burn rate và multiwindow alerts.
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/) — dashboard và template variables.

**Kết luận:** Một SLI đáng tin cậy bắt đầu bằng **hợp đồng đo lường**: sự kiện nào hợp lệ, sự kiện nào tốt, ai quan sát và trong cửa sổ nào. Với availability dựa trên requests, dùng `sum(rate(good_counter[W]))/sum(rate(valid_counter[W]))` hoặc `1 - sum(rate(bad_counter[W]))/sum(rate(valid_counter[W]))`. Với latency-threshold SLI dùng classic histogram `sum(rate(bucket{le=T}[W]))/sum(rate(count[W]))`; nếu cần success **và** fast, phải đo giao sự kiện. P95 và mean giúp chẩn đoán nhưng không thay thế tỷ lệ đáp ứng ngưỡng. Luôn đặt SLI bên cạnh traffic, `up`/probe, expected targets, dữ liệu thiếu và error budget để không nhầm **mất khả năng giám sát** với **dịch vụ đang khỏe**.
