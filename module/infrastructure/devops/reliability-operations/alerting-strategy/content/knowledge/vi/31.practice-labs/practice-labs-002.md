# Xây dựng chiến lược cảnh báo cho một dịch vụ có SLO

Bài thực hành thuộc module **DEVOPS_ALERTING_STRATEGY**. Bạn sẽ thiết kế chiến lược cảnh báo cho dịch vụ checkout giả lập, bắt đầu từ mục tiêu độ tin cậy người dùng cần, chuyển mục tiêu thành SLI/SLO, xây cảnh báo burn rate và cảnh báo triệu chứng, sau đó định tuyến tới đội trực, viết runbook và kiểm thử toàn bộ đường truyền.

Kết quả cần đạt không phải là một tập hợp alert rule riêng lẻ. Bạn cần chứng minh khi người dùng gặp sự cố, hệ thống phát hiện đủ sớm, cảnh báo mang đúng phạm vi, đến đúng người và dẫn tới hành động có thể khôi phục dịch vụ.

## 1. Bối cảnh bài lab

Bạn là người phụ trách reliability cho **checkout-api**, một dịch vụ xử lý bước thanh toán và tạo đơn hàng. Dịch vụ chạy production ở hai region, nhận lưu lượng liên tục và phụ thuộc vào database, payment provider cùng order event pipeline.

Các giả định ban đầu:

| Thuộc tính | Giá trị giả lập |
|---|---|
| Service | checkout-api |
| Environment | prod |
| Owner | payments-platform |
| Regions | ap-southeast-1, ap-southeast-2 |
| SLO availability | 99,9% trong cửa sổ 30 ngày |
| Error budget | 0,1% request hợp lệ |
| Alert evaluation | Mỗi 30 giây |
| Metrics | Prometheus |
| Notification | Alertmanager, paging và team chat |
| Runbook | Tài liệu xử lý sự cố checkout |

SLO 99,9% theo request có nghĩa tối đa 0,1% request đủ điều kiện được phép là bad trong cửa sổ 30 ngày. Đây là request-based SLO, nên error budget là tỷ lệ request lỗi được phép, không phải tự động quy đổi thành số phút downtime. Nếu dịch vụ nhận 10 triệu request trong kỳ, ngân sách lỗi tương ứng khoảng 10.000 bad request theo định nghĩa SLI đã thống nhất.

### Mục tiêu nghiệp vụ

Người dùng phải có thể hoàn tất thanh toán và nhận xác nhận đơn hàng. Một request HTTP 200 ở endpoint tạo payment intent chưa chứng minh giao dịch đã hoàn tất; cần xác định rõ kết quả nào được tính là good event.

Trong bài lab, dùng metric giả định:

- **http_requests_total**: counter tổng số request.
- Labels gồm **service**, **environment**, **region**, **route**, **outcome**.
- **outcome="good"** cho request hoàn tất đúng hợp đồng.
- **outcome="bad"** cho lỗi phía dịch vụ, timeout hoặc kết quả không đáp ứng hợp đồng.
- Client error hoặc thao tác bị người dùng hủy hợp lệ được phân loại theo chính sách SLI đã thống nhất, không tự động tính là lỗi dịch vụ.

Tên metric và nhãn là giả định để thực hành. Khi triển khai thực tế, cần đối chiếu instrumentation của ứng dụng và kiểm tra label cardinality.

## 2. Bước 1 — Viết SLI và SLO

Trước khi viết PromQL, ghi định nghĩa SLI thành văn bản để đội sản phẩm, đội dịch vụ và đội trực hiểu giống nhau.

**SLI availability**:

good request / eligible request

Trong đó:

- Eligible request là request thuộc phạm vi checkout production và đủ điều kiện tính SLO.
- Good request là request hoàn tất theo hợp đồng nghiệp vụ trong thời gian chấp nhận được.
- Bad request là request thất bại do dịch vụ hoặc phụ thuộc thuộc trách nhiệm của dịch vụ.
- Request bị hủy có chủ đích hoặc bị từ chối do dữ liệu đầu vào không hợp lệ chỉ được loại trừ nếu định nghĩa SLI quy định rõ.

**SLO**:

- Mục tiêu: 99,9% good request.
- Cửa sổ: rolling 30 ngày.
- Error ratio mục tiêu tối đa: 0,001.
- Error budget: 0,1% eligible request trong cửa sổ.

Đừng đưa mọi HTTP 4xx vào bad event nếu chúng phản ánh lỗi đầu vào hợp lệ từ client. Ngược lại, nếu hệ thống trả 200 nhưng không tạo đơn hoặc giao dịch bị mất, chỉ dựa trên status code sẽ đánh giá sai sức khỏe dịch vụ. Với hành trình nghiệp vụ, có thể cần thêm SLI completion từ business event hoặc đối soát giao dịch.

### Ghi lại hợp đồng SLI

| Thành phần | Câu trả lời cần có |
|---|---|
| Đối tượng đo | Request checkout đủ điều kiện trong production |
| Good event | Request được xử lý và trả kết quả đúng hợp đồng |
| Bad event | Lỗi phía dịch vụ, timeout hoặc kết quả không hoàn tất |
| Exclusion | Hủy hợp lệ và lỗi đầu vào được định nghĩa rõ |
| Cửa sổ | Rolling 30 ngày |
| Owner | Payments platform |
| Nguồn dữ liệu | Counter được instrument tại service và business outcome |

**Bài tập:** viết lại định nghĩa good/bad event cho một dịch vụ khác như login, search hoặc order-history. Nếu hai người chấm cùng một request mà kết quả khác nhau, hợp đồng SLI chưa đủ rõ.

## 3. Bước 2 — Tạo truy vấn SLI trong Prometheus

Tỷ lệ lỗi trong 5 phút:

~~~promql
sum by (service, environment) (
  rate(http_requests_total{
    service="checkout-api",
    environment="prod",
    outcome="bad"
  }[5m])
)
/
sum by (service, environment) (
  rate(http_requests_total{
    service="checkout-api",
    environment="prod"
  }[5m])
)
~~~

Tỷ lệ good request là một trừ đi error ratio nếu good và bad bao phủ toàn bộ eligible request theo cùng định nghĩa. Nếu có trạng thái chưa phân loại, phải xử lý rõ trước khi dùng phép bù này.

Tổng request rate:

~~~promql
sum by (service, environment) (
  rate(http_requests_total{
    service="checkout-api",
    environment="prod"
  }[5m])
)
~~~

Tỷ lệ lỗi theo region để phát hiện lỗi cục bộ:

~~~promql
sum by (service, environment, region) (
  rate(http_requests_total{
    service="checkout-api",
    environment="prod",
    outcome="bad"
  }[5m])
)
/
sum by (service, environment, region) (
  rate(http_requests_total{
    service="checkout-api",
    environment="prod"
  }[5m])
)
~~~

### Kiểm tra dữ liệu trước khi tin vào SLI

- Tử số và mẫu số phải dùng cùng phạm vi service, environment, region và loại request.
- Mẫu số bằng 0 không có nghĩa dịch vụ đạt 100%; phép chia không có dữ liệu không phải bằng chứng khỏe mạnh.
- Có thể thêm điều kiện lưu lượng tối thiểu cho alert tỷ lệ, nhưng cần synthetic monitoring để bảo vệ thời gian ít traffic.
- Kiểm tra counter reset và scrape gap; rate() cần đủ sample trong range window.
- Không dùng label có cardinality cao như user ID, order ID hoặc request ID.

**Bài tập:** tạo dashboard với error ratio, request rate và phân đoạn theo region. Xác nhận tổng hợp toàn service không che khuất một region có tỷ lệ lỗi cao.

## 4. Bước 3 — Tính error budget và burn rate

Với SLO 99,9%:

- Error ratio cho phép: 1 - 0.999 = 0.001.
- Burn rate = error ratio quan sát / error ratio cho phép.
- Burn rate 1 nghĩa là tiêu thụ ngân sách đúng tốc độ dự kiến của SLO.
- Burn rate 10 nghĩa là tiêu thụ ngân sách nhanh gấp 10 lần tốc độ đó.

Ví dụ, error ratio hiện tại là 1,44%:

0.0144 / 0.001 = 14.4x burn rate

Nếu mức này kéo dài trong một giờ, nó tiêu thụ khoảng 2% ngân sách lỗi 30 ngày (14,4 × 1 giờ / 720 giờ). Phép tính này giả định tốc độ lỗi ổn định trong khoảng đó.

### Vì sao dùng nhiều cửa sổ?

Cửa sổ dài xác nhận mức tiêu thụ ngân sách có ý nghĩa; cửa sổ ngắn xác nhận sự cố vẫn đang diễn ra. Kết hợp hai cửa sổ giúp tránh page do một spike ngắn đã tự hết, đồng thời không chờ cửa sổ dài hoàn tất mới phát hiện sự cố.

Hai mức thực hành phổ biến cho SLO cửa sổ 30 ngày:

| Mức | Burn rate | Cửa sổ dài | Cửa sổ ngắn | Hành động gợi ý |
|---|---:|---:|---:|---|
| Fast burn | 14,4x | 1 giờ | 5 phút | Page đội trực |
| Sustained burn | 6x | 6 giờ | 30 phút | Page hoặc tạo incident ưu tiên cao theo mô hình trực |

Với 14,4x trong một giờ, mức tiêu thụ ngân sách xấp xỉ 2%. Với 6x trong sáu giờ, mức tiêu thụ xấp xỉ 5%. Các mức này là điểm khởi đầu thường dùng; cần hiệu chỉnh theo SLO, lưu lượng, thời gian phản ứng và chi phí của false positive.

## 5. Bước 4 — Tạo recording rules cho burn rate

Để tránh lặp lại biểu thức dài trong alert rule, tạo recording rules cho error ratio ở các cửa sổ cần thiết.

~~~yaml
groups:
  - name: checkout-slo-recording
    interval: 30s
    rules:
      - record: service:sli_error_ratio:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{
              service="checkout-api",
              environment="prod",
              outcome="bad"
            }[5m])
          )
          /
          sum by (service, environment) (
            rate(http_requests_total{
              service="checkout-api",
              environment="prod"
            }[5m])
          )

      - record: service:sli_error_ratio:rate1h
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{
              service="checkout-api",
              environment="prod",
              outcome="bad"
            }[1h])
          )
          /
          sum by (service, environment) (
            rate(http_requests_total{
              service="checkout-api",
              environment="prod"
            }[1h])
          )

      - record: service:sli_error_ratio:rate30m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{
              service="checkout-api",
              environment="prod",
              outcome="bad"
            }[30m])
          )
          /
          sum by (service, environment) (
            rate(http_requests_total{
              service="checkout-api",
              environment="prod"
            }[30m])
          )

      - record: service:sli_error_ratio:rate6h
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{
              service="checkout-api",
              environment="prod",
              outcome="bad"
            }[6h])
          )
          /
          sum by (service, environment) (
            rate(http_requests_total{
              service="checkout-api",
              environment="prod"
            }[6h])
          )
~~~

Các rule trên giả định có đủ request và series tương ứng. Trong production, cần kiểm tra trường hợp denominator bằng 0, metric biến mất và dữ liệu scrape bị stale. Có thể tạo recording rule có guard theo request rate hoặc xử lý missing data bằng alert riêng; đừng thay missing series thành zero mà không hiểu semantics.

**Bài tập:** chạy các recording rule trên dữ liệu staging, so sánh error ratio theo 5m, 30m, 1h và 6h khi tạo một đợt lỗi ngắn rồi một đợt lỗi kéo dài.

## 6. Bước 5 — Tạo cảnh báo burn rate

### Fast burn — page

~~~yaml
- alert: CheckoutSLOFastBurn
  expr: |
    (
      service:sli_error_ratio:rate1h{
        service="checkout-api",
        environment="prod"
      } > 14.4 * 0.001
    )
    and on (service, environment)
    (
      service:sli_error_ratio:rate5m{
        service="checkout-api",
        environment="prod"
      } > 14.4 * 0.001
    )
  for: 2m
  labels:
    service: checkout-api
    environment: prod
    severity: critical
    team: payments-platform
    slo: checkout-availability
  annotations:
    summary: "Checkout is consuming its error budget rapidly"
    description: >-
      Error ratio is above 14.4x burn rate on both 1h and 5m windows.
      Check affected regions, recent deployments and payment dependencies.
    runbook_url: "https://runbooks.example.invalid/checkout/slo-fast-burn"
~~~

### Sustained burn — cảnh báo kéo dài

~~~yaml
- alert: CheckoutSLOSustainedBurn
  expr: |
    (
      service:sli_error_ratio:rate6h{
        service="checkout-api",
        environment="prod"
      } > 6 * 0.001
    )
    and on (service, environment)
    (
      service:sli_error_ratio:rate30m{
        service="checkout-api",
        environment="prod"
      } > 6 * 0.001
    )
  for: 5m
  labels:
    service: checkout-api
    environment: prod
    severity: warning
    team: payments-platform
    slo: checkout-availability
  annotations:
    summary: "Checkout has a sustained SLO burn"
    description: >-
      Error ratio is above 6x burn rate on both 6h and 30m windows.
      Review the error budget trend and plan mitigation.
    runbook_url: "https://runbooks.example.invalid/checkout/slo-sustained-burn"
~~~

Tham số for là thời gian điều kiện phải duy trì trước khi alert firing; nó không thay thế các cửa sổ burn rate. Fast burn có thể cần for ngắn hơn sustained burn để giảm độ trễ. Các giá trị trong ví dụ cần được kiểm tra cùng evaluation interval và yêu cầu phát hiện thực tế.

URL .invalid chỉ là placeholder minh họa. Thay bằng runbook nội bộ đã xác thực trước khi triển khai.

### Bài tập phân tích

Với SLO 99,9%, xác định kết quả cho các tình huống:

| Error ratio | Burn rate | Diễn giải |
|---:|---:|---|
| 0,05% | 0,5x | Đang tiêu thụ chậm hơn tốc độ ngân sách |
| 0,1% | 1x | Đúng tốc độ ngân sách |
| 0,6% | 6x | Có thể kích hoạt sustained burn nếu đủ hai cửa sổ |
| 1,44% | 14,4x | Có thể kích hoạt fast burn nếu đủ hai cửa sổ |
| 5% | 50x | Sự cố nghiêm trọng nếu lưu lượng và mẫu đủ tin cậy |

Đừng đánh giá chỉ bằng một điểm đo. Kiểm tra cả cửa sổ dài, cửa sổ ngắn, volume và phạm vi ảnh hưởng.

## 7. Bước 6 — Bổ sung cảnh báo triệu chứng và telemetry

Burn-rate alert bảo vệ SLO tổng thể. Cần thêm một số cảnh báo giúp khoanh vùng nguyên nhân.

### Latency p95

Giả sử ứng dụng xuất histogram http_request_duration_seconds_bucket:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, environment, region) (
    rate(http_request_duration_seconds_bucket{
      service="checkout-api",
      environment="prod"
    }[5m])
  )
)
~~~

Có thể cảnh báo khi p95 vượt ngưỡng đã thống nhất và có đủ lưu lượng. Không dùng average latency thay cho percentile khi tail latency ảnh hưởng trải nghiệm người dùng.

### Một region bị lỗi

~~~promql
(
  sum by (service, environment, region) (
    rate(http_requests_total{
      service="checkout-api",
      environment="prod",
      outcome="bad"
    }[5m])
  )
  /
  sum by (service, environment, region) (
    rate(http_requests_total{
      service="checkout-api",
      environment="prod"
    }[5m])
  )
) > 0.05
~~~

Thêm điều kiện request rate tối thiểu phù hợp cho region. Nếu region có traffic thấp, dùng synthetic probe độc lập để vẫn phát hiện lỗi.

### Target không scrape được

~~~promql
up{job="checkout-api", environment="prod"} == 0
~~~

Nếu target hoặc series biến mất hoàn toàn, up == 0 có thể không trả kết quả; cân nhắc alert absent_over_time cho phạm vi target mong đợi và kiểm tra service discovery.

### Synthetic checkout

Giả sử probe phát gauge checkout_synthetic_success bằng 1 khi hoàn tất hành trình thử nghiệm và 0 khi thất bại:

~~~promql
avg_over_time(
  checkout_synthetic_success{
    environment="prod"
  }[10m]
) < 0.9
and
count_over_time(
  checkout_synthetic_success{
    environment="prod"
  }[10m]
) >= 5
~~~

Tạo alert riêng khi chuỗi synthetic biến mất. Không có sample không có nghĩa probe thành công. Synthetic test cần dùng tài khoản và dữ liệu an toàn, không tạo thanh toán thật.

## 8. Bước 7 — Thiết kế nhãn và nội dung cảnh báo

Mỗi alert cần đủ nhãn để định tuyến và nhóm:

| Label | Ví dụ | Mục đích |
|---|---|---|
| service | checkout-api | Dịch vụ bị ảnh hưởng |
| environment | prod | Tách production và non-production |
| severity | critical, warning | Mức phản ứng |
| team | payments-platform | Owner và lịch trực |
| region | ap-southeast-1 | Khoanh vùng lỗi |
| slo | checkout-availability | Mục tiêu độ tin cậy liên quan |

Không đưa order ID, user ID, email, request ID hoặc trace ID vào label. Những giá trị này có cardinality cao hoặc có thể nhạy cảm; dùng log và trace để điều tra chi tiết.

Annotations cần trả lời:

- Điều gì đang xảy ra?
- Giá trị hiện tại và ngưỡng là bao nhiêu?
- Cửa sổ đo là gì?
- Người dùng hoặc region nào có thể bị ảnh hưởng?
- Dashboard nào đã lọc đúng phạm vi?
- Runbook nào hướng dẫn hành động đầu tiên?

Ví dụ summary tốt: **Checkout SLO fast burn in ap-southeast-1**. Summary chung chung như **Alert firing** không giúp người trực ưu tiên.

## 9. Bước 8 — Định tuyến, grouping và inhibition

Ví dụ cấu hình Alertmanager rút gọn:

~~~yaml
route:
  receiver: default-team
  group_by: [alertname, service, environment, team, region]
  group_wait: 10s
  group_interval: 2m
  repeat_interval: 30m
  routes:
    - matchers:
        - severity="critical"
        - environment="prod"
      receiver: payments-pager

    - matchers:
        - severity="warning"
      receiver: payments-chat

receivers:
  - name: default-team
  - name: payments-pager
    # Khai báo paging integration theo cấu hình triển khai.
  - name: payments-chat
    # Khai báo chat integration theo cấu hình triển khai.
~~~

Đây là cấu hình minh họa. Receiver thực tế cần có integration, secret, TLS, timeout và policy retry được quản lý an toàn.

Chọn group_by theo phạm vi có thể xử lý cùng nhau. Giữ region nếu hai vùng có thể gặp lỗi độc lập và cần hành động riêng. group_wait điều khiển thông báo đầu tiên, group_interval điều khiển cập nhật group, còn repeat_interval nhắc lại khi alert vẫn firing.

### Inhibition có phạm vi

Có thể dùng cảnh báo CheckoutRegionUnavailable để ức chế một số cảnh báo con cùng service, environment và region nếu cảnh báo cha đã giải thích đúng nguyên nhân. Không ức chế mọi cảnh báo checkout chỉ vì có một region down; lỗi độc lập ở region còn lại vẫn cần hiển thị.

Mọi inhibition phải có nhãn equal đủ chặt. Kiểm thử cả trường hợp alert cha firing, resolve và trường hợp hai cảnh báo không cùng failure domain.

## 10. Bước 9 — Viết runbook cho đội trực

Runbook của CheckoutSLOFastBurn cần có tối thiểu:

1. **Xác nhận:** xem SLI error ratio, burn rate ở cả 1h và 5m, request volume và trạng thái scrape.
2. **Khoanh vùng:** so sánh region, route, client version và thời điểm bắt đầu.
3. **Kiểm tra thay đổi:** deployment, feature flag, config, migration và thay đổi dependency gần nhất.
4. **Kiểm tra phụ thuộc:** database latency, connection pool, payment provider timeout, queue backlog và callback lag.
5. **Giảm tác động:** rollback release, tắt feature flag, chuyển traffic khỏi region lỗi hoặc áp dụng chế độ suy giảm đã được phê duyệt.
6. **Phối hợp:** gọi owner của database, network hoặc payment provider nếu tín hiệu chỉ ra phụ thuộc.
7. **Xác nhận phục hồi:** burn rate giảm, error ratio ổn định, synthetic checkout thành công và giao dịch pending được đối soát.
8. **Đóng sự cố:** ghi lại thời gian ảnh hưởng, request/giao dịch bị tác động, nguyên nhân và follow-up.

Không thực hiện replay giao dịch thanh toán hoặc chuyển traffic khi chưa kiểm tra idempotency, khả năng ghi trùng và giới hạn của provider. Runbook phải chỉ rõ thao tác nào cần phê duyệt.

## 11. Bước 10 — Kiểm thử rule và đường truyền cảnh báo

Dùng promtool để kiểm tra cú pháp và hành vi alert rule; dùng amtool check-config để kiểm tra cấu hình Alertmanager. Những kiểm tra này chưa chứng minh provider đã gửi thông báo tới thiết bị hoặc người trực đã nhận.

Ma trận kiểm thử đề xuất:

| Tình huống | Dữ liệu/kích thích | Kết quả mong đợi |
|---|---|---|
| Bình thường | Error ratio thấp, volume đủ | Không firing |
| Fast burn | Error ratio trên 1,44% ở 1h và 5m | Critical alert firing sau điều kiện for |
| Spike ngắn | 5m tăng nhưng 1h chưa vượt ngưỡng | Không page fast burn |
| Sustained burn | Trên 0,6% ở 6h và 30m | Sustained alert firing |
| Lưu lượng thấp | Ít request, tỷ lệ dao động | Volume guard hoặc synthetic bảo vệ đúng |
| Region lỗi | Một region có error ratio cao | Alert giữ label region chính xác |
| Missing metric | Target/series biến mất | Telemetry alert kích hoạt |
| Alert cha | Region unavailable cùng alert con | Inhibition chỉ áp dụng trong đúng region |
| Receiver lỗi | Primary notification provider timeout | Đường fallback hoặc cảnh báo delivery failure hoạt động |
| Phục hồi | Error ratio trở về bình thường | Alert resolve, notification resolve được gửi |

### Kiểm tra đầu cuối

1. Tạo alert test có service, environment, severity, team và region.
2. Xác nhận Prometheus đánh giá rule và trạng thái chuyển đúng.
3. Xác nhận Alertmanager nhận alert và route tới receiver mong muốn.
4. Kiểm tra grouping, inhibition và notification template.
5. Xác nhận provider chấp nhận và thiết bị thử nghiệm nhận thông báo.
6. Người trực thử nghiệm acknowledge; ghi lại thời gian từ firing tới acknowledgement.
7. Khôi phục dữ liệu, xác nhận alert resolve và notification dừng nhắc lại.

Chỉ dùng staging, provider sandbox hoặc canary có giới hạn. Không tạo giao dịch thanh toán thật để thử nghiệm.

## 12. Bước 11 — Đánh giá chất lượng chiến lược

Sau khi test, đánh giá:

| Chỉ số | Câu hỏi review |
|---|---|
| Detection latency | Từ khi SLI vi phạm đến khi alert firing mất bao lâu? |
| Notification latency | Alert firing đến khi provider gửi mất bao lâu? |
| Acknowledgement latency | Người trực nhận và xác nhận trong thời gian mục tiêu không? |
| Precision | Bao nhiêu page phản ánh sự cố cần hành động? |
| Coverage | Các journey và failure mode trọng yếu đã có tín hiệu chưa? |
| Noise | Có page trùng, grouping sai hoặc alert thiếu ngữ cảnh không? |
| Recovery verification | Alert chỉ resolve khi dịch vụ thực sự phục hồi chưa? |

Mỗi vấn đề tìm thấy phải có owner, mức ưu tiên, ngày xử lý và bằng chứng đóng. Không tối ưu giảm số lượng page bằng cách tăng ngưỡng hoặc kéo dài for nếu điều đó làm chậm phát hiện sự cố ảnh hưởng người dùng.

## 13. Sản phẩm cần bàn giao của bài lab

Hoàn thành bài thực hành bằng cách tạo các đầu ra sau:

1. **SLO specification:** định nghĩa good/bad event, eligible request, SLO target và cửa sổ.
2. **SLI dashboard:** error ratio, request volume, burn rate, latency và phân đoạn theo region.
3. **Recording rules:** các cửa sổ 5m, 30m, 1h và 6h.
4. **Alert rules:** fast burn, sustained burn, symptom alert và telemetry missing.
5. **Alertmanager config:** route, receiver, grouping, thời gian gửi và inhibition.
6. **Runbook:** xác minh, khoanh vùng, giảm tác động, escalation và xác nhận phục hồi.
7. **Test evidence:** promtool results, route test, notification receipt và acknowledgement.
8. **Review notes:** false positive, missing coverage, giới hạn dữ liệu và hành động cải tiến.

## 14. Tiêu chí chấm bài

| Tiêu chí | Điểm tối đa |
|---|---:|
| SLI/SLO và error budget được định nghĩa rõ | 20 |
| Burn-rate multi-window đúng và giải thích được | 20 |
| Cảnh báo triệu chứng và missing telemetry | 15 |
| Labels, routing, grouping và inhibition | 15 |
| Runbook có hành động và owner rõ ràng | 15 |
| Kiểm thử firing, notification, acknowledgement và resolve | 15 |
| **Tổng** | **100** |

Bài đạt khi tổng điểm từ 80 trở lên và không có lỗi nghiêm trọng ở các mục SLI/SLO, burn-rate hoặc notification path. Một rule có cú pháp hợp lệ nhưng không có owner hoặc không tới được người trực chưa được xem là hoàn thành.

## 15. Câu hỏi tự đánh giá

1. Vì sao SLO 99,9% theo request không thể mặc định chuyển thành 43,2 phút downtime?
2. Burn rate 14,4x có ý nghĩa gì đối với error budget 30 ngày?
3. Vì sao cần kết hợp cửa sổ 1h và 5m thay vì chỉ dùng 5m?
4. Khi nào nên dùng synthetic check thay cho volume guard?
5. Vì sao HTTP 200 không đủ chứng minh journey thanh toán thành công?
6. Khi nào region nên nằm trong group_by?
7. Inhibition có thể che mất cảnh báo nào nếu cấu hình quá rộng?
8. Bằng chứng nào chứng minh người trực thực sự nhận và acknowledge notification?

## Kết luận

Một chiến lược cảnh báo có SLO bắt đầu từ kết quả người dùng cần, định nghĩa SLI có thể đo, chuyển error budget thành burn-rate alert, bổ sung tín hiệu triệu chứng và telemetry, rồi định tuyến tới đúng người cùng runbook. Bài lab chỉ hoàn tất khi rule được kiểm thử, notification đến được người trực, acknowledgement được ghi nhận và phục hồi được xác minh bằng tín hiệu dịch vụ.
