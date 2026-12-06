# Kết hợp điều kiện nhãn và cách biểu diễn lựa chọn nhiều giá trị

Khi Prometheus thu thập metrics từ nhiều service, namespace, pod, instance và môi trường, người vận hành thường không chỉ hỏi “metric nào?” mà còn hỏi “**những series nào** trong số rất nhiều series cùng tên?”. Ví dụ, muốn xem **HTTP 5xx của hai job `api` và `worker`, chỉ ở production nhưng không lấy phương thức `OPTIONS`**, chúng ta phải mô tả chính xác từng điều kiện nhãn. Nếu chọn sai, PromQL có thể trả cả staging, bỏ sót dữ liệu hoặc giữ những series thiếu nhãn môi trường mà không ai nhận ra.

Trong chương **PromQL cơ bản** của module `OBSERVABILITY_METRICS_PROMETHEUS`, bài này tập trung vào **label matchers**, cách kết hợp điều kiện và biểu diễn một lựa chọn gồm **nhiều giá trị**. Kỹ năng này được sử dụng xuyên suốt khi vận hành scrape, discovery, relabeling, truy vấn PromQL, recording/alerting rules, tích hợp Grafana và điều tra hiệu năng/cardinality của TSDB.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt metric name, label key/value và danh tính một time series.
2. Đọc đúng bốn toán tử `=`, `!=`, `=~`, `!~` trong vector selector.
3. Ghép nhiều matchers bằng **AND** và dùng regex alternation (`|`) để chọn **một trong nhiều giá trị** của cùng nhãn.
4. Biểu diễn một bộ lọc kiểu **(A hoặc B) và C** hoặc **(A và B) hoặc (C và D)** mà không chọn thừa các tổ hợp chéo.
5. Hiểu regex RE2 được neo toàn giá trị, giá trị nhãn rỗng/không tồn tại, điều kiện hợp lệ khi không có metric name.
6. Phân biệt `job=~"api|worker"` với toán tử vector `or` của PromQL.
7. Tạo Grafana multi-value variable, xử lý lựa chọn All và kiểm tra biểu thức sau nội suy.
8. Dùng các selector này trong truy vấn `up`, `rate()`, tỷ lệ HTTP 5xx và `histogram_quantile()`.

## 2. Dữ liệu mẫu và đơn vị được lọc

Giả sử TSDB có các series sau của Counter `http_requests_total`:

```text
http_requests_total{job="api",environment="production",method="GET",status="200",instance="api-1"} 900
http_requests_total{job="api",environment="production",method="POST",status="500",instance="api-1"} 12
http_requests_total{job="worker",environment="production",method="GET",status="503",instance="worker-1"} 8
http_requests_total{job="worker",environment="staging",method="POST",status="200",instance="worker-stg"} 300
http_requests_total{job="api",environment="staging",method="GET",status="500",instance="api-stg"} 6
http_requests_total{job="frontend",environment="production",method="GET",status="200",instance="frontend-1"} 400
http_requests_total{job="worker",environment="production",method="OPTIONS",status="404",instance="worker-2"} 20
http_requests_total{job="worker",method="GET",status="200",instance="worker-legacy"} 50
```

Đây là dữ liệu **giả lập để suy luận điều kiện**, không phải endpoint có thật. Mỗi dòng có cùng tên metric nhưng labelset khác nhau, nên là một **time series** độc lập. Series cuối **không có nhãn `environment`** — trường hợp cần chú ý khi dùng toán tử phủ định.

Để chọn series theo label:

```promql
http_requests_total{job="api",environment="production"}
```

Prometheus chọn các series có **đồng thời** tên metric `http_requests_total`, `job="api"` và `environment="production"`. Kết quả là hai series đầu, dù giá trị Counter của chúng là 900 và 12. **Giá trị của sample không tham gia label matching**: bộ lọc `{...}` chọn series, không chọn từng request hoặc dòng log.

```mermaid
flowchart LR
  A["Các time series trong TSDB"] --> B["Tên metric + label matchers"]
  B --> C["Các series được chọn"]
  C --> D["rate / sum / histogram_quantile"]
  D --> E["Dashboard / alert"]
```

Nếu phải kiểm tra một request riêng lẻ, dùng logs/traces thay vì nhét `request_id` vào label; label động theo request tạo rất nhiều series và làm tăng cardinality/churn.

## 3. Bốn toán tử so khớp nhãn

| Toán tử | Ý nghĩa | Ví dụ | Điểm cần nhớ |
|---|---|---|---|
| `=` | So khớp **chính xác** một giá trị | `job="api"` | `|` chỉ là ký tự thường trong chuỗi |
| `!=` | Chọn giá trị **khác** một giá trị | `method!="OPTIONS"` | Có thể chọn cả series **thiếu nhãn** |
| `=~` | So khớp biểu thức chính quy **RE2** | `job=~"api|worker"` | Dùng để chọn nhiều giá trị trong một nhãn |
| `!~` | Chọn giá trị **không khớp** RE2 | `status!~"5[0-9]{2}"` | Có thể chọn cả series **thiếu nhãn** |

```promql
# Chọn đúng job api.
http_requests_total{job="api"}
```

```promql
# Chọn những job không phải frontend.
http_requests_total{job!="frontend"}
```

```promql
# Chọn hai job api HOẶC worker.
http_requests_total{job=~"api|worker"}
```

```promql
# Loại các nhãn status thuộc HTTP 500–599.
http_requests_total{status!~"5[0-9]{2}"}
```

`status` là **chuỗi** nhãn, nên `status=~"5[0-9]{2}"` kiểm tra ba ký tự, ký tự đầu là 5. Nó **không có nghĩa** Counter hiện tại có giá trị lớn hơn 500.

## 4. Nhiều matchers trong cùng `{...}` là AND

Trong một selector, dấu phẩy nối các điều kiện theo **AND**. Một series phải thỏa tất cả:

```promql
http_requests_total{
  environment="production",
  job=~"api|worker",
  status=~"5[0-9]{2}",
  method!="OPTIONS"
}
```

Cách đọc:

> Chỉ lấy production **và** job thuộc api hoặc worker **và** status 5xx **và** method không phải OPTIONS.

Kiểm tra trên dữ liệu mẫu:

| Series | Production? | Api/worker? | 5xx? | Không OPTIONS? | Kết quả |
|---|---|---|---|---|---|
| api / production / GET / 200 | Có | Có | Không | Có | Loại |
| api / production / POST / 500 | Có | Có | Có | Có | **Giữ** |
| worker / production / GET / 503 | Có | Có | Có | Có | **Giữ** |
| worker / staging / POST / 200 | Không | Có | Không | Có | Loại |
| api / staging / GET / 500 | Không | Có | Có | Có | Loại |
| frontend / production / GET / 200 | Có | Không | Không | Có | Loại |
| worker / production / OPTIONS / 404 | Có | Có | Không | Không | Loại |
| worker / thiếu environment / GET / 200 | Không | Có | Không | Có | Loại |

**Chỉ có hai series được giữ**, tương ứng Counter 5xx của `api-1` và `worker-1`. Dấu phẩy không có nghĩa OR; không đặt `&&`, `AND` hoặc `in` bên trong `{...}` như khi viết SQL.

### 4.1. Có thể đặt hai điều kiện trên cùng label

```promql
# Trong tập api/worker, loại worker => chỉ còn api.
http_requests_total{job=~"api|worker",job!="worker"}
```

Tất cả matchers của `job` đều phải đúng. Ngược lại:

```promql
# Hai điều kiện cùng một label nhưng không thể đồng thời đúng.
http_requests_total{job="api",job="worker"}
```

Biểu thức này **hợp lệ về cú pháp nhưng rỗng về kết quả**; một series không có hai giá trị `job` đồng thời. Không dùng nó để biểu diễn “api hoặc worker”.

## 5. Chọn nhiều giá trị cùng nhãn với `=~` và ký tự `|`

Ký tự `|` trong regex RE2 biểu thị **một trong các lựa chọn**:

```promql
# Chỉ api HOẶC worker.
up{job=~"api|worker"}
```

```promql
# Một trong ba môi trường.
up{environment=~"production|staging|qa"}
```

```promql
# Chỉ hai phương thức ở production và hai job.
http_requests_total{
  method=~"GET|POST",
  environment="production",
  job=~"api|worker"
}
```

| Cách viết | Ý nghĩa thực tế | Chọn api + worker? |
|---|---|---|
| `job="api|worker"` | Chỉ nhãn có **giá trị literal** là `api|worker` | Không |
| `job=~"api|worker"` | Nhãn có giá trị api hoặc worker | **Có** |
| `job="api",job="worker"` | Nhãn đồng thời bằng api và worker | Không |
| `job=~"api.*|worker.*"` | Mọi tên bắt đầu bằng api hoặc worker | Có thể chọn **quá rộng** |

Khi job tên `api-canary`, `job=~"api|worker"` **không** chọn nó, nhưng `job=~"api.*|worker.*"` có chọn. Nếu chỉ muốn một tập giá trị đã phê duyệt, dùng regex alternation chính xác.

### 5.1. Nhóm giá trị và tiền tố/hậu tố

```promql
# Hai job chính xác api-prod hoặc worker-prod.
up{job=~"(api|worker)-prod"}
```

```promql
# Các job api-eu, api-us, worker-eu, worker-us.
up{job=~"(api|worker)-(eu|us)"}
```

```promql
# Nhiều job và nhiều environment: mọi tổ hợp có thật đều được chọn.
up{job=~"api|worker",environment=~"production|qa"}
```

Điều kiện cuối **không ghép cặp** api→production, worker→qa. Nó chọn một time series nếu `job` thuộc một tập **và** `environment` thuộc tập còn lại, kể cả api-qa và worker-production khi các series đó tồn tại.

### 5.2. Chọn ngoại lệ bằng phủ định

```promql
http_requests_total{method!~"OPTIONS|TRACE|HEAD"}
```

Biểu thức chọn mọi method không thuộc ba giá trị trên. Nhưng nó **cũng chọn series không có nhãn method**, vì nhãn thiếu được so khớp như chuỗi rỗng. Nếu cần bắt buộc nhãn tồn tại và không rỗng:

```promql
http_requests_total{
  method!~"OPTIONS|TRACE|HEAD",
  method=~".+"
}
```

Hai matchers trên cùng `method` có quan hệ AND: **không thuộc danh sách cấm và không rỗng**.

## 6. Regex RE2, neo toàn chuỗi và ký tự đặc biệt

Prometheus dùng **RE2** và label regex được **neo vào toàn bộ giá trị nhãn**. Nghĩa là `job=~"api"` chỉ khớp chuỗi `api`, không tự tìm `api` bên trong `my-api` hoặc `api-v2`.

| Regex trong `job=~"..."` | Giá trị khớp | Giá trị không khớp |
|---|---|---|
| `api` | api | api-v2, my-api |
| `api.*` | api, api-v2 | my-api |
| `.*api.*` | api, my-api, api-v2 | worker |
| `api|worker` | api, worker | api-canary |
| `(api|worker)-[0-9]+` | api-1, worker-27 | api, api-x |
| `prod.*` | production, prod-eu | preproduction |

**Không cần thêm `^` và `$` trong mỗi label matcher để có full-match**. Tuy nhiên phải chủ động dùng `.*` khi muốn tìm một chuỗi con; việc này cũng làm regex rộng hơn nhiều.

### 6.1. Dấu chấm không phải dấu chấm literal

Trong regex, `.` là wildcard đại diện cho một ký tự; `+`, `*`, `?`, `(`/`)`, `[`/`]` cũng có ngữ nghĩa regex.

```promql
# Regex rộng hơn dự kiến vì "." là wildcard.
up{instance=~"api.example.org:8080"}
```

Nếu buộc phải dùng regex, dấu chấm literal cần được escape. Trong chuỗi PromQL nháy kép có **hai lớp escaping** (PromQL string và regex):

```promql
# Dấu "." literal; chọn 8080 hoặc 9090.
up{instance=~"api\\.example\\.org:(8080|9090)"}
```

Để so sánh một instance chính xác, `instance="api.example.org:8080"` thường rõ ràng và ít lỗi hơn.

### 6.2. Một số mẫu cần nhớ

| Nhu cầu | Regex | Ghi chú |
|---|---|---|
| Một trong ba job | `api|worker|gateway` | Khớp toàn giá trị |
| Tên bắt đầu bằng api- | `api-.*` | Nhận cả api- |
| Ít nhất một ký tự sau api- | `api-.+` | Không nhận api- |
| Status 5xx | `5[0-9]{2}` | Không nhận 5000 |
| Status 2xx hoặc 3xx | `[23][0-9]{2}` | Hai nhóm trong character class |
| Không rỗng | `.+` | Không khớp nhãn thiếu |
| Bất kỳ, kể cả rỗng | `.*` | Có thể chọn nhãn thiếu |
| Một trong hai tên có suffix | `(checkout|catalog)-prod` | Nhóm để giới hạn lựa chọn |

RE2 không hỗ trợ nhiều tính năng PCRE như lookbehind/lookahead hay backreferences. Khi viết regex trong YAML, JSON, shell hoặc Grafana có thể còn có **lớp escaping bên ngoài PromQL**; cần xem câu query sau khi nội suy để biết engine thực sự nhận chuỗi nào.

## 7. Nhãn thiếu, chuỗi rỗng và bẫy phủ định

Quy tắc Prometheus: **matcher khớp giá trị rỗng cũng chọn series không có nhãn đó**. Với label matching, một nhãn bị thiếu được xử lý như giá trị `""`.

Ví dụ có ba series:

```text
up{job="api",environment="production"} 1
up{job="worker",environment="staging"} 1
up{job="worker",instance="legacy-worker"} 1
```

| Matcher trên environment | Production | Staging | Thiếu environment |
|---|---|---|---|
| `environment="production"` | Giữ | Loại | Loại |
| `environment!="production"` | Loại | Giữ | **Giữ** |
| `environment=~"production|staging"` | Giữ | Giữ | Loại |
| `environment!~"production|staging"` | Loại | Loại | **Giữ** |
| `environment=""` | Loại | Loại | **Giữ** |
| `environment=~".*"` | Giữ | Giữ | **Giữ** |
| `environment=~".+"` | Giữ | Giữ | Loại |

Đó là lý do câu truy vấn:

```promql
# Không đồng nghĩa "chỉ production": còn chọn series thiếu environment.
up{environment!="staging"}
```

khác với:

```promql
# Chỉ những series có môi trường production thật sự.
up{environment="production"}
```

Nếu muốn mọi môi trường có tên nhưng không phải staging:

```promql
up{environment!="staging",environment=~".+"}
```

Khi label là điều kiện quan trọng để đánh giá coverage/SLO, ưu tiên **whitelist dương** như `environment="production"` hoặc thêm điều kiện **không rỗng**. Không giả định `!=` hay `!~` sẽ tự loại series thiếu nhãn.

## 8. Selector không có metric name phải có điều kiện không khớp rỗng

PromQL cho phép selector không ghi tên metric:

```promql
{job="api",environment="production"}
```

Nó có thể chọn **nhiều metric names khác nhau** nếu tất cả nhãn khớp. Nhưng khi **bỏ metric name**, selector bắt buộc có **ít nhất một matcher không thể khớp chuỗi rỗng**.

```promql
# KHÔNG hợp lệ: .* khớp rỗng và không có tên metric.
{job=~".*"}
```

```promql
# HỢP LỆ: .+ không khớp rỗng.
{job=~".+"}
```

```promql
# HỢP LỆ: method="GET" là matcher không khớp rỗng.
{job=~".*",method="GET"}
```

```promql
# HỢP LỆ vì đã có metric name up.
up{environment=~".*"}
```

Nhưng một selector như `{job=~".+"}` có thể tìm qua rất nhiều metric families, gây tải query lớn và trộn nhiều loại mẫu không cùng ngữ nghĩa. Khi đã biết mục tiêu, hãy dùng **tên metric cụ thể**.

## 9. Khi cần OR giữa hai tổ hợp điều kiện

### 9.1. OR của các giá trị trong một nhãn

```promql
# (job = api OR job = worker) AND environment = production.
up{job=~"api|worker",environment="production"}
```

### 9.2. OR của hai tổ hợp phụ thuộc nhau

Giả sử chỉ muốn:

> **api ở production** HOẶC **worker ở staging**, nhưng không muốn api-staging và worker-production.

**Không đúng mục tiêu** vì chọn cả tổ hợp chéo:

```promql
up{job=~"api|worker",environment=~"production|staging"}
```

**Đúng:**

```promql
up{job="api",environment="production"}
or
up{job="worker",environment="staging"}
```

`or` là **toán tử tập hợp giữa hai instant vectors**. Nó lấy toàn bộ phần tử vector bên trái và thêm các phần tử bên phải chưa có labelset khớp. Với cùng metric `up` và hai bộ điều kiện khác nhau như trên, nó là cách biểu diễn chính xác hai cặp được phép.

| Nhu cầu | Cách diễn đạt |
|---|---|
| Job api hoặc worker, mọi môi trường | `up{job=~"api|worker"}` |
| Hai job nhưng chỉ production | `up{job=~"api|worker",environment="production"}` |
| Api production hoặc worker staging | `up{job="api",environment="production"} or up{job="worker",environment="staging"}` |
| Api production, trừ OPTIONS | `http_requests_total{job="api",environment="production",method!="OPTIONS"}` |
| HTTP 500, 502, 503 của api và worker | `http_requests_total{job=~"api|worker",status=~"500|502|503"}` |

### 9.3. `or` vector không phải `|` trong regex

| Cú pháp | Cấp xử lý | Ý nghĩa |
|---|---|---|
| `job=~"api|worker"` | Label matcher | Job thuộc tập hai giá trị |
| `up{job="api"} or up{job="worker"}` | Toán tử instant vector | Hợp hai tập series |
| `vectorA and vectorB` | Toán tử instant vector | Giữ phần tử trái có phần tử khớp bên phải |
| `vectorA unless vectorB` | Toán tử instant vector | Giữ phần tử trái không có phần tử khớp bên phải |

Hai biểu thức `up{job=~"api|worker"}` và `up{job="api"} or up{job="worker"}` thường cho cùng tập series trong trường hợp đơn giản; nhưng **không thể tự thay thế** khi một vế có aggregate, đổi metric name, sửa labelset hoặc `on(...)`/`ignoring(...)`.

## 10. Bộ lọc label khác phép so sánh sample value

```promql
# Chọn label status=500 hoặc 503.
http_requests_total{status=~"500|503"}
```

```promql
# So sánh giá trị Counter đang lưu lớn hơn 500.
http_requests_total > 500
```

`status` là một label string, còn `> 500` là phép so sánh **sample value**. Với Counter, mẫu `http_requests_total > 500` cũng không có nghĩa hệ thống có hơn 500 request/giây.

Ví dụ tính tổng request rate theo job:

```promql
sum by (job) (
  rate(
    http_requests_total{
      job=~"api|worker",
      environment="production"
    }[5m]
  )
)
```

Trình tự đánh giá:

1. `{...}` chọn các **series** thỏa nhãn.
2. `[5m]` tạo cửa sổ **samples năm phút** của từng series.
3. `rate()` tính tốc độ tăng trung bình/giây của Counter, có xử lý reset thông thường.
4. `sum by (job)` cộng rates của các instance/method/status thuộc mỗi job.

Nếu một target thiếu `environment`, series của nó bị loại ngay từ selector. Không có phép cộng hoặc rate nào giúp nó quay lại sau khi đã lọc.

## 11. Ví dụ PromQL thực tế

### 11.1. HTTP error ratio ở production cho hai job

```promql
sum by (job) (
  rate(
    http_requests_total{
      job=~"api|worker",
      environment="production",
      status=~"5[0-9]{2}"
    }[5m]
  )
)
/
sum by (job) (
  rate(
    http_requests_total{
      job=~"api|worker",
      environment="production"
    }[5m]
  )
)
```

Tử số là rate HTTP 5xx; mẫu số là rate **tất cả status** ở cùng tập job/environment. Hai vế cùng tổng hợp theo `job` nên PromQL ghép các phần tử tương ứng. Kết quả là **tỷ lệ 0–1**; nhân 100 nếu muốn hiển thị %.

Nếu mẫu số lỡ bao gồm staging còn tử số chỉ production, tỷ lệ lỗi sẽ bị thấp giả. Nếu không có traffic hoặc series vắng mặt, kết quả có thể rỗng hay không xác định; cần đánh giá riêng cho dashboard/alert.

### 11.2. Chọn nhiều route và method với Histogram

```promql
histogram_quantile(
  0.95,
  sum by (route, le) (
    rate(
      http_request_duration_seconds_bucket{
        environment="production",
        method=~"GET|POST",
        route=~"/checkout|/payments"
      }[5m]
    )
  )
)
```

Ví dụ này giả định exporter có **classic Histogram** tên `http_request_duration_seconds` cùng nhãn `route`, `method` và `environment`. Phải giữ `le` khi cộng classic histogram buckets để tính `histogram_quantile()`. p95 nhận được chỉ đại diện **các series thỏa cả ba điều kiện**, không bao gồm các route hoặc method khác.

### 11.3. Trạng thái scrape theo nhóm target

```promql
# Chọn hai job, chỉ target của môi trường production.
up{job=~"api|worker",environment="production"}
```

```promql
# Chỉ những target active nhưng scrape lần gần nhất thất bại.
up{job=~"api|worker",environment="production"} == 0
```

`up == 0` phát hiện target **đang được scrape nhưng lần lấy không thành công**. Nếu target bị loại từ service discovery hoặc target relabeling, nó có thể **không còn series `up` hiện hành**. Empty vector không phải là zero; phải kiểm tra Targets, Service Discovery và danh sách replicas kỳ vọng.

## 12. Chọn nhiều metric names với `__name__`

Prometheus biểu diễn tên metric qua nhãn nội bộ `__name__`:

```promql
{__name__="http_requests_total",job="api"}
```

Tương đương với:

```promql
http_requests_total{job="api"}
```

Chọn nhiều tên metric bằng regex:

```promql
{__name__=~"http_requests_total|rpc_requests_total",job="api"}
```

Selector này lấy series của cả hai metric names có `job="api"`, **không tự cộng chúng**. Không tùy tiện `sum()` các metrics không cùng ngữ nghĩa, đơn vị, hoặc có nguy cơ đếm trùng events.

Tránh những selectors rộng như `{__name__=~".*",job=~".+"}` trong dashboard tự refresh liên tục: chúng có thể đọc hàng chục loại metric và rất nhiều series. Nếu mục tiêu rõ ràng, chỉ định metric name và điều kiện nhãn cụ thể.

## 13. Grafana Multi-value variables: dùng `=~` chứ không dùng `=`

Trên dashboard, người dùng thường chọn nhiều `job`, `instance` hoặc `environment` trong dropdown. Khi bật **Multi-value** hoặc **Include All** trong biến Grafana, phần nội suy có thể tạo regex alternation của các giá trị đã chọn.

### 13.1. Tạo biến job

1. Trong Grafana dashboard, mở phần **Variables**, tạo biến loại **Query**, chọn Prometheus data source.
2. Chọn query type **Label values**, label `job`; có thể giới hạn metric `up` để lấy tên jobs có target.
3. Bật **Multi-value** nếu cần chọn nhiều job; tùy trường hợp bật **Include All**.
4. Trong panel, dùng toán tử **regex match**.

```promql
up{job=~"$job"}
```

Khi chọn `api` và `worker`, Grafana nội suy thành regex tương đương `api|worker`, có thể có thêm ngoặc nhóm và escaping theo định dạng biến. Điều này khác với:

```promql
# KHÔNG đúng cho variable Multi-value.
up{job="$job"}
```

Trong cách thứ hai, `=` yêu cầu **một giá trị label literal**; nếu `$job` chứa lựa chọn nhiều giá trị được ghép bằng regex, nó sẽ không khớp hai jobs như mong đợi.

**`$job` là cú pháp biến Grafana, không phải biến có sẵn trong Prometheus Expression Browser.** Khi thử trực tiếp trên Prometheus, thay bằng `job=~"api|worker"`.

### 13.2. Kết hợp nhiều biến độc lập

```promql
sum by (job) (
  rate(
    http_requests_total{
      job=~"$job",
      environment=~"$environment",
      method=~"$method"
    }[$__rate_interval]
  )
)
```

Nếu cả ba biến đều multi-value, mỗi matcher biểu diễn **một tập lựa chọn độc lập** và giữa các matcher vẫn là **AND**. Chọn api/worker + production/qa + GET/POST không có nghĩa ghép job api với một môi trường duy nhất; mọi tổ hợp đáp ứng điều kiện đều có thể được trả về.

`$__rate_interval` do Grafana tính cho panel `rate()` dựa trên scrape interval/step; khi viết **recording/alerting rules chạy trong Prometheus**, dùng cửa sổ cụ thể như `[5m]` chứ không đưa biến Grafana vào rule.

### 13.3. Tùy chọn All và regex escaping

- Với **Include All**, Grafana thường biểu diễn tất cả options thành regex của nhiều giá trị, hoặc sử dụng custom All value mà dashboard author cấu hình.
- Custom All value `.*` là một regex rất rộng và còn **khớp chuỗi rỗng**, có thể gồm series thiếu nhãn. Nếu bắt buộc label không rỗng, cân nhắc `.+` sau khi kiểm tra đặc điểm data source.
- Grafana thường tự escape special regex characters của các giá trị khi format Multi-value. Nếu dùng dạng raw/no-escape, dấu `.`, `+`, `(` hoặc `|` trong giá trị nhãn có thể biến thành toán tử regex ngoài dự định.
- Dropdown All có thể tạo query rộng/tốn CPU/TSDB khi panel refresh liên tục. Nên hạn chế biến theo metric, chọn giá trị mặc định hợp lý và không truy vấn mọi series khi không cần.
- Khi panel rỗng hoặc chọn sai, mở **Query Inspector** để xem **PromQL sau nội suy**, rồi chạy chính biểu thức ấy trên Prometheus.

Nếu một variable `instance` phụ thuộc `job`, yêu cầu tìm label values của instance theo tập jobs đã chọn cũng phải dùng matcher regex phù hợp khi multi-value. Không nhầm lỗi nội suy Grafana với việc exporter không sinh metrics.

## 14. Hiệu năng và cardinality khi dùng bộ lọc rộng

Một selector PromQL **không tạo hay xóa series trong TSDB**; nó chỉ chọn series đã ingest để đọc/tính toán. Nhưng selector quá rộng có thể buộc Prometheus và Grafana xử lý rất nhiều series, tăng độ trễ truy vấn, CPU và RAM.

| Cách viết | Rủi ro | Hướng cải thiện |
|---|---|---|
| `{job=~".+"}` không có metric name | Quét nhiều metric families không liên quan | Dùng `up{job=~".+"}` hoặc tên metric cần thiết |
| `job=~".*"` | Có thể gồm cả series thiếu nhãn job | Whitelist job hoặc `job=~".+"` |
| `instance=~".*api.*"` | Chọn hostname không mong muốn, quét tập instance lớn | Dùng `job="api"` hoặc nhãn service |
| `status!="200"` | Bao gồm status 201/204, 3xx, 4xx, 5xx và thiếu status | Dùng bộ trạng thái/nhóm mã rõ ràng |
| `route=~".*"` với raw URI | Lấy rất nhiều series nếu ứng dụng tạo nhãn động | Sửa instrumentation sang route templates |
| Regex độc lập trên job và env | Có thể chọn mọi tổ hợp chéo | Dùng hai selectors với `or` cho cặp cố định |
| Grafana All + refresh rất thường xuyên | Lặp lại query rộng trên nhiều panels | Giới hạn tập giá trị, cân nhắc recording rules |

**Điểm vận hành:** đổi `job=~".*"` thành `job=~"api|worker"` giảm tập series được **truy vấn**, không làm giảm cardinality của TSDB hay xóa dữ liệu lịch sử. Muốn giảm cardinality/churn phải sửa nguồn instrumentation, nhãn scrape/discovery hoặc metric relabeling một cách có kiểm soát.

## 15. Lỗi thường gặp và cách khoanh vùng

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| `job="api|worker"` rỗng | Dùng `=`, không phải regex | Đổi thành `job=~"api|worker"` |
| `job="api",job="worker"` rỗng | Hai điều kiện AND không thể cùng đúng | Dùng alternation hoặc `or` giữa selectors |
| `job=~"api"` bỏ sót api-v2 | Regex neo toàn giá trị | Dùng `api.*` nếu muốn hậu tố |
| `instance=~"api.example.org:8080"` lấy nhầm | Dấu `.` là wildcard | Dùng `=` hoặc escape dấu chấm |
| `environment!="staging"` lấy cả target thiếu label | Nhãn thiếu khớp như chuỗi rỗng | Dùng whitelist production hoặc thêm `environment=~".+"` |
| `{job=~".*"}` lỗi cú pháp | Không có metric name/matcher không-rỗng | Thêm tên metric hoặc `{job=~".+"}` |
| Regex PCRE bị báo lỗi | RE2 không hỗ trợ lookaround/backreferences | Viết regex RE2 tương thích |
| Query api-prod/worker-stg lấy thêm api-stg | Hai regex độc lập tạo tổ hợp chéo | Dùng `selectorA or selectorB` |
| Grafana Multi-value chọn nhiều job nhưng rỗng | Sử dụng `job="$job"` | Dùng `job=~"$job"` |
| Grafana All làm query chậm | Selector quá rộng | Giới hạn labels, metric name và kiểm tra Query Inspector |
| `up==0` không cảnh báo instance biến mất | Target đã mất discovery hoặc bị relabel drop | Đối chiếu Targets/SD với danh sách mong đợi |
| Selector đúng mà không có series | Scrape lỗi, metric bị lọc, stale hoặc sai tên | Kiểm tra `up`, API Targets, exporter exposition và query time |

**Empty vector không phải zero.** Một query trả không series có thể là do nhãn không khớp, target chưa scrape, series đã stale, không có metric name đúng hoặc thời điểm query chưa có samples. Không tự động bù `or vector(0)` cho mọi alert mà chưa hiểu tác động tới missing data và labelset.

## 16. Bài thực hành: từ một điều kiện đến nhiều nhóm

### Chuẩn bị

Có thể thực hành **bằng suy luận trên tám series giả lập** ở mục 2, hoặc chạy trên Prometheus Server có `up` và metrics HTTP thực. Nếu cluster không có jobs `api`/`worker`, hãy thay các tên bằng label values đang có; không cần tạo file cấu hình hay metric giả trên production chỉ để chạy bài này.

### Phần A — Dự đoán trên tám series mẫu

| Selector | Số series dự kiến | Giải thích |
|---|---:|---|
| `http_requests_total{job="api"}` | 3 | Hai production, một staging |
| `http_requests_total{job=~"api|worker"}` | 7 | Tất cả trừ frontend |
| `http_requests_total{job=~"api|worker",environment="production"}` | 4 | Hai api và hai worker production |
| `http_requests_total{status=~"5..",environment="production"}` | 2 | api 500 và worker 503 production |
| `http_requests_total{environment!="staging"}` | 6 | Năm production và một thiếu environment |
| `http_requests_total{environment=~".+"}` | 7 | Tất cả trừ worker legacy |
| `http_requests_total{job="api",job="worker"}` | 0 | Cùng nhãn không thể bằng cả hai |
| `http_requests_total{method=~"GET|POST",status=~"5.."}` | 3 | api 500 production/staging, worker 503 |

Hãy đối chiếu từng dòng với bảng series ở mục 2, không chỉ ghi nhớ số. Khi chạy trên dữ liệu thật, số series phụ thuộc inventory và thời điểm truy vấn.

### Phần B — Trên dữ liệu `up` của Prometheus

Trước tiên chạy:

```promql
up
```

Xem những giá trị `job`, `instance` đang có. Chọn hai job hiện hữu để thay `JOB_A` và `JOB_B`:

```promql
up{job=~"JOB_A|JOB_B"}
```

```promql
up{job="JOB_A"}
```

```promql
up{job!="JOB_A",job=~".+"}
```

So số series và tập nhãn trả về. Giải thích vì sao `up == 0` (giá trị lần scrape thất bại) **không phải** một điều kiện lựa chọn job.

### Phần C — Thử với HTTP API

```bash
curl --fail --silent --show-error --get \
  --data-urlencode 'query=up{job=~"api|worker"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

Nếu không có job tương ứng, response có thể `status=success` nhưng `data.result=[]`. Đây là kết quả truy vấn **hợp lệ nhưng không có series nào khớp**, khác với response lỗi parse khi sai cú pháp PromQL. Hãy thay tên job bằng giá trị thực.

### Phần D — OR theo hai bộ điều kiện

Yêu cầu:

```text
(job=api AND environment=production)
OR
(job=worker AND environment=staging)
```

Thử:

```promql
up{job="api",environment="production"}
or
up{job="worker",environment="staging"}
```

So với:

```promql
up{job=~"api|worker",environment=~"production|staging"}
```

Nếu hệ thống có đủ tổ hợp, query thứ hai có thể thêm api-staging và worker-production. Hãy dùng dữ liệu giả lập nếu cluster thật không có những tổ hợp này.

### Phần E — Grafana Multi-value

1. Tạo biến `job` bằng **Label values**, bật **Multi-value**.
2. Chọn hai job, dùng panel `up{job=~"$job"}`.
3. Xem query sau interpolation trong **Query Inspector**.
4. Thử `up{job="$job"}` và giải thích tại sao có thể rỗng.
5. Bật **Include All**, kiểm tra số series và tải query.
6. Nếu có biến `environment`, kết hợp `job=~"$job",environment=~"$environment"` và xác nhận đây là AND của hai tập lựa chọn.

### Câu hỏi tự kiểm tra

1. **`job="api|worker"` có chọn hai job không?** Không, `=` dùng giá trị literal.
2. **`job=~"api|worker"` có khớp api-canary không?** Không, regex neo toàn chuỗi.
3. **Hai matchers trong `{...}` được nối bằng gì?** AND.
4. **`status!~"5.."` có thể chọn series thiếu status không?** Có, vì nhãn thiếu được coi như chuỗi rỗng.
5. **`{job=~".*"}` có hợp lệ không?** Không, nếu không có metric name và matcher đó khớp rỗng.
6. **Hai regex cho job và env có biểu diễn chính xác api-prod hoặc worker-stg không?** Không nếu phải loại tổ hợp chéo; dùng hai selectors với `or`.
7. **Grafana Multi-value nên dùng `=` hay `=~`?** `=~` khi biến nội suy thành regex.
8. **Bộ lọc PromQL có tự giảm số series đang lưu trong TSDB không?** Không, nó chỉ chọn series để truy vấn.

## 17. Checklist trước khi dùng query trong dashboard hoặc rules

| Câu hỏi kiểm tra | Tiêu chí đạt |
|---|---|
| Đúng metric name? | Dùng tên exporter công bố, không nhầm với tên Java/Micrometer |
| Đúng label keys? | Kiểm tra `job`, `instance`, `environment`, `route`, `status` thực tế |
| Logic AND? | Mọi matcher trong `{...}` đều cần thỏa |
| Nhiều giá trị một nhãn? | `=~"a|b"`, không viết `="a|b"` |
| Điều kiện phụ thuộc từng cặp? | Hai selectors với `or` khi cần (A và B) hoặc (C và D) |
| Regex có chính xác? | RE2, full match, escaping của dấu chấm, wildcard, nhóm |
| Có nhãn bị thiếu? | `!=`/`!~` có thể khớp nhãn thiếu; thêm whitelist hoặc `.+` |
| Không có metric name? | Có matcher không khớp chuỗi rỗng |
| Dùng rate/histogram đúng? | Counter với `rate()`; classic histogram giữ nhãn `le` |
| Grafana variables? | Multi-value/All dùng `=~`, kiểm tra Query Inspector |
| Query có rộng quá? | Không quét toàn TSDB chỉ để vẽ một panel |
| Dữ liệu trống? | Phân biệt empty vector, sample 0 và target không còn scrape |
| Trước alert production? | Đã so với dữ liệu thật, coverage/denominator và missing data |

## 18. Tài liệu tham khảo

- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): vector selectors, bốn label matchers, regex anchoring, nhãn thiếu và tính hợp lệ của selector.
- [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `and`, `or`, `unless` và vector matching.
- [Prometheus — Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate()`, `histogram_quantile()` và các hàm trên range/instant vectors.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): danh tính series dựa trên tên metric và labelset.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): truy vấn `/api/v1/query` và hiểu kết quả success/empty.
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): Label values, Multi-value, Include All và việc dùng `=~`.
- [Grafana — Add variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/add-template-variables/): cú pháp, escaping, custom All value và kiểm tra biến.

**Điểm nhớ cuối bài:** Trong `{...}`, **nhiều matchers là AND**. Để chọn **một trong nhiều giá trị của cùng nhãn**, dùng `=~"api|worker"`. Để loại nhiều giá trị, dùng `!~"..."` nhưng phải xét cả nhãn rỗng. Khi cần **OR giữa hai tổ hợp điều kiện có quan hệ ghép cặp**, dùng **`selectorA or selectorB`**; hai regex độc lập có thể vô tình lấy thêm tổ hợp chéo. Cuối cùng, luôn xem nhãn thực và query **sau Grafana interpolation** trước khi đưa lên dashboard hoặc alert production.
