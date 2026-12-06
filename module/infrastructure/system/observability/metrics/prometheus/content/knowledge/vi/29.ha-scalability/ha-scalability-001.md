# Mục tiêu dự phòng thu thập và khả năng tiếp tục truy vấn khi mất máy

## Mục tiêu học tập và phạm vi

Prometheus được thiết kế để hoạt động độc lập: mỗi Server chủ động **service discovery, scrape, relabeling, lưu TSDB/WAL, đánh giá PromQL và rules**. Tính độc lập giúp hệ thống dễ triển khai và giảm phụ thuộc mạng, nhưng **local TSDB không phải hệ thống lưu trữ phân tán hoặc tự nhân bản**. Khi một máy Prometheus hỏng, các samples chỉ có trên đĩa máy đó không tự xuất hiện ở máy khác.

Vì vậy, **high availability (HA)** cho Prometheus cần được chia thành những yêu cầu khác nhau:

- **Dự phòng thu thập:** Khi một process/node Prometheus chết, một process khác vẫn scrape cùng targets để tiếp tục ghi nhận metrics.
- **Duy trì khả năng truy vấn:** Grafana, CLI và ứng dụng dùng PromQL có thể truy cập dữ liệu qua một điểm query còn hoạt động.
- **Tính liên tục của dữ liệu:** Query vẫn thấy các samples đúng của khoảng thời gian yêu cầu, không bị mất hoặc bị nhân đôi khi chuyển qua các replicas.
- **Duy trì cảnh báo:** Rules tiếp tục được đánh giá, alerts đến Alertmanager và notification không bị mất hoặc nhân đôi không kiểm soát.
- **Độ bền dữ liệu lịch sử:** Sự cố đĩa/node không khiến lịch sử vượt quá RPO đã thỏa thuận; đây là trách nhiệm khác với việc có hai scrapers.
- **Khả năng mở rộng:** Khi một Prometheus đã chạm giới hạn memory, CPU, cardinality, ingest hoặc query, có phương án sharding và phân lớp, không chỉ thêm HA replicas.

Bài thuộc chương **HA và mở rộng** của mô-đun `OBSERVABILITY_METRICS_PROMETHEUS`, gắn mô hình scrape, discovery/relabeling, PromQL, recording/alerting rules, TSDB, Grafana và hiệu năng/cardinality với mục tiêu **tiếp tục thu thập và truy vấn khi mất một máy**.

Sau bài này, bạn có thể:

1. Đặt mục tiêu HA thành **SLI/SLO, RTO, RPO, failure domain** có thể kiểm chứng.
2. Mô tả cặp Prometheus **active–active scrape độc lập** và giới hạn của local TSDB.
3. Thiết kế hai replicas có scrape configs tương đương, dữ liệu label hợp lệ và `external_labels` phân biệt nguồn.
4. Chọn giữa **truy vấn trực tiếp qua load balancer**, query federation hoặc **query layer có HA dedup**.
5. Phân tích double counting, khác biệt timestamp giữa replicas và những gaps khi mất một nguồn.
6. Phân biệt HA cho **scraping**, **querying**, **alert evaluation** và **Alertmanager**.
7. Giải thích vì sao hai replicas cùng một máy/PVC/availability zone chưa thỏa yêu cầu chịu lỗi tương ứng.
8. Thực hành kiểm tra `/-/ready`, `up`, `prometheus_build_info`, `/api/v1/targets` và khả năng phục hồi trước/sau một lỗi giả lập.
9. Viết runbook kiểm chứng failover không làm mất dữ liệu/che lỗi bằng partial response.
10. Phân biệt **HA replication** với **sharding để scale**, và xác định những trade-off chi phí.

**Giới hạn quan trọng:** Hai Prometheus Servers có cùng cấu hình scrape **không tự hình thành clustered TSDB**, **không tự gộp samples**, **không cung cấp query HA endpoint** và **không tự backup dữ liệu cho nhau**. Các chức năng này phải được thiết kế ở đúng tầng.

## 1. Hai câu hỏi đầu tiên: thứ gì bị mất và điều gì phải còn?

### 1.1. “Mất máy” có nhiều mức độ

| Sự cố | Ví dụ | Phạm vi ảnh hưởng |
|---|---|---|
| Process Prometheus crash | Container OOMKilled, segmentation fault, kill | Một process; PV có thể còn |
| Node vật lý/VM hỏng | Host không phản hồi, NIC chết | Tất cả containers cùng node |
| Disk/PV hỏng | Block device lỗi, PVC không mount | Dữ liệu chỉ trên volume đó |
| AZ/rack mất | Rack power hoặc AZ outage | Nhiều nodes/PVs cùng failure domain |
| Network partition | Một replica không tới targets hoặc receiver | Có thể chỉ mất một hướng mạng |
| Load balancer/proxy lỗi | Gateway query không route | Mất đường truy vấn dù replicas còn sống |
| Backend query/storage lỗi | Thanos Query/remote storage/querier down | Lớp tổng hợp không phục vụ queries |
| Target/exporter lỗi | Ứng dụng không xuất `/metrics` | Cả hai scrapers đều không có dữ liệu mới |
| Lỗi cấu hình chung | Cả hai replicas nạp YAML hỏng hoặc drop target | HA không bảo vệ được lỗi tương quan |
| Credential hết hạn | Shared TLS token hết hạn, cùng secret | Các replicas hỏng đồng thời |

Vì vậy hỏi “có hai pods chưa?” là chưa đủ. Phải hỏi **hai pods độc lập trước loại lỗi nào** và **đường query có phụ thuộc thành phần duy nhất không**.

### 1.2. Bốn chỉ tiêu cần định nghĩa riêng

**Scrape continuity:** Có ít nhất một replica scrape thành công target cần giám sát trong cửa sổ quan sát.

**Query availability:** Một request PromQL hợp lệ qua query entrypoint trả kết quả phù hợp deadline/SLO (không chỉ HTTP 200 rỗng).

**Data completeness:** Các time series liên quan còn đủ samples trong time range và không bị đếm đôi do HA.

**Alert continuity:** Một sự cố có thể được phát hiện và thông báo đúng qua rule evaluator và Alertmanager khi một thành phần chết.

Ví dụ giả định:

~~~text
Scrape interval mỗi replica:        15s
Mục tiêu scrape continuity:         không mất hơn 2 chu kỳ scrape do lỗi một máy
Query availability SLO:             99.9% trong 30 ngày
Query failover RTO:                 <= 60s sau một replica bị mất
RPO cho historical metric samples:  được đánh giá riêng theo backend/backup
Notification duplication:           phải được đo và hạn chế khi HA chuyển đổi
~~~

Các giá trị trên là **mục tiêu minh họa**, không phải chuẩn Prometheus hay cam kết tự động đạt được với hai replicas. RTO là thời gian phục hồi dịch vụ; RPO mô tả khoảng dữ liệu có thể mất. Việc hai replicas cùng scrape giúp giảm rủi ro nhưng **không biến RPO thành zero** khi target, volume hoặc mạng gặp lỗi đồng thời.

### 1.3. Phân biệt “vẫn query được” và “query trả dữ liệu đầy đủ”

Một load balancer có thể chuyển request `/api/v1/query` từ Prometheus A sang B khi A chết, vì cả hai đều có query API. Nhưng nếu B bị lỗi scrape ở 10:00–10:05, B **không có samples** của khoảng đó chỉ vì A từng thu được. Sau failover, query HTTP có thể trả 200 nhưng **dữ liệu trong kết quả có gap**.

Một query layer có thể fan-out tới nhiều nguồn và deduplicate dữ liệu giữa hai replicas. Nhưng nếu không còn nguồn nào có sample ở một khoảng, query layer **không thể tái tạo những samples chưa được ghi**. HA query ≠ hứa không có gaps trong mọi lỗi.

### 1.4. Mức bảo đảm thực tế

| Mục tiêu | Hai Server cùng scrape | Cần thêm gì nếu yêu cầu cao |
|---|---|---|
| Có một scraper còn hoạt động khi một chết | Có thể, nếu độc lập và scrape được target | Placement/health/SD và kiểm thử failover |
| PromQL HTTP endpoint vẫn hoạt động | Mỗi replica có API riêng | LB/failover DNS hoặc một query frontend HA |
| Query qua dữ liệu kết hợp cả hai replicas | **Không tự có** | Query layer/remote backend có dedup |
| Không double count hai nguồn tương đương | **Không tự có** | Replica label và dedup đã cấu hình/kiểm thử |
| Lịch sử của A có trên đĩa B | **Không** | Backend/replication/backup phù hợp |
| Alert đến đúng một notification | Không thể suy chỉ từ HA Server | Alertmanager HA và alert-label consistency |
| Chịu lỗi AZ | Chưa chắc | Replicas, storage, query, AM tách failure domain |
| Mở rộng ingest capacity gấp đôi | Không khi cả hai scrape cùng targets | Sharding/partitioning |

## 2. Kiến trúc cơ bản: hai Prometheus Servers cùng scrape

### 2.1. Active–active independent replicas

Một mô hình HA phổ biến:

~~~mermaid
flowchart TB
  subgraph T["Targets / Exporters"]
    E1["api-1 /metrics"]
    E2["api-2 /metrics"]
  end
  subgraph ZA["AZ A"]
    PA["Prometheus A<br/>Scrape + Rules + TSDB A"]
    DA[("Persistent Volume A")]
    PA --- DA
  end
  subgraph ZB["AZ B"]
    PB["Prometheus B<br/>Scrape + Rules + TSDB B"]
    DB[("Persistent Volume B")]
    PB --- DB
  end
  E1 --> PA
  E2 --> PA
  E1 --> PB
  E2 --> PB
~~~

Cả A và B đồng thời chạy, không đợi failover mới bắt đầu scrape. Mỗi process có **storage riêng**, scheduler riêng và samples riêng. Vì scrape interval alignment, độ trễ mạng và thời điểm target phản hồi khác nhau, hai bộ samples **thường không có timestamp trùng tuyệt đối**.

Tài liệu FAQ Prometheus khuyến nghị chạy **các Prometheus Servers cấu hình tương đương trên hai hoặc nhiều máy riêng biệt** để đạt HA thu thập. <https://prometheus.io/docs/introduction/faq/>

### 2.2. Vì sao active–active thường đơn giản hơn active–passive?

Nếu chỉ một replica active scrape:

- Passive có thể chưa có đủ TSDB history khi failover.
- Cần cơ chế leader election/cutover để bắt đầu scrape kịp.
- Có thể có khoảng trống metrics khi passive warm up.
- Nếu chuyển quyền ghi vào chung một storage directory, gặp rủi ro lock/single-writer.

Hai scrapers độc lập không cần cùng điều khiển leader, vẫn có data trước khi A chết. Đổi lại, họ **nhân đôi scrape traffic, samples và chi phí TSDB**, trừ khi backend có dedup hoặc workload được chia theo mục tiêu khác.

### 2.3. Tính độc lập không chỉ là pod count

Hai Prometheus trên cùng một máy hoặc cùng AZ sẽ cùng chịu lỗi ở tầng đó. Với Kubernetes, xét:

- Hai replicas được đặt ở **khác nodes/zone** qua anti-affinity/topology spread phù hợp.
- Mỗi replica dùng **PVC riêng**, không mount chung directory cho cả hai writers.
- Resource requests/limits đủ tránh cả hai OOM khi tải tăng.
- Có PodDisruptionBudget và rollout strategy để không tự giết cả hai cùng lúc.
- Một instance chậm do scrape cardinality cao không làm “đơ” instance khác vì cùng node CPU/disk.
- Cả hai có RBAC, DNS và network tới exporters trong vùng mình cần.
- Config/relabel shared được kiểm thử để tránh **lỗi cùng lúc**.

HA bảo vệ lỗi thành phần độc lập; các lỗi cấu hình, target, network policy hoặc credentials chung phải có biện pháp giảm **correlated failure**.

### 2.4. Không sao chép một WAL/TSDB live để “nhân bản”

Local Prometheus storage không clustered/replicated và phải được vận hành như **single-node database**. Không cho hai processes cùng ghi vào `storage.tsdb.path`/PVC, không gắn NFS share writable chung làm nơi “chia sẻ metrics” và không đồng bộ tùy tiện các files `wal/`/`chunks_head/` khi TSDB đang hoạt động.

Nếu cần backup, dùng snapshot/restore nhất quán theo hướng dẫn storage. Nếu cần query dài hạn qua nhiều replicas, chọn backend/query layer phù hợp. **Dự phòng thu thập và nhân bản storage là hai bài toán khác nhau.**

## 3. Mô hình cấu hình hai replicas

### 3.1. Replica A

Ví dụ tối giản ở lab:

~~~yaml
# prometheus-a.yml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s
  external_labels:
    cluster: prod-east
    replica: a

scrape_configs:
  - job_name: checkout-api
    metrics_path: /metrics
    static_configs:
      - targets:
          - checkout-1:8080
          - checkout-2:8080
        labels:
          service: checkout

rule_files:
  - /etc/prometheus/rules/*.yml

alerting:
  alertmanagers:
    - static_configs:
        - targets:
            - am-1:9093
            - am-2:9093
            - am-3:9093
~~~

### 3.2. Replica B

Replica B chạy config **tương đương**, khác nhãn replica:

~~~yaml
# prometheus-b.yml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s
  external_labels:
    cluster: prod-east
    replica: b

scrape_configs:
  - job_name: checkout-api
    metrics_path: /metrics
    static_configs:
      - targets:
          - checkout-1:8080
          - checkout-2:8080
        labels:
          service: checkout

rule_files:
  - /etc/prometheus/rules/*.yml

alerting:
  alertmanagers:
    - static_configs:
        - targets:
            - am-1:9093
            - am-2:9093
            - am-3:9093
~~~

**Cảnh báo ví dụ:** hostnames là placeholder trong mạng lab; `prod-east` là nhãn minh họa, không phải tên cluster thật. Các quy tắc rules không được tự tạo trong bài. Cả hai replicas phải có quyền tới exporters và Alertmanagers.

### 3.3. Phân biệt scrape label và external label

- `job`, `instance`, `service` từ scrape/target relabeling là labels của **raw local time series**.
- `global.external_labels` được gắn khi giao tiếp với hệ thống bên ngoài (ví dụ remote write, federation trong điều kiện phù hợp), và được Thanos Sidecar dùng để nhận diện nguồn.
- Không mặc định `replica` trong `external_labels` tự xuất hiện trong **mọi local PromQL query** ở chính Prometheus A. Raw local TSDB series có thể không mang nhãn external đó.
- Backend/query layer phải hiểu nhãn `replica` khi thực hiện HA dedup. Nếu không, nó có thể hiển thị hai series riêng.

Không đổi metric labels tùy tiện để khiến hai replicas có identity như nhau tại remote receiver nếu backend **không hỗ trợ HA sample dedup/out-of-order đúng cách**.

### 3.4. Có nên cấu hình replicas cùng metric relabeling?

Nếu A drop một metric còn B giữ, hai nguồn sẽ không tương đương. Query khi failover có thể thấy metric biến mất/chuyển shape. Tương tự, nếu A scrape `checkout-1` còn B chỉ scrape `checkout-2`, chúng không còn là **hai replicas của cùng tập targets**.

Giữ:
- Cùng jobs và logic discovery cho cùng HA scrape group.
- Cùng intervals, timeout, metric path, auth/relabeling và phần rules cần HA.
- Nhãn xác định nguồn và cấu hình query dedup phù hợp.
- Versions/feature flags tương thích, đặc biệt khi có native histograms hoặc đổi TSDB semantics.

Khác biệt **có chủ đích** thường là `replica`, địa chỉ lắng nghe, đường dẫn TSDB và thông tin nhận diện pod/node; không sao chép volume IDs hay hostname trực tiếp.

### 3.5. Kiểm tra cấu hình trước rollout

~~~bash
promtool check config prometheus-a.yml
promtool check config prometheus-b.yml
~~~

Đây là ví dụ lệnh kiểm tra file trên lab. Sau deploy, vẫn phải xác nhận **config được nạp thực sự**, không chỉ YAML ở repository:

~~~bash
curl -fsS http://prometheus-a:9090/api/v1/status/config
curl -fsS http://prometheus-b:9090/api/v1/status/config
curl -fsS http://prometheus-a:9090/api/v1/targets
curl -fsS http://prometheus-b:9090/api/v1/targets
~~~

Không chỉ so chuỗi YAML thô: config dump có thể bỏ comments/reformat. So **semantic job sets/labels/intervals**, flags và targets active. Giữ output cấu hình trong vùng an toàn vì có thể lộ topology hoặc secret metadata.


## 4. Dự phòng thu thập: khi Prometheus A chết thì B làm gì?

### 4.1. Active–active không cần chuyển “quyền scrape”

Giả sử cả A và B đang scrape `checkout-api` mỗi 15 giây.

~~~text
10:00:00  A scrape OK   B scrape OK
10:00:15  A scrape OK   B scrape OK
10:00:30  A ngừng chạy B scrape OK
10:00:45  A down       B scrape OK
10:01:00  A down       B scrape OK
10:01:15  A phục hồi   B scrape OK
~~~

Các mốc là ví dụ minh họa, không yêu cầu hai replicas scrape tại cùng timestamp. **B đã scrape độc lập từ trước**, vì vậy khi A chết không phải chờ election/cutover. Nhưng dữ liệu **chỉ có ở A** vẫn không tự chuyển sang B.

Khi A phục hồi, TSDB A mở dữ liệu/WAL trên đĩa của A; nó không tự nhập các samples do B thu trong thời gian A ngừng. Một **query layer hợp nhất hai nguồn** có thể hiển thị series ít gián đoạn hơn nếu B có samples trong khoảng A down.

### 4.2. Tối thiểu cần kiểm chứng trên mỗi replica

~~~promql
up{job="checkout-api"}
~~~

~~~promql
count by (job) (up)
~~~

~~~promql
scrape_duration_seconds{job="checkout-api"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="checkout-api"}
~~~

Các truy vấn phải chạy **riêng ở A và B** khi muốn so trạng thái scrape trước khi dedup. `up=1` có nghĩa lần scrape hiện được xem là thành công; **không chứng minh** metric ứng dụng mong đợi đã có, sample history đầy đủ hoặc query front-end HA khỏe.

Nếu target bị lỗi thật, cả A và B có thể báo `up=0`; đây **không phải bằng chứng cấu hình HA scrape thất bại**.

### 4.3. Scrape path cũng cần phân tách failure domains

Hai replicas có thể ở hai AZ khác nhau nhưng cùng đi qua:

- Một NAT gateway/egress firewall.
- Một Kubernetes DNS instance bị lỗi.
- Một Service/Ingress duy nhất trước exporters.
- Một credentials secret vừa bị revoke.
- Một load balancer scrape không có HA.
- Cùng endpoint exporter bị lỗi.

Khi các phụ thuộc chung này chết, cả hai scrapers có thể ngừng thu thập. Vì vậy muốn thực sự đáp ứng yêu cầu “mất một máy vẫn scrape”, phải đảm bảo **B vẫn đi tới targets** sau sự cố của máy A, và tránh lỗi tương quan do thay đổi cấu hình đồng thời.

### 4.4. Thời điểm target được phát hiện không luôn đồng bộ

Nếu A và B dùng Kubernetes/file SD, target list được cập nhật không nhất thiết cùng millisecond. Một replica có thể vừa thêm target mới trong khi replica còn lại vẫn giữ target cũ.

Do đó, khi failover:

- Query các target series có thể xuất hiện/vắng khác nhau một đoạn ngắn.
- `up` của target mới có thể chưa có ở B nếu discovery/scrape chưa hoàn tất.
- Cùng job name không đảm bảo cùng target sets tại từng thời điểm.
- Chênh lệch label relabeling gây drift và có thể ngăn dedup.

Theo dõi số active targets, scrape errors và thay đổi discovery theo **từng replica**; không đánh giá HA chỉ bằng số replicas đang Ready.

### 4.5. Những điều active–active không giải quyết

- Không tự sửa exporter bị down hoặc metrics instrument sai.
- Không đảm bảo A/B có cùng samples/timestamps.
- Không tự khôi phục dữ liệu trên disk A nếu volume A bị xóa.
- Không tự tạo endpoint query hợp nhất.
- Không tự giữ dashboards/rules không gián đoạn nếu chúng chỉ gắn với A.
- Không thay thế backups, receiver HA hoặc Alertmanager HA.
- Không tăng ingest capacity của một scrape group theo cách sharding: **cả hai đều xử lý cùng workload**, tổng chi phí tăng.

## 5. Dự phòng truy vấn kiểu đơn giản: query failover qua load balancer

### 5.1. Một điểm truy vấn đứng trước A và B

~~~mermaid
flowchart TD
  G["Grafana / API clients"] --> LB["Query reverse proxy / Load balancer"]
  LB --> A["Prometheus A /api/v1/query"]
  LB --> B["Prometheus B /api/v1/query"]
  A --> DA[("TSDB A")]
  B --> DB[("TSDB B")]
~~~

Nếu A không còn Ready, load balancer chuyển requests mới sang B. Cách này có thể cung cấp **query endpoint availability** cho nhu cầu đơn giản, không cần query layer phân tán ngay.

**Nhưng:** response là kết quả từ **một replica được chọn**. LB thông thường **không hợp nhất** dữ liệu A và B, không deduplicate samples, không bảo vệ khỏi gaps khi B thiếu samples.

### 5.2. Health check của Prometheus phải đúng

Prometheus có:

~~~bash
curl -i http://prometheus-a:9090/-/healthy
curl -i http://prometheus-a:9090/-/ready
~~~

Theo tài liệu Management API:

- `/-/healthy` trả 200 để kiểm tra sức khỏe endpoint.
- `/-/ready` trả HTTP 200 khi Prometheus sẵn sàng phục vụ query.

Nếu dùng `/-/healthy` làm LB upstream readiness, proxy có thể route tới process còn mở HTTP nhưng TSDB chưa query-ready do đang WAL replay. Do đó **readiness thích hợp hơn health thuần** cho query routing, với timeout/failure thresholds phù hợp và kế hoạch khi mọi backends đều unavailable.

### 5.3. Các giới hạn của LB failover

| Tình huống | LB thông thường |
|---|---|
| A chết, B còn query-ready | Có thể chuyển request mới tới B |
| A down giữa query đang xử lý | Query in-flight có thể lỗi/timeout; retry tùy client/proxy |
| A từng có samples mà B chưa thu | LB không tự lấy samples ấy từ A |
| A và B có scrape lệch timestamp | Có thể tạo “jitter” khi request lần lượt tới hai replicas |
| Query hiện tại được gửi A, query 5 phút trước gửi B | Hai responses có thể khác do head/samples khác nhau |
| B còn process nhưng overload query | Ready vẫn có thể trả 200; cần overload/circuit-breaker policy riêng |
| Grafana dùng sticky session | Khi A chết, vẫn cần timeout/failover và làm sạch connection |
| Mất chính LB hoặc DNS name | Query endpoint có single point of failure nếu LB không HA |
| Query cần lịch sử hợp nhất qua sự cố | LB không đủ nếu từng replica có gaps khác nhau |

**HTTP 200 không đồng nghĩa query đầy đủ:** một truy vấn trả vector rỗng có thể vẫn HTTP 200. Health check LB là một lớp, kiểm thử end-to-end bằng **PromQL có series kỳ vọng** là lớp khác.

### 5.4. Query gateway cũng cần HA

Nếu toàn bộ Grafana gọi một reverse proxy trên **cùng node A**, mất node A làm cả gateway và A biến mất. Khi đó còn B nhưng không còn **đường vào** để query.

Một query endpoint HA có thể cần:

- Nhiều gateway/LB instances hoặc dịch vụ managed có SLA riêng.
- DNS/service discovery route tới ít nhất một gateway còn khỏe.
- TLS, auth, timeout, connection draining và health checks đúng.
- Quy tắc retry idempotent/safe cho các HTTP GET query requests.
- Giới hạn concurrent queries để tránh một node còn lại overload khi mất 50% capacity.
- Theo dõi availability/latency của **endpoint người dùng thực sự gọi**, không chỉ sức khỏe Prometheus B.

### 5.5. Khi LB đơn giản là đủ

LB failover có thể phù hợp khi:

- Yêu cầu chính là dashboard/query “vẫn mở được” sau mất một máy.
- Chấp nhận mỗi replica có lịch sử hơi khác và có gaps hạn chế.
- Grafana panels không yêu cầu dedup tuyệt đối trên mẫu giữa hai nguồn.
- Có cơ chế query riêng cho retention dài hạn nếu cần.
- Vận hành ưu tiên ít thành phần.

Nếu SLO đòi **một view time series hợp nhất, ít gaps, không đếm đôi giữa nhiều replicas/clusters**, cần query layer/remote backend có HA dedup thực.

## 6. Query layer hợp nhất: HA dedup thay vì LB chọn một máy

### 6.1. Fan-out và merge

Một query layer như **Thanos Querier** có thể truy vấn nhiều Prometheus Servers thông qua StoreAPI sidecars/other stores, rồi thực hiện **HA dedup** dựa trên nhãn replica được cấu hình.

~~~mermaid
flowchart TB
  G["Grafana / API / Rule clients"] --> Q["HA-aware Query Layer"]
  Q --> SA["StoreAPI / Sidecar A"]
  Q --> SB["StoreAPI / Sidecar B"]
  SA --> PA["Prometheus A TSDB"]
  SB --> PB["Prometheus B TSDB"]
  Q --> O["Store Gateway / long-term blocks<br/>optional"]
~~~

Khi A mất, Query có thể sử dụng dữ liệu B. Khi A và B cùng có một series tương đương, query layer nhận biết **replica label** và chỉ hiển thị một logical series sau dedup (theo thuật toán backend).

**Quan trọng:** Đây không phải tính năng tự có khi chỉ cài hai Server. Cần cài đặt và vận hành query-layer/sidecars/stores, external labels, HA replica-label configuration, permissions và các chính sách query phù hợp.

### 6.2. Replica label không được đoán bừa

Ví dụ A và B có external labels:

~~~yaml
global:
  external_labels:
    cluster: prod-east
    replica: a
~~~

và:

~~~yaml
global:
  external_labels:
    cluster: prod-east
    replica: b
~~~

Ở query layer, cấu hình cho biết `replica` là **nhãn phân biệt replicas thuộc cùng logical scrape group**. Với Thanos Query, một cấu hình thường gặp là:

~~~bash
thanos query \
  --query.replica-label=replica \
  --endpoint=<storeapi-a:port> \
  --endpoint=<storeapi-b:port>
~~~

Đây là cú pháp **minh họa cấu trúc flags**, không phải lệnh có thể paste nguyên (các địa chỉ `<...>` phải thay và version/flags cần xác minh). Không dùng hai targets thuộc **hai clusters khác nhau** rồi cho rằng chỉ cần nhãn replica là được gộp; nên giữ các nhãn xác định nguồn như `cluster` để không dedup nhầm.

### 6.3. Query dedup giữ một logical series, không cộng đôi

Giả sử backend thấy:

~~~text
http_requests_total{cluster="prod-east",replica="a",job="api"} ...
http_requests_total{cluster="prod-east",replica="b",job="api"} ...
~~~

Nếu query engine được cấu hình coi `replica` là nhãn HA, hai series có thể được trả dưới một logical identity để tránh `sum by(job)` nhân đôi.

Không viết:

~~~promql
sum without (replica) (
  rate(http_requests_total[5m])
)
~~~

để tự “dedup”. `sum` **cộng hai bản sao**, vì mỗi replica scrape cùng công việc nên kết quả thường **gấp đôi**; phép aggregate không biết chúng là replicas, không chọn nguồn tốt nhất và không vá gaps.

Tương tự `max without(replica)` không phải HA dedup tổng quát: counter resets, histogram types, sampling alignment và gaps khiến chọn max ở từng evaluation step có thể sai ngữ nghĩa. Sử dụng **HA-aware dedup** ở query backend đã được thiết kế cho vấn đề này.

### 6.4. Timestamp không đồng bộ và các gaps

A scrape at 10:00:00 và B scrape at 10:00:04, nên mỗi series có sample times khác. Dùng simple equality/last-value không đủ để merge chính xác; query engine xử lý staleness/lookback, rate và gap-filling theo thuật toán/semantics riêng.

Ví dụ nếu A chết 10:01 còn B vẫn scrape, query layer có thể nối các samples hợp lệ từ B. Tuy nhiên:

- Backend cần thấy và truy vấn được B.
- B phải scrape **cùng logical target/labels** đủ để merge.
- Nếu cả A/B mất samples, không có dữ liệu để nối.
- Nếu B còn lag, có thể xuất hiện gap hoặc warning tạm.
- Loại metric counter/histogram và versions/query engine có thể ảnh hưởng dedup.

Không cam kết “zero gap” chỉ vì dedup được bật.

### 6.5. Partial response: sẵn sàng hay chính xác?

Một query layer fan-out có thể có policy khi một StoreAPI mất kết nối:

- **Abort/error:** nếu một nguồn cần thiết lỗi, toàn query thất bại.
- **Partial/warn:** trả dữ liệu từ các nguồn còn sống kèm warning/indicator.

Cả hai có ưu nhược:

| Policy | Khi một store hỏng | Rủi ro |
|---|---|---|
| Abort | Khách hàng nhận lỗi rõ ràng | Query availability thấp hơn |
| Partial | Có thể giữ dashboard sống | Dữ liệu trả về **thiếu nhưng HTTP 200** |
| Dedup qua replica còn sống | Series HA có thể vẫn đủ sample | Chỉ nếu replica khỏe và có tương đương |
| Partial trong sharded sources | Một phân vùng hoàn toàn vắng | Có thể bỏ cả phần metrics quan trọng |

Với các dashboard khám phá, partial response có thể hữu ích. Với billing/SLO/đếm lỗi hệ thống quan trọng, không được tự lấy HTTP 200 là dấu hiệu **đủ dữ liệu**; cần theo dõi query warnings, backend availability và policy theo loại request.

### 6.6. Query layer cũng phải được dự phòng

Một Thanos Querier/remote query frontend duy nhất ở cùng node A vẫn là single point of failure. Thiết kế HA hoàn chỉnh có thể gồm:

- Hai hay nhiều Query frontends/Queriers trên failure domains khác nhau.
- Discovery tới A/B sidecars hoặc remote stores.
- Query LB/API gateway HA.
- Storage/query backends độc lập theo yêu cầu SLO.
- Auth/TLS, query concurrency và timeout phân tầng.
- Monitoring canary queries và warnings/partial response.
- Chính sách **lỗi ngay vs kết quả một phần** được lựa chọn có chủ đích.

Một giải pháp nhiều thành phần cần được tính cả **HA của từng thành phần mới**, không chỉ gắn thêm chữ “Thanos” rồi cho rằng đã hết SPOF.


## 7. Tính đúng đắn dữ liệu khi failover

### 7.1. Hai series từ hai replicas không phải hai nguồn traffic khác nhau

Nếu chưa bật HA dedup, backend có thể trả:

~~~text
http_requests_total{cluster="prod-east",replica="a",job="checkout-api",instance="checkout-1:8080"}
http_requests_total{cluster="prod-east",replica="b",job="checkout-api",instance="checkout-1:8080"}
~~~

Đây là hai bản scrape của **cùng application target**, không phải hai instances ứng dụng độc lập.

Nếu chạy:

~~~promql
sum by (cluster, job) (
  rate(http_requests_total[5m])
)
~~~

trên backend chưa dedup, kết quả có thể gần **gấp đôi** số requests/s thật. Đó là lỗi đúng đắn dữ liệu, không chỉ chi phí ingest.

### 7.2. Tại sao không dùng sum/avg/max để “khử trùng”?

Các phép aggregate PromQL hoạt động trên samples theo giá trị, **không biết** series nào là bản sao HA:

- `sum` cộng hai streams cùng mục đích, có thể nhân đôi.
- `avg` không sửa được reset/gaps; kết quả có thể tình cờ gần đúng.
- `max` chọn số lớn nhất tại từng evaluation timestamp, không phải thuật toán merge lịch sử; counter resets và lệch scrape làm kết quả sai.
- `topk` chỉ xếp hạng series, không dedup.

HA-aware query layer cần nhận diện **replica labels** và áp dụng merge/dedup có semantics rõ. Với Thanos, cấu hình `--query.replica-label` ở Query node; với remote backend khác, kiểm tra chính sách HA dedup của backend đó.

### 7.3. Gaps không tự động có nghĩa là zero

Khi A chết, B thiếu samples hoặc target ngừng xuất metric:

~~~promql
rate(http_requests_total{job="checkout-api"}[5m])
~~~

có thể trả vector rỗng, giá trị từ ít samples còn lại hoặc một gap tạm. Không dùng `or vector(0)` hoặc Grafana null-to-zero tùy tiện để làm dashboard “trông liền mạch”; có thể che telemetry outage và khiến error rate thành 0 giả.

### 7.4. Instant vector không xác nhận vừa scrape

Prometheus có lookback/staleness khi chọn sample gần nhất. Query vẫn trả một series không chứng minh sample được thu tại đúng lúc query.

~~~promql
time() - timestamp(up{job="checkout-api"})
~~~

giúp thấy tuổi sample **đang được chọn**. Nhưng khi series biến mất hẳn, biểu thức cũng có thể không trả series. Muốn phát hiện mất nguồn hoàn toàn cần target inventory, external monitoring và xử lý absent riêng.

### 7.5. Counter reset và khác biệt mốc scrape

A scrape lúc 10:00:00, B lúc 10:00:04. Khi query layer chuyển nguồn trong lúc exporter restart/reset counter, `rate()` và `resets()` có thể trông khác nhau theo thuật toán nối sample. Để phân biệt:

1. So raw counters và timestamps ở A/B.
2. Kiểm tra logs exporter/deploy và thời điểm reset.
3. Xác minh query backend đang bật dedup đúng nhãn.
4. Đối chiếu time range/step/lookback và query warnings.
5. Không kết luận một spike trong `rate()` chính là traffic spike nếu nó trùng failover.

### 7.6. Correctness cần một tiêu chí kiểm thử riêng

Một bài test HA phải xác minh đồng thời:

- Query endpoint vẫn trả kết quả ở deadline/SLO.
- Số logical series sau dedup đúng với target inventory.
- Tổng requests/s không tăng gấp đôi khi cả hai replicas khỏe.
- Có đánh dấu cảnh báo/partial response khi một nguồn cần thiết mất.
- Raw series và sample timestamps quanh T sự cố đủ cho mục tiêu RPO.
- Recording rules/SLIs không tạo giá trị giả do double counting.
- Grafana datasource dùng đúng query layer và HA dedup setting.

HTTP 200 là điều kiện cần nhưng **không đủ** cho query correctness.

## 8. Dự phòng cảnh báo: Prometheus rules và Alertmanager HA

### 8.1. Hai rule evaluators độc lập

A và B có thể chạy cùng alerting rule:

~~~yaml
groups:
  - name: service-availability
    rules:
      - alert: CheckoutUnavailable
        expr: up{job="checkout-api"} == 0
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "Không scrape được checkout-api"
~~~

Hai rule evaluators có `for` state riêng, có thể fire/resolved lệch thời điểm do scrape alignment, restart hoặc target visibility. Chúng không tự chia sẻ trạng thái pending.

### 8.2. External replica label có thể làm alerts khác identity

Nếu A có `external_labels.replica=a`, B có `replica=b`, khi gửi alerts ra ngoài, labels có thể khác:

~~~text
CheckoutUnavailable{cluster="prod-east",replica="a",...}
CheckoutUnavailable{cluster="prod-east",replica="b",...}
~~~

Alertmanager dedup dựa trên **alert label identity**. Vì khác `replica`, nó có thể coi là hai alerts khác nhau.

Prometheus cung cấp `alert_relabel_configs` được áp dụng **sau external labels**; tài liệu cấu hình nói rõ cách dùng này để giúp cặp HA gửi **identical alerts**.

Ví dụ **áp dụng giống nhau trên cả A và B**:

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

Chỉ bỏ `replica` **trên outgoing alerts**; không bỏ replica label khỏi remote-write metrics hay sidecar identity. Giữ `cluster` và các labels phân biệt incidents thật để không vô tình gộp alerts của hai clusters.

Cẩn thận: nếu rule nghiệp vụ cũng đặt label `replica` mang ý nghĩa khác, việc drop có thể mất identity có ích. Nên đặt tên HA-specific nhất quán và review alert routing/grouping/silences.

### 8.3. Alertmanager cũng cần chạy thành cụm

Alertmanager hỗ trợ clustering bằng gossip, đồng bộ silences và notification log giữa peers:

~~~mermaid
flowchart LR
  PA["Prometheus A"] --> AM1["Alertmanager 1"]
  PA --> AM2["Alertmanager 2"]
  PA --> AM3["Alertmanager 3"]
  PB["Prometheus B"] --> AM1
  PB --> AM2
  PB --> AM3
  AM1 <-.-> AM2
  AM2 <-.-> AM3
  AM3 <-.-> AM1
  AM2 --> N["Notifications"]
~~~

Theo tài liệu chính thức, **mỗi Prometheus nên gửi alerts tới danh sách tất cả Alertmanager instances**, không chỉ qua một load balancer duy nhất trước Alertmanager cluster.

Gossip cluster có cơ chế tránh gửi notifications trùng khi network khỏe, nhưng vẫn có thể gửi duplicates khi partition. Đây là chủ đích **fail-open**: ưu tiên không mất cảnh báo quan trọng hơn strictly exactly-once.

### 8.4. Những điều AM HA không thể làm

Alertmanager HA:

- Không replicate các Prometheus WAL/blocks.
- Không scrape metrics hay tính PromQL.
- Không lưu state pending của `for` trên Prometheus.
- Không biến hai alerts có **labels khác nhau** thành identical alerts.
- Không bảo đảm không gửi notification trùng khi network partition.
- Không thay thế query endpoint HA hay rules được cấu hình đúng.

Muốn alert continuity, hãy kiểm thử **rule evaluation, alert labels, delivery tới AM peers, gossip, notification routing** và external monitoring.

### 8.5. Kiểm chứng alert path

1. Khi cả A/B khỏe, đọc `/api/v1/rules` và `/api/v1/alerts` trên từng Server.
2. So outgoing alert label sets sau `alert_relabel_configs`.
3. Đảm bảo Prometheus gửi tới **tất cả** AM peers đúng danh sách.
4. Xem cluster status và gossip connectivity trên các AM instances.
5. Trong lab, làm A unavailable: B tiếp tục evaluate/send.
6. Xác minh nhận notification và mức duplicate theo policy.
7. Thử cô lập một AM peer trong lab để biết hệ thống fail-open thế nào.
8. Lưu mốc thời gian fire/resolved và phân tích ảnh hưởng khi process restart.

Không gửi incident giả tới kênh production chỉ để test. Dùng rule và receiver dành cho lab, hoặc quy trình chaos test đã được phép.


## 9. Dữ liệu lịch sử và độ bền: HA scrape chưa phải backup

### 9.1. Local TSDB không replicate

Tài liệu Prometheus Storage xác nhận local TSDB không có clustering/replication tự động. Nó là database một node, cần persistent storage, snapshots/backups hoặc external storage nếu muốn độ bền vượt quá một máy.

Giả sử:

~~~text
10:00–10:10    Prometheus A scrape thành công
               Prometheus B mất network tới targets
10:10          Disk A chết và không thể phục hồi
10:11          B vẫn Ready và trả PromQL
~~~

B không thể tự chứa dữ liệu A thu trong khoảng B không scrape. Một LB đưa Grafana sang B sẽ giữ **API query** nhưng có thể trả **gaps lịch sử**. Query layer cũng không thể tái tạo samples nếu chúng không còn ở bất kỳ nguồn nào.

### 9.2. WAL, head và persisted blocks giải quyết vấn đề nào?

Server có **TSDB head, WAL, chunks/index và persisted blocks**, với compaction/retention riêng.

- WAL giúp phục hồi dữ liệu head của **chính process/volume** sau restart/crash, trong giới hạn filesystem và trạng thái record đã ghi.
- Persisted blocks chứa lịch sử của **replica đó**.
- Mất cả PV nghĩa là WAL và blocks trên PV đó không còn.
- Snapshot/backup phải theo quy trình nhất quán; sao chép thư mục live tùy tiện có nguy cơ backup không đầy đủ.
- Một replica khác vẫn scrape có thể cung cấp lịch sử **mà chính nó thu được**, nhưng không đồng nghĩa replica có toàn bộ samples từ máy bị mất.

HA tăng khả năng có **ít nhất một nguồn dữ liệu**, không bảo đảm mọi nguồn đồng nhất tuyệt đối.

### 9.3. Remote write là một đường lưu khác, không phải replication vô hạn

Server có thể cấu hình `remote_write` gửi samples tới storage trung tâm. Remote-write queues đọc WAL, có retry/backpressure khi receiver lỗi. Theo tài liệu Remote Write tuning, khi destination bị lỗi quá lâu so với WAL/truncation window, có thể mất samples **chưa gửi được** (khoảng hai giờ trong mô hình tài liệu phổ biến).

Do đó:

~~~text
Prometheus A query local OK
    không suy ra
Remote backend đã nhận toàn bộ dữ liệu từ A
~~~

Phải đo remote pending, send failures, retries, receiver ingest và freshness. Khi A/B cùng remote write, backend phải có HA replica label/dedup policy tương ứng, nếu không sẽ có dữ liệu nhân đôi hoặc sample conflicts.

### 9.4. Object storage + Thanos Sidecar cũng không lưu tức thì mọi sample

Thanos Sidecar có thể upload persisted TSDB blocks lên object storage sau khi Prometheus tạo block (thường khoảng 2 giờ cho block cơ sở), còn recent samples được query qua live sidecar/other sources.

Nếu host chết trước khi head được cut thành block và upload, samples gần đây có thể chỉ nằm trong local TSDB/WAL. **Persistent volumes vẫn quan trọng** ngay cả khi triển khai object storage.

Khi thiết kế, phân biệt:

- Dữ liệu **hot/recent** trên Prometheus live/receivers.
- Dữ liệu **blocks uploaded** trong object storage.
- Compactor/Store Gateway, index, retention và object-store availability.
- Time gap giữa query live và query archived.
- Bản sao dữ liệu thực sự đã được ghi bền, không chỉ job upload đang chạy.

### 9.5. Đo RTO, RPO và data freshness

| Tiêu chí | Bằng chứng cần thu |
|---|---|
| Scrape RTO | Mất A đến khi B có sample mới hợp lệ cho target |
| Query RTO | Mất A đến khi query entrypoint trả **kết quả đúng** từ B |
| Hot-data RPO | Query quanh T trên A/B/backend, so raw samples/timestamps |
| Historical RPO | Mất PV vẫn restore/query được các blocks đã yêu cầu |
| Query freshness | `time() - timestamp(...)` và canary/absence alert |
| Alert continuity | B còn evaluate và ít nhất một AM nhận alerts |
| Query completeness | Không thiếu logical targets/gaps/partial warnings ngoài chính sách |
| Backup quality | Có bài test restore thành công, không chỉ nhìn có file backup |

Một yêu cầu “RPO < 1 phút” không được chứng minh chỉ bằng việc hai pods cùng Ready. Cần chứng minh sample mới đã tới một nguồn độc lập có độ bền tương ứng **trước khi failure xảy ra**.

## 10. SLO và xác suất sẵn sàng: HA có lợi khi lỗi độc lập

### 10.1. Công thức minh họa

Giả sử mỗi replica độc lập có xác suất **sẵn sàng query** tại một thời điểm là `p`. Nếu query entrypoint luôn chọn được một replica còn sống, xác suất có ít nhất một replica sống là:

\[
P(\mathrm{at\ least\ one})=1-(1-p)^2.
\]

Với `p=0.99`:

\[
1-(1-0.99)^2=0.9999=99.99\%.
\]

Đây là **mô hình xác suất giả định**, không phải SLO Prometheus tự đạt. Nó bỏ qua lỗi tương quan, gateway, DNS, network, target, auth, query timeouts và tính đúng đắn data.

### 10.2. Khi lỗi tương quan, tính toán có thể vô nghĩa

Nếu A và B nằm cùng một AZ/disk/network hoặc dùng cùng credentials hỏng, xác suất lỗi không độc lập. Một outage shared có thể làm cả hai chết cùng lúc, bất kể công thức `99.99%` ở trên.

Thêm HA replicas nhưng không sửa **single point of failure** ở gateway, config pipeline, credentials hoặc remote backend có thể không cải thiện query SLO tương ứng.

### 10.3. Một phép tính budget downtime

Nếu yêu cầu query SLO = `99.9%` trong 30 ngày (30 × 24 × 60 = 43.200 phút), ngân sách downtime lý thuyết:

\[
43{,}200 \times (1-0.999)=43.2\ \text{phút}.
\]

Nếu yêu cầu `99.99%` trên cùng thời gian:

\[
43{,}200 \times 0.0001=4.32\ \text{phút}.
\]

Con số có ý nghĩa khi đã định nghĩa **SLI thực tế**: ví dụ phần trăm canary PromQL queries qua entrypoint trả đúng metric có dữ liệu trong deadline. Nếu chỉ đo `/-/healthy` của từng replica, SLI chưa phản ánh query correctness hay sự phụ thuộc của Grafana vào gateway.

### 10.4. Query capacity khi mất 50% nodes

Hai replicas bình thường mỗi con phục vụ khoảng 50% queries nhờ load balancing. Khi A chết, B có thể phải chịu **toàn bộ** concurrency.

Nếu B được cấp CPU/memory vừa đủ cho 50% tải, query RTO có thể rất dài hoặc B OOM, tạo cascading failure. HA capacity planning phải dự trữ đủ headroom hoặc auto-scaling thích hợp cho N-1 workload.

Tương tự, nếu query layer chạy hai instances nhưng cả hai đều quá tải khi mất một, “có hai frontend” không bảo đảm query SLO.

### 10.5. Một bảng chốt SLO

| SLO đề xuất | Điều kiện đúng | Điều cần theo dõi |
|---|---|---|
| Scrape continuity | Có replica còn ghi sample trong X giây | Target `up` từng replica, timestamp |
| Query availability | Query entrypoint đáp trong deadline | Synthetic PromQL test từ ngoài |
| Data completeness | Dữ liệu logical targets đủ trong range | Canary series, sample counts, warnings |
| Alert continuity | Critical alert phát đến receiver trong deadline | End-to-end synthetic alert, AM peers |
| Historical durability | Mất PV có thể restore theo RPO | Backup test, object-store/backend ingest |
| N-1 capacity | Mất một node không overload phần còn lại | CPU/RSS, concurrent queries, queue, latency |

Các chỉ tiêu là **mẫu tham khảo**; mỗi hệ thống tự chọn ngưỡng X và tần suất theo SLO doanh nghiệp, không có một ngưỡng duy nhất do Prometheus mặc định.

## 11. HA replication không phải horizontal scaling bằng sharding

### 11.1. Hai replicas cùng scrape có chi phí nhân đôi

Giả sử một Server scrape 100.000 series mỗi 15 giây:

~~~text
One Server:
  100,000 samples mỗi 15s ≈ 6,667 samples/s

Two HA replicas scraping all targets:
  A ≈ 6,667 samples/s
  B ≈ 6,667 samples/s
  Tổng chi phí scrape/ingest ≈ 13,334 samples/s
~~~

Các giá trị là ví dụ giả định; histogram/native histogram và labels làm chi phí thực khác. **Mỗi instance vẫn xử lý khoảng 6.667 samples/s**, nên HA không giảm áp lực per-instance ingest/TSDB.

### 11.2. Sharding khác về mục tiêu

Sharding phân chia targets:

~~~mermaid
flowchart TB
  TA["Targets group A"] --> PA["Prometheus Shard 1"]
  TB["Targets group B"] --> PB["Prometheus Shard 2"]
  PA --> Q["Global Query"]
  PB --> Q
~~~

Nếu mỗi shard thu 50.000 series, workload per-node giảm. Nhưng khi Shard 1 chết, **toàn bộ group A ngừng được scrape** nếu không có shard replica/failover riêng.

Sharding giúp scale ingest **nhưng không tự đạt HA cho một target**.

### 11.3. Sharded HA: mỗi shard có hai replicas

Một mô hình vừa scale vừa HA:

~~~mermaid
flowchart LR
  TA["Targets A"] --> A1["Shard 1 - Replica A"]
  TA --> A2["Shard 1 - Replica B"]
  TB["Targets B"] --> B1["Shard 2 - Replica A"]
  TB --> B2["Shard 2 - Replica B"]
  A1 --> Q["Global Query / HA dedup"]
  A2 --> Q
  B1 --> Q
  B2 --> Q
~~~

Từ hai sharding groups × hai HA replicas = **bốn Prometheus processes**. Mỗi group có dự phòng scrape riêng; query layer hợp nhất shards và dedup bản sao theo labels phù hợp.

### 11.4. Quy tắc replica vs partition labels

- `cluster`, `shard`, `namespace` hoặc labels nhận diện **phân vùng khác nhau** thường phải được giữ để không dedup nhầm.
- `replica` nhận diện **bản sao của cùng một phân vùng scrape**, thường được cấu hình làm nhãn HA dedup.
- Không coi `shard` và `replica` là cùng một loại label.
- Nếu hai shards scrape các subsets khác nhau, query layer không được coi shard 1 và shard 2 là cùng series chỉ vì cùng tên job.

Mỗi backend/query engine có semantics riêng cho partition/replica labels; cần kiểm tra config chính xác, không chỉ nhìn tên label đẹp.

### 11.5. Tổng hợp khi nhiều shards

Một query như:

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

chỉ cho SLI toàn hệ thống nếu:

1. Query layer thấy tất cả shards cần thiết.
2. HA replicas đã được dedup đúng.
3. Không có target bị scrape trùng **giữa hai shards** hoặc bị bỏ sót do phân vùng lỗi.
4. Nhãn `service` có ý nghĩa nhất quán.
5. Partial response warnings được xử lý đúng theo chính sách correctness.

Một query trả một dòng ở Grafana không chứng minh tất cả shards được tính vào.

### 11.6. Khi nào nên shard?

Nên xem xét sharding khi bottleneck nằm ở:

- Số active series/cardinality quá lớn cho một Server.
- Sample ingestion throughput vượt CPU/disk/WAL capacity.
- Quá nhiều targets/scrape concurrent connections.
- Query workload có thể phân tán theo cluster/tenant/job.
- Muốn tách quy mô vận hành và failure domains.

Trước khi shard, kiểm tra nhãn không giới hạn, sample interval, histograms và relabeling vì lỗi thiết kế labels có thể nhân gấp nhiều lần chi phí dù tăng số shards. HA và sharding phải được **thiết kế đồng thời**, không sửa lẫn khái niệm.


## 12. Quan sát HA: không chỉ nhìn replica count

### 12.1. Bốn bộ tín hiệu nên xuất hiện trên dashboard vận hành

| Bộ tín hiệu | Ví dụ | Để phát hiện |
|---|---|---|
| **Process/TSDB** | `up` self-scrape từ monitor khác, process start time, head series, WAL errors | Prometheus chết/restart/OOM/storage |
| **Scrape/targets** | `up{job="checkout-api"}`, scrape duration, samples scraped, targets count | Exporter/discovery/scrape một replica lỗi |
| **Query frontend** | Query success, latency, backend endpoints, partial warnings | Gateway/querier không phục vụ đúng |
| **Alerting** | Rule evaluations, alertmanager peers, notification errors | Mất alert pipeline hoặc duplicate notifications |
| **Data freshness** | Timestamp của canary/samples theo target và cluster | Có gap dù HTTP server còn sống |
| **Storage durability** | PV health, remote-write pending, block upload lag, backup age | Risk mất dữ liệu khi disk lỗi |

Một vấn đề thường gặp: Grafana dashboard chính **dựa trên cùng cluster Prometheus đang lỗi**. Khi cả cluster metrics plane chết, dashboard mất hẳn. Nên có một lớp **external synthetic monitor** kiểm tra query endpoint, scrape endpoints hoặc backend từ ngoài failure domain.

### 12.2. Kiểm tra hai replicas thực sự còn hoạt động

Nếu có một Prometheus monitoring độc lập scrape `/metrics` của hai Server A/B:

~~~promql
up{job="prometheus-server"}
~~~

~~~promql
count by (cluster) (
  up{job="prometheus-server"} == 1
)
~~~

Biểu thức thứ hai đếm số self-scrape target đang có giá trị 1 trong tập metric đang hiện diện; cần so với **số replicas mong đợi từ inventory**, không tự suy “count=1 còn ít nhất một nên HA khỏe”.

Nếu một target series biến mất hoàn toàn, một truy vấn chỉ đếm `up==1` cũng có thể không nhìn thấy replica thiếu; external target inventory và `absent`/`absent_over_time` theo labels biết trước giúp nhận diện. Khi A/B được scrape bởi cùng monitor đang lỗi, phải có phương án kiểm tra ngoài.

### 12.3. Mỗi replica có scrape data riêng

Đọc `/api/v1/targets` trên từng Server:

~~~bash
curl -fsS 'http://prometheus-a:9090/api/v1/targets?state=active'
curl -fsS 'http://prometheus-b:9090/api/v1/targets?state=active'
~~~

JSON trả target health, last scrape, last error và labels. Khi cần tự động so sánh, chỉ trích các fields cần thiết và xử lý schema/version thực; không đăng nguyên discovered labels có nội dung nhạy cảm vào ticket.

Đối chiếu:

- Số targets, health và last errors theo job.
- Job/instance sets sau relabeling.
- Scrape interval/timeout từ loaded config.
- `up` raw trên A/B tại cùng T, có tính đến độ lệch scrape.
- Labels `cluster`/`replica` khi qua remote/query backend.

### 12.4. Kiểm tra Query entrypoint bằng canary

Một external monitor có thể gọi:

~~~bash
curl -G -fsS 'https://query.example.invalid/api/v1/query' \
  --data-urlencode 'query=up{job="checkout-api"}'
~~~

URL `example.invalid` là placeholder an toàn, không trỏ tới dịch vụ thật. Probe nên kiểm tra:

1. HTTP 2xx và body JSON `status="success"`.
2. Có series/logical targets kỳ vọng, không rỗng bất ngờ.
3. Chỉ số/query trong một giới hạn latency.
4. Có/không có warnings hoặc partial data.
5. Dữ liệu đủ mới so với thời điểm scrape.
6. Số logical series không tăng gấp đôi khi cả hai replicas trả về.

Nếu backend có partial-response policy, dùng `jq` trích warnings:

~~~bash
curl -G -fsS 'https://query.example.invalid/api/v1/query' \
  --data-urlencode 'query=up{job="checkout-api"}' \
  | jq '{status, error, warnings, infos, resultCount:(.data.result|length)}'
~~~

Trường `warnings`/`infos` có thể tùy query implementation/version. **Response 200 với resultCount thấp bất thường** có thể là outage dữ liệu, không nên coi probe PASS chỉ vì server trả lời.

### 12.5. Nguồn kiểm tra không được phụ thuộc duy nhất vào nguồn cần kiểm tra

Tình huống:

~~~text
External monitor --GET /query--> query gateway
                                      |
                                 Thanos Querier
                                  /         \
                           Prometheus A   Prometheus B
~~~

Nếu monitor này chạy trên **node A** và A bị mất, monitor cũng chết. Nên bố trí probe ngoài failure domain A/B, có alert route độc lập; cân nhắc việc metrics kết quả probe lại được scrape bởi chính hệ thống HA và cơ chế out-of-band khi toàn metrics pipeline chết.

### 12.6. Độ mới sample và khoảng không có samples

~~~promql
time() - timestamp(up{job="checkout-api"})
~~~

là chỉ báo tuổi sample hiện được instant selector chọn, nhưng không đủ cho những series đã absent. Có thể xem số samples raw một cửa sổ:

~~~promql
count_over_time(up{job="checkout-api"}[10m])
~~~

`count_over_time` đếm **samples trong range** của từng series, không phải số HTTP requests. Khi đổi query layer/dedup backend, kiểm tra ý nghĩa raw timeseries và sampling trước khi so counts giữa replicas.

### 12.7. So dữ liệu HA trước và sau lỗi

Ghi rõ một bảng evidence:

~~~text
Timestamp UTC:
Active A?  Ready A?  Active targets A:
Active B?  Ready B?  Active targets B:
Query gateway healthy:
Query replica dedup enabled:
Query warnings:
Expected logical targets:
Observed logical targets:
Canary last sample timestamp:
External probe result:
Rule evaluation / alert path:
Remote write / object store status:
~~~

Phân biệt **sample time** với **thời gian HTTP query được thực hiện**; hai thời gian khác nhau do lookback và ingest delay.

## 13. Runbook khi một máy Prometheus ngừng hoạt động

### 13.1. Bước 1 — Khoanh phạm vi lỗi và không tạo lỗi thứ hai

- Xác định node/process/PV đang lỗi, UTC timestamp và vùng mạng/AZ.
- Xác minh B là replica của **cùng scrape group**, không phải shard khác.
- Kiểm tra B còn Ready và có thể scrape targets cần thiết.
- Không xóa WAL/TSDB A để “mở nhanh”; có thể gây mất dữ liệu chưa backup.
- Tránh deploy đồng loạt một thay đổi config/secret mới lên B khi B đang là nguồn còn sống.

**Ưu tiên giữ nguồn còn lại khỏe** trước khi cố sửa A.

### 13.2. Bước 2 — Kiểm tra query endpoint

- Dùng external synthetic query qua đường Grafana thực dùng.
- Xem LB/query-layer health và các StoreAPI endpoints A/B.
- Nếu query layer trả partial, kiểm tra nguồn nào thiếu và cảnh báo/`warnings`.
- Chạy canary/SLI query kiểm tra đúng series/timestamps.
- Nếu LB còn route tới A, điều chỉnh health check/connection draining theo runbook gateway.
- Đừng tự thay datasource của toàn Grafana nếu query layer HA vẫn có thể phục vụ B.

**Không kết luận recovered khi HTTP 200 nhưng query rỗng/thiếu dữ liệu**.

### 13.3. Bước 3 — Xác minh đường scrape ở B

~~~bash
curl -i 'http://prometheus-b:9090/-/ready'
curl -fsS 'http://prometheus-b:9090/api/v1/targets?state=active'
~~~

Chạy ở B:

~~~promql
up{job="checkout-api"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="checkout-api"}
~~~

Nếu B còn sống nhưng target `up=0` do network cùng lỗi, HA replica count không cứu được ingest. Kiểm tra network policy/firewall/DNS/exporter và tránh thêm misconfiguration.

### 13.4. Bước 4 — Kiểm tra Alertmanager path

- B vẫn evaluate rule `CheckoutUnavailable`?
- Alerts sau relabel có identity phù hợp AM dedup?
- B có kết nối tới ít nhất một AM peer?
- AM cluster health/gossip/notification đã ổn chưa?
- Các notification gửi tới receiver thực hay bị timeout/retry?
- Có noise duplicate do AM partition? Ghi nhận theo fail-open policy.

Tránh bật tắt alert rules bừa bãi khi đang có incident; ưu tiên phục hồi đường gửi và đặt silence theo quyền/quy trình.

### 13.5. Bước 5 — Đánh giá data loss và nhu cầu restore A

- A chỉ process crash hay mất PV?
- WAL replay có khả thi khi A restart?
- Samples trên B có đủ cho khoảng A chết?
- Backend remote/object store đã nhận những khoảng dữ liệu quan trọng nào?
- Có query warning do missing source hay chỉ một bản sao bị mất?
- RPO hiện tại đạt/không đạt mục tiêu nào?

Nếu restore A, dùng backup/snapshot có kiểm chứng và đúng version, không mount chung PV B để “cho A thấy data”. Khi A trở lại, kiểm tra label identity, targets và duplicate sample behavior.

### 13.6. Bước 6 — Phục hồi số replicas và capacity

- A/replica mới được đặt trên node/failure domain khác B.
- PVC/TSDB path của replica mới được xác nhận.
- Sufficient CPU/RAM/disk cho workload và WAL replay.
- Loaded config, feature flags và rules tương đương B.
- Query layer/LB nhận ra A đã Ready; không route quá sớm.
- Khi cả hai khỏe, query vẫn **không đếm đôi**.
- Kiểm tra impact retention và historical gaps không bị che bởi dashboards.

### 13.7. Bước 7 — Ghi kết quả thực

Một biên bản kết thúc incident:

~~~text
Failure domain và nguyên nhân:
Bắt đầu lỗi (UTC):
Thời điểm B vẫn scrape thành công:
Thời điểm query entrypoint lại phục vụ đúng:
Scrape RTO:
Query RTO:
Observed data gaps / RPO:
PromQL/SLI errors during failover:
Alerting path outcome:
Partial response/warnings:
Duplicate notifications:
Recovered replicas / PVs:
Follow-up actions:
~~~

Không khai “zero downtime, zero loss” trừ khi có dữ liệu chứng minh đúng theo SLI/RPO đã định nghĩa.

## 14. Kiểm thử failover có kiểm soát trên lab

### 14.1. Điều kiện tiên quyết

Thử nghiệm nên chạy ở **môi trường lab riêng, dữ liệu dùng một lần**. Cần:

- Hai Prometheus Servers cấu hình cùng scrape targets, data paths riêng.
- Một exporter có counter/gauge test.
- Một query entrypoint: LB hoặc query layer có dedup.
- Nếu test alerts: Alertmanager cluster test/notification receiver test.
- Đường theo dõi từ một monitor bên ngoài.
- Quyền triển khai/tạm dừng **chính** test instance.

Bài này **không thực thi lệnh phá hủy**. Trong production, phải có kế hoạch change/rollback/maintenance và người có quyền phê duyệt nếu thực hiện chaos drill.

### 14.2. Baseline trước khi gây lỗi

Trên từng replica:

~~~bash
curl -fsS 'http://prometheus-a:9090/api/v1/status/buildinfo'
curl -fsS 'http://prometheus-a:9090/api/v1/status/config'
curl -fsS 'http://prometheus-a:9090/api/v1/targets?state=active'

curl -fsS 'http://prometheus-b:9090/api/v1/status/buildinfo'
curl -fsS 'http://prometheus-b:9090/api/v1/status/config'
curl -fsS 'http://prometheus-b:9090/api/v1/targets?state=active'
~~~

Trong query backend, ghi `up`, `rate(http_requests_total[5m])`, logical series count, query warnings/partial, timestamps và current labels. Xem rule evaluation/AM peers nếu thử alert pipeline.

### 14.3. Mô phỏng mất A

**Chỉ ở lab**, tạm dừng hoặc stop **Prometheus A**, không dừng exporter/B/gateway. Ví dụ nếu Compose service có tên `prometheus-a`:

~~~bash
docker compose stop prometheus-a
~~~

Đây là **thao tác gây gián đoạn** và chỉ nên chạy trong lab được phép. Nếu đang dùng Kubernetes staging, có thể xóa một pod test theo runbook nhưng không copy lệnh production vào bài để tránh thao tác nhầm.

### 14.4. Trong lúc A down

- B vẫn `/-/ready` HTTP 200?
- B vẫn scrape `up{job="checkout-api"}` theo cadence?
- Query frontend/Grafana query `up` và SLI thành công trong bao lâu?
- Nếu query layer dedup, còn đúng một logical series/target?
- Có warnings khi A StoreAPI biến mất? Policy partial/abort đang hoạt động đúng?
- Recording/alert rules còn evaluate và gửi qua AM peers?
- Có CPU/query pressure tăng mạnh trên B hoặc query frontend không?

Ghi mốc T0 và T-query-recovered; nếu một query trả 200 nhưng series count sai, **không tính là recovered**.

### 14.5. Khôi phục A

Trong lab:

~~~bash
docker compose start prometheus-a
~~~

Sau đó:

- Xác nhận A đã Ready, WAL replay/recovery logs không lỗi nghiêm trọng.
- A có thể scrape lại target; data gap trên A trong lúc down là điều bình thường.
- Query frontend phát hiện A trở lại không tạo double counting.
- External labels và backend HA replica labels vẫn đúng.
- Alertmanager không gửi một loạt duplicate notifications sai khi A quay lại.
- Nếu có object-store/remote receiver, kiểm tra history và độ trễ ingest.

### 14.6. Kết quả bài lab phải trả lời điều gì?

| Câu hỏi | Evidence |
|---|---|
| A down có làm mất scrape của toàn service? | `up` raw/lastScrape trên B |
| Query có còn phục vụ không? | Query entrypoint canary thành công |
| Query có đầy đủ không? | Expected series, data freshness, warnings |
| Có double count không? | Service rate trước/sau, dedup label set |
| Alerts có tiếp tục không? | Rule/AM/notification test |
| Có historical gap không? | Query_range qua T lỗi |
| A quay lại có vấn đề gì? | Readiness, head/TSDB, labels, sample correctness |
| Có thỏa RTO/RPO/SLO không? | Timestamps/thresholds được định nghĩa trước |

Một lab chỉ **đóng một process, nhìn Grafana còn mở được** chưa đủ để chứng minh toàn bộ HA design.


## 15. Chọn phương án HA theo nhu cầu cụ thể

### 15.1. Một Prometheus Server

~~~text
Targets --> Prometheus Server --> Grafana
                      |
                 Alertmanager
~~~

Ưu điểm: ít thành phần, trực tiếp query/rules/local TSDB, phù hợp lab và hệ thống nhỏ. Nhược điểm: một process/node/PV là SPOF cho scrape và query. Có thể chấp nhận khi SLO HA chưa bắt buộc và đã có backup/restore phù hợp.

### 15.2. Hai Server + một query LB có HA

~~~text
Targets --> A (TSDB A) --\
                          +--> Query LB --> Grafana
Targets --> B (TSDB B) --/
A/B alerts ---------------------> Alertmanager cluster
~~~

Ưu điểm: scrape redundancy, query HTTP failover tương đối đơn giản. Nhược điểm: LB **không hợp nhất lịch sử** từ A/B; khi query đổi backend có thể xuất hiện gaps/độ trễ/counter differences. Cần HA cho chính LB.

### 15.3. Hai Server + HA-aware Query layer

~~~text
Targets --> A + sidecar --\
                           +--> HA-aware Query --> Grafana/ruler
Targets --> B + sidecar --/
A/B alerts ---------------------> Alertmanager cluster
~~~

Ưu điểm: query layer có thể hợp nhất logical series và HA-dedup, giảm gaps khi một replica mất. Nhược điểm: cần vận hành sidecar/store/query backends, external labels, replica labels, partial response policy và HA cho Querier/gateway.

### 15.4. HA scrapers + remote-write backend

~~~text
Targets --> Scraper A --remote_write--\
                                      +--> HA receiver/storage --> Query
Targets --> Scraper B --remote_write--/
                                      +--> Central rules/alerts
~~~

Ưu điểm: storage/query tập trung, dễ phối hợp nhiều clusters hoặc shards, backend có thể dedup theo replica. Nhược điểm: queue/backpressure/receiver HA, ingest delay, RPO và cost của backend.

Nếu scrapers là **Prometheus Agent mode**, chúng vẫn cung cấp discovery/scrape/remote write nhưng **không có local PromQL/rules**. Nếu WAN/central backend down, Agent không làm query fallback hay alert evaluator cục bộ.

### 15.5. Bảng quyết định

| Tiêu chí | Một Server | Hai Server + LB | HA-aware Query | Remote backend |
|---|---|---|---|---|
| Một scraper chết, vẫn có nguồn khác | Không | Có | Có | Có nếu scrape replicas |
| Một query backend chết, có endpoint còn sống | Không | Có nếu LB HA | Có nếu Query HA | Có nếu backend HA |
| Hợp nhất lịch sử từ A/B | Không | Không | Có khi cấu hình đúng | Tùy backend |
| Tránh double counting | Trực tiếp | LB chọn một nguồn/request | HA replica dedup | Cần dedup policy |
| Retention dài hạn ngoài một PV | Cần backup | Không tự có | Tùy object store/backend | Tùy storage HA |
| Query local nếu WAN đứt | Có khi Server sống | Có khi đường LB còn | Tùy live source/path | Có thể không nếu chỉ remote |
| Query/alerting local | Có | Có trên A/B | Có trên A/B hoặc central | Cần backend/ruler riêng |
| Scaling ingest bằng sharding | Không | Không khi cùng targets | Cần thêm partition/shards | Có thể, tùy thiết kế |
| Độ phức tạp | Thấp | Trung bình | Cao hơn | Cao, phụ thuộc backend |

**Không chọn kiến trúc dựa trên số containers.** Chọn theo RTO/RPO, data completeness, failure domains, N-1 query capacity và đội ngũ vận hành có thể duy trì hay không.


## 16. Tình huống chẩn đoán và các lỗi thiết kế dễ gặp

### 16.1. A mất, Grafana HTTP 200 nhưng một số metric biến mất

LB đã chuyển sang B. B Ready, nhưng `rate(http_requests_total[5m])` rỗng cho một số targets.

**Khả năng:** B không scrape target đó trong khoảng cần query, khác target discovery/config hoặc chỉ còn một sample trong range. LB không hợp nhất TSDB A/B. Kiểm tra raw `up`, lastScrape, labels và config của B, cùng expected target inventory.

### 16.2. Thêm HA rồi query throughput gần gấp đôi

Hai remote streams có labels `replica=a/b`. Backend query `sum(rate(...))` tăng gần gấp đôi dù traffic thực không đổi.

**Khả năng:** HA dedup chưa bật hoặc cấu hình replica label sai. So raw series và query settings, kiểm thử trước/sau bật dedup. **Đừng chia kết quả cho 2**: khi một replica down phép chia sẽ làm metrics còn một nửa.

### 16.3. Alerts trùng nhau dù Alertmanager đang chạy bình thường

Hai outgoing alerts cùng nội dung nhưng labels chỉ khác `replica`. Alertmanager có thể coi chúng là hai alerts khác nhau.

**Kiểm tra:** `alert_relabel_configs` trên A/B, tính đồng nhất alertname/cluster/job/instance/severity và AM gossip. Không drop toàn bộ labels; chỉ loại đúng nhãn HA cần loại ở **đường alert**.

### 16.4. Hai Prometheus pods cùng chết khi node gặp lỗi

Chúng cùng đặt trên một node/AZ hoặc dùng cùng PVC. `replicas: 2` chỉ nhân container count, không đảm bảo fault isolation. Xem placement, anti-affinity/topology spread, PV class/failure domain, CPU/OOM và shared secret/network dependencies.

### 16.5. Query layer trả partial khi một store down

Query fan-out có thể trả HTTP 200 nhưng thiếu một shard/group. Với hai HA replicas của cùng target, phần kết quả có thể vẫn đủ nếu nguồn khác khỏe. Với sharded targets, mất một shard làm mất cả subset metrics.

**Kiểm tra:** warnings, partial-response policy, expected partitions, StoreAPI health và canary series. Không báo “sự cố đã phục hồi” chỉ vì Grafana render chart.

### 16.6. Receiver down nhưng cả hai Prometheus vẫn local query được

Đây có thể là lỗi **forwarding/backend**, không phải scrape. Xem remote-write pending/failures, ingest receiver, WAL queue, auth/TLS và data freshness; local samples có thể vẫn được query ở A/B nhưng central query đang stale.

### 16.7. Shard 1 chết, shard 2 vẫn khỏe

Nếu shard 1/2 quản lý **khác targets**, shard 2 không tự scrape shard 1. Muốn chịu mất shard, cần HA replicas trong từng shard hoặc cơ chế reshard/failover chủ động.

### 16.8. Bảng xử lý nhanh

| Triệu chứng | Vấn đề nghi ngờ | Kiểm tra |
|---|---|---|
| A/B Ready, Grafana 503 | Query LB/gateway/Querier lỗi | External query probe, DNS, TLS, upstreams |
| A down, B Ready, query thiếu range | B không có samples | Query raw B, target lastScrape |
| Grafana chỉ dùng A dù B khỏe | Datasource pinned hoặc LB thiếu B | Query endpoint config và routing |
| Query HTTP 200 nhưng thiếu một cluster | Partial response | Warnings, partition inventory |
| Hai lần traffic sau HA | Chưa HA dedup | Replica labels/backend policy |
| Metrics hai clusters bị gộp | Nhầm cluster label | External labels/grouping |
| A/B không dedup được | Labels khác ngoài replica | So metric/job/instance/cluster identity |
| `rate()` biến động khi failover | Scrape lệch/reset/merge algorithm | Raw counters/timestamps |
| B thiếu một số targets của A | Discovery/config drift | `status/config` và `/targets` riêng |
| Hai Server lỗi scrape cùng lúc | Exporter/network/cert chung | Failure domain, shared dependencies |
| Hai pods cùng mất | Same node/AZ/storage | Placement, PV, OOM |
| Hai replicas khác shards nhưng một shard down | Nhầm sharding là HA | Shard-to-replica mapping |
| A disk hỏng, B query không đủ | Không replicate TSDB | Backup/remote/object-store checks |
| Central thiếu samples gần hiện tại | Remote write pending/receiver lag | Sender queue và data freshness |
| Object store thiếu recent data | Block upload chưa xong | Sidecar/live source and upload lag |
| `/-/healthy` 200 nhưng query timeout | Ready/query load khác health | `/-/ready`, CPU, query concurrency |
| Notifications gửi hai lần | Alert labels/gossip split-brain | Alert relabel, AM peer status |
| B còn sống nhưng không có alert | Rule drift/AM connectivity | `/rules`, `/alerts`, AM URLs |
| Cùng binary version nhưng query khác | Config/flags/data khác | Buildinfo, loaded config và raw query |
| Dashboard hiện 0 khi telemetry mất | Fill no-data thành 0 | External probe và absent logic |
| Query P99 xấu sau A chết | B không đủ N-1 capacity | CPU/RSS/concurrent query/latency |
| Query SLO đạt nhưng lịch sử mất | Availability ≠ durability | RPO evidence/restore drill |
| Backup có file nhưng restore thất bại | Version/consistency chưa được test | Restore trên data thử |

### 16.9. Tám câu hỏi đầu tiên của on-call

1. Grafana đang truy cập **query entrypoint nào**, có trả đúng series không?
2. Replica còn lại Ready và scrape được targets quan trọng chứ?
3. Query có **warnings/partial data** không?
4. Kết quả có đang **đếm đôi** hoặc mất shard/cluster labels không?
5. Rules và Alertmanager path còn hoạt động không?
6. Samples quanh T lỗi đã có ở B hoặc remote storage chưa?
7. Query gateway/B có đủ **N-1 capacity** không?
8. Có thay đổi config, deploy, secrets, DNS hoặc network trùng mốc lỗi không?

Nếu chưa có bằng chứng, ghi **UNKNOWN** thay vì tự suy “HA đã ổn” từ số pods Ready.


## 17. Bài tập thực hành có đáp án

### Bài A — Dự phòng scrape nghĩa là gì?

Prometheus A và B chạy trên hai máy độc lập, cùng scrape job `checkout-api`. A chết lúc 10:00, B vẫn scrape được targets. Đây là loại HA nào?

**Đáp án:** **Scrape redundancy**. B tiếp tục thu samples cho chính TSDB của B. Điều đó chưa bảo đảm query endpoint HA, historical durability hoặc alerting path.

### Bài B — Hai Server có tự replicate WAL không?

A đang giữ local WAL/blocks trên PV A. B có tự nhận bản sao các files này chỉ vì scrape cùng target không?

**Đáp án:** **Không.** Hai Prometheus Servers ghi TSDB/WAL riêng, không có clustered replication built-in. Nếu A mất PV, phải đánh giá B đã scrape được gì và backend/backup có giữ phần nào.

### Bài C — LB failover có merge dữ liệu?

A có sample tại 10:02 mà B không có. A chết 10:03; LB chuyển query sang B. Sample A có tự xuất hiện trong query B không?

**Đáp án:** Không. LB thông thường chỉ chọn một backend và **không merge TSDB histories**. Cần query layer/remote store có dữ liệu tương ứng hoặc backup/restore mới truy cập được samples chỉ có ở A.

### Bài D — Vai trò của readiness

Khi startup A đang WAL replay, `/-/healthy` trả 200 nhưng `/-/ready` trả 503. LB nên dùng endpoint nào để quyết định A nhận query?

**Đáp án:** `/-/ready` phù hợp hơn cho query routing vì chỉ 200 khi Server được đánh dấu sẵn sàng phục vụ query. `healthy` không đảm bảo query-ready.

### Bài E — Vì sao hai pods chưa đủ chịu lỗi node?

Hai Prometheus pods chạy cùng worker node và cùng storage class có volume trên node đó. Node chết. Cả hai có thể down?

**Đáp án:** Có. Để chịu lỗi node cần **separate placement/failure domains**, PV riêng và kiểm tra shared dependencies. `replicas:2` một mình chưa tạo HA cho loại lỗi này.

### Bài F — External labels là gì?

Replica A có `external_labels: {cluster:prod-east,replica:a}`, B có replica b. Có chắc local PromQL trên A luôn thấy nhãn `replica=a` không?

**Đáp án:** Không. `external_labels` được thêm trong đường giao tiếp với external systems/sidecar theo semantics tương ứng; chúng không mặc định là nhãn của mọi stored local raw series khi query tại Prometheus A.

### Bài G — Hai replicas và double counting

Remote query trả hai series cùng target, chỉ khác nhãn `replica`. Tổng `rate(http_requests_total[5m])` của cả hai bằng 800 rps, trong khi thực tế khoảng 400 rps. Có nên lấy 800/2 trong mọi tình huống?

**Đáp án:** Không. Khi một replica down hoặc lag, chia hai sẽ trả sai. Phải dùng backend **HA dedup** đúng nhãn replica và kiểm tra correctness.

### Bài H — `max without(replica)` có đủ thay dedup?

Một người chọn `max without(replica)` ở mỗi T để gộp hai counters. Có bảo đảm nó xử lý đúng counter resets và gaps?

**Đáp án:** Không. `max` là phép toán giá trị, không phải thuật toán HA merge. Reset, scrape lệch và staleness có thể dẫn tới kết quả sai. Dùng query backend có dedup được thiết kế cho replicas.

### Bài I — Query HTTP 200 nghĩa đủ dữ liệu?

Thanos Query có policy partial response, một StoreAPI mất nhưng trả HTTP 200 với warnings và kết quả từ các stores khác. Có thể tính SLI “đủ dữ liệu” là PASS không?

**Đáp án:** Chưa thể. Phải kiểm tra warnings, expected target/shard inventory và data freshness. Với shard bị mất hẳn, response có thể thiếu phần quan trọng dù thành công HTTP.

### Bài J — Query layer không có nhãn replica

A/B dùng external label `replica=a/b` nhưng Query không được cấu hình `query.replica-label=replica`. Có chắc Thanos tự dedup đúng không?

**Đáp án:** Không. Phải cấu hình/query backend nhận diện nhãn HA replica, đồng thời giữ partition labels phân biệt clusters/shards khác nhau.

### Bài K — Hai HA replicas cùng gửi alert nhưng vẫn có hai notifications

Alert labels của A/B chỉ khác `replica=a/b`. Cần chỉnh giai đoạn nào để Alertmanager có thể coi chúng là cùng alert?

**Đáp án:** Có thể dùng `alert_relabel_configs` (áp dụng **sau external labels**) để bỏ **HA replica label ở outgoing alerts** trên cả A/B, giữ cluster và các labels sự cố. Không drop nhãn này khỏi remote metrics chỉ để sửa alerts.

### Bài L — Alertmanager có tự đánh giá PromQL không?

Hai Prometheus đều dùng Agent mode và không có rule evaluator; đã triển khai 3 Alertmanager peers. Có tự sinh cảnh báo `up==0` không?

**Đáp án:** Không. Alertmanager nhận/route/dedup alerts; nó không chạy PromQL rule evaluation. Cần Prometheus Server/ruler ở nơi có dữ liệu queryable.

### Bài M — AM gossip có hứa exactly-once notifications?

Hai Alertmanager peer groups bị network partition, mỗi nhóm gửi một notification. Đây là lỗi chắc chắn?

**Đáp án:** Không hẳn. Alertmanager HA ưu tiên **fail-open**; duplicate notifications khi partition là một trade-off để tránh mất alerts. Cần kiểm tra gossip sau khi partition hồi phục, và chỉ đánh dấu lỗi nếu vượt chính sách/không phù hợp hành vi.

### Bài N — Availability math

Mỗi replica có xác suất query-ready `p=0.99` và lỗi hoàn toàn độc lập. Xác suất ít nhất một còn sống là bao nhiêu?

**Đáp án:**

\[
1-(1-0.99)^2=1-0.0001=99.99\%.
\]

Đây là mô hình lý tưởng, chưa xét LB/query gateway/target/network và correlated failures.

### Bài O — 99.9% SLO trong 30 ngày

Tháng giả định 30 ngày có bao nhiêu phút downtime budget ở SLO `99.9%`?

**Đáp án:** `30×24×60=43.200` phút; `43.200×0.001=43,2` phút. Cần định nghĩa SLI bằng query user thực, không chỉ trạng thái pods.

### Bài P — HA và sharding

Có hai Prometheus: A scrape namespace X, B scrape namespace Y. Khi A chết, B còn hoạt động. Có phải namespace X vẫn được thu thập vì có hai instances?

**Đáp án:** Không. Đây là **sharding** chứ không phải HA per shard. Muốn namespace X còn được scrape cần replica của shard X hoặc reshard/failover explicit.

### Bài Q — Quy mô hai shards với mỗi shard 2 replicas

Hệ thống có hai shards targets và yêu cầu mỗi shard chịu mất một replica. Cần tối thiểu bao nhiêu Prometheus processes?

**Đáp án:** `2 shards × 2 replicas/shard = 4` processes, giả định hai replicas tương đương trong mỗi shard, storage/failure domains tách đúng và query dedup phù hợp.

### Bài R — Khi mất một query node, remaining capacity?

Hai Prometheus xử lý 50/50 query load, mỗi node chỉ có capacity cho 60% tải tổng. A chết, B có đủ đáp ứng 100% query requests không?

**Đáp án:** Không. B chỉ chịu được 60% tải tổng theo giả định; cần **N-1 capacity planning**, load shedding/circuit-breakers hoặc tăng tài nguyên, nếu không failover có thể dẫn tới cascading overload.

### Bài S — Object storage upload và dữ liệu gần đây

Thanos Sidecar mới upload persisted block cách đây 90 phút. A mất disk và B cũng thiếu một số samples trong 90 phút đó. Có thể khẳng định bucket đã giữ toàn bộ dữ liệu nóng không?

**Đáp án:** Không. Phần head/WAL chưa thành block hoặc chưa upload có thể chỉ tồn tại local. Cần đánh giá live sources, receiver/hot storage, object store và backup theo RPO thực.

### Bài T — Remote write outage

Local A/B đều query được nhưng central query không cập nhật sau khi receiver down lâu. Có thể kết luận scrape HA vẫn khỏe còn data pipeline không khỏe không?

**Đáp án:** Có thể, **nếu** raw `up`/samples mới được xác minh trên A/B. Cần kiểm tra remote-write queue/retries/WAL truncation và receiver; local scrape healthy không bảo đảm central data completeness.

### Bài U — Bước nào xác nhận query failover thành công?

Sau stop A, `/api/v1/query` qua LB trả HTTP 200 nhưng vector rỗng cho `up{job="checkout-api"}`. Có thể ghi Query RTO là 0 không?

**Đáp án:** Không. Query SLI cần **kết quả đúng với target inventory**, không chỉ HTTP 200. Ghi mốc khi query endpoint phục vụ dữ liệu hợp lệ, đồng thời đo gaps/warnings.

### Bài V — Kiểm thử cảnh báo ngoài failure domain

Một monitor chạy trên chính node A scrape self-metrics A/B. Khi node A chết, monitor cũng chết. Thiết kế gì tốt hơn?

**Đáp án:** Đặt external synthetic monitor bên ngoài failure domain A/B, có alert route độc lập hoặc lớp monitoring khác, để phát hiện khi cả metrics plane bị mất. Tránh chỉ dùng self-monitoring tại node lỗi.

### Bài W — Trên một bản HA mất A, data đầy đủ?

Giả sử B đã scrape tương đương A và backend HA-aware dedup khỏe. Có thể hứa **zero data loss** trong mọi loại lỗi không?

**Đáp án:** Không. Hai scrapers có thể cùng mất network/exporter, data chưa ghi bền hoặc cả hai PV bị mất. Dedup chỉ hợp nhất **samples đã có**, không tạo samples chưa thu. RPO phải được đo và chấp thuận.

### Bài X — Chỉ số nào phản ánh availability và correctness?

Giả sử external query canary báo 99.99% HTTP success nhưng 2% requests trả warnings và thiếu một shard. Có thể nói query data-completeness SLO đạt 99.99%?

**Đáp án:** Không. HTTP availability và **data completeness** là hai SLI khác nhau. Cần loại/tính partial responses theo policy và so expected partitions/series.


## 18. Checklist production: HA scrape và query khi mất một máy

### 18.1. Mục tiêu và phạm vi chịu lỗi

- [ ] Có SLI/SLO **riêng** cho scrape continuity, query availability và data completeness.
- [ ] Có RTO/RPO cụ thể, không nhầm thời gian query hồi phục với khoảng dữ liệu có thể mất.
- [ ] Đã liệt kê failure domains: process, node, disk/PV, AZ, mạng, gateway, backend, credentials.
- [ ] Bảo đảm hai replicas **độc lập** với loại sự cố cần chịu, không chỉ có `replicas:2`.
- [ ] Có tài liệu N-1 query capacity khi mất một replica; không để replica còn sống overload.
- [ ] Có xác định rủi ro **correlated failure** do cấu hình, SDK, secrets, target hoặc network chung.
- [ ] Có external monitor chạy ngoài chính failure domain bị giám sát.
- [ ] Đã xác định khả năng query khi WAN/backend trung tâm bị mất nếu đây là yêu cầu.

### 18.2. Dự phòng scrape và TSDB riêng

- [ ] Hai Prometheus Servers scrape **cùng tập targets** cho một HA group.
- [ ] Scrape configs/discovery/relabeling/interval/timeout tương đương, không có drift ngoài mục đích.
- [ ] Có nhãn xác định `cluster` và `replica` rõ ràng cho remote/sidecar.
- [ ] Không giả định `external_labels` luôn nằm trên raw local PromQL series.
- [ ] Targets chính được kiểm tra bằng `/api/v1/targets` và raw `up` **trên từng replica**.
- [ ] Hai replicas nằm trên nodes/AZ khác nhau theo SLO topology.
- [ ] Mỗi replica có PVC/`storage.tsdb.path` riêng; không dùng multi-writer share.
- [ ] CPU, RAM, disk và PV capacity đủ cho workload khi một thành phần khác hỏng.
- [ ] Có startup/readiness/liveness probes phù hợp TSDB WAL replay.
- [ ] Không cho một rollout/restart tự động làm cả hai replicas biến mất cùng lúc.
- [ ] Có test một máy mất nhưng replica còn lại vẫn đến được exporters.

### 18.3. Truy vấn liên tục và tính đúng đắn

- [ ] Đã xác định query entrypoint mà Grafana/API clients thật sự sử dụng.
- [ ] Query LB/gateway hoặc Query frontend bản thân cũng có HA.
- [ ] Health check query backend dùng `/-/ready` hoặc chính sách readiness tương ứng, không chỉ TCP/health.
- [ ] Nếu dùng LB, hiểu rằng nó **không merge history** giữa A/B.
- [ ] Nếu cần merged history, có query layer/remote backend hỗ trợ HA dedup.
- [ ] HA replica label được backend nhận diện, **partition labels** được giữ để không dedup nhầm clusters/shards.
- [ ] Khi A/B đều sống, query không đếm đôi traffic/series.
- [ ] Không dùng `sum/avg/max without(replica)` làm cách dedup tổng quát.
- [ ] Query partial-response policy được quyết định theo SLO completeness, không tùy tiện chấp nhận mọi kết quả một phần.
- [ ] Có lưu/giám sát query warnings và StoreAPI/receiver health.
- [ ] Có canary/query nhận biết expected logical series và sample freshness, không chỉ HTTP 200.
- [ ] Khi A down rồi lên, query không bị double count hoặc mất nhãn chính.
- [ ] Grafana no-data/null policy không biến data gap thành zero giả.

### 18.4. Alerting HA

- [ ] Cả A và B đánh giá những alerting rules cần dự phòng, có validation `promtool check rules`.
- [ ] Đã kiểm tra ảnh hưởng của external `replica` labels lên alert identity.
- [ ] Có `alert_relabel_configs` đồng nhất (nếu cần) để outbound alerts của HA pair có cùng labels.
- [ ] Không drop các labels như cluster, service, instance cần phân biệt incidents thật.
- [ ] Prometheus gửi alerts tới **tất cả Alertmanager peers**, không chỉ một LB trước cụm AM.
- [ ] Alertmanager peers kết nối gossip, cùng routing/silences và notification state được xác minh.
- [ ] Có hiểu và chấp nhận chính sách fail-open/duplicate notifications khi AM partition.
- [ ] Có thử khi A rule evaluator down, B vẫn tạo alerts đúng.
- [ ] Có monitoring độc lập cho đường Alertmanager/API/notification receivers.
- [ ] Không coi AM HA là bằng chứng local TSDB hoặc query endpoint đã HA.

### 18.5. Lưu trữ, mở rộng và độ bền

- [ ] Hiểu local Prometheus TSDB **không clustered hay replicated**.
- [ ] Có backup/snapshot/restore đã **thực hành kiểm chứng**, không chỉ bản sao file.
- [ ] Không cho hai Prometheus processes cùng ghi vào một live TSDB directory.
- [ ] Có lưu ý rằng WAL và recent head samples chưa chắc được upload vào object store ngay.
- [ ] Nếu dùng Sidecar/blocks/object storage, đã đo độ trễ block upload và kiểm tra live historical gaps.
- [ ] Nếu dùng remote write, có giám sát queue pending, retries, receiver lag và RPO khi outage.
- [ ] Retention policy và RPO của backend storage được đánh giá theo yêu cầu, không dùng retention như HA guarantee.
- [ ] Nếu có sharding, **mỗi shard cần HA replica hoặc explicit failover**, không nhầm hai shards với hai bản sao.
- [ ] Replica labels không bị nhầm thành shard/partition labels trong query layer.
- [ ] Bộ nhớ, CPU, TSDB cardinality, WAL, query concurrency và network được capacity plan cho N-1.
- [ ] Hai active–active replicas đang scrape cùng group được tính là **nhân chi phí ingest**, không phải scale-out chia tải.

### 18.6. Runbook và diễn tập có bằng chứng

- [ ] Có runbook nhận diện lỗi process/node/disk/AZ/network/gateway/backend.
- [ ] Có phép thử ngắt một Prometheus ở **lab riêng**, không vô tình chạm production.
- [ ] Trong lúc A down, đo B scrape tiếp tục và query endpoint có dữ liệu đúng.
- [ ] Có kiểm tra `query warnings`/partial response trong lúc mất StoreAPI.
- [ ] Có kiểm tra double counting và counter/SLI correctness trước/sau failover.
- [ ] Có thử alert path từ B qua ít nhất một AM peer và test notification receiver.
- [ ] Có thử receiver/remote-write outage riêng, xác minh backlog và khả năng catch-up.
- [ ] Có baseline raw queries trước khi lỗi và timestamp UTC khi A down/recovered.
- [ ] Có ghi Scrape RTO, Query RTO và observed data gaps/RPO của mỗi drill.
- [ ] Khi khôi phục A, kiểm tra WAL replay/readiness, loaded config/targets và HA labels.
- [ ] Không xóa WAL/TSDB blocks chỉ vì muốn quá trình failover nhanh hơn.
- [ ] Có post-incident review cập nhật SLO, topology, capacity, monitoring và runbook.

**Tổng kết:** Để “mất một máy vẫn đo được và vẫn xem được metrics”, tối thiểu cần **hai Prometheus Servers độc lập cùng scrape** và **đường query có failover**. Nếu cần một view dữ liệu nhất quán qua các replicas, phải có **HA-aware dedup/query layer hoặc backend**. Nếu cần alerting và lịch sử bền vững, bổ sung **rule evaluators + Alertmanager HA + storage/backup**. HA không đồng nghĩa không có data loss, không đồng nghĩa đúng dữ liệu, và không đồng nghĩa scale ingest nhờ sharding; từng mục tiêu phải được đo bằng một SLI/RPO riêng.

## 19. Tài liệu tham khảo chính thức

1. [Prometheus FAQ — Can Prometheus be made highly available?](https://prometheus.io/docs/introduction/faq/)
2. [Prometheus Storage — Local TSDB không clustering/replication, snapshots và remote storage](https://prometheus.io/docs/prometheus/latest/storage/)
3. [Prometheus Configuration — external_labels, scrape_configs, alert_relabel_configs, Alertmanager destinations](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
4. [Prometheus Management API — health, readiness, reload](https://prometheus.io/docs/prometheus/latest/management_api/)
5. [Prometheus HTTP API — query, targets, rules, alerts và status](https://prometheus.io/docs/prometheus/latest/querying/api/)
6. [Prometheus Alertmanager high availability — gossip, fail-open, notification dedup và multi-peer destinations](https://prometheus.io/docs/alerting/latest/high_availability/)
7. [Prometheus Alertmanager — grouping, inhibition, dedup và routing](https://prometheus.io/docs/alerting/latest/alertmanager/)
8. [Prometheus Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
9. [Prometheus Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
10. [Prometheus Federation — /federate và hạn chế của federation source](https://prometheus.io/docs/prometheus/latest/federation/)
11. [Prometheus Remote Write tuning — WAL reader, shards, queue backlog và data loss window](https://prometheus.io/docs/practices/remote_write/)
12. [Prometheus Querying basics — lookback, staleness, time selectors](https://prometheus.io/docs/prometheus/latest/querying/basics/)
13. [Prometheus Query functions — rate, timestamp, absent, count_over_time](https://prometheus.io/docs/prometheus/latest/querying/functions/)
14. [Prometheus Query operators — aggregation, sum, max và vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
15. [Prometheus Data model — time series labels và identity](https://prometheus.io/docs/concepts/data_model/)
16. [Thanos Query — HA replica dedup, QueryAPI, partial response strategies](https://thanos.io/tip/components/query.md/)
17. [Thanos Sidecar — StoreAPI, object-store block uploads và requirement của local persistent storage](https://thanos.io/tip/components/sidecar.md/)
18. [Prometheus Command-line promtool — check config, check rules](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
19. [Prometheus Agent Mode — khi so sánh Server HA với Agent/remote-write scrapers](https://prometheus.io/docs/prometheus/latest/prometheus_agent/)

**Lưu ý phiên bản:** Bài dùng tài liệu Prometheus và Thanos hiện hành được đối chiếu tại ngày 06/12/2026. Tên flag/fields, query-layer partial-response và HA dedup semantics có thể khác theo bản triển khai; ưu tiên kiểm tra **build version, loaded config, HTTP response và tài liệu của backend thực**. Số đo SLO, lịch lỗi, hostnames và cấu hình trong bài là **ví dụ để học**, không phải kết quả đo từ một hệ thống production cụ thể.
