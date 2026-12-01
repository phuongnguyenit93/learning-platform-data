# Tạo tín hiệu lỗi, độ trễ và dữ liệu bị gián đoạn

**Chương:** Bài thực hành  
**Module:** DEVOPS_ALERTING_STRATEGY  
**Mục tiêu module:** Thiết kế cảnh báo vận hành có thể hành động dựa trên tín hiệu sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng.

Bài lab này hướng dẫn tạo ba nhóm tín hiệu cho một dịch vụ mẫu: tỷ lệ lỗi HTTP, độ trễ yêu cầu và tình trạng dữ liệu telemetry bị cũ hoặc biến mất. Bạn sẽ chuyển các phép đo thành cảnh báo có ngưỡng, thời gian duy trì, nhãn định tuyến và thông tin đủ để người trực bắt đầu xử lý.

## Kết quả cần đạt

Sau khi hoàn thành, bạn có thể:

- Xác định metric, nhãn và cửa sổ đo phù hợp cho lỗi, độ trễ và heartbeat telemetry.
- Viết recording rule và alerting rule bằng PromQL.
- Chọn ngưỡng dựa trên SLO, lưu lượng và ảnh hưởng tới người dùng.
- Phân biệt dịch vụ không có lưu lượng với đường truyền telemetry bị gián đoạn.
- Gắn severity, team, service, signal và runbook vào cảnh báo.
- Kiểm tra điều kiện kích hoạt, định tuyến, grouping và inhibition trước khi đưa rule vào vận hành.

## 1. Bối cảnh và dữ liệu đầu vào

Bạn đang vận hành dịch vụ `checkout-api`. Một giao dịch thanh toán chậm hoặc thất bại có thể khiến người dùng không hoàn tất đơn hàng. Trong lab, giả định dịch vụ có các mục tiêu sau:

| Chỉ tiêu | Mục tiêu mẫu | Cách đo |
|---|---:|---|
| Availability | 99,9% trong 30 ngày | Tỷ lệ request không trả về HTTP 5xx |
| Latency | p95 không quá 500 ms | Histogram thời gian xử lý request |
| Telemetry freshness | Heartbeat mới trong vòng 120 giây | Timestamp heartbeat do dịch vụ phát ra |

Các ngưỡng trong lab là giá trị khởi đầu để thực hành. Khi triển khai thật, hãy thay chúng bằng baseline, lưu lượng, mức độ quan trọng của route và error budget của dịch vụ. Với SLO availability 99,9%, tỷ lệ lỗi cho phép là 0,1%; tỷ lệ lỗi 1% tương đương burn rate x10, còn 5% tương đương x50 trong cửa sổ đang đo.

Lab giả định Prometheus scrape metric mỗi 30 giây và ứng dụng xuất các metric sau:

| Metric | Loại | Nhãn chính | Ý nghĩa |
|---|---|---|---|
| `http_requests_total` | Counter | `service`, `route`, `method`, `code` | Tổng request theo mã HTTP |
| `http_request_duration_seconds_bucket` | Histogram bucket | `service`, `route`, `le` | Phân bố thời gian xử lý request |
| `service_telemetry_heartbeat_timestamp_seconds` | Gauge | `service`, có thể có `instance` | Unix timestamp của heartbeat gần nhất |
| `up` | Metric do Prometheus tạo | `job`, `instance` | Kết quả scrape target |

Heartbeat phải được cập nhật ở phía ứng dụng hoặc exporter mỗi lần phát telemetry. Giá trị của gauge là Unix timestamp tại thời điểm heartbeat được tạo, không phải thời điểm Prometheus scrape. Nhờ vậy, Prometheus có thể phát hiện trường hợp scrape vẫn thành công nhưng dữ liệu nghiệp vụ đã cũ.

Tên metric và nhãn trong hệ thống thực tế có thể khác. Nếu ứng dụng dùng nhãn `status_code` thay cho `code`, hãy thay selector tương ứng trong toàn bộ truy vấn. Không đưa user ID, request ID, email hoặc giá trị có cardinality cao vào nhãn metric.

## 2. Chọn tín hiệu và ngưỡng

### Tín hiệu lỗi

Tính tỷ lệ lỗi bằng số request HTTP 5xx chia cho tổng request trong cùng cửa sổ:

`error_ratio = rate(requests_5xx[5m]) / rate(requests_total[5m])`

Dùng 5xx làm tín hiệu lỗi máy chủ trong lab. Không mặc định xem mọi 4xx là lỗi dịch vụ; nếu 429 hoặc một nhóm 4xx phản ánh người dùng bị chặn ngoài dự kiến, hãy theo dõi chúng bằng tín hiệu riêng.

Ngưỡng thực hành:

- Warning: tỷ lệ 5xx lớn hơn 1% liên tục 5 phút.
- Page: tỷ lệ 5xx lớn hơn 5% liên tục 2 phút.
- Chỉ đánh giá tỷ lệ khi lưu lượng vượt 1 request/giây để tránh tỷ lệ dao động mạnh khi mẫu quá ít.

### Tín hiệu độ trễ

Dùng histogram để tính p95 trên toàn dịch vụ. Trong lab:

- Warning: p95 lớn hơn 500 ms liên tục 5 phút.
- Page: p95 lớn hơn 1 giây liên tục 2 phút.
- Chỉ đánh giá khi lưu lượng vượt 1 request/giây.

Ngưỡng p95 nên gắn với trải nghiệm người dùng và SLO latency. Nếu chỉ một route quan trọng bị chậm, hãy tạo tín hiệu theo route thay vì để số liệu tổng hợp che khuất vấn đề.

### Tín hiệu dữ liệu bị gián đoạn

Cần phân biệt ba tình huống:

1. **Heartbeat cũ:** metric vẫn tồn tại nhưng timestamp không được cập nhật trong hơn 120 giây.
2. **Heartbeat biến mất:** không có mẫu heartbeat trong 5 phút. Đây có thể là lỗi exporter, pipeline hoặc cấu hình metric.
3. **Scrape thất bại hoặc target biến mất:** Prometheus không lấy được metric từ target, hoặc không còn target nào cho job.

Một dịch vụ không có request trong vài phút không đồng nghĩa telemetry bị mất. Heartbeat độc lập giúp phát hiện pipeline bị gián đoạn ngay cả khi lưu lượng người dùng thấp hoặc bằng không.

Trong Prometheus, `for` là khoảng thời gian điều kiện phải tiếp tục đúng sau khi biểu thức đã trả về kết quả. Ví dụ, biểu thức dùng cửa sổ `[5m]` cùng `for: 5m` yêu cầu tín hiệu duy trì qua các lần đánh giá trong thêm 5 phút. Hãy tính cả hai khoảng thời gian khi đặt kỳ vọng phát hiện.

## 3. Kiểm tra metric trước khi tạo rule

Chạy các truy vấn sau trong Prometheus UI. Xác nhận chúng trả về dữ liệu có nhãn đúng trước khi viết cảnh báo.

**Tốc độ request tổng:**

```promql
sum by (service) (
  rate(http_requests_total{service="checkout-api"}[5m])
)
```

**Tỷ lệ request 5xx:**

```promql
sum by (service) (
  rate(http_requests_total{service="checkout-api", code=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total{service="checkout-api"}[5m])
)
```

**p95 latency:**

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket{service="checkout-api"}[5m])
  )
)
```

**Độ cũ của heartbeat, tính bằng giây:**

```promql
time()
-
service_telemetry_heartbeat_timestamp_seconds{service="checkout-api"}
```

**Trạng thái scrape:**

```promql
up{job="checkout-api"}
```

Nếu truy vấn không trả về dữ liệu, kiểm tra tên metric, nhãn, target discovery và trạng thái scrape trước. Không xử lý kết quả rỗng như giá trị 0: trong Prometheus, không có chuỗi dữ liệu và một chuỗi có giá trị bằng 0 là hai trạng thái khác nhau.

## 4. Tạo recording rule và alerting rule

Tạo file rule, ví dụ `rules/checkout-api-signals.yml`. Các recording rule được đặt trước alerting rule trong cùng group để những cảnh báo phía dưới sử dụng kết quả vừa được tính.

```yaml
groups:
  - name: checkout-api-signals
    interval: 30s
    rules:
      # Recording rules: chuẩn hóa tín hiệu theo service.
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{service="checkout-api"}[5m])
          )

      - record: service:http_5xx:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{service="checkout-api", code=~"5.."}[5m])
          )

      - record: service:http_5xx:ratio5m
        expr: |
          service:http_5xx:rate5m
          /
          service:http_requests:rate5m

      - record: service:http_request_duration_seconds:p95_5m
        expr: |
          histogram_quantile(
            0.95,
            sum by (service, le) (
              rate(http_request_duration_seconds_bucket{service="checkout-api"}[5m])
            )
          )

      # Lỗi HTTP: warning khi vượt 1%, page khi vượt 5%.
      - alert: CheckoutHighErrorRateWarning
        expr: |
          (service:http_5xx:ratio5m > 0.01)
          and on (service) (service:http_requests:rate5m > 1)
        for: 5m
        labels:
          service: checkout-api
          team: commerce
          severity: warning
          signal: errors
          slo: availability
        annotations:
          summary: "Tỷ lệ HTTP 5xx của checkout-api tăng"
          description: "Tỷ lệ 5xx trong cửa sổ 5 phút là {{ $value | humanizePercentage }}; ngưỡng warning là 1%."
          runbook_url: "https://runbooks.example.org/checkout-api/errors"

      - alert: CheckoutHighErrorRatePage
        expr: |
          (service:http_5xx:ratio5m > 0.05)
          and on (service) (service:http_requests:rate5m > 1)
        for: 2m
        labels:
          service: checkout-api
          team: commerce
          severity: page
          signal: errors
          slo: availability
        annotations:
          summary: "Tỷ lệ HTTP 5xx của checkout-api ở mức nghiêm trọng"
          description: "Tỷ lệ 5xx trong cửa sổ 5 phút là {{ $value | humanizePercentage }}; ngưỡng page là 5%. Kiểm tra tác động tới giao dịch thanh toán."
          runbook_url: "https://runbooks.example.org/checkout-api/errors"

      # Độ trễ: p95 vượt 500 ms là warning, vượt 1 giây là page.
      - alert: CheckoutHighLatencyWarning
        expr: |
          (service:http_request_duration_seconds:p95_5m > 0.5)
          and on (service) (service:http_requests:rate5m > 1)
        for: 5m
        labels:
          service: checkout-api
          team: commerce
          severity: warning
          signal: latency
          slo: latency
        annotations:
          summary: "p95 latency của checkout-api vượt 500 ms"
          description: "p95 latency trong cửa sổ 5 phút hiện là {{ $value }} giây."
          runbook_url: "https://runbooks.example.org/checkout-api/latency"

      - alert: CheckoutHighLatencyPage
        expr: |
          (service:http_request_duration_seconds:p95_5m > 1)
          and on (service) (service:http_requests:rate5m > 1)
        for: 2m
        labels:
          service: checkout-api
          team: commerce
          severity: page
          signal: latency
          slo: latency
        annotations:
          summary: "p95 latency của checkout-api vượt 1 giây"
          description: "p95 latency trong cửa sổ 5 phút hiện là {{ $value }} giây; kiểm tra ảnh hưởng tới luồng thanh toán."
          runbook_url: "https://runbooks.example.org/checkout-api/latency"

      # Heartbeat cũ: metric còn tồn tại nhưng timestamp không được cập nhật.
      - alert: CheckoutTelemetryStaleWarning
        expr: |
          time()
          - service_telemetry_heartbeat_timestamp_seconds{service="checkout-api"}
          > 120
        for: 1m
        labels:
          service: checkout-api
          team: platform
          severity: warning
          signal: telemetry
        annotations:
          summary: "Heartbeat telemetry của checkout-api đã cũ"
          description: "Timestamp heartbeat đã cũ hơn 120 giây. Kiểm tra exporter và đường truyền telemetry."
          runbook_url: "https://runbooks.example.org/telemetry/heartbeat"

      # Metric heartbeat biến mất dù target scrape có thể vẫn đang hoạt động.
      - alert: CheckoutTelemetryMissing
        expr: |
          absent_over_time(
            service_telemetry_heartbeat_timestamp_seconds{service="checkout-api"}[5m]
          )
        for: 1m
        labels:
          service: checkout-api
          team: platform
          severity: page
          signal: telemetry
        annotations:
          summary: "Không còn dữ liệu heartbeat của checkout-api"
          description: "Prometheus không thấy mẫu heartbeat trong 5 phút. Kiểm tra exporter, pipeline và cấu hình metric."
          runbook_url: "https://runbooks.example.org/telemetry/heartbeat"

      # Chỉ page khi tất cả target của job đều scrape thất bại.
      - alert: CheckoutScrapeFailed
        expr: |
          sum by (job) (up{job="checkout-api"}) == 0
        for: 2m
        labels:
          service: checkout-api
          team: platform
          severity: page
          signal: telemetry
        annotations:
          summary: "Prometheus không scrape được target checkout-api"
          description: "Tất cả target hiện có của job checkout-api đang có up bằng 0."
          runbook_url: "https://runbooks.example.org/telemetry/scrape"

      # Bắt trường hợp job không còn chuỗi up nào, ví dụ target biến mất khỏi discovery.
      - alert: CheckoutTargetMissing
        expr: |
          absent_over_time(up{job="checkout-api"}[5m])
        for: 1m
        labels:
          service: checkout-api
          team: platform
          severity: page
          signal: telemetry
        annotations:
          summary: "Không còn target Prometheus của checkout-api"
          description: "Không thấy chuỗi up của job checkout-api trong 5 phút. Kiểm tra service discovery và cấu hình scrape."
          runbook_url: "https://runbooks.example.org/telemetry/scrape"
```

Các điểm cần xác minh trong rule:

- Hai recording rule về request phải giữ cùng nhãn `service`, để phép chia tỷ lệ lỗi ghép đúng chuỗi dữ liệu.
- Histogram phải có bucket `le`; nếu metric thực tế là native histogram, cần điều chỉnh truy vấn theo kiểu histogram đang dùng.
- Điều kiện lưu lượng lớn hơn 1 request/giây ngăn cảnh báo lỗi và latency dựa trên mẫu quá ít. Đây là guard minh họa, không phải ngưỡng mặc định cho mọi dịch vụ.
- `absent_over_time` xử lý trường hợp metric không còn chuỗi dữ liệu. Nó bổ sung cho điều kiện so sánh giá trị heartbeat và `up == 0`.
- Rule scrape chỉ page khi mọi target đang được biết đến đều thất bại. Nếu cần theo dõi từng replica, tạo thêm cảnh báo mức instance với severity phù hợp.

## 5. Định tuyến, grouping và inhibition

Gắn nhãn `team`, `service`, `severity` và `signal` giúp Alertmanager định tuyến cảnh báo theo đội trực và gom các thông báo liên quan. Ví dụ cấu hình dưới đây gửi page tới webhook on-call, warning tới kênh theo dõi của đội. Các URL là địa chỉ minh họa; thay bằng endpoint của môi trường và quản lý thông tin xác thực qua cơ chế secret của hệ thống.

```yaml
route:
  receiver: fallback
  group_by: ["alertname", "service", "severity"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - receiver: commerce-oncall
      matchers:
        - 'team="commerce"'
        - 'severity="page"'
    - receiver: commerce-chat
      matchers:
        - 'team="commerce"'
        - 'severity="warning"'
    - receiver: platform-oncall
      matchers:
        - 'team="platform"'
        - 'severity="page"'
    - receiver: platform-chat
      matchers:
        - 'team="platform"'
        - 'severity="warning"'

receivers:
  - name: fallback
    webhook_configs:
      - url: http://alert-fallback.example.org/alerts
        send_resolved: true
  - name: commerce-oncall
    webhook_configs:
      - url: http://oncall.example.org/commerce
        send_resolved: true
  - name: commerce-chat
    webhook_configs:
      - url: http://chat.example.org/commerce
        send_resolved: true
  - name: platform-oncall
    webhook_configs:
      - url: http://oncall.example.org/platform
        send_resolved: true
  - name: platform-chat
    webhook_configs:
      - url: http://chat.example.org/platform
        send_resolved: true

inhibit_rules:
  - source_matchers:
      - 'severity="page"'
    target_matchers:
      - 'severity="warning"'
    equal: ["service", "signal", "team"]
```

Ý nghĩa các thiết lập:

- `group_by` gom các alert có cùng alert name, service và severity thành một nhóm thông báo. Nếu một sự cố tạo nhiều instance cùng loại, người trực nhận được một nhóm thay vì một thông báo cho từng instance.
- `group_wait` cho Alertmanager thời gian thu thập các alert cùng nhóm trước khi gửi thông báo đầu tiên.
- `group_interval` quy định khoảng chờ trước khi gửi cập nhật cho nhóm đã tồn tại.
- `repeat_interval` giới hạn tần suất nhắc lại khi alert vẫn còn firing.
- Inhibition cho phép alert severity `page` của cùng service, signal và team tạm ẩn alert severity `warning`. Vì vậy page lỗi không che warning độ trễ, và page telemetry không che cảnh báo lỗi của ứng dụng.

Không dùng inhibition để che một triệu chứng độc lập chỉ vì chúng cùng service. Chỉ đặt các nhãn `signal` giống nhau khi hai cảnh báo mô tả cùng một vấn đề và warning thực sự ít hữu ích hơn khi page đang hoạt động.

## 6. Viết runbook có thể hành động

Mỗi alert phải trả lời được: dịch vụ nào bị ảnh hưởng, triệu chứng đo được là gì, ngưỡng nào đã bị vượt, đội nào chịu trách nhiệm và người trực nên kiểm tra điều gì đầu tiên. Runbook cần có bước xác minh, hướng giảm tác động và điều kiện xác nhận phục hồi.

| Nhóm cảnh báo | Kiểm tra đầu tiên | Hướng xử lý thường gặp | Điều kiện xác nhận phục hồi |
|---|---|---|---|
| Errors | Xem tỷ lệ 5xx, số request, route và thời điểm bắt đầu | Đối chiếu deployment gần nhất, log ứng dụng, database và dependency; rollback hoặc tắt feature gây lỗi theo quy trình | Tỷ lệ 5xx xuống dưới ngưỡng và ổn định qua cửa sổ quan sát |
| Latency | Xem p95 theo route; đối chiếu CPU, memory, pool kết nối, truy vấn DB và dependency | Xác định đoạn chậm, giảm tải hoặc khắc phục dependency; chỉ scale khi đã kiểm tra giới hạn tài nguyên | p95 trở lại trong SLO, không còn backlog tăng |
| Telemetry | Kiểm tra Prometheus Targets, `up`, heartbeat, exporter và pipeline ingest | Khôi phục exporter, quyền truy cập, network hoặc service discovery; so sánh dữ liệu tại nguồn với dữ liệu collector nhận được | Heartbeat mới liên tục và chuỗi metric xuất hiện trở lại |

Runbook nên ghi rõ lệnh hoặc dashboard cần mở, người/đội cần liên hệ, thao tác giảm tác động được phép và cách rollback. Không đưa secret hoặc token vào annotation của alert. Các URL `example.org` trong rule cần được thay bằng runbook thực tế trước khi triển khai.

## 7. Kiểm thử tín hiệu và toàn bộ đường truyền

### Kiểm tra cú pháp

Chạy kiểm tra rule và cấu hình Alertmanager trong môi trường lab:

```bash
promtool check rules rules/checkout-api-signals.yml
amtool check-config alertmanager.yml
```

Kiểm tra route với bộ nhãn mẫu:

```bash
amtool config routes test --config.file=alertmanager.yml team=commerce severity=page signal=errors
amtool config routes test --config.file=alertmanager.yml team=platform severity=warning signal=telemetry
```

Xác nhận lệnh route trả về đúng receiver. Nếu phiên bản Alertmanager đang dùng có cú pháp CLI khác, kiểm tra trợ giúp của chính phiên bản đó trước khi đưa lệnh vào pipeline.

### Kiểm thử tình huống

Thực hiện bằng dữ liệu replay, fixture kiểm thử rule hoặc tải thử trong staging. Không tạo lỗi nhân tạo trên dịch vụ production để kiểm tra cảnh báo.

| Tình huống | Dữ liệu/tác động tạo ra | Kết quả mong đợi |
|---|---|---|
| Bình thường | 5xx dưới 1%, p95 dưới 500 ms, heartbeat mới | Không có alert |
| Lỗi tăng vừa | 5xx trên 1% và lưu lượng trên 1 request/giây đủ 5 phút | `CheckoutHighErrorRateWarning` firing |
| Lỗi nghiêm trọng | 5xx trên 5% đủ 2 phút | `CheckoutHighErrorRatePage` firing; warning cùng signal bị inhibition |
| Độ trễ tăng | p95 trên 500 ms đủ 5 phút | `CheckoutHighLatencyWarning` firing |
| Độ trễ nghiêm trọng | p95 trên 1 giây đủ 2 phút | `CheckoutHighLatencyPage` firing; warning cùng signal bị inhibition |
| Heartbeat cũ | Timestamp heartbeat cũ hơn 120 giây đủ 1 phút | `CheckoutTelemetryStaleWarning` firing |
| Heartbeat biến mất | Không có mẫu heartbeat trong 5 phút và tiếp tục qua 1 phút giữ điều kiện | `CheckoutTelemetryMissing` firing |
| Scrape lỗi | Tất cả target của job có `up = 0` đủ 2 phút | `CheckoutScrapeFailed` firing |
| Target biến mất | Không còn chuỗi `up` của job trong 5 phút và tiếp tục qua 1 phút giữ điều kiện | `CheckoutTargetMissing` firing |

Để kiểm tra riêng Alertmanager, có thể gửi hai alert thử nghiệm cùng `service`, `team` và `signal`, trong đó một alert có severity `page` và alert còn lại có severity `warning`. Xác nhận page tới receiver on-call và warning bị inhibition. Dùng receiver thử nghiệm để tránh gửi thông báo lab tới đội trực thật.

Ví dụ gửi alert thử qua API v2 của Alertmanager đang chạy tại localhost:

```bash
curl -X POST http://localhost:9093/api/v2/alerts \
  -H 'Content-Type: application/json' \
  -d '[
    {
      "labels": {
        "alertname": "LabCheckoutPage",
        "service": "checkout-api",
        "team": "commerce",
        "severity": "page",
        "signal": "errors"
      },
      "annotations": {
        "summary": "Kiểm thử định tuyến page"
      }
    },
    {
      "labels": {
        "alertname": "LabCheckoutWarning",
        "service": "checkout-api",
        "team": "commerce",
        "severity": "warning",
        "signal": "errors"
      },
      "annotations": {
        "summary": "Kiểm thử inhibition warning"
      }
    }
  ]'
```

Sau mỗi lần thử, kiểm tra trạng thái pending/firing/resolved trong Prometheus, nhóm thông báo trong Alertmanager, receiver đã nhận và nội dung annotation. Ghi lại thời điểm phát hiện, thời điểm gửi thông báo và thời điểm người trực nhận được để đo độ trễ đầu-cuối.

## 8. Tiêu chí hoàn thành

Bài lab đạt yêu cầu khi:

- Truy vấn lỗi, p95 và heartbeat trả về dữ liệu có nhãn đúng.
- Rule lỗi và latency có guard lưu lượng, ngưỡng và thời gian duy trì rõ ràng.
- Cảnh báo phát hiện được heartbeat cũ, heartbeat biến mất, scrape thất bại và target biến mất.
- Mỗi alert có `service`, `team`, `severity`, `signal` và annotation dẫn tới runbook phù hợp.
- Page được gửi tới đội on-call; warning được gửi tới kênh theo dõi; inhibition chỉ áp dụng cho cùng service, signal và team.
- Kiểm thử xác nhận được cả trường hợp firing, inhibition, định tuyến và resolved.
- Runbook nêu được bước xác minh, hướng giảm tác động và điều kiện phục hồi.

Ghi lại kết quả kiểm thử, ngưỡng cuối cùng được chọn, receiver thực tế và các điểm cần cải thiện. Sau khi triển khai, theo dõi số lượng page không dẫn tới hành động, thời gian nhận cảnh báo và các sự cố người dùng gặp phải nhưng không có alert; dùng dữ liệu đó để hiệu chỉnh ngưỡng và runbook.

