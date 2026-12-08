# Phân biệt thiếu chuỗi, không có lưu lượng và chỉ số bằng 0

Một dashboard Grafana hiển thị HTTP requests/giây của dịch vụ `checkout` bằng **0**. Người trực kết luận không có khách hàng truy cập. Trong lúc đó, bảng service health của `payment` lại **không có đường biểu đồ**; một người khác nói rằng payment cũng “không có lưu lượng”. Hai nhận định này **chưa có đủ bằng chứng**: một đường có mẫu hợp lệ bằng 0 khác với một **time series không được trả về**, và cả hai khác với trạng thái **nguồn truy vấn không hoạt động**.

Bài thuộc chương **Hiển thị metric** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Người học thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs, traces** từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích; sử dụng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố. Ở đây, mục tiêu quan trọng nhất là **không để cách vẽ một con số che mất ý nghĩa của dữ liệu đo**.

> **Quy tắc nền tảng:** **Chuỗi vắng mặt** có nghĩa truy vấn không trả một chuỗi phù hợp. **Không có lưu lượng** là một kết luận nghiệp vụ phải được chứng minh bằng một phép đo lưu lượng đủ tin cậy. **Giá trị bằng 0** là một mẫu số học đã được trả về; nó chỉ chứng minh đại lượng của chính metric bằng 0 trong phạm vi và thời điểm được đo.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **missing series**, **gap trong series**, **No data**, **null**, **numeric zero**, **NaN/+Inf**, **query error** và **không có traffic được xác nhận**.
2. Giải thích vì sao **không có metric** có thể do instrumentation, labels, target discovery, scrape, retention, time range hoặc query, chứ không tự là `0 requests/s`.
3. Dùng PromQL như `up`, `rate()`, `increase()`, `count_over_time()`, `absent()`, `absent_over_time()` để kiểm tra giả thuyết.
4. Hiểu sự khác nhau giữa **counter chưa tăng**, **counter chưa được tạo**, **counter bị reset** và **target mất scrape**.
5. Đọc đúng **Instant/Range query, lookback, staleness, query step và rate window** khi thấy đường biến mất.
6. Cấu hình **Time series, Stat, Table, Gauge, value mappings và Connect null values** mà không biến dữ liệu thiếu thành số 0 giả.
7. Phân biệt **metric source health** với trạng thái khỏe/mất traffic của ứng dụng.
8. Không coi HTTP error ratio `0/0` là **0% lỗi** khi không có request.
9. Dùng **Loki logs, Tempo traces và metrics ở ingress/gateway** làm bằng chứng hỗ trợ, nhưng hiểu rủi ro sampling/ingest delay.
10. Chẩn đoán theo thứ tự **Explore → Query inspector → raw result → transformation → panel options → Alerting**.
11. Xây dựng bảng **data quality** tách biệt với bảng chỉ số hiệu năng.
12. Kiểm thử dữ liệu biên, Save/reload, variables, RBAC và provisioning.

## 2. Sáu trạng thái phải tách biệt

| Trạng thái | Query/data frame phản ánh | Ý nghĩa đúng | Không được tự kết luận |
|---|---|---|---|
| **Chuỗi vắng mặt** (absent series) | Không có time series thỏa selector/biểu thức ở mốc đánh giá | Không có sample/series kết quả tương ứng | “RPS = 0” hoặc “dịch vụ khỏe” |
| **Khoảng trống trong chuỗi** (gap) | Một series có điểm trước/sau, ở giữa thiếu mẫu hay null | Dữ liệu bị gián đoạn/không có giá trị tại mốc đó | “Traffic thực sự bằng 0” |
| **Số 0 hợp lệ** | Field numeric trả `0` tại mốc | Đại lượng đo bằng 0 tại mốc/cửa sổ theo ngữ nghĩa query | “Mọi hoạt động của service đều bằng 0” |
| **Không có lưu lượng được xác nhận** | Counter/rate hoặc nguồn ingress đáng tin, có health và coverage đủ | Không có request trong phạm vi/cửa sổ đã định nghĩa | “Không có request ở mọi vùng, mọi thời gian” |
| **NaN hoặc vô cực** | Phép tính tạo `NaN`, `+Inf` hoặc `-Inf` | Phép toán có trường hợp bất định, ví dụ 0/0 | “0% lỗi”, “100% lỗi” |
| **Query error** | Backend timeout, permission/syntax/network failure | Chưa có kết quả truy vấn đáng tin | “Dịch vụ không có traffic” |

Một lớp khác là **panel không có data frames/No data**. Đây là **trạng thái kết quả ở tầng Grafana**, có thể do các nguyên nhân trong bảng; không tự chỉ ra nguyên nhân gốc.

### 2.1. Chú giải ví dụ

Trong bài dùng:

- `http_requests_total`: **counter giả định** tăng mỗi khi ứng dụng nhận một HTTP request.
- `service` và `environment`: labels giả định.
- `up`: metric scrape health do Prometheus sinh cho target.
- `requests_rps`: giá trị `rate(counter[5m])` theo request/giây.

Tên metric/labels cụ thể phải được kiểm chứng trong **Explore**. Không có một tên metric HTTP requests chuẩn duy nhất cho mọi ứng dụng.

### 2.2. Ma trận dữ liệu thực tế

Giả sử dashboard đang xem production trong 5 phút qua:

| Service | Metric RPS | `up` | Quan sát từ gateway | Cách diễn giải |
|---|---:|---:|---|---|
| checkout | `0` | `1` | 0 requests trong cửa sổ | Có thể xác nhận **không có traffic trong phạm vi đo** |
| payment | **Không có series** | `1` | 12 requests | **Metric thiếu hoặc selector sai**, không phải zero |
| inventory | **Không có series** | `0` | Không rõ | Target scrape failed; chưa kết luận traffic |
| catalog | **Không có series** | **Không có series** | 20 requests | Target/label/discovery hoặc metric pipeline có vấn đề |
| notification | `0` | `1` | Không có số liệu gateway | Có mẫu metric 0; cần kiểm tra độ phủ trước khi khẳng định no traffic toàn hệ thống |
| search | `NaN` (ratio) | `1` | 0 requests | Không có mẫu số cho ratio; cần thông điệp **Undefined** |

Dữ liệu bảng là **giả lập để học cách diễn giải**. `up=1` chỉ chứng minh **một lần scrape target thành công** trong phạm vi selector; nó không chứng minh application traffic instrumentation hoàn chỉnh, routing đúng hay backend healthy.

## 3. Vắng chuỗi không phải số 0

Một time series Prometheus được nhận diện bằng **tên metric + tập labels**. Ví dụ:

```text
http_requests_total{
  service="checkout",
  environment="production",
  instance="10.1.2.3:9100",
  method="GET",
  status="200"
}
```

Nếu bạn truy vấn:

```promql
http_requests_total{
  service="payment",
  environment="production",
  status="500"
}
```

và Prometheus **không trả series**, có nhiều nguyên nhân:

1. Instrumentation chỉ tạo counter cho tổ hợp labels **sau lần đầu sự kiện xuất hiện**; payment chưa có mẫu HTTP 500.
2. Ứng dụng dùng nhãn `code` chứ không phải `status`.
3. Status được ghi dưới dạng `"5xx"` hoặc `"500"` không khớp selector.
4. Metric name thực tế khác, hoặc có thêm suffix.
5. Environment/service value không khớp (`prod` so với `production`).
6. Prometheus chưa scrape thành công target liên quan.
7. Service không còn trong service discovery.
8. Series đã stale, nằm ngoài retention hoặc time picker.
9. Query có phép toán/Join/aggregation loại mất series.
10. Tenant/data source không phải nơi có dữ liệu cần tìm.

**Không có series** nghĩa là “không có kết quả phù hợp tại mốc/cửa sổ này”, không cung cấp giá trị 0 một cách tự động.

### 3.1. Counter chỉ xuất hiện sau request đầu tiên

Nhiều thư viện instrumentation tạo các series theo **label combinations đã thực sự quan sát**. Nếu chưa hề có HTTP 5xx, counter cho `status="500"` có thể chưa được khởi tạo. Ngược lại, app có thể chủ động **khởi tạo giá trị 0** cho những labels cố định.

Hai cách instrument khác nhau tạo hai kết quả khác nhau khi không có lỗi:

```text
Cách A: không khởi tạo trước
  status=500: không có series

Cách B: khởi tạo trước
  status=500: series tồn tại, counter=0
```

Cả hai **có thể** cùng tương ứng 0 errors theo logic ứng dụng, nhưng chỉ khi ta **biết rõ quy ước instrumentation và source đang khỏe**.

### 3.2. Không có chuỗi ở mốc này khác chưa từng tồn tại

Một series từng có dữ liệu có thể **biến mất** khi target bị xóa, labels thay đổi, exporter ngừng xuất metric hoặc quá trình scrape hỏng. Prometheus có cơ chế **staleness**: sau khi một series stale, truy vấn ở những mốc tiếp theo không tiếp tục trả giá trị cũ như thể đo được hiện tại.

Dữ liệu có thể vẫn còn ở **khoảng lịch sử** nhưng không có trong Instant query “bây giờ”. Vì vậy:

- Query Instant hiện tại trống **không chứng minh** service chưa từng có metric.
- Query lịch sử có đường cũ **không chứng minh** metrics hiện vẫn đang được thu thập.
- Nếu Grafana nối đường qua gap, hình ảnh liên tục **không chứng minh** có samples liên tục.

### 3.3. `sum by(service)` không tự tạo hàng zero

Ví dụ:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="production",
      service="payment"
    }[5m]
  )
)
```

Nếu bên trong `rate()` không có series, phép tổng hợp **không tự sinh một service=payment có giá trị 0**. Nó chỉ tính trên những vector elements thực được trả về.

Điều này quan trọng khi thiết kế **Stat “Traffic hiện tại”**: panel No data không được biến thành “0 req/s” thiếu căn cứ.

## 4. Không có lưu lượng phải được chứng minh ra sao?

“No traffic” là một kết luận về **lưu lượng giao dịch/requests**. Để kết luận hợp lệ, cần định nghĩa:

- Traffic là **HTTP requests đến ứng dụng**, **requests qua ingress**, **messages từ queue** hay **RPC calls**?
- Đơn vị là **requests/giây**, **số requests trong 5 phút** hay **bytes/giây**?
- Phạm vi service/environment/route/tenant/region/cluster là gì?
- Cửa sổ thời gian và độ phân giải là bao lâu?
- Counter có đo đủ mọi requests hay có sampling/filters?
- Target/agent/scrape đang khỏe không?
- Lưu lượng có thể **đi đường khác** chưa được instrument không?

Không thể chỉ nhìn một đường phẳng bằng 0 rồi nói “không có lưu lượng trên toàn hệ thống”.

### 4.1. Ví dụ counter vẫn hiện diện và không tăng

Giả sử counter đã được khởi tạo và Prometheus scrape đều:

| Time | `http_requests_total` |
|---|---:|
| 10:00 | 1.000 |
| 10:01 | 1.000 |
| 10:02 | 1.000 |
| 10:03 | 1.000 |
| 10:04 | 1.000 |
| 10:05 | 1.000 |

Nếu không reset và instrumentation đầy đủ, **không có counter increment trong khoảng** là bằng chứng hữu ích rằng không có requests **thuộc population của counter** trong giai đoạn đó.

PromQL:

```promql
rate(
  http_requests_total{
    service="checkout",
    environment="production"
  }[5m]
)
```

có thể trả **0 requests/s** nếu có đủ samples và counter không tăng. Nó là số 0 được tính từ những mẫu có thật, không phải giá trị tự điền do thiếu nguồn.

### 4.2. `increase()` giúp đọc count trong một khoảng

```promql
increase(
  http_requests_total{
    service="checkout",
    environment="production"
  }[10m]
)
```

Ý nghĩa là **mức tăng ước tính của counter trong khoảng 10 phút**, với xử lý counter resets và extrapolation theo semantics Prometheus. Kết quả có thể là số thập phân dù sự kiện thực là số nguyên, do extrapolation; không tự đòi hỏi nó luôn là số nguyên.

Chỉ dùng để kết luận không traffic trong khoảng nếu có **counter series tồn tại, số mẫu đủ, scrape health và phạm vi instrumentation đáng tin**. Nếu `increase()` không trả series, đó không phải một kết quả 0.

### 4.3. Một metric bằng 0 chưa chắc là traffic bằng 0

| Metric có giá trị 0 | Diễn giải đúng |
|---|---|
| `rate(http_requests_total[5m])=0` | Không ghi nhận increment trong cửa sổ theo metric đó |
| `current_inflight_requests=0` | Tại mốc đo không có request đang xử lý; **có thể vẫn có request đã hoàn thành** |
| `http_5xx_rate=0` | Không ghi nhận lỗi 5xx trong cửa sổ theo metric đó; **vẫn có thể có traffic thành công** |
| `queue_depth=0` | Queue đang không có items; không tự là không có workers/throughput |
| `cpu_usage=0` | Không thấy CPU usage theo phép đo; không chứng minh service không nhận request |
| `up=0` | Prometheus scrape target thất bại; **không phải RPS bằng 0** |
| `memory_available_bytes=0` | Không còn khả dụng theo metric; có thể là trạng thái xấu |
| `pod_restarts_total=0` | Counter khởi tạo 0/không có restart; không tự chứng minh traffic |

**Đơn vị và tên metric quyết định ý nghĩa của 0**, không phải hình dạng đường nằm sát trục X.

### 4.4. Cửa sổ quá ngắn hoặc traffic rất thưa

Một dịch vụ nhận một request mỗi 15 phút:

- Trong 5 phút không có sự kiện, `rate(counter[5m])` có thể là 0.
- Trong 15–30 phút có thể thấy một lần tăng counter.
- Nếu chỉ dùng một cửa sổ ngắn để tính “dịch vụ đang được sử dụng”, kết luận dễ bị sai.

Thiết kế thêm panel **requests trong 1h** hoặc **last event time** nếu nghiệp vụ cần phát hiện traffic thưa. Tuy nhiên không dùng “Last observed request time” suy từ counter nếu metric/labels không có cách ghi timestamp sự kiện chính xác.

### 4.5. Đối chiếu một nguồn độc lập

Khi nghi zero traffic:

- Kiểm tra **ingress/gateway/load balancer request counters** cùng service/route.
- Kiểm tra app HTTP metrics đã được instrument đầy đủ chưa.
- Kiểm tra upstream traffic routing và endpoints.
- Dùng Loki tìm log requests nếu log pipeline đáng tin.
- Dùng Tempo traces làm bằng chứng có request khi tìm được trace, nhưng **vắng trace không chứng minh không có request** vì sampling.
- Không gọi 0 RPS là healthy; với dịch vụ phải có traffic đều, **0 RPS có thể là dấu hiệu routing outage**.

## 5. Giá trị bằng 0 có thật là một mẫu dữ liệu

Một mẫu Prometheus:

```text
http_inflight_requests{service="checkout"} 0
```

là **một sample có giá trị số 0**. Nó khác với:

```text
# Không có sample/series nào cho http_inflight_requests{service="checkout"}
```

và khác với:

```text
# Backend query failed: timeout
```

### 5.1. Ba trường hợp có thể cùng trông như “không có thanh bar”

1. Có numeric zero nên Bar chart vẽ thanh có chiều cao 0.
2. Không có value/series nên không vẽ thanh.
3. Value bị ẩn bởi filter/override hoặc tooltip **Hide zeros**.

Muốn xác định, xem **Inspect → Data**, không chỉ dựa vào pixel của panel.

### 5.2. Không có lỗi có thể là 0 hợp lệ nhưng không tự suy từ absence

Tử số 5xx:

```promql
sum by (service) (
  rate(
    http_requests_total{
      service="checkout",
      status=~"5.."
    }[5m]
  )
)
```

Nếu kết quả là `0` với series hợp lệ, tức **không ghi nhận increment lỗi** theo counter/cửa sổ được đo. Nếu **không có series 5xx**, đó là trạng thái khác: có thể vì chưa phát sinh lỗi, nhưng cũng có thể metric/labels/scrape thiếu.

Để kết luận zero errors từ absence cần một **hợp đồng instrumentation** rõ, ví dụ mỗi service được khởi tạo series 5xx hoặc có một tổng requests hợp lệ và quy tắc counter completeness được xác nhận.

## 6. Prometheus `up`: scrape health không phải application health

Prometheus tạo `up` cho những targets được scrape:

- `up=1`: lần scrape target **thành công** theo ngữ nghĩa Prometheus.
- `up=0`: lần scrape target **thất bại**.
- **Không có `up` series**: selector không khớp target, target không được discovery, series stale/đã mất hoặc lý do khác.

Ví dụ:

```promql
up{job="checkout"}
```

Tên `job` phải khớp scrape configuration thực; không mặc định nó giống tên service.

### 6.1. Bảng quyết định

| HTTP RPS | `up` | Ý nghĩa có thể | Bước tiếp theo |
|---|---:|---|---|
| 0 | 1 | Counter ổn định khi scrape thành công | Xác minh no traffic theo population |
| 0 | 0 | RPS có thể cũ/khác target; scrape đang lỗi | Đối chiếu timestamp/data source |
| No series | 1 | Scrape thành công nhưng metric không có/selector sai | Xem raw metric/labels |
| No series | 0 | Không đo được metric; target không scrape được | Điều tra exporter/network |
| No series | No series | Discovery/label/data source/retention/routing | Kiểm tra targets, service inventory |
| RPS > 0 | 1 | Có counter increments | Xác minh labels/time range và traffic |
| RPS > 0 | No series | Có thể queries khác backend/labels hoặc historical sample | So scope/step/time |

Không dùng `up` làm metric “application khỏe”: endpoint `/metrics` có thể đáp ứng trong khi business API hỏng. Nếu prometheus scrape **sidecar exporter**, `up=1` càng chưa đủ để xác nhận ứng dụng thật đang nhận traffic.

### 6.2. Target không được discovery có thể không có `up=0`

Một target đã bị **xóa khỏi service discovery** không còn được scrape. Prometheus có thể đánh dấu `up` của target đó stale và loại khỏi kết quả hiện tại thay vì tiếp tục trả 0 mãi mãi.

Do đó panel “Số target up” cần thêm inventory/target count hoặc nguồn quản trị số target dự kiến. Nếu có 10 target dự kiến nhưng chỉ 8 trong query, “cả 8 đang up” không chứng minh 10/10 healthy.

## 7. PromQL khám bệnh: hỏi đúng câu

Dùng cùng **service, environment, data source và time range** cho các truy vấn. Các tên metric dưới đây là ví dụ, không mặc định có sẵn trong mọi hệ thống.

### 7.1. Có counter series ở hiện tại không?

```promql
http_requests_total{
  service="checkout",
  environment="production"
}
```

Dạng **Instant query** cho thấy những series có giá trị ở một thời điểm đánh giá. Nếu trống, không đi thẳng tới kết luận RPS=0.

### 7.2. Rate trong năm phút có mẫu trả về không?

```promql
sum by (service) (
  rate(
    http_requests_total{
      service="checkout",
      environment="production"
    }[5m]
  )
)
```

Phải có đủ **mẫu counter hợp lệ trong window** để tính rate. Một series mới được tạo, cửa sổ quá ngắn hoặc scrape cadence quá thưa có thể khiến `rate()` không trả kết quả dù raw counter có một sample.

### 7.3. Đếm số mẫu, **không** phải số requests

```promql
count_over_time(
  http_requests_total{
    service="checkout",
    environment="production"
  }[10m]
)
```

Kết quả là **số samples float/histogram được quan sát** trong 10 phút cho mỗi series, **không phải** số HTTP requests. Nếu count_over_time trả 20, nghĩa là có khoảng 20 mẫu thu thập; không được gọi là 20 requests.

Hữu ích để phân biệt window đủ sample với trường hợp raw series quá thưa. Tuy nhiên nếu range không có series, biểu thức có thể **không trả vector**, chứ không tự là 0.

### 7.4. Xác định vắng hoàn toàn trong một khoảng

```promql
absent_over_time(
  http_requests_total{
    service="checkout",
    environment="production"
  }[10m]
)
```

Với Prometheus, `absent_over_time(v)`:

- Trả **vector một phần tử có giá trị 1** nếu **không có phần tử nào** trong range vector đầu vào.
- Trả **vector rỗng** nếu có bất kỳ phần tử nào.

Vì vậy **1 nghĩa là vắng mặt** theo selector và khoảng, **không phải RPS=1**. Nếu có nhiều series cùng selector, hàm không chứng minh đầy đủ mọi instance; chỉ cần **một series** có dữ liệu là kết quả absent bị rỗng.

### 7.5. Vắng tại thời điểm đánh giá

```promql
absent(
  http_requests_total{
    service="checkout",
    environment="production"
  }
)
```

`absent()` kiểm tra vector ở **thời điểm đang đánh giá**: trả 1 khi không có elements, hoặc rỗng khi có data. Nó không khẳng định thiếu **liên tục trong 10 phút** như `absent_over_time()`.

### 7.6. So kiểm tra target và metric

```promql
up{job="checkout"}
```

```promql
count_over_time(up{job="checkout"}[10m])
```

`up` giúp xem tình trạng scrape; `count_over_time(up[10m])` đếm **số lần có sample up**, không phải số lần scrape thành công. Để đánh giá thành công cần đọc cả **giá trị 0/1** và lịch sử scrape, không dùng sample count một mình.

### 7.7. Bằng chứng về counter có tăng không

```promql
increase(
  http_requests_total{
    service="checkout",
    environment="production"
  }[30m]
)
```

Nếu có series đủ mẫu và kết quả bằng 0, có thể nói counter **không tăng theo phép tính trong 30 phút** cho những label combinations ấy. Vẫn phải đối chiếu scrape health, resets, completeness và traffic qua ingress trước khi nâng thành kết luận no traffic toàn ứng dụng.

## 8. Khi nào `rate()` trống dù metric raw có một điểm?

Giả sử scrape interval = 60 giây, query nhìn window `[30s]`:

```text
10:00:00 counter=100
10:01:00 counter=100
10:02:00 counter=101

Evaluate at 10:01:20 with range [30s]:
  Window starts 10:00:50
  Trong window chỉ có sample 10:01:00
  rate() không đủ hai mẫu → không có rate hợp lệ
```

**Không được tự điền 0 RPS**: điều được xác định là “không đủ samples để ước lượng rate theo cửa sổ này”.

### 8.1. Sử dụng `$__rate_interval` hợp lý

Với Prometheus data source trong Grafana, biến `$__rate_interval` được thiết kế để chọn cửa sổ rate phù hợp với scrape interval/step trong nhiều trường hợp:

```promql
sum by (service) (
  rate(
    http_requests_total{
      service=~"${service:regex}",
      environment="$environment"
    }[$__rate_interval]
  )
)
```

Yêu cầu:

- Variables `$service`/`$environment` có thật.
- Scrape interval trong Grafana/data source/panel được cấu hình phù hợp với thực tế.
- Sử dụng `=~` khi service variable có Multi-value/All theo regex.
- Không mặc định $__rate_interval chữa được **target down**, sai selector, metric chưa xuất hoặc retention thiếu.

### 8.2. Range dài hơn cho traffic thưa

Traffic một request/giờ cần một cửa sổ đủ dài để thấy số request trong khoảng. `rate()[5m]` có thể bằng 0 hầu hết thời gian dù hệ thống có khách mỗi giờ. Một dashboard có thể dùng:

- `requests/s [5m]` để quan sát tốc độ ngắn hạn.
- `increase(counter[1h])` để xem requests trong giờ.
- Inventory/route metrics để kiểm tra nơi request được chuyển.
- Một cảnh báo **low traffic** được thiết kế theo baseline và business hours, không chỉ ngưỡng 0 cố định.
## 9. Staleness, lookback và query step: đường biến mất khác đường về 0

Prometheus thường đánh giá truy vấn tại các timestamp **không trùng** đúng mọi timestamp scrape. Với một Instant vector selector, Prometheus dùng mẫu gần nhất trong **lookback period**, mặc định **5 phút** nhưng có thể được cấu hình khác. Một series sau khi bị đánh dấu **stale** không tiếp tục trả giá trị cuối như thể exporter còn hoạt động.

### 9.1. Ba timeline khác nhau

```text
A — Numeric zero có thật:
  10:00 [0] — 10:01 [0] — 10:02 [0] — 10:03 [0]

B — Giá trị cũ rồi chuỗi mất:
  10:00 [7] — 10:01 [7] — 10:02 [thiếu] — 10:03 [thiếu]

C — Metric chưa từng có cho labels này:
  10:00 [thiếu] — 10:01 [thiếu] — 10:02 [thiếu] ...
```

A là mẫu 0 đã được ghi. B là **gián đoạn/chuỗi stale**; C có thể là selector sai hoặc metric chưa được tạo. Không được biến B/C thành “0 RPS được đo”.

### 9.2. Range query đánh giá nhiều bước

Grafana thường truy vấn **Range** để vẽ Time series. Prometheus tính expression tại những mốc cách nhau bởi **step**. Gap có thể xuất hiện vì:

- Không có sample thích hợp tại mốc evaluation.
- `rate()` không đủ hai mẫu trong window.
- Metric/labels đổi sau deploy; series cũ stale.
- Time range/retention không chứa sample.
- Query filter, variable hoặc tenant sai.
- Transformations Join tạo null.
- Cấu hình resolution/step khiến sự kiện ngắn khó thấy.

Một series có nhiều điểm **không chứng minh counter đang tăng**: counter có thể được scrape thành công nhưng nằm yên.

### 9.3. Stat “Last (not null)” có thể giữ số liệu cũ

Nếu một Stat hiển thị **80 req/s** là mẫu cuối cùng lúc 09:10, nhưng hiện tại 09:40 và không còn mẫu, 80 chỉ là **giá trị lịch sử trong time range** — không phải RPS hiện tại. Tùy Grafana version, reducer Last/Last (not null)/query mode có chi tiết khác nhau. Cần kiểm tra raw timestamps, freshness, Instant/Range và kiểu Reduce.

### 9.4. Một pod cũ biến mất không có nghĩa cả service biến mất

Sau deploy, labels `pod`/`instance` đổi; pod cũ stale, pod mới xuất metric. Query cố định `pod="checkout-old"` sẽ trống. Query aggregate theo `service` có thể vẫn có dữ liệu.

Không bỏ labels `tenant`/`environment` chỉ để tạo đường liền; phải giữ đúng scope và cardinality.

## 10. Error ratio: mẫu số bằng 0 khác metric lỗi vắng mặt

\[
\mathrm{error\_ratio}=\frac{\mathrm{HTTP\ 5xx\ requests}}{\mathrm{all\ HTTP\ requests}}.
\]

Nếu không có requests, `0/0` **không xác định** chứ không phải 0%.

| Tổng requests/s | Errors/s | Ratio | Ý nghĩa |
|---:|---:|---|---|
| 100 | 2 | 2% | Hai số hợp lệ cùng quần thể |
| 80 | 0 | 0% | Zero của tử số được xác nhận |
| 0 | 0 | **Undefined / N/A** | Mẫu số bằng 0 |
| 0 | 1 | **Invalid** | Số đo không nhất quán |
| 100 | **Absent series** | **Unknown** nếu chưa xác minh | Không tự cho 0 errors |
| **Absent series** | 2 | **Unknown** | Thiếu denominator |
| 100 | 150 | 150% về toán học, **bất thường** | Khác phạm vi hoặc đếm trùng |

### 10.1. PromQL trực tiếp

Ví dụ có metric `http_requests_total` và label `status`:

```promql
100 *
sum by (service) (
  rate(
    http_requests_total{
      environment="production",
      status=~"5.."
    }[5m]
  )
)
/
sum by (service) (
  rate(
    http_requests_total{
      environment="production"
    }[5m]
  )
)
```

Cần hiểu:

- Prometheus vector matching theo labels. Tử số **không có series** cho một service có thể làm ratio của service đó **không xuất hiện**.
- Tử và mẫu đều có numeric zero ⇒ `0/0` có thể thành **NaN**.
- Tử dương, mẫu zero ⇒ có thể thành **+Inf**.
- Lỗi instrumentation, label mismatch hoặc Join có thể tạo tỷ lệ vượt 100%.
- Unit nên là **Percent (0–100)** vì công thức đã nhân 100.
- Metric/labels được minh họa; tên thực phải kiểm tra trên backend.

### 10.2. Chính sách SLO khi không có traffic

“Không đánh giá vì thiếu mẫu số” và “0% lỗi” là hai kết luận khác nhau. Nếu tổ chức có quy tắc SLO riêng khi zero traffic, phải ghi rõ:

- Quần thể requests nào làm denominator?
- Cửa sổ đo là bao lâu?
- Có evidence **no traffic** hay chỉ metric missing?
- Alerting/SLI dùng quy tắc gì cho No data và zero denominator?
- Có cảnh báo riêng khi traffic **bất thường thấp** không?

Không thể lấy value mapping “No value → 0% xanh” để thiết kế chính sách SLO.

### 10.3. Zero lỗi cũng có thể đồng thời zero traffic

`http_5xx_rps=0` có thể đúng khi mọi request thành công **hoặc** khi hoàn toàn không có requests. Cần hiển thị **total RPS bên cạnh error RPS** và data-source health thay vì đặt một con số “0 errors” độc lập rồi kết luận chất lượng dịch vụ tốt.

## 11. Vì sao `or vector(0)` dễ tạo dashboard khỏe giả?

Một mẹo PromQL:

```promql
sum(
  rate(http_requests_total{service="checkout"}[5m])
)
or vector(0)
```

Với những biểu thức instant-vector tương thích, toán tử tập hợp `or` có thể thêm mẫu 0 từ `vector(0)` khi vế trái không có series.

Nhưng:

- `vector(0)` tạo **một series không mang labels service/environment**.
- Vắng mặt do query lỗi nhãn/target down cũng có thể bị che nếu vế trái không trả series.
- Khi vế trái có labels còn vector(0) không, cả hai có thể cùng tồn tại nếu label sets không khớp; hình dạng kết quả gây bất ngờ.
- Nó không sinh **mỗi service một zero có định danh đúng**.
- Người trực không biết zero là **giá trị đo** hay **fallback suy diễn**.

**Không dùng `or vector(0)` để tự chữa mọi No data**, đặc biệt cho SLI, Alerting hay dashboard dùng khi sự cố.

### 11.1. Nếu cần tập dịch vụ đầy đủ

Giả sử tổ chức có metric inventory ***thật*** như `service_expected_info`, một series cho mỗi service đang được quản trị. Có thể tạo một tập khóa hiển thị:

```promql
sum by (service) (
  rate(http_requests_total{environment="production"}[5m])
)
or on (service)
(
  0 * max by (service) (
    service_expected_info{environment="production"}
  )
)
```

Đây là **minh họa mechanics của phép union**, không phải khẳng định zero traffic:

1. `service_expected_info` là **metric giả định**; nó không tồn tại mặc định.
2. Nhánh fallback tạo zero **dù nguồn metric RPS mất do scrape error**.
3. Cần trường/tín hiệu riêng để đánh dấu **metric observed** hay **filled zero**.
4. Matching labels/duplicate keys phải được test; inventory cần đúng tenant/scope.
5. Không dùng kết quả suy diễn trong alert rule mà không có hợp đồng dữ liệu.

Cho dashboard điều tra, một bảng có cột **RPS raw** (null nếu missing), **metric presence** và **target health** minh bạch hơn.

### 11.2. Điều kiện giới hạn khi zero-fill được phép

Chỉ cân nhắc nếu đồng thời:

- Có tập service nền đáng tin.
- Scrape/ingest hoạt động và metric coverage đã được chứng minh.
- “Không có series” theo thiết kế instrumentation **chính xác đồng nghĩa không có sự kiện** trong trường hợp ấy.
- Không lấp khi target down, query error hoặc retention gap.
- Dashboard ghi rõ **zero suy diễn** chứ không phải mẫu raw.
- Có bộ test cho trường hợp source hỏng.

## 12. Grafana Time series: gap, nối gap và zero khác nhau

Trong **Time series** có tùy chọn **Connect null values** theo tài liệu Grafana:

- **Never:** không nối qua gap.
- **Always:** nối hai phía gap thành đường liên tục.
- **Threshold:** nối những gap không quá ngưỡng.

Có thêm **Disconnect values** để ngắt dữ liệu khi khoảng cách vượt ngưỡng, tùy version.

### 12.1. Một input, ba kiểu trình bày

| Time | RPS |
|---|---:|
| 10:00 | 20 |
| 10:01 | 0 |
| 10:02 | **null** |
| 10:03 | **null** |
| 10:04 | 15 |

```text
Never:       20 —— 0       [gap]      15
Always:      20 —— 0 — — — — — — — — 15
Zero-fill:   20 —— 0 —— 0 —— 0 —— 15   (GIÁ TRỊ ĐÃ BỊ THAY)
```

Connect null **chỉ là cách vẽ**; nó không tạo các mẫu số học zero ở 10:02/10:03. Nếu transformation Fill null thành 0, đó là **thay đổi dữ liệu đưa vào calculations**, không đơn thuần cách nối nét.

### 12.2. Khi nào dùng ngắt đường?

Với observability dùng để trực sự cố:

- Ưu tiên **Never** hoặc **Threshold** có cơ sở về scrape interval.
- Không nối gap dài 20 phút chỉ để tạo nét đẹp.
- Có thể thêm panel **data freshness/scrape health** riêng.
- Kiểm tra raw timestamps, đặc biệt khi series thưa hoặc ingest trễ.
- Không dùng đường liền hay màu xanh làm chứng cứ metric còn đang đến.
### 12.3. Hide zeros trong tooltip không xóa data zero

Time series có **Hide zeros** khi Tooltip mode All. Nó điều khiển việc series có giá trị 0 có hiển thị trong danh sách tooltip không; **không xóa mẫu ở backend**.

Nếu hover không thấy một series:
1. Kiểm tra Tooltip mode / Hide zeros.
2. Kiểm tra overrides/legend/filter.
3. Kiểm tra Time series points.
4. Đọc **Inspect → Data** để xác minh mẫu raw.

### 12.4. Zero trùng baseline khó nhận biết

Một line ở y=0 có thể trùng trục X; khi scale y lớn, giá trị gần zero có thể trông như zero. Hãy:

- Xem tooltip/raw data và Table.
- Kiểm tra Unit/Decimals và logarithmic axis.
- Kiểm tra lựa chọn Min/Max.
- Không làm tròn số nhỏ 0,0004 req/s thành 0 rồi tuyên bố không có traffic trong cả khoảng.
- Nếu cần, vẽ points hoặc dùng panel chuyên low-volume traffic.
## 13. Stat, Gauge và Table: cách đọc số 0 và giá trị thiếu

### 13.1. Stat panel

Một **Stat** thường hiển thị số được rút gọn từ data frame bằng một calculation như Last, Last (not null), Mean, Min hoặc Max.

Giả sử mốc cuối có dữ liệu lúc 09:10 là 80 req/s, nhưng hiện tại đã 09:40 và không có samples mới. Nếu panel dùng **Last (not null)** trong một time range còn chứa 09:10, nó có thể tiếp tục hiển thị **80**. Số đó có thể đúng cho **mẫu lịch sử cuối**, nhưng **không phải bằng chứng RPS hiện tại=80**.

Hãy kiểm tra:

- Query dùng **Instant** hay **Range**?
- Reducer chọn Last, Last not null hay Mean?
- Sample cuối mới tới mức nào?
- Có transformation Reduce/Filter loại timestamp không?
- Label/service đúng không?
- No value mapping có che null hoặc No data không?

**Tên Stat nên rõ:** “RPS trung bình 1h” khác “RPS mới nhất”, và “RPS mới nhất có dữ liệu” khác “RPS hiện tại được xác nhận”.

### 13.2. Gauge panel

Gauge có thể vẽ giá trị zero hợp lệ ở đáy thang. Nhưng nếu field **null**, nếu panel tự hiển thị “0” từ No value mapping, người xem có thể tưởng đó là zero được đo.

Ví dụ:

| Raw value | Unit/meaning | Cách hiển thị nên ưu tiên |
|---|---|---|
| `0` | HTTP req/s hợp lệ | `0 req/s` |
| `null` | Không có value | `NO DATA / UNKNOWN` |
| `NaN` | 0/0 hoặc phép tính khác không hợp lệ | `UNDEFINED` |
| Không có series | Query trả vector rỗng | `NO SERIES` nếu có cách phân biệt |
| Query error | Backend lỗi | Tín hiệu lỗi truy vấn; không hiển thị là zero |

Tùy Grafana version/visualization, không phải mọi trạng thái có thể được phân biệt **chỉ bằng Value mapping của một field**. Với dashboard quan trọng, hãy có panel **data-quality** riêng hoặc query backend có nhãn trạng thái rõ.

### 13.3. Table: hiển thị trạng thái thay vì giấu null

Thiết kế bảng điều tra theo **danh sách service kỳ vọng**:

| service | observed_rps | up | metric_present | data_quality |
|---|---:|---:|---|---|
| checkout | 0 | 1 | true | MEASURED_ZERO |
| payment | null | 1 | false | METRIC_MISSING |
| inventory | null | 0 | false | SCRAPE_FAILURE |
| catalog | null | null | false | TARGET_UNKNOWN |
| notification | 25 | 1 | true | MEASURED_NONZERO |

Đây là **output mong muốn sau nhiều truy vấn/logic**, không phải Grafana tự tạo field `data_quality`. Cần đảm bảo các cột có nguồn định danh, window, tenant và query error được xử lý.

### 13.4. Value mapping và Special null

Grafana hỗ trợ value mappings cho một số panel, trong đó có loại **Special** như Null/NaN. Có thể chọn:

- Numeric zero ⇒ hiển thị **0** đúng unit, không có chữ “No data”.
- Null ⇒ **UNKNOWN** (màu trung tính/cảnh báo tùy quy ước).
- NaN ⇒ **UNDEFINED**.
- Query Error ⇒ xử lý theo error state/notice của source, không biến thành 0.

**Không cấu hình “No value = 0” mặc định cho mọi metric**. Thresholds và mapping chỉ điều khiển hiển thị; không thay việc xác minh raw data.

### 13.5. Đơn vị và decimals có thể biến giá trị nhỏ thành “0”

Một RPS thực `0.004`, nếu panel đặt Decimals=0 sẽ hiện **0 req/s**. Đây là **làm tròn để trình bày**, không phải raw value zero.

Khi traffic thưa, cân nhắc:
- Hiển thị 3–4 chữ số hoặc unit hợp lý.
- Dùng count over interval (ví dụ requests/1h) để dễ đọc.
- Giữ raw value trong tooltip/data table.
- Tránh log axis cho zero và số không dương nếu chưa có cách xử lý phù hợp.

## 14. Transformations và Join: dữ liệu có thể “biến mất” sau truy vấn

Một pipeline điển hình:

```mermaid
flowchart TD
    A["Query A: Prometheus RPS"] --> C["Data frames"]
    B["Query B: up / inventory"] --> C
    C --> D{"Join by field?"}
    D -->|"Inner"| E["Chỉ giữ keys có cả hai bên"]
    D -->|"Outer"| F["Giữ unmatched keys, field còn thiếu null"]
    E --> G["Filter / Reduce / Calculate / Overrides"]
    F --> G
    G --> H["Time series, Stat hoặc Table"]
    H --> I["Inspect → Data và Query inspector"]
```

### 14.1. Inner Join loại service thiếu một metric

A có checkout/payment RPS; B chỉ có `up` của checkout. **Inner Join theo service** có thể loại hẳn payment, dù A có RPS của payment.

Đây là hậu quả của **truy vấn/transformations**, không phải bằng chứng payment không có traffic.

### 14.2. Outer Join giữ hàng nhưng field null

**Outer Join** có thể giữ payment và tạo field `up=null` khi B không có key khớp. Null sau Join không phải mẫu Prometheus bằng zero.

Nếu muốn bảng coverage, dùng Outer hoặc danh sách inventory làm **tập nền**. Đừng Filter bỏ mọi row null ngay sau Outer rồi vẫn đặt tên “All services health”.

### 14.3. Join lệch timestamp gây gap

A có samples 10:00, 10:05; B có 10:00, 10:06. Join theo Time có thể:
- Inner chỉ giữ 10:00.
- Outer giữ 10:05/10:06 nhưng các field đối ứng null.

**Không dùng interpolation/Fill previous để bảo đảm hai đại lượng đo cùng thời điểm**. Cần sửa query step/window hoặc tính ratio ở backend khi phù hợp.

### 14.4. Labels một–nhiều gây nhân dữ liệu

RPS cấp **service** join với health rows cấp **pod** có thể lặp RPS qua nhiều pods. Sau đó Group by Sum có thể làm traffic tăng 2–3 lần giả tạo.

Trước Join:
1. Xác định đơn vị quan sát service/pod/time.
2. Chuẩn hóa keys (environment, cluster, service).
3. Kiểm tra số rows/keys ở mỗi bên.
4. Chọn aggregation thích hợp.
5. Sau Join, kiểm tra không có duplicate làm sai rate/ratio.

### 14.5. Filter/Overrides có thể ẩn zero

Một numeric zero có thể bị:
- Filter fields by name loại mất field.
- Filter data by values loại hàng `value=0`.
- Override ẩn series trong visualization/legend.
- Tooltip setting Hide zeros.
- Display rounding thành 0 từ giá trị nhỏ.
- Value mapping đổi text/cảnh báo không đúng.

**Inspect → Data** ở các bước và Query inspector giúp phân biệt **query không có series** với **panel không hiển thị series**.

## 15. Loki: không có logs không chứng minh zero requests

Loki lưu **log lines**, không phải mọi HTTP request đều phải có log.

```logql
{service_name="checkout"} |= "request completed"
```

Một kết quả log query trống có thể do:

- Ứng dụng không log requests thành công.
- Label `service_name`/tenant sai.
- Pipeline agent/ingest bị lỗi hoặc dữ liệu đến muộn.
- Sampling/filter level đã loại log.
- Retention hết.
- Nội dung log không chứa chuỗi tìm kiếm.
- Thật sự không có log event đó trong cửa sổ.

**Không có log ≠ không có traffic.**

### 15.1. LogQL metric query

```logql
sum by (service_name) (
  count_over_time(
    {service_name="checkout"} |= "request completed" [5m]
  )
)
```

Đại lượng là **số dòng log phù hợp trong năm phút**. Nó không tự bằng số requests nếu một request có thể sinh nhiều log lines hoặc log pipeline không ghi tất cả.

Khi không có log stream thỏa selector, LogQL metric query có thể không trả series theo semantics plugin/backend; không mặc định nó tạo một zero cho checkout.

### 15.2. Rate của logs khác HTTP request rate

```logql
sum by (service_name) (
  rate(
    {service_name="checkout"} [5m]
  )
)
```

Đơn vị là **log lines/giây**. Một dịch vụ vẫn có thể phục vụ 100 RPS nhưng log rate rất thấp nếu chỉ ghi log lỗi. Dù một nguồn log query trả zero, kết luận đúng chỉ nằm trong **population log lines**, không tự là HTTP traffic zero.

### 15.3. Log event có thể là bằng chứng dương

Một log request có timestamp, service, route và request ID hợp lệ có thể là bằng chứng **có một request được ghi log**. Không tìm thấy log là bằng chứng yếu hơn và cần kiểm tra pipeline health, retention, selector và timestamps.

## 16. Tempo: không tìm thấy trace không chứng minh không có traffic

Tempo lưu traces/spans; tập traces thường bị ảnh hưởng bởi:

- **Sampling**: chỉ giữ một phần requests.
- Trace pipeline/exporter bị lỗi hoặc ingest trễ.
- Tracing không bật cho mọi route.
- Resource service.name/tenant khác metric labels.
- Retention hoặc time picker không bao phủ.
- TraceQL query/correlation filter không đúng.

Một trace cụ thể có thể chứng minh **một giao dịch đã được ghi nhận**. Không tìm thấy traces không có nghĩa ứng dụng không nhận request. **Số spans cũng không phải số requests**, vì một trace có nhiều spans.

### 16.1. So ba tín hiệu

| Prometheus HTTP RPS | Loki logs | Tempo traces | Điều tra ưu tiên |
|---|---|---|---|
| Missing | Có request logs | Có trace | App metric/selector có thể thiếu |
| 0 | Có request logs | Có trace | Scope/time window/counter coverage khác |
| Missing | Không có logs | Không có traces | Chưa đủ bằng chứng; kiểm tra cả pipelines/ingress |
| 0 | Không logs | Không traces | Chỉ xác nhận zero theo counter **đã kiểm chứng** |
| >0 | Có logs | Có traces | Có tín hiệu đa nguồn; vẫn kiểm tra labels/time/tenant |

Đây là **ma trận hướng điều tra**, không phải thuật toán xác định health tự động.

### 16.2. Liên kết đúng đối tượng và thời gian

Một workflow hữu ích:

1. Nhấp vào service/time có RPS missing hoặc zero.
2. Mở Explore Prometheus để kiểm tra raw counters, up và timestamps.
3. Mở Explore Loki cùng service/environment/time window.
4. Nếu log có `trace_id`, mở Tempo trace được phép.
5. Ghi riêng **điều đã quan sát** và **giả thuyết nguyên nhân**.
6. Không coi thiếu log/trace là chứng minh kết luận zero.

## 17. Alerting: No Data và Error khác metric value 0

Grafana Alerting với **Grafana-managed alert rules** có các trường hợp **No Data** và **Error** riêng:

- **No Data**: query đánh giá thành công nhưng không có data points/giá trị thích hợp, theo evaluator.
- **Error**: không đánh giá được query thành công, ví dụ timeout hoặc lỗi data source.
- **Normal**: alert condition không vi phạm theo logic hiện hành.
- **Alerting/Firing**: điều kiện cảnh báo vi phạm sau quy tắc thời gian.
- **Pending**: điều kiện tồn tại nhưng chưa đáp ứng pending period.

Một panel Stat hiển thị số 0 không chứng minh alert rule ở trạng thái Normal, và một panel No data cũng không chứng minh alert đã phát notification.

### 17.1. Không mặc định No Data = OK

Trong Grafana-managed alert rules, cách xử lý No Data/Error có thể được cấu hình theo các chính sách như **No Data, Alerting, Normal, Keep last state** tùy phiên bản.

Ví dụ:
- Một service **bắt buộc có telemetry**: thiếu dữ liệu kéo dài có thể cần báo sự cố đo đạc.
- Một batch service chỉ chạy ban đêm: missing metric ngoài lịch có thể là expected.
- Một KPI error ratio không có denominator: cần trạng thái không xác định, không đơn thuần tô xanh.

**Không thiết kế cảnh báo bằng cách lấp null thành zero trong panel.** Alert evaluator và panel transformations có đường xử lý khác nhau.

### 17.2. Tách tín hiệu traffic và telemetry health

Có thể cần **hai alert rules khác nhau**:

1. **LowTraffic**: traffic thấp hơn baseline trong phạm vi giờ/route kỳ vọng, **chỉ khi telemetry healthy**.
2. **TelemetryMissing**: metric đáng lẽ có mà đang absent hoặc target scrape failing, theo inventory/cửa sổ thích hợp.

Cần cẩn thận với churn, autoscaling, maintenance và multi-cluster routing để tránh cảnh báo giả. Quy tắc No Data/Error của mỗi rule phải được review riêng.

### 17.3. Alert rule query không nhất thiết dùng transformations của dashboard

Panel có thể hiển thị field tính được, nhưng Grafana Alerting có query/expression evaluation riêng. Nếu dùng cùng chỉ số cho SLO/alerting, ưu tiên công thức backend/recording rule có kiểm chứng và thống nhất giữa panel và alert.
## 18. Quy trình chẩn đoán “0 hay không có dữ liệu?”

Khi dashboard hiển thị trống hoặc số 0 không mong đợi, điều tra theo **đúng lớp phát sinh**.

```mermaid
flowchart TD
    A["Panel: 0 / gap / No data"] --> B{"Query backend chạy thành công?"}
    B -->|Không| C["Query Error: datasource, quyền, timeout"]
    B -->|Có| D{"Có raw time series hợp selector?"}
    D -->|Không| E["Absent: metric name, labels, target, retention"]
    D -->|Có| F{"Có sample numeric tại time/window?"}
    F -->|Không| G["Gap, stale, rate window, query step"]
    F -->|Có| H{"Numeric value là 0?"}
    H -->|Có| I["Measured zero: xác minh đơn vị, coverage, source health"]
    H -->|Không| J["Giá trị khác 0 / NaN / Inf"]
    I --> K["Kiểm tra Join, reductions, mappings, tooltip"]
    E --> K
    G --> K
    J --> K
    K --> L["Đối chiếu ingress, Loki, Tempo, service inventory"]
    L --> M["Kết luận có bằng chứng: traffic / telemetry / unknown"]
```

### Bước 1 — Ghi đúng symptom và câu hỏi nghiệp vụ

Đừng bắt đầu bằng “Grafana lỗi”, hãy ghi:

```text
Dashboard: Service Traffic
Panel: HTTP Requests/s by Service
Service: payment
Environment: production
Time range: 10:00–10:30 UTC (absolute)
Query mode: Range
Symptom: payment không có series trong legend
Question: không có requests hay không có telemetry?
```

Nếu dashboard ghi “requests/s” nhưng query thực trả “log lines/5m”, phải sửa định nghĩa trước khi điều tra zero.

### Bước 2 — Kiểm tra query và source trong Explore

- Mở Explore, chọn **đúng Prometheus data source/tenant**.
- Chạy selector raw metric.
- Kiểm tra labels `service`, `job`, `instance`, `environment`.
- Chạy `up` tương ứng; ghi 1/0/absent.
- Chạy `count_over_time(metric[10m])` để xem số samples.
- Chạy `rate(metric[5m])` và `increase(metric[30m])` nếu là counter.
- Thử một time range dài hơn có chủ đích.
- Dùng `absent_over_time` nếu cần chứng minh absence trong một khoảng.

Không chạy queries quá rộng không giới hạn labels trên production khi có cardinality cao.

### Bước 3 — Kiểm tra Query inspector

Trong panel **Inspect → Query** hoặc Query inspector, xác minh:

- Query đã nội suy variables thành tên service/env nào?
- Ref ID, datasource UID/tenant có đúng không?
- Instant hay Range?
- Evaluation time, start/end, step và min interval?
- Có lỗi cú pháp, timeout hoặc permission error không?
- Có series được trả từ backend nhưng biến mất sau transformation không?

**Query success nhưng vector rỗng** khác với **query không chạy được**.

### Bước 4 — Kiểm tra Data và transformations

Mở **Inspect → Data** hoặc transformation debugger:

1. Query A có field 0 thật hay frame rỗng?
2. Sau Join có null hoặc hàng bị loại không?
3. Có Filter by values loại zero không?
4. Có Reduce Last not null lấy giá trị cũ không?
5. Có Replace null with 0 không?
6. Value mappings có đổi Null/NaN thành 0 không?
7. Field override hoặc tooltip Hide zeros có ẩn kết quả không?
8. Đường gap có bị Connect null values nối liền không?

### Bước 5 — Kiểm tra quan sát độc lập

Từ **ingress/gateway counters**, biết có requests đi tới service không? Có log events ở Loki không? Có sample trace Tempo không? Ngược lại, nếu cả logs/traces đều vắng, các pipelines có khỏe/đủ retention không?

Đặc biệt với Tempo, không thấy trace **không đủ** để chứng minh không có traffic.

### Bước 6 — Kết luận ở mức có thể chứng minh

Chọn một trong những kết luận rõ:

- **MeasuredZero:** metric hợp lệ trả 0 trong cửa sổ xác định, nguồn đã được kiểm tra.
- **NoTrafficConfirmed:** có bằng chứng coverage đầy đủ và không ghi nhận requests trong phạm vi đã định nghĩa.
- **MetricAbsent:** không có series/samples, nguyên nhân cần điều tra.
- **ScrapeFailure:** target scrape thất bại.
- **QueryError:** chưa đánh giá được truy vấn.
- **Undefined:** phép toán ratio/percentile không xác định.
- **Unknown:** thiếu chứng cứ để phân loại.

Không dùng “Healthy” như tên mặc định cho mọi trường hợp RPS=0.

## 19. Bảng khắc phục lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Bước cần làm |
|---|---|---|
| Đường RPS biến mất sau deploy | Pod/instance labels thay đổi hoặc target stale | So labels trước/sau, aggregate đúng service |
| `up=1` nhưng HTTP metric absent | Instrumentation/selector không có, thiếu counter combinations | Tìm tên metric thực, label values |
| `up=0` và RPS trống | Scrape target thất bại | Kiểm tra targets/network/exporter |
| Không có `up` | Discovery không còn target hoặc selector sai | So service inventory và job labels |
| Raw counter có một sample, rate trống | Window không đủ mẫu | So scrape cadence và $__rate_interval |
| Có raw counter ổn định và rate=0 | Không có increment được đo | Xác nhận phạm vi/coverage; có thể no traffic |
| Có RPS=0 nhưng ingress ghi requests | Scope khác hoặc app instrumentation thiếu | So route, env, service, tenant và mốc |
| LogQL không có logs | Filter/retention/sampling/pipeline | Kiểm tra Loki labels và agent |
| Tempo không thấy trace | Sampling/retention/TraceQL/ingest | Không kết luận no traffic |
| Panel zero nhưng Inspect Data=0.004 | Decimal rounding | Tăng decimals/dùng count trong range |
| Panel nối đường qua 15 phút trống | Connect null values Always | Dùng Never/Threshold phù hợp |
| Stat vẫn hiển thị 80 dù scrape đã mất | Last not null lấy số cũ | Kiểm tra freshness và reducer |
| Table mất service payment | Inner Join loại key không khớp | Outer/nhìn raw A/B và inventory |
| Table có field null nhưng hiện 0 | Fill null/value mapping | Tắt fill không có cơ sở |
| Ratio 0% khi requests=0 | 0/0 bị đổi thành zero | Ghi N/A/Undefined |
| Query trả error nhưng dashboard xanh | Error đã bị che hoặc trạng thái cũ | Kiểm tra source/error state |
| Tooltip không liệt kê service có zero | Hide zeros đang bật | Tắt/kiểm tra raw data |
| Count_over_time=20 bị gọi “20 requests” | Nhầm sample count với traffic count | Đổi tên và giải thích đơn vị |
| Threshold Percentage mode làm lệch màu | Ngưỡng phần trăm của Min/Max, không phải RPS% | Chọn đúng threshold semantics |
| Sau provisioning panel hiển thị khác | Query/transform/override bị source-of-truth ghi đè | Review JSON/GitOps/readback |

## 20. Thiết kế dashboard ưu tiên khả năng quan sát, không giấu mất dữ liệu

Một dashboard production nên tách ít nhất **hai nhóm panel**:

### 20.1. Nhóm Traffic/SLI

- HTTP RPS theo service.
- Requests trong 1h hoặc traffic volume tương ứng.
- HTTP 5xx/s.
- Error ratio khi denominator hợp lệ.
- Latency p95/p99 nếu có histogram/distribution phù hợp.

### 20.2. Nhóm Telemetry/coverage

- Target scrape status / `up` theo source.
- Danh sách services **dự kiến** và **đang có series**.
- Query/sample freshness với phương pháp được kiểm chứng.
- Missing-series indicator trong khoảng thích hợp.
- Grafana data source errors nếu có.
- Loki/Tempo pipeline health và retention khi hệ thống có nguồn.

**Khi một panel traffic trống, panel coverage giúp trả lời “đang không có traffic hay không đo được traffic?”.**

### 20.3. Quy tắc màu và trạng thái hiển thị

| Trạng thái | Hiển thị đề xuất | Lý do |
|---|---|---|
| Numeric zero hợp lệ | `0 req/s` với màu theo business policy | Zero là một số |
| Không có traffic được xác nhận | `NO TRAFFIC` | Câu kết luận có nguồn kiểm chứng |
| Metric absent | `METRIC MISSING` | Đang không đủ số đo |
| Scrape failed | `SCRAPE FAILED` | Có lỗi thu thập |
| Query error | `QUERY ERROR` | Không có query result đáng tin |
| Ratio 0/0 | `N/A (no denominator)` | Không định nghĩa được phần trăm |
| NaN/Inf khác | `INVALID / UNDEFINED` | Xem phép tính và nguồn |

Màu xanh/đỏ phải theo **mục tiêu vận hành**, không chỉ theo số lớn hay bé. Zero traffic của hệ thống batch ban đêm có thể bình thường; zero traffic của API luôn được gọi có thể là sự cố định tuyến.

### 20.4. Data links phục vụ điều tra

Thêm data link từ service trong Time series/Table tới:

- Explore Prometheus raw counter và `up` cùng time range.
- Explore Loki logs cùng environment/service.
- Tempo trace view khi có trace ID hợp lệ.
- Dashboard service detail/target health/runbook.

Chú ý URL parameter mapping và variable names giữa dashboards. Một link không được phép lộ token, secret hoặc dữ liệu tenant khác.

## 21. Tình huống thực hành: checkout zero và payment absent

### 21.1. Bối cảnh giả lập

Trong production, dashboard 10:00–10:30 hiển thị:

```text
checkout: rps=0.00
payment : No data
inventory: error_ratio=0.00%
```

Một nhân viên cho rằng cả ba đều khỏe vì “không có request lỗi”. Nhóm on-call kiểm tra dữ liệu:

| Service | Raw counter | Target health | Ingress | Kết luận |
|---|---|---|---|---|
| checkout | Counter không tăng; samples đều | `up=1` | 0 requests | **Zero traffic được xác nhận theo phạm vi kiểm tra** |
| payment | Không có series request metric | `up=1` | Có 30 requests | **Metric missing**, không phải no traffic |
| inventory | 0/0 của errors/total đã bị mapping 0 | `up=1` | 0 requests | Ratio **undefined**, không phải 0% lỗi |

### 21.2. Quy trình xử lý

**Checkout:**

1. Kiểm tra raw counter có samples đủ.
2. `rate()=0` cùng cửa sổ với ingress request count=0.
3. Dịch vụ kỳ vọng nhận traffic hay đây là giờ ít người dùng?
4. Nếu kỳ vọng traffic liên tục, điều tra routing/ingress; zero không đồng nghĩa healthy.

**Payment:**

1. `up=1` chứng minh scrape endpoint trả thành công, không bảo đảm metric HTTP đầy đủ.
2. Xem metric names, label `service` và phiên bản instrumentation.
3. Gateway có requests, nên kết luận “no traffic” là sai.
4. Hiển thị `METRIC MISSING` và tạo tác vụ sửa telemetry, không zero-fill.

**Inventory:**

1. Tìm numerator, denominator và giá trị raw.
2. `0/0` phải là N/A; giải thích không có population để tính error ratio.
3. Xóa logic mapping NaN/No value thành 0%.
4. Review alert rule nếu SLO cũng chịu ảnh hưởng.

### 21.3. Tiêu chí hoàn thành case study

Người học phải đưa ra **ba kết luận khác nhau** cho ba services và chỉ ra **query/data source/metric** nào hỗ trợ từng kết luận. Không được chỉ nhìn màu panel hoặc dựa vào thiếu Loki/Tempo events.

## 22. Bài thực hành: phân biệt ba trạng thái trên Grafana

### Điều kiện lab

Cần một Grafana có quyền chỉnh sửa **dashboard thử nghiệm** và một Prometheus compatible source chứa counter/scrape data, hoặc một data source thử nghiệm cho các trường hợp giả lập. Không tự thay production instrumentation hay cắt scrape để tạo lỗi. Nếu không có source phù hợp, ghi **NOT TESTED** cho bước đó.

### Phần A — Ba bộ dữ liệu

Chuẩn bị các trạng thái:

**A — numeric zero hợp lệ:**

```text
Time | service | rps
10:00 | checkout | 0
10:05 | checkout | 0
10:10 | checkout | 0
```

**B — gap trong series:**

```text
Time | service | rps
10:00 | payment | 20
10:05 | payment | null
10:10 | payment | 15
```

**C — vắng series:** Query C không trả hàng nào cho `inventory` trong cùng range.

Thêm **D — query error** bằng một nguồn test có thể giả lập lỗi **nếu được phép**. Không cố ý gây lỗi production; nếu không thể, dùng dữ liệu lý thuyết và đánh NOT TESTED.

### Phần B — Time series

1. Tạo panel Time series cho A/B.
2. Mở Inspect → Data, xác nhận A có numeric 0, B có null.
3. Chọn Connect null values **Never**, quan sát gap.
4. Chọn **Always**, quan sát đường được nối nhưng data frame không sinh giá trị zero.
5. Chọn **Threshold** nếu phiên bản hỗ trợ, thử ngưỡng nhỏ/lớn.
6. Khôi phục cấu hình theo nhu cầu on-call.
7. Bật/tắt Tooltip Hide zeros; xác nhận sample A vẫn tồn tại.
8. So với Query C không có series, không tự vẽ hàng zero.

### Phần C — Prometheus raw và rate

1. Chạy raw counter trong Explore cho một service test.
2. Chạy `rate(counter[5m])` và quan sát sample count.
3. Chạy `count_over_time(counter[10m])`, xác nhận đó là số samples.
4. Chạy `increase(counter[30m])`, ghi rõ đó là mức tăng counter ước tính.
5. Chạy `up` đúng target.
6. Chạy `absent_over_time(counter[10m])` với một selector được biết không có series.
7. Kiểm tra 1 nghĩa **absent**, không phải request/s.
8. Nếu không đủ hai raw samples cho rate, ghi “không đủ mẫu” thay vì 0.

### Phần D — Stat và Table

1. Tạo Stat cho service A với reducer đang dùng.
2. Thử đổi time range để mẫu cuối trở nên cũ, kiểm tra Last/Last not null.
3. Tạo Table có service, RPS, up và trạng thái dữ liệu khi môi trường cho phép.
4. Thử Inner vs Outer Join trên dữ liệu lab.
5. Xác nhận null không bị đổi thành 0.
6. Thử value mapping Special Null/NaN sang UNKNOWN/UNDEFINED.
7. Kiểm tra unit Requests/s và Decimals.
8. Nếu có raw value 0.004, xác minh việc làm tròn hiển thị 0 không thay raw value.

### Phần E — Error ratio

1. Chuẩn bị requests/errors: (100,2), (80,0), (0,0), (0,missing).
2. Kỳ vọng 2%, 0%, undefined, unknown.
3. So kết quả PromQL backend và field calculation khi data shape phù hợp.
4. Không dùng 0/0 thành 0%.
5. Nếu có zero-fill, tạm tắt và chứng minh dữ liệu bị che.
6. Ghi policy SLI/SLO cho no traffic và no telemetry.

### Phần F — Loki/Tempo correlation

1. Nếu có Loki, tìm logs request/error cùng service/time range.
2. Đếm log lines và ghi **đơn vị log lines**, không gọi requests.
3. Nếu có Tempo, tìm trace hợp lệ hoặc mở trace ID từ log.
4. Nếu không có trace, kiểm tra sampling/retention trước khi suy kết luận.
5. So ingress counter nếu có quyền.
6. Viết một câu kết luận có bằng chứng cho mỗi service.

### Phần G — Alerting, Save và readback

1. Kiểm tra chính sách No Data/Error của rule lab nếu có quyền, không tạo notification production.
2. Save dashboard, reload.
3. Đổi service/environment variables và time range.
4. Kiểm tra Graph, Stat, Table vẫn phân biệt zero/missing.
5. Nếu có provisioning, kiểm tra source-of-truth và deployed panel.
6. Kiểm tra bằng Viewer account với quyền data source đúng.
7. Ghi rõ những bước không có quyền/nguồn là NOT TESTED.

### Phiếu nghiệm thu

| Mã | Tiêu chí đạt |
|---|---|
| AC-01 | Định nghĩa được absent series, gap, numeric zero và no traffic |
| AC-02 | Phân biệt No data với Query error |
| AC-03 | Biết `up=0` không phải RPS=0 |
| AC-04 | Biết `up=1` không chứng minh app metrics đầy đủ |
| AC-05 | Chạy đúng `rate`, `increase`, `count_over_time` |
| AC-06 | Không gọi count_over_time là số requests |
| AC-07 | Đọc đúng `absent` và `absent_over_time` |
| AC-08 | Nhận ra window không đủ samples làm `rate()` trống |
| AC-09 | Phân biệt gap với line được nối bởi Connect null values |
| AC-10 | Không điền zero mặc định cho null/No data |
| AC-11 | Không dùng `or vector(0)` che missing service |
| AC-12 | Không gọi 0/0 là 0% lỗi |
| AC-13 | Không để Last not null che dữ liệu stale |
| AC-14 | Phân biệt HTTP traffic với log lines và sampled traces |
| AC-15 | Không để Inner Join loại mất service mà không ghi rõ |
| AC-16 | Kiểm tra Query inspector/Inspect Data/raw source và unit |
| AC-17 | Phân biệt low traffic với missing telemetry trong Alerting |
| AC-18 | Dashboard Save/reload, variables, RBAC, provisioning được kiểm tra |

## 23. Checklist trước khi bàn giao panel metric

- [ ] Biết metric là counter, gauge, histogram hay giá trị được tính.
- [ ] Tên metric/labels/service/environment/tenant được kiểm chứng.
- [ ] Xác định đúng population và đơn vị của traffic.
- [ ] Biết chuỗi vắng mặt khác zero trả về.
- [ ] Biết gap trong chuỗi khác toàn bộ series absent.
- [ ] Time range, step, rate window phù hợp với scrape cadence.
- [ ] Khi `rate()` trống, đã kiểm tra số samples và staleness.
- [ ] Khi `up=1`, không suy ngay app healthy hoặc telemetry đầy đủ.
- [ ] Khi `up=0` hoặc absent, không tự coi traffic=0.
- [ ] Khi thấy zero, đã kiểm tra unit, decimals và nguồn counter/gauge.
- [ ] Không lấp null/NaN/Inf bằng zero thiếu policy.
- [ ] No traffic được xác nhận theo **cửa sổ và phạm vi**.
- [ ] Zero traffic trong dịch vụ phải có traffic có rule riêng khi cần.
- [ ] Denominator 0 cho ratio hiển thị N/A, không 0%.
- [ ] Inner/Outer Join và transformations không giấu data-quality issues.
- [ ] Connect null values không che gap dài.
- [ ] Stat reducer không dùng mẫu quá cũ cho KPI “hiện tại”.
- [ ] Tooltip Hide zeros không gây nhầm dữ liệu.
- [ ] Table có cách nhận biết missing/source health khi cần.
- [ ] Loki logs và Tempo traces không bị suy ngược thành HTTP request count.
- [ ] SLI/Alerting có chính sách No Data/Error rõ.
- [ ] Đã dùng Explore, Query inspector, Inspect → Data kiểm chứng.
- [ ] Save/reload/provisioning readback đúng.
- [ ] Viewer RBAC/data sources/data links được thử.
- [ ] Không chia sẻ secrets hoặc dữ liệu nhạy cảm trong links.

## 24. Câu hỏi tự kiểm tra

1. Vì sao chuỗi `http_requests_total{status="500"}` vắng mặt chưa chứng minh HTTP 5xx bằng 0?
2. Sự khác nhau giữa zero numeric sample và absent series?
3. Gap trong một series khác một series chưa từng tồn tại ở đâu?
4. `up=1` có chứng minh business API hoạt động hoàn hảo không?
5. `up=0` có nghĩa ứng dụng không có traffic không?
6. Vì sao target bị xóa khỏi discovery có thể làm `up` absent thay vì zero?
7. Prometheus lookback/staleness ảnh hưởng Instant query như thế nào?
8. Vì sao `rate(counter[30s])` có thể rỗng khi scrape interval 60 giây?
9. `count_over_time(counter[10m])` đếm gì?
10. `increase(counter[30m])` có thể là số thập phân không?
11. `absent_over_time(metric[10m])=1` nói gì?
12. `absent()` khác `absent_over_time()` về thời gian?
13. Tại sao `or vector(0)` dễ làm panel báo khỏe giả?
14. `vector(0)` có giữ labels service cho nhiều services không?
15. Vì sao RPS=0 lúc này không chứng minh cả ngày không có request?
16. In-flight requests=0 có đồng nghĩa 0 traffic trong năm phút không?
17. Error RPS=0 mà Total RPS=100 có ratio nào khi hai metrics hợp lệ?
18. Error RPS=0 và Total RPS=0 có ratio bằng 0% không?
19. Missing error series và error series numeric zero khác nhau thế nào?
20. Connect null values = Always có tạo mẫu zero mới trong data frame không?
21. Hide zeros trong tooltip có xóa series không?
22. Vì sao Last not null có thể hiện dữ liệu quá cũ?
23. Cách phân biệt một Stat có zero do rounding với raw zero?
24. Inner Join có thể làm service biến mất như thế nào?
25. Vì sao log count=0 không chứng minh zero HTTP requests?
26. Vì sao không thấy trace trong Tempo không thể kết luận no traffic?
27. LowTraffic alert và TelemetryMissing alert khác nhau ra sao?
28. Khi query lỗi timeout, có nên hiển thị 0 req/s không?
29. Những tín hiệu độc lập nào giúp xác nhận no traffic?
30. Cần ghi bằng chứng gì để nghiệm thu “payment metric missing, không phải no traffic”?

## Ghi nhớ

**Thiếu chuỗi, không có lưu lượng và số 0 là ba khái niệm khác nhau.** Prometheus không tự sinh số 0 khi một series vắng mặt. Một `rate()=0` chỉ có ý nghĩa trên **mẫu counter hợp lệ**, với khoảng, nhãn và source health được kiểm chứng. Một kết quả trống có thể do instrumentation, time range, stale series, labels, scrape hoặc query lỗi.

Trong Grafana, **Connect null values, value mappings, thresholds, reducers, transformations và tooltip** có thể làm cùng dữ liệu nhìn rất khác nhau. Đừng dùng màu hoặc nét vẽ thay cho kiểm tra raw value và timestamps. Khi tính tỷ lệ, 0/0 là **không xác định**; khi đo lưu lượng, 0 ở metric lỗi không chứng minh 0 requests.

Quy trình đáng tin là **xác định đại lượng → xem raw series → kiểm tra up/samples/staleness → so ingress và Loki/Tempo → Inspect transformations → trình bày zero/missing có chủ đích → Save/readback**. Một dashboard tốt không chỉ cho thấy số đo, mà còn giúp người trực biết **khi nào số đo đó không tồn tại hoặc không còn đáng tin**.

## Tài liệu tham khảo

- [Grafana Docs — Time series visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/time-series/): Connect null values, Disconnect values, Hide zeros, No value, Thresholds.
- [Grafana Docs — Configure value mappings](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-value-mappings/): Special mappings cho Null, NaN và dữ liệu đặc biệt.
- [Grafana Docs — Stat visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/stat/): reducers, data display và field options.
- [Grafana Docs — No Data and Error states](https://grafana.com/docs/grafana/latest/alerting/fundamentals/alert-rule-evaluation/nodata-and-error-states/): alert No Data/Error xử lý riêng, không mặc định zero.
- [Prometheus Docs — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): lookback, staleness, selection của time series.
- [Prometheus Docs — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): rate, increase, count_over_time, absent, absent_over_time.
- [Prometheus Docs — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): vector matching, set operator or, vector(0).
- [Grafana Loki Docs — Metric queries](https://grafana.com/docs/loki/latest/query/metric_queries/): log count/rate và đơn vị log lines.
- [Grafana Docs — Query inspector](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/): kiểm tra query và dữ liệu thực trả về.




