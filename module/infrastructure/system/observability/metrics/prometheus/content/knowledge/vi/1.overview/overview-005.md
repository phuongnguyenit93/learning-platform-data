# Hệ sinh thái Prometheus, exporter, Alertmanager và Grafana

## 1. Bức tranh tổng thể

Prometheus là hệ thống giám sát dựa trên **metrics dạng chuỗi thời gian** (time series). Mỗi quan sát gồm tên metric, bộ nhãn (labels), giá trị và thời điểm lấy mẫu. Trong hệ sinh thái phổ biến, Prometheus chủ động **scrape** các endpoint cung cấp metrics; exporter giúp thu thập metrics từ những thành phần chưa tự xuất dữ liệu theo định dạng Prometheus; Alertmanager xử lý thông báo cảnh báo; còn Grafana truy vấn và trực quan hóa dữ liệu.

Bài học này thuộc chương **Tổng quan** của module `OBSERVABILITY_METRICS_PROMETHEUS`. Mục tiêu là hiểu được vai trò, ranh giới trách nhiệm và cách kết nối các thành phần trước khi đi sâu vào service discovery, relabeling, PromQL, recording/alerting rules, TSDB và bài toán hiệu năng/cardinality.

Sau bài học, bạn có thể:

- Mô tả đường đi của một metric từ ứng dụng hoặc máy chủ tới biểu đồ và cảnh báo.
- Phân biệt instrumented application, exporter, Prometheus server, Alertmanager và Grafana.
- Giải thích nơi thực hiện scraping, lưu trữ, truy vấn PromQL, đánh giá alerting rules và gửi thông báo.
- Dựng một mô hình tối thiểu với Docker Compose và xác minh một cảnh báo `TargetDown`.
- Nhận diện các sai lầm phổ biến về labels, cardinality, quyền truy cập và kỳ vọng lưu trữ.

### 1.1. Sơ đồ luồng dữ liệu

```mermaid
flowchart LR
    A[Ứng dụng có instrumentation] -->|HTTP /metrics| P[Prometheus server]
    E[Exporter: node, blackbox, DB...] -->|HTTP /metrics| P
    SD[Service discovery và relabeling] -->|Danh sách targets| P
    P -->|Mẫu metrics| TSDB[(TSDB + WAL)]
    TSDB -->|PromQL qua HTTP API| G[Grafana dashboards]
    TSDB -->|PromQL| R[Recording và alerting rules]
    R -->|Recording rule: series mới| TSDB
    R -->|Alert firing / resolved| AM[Alertmanager]
    AM -->|Nhóm, định tuyến, hạn chế trùng| N[Email, chat, on-call, webhook]
    P -.->|Remote write nếu cấu hình| L[(Lưu trữ metrics bên ngoài)]
```

*Mũi tên từ `/metrics` đến Prometheus biểu diễn đường đi của dữ liệu; trong thực tế **Prometheus khởi tạo HTTP request** tới endpoint theo lịch scrape, chứ exporter không chủ động gửi mẫu đến Prometheus.* Service discovery xác định targets trước khi scrape; Grafana là bên gửi truy vấn tới Prometheus khi cần hiển thị dữ liệu.

| Thành phần | Trách nhiệm chính | Điều **không** phải trách nhiệm mặc định |
| --- | --- | --- |
| Ứng dụng có instrumentation | Xuất counter, gauge, histogram... qua client library hoặc endpoint tương thích | Tự lưu trữ TSDB tập trung hay gửi cảnh báo đến người trực |
| Exporter | Chuyển thông tin từ OS, cơ sở dữ liệu hoặc hệ thống bên ngoài thành metrics để scrape | Lưu lịch sử metrics hoặc đánh giá PromQL |
| Prometheus server | Discover targets, scrape, gắn labels, ghi TSDB, thực thi PromQL và rules | Phân phối thông báo tới nhiều kênh với chính sách on-call đầy đủ |
| Alertmanager | Nhận alerts từ Prometheus, group, deduplicate, route, silence, inhibit và gửi notifications | Scrape metrics, tự tính PromQL hoặc lưu chuỗi thời gian |
| Grafana | Kết nối data source, xây dashboard, khám phá dữ liệu và có thể dùng cơ chế cảnh báo riêng | Mặc định thay thế TSDB hoặc thay việc scrape metrics của Prometheus |

> **Ví dụ:** API thanh toán xuất `http_requests_total` và `http_request_duration_seconds_bucket`. Prometheus thu thập chúng mỗi 15 giây. Grafana vẽ tỷ lệ lỗi HTTP 5xx theo thời gian. Nếu tỷ lệ lỗi vượt ngưỡng đủ lâu, **Prometheus alerting rule** chuyển alert sang Alertmanager; Alertmanager chọn nơi gửi và gom thông báo. Khi nguyên nhân được khắc phục, biểu đồ quay về bình thường và alert có thể chuyển sang trạng thái resolved.

## 2. Nguồn metrics: instrumentation và exporter

### 2.1. Instrumentation trực tiếp

Ứng dụng được instrument bằng thư viện client thích hợp có thể tự công bố endpoint `/metrics`. Các loại metric thường gặp:

| Loại metric | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Counter | Tổng tăng dần, có thể reset khi tiến trình khởi động lại; thường dùng cùng `rate()` hoặc `increase()` | `http_requests_total` |
| Gauge | Giá trị có thể tăng hoặc giảm | `active_connections` |
| Histogram | Số quan sát theo bucket, tổng số và tổng giá trị; cho phép tổng hợp phân phối giữa nhiều instance | `http_request_duration_seconds_bucket` |
| Summary | Thống kê phân phối theo cửa sổ trong client; quantile đã tính thường không thể gộp trực tiếp giữa instance | `rpc_duration_seconds` |

Một lần scrape có thể nhận dữ liệu theo định dạng exposition text, chẳng hạn:

```text
# HELP http_requests_total Total HTTP requests.
# TYPE http_requests_total counter
http_requests_total{service="checkout",route="/checkout",method="POST",code="200"} 1240
http_requests_total{service="checkout",route="/checkout",method="POST",code="500"} 12
```

Ở đây `route="/checkout"` là tuyến được chuẩn hóa. Không nên thay bằng đường dẫn chứa ID cụ thể như `/users/123456/orders/98765`, vì mỗi giá trị nhãn mới tạo thêm chuỗi thời gian.

### 2.2. Exporter là bộ chuyển đổi

Exporter dùng khi hệ thống mục tiêu không có endpoint Prometheus sẵn hoặc cần truy xuất API/protocol đặc thù:

| Exporter / nguồn | Dữ liệu điển hình | Lưu ý |
| --- | --- | --- |
| **Node Exporter** | CPU, RAM, đĩa, network, filesystem từ host | Quyền mount/namespace quyết định góc nhìn host khi chạy trong container |
| **Blackbox Exporter** | Kết quả probe HTTP, TCP, DNS, ICMP | Giám sát khả năng truy cập từ điểm đặt probe; không chứng minh toàn bộ nghiệp vụ hoạt động |
| **Database exporter** (ví dụ PostgreSQL) | Kết nối, truy vấn, trạng thái replication, số liệu engine | Cần credentials quyền tối thiểu và kiểm soát chi phí query |
| **kube-state-metrics** | Trạng thái khai báo của Kubernetes objects như Deployment, Pod | Khác metrics sử dụng tài nguyên của container và node |
| **cAdvisor / kubelet metrics** | CPU, bộ nhớ và thông tin runtime container | Khả năng tiếp cận endpoint tùy môi trường triển khai |

Quy trình thường là **dịch vụ hoặc host → exporter → Prometheus**. Exporter đọc nguồn dữ liệu, tạo metric với tên/nhãn phù hợp và phục vụ HTTP `/metrics`; nó không cần biết IP của Prometheus để chủ động push.

**Pushgateway là trường hợp đặc biệt**, hữu ích cho một số batch job tồn tại quá ngắn để scrape trực tiếp. Job đẩy metrics tới Pushgateway; sau đó Prometheus scrape Pushgateway. Cần quản lý vòng đời/xóa metrics đã push để tránh dữ liệu cũ tồn tại, và không dùng Pushgateway như con đường thay thế mặc định cho mọi ứng dụng dài hạn.

## 3. Prometheus server: từ target tới chuỗi thời gian

Một vòng xử lý phổ biến gồm:

1. **Discover:** lấy danh sách targets bằng cấu hình tĩnh hoặc service discovery (Kubernetes, cloud, file-based discovery...).
2. **Target relabel:** chọn, loại bỏ hoặc chỉnh sửa địa chỉ/nhãn của target **trước khi** gửi request scrape.
3. **Scrape:** truy cập endpoint theo `scrape_interval`, nhận mẫu, áp nhãn target như `job` và `instance`.
4. **Metric relabel (nếu có):** lọc hoặc đổi nhãn mẫu **sau khi** scrape và **trước khi** ghi vào TSDB. Bước này không tiết kiệm được chi phí kéo dữ liệu từ endpoint.
5. **Store/query/rules:** ghi dữ liệu vào TSDB, phục vụ HTTP API/PromQL và đánh giá recording/alerting rules theo lịch.

Một chuỗi thời gian được nhận diện bởi **tên metric + toàn bộ cặp nhãn**. Ví dụ `up{job="node",instance="node-exporter:9100"}` khác `up{job="prometheus",instance="prometheus:9090"}`. Cùng tên metric nhưng bộ nhãn khác nhau là các series khác nhau.

### 3.1. `job`, `instance`, `up` và service discovery

- `job` thường biểu thị nhóm targets phục vụ cùng mục đích scrape; `instance` mặc định gắn với địa chỉ target sau relabeling, trừ khi được thiết lập khác.
- `up` được Prometheus sinh ra cho mỗi target đang được theo dõi: `1` khi scrape thành công, `0` khi scrape thất bại. `up == 0` có thể do mạng, TLS, xác thực, endpoint sai, timeout hoặc ứng dụng ngừng hoạt động; không tự nó chứng minh toàn bộ dịch vụ đã down.
- Nếu target **biến mất khỏi service discovery**, series `up` của target đó có thể ngừng xuất hiện thay vì luôn giữ giá trị `0`. Vì vậy nên bổ sung các kiểm tra tổng số targets/replicas mong đợi khi cần phát hiện dịch vụ biến mất hoàn toàn.

Ví dụ target relabeling theo nhãn môi trường:

```yaml
scrape_configs:
  - job_name: "application"
    static_configs:
      - targets: ["api-a:8080", "api-b:8080"]
        labels:
          environment: "staging"
          service: "checkout"
    relabel_configs:
      - source_labels: [environment]
        regex: "staging"
        action: keep
```

Trong môi trường thực tế, `static_configs` có thể được thay bằng service discovery. Nhiều cơ chế discovery cấp các nhãn tạm dạng `__meta_*`; relabeling thường chuyển các nhãn cần thiết thành `service`, `namespace`, `team`, `environment`... trước khi nhãn tạm bị loại bỏ. Không nên giữ mọi metadata hoặc ID động thành nhãn Prometheus.

### 3.2. PromQL, TSDB và recording rules

Prometheus lưu mẫu vào TSDB cục bộ, gồm vùng dữ liệu gần nhất, write-ahead log (WAL) hỗ trợ phục hồi và các block dữ liệu theo thời gian. Thời gian giữ dữ liệu do chính sách retention và dung lượng đĩa quyết định. **Grafana không làm tăng retention của Prometheus**: dashboard chỉ đọc dữ liệu mà nguồn còn giữ hoặc các backend dài hạn được cấu hình.

Ví dụ PromQL cơ bản:

```promql
# Tốc độ request/giây của từng service trong cửa sổ 5 phút
sum by (service) (rate(http_requests_total[5m]))

# Tỷ lệ lỗi HTTP 5xx của checkout trên tổng request (%),
# với điều kiện instrumentation có label code và service
100 *
sum(rate(http_requests_total{service="checkout",code=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="checkout"}[5m]))

# Phân vị 95 của độ trễ request (giây) từ histogram
histogram_quantile(
  0.95,
  sum by (le, service) (rate(http_request_duration_seconds_bucket[5m]))
)
```

Các ví dụ trên giả định ứng dụng đã xuất đúng các metric/nhãn liên quan. Cần bảo vệ biểu thức chia khi mẫu số bằng 0 nếu dùng trong alerting rules; hãy xác định ý nghĩa khi không có lưu lượng thay vì coi kết quả rỗng là lỗi dịch vụ.

**Recording rules** ghi sẵn kết quả của truy vấn hay dùng thành series mới, giúp dashboard/alert tránh lặp lại phép tính tốn kém. **Alerting rules** đánh giá điều kiện PromQL để sinh alert với trạng thái pending/firing/resolved. Cả hai được Prometheus đánh giá; Alertmanager tiếp nhận alerts sau đó, không tự chạy PromQL.

Khi cần lưu trữ lâu dài hoặc truy vấn trên nhiều cụm Prometheus, có thể tích hợp remote write và backend metrics phù hợp (chẳng hạn Thanos, Grafana Mimir hoặc VictoriaMetrics, tùy kiến trúc). Đây là các thành phần mở rộng, **không bắt buộc** để một hệ thống Prometheus đơn lẻ hoạt động.

## 4. Alertmanager: biến alert thành thông báo hữu ích

Prometheus quyết định **điều kiện nào đáng cảnh báo**; Alertmanager quyết định **thông báo nào, gửi tới ai và khi nào**.

```mermaid
flowchart LR
    A[Prometheus alerting rule] -->|Firing / resolved| B[Alertmanager]
    B --> C[Group theo labels]
    C --> D[Dedup + silence + inhibition]
    D --> E{Routing tree}
    E -->|critical| F[On-call / pager]
    E -->|warning| G[Chat / email]
```

- **Grouping:** gom các alert cùng đặc tính (ví dụ `alertname`, `cluster`, `service`) để giảm số thông báo. `group_wait`, `group_interval`, `repeat_interval` điều khiển lịch thông báo của nhóm.
- **Deduplication:** hạn chế gửi lặp lại cùng một alert/group khi nhiều nguồn hoặc lần đánh giá cùng tạo cảnh báo tương ứng.
- **Routing:** đi theo cây route dựa vào labels như `team`, `severity`, `environment`; mỗi route gắn một receiver (webhook, email, hệ thống on-call...).
- **Silence:** tạm chặn notifications phù hợp matcher trong cửa sổ bảo trì. Silence không xóa alert khỏi nguồn dữ liệu.
- **Inhibition:** một alert cấp cao đang firing có thể chặn notification của alert phụ thuộc, ví dụ chặn cảnh báo chi tiết của từng instance khi đã có cảnh báo toàn bộ cụm.

Thiết kế vận hành nên có owner/receiver rõ ràng, nhãn ổn định, `summary`/`description` có ngữ cảnh, liên kết runbook và thông tin nhận biết môi trường. Tránh đặt một alert cho từng request hoặc tạo nhãn `request_id`, `user_id` trong alert: vừa tốn cardinality, vừa làm cơ chế grouping khó phát huy tác dụng.

**Phân biệt với Grafana Alerting:** Grafana có hệ thống tạo/đánh giá/định tuyến alert riêng. Nếu chọn Prometheus rule → Alertmanager, hãy giữ rõ một nguồn định nghĩa alert để không gửi hai bộ thông báo cho cùng một điều kiện. Hệ thống có thể dùng cả hai cơ chế, nhưng cần có quy ước sở hữu và chống trùng.

## 5. Grafana: nơi con người khám phá và quan sát

Grafana kết nối tới **Prometheus data source** qua HTTP API. Khi người dùng mở dashboard, Grafana gửi các truy vấn PromQL tới Prometheus rồi hiển thị time series, stat, table, heatmap... Prometheus vẫn là nơi thực hiện truy vấn và truy xuất mẫu metrics.

Thiết kế dashboard theo thứ tự ưu tiên:

1. **Service overview:** traffic, tỷ lệ lỗi, latency, saturation; dễ nhận biết chất lượng dịch vụ.
2. **Drill-down:** lọc theo `environment`, `service`, `instance`, `job`, nhưng giữ số lượng lựa chọn và số series trong mức kiểm soát.
3. **Hạ tầng:** CPU, memory, filesystem, network và tình trạng scrape để giải thích triệu chứng.
4. **Điều tra:** liên kết tới log/trace nếu tổ chức có nguồn dữ liệu phù hợp; metrics đơn lẻ thường không chứa ngữ cảnh của một request cụ thể.

Ba lưu ý dễ gặp:

- Với Grafana chạy trong Docker Compose cùng mạng, URL data source thường là `http://prometheus:9090`. `http://localhost:9090` bên trong container Grafana trỏ tới **chính container Grafana**, không trỏ tới container Prometheus.
- Query panel cần khớp đúng tên metric, labels và khoảng thời gian thực sự được scrape; dữ liệu chưa tồn tại không thể được Grafana tạo ra.
- Dashboard nhiều biến với hàng nghìn giá trị nhãn, panel có truy vấn nặng và khoảng thời gian dài có thể khiến Prometheus phản hồi chậm. Recording rules, giới hạn query hợp lý và thiết kế labels tốt giúp giảm tải.

## 6. Thực hành: dựng bốn thành phần và quan sát một target lỗi

Lab sau minh họa kiến trúc **Node Exporter → Prometheus → Grafana** và **Prometheus alerting rule → Alertmanager**. Cần Docker và Docker Compose; tạo các file mẫu **trong cùng một thư mục lab riêng**. Lệnh/đường dẫn minh họa dành cho môi trường học tập, không phải cấu hình bảo mật production.

### 6.1. Cấu hình Prometheus (`prometheus.yml`)

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

rule_files:
  - /etc/prometheus/alerts.yml

scrape_configs:
  - job_name: "prometheus"
    static_configs:
      - targets: ["prometheus:9090"]

  - job_name: "node"
    static_configs:
      - targets: ["node-exporter:9100"]

alerting:
  alertmanagers:
    - static_configs:
        - targets: ["alertmanager:9093"]
```

`job_name` xác định nhóm scrape. Tên `prometheus`, `node-exporter`, `alertmanager` ở đây là tên service trong mạng Compose. Ở một cụm thật, bạn sẽ thay targets tĩnh bằng cơ chế service discovery phù hợp để hệ thống theo kịp scale up/down.

### 6.2. Recording/alerting rules (`alerts.yml`)

```yaml
groups:
  - name: "demo-availability"
    rules:
      - record: "job:up:sum"
        expr: "sum by (job) (up)"

      - alert: "TargetDown"
        expr: "up == 0"
        for: 5m
        labels:
          severity: "warning"
          team: "platform"
        annotations:
          summary: "Không scrape được {{ $labels.job }} / {{ $labels.instance }}"
          description: "Target thất bại liên tục ít nhất 5 phút; kiểm tra endpoint, mạng và logs."
```

`job:up:sum` là một chuỗi time series mới được recording rule tính định kỳ. Điều kiện `up == 0` chỉ chuyển thành **firing** nếu vẫn đúng trong ít nhất `5m` (ngoài thời gian chờ chu kỳ đánh giá). Mốc này giảm nhiễu do lỗi scrape nhất thời.

### 6.3. Alertmanager (`alertmanager.yml`)

```yaml
route:
  receiver: "demo-sink"
  group_by: ["alertname", "job"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h

receivers:
  - name: "demo-sink"
```

Receiver `demo-sink` **chưa có kênh gửi ra ngoài**, phù hợp khi chỉ muốn xem alert trong giao diện Alertmanager. Để nhận thông báo thật, cấu hình một receiver tích hợp được hỗ trợ (ví dụ `webhook_configs` trỏ tới endpoint đang chạy, hoặc tích hợp email/chat/on-call) và route tới receiver đó; đừng xem việc alert xuất hiện trên UI là bằng chứng notification đã gửi thành công.

### 6.4. Chạy bằng Compose (`compose.yaml`)

```yaml
services:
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

  node-exporter:
    image: prom/node-exporter:latest
    ports:
      - "127.0.0.1:9100:9100"

  alertmanager:
    image: prom/alertmanager:latest
    volumes:
      - ./alertmanager.yml:/etc/alertmanager/alertmanager.yml:ro
    ports:
      - "127.0.0.1:9093:9093"

  grafana:
    image: grafana/grafana:latest
    environment:
      GF_SECURITY_ADMIN_PASSWORD: "${GRAFANA_ADMIN_PASSWORD:?Set_GRAFANA_ADMIN_PASSWORD}"
    volumes:
      - grafana-data:/var/lib/grafana
    ports:
      - "127.0.0.1:3000:3000"

volumes:
  prometheus-data:
  grafana-data:
```

Đặt biến môi trường `GRAFANA_ADMIN_PASSWORD` thành một mật khẩu riêng của lab (ví dụ bằng `export` trên shell Unix hoặc `$env:GRAFANA_ADMIN_PASSWORD = '...'` trên PowerShell), rồi chạy:

```bash
docker compose up -d
docker compose ps
```

Các tag `latest` chỉ giúp trình bày lab ngắn gọn; khi triển khai thực tế cần **pin phiên bản đã kiểm thử**, cấu hình xác thực/mã hóa truyền tải, quản lý secrets và tài nguyên. `node-exporter` trong Compose mặc định quan sát namespace/container mà nó được cấp, **không mặc nhiên cho cái nhìn đầy đủ về host**. Muốn đo toàn host, cần cách triển khai và mount phù hợp với hệ điều hành, môi trường và quyền bảo mật.

### 6.5. Kiểm chứng dữ liệu và alert

| Kiểm tra | Thao tác | Kỳ vọng |
| --- | --- | --- |
| Prometheus nhận targets | Mở `http://localhost:9090/targets` | Các target `prometheus` và `node` có trạng thái UP |
| Metric tồn tại | Truy vấn `up` và `job:up:sum` ở Prometheus | Nhận mẫu của hai job và series recording rule sau chu kỳ đánh giá |
| Grafana đọc Prometheus | Vào `http://localhost:3000`, thêm Prometheus data source URL `http://prometheus:9090` | Save & test thành công; panel `up{job="node"}` có dữ liệu |
| Thử alert | Chạy `docker compose stop node-exporter` | Target `node` chuyển DOWN; sau ít nhất 5 phút đánh giá, `TargetDown` firing |
| Alertmanager nhận alert | Mở `http://localhost:9093` | Thấy alert `TargetDown` tương ứng sau khi Prometheus gửi; receiver demo không phát notification |
| Khôi phục | Chạy `docker compose start node-exporter` | Scrape phục hồi; rule không còn firing, Alertmanager xử lý resolved |

Lưu ý thời gian thực tế có thêm độ trễ do chu kỳ scrape, evaluation và `group_wait`. Dùng `docker compose down` để tắt lab; volume chứa TSDB và Grafana vẫn còn trừ khi chủ động xóa volume.

Nếu muốn thay `node-exporter` bằng một ứng dụng thực, hãy thêm endpoint `/metrics`, target scrape và nhãn mô tả dịch vụ; sau đó xây dashboard theo request rate, error rate, latency. Cần một công cụ phát lưu lượng vào ứng dụng thì các counter/histogram mới sinh ra mẫu có ý nghĩa.

## 7. Thiết kế nhãn và vận hành hệ sinh thái

### 7.1. Cardinality: chi phí tăng theo số tổ hợp nhãn

Với metric có labels `service` (10 giá trị), `instance` (20), `route` (50), `code` (5), số tổ hợp lý thuyết có thể lên tới **10 × 20 × 50 × 5 = 50.000 series** chỉ cho một tên metric, trước khi tính các metric khác. Không phải mọi tổ hợp đều tồn tại, nhưng cách ước tính này giúp phát hiện schema nhãn quá rộng.

Tránh dùng `user_id`, `request_id`, `session_id`, IP client hoặc timestamp làm label. Nên dùng nhãn có số lượng giá trị kiểm soát được như `service`, `environment`, `region`, `method`, `route` chuẩn hóa và `status_class`. Dữ liệu cần tìm theo một request riêng lẻ thường thuộc log/trace hơn là time series.

Các điểm giảm chi phí thực tế:

- Chỉ instrument metrics phục vụ câu hỏi vận hành cụ thể; tránh xuất mọi chiều dữ liệu có thể nghĩ ra.
- Chuẩn hóa nhãn tại nguồn và kiểm tra label churn (giá trị nhãn liên tục thay mới). `metric_relabel_configs` là biện pháp lọc bổ sung, không thay thế thiết kế instrumentation đúng.
- Theo dõi sức khỏe bản thân Prometheus: số series hiện tại (`prometheus_tsdb_head_series`), thời gian scrape, lượng samples, thời gian thực thi query và áp lực CPU/RAM/đĩa.
- Dùng recording rules cho các truy vấn nặng được dùng lặp lại; vẫn kiểm soát số series đầu ra của recording rules.

### 7.2. Phân công trách nhiệm và độ tin cậy

| Tình huống | Thành phần nên kiểm tra trước | Câu hỏi cần trả lời |
| --- | --- | --- |
| Dashboard trống | Grafana data source → Prometheus `/targets` → exporter | Data source URL đúng mạng chưa? Metric có tồn tại trong thời gian chọn không? |
| `up == 0` | Prometheus target details, kết nối đến endpoint, exporter logs | Lỗi DNS, TLS, auth, timeout hay tiến trình đã dừng? |
| Metrics xuất hiện nhưng alert không firing | Prometheus rules và biểu thức PromQL | Điều kiện đúng đủ thời gian `for` chưa? Labels/query khớp chưa? |
| Alert firing nhưng không có thông báo | Alertmanager routing, silence, inhibition, receiver và logs | Route có đến đúng receiver? Receiver có tích hợp hoạt động không? |
| Prometheus dùng nhiều RAM | Cardinality, churn, scrape samples, queries | Metric hoặc label nào tạo quá nhiều series? |
| Dữ liệu cũ biến mất | TSDB retention, volume, backend remote write | Dữ liệu đã quá hạn retention hay mất volume? |

Với hệ thống cần tính sẵn sàng cao, có thể chạy nhiều Prometheus độc lập để giảm rủi ro mất scrape/rules; điều này đòi hỏi thiết kế truy vấn/nhận dạng replica và khử trùng alert phù hợp. **Hai Prometheus không tự nhân bản TSDB cục bộ cho nhau.** Alertmanager có thể chạy dạng cluster để phục vụ HA notifications nhưng không thay thế kho metrics. Hãy kiểm thử luồng cảnh báo khi một node hoặc một receiver ngừng hoạt động.

Về bảo mật, chỉ công khai endpoints/ports cần thiết; kiểm soát quyền truy cập `/metrics`, Prometheus API và Grafana, bảo vệ credentials exporter, sử dụng TLS/xác thực tại các ranh giới mạng thích hợp. Metrics có thể tiết lộ tên dịch vụ, topology, tài nguyên và dữ liệu nhạy cảm nếu thiết kế nhãn tùy tiện.

## 8. Những hiểu lầm cần tránh

| Nhận định sai | Hiểu đúng |
| --- | --- |
| “Exporter tự gửi metrics lên Prometheus.” | Thông thường Prometheus chủ động pull/scrape; Pushgateway là trường hợp đặc biệt. |
| “Grafana giữ toàn bộ lịch sử metrics.” | Grafana truy vấn data source; chính TSDB/backend quyết định retention. |
| “Alertmanager tính tỷ lệ lỗi bằng PromQL.” | Prometheus đánh giá alerting rule; Alertmanager xử lý vòng đời thông báo. |
| “Target `up=1` nghĩa là nghiệp vụ hoàn toàn khỏe.” | `up=1` chỉ xác nhận lần scrape thành công; cần SLI ứng dụng và synthetic checks phù hợp. |
| “Tăng số labels luôn giúp điều tra tốt hơn.” | Mỗi tổ hợp nhãn tạo series, khiến lưu trữ và truy vấn tốn tài nguyên. |
| “Có dashboard là sẽ tự nhận thông báo.” | Cần định nghĩa alerting rule và cấu hình đường gửi thông báo; dashboard là lớp quan sát. |

## 9. Tự đánh giá

1. Khi Grafana hiển thị “No data” cho `node_cpu_seconds_total`, bạn sẽ kiểm tra theo thứ tự nào để phân biệt lỗi data source, scrape và metrics không tồn tại?
2. Nếu có 200 instance và mỗi request mang `request_id` khác nhau, điều gì xảy ra với số series? Thiết kế nhãn nào thay thế được?
3. Một alert `TargetDown` đang firing ở Prometheus nhưng không tới email. Thành phần nào chịu trách nhiệm xác minh routing, silence và receiver?
4. Khi thêm hàng trăm Pod Kubernetes mới, cơ chế nào giúp Prometheus phát hiện targets mà không sửa thủ công danh sách IP? Relabeling tham gia vào bước nào?
5. Vì sao không thể dựa chỉ vào `up == 0` để phát hiện mọi trường hợp một ứng dụng biến mất hoàn toàn khỏi service discovery?

**Kết nối kiến thức:** nắm được trách nhiệm của từng thành phần giúp đi tiếp theo chuỗi: **instrumentation/exporter → discovery & relabeling → scrape & labels → TSDB/PromQL → recording/alerting rules → Alertmanager/Grafana → tối ưu vận hành**. Mỗi mắt xích có điểm kiểm tra và vấn đề hiệu năng riêng; khi gặp sự cố, hãy truy vết theo đường đi của dữ liệu và alert thay vì chỉ nhìn biểu đồ cuối cùng.
