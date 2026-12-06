# Ranh giới với định tuyến, gom nhóm hoặc tạm tắt do Alertmanager xử lý

## 1. Một alert đang firing nhưng không ai nhận được thông báo: lỗi nằm ở đâu?

Sáng thứ Hai, Prometheus hiển thị alert `CheckoutErrorRateHigh` ở trạng thái **FIRING**. Người trực vận hành lại không nhận được tin nhắn. Kiểm tra `up`, query lỗi HTTP 5xx và rule evaluation thấy mọi thứ vẫn bình thường. Một ngày khác, đúng một sự cố phát sinh ở 12 instances nhưng người trực nhận đến 24 thông báo gần giống nhau.

Hai tình huống không nhất thiết bắt nguồn từ PromQL. Hệ thống cảnh báo Prometheus thường có hai ranh giới trách nhiệm:

- **Prometheus alerting rules:** định nghĩa điều kiện phát hiện bất thường, chạy PromQL theo chu kỳ, duy trì trạng thái `inactive` / `pending` / `firing` và gửi các alert đang hoạt động tới Alertmanager.
- **Alertmanager:** nhận các alert, tổ chức định tuyến tới receiver, **gom nhóm**, khử trùng lặp, áp dụng **silence**, **inhibition** và **mute time intervals**, quản lý nhịp gửi, gửi/thử lại thông báo tới các đích như email, webhook hoặc hệ thống trực ca.

**Kết luận quan trọng:** một alert có thể **đang firing ở Prometheus nhưng bị silence, inhibit, hoặc chưa đến thời điểm gửi nhóm ở Alertmanager**. Đây không phải mâu thuẫn. Ngược lại, cấu hình Alertmanager **không làm một PromQL expression hết đúng** và không tự chữa metric nguồn đã hỏng.

Bài thuộc chương **Quy tắc cảnh báo** trong module `OBSERVABILITY_METRICS_PROMETHEUS`. Phạm vi liên kết từ nguồn metrics và scrape/discovery/relabeling, thiết kế nhãn, PromQL đến alerting/recording rules, TSDB, Grafana và các vấn đề hiệu năng/cardinality. Trọng tâm là **ranh giới kỹ thuật giữa phát hiện (detection) và phân phối thông báo (notification)**.

Sau bài, bạn có thể:

1. Chỉ đúng thành phần chịu trách nhiệm cho điều kiện, `for`, labels, route, nhóm và tạm tắt.
2. Giải thích vì sao `pending` khác `firing` và vì sao `group_wait` không phải `for`.
3. Thiết kế route tree, receivers, `matchers`, thứ tự tuyến và `continue` theo nhóm sở hữu.
4. Chọn `group_by`, `group_wait`, `group_interval` và `repeat_interval` để không làm ngập kênh trực.
5. Phân biệt **silence**, **inhibition**, **mute time interval** với thay đổi alerting rule hoặc tắt scrape.
6. Hiểu cách khử trùng lặp hoạt động, các rủi ro từ labels không ổn định và Prometheus HA.
7. Kiểm thử cấu hình/rules và thực hành bằng lab chỉ gửi webhook nội bộ.
8. Xử lý sự cố “Prometheus firing nhưng không có notification” hoặc “một sự cố có quá nhiều notification”.

## 2. Sơ đồ kiến trúc: hai hệ thống độc lập nhưng phối hợp

~~~mermaid
flowchart LR
    EXP["Ứng dụng / Exporter"] --> SCR["Prometheus scrape / TSDB"]
    SCR --> RULE["Prometheus alert rule evaluator"]
    RULE -->|"pending / firing"| PUI["Prometheus Alerts UI"]
    RULE -->|"Active alerts + labels + annotations"| AM["Alertmanager"]
    AM --> ROUTE["Route tree chọn receivers"]
    ROUTE --> GRP["Grouping / dedup / notification timing"]
    GRP --> SUP["Silence / inhibition / mute window"]
    SUP --> RECV["Webhook / email / on-call receiver"]
    RECV --> ONCALL["Người trực xử lý"]
~~~

Biểu đồ trên là mô hình khái quát. Bên trong Alertmanager, routing, grouping, suppression và notification pipeline phối hợp với nhau; không nên hiểu đây là một chuỗi thao tác đồng bộ đơn giản mà mọi implementation đều chạy đúng một thứ tự tuyến tính.

| Việc cần làm | Thực hiện chủ yếu tại | Ví dụ |
| --- | --- | --- |
| Phát hiện độ trễ vượt ngưỡng | **Prometheus rule expr** | `histogram_quantile(... ) > 0.8` |
| Yêu cầu điều kiện duy trì 5 phút | **Prometheus `for`** | `for: 5m` |
| Hạn chế flapping của trạng thái firing khi condition vừa hết | **Prometheus `keep_firing_for`** | `keep_firing_for: 2m` nếu phiên bản hỗ trợ |
| Gắn `severity`, `service`, `team` cho alert | **Prometheus alert labels**, nguồn metrics/target labels | `severity: critical` |
| Chọn nhóm trực chịu trách nhiệm | **Alertmanager route matchers** | `team="payments"` |
| Gom 15 instances thành một nhóm notification | **Alertmanager `group_by`** | `['alertname','service','environment']` |
| Đợi ngắn để gộp những alerts cùng xuất hiện | **Alertmanager `group_wait`** | `30s` |
| Điều tiết các thay đổi trong nhóm và lời nhắc | **Alertmanager `group_interval` / `repeat_interval`** | `5m` / `4h` |
| Tạm bỏ thông báo trong cửa sổ bảo trì | **Alertmanager silence hoặc mute interval** | Silence đến hết bảo trì |
| Chặn warning khi critical liên quan đã firing | **Alertmanager inhibition** | Critical theo cùng instance chặn warning |
| Phát hiện không còn bất kỳ dữ liệu lỗi nào | **Prometheus rule riêng để kiểm tra data presence** | `absent(up{job="api"})` |
| Xác định phải gửi tới email, webhook hoặc dịch vụ trực ca | **Alertmanager receivers/integrations** | Webhook nội bộ |

### 2.1. Prometheus không có “kênh gửi cảnh báo” trong mỗi rule

Một alerting rule:

~~~yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutErrorRateHigh
        expr: |
          (
            sum by (service, environment) (
              rate(http_requests_total{job="app",status=~"5.."}[5m])
            )
            /
            sum by (service, environment) (
              rate(http_requests_total{job="app"}[5m])
            )
          ) > 0.03
        for: 5m
        labels:
          severity: warning
          team: payments
        annotations:
          summary: "HTTP 5xx của {{ $labels.service }} vượt 3%"
          description: "Tách 5xx RPS, tổng RPS và kiểm tra target UP"
~~~

Rule này khai báo **khi nào và alert trông như thế nào**; nó không khai báo địa chỉ email hoặc webhook sẽ nhận. Cấu hình của **Alertmanager** quyết định bước tiếp theo dựa trên labels đã có.

### 2.2. Alertmanager không chạy PromQL

Alertmanager nhận **alert objects** với labels như:

~~~text
alertname="CheckoutErrorRateHigh"
service="checkout"
environment="prod"
severity="warning"
team="payments"
~~~

và annotations mô tả tình huống. Nó **không có raw time series để tự tính lại tỷ lệ HTTP 5xx**. Một route matcher `service="checkout"` là so sánh **label**, không phải selector PromQL chạy trên TSDB.

## 3. Vòng đời alert trong Prometheus và tác động của `for`

### 3.1. Ba trạng thái cần phân biệt

| Trạng thái | Ý nghĩa | Hệ quả cho notification |
| --- | --- | --- |
| **Inactive** | Điều kiện `expr` không tạo alert đang hoạt động | Không có active alert tương ứng để gửi |
| **Pending** | Điều kiện đang đúng nhưng chưa duy trì đủ `for` | Chưa trở thành firing; không coi đây là page |
| **Firing** | Điều kiện đã duy trì đủ `for` hoặc không có `for` | Prometheus gửi active alert tới Alertmanager để xử lý tiếp |

Ví dụ `for: 3m`, rule được đánh giá mỗi 30s:

~~~text
10:00  expr bắt đầu trả điều kiện đúng   → pending
10:01  condition vẫn đúng               → pending
10:02  condition vẫn đúng               → pending
10:03  condition vẫn đúng               → firing (xấp xỉ theo evaluation)
10:04  condition trở về sai              → inactive nếu không giữ firing
~~~

Mốc thực tế phụ thuộc thời điểm đánh giá, data freshness và scrape. `for` là bộ lọc **độ bền của điều kiện**, không phải cơ chế gom nhiều notifications.

### 3.2. Nếu expr trả vector rỗng?

Giả sử expression:

~~~promql
sum by (service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
> 0.03
~~~

Nếu tử số chưa có series, mẫu số không match hoặc nguồn dữ liệu mất, expression có thể **không trả phần tử**, không phải trả false rõ ràng với giá trị 0. Alert có thể không trở thành firing. Đây là vấn đề **PromQL/data completeness**, không thể chữa bằng cách chỉnh route ở Alertmanager.

Thực hành an toàn: xây alerts riêng cho `up == 0`, expected target inventory, series missing và scrape/rule evaluation failures; không dùng việc Alertmanager gửi im lặng như bằng chứng dịch vụ khỏe.

### 3.3. `keep_firing_for` không phải `repeat_interval`

Ví dụ trên phiên bản Prometheus hỗ trợ:

~~~yaml
groups:
  - name: demo-alerts
    rules:
      - alert: CheckoutSustainedErrors
        expr: demo_error_signal > 0
        for: 2m
        keep_firing_for: 3m
        labels:
          severity: warning
~~~

`keep_firing_for` yêu cầu Prometheus **duy trì trạng thái firing một khoảng sau lần cuối điều kiện còn đúng**, giúp giảm flapping khi giá trị dao động nhanh. Cần kiểm tra hành vi theo phiên bản đang chạy.

Khác với nó, `repeat_interval` thuộc **Alertmanager** và quyết định khi nào gửi **nhắc lại về một nhóm alert vẫn firing**, không quyết định Prometheus giữ firing bao lâu.

### 3.4. Một alert có bao nhiêu instances?

Ví dụ biểu thức:

~~~promql
demo_service_failure_state{job="demo"} >= 1
~~~

Nếu có hai targets mang labels `instance="api-a:8000"` và `instance="api-b:8000"` cùng vi phạm, Prometheus có thể tạo **hai alert instances** với hai bộ labels khác nhau. Chúng có thể được Alertmanager **gom thành một notification group** nếu nhóm được định nghĩa theo `alertname,service,environment` và bỏ `instance`.

**Gom notification không làm mất identity của hai alert instances**: payload group vẫn có thể chứa các alerts riêng và người trực có thể xem instance cụ thể trong annotations.

## 4. Labels là hợp đồng giữa rule và tuyến định thông báo

### 4.1. Bộ labels nên ổn định và có chủ sở hữu rõ

| Label | Mục đích phổ biến | Cách quản lý |
| --- | --- | --- |
| `alertname` | Loại sự cố | Tự động từ trường `alert` của rule |
| `service` | Dịch vụ bị ảnh hưởng | Từ metric label hoặc rule label, thống nhất naming |
| `environment` | Prod/staging/lab | Từ target metadata, không để thiếu khi route theo môi trường |
| `severity` | Critical/warning/info | Rule labels theo chính sách cảnh báo |
| `team` | Đơn vị trực | Rule label hoặc quy tắc sở hữu được quản lý |
| `cluster` / `region` | Phạm vi ảnh hưởng | Metric/target metadata có cardinality hữu hạn |
| `instance` | Target cụ thể | Từ Prometheus scrape labels khi expression còn giữ instance |

Alertmanager **không tự đọc một bảng owner** để suy đoán team từ tên dịch vụ. Nếu dùng route `team="payments"` nhưng alert không có `team` hoặc bị đổi thành `billing`, route sẽ không match, và alert có thể rơi vào receiver mặc định hoặc một tuyến khác.

### 4.2. Group-by không sửa labels của alert gốc

Giả sử:

~~~text
{alertname="DemoServiceDegraded",service="checkout",environment="lab",instance="api-a:8000"}
{alertname="DemoServiceDegraded",service="checkout",environment="lab",instance="api-b:8000"}
~~~

Đặt `group_by: ['alertname', 'service', 'environment']` khiến Alertmanager **gửi chung một notification group**, không đổi hai alert thành một series/recorded metric và không xóa label `instance` bên trong từng alert.

Nếu cần escalation riêng cho từng cluster, thêm `cluster` vào `group_by` hoặc chia route phù hợp; nhưng đừng giữ `pod_uid`, request ID hoặc labels thay đổi liên tục trong group key, vì chúng làm vỡ nhóm, tăng số notifications.

### 4.3. Annotations là thông tin, không nên dùng để routing

~~~yaml
annotations:
  summary: "Checkout lỗi trên {{ $labels.instance }}"
  runbook_url: "https://example.invalid/runbook/checkout"
~~~

Annotations là nội dung mô tả/đường dẫn; route và inhibition thường match **labels**. Khi làm routing, hãy đặt thông tin phân loại ổn định vào labels như `team` và `severity`, không parse message text. Đường dẫn `example.invalid` chỉ là ví dụ; phải thay bằng runbook thật trong môi trường của bạn.

### 4.4. Prometheus HA và `external_labels`

Khi hai Prometheus replicas cùng đánh giá một alert, Alertmanager có thể **khử trùng lặp** nếu các alerts có **cùng bộ labels** và được đưa vào cùng hệ thống Alertmanager phù hợp. Nếu mỗi replica thêm label `replica="a"` / `replica="b"` vào alert, Alertmanager có thể coi đó là **hai alert identities** và gửi trùng.

Cần kiểm soát chiến lược labels cho HA, `external_labels` và routing; không loại bỏ labels chỉ để dedup mà đánh mất chiều phân biệt các cụm thực sự khác nhau. Với Alertmanager HA, cấu hình mesh/replication và dedup cũng phải được kiểm thử theo topology triển khai; không mặc định một danh sách receivers giống nhau tự tạo HA đúng.

## 5. Prometheus gửi alert tới Alertmanager bằng cách nào?

Alerting rules nằm trong các file rules, nhưng địa chỉ Alertmanager được cấu hình ở **Prometheus server**:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

rule_files:
  - /etc/prometheus/alerts.yml

alerting:
  alertmanagers:
    - static_configs:
        - targets:
            - alertmanager:9093

scrape_configs:
  - job_name: api
    static_configs:
      - targets: ["api-a:8000", "api-b:8000"]
~~~

Prometheus đánh giá rules và gửi active alerts tới Alertmanager qua giao tiếp HTTP API được hỗ trợ. Với triển khai không cùng container network, `alertmanager:9093` chỉ là hostname ví dụ; cần discovery/network routing, TLS và auth đúng hạ tầng.

**Hai loại sự cố khác nhau:**

1. Prometheus **không firing**: kiểm tra PromQL, `for`, rule loading, scrape, labels, missing vector.
2. Prometheus **firing nhưng không gửi thành công đến Alertmanager**: kiểm tra `alerting.alertmanagers`, connectivity, endpoint/API, Prometheus notification queue/errors và logs.

Không chỉnh inhibition/silence để sửa một lỗi kết nối giữa Prometheus và Alertmanager.

## 6. Định tuyến bằng Alertmanager: route tree và thứ tự match

### 6.1. Root route, nested routes và fallback

Alertmanager dùng cấu hình `route` để so matchers và chọn `receiver`. Root route là tuyến mặc định; các tuyến con có thể override receiver, timing và grouping:

~~~yaml
route:
  receiver: fallback
  group_by: ['alertname', 'service', 'environment']
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - receiver: payments-critical
      matchers:
        - team="payments"
        - severity="critical"

    - receiver: payments-warning
      matchers:
        - team="payments"
        - severity="warning"

    - receiver: platform-critical
      matchers:
        - severity="critical"
~~~

Giải thích:

- `receiver: fallback` bảo đảm alerts không match con nào vẫn có tuyến xử lý được định nghĩa rõ.
- Tuyến `payments-critical` bắt alert **vừa team payments vừa severity critical**.
- Tuyến `payments-warning` bắt warning của team payments.
- `platform-critical` là tuyến bắt các critical còn lại sau các routes trước.
- Các routes con **được xét theo thứ tự**. Một tuyến match sẽ chặn tìm các sibling tiếp theo theo mặc định vì `continue` mặc định false.

Một alert `team="payments",severity="critical"` đi vào `payments-critical`. Một alert `team="platform",severity="critical"` đi vào `platform-critical`. Một alert thiếu cả `team` và `severity` vào `fallback`.

### 6.2. Matchers và lỗi thiếu labels

Ví dụ:

~~~yaml
matchers:
  - team="payments"
  - severity=~"critical|warning"
~~~

Hai matchers ở cùng tuyến kết hợp theo **AND**. Có thể dùng equality/inequality hoặc regex tùy cú pháp. Nếu label `team` không có, `team="payments"` không match. Vì thế cần kiểm tra labels **trong alert thực tế**, không chỉ những labels mà rule author nghĩ mình đã gắn.

### 6.3. `continue: true` có thể tạo nhiều notifications

~~~yaml
routes:
  - receiver: security
    matchers:
      - team="security"
    continue: true

  - receiver: platform-critical
    matchers:
      - severity="critical"
~~~

Với `continue: true`, một alert vừa thuộc security vừa critical có thể được chuyển tới **cả hai sibling routes**, nếu tuyến tiếp theo match. Đây là thiết kế có chủ đích khi cần hai nhóm phối hợp, nhưng cũng là nguyên nhân của **notification trùng** nếu không xem trước route tree.

**Đừng bật `continue` trên mọi tuyến để “không bỏ sót”**. Thay vào đó, thiết kế owner chính, fallback, escalation và trách nhiệm vận hành rõ ràng.

### 6.4. Receiver là định nghĩa kênh phân phối

Một cấu hình minh họa với webhook nội bộ:

~~~yaml
receivers:
  - name: fallback
    webhook_configs:
      - url: http://webhook:8080/notify
        send_resolved: true

  - name: payments-critical
    webhook_configs:
      - url: http://webhook:8080/notify
        send_resolved: true

  - name: payments-warning
    webhook_configs:
      - url: http://webhook:8080/notify
        send_resolved: true

  - name: platform-critical
    webhook_configs:
      - url: http://webhook:8080/notify
        send_resolved: true
~~~

Trong cấu hình thật, receiver có thể là tích hợp on-call, email hoặc webhook của hệ thống ticket. Không để tokens/API keys trực tiếp trong file được đưa vào repo; ưu tiên secret management và cấu hình có quyền truy cập thích hợp.

`send_resolved: true` cho phép gửi thông báo khi nhóm alert chuyển trạng thái resolved theo hành vi receiver/webhook. **Resolved notification không có nghĩa Alertmanager chữa sự cố**: nó chỉ báo rằng trạng thái firing ở nguồn đã kết thúc hoặc alert không còn hiện diện theo semantics tương ứng.

## 7. Gom nhóm và nhịp gửi: bốn trường thường nhầm

### 7.1. `group_by` quyết định ranh giới một notification group

~~~yaml
route:
  receiver: fallback
  group_by: ['alertname', 'service', 'environment']
~~~

Hai alert instances cùng `alertname,service,environment` nhưng khác `instance` sẽ cùng nhóm; các alerts khác `alertname` sẽ ở nhóm riêng. Nếu thêm `instance` vào `group_by`, mỗi instance thường tạo nhóm độc lập, tăng lượng notifications đáng kể.

**Grouping không phải aggregation PromQL**: nó không tính trung bình, tổng lỗi hoặc thay đổi giá trị SLI. Muốn một alert cấp service thay vì hàng trăm alerts cấp instance, có thể aggregate expression bằng `sum by(service)` hoặc tương đương ngay trong Prometheus rule. Hai cách giải quyết hai vấn đề khác nhau.

### 7.2. `group_wait` — đợi trước notification đầu tiên

~~~yaml
group_wait: 30s
~~~

Khi Alertmanager nhận những alerts đầu tiên của một nhóm, nó đợi một khoảng để có thêm alerts liên quan hoặc các inhibition có cơ hội xuất hiện trước khi gửi thông báo lần đầu. Vì thế alert Prometheus đã firing **không nhất thiết tạo notification ngay**.

### 7.3. `group_interval` — nhịp cập nhật một nhóm đã được thông báo

~~~yaml
group_interval: 5m
~~~

Sau một notification của nhóm, Alertmanager chờ khoảng này trước lần kiểm tra/gửi tiếp liên quan đến các alerts **mới thêm hoặc resolved trong cùng nhóm**. Không hiểu `group_interval` là “nhận một thông báo sau mỗi 5 phút cho dù không có thay đổi”.

### 7.4. `repeat_interval` — lời nhắc khi nhóm vẫn còn firing

~~~yaml
repeat_interval: 4h
~~~

Nếu một nhóm vẫn còn firing và không có thay đổi đủ để phát update, Alertmanager có thể gửi nhắc lại sau `repeat_interval`, chịu ảnh hưởng của scheduling và thời hạn lưu trạng thái notifications. Thực hành cấu hình `repeat_interval` thành **bội số của `group_interval`** để tránh việc bị làm tròn tới lần kiểm tra nhóm kế tiếp.

### 7.5. Bảng so sánh thời điểm

Giả sử `for: 2m`, evaluation 30s, `group_wait: 30s`, `group_interval: 5m` và `repeat_interval: 4h`:

| Mốc tương đối | Thành phần | Diễn biến |
| --- | --- | --- |
| T=0 | Prometheus | Điều kiện vừa đúng, alert pending |
| Gần T=2m | Prometheus | Đủ `for`, alert firing |
| Khoảng T=2m+30s | Alertmanager | Có thể gửi notification đầu tiên nếu còn active, không silence/inhibit và receiver hoạt động |
| Sau notification đầu | Alertmanager | Các alert mới trong cùng group có thể được đưa vào update theo `group_interval` |
| Khoảng 4h sau thông báo trước, nếu còn firing không đổi | Alertmanager | Có thể gửi reminder theo `repeat_interval` |

Đây là sơ đồ khái niệm, **không phải SLA độ trễ tuyệt đối**: còn scrape jitter, evaluation scheduling, Alertmanager HA/timing và webhook/network delays.

### 7.6. Sai lầm: dùng grouping để “chữa” alert quá nhạy

Nếu một rule `cpu_usage > 0.8` dao động từng 15 giây, tăng `group_wait` có thể làm giảm số notifications nhìn thấy nhưng **không đổi điều kiện phát hiện**, trạng thái và mức ổn định của alert ở Prometheus. Với chattering alert, sửa rule/window/`for` hoặc `keep_firing_for` theo semantics mong muốn, rồi dùng Alertmanager để kiểm soát phân phối.

## 8. Silence, inhibition và lịch tạm tắt: ba cơ chế khác nhau

### 8.1. Silence là một đối tượng tạm thời có matchers và thời hạn

Silence trong Alertmanager được tạo qua UI/API hoặc công cụ quản trị, gồm:

- **Matchers:** tập labels mà silence áp dụng, ví dụ `alertname="DemoServiceOutage"` và `environment="lab"`.
- **Start/end time:** khoảng hiệu lực (có thể bắt đầu ngay hoặc lập lịch).
- **Created by/comment:** người tạo và lý do, cần cho audit/troubleshooting.

Silence **ngăn gửi notification** cho alerts khớp trong thời hạn; nó không làm `expr` sai, không sửa `up`, không xóa active alerts và không bảo đảm hệ thống đã hồi phục.

**Rủi ro:** tạo silence quá rộng `environment="prod"` có thể chặn toàn bộ alerts production của nhiều teams. Luôn xem danh sách alerts bị match, đặt hạn hết tự động, lý do và owner, rồi xác minh sau khi bảo trì.

### 8.2. Inhibition là điều kiện suppress phụ thuộc một alert khác

Ví dụ: khi `DemoServiceOutage` critical đã firing ở instance A, không gửi warning `DemoServiceDegraded` cũng của instance A:

~~~yaml
inhibit_rules:
  - source_matchers:
      - alertname="DemoServiceOutage"
      - severity="critical"
    target_matchers:
      - alertname="DemoServiceDegraded"
      - severity="warning"
    equal:
      - service
      - environment
      - instance
~~~

Một **source alert firing phù hợp** có thể suppress **target alert firing phù hợp** khi các labels trong `equal` có giá trị bằng nhau. Vì `instance` có trong `equal`, critical của instance A **không tự suppress** warning của instance B.

Lưu ý: ở Alertmanager, các labels trong `equal` được so theo giá trị, và labels **cùng vắng hoặc rỗng** có thể được coi là bằng nhau. Nếu `instance`/`service` vô tình thiếu ở cả source lẫn target, inhibition có thể có phạm vi rộng hơn bạn tưởng. Hãy đảm bảo labels cần so sánh được tạo ổn định; kiểm thử trên những alerts có thiếu nhãn.

**Inhibition không dừng alert rule:** Prometheus vẫn có thể hiển thị cả critical lẫn warning ở trạng thái firing. Alertmanager chỉ ngăn gửi những notifications warning đang bị inhibit.

### 8.3. Inhibition không phải acknowledgement

Khi một critical alert suppress warning, không có nghĩa sự cố đã được nhận xử lý. Alertmanager vẫn cần receiver/routing phù hợp để gửi critical alert. Nếu route critical trỏ sai kênh, inhibition có thể khiến **cả critical không đến đúng người và warning cũng bị chặn**. Cần kiểm tra đường đi end-to-end và fallback.

### 8.4. Mute time intervals cho lịch định kỳ

Một ví dụ cấu hình khoảng mute theo ngày trong tuần:

~~~yaml
time_intervals:
  - name: scheduled-maintenance
    time_intervals:
      - weekdays: ['sunday']
        times:
          - start_time: '01:00'
            end_time: '02:00'
        location: 'Asia/Ho_Chi_Minh'
~~~

Trong route con, dùng:

~~~yaml
routes:
  - receiver: payments-warning
    matchers:
      - team="payments"
      - severity="warning"
    mute_time_intervals:
      - scheduled-maintenance
~~~

`mute_time_intervals` là chính sách **theo lịch** cho route, không yêu cầu tạo một silence thủ công cho mỗi tuần. Phần khác biệt về timezone và kế thừa route cần kiểm tra bằng cấu hình Alertmanager thực tế. Trong production, phải xác định có được mute warning trong bảo trì không; thông thường critical cần đường xử lý riêng.

### 8.5. Khi nào dùng cơ chế nào?

| Nhu cầu | Cơ chế phù hợp | Không nên dùng |
| --- | --- | --- |
| Bảo trì ngắn, có người phê duyệt, muốn hết hạn tự động | **Silence** matchers hẹp và có comment | Xóa rule khỏi repo rồi quên bật lại |
| Giảm tiếng ồn warning phụ thuộc khi critical đang xảy ra | **Inhibition** dựa trên source/target alerts | Silence toàn bộ service vô thời hạn |
| Yên lặng cảnh báo định kỳ theo lịch | **Mute time interval** trên route | Dùng `for: 24h` để “tránh page cuối tuần” |
| Alert flapping vì metric dao động | Sửa `expr`, cửa sổ, `for`, `keep_firing_for` ở Prometheus | Dùng silence vĩnh viễn |
| Chia cảnh báo theo đội trực | **Route matchers/receiver** | Dựa vào thứ tự người xem Grafana |
| Một incident có nhiều instance alerts | **Grouping**, cân nhắc service-level detection | Xóa các instance alerts khiến mất chi tiết |

**Silence và mute interval đều ngăn thông báo trong điều kiện phù hợp, nhưng khác về mô hình quản lý:** silence là đối tượng với matchers/expiry/comment; mute interval là lịch được định nghĩa trong cấu hình routing.

## 9. Trạng thái ở Prometheus và Alertmanager có thể khác nhau

### 9.1. Ma trận sự thật

| Prometheus | Alertmanager | Có nhận notification ngay không? | Diễn giải |
| --- | --- | --- | --- |
| Pending | Chưa nhận firing alert | **Không** | Chưa qua `for` |
| Firing | Mới vào group, đang `group_wait` | **Chưa** | Đang đợi gom nhóm |
| Firing | Active, route tới receiver bình thường | **Có thể** | Còn phụ thuộc nhịp gửi và mạng |
| Firing | Bị silence | **Không** trong lúc silence khớp | Điều kiện vẫn đúng |
| Firing | Bị inhibit | **Không** cho target bị inhibit | Source alert liên quan đang hoạt động |
| Firing | Route đang mute theo lịch | **Không** trong khoảng mute | Lịch không làm expression đổi |
| Firing | Không gửi được webhook | **Không thành công** | Kiểm tra retry/error/destination |
| Inactive/resolved | Alertmanager đang xử lý resolved | **Có thể có** resolved notification | Nếu receiver và timing cho phép |

Các notifications thực tế còn phụ thuộc HA, deduplication, receiver configuration và routing. “Đã firing” là điều kiện cần để có một active alert trong luồng, **không phải bằng chứng thông báo đã được giao tới người trực**.

### 9.2. Inhibition không retroactively thu hồi thông báo đã gửi

Nếu warning đã được gửi rồi sau đó critical mới firing, inhibition có thể ngăn **các notifications warning tiếp theo** nhưng không thể thu hồi email/ticket/page đã phát trước đó. `group_wait` có thể cho critical đến gần cùng thời điểm để giảm noise, nhưng không bảo đảm mọi nguồn critical sẽ có sẵn trước notification đầu tiên.

## 10. Lab end-to-end: Prometheus firing, Alertmanager route/group/inhibit/silence

Lab được thiết kế để **không gửi email, SMS, Slack hoặc page thật**. Mọi notification đều được chuyển tới một HTTP webhook **chỉ nằm trong Docker Compose network**, và webhook in thông tin nhận được ra container logs. Hai exporters giả lập trạng thái `level=0` (khỏe), `level=1` (cảnh báo) và `level=2` (sự cố nghiêm trọng). Toàn bộ việc thay trạng thái chỉ dành cho lab, **không triển khai endpoint điều khiển này trên ứng dụng production**.

Sơ đồ:

~~~mermaid
flowchart TD
    A["api-a: demo_service_failure_state"] --> P["Prometheus: 2 alert rules"]
    B["api-b: demo_service_failure_state"] --> P
    P -->|"firing"| AM["Alertmanager"]
    AM --> CR["Route payments-critical"]
    AM --> WR["Route payments-warning"]
    CR --> I["Inhibit warning cùng instance khi có critical"]
    WR --> I
    I --> WEB["Webhook receiver: ghi logs nội bộ"]
~~~

Tạo **sáu file** `app.py`, `webhook.py`, `prometheus.yml`, `alerts.yml`, `alertmanager.yml` và `compose.yaml` trong một **thư mục lab riêng**. Những đoạn dưới đây là nội dung để người học tự tạo và chạy; worker chỉ ghi bài Markdown được giao.

### 10.1. File `app.py` — exporter mô phỏng với trạng thái điều chỉnh được

~~~python
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlsplit

from prometheus_client import CONTENT_TYPE_LATEST, Gauge, generate_latest

failure_state = Gauge(
    "demo_service_failure_state",
    "Synthetic service failure level: 0 healthy, 1 degraded, 2 outage.",
)
failure_state.set(int(os.environ.get("INITIAL_LEVEL", "0")))


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, body, content_type="text/plain; charset=utf-8"):
        payload = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == "/metrics":
            self.respond(200, generate_latest(), CONTENT_TYPE_LATEST)
            return

        if url.path == "/set":
            # Chỉ dành cho lab! Không tạo endpoint mutate metric như thế này ở production.
            value = parse_qs(url.query).get("level", [""])[0]
            if value not in ("0", "1", "2"):
                self.respond(400, "level must be 0, 1 or 2\n")
                return
            failure_state.set(int(value))
            self.respond(200, f"failure level={value}\n")
            return

        self.respond(404, "Not found\n")

    def log_message(self, format_string, *args):
        return


HTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

Metric `demo_service_failure_state` là **Gauge**, nên không dùng `rate()` khi kiểm tra ngưỡng. Mỗi exporter chỉ xuất một sample trạng thái, còn các labels `service`, `environment`, `team` và `instance` được Prometheus gắn khi scrape.

### 10.2. File `webhook.py` — receiver chỉ ghi JSON notification

~~~python
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path != "/notify":
            self.send_response(404)
            self.end_headers()
            return
        length = int(self.headers.get("Content-Length", "0"))
        payload = json.loads(self.rfile.read(length).decode("utf-8"))
        alerts = [
            {
                "status": a.get("status"),
                "alertname": a.get("labels", {}).get("alertname"),
                "instance": a.get("labels", {}).get("instance"),
                "severity": a.get("labels", {}).get("severity"),
            }
            for a in payload.get("alerts", [])
        ]
        print(
            json.dumps(
                {
                    "status": payload.get("status"),
                    "receiver": payload.get("receiver"),
                    "groupLabels": payload.get("groupLabels"),
                    "alerts": alerts,
                },
                ensure_ascii=False,
            ),
            flush=True,
        )
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok")


ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
~~~

Webhook chỉ in các labels vô hại phục vụ lab. Trong thực tế, payload có thể chứa mô tả chi tiết, links hoặc labels nhạy cảm: cần xác thực, giới hạn quyền, xử lý retry/idempotency và không ghi thẳng payload chứa secrets ra log.

### 10.3. File `prometheus.yml` — scrape và gửi tới Alertmanager

~~~yaml
global:
  scrape_interval: 10s
  evaluation_interval: 15s

rule_files:
  - /etc/prometheus/alerts.yml

alerting:
  alertmanagers:
    - static_configs:
        - targets: ["alertmanager:9093"]

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: demo
    static_configs:
      - targets: ["api-a:8000", "api-b:8000"]
        labels:
          service: checkout
          environment: lab
          team: payments
~~~

Đây là cấu hình **Prometheus**, không phải Alertmanager. Hai exporters cùng service/environment/team, khác `instance`. Prometheus chỉ biết **địa chỉ** Alertmanager; nó chưa biết webhook cuối cùng ở đâu.

### 10.4. File `alerts.yml` — cùng một Gauge tạo warning và critical

~~~yaml
groups:
  - name: demo-service-health
    interval: 15s
    rules:
      - alert: DemoServiceDegraded
        expr: demo_service_failure_state{job="demo"} >= 1
        for: 30s
        labels:
          severity: warning
        annotations:
          summary: "Dịch vụ {{ $labels.service }} suy giảm trên {{ $labels.instance }}"
          description: "Mức lỗi giả lập >=1; đây chỉ là lab"

      - alert: DemoServiceOutage
        expr: demo_service_failure_state{job="demo"} >= 2
        for: 30s
        labels:
          severity: critical
        annotations:
          summary: "Dịch vụ {{ $labels.service }} lỗi nghiêm trọng trên {{ $labels.instance }}"
          description: "Mức lỗi giả lập >=2; đây chỉ là lab"
~~~

Ở `level=1`, rule warning đúng nhưng critical sai. Ở `level=2`, **cả hai expressions đúng**; sau khi đủ `for`, Prometheus có thể có **cả hai alert instances firing trên cùng instance**. Đây là tình huống phù hợp để minh họa inhibition ở Alertmanager.

Nhãn `team="payments"` đến từ target labels, còn `severity` đến từ rule. Nếu muốn route theo `team`, đừng vô tình bỏ nhãn `team` trong một phép aggregation PromQL trước khi tạo alert.

### 10.5. File `alertmanager.yml` — routing, grouping, inhibition và webhook

~~~yaml
global:
  resolve_timeout: 5m

route:
  receiver: fallback
  group_by: ['alertname', 'service', 'environment']
  group_wait: 20s
  group_interval: 1m
  repeat_interval: 5m
  routes:
    - receiver: payments-critical
      matchers:
        - team="payments"
        - severity="critical"

    - receiver: payments-warning
      matchers:
        - team="payments"
        - severity="warning"

receivers:
  - name: fallback
    webhook_configs:
      - url: http://webhook:8080/notify
        send_resolved: true

  - name: payments-critical
    webhook_configs:
      - url: http://webhook:8080/notify
        send_resolved: true

  - name: payments-warning
    webhook_configs:
      - url: http://webhook:8080/notify
        send_resolved: true

inhibit_rules:
  - source_matchers:
      - alertname="DemoServiceOutage"
      - severity="critical"
    target_matchers:
      - alertname="DemoServiceDegraded"
      - severity="warning"
    equal:
      - service
      - environment
      - instance
~~~

Trong cấu hình này:

1. Root `fallback` vẫn có receiver.
2. Alerts critical của team payments vào `payments-critical`.
3. Alerts warning của team payments vào `payments-warning`.
4. Alerts cùng `alertname,service,environment` được gom; labels `instance` nằm trong các alerts thành viên.
5. Warning trên **cùng instance** với critical phù hợp bị inhibit.
6. Mọi receivers đều gửi tới webhook **nội bộ**; payload `receiver` cho biết đã match route nào.

**Cần hiểu đúng:** do critical và warning khác `alertname`, chúng thuộc các notification groups khác nhau theo `group_by`. Inhibition vẫn có thể chặn warning theo labels phù hợp — suppression không phụ thuộc việc chúng nằm cùng notification group.

### 10.6. File `compose.yaml`

~~~yaml
services:
  api-a:
    image: python:3.12-slim
    environment:
      INITIAL_LEVEL: "0"
    working_dir: /app
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  api-b:
    image: python:3.12-slim
    environment:
      INITIAL_LEVEL: "0"
    working_dir: /app
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  webhook:
    image: python:3.12-slim
    working_dir: /app
    command: ["python", "webhook.py"]
    volumes:
      - ./webhook.py:/app/webhook.py:ro

  alertmanager:
    image: prom/alertmanager:latest
    command:
      - --config.file=/etc/alertmanager/alertmanager.yml
      - --storage.path=/alertmanager
    volumes:
      - ./alertmanager.yml:/etc/alertmanager/alertmanager.yml:ro
      - alertmanager-data:/alertmanager
    ports:
      - "127.0.0.1:9093:9093"
    depends_on:
      - webhook

  prometheus:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./alerts.yml:/etc/prometheus/alerts.yml:ro
      - prometheus-data:/prometheus
    ports:
      - "127.0.0.1:9090:9090"
    depends_on:
      - api-a
      - api-b
      - alertmanager

volumes:
  prometheus-data:
  alertmanager-data:
~~~

Chỉ Prometheus và Alertmanager UI/API được bind về `127.0.0.1` của host. Webhook và exporters không publish cổng ra host. Tuy vậy, các dịch vụ trong Compose network vẫn có thể truy cập chúng; đây không phải mạng nhiều tenant hoặc production.

Lab dùng image `latest` và cài Python package lúc start để ngắn gọn. Khi vận hành thực, **pin version/digest và dependencies**, áp dụng resource limits, auth/TLS/network policies và đảm bảo không ai có thể thay `level` bằng HTTP GET như trong mã minh họa.

### 10.7. Chạy và kiểm tra cấu hình

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=50 api-a
docker compose logs --tail=50 alertmanager

docker compose exec prometheus \
  promtool check config /etc/prometheus/prometheus.yml

docker compose exec prometheus \
  promtool check rules /etc/prometheus/alerts.yml

docker compose exec alertmanager \
  amtool check-config /etc/alertmanager/alertmanager.yml
~~~

Mở:

~~~text
Prometheus UI:   http://127.0.0.1:9090/
Prometheus Alerts: http://127.0.0.1:9090/alerts
Prometheus Targets: http://127.0.0.1:9090/targets
Alertmanager UI: http://127.0.0.1:9093/
~~~

Hai targets `api-a:8000` và `api-b:8000` phải UP trước khi thử cảnh báo. Lần khởi động đầu có thể chưa sẵn sàng do `pip install`; xem logs và xác minh metric thực đã được scrape.

~~~promql
up{job="demo"}

demo_service_failure_state{job="demo"}

ALERTS{alertname=~"DemoServiceDegraded|DemoServiceOutage"}
~~~

Ở trạng thái ban đầu `level=0`, không có alert firing của hai rules; metrics `ALERTS` chỉ có samples đối với những alert states đang được Prometheus ghi nhận, không thể coi sự vắng mặt là bằng chứng service khỏe nếu scrape đang hỏng.

### 10.8. Thí nghiệm A — Một instance có warning

Tại thư mục lab, thay trạng thái của `api-b`:

~~~bash
docker compose exec api-b python -c \
  "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/set?level=1').read().decode())"
~~~

Quan sát:

1. `demo_service_failure_state{instance="api-b:8000"}=1`.
2. Prometheus alert `DemoServiceDegraded` chuyển từ **pending** sang **firing** sau `for:30s` và các lần evaluation.
3. Alertmanager nhận warning, route sang `payments-warning`.
4. Sau `group_wait:20s` (và nếu không bị suppression), webhook logs ghi notification.

~~~bash
docker compose logs --tail=30 webhook
~~~

Payload minh họa:

~~~json
{
  "status": "firing",
  "receiver": "payments-warning",
  "groupLabels": {
    "alertname": "DemoServiceDegraded",
    "service": "checkout",
    "environment": "lab"
  },
  "alerts": [
    {
      "status": "firing",
      "alertname": "DemoServiceDegraded",
      "instance": "api-b:8000",
      "severity": "warning"
    }
  ]
}
~~~

Đây là **mẫu output mong đợi về cấu trúc**, không phải log đã được thực thi/xác minh. Thời điểm nhận phụ thuộc evaluation, group timing và kết nối; có thể có nhiều thông báo theo `repeat_interval`.

### 10.9. Thí nghiệm B — Cùng loại warning ở hai instances được gom

Đưa `api-a` lên mức 1:

~~~bash
docker compose exec api-a python -c \
  "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/set?level=1').read().decode())"
~~~

Sau đủ `for`, Alertmanager có warning ở hai instances. Vì `group_by` **không chứa `instance`**, những warning cùng `alertname,service,environment` có thể được gửi **trong cùng notification group**. Tuy nhiên:

- Nếu notification cho api-b đã được gửi, api-a là **alert mới trong nhóm đã tồn tại**, có thể chỉ xuất hiện ở lần gửi cập nhật sau `group_interval`.
- Grouping không thay đổi số **alert instances** ở Prometheus.
- Một group có thể có nhiều alerts với `instance` khác nhau trong payload.

Không kết luận grouping thất bại chỉ vì notification đầu tiên chưa có cả hai instances; cần xét thời điểm các alerts chuyển firing.

### 10.10. Thí nghiệm C — Critical của api-a ức chế warning của api-a

Đưa `api-a` lên mức 2:

~~~bash
docker compose exec api-a python -c \
  "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/set?level=2').read().decode())"
~~~

Kiểm tra Prometheus:

~~~promql
ALERTS{alertname="DemoServiceDegraded",instance="api-a:8000",alertstate="firing"}

ALERTS{alertname="DemoServiceOutage",instance="api-a:8000",alertstate="firing"}
~~~

Khi critical đủ `for`:

- Prometheus có thể **vẫn firing cả warning và critical** trên api-a.
- Alertmanager định tuyến critical tới `payments-critical`.
- Rule inhibition có source `DemoServiceOutage,critical`, target `DemoServiceDegraded,warning` và cùng `service,environment,instance`.
- Warning **của api-a** bị inhibit khỏi notifications khi điều kiện source còn đúng.
- Warning **của api-b** vẫn có thể được gửi vì `instance` khác.

Để kiểm chứng suppression, xem **Alertmanager UI / API** cùng logs webhook; không dựa vào việc `ALERTS` trong Prometheus biến mất, vì nó không biến mất chỉ do inhibition.

### 10.11. Thí nghiệm D — Silence critical trong bảo trì, nhưng vẫn firing

Trong Alertmanager UI ở `http://127.0.0.1:9093/`, tạo **silence** có matchers:

~~~text
alertname = DemoServiceOutage
instance  = api-a:8000
~~~

Đặt thời hạn ngắn, ví dụ **5 phút**, comment “Lab kiểm tra silence” và thông tin người tạo. Khi silence có hiệu lực:

- Critical `DemoServiceOutage` trên api-a **vẫn firing trong Prometheus** nếu level vẫn là 2.
- Alertmanager suppress notification critical phù hợp.
- Inhibition vẫn được đánh giá theo trạng thái source/target và matchers; **không giả định silence source critical tự làm warning được gửi lại**. Hãy quan sát trạng thái inhibit/silence thực tế.
- Không áp silence lên mọi `severity="critical"` chỉ để thấy UI hoạt động; phạm vi hẹp là lựa chọn an toàn.

Sau khi thử, để silence hết hạn hoặc kết thúc qua giao diện quản lý, rồi xác nhận Alertmanager có thể gửi notifications mới theo nhịp định tuyến. Một silence không nhất thiết khiến webhook lập tức nhận tin khi kết thúc; các timing rules vẫn áp dụng.

### 10.12. Thí nghiệm E — Resolve và quan sát webhook

Khôi phục cả hai exporters:

~~~bash
docker compose exec api-a python -c \
  "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/set?level=0').read().decode())"

docker compose exec api-b python -c \
  "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/set?level=0').read().decode())"

docker compose logs --tail=50 webhook
~~~

Khi condition không còn đúng, Prometheus chuyển alerts về inactive (theo evaluation cadence/semantics). Alertmanager có thể gửi notification `status="resolved"` nếu receiver `send_resolved: true` và state/group trước đó đã được thông báo phù hợp. **Không bảo đảm luôn có một resolved webhook cho mọi alert chưa từng được thông báo hoặc bị suppress.**

### 10.13. Kiểm tra qua HTTP API

~~~bash
# Prometheus: alert state từ phía rule evaluator.
curl -s http://127.0.0.1:9090/api/v1/alerts

# Alertmanager: active/resolved alerts và suppression status theo API.
curl -s http://127.0.0.1:9093/api/v2/alerts

# Nhóm notifications/alert groups hiện hành.
curl -s http://127.0.0.1:9093/api/v2/alerts/groups

# Danh sách silences và trạng thái.
curl -s http://127.0.0.1:9093/api/v2/silences
~~~

API results thay đổi theo thời điểm; muốn biết alert vì sao không được thông báo, kiểm tra labels, Alertmanager receiver, `status.silencedBy` / `status.inhibitedBy` (nếu có theo response schema), route và logs của webhook. Đừng kết luận từ một lần GET lúc chưa qua `for` hoặc `group_wait`.

### 10.14. Kết thúc lab

~~~bash
docker compose down
~~~

`docker compose down` không mặc định xóa named volumes `prometheus-data` và `alertmanager-data`. Một lần chạy lại có thể còn lịch sử/state trong retention và persistence. Không xóa volumes của môi trường có dữ liệu cần bảo toàn.

## 11. Kiểm thử cấu hình và quy tắc trước khi chạy production

### 11.1. Hai lớp kiểm thử riêng

**Lớp phát hiện (Prometheus):**

~~~bash
promtool check config prometheus.yml
promtool check rules alerts.yml
promtool test rules alert-rule-tests.yml
~~~

**Lớp phân phối (Alertmanager):**

~~~bash
amtool check-config alertmanager.yml
~~~

`promtool` kiểm tra rule files và expression theo khả năng của phiên bản công cụ. `amtool check-config` xác nhận cấu hình Alertmanager phù hợp schema mà công cụ hiểu. **Cả hai không chứng minh webhook cuối cùng đang nhận tin**, không xác minh on-call lịch trực và không thay thế thử nghiệm end-to-end trong môi trường kiểm soát.

### 11.2. Một unit test đơn giản cho pending/firing

File `unit-test-alerts.yml` minh họa một alert khi trạng thái lỗi giữ lâu hơn `for`. Giả sử `alerts.yml` chứa alert `DemoServiceOutage` từ mục 10:

~~~yaml
rule_files:
  - alerts.yml

evaluation_interval: 15s

tests:
  - interval: 15s
    input_series:
      - series: 'demo_service_failure_state{job="demo",service="checkout",environment="lab",team="payments",instance="api-a:8000"}'
        values: '2x15'

    alert_rule_test:
      - eval_time: 15s
        alertname: DemoServiceOutage
        exp_alerts: []

      - eval_time: 45s
        alertname: DemoServiceOutage
        exp_alerts:
          - exp_labels:
              job: demo
              service: checkout
              environment: lab
              team: payments
              instance: api-a:8000
              severity: critical
            exp_annotations:
              summary: 'Dịch vụ checkout lỗi nghiêm trọng trên api-a:8000'
              description: 'Mức lỗi giả lập >=2; đây chỉ là lab'
~~~

Chạy bằng:

~~~bash
promtool test rules unit-test-alerts.yml
~~~

Tại T=15s, alert chưa đủ `for:30s` và chưa firing. Tại T=45s, nếu input liên tục đúng từ mốc đầu và evaluation 15s, alert dự kiến firing. Bài kiểm thử này **chỉ kiểm tra quy tắc Prometheus**; silence/inhibition/routing cần được thử trên Alertmanager riêng. Nếu dùng phiên bản công cụ khác, đối chiếu syntax fixtures và kiểm tra thông báo lỗi thực thay vì mặc định ví dụ đã được chạy thành công.

### 11.3. Routing tests và kịch bản tối thiểu

Với môi trường có `amtool` hỗ trợ kiểm tra route trực tiếp, có thể dùng chức năng route test theo phiên bản. Dù có công cụ nào, hãy xác minh **ít nhất** bảng kịch bản:

| Alert labels | Receiver kỳ vọng | Ghi chú |
| --- | --- | --- |
| `team=payments, severity=critical` | `payments-critical` | Match tuyến con đầu |
| `team=payments, severity=warning` | `payments-warning` | Match tuyến con thứ hai |
| `team=platform, severity=critical` | `fallback` trong cấu hình lab | Không có platform route ở lab |
| Thiếu `team`, `severity=warning` | `fallback` | Phát hiện thiếu ownership labels |
| Hai warning khác `instance` nhưng cùng `alertname/service/environment` | Một notification group | Có thể update theo `group_interval` |
| Critical + warning cùng `instance` | Critical nhận, warning bị inhibit | Firing vẫn thấy ở Prometheus |
| Critical api-a, warning api-b | Hai alerts không inhibit lẫn nhau | Có label `instance` trong `equal` |
| Critical bị silence | Không có critical notification trong thời gian silence | Vẫn phải firing ở Prometheus |

Kiểm thử route tới **receiver thử nghiệm** trước khi kết nối đến kênh on-call thật; không phát tín hiệu giả vào lịch trực production chỉ để test cấu hình.

### 11.4. Test khi alert đổi nhãn trong quá trình deploy

Thay đổi `job`, `service`, `team`, `region`, `severity` hay `instance` có thể làm:

- Alert identity thay đổi, ảnh hưởng dedup.
- Route không còn match, rơi vào fallback.
- Grouping bị tách/gộp khác trước.
- Inhibition thất bại do labels trong `equal` không còn đồng nhất.
- Các silence đang hoạt động không còn khớp alerts mới.

Với mọi thay đổi nhãn lớn, chạy song song/canary và kiểm tra Alertmanager routing. Đừng cho rằng PromQL rule có thể firing thì thông báo chắc chắn vẫn đến đúng người như cũ.

## 12. Quan sát chính pipeline cảnh báo

### 12.1. Cần giám sát những tầng nào?

Một hệ thống không được coi là “đã có alerting” chỉ vì đã viết được YAML:

~~~mermaid
flowchart TD
    MET["Raw metric có dữ liệu?"] --> PR["PromQL expr đúng?"]
    PR --> STATE["Alert thành firing đúng lúc?"]
    STATE --> TRAN["Prometheus giao alert tới Alertmanager?"]
    TRAN --> MATCH["Route / silence / inhibit đúng?"]
    MATCH --> HOOK["Receiver nhận thành công?"]
    HOOK --> HUMAN["Người trực có hành động?"]
~~~

Từng mũi tên có khả năng thất bại **độc lập**. Ví dụ:

- Metric bị drop bởi `metric_relabel_configs`: PromQL rỗng và rule không firing.
- Alert firing nhưng `alertmanagers` chỉ tới sai hostname: lỗi truyền.
- Alertmanager nhận alert nhưng route `team` sai: gửi fallback hoặc receiver không mong muốn.
- Receiver trả HTTP 500: Alertmanager ghi lỗi/retry, nhưng không có thông báo được xử lý.
- Receiver trả HTTP 200: chứng minh đích HTTP đã phản hồi thành công, **không chứng minh** người trực đã đọc hoặc ticket đã được xử lý.

### 12.2. Kiểm tra Prometheus

~~~promql
# Alert instances đang pending/firing mà Prometheus xuất dưới series ALERTS.
ALERTS{alertname="DemoServiceOutage"}

# Scrape success của metrics source.
up{job="demo"}

# Kiểm tra alert rule evaluator có lỗi trong các phiên bản hỗ trợ.
rate(prometheus_rule_evaluation_failures_total[5m])

# Số lỗi gửi notifications sang Alertmanager, nếu metric có trong phiên bản.
rate(prometheus_notifications_errors_total[5m])
~~~

Các tên metrics nội bộ và labels có thể khác theo phiên bản Prometheus. Hãy kiểm tra chúng bằng truy vấn raw metrics và `/metrics` của Prometheus thật, không hardcode alert kiểm tra một metric nội bộ mà version hiện tại không xuất.

Đọc:

~~~text
Prometheus /alerts
Prometheus /rules
Prometheus /api/v1/alerts
Prometheus /api/v1/rules
Prometheus /status
~~~

`/alerts` cho biết trạng thái phát hiện của rule. Nó không thể tự xác nhận “đã giao notification qua email” sau khi Alertmanager xử lý.

### 12.3. Kiểm tra Alertmanager

Một số metrics tự giám sát hữu ích trên các phiên bản hỗ trợ:

~~~promql
# Lượng notifications được thực hiện theo integration.
rate(alertmanager_notifications_total[5m])

# Lỗi gửi notifications tới integrations.
rate(alertmanager_notifications_failed_total[5m])

# Số active alerts Alertmanager biết đến (không phải RPS của dịch vụ).
alertmanager_alerts
~~~

Trong triển khai thực tế, **Prometheus phải scrape Alertmanager** nếu muốn truy vấn các metrics trên. File lab mục 10 chỉ scrape chính Prometheus và hai exporters; vì vậy ba ví dụ trên là **truy vấn tham khảo** và sẽ không tự có dữ liệu trong lab trừ khi bổ sung một scrape job cho Alertmanager:

~~~yaml
scrape_configs:
  - job_name: alertmanager
    static_configs:
      - targets: ["alertmanager:9093"]
~~~

Khi thêm job vào Prometheus config, cần reload/restart theo quy trình phù hợp, kiểm tra `up{job="alertmanager"}` và metric names. Không coi `alertmanager_notifications_total > 0` là bằng chứng alerting hiện tại đã giao tới đúng người; nó chỉ là counter events ở một phạm vi thời gian.

### 12.4. Health và trạng thái các instances

~~~text
Prometheus up{job="alertmanager"} = 1?
Alertmanager UI/API còn truy cập được?
Receiver webhook hoặc dịch vụ on-call có health status?
Có notifications failed/retries tăng bất thường?
Có silence nào rộng hoặc hết hạn không như kỳ vọng?
Có route nào đang match sang fallback quá nhiều?
~~~

Một tổ chức thường cần **dead-man's switch/heartbeat monitoring** ở ngoài cùng: hệ thống định kỳ phát tín hiệu kiểm tra đầu-cuối, dịch vụ ngoài hệ thống cảnh báo xác nhận tín hiệu đã đến, nếu không sẽ báo qua kênh khác. Đừng chỉ dùng Prometheus tự giám sát Prometheus; khi nó chết hẳn, rules của chính nó không tiếp tục đánh giá.

### 12.5. `resolve_timeout` không thay `for`

~~~yaml
global:
  resolve_timeout: 5m
~~~

`resolve_timeout` là cấu hình Alertmanager liên quan đến cách xác định một alert đã resolve khi thông tin từ nguồn **không có trường thời hạn phù hợp**, theo semantics API/integration. Nó **không** có nghĩa mọi alert phải đúng liên tục 5 phút mới firing; đó là việc của `for` trong Prometheus. Với Prometheus là nguồn alert hiện đại, không nên dựa vào `resolve_timeout` như giải pháp thay thế truyền trạng thái resolved và kiểm tra network.

## 13. Những cách khử nhiễu cần thiết và phản tác dụng

### 13.1. Chặn warning do critical liên quan, không chặn cảnh báo độc lập

Ví dụ dependency hợp lý:

~~~text
Database cluster unreachable (critical)
  ├─ Checkout DB latency high (warning)
  ├─ Checkout retry rate high (warning)
  └─ Checkout connection pool pending high (warning)
~~~

Khi root cause database critical xảy ra, một số warnings của cùng phạm vi có thể được inhibit để giảm nhiễu. Nhưng “critical bất kỳ trong environment=prod” **không nên** chặn mọi warning production:

~~~yaml
# VÍ DỤ THIẾT KẾ NGUY HIỂM: scope quá rộng, không dùng trực tiếp.
inhibit_rules:
  - source_matchers:
      - severity="critical"
    target_matchers:
      - severity="warning"
    equal:
      - environment
~~~

Nếu tất cả alerts cùng `environment="prod"`, một critical không liên quan có thể chặn warnings của nhiều dịch vụ. Cần match nguồn/tên alert cụ thể và các labels quan hệ như `cluster,service,instance` theo topology thực tế.

### 13.2. Grouping quá rộng có thể che mức độ nghiêm trọng

~~~yaml
# Thường quá rộng đối với nhiều hệ thống:
group_by: ['team']
~~~

Một group duy nhất cho mọi alert của team có thể gộp sự cố ở 10 services/3 regions vào một thông báo rất dài. Người trực khó đọc, còn `group_interval` làm những alert mới xuất hiện **chậm được thông báo hơn**.

Một bộ group keys an toàn hơn khi phù hợp:

~~~yaml
group_by: ['alertname', 'service', 'environment']
~~~

Nếu incident cần tách từng region, thêm `region`. Nếu muốn từng instance page riêng, cân nhắc giữ `instance` nhưng hiểu lượng notifications sẽ tăng. Không có một cấu hình `group_by` đúng cho mọi dịch vụ.

### 13.3. Grouping quá hẹp tạo notification storm

~~~yaml
# Rất dễ làm một rollout tạo hàng trăm notification groups.
group_by: ['alertname', 'instance', 'pod_uid']
~~~

Với pods có `pod_uid` liên tục đổi, Alertmanager thấy group labels khác và có thể tạo nhiều nhóm mới. Thử nhìn sự cố từ góc nhìn **người trực cần quyết định ở cấp service/cluster**, sau đó để từng instance trong phần mô tả hoặc liên kết dashboard.

### 13.4. Silence vô thời hạn khiến alerting bị “mù”

Silence không thay thế remediation. Với mọi silence trong production cần:

- Người tạo và ticket/runbook làm lý do.
- Matchers tối thiểu, rõ `service/environment/alertname` và phạm vi ảnh hưởng.
- Thời hạn hết hiệu lực, không để vô thời hạn tùy tiện.
- Kiểm tra những alerts bị match trước và trong silence.
- Quy trình review silences đang active định kỳ.

Khi bảo trì gây lỗi thật, Prometheus vẫn lưu metrics và alert states; đây là lợi ích của silence so với tắt instrumentation hoặc xóa rule. Nhưng nếu Alertmanager/UI cũng bị mất, cần có kế hoạch truy cập/kiểm soát cấu hình từ hệ thống quản trị.

### 13.5. Mute và inhibition không thay cho escalation policy

Một critical có thể được route tới nhóm on-call chính, rồi tự động escalate nếu không được acknowledge. Quy tắc ai nhận và escalation qua nhiều cấp thường còn nằm trong **hệ thống quản trị trực ca** hoặc tích hợp downstream. Alertmanager quyết định routing/sending theo receivers/timing, không tự đảm bảo người nhận đã acknowledge ticket hoặc đã khắc phục sự cố.

## 14. Tích hợp Grafana, on-call và vận hành SLO

### 14.1. Grafana dashboard không giống hệ thống alert delivery

Grafana có thể:

- Truy vấn Prometheus và vẽ biểu đồ metrics.
- Cho người trực điều tra alert bằng các dashboard links.
- Có **Grafana-managed alerting** riêng nếu được cấu hình.

Không mặc định mọi cảnh báo “hiển thị trong Grafana” đều là **Prometheus alerting rule được chuyển qua cùng một Alertmanager**. Cần biết rule được đánh giá ở Prometheus hay Grafana, notification policy nằm ở Alertmanager nào và có bao nhiêu pipeline độc lập.

### 14.2. Liên kết dashboard và runbook trong annotations

~~~yaml
annotations:
  summary: "{{ $labels.service }} có tỉ lệ lỗi 5xx cao"
  description: "Xem throughput, error ratio và latency p95"
  runbook_url: "https://example.invalid/runbooks/checkout-high-errors"
  dashboard_url: "https://example.invalid/dashboards/checkout"
~~~

Trong production, thay URL minh họa bằng địa chỉ được phân quyền đúng; không đặt token tĩnh/secret vào URL. Alertmanager/templates của receiver có thể đưa annotations vào notification, nhưng **routing vẫn nên dựa trên labels ổn định**.

### 14.3. SLO burn-rate alert cần cả định nghĩa và route

Một alerting rule phát hiện burn rate tăng:

~~~yaml
groups:
  - name: slo-burn
    rules:
      - alert: CheckoutErrorBudgetBurnHigh
        expr: |
          (
            (
              sum by (service) (
                rate(http_requests_total{
                  service="checkout",status=~"5.."
                }[5m])
              )
              /
              sum by (service) (
                rate(http_requests_total{service="checkout"}[5m])
              )
            ) / 0.001
          ) > 14.4
        for: 2m
        labels:
          severity: critical
          team: payments
        annotations:
          summary: "Checkout tiêu thụ ngân sách lỗi nhanh"
~~~

Đây là **một biểu thức minh họa duy nhất ở cửa sổ 5 phút**, không phải bộ multiwindow SLO alerting đầy đủ. Để tránh nhiễu cần thường kiểm tra cửa sổ nhanh/chậm, lượng traffic, numerator/denominator data completeness và chọn ngưỡng theo SLO 30 ngày hoặc thời kỳ thích hợp.

Prometheus quyết định lúc `CheckoutErrorBudgetBurnHigh` firing. Alertmanager quyết định gửi alert này tới nhóm trực nào, gom với alerts cùng service ra sao, có silence trong bảo trì không và có notification trùng từ HA hay không.

### 14.4. Trùng notifications từ nhiều hệ thống đánh giá

Nếu vừa có Prometheus alert rules vừa có Grafana-managed alerts phát hiện cùng sự cố, có thể xuất hiện hai alert names hoặc label sets khác nhau, dẫn đến **hai notifications**. Alertmanager chỉ dedup khi các alert identities phù hợp trong phạm vi cấu hình; không thể suy luận chúng đại diện cùng incident chỉ vì annotations giống nhau.

Chọn một chủ sở hữu alert condition, hoặc thiết kế dedup/escalation phía incident management có chủ đích. Tài liệu hóa alert nào đến từ Prometheus, Grafana hoặc hệ thống giám sát khác để hỗ trợ debug.

## 15. Bảo mật, quyền và mức độ sẵn sàng của Alertmanager

### 15.1. Những endpoint nào cần bảo vệ?

Prometheus và Alertmanager có các API/UI cho xem alerts, routes hoặc tạo/quản lý silences. Người có quyền tạo silence rộng có thể **ngăn cảnh báo nghiêm trọng tới on-call** mà không cần sửa một dòng PromQL nào.

Khuyến nghị:

1. Hạn chế network access tới Alertmanager API/UI và endpoint cấu hình/reload.
2. Áp dụng TLS/auth và phân quyền phù hợp qua hạ tầng/reverse proxy hoặc giải pháp được nhà cung cấp hỗ trợ.
3. Quản lý credentials của email/webhook/on-call integrations trong secret store, không commit secrets vào tài liệu hoặc mã nguồn.
4. Ghi lại việc tạo/chỉnh sửa silences và thay đổi routing, đối chiếu với ticket/change management.
5. Tránh đưa PII, token, raw URL hoặc thông tin khách hàng vào alert labels/annotations.
6. Đảm bảo receivers xử lý HTTPS/certificates, retries, rate limits và idempotency khi thích hợp.

### 15.2. Cấu hình Alertmanager HA và duplicates

Một hệ thống có thể có nhiều Prometheus và nhiều Alertmanager instances. Thiết kế HA đúng cần:

- Prometheus instances có đường truyền tới các Alertmanager nodes được quản lý.
- Các Alertmanager replicas thuộc cùng thiết kế HA/cluster gossip được cấu hình và kết nối đúng khi cần.
- Alert labels ổn định giữa các Prometheus replicas để dedup, nhưng vẫn phân biệt nguồn thật khác nhau.
- Cấu hình routing/receivers tương đồng giữa các Alertmanager replicas.
- Kiểm thử failover, silences replication, notification dedup và mất network/partition.

**Không cam kết “chính xác một notification” trong mọi tình huống phân vùng mạng hoặc retry.** Receivers/incident tools nên xử lý notifications có thể lặp bằng identity/idempotency phù hợp. Một webhook trả HTTP 200 chỉ xác nhận đã nhận request, không cam kết phần xử lý downstream hoàn tất.

### 15.3. Lưu trữ dữ liệu và HA không giống retention của TSDB

Prometheus TSDB lưu raw/recorded metrics; Alertmanager quản lý **alerts, silences và notification state** liên quan tới phân phối. Đây là hai loại trạng thái khác nhau:

- Xóa/silence một alert ở Alertmanager không xóa Counter gốc trong Prometheus TSDB.
- Việc Prometheus retention hết hạn không giống silences tự hết hạn.
- Khi Alertmanager restart, trạng thái grouping/silences có thể phụ thuộc persistence/HA configuration; thử nghiệm hành vi với storage path và topology thật.
- Không suy ra “đã resolved” chỉ vì user xóa một silence hoặc panel Grafana đổi màu.

## 16. Runbook xử lý cảnh báo thất lạc, trùng và im lặng

### 16.1. Bảng chẩn đoán

| Triệu chứng | Tầng nghi ngờ | Kiểm chứng và cách xử lý |
| --- | --- | --- |
| Metrics bình thường nhưng không có alert firing | PromQL/threshold | Chạy `expr` trực tiếp, kiểm tra đơn vị và time range |
| Rule pending lâu không firing | Prometheus `for`/evaluation | Condition có liên tục đúng không, scrape jitter, `for` |
| Prometheus không load alert rule | Config/rule loading | `promtool check rules`, `/rules`, logs, `rule_files` |
| Rule expression rỗng sau deploy | Metrics labels hoặc target drop | `up`, raw selector, vector matching, relabeling |
| Prometheus firing nhưng Alertmanager không thấy | Alertmanager discovery/network | `alerting.alertmanagers`, HTTP connectivity, notification errors |
| Alertmanager thấy nhưng route sang fallback | Labels hoặc route order | So matchers, `team/severity`, nested routes và `continue` |
| Alertmanager thấy nhưng không có notification ngay | Group timing | `group_wait`, `group_interval`, `repeat_interval` |
| Alert firing nhưng có `silencedBy` | Silence | Kiểm tra matchers, comment, start/end, owner |
| Warning firing nhưng có `inhibitedBy` | Inhibition | Tìm source critical và `equal` labels |
| Notification không đến trong ca bảo trì | Mute time interval | Lịch, timezone, route scope |
| Webhook liên tục trả 500/timeout | Receiver/integration | Webhook logs, network, TLS, retry metrics |
| Một instance gửi nhiều notifications trùng | Labels/HA/route `continue` | So alert labels, HA replica labels, overlapping routes |
| Một sự cố ở 20 pods tạo 20 pages | `group_by` quá hẹp | Bỏ pod/instance từ group key khi hợp lý, giữ trong annotations |
| Thêm instance mới nhưng không có notification ngay | `group_interval` | Group đã thông báo, chờ cập nhật |
| Critical đã dừng mà warning vẫn chưa nhận | State/timing/suppression | Kiểm tra silence/inhibition hiện tại và group timing |
| Có resolved notification nhưng incident chưa xong | Downstream workflow | Đối chiếu condition thực, trạng thái ticket/ack |
| Nhận page sai team sau đổi nhãn | Label contract/routing | Kiểm tra `team` từ rule và metadata, rollback labels |
| Silence match quá nhiều alerts | Matchers rộng | Thu hẹp phạm vi, hết hạn, audit/approve |
| `up==0` không tạo thông báo | Alert rule/data path hoặc Alertmanager | Xác minh rule firing rồi dò pipeline từng tầng |
| Prometheus chết không tự báo | Self-monitoring limitation | External heartbeat/HA/giám sát ngoài hệ thống |

### 16.2. Quy trình chẩn đoán mười bước

1. **Xác định alert cụ thể:** `alertname,service,environment,instance,severity,team` và thời gian kỳ vọng.
2. **Kiểm tra metric gốc:** raw time series, scrape target, discovery, timestamp/staleness và đủ samples.
3. **Chạy `expr` trực tiếp:** có phần tử vượt ngưỡng không, labels có match đúng không?
4. **Xem Prometheus `/alerts`:** inactive, pending hay firing? `for` đã đủ chưa?
5. **Xem `/rules` và logs:** rule được load, evaluation có lỗi, last evaluation mới không?
6. **Kiểm tra kết nối Prometheus → Alertmanager:** config `alertmanagers`, endpoints, error/retry metrics.
7. **Xem Alertmanager active alerts:** alert có đến, labels/annotations đúng không?
8. **Kiểm tra route, group và suppression:** receiver nào, group_by, `group_wait`, `group_interval`, silence, inhibition, mute time?
9. **Kiểm tra receiver:** webhook/email/on-call delivery errors, HTTP response, secret/TLS/network và downstream acknowledgement.
10. **Kiểm tra liên tục và rollback:** cảnh báo có bị trùng/thiếu sau deploy không, điều chỉnh đúng tầng và ghi lại incident.

**Quy tắc điều tra:** bắt đầu từ tầng đầu tiên kết quả khác kỳ vọng; không chỉnh mọi timeout của Alertmanager để chữa một expression PromQL rỗng, và không sửa PromQL để chữa một silence đang active.

### 16.3. Khi có nhiều notifications cùng lúc

Chẩn đoán theo thứ tự:

~~~text
Một alert instance hay nhiều alert instances?
  → Nếu nhiều: Prometheus expr tạo bao nhiêu bộ labels?
Cùng một receiver hay nhiều receivers?
  → Nếu nhiều: route order, continue, duplicate pipelines?
Cùng groupLabel hay nhiều groupLabels?
  → Nếu nhiều: group_by có giữ pod/instance/high-cardinality?
Cùng alert identity đến từ nhiều Prometheus?
  → Kiểm tra external_labels và HA dedup.
Lặp theo thời gian?
  → Kiểm tra repeat_interval, notify retries, receiver acknowledgements.
~~~

Không dùng silence toàn bộ alerts làm giải pháp đầu tiên cho notification storm: bạn có thể làm mất cả cảnh báo mới quan trọng. Nếu cần khẩn cấp giảm tiếng ồn, chọn matchers chính xác, expiry ngắn và người chịu trách nhiệm.

## 17. Câu hỏi và bài tập tự kiểm tra

1. Câu hỏi “Có 5xx RPS vượt 10 không?” thuộc Prometheus hay Alertmanager?
2. Câu hỏi “Cảnh báo chuyển tới đội payments hay platform?” thuộc thành phần nào?
3. `for: 2m` có tác động gì đến trạng thái `pending` và `firing`?
4. `group_wait: 30s` khác `for: 30s` ở điểm nào?
5. `keep_firing_for` khác `repeat_interval` ra sao?
6. Một alert firing có thể không có notification vì những nguyên nhân nào?
7. Hai alerts khác `instance` nhưng cùng `alertname,service,environment` có thể thuộc một group không?
8. Grouping có thay đổi số alert instances ở Prometheus không?
9. Vì sao route root cần `receiver` fallback?
10. Một alert match hai siblings nhưng sibling đầu có `continue: false`: chuyện gì xảy ra?
11. Khi nào nên dùng `continue: true` và rủi ro của nó?
12. Route `team="payments",severity="critical"` làm gì nếu alert thiếu team?
13. Vì sao `team` nên là alert label mà không chỉ là annotation text?
14. `group_by: ['team']` có thể tạo vấn đề gì với nhiều service?
15. `group_by: ['pod_uid']` có thể tạo vấn đề gì khi rolling deployments?
16. Phân biệt `group_interval` với `repeat_interval`.
17. Silence cần những thành phần nào để dùng an toàn trong bảo trì?
18. Inhibition có khiến Prometheus ngừng firing target warning không?
19. Vì sao cần `equal: [service,environment,instance]` thay vì chỉ `environment`?
20. Nếu cả source và target đều thiếu `instance`, điều gì có thể xảy ra?
21. Vì sao một warning đã gửi không thể thu hồi sau khi critical mới firing?
22. `mute_time_intervals` phù hợp với tình huống nào khác silence thủ công?
23. `up=1` của metrics endpoint có đồng nghĩa API business đã healthy không?
24. Khi Prometheus firing nhưng Alertmanager UI không thấy alert, cần kiểm tra những tầng nào?
25. Khi Alertmanager UI thấy alert nhưng webhook logs không có gì, cần kiểm tra gì?
26. Thí nghiệm C của lab cho thấy warning api-a và api-b khác nhau thế nào khi api-a critical?
27. Khi tạo silence cho DemoServiceOutage, source critical còn firing ở Prometheus không?
28. Vì sao resolved notification không chứng minh incident ticket đã được đóng?
29. Nhãn `replica` khác nhau giữa hai Prometheus HA nodes ảnh hưởng dedup thế nào?
30. Khi nào gửi notification qua hai receivers là hành vi mong muốn, và khi nào nó là lỗi?
31. `amtool check-config` có chứng minh được một webhook đang hoạt động không?
32. Tại sao một heartbeat/dead-man's switch ngoài hệ thống giám sát lại hữu ích?
33. Trong môi trường có Grafana-managed alerts, nguy cơ duplicate pipeline là gì?
34. Kể ba nhãn thích hợp dùng routing và ba nhãn không nên đưa vào alert labels.
35. Tại sao `resolve_timeout` không thể thay `for`?
36. Xây dựng bảng kiểm cho một lần đổi route từ payments sang platform mà không bỏ sót alert.

**Đáp án định hướng:**

- (1) Prometheus `expr`. (2) Alertmanager routes. (3) Đòi điều kiện liên tục đủ `for` mới firing.
- (4) `for` trì hoãn firing; `group_wait` trì hoãn notification đầu tiên của group. (5) `keep_firing_for` giữ trạng thái firing; `repeat_interval` nhắc lại notification.
- (6) Pending, group_wait, silence, inhibition, mute, route/receiver lỗi, notification timing/network. (7) Có nếu group key không giữ instance. (8) Không.
- (9) Xử lý alerts không match routes con. (10) Dừng xét siblings sau match. (11) Cần hai owners cùng nhận nhưng có thể duplicate.
- (12) Không match, có thể vào fallback. (13) Routing match labels. (14) Gom các incident khác service quá rộng. (15) Group churn/notification storm.
- (16) Cập nhật group khi có thay đổi vs nhắc lại group vẫn firing. (17) Matchers hẹp, start/end, owner, comment, expiry.
- (18) Không. (19) Chỉ suppress cùng phạm vi liên quan. (20) Missing/empty có thể được coi bằng nhau và inhibition quá rộng.
- (21) Inhibition chỉ ảnh hưởng gửi tiếp. (22) Lịch mute định kỳ. (23) Không, đó là scrape health.
- (24) Config Alertmanager endpoint, network, delivery errors, logs, alert labels. (25) Route match, group_wait, silence/inhibit/mute, webhook response và container logs.
- (26) Api-a warning bị inhibit bởi critical cùng instance; api-b warning vẫn có thể được gửi. (27) Có, nếu expression vẫn đúng.
- (28) Alertmanager không điều phối xử lý ticket. (29) Hai label identities khác có thể gây duplicate. (30) Có chủ đích gửi nhiều đội hoặc do `continue` sai.
- (31) Không, nó chỉ validate config. (32) Prometheus chết không tự báo được. (33) Hai hệ thống đánh giá cùng incident có thể page hai lần.
- (34) Tốt: service,team,severity; tránh request_id,token,user_id. (35) Một bên trạng thái Alertmanager lúc mất thông tin kết thúc, một bên trạng thái pending trong Prometheus.
- (36) Inventory alerts/labels/receivers, test routing, canary webhook, xác minh notifications, kiểm tra fallback, rollback config và audit.

## 18. Checklist trước khi đưa Alertmanager vào production

### 18.1. Prometheus và rule logic

- [ ] Alert expr phản ánh sự cố thật, có nguồn metrics đáng tin, có đủ scrape samples.
- [ ] Có `for`/`keep_firing_for` hợp lý để giảm flapping, không dùng chúng để thay routing.
- [ ] Alert output labels ổn định: `service,environment,team,severity`; tránh PII/secrets/high-cardinality.
- [ ] Prometheus đã khai báo Alertmanager endpoints đúng, có HA/network/TLS/auth cần thiết.
- [ ] Có alert cho mất scrape/data presence, không coi empty vector là khỏe.
- [ ] Alert mới được kiểm thử bằng `promtool check rules` và `promtool test rules`.

### 18.2. Alertmanager và notifications

- [ ] Có root receiver fallback và route tree ưu tiên rõ ràng; không có shadowing routes ngoài chủ đích.
- [ ] `matchers` sử dụng labels có thật và có kiểm thử với trường hợp thiếu nhãn.
- [ ] `continue` được dùng ít và có chủ đích; không duplicate paging ngoài yêu cầu.
- [ ] `group_by` phản ánh phạm vi incident; không dùng pod UID hoặc labels động nếu không cần.
- [ ] `group_wait,group_interval,repeat_interval` được chọn theo nhu cầu phản ứng và giới hạn notification.
- [ ] Inhibition có source/target phân biệt, `equal` đủ scope, tránh labels thiếu làm suppress rộng.
- [ ] Silences có owner, comment, matchers hẹp và thời hạn; có quy trình audit.
- [ ] Mute time intervals đúng timezone, thời gian và route, có review với người trực.
- [ ] Receivers được test end-to-end bằng kênh thử nghiệm, có cơ chế secrets và retries.
- [ ] `amtool check-config` PASS; runtime Alertmanager đã load cấu hình đúng.
- [ ] Có kiểm tra notification failures, dedup, HA và receiver delivery.

### 18.3. Người trực và an toàn vận hành

- [ ] Có runbook và dashboard links phù hợp trong alert annotations.
- [ ] Có quy trình acknowledgement/escalation ở hệ thống on-call downstream.
- [ ] Có kênh giám sát ngoài hệ thống (heartbeat/dead-man's switch) cho Prometheus/Alertmanager.
- [ ] Kiểm tra trạng thái khi target mất, khi Alertmanager restart, khi webhook timeout và khi silence hết hạn.
- [ ] Không phát synthetic page thật khi thử cấu hình; dùng webhook/kênh test.
- [ ] Có owner và kế hoạch rollback cho mọi thay đổi route/grouping/inhibition.
- [ ] Không công khai Alertmanager API/silences; kiểm soát ai được thay đổi notification policy.

## 19. Nguồn tham khảo chính thức và kết luận

Đối chiếu cú pháp và semantics với **phiên bản Prometheus/Alertmanager đang triển khai**:

- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) — `alert`, `expr`, `for`, `keep_firing_for`, labels và annotations.
- [Prometheus — Alertmanager overview](https://prometheus.io/docs/alerting/latest/alertmanager/) — routing, grouping, inhibition, silences và HA.
- [Prometheus — Alertmanager configuration](https://prometheus.io/docs/alerting/latest/configuration/) — route, receivers, matchers, `group_by`, time intervals và inhibition rules.
- [Prometheus — Notification template reference](https://prometheus.io/docs/alerting/latest/notifications/) — templates và dữ liệu notification.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) — `alerting.alertmanagers` và rule files.
- [Prometheus — Rule unit testing](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/) — `promtool test rules`.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/) — `/api/v1/alerts` và `/api/v1/rules`.
- [Alertmanager — Management API](https://prometheus.io/docs/alerting/latest/management_api/) — truy vấn và quản lý trạng thái Alertmanager qua API.
- [Alertmanager — amtool CLI](https://github.com/prometheus/alertmanager#amtool) — kiểm tra cấu hình và thao tác quản trị bằng công cụ amtool; đối chiếu theo phiên bản đang dùng.

**Kết luận:** **Prometheus là nơi phát hiện và giữ trạng thái alert**, còn **Alertmanager là nơi quyết định phân phối notification**. `for` khác `group_wait`; `keep_firing_for` khác `repeat_interval`; grouping không phải PromQL aggregation; silence, inhibition và mute interval **không làm alert rule hết firing**. Khi một alert firing mà không có notification, hãy kiểm tra lần lượt **rule → kết nối → route → group timing → suppression → receiver → on-call**, thay vì sửa nhầm tầng. Một cấu hình tốt vừa đảm bảo sự cố quan trọng **đến đúng người**, vừa kiểm soát noise mà không che mất tín hiệu vận hành thiết yếu.
