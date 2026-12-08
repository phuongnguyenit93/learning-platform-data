# Phân biệt trung bình, phân vị và giá trị cực đại của độ trễ

## 1. Mục tiêu: một dịch vụ có thể “nhanh trung bình” nhưng vẫn làm người dùng chờ rất lâu

Trong module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ Prometheus, Loki, Tempo hoặc các nguồn tương thích; sử dụng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố. Trong chương **Hiển thị metric**, bài học này tập trung vào việc đọc và trình bày **độ trễ trung bình (mean/average)**, **phân vị (percentile/quantile)** và **giá trị cực đại (maximum)** mà không nhầm lẫn ý nghĩa thống kê.

Hãy tưởng tượng một dashboard hiển thị dịch vụ `checkout` có **average latency = 244 ms**, nhưng một số khách hàng vẫn phải đợi **10 giây**. Nếu người trực ca chỉ nhìn average, họ có thể kết luận “dịch vụ nhanh”. Nếu chỉ nhìn maximum, họ có thể cho rằng mọi yêu cầu đều chậm. Nếu chỉ nhìn p95, họ cũng có thể bỏ lỡ những yêu cầu thuộc **5% đuôi chậm nhất**.

Để hiểu điều gì đang xảy ra, người học phải trả lời được:

- **Mỗi phép đo mô tả phần nào của phân phối độ trễ?**
- **Một điểm trên Time series đại diện cho một request, một cửa sổ thời gian hay một statistic đã tổng hợp?**
- **Các số trung bình/p95/max có được tính trên cùng service, route, status, region, khoảng thời gian và tập requests không?**
- **Có bao nhiêu requests tạo nên thống kê? Dữ liệu có bị sampling hoặc thiếu mẫu không?**
- **Nguồn dữ liệu Prometheus đang dùng classic histogram, native histogram, summary hay một gauge?**
- **Một giá trị cực đại được ghi nhận thật hay chỉ là giá trị lớn nhất của một chuỗi trung bình/phân vị?**

Sau bài học, bạn có thể giải thích công thức và giới hạn của ba loại thống kê; viết PromQL/SQL tương ứng; lựa chọn Stat, Time series, Table, Heatmap trong Grafana; xử lý unit, time range, query windows và low traffic; liên kết các spike với Loki/Tempo; và xây panel kiểm chứng không đánh lừa người vận hành.

> **Phạm vi kỹ thuật:** Tên metric, nhãn, exporter và các thao tác UI dưới đây là ví dụ. Grafana, Prometheus và plugin datasource có thể hỗ trợ nhiều phiên bản histogram, kiểu truy vấn và tùy chọn visualization khác nhau. Kiểm tra instrumentation và cấu trúc metric thật trước khi chép PromQL vào hệ thống vận hành.

## 2. Trước khi tính: “độ trễ” là khoảng nào?

Độ trễ (*latency*) là **thời gian giữa hai mốc được định nghĩa**. Nó không phải đại lượng tự có một cách đo duy nhất.

| Vị trí đo | Bắt đầu | Kết thúc | Câu hỏi được trả lời |
| --- | --- | --- | --- |
| **Client end-to-end** | Client gửi request/bắt đầu tác vụ | Client nhận đủ kết quả | Người dùng phải đợi bao lâu? |
| **Gateway/ingress** | Gateway nhận request | Gateway hoàn tất response | Hệ thống tại ranh giới nhận traffic mất bao lâu? |
| **Application server** | Handler bắt đầu xử lý | Handler hoàn tất xử lý | Ứng dụng dùng bao nhiêu thời gian? |
| **Database call** | Client gọi DB | Nhận kết quả DB | Dependency truy vấn mất bao lâu? |
| **Queue wait** | Job vào queue | Worker bắt đầu xử lý | Có bị nghẽn hàng đợi không? |
| **Trace span duration** | Span bắt đầu | Span kết thúc | Thao tác cụ thể trong trace mất bao lâu? |

Hai panel cùng ghi `Latency p95` có thể không so sánh được nếu một panel đo **gateway**, panel kia đo **handler**, hoặc một panel chỉ đo **requests thành công** trong khi panel kia đo cả retries/timeouts.

**Hợp đồng đo lường tối thiểu** trước khi tính:
- Đơn vị gốc: **seconds** hay **milliseconds**.
- Đối tượng: **HTTP response**, transaction, DB call hay span.
- Điểm bắt đầu/kết thúc và cách xử lý **timeouts, cancellations, streaming, retries**.
- Dimensions: `environment`, `service`, `region`, `route`, `status_class`, `version` nếu có.
- Thời gian: khoảng quan sát, query step và cửa sổ thống kê.
- Độ phủ: toàn bộ requests, chỉ sample, hoặc chỉ logs/traces lưu giữ.

Một phép toán có kết quả số hợp lệ **không bảo đảm** các dữ liệu đầu vào cùng một định nghĩa latency.

## 3. Ví dụ xuyên suốt: 100 requests có một đuôi rất dài

Giả sử `checkout` có **100 requests hoàn tất** trong một khoảng quan sát; duration của từng request đã được đo đầy đủ:

| Nhóm | Số requests | Thời lượng mỗi request | Tổng thời gian của nhóm |
| --- | ---: | ---: | ---: |
| Phần lớn hoàn tất nhanh | 94 | 100 ms | 9.400 ms |
| Một nhóm chậm | 5 | 1.000 ms | 5.000 ms |
| Một outlier rất chậm | 1 | 10.000 ms | 10.000 ms |
| **Tổng** | **100** | | **24.400 ms** |

### 3.1. Kết quả từ dữ liệu request-level

| Thống kê | Kết quả | Ý nghĩa |
| --- | ---: | --- |
| **Mean (trung bình cộng)** | **244 ms** | Trung bình tổng duration trên 100 requests |
| **Median/p50** | **100 ms** | Một nửa số requests không vượt mức này theo cách định nghĩa phân vị đang dùng |
| **p90** | **100 ms** | 90% requests đầu tiên trong dãy sắp xếp có duration không quá 100 ms |
| **p95** | **1.000 ms** | Giá trị tại thứ hạng 95/100 theo *nearest-rank* |
| **p99** | **1.000 ms** | Giá trị tại thứ hạng 99/100 theo *nearest-rank* |
| **Maximum** | **10.000 ms** | Request chậm nhất được quan sát trong tập đủ 100 requests |

Tính trung bình:

```text
mean =
  (94 × 100 ms + 5 × 1 000 ms + 1 × 10 000 ms) / 100
= (9 400 + 5 000 + 10 000) / 100
= 244 ms
```

Điều khiến ví dụ này đáng nhớ: **mean 244 ms, p95 1.000 ms và max 10.000 ms cùng đúng**, nhưng kể ba câu chuyện khác nhau. Một dashboard chỉ hiển thị một trong ba số sẽ cho một góc nhìn thiếu đầy đủ.

### 3.2. Phân vị trong bảng là phân vị của raw requests

Các giá trị p95/p99 ở trên dùng **nearest-rank**: sắp xếp các requests tăng dần, chọn vị trí `ceil(q × N)`. Một số hệ thống dùng **nội suy liên tục** giữa hai quan sát hoặc **ước lượng từ histogram buckets**, nên giá trị p95/p99 thực tế trên panel có thể khác ngay với cùng một tập raw samples.

Vì vậy, **phải biết thuật toán và nguồn** trước khi so số phân vị giữa Grafana, Prometheus và SQL. “p95” không tự nói được nó là phân vị thực nghiệm chính xác hay một ước lượng.

## 4. Trung bình: phù hợp với tổng thời gian và tải tổng thể, nhưng dễ che đuôi chậm

Với `N` requests có độ trễ `d₁...dₙ`:

```text
mean_latency = (d1 + d2 + ... + dN) / N
             = total_observed_duration / observed_request_count
```

Mean hữu ích vì:
- Đại diện **tổng lượng thời gian được ghi nhận tính bình quân mỗi quan sát**.
- Có thể tổng hợp chính xác qua nhiều instances **nếu còn tổng duration và số quan sát**.
- Hỗ trợ so giữa các service/routes có traffic rõ ràng, khi định nghĩa đo giống nhau.
- Cho thấy tác động của các requests rất chậm lên tổng thời lượng.

Nhưng mean có hạn chế:
- Một vài outliers có thể kéo mean tăng, ngay cả khi đại đa số requests nhanh.
- Một lượng rất lớn requests nhanh có thể làm mean trông tốt dù một nhóm khách hàng bị chậm nghiêm trọng.
- Nếu chỉ hiển thị mean, không biết phân phối có **hai đỉnh**, đuôi dài hay sự cố chỉ ở một region.
- Mean của một số **mean đã được tính riêng** không tự là mean toàn bộ requests nếu số mẫu ở các nhóm khác nhau.

### 4.1. Mean phải được tính có trọng số khi gộp nhóm

Giả sử:

| Instance | Số requests | Mean duration |
| --- | ---: | ---: |
| A | 100 | 100 ms |
| B | 5 | 1.000 ms |

Trung bình **sai** của hai mean:

```text
(100 ms + 1 000 ms) / 2 = 550 ms
```

Mean **đúng** trên 105 requests:

```text
(100 × 100 ms + 5 × 1 000 ms) / (100 + 5)
= 15 000 ms / 105
≈ 142,86 ms
```

**Lý do:** một instance đóng góp 100 requests, instance kia chỉ có 5. Khi dùng Grafana transformations hoặc PromQL, hãy cộng **_sum và _count** trước khi chia; không dùng `avg(instance_mean_latency)` khi mỗi instance có traffic khác nhau.

## 5. Phân vị: p50, p90, p95, p99 trả lời câu hỏi về đuôi chậm

**Phân vị thứ `q`** là ngưỡng duration sao cho **khoảng `q × 100%` các quan sát không vượt ngưỡng**, tùy phương pháp ước lượng. p95 phản ánh vùng gần phía chậm nhất của phân phối: nếu p95 = 1 giây, khoảng 95% requests không quá 1 giây trong tập và định nghĩa quan sát đó.

| Statistic | Đọc như thế nào? | Rủi ro nếu chỉ nhìn số này |
| --- | --- | --- |
| **p50** | Khoảng giữa phân phối, thường gần trải nghiệm phổ biến | Bỏ sót khoảng một nửa phía chậm |
| **p90** | Phản ánh khoảng 10% đuôi chậm | Bỏ sót phần cực chậm hơn |
| **p95** | Phản ánh khoảng 5% đuôi chậm | Không thể biết riêng max/1% tồi nhất |
| **p99** | Phản ánh khoảng 1% đuôi chậm | Dễ nhiễu khi số mẫu nhỏ |
| **p99.9** | Hướng tới đuôi hiếm hơn | Cần dữ liệu rất nhiều và bucket/precision phù hợp |

**Không nói:** “p95 = 1s nghĩa là 95% requests đúng 1s”. Nó nghĩa là ngưỡng mà khoảng 95% quan sát **không vượt**; nhiều requests có thể nhanh hơn nhiều.

### 5.1. p95 không phải “trung bình của 5% chậm nhất”

Trong ví dụ 100 requests:
- p95 theo nearest-rank = **1.000 ms**.
- Nhóm 5% chậm nhất chứa **4 requests 1.000 ms và 1 request 10.000 ms**.
- Trung bình của nhóm đuôi này là **2.800 ms**.

```text
mean_of_slowest_5_percent =
  (4 × 1 000 ms + 1 × 10 000 ms) / 5
= 2 800 ms
```

Đây là **một loại thống kê khác**, không được gọi nhầm p95. Nếu dashboard cần đo “đuôi xấu nặng đến mức nào” ngoài p95, phải xác định metric riêng phù hợp.

### 5.2. Phân vị từ những nhóm nhỏ không thể tổng hợp bằng trung bình cộng

Ví dụ p95 của instance A = 120 ms và p95 của B = 1.500 ms. Không thể kết luận p95 toàn service là:

```text
(120 ms + 1 500 ms) / 2 = 810 ms
```

Cũng không đủ để tính p95 toàn service bằng cách nhân trọng số traffic với hai số p95, vì **phân phối trong mỗi instance đã bị nén thành một thống kê**. Cần dữ liệu phân phối có thể kết hợp (raw durations hoặc histogram buckets có biên giống nhau); sau đó tính lại phân vị.

## 6. Giá trị cực đại: chỉ ra trường hợp xấu nhất đã quan sát, không tự nói tần suất

**Maximum (max)** trong tập quan sát request-level là duration lớn nhất:

```text
max_latency = max(d1, d2, ..., dN)
```

Trong ví dụ, max = **10 giây**, có thể là tín hiệu của một request bị DB timeout hoặc retry rất lâu. Tuy nhiên:

- Max không cho biết **có một request hay nhiều requests** chậm tương tự.
- Max chịu ảnh hưởng lớn của **kích thước tập mẫu**: với hàng triệu requests, xác suất nhìn thấy một outlier lớn thường cao hơn một tập 10 requests.
- Max không nói người dùng trung bình có bị chậm không.
- Nếu nguồn có sampling, max chỉ là **maximum của mẫu được quan sát**, không chắc là maximum của mọi requests.
- Histogram Prometheus thường **không giữ chính xác độ trễ lớn nhất của một request**; một bucket `+Inf` không cho biết request dài 9 giây hay 900 giây.

**Cách trình bày tốt:** dùng max như **bằng chứng về cực trị**, đặt cạnh count, mean và p95/p99; mở log/trace của request cụ thể nếu hệ thống ghi ID tương quan. Không dùng một outlier làm đại diện duy nhất cho toàn bộ trải nghiệm.

## 7. So sánh bằng một bức tranh phân phối, không phải ba ô số tách rời

```mermaid
flowchart LR
    A["Raw durations của từng request"] --> B["Tổng duration / số requests"]
    A --> C["Sắp xếp hoặc histogram distribution"]
    A --> D["Chọn giá trị lớn nhất quan sát"]
    B --> E["Mean: tải bình quân"]
    C --> F["p50/p95/p99: ngưỡng phần lớn và tail"]
    D --> G["Max: cực trị"]
    E --> H["Grafana: Stat + Time series + count"]
    F --> H
    G --> H
    H --> I["Explore Loki / Tempo để điều tra"]
```

Ba câu hỏi phải được trả lời đồng thời:

1. **Mean**: thời gian xử lý bình quân có tăng hay không?
2. **p95/p99**: phần đuôi các requests chậm có bị xấu đi, ảnh hưởng bao nhiêu quan sát?
3. **Max**: đã có trường hợp cực đoan nào, và nó có phải outlier đơn lẻ hay một nhóm tương tự?

Ví dụ một đợt deploy có thể:
- Mean tăng ít, p95 tăng mạnh và max tăng: **đường đuôi chậm đang xấu**.
- Mean tăng, p95 tăng, nhưng max gần như không đổi: **nhiều requests chậm lên**, không chỉ một outlier.
- Mean/p95 ổn định nhưng max tăng: **một vài requests cực chậm**, cần xem sampling/trace IDs.
- Cả ba giảm nhưng RPS cũng về 0: **chưa được kết luận phục hồi**; không có traffic có thể làm thống kê latency không xác định.

## 8. Chọn dữ liệu Prometheus: classic histogram, native histogram, summary, gauge

Prometheus có nhiều cách instrument duration. Cùng một tên chức năng “latency” nhưng phép tính khác nhau:

| Dạng đo | Dữ liệu thường thấy | Mean | p95/p99 | Maximum request-level |
| --- | --- | --- | --- | --- |
| **Classic histogram** | `*_bucket{le="..."}`, `*_sum`, `*_count` | `rate(_sum) / rate(_count)` | `histogram_quantile` trên buckets | Không có exact max từ buckets |
| **Native histogram** nếu được hỗ trợ | Histogram sample dạng native, metric name không có `_bucket` như classic | `histogram_avg(rate(metric[...]))` khi hỗ trợ | `histogram_quantile` trên native histogram | Không bảo đảm exact max request |
| **Summary** | `*_sum`, `*_count` và có thể series `quantile="..."` | Tổng sum/count có thể aggregate đúng | Quantiles tính ở client, **không tổng hợp p95 qua replicas trực tiếp** | Không có exact max nếu instrument không ghi |
| **Gauge duration cuối/hiện tại** | `request_duration_seconds` như số tại lần cập nhật | Không tự là mean request-level | Không tự có phân phối | `max_over_time` chỉ tối đa các **mẫu gauge được quan sát** |
| **Raw request events/logs/traces** | Mỗi event có duration và timestamp | Có thể tính nếu đầy đủ | Có thể tính theo phương pháp chọn | Có thể biết max **trong tập events quan sát** |

**Không dựa vào tên metric để đoán chắc kiểu dữ liệu.** Đọc `_bucket`/`_sum`/`_count`, series labels, metadata và cách instrument thực tế trong Prometheus/Explore.

### 8.1. Classic histogram có các bucket tích lũy

Ví dụ metric `http_request_duration_seconds_bucket` có nhãn `le` với các biên `0.1`, `0.3`, `1`, `3`, `10`, `+Inf` (giây). Mỗi bucket count là số quan sát **không lớn hơn biên đó**, nên các bucket **tích lũy**, không phải những nhóm rời nhau.

Nếu bucket `le="1"` có count 99 và `le="+Inf"` có count 100, đó **không phải 199 requests**. Số requests tổng là bucket `+Inf` hoặc `_count`; số requests trong khoảng (1s,+Inf] là **100 − 99 = 1**.

Đây là lỗi quan trọng khi xây Heatmap hoặc tính quantile: cộng mọi bucket counts như thể chúng độc lập sẽ **đếm trùng**.

## 9. PromQL: tính mean latency đúng từ _sum và _count

Giả định classic histogram có:
- `http_request_duration_seconds_sum`: tổng thời lượng quan sát, **đơn vị giây**.
- `http_request_duration_seconds_count`: tổng số quan sát.
- Labels `environment`, `service`, `region`, `route` (tùy instrumentation).

**Mean latency theo service và region (đơn vị giây):**

```promql
sum by (service, region) (
  rate(
    http_request_duration_seconds_sum{
      environment="prod",
      service="checkout"
    }[$__rate_interval]
  )
)
/
sum by (service, region) (
  rate(
    http_request_duration_seconds_count{
      environment="prod",
      service="checkout"
    }[$__rate_interval]
  )
)
```

**Vì sao đúng?**
- `rate(_sum)` là tốc độ tăng **tổng số giây xử lý mỗi giây đo**.
- `rate(_count)` là tốc độ **số quan sát mỗi giây đo**.
- Chia hai tốc độ cho ra **giây trên một request**, tức mean duration trong cửa sổ rate.
- `sum by(service,region)` cộng các instances với trọng số đúng nhờ tổng duration và count.
- PromQL `rate` được tính **trước phép sum** để xử lý counter resets đúng theo từng series.

### 9.1. Chuyển giây sang mili giây nếu muốn

Nếu muốn query trả milliseconds:

```promql
1000 *
(
  sum by (service, region) (
    rate(http_request_duration_seconds_sum{
      environment="prod",service="checkout"
    }[5m])
  )
  /
  sum by (service, region) (
    rate(http_request_duration_seconds_count{
      environment="prod",service="checkout"
    }[5m])
  )
)
```

Giá trị `0.244` giây tương đương `244` mili giây. **Chọn một trong hai cách**: hoặc giữ query ở seconds và đặt Grafana Unit là seconds, hoặc nhân 1000 rồi đặt Unit là milliseconds. Đừng nhân 1000 và tiếp tục coi kết quả là seconds.

### 9.2. Khi không có observations trong cửa sổ

Nếu `rate(_count)=0`, mean request latency **không xác định**. Nếu series vắng mặt, phép chia có thể không trả data. Không dùng `clamp_min(count_rate, 0.001)` hay `or vector(0)` vô điều kiện để biến “không có requests” thành latency bằng 0 ms.

Đặt **request count/rate** cạnh mean; kiểm tra `up`, freshness và có đủ samples cho `rate()` hay không trước khi ra quyết định.

## 10. PromQL: tính p95/p99 từ classic histogram đúng cách

Với classic histogram, tính `histogram_quantile` từ các bucket rates:

**p95 độ trễ theo service và region (đơn vị giây):**

```promql
histogram_quantile(
  0.95,
  sum by (le, service, region) (
    rate(http_request_duration_seconds_bucket{
      environment="prod",
      service="checkout"
    }[$__rate_interval])
  )
)
```

**p99 tương tự:**

```promql
histogram_quantile(
  0.99,
  sum by (le, service, region) (
    rate(http_request_duration_seconds_bucket{
      environment="prod",
      service="checkout"
    }[$__rate_interval])
  )
)
```

Giải thích từng thành phần:

1. `rate(..._bucket[$__rate_interval])` lấy tốc độ quan sát tích lũy theo mỗi bucket trong cửa sổ.
2. `sum by(le, service, region)` cộng các instances/pods theo cùng biên `le` và giữ các dimensions của kết quả mong muốn.
3. `histogram_quantile(0.95, ...)` ước lượng ngưỡng p95 từ **phân phối bucket đã gộp**.
4. Kết quả có đơn vị **seconds**, tương tự metric gốc; chọn Unit phù hợp trong Grafana.
5. Nếu dashboard chỉ cần **một p95 toàn checkout**, có thể dùng `sum by(le)` sau khi đã lọc service/environment đúng; khi ấy không còn phân tách region.

### 10.1. Vì sao không dùng avg của p95 từng pod?

Sai về mặt tổng hợp request-level:

```promql
avg by (service) (
  histogram_quantile(
    0.95,
    rate(http_request_duration_seconds_bucket{
      environment="prod"
    }[5m])
  )
)
```

Query này còn có thể sai về **cấu trúc buckets** vì `histogram_quantile` cần các bucket `le` được nhóm đúng cho mỗi histogram; khi gọi trên các series chưa tổ hợp rõ dimensions, kết quả có thể không như dự định.

Ngay cả khi tính riêng p95 cho từng pod đúng cách rồi dùng `avg`, **trung bình các p95 của pods không phải p95 request-level của toàn service**. Cách đúng là **sum bucket rates trước → histogram_quantile sau**.

### 10.2. Các bucket boundaries quyết định độ chính xác

Classic histogram **không lưu duration từng request**. `histogram_quantile` ước lượng vị trí phân vị bằng nội suy trong bucket. Với các bucket thưa như `0.1, 1, 10` giây, ước lượng p95 có thể rất khác phân vị từ raw requests; kết quả cũng có thể bị “dồn” gần biên bucket cao nhất.

Đừng so **p95 tính từ histogram** với **p95 chính xác từ raw SQL events** đến từng mili giây mà không xem bucket definitions và phương pháp quantile.

### 10.3. Các buckets phải cùng biên để gộp

Nếu instance A dùng `le="0.3"`, `le="1"` nhưng instance B dùng bucket configuration khác, histogram gộp có thể không bảo toàn phân phối như mong muốn. Chuẩn hóa cấu hình buckets giữa instances của cùng metric, đặc biệt khi triển khai cùng một service qua nhiều versions.

## 11. Native histogram: khác dạng dữ liệu, vẫn phải biết điều kiện sử dụng

Trong những môi trường đã bật và hỗ trợ **Prometheus native histograms**, các histogram samples có thể được lưu ở metric `http_request_duration_seconds` thay vì các series classic `_bucket`. Cú pháp minh họa:

**p95 native histogram theo service:**

```promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds{
      environment="prod",
      service="checkout"
    }[5m])
  )
)
```

**Mean native histogram khi hệ thống hỗ trợ hàm tương ứng:**

```promql
histogram_avg(
  sum by (service) (
    rate(http_request_duration_seconds{
      environment="prod",
      service="checkout"
    }[5m])
  )
)
```

Một cách diễn đạt khác cho mean native histogram là kết hợp `histogram_sum` và `histogram_count` trên histogram rate nếu phiên bản hỗ trợ.

**Cần xác minh:**
- Datasource Prometheus đã **nhận native histogram samples**, không phải chỉ classic.
- Version và Grafana plugin hỗ trợ biểu thức/hàm đang dùng.
- Aggregation và schema buckets tương thích; không trộn bừa các flavor không tương thích.
- Phạm vi labels, query window và đơn vị đúng.
- Native histogram vẫn **xấp xỉ phân phối** qua bucket schema; không tự cung cấp exact max của mọi request.

Không tạo panel thứ hai chỉ đổi `_bucket` thành tên metric base khi nguồn thực tế không có native histogram. Kiểm tra **Explore và metadata** trước.

## 12. Summary: quantile tính ở client thường không gộp được thành p95 toàn service

Một instrumentation dạng **Prometheus Summary** có thể xuất:
- `http_request_duration_seconds_sum`.
- `http_request_duration_seconds_count`.
- Các series `http_request_duration_seconds{quantile="0.5"}`, `{quantile="0.95"}` tùy cấu hình exporter.

Có thể tính **mean** gộp từ sum/count khi chúng là counters phù hợp với duration không âm:

```promql
sum by (service) (
  rate(http_request_duration_seconds_sum[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)
```

**Nhưng không làm thế này để tính p95 toàn service:**

```promql
avg by (service) (
  http_request_duration_seconds{quantile="0.95"}
)
```

Lý do: mỗi instance đã tính quantile trên **phân phối cục bộ và thuật toán/window riêng**; chỉ có các giá trị p95 cuối không đủ tái dựng phân phối kết hợp. Trung bình p95 cục bộ **không phải** p95 trên tất cả requests.

**Khi cần p95 xuyên nhiều pods, regions hoặc versions**, cân nhắc **histogram** có buckets/merge semantics phù hợp hoặc nguồn raw events được thu thập đại diện và đủ để tính quantile ở backend. Nếu chỉ có Summary quantiles, ghi rõ số đó là **p95 của instance/nguồn cụ thể**, không gọi nhầm global p95.

## 13. Maximum trên Prometheus: max_over_time của gì?

Đây là bẫy phổ biến nhất khi so mean, percentile và maximum.

Giả sử dashboard có series **p95 theo từng phút**. Bạn dùng:

```promql
max_over_time(
  service_latency_p95_seconds[1h]
)
```

Nếu metric `service_latency_p95_seconds` thực sự là một **gauge/recording rule lưu p95 theo phút**, kết quả là:

> **Giá trị p95 lớn nhất trong các mẫu p95 của một giờ.**

Nó **không phải** thời lượng request chậm nhất trong một giờ. Tương tự:
- `max_over_time(mean_latency_seconds[1h])` = **mean latency cao nhất trong những mẫu mean**, không phải max request.
- `max(p95_series)` trên nhiều instances = **p95 lớn nhất giữa các instances**, không phải p95 chung hay max request.

### 13.1. Nếu có gauge “last request duration”

Một ứng dụng có thể instrument gauge chứa duration của **request vừa hoàn tất**:

```promql
max_over_time(
  last_http_request_duration_seconds{
    service="checkout"
  }[15m]
)
```

Đây chỉ là **giá trị lớn nhất của những mẫu gauge được Prometheus scrape trong 15 phút**, không chắc là maximum của tất cả requests. Nhiều requests có thể xảy ra giữa hai lần scrape; giá trị cực đại có thể bị ghi đè trước khi Prometheus đọc. Metric này cũng có thể tạo cardinality/performance problems nếu gắn labels không phù hợp.

### 13.2. Để đo exact observed max request latency cần nguồn khác hoặc instrumentation chuyên biệt

Một số lựa chọn có mục đích:
1. **Raw request events đầy đủ** với duration → `MAX(duration)` trong SQL hoặc backend phân tích.
2. **Ứng dụng phát metric max trong một cửa sổ** được định nghĩa, reset đúng window và scrape/aggregation được thiết kế để không bỏ mất cực trị.
3. **Logs có duration cho từng response** → `max_over_time`/aggregation trên log samples đã parse, với điều kiện logging đầy đủ và không drop.
4. **Trace chậm cụ thể** → tìm được một request/spans cực chậm trong tập trace quan sát, không bảo đảm là max toàn bộ nếu sampling.

**Không gọi một giá trị “Max request latency” nếu metric chỉ hỗ trợ “Max observed p95”, “Max sampled gauge” hoặc “Max logged duration”.** Đặt tên panel đúng loại đại lượng.

## 14. SQL: tính trung bình, phân vị và cực đại từ raw response events

Giả sử PostgreSQL có bảng giả định:

```text
http_response_events(
  finished_at       timestamptz,
  environment       text,
  service           text,
  region            text,
  route             text,
  status_code       integer,
  request_id        text,
  duration_ms       numeric
)
```

**Hợp đồng dữ liệu của ví dụ:** mỗi row đại diện cho **một response đã hoàn tất và đo được**, không bị nhân do join, `duration_ms` là numeric mili giây, không âm, và tập dữ liệu đang phân tích đầy đủ theo phạm vi mong muốn.

Query PostgreSQL từ Grafana, tính ba thống kê cùng tập rows:

```sql
SELECT
  service,
  region,
  COUNT(*) AS observed_requests,
  ROUND(AVG(duration_ms), 2) AS mean_ms,
  ROUND(
    (PERCENTILE_CONT(0.50)
      WITHIN GROUP (ORDER BY duration_ms))::numeric,
    2
  ) AS p50_ms,
  ROUND(
    (PERCENTILE_CONT(0.95)
      WITHIN GROUP (ORDER BY duration_ms))::numeric,
    2
  ) AS p95_ms,
  ROUND(
    (PERCENTILE_CONT(0.99)
      WITHIN GROUP (ORDER BY duration_ms))::numeric,
    2
  ) AS p99_ms,
  MAX(duration_ms) AS max_observed_ms
FROM http_response_events
WHERE $__timeFilter(finished_at)
  AND environment = 'prod'
  AND service = 'checkout'
  AND duration_ms IS NOT NULL
  AND duration_ms >= 0
GROUP BY service, region
ORDER BY observed_requests DESC, service, region;
```

**Đọc đúng query:**
- `AVG`, `PERCENTILE_CONT` và `MAX` cùng sử dụng các rows có `duration_ms` hợp lệ trong khoảng.
- `PERCENTILE_CONT` dùng **nội suy liên tục**, nên p95 SQL có thể khác **nearest-rank** và p95 ước lượng từ histogram.
- `COUNT(*)` trong query là **số rows được chọn**, không tự bằng số requests toàn hệ thống khi có sampling, duplicates, dropped logs hoặc timeouts không có row.
- `MAX(duration_ms)` là **maximum trong tập events SQL này**, không thể khẳng định nó là max mọi requests nếu nguồn không đầy đủ.
- Nếu SQL datasource khác PostgreSQL, cú pháp quantile có thể khác; không mặc định mọi SQL có `PERCENTILE_CONT` như ví dụ.

### 14.1. Vì sao phải lọc duration không hợp lệ?

Một row có `duration_ms = -20` hoặc `duration_ms = "timeout"` không phải duration numeric hợp lệ theo định nghĩa. Không được tự gán giá trị 0 để chạy aggregate. Trong hệ thực, cần **theo dõi số rows bị loại** để một tập dữ liệu hỏng không làm mean/p95 trông đẹp giả.

### 14.2. Có thể tính p95 chính xác đến đâu?

`PERCENTILE_CONT(0.95)` trên 100 raw durations có thể nội suy giữa các thứ hạng. `PERCENTILE_DISC` (nếu hệ SQL hỗ trợ) dùng nguyên giá trị quan sát cho phân vị rời rạc. Grafana không quyết định thuật toán thay backend; **phân vị được tính ở nơi thực hiện query**.

## 15. Kiểm tra completeness, duplicates và thời gian trước khi gọi MAX là sự thật

Một bảng `http_response_events` có 100.000 rows không có nghĩa có 100.000 requests độc nhất. Những nguyên nhân thường gặp:

- Gateway và application cùng ghi một response ở hai nơi, sau đó bị **UNION/join** không kiểm soát.
- Một request retry tạo nhiều attempts: đo **per attempt** hay **per end-user transaction**?
- Log pipeline sampling hoặc dropping làm thiếu requests nhanh/chậm.
- Tracing chỉ lấy samples của một nhóm traffic.
- Query lọc `status_code < 500` bỏ các requests lỗi timeout chậm nhất.
- Event có duration null do không đo được, nhưng việc bỏ null khiến p95 giảm.
- Time range dựa trên **finished_at** trong SQL, trong khi Prometheus đo theo thời điểm quan sát khác.
- Một query chỉ `LIMIT 1000` rồi tính max từ những rows hiển thị, bỏ requests khác.

### 15.1. Một kiểm tra đơn giản về request ID

Nếu `request_id` được kỳ vọng duy nhất **trong đúng phạm vi nghiệp vụ**, có thể chẩn đoán duplicates:

```sql
SELECT
  request_id,
  COUNT(*) AS copies
FROM http_response_events
WHERE $__timeFilter(finished_at)
  AND environment = 'prod'
  AND service = 'checkout'
  AND request_id IS NOT NULL
GROUP BY request_id
HAVING COUNT(*) > 1
ORDER BY copies DESC;
```

**Cảnh báo:** nhiều rows cho cùng request ID có thể là **attempts hoặc spans hợp lệ**, không phải duplicate, tùy schema. Trước khi deduplicate, phải xác định **grain** được mong đợi. Dùng `DISTINCT` bừa có thể xóa những attempts thật và làm tail latency sai.

### 15.2. Hiển thị số mẫu song song

Một panel nên có:
- **Observed requests / requests per second**.
- **Mean, p95, p99** từ cùng tập nếu so trực tiếp.
- **Max observed**, ghi rõ nguồn khi có.
- **Telemetry freshness / sample age** nếu có nguy cơ dữ liệu cũ.

Nếu số requests giảm gần 0, một p99 không có số mẫu đủ lớn **không đáng tin để kết luận đường tail khỏe**.

## 16. Time range, rate window, step và auto-refresh là bốn nút khác nhau

Trong Grafana, người học rất dễ thấy “Last 1 hour” trên time picker và cho rằng từng điểm p95 được tính trên 1 giờ. Thực tế:

| Thành phần | Nó quyết định | Ví dụ |
| --- | --- | --- |
| **Dashboard time range** | Đoạn trục thời gian được hỏi | `Last 1 hour` |
| **PromQL range window** | Dữ liệu lịch sử tạo mỗi điểm mean/p95 | `[5m]` hoặc `[$__rate_interval]` |
| **Query step/Min interval** | Tần suất điểm được tính/vẽ trên trục X | Ví dụ một điểm mỗi phút |
| **Dashboard auto-refresh** | Khi nào browser hỏi dữ liệu lại | `30s` |
| **Scrape interval** | Nhịp Prometheus thu metrics | Ví dụ `15s` |
| **Ingestion lag** | Độ chậm mẫu tới datasource | Tùy pipeline |

Với `Last 1 hour`, `histogram_quantile(...rate(bucket[5m]))` và step 1m, biểu đồ có thể gồm khoảng **60 điểm**, mỗi điểm ước lượng phân vị **trong cửa sổ 5 phút trượt**. Các điểm cạnh nhau **chia sẻ nhiều quan sát**, không phải 60 tập độc lập.

### 16.1. Max của đường p95 không phải p95 của cả giờ

Giả sử biểu đồ có 60 điểm p95 mỗi điểm theo 5 phút. Một Grafana Stat dùng reducer **Max** trên 60 điểm cho:

> **p95 cao nhất trong các cửa sổ 5 phút được đánh giá**.

Nó **không phải p95 của toàn bộ requests trong 1 giờ**. Muốn p95 toàn giờ từ classic histogram, tính `histogram_quantile` trên bucket rates/increases phù hợp **toàn cửa sổ 1 giờ** và định nghĩa rõ scope:

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    increase(http_request_duration_seconds_bucket{
      environment="prod",
      service="checkout"
    }[1h])
  )
)
```

Đây là p95 **ước lượng từ histogram trong một cửa sổ 1 giờ kết thúc tại thời điểm query đánh giá**, không phải một mẫu đơn có sẵn. Dùng **Instant query** tại thời điểm đích hoặc kiểm soát time evaluation phù hợp để tránh lấy nhiều cửa sổ 1 giờ rồi Reduce mà tưởng một giờ duy nhất.

### 16.2. Mean của các mean theo phút cũng có thể sai

Một Stat dùng `Mean` reducer trên đường mean latency 1 phút sẽ **trung bình các trung bình theo thời gian**. Nếu traffic giữa các phút chênh lệch, kết quả không nhất thiết bằng **total duration của giờ / request count của giờ**. Muốn mean toàn giờ, tính từ `increase(_sum[1h]) / increase(_count[1h])` trên cùng scope và đủ dữ liệu, không dùng reducer trung bình trên những tỷ lệ đã tính.

## 17. Đơn vị: 0,85 giây và 850 ms là một giá trị, không phải hai mức độ trễ

Rất nhiều metrics Prometheus đo duration bằng **seconds**; logs/SQL có thể dùng milliseconds. Bảng quy đổi:

| Giá trị gốc | Đơn vị gốc | Tương đương | Dễ nhầm |
| --- | --- | --- | --- |
| `0.085` | seconds | 85 ms | Không phải 0,085 ms |
| `0.244` | seconds | 244 ms | Không phải 244 seconds |
| `1.0` | seconds | 1.000 ms | Một giây, không phải 1 ms |
| `850` | milliseconds | 0,85 s | Không phải 850 seconds |
| `10.0` | seconds | 10.000 ms | Outlier 10 giây |

Trong **Field options → Standard options → Unit** (tên UI có thể khác):
- Nếu query trả **seconds**, chọn unit **seconds/duration** phù hợp.
- Nếu query trả **milliseconds** sau nhân 1000, chọn **milliseconds**.
- Nếu Table có nhiều fields duration, đặt **field overrides** cho cột tương ứng.
- Chú ý tự động scale/đơn vị hiển thị: tiêu đề nên rõ “p95 latency (ms)” nếu giá trị thật là ms.

**Unit chỉ định dạng hiển thị**, không tự sửa giá trị query. Việc đặt tên panel `p95 (ms)` khi query vẫn trả `0.95` giây có thể làm người xem hiểu thành **0,95 ms** nếu Unit không được cấu hình đúng.

## 18. Chọn visualization: Stat, Time series, Table và Heatmap

Ba thống kê nên xuất hiện trong một bố cục có chủ đích, thay vì đặt ba con số thiếu mẫu số.

| Visualization | Hữu ích cho | Cấu hình/điểm cần lưu ý |
| --- | --- | --- |
| **Stat** | Mean/p95/p99 gần thời điểm hiện tại | Tên statistic, unit, reducer Last/Last not null, freshness |
| **Time series** | So xu hướng mean/p95/p99 theo thời gian | Tất cả lines phải có unit, scope và window rõ |
| **Table** | So region/route/version, kèm request count và max observed | Sắp xếp theo p95/p99, giữ cột count, không chỉ màu |
| **Heatmap** | Nhìn toàn bộ phân phối duration và đuôi chậm | Nguồn histogram buckets và phép biến đổi đúng; tránh cộng buckets tích lũy |
| **Histogram visualization** | Phân phối durations trong một tập quan sát hoặc dataset | Không đánh đồng một histogram tổng với time series |
| **Logs/Trace view** | Mở request/span chậm làm bằng chứng | Sampling/retention và ID thật |

Một bố cục đề xuất:

```text
[Environment: prod] [Service: checkout] [Region: All] [Last 1h]

TẢI VÀ ĐỘ MỚI
[RPS] [Request count] [Sample age / telemetry health]

ĐỘ TRỄ
[Mean latency] [p95 latency] [p99 latency] [Max observed (nếu có)]

XU HƯỚNG
[Time series: mean, p95, p99] [Heatmap: latency distribution]

KHOANH VÙNG
[Table: route | region | count | mean | p95 | p99 | max observed]

ĐIỀU TRA
[Explore Loki slow requests] [Tempo trace search] [Deploy annotations]
```

**Không để 0 request thành 0 ms đẹp mắt** khi thực tế không thể tính latency do không có observations. Nên hiển thị **No data/Không đủ mẫu** cùng RPS và telemetry health.

## 19. Thiết kế các tên panel và legends sao cho không nhầm thống kê

Một tiêu đề tốt trả lời cả **statistic**, **scope**, **window**, **đơn vị**:

| Tiêu đề mơ hồ | Tiêu đề rõ hơn |
| --- | --- |
| `Latency` | `Checkout mean request latency (ms) — 5m window` |
| `P95` | `Checkout p95 response duration (ms) — prod/ap` |
| `Max latency` | `Max observed request duration from access logs (ms)` |
| `Max P95` | `Highest 5m p95 during selected range (ms)` |
| `Average of latency` | `Request-weighted mean latency from _sum/_count (ms)` |
| `Slow requests` | `Requests exceeding 1s — count/5m` |

**Gợi ý legend:** `Mean (5m)`, `p95 (5m)`, `p99 (5m)`, kèm service/region khi nhiều series. Đừng đặt `Max latency` cho một đường dùng `max_over_time(histogram_quantile(...))` vì nó không phải max request-level.

### 19.1. Khi ghép nhiều vùng

Với hai regions, một line `p95 ap` và một line `p95 eu` mô tả **phân vị vùng**. Một line `p95 global` cần được tính từ **buckets của cả hai vùng**, không lấy trung bình hai lines. Nếu muốn hiển thị chỉ một global p95, group buckets theo `le` sau khi lọc đúng service/environment, rồi tính lại quantile.

### 19.2. Đặt thresholds có căn cứ

Ngưỡng thử nghiệm có thể là:
- Mean latency `> 300 ms` cảnh báo mức bình quân.
- p95 latency `> 1.000 ms` cảnh báo đuôi chậm.
- p99 latency `> 2.000 ms` cảnh báo đuôi rất chậm.

Đây là **giá trị minh họa**, không phải SLO chung cho mọi hệ thống. Việc một p95 vượt ngưỡng không cho biết ngay số users bị ảnh hưởng nếu traffic rất ít hoặc số requests chưa đầy đủ. Cần kết hợp RPS/count, Error rate và mục tiêu sản phẩm.

## 20. SLO: “95% requests dưới 300 ms” không nhất thiết đo tốt nhất bằng p95 đã nội suy

Một latency objective có thể là:

> **Trong cửa sổ SLO, ít nhất 95% các HTTP responses hợp lệ phải có duration không vượt 300 ms.**

Nếu classic histogram có bucket `le="0.3"` (300 ms), có thể trực tiếp tính **tỷ lệ requests không vượt 300 ms**:

```promql
100 *
sum by (service) (
  rate(http_request_duration_seconds_bucket{
    environment="prod",
    le="0.3"
  }[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count{
    environment="prod"
  }[5m])
)
```

Ý nghĩa: **% requests quan sát được trong bucket ≤ 0,3s**. Nó trả lời trực tiếp tỷ lệ đạt threshold trong cửa sổ, thay vì nội suy p95 rồi so với 300 ms.

**Các điều kiện phải kiểm tra:**
- Instrumentation thật sự có bucket **`le="0.3"`**; không có thì không dùng query này nguyên dạng.
- Tử/mẫu cùng service, scope, window và definition; không có dữ liệu không tự thành 0%.
- Requests thành công và lỗi được tính theo quy ước SLO nhất quán.
- Rate window 5 phút có thể không trùng **cửa sổ tính SLO dài hạn**; quy tắc alert cần khác khi vận hành.
- Với native histograms, phép tính tỷ lệ dưới threshold có các hàm/giải pháp khác tùy phiên bản/schema; không tự áp filter `le` nếu metric là native.

### 20.1. p95 và tỷ lệ dưới ngưỡng có thể đồng ý về xu hướng nhưng khác số cụ thể

Với bucket thưa, `histogram_quantile(0.95, ...)` là **ước lượng p95** bằng nội suy; còn tỷ lệ trong bucket **≤0,3s** tính từ count tích lũy ở biên đó. Khi objective đặt đúng **biên bucket có thật**, tỷ lệ trực tiếp có thể phù hợp hơn cho quyết định pass/fail. Hai biểu thức vẫn cần kiểm tra instrumentation, phạm vi và completeness.

## 21. Low traffic: p99 có thể rất nhiễu khi mẫu nhỏ

Giả sử service chỉ có **20 requests trong 5 phút**:
- Nearest-rank p95 nằm ở **request thứ 19**.
- Nearest-rank p99 nằm ở **request thứ 20**, tức **maximum trong 20 requests**.
- Nếu một request dài 10 giây xuất hiện hoặc biến mất giữa các cửa sổ, p99 có thể đổi rất mạnh dù hệ thống chỉ có 20 quan sát.

Trong histogram quantile, p99 còn chịu thêm **sai số bucket interpolation**. Đừng gọi biểu đồ “p99 rất ổn định” khi nó chỉ được tính từ vài requests/cửa sổ.

**Thiết kế khi traffic thấp:**
1. Hiển thị **observed request count** bên cạnh quantile.
2. Cân nhắc cửa sổ dài hơn nếu mục tiêu phân tích phù hợp; ghi rõ sự đánh đổi về độ trễ phát hiện và smoothing.
3. Xây trạng thái **INSUFFICIENT_SAMPLES** theo quy ước thống kê/nghiệp vụ khi cần.
4. Không điền p95/p99 thành 0 khi không có requests.
5. Đối chiếu raw events/traces khi số mẫu ít, nhưng đừng coi sampled traces là dữ liệu đầy đủ.
6. Với rất ít dữ liệu, xem **actual durations** có thể giúp hơn là chỉ nhìn một percentile.

### 21.1. Một vấn đề khác: p95 tốt vì thiếu 5% tail

Giả sử logging bỏ những requests timeout, hoặc instrumentation chỉ ghi requests thành công. p95 có thể giảm vì **các yêu cầu chậm nhất bị loại**. Cần kiểm tra:
- Có duration cho **timeouts/cancellations** không?
- HTTP 5xx có nằm trong tập tính latency không?
- Có retry từ client/gateway khiến tập event không còn là mỗi transaction một quan sát không?
- Collector/log pipeline có drop các sự kiện dài hoặc quá tải không?

Nếu observation coverage thay đổi, so p95 trước/sau deploy có thể sai ngay cả khi phép tính toán thống kê đúng.

## 22. Loki: logs có duration giúp điều tra cực trị, nhưng coverage là điều kiện

Nếu ứng dụng ghi structured logs cho **mỗi response**:

```json
{
  "service_name": "checkout",
  "route": "/payment",
  "region": "ap",
  "status_code": 504,
  "duration_ms": 10000,
  "trace_id": "0123456789abcdef0123456789abcdef"
}
```

Bạn có thể tìm các events chậm bằng LogQL khi labels và JSON parser hỗ trợ:

```logql
{service_name="checkout", region="ap"}
  | json
  | __error__=""
  | duration_ms > 1000
```

Đây là **log query** phục vụ điều tra từng sự kiện, không tự là error rate/p95. Các điều kiện JSON label filter và parse number phụ thuộc loại field và phiên bản Loki; kiểm chứng trong Explore.

Một phép tính **max observed duration_ms trong logs** minh họa bằng unwrapped range:

```logql
max(
  max_over_time(
    {service_name="checkout", region="ap"}
      | json
      | unwrap duration_ms
      | __error__=""
    [5m]
  )
)
```

Nếu có kết quả, đó là **giá trị lớn nhất trong các log samples được chọn** trong 5 phút, sau parse/filters và theo streams được truy vấn. Nó **không** bảo đảm maximum request-level toàn hệ thống nếu:
- Một request không tạo log.
- Loki mất/delay logs hoặc time range/limit sai.
- `duration_ms` chỉ được ghi cho successful responses.
- Một request tạo nhiều log events.
- Logs có duration của **DB call** nhưng dashboard gọi “HTTP response latency”.

**Lưu ý tính năng:** syntax unwrapped numeric/log query phụ thuộc phiên bản LogQL và labels thật. Nếu chưa có giá trị `duration_ms` numeric, đừng chỉ đổi Unit milliseconds trong Grafana rồi cho rằng log text đã thành số.

## 23. Tempo: một trace cực chậm là bằng chứng, không phải global max

Tempo có thể giúp xem **trace/span durations**, dependencies và thời gian chờ. Ví dụ TraceQL tìm traces có hoạt động checkout kéo dài trên 1 giây:

```traceql
{ resource.service.name = "checkout" && duration > 1s }
```

Nếu tìm thấy một trace có span DB wait 9 giây, đó là **bằng chứng cụ thể** để điều tra latency cực trị. Tuy nhiên:

- Trace ID không phải lúc nào tương đương một HTTP response; có thể có **nhiều spans trên một trace**.
- Traces có thể bị **head/tail sampling**, retention, giới hạn search hoặc ingest lag.
- Một trace chậm tìm được **không chứng minh nó là request chậm nhất** trong tất cả requests.
- Phân vị từ sampled traces không tự đại diện p95 của toàn traffic nếu sampling không ngẫu nhiên hoặc trọng số chưa được xử lý.
- Span duration của dependency khác **end-to-end latency** của người dùng.

**Liên kết tín hiệu nên có đường rõ:**

```mermaid
flowchart TD
    A["Grafana: p95/p99 tăng"] --> B["Khoanh service, region, route và thời gian"]
    B --> C["Prometheus: RPS, counts, 5xx, saturation"]
    C --> D["Loki: slow request events và trace_id"]
    D --> E["Tempo: trace/span phù hợp"]
    E --> F["Kiểm tra dependency, retries, queue, deploy"]
    F --> G["Xác minh sau thay đổi bằng metrics và đủ traffic"]
```

Từ một metric aggregate sang một trace cụ thể cần **trace ID hoặc exemplar có thật**, không suy trace ID từ giá trị p95 hay thời gian điểm tăng.

## 24. Alerting: chọn statistic đúng điều kiện cần phản ứng

Một Alert rule “latency high” không đủ mô tả nếu không nói đang theo **mean, p95, p99 hay maximum**.

| Mục tiêu | Loại statistic hữu ích | Rủi ro |
| --- | --- | --- |
| Phát hiện chậm trên diện rộng | Mean cùng RPS và p95 | Mean có thể che tail |
| Phát hiện nhiều người dùng gặp chậm | p95/p99 hoặc tỷ lệ dưới SLO threshold | Low traffic và histogram buckets làm nhiễu |
| Truy nguyên trường hợp cực đoan | Max observed từ nguồn đủ coverage | Một outlier có thể làm cảnh báo quá nhạy |
| Đánh giá SLO 95% dưới 300 ms | Tỷ lệ requests ≤300ms khi có bucket phù hợp | Query phải dùng đúng boundary và time window |
| Phát hiện mất khả năng quan sát | Scrape/ingest health, No Data/Error | Missing data không đồng nghĩa latency 0 |

### 24.1. Vòng đời rule và nhãn

Ví dụ ý tưởng cảnh báo: `checkout p95 > 1s trong 5 phút, traffic đủ lớn, source còn mới`. Việc triển khai thực tế cần:
- Query tính **p95 đúng grain** service/region; unit seconds.
- Điều kiện ngưỡng, **evaluation interval**, **pending period** và các biến phụ thuộc được định nghĩa.
- Chính sách xử lý **No Data/Error**.
- Có tín hiệu riêng cho **zero/low traffic** để không kết luận “p95 OK”.
- Labels `service, environment, region, severity, team` phục vụ routing.
- Runbook/link tới dashboard metrics và Explore.

**Không** chọn threshold max 10 giây và áp vào p95 hoặc ngược lại chỉ vì cả hai cùng đơn vị giây. Thay đổi loại statistic làm thay đổi câu hỏi cảnh báo.

### 24.2. Alert list và annotations giúp đọc diễn biến

Có thể đặt **Alert list** cạnh Time series mean/p95 và **annotations** đánh dấu deploy/rollback, nhưng:
- Alert list hiển thị **trạng thái evaluation**, không tính thay p95.
- Annotation cho biết sự kiện thay đổi gần thời điểm metric biến động, không chứng minh nguyên nhân.
- Alert Firing có thể trễ hơn spike do pending/evaluation/ingest; điều tra dùng **metrics và time range thật**.
- Một panel màu xanh không đảm bảo dữ liệu mới hoặc đủ requests; cần freshness/count.

## 25. Case study: p95 tăng sau deploy nhưng mean vẫn “đẹp”

Giả định hệ thống checkout production có rolling deploy version mới. Dashboard hiển thị:

| Giai đoạn | Requests/5m | Mean | p95 | p99 | Max observed từ access logs |
| --- | ---: | ---: | ---: | ---: | ---: |
| Trước deploy | 30.000 | 150 ms | 350 ms | 900 ms | 4.000 ms |
| Sau deploy | 30.000 | 190 ms | 1.400 ms | 3.600 ms | 12.000 ms |
| Sau rollback | 29.500 | 155 ms | 380 ms | 940 ms | 4.500 ms |

Đây là **dữ liệu giả định**, dùng để thực hành tư duy điều tra, không phải ngưỡng chuẩn. Nguồn max được ghi cụ thể là **access logs** thay vì gán nó là giá trị max sẵn có từ Prometheus histogram.

### 25.1. Nếu chỉ nhìn mean, người trực ca có thể bỏ sót điều gì?

Mean tăng từ 150 ms lên 190 ms, mức tăng khoảng 27%. Một người có thể nhận xét “vẫn dưới 200ms”. Nhưng p95 tăng **4 lần**, p99 tăng **4 lần**, max quan sát tăng lên 12 giây. Điều này cho thấy **đuôi chậm nghiêm trọng**, phù hợp giả thuyết một nhóm requests bị timeout hoặc retry, dù phần lớn vẫn nhanh.

### 25.2. Điều tra có kiểm chứng

1. **Xác nhận phạm vi:** prod/checkout, cùng region, route, versions và cùng cách đo latency trước/sau.
2. **Kiểm tra RPS/count:** requests/5m vẫn khoảng 30.000, nên biến động quantile không chỉ do traffic về 0.
3. **Đọc metrics:** p95/p99 tăng có cùng thời điểm với queue depth, DB connection pending, error rate không?
4. **Đọc annotation deploy:** có sự kiện trước spike, nhưng chỉ là giả thuyết; kiểm tra thứ tự thời gian.
5. **Phân tách theo version:** nếu version mới p95 cao còn version cũ ổn định, bằng chứng ủng hộ liên hệ deploy mạnh hơn.
6. **Khám phá logs Loki:** tìm request chậm, timeout, retries và trace IDs có thật trong khung thời gian.
7. **Mở traces Tempo:** xem requests chậm thực sự có span nào tăng duration; lưu ý sampling.
8. **Đối chiếu sau rollback:** p95/p99 giảm khi RPS còn tương đương, hỗ trợ đánh giá tác động nhưng vẫn cần kiểm tra các thay đổi đồng thời.
9. **Xác minh dữ liệu:** query buckets, units, sample completeness và rule definitions không đổi qua deploy.
10. **Báo cáo:** nêu cả mean/p95/p99/max observed, số requests, error rate, scope, window và độ tin cậy nguồn.

**Bài học:** cùng một hệ thống có thể đạt mean latency tương đối thấp trong khi một nhóm khách hàng chịu latency rất cao. Vì vậy, **một con số trung bình không đủ làm thông tin quyết định**.

## 26. Thực hành Grafana: tạo bộ panel có cùng phạm vi đo

Bài thực hành thực hiện trên **dashboard thử nghiệm hoặc bản sao có quyền sửa**, dùng tên metric thật của datasource. Nếu môi trường không có histogram hoặc logs/traces, làm phần tương ứng trên dữ liệu minh họa và ghi rõ giới hạn.

### Bước 1 — Kiểm tra instrumentation trong Explore

Trong Explore Prometheus:
1. Tìm các metric `*_bucket`, `*_sum`, `*_count` hoặc native histogram tương ứng.
2. Xác định metric là **classic histogram, native histogram, Summary hay gauge**.
3. Kiểm tra `le`, labels `service, region, route, status`, units và nguồn tạo histogram.
4. Chọn time range có **traffic** và các mẫu còn mới; kiểm tra `up` hoặc telemetry health theo mô hình hệ thống.

### Bước 2 — Tạo Mean latency

Dùng biểu thức `sum(rate(_sum[5m])) / sum(rate(_count[5m]))` nhóm theo `service, region`. Đặt Unit seconds nếu không nhân 1000. Đối chiếu request count/rate để tránh đánh giá khi denominator bằng 0.

### Bước 3 — Tạo p50/p95/p99

Sao chép khung `histogram_quantile(q, sum by(le, service, region)(rate(_bucket[5m])))` và thay `q = 0.50, 0.95, 0.99`. Xác nhận tất cả cùng window, labels và units. Không dùng `avg(p95_by_pod)`.

### Bước 4 — Tạo Time series và Stat

- Time series có mean, p95, p99, nhãn rõ `(5m)` và unit.
- Stat cho một statistic được chọn, ghi **Last**, **Last non-null** hoặc reducer cụ thể.
- Đặt RPS/requests và freshness cạnh Stat để nhận diện low/no traffic.
- Nếu reducer `Max` trên p95 time series, đổi title thành **“Highest p95 over selected time range”**; không gọi nó max request duration.

### Bước 5 — Tạo Table theo region hoặc route

Hiển thị `service, region/route, request count, mean, p95, p99` từ những queries đã chuẩn hóa grain. Nếu có SQL events đầy đủ, thêm `max_observed_ms`. Không join SQL rows theo `service` duy nhất khi còn nhiều regions/status codes.

### Bước 6 — Kiểm tra histogram và Heatmap

Nếu có classic histogram:
1. Xác minh các bucket counts **tích lũy**.
2. Dùng datasource/visualization hoặc transformations được phiên bản hỗ trợ để tạo Heatmap phân phối.
3. Kiểm tra pipeline hiển thị **đúng bin counts** chứ không cộng chồng cumulative buckets.
4. Đối chiếu p95 trên Heatmap với PromQL và hiểu sai số bucket interpolation.
5. Ghi rõ biên bucket hữu hạn cao nhất; không coi bucket `+Inf` là một duration max.

### Bước 7 — Thử low traffic và No Data

Chọn route hiếm hoặc cửa sổ không có traffic:
- Xác nhận mean/p95 có giá trị hợp lệ hay không.
- Kiểm tra `rate(_count)` hoặc số requests đã quan sát.
- Không cấu hình mapping `null → 0 ms` một cách vô điều kiện.
- Kiểm tra series có stale/thiếu scrape không, không chỉ chọn Last non-null.

### Bước 8 — Tìm request cực chậm

Nếu Loki có duration log field, dùng query lọc >1 giây hoặc max log duration như phần 22. Mở trace ID có thật trong Tempo (nếu có) và giải thích quan hệ giữa **span duration**, **request duration** và **sampling**. Không khẳng định trace được tìm thấy là “request chậm nhất” nếu không chứng minh coverage.

### Bước 9 — Kiểm thử các mức tổng hợp

Đặt filter:
- service = checkout, region = ap.
- service = checkout, region = eu.
- service = checkout, region = All.

Khi gộp regions, xác minh mean được tính từ **sum/count** và p95 được tính lại từ **buckets**, không bình quân các số đã hiển thị. Khi chọn `All`, kiểm tra có trộn environments hoặc requests khác định nghĩa không.

### Bước 10 — Lưu và đọc lại

Save dashboard theo quyền; nếu dashboard quản lý bằng **Git/provisioning**, cập nhật nguồn đúng quy trình hoặc lưu bản sao. Reload và kiểm tra:
- Time range, query windows, step, refresh.
- PromQL, labels, histogram type.
- Units, aliases, thresholds, reducers.
- Cases low/no traffic và dữ liệu stale.
- Data links sang Loki/Tempo, annotations và các rules liên quan nếu đã cấu hình.

## 27. Bảng chẩn đoán nhanh khi mean, p95 và max “không hợp lý”

| Triệu chứng | Nghi vấn | Kiểm tra/sửa |
| --- | --- | --- |
| Mean thấp nhưng p95 cao | Đuôi chậm; một nhóm requests chịu ảnh hưởng | Xem p99, phân phối, route/region, logs/traces |
| Max cực cao nhưng p95 ổn định | Một ít outliers hoặc measurement issue | Xem raw events, count, retries, timeout |
| Mean của toàn service sai so với traffic | Đã lấy trung bình mean từng instance không trọng số | Tổng duration và count trước khi chia |
| p95 global bằng trung bình p95 regions | Quantiles bị tổng hợp sai | Gộp histogram buckets rồi tính p95 |
| p95 từ SQL khác Prometheus | Thuật toán quantile, bucket interpolation, scope hoặc sampling | So distribution, boundaries, source coverage |
| Heatmap có counts lớn bất thường | Cộng các classic cumulative buckets | Chuyển cumulative counts thành bin counts đúng |
| `max_over_time(p95)` bị gọi “Max request latency” | Nhầm maximum của statistic với maximum raw event | Sửa tên panel, chọn nguồn max request-level |
| p99 nhảy liên tục trên route hiếm | Số mẫu nhỏ và tail percentile nhiễu | Hiển thị request count, cân nhắc window phù hợp |
| p95 giảm về No data sau deploy | Histogram metric/labels thay đổi hoặc mất samples | Explore _bucket/_count, scrape health |
| Mean 0ms khi RPS 0 | Null/zero denominator bị fill 0 | Giữ No data, thêm traffic/freshness |
| p95 0.9 nhưng dashboard ghi 0.9ms | Query seconds, unit sai | Đặt seconds hoặc nhân 1000 và dùng ms |
| p95 đứng yên mặc dù logs thấy timeout | Timeout không được instrument hoặc logs khác scope | Kiểm tra boundary/status/sampling |
| p95 rất thấp nhưng users than chậm | Đo server-side không bao gồm network/queue/client | So client/gateway/app boundaries |
| Một bản deploy làm p95 khác các pods | Cấu hình buckets/labels không đồng nhất | Kiểm tra exporter/histogram schema giữa versions |
| p95 có giá trị nhưng sample age đã cũ | Last non-null che stale data | Thêm freshness indicator và alert telemetry |
| p95 tăng nhưng error rate 0% | Latency và errors là tín hiệu khác nhau | Xem timeout boundary, cancellation, RPS |
| “Max” giảm khi bật sampling | Chỉ đo maximum tập mẫu ít hơn | Đọc sampling policy/retention |
| Alert p95 Firing nhưng panel nhìn dưới threshold | Rule window/scope khác dashboard hoặc pending | So evaluation, units, labels và time range |

## 28. Checklist nghiệm thu và câu hỏi tự đánh giá

### 28.1. Checklist trước khi công bố dashboard độ trễ

- [ ] Tôi ghi rõ **latency đo từ đâu đến đâu**, những requests nào được bao gồm.
- [ ] Tôi biết metric đang là **classic/native histogram, Summary, gauge hay raw events**.
- [ ] Mean được tính **tổng duration / tổng observations** theo cùng grain/window.
- [ ] Khi gộp instances, mean dùng **sum(_sum) / sum(_count)**, không bình quân các mean.
- [ ] p95/p99 được tính từ **phân phối kết hợp đúng**, không trung bình p95 vùng/pod.
- [ ] Với classic histogram, tôi giữ `le` cho `histogram_quantile` và hiểu buckets tích lũy.
- [ ] Tôi hiểu **bucket interpolation** làm p95 ước lượng khác raw percentile.
- [ ] “Max” trên panel ghi rõ là **max request observed**, **max sampled gauge** hay **max p95 over time**.
- [ ] Tôi không khẳng định Prometheus histogram cung cấp **exact request maximum** nếu thực tế không có.
- [ ] Tôi hiển thị **request count/RPS và sample freshness** cạnh các thống kê latency.
- [ ] Tôi biết **dashboard time range**, **rate window**, **step** và **auto-refresh** khác nhau.
- [ ] Tôi dùng đúng đơn vị **seconds/ms**, không chuyển hai lần.
- [ ] Một percentile trên **low traffic** được giải thích/đánh dấu không đủ mẫu khi cần.
- [ ] Null, No data, NaN/Inf, zero traffic không bị biến thành **0ms hợp lệ**.
- [ ] Tôi không trộn environment, region, route, status hoặc đo khác boundary khi so các lines.
- [ ] Tôi không lấy **mean của các mean theo phút** làm mean toàn khoảng nếu traffic khác nhau.
- [ ] Nếu dùng SLO threshold, tôi xét **% requests dưới ngưỡng** từ bucket phù hợp khi có.
- [ ] Logs Loki và traces Tempo được dùng làm bằng chứng có điều kiện về sampling/coverage.
- [ ] Alert rules sử dụng statistic/units/No Data policy đúng, không mượn reducer sai từ panel.
- [ ] Tôi đã kiểm tra **Explore/Inspect**, source query và Save/reload/provisioning.

### 28.2. Câu hỏi

**Câu hỏi 1 — số học:** Có 94 requests ở 100 ms, 5 requests ở 1 giây và 1 request ở 10 giây. Tính mean, p95 theo nearest-rank và maximum. Vì sao ba số khác nhau?

**Câu hỏi 2 — mean của hai instances:** A có 100 requests với mean 100 ms; B có 5 requests với mean 1.000 ms. Vì sao `(100+1000)/2` sai và mean đúng là bao nhiêu?

**Câu hỏi 3 — p95 nhiều pods:** Vì sao không được `avg(p95_by_pod)` thành p95 toàn service? Query PromQL classic histogram đúng phải giữ label nào trong `sum by(...)`?

**Câu hỏi 4 — maximum:** `max_over_time(service_p95[1h])` thực sự đo đại lượng nào? Muốn biết duration request chậm nhất của một tập cần dữ liệu gì?

**Câu hỏi 5 — cửa sổ:** Dashboard `Last 1h`, query `rate(_bucket[5m])` và step 1m. Mỗi điểm p95 trên biểu đồ có nghĩa gì? Stat dùng Max reducer cho một giờ có ra max request latency không?

**Câu hỏi 6 — histogram:** Vì sao không cộng trực tiếp các giá trị `_bucket{le}` để tính tổng requests? Bucket `le="+Inf"` cho biết điều gì?

**Câu hỏi 7 — low traffic:** Một route có 20 requests/5m và p99 tăng từ 100 ms lên 10 giây. Nêu hai lý do không nên dùng riêng p99 để kết luận toàn hệ thống suy giảm nghiêm trọng.

**Câu hỏi 8 — SLO:** Nếu objective là “95% requests dưới hoặc bằng 300ms” và classic histogram có `le="0.3"`, bạn sẽ chọn phép đo nào để kiểm tra trực tiếp tỉ lệ đạt?

**Câu hỏi 9 — tương quan:** p95 tăng mạnh ngay sau deploy annotation. Cần kiểm tra gì trong Prometheus, Loki và Tempo trước khi nói deploy là nguyên nhân?

### 28.3. Đáp án định hướng

1. Mean = **244 ms**, p95 nearest-rank = **1.000 ms**, max = **10.000 ms**. Mean bình quân mọi requests; p95 là ngưỡng phân phối; max là cực trị một quan sát.
2. Phải dùng trọng số số requests: `(100×100 + 5×1000)/105 ≈ 142,86ms`; `550ms` là trung bình hai nhóm, không phải request-level mean.
3. Quantiles không thể gộp từ số p95 cuối; phải **sum histogram bucket rates trước**, giữ `le` và những dimensions mong muốn như `service, region`, rồi tính `histogram_quantile`.
4. Nó đo **giá trị p95 lớn nhất trong các mẫu p95 của 1h**, không phải max request. Exact observed max cần raw events hoặc instrumentation có ghi cực trị với coverage rõ.
5. Mỗi điểm p95 đại diện cửa sổ **5 phút trượt** quanh thời điểm evaluation. Max reducer là **p95 cao nhất** của các điểm đó, không phải request max hay p95 của cả giờ.
6. Classic buckets **tích lũy**, cộng sẽ đếm trùng. Bucket `+Inf` chứa tổng quan sát phù hợp histogram, không tiết lộ duration lớn nhất.
7. Tập mẫu nhỏ khiến tail quantile biến động mạnh; một outlier có thể chi phối. Còn có bucket interpolation, sampling hoặc định nghĩa request khác nhau. Cần count, p95, RPS và raw events.
8. Dùng **bucket count ≤0.3s chia cho total count**, cùng labels/window, mẫu số dương; tính % requests đạt ngưỡng, thay vì chỉ so p95 đã nội suy.
9. Kiểm tra **RPS/count/error rate/p95 phân tách version và region, histogram units/buckets, deployment timing**, log timeout/retry trong Loki, trace/span của Tempo, ảnh hưởng trước/sau và các giả thuyết khác như DB saturation.

**Ghi nhớ:** **trung bình kể chuyện tổng thời gian bình quân, phân vị cho biết ngưỡng của phần lớn requests và phần đuôi chậm, còn giá trị cực đại cho biết trường hợp xấu nhất *đã được quan sát***. Trong Grafana, các con số này chỉ đáng tin nếu được **tính đúng nguồn phân phối, đúng grain, time window, đơn vị và độ phủ**. Đừng gọi “max của p95” là “max request”; đừng trung bình các p95; hãy đặt count/freshness cạnh latency và đối chiếu với Loki/Tempo trước khi kết luận hệ thống đã khỏe hay có sự cố.

