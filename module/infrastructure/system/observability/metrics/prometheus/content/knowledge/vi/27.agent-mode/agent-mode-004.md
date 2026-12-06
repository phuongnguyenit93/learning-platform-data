# Cấu hình scrape, service discovery và remote_write trong Agent

## 1. Bối cảnh: thu thập phân tán, truy vấn tập trung

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus thu thập metrics theo cơ chế scrape, gắn nhãn cho chuỗi thời gian, hỗ trợ service discovery và relabeling, lưu dữ liệu TSDB, tính PromQL, recording/alerting rules và cung cấp dữ liệu cho Grafana. Tuy nhiên, khi vận hành hàng trăm cụm Kubernetes, vùng mạng hoặc chi nhánh, không phải nơi thu thập nào cũng cần **lưu dữ liệu truy vấn và tính rules tại chỗ**.

**Prometheus Agent mode** là chế độ chạy cùng binary Prometheus, được tối ưu cho một nhiệm vụ cụ thể:

> **Tự discovery, chủ động pull/scrape targets rồi chuyển dữ liệu qua Remote Write tới backend nhận dữ liệu; truy vấn và cảnh báo được xử lý ở phía trung tâm hoặc một hệ thống đánh giá khác.**

Ba cấu hình quyết định thành công của Agent:

1. `scrape_configs`: **thu thập metric nào, ở đâu, với tần suất và bảo mật ra sao**.
2. **Service discovery (SD) + `relabel_configs`**: **tìm và lựa chọn targets động** để scrape, định danh chúng chính xác khi IP/Pod thay đổi.
3. `remote_write` + `write_relabel_configs` + `queue_config`: **gửi samples sang kho lưu trữ từ xa**, loại bỏ dữ liệu không cần gửi và xử lý độ trễ, retry, WAL backlog.

Bài này hướng dẫn cấu hình **trọn đường đi**, từ exporter đến dữ liệu query được ở backend, kèm static/DNS/file/Kubernetes SD, kiểm tra bằng `promtool`, lab an toàn, bảo mật, monitoring, sizing và runbook.

### Sau bài, người học cần làm được gì?

- Viết một `agent.yml` tối thiểu, chạy `prometheus --agent` và giữ đúng đường dẫn WAL.
- Khai báo `static_configs`, `dns_sd_configs`, `file_sd_configs` và `kubernetes_sd_configs` với những trường cần thiết.
- Phân biệt **target relabel**, **metric relabel** và **write relabel** qua hệ quả tới network, WAL và remote backend.
- Thiết kế `external_labels` không trộn dữ liệu cluster/tenant và không vô tình nhân đôi samples trong HA.
- Cấu hình Remote Write endpoint, TLS/token, queue shards/batches/capacity và hiểu giới hạn WAL.
- Xác minh **target được discovered → scrape thành công → đã enqueue/gửi → remote query thấy dữ liệu**.
- Phát hiện và xử lý lỗi RBAC, relabeling, quota 429, queue lag, missing metrics, duplicate series.

> **Phạm vi vận hành:** Các endpoint và tên trong ví dụ là môi trường lab giả định; không chứa thông tin đăng nhập thật. Các lệnh khởi động/reload hay thay đổi deployment chỉ thực hiện ở môi trường được cấp quyền, không thao tác trên Prometheus production đang chạy.

## 2. Agent khác Prometheus server đầy đủ như thế nào?

| Khả năng | Prometheus server mode | Prometheus Agent mode |
| --- | --- | --- |
| Scrape targets qua HTTP | Có | **Có** |
| Static/DNS/file/Kubernetes SD | Có | **Có** |
| `relabel_configs` và `metric_relabel_configs` | Có | **Có** |
| `remote_write` đến một/nhiều endpoints | Có | **Có** |
| Local query `/api/v1/query` | Có | **Không** |
| Recording rules/PromQL evaluation tại chỗ | Có | **Không** |
| Alerting rules và gửi Alertmanager tại chỗ | Có | **Không** |
| Local TSDB blocks phục vụ retention/query | Có | **Không** |
| WAL để chuyển dữ liệu và phục hồi ngắn hạn | Có, thuộc TSDB | **Có, WAL riêng của Agent** |
| Web UI xem targets, discovery, cấu hình | Có | **Có**, nhưng khả năng query bị tắt |
| Tự giải quyết long-term retention | Có giới hạn local storage | **Không**; backend quyết định retention |
| Kết nối Grafana để query **local Agent** | Có nếu ở server mode | **Không**; Grafana query backend từ xa |

**Không hiểu “Agent không có local storage” là không dùng đĩa.** Agent không lưu các compacted TSDB blocks phục vụ truy vấn, nhưng vẫn cần persistent **WAL** để đệm và phục hồi dữ liệu chưa gửi.

### Những việc Agent không thực hiện thay backend

Agent không xử lý truy vấn SLO, recording rules, alerting rules hoặc retention dài hạn. Nếu trung tâm cần `sum by(service)(rate(http_requests_total[5m]))`, một query-capable backend/ruler phải thực thi; **Agent không tính trước biểu thức ấy**.

## 3. Kiến trúc luồng scrape và gửi Remote Write

```mermaid
flowchart LR
    E["Ứng dụng / Exporter<br/>/metrics"] --> S["Agent scrape manager"]
    D["Static / DNS / file / Kubernetes SD"] --> T["Target relabeling<br/>keep/drop, nhãn"]
    T --> S
    S --> M["Metric relabeling<br/>lọc samples"]
    M --> W["Agent WAL<br/>temporary durable buffer"]
    W --> Q["Remote-write queue<br/>shards / batches / retry"]
    Q --> WR["Remote Write HTTP API"]
    WR --> B["Remote backend<br/>TSDB / ingestion"]
    B --> G["Grafana query"]
    B --> R["Remote ruler / alerts"]
```

Về mặt vận hành có **hai hướng network**:

1. **Pull vào Agent:** Agent mở kết nối HTTP/HTTPS tới exporters hoặc dùng Kubernetes API để discovery.
2. **Push ra backend:** Agent mở kết nối HTTPS tới Remote Write receiver.

Prometheus **không chuyển sang push-scrape exporter** chỉ vì bật Agent mode. Exporters vẫn expose `/metrics` và Agent vẫn chủ động gọi tới chúng.

### Ba hop phải kiểm chứng riêng

| Hop | Kiểm tra | Không đồng nghĩa |
| --- | --- | --- |
| SD → target | Discovered/active targets, labels, target URL | Scrape thành công |
| Target → WAL | `up`, scrape health, samples post relabel | Remote backend nhận đủ |
| WAL → remote backend | Remote queue, sent/failed/dropped, remote query | Dữ liệu query được ngay trên mọi frontend |

**Hệ thống có thể có targets UP tại Agent nhưng remote data bị trễ** do queue backlog, token hết hạn, receiver 429 hoặc backend chưa index dữ liệu.

## 4. Chạy Agent bằng cờ hiện hành và tách đường WAL

Tài liệu Prometheus hiện hành dùng **`--agent`** thay cho cú pháp feature flag `--enable-feature=agent` từng có ở các phiên bản 2.x cũ.

Ví dụ chạy một Agent **lab trên máy có Prometheus binary**:

```bash
prometheus \
  --agent \
  --config.file=./agent.yml \
  --storage.agent.path=./agent-data \
  --web.listen-address=127.0.0.1:9095
```

Giải thích:

- `--agent`: chọn **chế độ Agent** lúc khởi động.
- `--config.file`: tệp YAML chứa `global`, `scrape_configs` và `remote_write`.
- `--storage.agent.path`: nơi lưu **Agent WAL/state**, **không phải** TSDB server path.
- `--web.listen-address`: địa chỉ web management; ví dụ giới hạn loopback để không expose ra mạng công cộng.

**Không dùng `--storage.tsdb.path` để chọn đường WAL của Agent.** Đó là flag lưu trữ ở **server mode**.

### Cổng HTTP: đừng dựa vào suy đoán

Trang Agent mode của Prometheus mô tả web UI ở **cổng 9095**; một số dòng `--web.listen-address` trong tài liệu CLI chung có giá trị mặc định **9090**. Vì hành vi mặc định có thể khác theo mode/phiên bản, **luôn đặt explicit listen address/port** trong triển khai, và test đúng endpoint của process đang chạy.

### Về cờ Agent ở những bản cũ

Từ các bản đầu Agent từng dùng `--enable-feature=agent`. **Không trộn flag cũ với bản hiện hành theo trí nhớ**: dùng `prometheus --version` và `prometheus --help` trong môi trường đã cài để chọn cú pháp được hỗ trợ.

## 5. WAL Agent: đệm bền vững tạm thời, không phải retention dài hạn

Agent có WAL riêng để chịu gián đoạn gửi từ xa. Theo tài liệu Prometheus Agent:

- Khi gửi thành công, dữ liệu cũ có thể được loại dần thông qua quá trình truncate.
- Khi receiver không thể nhận, Agent giữ dữ liệu tạm trên WAL trong giới hạn cấu hình/disk.
- Nó không xây compacted TSDB blocks để query local, giúp giảm tài nguyên so với full server mode.
- **Không có cam kết bảo toàn remote samples vô hạn** nếu receiver down kéo dài.

Các flags Agent có trong tài liệu CLI hiện hành:

| Flag | Giá trị tham khảo hiện hành | Ý nghĩa |
| --- | --- | --- |
| `--storage.agent.path` | `data-agent/` | Thư mục WAL/state Agent |
| `--storage.agent.wal-compression` | `true` | Nén WAL |
| `--storage.agent.retention.min-time` | `5m` | Tuổi tối thiểu liên quan điều kiện truncate |
| `--storage.agent.retention.max-time` | `4h` | Tuổi tối đa trước khi buộc xóa trên một kỳ truncate |
| `--storage.agent.no-lockfile` | `false` | Cơ chế khóa thư mục dữ liệu |

**Cẩn thận về “2 giờ” và “4 giờ”:** Trang Agent overview vẫn mô tả bộ đệm khoảng **2 giờ**; trong CLI hiện hành, các mặc định min/max được công bố là **5 phút/4 giờ**. Đây là **giới hạn và lịch thực thi WAL theo phiên bản**, không phải lời hứa rằng mọi sample chưa gửi đều được bảo vệ chính xác 4 giờ. Truncate, checkpoint, tốc độ ingest, dung lượng volume và policy age/drop vẫn có thể tạo data gaps.

### Bảo toàn đường WAL

1. Cấp volume đủ lớn cho WAL theo ingest rate và outage budget.
2. Theo dõi disk free, WAL growth và remote queue lag.
3. Tránh dùng temporary filesystem dễ mất khi Pod/host bị thay.
4. Không dùng `rm -rf agent-data/wal` để xử lý queue lag.
5. Không copy dữ liệu Agent WAL vào `--storage.tsdb.path` của server rồi coi là chuyển đổi tương thích.
6. Nếu cần dữ liệu tuyệt đối không mất dù outage dài, thiết kế pipeline/receiver có độ bền và khả năng replay phù hợp — Agent mode một mình không cung cấp SLA đó.

## 6. Một file `agent.yml` tối thiểu, tự chứa

Ví dụ trong lab, có hai exporters cùng cung cấp metrics ở cổng 8080 và một receiver tương thích Remote Write:

```yaml
# agent.yml — ví dụ, thay hostnames/credentials theo môi trường lab.
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  external_labels:
    cluster: lab-hcm
    environment: staging
    agent_replica: agent-a

scrape_configs:
  - job_name: api-static
    metrics_path: /metrics
    scheme: http
    static_configs:
      - targets:
          - api-1:8080
          - api-2:8080
        labels:
          service: orders
          team: platform

  - job_name: agent-self
    scrape_interval: 30s
    static_configs:
      - targets:
          - 127.0.0.1:9095

remote_write:
  - name: metrics-central
    url: https://remote-write.example.invalid/api/v1/push
    remote_timeout: 30s
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/remote-write-token
    queue_config:
      min_shards: 1
      max_shards: 16
      capacity: 10000
      max_samples_per_send: 2000
      batch_send_deadline: 5s
```

**Đây là cấu hình minh họa, chưa thể chạy nếu không có exporters, DNS/receiver và secret thật.** Token file phải được mount từ secret manager, được phân quyền đọc, không commit trong Git và không in vào log/ticket.

### Vị trí các trường quan trọng

| Cấu hình | Đặt ở cấp nào? | Tác dụng |
| --- | --- | --- |
| `global.scrape_interval` | `global` | Mặc định chu kỳ scrape |
| `global.external_labels` | `global` | Nhãn ngoài khi gửi remote |
| `job_name` | Mỗi phần tử `scrape_configs` | Tên job logic |
| `static_configs` | `scrape_configs[]` | Danh sách targets cố định |
| `queue_config` | `remote_write[]` | Độ song song, batch và buffer của destination |
| `authorization` | `remote_write[]` | Cấp bearer credentials khi gửi |
| `remote_timeout` | `remote_write[]` | Timeout gửi request (không nằm trong queue_config) |

### Để thực sự chạy trong lab

Ngoài YAML, phải bảo đảm các network names được resolve **từ host/container chạy Agent**, receiver hỗ trợ Remote Write, có credentials hợp lệ và đường WAL có quyền ghi. Một file YAML **pass syntax không chứng minh pipeline hoạt động**.

## 7. Giải thích `scrape_configs` trước khi thêm discovery

Một job Agent có cấu trúc giống Prometheus server:

```yaml
scrape_configs:
  - job_name: api-app
    scrape_interval: 15s
    scrape_timeout: 8s
    metrics_path: /actuator/prometheus
    scheme: http
    static_configs:
      - targets:
          - spring-api:8080
```

**Ý nghĩa các trường:**

- `job_name`: nhãn `job` mặc định; cần duy nhất và ổn định trong Agent.
- `scrape_interval`: khoảng thời gian giữa các lần scrape.
- `scrape_timeout`: timeout của một lần scrape, **không được lớn hơn scrape interval**.
- `metrics_path`: đường endpoint metrics, ví dụ Spring Boot Actuator nếu được expose.
- `scheme`: `http` hoặc `https`; HTTPS cần TLS CA/trust phù hợp nếu là private service.
- `static_configs.targets`: endpoint mà Agent thực sự cần kết nối từ mạng của nó.

### Một ví dụ sai thường gặp

```yaml
scrape_interval: 15s
scrape_timeout: 30s  # SAI: timeout lớn hơn interval
```

Nếu `promtool check config --agent` từ chối file, không cố chạy rồi chờ Agent tự hiểu. Sửa theo quy tắc của Prometheus.

### Metrics path không phải Remote Write URL

`/metrics` hoặc `/actuator/prometheus` thuộc **exporter/scrape source**; `/api/v1/push` (ví dụ một số backends) thuộc **remote write ingestion API**. Không đặt `url` Remote Write bằng địa chỉ Grafana UI hoặc endpoint metrics của ứng dụng.

## 8. Static discovery: phù hợp cho số targets ít và ổn định

```yaml
scrape_configs:
  - job_name: linux-nodes
    scrape_interval: 30s
    static_configs:
      - targets:
          - node-1.internal:9100
          - node-2.internal:9100
        labels:
          env: staging
          component: os
```

Đây là ví dụ Node Exporter, với giả định mỗi host expose HTTP `:9100/metrics` và network ACL cho Agent truy cập.

**Ưu điểm:** dễ kiểm soát, không cần service discovery API. **Nhược điểm:** phải cập nhật config khi host/endpoint thay đổi, dễ để quên targets cũ hoặc IP đã được tái sử dụng.

### Khi dùng địa chỉ IP cứng

`instance` mặc định thường lấy từ `__address__` sau target relabel. Nếu host đổi IP, cùng một service có thể xuất hiện thành một time series mới tại remote backend. Muốn giữ định danh ổn định phải có **chiến lược labels rõ ràng**, tránh gộp nhầm hai replicas khác nhau vào cùng labelset.

## 9. DNS service discovery: không phải healthcheck

Agent hỗ trợ `dns_sd_configs` như server mode.

```yaml
scrape_configs:
  - job_name: dns-api
    dns_sd_configs:
      - names:
          - api-headless.apps.svc.cluster.local
        type: A
        port: 8080
    metrics_path: /metrics
    scrape_interval: 15s
```

Với `type: A`, Prometheus resolve các địa chỉ IPv4 từ bản ghi DNS được khai báo; `port: 8080` gắn vào địa chỉ targets. Tùy mô hình, có thể dùng `SRV` hoặc `AAAA` với cách đặt port riêng.

### Những hiểu nhầm cần tránh

- DNS chỉ giúp **tìm địa chỉ**, không chứng minh exporter đã trả HTTP 200.
- Nếu record trả nhiều IP, Agent có thể scrape nhiều endpoints. Kiểm tra số series thực tại remote backend.
- Headless service trong Kubernetes có thể trả Pod IPs; khi Pod thay đổi sẽ có thêm/bớt target.
- DNS cache/TTL, resolver lỗi và network policy có thể tạo discovery lag.
- Không coi một hostname có một IP cố định trong suốt vòng đời deployment.

**Quy trình xác minh:** đọc UI/Status → Service Discovery và Targets của Agent, rồi đối chiếu `up{job="dns-api"}` ở **remote query backend**, không chạy PromQL ở Agent.

## 10. File-based SD: cập nhật danh sách targets không cần viết lại job

`file_sd_configs` cho Agent theo dõi YAML/JSON files để nhận danh sách target groups:

```yaml
# Trích từ agent.yml
scrape_configs:
  - job_name: file-apps
    file_sd_configs:
      - files:
          - /etc/prometheus/targets/apps-*.yml
        refresh_interval: 1m
    scrape_interval: 30s
```

Một file phù hợp với pattern trên có thể chứa:

```yaml
# /etc/prometheus/targets/apps-team-a.yml
- targets:
    - api-a.internal:8080
    - api-b.internal:8080
  labels:
    team: a
    service: catalog

- targets:
    - worker-c.internal:9090
  labels:
    team: a
    service: worker
```

**Hai đoạn YAML là hai file logic riêng**, không được gộp thành cùng một YAML file. Bài học chỉ minh họa nội dung; không tạo file target thực trong workspace.

### Hành vi cập nhật

Prometheus file SD theo dõi thay đổi bằng file/directory watches và có fallback refresh. Một file mục tiêu được thay đổi hợp lệ có thể được đọc lại **không cần reload toàn bộ `agent.yml`**.

- Dùng **atomic write/rename** cho files khi controller cập nhật targets.
- Kiểm tra file permissions/path mount trong container.
- Không viết file dở dang khiến YAML invalid; data target group cũ có thể được giữ cho đến khi file hợp lệ.
- Đừng để thư mục file SD chứa hàng nghìn files không liên quan, gây tốn watchers.
- `file_sd` phù hợp cho inventory do bên thứ ba sinh ra khi không có SD mechanism chuyên biệt.

## 11. Kubernetes SD: chọn scope và RBAC trước khi tìm Pods

Agent chạy trong Kubernetes có thể dùng `kubernetes_sd_configs` để watch API server:

```yaml
scrape_configs:
  - job_name: kubernetes-pods
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names:
            - apps
```

`role: pod` discovery mỗi Pod và cổng container phù hợp, cung cấp các **meta labels** như:

```text
__meta_kubernetes_namespace
__meta_kubernetes_pod_name
__meta_kubernetes_pod_phase
__meta_kubernetes_pod_container_port_name
__meta_kubernetes_pod_annotation_prometheus_io_scrape
__meta_kubernetes_pod_label_app
```

**Những nhãn `__meta_*` chỉ tồn tại ở giai đoạn target relabeling.** Muốn giữ thông tin namespace/Pod/app trong metrics ở remote backend phải copy sang nhãn bình thường như `namespace`, `pod`, `app`.

### RBAC theo nguyên tắc ít quyền nhất

Với discovery chỉ namespace `apps` và `role: pod`, ServiceAccount Agent phải có quyền **list/watch Pods** trong namespace ấy. Không cấp `cluster-admin` chỉ để scrape metrics.

Ví dụ các Kubernetes resources ở **môi trường thử nghiệm có namespace `apps` và `monitoring`**:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: prometheus-agent
  namespace: monitoring
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: prometheus-agent-discover-pods
  namespace: apps
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: prometheus-agent-discover-pods
  namespace: apps
subjects:
  - kind: ServiceAccount
    name: prometheus-agent
    namespace: monitoring
roleRef:
  kind: Role
  name: prometheus-agent-discover-pods
  apiGroup: rbac.authorization.k8s.io
```

Khi Agent dùng service account trong cluster, Kubernetes client có thể sử dụng token/CA được mount mặc định để discovery. Nếu cluster tắt token automount, dùng identity provider/mount đã được phê duyệt theo chính sách.

**Đừng coi RBAC đủ là scrape chắc thành công:** ngoài quyền API, Agent còn cần **network access từ Pod Agent tới cổng metrics của Pod ứng dụng**, và exporter phải trả dữ liệu hợp lệ.

## 12. Kubernetes Pod annotation và relabel chọn đúng endpoints

Một quy ước triển khai phổ biến là Pod annotation:

```yaml
# Trích pod metadata + container port; không phải Pod manifest hoàn chỉnh.
metadata:
  annotations:
    prometheus.io/scrape: "true"
spec:
  containers:
    - name: api
      image: example.invalid/your-api:PINNED_TAG
      ports:
        - name: metrics
          containerPort: 8080
```

Khai báo Agent discovery và relabel:

```yaml
scrape_configs:
  - job_name: kubernetes-pods
    scrape_interval: 15s
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names: ["apps"]
    relabel_configs:
      # Chỉ giữ Pods yêu cầu scrape.
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        action: keep
        regex: "true"

      # Tránh scrape Pod chưa Running; tùy lifecycle có thể cần policy khác.
      - source_labels: [__meta_kubernetes_pod_phase]
        action: keep
        regex: Running

      # Chỉ chọn cổng container đặt tên metrics.
      - source_labels: [__meta_kubernetes_pod_container_port_name]
        action: keep
        regex: metrics

      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
      - source_labels: [__meta_kubernetes_pod_name]
        target_label: pod
      - source_labels: [__meta_kubernetes_pod_label_app]
        target_label: app
```

**Giả định rõ:** metrics nằm trên **cổng container có tên `metrics`**, tại đường `/metrics`, HTTP không cần xác thực nội bộ. Với Spring Boot Actuator ở `/actuator/prometheus`, bạn phải đặt `metrics_path` tương ứng hoặc relabel `__metrics_path__` theo metadata hợp lệ. Nếu container không khai báo port có tên `metrics`, target sẽ bị drop — đó là ý đồ của policy, không phải lỗi Agent.

### Không copy tất cả Pod labels vào metrics

Một Pod có thể có các nhãn thay đổi liên tục như deployment hash, rollout ID hoặc dynamic annotation. Copy tất cả labels tạo nhiều series và remote ingestion cost, thậm chí lộ thông tin nội bộ. Chỉ giữ các nhãn có **hợp đồng ổn định**: cluster, namespace, service, pod nếu cần, team, environment.

## 13. Thứ tự ba lớp relabeling: target, metric và remote write

```mermaid
flowchart TD
    SD["Service discovery tạo candidate targets<br/>__meta_* / __address__"] --> TR["relabel_configs<br/>target keep/drop/rename"]
    TR --> SC["HTTP scrape /metrics"]
    SC --> MR["metric_relabel_configs<br/>drop/keep individual metrics"]
    MR --> WAL["Agent WAL append<br/>đã chấp nhận sample"]
    WAL --> EL["external_labels<br/>khi giao tiếp remote"]
    EL --> WR["write_relabel_configs<br/>lọc samples cho từng destination"]
    WR --> RQ["remote_write queue / receiver"]
```

| Bộ cấu hình | Được áp dụng khi nào? | Có thể làm gì? | Hệ quả |
| --- | --- | --- | --- |
| `relabel_configs` | Trước scrape, trên **target labels** | Drop toàn target, đổi `__address__`/job, copy SD meta labels | Có thể tiết kiệm cả network scrape |
| `metric_relabel_configs` | Sau scrape, trước ingest | Drop series/metrics không cần | Không ghi những samples bị drop vào Agent WAL |
| `write_relabel_configs` | Sau ingest, trước remote send của **từng destination** | Giảm outbound, route metrics theo labels | Agent đã phải scrape/ingest metric đó |

**Cảnh báo quan trọng:** `metric_relabel_configs` không áp dụng cho những time series tự sinh như `up`. Nếu bạn muốn bỏ toàn bộ target, dùng target relabel; nếu chỉ muốn bỏ metric `process_*` khỏi remote backend, dùng write relabel nhưng `up` và source scrape vẫn cần được giám sát.

## 14. Ví dụ target relabel: giữ targets theo team và port

```yaml
scrape_configs:
  - job_name: prod-nodes
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names: ["apps"]
    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_label_team]
        regex: platform
        action: keep
      - source_labels: [__meta_kubernetes_pod_container_port_name]
        regex: metrics
        action: keep
      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
      - source_labels: [__meta_kubernetes_pod_name]
        target_label: pod
```

Tác dụng: Agent chỉ scrape targets thuộc team `platform` theo policy. **Không phải remote write filter**; những targets khác không được scrape và sẽ không sinh `up` cho job này.

### Vì sao đặt `keep` trước mapping labels?

Điều kiện `keep` sớm giúp giảm phần tiếp theo phải xử lý và làm policy dễ đọc. Tuy nhiên thứ tự toàn bộ relabel steps có thể ảnh hưởng kết quả; ví dụ một `replace` đổi nhãn trước điều kiện `keep` có thể làm target bị loại khác với kỳ vọng. Thử trên staging hoặc chạy `promtool check service-discovery`.

## 15. Ví dụ metric relabel: giảm WAL cardinality thật sự

Giả sử exporter lộ metrics động không thiết yếu:

```text
http_requests_total{service="orders",route="/orders/123456"}
http_requests_total{service="orders",route="/orders/987654"}
```

Tốt nhất sửa instrumentation để label `route` sử dụng **template**, ví dụ `/orders/{id}`. Nếu cần emergency mitigation, có thể drop metrics high-cardinality trước ingest theo contract:

```yaml
scrape_configs:
  - job_name: api
    static_configs:
      - targets: ["api-1:8080"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: "debug_request_id_total"
        action: drop
```

**Đây chỉ là một ví dụ tên metric; không dùng quy tắc drop toàn bộ `http_requests_total` nếu nó là SLI cần cho alerts.**

### Giới hạn tác dụng

Metric relabel vẫn chạy **sau khi scrape và parse response**, nên không làm response exporter nhỏ hơn hay giảm network transfer của chính lần scrape ấy. Nó giảm số samples Agent append vào WAL và phải gửi remote. Nếu body quá lớn, cần xử lý instrumentation/exporter hoặc `sample_limit`/`body_size_limit` phù hợp.

## 16. Ví dụ write relabel: chỉ gửi metric cần cho backend A

```yaml
remote_write:
  - name: metrics-primary
    url: https://remote-primary.example.invalid/api/v1/push
    write_relabel_configs:
      - source_labels: [__name__]
        action: drop
        regex: "go_.*|process_.*"
```

Đây là **bộ lọc minh họa**, không nên copy vào production vì có thể loại bỏ metrics dùng cho meta-monitoring.

**Hệ quả:** Agent vẫn scrape và có thể ghi metrics này vào WAL; việc drop chỉ tác động **đường remote destination đang cấu hình**. Nếu có destination B mà không drop, B vẫn nhận theo policy B. Không coi write relabel như cách sửa quá tải WAL/disk từ cardinality.

### Nhãn ngoài trước write relabel

Trong Prometheus, `external_labels` được gắn khi giao tiếp bên ngoài nếu sample chưa có label tương ứng; `write_relabel_configs` chạy **sau external labels**. Vì vậy có thể filter theo `cluster`/`environment` đã thêm. Nhưng đừng ghi đè một nhãn `cluster` mà exporter đã gắn theo cách không mong muốn rồi dựa vào filter mù.

## 17. Chọn `external_labels` để dữ liệu không trộn cluster/region

Một Agent ở cụm HCM và một Agent ở cụm Hà Nội có thể scrape các series trùng `job/instance` (ví dụ các IP private giống nhau). Nếu gửi chung remote backend mà không có nhãn phân biệt, hai chuỗi khác nguồn có thể bị ghi đè, va chạm hoặc bị backend từ chối do sample order.

```yaml
global:
  external_labels:
    cluster: prod-hcm
    region: ap-southeast-1
    environment: production
    agent_replica: agent-a
```

Nhãn minh họa `region` phải phản ánh **đúng topology thực**, không copy `ap-southeast-1` như một fact về cluster. Để đồng nhất giữa nhiều Agents, công ty cần một quy tắc định danh cluster/tenant và owner.

### Identity nào nên bền vững?

| Label | Vai trò | Chú ý |
| --- | --- | --- |
| `cluster` | Phân biệt Kubernetes clusters | Bắt buộc nhất quán khi scrape từ nhiều clusters |
| `namespace` | Kubernetes namespace | Lấy từ SD meta label, giữ đúng namespace thực |
| `service` | Tên logic ứng dụng | Hạn chế nhầm instance/pod name với service |
| `instance` | Một target scrape cụ thể | Phải tránh collisions |
| `agent_replica` | Phân biệt sender HA | Chỉ dùng nếu backend/dedup hiểu ý nghĩa |
| `tenant` | Phân tách dữ liệu khách hàng | Phải thực thi auth/authorization ở backend, không chỉ nhãn |

**Một nhãn `tenant="a"` không phải cơ chế bảo mật.** Multi-tenancy cần token/header và kiểm soát tenant ở receiver/backend; dữ liệu đã đi sai tenant không thể sửa bằng query labels.

## 18. Hai `remote_write` destinations: policy khác nhau theo nhu cầu

```yaml
remote_write:
  - name: metrics-central
    url: https://remote-central.example.invalid/api/v1/push
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/central-token
    queue_config:
      max_shards: 32
      capacity: 10000
      max_samples_per_send: 2000

  - name: metrics-audit
    url: https://remote-audit.example.invalid/api/v1/push
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/audit-token
    write_relabel_configs:
      # Chỉ chuyển metric được duyệt cho kho audit (minh họa).
      - source_labels: [__name__]
        regex: "audit_events_total|slo_requests_total"
        action: keep
    queue_config:
      max_shards: 8
      capacity: 6000
      max_samples_per_send: 1000
```

**Remote destinations có queues, retries, metrics và SLO riêng.** Một đích có thể lỗi 429, đích kia vẫn hoạt động; đừng gộp `sum(samples_failed_total)` của cả hai rồi không biết hệ thống nào bị ảnh hưởng.

### Một hệ quả vận hành

Hai remote write entries không tạo một **distributed transaction**: một receiver có thể nhận thành công và receiver khác vẫn backlog. Đừng hứa hai kho có dữ liệu giống hệt ở cùng timestamp trong lúc xảy ra network partition.

## 19. Remote Write receiver thực sự là hệ thống nào?

`remote_write.url` phải trỏ tới một **ingestion endpoint hỗ trợ Prometheus Remote Write protocol**:

- Một metrics backend có Remote Write receiver (ví dụ hệ thống tương thích Mimir, Cortex, Thanos Receive hoặc managed provider).
- Một Prometheus **server mode** khác, nếu đã bật receiver HTTP theo phiên bản/cờ `--web.enable-remote-write-receiver` và đã đánh giá giới hạn scale/bảo mật.
- Một gateway/ingester được vendor tài liệu hóa là chấp nhận Remote Write.

**Grafana UI thông thường không phải Remote Write receiver.** Grafana chủ yếu query data source; không đặt `remote_write.url: http://grafana:3000` rồi kỳ vọng nhận Prometheus samples.

### Các dạng URL dễ nhầm

```text
GET  http://exporter:9100/metrics             # Nguồn để scrape
POST https://backend.example.invalid/...       # Remote Write receiver
GET  https://backend-query.example.invalid/... # Query API dùng bởi Grafana
```

Receiver URL **không bắt buộc luôn là `/api/v1/push`**. Mỗi vendor/tenant có hostname/path khác. Phải dùng chính xác URL được nhà cung cấp ghi nhận.

## 20. Remote Write protocol 1.0 và 2.0: xác minh khả năng tương thích

Prometheus mới hỗ trợ lựa chọn protobuf message:

```yaml
remote_write:
  - name: metrics-central
    url: https://remote-write.example.invalid/api/v1/push
    # Mặc định phổ biến, cần receiver tương thích Remote Write 1.0.
    protobuf_message: prometheus.WriteRequest
```

Khi **cả sender và receiver** hỗ trợ Remote Write 2.0 và đã test:

```yaml
remote_write:
  - name: metrics-central
    url: https://remote-write.example.invalid/api/v1/push
    protobuf_message: io.prometheus.write.v2.Request
```

**Đây là hai phương án thay thế**, không dùng đồng thời gửi toàn bộ samples tới cùng receiver nếu không có thiết kế tránh duplicate.

| Vấn đề | RW 1.0 | RW 2.0 |
| --- | --- | --- |
| Protobuf | `prometheus.WriteRequest` | `io.prometheus.write.v2.Request` |
| Metadata/histogram/exemplar | Phụ thuộc cấu hình/khả năng tương thích | Message mới có hỗ trợ trực tiếp phong phú hơn |
| Tương thích receiver | Phổ biến rộng | Phải xác nhận đúng version/provider |
| Body bytes và queue cost | Phụ thuộc samples/labels | Có thể khác do encoding/metadata |

**Thay đổi `protobuf_message` không phải tuning đơn giản.** Cần smoke test receiver response, histogram/exemplar correctness và remote query end-to-end.

## 21. Cấu hình xác thực, TLS và quyền của Agent

```yaml
remote_write:
  - name: central-secure
    url: https://remote-write.example.invalid/api/v1/push
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/rw-token
    tls_config:
      ca_file: /etc/prometheus/certs/remote-ca.pem
      server_name: remote-write.example.invalid
```

**Lưu ý:**

1. Không để token trực tiếp trong code samples, ConfigMap, logs, dashboard annotation hoặc URL query parameters.
2. Mount từ Kubernetes Secret/secret manager và dùng filesystem permissions thích hợp.
3. TLS phải xác thực hostname/CA thực; không dùng `insecure_skip_verify: true` như giải pháp production.
4. Token nên có quyền **ingest đúng tenant/scope**, không cấp admin.
5. Rotation secrets phải có cơ chế Agent nhận lại credentials theo hành vi phiên bản hoặc rollout/reload có kiểm soát.
6. Outbound network policy nên chỉ cho Agent đến receiver được phép, Kubernetes API/DNS và các exporters cần scrape.

### Bảo vệ cả web UI

Agent web cung cấp **target URLs, service discovery metadata và cấu hình có thể chứa chi tiết hạ tầng**. Không public port 9095 lên Internet. Dùng bind loopback trong lab hoặc network policies/Ingress auth/TLS phù hợp khi cần quản trị từ xa.

## 22. Queue: shards, batch và capacity với mặc định tham khảo

Agent dùng cơ chế Remote Write queue manager tương tự server mode. Các mặc định được tài liệu Prometheus hiện hành mô tả:

| Tham số `queue_config` | Mặc định tham khảo | Điều khiển |
| --- | ---: | --- |
| `min_shards` | `1` | Số shards tối thiểu |
| `max_shards` | `50` | Trần concurrent send shards |
| `capacity` | `10000` | Buffer **samples trên mỗi shard** |
| `max_samples_per_send` | `2000` | Số samples tối đa mỗi HTTP batch |
| `batch_send_deadline` | `5s` | Flush batch khi chưa đầy |
| `min_backoff` | `30ms` | Retry delay ban đầu |
| `max_backoff` | `5s` | Trần backoff |
| `retry_on_http_429` | `false` | Retry HTTP 429 nếu bật |

Các giá trị này có thể khác theo phiên bản và thay đổi theo thời gian; kiểm tra `prometheus --help`/configuration reference trước khi rollout.

### Quan hệ sizing

Giả sử:

```text
Samples cần remote write = 40.000/s
Batch 2.000 samples/request
Request duration trung bình = 0,25s
=> một shard nếu batches đầy có thể xử lý ~8.000 samples/s
=> cần ít nhất 5 shards trong mô hình đơn giản
=> thêm margin 1,5× => thử khoảng 8 shards (ceil(5×1,5))
```

Đây là **công thức planning sơ bộ**, không phải thuật toán nội bộ autoscaler; nếu receiver bị 429, tăng shards có thể chỉ làm tình hình tệ hơn.

### Tỷ lệ capacity/batch

Prometheus thường gợi ý `capacity` khoảng **3–10× `max_samples_per_send`**. Khi batch=2000, capacity 10000 là 5×. Tăng cả capacity và max shards làm **RAM slots tiềm năng nhân lên**, không làm dữ liệu WAL bền vững lâu hơn.

## 23. Backpressure: receiver chậm sẽ ảnh hưởng gì?

```mermaid
flowchart TD
  A["Agent scrape 40k samples/s"] --> B["Agent WAL nhận dữ liệu"]
  B --> C["Shard queues / requests"]
  C --> D{"Receiver gửi đủ nhanh?"}
  D -->|Có| E["Backlog ổn định / giảm"]
  D -->|Không| F["Queue đầy / WAL reader bị chặn"]
  F --> G["WAL backlog tăng"]
  G --> H["Quá tuổi/đĩa đầy/truncate -> data loss risk"]
```

Nếu receiver chỉ có capacity 30.000 samples/s trong khi Agent liên tục gửi đầu vào 40.000/s:

\[
R_{\mathrm{backlog}}=40000-30000=10000\ \mathrm{samples/s}.
\]

Sau một giờ, theo giả định không drop trước:

\[
B=10000\times3600=36\,000\,000\ \mathrm{samples}.
\]

**Không tăng `capacity` đến 36 triệu mà cho rằng đã có durability 1 giờ**. RAM queue sẽ gây áp lực memory; khả năng recovery thực phụ thuộc WAL, truncate/retention, disk, receiver và chính sách dữ liệu cũ.

## 24. Hai Agent replicas: HA không tự giải quyết duplicate scrape

```text
Agent A (cluster=prod, agent_replica=a) -> scrape api-1
Agent B (cluster=prod, agent_replica=b) -> scrape api-1
                         |
                         v
                 cùng remote backend
```

Nếu cả hai Agent scrape **cùng một target**, có thể tạo hai luồng dữ liệu:

- Nếu cùng bộ labels/identity và timestamps chênh lệch, backend có thể nhận duplicate/series conflicts theo policy.
- Nếu khác `agent_replica` label, backend có thể lưu **hai series** cần cơ chế HA dedup ở query/ingest path.
- Một số backends hỗ trợ HA tracker/replica labels nhưng **không tự động** bật chỉ vì thấy hai agents.

### Phân biệt HA với horizontal sharding

| Cách chạy | Lợi ích | Trách nhiệm |
| --- | --- | --- |
| **Hai Agent HA** scrape cùng targets | Chống mất một Agent | Dedup, cost ×2, label identity |
| **Hai Agent chia targets** | Giảm tải mỗi Agent | Phân vùng target ổn định, không bỏ sót |
| **HA + sharding** | Vừa chia tải vừa dự phòng | Topology, ownership và failover phức tạp |

**Không mở thêm replicas của Deployment như autoscale web ứng dụng** rồi mặc định metrics vẫn đúng. Trước khi scale Agent, thiết kế **shard partition và HA replica labels**.

## 25. Chia targets bằng `hashmod` theo một khóa ổn định

Một cách minh họa **chia 2 nhóm target** bằng target relabel:

```yaml
scrape_configs:
  - job_name: partitioned-apps
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names: ["apps"]
    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        regex: "true"
        action: keep

      - source_labels: [job, __address__]
        separator: ";"
        modulus: 2
        target_label: __tmp_shard
        action: hashmod

      # Agent thuộc partition 0.
      - source_labels: [__tmp_shard]
        regex: "0"
        action: keep
```

**Agent partition 1** dùng **cùng source labels/modulus** nhưng `regex: "1"` ở bước cuối. Cần kiểm tra target list của cả hai và đảm bảo:

- Mỗi target thuộc đúng **một** partition trong cấu hình không có HA.
- Khi số partitions tăng từ 2 lên 3, hashmod sẽ phân lại phần lớn targets, có thể tạo churn/discontinuity.
- `job + __address__` thay đổi khi Pod IP đổi; việc rebalance theo IP là bình thường trong ví dụ nhưng cần design ổn định nếu mục tiêu khác.
- Không để cả các Agent cùng dùng `regex: "0"` rồi gọi đó là sharding.

**Hashmod là phép chia targets trước scrape**, không chia series theo label khi remote write. Nếu cần sharding/HA ở quy mô lớn, đánh giá công cụ Operator có cơ chế shard planner rõ hơn.

## 26. Kubernetes Deployment skeleton: Agent và PersistentVolume

Ví dụ **rút gọn** cho một Agent ở namespace `monitoring`. Cần có ConfigMap `agent-config` chứa `agent.yml`, Secret `rw-credentials` chứa key `remote-write-token` và PVC `agent-wal-pvc` được tạo trong môi trường lab.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: prometheus-agent
  namespace: monitoring
spec:
  replicas: 1
  # Với PVC chỉ cho một writer và không có HA, tránh hai Pods cùng dùng WAL.
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: prometheus-agent
  template:
    metadata:
      labels:
        app: prometheus-agent
    spec:
      serviceAccountName: prometheus-agent
      containers:
        - name: prometheus
          image: prom/prometheus:YOUR_PINNED_VERSION
          args:
            - --agent
            - --config.file=/etc/prometheus/agent.yml
            - --storage.agent.path=/prometheus-agent
            - --web.listen-address=0.0.0.0:9095
          ports:
            - name: web
              containerPort: 9095
          startupProbe:
            httpGet:
              path: /-/ready
              port: web
            periodSeconds: 5
            failureThreshold: 30
          livenessProbe:
            httpGet:
              path: /-/healthy
              port: web
            periodSeconds: 10
            timeoutSeconds: 3
          readinessProbe:
            httpGet:
              path: /-/ready
              port: web
            periodSeconds: 5
            timeoutSeconds: 3
          volumeMounts:
            - name: agent-config
              mountPath: /etc/prometheus
              readOnly: true
            - name: agent-wal
              mountPath: /prometheus-agent
            - name: rw-credentials
              mountPath: /etc/prometheus/secrets
              readOnly: true
      volumes:
        - name: agent-config
          configMap:
            name: agent-config
        - name: agent-wal
          persistentVolumeClaim:
            claimName: agent-wal-pvc
        - name: rw-credentials
          secret:
            secretName: rw-credentials
```

### Vì sao là skeleton, chưa phải production manifest?

1. Chưa có `resources.requests/limits`, securityContext, network policies, PodDisruptionBudget, pod placement hay PVC/StorageClass phù hợp.
2. `YOUR_PINNED_VERSION` phải thay bằng tag/digest đã kiểm thử; không sử dụng image không pin cho production.
3. `Recreate` với một replica tránh tranh chấp WAL nhưng có **khoảng downtime scrape khi rollout**.
4. Nếu muốn HA/zero downtime cần nhiều Agents có WAL **riêng biệt**, target partition/dedup và rollout policy rõ.
5. ConfigMap reload và token mount phải được xác minh theo cơ chế Operator/controller, không chỉ kỳ vọng Pod tự reload mọi nội dung.
6. Port bind `0.0.0.0` trong Pod yêu cầu **NetworkPolicy** hạn chế truy cập web management.

**Agent chạy trong Pod không tự được cấp quyền đọc mọi namespaces**. Cấu hình ở mục 11 chỉ cho phép watch Pods namespace `apps`; SD thêm namespace khác cần cấp RBAC tương ứng.

## 27. Prometheus Operator có `PrometheusAgent` CRD riêng

Khi dùng Prometheus Operator, thay vì tự quản lý `prometheus --agent` và ConfigMap, có thể dùng **`PrometheusAgent` Custom Resource** nếu Operator version đã triển khai hỗ trợ.

Ví dụ minh họa **các selectors**, không phải đầy đủ CRD:

```yaml
spec:
  serviceMonitorSelector:
    matchLabels:
      team: platform
  podMonitorSelector:
    matchLabels:
      team: platform
  scrapeConfigSelector:
    matchLabels:
      monitoring: agents
```

Các CRDs `ServiceMonitor`, `PodMonitor` và `ScrapeConfig` được Operator biên dịch thành scrape configs. Không đồng nhất **PrometheusAgent CRD** với một `Prometheus` CRD bật flag mà chưa đọc version/Operator docs.

### Mối liên hệ với bài này

| Khái niệm Agent cơ sở | Operator equivalent ở mức ý tưởng |
| --- | --- |
| `scrape_configs` | `ServiceMonitor` / `PodMonitor` / `ScrapeConfig` |
| Service discovery | Operator tạo jobs và SD config |
| Remote write | Cấu hình remoteWrite trên `PrometheusAgent` spec |
| Agent storage | WAL volume/retention theo Agent resource |
| Label/relabel | CRD relabelings, external labels, selectors |

**Không copy một đoạn `scrape_configs` trực tiếp vào `PrometheusAgent.spec`**: schema CRD khác YAML Prometheus gốc. Kiểm tra Operator docs, CRD schema và generated config theo đúng version.

## 28. Kiểm tra cấu hình đúng chế độ bằng `promtool`

Promtool có tùy chọn **`--agent`** khi validate:

```bash
promtool check config --agent ./agent.yml
```

Điều này quan trọng hơn `promtool check config` thông thường khi cần kiểm tra cấu hình **phù hợp chế độ Agent**. Có thể kiểm tra thêm syntax/flag version:

```bash
prometheus --version
prometheus --help
promtool check config --help
```

### Không nhầm với runtime tests

`promtool check config --agent` chứng minh tệp hợp lệ ở mức config/schema, không chứng minh:

- Kubernetes API token có quyền watch Pods.
- Agent có DNS/network tới exporters.
- Credentials Remote Write còn hiệu lực.
- Receiver có đúng path/protobuf/tenant.
- Dữ liệu thực đã đến remote backend và query được.

**Cấu hình hợp lệ chỉ là bước đầu.** Cần quan sát actual discovery/scrapes và remote backend.

## 29. Test service discovery và relabel trước khi rollout

Promtool có lệnh:

```bash
promtool check service-discovery ./agent.yml kubernetes-pods
```

Đây là công cụ hữu ích để xem targets và relabel output trong môi trường có đủ quyền API/network. Với `file_sd`, có thể kiểm tra:

```bash
promtool check service-discovery ./agent.yml file-apps
```

### Những điều phải đối chiếu

- Tổng số **discovered candidates** và số targets còn lại sau relabel.
- `__address__`, `__scheme__` và `__metrics_path__` sau relabel.
- Nhãn đầu ra `job`, `instance`, `namespace`, `pod` và `service` có ổn định?
- Vì sao targets bị drop — annotation sai, tên port sai, Pod phase chưa Running?
- Target có thuộc **đúng Agent shard/namespace** hay đang bị scrape trùng?

**Không thực thi service discovery check trên cluster không được ủy quyền**, vì nó có thể gọi API server và đọc metadata của Pods, dù không sửa tài nguyên. Với file SD, đường dẫn tài liệu phải được mount đúng môi trường chạy command.

## 30. Quan sát health của Agent: query API bị tắt không có nghĩa process chết

Agent web cung cấp những công cụ kiểm tra hữu ích:

```bash
# Các request đọc, trên địa chỉ loopback lab đã cấu hình.
curl -i 'http://127.0.0.1:9095/-/healthy'
curl -i 'http://127.0.0.1:9095/-/ready'
curl -fsS 'http://127.0.0.1:9095/metrics'
curl -fsS 'http://127.0.0.1:9095/api/v1/targets'
```

Các endpoints **read-only** này giúp đánh giá process, target discovery/scrape và self-metrics. Agent overview xác nhận web UI của Agent còn hiển thị cấu hình, targets và service discovery nhưng **không có query capability**.

### Một yêu cầu không nên dùng để test Agent

```bash
# Không phải một bài test thành công của Agent:
curl -G 'http://127.0.0.1:9095/api/v1/query' \
  --data-urlencode 'query=up'
```

Endpoint PromQL bị vô hiệu trong Agent mode; **không kết luận Agent hỏng vì không query được `up` cục bộ**. Muốn hỏi `up{job="api-static"}`, gọi **backend** đã nhận Remote Write.

### Health/readiness không kiểm chứng receiver

`/-/healthy=200` hay `/-/ready=200` cho thấy web/process ở trạng thái phù hợp; chúng không xác nhận **mọi target scrape thành công** hoặc **mọi remote destination đã ACK**. Phải theo dõi queue và remote query end-to-end.

## 31. Từ `/api/v1/targets` tới dữ liệu thực ở backend

Một chuỗi xác minh:

```text
(1) Agent UI / Service Discovery
    -> target api-1:8080 xuất hiện

(2) Agent Targets endpoint
    -> target active, last scrape healthy

(3) Agent /metrics
    -> scrape/remote-write counters tăng hợp lý

(4) Receiver ingest metrics / HTTP status
    -> requests accepted, không 401/429/5xx kéo dài

(5) Remote PromQL query
    -> up{job="api-static",cluster="lab-hcm"} có sample mới
```

### Ví dụ PromQL phải chạy trên hệ thống query được

```promql
up{job="api-static",cluster="lab-hcm"}

scrape_duration_seconds{job="api-static",cluster="lab-hcm"}

scrape_samples_post_metric_relabeling{job="api-static",cluster="lab-hcm"}
```

Nếu không có dữ liệu, kiểm tra từng hop: discovery, scrape, metric relabel, WAL, write relabel, queue, receiver, tenant và backend query visibility. **Không chuyển sang debug Grafana panel trước khi xác minh raw PromQL ở backend**.

## 32. Self-metrics cần theo dõi khi Agent không query cục bộ

Agent expose `/metrics`, gồm metrics quá trình scrape, service discovery, Remote Write và runtime (tùy phiên bản). **Để dùng PromQL với các self-metrics, cần có một hệ thống query được scrape Agent hoặc Agent tự scrape `agent-self` rồi gửi chúng thành công tới backend.**

| Metric / nhóm metric | Câu hỏi |
| --- | --- |
| `prometheus_target_interval_length_seconds` | Scrape intervals thực tế có bị trễ không? |
| `prometheus_target_scrapes_exceeded_sample_limit_total` | Targets vượt sample limit? |
| `prometheus_sd_discovered_targets` | Có bao nhiêu targets từ SD, theo implementation/version? |
| `prometheus_remote_storage_samples_pending` | Có bao nhiêu samples đang đợi trong queues? |
| `prometheus_remote_storage_samples_total` | Tốc độ samples được sender ghi nhận đã gửi? |
| `prometheus_remote_storage_samples_retried_total` | Requests/samples phải retry nhiều không? |
| `prometheus_remote_storage_samples_failed_total` | Có samples gửi thất bại không recoverable? |
| `prometheus_remote_storage_samples_dropped_total` | Có samples bị loại theo policy/age? |
| `prometheus_remote_storage_shards` | Bao nhiêu send workers đang chạy? |
| `prometheus_remote_storage_shards_desired` | Autoscaler muốn bao nhiêu shards? |
| `prometheus_remote_storage_queue_highest_timestamp_seconds` | Timestamp mới nhất đã enqueue? |
| `prometheus_remote_storage_queue_highest_sent_timestamp_seconds` | Timestamp mới nhất đã gửi? |
| `process_resident_memory_bytes` | Agent process RSS, áp lực RAM? |
| Container/PVC/host disk metrics | Agent WAL volume còn chỗ không? |

**Metrics có thể đổi tên, đổi labels hoặc chưa tồn tại theo phiên bản.** Kiểm tra `/metrics` thực tế trước khi lập dashboards. Một query rỗng có thể nghĩa metric không được expose, không phải chắc chắn bằng 0.

### Nơi chạy các PromQL dưới đây

Tất cả các truy vấn trong các mục tiếp theo phải chạy ở **remote query backend** hoặc một **Prometheus giám sát Agent độc lập**. Không gửi chúng tới `/api/v1/query` của Agent.

## 33. Theo dõi độ trễ và backlog Remote Write

```promql
# Độ đầy queue theo destination.
prometheus_remote_storage_samples_pending

# Shards hiện tại và desired.
prometheus_remote_storage_shards
prometheus_remote_storage_shards_desired
prometheus_remote_storage_shards_max

# Tốc độ float samples được gửi.
rate(prometheus_remote_storage_samples_total[5m])

# Lỗi gửi trong 15 phút.
increase(prometheus_remote_storage_samples_failed_total[15m])
increase(prometheus_remote_storage_samples_retried_total[15m])

# Bị drop theo policy.
sum by (remote_name, reason) (
  increase(prometheus_remote_storage_samples_dropped_total[15m])
)
```

### Diễn giải đúng về lag

```promql
time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds

time() - prometheus_remote_storage_queue_highest_timestamp_seconds
```

**Cảnh báo:** các gauges có thể bằng 0 khi chưa gửi samples; `time()-0` lúc đó tạo số giây khổng lồ vô nghĩa. Nếu WAL reader ngừng tiến, cả enqueue timestamp lẫn sent timestamp có thể đứng yên, trong khi difference giữa hai timestamp gần bằng 0. Hãy so với **`time()`**, last scrape, source cadence và counter errors.

### Khi Agent remote_write chết, Agent self-monitoring cũng có thể biến mất

Agent tự scrape `/metrics` rồi gửi qua chính một Remote Write destination gặp lỗi sẽ không giúp backend quan sát **metric mới** trong lúc outage. Cần hệ thống **độc lập** scrape Agent hoặc monitor từ host/Kubernetes và receiver.

## 34. So sánh samples scrape với samples gửi: không bắt buộc bằng nhau

```promql
# Số samples đã scrape và còn sau metric relabel mỗi target.
scrape_samples_scraped{job="api-static"}
scrape_samples_post_metric_relabeling{job="api-static"}

# Remote float samples/s đã gửi, từng destination.
rate(prometheus_remote_storage_samples_total[5m])
```

Vì sao hai bên khác?

1. `metric_relabel_configs` có thể drop một số samples trước Agent WAL.
2. `write_relabel_configs` có thể lọc tiếp trước gửi từng destination.
3. Remote queue có thể backlog (send rate thấp hơn ingest) hoặc catch-up (send rate cao hơn ingest).
4. Agent còn tự scrape `/metrics`, tạo thêm samples.
5. Native histograms/exemplars có thể được đếm bằng counters khác float samples.
6. Counter metrics về scrape là **từng lần scrape của target**, còn remote rate là **mỗi giây**, cần đúng đơn vị.

**Không dùng `sum(scrape_samples_scraped)` làm “samples/s local ingest”** nếu chưa tính intervals, failures, relabel filters và sample types.

## 35. Runbook A: Agent không thấy Kubernetes targets

**Triệu chứng:** Agent UI/`/api/v1/targets` không có target cho `kubernetes-pods`.

1. Xác minh `--agent` và đúng `--config.file` đang chạy; không nhìn nhầm một Pod khác.
2. Mở **Service Discovery**: có discovered candidates hay không?
3. Xác minh ServiceAccount `prometheus-agent`, token mount và quyền `list/watch pods` đúng namespace.
4. Kiểm tra namespace selector có chọn `apps` trong cluster hiện tại không.
5. Xem `relabel_configs`: Pod annotation `prometheus.io/scrape` có phải chuỗi `"true"`?
6. Container có khai báo **port name `metrics`** phù hợp?
7. Pod có ở phase `Running` khi policy `keep` yêu cầu không?
8. Đối chiếu labels gốc `__meta_kubernetes_*` trước/sau relabel.
9. Thử `promtool check service-discovery` trong lab/identity được cấp phép.
10. Sau khi target xuất hiện, tiếp tục kiểm tra **scrape health**, không kết luận chỉ nhờ discovery.

### Kiểm tra quyền Kubernetes khi được phép

```bash
# Cần quyền impersonation thích hợp; nếu không được cấp,
# kiểm tra bằng identity ServiceAccount theo workflow của platform team.
kubectl auth can-i list pods \
  --as=system:serviceaccount:monitoring:prometheus-agent \
  -n apps
```

Không yêu cầu `cluster-admin` để “fix nhanh”. Chỉ cấp đúng quyền discovery ở namespace/scope cần thiết.

## 36. Runbook B: targets discovered nhưng `up=0` ở backend

**Tình huống:** Agent đã thấy target `api-1:8080`, remote query `up{job="api-static"}=0`.

| Dấu hiệu | Nguyên nhân có thể | Kiểm tra |
| --- | --- | --- |
| Connection refused | Exporter chưa listen/port sai | Target URL, Pod ports, service logs |
| Timeout | NetworkPolicy/firewall/DNS/CPU | Đường Agent → target, timeout |
| HTTP 401/403 | Metrics endpoint có auth | Credentials, authorization policies |
| HTTP 404 | `metrics_path` sai | `/metrics` vs `/actuator/prometheus` |
| TLS handshake error | CA/hostname cert mismatch | TLS config, chain và SAN |
| Sample limit exceeded | Exporter quá nhiều samples | Scrape logs/metrics, `sample_limit` |
| Invalid text format | Exposition không hợp chuẩn | HTTP body/content type, exporter version |
| Target flapping | Pod restart/IP churn | K8s events và discovery changes |

**`up=0` có nghĩa scrape thất bại** trong một kỳ; nó không nói Agent có lỗi Remote Write. Nếu Agent remote write chậm, remote `up` còn có thể là **sample cũ**, nên xem timestamp/freshness trước khi chẩn đoán ứng dụng đang down.

## 37. Runbook C: scrape thành công nhưng remote query không thấy metric

Một chuỗi kiểm tra hiệu quả:

```text
Agent /api/v1/targets: target active + last scrape success
  -> metric_relabel_configs đã drop metric?
  -> metric có thật trong /metrics của exporter?
  -> WAL/Remote Write queue có enqueue/sent tiến không?
  -> write_relabel_configs đã drop metric cho destination này?
  -> receiver HTTP response, auth, quota, 429/5xx?
  -> remote query trỏ đúng tenant/cluster/time range?
  -> backend đã index/query-visible chưa?
```

### Đừng bỏ qua khoảng thời gian

Nếu Agent vừa được tạo, remote backend không thể tự có **lịch sử từ năm ngoái**; Agent chỉ bắt đầu scrape và gửi samples từ thời điểm được triển khai. Với dashboard/query_range dài, khoảng trước đó có thể rỗng bình thường.

### Khi nào là nhầm nhãn?

- `external_labels.cluster` khác với filter trong Grafana.
- `namespace` bị drop trong `relabel_configs` hoặc ghi nhầm tên label.
- `instance` đổi do Pod IP mới, tạo series mới.
- Receiver có tenant identifier trong HTTP header khác với tenant đang query.
- HA labels/replica dedup trong backend khiến query hiển thị một series theo convention.

**Kiểm tra raw vector selectors với nhãn thực**, không sửa Grafana panel trước khi biết metric có tồn tại ở tenant/backend đang query.

## 38. Runbook D: receiver trả 401/403/429/5xx

| HTTP/status | Hướng kiểm tra ưu tiên | Không nên làm |
| --- | --- | --- |
| `401 Unauthorized` | Token thiếu/sai/hết hạn, audience | In token ra logs hoặc bỏ auth |
| `403 Forbidden` | Quyền tenant, ingest scope, IP ACL | Tăng max shards |
| `429 Too Many Requests` | Quota/receiver concurrency/rate limit | Mở concurrency vô hạn |
| `413 Payload Too Large` | Batch quá lớn theo bytes | Chỉ tăng retries |
| `415 Unsupported Media Type` | RW1/RW2 protobuf không tương thích | Đổi protocol trên production chưa test |
| `5xx` | Backend overload, network proxy, storage | Retry storm không giới hạn |
| Timeout | DNS/TLS/network latency/backend stuck | Chỉ tăng `remote_timeout` không đo |

### Các bước xử lý

1. Phân biệt **network error** với HTTP code thật.
2. Tìm destination `remote_name`, tenant, URL, receiver logs.
3. Đo send throughput, failed/retried/dropped, pending và timestamp lag.
4. Xác định lỗi **tạm thời** hay **không thể retry**.
5. Sửa lỗi auth/protocol trước; xử lý receiver quota trước khi tăng shards.
6. Nếu receiver khôi phục, xác minh backlog giảm và remote query không thiếu dữ liệu.
7. Với outage dài, đánh giá WAL truncation và mức mất dữ liệu thực tế.

## 39. Runbook E: WAL đầy hoặc Agent bị OOM

**WAL disk đầy** và **memory queue OOM** là hai loại sự cố khác nhau:

| Triệu chứng | Giải thích | Hành động |
| --- | --- | --- |
| Volume gần hết chỗ | WAL chậm truncate, receiver down, samples/s burst | Xem disk, receiver, backlog và capacity budget |
| Agent restart chậm | Phải replay Agent WAL | Kiểm tra WAL size, I/O, startupProbe |
| RSS tăng đột biến | Series cache/shards/capacity/churn | Đo memory và queue parameters |
| Send queue không drain | Receiver thấp hơn ingest | Scale receiver hoặc giảm outbound |
| High-cardinality relabel mới | Series tăng quá nhanh | Sửa instrumentation/metric relabel |

**Không chạy `rm -rf` với WAL, không xóa file checkpoints và không xóa các thư mục Agent data khi process đang hoạt động**. Nếu cần xử lý corruption/restore, phải theo runbook của đội và bản backup phù hợp, vì hành động nhầm có thể làm mất samples chưa gửi.

### Tránh restart loop

Với Kubernetes startupProbe/livenessProbe, cần ngân sách thời gian đủ để replay WAL. Nếu liveness kill process liên tục trước khi sẵn sàng, Agent không kịp gửi backlog. Tăng timeout mà không sửa disk I/O chỉ là tạm thời.

## 40. Runbook F: hai Agent gửi trùng metrics

**Dấu hiệu:** remote query thấy hai series giống nhau khác `agent_replica`, chi phí ingest tăng hoặc backend cảnh báo samples out of order.

### Điều tra

1. Liệt kê số Agent instances, targets và nhóm partition/HA.
2. Xem `external_labels` của từng replica.
3. Kiểm tra có dùng same `hashmod modulus/keep` ở hai Agent không.
4. Kiểm tra Operator sharding/HA tracker đã cấu hình đúng chưa.
5. Nếu tất cả replicas chủ đích scrape cùng target, backend phải có **dedup strategy**; không xóa nhãn replica mù.
6. Nếu nhầm sharding, sửa target assignment để **mỗi target chỉ vào một partition** cho từng HA group.
7. Ghi nhận chi phí và data gaps khi thay scheme, vì đổi labelsets tạo series mới.

**Đừng dùng `honor_labels: true` như công tắc sửa duplicate.** `honor_labels` giải quyết va chạm nhãn được exporter expose so với nhãn target phía scraper, không triển khai HA dedup.

## 41. Lab A: static scrape → remote write trong môi trường test

**Điều kiện:** có Agent binary/image, exporters test và một receiver hỗ trợ Remote Write mà bạn được phép dùng. Không dùng receiver production chung để gửi dữ liệu thử.

### Bước 1 — Chuẩn bị cấu hình

Dùng ví dụ `agent.yml` ở mục 6, thay:

- `api-1:8080` bằng địa chỉ exporter lab thực.
- Receiver URL theo tài liệu backend lab.
- Token file từ secret manager hoặc lab secret path.
- `cluster` và `agent_replica` bằng nhãn có thể nhận diện là test.

### Bước 2 — Validate tĩnh

```bash
promtool check config --agent ./agent.yml
```

Nếu fail: sửa YAML/schema/path/auth references, không bật Agent với config sai để thử.

### Bước 3 — Chạy Agent lab

```bash
prometheus \
  --agent \
  --config.file=./agent.yml \
  --storage.agent.path=./agent-data \
  --web.listen-address=127.0.0.1:9095
```

### Bước 4 — Kiểm tra read-only

```bash
curl -fsS 'http://127.0.0.1:9095/-/healthy'
curl -fsS 'http://127.0.0.1:9095/-/ready'
curl -fsS 'http://127.0.0.1:9095/api/v1/targets'
```

### Bước 5 — Kiểm tra remote query

Trên backend có query API, chạy:

```promql
up{job="api-static",cluster="lab-hcm"}
```

Mong đợi target có samples mới. Nếu chỉ thấy data cũ, xem queue lag/receiver timeline; không dùng Agent query API.

### Bước 6 — Kết thúc lab

Dừng theo đúng thao tác quản lý process của hệ thống lab; xóa/thu hồi token test theo chính sách, bảo toàn Agent WAL cho tới khi xác minh dữ liệu chưa gửi đã xử lý hoặc đã chấp nhận mất theo phạm vi lab.

## 42. Lab B: file SD và target relabel

**Mục tiêu:** hiểu sự khác biệt giữa candidate discovery và active target. Dùng `file_sd_configs` ở mục 10 trong staging.

1. Tạo một target group test có hai exporters.
2. Dùng `promtool check config --agent` kiểm tra schema trước.
3. Dùng `promtool check service-discovery ./agent.yml file-apps` xem discovered targets.
4. Cập nhật file target bằng atomic replace để thêm một exporter lab.
5. Kiểm tra UI/Targets có target mới mà không cần sửa `scrape_configs`.
6. Dùng `relabel_configs` để `keep` một nhóm team và quan sát target còn lại.
7. Đối chiếu `up` theo `job,instance,team` ở remote backend sau khi Agent gửi.
8. Nếu target bị drop, xem relabel output thay vì kết luận network lỗi.

**Không thử bằng cách thêm toàn bộ máy thật vào file SD của production.** Bài học này không ghi bất kỳ file mục tiêu nào; các bước trên mô tả hoạt động lab độc lập.

## 43. Lab C: Kubernetes annotation + RBAC + remote verification

**Mục tiêu:** xây một đường thu thập Pods được chọn theo nhãn và annotation.

1. Chọn namespace lab `apps` và `monitoring`.
2. Tạo ServiceAccount/Role/RoleBinding theo phạm vi được phép, không cấp rộng hơn.
3. Đánh dấu Pod lab có annotation `prometheus.io/scrape: "true"` và port name `metrics`.
4. Cấu hình `kubernetes_sd_configs role: pod` với namespace `apps`.
5. Dùng `relabel_configs` giữ annotation/phase/port, map `namespace`, `pod`, `app`.
6. Xác minh discovered/active target và scrape status trên Agent web.
7. Truy vấn `up{job="kubernetes-pods"}` ở backend, kiểm tra labels/tenant.
8. Loại annotation hoặc thay port name trong **Pod test**, quan sát target bị drop đúng logic.
9. Kiểm tra dữ liệu cũ trên backend theo retention vẫn còn, nhưng series mới của target đã drop không có samples mới.
10. Thu hồi test resources theo change-management, không làm gián đoạn ứng dụng dùng chung.

### Bộ kết quả kỳ vọng

| Thay đổi | Discovery target | Scrape | Remote |
| --- | --- | --- | --- |
| Pod Running, annotation true, port metrics | Được giữ | Được scrape nếu network hợp lệ | Có series mới |
| Annotation false/không có | Bị drop | Không scrape | Không có samples mới từ Agent job đó |
| Port name không phải metrics | Bị drop theo policy | Không scrape | Không có samples mới |
| Pod tồn tại nhưng network cấm | Được giữ | `up=0` nếu đã đến chu kỳ | Có thể gửi `up=0` tới backend |
| K8s API list/watch bị 403 | Discovery lỗi | Không có targets mới | Có nguy cơ thiếu data theo thời gian |

**Chú ý stale markers và lookback:** remote query có thể còn thấy samples cũ trong khoảng lookback ngay sau khi target bị drop, tùy protocol/backend xử lý staleness. Đừng đọc một mốc duy nhất và kết luận drop không hiệu lực.

## 44. Lab D: tính ngân sách WAL và remote backlog

Giả sử một Agent ingest vào Remote Write destination:

```text
N_active series       = 240.000
Scrape interval       = 20s
Mỗi series tạo 1 sample mỗi scrape
Remote write filtering không drop
Outage receiver        = 30 phút
```

Tốc độ ingest giả định:

\[
R=\frac{240000}{20}=12000\ \mathrm{samples/s}.
\]

Backlog phát sinh trong 30 phút:

\[
B=12000\times1800=21\,600\,000\ \mathrm{samples}.
\]

Nếu sau phục hồi receiver có thể nhận `24000 samples/s` trong khi Agent vẫn ingest `12000/s`, tốc độ drain ròng:

\[
R_{\mathrm{drain}}=24000-12000=12000\ \mathrm{samples/s}.
\]

Thời gian catch-up lý tưởng:

\[
t_{\mathrm{catchup}}=\frac{21600000}{12000}=1800s=30\ \mathrm{phút}.
\]

**Không phải bảo đảm:** thực tế còn batch overhead, retries, receiver query visibility, WAL truncate và burst source. Đặc biệt, không tính WAL disk bằng `B×1.5 bytes/sample` của compressed TSDB blocks; Agent WAL records có kích thước riêng, cần đo thực.

### Câu hỏi mở rộng

Nếu receiver chỉ đạt `10000/s` trong khi ingest vẫn `12000/s`, backlog có giảm không? **Không**; nó tăng thêm khoảng **2000 samples/s** cho tới khi throughput/cost/retry policy thay đổi.

## 45. Thay cấu hình và reload: quy trình không làm mất đường gửi

Agent dùng cơ chế cấu hình và reload thuộc Prometheus, nhưng thay đổi liên quan remote write nên được xem là **change có nguy cơ mất hoặc trùng data**.

### Phân biệt những gì có thể reload với những gì cần restart

| Thay đổi | Hình thức thông thường | Điều cần kiểm tra |
| --- | --- | --- |
| Thêm scrape job/target hoặc chỉnh `relabel_configs` | Reload cấu hình được hỗ trợ | Targets mới, nhãn, `up` ở remote |
| Thêm/sửa `file_sd` target groups | File watch tự cập nhật | Targets và labels sau relabel |
| Chỉnh `remote_write` destination/queue config | Reload/reconfigure có thể tạo lại queues | WAL backlog/flush deadline, receiver health |
| Chỉnh `global.external_labels` | Reload cấu hình | Series identities mới/collision và dedup |
| Bật/tắt `--agent` | **Restart process với mode mới** | WAL path, volume, flags |
| Chỉnh `--storage.agent.path` | **Restart process với đường data mới** | Dữ liệu WAL cũ, migration và rollback |
| Chỉnh `--web.listen-address` | **Restart process** | Service/probe/firewall tương ứng |

### Quy trình 7 bước

1. Xác định **source-of-truth**: GitOps, ConfigMap, Operator `PrometheusAgent` CRD hay automation.
2. Kiểm tra YAML schema bằng `promtool check config --agent` trong môi trường đúng phiên bản.
3. Review remote endpoints, token, tenant, TLS, nhãn cluster và relabel policies.
4. Đo baseline: targets, samples/s, pending, lag, errors, WAL disk, receiver throughput.
5. Triển khai staging/canary và thực hiện reload theo cơ chế đã cấp quyền.
6. Kiểm tra **target count, scrape success, remote ACK và dữ liệu query ở backend**, không chỉ `/-/ready=200`.
7. Nếu lỗi, rollback cùng source-of-truth, xác minh không có data gaps nghiêm trọng hoặc duplicate series sau rollback.

Prometheus hỗ trợ reload bằng **SIGHUP** hoặc HTTP `POST /-/reload` khi bật `--web.enable-lifecycle`. **Không cần bật HTTP lifecycle** chỉ để làm `/-/healthy`/`/-/ready`. Không mở public management API hoặc tự gọi `/-/quit` để kiểm tra reload.

## 46. Đặt recording và alerting rules ở đâu khi Agent không query?

Ví dụ:

```mermaid
flowchart LR
  P["Pods + Exporters"] --> A["Prometheus Agent"]
  A -->|"Remote Write"| C["Central queryable backend"]
  C --> G["Grafana dashboards"]
  C --> R["Remote ruler / Prometheus server<br/>hoặc Grafana-managed alerts"]
  R --> AM["Alertmanager / notification routing"]
  AM --> O["On-call"]
```

**Không thêm `rule_files` vào Agent rồi kỳ vọng nó tính rules giống server mode.** Đường đúng phụ thuộc hệ thống:

- Với một Prometheus **server mode** đánh giá rules trên dữ liệu sẵn có của nó, định nghĩa recording/alerting rules ở server đó.
- Với một backend như Mimir có ruler, cấu hình rules theo API/quy trình của **backend**, không theo Agent.
- Với Grafana-managed Alerting, Grafana scheduler có thể truy vấn backend rồi đánh giá condition; phải hiểu No Data/Error và notification route.
- Với Alertmanager, nhớ nó **nhận và định tuyến alerts**, không phải nơi tính PromQL.

### Agent khỏe nhưng việc cảnh báo vẫn có thể ngừng

Nếu backend hoặc ruler down, Agent có thể vẫn scrape và gửi; nhưng **recording/alerting evaluations** có thể dừng hoặc trả lỗi. Cần meta-monitoring độc lập của **Agent**, **receiver**, **ruler** và **notification pipeline**.

## 47. Khi nào Agent không phải lựa chọn phù hợp?

| Yêu cầu | Agent có phù hợp? | Giải thích |
| --- | --- | --- |
| Edge/branch chỉ cần scrape + forward | **Thường phù hợp** | Giảm resource cho local query/TSDB |
| Cụm Kubernetes gửi metrics về kho tập trung | **Thường phù hợp** | Dùng Pod/Service discovery tại cluster |
| Phải xem PromQL khi mất WAN lâu | **Không đủ** | Agent không có query engine local |
| Cần local alert khi WAN/receiver down | **Không đủ** | Phải có evaluator local hoặc monitor độc lập |
| Muốn giữ TSDB blocks 30 ngày ngay trong edge | **Không** | Agent WAL không thay retention queryable |
| Cần recording rules local để giảm traffic | **Không** | Agent không đánh giá PromQL |
| Có receiver không hỗ trợ Remote Write | **Không trực tiếp** | Cần backend/gateway tương thích |
| Muốn dùng Grafana query trực tiếp Agent | **Không** | Grafana query backend remote |
| MuốnHA không mất mẫu | **Có điều kiện** | Phải thiết kế WAL per replica, dedup, partition và outage budget |

**Kiến trúc nên phục vụ yêu cầu thực**, không chuyển mọi Prometheus server sang Agent chỉ để tiết kiệm RAM nếu site vẫn cần query hoặc alerts khi mạng trung tâm hỏng.

## 48. Những hiểu nhầm phổ biến và cách sửa

| Hiểu nhầm | Điều đúng |
| --- | --- |
| “Agent không dùng đĩa” | Agent vẫn cần **WAL riêng trên disk** |
| “Bật Agent là chuyển từ pull sang push exporter” | Agent vẫn **pull/scrape**, chỉ push đến backend |
| “Đưa URL Grafana vào remote_write” | Grafana UI không phải receiver metrics thông thường |
| “Agent có `/api/v1/query` như Prometheus” | Không có local PromQL query |
| “Agent chạy recording/alerting rules” | Không; đặt evaluator ở backend/khác |
| “Mất WAN 6 giờ vẫn không mất data vì WAL durable” | WAL **có giới hạn tuổi, truncation và disk** |
| “Đọc `up` ở Agent để test scrape” | Đọc Targets UI/`/metrics` tại Agent; query `up` ở backend |
| “Discovered nghĩa scrape thành công” | Target có thể là UP=0 do network/auth/format |
| “`write_relabel_configs` giảm dung lượng WAL local” | Nó chạy **sau ingest**, không phải tiền xử lý scrape |
| “Metric relabel và target relabel giống nhau” | Một cái lọc **samples**, một cái quyết định **targets** |
| “Copy mọi Pod annotations ra labels là tốt” | Có thể gây cardinality explosion và lộ metadata |
| “HA 2 agents tự động dedup” | Cần thiết kế replica labels/ingest/query dedup |
| “Mọi remote write URL là /api/v1/push” | Path do receiver/vendor xác định |
| “Gửi HTTP 2xx nghĩa query ngay thấy mọi samples” | Có thể có ingest/index/replication lag |
| “Cấu hình valid là receiver nhận data” | `promtool` không test network/auth/quota |
| “Agent `/-/ready=200` chứng minh remote ACK” | Readiness không phải end-to-end data delivery |
| “Tăng max shards luôn giảm lag” | Receiver có quota/concurrency, nhiều shards có thể tăng 429/OOM |
| “RW2.0 tự tương thích RW1.0 receiver” | Cần đúng protobuf message/receiver support |
| “`--storage.tsdb.retention.time` điều khiển WAL Agent” | Đây là server-mode storage flag, không phải Agent WAL |
| “Cấu hình cũ `--enable-feature=agent` luôn đúng” | Bản hiện hành dùng `--agent`; kiểm tra version |

## 49. Bài tập có đáp án

### Bài 1 — Agent làm ba việc gì chính?

**Đáp án:** Service discovery targets, HTTP scraping/ingestion vào Agent WAL và Remote Write tới backend. Nó không có query/alert/rule-evaluation local.

### Bài 2 — Prometheus vẫn pull hay đã push?

**Đề:** Exporter có `http://api:8080/metrics`. Sau khi bật Agent, ai tạo request?

**Đáp án:** Agent vẫn **pull HTTP** từ exporter, sau đó push samples tới remote receiver.

### Bài 3 — Flag chạy mode hiện hành

**Đáp án:** `--agent`; những bản cũ có thể dùng `--enable-feature=agent`. Xem phiên bản thực.

### Bài 4 — WAL Agent đặt ở đâu?

**Đáp án:** Cờ `--storage.agent.path`. Không nhầm với `--storage.tsdb.path` của server mode.

### Bài 5 — Cần query local PromQL trong khi mất mạng?

**Đáp án:** Agent không đáp ứng; cần query-capable Prometheus/server hoặc hệ thống local khác theo kiến trúc.

### Bài 6 — Vì sao cần external labels?

**Đáp án:** Phân biệt các clusters/replicas khi gửi remote, tránh gộp nhầm series có job/instance trùng nhau.

### Bài 7 — Một job dùng `scrape_interval=15s`, `scrape_timeout=20s`

**Đáp án:** Cấu hình sai vì timeout lớn hơn interval; giảm timeout hoặc tăng interval rồi validate.

### Bài 8 — Static vs Kubernetes SD

**Đáp án:** Static phải cập nhật target list theo inventory thủ công/controller; Kubernetes SD watch API cập nhật Pods/Services động khi được RBAC cấp quyền.

### Bài 9 — DNS SD chỉ tìm thấy IP, target có khỏe không?

**Đáp án:** Chưa biết. Cần xem scrape HTTP result, `up` và metrics.

### Bài 10 — File SD phải reload cả Agent khi thêm target?

**Đáp án:** Không nhất thiết; file SD watch thay đổi file hợp lệ và cập nhật targets, có fallback refresh.

### Bài 11 — Pod annotation đúng nhưng thiếu port name `metrics`

**Đáp án:** Bị drop bởi relabel `keep` theo `__meta_kubernetes_pod_container_port_name`. Cần khai báo port/đổi rule đúng contract.

### Bài 12 — Agent service account bị Kubernetes API 403

**Đáp án:** Kiểm tra namespace, RBAC `get/list/watch pods` và token identity, không cấp cluster-admin vô cớ.

### Bài 13 — Khác nhau giữa target và metric relabel

**Đáp án:** Target relabel chạy **trước scrape** để chọn/đổi target; metric relabel chạy **sau scrape, trước append** để lọc sample.

### Bài 14 — Dùng `write_relabel_configs` giảm WAL disk?

**Đáp án:** Không trực tiếp; nó lọc khi **sắp gửi remote** sau ingest. Giảm WAL phải giảm scrape/ingest sample hoặc đổi architecture.

### Bài 15 — `up` bị drop bằng metric relabel khi target down?

**Đáp án:** `metric_relabel_configs` không áp dụng cho series tự sinh như `up`; muốn bỏ target toàn bộ, dùng target relabel.

### Bài 16 — Hai remote destinations

**Đề:** Primary khỏe, DR backend lỗi. Có phải toàn bộ Remote Write khỏe?

**Đáp án:** Không. Mỗi destination có queues, credentials, retries và SLO riêng.

### Bài 17 — Dùng RW2.0 khi receiver chỉ hiểu RW1.0?

**Đáp án:** Có nguy cơ lỗi protobuf/content type. Cần receiver compatibility test, không đổi `protobuf_message` mù.

### Bài 18 — Agent với một receiver outage 90 phút

**Đáp án:** WAL có thể giữ backlog trong giới hạn, nhưng không có đảm bảo bảo toàn vô hạn; theo dõi truncate/age/disk và khả năng catch-up.

### Bài 19 — Tính samples/s

**Đề:** 240.000 active series, scrape mỗi 20s.

**Đáp án:** Khoảng **12.000 samples/s** nếu mỗi series có đúng một sample mỗi scrape.

### Bài 20 — Tính samples backlog 30 phút

**Đề:** Ingest 12.000/s, receiver không nhận 30 phút.

**Đáp án:** `12000×1800=21.600.000` samples backlog theo mô hình giả định.

### Bài 21 — Catch-up time

**Đề:** Backlog 21,6 triệu, remote gửi được 24.000/s, source tiếp tục 12.000/s.

**Đáp án:** Tốc độ drain ròng `12000/s`, cần khoảng **30 phút** nếu không retry/overhead/throttle.

### Bài 22 — HA duplicate

**Đề:** Hai Agent cùng scrape đúng một Pod, khác `agent_replica`.

**Đáp án:** Có thể tạo hai series trên backend, cần dedup hoặc phân vùng scrape; thêm replica không tự bật dedup.

### Bài 23 — `hashmod` hai partitions

**Đề:** Cả hai Agent đều giữ `__tmp_shard=0`.

**Đáp án:** Cả hai scrape cùng partition 0, partition 1 bị bỏ sót. Phải cấu hình một Agent giữ 0, Agent kia giữ 1, cùng modulus/khóa.

### Bài 24 — Mất metric trên remote nhưng target UP

**Đáp án:** Xác minh metric tồn tại ở exporter, metric/write relabel, WAL/queue/receiver, tenant và remote query. UP không đảm bảo mọi metric được forward.

### Bài 25 — Agent `/-/ready` trả 200, queue pending tăng

**Đáp án:** Không mâu thuẫn. Agent process sẵn sàng nhưng remote path có backlog; monitor self-metrics và backend.

### Bài 26 — Remote receiver HTTP 429

**Đáp án:** Kiểm tra tenant quota/concurrency và backoff, có thể giảm outbound; không mặc định tăng shards.

### Bài 27 — Agent OOM sau khi tăng capacity

**Đáp án:** Capacity là **RAM slots trên từng shard**; số shards × capacity làm memory exposure tăng. Rollback và benchmark lại.

### Bài 28 — Đặt Prometheus alerting rule ở đâu?

**Đáp án:** Ở **query-capable backend/ruler hoặc Grafana-managed evaluator**, không phải Agent local.

### Bài 29 — `promtool check config` và `--agent`

**Đáp án:** Dùng `promtool check config --agent ./agent.yml` trong bản promtool hỗ trợ. Sau đó vẫn cần kiểm tra runtime SD, scrape và remote delivery.

### Bài 30 — Vì sao Grafana query Agent không được?

**Đáp án:** Agent không có local query engine. Grafana phải trỏ tới backend nhận Remote Write và cung cấp query API.

## 50. Checklist nghiệm thu scrape + SD + remote_write trong Agent

1. Đã xác định use case **scrape/forward** thay vì local query/alerts?
2. Prometheus version hỗ trợ `--agent` và promtool tương ứng?
3. Cấu hình startup có `--config.file` và **`--storage.agent.path`** đúng?
4. Đường Agent WAL nằm trên volume có quota/permissions/độ bền phù hợp?
5. Đã đánh giá WAL tuổi/truncate và không hứa recovery vô hạn?
6. Có giám sát filesystem free, memory, CPU và WAL growth của Agent?
7. Web listen address/port explicit, không public management UI?
8. Có health/startup/readiness probes phù hợp nhưng không nhầm với remote health?
9. `scrape_interval` và `scrape_timeout` hợp lệ theo từng job?
10. `metrics_path`/`scheme`/TLS đúng với exporter thực?
11. Exporters expose metrics hợp lệ, Agent có network access?
12. `job_name` ổn định và không va chạm trong một config?
13. Static targets có inventory/lifecycle phù hợp, không hard-code IP dễ thay?
14. DNS SD có đúng record type/port, theo dõi TTL/địa chỉ thay?
15. File SD dùng pattern/path có thể mount, atomic update và quyền đọc?
16. Kubernetes SD dùng namespace/scope đúng, không watch toàn cluster vô cớ?
17. ServiceAccount có RBAC get/list/watch đủ nhưng không quá rộng?
18. Relabel `keep` annotation/port/phase có đúng Pod labels thực?
19. `__meta_*` được copy thành labels ổn định nếu cần query ở backend?
20. Không copy dynamic Pod labels/annotations vô hạn sang metrics?
21. Target relabel, metric relabel, write relabel được phân biệt đúng thứ tự?
22. Có hiểu metric relabel chạy sau scrape và không áp cho `up`?
23. Filter metrics có loại nhầm SLI/SLO cần cho alerts/recording rules?
24. `external_labels.cluster`, `environment`, `agent_replica` có contract rõ?
25. Multi-tenancy được enforce bằng backend auth/ACL, không chỉ bằng `tenant` label?
26. Remote Write URL là ingestion endpoint thật, không phải Grafana UI?
27. Receiver đã được xác minh hỗ trợ RW1/RW2 phù hợp `protobuf_message`?
28. TLS CA/hostname và token secrets có quyền tối thiểu, không in/log secrets?
29. Mỗi destination có queue, metric labels, policy và owner riêng?
30. `queue_config` shards/batch/capacity được baseline và theo receiver quota?
31. Không tăng shards khi receiver đang 429/5xx saturation?
32. `capacity` được hiểu là **samples/shard trong RAM**, không phải WAL retention?
33. Có alert remote send failures, retries, dropped samples và pending backlog?
34. Có phân biệt queue timestamp lag và backend query visibility lag?
35. Có hệ thống độc lập theo dõi Agent khi đường remote_write bị hỏng?
36. Khi chạy nhiều Agent, đã thiết kế HA/dedup hoặc sharding mà không trùng/lọt target?
37. Mỗi Agent replica có WAL path/volume riêng; không đồng thời ghi một WAL?
38. Kubernetes rollout với PVC có tính downtime/availability, không coi `Recreate` là HA?
39. Có phân biệt PrometheusAgent CRD/Operator configs với `agent.yml` binary?
40. Đã chạy `promtool check config --agent` trước mọi rollout?
41. Đã test SD/relabel với `promtool check service-discovery` hoặc UI?
42. Đã kiểm tra Agent Targets UI/API và `/metrics`?
43. Đã kiểm tra **remote PromQL** cho `up`/metric thật theo đúng tenant/labels?
44. Đã đánh giá data freshness và continuity, không chỉ có sample mới nhất?
45. Có quy trình reload và rollback khi remote_write/labels thay đổi?
46. Có quan sát remote data missing khi WAL truncate/outage dài?
47. Có runbook cho RBAC, scrape 0, TLS/auth, 429, OOM, duplicate HA?
48. Đã xác định ai vận hành backend query/recording/alerting, không giao việc ấy cho Agent?
49. Có record kỳ vọng về retention/availability/data loss tolerance rõ ràng?
50. Đã nghiệm thu **từ discovery đến query remote** thay vì chỉ check config pass?

## 51. Tổng kết: Agent là bộ thu thập và chuyển tiếp, không phải Prometheus server thu nhỏ có truy vấn

Để cấu hình Agent đúng, phải xem nó là một **pipeline dữ liệu phân tán**:

```text
Static/DNS/File/Kubernetes SD
   -> target relabel & target selection
   -> HTTP(S) scrape
   -> metric relabel (trước ingest)
   -> Agent WAL (tạm thời)
   -> external labels & write relabel
   -> Remote Write queues / shards / retries
   -> remote receiver và query backend
   -> Grafana / recording / alerting
```

Ba điểm cần nhớ nhất:

1. **`scrape_configs` và service discovery giống Prometheus server**: Agent vẫn pull metrics, gắn nhãn và xử lý relabeling; dynamic targets phải có RBAC/network/port policy đúng.
2. **`remote_write` quyết định dữ liệu có đến trung tâm hay không**: cần đúng receiver URL, token/TLS, queue và thiết kế WAL/backpressure; local scrape thành công không đồng nghĩa remote query có dữ liệu.
3. **Agent không có PromQL local/recording/alerting rules**: các truy vấn, SLO, dashboards và notifications phải được triển khai tại backend/ruler hoặc một hệ thống evaluator khác.

Một cấu hình chỉ thực sự được nghiệm thu khi **đúng target được discovery, scrape thành công, metrics không bị relabel drop ngoài ý muốn, Remote Write sender/receiver khỏe và backend query trả dữ liệu mới đúng labels**. Từ đó mới tối ưu chi phí, HA, cardinality và reliability.

### Tài liệu chính thức và nguồn đối chiếu

- [Prometheus – Prometheus Agent Mode: mục đích, hạn chế, cờ --agent, web UI](https://prometheus.io/docs/prometheus/latest/prometheus_agent/)
- [Prometheus – Configuration: scrape, relabel, static/DNS/file/Kubernetes SD và remote_write](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus – Command-line flags: storage.agent.path, retention min/max và --agent](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/)
- [Prometheus – Promtool: check config --agent, check service-discovery](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
- [Prometheus – Remote Write tuning: WAL, queue, shards và backlog](https://prometheus.io/docs/practices/remote_write/)
- [Prometheus – Remote Write 1.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec/)
- [Prometheus – Remote Write 2.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/)
- [Prometheus – Relabeling and target labels](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config)
- [Prometheus – File-based service discovery](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#file_sd_config)
- [Prometheus – Kubernetes service discovery](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#kubernetes_sd_config)
- [Prometheus – Management API for health/readiness and lifecycle](https://prometheus.io/docs/prometheus/latest/management_api/)
- [Prometheus Operator – ScrapeConfig CRD and PrometheusAgent selectors](https://prometheus-operator.dev/docs/developer/scrapeconfig/)
- [Kubernetes – RBAC authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [Kubernetes – Configure liveness, readiness and startup probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
