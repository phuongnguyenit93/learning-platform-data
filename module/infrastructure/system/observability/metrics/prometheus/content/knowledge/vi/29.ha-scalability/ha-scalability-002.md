# Hai máy Prometheus thu thập độc lập cùng tập đích

## 1. Bài toán: một Prometheus ngừng hoạt động thì ai tiếp tục scrape?

Một hệ thống thanh toán có hai dịch vụ `checkout` và `payment`, chạy trên nhiều instance. Hiện tại một Prometheus duy nhất thu thập request rate, lỗi HTTP, độ trễ, CPU và JVM metrics. Khi máy Prometheus được nâng cấp hoặc ổ đĩa hỏng, ứng dụng vẫn chạy nhưng **không còn tiến trình nào thu thập mẫu**. Sau khi Prometheus khởi động lại, nó không thể tự dựng lại mọi mốc scrape đã bỏ lỡ.

Một giải pháp HA cơ bản là chạy **hai Prometheus server độc lập**:

- **Prometheus A** và **Prometheus B** có cùng chính sách scrape và cùng tập targets cần giám sát.
- Cả hai **thực hiện HTTP scrape riêng** và ghi samples vào **TSDB/WAL riêng**.
- Mỗi máy tiếp tục thu thập, đánh giá rules và gửi cảnh báo nếu máy còn lại hỏng.
- Dữ liệu từ hai bản sao phải được xử lý đúng ở tầng query/remote storage để không đếm đôi.
- Các alert giống nhau phải được deduplicate khi gửi Alertmanager để tránh thông báo trùng.

Đây là chủ đề của chương **HA và mở rộng** trong module **OBSERVABILITY_METRICS_PROMETHEUS**. Bài kết nối kiến thức scrape, service discovery/relabeling, thiết kế nhãn, PromQL, recording/alerting rules, TSDB, Grafana và kiểm soát cardinality với kiến trúc **HA thông qua replicated scraping**.

### Kết quả cần đạt

Sau bài này, bạn có thể:

1. Giải thích vì sao hai Prometheus cùng scrape **không phải leader/follower** và không phải chia tải targets.
2. Cấu hình một cặp server có chính sách scrape/rules tương đương nhưng external labels nhận diện replica khác nhau.
3. Bố trí hai data directories/volumes và failure domains độc lập, tuyệt đối không dùng chung writable TSDB path.
4. Phân biệt labels trong local TSDB với `external_labels` khi gửi alert, remote write hoặc federation.
5. Hiểu vì sao cần dedup riêng tại query layer, remote receiver và Alertmanager.
6. Kiểm chứng khả năng chịu lỗi máy A mà không làm gián đoạn scrape ở B.
7. Ước lượng chi phí tăng: request tải lên exporters, CPU/RAM, TSDB disk và remote write.
8. Giám sát cả **scrape coverage**, **config drift**, **alerting** và **replica liveness**.
9. Phân biệt replicated scraping với horizontal sharding và những giới hạn của kiến trúc hai máy.
10. Thực hiện canary/rolling upgrade, failover testing và incident runbook an toàn.

## 2. Mô hình hai bộ thu thập độc lập

~~~mermaid
flowchart TB
    E1["checkout-a:8080 /metrics"]
    E2["checkout-b:8080 /metrics"]
    E3["payment-a:8080 /metrics"]
    A["Prometheus A<br/>Scrape + Rules<br/>TSDB/WAL A"]
    B["Prometheus B<br/>Scrape + Rules<br/>TSDB/WAL B"]
    E1 -->|"Scrape trực tiếp"| A
    E1 -->|"Scrape trực tiếp"| B
    E2 -->|"Scrape trực tiếp"| A
    E2 -->|"Scrape trực tiếp"| B
    E3 -->|"Scrape trực tiếp"| A
    E3 -->|"Scrape trực tiếp"| B
    A --> AM["Alertmanager HA<br/>Dedup notifications"]
    B --> AM
    A --> Q["HA query/remote layer<br/>Thanos Query hoặc Mimir"]
    B --> Q
    Q --> G["Grafana / API consumers"]
~~~

Mũi tên mỗi target tới **cả A và B** là đặc điểm quan trọng nhất. Hai Prometheus có **cùng target coverage**, không phải:

~~~text
Sai cho mục tiêu HA độc lập:
  checkout-a -> chỉ Prometheus A
  checkout-b -> chỉ Prometheus B
~~~

Đó là cách chia tập targets, tức **sharding**, và khi A mất thì những targets chỉ A scrape cũng mất dữ liệu. Hai kỹ thuật có thể kết hợp thành nhiều shard, mỗi shard có hai replicas, nhưng không được đánh đồng.

### 2.1. Không có leader election mặc định giữa hai server

Prometheus server A và B không có cơ chế consensus/leader election tích hợp để một máy chủ động scrape còn máy kia chỉ chờ. Mỗi máy:

1. Chạy service discovery của riêng mình.
2. Tạo danh sách targets sau `relabel_configs`.
3. Gửi request scrape theo `scrape_interval` của chính nó.
4. Parse, metric-relabel và append vào local TSDB.
5. Đánh giá recording/alerting rules tại các mốc evaluation riêng.
6. Gửi alerts/remote write nếu đã cấu hình.

A không cần hỏi B trước khi scrape. Không có quyền sở hữu target được chuyển giao bằng một lệnh failover; vì B **luôn scrape**, nó đã giữ dữ liệu song song trước khi A hỏng.

### 2.2. Vì sao cần scrape cả hai cùng lúc?

Nếu A hoạt động bình thường nhưng B chỉ chờ, khi A bị hỏng B mới bắt đầu scrape. Trong khoảng phát hiện/chuyển đổi, số mẫu bị bỏ lỡ có thể lớn, còn state time series/rules của B chưa có lịch sử đủ dài.

Với replicated scraping, B đã có samples từ trước, nên query engine ở B vẫn có thể tính `rate(metric[5m])` và nhiều alerting rules ngay khi A rời hệ thống. Điều này giúp giảm **single point of failure** ở tầng collection.

### 2.3. HA không cứu được mọi nguyên nhân mất metrics

| Trục trặc | Hai Prometheus giúp gì? | Giới hạn |
| --- | --- | --- |
| A crash/restart | B tiếp tục scrape/rules/alerts | Cần query/alerting route tới B |
| Disk A hỏng | B giữ TSDB độc lập | Không tự phục hồi disk/TSDB A |
| Node A mất mạng | B vẫn scrape nếu có đường mạng | Nếu cả A/B dùng chung network lỗi, cả hai bị ảnh hưởng |
| Target `checkout-a` down | Cả A/B thấy `up=0` | Không làm ứng dụng khỏe lại |
| Service discovery sai trên cả hai | Cùng bỏ nhầm target | HA không khắc phục configuration error chung |
| Exporter trả metrics sai | Cả hai ghi dữ liệu sai | Replication không đảm bảo correctness |
| Receiver remote down | Cả A/B có thể backlog | Remote receiver và WAL recovery có giới hạn riêng |
| Alertmanager đơn hỏng | Hai Prometheus vẫn evaluate nhưng mất kênh notify | Cần HA Alertmanager và cấu hình gửi đúng |
| Hỏng toàn vùng/region | Có thể mất cả A và B | Cần tách failure domains theo yêu cầu SLO |

**HA làm giảm rủi ro lỗi một bản thu thập, không thay thế độ sẵn sàng của ứng dụng, nguồn metrics hoặc backend truy vấn/cảnh báo.**

## 3. Tổ chức hai tiến trình, hai đĩa và hai failure domains

### 3.1. Mỗi Prometheus phải sở hữu một TSDB

Ví dụ trên hai VM khác nhau:

~~~text
VM prom-a:
  Prometheus binary
  --storage.tsdb.path=/var/lib/prometheus
  Local disk/PV riêng A

VM prom-b:
  Prometheus binary
  --storage.tsdb.path=/var/lib/prometheus
  Local disk/PV riêng B
~~~

Cùng một **đường dẫn bên trong VM** hoàn toàn hợp lệ vì hai máy có filesystem riêng. Vấn đề là không được cho hai tiến trình cùng ghi **một thư mục vật lý dùng chung**.

Nếu chạy cùng một máy để thử nghiệm:

~~~bash
# Chỉ là minh họa hai processes có path độc lập trong lab.
prometheus --config.file=/lab/prom-a.yml \
  --web.listen-address=:9090 \
  --storage.tsdb.path=/lab/prom-a-data

prometheus --config.file=/lab/prom-b.yml \
  --web.listen-address=:9091 \
  --storage.tsdb.path=/lab/prom-b-data
~~~

Việc chạy trên cùng một host chỉ chứng minh logic cấu hình; **không có HA khi host đó hỏng**.

### 3.2. Vì sao không được cùng ghi một TSDB path?

Local Prometheus TSDB sử dụng WAL, Head, chunks/index/block compaction và cơ chế lock cho một writer. Nó không phải multi-writer distributed database.

Hai tiến trình ghi chung storage có thể gây:

- WAL/checkpoint bị ghi cạnh tranh.
- Chunks/index hoặc block metadata không nhất quán.
- Lock conflict, startup failure hoặc corruption.
- Data loss khó phục hồi.

Ngay cả khi có NFS/shared PV có hỗ trợ RWX, khả năng mount nhiều nơi **không biến TSDB thành multi-writer**. Prometheus không hỗ trợ NFS/EFS cho local TSDB vì rủi ro consistency/corruption.

### 3.3. Chọn failure domains

Mục tiêu tối thiểu cho production:

- A và B nằm trên **hai node/VM khác nhau**.
- Nếu SLO yêu cầu, đặt ở **hai availability zones** có đường tới targets.
- Mỗi máy có **storage, CPU và memory budget riêng**.
- Tránh để hai replicas cùng phụ thuộc một process quản lý, một disk, một network gateway duy nhất nếu có thể.
- Có khả năng cấp credential, certificate và network reachability cho **cả hai** tới tất cả targets.
- Nếu triển khai Kubernetes, cân nhắc pod anti-affinity/topology spread và **PVC per replica**.

Hai Pods nằm trên cùng một node với cùng ephemeral volume không cung cấp HA đáng tin khi node chết.

### 3.4. Lựa chọn lưu trữ dài hạn và HA query

Thường hai TSDB local độc lập đi cùng một trong những lựa chọn:

1. **Truy vấn riêng A/B qua load balancer:** đơn giản nhưng mỗi request chỉ đọc một phía, không hợp nhất các gaps.
2. **Thanos Query + sidecars/store APIs:** hợp nhất nhiều Prometheus, deduplicate theo replica labels.
3. **Remote write tới backend như Grafana Mimir:** backend có cơ chế HA tracker/dedup phù hợp.
4. **Cơ chế query/ingestion khác có hỗ trợ HA rõ ràng:** phải xác nhận semantics, không tự giả định có dedup.

Đừng nhầm “hai Prometheus gửi cùng remote” với “remote chắc chắn biết đây là hai bản sao và tự xóa trùng”. Cần cấu hình metadata và tính năng dedup ở backend.

## 4. Cấu hình cặp Prometheus có cùng target coverage

Dùng hai file riêng trong ví dụ để làm rõ điều gì **phải giống** và điều gì **phải khác**. Đây là cấu hình mô phỏng; paths, credentials, rules và endpoints cần thay bằng những giá trị thật đã kiểm chứng.

### 4.1. Prometheus A: `prom-a.yml`

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  external_labels:
    cluster: production-a
    replica: prom-a

rule_files:
  - /etc/prometheus/rules/*.yml

scrape_configs:
  - job_name: checkout
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - checkout-a:8080
          - checkout-b:8080
        labels:
          team: payments

  - job_name: payment
    metrics_path: /metrics
    static_configs:
      - targets:
          - payment-a:9000

alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: replica
  alertmanagers:
    - static_configs:
        - targets:
            - am-1:9093
            - am-2:9093
~~~

### 4.2. Prometheus B: `prom-b.yml`

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  external_labels:
    cluster: production-a
    replica: prom-b

rule_files:
  - /etc/prometheus/rules/*.yml

scrape_configs:
  - job_name: checkout
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - checkout-a:8080
          - checkout-b:8080
        labels:
          team: payments

  - job_name: payment
    metrics_path: /metrics
    static_configs:
      - targets:
          - payment-a:9000

alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: replica
  alertmanagers:
    - static_configs:
        - targets:
            - am-1:9093
            - am-2:9093
~~~

### 4.3. Điều kiện để hai file cho cùng kết quả thu thập

| Thành phần | A và B | Lý do |
| --- | --- | --- |
| `job_name` | Giống | Cùng định danh job |
| Scrape targets | Giống tập mong muốn | Có coverage chồng lấp để dự phòng |
| `metrics_path`, scheme, params | Giống | Không thu những endpoints khác nhau |
| Service discovery config/filter | Giống | Cùng chọn target candidates |
| `relabel_configs` | Giống | Cùng target label identity |
| `metric_relabel_configs` | Giống | Không tạo hai tập metric families khác nhau |
| `scrape_interval/timeout` | Thường giống | So sánh data và dedup dễ hơn |
| `evaluation_interval` và rule files | Giống cho replicated rules | Cùng đánh giá những điều kiện alert |
| `external_labels.cluster` | **Giống** trong HA group | Xác định đây là cùng nhóm replicas |
| `external_labels.replica` | **Khác nhau** | Backend/sidecar phân biệt các bản sao |
| Local TSDB path/PV | **Khác storage vật lý** | Không tranh ghi và cùng hỏng |
| Local endpoint/listener | Riêng mỗi process | Có thể giám sát và kết nối độc lập |

**Chú ý:** path của rule file trong ví dụ phải có file thực. Nếu không có `/etc/prometheus/rules/*.yml` hoặc rules không hợp lệ, kiểm tra `promtool` có thể thất bại theo phiên bản. Bản ví dụ không kèm remote credentials và chưa phải manifest production hoàn chỉnh.

### 4.4. Kiểm tra cấu hình trước khi chạy

~~~bash
promtool check config /etc/prometheus/prom-a.yml
promtool check config /etc/prometheus/prom-b.yml
~~~

Công cụ này kiểm tra cú pháp và những rules được chỉ định; không tự chứng minh A/B có **cùng kết quả discovery động**, network reachability hay receiver dedup.

Trên production, thường sinh hai config từ **một template/Helm values có kiểm soát**, chỉ khác replica identity và những tham số hạ tầng bắt buộc.

## 5. Service discovery và nhãn series phải nhất quán

### 5.1. Cùng config chưa chắc cùng targets tại mọi thời điểm

Với static targets, sự tương đương dễ thấy. Với Kubernetes, Consul, file_sd hoặc cloud discovery:

- Mỗi replica có kết nối/discovery cache riêng.
- Một replica có thể tạm không truy cập API server/registry.
- RBAC/credentials khác nhau làm danh sách targets khác.
- Relabeling hoặc service discovery selectors khác nhau gây config drift.
- Một Pod có thể xuất hiện sớm hơn ở A so với B trong vài chu kỳ.

Mục tiêu **không phải cùng timestamp tuyệt đối**, mà là cùng **expected target set** và cùng semantics label sau khi discovery ổn định.

### 5.2. Target identity bao gồm các labels sau relabel

Ví dụ:

~~~text
up{job="checkout",instance="checkout-a:8080",team="payments"}
up{job="checkout",instance="checkout-b:8080",team="payments"}
~~~

Cả A và B nên có các bộ nhãn tương ứng trong **local TSDB**. Nếu A đổi `instance` thành pod IP còn B giữ service DNS, backend dedup có thể coi đây là **hai series khác nhau**, dù chúng cùng lấy dữ liệu một exporter.

Với service discovery, hãy kiểm tra `Targets` và `Service Discovery` UI **ở cả A và B**, và so labels sau target relabeling.

### 5.3. Không cố ép hai máy scrape cùng mili-giây

Hai replicas có thể bắt đầu vào những thời điểm khác nhau, có jitter scheduling, latency và phân bố target khác nhau. Do đó:

~~~text
A: 10:00:00 sample=1200
B: 10:00:07 sample=1205
A: 10:00:15 sample=1215
B: 10:00:22 sample=1222
~~~

Đây là dữ liệu **tương tự về hiện tượng**, không nhất thiết trùng timestamp hoặc giá trị từng sample. Backend HA dedup phải dùng cơ chế thích hợp, không thể đơn giản xóa mọi sample “nằm gần nhau dưới 1 giây” mà không hiểu rate/counter reset.

### 5.4. Hai target scrape ở hai phía không được biến thành một load-balanced endpoint mơ hồ

Nếu cả hai Prometheus scrape `metrics-lb:9000`, nhưng load balancer mỗi lần chọn **một exporter khác nhau**, cùng nhãn `instance="metrics-lb:9000"` có thể đại diện các nguồn vật lý khác nhau theo thời gian. Đó là vấn đề thiết kế target identity, dù có HA hay không.

Ưu tiên scrape endpoint ổn định của từng exporter/instance; khi dùng proxy/blackbox exporter, cấu hình nhãn `instance` để thể hiện đúng target được đo.

## 6. External labels nhận diện HA replica

### 6.1. Vai trò của `global.external_labels`

Cấu hình:

~~~yaml
global:
  external_labels:
    cluster: production-a
    replica: prom-a
~~~

giúp gắn nhận diện khi time series/alerts được **giao tiếp ra hệ thống bên ngoài** như remote write, federation hoặc Alertmanager (trừ các trường hợp label đã tồn tại/collision theo semantics cấu hình).

**Quan trọng:** `external_labels` **không phải nhãn mặc định được thêm vào mọi sample trong local TSDB**. Ví dụ trên A:

~~~promql
up{job="checkout"}
~~~

vẫn có thể trả:

~~~text
up{job="checkout",instance="checkout-a:8080",team="payments"} 1
~~~

chứ **không mặc nhiên** trả một sample mang `replica="prom-a"` trong local query. Nếu kiểm tra `up{replica="prom-a"}` ngay trên Prometheus A và thấy rỗng, không thể kết luận external labels bị bỏ qua ở tầng remote.

### 6.2. Cặp labels phải phù hợp receiver

Mô hình:

~~~text
A external: {cluster="production-a", replica="prom-a"}
B external: {cluster="production-a", replica="prom-b"}
~~~

Hai time series remote được phân biệt bằng `replica` trong khi `cluster` vẫn giữ ngữ nghĩa nhóm. Thanos Querier có thể dùng `replica` làm key dedup nếu cấu hình `--query.replica-label=replica`.

**Grafana Mimir HA tracker** thường mặc định dùng `cluster` và `__replica__` (khác với tên `replica` của ví dụ). Nếu chọn Mimir, phải **đổi external label name thành `__replica__`** hoặc **đổi cấu hình HA label name ở Mimir** để khớp; nếu không, backend có thể không dedup đúng.

### 6.3. Tránh label collision ngoài ý muốn

Nếu nguồn metrics đã có nhãn `replica` của ứng dụng, external label cùng tên có thể không được áp dụng như kỳ vọng theo cách hệ thống giao tiếp bên ngoài. Hãy đặt tên replica dành riêng cho HA có kiểm soát, hoặc loại/đổi nhãn gây collision sau khi hiểu yêu cầu truy vấn và remote dedup.

Không dùng `labeldrop replica` trong `metric_relabel_configs` để “giải quyết” HA: external label nằm ở giai đoạn khác, và xóa nhãn của metric có thể làm mất identity. Cần phân biệt label drop cho **alerts** với nhãn cần giữ ở **remote write**.

## 7. Alerting HA: hai máy cùng đánh giá rule nhưng không được page hai lần

Nếu hai Prometheus đều load cùng một rule:

~~~yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutInstanceDown
        expr: up{job="checkout"} == 0
        for: 3m
        labels:
          severity: page
          team: payments
        annotations:
          summary: "Target checkout {{ $labels.instance }} không scrape được"
~~~

thì A và B **tự đánh giá** biểu thức ấy trên TSDB riêng. Khi target thật bị down, cả hai có thể cùng firing. Đây là điều mong muốn đối với **tính sẵn sàng của rule evaluation**, nhưng nếu cấu hình sai thì on-call có thể nhận hai thông báo gần giống nhau.

### 7.1. Vì sao external replica label khiến hai alert khác nhau?

Mô hình labels trước khi gửi:

~~~text
Prometheus A alert:
  alertname=CheckoutInstanceDown
  instance=checkout-a:8080
  cluster=production-a
  replica=prom-a
  severity=page

Prometheus B alert:
  alertname=CheckoutInstanceDown
  instance=checkout-a:8080
  cluster=production-a
  replica=prom-b
  severity=page
~~~

Alertmanager nhận thấy **label sets khác nhau** vì `replica` khác, nên có thể coi đó là hai alert instances khác nhau, dù cùng một target thực. Cần chuẩn hóa labels cho hai bản sao **khi gửi alerts tới Alertmanager**.

### 7.2. `alert_relabel_configs` loại replica khỏi alert gửi đi

Trong hai cấu hình ở phần 4 đã có:

~~~yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: replica
~~~

Theo tài liệu Prometheus, **alert relabeling chạy sau khi thêm external labels** và **trước khi gửi Alertmanager**. Cặp A/B bây giờ gửi alerts có cùng labels ngoại trừ những khác biệt khác nếu có:

~~~text
alertname=CheckoutInstanceDown
instance=checkout-a:8080
cluster=production-a
severity=page
team=payments
~~~

**Chỉ xóa nhãn nhận diện bản sao Prometheus khỏi alert ở chặng này.** Giữ các nhãn có nghĩa như `cluster`, `namespace`, `service`, `instance`, `severity` để không gộp nhầm các sự cố khác nhau. Nếu backend dùng nhãn HA `__replica__`, alert relabel regex cũng phải đổi phù hợp.

Không xóa `replica` khỏi remote write series chỉ để giảm duplicate notification: đó là pipeline khác và có thể làm hỏng dedup dữ liệu metrics.

### 7.3. Không được đặt nhãn bản sao vào rule output không cần thiết

Nếu rule có:

~~~yaml
labels:
  replica: prom-a
~~~

hardcoded ở mỗi replica, hai alerts sẽ khác nhau ngay từ rule evaluation hoặc có conflict ngoài ý muốn; lúc này `alert_relabel_configs` có thể vẫn phải xử lý thêm nhãn và nhiều bất nhất. Nên để rule labels biểu diễn **sự cố cần xử lý** (cluster, service, instance, severity), không biểu diễn **tiến trình nào phát hiện**.

Nếu hai replicas có expression/rules khác nhau, gỡ replica label **không** biến chúng thành cùng cảnh báo đúng nghĩa. Cần đảm bảo config/rule drift được kiểm soát.

### 7.4. Alertmanager cũng cần HA, nhưng đó là một lớp khác

Một Alertmanager đơn lẻ vẫn là single point of failure cho notification delivery. Với nhiều Alertmanager peers:

~~~yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: replica
  alertmanagers:
    - static_configs:
        - targets:
            - am-1:9093
            - am-2:9093
            - am-3:9093
~~~

Mỗi Prometheus **nên gửi đến danh sách tất cả Alertmanager instances**, không trỏ một load balancer tới một thành viên ngẫu nhiên. Alertmanager HA sử dụng **gossip** để chia sẻ silences và trạng thái notification, mỗi instance có thể nhận alerts độc lập.

Điểm cần phân biệt:

| Cơ chế | Mục đích | Điều không giải quyết |
| --- | --- | --- |
| Hai Prometheus scrape độc lập | Tiếp tục thu thập/rule evaluation khi một server mất | Không tự cung cấp Alertmanager HA |
| Alert relabel drop replica | Tạo alert identity tương đương | Không sửa rule drift hoặc target labels khác |
| Alertmanager gossip cluster | HA notifications và dedup/group state | Không tự tạo metrics đã bỏ lỡ |
| Thanos/Mimir data dedup | Dedup time series metrics | Không thay thế Alertmanager notification dedup |

Trong **network partition** của Alertmanager cluster, vẫn có thể phát sinh **thông báo trùng**; HA notifications không phải một giao thức exactly-once tuyệt đối.

### 7.5. Lệnh kiểm tra rules

~~~bash
promtool check rules /etc/prometheus/rules/checkout.yml
promtool check config /etc/prometheus/prom-a.yml
promtool check config /etc/prometheus/prom-b.yml
~~~

Những lệnh này kiểm tra files được chỉ định trong lab/production theo quyền. Chúng không xác nhận Alertmanager đã gossip với peers hoặc notification dedup đúng; cần thử firing alert trong staging và kiểm tra thông báo thực.

## 8. Dedup metrics ở tầng query: load balancer không giống Thanos Query

### 8.1. Vì sao một load balancer trước Prometheus chưa đủ?

Giả sử Grafana dùng một URL:

~~~text
https://prometheus-query.example.com
       |
       +---- Prometheus A
       |
       +---- Prometheus B
~~~

Load balancer có thể chuyển từng HTTP request tới một server khỏe. Khi A chết, request tiếp theo tới B. Đây là **HA cho một HTTP endpoint**, nhưng:

- Nó **không hợp nhất** mẫu của hai TSDB.
- Truy vấn 24 giờ tới A chỉ thấy lịch sử của A; đến B chỉ thấy lịch sử của B.
- Nếu A có gap còn B không, load balancer không tự lấy dữ liệu B để lấp trong cùng query.
- Grafana panel có thể nhảy giữa các kết quả hơi khác nhau do lịch scrape/rule evaluation khác.

Dùng load balancer là một giải pháp đơn giản khi chấp nhận mỗi query đọc một replica bất kỳ; nó **không phải dedup/merge engine**.

### 8.2. Nếu hai replicas xuất hiện cùng trong kết quả, có thể đếm đôi

Ví dụ backend hiển thị cả hai series:

~~~text
http_requests_total{job="checkout",instance="a",replica="prom-a"} 1000
http_requests_total{job="checkout",instance="a",replica="prom-b"} 1005
~~~

Nếu thực hiện:

~~~promql
sum by(job) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

**mà tầng đọc chưa deduplicate**, phép `sum` có thể cộng đóng góp từ **cả hai replicas**, khiến request rate gần gấp đôi thực tế. Một số backend HA ingest chỉ giữ leader replica, còn một số query frontend sẽ gộp replicas theo cấu hình; **không thể kết luận từ việc label `replica` có mặt hay vắng mặt trong một panel đơn lẻ**.

Không cố chữa bằng:

~~~promql
sum without(replica) (http_requests_total)
~~~

vì `sum without(replica)` là **aggregation**, không phải HA dedup. Nó cộng hai bản sao thay vì chọn/hợp nhất data đúng ngữ nghĩa.

### 8.3. Thanos Query: dedup khi đọc

Một kiến trúc phổ biến:

~~~mermaid
flowchart LR
    A["Prometheus A + Sidecar"] -->|"StoreAPI"| T["Thanos Querier<br/>replica label dedup"]
    B["Prometheus B + Sidecar"] -->|"StoreAPI"| T
    T --> G["Grafana"]
    T --> API["PromQL API clients"]
~~~

Với hai replicas có external label `replica`, Thanos Query có thể cấu hình:

~~~bash
thanos query \
  --http-address=0.0.0.0:9090 \
  --query.replica-label=replica \
  --endpoint=thanos-sidecar-a:10901 \
  --endpoint=thanos-sidecar-b:10901
~~~

Đây là **minh họa flags chính liên quan query**, không phải một deployment Thanos production hoàn chỉnh. Sidecars cần đúng Prometheus/StoreAPI configuration, authentication, discovery và storage flags theo kiến trúc chọn. Chỉ hai endpoint local như ví dụ chưa có object storage, store gateways hoặc query HA.

Khi dedup được bật và cấu hình đúng replica label, Thanos có thể hiển thị **một series logic** cho hai replicas cùng cluster/identity, đồng thời tận dụng samples của bản sao còn sống để cải thiện continuity.

### 8.4. Dedup không có nghĩa hai scrape giống hệt nhau

Dữ liệu từ hai replicas thường lệch timestamps. Thanos có nhiều thuật toán dedup, ví dụ `penalty` và `chain` trong tài liệu hiện hành, với tradeoff khác nhau khi có gaps. Không có lời hứa rằng merge sẽ dựng lại các giá trị sample chính xác như thể chỉ tồn tại một Prometheus.

Dedup cần:

- Cùng metric name và target labels sau khi bỏ replica labels.
- Replica label **thật sự được khai báo** ở Query.
- Truy cập được các StoreAPI endpoints hợp lệ.
- Giới hạn timeout/partial response theo chính sách.
- Kiểm tra panels/SLI, nhất là counter resets và rate trên cửa sổ ngắn.

### 8.5. Tại sao query vẫn có thể bị thiếu nếu chỉ một replica hỏng?

Nếu query tới cả A và B nhưng:

- Thanos Querier không kết nối được B;
- Partial response bị chặn bởi chính sách;
- A đã bị hỏng trước khi B có đủ samples theo range selector;
- Hai replica không có cùng label sets;
- Cả hai cùng mất network tới exporter;

thì HA query vẫn có thể trả gap hoặc error. Đây là giới hạn kiến trúc, không phải lỗi của PromQL.

### 8.6. Bài kiểm tra dedup thực tế

Trong lab/backend có tùy chọn dedup:

1. Query một metric `up{job="checkout"}` **khi tắt dedup** và quan sát có hai replicas hay không.
2. **Bật dedup** và quan sát còn một logical series cho mỗi target mong đợi.
3. Cho Prometheus A ngừng có kiểm soát.
4. Xác minh B vẫn có samples, query vẫn trả được, nhưng đánh giá gaps/lags thực tế.
5. Khôi phục A và đảm bảo không phát sinh series trùng/mất nhãn bất thường.
6. Đối chiếu raw per-replica data khi debug một incident, đừng che hoàn toàn hai bản sao trong công cụ SRE.

## 9. Remote storage HA: Mimir không dedup giống Thanos Query

### 9.1. Cả A và B có thể cùng remote write

Ví dụ thêm vào cấu hình **cả hai** máy:

~~~yaml
remote_write:
  - url: https://mimir.example.com/api/v1/push
    remote_timeout: 30s
~~~

Đây là placeholder chưa có tenant/auth/TLS phù hợp. Mỗi Prometheus có WAL và queue manager riêng, vì vậy khi remote backend down cả A và B có thể tích lũy backlog độc lập.

Không coi hai luồng gửi giống nhau là “receiver sẽ tự biết chọn một” nếu chưa bật cơ chế HA tracker tương ứng.

### 9.2. Mimir HA tracker: một replica được chọn để ingest

Grafana Mimir có **distributor HA tracker** có thể xác định cặp replicas theo **cluster label** và **replica label**, rồi chọn một leader replica cho mỗi HA group. Các samples từ replica không được bầu thường bị bỏ ở tầng receiver để tránh lưu trùng.

Khi replica leader ngừng gửi, tracker có thể chuyển sang replica còn lại sau một khoảng timeout. Theo tài liệu Mimir hiện hành, **failover timeout mặc định khoảng 30 giây**; khi dùng scrape interval 15 giây, vẫn có thể mất một lần scrape quanh thời điểm chuyển đổi. Đây không phải chuyển đổi tức thời hay RPO tuyệt đối bằng 0.

Tác động:

- A và B **vẫn cùng scrape**.
- A và B **vẫn cùng gửi remote write traffic** tới receiver.
- Mimir HA tracker **có thể chỉ ingest một luồng** ở phía backend.
- Nhãn replica thường bị loại sau khi backend chấp nhận HA samples để biểu diễn một logical series.
- Khi leader đổi, các timestamp/rate có thể có một gap nhỏ cần tính trong range selector.

### 9.3. Nhãn mặc định của Mimir khác ví dụ Thanos

Tài liệu Grafana Mimir mặc định:

~~~yaml
global:
  external_labels:
    cluster: production-a
    __replica__: prom-a
~~~

và trên máy B:

~~~yaml
global:
  external_labels:
    cluster: production-a
    __replica__: prom-b
~~~

Nếu chọn tên label `replica` như ví dụ ban đầu, phải đổi **HA replica label name** ở Mimir, thay vì mong backend tự hiểu.

Các điều kiện để Mimir dedup:

- HA tracker được bật ở distributor và cho tenant tương ứng.
- Nhãn cluster/replica được gửi trong remote write requests.
- Hai máy dùng **cùng cluster ID**, **khác replica ID**.
- Cluster/replica label names khớp cấu hình backend.
- Dữ liệu trong batch tuân thủ HA label consistency mà receiver yêu cầu.
- Không bị `write_relabel_configs` vô tình loại nhãn HA.
- Endpoint/tenant và external labels không bị proxy hoặc receiver khác ghi đè.

Mimir có metric prefix `cortex_ha_tracker_` và trang trạng thái HA tracker tùy triển khai; dùng tài liệu backend để kiểm chứng leader, failover và rejected/accepted samples.

### 9.4. Mimir HA dedup không thay đổi local TSDB cost

Ngay cả khi Mimir chỉ ingest leader:

~~~text
Prometheus A -> Local TSDB A -> remote write A -+
                                              +-> Mimir HA tracker -> one stream
Prometheus B -> Local TSDB B -> remote write B -+
~~~

Hai machines vẫn phải scrape, giữ Head/WAL và duy trì local TSDB riêng. Mimir HA tracker **không giảm một nửa CPU/disk local**; nó giảm dữ liệu bị lưu trùng trong backend remote theo chính sách dedup.

### 9.5. Nếu backend không có HA dedup thì sao?

Bạn có thể thấy:

- Series trùng hiện diện với replica label khác nhau.
- Query SLI aggregate bị đếm đôi.
- Remote ingest/storage và query cost tăng gần theo số replicas.
- Nếu bỏ nhãn replica bằng write relabel không đúng, các samples có cùng label set nhưng timestamp lệch hoặc trùng có thể gây lỗi duplicate/out-of-order ở receiver.

Do đó, không xóa replica label để “làm hai series thành một”. Cần **một cơ chế dedup có semantics rõ ràng**, hoặc giới hạn mục đích dùng remote write có chủ đích.

## 10. Định lượng chi phí của hai Prometheus

### 10.1. Scrape traffic tăng

Giả sử mỗi target trả 10.000 samples mỗi 15 giây, có 30 targets:

~~~text
Một Prometheus:
  30 targets × 10.000 samples / 15s
  = 20.000 samples/giây (ước lượng ingest)

Hai Prometheus:
  A ≈ 20.000 samples/s
  B ≈ 20.000 samples/s
  Tổng ≈ 40.000 samples/s được thu bởi cả hai
~~~

Kết quả này **không nghĩa có 40.000 unique logical series/samples cần lưu ở backend dedup**. Nó mô tả tổng công việc thu thập trước dedup.

Mỗi exporter nhận **hai request scrape trong một chu kỳ khoảng 15 giây** thay vì một, trừ những biến thể về timing/lỗi. Scrape cũng có thể khiến ứng dụng tốn CPU để thu và serialize metrics.

### 10.2. Local TSDB/WAL thường gần gấp đôi tổng tài nguyên

Với hai máy độc lập:

- Mỗi máy cần CPU cho scrape, relabeling, rule evaluation, TSDB compaction.
- Mỗi máy cần memory cho Head series, chunks, index/caches và query nếu có.
- Mỗi máy có WAL và historical blocks riêng.
- Nếu remote write bật, có hai remote queues, retries và network egress.

Tổng disk/CPU **thường xấp xỉ tăng hai lần** so với một server cùng cấu hình, nhưng không phải hệ số chính xác do scrape phase, data compression, noise và rule evaluation khác nhau.

Sizing **mỗi** máy cho toàn bộ target workload; không chia đôi CPU/RAM vì nghĩ “HA pair sẽ mỗi người xử lý 50%”.

### 10.3. Ví dụ sizing volume

Giả sử một Prometheus cần trung bình 12 GiB local TSDB mỗi ngày và retention 15 ngày.

~~~text
Dữ liệu cơ sở mỗi replica: 12 × 15 = 180 GiB
Hai replicas: khoảng 2 × 180 = 360 GiB tổng raw data
~~~

Chưa tính WAL/checkpoints, compaction headroom, filesystem overhead, growth và biến động cardinality. **Không được** gán cho mỗi máy 90 GiB vì có hai bản sao — mỗi máy vẫn giữ phần lịch sử riêng.

Retention size nên tính với headroom; tài liệu Prometheus lưu ý local TSDB có thể cần dự phòng cho WAL và compaction. Thực tế đo trên staging/production telemetry rồi điều chỉnh.

### 10.4. CPU của exporter cũng phải tính

Hai Prometheus cùng request `/metrics` từ một exporter nặng có thể gây:

- CPU exporter tăng.
- Metrics endpoint mất nhiều thời gian render.
- GC/heap pressure ở Java service.
- Scrape timeouts gia tăng.
- Cả A và B đồng thời `up=0` nếu exporter không chịu tải.

Vì vậy cần kiểm tra `scrape_duration_seconds` và metrics của ứng dụng trước/sau triển khai HA; nếu exporter quá nặng, tối ưu instrumentation/collectors hoặc xem lại scrape interval theo SLO, không lấy việc drop samples **sau scrape** để cứu CPU exporter.

### 10.5. HA không giải quyết cardinality cao

Nếu application tạo `user_id`, `order_id` hoặc `trace_id` làm labels, hai Prometheus sẽ **cùng ingest hàng triệu series**. Cardinality thậm chí tăng tổng memory và remote write pressure trên cả cặp.

Giảm cardinality tại nguồn, chuẩn hóa route template và thiết kế labels vẫn là điều kiện tiên quyết cho HA có thể vận hành được.

## 11. Giám sát health của hai Prometheus và độ phủ scrape

Một cấu hình HA chỉ được xem là hoạt động tốt khi quan sát được:

1. **A còn sống và cấu hình đúng?**
2. **B còn sống và cấu hình đúng?**
3. **Cả hai có cùng expected target coverage?**
4. **Query/remote backend đang dedup đúng?**
5. **Alerts còn được gửi và không nhân đôi thông báo?**
6. **Khi một máy ngừng chạy, bản còn lại có đủ tài nguyên hoạt động độc lập?**

### 11.1. Đặt một giám sát ngoài cặp A/B

Cách đơn giản là có một Prometheus/monitor thứ ba (có thể là thành phần giám sát nền tảng) scrape cả A và B:

~~~yaml
scrape_configs:
  - job_name: prometheus-ha-replicas
    scrape_interval: 15s
    static_configs:
      - targets:
          - prom-a:9090
          - prom-b:9090
        labels:
          ha_group: production-a
~~~

Config này thuộc **hệ thống monitor độc lập**, không phải bài tập biến A/B thành ba replicas. Bằng cách đó, khi A chết, monitor vẫn nhìn thấy:

~~~promql
up{job="prometheus-ha-replicas",instance="prom-a:9090"} == 0
~~~

Nếu chỉ tự giám sát A bằng A và B bằng B, tiến trình đã chết không thể tự báo lỗi qua pipeline của nó. Monitoring từ bên ngoài giúp phát hiện sự cố ở tầng scraper.

### 11.2. Kiểm tra config reload và rule evaluation

Trên metrics của mỗi Prometheus:

~~~promql
prometheus_config_last_reload_successful
~~~

Nếu metric này tồn tại và có giá trị `0`, lần reload gần nhất thất bại. **Không** đồng nhất reload thành công với target discovery đúng hoặc rules có cùng biểu thức trên cả hai.

Theo dõi lỗi evaluation:

~~~promql
rate(prometheus_rule_evaluation_failures_total[5m])
~~~

Cần lọc theo `instance/job/replica` thực và kiểm tra tên metric trên phiên bản đang chạy. Nếu rule evaluation fail ở A mà B khỏe, HA có thể che một phần sự cố, nhưng vẫn phải sửa A để không còn một điểm yếu ẩn.

### 11.3. Đo active series và scrape pressure của từng replica

~~~promql
prometheus_tsdb_head_series
~~~

~~~promql
process_resident_memory_bytes
~~~

~~~promql
rate(process_cpu_seconds_total[5m])
~~~

~~~promql
sum by(job) (scrape_samples_scraped)
~~~

~~~promql
max by(job) (scrape_duration_seconds)
~~~

Những PromQL expressions này nên chạy trên **mỗi server riêng** hoặc trong data source không che replica bằng dedup, vì muốn so A với B. Nếu một replica có Head series thấp hơn hẳn, cần kiểm tra discovery drift, relabeling, scrape failures hoặc metric family differences.

**Lưu ý:** `prometheus_tsdb_head_series` là số series của toàn Prometheus instance; không trực tiếp có label `replica` chỉ vì đặt external_labels. Nếu đưa self-metrics tới hệ thống thứ ba có gắn các target labels `source_prometheus="prom-a"` và `source_prometheus="prom-b"`, có thể so theo nhãn đó.

### 11.4. So target count trên từng bản

Trên A:

~~~promql
count by(job) (up{job=~"checkout|payment"})
~~~

Trên B chạy **cùng query**. Kết quả lý tưởng có số targets giống nhau khi hệ thống ổn định. Tuy nhiên số targets giống nhau **chưa bảo đảm** chúng là cùng những instances; cần so labels trong Targets/Service Discovery UI.

Ví dụ:

~~~text
A: checkout-a, checkout-b, checkout-c => 3 targets
B: checkout-a, checkout-b, checkout-x => 3 targets
~~~

Cả hai đều trả `count=3` nhưng một phần target coverage đã lệch. Dùng API targets hoặc query `up` theo label sets để đối chiếu.

### 11.5. Quan sát raw replicas ở backend không dedup

Trong backend chứa cả hai replica labels (hoặc Thanos Query tạm tắt dedup để debug):

~~~promql
count by(cluster,replica) (
  up{job="checkout"}
)
~~~

Mỗi replica lý tưởng có cùng số targets. Nếu muốn xem một target có mặt ở cả hai:

~~~promql
count without(replica) (
  up{job="checkout"}
)
~~~

Giá trị mong đợi có thể là **2** cho từng bộ nhãn series nếu cả hai streams thực sự được giữ và chỉ khác `replica`. **Không dùng phép kiểm tra này trên Mimir đã HA-dedup**, vì Mimir có thể chỉ lưu một stream và bỏ replica label; khi đó kết quả 1 là behavior đúng.

Nếu cả hai replicas cùng mất một target khỏi discovery, series ấy **không có trong vector**; `count` không tự phát hiện “missing both”. Cần inventory/expected target data hoặc blackbox monitoring độc lập.

### 11.6. `max without(replica)(up)` không phải dedup phổ quát

Nếu backend giữ hai series:

~~~text
up{job="checkout",instance="a",replica="prom-a"} 1
up{job="checkout",instance="a",replica="prom-b"} 0
~~~

thì:

~~~promql
max without(replica) (
  up{job="checkout"}
)
~~~

trả 1, có thể diễn đạt “ít nhất một collector scrape được target”. Nhưng không phải cách dedup hợp lệ cho **mọi metric**, nhất là counters, histograms và rates.

Tương tự:

~~~promql
min without(replica) (
  up{job="checkout"}
)
~~~

trả 0, diễn đạt “ít nhất một replica đang scrape lỗi”, **không** phải tình trạng ứng dụng theo cách hợp nhất HA.

Để query metrics nghiệp vụ, ưu tiên tầng dedup chính thức phù hợp backend.

### 11.7. Theo dõi remote write độc lập

Nếu cả A/B remote write, trên từng máy xem:

~~~promql
prometheus_remote_storage_samples_pending
~~~

~~~promql
rate(prometheus_remote_storage_samples_failed_total[5m])
~~~

~~~promql
time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds
~~~

Metrics này phụ thuộc phiên bản; cần kiểm tra `/metrics` thực. Khi receiver lỗi, hai remote queues có thể có backlog khác nhau. Query layer vẫn có khả năng đọc local B trong khi receiver không có dữ liệu mới, nhưng việc đó phải được thiết kế, không mặc định.

## 12. Runbook: một Prometheus rơi khỏi cặp HA

### 12.1. Bước 1 — Xác minh máy lỗi

Ví dụ cảnh báo từ monitor thứ ba:

~~~text
up{job="prometheus-ha-replicas",instance="prom-a:9090"} = 0
up{job="prometheus-ha-replicas",instance="prom-b:9090"} = 1
~~~

Kiểm tra:

- Process A crash hay chỉ HTTP UI inaccessible?
- Pod/VM/node/disks/network của A có healthy không?
- B còn đang scrape tất cả expected targets không?
- B còn đánh giá rule và gửi alerts không?
- Các query frontends/backend có đang failover tới B không?

**Không vội restart cả A và B cùng lúc** chỉ vì một máy lỗi. Mục tiêu trước mắt là bảo toàn B khỏe.

### 12.2. Bước 2 — Đảm bảo B còn đủ năng lực

B vốn đã scrape cùng toàn bộ targets, nên **không cần nhận thêm target load** khi A hỏng. Tuy vậy B có thể phải gánh thêm **query traffic** nếu load balancer chuyển mọi yêu cầu sang B, hoặc nhiều alerting/API consumers hơn.

Kiểm tra CPU/memory/TSDB disk của B:

~~~promql
process_resident_memory_bytes
~~~

~~~promql
prometheus_tsdb_head_series
~~~

và dashboard query concurrency/latency theo bản triển khai thực.

### 12.3. Bước 3 — Kiểm chứng continuity ở đúng tầng query

Nếu Grafana trỏ load balancer chọn một Prometheus, đảm bảo load balancer bỏ A khỏi pool và query tới B. Nhưng cần phân biệt continuity từ B với **merge lịch sử** của A/B.

Nếu Grafana trỏ Thanos Query/Mimir:

- Kiểm tra sidecar/StoreAPI health hoặc Mimir HA tracker.
- Kiểm tra có một logical series per target sau dedup.
- So SLI/PromQL trên khoảng trước/sau A down.
- Nếu remote backend chọn A là leader, cần chờ backend phát hiện và chuyển B theo timeout.
- Không đổi nhãn cluster/replica khi failover; identity HA phải ổn định.

### 12.4. Bước 4 — Kiểm chứng alerting

Khi A down, B phải còn tự đánh giá rules và gửi tới **cả các Alertmanager peers theo config**. Xem Alertmanager UI/metrics và thử firing alert **chỉ trong môi trường được phép**.

Nếu alert từ B có nhãn `replica="prom-b"` còn alert từ A trước đó có `replica="prom-a"`, có nguy cơ hai instances. Kiểm tra `alert_relabel_configs` và Alertmanager labels.

### 12.5. Bước 5 — Khôi phục A

1. Chẩn đoán lỗi A theo logs, disk, config, memory/CPU.
2. Nếu TSDB corruption, ưu tiên backup/snapshot và quy trình phục hồi có phê duyệt; không xóa WAL/blocks tùy tiện.
3. Đảm bảo data path của A vẫn là **volume riêng**, không mount volume B.
4. Đảm bảo A có external label `replica=prom-a`, không trùng `prom-b`.
5. Khởi động và quan sát WAL replay/TSDB startup.
6. Xem target list và labels của A; so với B.
7. Kiểm tra Alertmanager/Thanos/Mimir không xuất hiện duplicate notifications/series.
8. Đánh giá một khoảng thời gian A down; những mốc A không scrape sẽ không tự xuất hiện trong **local TSDB của A**, dù B có đủ.

Nếu hệ thống long-term remote đã có dữ liệu B, đó là lý do kiến trúc HA có giá trị. Tuy nhiên đừng tự copy TSDB blocks từ B sang A mà không có quy trình được hỗ trợ.

### 12.6. Bước 6 — Đóng incident

Chỉ kết luận cặp HA đã phục hồi khi:

- A và B cùng scrape expected targets.
- Config/rules và label sets thống nhất, khác đúng replica identity.
- Cả hai có TSDB riêng, không lỗi WAL/compaction.
- Query/data dedup hoạt động chính xác.
- Alerting notifications không trùng ngoài ý muốn.
- Receiver remote/StoreAPI healthy nếu dùng.
- Có evidence về dữ liệu lịch sử bị thiếu hay còn đủ theo SLO.

## 13. Rolling upgrade và tránh downtime có chủ đích

### 13.1. Không nâng cấp đồng thời cả cặp

Quy trình an toàn tổng quát:

1. Kiểm tra changelog/compatibility và backup procedures của phiên bản sẽ dùng.
2. Đảm bảo B đang khỏe và có đủ targets/rules.
3. Đưa A ra khỏi HTTP load balancer/query pool nếu kiến trúc cần.
4. Upgrade/restart A, kiểm tra config, Targets và rule evaluation.
5. Đưa A lại vào pool; quan sát remote dedup, labels và alerts.
6. Sau khi A ổn định, mới upgrade B.
7. Kiểm tra hiệu năng, TSDB/retention và query consistency sau toàn bộ rollout.

Các bước phụ thuộc vào kiến trúc cụ thể: với Thanos Query, việc một sidecar tạm mất có thể tạo partial responses theo config; với Mimir cần xét HA leader switch. Rollout không bảo đảm zero gap mà không kiểm thử.

### 13.2. Đổi label/schema phải phối hợp hai replicas

Nếu A đổi label `uri` sang route template nhưng B còn xuất path raw, hai lần scrape cùng target có thể tạo tập series khác nhau, gây:

- Thanos không thể dedup series có labels khác.
- Mimir leader chuyển đổi khiến labels/dữ liệu thay đổi.
- Recording/alerting rules cho kết quả khác.
- Grafana vừa thấy metric cũ vừa metric mới.

Với thay đổi instrumentation, nên phối hợp exporter/service deployment và kiểm thử queries để hai Prometheus nhận cùng semantics; sự lệch vài chu kỳ có thể xảy ra, nhưng config drift kéo dài cần xử lý.

### 13.3. Reload config có thể không đồng bộ từng giây

A/B không phải một cụm consensus. Nếu push config mới tới cả hai gần như cùng lúc, có thể có thời gian một replica chạy config cũ. Nên có quy trình rollout/verification, lưu config version/checksum trong management system, và dùng alert cho reload failure.

**Không** xoá cả hai config để “đồng bộ”; ghi lại config source và thực hiện canary.

### 13.4. Test failover chủ động

Trong staging hoặc maintenance có quyền:

- Cho A ngừng hoạt động có kiểm soát.
- Đảm bảo B còn scrape và alerts.
- Query từ Grafana/backend, đo thời gian chuyển đổi và gaps.
- Đưa A trở lại, xác minh dedup và Alertmanager.
- Lặp lại với B để tránh giả định B luôn là standby.
- Ghi các failure modes chung: cả hai cùng mất discovery endpoint, cùng token hết hạn, cùng receiver outage.

Kết quả cần **thông số thật** về failover time, RPO và notification duplication, không chỉ một dấu tick “HA deployed”.

## 14. HA với sharding: khi hai máy không còn đủ hiệu năng

### 14.1. HA là sao chép; sharding là phân chia targets

| Kỹ thuật | Cách phân bổ | Mục tiêu |
| --- | --- | --- |
| Replicated scraping HA | A và B đều scrape tất cả targets | Chịu lỗi một scraper |
| Sharding | A scrape shard 0, B scrape shard 1 | Chia tải, tăng capacity |
| Sharding kết hợp HA | Hai replicas cho **mỗi** shard | Vừa chia tải vừa chịu lỗi |

Ví dụ 2 shards và 2 replicas/shard:

~~~text
Targets shard 0 -> prom-s0-a + prom-s0-b
Targets shard 1 -> prom-s1-a + prom-s1-b
~~~

Tổng cộng **4 Prometheus servers**. Cả hai replicas **trong cùng shard** phải scrape cùng targets, nhưng shard 0 và shard 1 có thể scrape hai subsets khác nhau.

### 14.2. Định danh HA group theo shard rất quan trọng

Nếu dùng backend kiểu Mimir HA tracker với `cluster` xác định **HA group**, đừng đặt tất cả bốn servers ở hai shards thành **một cluster HA tracker duy nhất**, nếu không backend có thể coi các streams từ shard khác là replicas và drop dữ liệu không trùng nhau.

Ví dụ dùng:

~~~text
prom-s0-a -> ha_group/cluster="prod-shard-0", replica="a"
prom-s0-b -> ha_group/cluster="prod-shard-0", replica="b"

prom-s1-a -> ha_group/cluster="prod-shard-1", replica="a"
prom-s1-b -> ha_group/cluster="prod-shard-1", replica="b"
~~~

Ở remote backend, tiếp tục giữ một nhãn môi trường chung như `environment="production"` để query tổng hợp toàn hệ thống. Tên thực của `cluster` và `replica` cần phù hợp vendor backend.

### 14.3. Lúc nào thêm shards thay vì chỉ tăng số HA replicas?

Nếu workload đã vượt CPU/memory/cardinality giới hạn của một Prometheus, thêm một replica thứ ba **vẫn khiến mỗi replica scrape toàn bộ targets**. Nó tăng redundancy nhưng **không giảm tải mỗi máy**.

Khi bottleneck là ingest capacity:

1. Loại high-cardinality labels/metrics dư ở nguồn.
2. Tối ưu scrape intervals và metric relabeling khi phù hợp.
3. Thiết kế target sharding nhất quán.
4. Đặt HA replicas trong từng shard theo SLO.
5. Kiểm tra global query/remote dedup labels chính xác.
6. Theo dõi skew giữa shards và replicas.

Không chọn cách chia shards mà quên xử lý expected target inventory: một target có thể bị **mất hoàn toàn** nếu thuật toán phân chia/discovery sai.

## 15. Các sai lầm phổ biến và cách sửa

| Sai lầm | Vì sao sai | Cách làm đúng |
| --- | --- | --- |
| Chỉ B scrape khi A chết | Có delay/hot history không đầy đủ | Cả hai scrape liên tục |
| A scrape nửa targets, B scrape nửa còn lại nhưng gọi là HA | Đó là sharding | Mỗi shard cần ít nhất hai replicas nếu muốn HA |
| Hai Prometheus cùng ghi một PV TSDB | Multi-writer không được hỗ trợ | PVC/data path riêng |
| Hai Pods trên cùng một node rồi gọi là HA | Node là SPOF | Anti-affinity/topology spread |
| External label `replica` giống nhau trên A/B | Backend không phân biệt replicas | Replica ID khác nhau |
| Cluster label khác nhau cho cùng một HA group | Không thể dedup như cùng nhóm | Cùng HA group label |
| Dùng `sum without(replica)` để dedup | Nó **cộng** hai streams | Dùng backend dedup chính thức |
| Chỉ đặt LB trước A/B rồi tuyên bố query merged | LB chọn backend, không merge lịch sử | Dùng Thanos/Mimir/query HA phù hợp |
| Mimir mặc định hiểu tên `replica` | Mimir mặc định mong `__replica__` | Đồng bộ label name/backend config |
| Xóa replica label trong remote write | Dễ gây duplicate/out-of-order và mất HA identity | Giữ labels theo backend HA protocol |
| Gửi alerts với nhãn replica khác | Alertmanager có thể coi là alert instances riêng | Alert relabel drop replica sau external labels |
| Drop cả cluster khỏi alert | Gộp nhầm sự cố hai cluster | Chỉ drop nhãn chuyên biệt của HA replica |
| Chỉ dùng một Alertmanager instance | Single point of failure notify | Alertmanager HA peers và send tới tất cả |
| Đặt LB giữa Prometheus và Alertmanager peers | Không đúng HA client behavior | Cấu hình danh sách Alertmanagers |
| Thấy `up{replica="a"}` rỗng ở A nên nghĩ external labels lỗi | External labels không mặc định gắn vào local samples | Kiểm tra outgoing labels/backend |
| Đếm targets chỉ bằng `count(up)` rồi nói coverage bằng nhau | Khác targets có thể cùng count | So target identities |
| Một replica `up=1` là đủ để kết luận target healthy toàn vùng | Hai replicas có network vantage khác nhau | Xem từng replica và blackbox/SLO |
| Chạy query rate trực tiếp trên raw 2 replicas rồi sum | Dễ double count | Dedup trước, aggregate sau |
| Khôi phục A bằng cách copy files TSDB của B vào directory A đang chạy | Corruption/identity/conflict | Restore theo quy trình hỗ trợ |
| Upgrade đồng thời cả hai | Mất HA trong maintenance | Rolling upgrade A rồi B |
| Thêm bản sao thứ ba để giảm tải mỗi scraper | Mỗi bản sao vẫn scrape all | Cần sharding |
| Giả định alert dedup luôn exactly-once | Partition có thể gây duplicate notification | Thiết kế nhận diện/monitor và chấp nhận semantics |
| Không kiểm tra remote write backlog từng replica | Một queue có thể bị kẹt riêng | Giám sát A/B độc lập |
| Không kiểm tra exporter CPU sau HA | Double scrape tạo thêm tải source | Benchmark exporter và scrape duration |

## 16. Bài thực hành triển khai và thử khả năng chịu lỗi

**Chỉ chạy các thao tác dừng service trên lab/staging được phép.** Không ngắt Prometheus, Alertmanager hoặc receiver production để chứng minh HA nếu chưa có quy trình change management.

### 16.1. Lab A — Hai Prometheus cùng thu thập targets

Chuẩn bị:

- Một exporter `demo-exporter:9100`.
- Hai Prometheus riêng biệt A và B.
- Hai data directories riêng, không mount chung.
- Cùng config scrape/rules, chỉ khác `external_labels.replica`.
- Ít nhất một PromQL panel hoặc HTTP API client cho từng instance.

Ví dụ job:

~~~yaml
scrape_configs:
  - job_name: demo
    scrape_interval: 15s
    static_configs:
      - targets:
          - demo-exporter:9100
~~~

Chạy `promtool check config` cho **cả hai configs**, rồi mở Targets UI ở A và B. Chạy trên từng server:

~~~promql
up{job="demo"}
~~~

~~~promql
scrape_samples_scraped{job="demo"}
~~~

Kiểm tra target labels giống nhau. Timestamp/value samples có thể lệch một chút; điều quan trọng là **cả hai independently scrape**.

### 16.2. Lab B — So sánh danh sách targets qua HTTP API

Với endpoint A/B có thể truy cập từ lab:

~~~bash
curl --fail --silent --show-error \
  'http://prom-a:9090/api/v1/targets?state=active' \
  | jq -r '.data.activeTargets[] | [.labels.job,.labels.instance,.health] | @tsv'
~~~

~~~bash
curl --fail --silent --show-error \
  'http://prom-b:9090/api/v1/targets?state=active' \
  | jq -r '.data.activeTargets[] | [.labels.job,.labels.instance,.health] | @tsv'
~~~

Output cho phép so **job/instance identities**, không chỉ counts. Nếu health khác nhau, xem lỗi scrape/reachability/rule relabel ở từng bản. Không ghi tokens hay dữ liệu nhạy cảm vào output chia sẻ.

Nếu cần so tự động, chuẩn hóa/sắp xếp tuples rồi diff trên máy lab, nhưng đừng lấy target health khác nhau một lần làm bằng chứng config drift: phải phân biệt khác nhau ở **target set** với một lỗi mạng tạm thời.

### 16.3. Lab C — Tắt A, B vẫn tiếp tục scrape

Khi cả A/B healthy:

1. Lưu giá trị và timestamp từ `up{job="demo"}` ở B.
2. Dừng A có kiểm soát trong lab.
3. Tiếp tục query B mỗi chu kỳ scrape.
4. Xác nhận B vẫn scrape target, `up=1` khi exporter khỏe.
5. Xác nhận `process_start_time_seconds` của B không đổi.
6. Kiểm tra query frontend chọn B hoặc dedup để không còn endpoint A gây error.
7. Khôi phục A.
8. Kiểm tra A quay lại scrape và data dedup vẫn đúng.

**Tiêu chí đạt:** khi A dừng, B không cần nhận lệnh takeover và vẫn có chuỗi samples của riêng nó. Không đòi local TSDB A tự chứa những samples B đã scrape trong thời gian A offline.

### 16.4. Lab D — Dedup raw HA series

Nếu backend test hỗ trợ truy vấn raw A+B, trước khi bật dedup:

~~~text
up{job="demo",instance="demo-exporter:9100",replica="prom-a"} 1
up{job="demo",instance="demo-exporter:9100",replica="prom-b"} 1
~~~

Sau khi bật dedup đúng backend/config, kỳ vọng **một logical series** cho `job/instance` đó. Không thực hiện `sum without(replica)` để “ẩn” bản sao; nó cho 2 thay vì 1 với `up=1`.

Thử mô phỏng lỗi A và quan sát backend có chuyển sang mẫu của B trong khoảng phù hợp, rồi kiểm tra chỗ gaps. Nếu backend Mimir chỉ giữ elected replica, cần kiểm tra HA tracker bằng metrics/trạng thái riêng; query raw có thể đã chỉ có một stream ngay từ đầu.

### 16.5. Lab E — Alertmanager dedup

Trong lab:

1. Cấu hình alerting rule `CheckoutInstanceDown` giống nhau trên A/B.
2. Cấu hình `alert_relabel_configs` loại nhãn replica chỉ trên alerts.
3. Gửi tới hai Alertmanager peers đã thiết lập cluster.
4. Gây lỗi demo target có kiểm soát, không ảnh hưởng production.
5. Kiểm tra nhận một alert logical identity từ hai sources.
6. Quan sát notifications, group states, silences và logs của Alertmanager.
7. Tắt A, xác nhận B tiếp tục gửi alerts.
8. Khôi phục target và xác nhận resolution behavior.

**Tiêu chí đạt:** một sự cố có alert identity đúng; không bỏ mất cluster/instance; notifications không nhân đôi trong điều kiện HA bình thường. Trong network partition, duplicate notifications vẫn có thể xảy ra.

### 16.6. Lab F — Sharding có HA

Chia 20 targets giả thành hai shards theo một quy tắc **ổn định**. Triển khai:

~~~text
shard 0: prom-s0-a + prom-s0-b
shard 1: prom-s1-a + prom-s1-b
~~~

Kiểm tra mỗi target thuộc đúng một shard, đồng thời xuất hiện trên **cả hai replicas của shard đó**. Nếu dùng Mimir HA tracker, mỗi shard phải là một HA group riêng, tránh drop dữ liệu của shard khác.

## 17. Câu hỏi kiểm tra và đáp án

### Câu 1 — Hai Prometheus có thay phiên scrape?

Trong HA replicated scraping, A và B có mặc định tự bầu leader để chỉ một máy scrape không?

**Đáp án:** Không. A và B **cùng scrape liên tục**, độc lập, nhằm bảo vệ thu thập và rule evaluation khi một máy lỗi.

### Câu 2 — HA so với sharding

A scrape 50 targets đầu, B scrape 50 targets sau; khi A chết còn mất 50 targets. Có phải HA đúng mục tiêu không?

**Đáp án:** Không. Đây là **sharding**. Muốn chịu lỗi một scraper, mỗi shard phải có bản sao khác cùng scrape targets của shard đó.

### Câu 3 — TSDB path

Hai Pods dùng chung một RWX volume và cùng `--storage.tsdb.path=/data` có được không?

**Đáp án:** Không. TSDB local không hỗ trợ multi-writer. Cần volumes/paths độc lập cho mỗi Prometheus.

### Câu 4 — External label trong local PromQL

A khai báo `external_labels: {replica: prom-a}`. Truy vấn local `up{replica="prom-a"}` chắc chắn có kết quả không?

**Đáp án:** Không. External labels được áp dụng cho dữ liệu/alerts gửi ra hệ thống bên ngoài, không mặc nhiên thêm vào samples của local TSDB.

### Câu 5 — Hai labels quan trọng

A dùng `cluster=production-a,replica=prom-a`, B dùng `cluster=production-b,replica=prom-b`. Backend coi là cùng HA group không?

**Đáp án:** Thường **không**, vì `cluster` khác. Hai replicas cùng HA group cần cluster ID giống nhau, replica ID riêng.

### Câu 6 — Hai replica IDs trùng nhau

A và B cùng khai báo `replica=prom-a`. Hậu quả gì?

**Đáp án:** Query/remote backend không phân biệt đúng hai bản sao; HA dedup và nguồn dữ liệu có thể sai. Mỗi replica phải có ID riêng.

### Câu 7 — Cùng count, khác target set

A có các targets `a,b,c`, B có `a,b,x`. Cả hai có `count(up)=3`. Đã đạt coverage HA chưa?

**Đáp án:** Chưa. Cần so **target identity/labels**, không chỉ số lượng.

### Câu 8 — Scrape timestamps

A scrape lúc 10:00:00, B scrape lúc 10:00:07. Có phải một trong hai cấu hình sai?

**Đáp án:** Không nhất thiết. Hai Prometheus lập lịch độc lập; thời điểm scrape có thể lệch.

### Câu 9 — Alert trùng từ hai replicas

Hai alerts chỉ khác external label `replica`. Cần sửa ở đâu?

**Đáp án:** Có thể dùng `alert_relabel_configs` để drop replica label **sau external labels, trước Alertmanager**, giữ nguyên những labels mô tả sự cố.

### Câu 10 — Alertmanager chỉ có một instance

Hai Prometheus gửi alerts tới một Alertmanager duy nhất. Khi Alertmanager down, hệ thống vẫn có HA notifications không?

**Đáp án:** Không. Cần Alertmanager HA peers và mỗi Prometheus gửi tới danh sách các instances theo tài liệu.

### Câu 11 — LB và gap

Grafana dùng load balancer trỏ A hoặc B. A mất một khoảng dữ liệu nhưng B có đủ. LB có tự merge lại khoảng A thiếu không?

**Đáp án:** Không. LB chỉ chọn endpoint. Muốn gộp/dedup lịch sử cần một query/remote backend được thiết kế cho việc đó.

### Câu 12 — Sum without replica

Backend giữ hai streams `up=1`. `sum without(replica)(up)` có trả logical `up=1` không?

**Đáp án:** Không. Nó cộng 1+1 thành 2, không phải HA dedup.

### Câu 13 — Thanos replica label

Thanos Query cần biết label nào là replica để dedup?

**Đáp án:** Có, ví dụ `--query.replica-label=replica` khi hai streams chỉ khác nhãn `replica` và các labels khác đồng nhất.

### Câu 14 — Mimir defaults

Mimir HA tracker mặc định dùng tên replica label nào?

**Đáp án:** Theo tài liệu Mimir hiện hành, mặc định là **`__replica__`**, đi cùng `cluster`. Có thể cấu hình khác, nhưng sender/backend phải khớp.

### Câu 15 — Mimir có bỏ gửi duplicate không?

Nếu Mimir dedup bằng cách chọn một replica ingest, B có ngừng scrape và ngừng remote write không?

**Đáp án:** Không. A/B vẫn scrape và gửi. Mimir giảm **dữ liệu được ingest** ở backend theo HA tracker, không loại chi phí scraper/egress ban đầu.

### Câu 16 — Mimir failover

Leader A ngừng gửi, Mimir chuyển sang B. Có thể có một scrape gap nhỏ không?

**Đáp án:** Có, tùy failover timeout và scrape interval. Không coi HA dedup là zero-gap tuyệt đối.

### Câu 17 — Chi phí hai replicas

30 targets × 10.000 samples mỗi 15 giây. Mỗi Prometheus có tốc độ ước tính bao nhiêu? Cả cặp?

**Đáp án:** Mỗi replica khoảng **20.000 samples/s**; hai máy tổng khoảng **40.000 samples/s** trước dedup.

### Câu 18 — Capacity của mỗi máy

Một Prometheus cần 8 GiB RAM để scrape đủ targets. Khi chạy A/B, có thể cấp 4 GiB mỗi máy và vẫn đạt HA không?

**Đáp án:** Không theo cách chia đôi đó. Mỗi máy vẫn scrape **toàn bộ targets**, cần sizing đủ workload riêng với headroom.

### Câu 19 — Exporter load

Tại sao sau khi thêm B, `scrape_duration_seconds` tăng ở cả hai?

**Đáp án:** Exporter có thể phải phục vụ gấp đôi requests, tăng CPU/serialization/GC/network. Cần đo nguồn, tối ưu collectors/metrics và scrape intervals theo SLO.

### Câu 20 — HA không sửa metric cardinality

Hai Prometheus giúp giảm số series do nhãn `order_id` không?

**Đáp án:** Không. Cả hai cùng chịu cardinality cao; cần sửa instrumentation/labels tại nguồn.

### Câu 21 — A hỏng

A đột ngột down, B đang scrape khỏe. B có cần một lệnh takeover targets trước khi có samples tiếp theo không?

**Đáp án:** Không. B đã scrape độc lập từ trước và tiếp tục theo lịch của mình.

### Câu 22 — Alerting rules bị drift

A và B dùng cùng metric nhưng A đánh giá threshold 5% lỗi còn B 10%. Gỡ replica label trước Alertmanager có làm alerts chính xác đồng nhất không?

**Đáp án:** Không. Cần đồng bộ rule/config semantics; relabeling chỉ thay label identity khi gửi, không sửa expression khác nhau.

### Câu 23 — Shard HA grouping

Bạn có hai shards, mỗi shard hai replicas, nhưng cấu hình Mimir cùng `cluster=prod` cho cả bốn. Có rủi ro gì?

**Đáp án:** HA tracker có thể coi hai shards khác nhau là **cùng một nhóm replicas** và drop dữ liệu của một shard. Cần HA group ID riêng per shard, cùng một nhãn environment để query tổng hợp.

### Câu 24 — Monitoring từ A

Nếu A tự scrape `prom-a:9090`, khi A hỏng nó có tự gửi `up=0` của chính mình không?

**Đáp án:** Không. Cần một monitor từ bên ngoài hoặc B/third-party scrape A để phát hiện liveness, cộng expected inventory.

### Câu 25 — Recovery local history

A down một giờ; B vẫn scrape. Khởi động lại A có làm TSDB local A tự bổ sung mọi mốc B đã scrape không?

**Đáp án:** Không. Hai TSDB độc lập, A không tự nhập lịch sử từ B. Query HA/backend có thể dùng dữ liệu B nếu được cấu hình.

### Câu 26 — Alertmanager split brain

Khi Alertmanager cluster bị network partition, thông báo trùng có thể xuất hiện không?

**Đáp án:** Có thể. HA gossip/dedup không cam kết exactly-once trong mọi network partition.

## 18. Checklist nghiệm thu HA replicated scraping

- [ ] Có ít nhất hai Prometheus instances độc lập thật sự.
- [ ] A và B đều scrape **toàn bộ expected targets của cùng HA group**.
- [ ] Không nhầm sharding với replicated scraping.
- [ ] Không có cơ chế “chỉ standby scrape khi primary chết” nếu yêu cầu hot HA.
- [ ] Cấu hình service discovery/scrape path/target relabel/metric relabel tương đương.
- [ ] So target **identities** chứ không chỉ count.
- [ ] Kiểm tra `up` và scrape duration của cả hai.
- [ ] Mỗi replica có TSDB/WAL writable path và PVC/disk riêng.
- [ ] Không dùng NFS/EFS như shared writable TSDB.
- [ ] Hai replicas ở những failure domains phù hợp SLO.
- [ ] Mỗi replica có đủ CPU, RAM và disk cho toàn workload.
- [ ] Kiểm tra exporter xử lý được gấp đôi scrape load.
- [ ] Giữ `cluster` giống nhau cho các replicas của cùng HA group.
- [ ] Giữ `replica`/`__replica__` khác nhau giữa replicas.
- [ ] Không giả định external labels xuất hiện trong local TSDB.
- [ ] Không có collision với nhãn replica do ứng dụng/exporter tự tạo.
- [ ] Query/remote backend có HA dedup phù hợp và được bật.
- [ ] Đối chiếu tên replica label Thanos và Mimir theo backend.
- [ ] Không dùng `sum without(replica)` như cách dedup metrics.
- [ ] Nếu dùng Mimir HA tracker, kiểm tra elected replica/failover và tenant.
- [ ] Nếu dùng Thanos Querier, kiểm tra StoreAPI health và dedup behavior.
- [ ] Nếu dùng load balancer, hiểu rằng nó không merge TSDB histories.
- [ ] Cả hai dùng recording/alerting rules đồng nhất.
- [ ] Alert relabel xử lý replica label **sau external labels**.
- [ ] Giữ cluster/instance/service/severity labels trên alerts.
- [ ] Alertmanager triển khai HA peers nếu SLO notifications yêu cầu.
- [ ] Mỗi Prometheus gửi alerts tới **tất cả** Alertmanager instances, không qua LB giữa các peers.
- [ ] Chấp nhận/giám sát nguy cơ duplicate notifications khi Alertmanager partition.
- [ ] Giám sát độc lập việc từng Prometheus down hoặc mất target coverage.
- [ ] Giám sát config reload, rule failures và resource pressure theo replica.
- [ ] Giám sát remote write pending/errors/lag ở cả A và B nếu sử dụng.
- [ ] Thử dừng A trong lab và xác nhận B vẫn scrape/rules/alerts.
- [ ] Thử dừng B trong lab để kiểm chứng chiều ngược lại.
- [ ] Đo query continuity, remote HA failover delay và SLI gaps thực tế.
- [ ] Thực hiện rolling upgrade A rồi B, không đồng thời cả cặp.
- [ ] Không tự copy files TSDB của replica còn sống sang replica đã hỏng.
- [ ] Nếu sharding, mỗi shard có HA group ID riêng trên receiver.
- [ ] Hạn chế label cardinality và metric families từ ứng dụng thay vì tăng replicas vô hạn.
- [ ] Có runbook, owner, capacity budget, RPO/SLO và backup/restore procedure.
- [ ] Kiểm thử config/rules bằng `promtool` và hành vi thực trên staging trước production.

**Ghi nhớ:** **Hai máy Prometheus trong HA replicated scraping không chia đôi công việc và không cần leader election: mỗi máy luôn thu thập cùng tập targets và giữ TSDB riêng.** Điều này bảo vệ dữ liệu và rule evaluation trước lỗi một máy, nhưng đồng thời tăng tải lên exporters, CPU/RAM/disk và remote write. Để có trải nghiệm vận hành hoàn chỉnh, cần cấu hình đúng **replica identity**, **query/remote dedup** và **Alertmanager HA/dedup**. Khi workload vượt khả năng một máy, bổ sung **sharding với ít nhất hai replicas cho mỗi shard**, không chỉ thêm bản sao rồi mong ingestion mỗi máy giảm.

## Tài liệu tham khảo

- [Prometheus — Configuration: external_labels, relabeling và alert_relabel_configs](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — Alertmanager: deduplication, grouping, HA và gửi alerts đến mọi peer](https://prometheus.io/docs/alerting/latest/alertmanager/)
- [Prometheus — Alertmanager High Availability: gossip, peer flags và client behavior](https://prometheus.io/docs/alerting/latest/high_availability/)
- [Prometheus — Alerting rules: rule evaluation và annotations](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — Storage: local TSDB và giới hạn filesystem](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus — PromQL basics: range vectors, labels, staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — Command-line promtool check config/rules](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
- [Thanos — Query: deduplication theo replica labels, thuật toán và partial response](https://thanos.io/tip/components/query.md/)
- [Grafana Mimir — High-availability deduplication và HA tracker](https://grafana.com/docs/mimir/latest/configure/configure-high-availability-deduplication/)
- [Grafana Mimir Helm — Configure HA deduplication labels](https://grafana.com/docs/helm-charts/mimir-distributed/latest/run-production-environment-with-helm/configure-helm-ha-deduplication/)
- [Kubernetes — Pod Topology Spread Constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/)
- [Kubernetes — StatefulSet và persistent storage per replica](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/)
