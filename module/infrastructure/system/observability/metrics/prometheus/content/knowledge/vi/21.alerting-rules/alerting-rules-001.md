# Quan hệ giữa biểu thức PromQL, alerting rule và Alertmanager

## 1. Một cảnh báo đi từ metric tới người trực như thế nào?

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus thu thập metrics dạng chuỗi thời gian bằng scrape, service discovery và relabeling, lưu dữ liệu vào TSDB, cho phép truy vấn PromQL và hỗ trợ recording/alerting rules. Alertmanager là thành phần tiếp theo trong luồng **cảnh báo từ metrics**, giúp đội vận hành không phải tự đọc hàng trăm dòng kết quả PromQL để nhận biết sự cố.

Một câu hỏi quen thuộc: “Nếu metric `up` của một instance bằng 0 trong hai phút, ai quyết định đây là cảnh báo và ai gửi tin nhắn cho người trực?” Câu trả lời là **ba tầng có trách nhiệm khác nhau**:

1. **Biểu thức PromQL** mô tả điều kiện bằng dữ liệu đã được ingest: ví dụ `up{job="checkout"} == 0`.
2. **Alerting rule trong Prometheus** đánh giá biểu thức theo lịch, quản lý trạng thái `inactive → pending → firing` và tạo đối tượng alert có labels/annotations.
3. **Alertmanager** nhận alert từ Prometheus, **nhóm, khử trùng lặp, áp dụng silence/inhibition, định tuyến đến receiver** như webhook, email hoặc hệ thống trực ca. Nó không tự chạy PromQL trên TSDB của Prometheus.

```mermaid
flowchart LR
    A["Ứng dụng / exporter<br/>/metrics"] -->|scrape| B["Prometheus TSDB"]
    B --> C["PromQL expression"]
    C --> D["Alerting rule evaluator<br/>inactive/pending/firing"]
    D -->|gửi alert firing<br/>và thay đổi resolved| E["Alertmanager"]
    E --> F["Group và deduplicate"]
    F --> G["Route, silence, inhibition"]
    G --> H["Receiver<br/>webhook/email/on-call"]
    H --> I["Người trực điều tra"]
    I -.->|sửa nguyên nhân| A
```

**Một dòng PromQL trả về giá trị lớn không đồng nghĩa đã có thông báo.** Để thành notification, cần có rule, lịch đánh giá, trạng thái firing, kết nối Prometheus → Alertmanager, routing và receiver hoạt động.

### Mục tiêu học tập

Sau bài thuộc chương **Quy tắc cảnh báo**, bạn có thể:

- Phân biệt **truy vấn PromQL**, **alerting rule**, **recording rule** và **Alertmanager**.
- Giải thích lịch đánh giá, `for`, `keep_firing_for` và vòng đời `inactive/pending/firing/resolved`.
- Viết cấu hình rules và kết nối Prometheus–Alertmanager với YAML dễ kiểm chứng.
- Hiểu nhãn phân biệt từng alert instance với annotation cung cấp ngữ cảnh, cũng như `group_by`/`route`/`receiver` và chế độ deduplication.
- Chẩn đoán vì sao điều kiện PromQL đúng nhưng **alert không firing**, hoặc alert đã firing mà **không có thông báo**.
- Thiết kế cảnh báo giảm nhiễu, an toàn, có runbook, có kiểm thử và có ngữ nghĩa rõ trong môi trường đa replica.

## 2. Phân biệt bốn khái niệm dễ bị nhầm

| Thành phần | Nằm ở đâu? | Nó làm gì? | Nó **không** làm gì? |
| --- | --- | --- | --- |
| **PromQL expression** | Prometheus query engine | Chọn series, tính rate/sum/ratio, lọc điều kiện | Không tự tạo lịch kiểm tra hay gửi thông báo |
| **Recording rule** | Prometheus rule engine | Đánh giá PromQL định kỳ và lưu kết quả thành series mới | Không tự tạo alert firing |
| **Alerting rule** | Prometheus rule engine | Đánh giá PromQL định kỳ, tạo/duy trì trạng thái alert theo bộ nhãn | Không quyết định lịch trực/Slack/email hay khử trùng lặp các Prometheus replicas |
| **Alertmanager** | Dịch vụ cảnh báo độc lập | Nhận alerts, group, route, silence, inhibit, deduplicate, gửi tới receivers | Không tự thực thi truy vấn PromQL vào TSDB |

Một recording rule có thể được alerting rule dùng lại:

```yaml
groups:
  - name: checkout-rules
    rules:
      - record: checkout:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{job="checkout"}[5m])
          )

      - alert: CheckoutTrafficUnexpectedlyHigh
        expr: checkout:http_requests:rate5m > 1000
        for: 5m
        labels:
          severity: warning
```

Rule đầu **ghi một metric mới** vào Prometheus; rule thứ hai **sinh alert** nếu tốc độ request vượt ngưỡng. Con số 1000 requests/second chỉ là giả định cho ví dụ, không phải ngưỡng chung. Nếu metric thiếu hoặc nhãn `service` không có, cần chỉnh cấu hình theo dữ liệu thực.

### 2.1. Cấu hình nằm ở hai tiến trình khác nhau

Thường có ba nhóm file:

- **`prometheus.yml`**: scrape jobs, `rule_files` và nơi gửi alert qua `alerting.alertmanagers`.
- **`*.rules.yml`**: định nghĩa các rule groups, `expr`, `for`, `labels`, `annotations`.
- **`alertmanager.yml`**: route tree, receivers, grouping, inhibition, các khoảng mute/time intervals và những cấu hình gửi notification.

Không đặt `route`/`receivers` của Alertmanager trong `prometheus.yml` rồi mong Prometheus gửi email. Không đặt PromQL trong `alertmanager.yml` rồi mong Alertmanager query TSDB.

## 3. PromQL biểu diễn “cần điều tra” như thế nào?

Giả sử Prometheus đang scrape từng exporter của dịch vụ checkout. Metric tự sinh:

```promql
up{job="checkout"}
```

Có thể trả:

```text
up{job="checkout",instance="checkout-a:8080"} 1
up{job="checkout",instance="checkout-b:8080"} 0
up{job="checkout",instance="checkout-c:8080"} 1
```

`up=1` nghĩa là **lần scrape gần nhất thành công**, `up=0` nghĩa là scrape thất bại. Một instance thật bị lỗi nghiệp vụ vẫn có thể `up=1`; metric này phản ánh **tình trạng endpoint scrape**, không trực tiếp là sức khỏe end-to-end.

Điều kiện:

```promql
up{job="checkout"} == 0
```

chỉ giữ các phần tử có `up=0`. Trong ví dụ, kết quả có **một phần tử**:

```text
{job="checkout",instance="checkout-b:8080"} 0
```

Phần tử còn trong vector **được coi là alert đang active về mặt điều kiện**, dù giá trị sample là **0**. Đây là chỗ người học thường nhầm:

- **Phép so sánh không có `bool`** hoạt động như bộ lọc: series nào thỏa điều kiện sẽ xuất hiện; giá trị của nó vẫn là giá trị mẫu.
- Một phần tử có giá trị 0 **vẫn làm alerting rule active**, vì Prometheus xét sự **hiện diện** của phần tử trong kết quả.
- Một vector rỗng nghĩa là không có alert instance active từ query ở lần đánh giá đó.

**Không viết như sau chỉ để “làm biểu thức trả true”:**

```promql
up{job="checkout"} == bool 0
```

Toán tử `bool` tạo **0 hoặc 1 cho các series đầu vào có dữ liệu**. Khi dùng làm alerting rule, các phần tử mang **giá trị 0 vẫn tồn tại**, nên các target đang `up=1` có thể cũng trở thành alert instances. Đối với điều kiện alert thông thường, sử dụng **`== 0` không có `bool`**, hoặc lọc rõ các phần tử cần cảnh báo.

### 3.1. Vấn đề “không có phần tử” khi target biến mất

Khi target được discovery loại khỏi danh sách scrape, series `up` có thể **mất khỏi vector hiện tại**, không tự chuyển thành `up=0` mãi mãi. Vì vậy `up == 0` phù hợp khi một target **vẫn được Prometheus quản lý nhưng scrape thất bại**; nó không tự bảo đảm phát hiện mọi host/Pod mà hệ thống **đáng lẽ phải quản lý nhưng không còn trong discovery**.

Muốn phát hiện toàn bộ job không có mẫu trong 10 phút, có thể thử:

```promql
absent_over_time(up{job="checkout"}[10m])
```

Biểu thức báo khi **không có bất kỳ mẫu** `up` phù hợp trong range. Nó **không** phát hiện một replica mất khỏi discovery nếu các replica khác vẫn còn. Muốn cảnh báo thiếu replica cụ thể, cần **tập target mong đợi** hoặc chỉ số desired/available replicas từ Kubernetes/inventory; không thể suy đầy đủ từ danh sách target hiện đang có.

### 3.2. Truy vấn nghiệp vụ khác điều kiện scrape

Ví dụ một metric counter HTTP được ứng dụng công bố theo `code`:

```promql
sum by (service) (
  rate(http_requests_total{job="checkout",code=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m])
)
> 0.05
```

Biểu thức lọc những service có **tỷ lệ 5xx > 5%** trong 5 phút, khi cả tử và mẫu tồn tại, vector matching hợp lệ và mẫu số có nghĩa. Nếu không có series 5xx vì exporter không công bố cho code chưa gặp, kết quả có thể **rỗng** thay vì trả 0; nếu traffic rất thấp, tỷ lệ dễ dao động mạnh. Khi thiết kế rule thật phải cân nhắc quy định zero traffic, no-data và **tối thiểu lưu lượng**.

**Đừng đồng nhất:** PromQL quyết định **điều kiện đo được từ metrics**, còn việc tình huống ấy có đáng gửi notification đến đội nào phụ thuộc **quy tắc và routing**.

## 4. Alerting rule: biến biểu thức thành một tín hiệu có trạng thái

Một alerting rule trong Prometheus là YAML có trường `alert`, `expr`, tùy chọn `for`, `keep_firing_for`, `labels` và `annotations`.

```yaml
groups:
  - name: checkout-availability
    interval: 30s
    rules:
      - alert: CheckoutInstanceScrapeDown
        expr: up{job="checkout"} == 0
        for: 2m
        keep_firing_for: 5m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Không scrape được {{ $labels.instance }}"
          description: "Prometheus không scrape được target {{ $labels.job }}/{{ $labels.instance }}."
          runbook_url: "https://runbooks.example.internal/checkout/scrape-down"
```

Trong đó:

| Trường | Vai trò |
| --- | --- |
| `groups[].name` | Tên nhóm để quản lý nhiều rules, hiển thị trong trạng thái rule engine |
| `groups[].interval` | Chu kỳ đánh giá các rules của **group**; nếu bỏ qua, dùng `global.evaluation_interval` |
| `alert` | Tên alert, Prometheus tự gắn vào label `alertname` |
| `expr` | PromQL được đánh giá định kỳ; **mỗi phần tử còn lại của instant vector** tạo một alert instance |
| `for: 2m` | Điều kiện phải tồn tại liên tục đủ khoảng thời gian trước khi chuyển sang firing |
| `keep_firing_for: 5m` | Sau khi alert đã firing, giữ trạng thái firing trong một khoảng dù điều kiện tạm thời không còn, nhằm giảm flap |
| `labels` | Thêm/ghi đè các nhãn định danh và phân luồng, ví dụ `severity`, `team` |
| `annotations` | Thêm ngữ cảnh cho người trực: nội dung, runbook, dashboard, giải thích |

**Lưu ý:** URL `runbooks.example.internal` chỉ minh họa; phải thay bằng runbook thật có quyền truy cập phù hợp. Không đưa token hoặc thông tin bí mật vào nhãn/annotation.

### 4.1. `expr` không cần trả giá trị “true”

Giả sử hai instance cùng bị scrape lỗi:

```promql
up{job="checkout"} == 0
```

trả hai phần tử với nhãn `instance="a"` và `instance="b"`. Prometheus tạo **hai alert instances độc lập** cho cùng tên `CheckoutInstanceScrapeDown`, mỗi instance có label set riêng. Alertmanager có thể nhóm hai alerts trong **một notification**, nhưng điều đó **không biến chúng thành cùng một alert identity**.

Nếu query tổng hợp làm mất nhãn `instance`:

```promql
count by (job) (up{job="checkout"} == 0) > 0
```

thì rule chỉ tạo một alert instance theo `job` khi có ít nhất một target DOWN; người trực không còn biết trực tiếp target nào lỗi chỉ từ label set của alert. Việc nhóm ở PromQL và nhóm ở Alertmanager phục vụ **hai mục đích khác nhau**.

### 4.2. Labels là danh tính, annotations là mô tả

Trong một hệ thống đơn giản:

```text
alertname="CheckoutInstanceScrapeDown"
job="checkout"
instance="checkout-b:8080"
severity="warning"
team="platform"
```

là một bộ nhãn nhận dạng alert instance. Những labels này được Alertmanager dùng cho grouping, routing, deduplication và silencing. Nếu bạn thay đổi `severity`, `team` hoặc `instance`, về mặt nhãn có thể tạo **identity khác**, dẫn đến notification mới.

Annotations như `summary`, `description`, `runbook_url` không phải khóa nhận dạng alert; chúng cung cấp ngữ cảnh cho receiver. Một URL dashboard thay đổi thường không nên trở thành label có cardinality cao. Tránh đưa timestamp động, request ID hoặc phần mô tả thay đổi liên tục vào `labels`.

## 5. Vòng đời của một alert instance

Prometheus đánh giá từng rule theo lịch. Với một alert instance được xác định từ bộ nhãn nhất quán, các trạng thái chính là:

- **Inactive:** biểu thức không trả phần tử tương ứng, hoặc điều kiện chưa từng bắt đầu.
- **Pending:** biểu thức trả phần tử thỏa điều kiện, nhưng thời gian `for` chưa đủ.
- **Firing:** điều kiện đã kéo dài đủ `for`; Prometheus gửi alert active đến các Alertmanager được cấu hình.
- **Resolved:** điều kiện không còn thỏa và, nếu cấu hình `keep_firing_for`, khoảng giữ firing đã kết thúc; đây thường là **sự kiện chuyển trạng thái**, không phải trạng thái Prometheus duy trì như một phần tử đang active mãi mãi.

```mermaid
stateDiagram-v2
    [*] --> Inactive
    Inactive --> Pending: expression có series / for > 0
    Inactive --> Firing: expression có series / for = 0
    Pending --> Firing: condition liên tục đủ for
    Pending --> Inactive: condition biến mất trước for
    Firing --> Firing: vẫn thỏa / hoặc còn keep_firing_for
    Firing --> Inactive: điều kiện đã hết và không còn giữ firing
```

**Không nhầm:** Alertmanager **không quyết định lúc nào điều kiện chuyển từ pending sang firing**. Trạng thái này được quản lý bởi Prometheus rule evaluator. Alertmanager nhận các alerts active mà Prometheus gửi và quản lý việc thông báo.

### 5.1. Timeline với `for: 2m`

Giả sử group interval là 30 giây, rule:

```yaml
- alert: CheckoutInstanceScrapeDown
  expr: up{job="checkout"} == 0
  for: 2m
```

Giả định series của instance A được scrape thành công trước đó và biểu thức bắt đầu trả phần tử DOWN ở lần đánh giá **12:00:30**; sau đó liên tục DOWN:

| Thời điểm đánh giá | Kết quả `expr` cho A | Trạng thái trong Prometheus | Ý nghĩa |
| --- | --- | --- | --- |
| 12:00:00 | Không có phần tử | Inactive | Chưa bắt đầu cảnh báo |
| 12:00:30 | Có phần tử | **Pending** | Bắt đầu đếm `for` |
| 12:01:00 | Có phần tử | Pending | Mới 30 giây |
| 12:01:30 | Có phần tử | Pending | Mới 1 phút |
| 12:02:00 | Có phần tử | Pending | Mới 1 phút 30 giây |
| 12:02:30 | Có phần tử | **Firing** | Đạt 2 phút tính từ 12:00:30 |
| 12:03:00 | Có phần tử | Firing | Vẫn active |

Khoảng `for` không bảo đảm firing chính xác tại giây lỗi thật. Nó tính theo **thời điểm rule được đánh giá**; Prometheus chỉ thấy điều kiện qua những mẫu scrape thực có sẵn. Thời gian từ lúc hệ thống lỗi đến lúc người trực nhận notification còn gồm scrape interval, evaluation schedule, việc gửi alert, grouping wait và độ trễ receiver.

### 5.2. Điều kiện biến mất trước khi hết `for`

Nếu A DOWN từ 12:00:30 nhưng UP lại trước 12:02:30, và lần đánh giá sau thấy query không còn phần tử A, trạng thái pending **trở về inactive**. Một đợt DOWN mới sau đó thường phải bắt đầu đếm `for` lại từ đầu.

Đây là cách `for` tránh alert vì một lần scrape chập chờn ngắn. Nhưng đặt `for` quá dài cũng khiến một outage nghiêm trọng bị thông báo muộn. Chọn `for` theo mục tiêu giám sát, không theo một “chuẩn chung” cứng.

### 5.3. `keep_firing_for` xử lý flapping sau khi đã firing

Với rule:

```yaml
- alert: CheckoutInstanceScrapeDown
  expr: up{job="checkout"} == 0
  for: 2m
  keep_firing_for: 5m
```

giả sử alert đã firing và đến 12:05:00 condition không còn trả phần tử. Prometheus **có thể tiếp tục giữ alert ở trạng thái firing trong 5 phút**, miễn là điều kiện không tái xuất hiện làm thay đổi tiến trình giữ trạng thái. Nếu điều kiện vẫn không trở lại, alert mới được giải quyết sau khoảng này.

Mục tiêu là tránh tình trạng trạng thái UP/DOWN chập chờn khiến thông báo firing/resolved bật tắt liên tục. Tuy nhiên, **không nên dùng `keep_firing_for` để che vấn đề scrape mất dữ liệu kéo dài**: người trực cần biết nguồn dữ liệu thiếu và kết thúc alert không nhất thiết chứng minh dịch vụ đã khỏe.

### 5.4. `for` khác `group_wait` và `repeat_interval`

| Tham số | Thuộc hệ thống nào? | Bắt đầu từ đâu? | Chức năng |
| --- | --- | --- | --- |
| `evaluation_interval` / group `interval` | **Prometheus** | Lịch đánh giá rule | Quy định tần suất chạy PromQL |
| `for` | **Prometheus alerting rule** | Khi alert instance bắt đầu thỏa điều kiện | Đòi điều kiện duy trì trước firing |
| `keep_firing_for` | **Prometheus alerting rule** | Sau khi điều kiện thôi thỏa nhưng alert đã firing | Hoãn việc kết thúc firing, tránh flap |
| `group_wait` | **Alertmanager** | Khi nhóm alert mới bắt đầu có nội dung cần gửi | Chờ gom thêm alerts trước notification đầu |
| `group_interval` | **Alertmanager** | Sau một notification của group | Khoảng cách tối thiểu để gửi thay đổi của group |
| `repeat_interval` | **Alertmanager** | Sau các thông báo đã gửi cho group/receiver | Gửi nhắc lại khi alert vẫn còn firing theo chu kỳ phù hợp |

Các mốc này có thể bị ảnh hưởng bởi outage, restart, peer HA và receiver retries, nên **không dùng phép cộng các thời lượng để cam kết một SLA gửi tin nhắn chính xác đến từng giây**.

## 6. Prometheus biết gửi alerts tới Alertmanager bằng cách nào?

Trong `prometheus.yml`, Prometheus cần được cấu hình **hai việc riêng**:

1. **Nạp rule files** qua `rule_files` để rule engine tạo alert instances.
2. **Khai báo Alertmanager targets** trong `alerting.alertmanagers` để gửi active/resolved alerts qua API.

Ví dụ cấu hình rút gọn:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

rule_files:
  - /etc/prometheus/rules/checkout-alerts.yml

alerting:
  alertmanagers:
    - scheme: http
      static_configs:
        - targets:
            - alertmanager-a.monitoring.svc:9093
            - alertmanager-b.monitoring.svc:9093

scrape_configs:
  - job_name: checkout
    metrics_path: /metrics
    static_configs:
      - targets:
          - checkout-a.internal:8080
          - checkout-b.internal:8080
```

Địa chỉ ở trên chỉ minh họa môi trường lab/Kubernetes; phải sửa theo DNS, cổng, TLS và network policy thực tế. Trong production, có thể dùng **service discovery** cho Prometheus, Alertmanager và scrape targets thay vì địa chỉ tĩnh. Nếu Alertmanager nằm sau HTTPS, cấu hình `scheme: https` và xác thực/TLS đúng triển khai.

### 6.1. Dòng dữ liệu qua hai loại kết nối

```mermaid
flowchart TD
    E["Checkout exporter /metrics<br/>port 8080"] -->|Prometheus scrape theo interval| P["Prometheus"]
    RF["/etc/prometheus/rules/checkout-alerts.yml"] -->|rule_files| P
    P -->|HTTP POST alerts API| AM["Alertmanager :9093"]
    AM -->|route| REC["Webhook / email / on-call"]
    P -.->|query PromQL cho dashboard| G["Grafana"]
```

**Prometheus → Alertmanager là luồng gửi cảnh báo**, không phải đường scrape metric thông thường. Prometheus có thể scrape metrics của chính Alertmanager để giám sát sức khỏe Alertmanager, nhưng việc scrape đó **không thay thế cấu hình gửi alerts**.

### 6.2. Một Prometheus có thể gửi tới nhiều Alertmanager

Prometheus thường được cấu hình gửi alerts tới **tất cả Alertmanager instances** của một cụm Alertmanager HA; chính cluster Alertmanager trao đổi trạng thái để hạn chế gửi notification trùng. Không lấy một load balancer HTTP bất kỳ rồi tin rằng dedup sẽ tự đúng khi các Alertmanager phía sau là **những cụm độc lập không chia sẻ trạng thái**.

Nếu có nhiều Prometheus replicas đánh giá cùng rules (HA), cần thiết kế **nhãn alert giống nhau cho cùng sự kiện** và route Alertmanager phù hợp. Một label như `prometheus_replica="a"` so với `prometheus_replica="b"` có thể khiến hai alert identities khác nhau và **không deduplicate như mong đợi**, trừ khi pipeline loại/đồng nhất nhãn replica dành riêng cho HA theo thiết kế cụ thể.

### 6.3. Alertmanager không đọc trực tiếp `rule_files`

Một thay đổi vào `checkout-alerts.yml` cần Prometheus reload/khởi động để nạp rules; Alertmanager **không tự nhìn file rule này**. Tương tự, chỉnh `alertmanager.yml` là thay cấu hình routing/receivers của Alertmanager; **không làm thay đổi biểu thức PromQL** đang nằm trong Prometheus.

Đây là hai đường triển khai và kiểm tra cấu hình riêng, dù thường được orchestration quản lý chung.

## 7. Alertmanager nhận được gì?

Khi rule tạo một alert instance firing, Prometheus gửi đối tượng alert có thông tin như:

```text
labels:
  alertname: CheckoutInstanceScrapeDown
  job: checkout
  instance: checkout-b:8080
  severity: warning
  team: platform

annotations:
  summary: Không scrape được checkout-b:8080
  description: Prometheus không scrape được endpoint metrics.
  runbook_url: https://runbooks.example.internal/checkout/scrape-down

startsAt: thời điểm alert bắt đầu tồn tại trong ngữ cảnh firing
endsAt: thời điểm hết hạn/resolve dự kiến theo trạng thái gửi
```

Phần trên là **mô tả dạng dễ đọc**, không phải JSON chính xác của Alertmanager API. Định dạng API thực tế có các trường timestamp, generatorURL, labels và annotations. Alertmanager nhận thông tin **đã được rule evaluator quyết định**, không tự hỏi TSDB vì sao `up=0`.

### 7.1. Alert name không phải notification identity duy nhất

Hai alerts có cùng `alertname` nhưng `instance` khác nhau là **hai alert instances**. Một notification có thể chứa cả hai nếu routing/`group_by` cho phép. Ngược lại, nếu labels giống nhau mà annotations thay đổi, Alertmanager thường xem là **cùng alert identity** với nội dung cập nhật, không phải một alert mới chỉ vì câu mô tả đổi.

Các nhãn routing như `team`, `severity` nên có **tập giá trị nhỏ, ổn định**. Nếu đưa timestamp hiện tại vào label, mỗi evaluation có thể tạo fingerprint mới, gây bùng nổ alerts và làm `for` khó tích lũy liên tục theo identity.

## 8. Cấu hình Alertmanager: route, group và receiver

Ví dụ một `alertmanager.yml` đơn giản, giả định nội bộ có hai dịch vụ webhook nhận alert:

```yaml
global:
  resolve_timeout: 5m

route:
  receiver: platform-oncall
  group_by: ['alertname', 'job', 'team']
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - receiver: critical-oncall
      matchers:
        - 'severity="critical"'

receivers:
  - name: platform-oncall
    webhook_configs:
      - url: http://notify-gateway.monitoring.svc:8080/alertmanager/platform
        send_resolved: true

  - name: critical-oncall
    webhook_configs:
      - url: http://notify-gateway.monitoring.svc:8080/alertmanager/critical
        send_resolved: true
```

Đây là **ví dụ để học routing**, không phải cấu hình production có sẵn. Hai URL nội bộ chỉ là giả định; muốn triển khai phải có webhook server nhận payload tương thích, security policy và TLS/auth phù hợp. Đừng tự gửi alerts của production tới dịch vụ chưa kiểm soát.

### 8.1. Đọc route tree

Với một alert có:

```text
alertname="CheckoutInstanceScrapeDown"
severity="warning"
team="platform"
job="checkout"
instance="checkout-b:8080"
```

route con `severity="critical"` **không khớp**, nên alert đi tới receiver mặc định `platform-oncall`.

Với cùng alert nhưng `severity="critical"`, route con **khớp** và Alertmanager gửi tới `critical-oncall`. Trong ví dụ này chỉ có một route con, nên hành vi rõ ràng; trong một route tree lớn, thứ tự routes và cờ `continue` có thể khiến alert đi một hoặc nhiều nhánh theo cấu hình.

### 8.2. `group_by` không làm mất alert instances

Giả sử ba instance cùng có `alertname="CheckoutInstanceScrapeDown"`, `job="checkout"` và `team="platform"`. Vì group key gồm `alertname/job/team` nhưng **không gồm `instance`**, cả ba alert instances có thể được **gộp vào một notification group**.

Các instance vẫn được giữ trong danh sách alerts bên trong group. Việc grouping **khác với aggregation của PromQL**: Alertmanager không tính `sum(up)`, không bỏ nhãn gốc khỏi alert instance, và không biến ba target DOWN thành một điều kiện duy nhất trong Prometheus.

Nếu thêm `instance` vào `group_by`, mỗi instance thường thành nhóm riêng, tăng số notification. Nếu nhóm quá rộng, người trực có thể nhận một thông báo có quá nhiều cảnh báo không liên quan. Hãy chọn group key theo **phạm vi xử lý sự cố** và trách nhiệm trực.

### 8.3. Các tham số chờ và gửi lại

- **`group_wait: 30s`:** chờ trước notification đầu để gom các alerts gần nhau; có thể giúp nhận một nhóm thay vì nhiều tin.
- **`group_interval: 5m`:** khoảng cách giữa các lần cập nhật group sau notification, khi có các thay đổi cần thông báo.
- **`repeat_interval: 4h`:** khoảng thời gian nhắc lại tình trạng firing chưa giải quyết; cần đặt phù hợp với `group_interval` và retention dữ liệu notification.

Trong Alertmanager, `repeat_interval` được kiểm tra trong logic group interval; vì vậy thường nên là bội số hợp lý của `group_interval`. Không coi các giá trị là bộ đếm chính xác ngoài hệ thống: receiver có thể lỗi, mạng có thể chậm hoặc có dedup theo HA.

### 8.4. Receiver là kênh đưa thông báo ra ngoài

Một `receiver` định nghĩa nơi và cách gửi: webhook, email, các tích hợp chat/on-call được Alertmanager hỗ trợ ở phiên bản triển khai. Receiver **không nhất thiết là một người**; có thể là một gateway chuyển sang hệ thống khác, có retry/rate limit riêng.

Alertmanager có thể nhận alert và cho thấy trạng thái firing trong UI nhưng **không gửi được notification** nếu receiver URL sai, bị chặn firewall, thiếu credentials, route không đúng hoặc notification bị silence/inhibition. Khi điều tra phải kiểm tra cả **routing và delivery metrics/logs**, không chỉ trạng thái alert trong Prometheus.

## 9. Deduplication, inhibition và silence không phải một chức năng

Ba cơ chế giảm nhiễu thường bị gọi chung là “Alertmanager lọc alert”. Thực ra:

| Cơ chế | Dùng khi nào? | Điều gì vẫn tồn tại? | Điều gì bị tác động? |
| --- | --- | --- | --- |
| **Deduplication** | Prometheus gửi lại cùng alert hoặc nhiều Prometheus HA gửi alert có identity thống nhất | Alert đang firing trong Prometheus và Alertmanager | Không gửi một notification mới cho mỗi bản sao dữ liệu giống nhau |
| **Grouping** | Nhiều alert instances thuộc cùng bối cảnh sự cố | Mỗi alert instance giữ labels riêng | Gộp một hay nhiều alerts trong một notification |
| **Inhibition** | Một alert nguồn có độ ưu tiên cao hơn đang firing; tạm chặn notification của alert mục tiêu liên quan | Alert mục tiêu vẫn tồn tại | Suppress notification của alert mục tiêu |
| **Silence** | Bảo trì có kiểm soát theo khoảng thời gian và bộ matchers | Alert vẫn có thể active/firing | Suppress notification phù hợp trong thời gian silence |

**Không cơ chế nào sửa dữ liệu TSDB hoặc làm PromQL ngừng trả phần tử.** Một alert vẫn có thể hiện trong Prometheus ở trạng thái firing trong khi Alertmanager cố ý không gửi notification vì silence/inhibition.

### 9.1. Khử trùng lặp trong hệ thống HA

Giả sử `prometheus-a` và `prometheus-b` đánh giá cùng rule với cùng nguồn dữ liệu/labels:

```text
alertname="CheckoutInstanceScrapeDown"
job="checkout"
instance="checkout-b:8080"
severity="critical"
team="platform"
```

Nếu cùng identity được gửi tới Alertmanager HA cluster, Alertmanager có thể khử các bản sao notification. Nếu một replica tự thêm nhãn `replica="a"` và replica kia `replica="b"` vào các alert labels, hai bộ nhãn **khác nhau**, nên chúng không còn là cùng một alert instance dưới góc nhìn dedup.

Vì vậy khi triển khai Prometheus HA, cần kiểm tra **external labels** và thiết kế alert relabeling theo chính mô hình HA. Không xóa bừa nhãn `cluster`/`namespace` chỉ để dedup, vì có thể ghép nhầm **hai sự cố thật sự khác nhau**.

### 9.2. Inhibition: critical chặn warning liên quan

Giả sử host mất kết nối hoàn toàn đã tạo một alert `severity="critical"`, đồng thời nhiều exporter trên host phát `warning` vì scrape lỗi. Để hạn chế storm, có thể cấu hình **inhibition** trong `alertmanager.yml`:

```yaml
inhibit_rules:
  - source_matchers:
      - 'severity="critical"'
    target_matchers:
      - 'severity="warning"'
    equal:
      - job
      - instance
```

Ví dụ minh họa: nếu có một critical alert và một warning alert trùng `job` và `instance`, warning có thể bị inhibit trong lúc critical active. **Đây không phải một quy tắc luôn an toàn cho mọi đội**: nếu hai cảnh báo cùng job/instance nhưng nguyên nhân khác nhau, việc chặn warning có thể che thông tin quan trọng.

Đặc biệt, Alertmanager xem **nhãn vắng mặt và nhãn có giá trị rỗng** là tương đương trong phép so khớp các nhãn `equal`. Nếu cả hai alert đều thiếu `instance`, chúng có thể bị coi là cùng instance cho điều kiện inhibition. Chọn bộ nhãn `equal` đủ cụ thể và bảo đảm nguồn alert luôn có các nhãn định danh mong muốn; thử nghiệm với dữ liệu thực trước khi bật inhibition rộng.

### 9.3. Silence: tắt notification có hạn định khi bảo trì

Khi bảo trì một instance, người vận hành có thể tạo silence trong Alertmanager UI hoặc API, với:

```text
Matchers:
  alertname = CheckoutInstanceScrapeDown
  instance  = checkout-b:8080

Starts: thời điểm bắt đầu bảo trì
Ends:   thời điểm kết thúc được cho phép
Comment: thay thế NIC cho checkout-b
Created by: tài khoản người vận hành có quyền
```

Trong khoảng đó, Alertmanager **không gửi notification** cho alert khớp silence. Nhưng Prometheus vẫn đánh giá biểu thức, rule vẫn có thể firing và alert vẫn xem được trong công cụ giám sát. Sau khi silence hết hạn, một alert vẫn firing có thể tiếp tục được thông báo theo routing và chu kỳ.

Silence nên có **phạm vi hẹp, lý do và thời hạn rõ**, tránh silence theo `severity="critical"` trên toàn môi trường trong nhiều ngày. Không dùng silence để “sửa” một alert sai ngữ nghĩa; hãy sửa rule và kiểm thử sau bảo trì.

### 9.4. Mute time intervals khác silence thủ công

Alertmanager có thể được cấu hình **mute time intervals** cho những thời điểm định kỳ hoặc lịch đã được hoạch định. Đây là chính sách routing/notification, khác việc một người tạo silence thủ công qua UI/API. Cả hai đều không thay đổi kết quả PromQL trong Prometheus.

Nếu use case là giảm thông báo ngoài giờ làm việc nhưng vẫn nhận critical alerts, có thể thiết kế route có các khoảng mute phù hợp; đồng thời bảo đảm luôn có đường thông báo khẩn cấp cho sự cố thực sự cần đánh thức người trực.

## 10. Alertmanager không thay thế nguyên tắc thiết kế alert đúng

Một alert quá nhạy, sai nhãn hoặc thiếu dữ liệu **không thể sửa triệt để** chỉ bằng `group_wait`, `repeat_interval` hay silence.

### 10.1. Tránh cảnh báo theo metric không đại diện sức khỏe

Ví dụ:

```promql
node_cpu_seconds_total{mode="idle"} < 1000
```

Đây là raw counter idle time, không phải CPU%. Alert trên có thể firing ngay sau host khởi động dù không tải. Muốn alert CPU non-idle sustained, dùng:

```promql
100 * (
  1 -
  avg by (job, instance) (
    rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
  )
) > 90
```

rồi cân nhắc `for`, target coverage, iowait/steal, workload và SLO. Ngưỡng 90% chỉ là ví dụ; không nên bê nguyên cho mọi host.

### 10.2. Chọn cửa sổ và điều kiện duy trì có mục đích

Một biểu thức:

```promql
rate(http_requests_total{job="checkout"}[1m]) > 1000
```

có thể phản ứng nhanh nhưng nhiễu nếu scrape interval 30 giây và có miss scrape. Một cửa sổ `[5m]` kết hợp `for: 5m` có thể ổn định hơn nhưng trễ hơn. Phải cân đối giữa **độ nhạy**, **độ tin cậy** và **thời gian phát hiện**; không dùng `for: 30m` cho sự cố checkout thất bại hoàn toàn nếu SLO chỉ cho phép gián đoạn vài phút.

### 10.3. Ưu tiên điều kiện gắn với tác động

Alert hữu ích thường chỉ ra điều người trực cần làm: request lỗi cao, đuôi latency xấu, tỷ lệ missing scrape cao, TSDB dung lượng sắp hết hoặc alert delivery thất bại. Một alert chỉ nói “CPU 80%” mà không rõ workload, owner, SLO và bước xử lý có thể tạo nhiều noise.

Trong metadata của module có nhiều chủ đề từ scrape, discovery/relabeling đến TSDB, PromQL, Grafana, alerting rules và performance/cardinality. **Quan hệ ba tầng trong bài này áp dụng cho mọi metric**: biểu thức phải có nghĩa, rule biến nó thành tín hiệu có trạng thái, và Alertmanager giúp đưa tín hiệu đúng người qua chính sách notification.

## 11. Kỹ thuật thiết kế labels và annotations cho alerts

### 11.1. Những labels thường hữu ích

| Label | Mục đích | Lưu ý |
| --- | --- | --- |
| `alertname` | Định danh loại alert | Prometheus sinh từ trường `alert` |
| `severity` | Mức ưu tiên: warning/critical/... | Giá trị hữu hạn, không đổi tùy tiện |
| `team` | Đội sở hữu và routing | Phải thống nhất với Alertmanager route |
| `service` | Dịch vụ chịu ảnh hưởng | Dùng tên ổn định thay vì deployment hash |
| `cluster` | Phân biệt môi trường/cụm | Giữ nếu nhiều cluster có host name trùng |
| `namespace` | Phân biệt Kubernetes namespace | Có ích khi Pod name hoặc service name lặp |
| `job`, `instance` | Truy ngược scrape target | Không nên xóa nếu cảnh báo per-instance |
| `environment` | Dev/staging/prod | Chỉ route theo production nếu chính sách yêu cầu |

Một nhãn biến động liên tục như `request_id`, `trace_id`, `current_value` hoặc `timestamp` là lựa chọn **xấu** làm alert identity. Nếu giá trị nhãn thay đổi ở mỗi lần đánh giá, trạng thái `for` có thể bị phân mảnh, sinh nhiều alert instances và phá deduplication.

### 11.2. Thông tin nên đưa vào annotations

```yaml
annotations:
  summary: "Checkout scrape lỗi trên {{ $labels.instance }}"
  description: >-
    Job {{ $labels.job }} đang không scrape được.
    Kiểm tra endpoint metrics, mạng, timeout và service discovery.
  runbook_url: "https://runbooks.example.internal/prometheus/scrape-down"
  dashboard_url: "https://grafana.example.internal/d/checkout-overview"
```

Các đường dẫn chỉ là ví dụ; thay bằng URL thật. Khi làm templating, Prometheus hỗ trợ những biến như `$labels` và `$value` trong labels/annotations, còn Alertmanager notification templates có **ngữ cảnh khác** (ví dụ `.CommonLabels` và `.Alerts`). Đừng sao chép cùng một template expression giữa hai hệ thống mà chưa xác minh ngữ cảnh hỗ trợ.

### 11.3. Nên đặt thông tin người nhận ở đâu?

`team="platform"` trong alert label có thể là thông tin để route. Nhưng email/URL webhook/bearer token của receiver phải nằm trong **cấu hình Alertmanager hoặc secret store** chứ không được đưa vào từng metric label. Quyền trực có thể thay đổi theo lịch, do đó nên đặt logic lịch trực ở hệ thống on-call/receiver thích hợp, không thay đổi PromQL liên tục để gán người nhận.

## 12. Khả năng quan sát chính luồng alerting

Hệ thống cảnh báo cũng có thể hỏng: Prometheus đánh giá rule lỗi, không gửi được đến Alertmanager, Alertmanager không route đúng hoặc receiver lỗi. Vì vậy cần giám sát **cả pipeline**, không chỉ ứng dụng nghiệp vụ.

### 12.1. Kiểm tra rule state trong Prometheus

Trong Prometheus UI, các trang **Status → Rules** và **Alerts** (vị trí/đường dẫn UI có thể khác giữa phiên bản) cho biết nhóm/rule, kết quả đánh giá và những alert đang pending/firing.

Prometheus còn tự công bố series:

```promql
ALERTS{alertname="CheckoutInstanceScrapeDown"}
```

Khi có alert instances pending/firing, metric `ALERTS` có thể có label `alertstate="pending"` hoặc `alertstate="firing"` với giá trị 1. Series này là **thông tin trạng thái của rule engine**, không phải metric do Alertmanager tạo. Khi alert kết thúc, series có thể trở nên stale hoặc không còn kết quả tức thời.

Để xem firing:

```promql
ALERTS{
  alertname="CheckoutInstanceScrapeDown",
  alertstate="firing"
}
```

Prometheus còn có API trạng thái rules/alerts trong họ `/api/v1/rules` và `/api/v1/alerts` để đối chiếu chính xác ở thời điểm kiểm tra; nên ưu tiên API/UI khi cần biết pending/firing thay vì tự suy từ `up`.

### 12.2. Kiểm tra metrics nội bộ của Prometheus

Các metric nội bộ thường hữu ích (tùy phiên bản và cách bật exporter/endpoint):

```promql
prometheus_rule_evaluation_failures_total
```

```promql
prometheus_notifications_errors_total
```

```promql
prometheus_notifications_queue_length
```

Nếu rule evaluation failures tăng, kiểm tra lỗi PromQL, thiếu series, matching lỗi và dung lượng/tài nguyên query engine. Nếu notification errors hoặc queue length tăng, xem kết nối Prometheus tới Alertmanager và cấu hình TLS/DNS/endpoint. **Không phải bản Prometheus nào cũng có chính xác tập metric này với cùng labels**, nên hãy xác minh qua `/metrics` của chính Prometheus.

### 12.3. Kiểm tra metrics của Alertmanager

Alertmanager có thể công bố:

```promql
alertmanager_notifications_total
```

```promql
alertmanager_notifications_failed_total
```

Tùy phiên bản, chúng có nhãn như integration/receiver để phục vụ điều tra. Một tỷ lệ failure tăng chỉ ra vấn đề giao notification nhưng **không nói receiver chính xác là ai nếu chưa kiểm tra labels/logs**.

Sử dụng **Alertmanager UI** để xem alert nào đang được nhận, grouped, silenced hoặc inhibited. Đối chiếu logs của Alertmanager và receiver gateway nếu notification không đến. Lưu ý Prometheus không mặc định có khả năng đọc logs của receiver: cần hệ thống logs/observability riêng nếu muốn điều tra end-to-end.

### 12.4. Bảng chẩn đoán theo điểm nghẽn

| Quan sát | Nghi vấn trọng tâm | Hướng kiểm tra |
| --- | --- | --- |
| Raw metric có dữ liệu nhưng rule chưa active | `expr` lọc sai, label mismatch hoặc logic sai | Chạy đúng `expr` tại cùng thời điểm evaluation |
| Rule hiển thị Pending lâu | `for` chưa đủ hoặc series liên tục thay identity | Kiểm tra interval, labels, scrape gap |
| Rule Firing trong Prometheus, Alertmanager không thấy | Chưa cấu hình `alerting.alertmanagers`, lỗi mạng/TLS, queue | Status của Alertmanager targets, notification errors |
| Alertmanager thấy alert, receiver không thấy tin | Route sai, silence/inhibition, lỗi webhook/email | Route tree, silence list, delivery logs/metrics |
| Tin nhắn đến trễ | `for`, group wait, interval, retry hoặc hàng đợi | Dựng timeline từng tầng |
| Có nhiều notification giống nhau | Labels khác giữa HA replicas, routes trùng, cụm AM độc lập | Xem label fingerprints, peer HA, continue flag |
| Alert không resolved khi điều kiện đã hết | `keep_firing_for`, scrape gap, mất notification resolved | Kiểm tra alert state ở cả hai hệ thống |
| Cảnh báo mất hẳn khi target biến mất | Selector không còn series thay vì `up=0` | Thiết kế expected target inventory/no-data rule |

## 13. Runbook: PromQL đúng nhưng người trực không nhận được alert

Một quy trình hiệu quả đi theo **chiều dữ liệu chảy**:

```mermaid
flowchart TD
    A["Triệu chứng: không nhận notification"] --> B{"Raw metric có mẫu mới?"}
    B -->|Không| C["Kiểm tra scrape, discovery, relabeling, staleness"]
    B -->|Có| D{"Chạy riêng expr: có phần tử?"}
    D -->|Không| E["Kiểm tra selector, threshold, bool, rate, no-data"]
    D -->|Có| F{"Rule đã nạp và firing?"}
    F -->|Không| G["Kiểm tra rule_files, eval interval, for,<br/>evaluation errors, label identity"]
    F -->|Có| H{"Alertmanager đã nhận?"}
    H -->|Không| I["Kiểm tra alertmanager targets,<br/>TLS/DNS, queue và notify errors"]
    H -->|Có| J{"Alert bị silence/inhibit/route khác?"}
    J -->|Có| K["Kiểm tra route tree, group_by,<br/>silence và inhibition"]
    J -->|Không| L["Kiểm tra receiver, auth, retry,<br/>notification failure metrics/logs"]
```

### 13.1. Bước 1 — Xác minh scrape và metric

```promql
up{job="checkout"}
```

Sau đó kiểm tra metric nghiệp vụ cần dùng trong `expr`. Nếu metric đã bị relabel drop, exporter lỗi, scrape timeout hoặc target không còn discovery giữ, Prometheus không thể sinh alert chỉ dựa trên điều kiện vốn không có đầu vào.

**Không nên dùng `or vector(0)` vô điều kiện** để khiến biểu thức “có số”: nó có thể che tình huống mất hoàn toàn nguồn dữ liệu. Một alert thiếu metric cần định nghĩa rõ **những target nào được kỳ vọng xuất hiện**.

### 13.2. Bước 2 — Chạy riêng `expr` đúng nguyên văn

Với rule:

```promql
up{job="checkout"} == 0
```

hãy chạy cùng expression trong Prometheus UI ở thời điểm gần nhất. Nó có trả phần tử với đúng `job/instance` không? Nếu không, xem selector và dữ liệu thô. Nếu trả phần tử nhưng rule không active, kiểm tra **rule file đã nạp**, evaluation interval, lỗi rule engine và sự khác nhau giữa thời điểm truy vấn thủ công với thời điểm rule được đánh giá.

Với ratio:

```promql
sum by (service) (
  rate(http_requests_total{job="checkout",code=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m])
)
```

hãy kiểm tra **tử và mẫu** riêng. Sai nhãn làm vector matching không có đối tác; mẫu số 0 có thể sinh NaN/Inf; một cửa sổ quá ngắn có thể không đủ mẫu cho `rate()`. Đây là lỗi PromQL/data, không phải Alertmanager.

### 13.3. Bước 3 — Kiểm tra pending/firing và thời gian

Mở **Prometheus Alerts/Rules** hoặc gọi API:

```bash
curl -fsS http://prometheus.monitoring.svc:9090/api/v1/alerts
```

Địa chỉ chỉ để minh họa. Phân biệt:

- Alert **không có trong danh sách**: rule không active hoặc không được nạp.
- Alert **pending**: điều kiện đã hiện diện nhưng `for` chưa đủ.
- Alert **firing**: điều kiện đã đủ để được gửi đi.
- Rule evaluation error: query có thể lỗi hoặc không được chạy thành công; cần xem logs/metrics.

Nếu có `keep_firing_for`, alert có thể vẫn firing sau khi `expr` không còn trả phần tử ở thời điểm hiện tại; đây là **hành vi được cấu hình**.

### 13.4. Bước 4 — Kiểm tra kết nối Prometheus → Alertmanager

Mở trạng thái Alertmanager endpoints/targets trong Prometheus và xem logs. Nếu cấu hình sai hostname, HTTP scheme, TLS trust, auth hoặc network policy, rule firing có thể **không đến Alertmanager**. Kiểm tra các metrics notification queue/errors của Prometheus.

Nếu dùng hai Alertmanager instances nhưng chúng ở **hai cụm không peer**, bản sao notification có thể được gửi hai lần. Kiểm tra thực tế topology cluster thay vì chỉ thấy hai IP trong config.

### 13.5. Bước 5 — Kiểm tra Alertmanager UI và receiver

Nếu Alertmanager nhận alert, xem:

- Alert có label set gì? `team` và `severity` có đúng yêu cầu route không?
- Có silence đang active khớp những labels này không?
- Có inhibition source đang active và khớp nhãn `equal` không?
- Route tree có nhánh con nào khớp trước, hoặc `continue` gửi qua nhiều route không?
- Group đang trong thời gian `group_wait`/`group_interval` nên notification chưa đi chưa?
- Receiver có tồn tại, credential/TLS đúng, webhook/email gateway có phản hồi thành công không?

Khi notification delivery thất bại, Alertmanager có thể retry. Tuy nhiên một tin đến muộn vì receiver retry khác với việc **rule chưa firing**. Sử dụng timestamp ở Prometheus, Alertmanager và receiver để dựng timeline thay vì suy đoán.

### 13.6. Bước 6 — Xác minh resolved end-to-end

Khi nguồn metric hồi phục:

1. Kiểm tra `expr` không còn trả alert instance.
2. Chờ điều kiện `keep_firing_for` kết thúc nếu đang dùng.
3. Xem Prometheus alert state đã inactive hay chưa.
4. Xem Alertmanager đã nhận và xử lý thông tin resolved theo trạng thái gửi chưa.
5. Kiểm tra receiver có `send_resolved: true` nếu muốn có thông báo hồi phục.

Không có tin “resolved” **không nhất thiết nghĩa là vẫn firing**: receiver có thể cấu hình chỉ gửi firing, hoặc Alertmanager đã xử lý nhưng kênh on-call không gửi thông báo hồi phục. Mặt khác, tin resolved cũng **không tự chứng minh** hệ thống khỏe hoàn toàn nếu alert expression chỉ đo scrape.

## 14. Kiểm tra cú pháp và kiểm thử rules trước khi đưa vào vận hành

### 14.1. Công cụ kiểm tra khác nhau cho hai hệ thống

Đối với file Prometheus:

```bash
promtool check config prometheus.yml
promtool check rules checkout-alerts.yml
```

Đối với file Alertmanager:

```bash
amtool check-config alertmanager.yml
```

Các lệnh giúp phát hiện vấn đề cấu trúc/cú pháp/config, nhưng **không chứng minh** rằng một alert thực sự firing trên TSDB hiện tại hoặc một receiver có mạng, secret, quyền gửi và endpoint hợp lệ. Kiểm tra runtime vẫn là phần bắt buộc.

### 14.2. Dùng `promtool test rules` để xác minh `for`

Ví dụ file test **chỉ minh họa**, tương ứng với rule `CheckoutInstanceScrapeDown` ở phần 4:

```yaml
rule_files:
  - checkout-alerts.yml

evaluation_interval: 30s

tests:
  - interval: 30s
    input_series:
      - series: 'up{job="checkout",instance="checkout-b:8080"}'
        values: '1 0 0 0 0 0 0 0 0'

    alert_rule_test:
      - eval_time: 1m
        alertname: CheckoutInstanceScrapeDown
        exp_alerts: []

      - eval_time: 3m
        alertname: CheckoutInstanceScrapeDown
        exp_alerts:
          - exp_labels:
              job: checkout
              instance: checkout-b:8080
              severity: warning
              team: platform
            exp_annotations:
              summary: "Không scrape được checkout-b:8080"
              description: "Prometheus không scrape được target checkout/checkout-b:8080."
              runbook_url: "https://runbooks.example.internal/checkout/scrape-down"
```

Với các mẫu cách nhau 30 giây, instance DOWN từ **0:30**; ở **1:00** điều kiện mới pending, còn ở **3:00** đã đủ 2 phút để firing nếu không có reset trạng thái. Chạy:

```bash
promtool test rules checkout-alerts.test.yml
```

Để thực hiện thật, phải lưu rule và test file **tương ứng cùng nhau trong môi trường thử nghiệm**. Ví dụ trên không tạo ra những file đó trên máy của bạn và chưa được chạy. Trước khi dùng test ở nhiều phiên bản Prometheus, kiểm tra lại semantics `keep_firing_for` và trường timestamps/annotations mà phiên bản đó hỗ trợ.

### 14.3. Kiểm thử route và receiver

Một test rule thành công chỉ chứng minh logic của **Prometheus rule**, không chứng minh Alertmanager route đúng hoặc webhook hoạt động. Kiểm thử thêm:

- Một alert `severity="warning"` có tới `platform-oncall` không?
- Một alert `severity="critical"` có tới `critical-oncall` không?
- Hai alerts cùng group key có gom vào một notification theo chính sách không?
- Một silence có làm notification mục tiêu bị suppress trong đúng thời hạn không?
- Khi alert hồi phục, receiver có nhận resolved nếu được cấu hình không?

Chỉ gửi alert test tới **receiver/gateway thử nghiệm được cho phép**, không tự đẩy sự cố giả đến kênh on-call production.

## 15. Minh họa xuyên suốt: ba instance, một receiver

Giả sử checkout có ba replicas:

```text
Tại 12:00:
up{job="checkout",instance="a"} 1
up{job="checkout",instance="b"} 0
up{job="checkout",instance="c"} 0
```

Rule `up{job="checkout"} == 0` trả **hai phần tử** (b, c). Nếu chúng liên tục DOWN qua `for: 2m`, Prometheus có **hai alert instances** cùng `alertname="CheckoutInstanceScrapeDown"` nhưng khác `instance`.

Alertmanager có route `group_by: ['alertname','job','team']`, nên nếu cả hai cùng `team="platform"`, chúng có thể được gửi trong **một notification** tới `platform-oncall` sau `group_wait`:

```text
Notification:
  Nhóm: CheckoutInstanceScrapeDown / checkout / platform
  Firing alerts: 2
    - instance=b
    - instance=c
  Receiver: platform-oncall
```

Sau đó:

- Nếu **b** hồi phục nhưng **c** vẫn DOWN, Prometheus cập nhật trạng thái riêng của b; Alertmanager có thể gửi thông báo group thay đổi theo `group_interval`/receiver.
- Nếu **c** còn firing qua nhiều giờ, Alertmanager có thể nhắc lại theo `repeat_interval`.
- Nếu một người tạo silence chỉ cho `instance="c"`, thông báo của c bị suppress trong phạm vi silence; b **không tự động bị silenced**.
- Nếu một critical alert làm warning của c bị inhibit theo `job/instance`, c vẫn có thể firing ở Prometheus và trong Alertmanager, nhưng notification warning bị chặn.

Ví dụ cho thấy ba cấp khác nhau:

1. **Hai phần tử query** (PromQL).
2. **Hai alert instances** (Prometheus).
3. **Một notification group** có thể chứa hai alerts (Alertmanager).

Không được suy rằng “Alertmanager gửi một tin = chỉ có một target DOWN”.

## 16. Những lỗi thiết kế và vận hành thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| Dùng `up == bool 0` mà mọi instance đều tạo alert | `bool` giữ phần tử giá trị 0 cho series không DOWN; rule nhìn sự hiện diện | Dùng `up == 0` không có `bool` |
| `expr` trong UI có kết quả nhưng rule chưa firing | `for` chưa đủ, evaluation schedule khác hoặc label identity thay đổi | Kiểm tra Pending/ActiveAt/evaluation interval |
| Một outage ngắn không tạo notification | `for` và `group_wait` có thể cố ý lọc/đợi | Đối chiếu yêu cầu phản ứng và timeline |
| Rule firing nhưng Alertmanager không thấy | `alerting.alertmanagers` sai, DNS/TLS/network lỗi | Kiểm tra alertmanager targets và Prometheus notification metrics |
| Alertmanager thấy firing nhưng không gửi | Silence, inhibition, route/receiver hoặc `group_wait` | Kiểm tra route tree, silences, notification logs |
| Gửi nhiều tin giống nhau từ HA replicas | Labels khác nhau hoặc AM peers không chia sẻ trạng thái | Chuẩn hóa HA identity, kiểm tra cluster topology |
| Cùng alertname nhưng số tin tăng mạnh | Mỗi Pod/route tạo alert instance riêng; group key quá chi tiết | Thiết kế nhãn và grouping phù hợp |
| Notification sai team | Label `team` sai hoặc matcher/route precedence không đúng | Kiểm tra labels thực tế và route order/continue |
| Alert không resolved sau khi metric khỏe | `keep_firing_for` còn hiệu lực hoặc data chưa được đánh giá | Xem state Prometheus, cửa sổ và thời gian |
| Tin resolved không đến | `send_resolved` tắt hoặc receiver không gửi | Kiểm tra config receiver và delivery |
| Có metric scrape nhưng alert mất khi replica bị loại khỏi discovery | Không có `up=0` cho target không còn quản lý | Kết hợp nguồn desired replicas/inventory |
| Alert tỷ lệ lỗi rỗng ở dịch vụ không có 5xx | Tử số thiếu series, không phải số 0 | Thiết kế zero-error/no-data policy |
| Một rule trùng nhãn giữa hai đối tượng | Aggregation xóa `cluster/instance` hoặc labels bị override | Giữ identity đủ mạnh trước khi alert |
| `for` không bao giờ đạt | Một label dynamic thay đổi theo mỗi evaluation | Chuyển dữ liệu động khỏi labels, dùng annotations |
| Rule lỗi khi tăng replica | PromQL vector matching many-to-many / query quá tải | Kiểm tra aggregation, matching key, evaluation failures |
| Config hợp lệ nhưng alerts không được gửi | Lỗi runtime, secret, receiver endpoint hoặc rule_files không nạp | Kiểm tra end-to-end trên staging |
| Alert mất vì một panel Grafana không còn dữ liệu | Nhầm datasource/dashboard query với rule engine | Kiểm tra Prometheus rule UI/API trực tiếp |

### 16.1. Đừng nhầm Alertmanager với Grafana Alerting

Grafana có **hệ thống alerting riêng** có thể đánh giá biểu thức, tạo rules, contact points và notification policies. Bài này bàn về **Prometheus native alerting rules kết hợp Alertmanager**. Dashboard Grafana chỉ là công cụ xem dữ liệu nếu bạn không tự cấu hình Grafana Alerting.

Khi cả Prometheus Alertmanager và Grafana Alerting cùng theo dõi một triệu chứng, hai hệ thống có thể gửi **notification trùng nhau**. Cần thống nhất nguồn sở hữu từng alert, chính sách severity/receiver và tài liệu on-call; đừng mặc định chúng tự deduplicate qua nhau chỉ vì cùng metric Prometheus.

### 16.2. Giảm chi phí và cardinality cho alerting

Một rule tạo alert **theo từng series** có thể trở thành hàng trăm nghìn alert instances nếu metrics gắn nhãn giá trị động. Ví dụ `http_requests_total{user_id=...}` gây bùng nổ TSDB; dùng trực tiếp mỗi user trong `expr` còn gây alert storm.

Thực hành tốt:

1. **Chọn đơn vị hành động**: service, cluster, instance hoặc namespace, không phải request ID.
2. **Tổng hợp counter đúng** bằng `rate` trước `sum by` để loại bớt chiều nhãn không cần thiết.
3. **Giữ các nhãn phục vụ routing/triage**; nếu alert per-instance, đừng vô tình bỏ `instance`.
4. **Tránh template timestamp vào labels** vì làm mất tính ổn định của alert identity.
5. **Kiểm tra tải rule engine**, số alert instances và tốc độ notification sau khi rollout một rule mới.
6. **Điều chỉnh `for` và `group_by` để giảm nhiễu**, nhưng không dùng chúng để che một biểu thức sai hoặc một nhóm metric cardinality không kiểm soát.

### 16.3. Bảo mật pipeline thông báo

Alert labels và annotations có thể chứa tên hệ thống, hostname hoặc mô tả sự cố. Khi thông báo đi qua email, webhook hay on-call SaaS, dữ liệu có thể vượt khỏi biên hạ tầng nội bộ. Vì vậy:

- Không đưa password, token, dữ liệu khách hàng, session ID hoặc payload nhạy cảm vào labels/annotations.
- Lưu receiver credentials trong secret store hay cơ chế cấu hình bảo mật được cho phép; dùng TLS khi gửi ra khỏi mạng tin cậy.
- Hạn chế quyền truy cập Alertmanager API/UI: quyền tạo silence hoặc thay route ảnh hưởng trực tiếp tới việc nhận cảnh báo.
- Giới hạn quyền sửa rules và Alertmanager config, lưu thay đổi có review và audit.
- Định kỳ kiểm thử kênh cảnh báo dự phòng; không để một receiver/gateway duy nhất trở thành điểm lỗi đơn trong quy trình trực.

## 17. Bài tập vận dụng có đáp án

### Bài 1 — Hai target DOWN, nhận mấy alert?

PromQL tại một mốc:

```text
up{job="checkout",instance="a"} 1
up{job="checkout",instance="b"} 0
up{job="checkout",instance="c"} 0
```

Rule `up{job="checkout"} == 0` với `for: 0m`.

**Câu hỏi:** PromQL trả mấy phần tử, Prometheus tạo mấy alert instances firing, Alertmanager chắc chắn gửi mấy notification?

**Đáp án:** Query trả **hai phần tử** (b, c), Prometheus tạo **hai alert instances** firing. Số notification **không cố định**: có thể một group chứa cả hai hoặc nhiều nhóm/tin tùy `group_by`, route, timers, silence và receiver. Không suy “2 alerts = 2 tin”.

### Bài 2 — Vì sao `bool` gây báo động sai?

Một đồng nghiệp viết:

```promql
up{job="checkout"} == bool 0
```

**Câu hỏi:** Nếu một instance đang UP, có thể tạo alert instance không?

**Đáp án:** **Có**. Biểu thức với `bool` giữ phần tử cho series `up=1` nhưng đặt giá trị kết quả bằng **0**. Rule xét **phần tử tồn tại**, không xét sample 0 là false. Sửa thành:

```promql
up{job="checkout"} == 0
```

### Bài 3 — Tính timeline `for`

Rule group đánh giá mỗi 30 giây; `for: 2m`. Một target bắt đầu xuất hiện trong kết quả query lúc **10:00:30** và tiếp tục xuất hiện liên tục.

**Đáp án:** Lúc **10:00:30** pending bắt đầu; nếu các lần đánh giá tiếp theo hợp lệ, đến **10:02:30** đủ 2 phút để firing. Điều này không cam kết receiver sẽ có tin đúng lúc 10:02:30 vì còn truyền dữ liệu tới Alertmanager và grouping/delivery.

### Bài 4 — Có alert firing nhưng không có tin nhắn

Prometheus UI cho thấy `CheckoutInstanceScrapeDown` đang **Firing**, Alertmanager UI **không thấy alert**.

**Đáp án:** Điều tra **kết nối giữa hai tiến trình**, không sửa `expr` trước: kiểm tra `alerting.alertmanagers`, DNS, endpoint scheme/TLS, firewall, queue/errors của Prometheus và logs. Nếu Alertmanager đã nhận, lúc ấy mới điều tra route/silence/receiver.

### Bài 5 — Alertmanager nhận nhưng suppress

Alertmanager UI có warning của instance B, nhưng đã có critical alert cùng bộ nhãn được cấu hình làm **inhibition source**. Warning không gửi.

**Đáp án:** Đây có thể là **hành vi inhibition đúng cấu hình**, không phải rule bị mất. Kiểm tra source_matchers, target_matchers, `equal` và trạng thái critical alert. Xem điều kiện `equal` có bỏ sót cluster/namespace khiến cảnh báo unrelated bị inhibit không. Alert warning vẫn có thể firing trong Prometheus.

### Bài 6 — Sự khác nhau giữa silence và `for`

Một nhóm bảo trì muốn tắt notification của instance C từ 14:00 tới 15:00; rule `up==0` đang dùng `for: 2m`.

**Đáp án:** Dùng **silence có thời hạn** theo nhãn instance (và alertname/cluster phù hợp) trong Alertmanager. `for` là thời gian điều kiện phải duy trì **trước firing** và không được dùng như cơ chế lịch bảo trì; thay `for: 1h` sẽ làm alert phản ứng muộn ngoài cả ca bảo trì.

### Bài 7 — HA Prometheus và deduplication

Hai replicas đánh giá cùng rule:

```text
Prometheus A: {alertname="InstanceDown",instance="a",replica="a"}
Prometheus B: {alertname="InstanceDown",instance="a",replica="b"}
```

**Đáp án:** Hai bộ nhãn khác nhau, nên Alertmanager có thể coi là **hai alert identities** chứ không dedup như cùng một sự kiện. Cần thiết kế external labels/alert relabeling và HA Alertmanager phù hợp. Không xóa nhãn phân biệt hai **cluster thật sự khác nhau** chỉ để làm chúng giống nhau.

### Bài 8 — Alert thiếu target khỏi discovery

Job checkout có ba replicas. Replica C bị xóa khỏi discovery do lỗi cấu hình; A và B vẫn scrape bình thường.

**Câu hỏi:** `up{job="checkout"} == 0` có chắc cảnh báo C không? `absent_over_time(up{job="checkout"}[10m])` có chắc cảnh báo C không?

**Đáp án:** **Không** với cả hai. Nếu C không còn là target, `up{instance="c"}` có thể không tồn tại; còn A/B khiến job vẫn có `up` trong range, nên `absent_over_time` trên cả job không báo. Phải kiểm tra **desired replicas/expected targets** theo inventory, Kubernetes hoặc một nguồn độc lập.

### Bài 9 — Recording rule khác alerting rule

Một rule:

```yaml
- record: checkout:http_5xx:rate5m
  expr: sum(rate(http_requests_total{job="checkout",code=~"5.."}[5m]))
```

**Câu hỏi:** Chỉ cấu hình rule này có gửi notification không?

**Đáp án:** **Không.** Nó tính và ghi một time series mới. Muốn cảnh báo, thêm **alerting rule** dùng kết quả (với ngưỡng/traffic/window) rồi cấu hình Prometheus gửi đến Alertmanager và receiver đúng.

### Bài 10 — Gộp nhiều alerts hay gộp metrics?

Ba instance DOWN; bạn muốn mỗi instance vẫn có một alert riêng, nhưng người trực nhận chung một notification.

**Đáp án:** Giữ `expr: up{job="checkout"} == 0` theo từng instance và để Alertmanager `group_by` bỏ nhãn `instance`, ví dụ `['alertname','job','team']`. Không tổng hợp PromQL làm mất `instance` chỉ để giảm tin, vì mất thông tin định danh của từng target trong alert.

### Bài 11 — Vì sao nhãn động phá `for`?

Một rule thêm:

```yaml
labels:
  observed_at: '{{ $value }}'
```

vào alert trên counter đang tăng liên tục.

**Đáp án:** Giá trị `$value` có thể đổi ở mỗi evaluation, khiến **bộ labels của alert thay đổi** và alert identity không ổn định. Rule có thể khó duy trì cùng alert qua `for`, sinh alert mới hoặc noise. Chuyển giá trị đo động vào **annotation**, giữ labels cho thông tin định danh/routing ổn định.

### Bài 12 — Chọn công cụ kiểm thử đúng

Bạn có ba file: `prometheus.yml`, `checkout-alerts.yml` và `alertmanager.yml`.

**Đáp án:** Sử dụng:

```bash
promtool check config prometheus.yml
promtool check rules checkout-alerts.yml
amtool check-config alertmanager.yml
```

Với logic pending/firing, bổ sung `promtool test rules <test-file.yml>` khi đã chuẩn bị test file. Cú pháp đạt chưa chứng minh pipeline notification hoạt động; kiểm thử riêng Alertmanager route và receiver.

## 18. Checklist khi đưa Prometheus alerting vào production

| Câu hỏi cần kiểm chứng | Tiêu chí đạt |
| --- | --- |
| Metric có đáng tin? | Scrape, discovery, relabeling và counter semantics được kiểm tra |
| `expr` có ý nghĩa nghiệp vụ? | Điều kiện, đơn vị, window, zero/no-data rõ ràng |
| Alert theo đúng phạm vi? | Labels giữ cluster/service/instance đủ cho hành động |
| Đã tránh `bool` trong alert khi không phù hợp? | Rule trả **chỉ những phần tử cần cảnh báo** |
| `for` và interval hợp lý? | Được thử trên outage ngắn/dài và yêu cầu phản ứng |
| `keep_firing_for` có mục đích? | Giảm flap, không che missing data kéo dài |
| Rule đã nạp và đánh giá thành công? | Prometheus UI/API và rule evaluation metrics đạt |
| Prometheus gửi đúng AM cluster? | Alertmanager targets, TLS/auth và notification errors kiểm tra được |
| Labels HA thống nhất? | Alert identities trùng cho cùng sự cố, khác cho sự cố khác |
| Route và receivers chính xác? | Warning/critical tới đội nhận có trách nhiệm |
| Grouping vừa đủ? | Không spam từng replica, vẫn giữ thông tin instance |
| Silence/inhibition an toàn? | Phạm vi hẹp, có owner, không chặn nhầm sự cố khác |
| Resolved được xử lý? | Hiểu `keep_firing_for` và `send_resolved` của receiver |
| Có đường giám sát pipeline? | Theo dõi rule failures, notification failures, AM/receiver health |
| Secret và endpoint được bảo vệ? | TLS, secret management, quyền API/UI phù hợp |
| Có runbook và dashboard? | Notification có ngữ cảnh/URL hữu ích cho người trực |
| Đã kiểm thử trước rollout? | `promtool`, `amtool`, test rules và test receiver staging |
| Có thể rollback? | Rules/routing versioned, biết cách reload và phục hồi config |

## 19. Tóm tắt

**PromQL mô tả điều kiện. Prometheus alerting rule biến điều kiện thành alert instance có trạng thái. Alertmanager quyết định thông báo cảnh báo đó đến đâu, lúc nào và có bị group/silence/inhibit hay không.**

Luồng vận hành cần nhớ:

```text
Exporter --scrape--> Prometheus TSDB
                          |
                          v
                     PromQL expr
                          |
                          v
                    Alerting rule
              inactive -> pending -> firing
                          |
                          v
                 Prometheus gửi alerts
                          |
                          v
                     Alertmanager
             group / dedup / route / inhibit / silence
                          |
                          v
                    Receiver / on-call
```

Ba kết luận quan trọng:

1. **Một kết quả PromQL không tự gửi notification.** Phải có alerting rule, trạng thái firing, kết nối đến Alertmanager và receiver hoạt động.
2. **Một alert instance không đồng nghĩa một notification.** Prometheus tạo alert instances theo labels; Alertmanager có thể nhóm nhiều alert instances hoặc chặn notification mà không làm rule biến mất.
3. **Không nhận tin có nhiều nguyên nhân khác nhau.** Cần điều tra theo thứ tự từ metric/`expr` đến rule state, đường Prometheus → Alertmanager, route/silence/inhibition và receiver.

Khi viết cảnh báo cho TSDB, scrape health, discovery, PromQL, latency hay cardinality, luôn xác định phạm vi đo, thời gian, identity, người chịu trách nhiệm và bước xử lý. Một hệ thống alerting tốt giúp người trực **nhận được cảnh báo có thể hành động**, không chỉ tạo ra nhiều dòng trạng thái firing.

### Tài liệu tham khảo chính thức

- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `alert`, `expr`, `for`, `keep_firing_for`, labels và annotations.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): mối quan hệ giữa recording rule, nhóm rule và query engine.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `rule_files`, `evaluation_interval`, `alerting.alertmanagers` và service discovery.
- [Prometheus — Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): ý nghĩa toán tử so sánh có/không có `bool` khi tạo vector cho alerts.
- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): kiểm tra `for` và kết quả alert với `promtool test rules`.
- [Prometheus — Alertmanager overview](https://prometheus.io/docs/alerting/latest/alertmanager/): grouping, inhibition, silences, routing, deduplication và HA.
- [Prometheus — Alertmanager configuration](https://prometheus.io/docs/alerting/latest/configuration/): route tree, receivers, timings, inhibit rules và notification settings.
- [Prometheus — Notification template examples](https://prometheus.io/docs/alerting/latest/notification_examples/): template data của Alertmanager khi soạn nội dung thông báo.
