# Biểu diễn SLI, SLO và ngân sách lỗi với cửa sổ rõ ràng

Dashboard Grafana báo **checkout có tỷ lệ thành công 99,95% trong 5 phút gần nhất**. Người trực nhìn thấy một đường ngang “SLO 99,9%” và kết luận dịch vụ **đang đạt SLO tháng**. Kết luận đó chưa đủ căn cứ: 5 phút là **cửa sổ quan sát ngắn**, còn cam kết SLO có thể được đánh giá trên **30 ngày trượt** hoặc **tháng lịch**. Cùng lúc, ngân sách lỗi còn lại không thể tính từ một điểm `rate` 5 phút nếu cam kết đo theo toàn bộ requests trong 30 ngày.

Một dashboard SLO tốt phải trả lời riêng, nhưng có liên hệ, bốn câu hỏi:

1. **SLI** đang đo chính xác trải nghiệm nào, từ những events hợp lệ nào?
2. **SLO** đặt mục tiêu bao nhiêu, trong **khoảng đánh giá** nào?
3. **Error budget** đã sử dụng bao nhiêu và còn bao nhiêu theo **cùng định nghĩa/cửa sổ**?
4. **Burn rate** cho biết tốc độ tiêu thụ ngân sách gần đây ra sao, cần ưu tiên điều tra thế nào?

Bài học thuộc chương **Hiển thị metric** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Trong module, người học thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống. Nội dung này tập trung vào **cách tính và hiển thị SLI/SLO/ngân sách lỗi với cửa sổ được nêu rõ**, không chỉ chọn màu sắc và một loại panel đẹp mắt.

Sau bài học, bạn có thể:

- Định nghĩa **eligible, good, bad events** và một SLI có phạm vi người dùng, môi trường, service, route và nguồn metric rõ ràng.
- Phân biệt **availability SLI**, **latency SLI**, **success ratio**, **SLO**, **error budget**, **budget consumed/remaining** và **burn rate**.
- Chọn, mô tả và cố định đúng **rolling 30d**, **calendar month**, **dashboard range**, **instant evaluation**, **rate window** và **alert window**.
- Viết PromQL tính tỷ lệ theo cửa sổ, một SLI latency dựa trên histogram buckets, ngân sách lỗi và burn rate với xử lý cẩn trọng khi không có dữ liệu.
- Chọn visualization **Time series, Stat, Gauge, Table, Bar gauge** và annotations phù hợp mà không đánh tráo thang đơn vị hay làm mất dấu dữ liệu thiếu.
- Thiết kế lối drilldown tới **Explore Prometheus, Loki và Tempo** để kiểm chứng biến động của chỉ số.
- Kiểm tra các lỗi thường gặp như `0/0`, counter reset, status labels không đồng nhất, double-counting, nhãn quá chi tiết, sampling, timezone và data gaps.
- Hoàn thành bài lab có bảng đối chứng, tiêu chí đạt và mẫu bàn giao dashboard.

## 1. Khái niệm: SLI đo gì, SLO hứa gì, ngân sách lỗi cho phép gì?

### 1.1. SLI — Service Level Indicator

**SLI** là một chỉ số định lượng phản ánh chất lượng dịch vụ theo cách đã định nghĩa. Ví dụ:

- **Availability / success SLI:** tỷ lệ requests hợp lệ được phục vụ thành công.
- **Latency SLI:** tỷ lệ requests hợp lệ hoàn thành trong một ngưỡng thời gian đã chọn.
- **Freshness SLI:** tỷ lệ dữ liệu đến sớm hơn độ trễ cho phép.
- **Correctness SLI:** tỷ lệ đáp ứng đúng theo phép kiểm chứng nghiệp vụ phù hợp.

Không phải mọi metric giám sát đều là SLI. CPU usage, heap memory hoặc queue depth là tín hiệu hữu ích để tìm nguyên nhân, nhưng không tự là đại lượng đo trải nghiệm người dùng cuối nếu chưa có định nghĩa cụ thể.

### 1.2. SLO — Service Level Objective

**SLO** là mục tiêu đặt trên một SLI **trong một cửa sổ đánh giá nhất định**. Ví dụ:

> Ít nhất **99,9%** các HTTP responses hợp lệ của checkout production trả về không phải lỗi 5xx **trong mỗi cửa sổ 30 ngày trượt**.

Một SLO được mô tả đủ phải có:

| Thuộc tính | Ví dụ |
| --- | --- |
| Đối tượng | Checkout API, production, người dùng thực |
| Eligible events | HTTP responses có mã được đếm theo hợp đồng |
| Good events | Responses không thuộc 5xx, theo quy ước SLI |
| Bad events | Responses thuộc 5xx trong tập eligible |
| Mục tiêu | `99.9%` = `0.999` |
| Cửa sổ tuân thủ | `30d rolling`, không phải 5 phút |
| Nguồn | Prometheus counter được instrument nhất quán |
| Cách xử lý ngoại lệ | Quy tắc loại traffic test, health checks, cancelled requests nếu hợp đồng nêu rõ |
| Thời gian báo cáo | Evaluation time UTC và các mốc From–To |

**SLO không đồng nghĩa SLA.** SLA là thỏa thuận có thể có điều khoản hợp đồng/đền bù; SLO là mục tiêu kỹ thuật vận hành. Dashboard phải ghi chính xác loại mục tiêu đang hiển thị.

### 1.3. Error budget — ngân sách lỗi

Nếu SLO là `99.9%`, phần **được phép không đạt** theo SLO event-based là:

\[
b=1-0.999=0.001=0.1\%.
\]

Với `N` requests hợp lệ trong cửa sổ:

\[
\operatorname{BudgetAllowed}=N \times b
\qquad
\operatorname{BudgetSpent}=\operatorname{BadEvents}.
\]

Và:

\[
\operatorname{BudgetRemaining}=
\operatorname{BudgetAllowed}-\operatorname{BudgetSpent}.
\]

Ngân sách có thể **âm** nếu số lỗi vượt phần được phép; cần giữ thông tin vượt ngân sách ở báo cáo dù một Gauge có thể giới hạn thang hiển thị.

**Ví dụ:** cửa sổ 30 ngày có 1.000.000 requests hợp lệ, 850 requests lỗi 5xx:

| Chỉ số | Giá trị |
| --- | ---: |
| Eligible requests | 1.000.000 |
| Bad requests | 850 |
| Good requests | 999.150 |
| SLI đạt được | **99,915%** |
| SLO | **99,9%** |
| Số lỗi được phép | **1.000** |
| Đã dùng | **850 lỗi** |
| Ngân sách còn | **150 lỗi** |
| Tỷ lệ ngân sách đã dùng | **85%** |
| Tỷ lệ ngân sách còn | **15%** |

Đây là **dữ liệu giả định để học**, không phải báo cáo của hệ thống có thật. Nếu tổng eligible requests thay đổi trong một cửa sổ trượt, số lỗi được phép cũng thay đổi; không coi `1.000` là ngân sách bất biến của mọi tháng.

### 1.4. Burn rate — tốc độ tiêu ngân sách lỗi

Với mục tiêu `SLO`, phần lỗi được phép `b = 1 - SLO`. Với **tỷ lệ bad events quan sát được** trong một cửa sổ ngắn:

\[
\operatorname{BurnRate}
=\frac{\operatorname{BadEvents}/\operatorname{EligibleEvents}}
{1-\operatorname{SLO}}.
\]

- `Burn rate = 1x`: tỷ lệ lỗi quan sát bằng mức tối đa cho phép của SLO.
- `Burn rate = 2x`: tỷ lệ lỗi quan sát gấp đôi mức cho phép.
- `Burn rate = 0x`: số lỗi bằng 0 với **mẫu số hợp lệ, có dữ liệu**.
- `Burn rate = 14.4x`: tỷ lệ lỗi quan sát bằng 14,4 lần phần lỗi cho phép.

**Burn rate không phải “% ngân sách đã tiêu”.** Burn rate là **tốc độ tiêu tương đối** trong cửa sổ quan sát; budget consumed là **phần ngân sách đã mất** trong cửa sổ SLO. Cả hai cần hiện riêng, có nhãn thời gian rõ.

## 2. Xác định đúng mẫu số: sự kiện nào được tính?

Một phép chia hợp lệ về mặt toán học vẫn có thể là SLI sai nếu **tử số và mẫu số không thuộc cùng tập sự kiện**.

### 2.1. Good, bad, eligible phải loại trừ mơ hồ

Giả sử nhóm định nghĩa:

```text
Eligible = responses của các HTTP requests do người dùng gọi API
Bad      = eligible responses có HTTP status 5xx
Good     = eligible - Bad
```

Một số trường hợp cần ra quyết định **trước khi viết query**:

| Sự kiện | Có phải eligible? | Lý do cần quyết định |
| --- | --- | --- |
| HTTP 200 từ người dùng | Thường có | Thành công rõ ràng theo SLI HTTP |
| HTTP 500 từ người dùng | Thường có, tính Bad | Lỗi phía dịch vụ |
| HTTP 400 do client gửi sai | Có thể có, thường Good cho server-side availability | Phải theo đúng hợp đồng SLI |
| HTTP 429 rate limit | Tùy sản phẩm/hợp đồng | Có thể thể hiện khả dụng kém đối với người dùng |
| Health check synthetic | Thường tách riêng nếu SLI đo người dùng | Không để probes làm lệch traffic |
| Retry do client/proxy | Có thể đếm nhiều attempts | Cần định nghĩa attempt hay user operation |
| Timeout không trả HTTP response | Có thể không có trong counter response | Phải instrument đúng nếu ảnh hưởng người dùng |
| Traffic lab/staging | Không trong prod SLO | Không trộn môi trường |
| Internal service-to-service calls | Tùy mục tiêu | Có thể có SLI riêng cho dependency |

Đừng lấy câu “5xx thấp là tốt” làm định nghĩa SLI nếu phần lớn lỗi người dùng là **timeouts không được đếm**. Counter đo response chỉ đại diện những sự kiện thực sự được instrument.

### 2.2. Cùng grain và labels

Muốn SLI cấp **service trong production**, tử/mẫu cần tổng hợp về cùng grain:

```text
environment = prod
service     = checkout
population  = eligible user HTTP responses
window      = 30d rolling
```

Nếu tử số lọc `route="/checkout"` nhưng mẫu số gồm mọi route, SLI không còn trả lời “% lỗi của /checkout”. Nếu nhiều pods cùng phục vụ một request qua proxy, phải kiểm soát việc một request bị đếm lại ở nhiều hops; tổng hai lớp instrumentation không tạo denominator hợp lệ.

### 2.3. Rủi ro khi tổng hợp SLI giữa services

Giả sử hai services:

| Service | Eligible | Bad | Success |
| --- | ---: | ---: | ---: |
| checkout | 1.000 | 10 | 99% |
| catalog | 99.000 | 99 | 99,9% |

Trung bình số học hai tỷ lệ thành công:

\[
\frac{99\%+99.9\%}{2}=99.45\%.
\]

Nhưng nếu hai tập requests không trùng nhau và **được phép** gộp thành một SLI hệ thống:

\[
1-\frac{10+99}{1000+99000}=99.891\%.
\]

Hai giá trị trả lời **hai câu hỏi khác nhau**. Một dashboard “All services” không nên hiển thị một con số SLO toàn hệ thống bằng cách lấy Mean của các tỷ lệ dịch vụ khi trọng số và quy tắc gộp chưa được định nghĩa.

### 2.4. Không có traffic khác với thành công 100%

Nếu `EligibleEvents = 0` trong khoảng đang xét, tỷ lệ `Good/Eligible` là **không xác định**, không phải 100%. Cũng không nên hiển thị 0% như thể dịch vụ chắc chắn hỏng. Đây là điều kiện riêng để giám sát telemetry/traffic, thể hiện bằng **No data / No eligible traffic** theo hợp đồng SLI.

## 3. Các loại cửa sổ: cùng chữ “30 ngày” có thể khác nhau

### 3.1. Cửa sổ SLO rolling

**Rolling 30d** tại thời điểm `T` xem các sự kiện thuộc **30 ngày gần `T`**. Khi sang ngày mới, đầu khoảng cũng dịch theo. Tại 2026-12-08 12:00 UTC, khoảng tương ứng gần đúng là từ 2026-11-08 12:00 UTC tới mốc đánh giá. Cần quy ước rõ cách tính ranh giới timestamp và dữ liệu đến trễ.

Điểm quan trọng: một biểu đồ SLO rolling 30d qua thời gian thực chất tính **mỗi điểm dựa trên một cửa sổ 30 ngày nhìn lùi khác nhau**. Nó không phải biểu đồ lỗi riêng của từng ngày.

### 3.2. Cửa sổ SLO tháng lịch

**Calendar month** có khoảng bắt đầu/kết thúc cố định theo múi giờ quy định, ví dụ tháng 11/2026 UTC:

```text
From inclusive: 2026-11-01T00:00:00Z
To exclusive:   2026-12-01T00:00:00Z
```

Không phải mọi tháng có 30 ngày. Nếu hợp đồng SLO nói “tháng lịch UTC”, sử dụng `[30d]` ở PromQL **không tự tương đương**. Cần một cơ chế truy vấn/hệ thống tính window chính xác theo tháng hoặc dashboard/báo cáo cố định mốc từ–đến và phép tổng hợp phù hợp.

### 3.3. Dashboard range

Time picker “Last 6 hours”, “Last 7 days” hoặc Absolute From–To quyết định **khoảng hiển thị/truy vấn** của dashboard. Nó **không tự thay cửa sổ SLO** trừ khi công thức SLI được thiết kế dùng khoảng đó.

Ví dụ một Stat với query `increase(...[30d])` vẫn tính tăng counter trong 30 ngày nhìn lùi tại mốc đánh giá ngay cả khi dashboard đang xem “Last 1 hour”. Ngược lại, query dùng `[$__range]` có thể đổi ý nghĩa thống kê khi người xem đổi time picker.

### 3.4. Rate window / short window

Một Time series dùng `rate(counter[5m])` có cửa sổ tính tại từng mốc là **5 phút**. Nó rất hữu ích để thấy spike, nhưng không chứng minh đạt/vi phạm SLO rolling 30d chỉ bằng một điểm.

### 3.5. Alert windows

Một burn-rate alert có thể kiểm tra đồng thời **1h và 5m**, hoặc **6h và 30m** để phát hiện tình trạng đốt ngân sách nhanh và bền vững. Đây là **cửa sổ phát hiện sự cố**, không phải cửa sổ tuân thủ chính của SLO.

### 3.6. Bảng nhận diện cửa sổ trên dashboard

| Tên hiển thị đề xuất | Công thức/cửa sổ | Vai trò |
| --- | --- | --- |
| `Checkout availability — 5m rolling` | `rate(...[5m])` tại từng mốc | Điều tra hiện tại |
| `Checkout SLI — 30d rolling (as of now)` | `increase(...[30d])` trong instant query | Đánh giá SLO |
| `Checkout budget remaining — 30d rolling` | Budget tính từ tổng eligible/bad cùng 30d | Quyết định rủi ro budget |
| `Checkout burn rate — 1h` | Bad fraction trên 1h / allowed fraction | Đo tốc độ tiêu ngân sách gần đây |
| `Checkout burn rate — 5m` | Bad fraction trên 5m / allowed fraction | Bắt spike gần nhất |
| `Checkout November 2026 report — UTC` | Cố định 2026-11-01 tới 2026-12-01 | Báo cáo tháng lịch |

Đặt **cửa sổ trong tiêu đề, subtitle/description hoặc legend**. Đừng gọi chung tất cả là “Availability %” và trông chờ người xem tự mở query để đoán.

## 4. Bảng đối chứng SLI/SLO/budget 30d

Ta dùng một bộ dữ liệu minh họa đã được kiểm chứng bằng phép đếm:

| Service | Eligible requests / 30d | Bad requests / 30d | SLO |
| --- | ---: | ---: | ---: |
| checkout | 1.000.000 | 850 | 99,9% |
| inventory | 500.000 | 900 | 99,9% |
| payment | 400.000 | 100 | 99,95% |

### 4.1. Tính bằng tay

| Service | SLI thực đo | Allowed bad | Spent | Remaining | Budget consumed |
| --- | ---: | ---: | ---: | ---: | ---: |
| checkout | 99,915% | 1.000 | 850 | 150 | 85% |
| inventory | 99,820% | 500 | 900 | -400 | 180% |
| payment | 99,975% | 200 | 100 | 100 | 50% |

**Diễn giải:**

- Checkout đang cao hơn SLO 99,9% trong bộ số mẫu, nhưng chỉ còn 15% ngân sách cho 30d rolling.
- Inventory **đã vượt budget** trong cửa sổ mẫu; không tô xanh vì RPS hiện tại cao.
- Payment có mục tiêu riêng **99,95%**, không được lấy ngưỡng 99,9% của checkout áp vào.
- Ngân sách lỗi **đo bằng số bad events** chỉ hợp lệ nếu denominator là những eligible events đã được đếm đầy đủ theo cùng định nghĩa.

### 4.2. Các tỷ lệ cốt lõi

Với `N > 0`:

\[
\operatorname{SLI}=1-\frac{B}{N},\qquad
\operatorname{ErrorFraction}=\frac{B}{N},
\]

\[
\operatorname{BudgetAllowed}=N(1-SLO),\qquad
\operatorname{BudgetRemaining}=N(1-SLO)-B,
\]

\[
\operatorname{BudgetConsumedRatio}=
\frac{B}{N(1-SLO)},\qquad
\operatorname{BudgetRemainingRatio}=
1-\operatorname{BudgetConsumedRatio}.
\]

**Budget remaining ratio** có thể âm khi vượt mục tiêu, chẳng hạn inventory bằng `-80%`. Một Gauge có thể giới hạn min 0 và chỉ biểu diễn “hết budget”; Table/Stat phụ nên ghi **vượt 400 lỗi / tiêu 180%** để không mất độ lớn vi phạm.

### 4.3. Hai kiểu budget không được trộn

| Kiểu SLO | Eligible population | Cách budget thường hiểu |
| --- | --- | --- |
| **Event/request-based** | Các requests hợp lệ | Cho phép một tỷ lệ bad requests trong tổng eligible |
| **Time/uptime-based** | Những khoảng thời gian hợp lệ | Cho phép một phần **thời lượng không đạt** trong tổng thời gian xét |

Ví dụ `99.9% uptime over 30d` cho phép `0.1% × 30×24×60 = 43.2 phút` không đạt nếu **mọi phút được đo và định nghĩa downtime rõ ràng**. Nó **không** đồng nghĩa `0.1% requests` khi traffic thay đổi mạnh theo giờ.

**Chỉ được dùng số phút ngân sách cho SLO thời gian**, không lấy 43,2 phút làm cách biểu diễn chính của SLO tỷ lệ HTTP requests nếu chưa có mô hình quy đổi/traffic rõ ràng.

## 5. Truy vấn PromQL cho SLI availability với cửa sổ minh bạch

Các truy vấn sau giả định có **counter `http_requests_total`**, với labels `environment`, `service`, `status` và mỗi HTTP response hợp lệ được đếm nhất quán. Đây là **metric mẫu**, không phải tên bắt buộc của Prometheus/Grafana. Nếu ứng dụng dùng `http_server_requests_seconds_count`, `http_requests_total{code=...}` hoặc một metric khác, phải đối chiếu schema, nhãn và định nghĩa trước khi chỉnh PromQL.

### 5.1. Tổng request rate cho Time series vận hành

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod"
    }[$__rate_interval]
  )
)
```

**Đầu ra:** requests/giây, mỗi service một series, tại từng evaluation timestamp của range query.

- Dùng **Time series**, unit `req/s` hoặc đơn vị tương đương của Grafana.
- Cửa sổ tính của mỗi điểm là `$__rate_interval` được Prometheus data source nội suy.
- Không gọi kết quả này là “requests trong 30 ngày”.
- Không cộng raw counter từ các pods trước khi áp `rate`; counter resets cần được xử lý ở cấp series.

### 5.2. HTTP 5xx rate cho Time series vận hành

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      status=~"5.."
    }[$__rate_interval]
  )
)
```

**Đầu ra:** HTTP responses 5xx/giây theo service. Nếu một service không có series status 5xx trong khoảng, query có thể **không trả series** cho nó; không tự xem trường hợp đó là số 0 đã được đo.

### 5.3. Error fraction và success SLI của từng mốc trong Time series

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
on (service)
sum by (service) (
  rate(
    http_requests_total{
      environment="prod"
    }[$__rate_interval]
  )
)
```

Đầu ra là **tỷ lệ lỗi thang 0–1** (khi có đủ numerator, denominator và mẫu số dương). Muốn success SLI, có thể biểu diễn `1 - error_fraction` trong một expression/query thích hợp, nhưng phải giữ nguyên chính sách missing data và zero denominator. Một query trực tiếp:

```promql
1 -
(
  sum by (service) (
    rate(http_requests_total{environment="prod",status=~"5.."}[$__rate_interval])
  )
  /
  on (service)
  sum by (service) (
    rate(http_requests_total{environment="prod"}[$__rate_interval])
  )
)
```

Đầu ra **success SLI** cũng ở thang `0–1`. Giá trị `0.999` nghĩa là **99,9%**, không phải 0,999%.

**Lưu ý quan trọng:** đây là đường SLI theo những **rate windows trượt** tại từng timestamp. Không gắn title `“30d SLO”` vào đường này khi `$__rate_interval` có thể là 5 phút, 15 phút hoặc thay đổi khi zoom.

### 5.4. PromQL có thể dùng label matching thay Join ở panel

Sau `sum by(service)`, hai vế đều ở grain service và cùng evaluation timestamp. `on(service)` khiến PromQL match đúng service trước khi chia.

Nếu query gồm **nhiều environments**, giữ `environment` ở cả hai vế và match `on(environment,service)`. Không để numerator `service=checkout,env=prod` chia với denominator `checkout,env=staging` chỉ vì tên service trùng.

Đối với một tỷ lệ quan trọng phục vụ SLO và alerting, tính tại nguồn (Prometheus hoặc recording rule có kiểm chứng) thường đáng tin và dễ tái sử dụng hơn việc tạo hai queries A/B rồi Join/Calculate trong mỗi panel Grafana. Panel transformations chỉ tác động lên dữ liệu hiển thị; chúng không tự trở thành logic đánh giá alert rule.

## 6. Tính SLI trong cửa sổ SLO 30 ngày trượt

Muốn đo **tỷ lệ trên toàn bộ các requests trong 30 ngày gần mốc đánh giá**, sử dụng count/increase của tử và mẫu trong **cùng window**, không lấy giá trị trung bình đơn giản của những điểm phần trăm 5 phút.

### 6.1. Eligible requests / rolling 30d

```promql
sum by (service) (
  increase(
    http_requests_total{
      environment="prod"
    }[30d]
  )
)
```

Kết quả là **ước lượng lượng tăng counter trong 30 ngày** tại mốc evaluation; Prometheus `increase` có thể extrapolate do khoảng scrape và không nhất thiết là số nguyên chính xác dù đại lượng nghiệp vụ là event count.

### 6.2. Bad requests / rolling 30d

```promql
sum by (service) (
  increase(
    http_requests_total{
      environment="prod",
      status=~"5.."
    }[30d]
  )
)
```

Muốn tỷ lệ good events thay vì “không phải 5xx”, cần xác định rõ những mã nào được coi là good. **Đừng tự tính good = chỉ status 200** nếu hợp đồng SLI coi 201, 204 hoặc những mã khác là thành công.

### 6.3. SLI 30d rolling — query một kết quả hiện tại

```promql
1 -
(
  sum by (service) (
    increase(http_requests_total{environment="prod",status=~"5.."}[30d])
  )
  /
  on (service)
  sum by (service) (
    increase(http_requests_total{environment="prod"}[30d])
  )
)
```

Chạy dạng **Instant** tại thời điểm đánh giá hiện tại để tạo một giá trị/service cho **Stat**, **Table** hoặc **Gauge** “30d rolling as of now”. Truy vấn này yêu cầu Prometheus có dữ liệu ít nhất liên quan tới 30d và retention/scrapes đầy đủ cho khoảng muốn đánh giá.

Nếu chạy như **Range query** trên 7 ngày lịch sử, mỗi điểm sẽ là **SLI rolling 30d tại timestamp đó**. Về bản chất các điểm kế tiếp dùng cửa sổ 30d chồng lấn rất lớn, không phải mỗi điểm là một tuần hay một ngày độc lập.

### 6.4. Biểu đồ cửa sổ ngắn và cửa sổ dài đặt cạnh nhau

| Panel | Query semantics | Quyết định hỗ trợ |
| --- | --- | --- |
| `5xx rate — 5m` | `rate(5xx[5m])` | Phát hiện spike hiện tại |
| `5xx fraction — 5m` | `rate(5xx[5m])/rate(total[5m])` | Đo độ nghiêm trọng tức thời |
| `SLI — rolling 30d` | `1-increase(5xx[30d])/increase(total[30d])` | Xem mức tuân thủ SLO |
| `Budget remaining — rolling 30d` | `allowed_bad - bad_30d` | Xem số lỗi được phép còn lại |
| `Burn rate — 1h & 5m` | Error fraction tương ứng / `(1-SLO)` | Ưu tiên cảnh báo theo tốc độ tiêu |

Tên panel phải thể hiện sự khác biệt. **Không được so 5 phút hiện tại với ngưỡng 30d và kết luận SLO đã bị vi phạm ngay lập tức**; cũng không được dùng SLI 30d đẹp để phủ nhận một đợt outage đang diễn ra.

### 6.5. Dữ liệu giữ 15 ngày không đủ chứng minh SLO 30 ngày

Nếu Prometheus chỉ giữ 15 ngày dữ liệu, `increase(metric[30d])` có thể trả kết quả từ phần dữ liệu còn tồn tại hoặc không trả đủ chuỗi — **không phải bằng chứng đạt SLO 30d**. Cần thiết kế lưu trữ đủ (remote storage, recording rules đã được kiểm chứng hoặc hệ thống tính SLO chuyên dụng), kiểm tra độ bao phủ, và ghi `NOT_VERIFIED` khi không đủ dữ liệu.

Một điểm khác: sự thay đổi labels hoặc metric names giữa cửa sổ 30d có thể làm một service “mất” một phần lưu lượng lịch sử. Khi đổi instrumentation, phải có kế hoạch chuyển đổi hoặc ghi chú đứt gãy định nghĩa SLI.

### 6.6. Tại sao không lấy Mean của các SLI 5 phút?

Ví dụ:

| Khoảng | Eligible | Bad | SLI |
| --- | ---: | ---: | ---: |
| 10:00–10:05 | 100 | 10 | 90% |
| 10:05–10:10 | 10.000 | 20 | 99,8% |

Mean của `90%` và `99,8%` là **94,9%**. Nhưng trong toàn khoảng 10 phút:

\[
SLI=1-\frac{10+20}{100+10000}
\approx99.703\%.
\]

Nếu SLO là event-based, **tổng good/eligible** (hoặc tổng bad/eligible) mới trả lời đúng tỷ lệ trên toàn population. Trung bình các percentages chỉ hợp lý cho câu hỏi khác đã được định nghĩa rõ, không mặc định thay thế SLI 30d.

## 7. Tính error budget bằng PromQL

Với mục tiêu checkout `99.9%`:

\[
1-SLO=0.001.
\]

Các công thức dưới đây minh họa **một SLO mục tiêu chung 99,9% cho các series được chọn**. Nếu mỗi service có SLO riêng (như payment 99,95%), không áp một hệ số `0.001` cho mọi service: cần metric SLO mục tiêu, cấu hình riêng hoặc truy vấn riêng theo hợp đồng.

### 7.1. Allowed bad requests — 30d rolling

```promql
0.001 *
sum by (service) (
  increase(http_requests_total{environment="prod"}[30d])
)
```

Đầu ra là **số events lỗi được phép theo lượng eligible đo được**, không phải phần trăm và không phải số phút.

### 7.2. Budget spent — 30d rolling

```promql
sum by (service) (
  increase(http_requests_total{environment="prod",status=~"5.."}[30d])
)
```

Đây là **bad requests thực đo/ước lượng từ counter** trong cùng cửa sổ. Muốn báo cáo chính xác tới từng request theo audit, hãy xác minh tính chất extrapolation, sampling và mất dữ liệu của metric.

### 7.3. Budget remaining — số lỗi còn được phép

```promql
(
  0.001 *
  sum by (service) (
    increase(http_requests_total{environment="prod"}[30d])
  )
)
-
on (service)
sum by (service) (
  increase(http_requests_total{environment="prod",status=~"5.."}[30d])
)
```

Đầu ra là **bad events còn được phép**. Với bộ số mẫu checkout, kết quả gần **150**; inventory gần **-400**.

Nếu counter 5xx của một service không có series, phép trừ có thể **không trả kết quả** cho service ấy. Đừng chỉ dựa vào danh sách kết quả để kết luận không có lỗi. Cần chính sách instrumentation và kiểm tra missing data riêng.

### 7.4. Budget consumed — tỷ lệ 0–1

```promql
sum by (service) (
  increase(http_requests_total{environment="prod",status=~"5.."}[30d])
)
/
on (service)
(
  0.001 *
  sum by (service) (
    increase(http_requests_total{environment="prod"}[30d])
  )
)
```

Kết quả `0.85` nghĩa là **85% ngân sách đã dùng**; kết quả `1.8` nghĩa là **180%** đã dùng, không phải 1,8%.

Trong Grafana, khi hiển thị tỷ lệ budget consumed:

- Chọn unit **Percent (0.0–1.0)** để raw `0.85` hiện 85%.
- Đừng cố giới hạn raw query trong 0–1 nếu cần nhìn thấy trạng thái overspend.
- Với Gauge full budget, `Max=1` có thể hữu ích để thấy mức tiêu đủ 100%, nhưng kèm Table/Stat hiện **180% đã tiêu** cho services vượt ngưỡng.
- Tên panel nên là `Budget consumed — rolling 30d (% allowed)`, không gọi chung là `Error rate`.

### 7.5. Budget remaining — tỷ lệ

```promql
1 -
(
  sum by (service) (
    increase(http_requests_total{environment="prod",status=~"5.."}[30d])
  )
  /
  on (service)
  (
    0.001 *
    sum by (service) (
      increase(http_requests_total{environment="prod"}[30d])
    )
  )
)
```

Raw `0.15` = **15% budget còn**, còn raw `-0.8` = **đã vượt ngân sách 80% phần được phép**. Không biến tất cả số âm thành 0 trước khi gửi số liệu tới báo cáo; nếu Gauge phải clamp để hiển thị, cần có field hỗ trợ giá trị âm nguyên gốc.

### 7.6. Có thể cần tính budget ở một nguồn tổng hợp khác

Đối với **calendar month**, traffic rất lớn, nhiều Prometheus instances hoặc lịch sử cần chính xác, việc tính hoàn toàn bằng `increase[30d]` trên từng dashboard có thể không đáp ứng:

- Số ngày của tháng thay đổi.
- Cần snapshot sau khi đóng kỳ.
- Counter resets, missing samples và data retention có thể làm số không đủ chắc chắn.
- Các series đổi labels giữa kỳ khó gộp nhất quán.
- Phép tính có thể tốn tài nguyên nếu query 30 ngày trên cardinality lớn.

Trong trường hợp đó, thiết kế **recording rules**, data warehouse, hệ thống SLO chuyên dụng hoặc bảng tổng hợp audit được quản trị rõ. Grafana nên hiển thị kết quả **đã tính trên cửa sổ có hợp đồng**, đồng thời ghi nguồn và khả năng tái hiện.

## 8. Burn rate và cửa sổ cảnh báo ngắn/dài

Burn rate dùng error fraction gần đây để phát hiện tốc độ tiêu ngân sách so với mục tiêu. Với SLO 99,9%, phần lỗi được phép là `0.001`:

```text
Error fraction 0.001 (0.1%) → Burn rate 1x
Error fraction 0.002 (0.2%) → Burn rate 2x
Error fraction 0.0144 (1.44%) → Burn rate 14.4x
Error fraction 0.0 (0%)     → Burn rate 0x, nếu denominator hợp lệ
```

### 8.1. PromQL Burn rate 5 phút

```promql
(
  sum by (service) (
    rate(http_requests_total{environment="prod",status=~"5.."}[5m])
  )
  /
  on (service)
  sum by (service) (
    rate(http_requests_total{environment="prod"}[5m])
  )
)
/ 0.001
```

**Đầu ra có unit `x` (dimensionless multiple)**, không phải percent. Trong Grafana, có thể dùng unit none/custom `x`, thresholds như `1`, `6`, `14.4` tùy alert policy; **không đặt Percent (0.0–1.0)** rồi biến 14.4x thành 1.440%.

### 8.2. Burn rate 1 giờ

```promql
(
  sum by (service) (
    rate(http_requests_total{environment="prod",status=~"5.."}[1h])
  )
  /
  on (service)
  sum by (service) (
    rate(http_requests_total{environment="prod"}[1h])
  )
)
/ 0.001
```

Trong Time series, hiển thị `Burn 5m` và `Burn 1h` bằng **hai series có legend nêu window**, cùng unit multiples. Phần ngắn phản ứng nhanh nhưng dễ nhiễu, phần dài ổn định hơn nhưng trễ; cả hai cùng cung cấp ngữ cảnh cho quyết định điều tra.

### 8.3. Multi-window, multi-burn-rate alerts

Một mô hình thường gặp với **SLO 30 ngày** và **định nghĩa event-based** là xem hai cặp cửa sổ:

| Mức | Cửa sổ dài | Cửa sổ ngắn | Burn threshold minh họa | Mục đích |
| --- | --- | --- | ---: | --- |
| Nhanh, tác động lớn | 1h | 5m | 14.4x | Tìm tốc độ đốt ngân sách nghiêm trọng |
| Kéo dài, tác động vừa | 6h | 30m | 6x | Tìm mức tiêu lớn tiếp diễn lâu hơn |

Một nguyên tắc rule thường dùng: báo động khi **cả cửa sổ dài lẫn cửa sổ ngắn** của cùng cặp vượt ngưỡng; điều kiện/cách group phải nhất quán. Con số `14.4x`, `6x` ở đây là **ví dụ hướng thiết kế**, không phải chính sách áp dụng tự động cho mọi service.

Nếu traffic gần đều và budget theo cửa sổ 30 ngày gồm `720h`, 14.4x kéo dài 1h tương ứng xấp xỉ:

\[
14.4\times\frac{1}{720}=2\%
\]

của ngân sách thời gian tương đương; 6x kéo dài 6h tương ứng xấp xỉ:

\[
6\times\frac{6}{720}=5\%.
\]

**Cảnh báo giới hạn phép ước lượng:** với **event-based SLO** và traffic biến động mạnh, phần ngân sách events bị tiêu thực phụ thuộc **bao nhiêu eligible requests** xuất hiện trong từng khoảng. Những phần trăm trên chỉ là quy tắc trực giác khi traffic/cửa sổ được phân bố tương đối đều, **không thay phép tính bad events / allowed budget trên toàn cửa sổ**.

### 8.4. SLO hiện tại tốt vẫn có thể burn rất nhanh

Giả sử checkout còn 15% budget 30d nhưng một spike lỗi làm Burn 5m = 30x. `SLI rolling 30d` vẫn có thể trên 99,9% vì lượng events mới chưa đủ làm lật kết quả. Dashboard nên cho thấy cả:

- **SLI & budget của kỳ** — rủi ro tuân thủ chung.
- **Burn rates ngắn/dài** — tốc độ xảy ra hư hại hiện tại.
- **RPS và denominator** — mức tin cậy/tác động của tỷ lệ.
- **Freshness/No data** — có đủ telemetry để kết luận không?

Nếu Burn 5m cao do chỉ vài requests, cần xem **eligible count** và policy low traffic để tránh biến một lỗi đơn lẻ thành tín hiệu ưu tiên sai lệch. Không xóa tín hiệu lỗi; ghi rõ traffic thấp và dùng quy tắc alert phù hợp.

### 8.5. Alert rule không tự đọc transformations của panel

Grafana-managed alerting sử dụng **queries và server-side expressions của rule**, không tự kế thừa toàn bộ transformations, Unit/thresholds và link behaviors từ một Time series trên dashboard.

Nếu panel hiển thị burn rate chính xác nhưng alert khác số, kiểm tra: Ref IDs, query windows, evaluation interval, no-data behavior, label matching, SLO objective, reduction logic và việc rule dùng recording rule nào. **Một đường threshold màu đỏ trên biểu đồ không tự tạo alert.**

## 9. SLO độ trễ: p95 hữu ích nhưng không thay thế tỷ lệ requests dưới ngưỡng

Giả sử SLO latency được định nghĩa:

> **99%** các HTTP requests hợp lệ của checkout production hoàn thành trong **500 ms**, đo trên cửa sổ **30 ngày trượt**.

SLI phải là **tỷ lệ requests có duration ≤ 0,5 s** trên tổng requests hợp lệ. Nó **không** có cùng định nghĩa với câu “p95 nhỏ hơn 500 ms”.

### 9.1. Vì sao không dùng một mình p95?

- p95 ở 400 ms nghĩa là một ước lượng về **phân vị 95** của phân bố được đo.
- SLO “99% requests ≤500 ms” kiểm tra **phân vị/tỷ lệ đáp ứng nghiêm ngặt hơn**.
- Có thể p95 dưới 500 ms nhưng chỉ **97%** requests dưới ngưỡng; SLO 99% khi ấy vẫn không đạt.
- p95 dùng histogram quantile là **ước lượng**; thiếu/khác buckets làm sai khả năng suy ra tỷ lệ dưới ngưỡng.

Khi có histogram, trực tiếp đo **số requests ở bucket ngưỡng** thường rõ nghĩa hơn dùng p95 rồi đoán tỷ lệ.

### 9.2. Classic histogram cho latency SLI — cửa sổ ngắn

Giả sử classic histogram `http_request_duration_seconds_bucket` có bucket **`le="0.5"`** và metric `http_request_duration_seconds_count` có cùng tập eligible. Một truy vấn ở rate window ngắn:

```promql
sum by (service) (
  rate(
    http_request_duration_seconds_bucket{
      environment="prod",
      le="0.5"
    }[5m]
  )
)
/
on (service)
sum by (service) (
  rate(
    http_request_duration_seconds_count{
      environment="prod"
    }[5m]
  )
)
```

Đầu ra `0–1`, diễn giải “tỷ lệ các observations thuộc histogram ≤0,5 s trong rate window 5 phút”. **Điều kiện**:

1. Histogram thực sự có bucket `le="0.5"`; nếu không, không thể dùng trực tiếp đúng ngưỡng 500 ms với query này.
2. Bucket/counter `_count` đo cùng tập requests, cùng labels/environment/route.
3. Bucket `le` của classic histogram là cumulative, không được tự cộng mọi buckets để lấy tổng.
4. Bộ đo không bỏ quên timeouts/failed attempts theo cách mâu thuẫn với định nghĩa SLO.
5. Có đủ samples để tính `rate` và tránh mẫu số 0.

### 9.3. Latency SLI — rolling 30d

```promql
sum by (service) (
  increase(
    http_request_duration_seconds_bucket{
      environment="prod",
      le="0.5"
    }[30d]
  )
)
/
on (service)
sum by (service) (
  increase(
    http_request_duration_seconds_count{
      environment="prod"
    }[30d]
  )
)
```

Hiển thị bằng Stat “Latency SLI ≤ 500 ms — rolling 30d” với unit Percent (0.0–1.0), và đặt đường/nguồn mục tiêu **99%** cùng cửa sổ. Nếu query dùng buckets theo route nhưng mẫu số không có route, cần tổng hợp cả hai về cùng grain trước khi chia.

### 9.4. Error budget latency riêng với availability

Với latency SLO 99%, được phép **1% eligible requests vượt 500 ms**. Đó là một **ngân sách bad latency events**, khác ngân sách cho HTTP 5xx ở SLO availability 99,9%.

Ví dụ 100.000 requests có 2.000 requests trên 500 ms:

\[
LatencySLI = 1 - \frac{2000}{100000}=98\%.
\]

SLO là 99%, ngân sách bad latency được phép 1.000 requests và đã tiêu 2.000 → **200% budget latency**. Dù service có 0 lỗi HTTP 5xx, latency SLO vẫn có thể bị vi phạm.

Không cộng hai budgets “availability errors” và “slow requests” thành một tổng khi một request có thể vừa chậm vừa 5xx; muốn SLO kết hợp cần định nghĩa **union** của bad events và cơ chế đo tránh double-counting.

### 9.5. p95 vẫn nên có trong dashboard

Một panel Time series “p95 latency — 5m rolling” giúp theo dõi biểu hiện vận hành:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(
      http_request_duration_seconds_bucket{
        environment="prod"
      }[5m]
    )
  )
)
```

Histogram metric đo **seconds**, nên raw `0.8` là **800 ms**. Chọn unit duration thích hợp trong Grafana; không tự đặt thresholds = 500 vào một field raw seconds và kết luận vượt 500 s. Nếu đo native histogram, PromQL có thể dùng công thức khác; kiểm tra metric type thực tế trước.

Đặt p95 cạnh latency SLI vì hai số trả lời **hai câu hỏi bổ sung**: p95 giúp tìm xu hướng phân bố, SLI kiểm tra **đúng tỷ lệ hoàn thành trong ngưỡng SLO**.

## 10. SLO uptime theo thời gian: budget tính bằng phút/giây

Một dịch vụ có thể được đo bằng **tỷ lệ thời gian đáp ứng được yêu cầu**, thay vì tỷ lệ HTTP requests. Ví dụ synthetic probe kiểm tra một endpoint theo chu kỳ:

```text
Target: 99.9% các khoảng thời gian quan sát có dịch vụ sẵn sàng
Window: 30 ngày trượt
Signal: synthetic probe do nhóm vận hành định nghĩa
Rule: kiểm tra nào được coi là đạt, và làm gì khi probe không trả kết quả
```

### 10.1. Uptime budget minh họa

30 ngày có:

\[
30 \times 24 \times 60 = 43\,200 \text{ phút}.
\]

Với phần được phép không đạt `0.001`:

\[
BudgetDowntime = 43\,200 \times 0.001
= 43.2 \text{ phút}
= 43 \text{ phút }12 \text{ giây}.
\]

Đây là budget **thời lượng downtime** theo giả định quan sát liên tục và định nghĩa đầy đủ. Nó **không phụ thuộc** việc trong 43 phút có 10 requests hay 10 triệu requests.

### 10.2. Probe sampling không tự bằng thời lượng chính xác

Nếu dùng một gauge 0/1 như `probe_success`, query:

```promql
avg_over_time(
  probe_success{
    job="synthetic-checkout",
    environment="prod"
  }[30d]
)
```

cho **trung bình các samples 0/1 có mặt trong window**, không mặc định là tỷ lệ thời gian hoạt động chính xác. Nó chỉ xấp xỉ uptime thời gian khi:

- Probe chạy đều theo lịch.
- Mỗi sample có cùng trọng số thời gian.
- Những lần không scrape/ingest **không bị âm thầm bỏ qua như thời gian healthy**.
- Phạm vi probe và định nghĩa “thành công” phù hợp trải nghiệm muốn đo.

Nếu mất telemetry một ngày, `avg_over_time` có thể vẫn rất cao trên samples còn lại. Đừng lấy giá trị đó chứng minh đạt SLO 30d. Để tính uptime nghiêm ngặt, cần logic xác định độ bao phủ và cách phân bổ downtime/unknown trong các time buckets, có thể dùng hệ thống SLO/nguồn tổng hợp chuyên dụng.

### 10.3. Cửa sổ tháng lịch làm ngân sách downtime thay đổi

Với `99.9%`:

| Cửa sổ lịch UTC | Phút toàn kỳ | Budget downtime |
| --- | ---: | ---: |
| Tháng có 28 ngày | 40.320 | 40,32 phút |
| Tháng có 30 ngày | 43.200 | 43,2 phút |
| Tháng có 31 ngày | 44.640 | 44,64 phút |

Nếu hợp đồng dùng tháng lịch theo một timezone khác UTC, phải định nghĩa **ranh giới kỳ chính xác**, đặc biệt ở những nơi có daylight saving time. Không hiển thị budget cố định “43,2 phút/tháng” khi tháng có 28 hoặc 31 ngày.

### 10.4. Một dashboard có thể có hai SLO khác loại

| SLO | Đơn vị budget | Công thức cơ bản |
| --- | --- | --- |
| HTTP success 99,9% / 30d | Bad requests | `0.001 × eligible requests` |
| Synthetic uptime 99,9% / 30d | Giây hoặc phút không sẵn sàng | `0.001 × eligible observation duration` |

Đặt **hai panel riêng** và mô tả measurement model. Một panel “Budget remaining” không ghi đơn vị/cửa sổ là thiết kế nguy hiểm vì người trực không biết **150 requests** hay **15 phút** còn lại.

## 11. Chọn visualization cho từng câu hỏi SLO

Grafana có nhiều cách hiển thị, nhưng chọn loại panel phải dựa trên **cấu trúc dữ liệu và quyết định của người đọc**.

| Câu hỏi | Visualization thường phù hợp | Field/đơn vị/nhãn cần có |
| --- | --- | --- |
| SLI đã đạt SLO trong 30d chưa? | **Stat** + ngưỡng mục tiêu | SLI rolling 30d %, as-of time |
| Diễn biến SLI trong vài giờ? | **Time series** | Success/error fraction với rate window ngắn |
| SLO target nằm ở mức nào? | **Reference line/threshold** trên Time series hoặc Stat mô tả rõ | Target `0.999`, cùng thang SLI |
| Bao nhiêu budget đã tiêu? | **Gauge** hoặc **Bar gauge**, kèm số | Budget consumed 0–1 (cho phép trên 100%) |
| Bao nhiêu budget còn? | **Stat** và **Table** | Remaining ratio và remaining bad events |
| Service nào gần hết budget? | **Table** sắp theo consumed/remaining | service, objective, window, values, freshness |
| Burn rate nào đang tăng? | **Time series** nhiều windows | 5m/1h/6h và unit `x` |
| Lỗi liên hệ với thay đổi nào? | Time series + **Annotations list** | Deploy/rollback, đúng event time |
| Đối tượng nào có latency SLI dưới mục tiêu? | **Table / Time series** | Latency-good fraction và threshold ≤500 ms |

### 11.1. Một bố cục dashboard SLO mẫu

```text
Dashboard: Checkout SLO — Production
As-of evaluation: [timestamp UTC]
Reporting window: 30d rolling (không phụ thuộc dashboard picker)

┌──────────────────┬──────────────────┬────────────────────┐
│ SLI 30d          │ SLO target       │ Budget remaining   │
│ 99.915%          │ 99.900%          │ 150 bad requests   │
└──────────────────┴──────────────────┴────────────────────┘

┌─────────────────────────┬───────────────────────────────┐
│ 5xx ratio — 5m rolling │ Burn rate — 5m / 1h          │
│ Time series             │ Time series; unit x           │
├─────────────────────────┼───────────────────────────────┤
│ RPS & 5xx/s             │ p95 latency — 5m             │
└─────────────────────────┴───────────────────────────────┘

┌─────────────────────────────────────────────────────────┐
│ Table: SLI/budget theo service và latency SLI            │
├─────────────────────────────────────────────────────────┤
│ Annotations: deploy, rollback, maintenance              │
└─────────────────────────────────────────────────────────┘
```

Các con số trong bố cục là bộ dữ liệu mẫu ở mục 4. **Ghi rõ query evaluation timestamp và dữ liệu thật** trong dashboard triển khai. Nếu không có telemetry, không để một Stat hiển thị giá trị cũ như “hiện tại”.

### 11.2. Stat: một số nhưng không được mất định nghĩa

Đối với SLI 30d:

- Query **Instant** để lấy một giá trị hiện tại cho một service.
- Title: `Checkout success SLI — rolling 30d`.
- Unit: **Percent (0.0–1.0)** cho raw 0.99915.
- Description: định nghĩa eligible/bad, source, as-of timestamp, SLO target.
- Thresholds dùng raw `0.999` nếu đúng thang 0–1.
- Hiển thị **No data** khi không đủ denominator hoặc source lỗi, không chọn “No value = 100%”.

Stat không phải biểu đồ lịch sử. Nếu một người hỏi “đã xảy ra lúc nào?”, cần link tới Time series hoặc Explore với time range rõ.

### 11.3. Time series: so mức lỗi với thời gian

Một Time series SLI/error fraction giúp nhận biết spike và biến động quanh deploy. Cần:

- Giữ **unit nhất quán** trên cùng trục Y.
- Hiển thị thời gian theo timezone rõ.
- Legend giải thích service/region và **window rate**.
- Nếu nhiều series có SLO khác nhau, không đặt một đường target chung sai.
- Khi đổi time picker, ghi ảnh hưởng tới step và macro `$__rate_interval`.
- Khi muốn so SLI 5 phút với 30d, có thể dùng hai panels riêng để người dùng không hiểu hai đường như cùng tính chất thời gian.

**Không đặt cả success SLI (%) và burn rate (x) lên cùng trục mà không ghi unit và thang**, vì màu/đường ngang có thể khiến người đọc so sai.

### 11.4. Gauge/Bar gauge: mô tả mức tiêu budget

Một Gauge “Budget consumed — rolling 30d” có thể đặt:

```text
Raw value: 0.85
Unit: Percent (0.0–1.0)
Min: 0
Max: 1
Display: 85%
```

Khi tiêu 180%, raw = 1.8. Gauge có giới hạn 0–1 có thể trông như đã đầy ở 100%, nhưng **không diễn giải “chỉ vừa hết”**; cần hiển thị raw/formatted 180% bằng Stat/Table kèm số vượt. Không dùng Gauge để che mức độ vượt budget.

Nếu mục tiêu là so các services có SLO khác nhau, **budget consumed ratio** là đại lượng có thể đặt chung về thang phần ngân sách, nhưng vẫn nên có cột **SLO target** và **eligible event volume** để tránh kết luận thiếu ngữ cảnh.

### 11.5. Table: kiểm tra được cả số và phạm vi

Bảng vận hành có thể gồm:

| Cột | Ví dụ checkout | Vì sao quan trọng |
| --- | --- | --- |
| Service | checkout | Định danh |
| Environment | prod | Không trộn lab/staging |
| SLI target | 99,9% | Biết thang mục tiêu |
| Observed SLI | 99,915% | Tuân thủ hiện tại |
| Window | 30d rolling | Không nhầm tháng lịch |
| Eligible | 1.000.000 requests | Độ lớn mẫu số |
| Bad | 850 requests | Mức lỗi thực |
| Budget allowed | 1.000 requests | Cơ sở budget |
| Budget remaining | 150 requests | Khả năng còn lại |
| Budget consumed | 85% | Mức sử dụng |
| Freshness | Có dữ liệu tới mốc kiểm tra | Tránh dùng số cũ |

Không dùng **Mean** các dòng để tính SLO toàn dịch vụ hoặc toàn hệ thống khi mỗi dòng có eligible volume khác nhau; phải aggregate numerator/denominator theo grain và quyền hợp lệ tại nguồn.

### 11.6. Màu sắc, ngưỡng và số chữ

- Màu đỏ ở budget consumed ≥100% có ý nghĩa “vượt phần được phép” nếu dữ liệu hợp lệ.
- Màu xanh ở SLI ≥SLO phản ánh tình trạng **của cửa sổ được chọn**, không nói rằng hiện tại không có outage.
- Với p95 duration, raw unit seconds phải dùng threshold `0.5` nếu ngưỡng là 500 ms.
- Với error fraction raw 0–1, 0.1% phải là `0.001`, không phải `0.1`.
- Dùng chữ **“không có dữ liệu”**, **“chưa đủ traffic”**, **“đã vượt ngân sách”** làm tín hiệu cùng với màu; không dựa vào màu duy nhất.

## 12. Cửa sổ và biến Grafana: tự động hóa nhưng không mất nghĩa

### 12.1. `$__rate_interval` không phải cửa sổ SLO

Trong Prometheus data source, Grafana cung cấp `$__rate_interval` để hỗ trợ chọn rate window dựa trên interval/scrape settings. Nó phù hợp với một số biểu đồ vận hành nhưng **không phải “độ dài của SLO period”**. Cửa sổ SLO cần được khai báo rõ theo hợp đồng: `30d rolling` hoặc calendar month.

### 12.2. `$__range` rất tiện nhưng nguy hiểm khi đặt tên

Một query:

```promql
sum(
  increase(
    http_requests_total{
      environment="prod",
      service="checkout"
    }[$__range]
  )
)
```

sẽ tính lượng tăng trên **độ dài dashboard time range** được nội suy, khi datasource hỗ trợ macro. Nó có thể phù hợp với panel `“Requests in selected time range”`, nhưng **không luôn là 30d rolling** nếu người dùng đổi picker sang 1h.

Muốn báo cáo **SLO 30d bất biến khi đổi dashboard picker**, dùng query/rule có window 30d rõ ràng; nếu mục tiêu là phân tích tùy khoảng chọn, title phải nêu “selected range” và không gọi đó là kỳ SLO chính thức.

### 12.3. Timezone và Absolute From–To cho báo cáo lịch

Một kỳ calendar month phải ghi:

```text
SLO: Checkout availability 99.9%
Reporting period: 2026-11-01T00:00:00Z
                 to 2026-12-01T00:00:00Z (exclusive)
Evaluation / report generated: [timestamp thực]
Eligible events: [định nghĩa + số thực đo]
Bad events: [định nghĩa + số thực đo]
Data source(s): [UID + phạm vi]
```

Time picker của người xem có thể dùng timezone địa phương, nhưng **tập events thuộc kỳ** cần được xác định theo timezone/reporting calendar chính thức. Một khoảng từ 00:00 tại Việt Nam và 00:00 UTC không cùng mốc; không thay đổi kỳ tính chỉ để biểu đồ trông trùng ca trực.

### 12.4. Dashboard variables và quyền lọc

Các variables như `environment`, `service`, `region` giúp dùng một dashboard cho nhiều phạm vi, nhưng:

- Mỗi chỉ số SLI/SLO/budget phải nhận **cùng tập biến đã nội suy** ở tử và mẫu.
- Một lựa chọn **All services** có thể trả nhiều series; không tự aggregate thành một SLO thống nhất nếu mỗi service có target khác.
- Nếu SLO của mỗi service được định nghĩa riêng, đừng dựa vào biến chọn `service` nhưng vẫn dùng hằng SLO mục tiêu cũ.
- Link sang Explore/Loki/Tempo phải giữ service/environment/time window đúng với hàng/điểm vừa chọn.
- Variables không thay thế authorization ở Prometheus/Loki/Tempo hoặc Grafana tổ chức.

### 12.5. Counter resets và scrape gaps không được sửa bằng định dạng

Với counters, `rate` và `increase` cần được áp đúng trên từng series trước aggregation để xử lý resets. Nếu scrape gaps dài, query có thể rỗng hoặc thay đổi độ tin cậy. **Field options: No value = 0** chỉ đổi cách hiển thị, không khôi phục measurements bị mất.

Khi trình bày số budget, một khoảng thiếu data source không nên được xem là “không tiêu ngân sách”; cần đo sự thiếu telemetry và chọn chính sách báo cáo/alert phù hợp.

## 13. Drilldown từ SLO tới nguyên nhân khả dĩ

Một dashboard SLO chỉ cho thấy **mức độ đáp ứng mục tiêu** và tốc độ xấu đi. Khi burn rate tăng, người trực cần liên kết tới bằng chứng của đúng service/time/tenant.

### 13.1. Luồng điều tra

```mermaid
flowchart TD
    A["SLI 30d + budget remaining"] --> B{"Budget thấp hoặc burn nhanh?"}
    B -->|Có| C["5xx ratio 5m + 1h / RPS"]
    B -->|Không| D["Xem latency SLI và các signals bổ sung"]
    C --> E["Chọn service, route, region, time window"]
    D --> E
    E --> F["Explore Prometheus: raw counters và labels"]
    F --> G["Explore Loki: logs trong cùng thời gian"]
    G --> H{"Có trace_id thực?"}
    H -->|Có| I["Tempo: xem request/span và dependency"]
    H -->|Không| J["Điều tra logs, metrics và instrumentation"]
    I --> K["Đối chiếu deployment, annotations, runbook"]
    J --> K
    K --> L["Ghi giả thuyết + bằng chứng + trạng thái"]
```

### 13.2. Từ Time series tới Explore Prometheus

Khi một điểm burn 5m cao ở 09:12:

1. Mở đúng **service/environment/region**, ghi timestamp và khoảng time picker.
2. Kiểm tra **eligible requests/s** và **bad requests/s** cùng cửa sổ.
3. Xem query đã nội suy để xác minh `status=~"5.."`, route filters và labels.
4. Kiểm tra target scrape/retention và sample freshness; nếu thiếu mẫu, đánh dấu kết quả không đủ tin cậy.
5. Xác minh SLO 30d và budget của một **mốc evaluation xác định**, không chỉ đọc một Stat đã giảm từ range query.

Nên thiết kế Data link hoặc Panel link có tên rõ như `“Mở metrics trong Explore”`, giữ time range và filters khi tính năng của phiên bản hỗ trợ.

### 13.3. Từ metrics tới Loki

Query LogQL minh họa:

```logql
{service_name="checkout", environment="prod"} |= "timeout"
```

Đây là tìm **log lines chứa timeout**, không phải nguồn tự động tính SLI HTTP. Khi dùng link sang Loki, phải ánh xạ `service` trong Prometheus sang `service_name` nếu instrumentation của Loki đặt label khác, giữ nguồn/tenant/Time đúng và kiểm tra ingest delay, line limit.

Một đợt 5xx tăng có thể xảy ra mà không có logs tương ứng do sampling, log level, crash trước khi ghi hoặc source bị lỗi. Không coi `No logs` là chứng minh `No HTTP errors`.

### 13.4. Từ Loki tới Tempo

Nếu một log có `trace_id` hợp lệ, mở trace bằng tính năng linked traces/derived fields/data link được Grafana/Loki/Tempo hỗ trợ. Một tìm kiếm TraceQL minh họa:

```traceql
{ resource.service.name = "checkout" }
```

TraceQL này tìm traces của service, **không mở một Trace ID cụ thể**. Để xem waterfall một request, cần đúng trace identifier do nguồn cung cấp, data source UID/tenant và thời gian. Traces có thể sampled; một span duration 2 s **không** đồng nghĩa p95 của toàn service là 2 s.

### 13.5. Annotations: mốc thay đổi không phải bằng chứng nhân quả

Đặt annotations deploy, rollback, maintenance cạnh Time series của burn rate/5xx/p95 giúp người trực so thời điểm. Ví dụ:

```text
09:05  Deploy checkout v2.4.1
09:12  5xx rate và burn rate tăng
09:18  Rollback completed
09:23  5xx rate giảm
```

Thứ tự này **gợi ý điều cần kiểm tra**, chưa chứng minh deploy gây lỗi. Cần xác minh:

- Query time windows và metric freshness có khiến đường tăng/giảm trễ mốc hay không.
- Cùng service/region/route và bản release liên quan hay không.
- Có logs/traces/dependency metrics hỗ trợ giả thuyết không.
- Có thay đổi khác đồng thời như traffic spike, network disruption hay database maintenance không.

### 13.6. Link phải giữ cửa sổ sự cố và cửa sổ SLO riêng

Một link từ điểm burn tại 09:12 nên mở **khoảng điều tra quanh 09:12**, chẳng hạn 09:00–09:30 UTC, không gửi cả 30 ngày logs thô một cách máy móc. Tuy nhiên Stat SLI của kỳ vẫn phải ghi cửa sổ tuân thủ **rolling 30d as of timestamp**, không vì link điều tra hẹp mà đổi định nghĩa ngân sách.

Thực tế cần hai lớp thời gian:

- **Incident evidence window:** khoảng ngắn bao sự kiện để xem metrics/logs/traces.
- **SLO accounting window:** 30d rolling hoặc calendar month dùng tính budget.

Nếu một liên kết chỉ giữ một lớp, cần mô tả rõ lớp còn lại và mốc tham chiếu.

## 14. No data, traffic thấp và sai lệch nguồn

### 14.1. Phân biệt bốn trạng thái

| Trạng thái | Ví dụ | Cách trình bày hợp lý |
| --- | --- | --- |
| **SLI đo được và đạt** | 1M eligible, 850 bad, target 99.9% | 99.915%, budget còn 15% |
| **SLI đo được nhưng vi phạm** | 500k eligible, 900 bad, target 99.9% | 99.82%, đã tiêu 180% budget |
| **No eligible traffic** | Total events = 0 | N/A/No traffic, không tự là 100% |
| **Telemetry thiếu/lỗi** | Prometheus timeout, scrape gap, thiếu series | Unknown/No data hoặc cảnh báo dữ liệu thiếu |

Trong Grafana, giá trị null, NaN, ±Inf, Query error và empty series cần được xử lý theo ngữ nghĩa, không đơn giản đặt **No value = 0%** hoặc **No value = 100%** để dashboard trông đầy.

### 14.2. Counter lỗi không có series khi chưa từng có 5xx

Một số hệ thống chỉ xuất series `status="500"` sau khi thực tế xuất hiện mã đó. Nếu service không có 5xx, query `sum(rate(...{status=~"5.."}))` có thể trả **empty vector**, dù total requests vẫn được đo.

Về mặt nghiệp vụ, có thể muốn hiển thị 0 bad events khi **instrumentation bảo đảm đủ các response codes và không mất dữ liệu**. Khi đó cần một chính sách có kiểm chứng để tạo zero series khớp service, hoặc dùng một metric good/bad được instrument đầy đủ.

Ví dụ một cách fallback PromQL **chỉ khi đã xác nhận điều kiện nguồn**:

```promql
(
  sum by (service) (
    rate(http_requests_total{environment="prod",status=~"5.."}[5m])
  )
)
or on (service)
(
  0 *
  sum by (service) (
    rate(http_requests_total{environment="prod"}[5m])
  )
)
```

Vế bên phải tạo zero mang nhãn service từ denominator **khi denominator có series**. Nhưng fallback không tự chứng minh metric total đã thu đủ requests hay target đang hoạt động. **Không triển khai đại trà `or vector(0)`**, vì zero không có đúng nhãn có thể không match, hoặc che lỗi mất nguồn telemetry.

### 14.3. Zero denominator

Với eligible `0`, phép chia `0/0` không xác định. Hành vi của query/visualization với NaN/Inf tùy nguồn và kiểu field; mục tiêu sản phẩm nên là:

```text
Eligible 0 trong window:
  SLI                = N/A (not enough traffic)
  BudgetAllowed      = 0 events theo công thức
  BudgetConsumed     = N/A nếu mẫu số budget = 0
  BurnRate           = N/A nếu không có denominator
```

**Không ép budget consumed 0%** khi không có requests; người đọc có thể hiểu sai rằng có hoạt động đầy đủ nhưng không tiêu lỗi.

### 14.4. Traffic thấp và threshold

Một request lỗi trong một cửa sổ có 2 requests tạo **50% error fraction**, burn 500x với SLO 99,9%. Con số đúng với tỷ lệ mẫu đó nhưng **độ ổn định thống kê thấp**; cảnh báo có thể cần điều kiện eligible traffic tối thiểu hoặc kiểm tra theo cửa sổ dài/short phối hợp.

Ngược lại, traffic cao sẽ đốt nhiều **số events ngân sách thực** dù burn ratio giống traffic thấp. Vì vậy Time series burn cần một panel/tooltip **eligible requests** và cần chính sách alert được xác định trước.

### 14.5. Counter resets, labels đổi và dữ liệu bị trùng

Một SLI 30d có thể sai do:

- Tổng hợp raw counters trước `rate/increase` gây sai khi pods restart.
- Metric đổi tên `status` thành `code` giữa kỳ khiến mất một phần traffic.
- Request được đo ở cả ingress và app rồi cộng lẫn, gây double count.
- Tách service thành nhiều tên theo deployment làm đổi grain giữa kỳ.
- Query trộn synthetic health checks và user requests.
- Counter sample bị mất khi remote write/ngắt network.
- Chọn `sum by(route)` ở tử nhưng `sum by(service)` ở mẫu.
- Không kiểm soát retention đủ 30d hoặc recording rule đổi định nghĩa.

Trước khi kết luận SLO có vi phạm thực sự, đối chiếu **dữ liệu nguồn, hợp đồng metrics, lịch sử thay đổi instrumentation và độ bao phủ**.

### 14.6. Metric `up` không thay thế SLI người dùng

Prometheus metric `up` đo **việc scrape target thành công** (theo nguồn Prometheus), không trực tiếp đo request success đối với người dùng. `up=1` không bảo đảm checkout trả HTTP đúng; `up=0` có thể là exporter/collector không truy cập được chứ không chứng minh toàn dịch vụ đã downtime. Dùng `up` như tín hiệu **freshness/telemetry**, không tự biến nó thành availability SLI nếu SLO không được định nghĩa theo scrape.

## 15. Bảo trì, alerting và provisioning dashboard SLO

### 15.1. Cửa sổ loại trừ phải nằm trong hợp đồng

Một số tổ chức có quy tắc riêng về bảo trì đã công bố, sự kiện bất khả kháng hay traffic nội bộ. **Không âm thầm loại bỏ các sự kiện xấu** chỉ vì có annotation “maintenance”.

Nếu SLO loại trừ một loại traffic/khoảng thời gian, phải có:

1. Định nghĩa loại trừ được phê duyệt.
2. Dữ liệu nguồn đủ phân biệt eligible/non-eligible và thời điểm.
3. Query hoặc pipeline tính số liệu áp dụng quy tắc nhất quán cho good/bad/total.
4. Audit/provenance của thay đổi quy tắc.
5. Ghi chú rõ ràng trên báo cáo.

Annotation đánh dấu bảo trì là **ngữ cảnh**, không phải một lệnh tự động sửa denominator.

### 15.2. Alert rule cần kiểm tra riêng

| Thành phần | Dashboard | Grafana-managed alert rule |
| --- | --- | --- |
| Evaluation timestamp | Time picker/Instant query | Theo lịch đánh giá của rule |
| Query / expressions | Panel query/transformations | Rule queries và server-side expressions |
| No-data policy | Hiển thị N/A hoặc No data | Trạng thái xử lý No Data/error được cấu hình |
| Threshold | Visual thresholds/colors | Điều kiện cảnh báo thực |
| Labels | Legend/series/variables | Rule instance labels, routing |
| Thông báo | Người đang xem | Contact points/notification policies được cấp phép |

Nếu burn rate vượt ngưỡng trên panel nhưng không có notification, không mặc định Grafana bị hỏng. Cần xem **alert rule có tồn tại, dùng cùng query/cửa sổ/mục tiêu và đang evaluation hay không**, cùng quy tắc pending period, no-data handling và notification routing.

### 15.3. Provisioning và thay đổi Grafana version

Một dashboard SLO được quản lý bằng JSON/provisioning có thể mất chính xác khi chuyển môi trường dù import thành công:

| Thành phần | Kiểm tra sau import/provision |
| --- | --- |
| Data source UID | Prometheus/Loki/Tempo đích đúng tenant/environment |
| Metric names/labels | Counter và histogram schema trùng định nghĩa |
| PromQL macro | `$__rate_interval`, `$__range` nội suy như mong muốn |
| Cửa sổ SLO | 30d rolling hay calendar, không tự đổi |
| SLO target | 99,9% hay 99,95% theo từng service |
| Unit raw/formatter | 0–1 vs 0–100, seconds vs ms, x vs percent |
| Ref IDs và expressions | Trường đầu vào/đầu ra còn đúng |
| Thresholds và overrides | Thang raw và labels vẫn nhất quán |
| Alert rules | Được quản lý ở tầng rule riêng, không giả định đi theo dashboard |
| Data links/permissions | Người xem drilldown được tới nguồn phù hợp |
| Data retention và freshness | Có đủ 30 ngày và không mất sample |

Sau deploy, chạy **một bộ số đối chứng** như mục 4 và đối chiếu kết quả trong Explore. Đừng chỉ kiểm tra dashboard mở được và các Stat đều màu xanh.

### 15.4. Quyền và phạm vi SLO

Các biến `service`, `tenant` hoặc `environment` trên dashboard chỉ làm thuận tiện điều hướng; chúng **không thay thế** quyền truy cập được thực thi bởi data source/backend. Không công khai metrics có thể tiết lộ traffic khách hàng, tỷ lệ lỗi tenant hay query chứa định danh nhạy cảm cho những người không có quyền.

Một SLO tổ chức phải có **owner** và nguồn dữ liệu đủ tin cậy. Khi thay đổi mục tiêu từ 99,9% sang 99,95%, các historical comparisons phải ghi mục tiêu nào áp dụng tại thời điểm nào, không tô lại toàn bộ lịch sử bằng target mới mà không có chú thích.

### 15.5. Báo cáo phải lưu đủ dữ liệu tái hiện

Với một kết luận “checkout đạt/không đạt SLO 30d”, bản ghi tối thiểu:

```text
SLI name             : Checkout HTTP success
Eligible events      : User HTTP responses, defined scope
Bad events           : Eligible responses with 5xx
SLO objective        : 99.9%
Window type          : Rolling 30d
Evaluation as-of     : [ISO 8601 UTC timestamp]
Source               : [Prometheus UID / recording rule]
Selectors            : [service=checkout, environment=prod, ...]
Eligible count       : [measured]
Bad count            : [measured]
SLI observed         : [calculated]
Budget allowed       : [calculated]
Budget spent         : [measured]
Budget remaining     : [calculated, may be negative]
Burn windows         : [5m, 1h, 30m, 6h if configured]
Data quality         : [coverage, sample freshness, known gaps]
Owner/next action    : [team and investigation reference]
```

Không ghi credentials/secret vào report hoặc URL chia sẻ. Với dữ liệu chưa có thực, để **NOT_VERIFIED**; không điền số giả định như thể đọc từ production.

## 16. Kịch bản điều tra: SLO 30 ngày vẫn đạt nhưng burn rate tăng mạnh

**Giả định trong lab:** checkout production có SLO availability 99,9% trên 30 ngày trượt. Vào đầu ca trực, dashboard thể hiện:

| Chỉ số SLO (as of 09:00 UTC) | Giá trị |
| --- | ---: |
| Eligible requests trong 30d | 1.000.000 |
| Bad 5xx requests trong 30d | 850 |
| SLI 30d | 99,915% |
| SLO target | 99,9% |
| Budget allowed | 1.000 bad requests |
| Budget spent | 850 |
| Budget remaining | 150 |
| Budget consumed | 85% |

Theo số liệu này, SLO 30 ngày **chưa bị vi phạm tại 09:00**, nhưng ngân sách còn rất ít. Người trực không nên kết luận tình trạng hiện tại là an toàn chỉ vì Stat còn màu xanh.

### 16.1. Mốc sự kiện và cửa sổ ngắn

Annotations giả định:

```text
09:05 — Deploy checkout v2.4.1 started
09:08 — Deploy completed
09:12 — HTTP 5xx ratio tăng
09:18 — Rollback completed
09:24 — Kiểm tra hồi phục
```

Tại 09:15, dashboard vận hành ghi nhận số minh họa:

| Metric / query window | Giá trị | Diễn giải |
| --- | ---: | --- |
| 5xx fraction / 5m | 1,8% | Tỷ lệ lỗi trong cửa sổ ngắn |
| Burn rate / 5m | 18x | `1.8% / 0.1%` |
| 5xx fraction / 1h | 1,5% | Tỷ lệ lỗi trong cửa sổ dài hơn |
| Burn rate / 1h | 15x | `1.5% / 0.1%` |
| SLI 30d at 09:00 | 99,915% | Snapshot trước diễn biến, **không còn là trạng thái as-of 09:15** |

Nếu policy dùng cặp **1h/5m cùng vượt 14.4x**, hai số burn rate 15x và 18x đáp ứng **điều kiện số học của ví dụ**, với điều kiện dữ liệu đầy đủ, đánh giá cùng mốc, cùng labels và rule thực tế đã được cấu hình. Không khẳng định đã có notification nếu chưa kiểm tra alert rule và routing.

### 16.2. Vì sao 30d còn đạt mà tình trạng vẫn nghiêm trọng?

SLI 30d phản ánh **toàn population đã quan sát** qua 30 ngày. Nó thay đổi chậm nếu đã có nhiều requests tốt. Burn 5m/1h phản ánh **tỷ lệ lỗi gần đây cao hơn mức cho phép nhiều lần**, cảnh báo nguy cơ sớm tiêu hết budget nếu tiếp diễn.

Đối với **event-based budget**, số lỗi còn 150 ở mốc 09:00 **không được giữ nguyên** khi traffic tăng. Tại 09:15, phải truy vấn lại **eligible/bad counts 30d tại 09:15** để tính budget remaining as-of mới; không lấy burn 18x rồi tự trừ một lượng “phút ngân sách” như thể SLO request-based là uptime budget.

### 16.3. Điều tra theo thứ tự đúng

1. Ghi as-of timestamps của các Stat. Tránh nhầm ngân sách tại 09:00 với burn ở 09:15.
2. Xác minh PromQL 5xx numerator và denominator cùng service, prod, 5m/1h windows.
3. Xem RPS/eligible count để đánh giá độ lớn traffic trong lúc burn tăng.
4. Đối chiếu annotation deploy và time range trên Grafana; không suy ngay quan hệ nhân quả.
5. Mở Loki logs checkout trong khoảng 09:00–09:30 UTC, xác minh số log errors/trace IDs và ingest delay.
6. Nếu có trace ID thật, mở Tempo xem các spans và dependency calls.
7. So metrics giữa checkout với inventory/payment (nếu cùng hệ thống phụ thuộc) để xem lỗi cục bộ hay lan rộng.
8. Nếu được phép, mở runbook/incident management; tuân thủ quy trình on-call và thay đổi sản xuất.
9. Sau rollback, theo dõi **burn rate ngắn và dài**, SLI 30d as-of mới và budget còn lại.
10. Ghi rõ những gì đã quan sát và giả thuyết nào chưa xác minh.

### 16.4. Kết luận có căn cứ

Có thể viết:

> “Checkout đạt SLO 30d tại mốc 09:00 với SLI 99,915% và còn 150 bad requests trong budget. Sau deploy, các cửa sổ 5m và 1h tại 09:15 cho burn rate tương ứng 18x và 15x, thể hiện tốc độ lỗi cao so với mức cho phép. Cần xác minh dữ liệu tại mốc hiện tại, logs/traces và tình trạng sau rollback trước khi kết luận nguyên nhân.”

Không nên viết:

> “SLO đang đạt, vậy hệ thống không có sự cố” hoặc “Deploy chắc chắn gây ra mọi lỗi vì annotation nằm ngay trước spike”.

**SLI/SLO cho quyết định mức độ rủi ro, còn logs/traces và quá trình đối chiếu cung cấp bằng chứng kỹ thuật về nguyên nhân.**

## 17. Checklist chẩn đoán dashboard SLO

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
| --- | --- | --- |
| Stat hiện 99,99% dù 5xx đang tăng | SLI 30d làm trơn sự cố ngắn | Mở 5m/1h error fraction và burn rate |
| Đổi time picker 1h làm “SLO 30d” thay đổi | Query đang dùng `$__range` hoặc Reduce range không đúng | Xem PromQL và evaluation mode |
| SLO của payment hiển thị giống checkout | Mục tiêu hard-code 99.9% cho mọi service | Kiểm tra target theo service |
| Budget remaining hiển thị âm | Đã tiêu vượt budget hoặc phép tính sai | So eligible, bad, objective bằng tay |
| Gauge đầy 100% nhưng bảng ghi 180% | Gauge bị giới hạn Max=1 | Giữ Stat/Table hiển thị mức vượt |
| Error budget ghi 43,2 phút nhưng SLO tính HTTP requests | Nhầm time-based và event-based budget | Xác định denominator và đơn vị budget |
| Error fraction là 5% nhưng SLI thành 0,95% | Lẫn 0–1 và 0–100 / Unit sai | Inspect raw value và formatter |
| Burn 14.4 hiển thị như 1.440% | Đặt Percent unit thay vì multiple x | Dùng unit multiple và ngưỡng đúng |
| `rate` trả No data khi zoom | Rate window quá ngắn hoặc scrape gaps | Xem `$__rate_interval`, scrape interval |
| Counter giảm sau restart và budget âm bất thường | Cộng counter raw trước rate/increase | Áp increase/rate theo series rồi aggregate |
| Service không có 5xx bị mất trong Table | Bad series chưa tồn tại, vector matching rỗng | Kiểm tra status series và policy zero fallback |
| Service mất SLI khi total events = 0 | Denominator bằng 0 | Hiển thị No eligible traffic / N/A |
| Stat vẫn có số sau collector outage | Last not null chọn mẫu cũ | Kiểm tra sample freshness và scrape status |
| Budget 30d có số dù Prometheus chỉ giữ 15d | Dữ liệu không phủ đủ cửa sổ | Kiểm tra retention, historical coverage |
| 5xx ratio của một route thấp lạ thường | Tử lọc route, mẫu không lọc | Đối chiếu selectors và grain |
| Latency SLI không có dữ liệu | Histogram thiếu bucket `le="0.5"` | Kiểm tra buckets thực và unit seconds |
| p95 thấp nhưng latency SLO 99% vi phạm | Nhầm p95 với tỷ lệ good requests | Đo bucket ≤500 ms / count |
| SLO toàn tổ chức quá thấp/cao | Mean percentages các service | Tổng numerator/denominator khi hợp đồng cho phép |
| Burn rate cao khi RPS cực thấp | Mẫu số ít, dữ liệu biến động | Xem eligible count, long/short windows |
| Alert không firing dù burn vượt màu đỏ | Panel threshold khác alert rule | Đọc rule query/eval/no-data/notification |
| Sau import SLI đổi đột ngột | Data source UID/label/schema/window khác | Compare Explore input và file cấu hình thật |
| Link Loki/Tempo mở sai khoảng lỗi | Không giữ time range/label mapping | Xem link thực, URL/time picker nguồn đích |
| Ngân sách “được làm mới” khi sang đầu tháng | Báo cáo calendar month nhưng panel ghi rolling 30d | So reporting period và mốc ranh giới |
| SLO 100% khi datasource trống | No value/zero fallback che mất data gap | Kiểm tra raw series, Query Inspector và nguồn |

### 17.1. Quy trình gỡ lỗi theo lớp

**Lớp 1 — Hợp đồng SLI:** eligible, good/bad, target, grain, exceptions và ai sở hữu metric.

**Lớp 2 — Cửa sổ:** rolling hay calendar, From–To, evaluation as-of, query step và rate window.

**Lớp 3 — Nguồn:** counter/histogram labels, scrape quality, retention, missing series, status values.

**Lớp 4 — Phép tính:** numerator/denominator, matching, zero, budget allowed/spent/remaining, weighted ratio.

**Lớp 5 — Grafana:** Instant/Range, transform/expressions, field types, Unit/threshold, panel title/description.

**Lớp 6 — Vận hành:** burn alerts, annotations, link drilldown, alert routing, permissions, provisioning.

Nếu Lớp 1 chưa rõ eligible events, **không bắt đầu bằng chỉnh màu threshold**. Nếu Lớp 2 sai cửa sổ, một phép chia chính xác vẫn không trả lời được yêu cầu SLO.

### 17.2. Bảng kiểm số liệu sau Join/Transform

Khi Table dùng queries A (total), B (bad), C (target) và transformations:

| Bước | Điều kiện đầu vào | Kiểm tra đầu ra |
| --- | --- | --- |
| A/B Instant | Cùng evaluation timestamp và window, một row/service | Eligible và Bad đúng labels |
| Join by service | Mỗi service duy nhất trong phạm vi | Không trộn lab/prod, không nhân hàng |
| Attach SLO target | SLO của đúng service | Payment dùng 99,95% thay vì 99,9% |
| Calculate SLI | Eligible >0 | `1-Bad/Eligible` đúng số |
| Calculate budget | Target đúng thang 0–1 | Allowed = Eligible × (1-Target) |
| Calculate remaining | Allowed và Bad cùng grain | Remaining có thể âm |
| Organize fields | Fields cần tính đã được dùng | Units, labels, link IDs còn đúng |
| Sort/Limit | Field budget consumed kiểu Number | Sort trước Limit để đúng Top N |

Một cách đơn giản hơn là **tính số liệu SLO tại nguồn** và để Table chỉ trình bày. Đừng thêm nhiều transformations làm khó truy vết khi có recording rule/bảng tổng hợp hợp lệ sẵn.

## 18. Bài thực hành: xây dashboard SLI/SLO/error budget trong Grafana

### Mục tiêu và chuẩn bị

Trong một **Grafana lab** được phép, xây một dashboard cho checkout có:

- Stat **SLI HTTP success — rolling 30d**, target `99.9%`.
- Stat **Budget remaining — rolling 30d** (số bad requests và tỷ lệ).
- Time series **5xx fraction — 5m** và **Burn rates — 5m, 1h**.
- Table kiểm tra eligible/bad/allowed/spent/remaining cho ít nhất hai services.
- Nếu có histogram, panel **Latency SLI ≤500ms — rolling 30d**; nếu không có thì đánh dấu `NOT_VERIFIED`.
- Data link sang Explore cùng time range/service; annotations nếu có sự kiện lab hợp lệ.

**Điều kiện quan trọng:** nếu Prometheus lab **không có 30 ngày dữ liệu**, không giả vờ rằng query tính ra SLO 30d đã được kiểm chứng. Phần toán học có thể dùng bộ dữ liệu mẫu ở mục 4; phần PromQL/visualization đánh dấu `NOT_VERIFIED` nếu thiếu metric/retention. Không tạo lỗi sản xuất để có dữ liệu xấu; không tự tạo alert production trong bài thực hành.

### Phần A — Viết hợp đồng SLI trước khi mở dashboard

1. Ghi tên service, environment, owner và các routes/traffic thuộc eligible.
2. Ghi định nghĩa Bad, ví dụ HTTP responses 5xx; xác định ý nghĩa của 4xx, timeouts và retries.
3. Chọn SLO `99.9%` cho checkout và **30d rolling**; xác nhận đây là giả định lab, không nhận là cam kết của công ty.
4. Ghi nguồn metric `http_requests_total` hoặc metric thật, labels `service/environment/status` và data source UID.
5. Xác minh khả năng query `30d` và retention, counter reset/recording rule.
6. Ghi khác biệt giữa **window SLO 30d**, **dashboard picker** và **rate windows 5m/1h**.

### Phần B — Tính tay trên dữ liệu đối chứng

7. Với checkout: eligible = 1.000.000, bad = 850. Tính good = 999.150.
8. Tính SLI = `1 - 850/1,000,000 = 0.99915 = 99.915%`.
9. Tính allowed = `1,000,000 × 0.001 = 1,000 bad events`.
10. Tính remaining = `1,000 - 850 = 150 bad events`.
11. Tính consumed = `850/1,000 = 0.85 = 85%`, remaining ratio = 15%.
12. Với inventory: eligible = 500.000, bad = 900, target 99.9%. Tính consumed = 180% và remaining = -400.
13. Với payment: eligible = 400.000, bad = 100, target 99.95%. Tính allowed = 200, consumed = 50%, SLI = 99.975%.
14. Thử eligible = 0 và bad = 0; ghi SLI, consumed/burn là `N/A`, không tự làm ra giá trị 100%.
15. So success SLI 99.915% với mục tiêu 99.9%; giải thích tại sao “đạt tại as-of” **không đảm bảo** hết sự cố hiện tại.

### Phần C — Kiểm chứng PromQL với nguồn thật nếu có

16. Mở Explore Prometheus, tìm counter HTTP thực và xem labels, loại metric, nhịp scrape.
17. Chạy request rate theo service với `rate(...[$__rate_interval])`, chọn range thích hợp cho Time series.
18. Chạy 5xx rate theo service với cùng labels và rate window; kiểm tra service không có series 5xx.
19. Tính error fraction và success fraction; xem raw values và xác minh cùng timestamp/denominator.
20. Dùng `increase(...[30d])` dạng Instant để lấy eligible requests tại as-of, nếu nguồn đủ dữ liệu.
21. Dùng `increase(...[30d])` cho Bad, đối chiếu cùng label/time window và đánh dấu thiếu mẫu.
22. Tính observed SLI rolling 30d và so với mục tiêu của chính service.
23. Tính allowed, spent, remaining và consumed ratio; không so trực tiếp với bộ dữ liệu mẫu khi nguồn thật khác số.
24. Nếu muốn so nhiều services, thử mục tiêu riêng cho payment, không dùng hằng 99.9% cho tất cả.
25. Ghi kết quả Query Inspector: PromQL sau nội suy, Ref IDs, Instant/Range, as-of, data source UID.

### Phần D — Cấu hình visualization

26. Tạo Stat `Checkout SLI — rolling 30d`: Percent (0.0–1.0), threshold raw = 0.999.
27. Tạo Stat `Budget remaining — rolling 30d` hiển thị số bad events; mô tả tính theo eligible.
28. Tạo Gauge/Bar gauge `Budget consumed — rolling 30d`, kèm một Table giữ giá trị vượt 100% khi có.
29. Tạo Time series `5xx fraction — 5m rolling` với Unit percent và legend ghi rõ `5m`.
30. Tạo Time series `Burn rate — 5m / 1h` với Unit multiples `x`, không dùng Percent unit.
31. Thêm panel/legend request rate và error rate để thấy denominator/traffic của các tỷ lệ.
32. Nếu có classic histogram phù hợp, tạo latency SLI ≤500 ms ở 30d với bucket `le="0.5"` và `_count`; ghi rõ latency SLO target, ví dụ 99%.
33. Tạo p95 latency 5m bằng `histogram_quantile` để điều tra, không dùng nó thay latency SLI.
34. Nếu Grafana hỗ trợ annotation và có sự kiện lab thật, thêm dấu deploy/rollback vào Time series; kiểm tra event time.
35. Thêm data link từ service/hàng Table tới Explore Prometheus hoặc dashboard chi tiết; giữ environment và incident time range.

### Phần E — Thử sai lệch cửa sổ và đơn vị có chủ đích

36. Đổi time picker từ 1h sang 24h. Kiểm tra query **SLI rolling 30d Instant** có giữ định nghĩa 30d không; ghi nếu as-of thay đổi.
37. Thử query tương đương dùng `$__range` trong một panel lab; chứng minh nó thay thành “selected range” và cần đổi tiêu đề.
38. Thay rate window giữa `[5m]` và `[1h]` trên biểu đồ thử nghiệm; giải thích vì sao đường khác nhau.
39. Thử Unit Percent (0–100) cho raw 0.99915 và quan sát không hiển thị đúng như Percent (0.0–1.0); trả lại.
40. Thử raw burn = 14.4 rồi chọn nhầm Percent; chứng minh unit phải là `x`.
41. Với dữ liệu thử, gán bucket duration 0.8 seconds và trình bày ms; xác minh đúng 800 ms, threshold 500 ms ứng với raw 0.5 s.
42. Thử cùng service có hai regions hoặc hai deployments; kiểm tra labels/Join không làm nhân eligible/bad.

### Phần F — Kiểm tra tình huống thiếu dữ liệu và bàn giao

43. Kiểm tra khi numerator Bad không có series: không tự làm trống dashboard thành “0% lỗi” trừ khi có zero policy đã chứng minh.
44. Kiểm tra khi eligible = 0: SLI và burn không được giả là 100% hoặc 0x.
45. Kiểm tra có sample cũ/No data/scrape gap trong lab nếu nguồn đã có tình huống ấy; không cố tạo outage.
46. So con số trên Table với PromQL độc lập hoặc phép tính tay ở cùng as-of.
47. Kiểm tra dashboard sau save/reload: title, query window, unit, thresholds và data links còn đúng.
48. Nếu provisioning được áp dụng trong lab, export/import theo version và kiểm tra lại data source UID, labels, recording rule, SLO objective.
49. Ghi rõ phần nào đã thực thi trên dữ liệu thật, phần nào là `SIMULATED` hoặc `NOT_VERIFIED`.
50. Lập phiếu báo cáo bên dưới và xác nhận không có thay đổi production hoặc tác vụ ngoài phạm vi.

### Phiếu kết quả thực hành

| Hạng mục | Ghi nhận |
| --- | --- |
| Grafana version / Prometheus UID | … |
| Service, environment, owner | … |
| SLI eligible/good/bad definition | … |
| SLO objective và kỳ đánh giá | … |
| Rolling hay calendar, timezone | … |
| Evaluation as-of (ISO 8601 UTC) | … |
| Query rate windows và step | … |
| Eligible / bad counts 30d | … |
| SLI observed và SLO target | … |
| Budget allowed / spent / remaining | … |
| Budget consumed (%) | … |
| Burn 5m, 1h, 30m, 6h nếu có | … |
| Latency bucket và threshold (nếu có) | … |
| Data quality: retention, freshness, missing | … |
| Gauge/Table có giữ overspend >100%? | PASS / FAIL |
| Units 0–1, 0–100, seconds, x có đúng? | PASS / FAIL |
| Alert rule có cùng query/policy? | PASS / FAIL / NOT_VERIFIED |
| Data links sang Loki/Tempo/Explore giữ context? | PASS / FAIL / NOT_VERIFIED |
| Sau save/reload/provisioning | PASS / FAIL / NOT_VERIFIED |
| Kết quả cuối | PASS / FAIL / NOT_VERIFIED |

**Tiêu chí đạt:** người học tính đúng SLI, allowed/spent/remaining budget cho bộ dữ liệu mẫu; chỉ ra được SLI 5m khác SLI 30d; dựng được những panels có Unit/cửa sổ rõ, giải thích được burn rate và phản ứng khi dữ liệu thiếu; không gọi p95 là latency SLI 99% và không biến request-based budget thành downtime minutes.

## 19. Câu hỏi tự kiểm tra

**1. SLI và SLO khác nhau thế nào?**  
SLI là **chỉ số đo chất lượng** dựa trên dữ liệu; SLO là **mục tiêu cho chỉ số đó trong một kỳ rõ ràng**, ví dụ 99,9% responses hợp lệ không phải 5xx trong 30 ngày trượt.

**2. Một Stat success 99,95% trên 5 phút có đủ kết luận đạt SLO 99,9% theo rolling 30d không?**  
Không. Hai giá trị có cửa sổ khác nhau; phải tính SLI trên đúng **30d rolling** theo hợp đồng.

**3. Định nghĩa error budget của SLO success 99,9% event-based là gì?**  
Phần bad events được phép là **0,1% eligible events**, tức `N × 0.001`. Nó không tự là 43,2 phút downtime.

**4. Checkout có 1.000.000 requests, 850 bad và target 99,9%. Còn bao nhiêu ngân sách?**  
Allowed 1.000, spent 850, remaining **150 bad requests**; budget consumed **85%**.

**5. Budget consumed = 180% có nghĩa số liệu sai không?**  
Không nhất thiết. Nó nghĩa là số bad events đã vượt **80% phần ngân sách được phép**; cần báo vi phạm và giữ con số vượt trong Table/Stat.

**6. Burn rate 14.4x có nghĩa đã dùng 14,4% ngân sách không?**  
Không. Burn rate là **tỷ lệ bad events quan sát / phần bad cho phép** trong cửa sổ quan sát; % budget consumed tính từ counts cả kỳ SLO.

**7. Vì sao một SLI rolling 30d đẹp vẫn có thể có burn rate 5m rất cao?**  
Vì kỳ 30d có nhiều events lịch sử, nên chỉ số dài hạn thay đổi chậm; cửa sổ 5m có thể đang phản ánh sự cố vừa xảy ra.

**8. Hai cặp cảnh báo 1h/5m và 6h/30m phục vụ điều gì?**  
Cặp dài/ngắn giúp kiểm tra **mức độ nghiêm trọng bền vững** và giảm nhiễu từ một vài điểm ngắn; chúng không thay kỳ tuân thủ SLO.

**9. Trong một báo cáo tháng lịch, có được thay bằng `increase(counter[30d])` không?**  
Không mặc định. Tháng có 28/29/30/31 ngày và cần ranh giới timezone cố định; 30d rolling không phải calendar month.

**10. Nếu dashboard picker là 1h, query Instant `increase(counter[30d])` có tính chỉ 1h không?**  
Không, selector vẫn dùng 30 ngày nhìn lùi theo mốc đánh giá của query. Cần phân biệt query window với dashboard range.

**11. Khi nào macro `$__range` có thể làm sai tên panel?**  
Khi panel ghi “SLO 30d” nhưng công thức dùng độ dài time picker có thể thay đổi sang 1h/7d; phải đổi title hoặc dùng window SLO cố định.

**12. Tại sao không lấy Mean của hai tỷ lệ SLI ở hai khoảng có traffic rất khác nhau?**  
Vì SLO event-based đo good/bad trên **tổng eligible events**; Mean percentages theo khoảng không tự phản ánh trọng số requests.

**13. Eligible = 0 và bad = 0 thì success SLI bằng 100% đúng không?**  
Không. Mẫu số bằng 0 khiến tỷ lệ không xác định; cần hiển thị N/A/No eligible traffic.

**14. Không có series 5xx trong PromQL có chứng minh service có 0 lỗi không?**  
Không. Có thể chưa xuất series, mất scrape hoặc selector sai; chỉ dùng zero fallback với hợp đồng instrumentation và kiểm tra dữ liệu nguồn.

**15. SLO “99% requests ≤500ms” có thể đánh giá chỉ từ p95 <500ms không?**  
Không. Phải đo **tỷ lệ observations ở dưới ngưỡng** trong đúng cửa sổ, chẳng hạn bucket `le="0.5"` / `_count` của classic histogram nếu phù hợp.

**16. Histogram `le="0.5"` có ý nghĩa thế nào?**  
Với classic histogram tính bằng seconds, bucket cumulative đó đếm observations có duration **≤0,5 giây**, nếu instrumentation đúng. Nó không phải p50 và không được cộng tùy ý với các buckets khác.

**17. Có thể cộng ngân sách lỗi 5xx với ngân sách latency SLO để có tổng hệ thống không?**  
Không mặc định. Một request có thể vừa 5xx vừa chậm; các SLO có định nghĩa/budget riêng, cần thống nhất phép gộp và tránh double-counting.

**18. Một uptime SLO 99,9% trên 30 ngày liên tục cho phép khoảng bao nhiêu downtime?**  
**43,2 phút** (43 phút 12 giây) theo giả định time-based và mọi thời gian được đo đủ. Không áp số này cho request-based SLO.

**19. `avg_over_time(probe_success[30d])` có chắc là uptime time-weighted chính xác không?**  
Không. Nó là trung bình các samples có mặt; cần xác minh cadence, coverage và cách xử lý missing intervals.

**20. Với raw success SLI `0.99915`, nên dùng unit nào?**  
**Percent (0.0–1.0)** để hiện 99,915%; ngưỡng target 99,9% trên thang raw là `0.999`.

**21. Burn rate raw `14.4` cần unit gì?**  
Một multiple **14.4x**, không phải tỷ lệ phần trăm.

**22. Vì sao không nên ẩn số budget âm?**  
Vì việc âm thể hiện **đã vượt phần lỗi cho phép**; kẹp Gauge ở 0/100% có thể che quy mô vi phạm.

**23. Alert rule có tự nhận ngưỡng màu đỏ của panel Grafana không?**  
Không. Alerting có query, evaluation window, rule expressions và routing riêng.

**24. Một annotation deploy ngay trước 5xx spike có chứng minh deploy gây lỗi không?**  
Không. Cần điều tra time windows, dependencies, logs, traces, traffic và các thay đổi đồng thời.

**25. Muốn tái hiện “SLO 30d đạt” sau một tháng, cần giữ những gì?**  
Định nghĩa eligible/bad, objective, loại cửa sổ, **evaluation timestamp**, nguồn/UID, labels, số counts, độ bao phủ, query/recording rule và timezone.

## 20. Mẫu tiêu chuẩn trước khi bàn giao dashboard SLO

Kiểm tra tối thiểu:

| Tiêu chí | Câu hỏi xác minh |
| --- | --- |
| Định nghĩa | SLI đo trải nghiệm gì, eligible/bad có rõ không? |
| Mục tiêu | SLO của service nào, 99,9 hay 99,95%? |
| Cửa sổ | Rolling 30d, calendar month hay selected range? |
| As-of | Mốc evaluation UTC đã ghi rõ chưa? |
| Phép tính | Tử/mẫu cùng tập sự kiện và grain? |
| Ngân sách | Unit requests, phút hay tỷ lệ % budget? |
| Thang raw | Percent 0–1/0–100, burn x, seconds/ms có đúng? |
| Dữ liệu thiếu | Không có traffic, thiếu series, gap, error được phân biệt? |
| Thông tin đối chứng | Có eligible/bad counts hoặc nguồn recording rule để kiểm tra? |
| Độ bao phủ | Retention đủ toàn kỳ, instrumentation không đổi âm thầm? |
| Drilldown | Link giữ service/environment/time tới Explore/Loki/Tempo? |
| Alert | Rule dùng cùng định nghĩa và có policy/no-data phù hợp? |
| Quyền | Không lộ dữ liệu tenant/credentials ngoài phạm vi? |
| Provisioning | UID, schema, fields, units và thresholds còn đúng sau import? |

Nếu một câu trả lời chưa thể kiểm chứng, ghi **NOT_VERIFIED** hoặc đánh dấu giới hạn trong panel description. **Không tô xanh SLO chỉ vì query trả một số cao khi denominator/source chưa được xác nhận.**

## Ghi nhớ

**SLI là chất lượng đã đo; SLO là mục tiêu kèm cửa sổ; error budget là phần không đạt được phép; burn rate là tốc độ dùng phần ngân sách đó trong một cửa sổ quan sát.** Dashboard Grafana nên thể hiện đồng thời **SLI rolling 30d (hoặc kỳ SLO chính thức), mục tiêu, budget allowed/spent/remaining, burn ngắn/dài và lượng traffic đo được**, mỗi panel có đơn vị và mốc thời gian rõ ràng. Không thay cửa sổ tháng bằng 5 phút, không thay ngân sách request bằng phút downtime, không thay tỷ lệ requests dưới ngưỡng bằng một số p95, không coi thiếu dữ liệu là thành công. Hãy tính trên cùng eligible events, xác minh query tại nguồn, giữ những số liệu kiểm chứng được trong Table và dùng Prometheus–Loki–Tempo cùng annotations để điều tra. **Một chỉ số SLO chỉ đáng tin khi người xem biết số đó nói về ai, được đo như thế nào, trong cửa sổ nào và ngân sách còn lại thực sự có đơn vị gì.**
