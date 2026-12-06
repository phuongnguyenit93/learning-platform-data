# Phân biệt federation với remote_write, remote_read và sao chép TSDB

Một hệ thống chạy Prometheus riêng tại hai cụm. Đội vận hành cần dashboard tổng requests/s toàn vùng, cần xem lại metrics trong 90 ngày và muốn khôi phục local TSDB khi một node mất ổ đĩa. **Federation**, **remote_write**, **remote_read** và **snapshot/backup TSDB** đều liên quan đến dữ liệu Prometheus, nhưng có **đường dữ liệu, ngữ nghĩa, độ đầy đủ và mục tiêu khác nhau**. Chỉ bật một tính năng trong số đó không tự giải quyết ba mục tiêu trên.

Bài thuộc chương **Federation** của module **OBSERVABILITY_METRICS_PROMETHEUS**: thực hành scrape, discovery, relabeling, time series labels, PromQL, rules, TSDB, Grafana, cardinality và hiệu năng. Trọng tâm: lựa chọn cơ chế đúng, cấu hình hai tầng Prometheus và kiểm chứng dữ liệu mà không nhầm federation là backup hay đồng bộ local database.

**Mục tiêu học tập**

1. Mô tả federation là **Prometheus đích pull những series được chọn ở Prometheus nguồn** qua endpoint **/federate**.
2. Hiểu **match[]**, hợp của nhiều selectors, **honor_labels**, **honor_timestamps** và khác biệt giữa một lần scrape với toàn bộ lịch sử.
3. Dùng **hierarchical federation** và **cross-service federation**, biết lúc nào nên federate recording rules.
4. So sánh chính xác với **remote_write** (push samples), **remote_read** (đọc raw samples theo query) và **snapshot/TSDB backup**.
5. Bảo toàn labels, Counter reset semantics, weighted ratios, histograms và timestamps; nhận diện duplicate khi có HA.
6. Ước lượng chi phí, vận hành bảo mật, theo dõi freshness, xử lý lỗi và kiểm tra RPO/RTO riêng.
7. Thực hành lab với hai leaf và một global Prometheus, giải bài tập định lượng và có runbook nghiệm thu.

## 1. Bốn câu hỏi vận hành khác nhau

### 1.1. Nhu cầu tổng hợp KPI từ nhiều nơi

**Federation** phù hợp khi global Prometheus cần **một tập metrics có chọn lọc**, thường đã được các leaf tính thành recording rules, từ nhiều Prometheus phụ trách những service/cluster khác nhau. Global **scrape** các series ấy định kỳ và xây lịch sử riêng từ khi bắt đầu thu thập. Các leaf vẫn giữ chi tiết instance/pod để drill down.

### 1.2. Nhu cầu đẩy metrics vào kho lưu trữ tập trung

**remote_write** biến Prometheus thành sender đẩy samples từ pipeline WAL/queue đến receiver hỗ trợ giao thức. Receiver có thể giữ lịch sử lâu hơn local TSDB hoặc cung cấp query API riêng; tính bền vững/HA là thuộc tính của receiver. Remote write **không tự động clone toàn bộ local blocks, cấu hình hay alert state**, và không tự backfill các blocks lịch sử đã tồn tại trước lúc bật.

### 1.3. Nhu cầu truy vấn raw data ở backend khác

**remote_read** cho query engine Prometheus lấy **raw samples/chunks theo selectors và time ranges** từ remote read endpoint rồi **chạy PromQL ở phía Prometheus truy vấn**. Nó không phải federation scrape một vài giá trị hiện tại; cũng không tự khôi phục dữ liệu thành local TSDB. Giao thức Remote Read API chưa được coi là stable và có thể khác theo phiên bản.

### 1.4. Nhu cầu phục hồi local database

**TSDB snapshot/backup** tạo điểm dữ liệu phục hồi ở local TSDB, phải được copy offsite, kiểm thử restore và backup riêng cấu hình/rules/Alertmanager/Grafana. Snapshot không tự scrape tiếp khi node chết; remote_write và federation cũng không thay thế backup nếu mục tiêu là phục hồi các TSDB files.

### 1.5. Sơ đồ các hướng truyền

~~~mermaid
flowchart TB
  E["Exporter /metrics"] -->|"scrape"| A["Prometheus Leaf A: WAL + TSDB + rules"]
  A -->|"GET /federate?match[]=... (pull)"| G["Prometheus Global: TSDB riêng"]
  A -->|"remote_write (push)"| R["Remote storage backend"]
  Q["Prometheus querying engine"] -->|"remote_read raw samples"| R
  A -->|"snapshot + copy offsite"| B["Backup repository"]
  B -. "restore có kiểm soát" .-> X["Prometheus TSDB được khôi phục"]
  G --> D["Global dashboards"]
  R --> D
~~~

Global không lấy byte-for-byte WAL/blocks của leaf. Remote receiver không tự là global Prometheus federation. Snapshot không phải một đường gửi samples liên tục.

### 1.6. Bảng so sánh

| Tiêu chí | Federation | remote_write | remote_read | Snapshot/backup |
|---|---|---|---|---|
| Khởi tạo | Global **pull** | Sender **push** | Querying Prometheus **đọc** | Operator/backup |
| Endpoint | **/federate** với **match[]** | Receiver remote write URL | **/api/v1/read** tương thích | **/api/v1/admin/tsdb/snapshot** |
| Loại dữ liệu | **Giá trị hiện tại** của selected series | Stream samples/labels và dữ liệu hỗ trợ khác | Raw history theo query | TSDB data tại snapshot |
| Phạm vi | Selectors tại global | Local samples sau write relabel | Selectors/time/backend | Blocks/head theo snapshot |
| Copy 30 ngày raw history có sẵn | **Không** | Không tự backfill từ blocks | Có thể đọc nếu remote có | Có thể khôi phục phần backup |
| Tự copy config, rules, alerts | **Không** | Không | Không | TSDB snapshot cũng không |
| Giữ mọi nhãn instance | Chỉ nếu selected metrics còn các nhãn | Tùy send/drop | Tùy data remote | Theo raw data được backup |
| Xây local TSDB ở đích | Global lưu selected samples qua scrape | Phụ thuộc backend | Không tự materialize | Khi restore |
| Tự replicate hai máy TSDB byte-for-byte | **Không** | Không | Không | Không liên tục |
| Đảm bảo HA scrape/alert | Không | Không | Không | Không |
| Rủi ro | Thưa timestamps, stale, double-count, rộng selector | WAL/backlog/lag/drop | Network/query cost/label mismatch | Backup cũ/không offsite/không restore |

**Điểm mấu chốt:** một Prometheus global có cùng tên KPI với leaf **không chứng minh** global có toàn bộ samples/blocks/rules của leaf.

## 2. Federation hoạt động ra sao?

### 2.1. GET /federate và match[]

Prometheus cung cấp endpoint **/federate** trả **mẫu gần thời điểm hiện tại của các series phù hợp**. Phải có ít nhất một tham số **match[]**, mỗi tham số là một **instant-vector selector**, ví dụ:

~~~text
GET /federate?match[]=up{job="checkout"}
~~~

Ví dụ gọi an toàn trên lab được phép:

~~~bash
curl -fsS -G 'http://leaf-a:9090/federate' \
  --data-urlencode 'match[]=up{job="checkout"}'
~~~

Một kết quả exposition giả định:

~~~text
# TYPE up untyped
up{job="checkout",instance="checkout-1:9100"} 1 1735732800000
up{job="checkout",instance="checkout-2:9100"} 1 1735732800000
~~~

Timestamp trong ví dụ exposition tính **milliseconds**; kết quả JSON Prometheus HTTP query API thường biểu diễn timestamps theo **seconds**. Các dòng trên là dữ liệu minh họa, không phải quan trắc thật.

### 2.2. Nhiều match[] tạo phép hợp

~~~bash
curl -fsS -G 'http://leaf-a:9090/federate' \
  --data-urlencode 'match[]=up{job="checkout"}' \
  --data-urlencode 'match[]={__name__="service:http_requests:rate5m"}'
~~~

Hai selectors được kết hợp theo **union** của series được chọn, không phải điều kiện AND/intersection. Regex như **{__name__=~"service:.*"}** có thể được dùng nhưng cần cân nhắc cardinality thực.

### 2.3. match[] không phải biểu thức PromQL tùy ý

Hợp lệ: **up**, **{job="checkout"}**, **service:http_requests:rate5m**.

Không đúng mục đích: **sum(rate(http_requests_total[5m]))** trong match[], vì đó là phép tính, không phải instant-vector selector. Muốn chọn kết quả tổng hợp, dùng **recording rule** tại leaf, sau đó federate metric recorded.

### 2.4. Federation không xuất toàn bộ lịch sử TSDB

Leaf có thể giữ 90 ngày samples nhưng /federate **không phải API /query_range với start/end/step** và không stream lại toàn bộ samples trong 90 ngày. Global bắt đầu có lịch sử **khi chính nó scrape các series được chọn**, với cadence và những khoảng mất scrape riêng.

Không được nói “đã cấu hình federation thì global có toàn bộ 90 ngày dữ liệu leaf”. Nếu dùng một thủ tục migration/backfill riêng, phải mô tả và kiểm thử nó ngoài federation.

### 2.5. Thời điểm scrape và timestamp mẫu khác nhau

Giả sử:

~~~text
Leaf scrape ứng dụng: 12:00:00 UTC
Leaf lưu sample:      12:00:00 UTC
Global GET /federate:12:00:35 UTC
Exposition từ leaf:  value=120, timestamp 12:00:00 UTC
~~~

Với **honor_timestamps: true**, Prometheus global có thể giữ timestamp được cung cấp từ leaf. Với **honor_timestamps: false**, global dùng thời điểm scrape của chính global. Dù cách nào, federation không bảo đảm nhận mọi raw sample xuất hiện giữa các lần scrape toàn cục.

Cần xét scrape jitter, timeout, nguồn có timestamps rõ ràng, staleness và lookback khi so.

### 2.6. honor_labels tránh phá job/instance gốc

Khi global scrape leaf, nhãn server-side có thể là **job="federation"** và **instance="leaf-a:9090"**. Nhưng metric từ /federate đã có **job="checkout"**, **instance="checkout-1:9100"**.

Với **honor_labels: true**, các nhãn của sample nguồn được giữ khi xung đột. Nếu false, các nhãn nguồn xung đột thường bị đổi sang **exported_job**, **exported_instance**, rồi job/instance của scrape target global được áp.

Điều này có thể làm sai grouping, legend, alerts hay links drill-down nếu không chủ ý. **external_labels** có quy tắc riêng, không bị honor_labels điều khiển; phải kiểm tra nhãn thật được lưu ở global.

### 2.7. Scrape interval không tái hiện toàn bộ mật độ mẫu

Nếu leaf scrape 15s nhưng global scrape /federate mỗi 60s, global chỉ nhận những sample được chọn khi mỗi lần scrape diễn ra. Một Counter raw có thể bị resample thưa, thiếu các điểm giữa, xử lý resets khác và tạo rate khác so với leaf.

Để tổng hợp service KPI, **tính rate trên raw Counters ở leaf trước**, rồi federate recorded service-level rate, thay vì trông chờ global tính rate trên các Counters đã lấy thưa với cùng độ chính xác.

### 2.8. Native histograms

Theo tài liệu Prometheus hiện hành, muốn lấy **native histograms** qua federation, scrape job ở global cần **scrape_native_histograms: true**, với khả năng protobuf scraping tương thích. Response có thể chứa nhiều metric families cùng tên nhưng loại float/histogram khác, khiến một số generic clients không xử lý được đúng dù Prometheus hỗ trợ.

Không tính p95 toàn cụm bằng trung bình các p95 leaf. Nếu cần p95 hợp nhất, thiết kế giữ phân phối (classic histogram bucket rates hoặc native histogram phù hợp) và tổng hợp đúng trước quantile.

### 2.9. Bảo mật /federate

Endpoint có thể lộ topology, labels tenant/service, targets, số request và các thông tin hệ thống. Đừng public /federate chỉ để global scrape dễ dàng; dùng network controls, TLS/auth, least privilege, scrape timeout và selectors có phạm vi đúng.

## 3. Hierarchical federation: leaf giữ chi tiết, global giữ KPI

### 3.1. Mô hình hai tầng

~~~mermaid
flowchart TB
  EA["Apps / exporters VN-A"] --> LA["Leaf VN-A: raw + recording rules"]
  EB["Apps / exporters VN-B"] --> LB["Leaf VN-B: raw + recording rules"]
  LA -->|"GET /federate selected KPI"| G["Global: scrape aggregates"]
  LB -->|"GET /federate selected KPI"| G
  G --> D["Global dashboard / SLO aggregate"]
  D -. "drill down" .-> LA
  D -. "drill down" .-> LB
~~~

Leaf có thể giữ instance/pod labels chi tiết; global chỉ lưu các recorded series đã tổng hợp. Đây là **một hình thức giảm dữ liệu ở cấp tổng hợp**, không phải sao lưu hay nhân bản TSDB.

### 3.2. Recording rules ở mỗi leaf

~~~yaml
groups:
  - name: federation-service-rates
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (environment, service) (
            rate(http_requests_total{
              environment="production"
            }[5m])
          )
      - record: service:http_requests_5xx:rate5m
        expr: |
          sum by (environment, service) (
            rate(http_requests_total{
              environment="production",
              status_class="5xx"
            }[5m])
          )
~~~

Các phép rate được tính **trước sum** theo từng Counter để phát hiện resets từng instance. Hai metrics giữ **total rate** và **5xx rate**, dùng làm tử/mẫu khi global cần error ratio trên tất cả requests.

### 3.3. Cấu hình global

~~~yaml
global:
  scrape_interval: 30s
  evaluation_interval: 30s

scrape_configs:
  - job_name: "federation-aggregates"
    scrape_interval: 60s
    scrape_timeout: 15s
    metrics_path: "/federate"
    honor_labels: true
    honor_timestamps: true
    params:
      "match[]":
        - '{__name__="service:http_requests:rate5m",environment="production"}'
        - '{__name__="service:http_requests_5xx:rate5m",environment="production"}'
    static_configs:
      - targets: ["leaf-vn-a.example.net:9090"]
        labels:
          source_cluster: "vn-a"
      - targets: ["leaf-vn-b.example.net:9090"]
        labels:
          source_cluster: "vn-b"
~~~

Đây là cấu hình minh họa cho lab; DNS/TLS/auth phải thay theo môi trường thật. **source_cluster** được gắn ở global để phân biệt leaf nếu metric exposition nguồn chưa mang nhãn đó. Nếu source đã có source_cluster xung đột, **honor_labels: true** giữ nhãn source, vì vậy cần quy ước nhãn nhất quán và kiểm chứng sau scrape.

### 3.4. Truy vấn trên global

~~~promql
sum by (service) (
  service:http_requests:rate5m{
    environment="production",
    source_cluster=~"vn-a|vn-b"
  }
)
~~~

Tỷ lệ lỗi tổng có trọng số traffic:

~~~promql
sum by (service) (
  service:http_requests_5xx:rate5m{
    environment="production",
    source_cluster=~"vn-a|vn-b"
  }
)
/
on(service)
sum by (service) (
  service:http_requests:rate5m{
    environment="production",
    source_cluster=~"vn-a|vn-b"
  }
)
~~~

Không average tỉ lệ phần trăm của mỗi cluster nếu traffic khác nhau.

### 3.5. Tại sao federate tử/mẫu thay vì một ratio?

| Cluster | Total rate/s | Error rate/s | Ratio |
|---|---:|---:|---:|
| vn-a | 100 | 1 | 1% |
| vn-b | 10 | 1 | 10% |

Trung bình không trọng số = **(1%+10%)/2=5,5%**. Tỷ lệ trên toàn requests = **(1+1)/(100+10)=2/110≈1,82%**. Nếu global chỉ nhận ratio đã tính riêng từng cluster, nó không còn thông tin lượng requests để tính đúng tỉ lệ chung.

### 3.6. Các nhãn biến mất sau aggregation không trở lại

| Nhãn | Raw ở leaf | Recorded ở leaf | Global federated |
|---|---|---|---|
| instance/pod | Có thể có | Thường bỏ | Không tái tạo |
| route | Có thể có | Có thể bỏ | Không tái tạo |
| service | Có | Giữ | Giữ |
| environment | Có | Giữ | Giữ |
| source_cluster | Không bắt buộc | Không bắt buộc | Gắn từ scrape target nếu không xung đột |
| replica | Cần cấu hình HA | Cần policy | Không tự dedup |

Nếu một dashboard cần drill down tới từng pod, query leaf raw data hoặc hệ thống lưu raw metrics riêng; đừng cố tìm nhãn đã bỏ trong recording rule.

### 3.7. Cadence của global có thể bỏ qua spike

Leaf rule interval 30s, global scrape 60s. Global **không tự nhận cả hai kết quả leaf giữa hai lần scrape**. Đỉnh throughput xảy ra và biến mất trong một lần 30s có thể không xuất hiện ở global.

Alert latency/fast spikes nên dùng dữ liệu có cadence phù hợp, thường đặt alert gần dữ liệu nguồn nếu cần; global trend/aggregate có thể chấp nhận resolution thưa hơn. Phải ghi trong hợp đồng chỉ số.

### 3.8. Kiểm tra trước khi triển khai

1. Xác nhận leaf recording rules tồn tại, đúng đơn vị và labels.
2. Kiểm tra source /federate ở scope nhỏ.
3. Kiểm tra **match[]** không chọn cả raw histogram/counter ngoài yêu cầu.
4. Đặt **honor_labels: true**, thống nhất source_cluster/replica.
5. Kiểm tra global target **up**, last scrape timestamp và output sample count.
6. So data leaf/global ở mốc tương ứng, giải thích độ trễ/cadence.
7. Kiểm tra ratio dùng total numerator/denominator chứ không average ratios.
8. Xác nhận HA/backup/retention là các luồng bảo vệ độc lập.

## 4. Cross-service federation: đưa đúng dữ liệu giữa hai hệ thống

### 4.1. Ví dụ một service cần cluster metrics

Prometheus chuyên thu thập **cluster capacity** giữ CPU/memory của pods/nodes. Prometheus của service checkout lại giữ application requests/latency. Đội checkout muốn tính resource usage của workload tương ứng, hoặc cảnh báo khi throughput giảm cùng lúc CPU pressure tăng.

Cross-service federation cho phép Prometheus service **scrape selected metrics qua /federate** từ Prometheus cluster. Nó không đồng bộ toàn bộ storage hay chuyển quyền sở hữu các cluster targets sang Prometheus checkout.

~~~mermaid
flowchart LR
  K["Cluster exporters"] --> C["Cluster Prometheus"]
  App["Checkout app metrics"] --> S["Checkout Prometheus"]
  C -->|"GET /federate selected resource metrics"| S
  S --> Q["Service queries + alerts"]
~~~

### 4.2. Chọn recording metrics có phạm vi rõ ràng

~~~yaml
scrape_configs:
  - job_name: "cluster-resource-federation"
    scrape_interval: 1m
    scrape_timeout: 15s
    metrics_path: /federate
    honor_labels: true
    params:
      "match[]":
        - '{__name__="namespace:container_cpu_usage:rate5m",namespace="checkout"}'
        - '{__name__="namespace:container_memory_working_set_bytes",namespace="checkout"}'
    static_configs:
      - targets: ["cluster-prometheus.example.net:9090"]
~~~

Đây là **tên recording metrics giả định**, không phải metrics đảm bảo xuất hiện trên mọi node exporter/kube-state-metrics. Cần tạo, kiểm tra labels và xem nguồn có dữ liệu trước khi dùng.

### 4.3. Đừng làm mất khóa join

Nếu CPU metric ở cấp namespace nhưng HTTP traffic ở cấp service, phép chia/ghép có thể chỉ đúng nếu **namespace đúng một service** hoặc đã có phân bổ CPU chính xác theo service. Một biểu thức giống về cú pháp không bảo đảm đúng về đơn vị và population.

Ví dụ khi hai recorded metrics đã cùng nhóm theo service:

~~~promql
sum by (service) (
  service:cpu_usage:rate5m{namespace="checkout"}
)
/
on(service)
sum by (service) (
  service:http_requests:rate5m{namespace="checkout"}
)
~~~

Tử có đơn vị CPU seconds/second (cores); mẫu có requests/second; kết quả có đơn vị CPU seconds/request nếu measurements và scope hợp lệ. Không gọi nó latency hoặc utilization %.

### 4.4. match[] không là ranh giới phân quyền

Selectors trong config global là lựa chọn **của client**, không phải chính sách bắt buộc ở source. Nếu source endpoint /federate có thể được gọi từ mạng khác mà không authz, caller có thể yêu cầu selectors khác. Với dữ liệu đa tenant cần proxy/network/TLS/authz và isolation thực sự, không chỉ một dòng match[] trông có vẻ giới hạn.

### 4.5. Cross-service federation có giới hạn

Nếu ứng dụng cần query ad hoc hàng tháng theo pod/route hoặc p99 toàn region, federation vài recorded Gauges không đáp ứng. Nếu cần khôi phục local TSDB của cluster Prometheus, federation cũng không đủ. Nó hợp với **selected current metrics**, chấp nhận cadence và độ phân giải, không phải archive full history.

## 5. remote_write khác federation ở luồng và độ phủ thời gian

### 5.1. Hai đường đi mẫu

~~~text
Federation:
Leaf -> GET /federate do Global scrape theo lịch
     -> selected current samples -> Global local TSDB

Remote write:
Leaf ingest -> local WAL -> per-destination reader/queue/shards
            -> HTTP push batches -> remote receiver/backend
~~~

Federation thường chỉ một sample hiện tại mỗi series trong mỗi lần global scrape. Remote_write xử lý **dòng samples từ ingest** theo WAL/queue, không cần global chủ động scrape từng đợt.

### 5.2. Cấu hình remote_write minh họa

~~~yaml
global:
  external_labels:
    cluster: "vn-a"
    replica: "prometheus-a"

remote_write:
  - name: "central"
    url: "https://metrics.example.net/api/v1/write"
    write_relabel_configs:
      - source_labels: [environment]
        regex: production
        action: keep
    queue_config:
      capacity: 10000
      max_samples_per_send: 2000
      max_shards: 20
~~~

URL, tên và các giới hạn chỉ minh họa, phải điều chỉnh theo receiver và chính sách bảo mật. **write_relabel_configs** chỉ gửi production, nghĩa là backend remote không có staging từ sender này. Không gọi receiver là full mirror nếu cấu hình cố tình filter.

### 5.3. Remote write có thể giữ nhiều raw samples hơn, nhưng không là backup

Remote write thường gửi stream samples (float/histogram/metadata tùy protocol), phù hợp cho backend long-term storage khi muốn nhiều raw metrics. Nhưng:

- Receiver có thể reject vì auth/quota/out-of-order.
- Queue có thể backlog do network/receiver chậm.
- **WAL horizon hữu hạn**; tài liệu tuning nêu rủi ro mất samples chưa gửi khi outage vượt khoảng **hai giờ**.
- Write relabel có thể drop và receiver có retention khác.
- Bật remote_write hôm nay không tự gửi lại toàn bộ các compacted TSDB blocks của tháng trước.

Backend có thể có durability/HA tốt; đó là thuộc tính của backend, **không phải cam kết tự động của giao thức remote_write**.

### 5.4. Đối chiếu một số mục tiêu

| Mục tiêu | Federation | remote_write |
|---|---|---|
| Global chỉ cần vài recorded KPIs | Thường phù hợp | Có thể gửi nhưng cần receiver riêng |
| Lưu gần đầy đủ raw samples lâu dài | Không theo cơ chế scrape hiện tại | Phù hợp hơn nếu backend đủ năng lực |
| Global muốn tự PromQL/alert trên selected series | Có thể | Chỉ khi receiver/query engine được bố trí |
| Gửi dữ liệu tới nhiều destinations | Global scrape nhiều nguồn | Sender cấu hình nhiều receiver queues |
| Lịch sử đã nằm ở local trước khi bật | Không tự backfill | Không tự backfill |
| Khôi phục cấu hình/WAL/TSDB blocks | Không | Không |
| Tự HA scrapers | Không | Không |

### 5.5. Có thể dùng đồng thời

Một kiến trúc thực tế:

~~~text
Leaf:
  Scrape raw metrics + rules
  Remote_write data đến backend dài hạn

Global:
  Federation scrape vài service aggregates
  Query local TSDB để phục vụ dashboard tổng quan

Long-term backend:
  Query raw samples lịch sử qua query API riêng
~~~

Cùng tên metric có thể mang **khác timestamp cadence, labels/retention và nguồn query** trên global và long-term backend. So con số phải giữ cùng T, population, expression và hiểu downsampling/dedup.

### 5.6. Không có lời hứa hiệu năng tuyệt đối

Federation match quá rộng có thể làm source phải phục vụ response lớn, global ingest nhiều series và network tốn RAM. Remote_write chỉ một tập metrics đã lọc có thể nhẹ hơn. Ngược lại, remote_write hầu hết raw series tăng WAL/queue/receiver workload.

Tối ưu bằng cách đo **matched series, ingestion rate, payload, scrape duration, queue lag, CPU/RAM và backend capacity**, không coi một giao thức đương nhiên rẻ hơn giao thức kia.

## 6. remote_read: truy vấn lịch sử raw ở backend khác

### 6.1. Remote read là query-time fetch

Remote_read cho **Prometheus query engine** lấy raw samples/chunks từ backend theo selectors/time ranges rồi chạy PromQL ở phía querying Prometheus. Nó khác federation scrape các giá trị hiện tại và khác remote_write đẩy samples khi ingest.

~~~mermaid
flowchart LR
  User["PromQL /api/v1/query"] --> E["Querying Prometheus"]
  E --> L["Local TSDB"]
  E -->|"Remote Read /api/v1/read"| R["Remote raw backend"]
  L --> E
  R --> E
  E --> Result["Vector / Matrix"]
~~~

### 6.2. Cấu hình remote_read minh họa

~~~yaml
remote_read:
  - name: historical
    url: "https://metrics.example.net/api/v1/read"
    remote_timeout: 1m
    read_recent: false
    required_matchers:
      tenant: checkout
~~~

Phải xác minh backend hỗ trợ giao thức và phiên bản config. **required_matchers** có thể giảm remote calls nếu query thiếu equality matchers cần thiết; nó không thay thế authentication/authorization/tenant isolation.

### 6.3. Remote read không tạo một TSDB backup mới

Remote_read **không materialize mọi raw samples từ remote vào local TSDB** để sau đó copy directory, mà thực hiện retrieval trong query path. Query phụ thuộc network, endpoint uptime, labels/retention và resource của query engine. Nếu backend remote down, query có thể timeout hoặc trả thiếu data.

Nếu cần bản khôi phục độc lập, vẫn phải có backup/restore theo kế hoạch.

### 6.4. External labels có quy tắc đặc biệt

Tài liệu Prometheus Remote Read API ghi rõ:

- Bên cung cấp remote read có thể bổ sung external labels vào response dù chúng không được lưu trong raw TSDB.
- Bên gọi remote read gửi own external labels như equality matchers bổ sung và loại khỏi response sau đó.
- Nếu nhãn bên gọi và bên nhận không khớp, truy vấn có thể **rỗng** dù backend chứa samples.

Đây là lỗi cấu hình hay nhầm với retention gap. Kiểm tra labels ở **hai phía** trước khi kết luận mất dữ liệu.

### 6.5. Remote read không là Prometheus query API của backend

Nhiều backend có **Prometheus-compatible /api/v1/query(_range)** để Grafana query trực tiếp. Đó là đường **Grafana → backend query engine**; nó khác **Prometheus → /api/v1/read** truy xuất raw samples rồi PromQL evaluate tại client.

Với query lớn, remote_read có thể chịu giới hạn memory/network khi raw samples phải được tải về Prometheus. Chọn kiến trúc theo workload và năng lực backend, không tự động coi remote_read là distributed query engine.

### 6.6. Khi nào dùng remote_read?

- Backend đã có raw history phù hợp, API hỗ trợ.
- Muốn Prometheus local query kết hợp dữ liệu remote theo selector/time.
- Đã chấp nhận overhead, timeout, label matching và dependency.
- Không nhầm nó với federation, archive/ingestion hoặc TSDB file restore.

Muốn vài KPIs hiện tại: federation có thể đơn giản hơn. Muốn archive nhiều samples lâu dài: remote_write + long-term backend có thể phù hợp hơn. Muốn khôi phục TSDB file: snapshot/backup.

## 7. Sao chép TSDB và snapshot không phải federation

### 7.1. Local TSDB lưu điều gì?

Prometheus lưu samples trong **head**, **WAL**, các blocks đã compact, index và metadata. Mỗi Prometheus quản lý local data directory riêng; federation không gửi những files này từ leaf sang global.

~~~text
Local data directory
  <ULID-block>/chunks, index, meta.json, tombstones
  chunks_head/
  wal/
  wbl/              # nếu phiên bản có sử dụng
  snapshots/        # nếu đã tạo snapshot
~~~

Global tự ingest các selected samples nhận qua mỗi lần scrape endpoint **/federate**; nó không nắm bản sao WAL/blocks byte-for-byte của leaf.

### 7.2. Snapshot TSDB là điểm khôi phục

Prometheus cung cấp TSDB snapshot admin API cần được bật có kiểm soát:

~~~text
--web.enable-admin-api
POST /api/v1/admin/tsdb/snapshot
~~~

Lệnh minh họa trên **lab có quyền**:

~~~bash
curl -fsS -X POST \
  'http://127.0.0.1:9090/api/v1/admin/tsdb/snapshot'
~~~

Snapshot ở dưới storage.tsdb.path/snapshots. Tùy chọn **skip_head=true** có thể bỏ dữ liệu còn trong head chưa compact. Phải kiểm tra thời điểm mẫu cuối được phục hồi thay vì chỉ xem status=success.

Snapshot nằm cùng disk với primary **không phải offsite backup** khi có nguy cơ mất volume; cần copy sang failure domain độc lập, checksum/manifest, retention, bảo mật và **restore drill** trên instance riêng.

### 7.3. Không copy nóng một TSDB đang ingest tùy ý

Khi Prometheus rotate WAL/compact blocks, copy file không có điểm snapshot nhất quán có thể tạo bản backup thiếu mẫu hoặc không restore được. Tài liệu Prometheus khuyến nghị snapshot. Không trộn blocks/WAL leaf vào thư mục đang chạy của global rồi gọi đó là replication.

Nếu cần migration/backfill, dùng công cụ/backend hỗ trợ và kiểm tra timestamps, overlapping blocks, labels, retention.

### 7.4. Snapshot không tự chứa config/rules

| Dữ liệu | Federation mang theo? | Snapshot TSDB bảo vệ? |
|---|---|---|
| Selected current samples | Có | Trong phạm vi snapshot nếu đã được ingest |
| Raw history của leaf | Không đầy đủ | Có trong phạm vi snapshot |
| WAL/blocks local | Không | Dữ liệu snapshot có thể restore |
| prometheus.yml, discovery configs | Không | Không |
| Alerting/recording rules | Không | Không |
| TLS/credentials | Không | Không |
| Alertmanager config/silences | Không | Không |
| Grafana dashboards/datasources | Không | Không |
| Manifests/PVC/networking | Không | Không |

Phục hồi cả nền tảng observability cần nhiều artifacts và quy trình, không chỉ TSDB snapshot.

### 7.5. Các loại retention độc lập

~~~text
Leaf local retention: 15 ngày
Global federation retention: 7 ngày
Remote backend retention: 365 ngày
Backup snapshot retention: 90 ngày
~~~

Cả bốn có thể đồng thời đúng. Global giữ lịch sử từ những lần nó scrape, không tự có dữ liệu trước khi federation được bật. Remote backend chỉ giữ samples đã ingest. Snapshot bảo vệ đúng dữ liệu tại thời điểm chụp và theo lựa chọn head.

**Federation freshness**, **remote_write lag**, **backup RPO** và **monitoring RTO** là bốn khái niệm khác nhau. Một sample global mới 30 giây trước không đồng nghĩa bản backup TSDB có RPO 30 giây.

### 7.6. Leaf hỏng nhưng global vẫn sống

Global còn **những selected samples nó từng ingest** cho đến khi retention loại chúng; không tự scrape exporters thay leaf, không có toàn bộ raw history hoặc rules của leaf. Muốn không ngừng giám sát cần scraper HA và alerting dự phòng. Muốn restore local TSDB cần backup offsite và kiểm thử khôi phục.

## 8. Nhãn, HA replicas và vấn đề double-count

### 8.1. Hai cluster độc lập khác hai replica HA

- **VN-A, VN-B:** hai leaf scrape populations khác nhau, global có thể cộng chúng khi labels nguồn phân biệt đúng.
- **HA A/B cùng cluster:** hai Prometheus cùng scrape **một population** để dự phòng. Nếu global nhận cả hai streams và sum, workload có thể bị cộng đôi.

### 8.2. Ví dụ double-count

~~~text
Replica A: {service="checkout",replica="a"} -> 100 req/s
Replica B: {service="checkout",replica="b"} -> 100 req/s
~~~

Một query global:

~~~promql
sum by (service) (
  service:http_requests:rate5m{service="checkout"}
)
~~~

có thể trả **200 req/s** dù workload thật **100 req/s**. **sum without(replica)** vẫn cộng hai bản quan sát, không phải HA dedup.

### 8.3. Ý nghĩa nhãn

| Label | Mục đích |
|---|---|
| cluster/source_cluster | Phân biệt populations để tổng hợp |
| replica | Phân biệt HA duplicate streams của cùng population |
| environment/tenant | Phạm vi dữ liệu và isolation |
| service/namespace | Workload business grouping |
| job/instance | Target identity, cần honor_labels thích hợp |

Không drop replica ở cả hai streams chỉ để biến chúng thành một labelset: có thể gây duplicate/out-of-order samples hoặc dữ liệu nhập nhằng. HA dedup cần backend/query layer hoặc kiến trúc chọn một nguồn ổn định có failover được kiểm chứng.

### 8.4. honor_labels và nhãn source_cluster

Khi global đặt source_cluster cho scrape target nhưng source series đã có source_cluster khác, **honor_labels: true** ưu tiên nhãn từ sample nguồn nếu xung đột với server-side target label.

Kiểm tra ba điểm: **raw /federate exposition**, **target labels global**, **series được ingest global**. Rà metric relabeling và external labels. Hãy có một hợp đồng nhãn với người sở hữu rõ, tránh ghi đè ở nhiều lớp không kiểm soát.

### 8.5. Không có transaction snapshot đa nguồn

Leaf A và leaf B có scrape/evaluation timestamps lệch vài giây. Global cũng scrape các leaf theo thời gian riêng. Kết quả tổng tại T không phải một transaction nhất quán giữa nhiều local databases; phải tính tới lookback, staleness, delayed data và business window.

### 8.6. Metric dedup và alert dedup là hai vấn đề

Hai HA Prometheus có thể gửi alerts tới Alertmanager HA. Alertmanager dedup theo alert labels/grouping, khác metric HA dedup ở backend/query layer. External label replica có thể ảnh hưởng alert identity; xử lý alert_relabel_configs theo chính sách riêng.

Alertmanager chỉ gửi một notification **không có nghĩa** federation đã loại một trong hai metric streams trùng.

### 8.7. Không cấu hình federation hai chiều không kiểm soát

~~~text
A scrape selected metrics từ B /federate
B scrape selected metrics từ A /federate
~~~

Nếu cả hai cùng match metrics đã được nhập từ bên kia, có thể tạo vòng lặp samples và nở cardinality. Thiết kế **DAG/cây hướng lên**, whitelist recording rules và ngăn metrics đã federate quay về nguồn.

### 8.8. Count không chứng minh lịch sử đầy đủ

~~~promql
count by (source_cluster, replica) (
  service:http_requests:rate5m
)
~~~

cho số series hiện có theo labels, không chứng minh mọi historical sample đã đến global. Cần source inventory, timestamps, scrape success và kiểm tra gaps.

## 9. Cardinality, chi phí và freshness của federation

### 9.1. Ước lượng số samples vào global

Giả sử có **10 Prometheus leaf**, mỗi leaf expose **200 recorded series** và global scrape **60 giây/lần**:

~~~text
Global active series S ≈ 10 × 200 = 2.000
Samples/ngày ≈ 2.000 × 86.400/60 = 2.880.000
~~~

Nếu mỗi leaf expose **50.000 raw series**:

~~~text
S ≈ 10 × 50.000 = 500.000
Samples/ngày ≈ 500.000 × 1.440 = 720.000.000
~~~

Đây là số vị trí mẫu lý tưởng, không phải số bytes disk hay RAM thực: histogram sample size, series churn, missing scrapes và compression thay đổi chi phí. Nhưng nó cho thấy whitelist recording rules thường giúp global nhẹ hơn nhiều so với federate mọi raw pod metric.

### 9.2. /federate là workload của cả source và global

Khi global GET /federate, source chọn matched series và render exposition payload. Một selector regex quá rộng tăng index/network/CPU ở source; global lại phải parse/ingest nhiều samples.

~~~yaml
params:
  "match[]":
    - '{__name__="service:http_requests:rate5m"}'
    - '{__name__="service:http_requests_5xx:rate5m"}'
~~~

Đây là whitelist tốt hơn chọn mọi metric family rồi mới drop ở global khi chỉ cần hai KPIs. Metric relabeling tại global **không loại bỏ chi phí payload đã được source gửi**.

### 9.3. Scrape limits và timeout

~~~yaml
scrape_configs:
  - job_name: federation-kpi
    metrics_path: /federate
    scrape_interval: 60s
    scrape_timeout: 15s
    honor_labels: true
    sample_limit: 20000
    body_size_limit: 20MB
    params:
      "match[]":
        - '{__name__="service:http_requests:rate5m"}'
    static_configs:
      - targets: ["leaf-a:9090"]
~~~

Ngưỡng trên chỉ minh họa; phải xem phiên bản và volume thật. Khi response vượt một limit, **scrape có thể thất bại toàn bộ**, không phải mặc định nhận 20.000 samples đầu tiên.

### 9.4. Hai nghĩa của metric up tại global

~~~promql
up{job="federation-kpi",instance="leaf-a:9090"}
~~~

là trạng thái **global scrape leaf**. Nếu federation match raw metric:

~~~promql
up{job="checkout",instance="checkout-1:9100"}
~~~

thì series này biểu diễn **leaf scrape exporter checkout**. Có một metric up bằng 1 không chứng minh cả hai tầng đều khỏe. Giám sát cả endpoint federation và danh sách targets nguồn kỳ vọng.

### 9.5. Các metrics quan sát hữu ích

~~~promql
scrape_duration_seconds{job="federation-kpi"}
~~~

~~~promql
scrape_samples_scraped{job="federation-kpi"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="federation-kpi"}
~~~

~~~promql
scrape_body_size_bytes{job="federation-kpi"}
~~~

Tên/availability có thể khác tùy version. Nếu scrape duration tiến gần timeout hoặc sample count tăng bất thường sau rollout, cần kiểm tra regex/match[] và cardinality trước khi tăng timeout/limits vô hạn.

### 9.6. Sample freshness và absence

~~~promql
time() - timestamp(
  service:http_requests:rate5m{source_cluster="vn-a"}
)
~~~

đo tuổi của sample được chọn tại evaluation T. Nhưng khi series đã stale hoặc biến mất, biểu thức có thể **rỗng** chứ không trả giá trị tuổi rất lớn. Với một service bắt buộc:

~~~promql
absent(
  service:http_requests:rate5m{
    service="checkout",
    source_cluster="vn-a"
  }
)
~~~

Giám sát hàng trăm services cần expected inventory, không chỉ nhìn những series còn xuất hiện và suy ra tất cả đều đủ.

### 9.7. Rescrape Counter thưa làm thay rate

Nếu leaf scrape raw Counter mỗi 15 giây, nhưng global chỉ federate Counter một lần mỗi 5 phút rồi chạy **rate(counter[5m])**, cửa sổ có thể không đủ số mẫu; resets/peaks có thể bị bỏ lỡ.

Thường nên:

~~~text
Leaf raw Counter 15s
  -> rate(raw_counter[5m]) per instance
  -> sum by(service) recording rule mỗi 30s
  -> Global /federate selected recorded rate mỗi 60s
  -> Global sum và weighted ratio across clusters
~~~

Recorded rate là tốc độ kiểu Gauge, không phải Counter. Không áp rate lần nữa hoặc sum các points rate như requests count nếu chưa xử lý trọng số thời gian/đơn vị.

### 9.8. Histogram quantile không gộp được từ p95 leaf

~~~text
p95 ở leaf A = 0.2 s
p95 ở leaf B = 1.0 s
(0.2+1.0)/2 = 0.6 s
~~~

**0.6s không phải p95 toàn requests.** Với classic histograms có bucket boundaries phù hợp, nên federate bucket rates đã tính ở leaf (giữ le) rồi merge distribution trước histogram_quantile:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    service:http_request_duration_seconds_bucket:rate5m
  )
)
~~~

Với native histograms cần pipeline và phiên bản hỗ trợ native sample type. Nếu HA chưa dedup, merge buckets cũng có nguy cơ double-count.

### 9.9. Recording rule tradeoff

Leaf rules tăng CPU evaluation và stored samples; global federation tăng HTTP scrape, index/TSDB và query workload. Cần đo số raw series, output recorded series, rule duration, scrape duration, global storage growth và sự đúng đắn trước khi quyết định.

Tối ưu tốt giữ các nhãn cách ly tenant/cluster và giữ độ phân giải cần cho SLO/alerts; không giảm tải bằng cách loại bỏ dữ liệu nghiệp vụ thiết yếu.

## 10. Runbook khi federation trả thiếu, trùng hoặc chậm

### 10.1. Bảng triệu chứng

| Triệu chứng | Nguyên nhân có thể | Kiểm tra trước |
|---|---|---|
| Global up của leaf = 0 | HTTP/TLS/auth/network/timeout/scrape limit | Global Targets và last scrape error |
| Leaf có metric nhưng global không thấy | match[] sai, rule không tồn tại, relabel drop | Source /federate response |
| job đổi từ checkout thành federation | honor_labels false | exported_job/exported_instance |
| Thiếu nhãn source_cluster | Label target/source collision | Exposition và target labels |
| Throughput gấp đôi | Hai HA replicas chưa dedup | Count by replica/source |
| Không có dữ liệu trước ngày bật federation | Không có backfill history | Thời điểm global job khởi chạy |
| Spike 30s không xuất hiện | Global scrape interval quá thưa | So source/global timestamps |
| rate Counter ở global rỗng | Không đủ điểm trong range window | Raw sample interval |
| Scrape /federate timeout | Quá nhiều matched series/source tải cao | Duration, samples/body size |
| Global scrape healthy nhưng một KPI vắng | Selector có union nhưng KPI không match | Kiểm tra match[] riêng |
| Một series stale | Leaf rule/scrape không còn output | timestamp, absent, source up |
| Native histogram mất | Scrape config/protobuf không tương thích | scrape_native_histograms, versions |
| p95 global bị lệch | Avg p95 hoặc bucket schema không thống nhất | Bucket rates và le labels |
| Remote backend có raw history, global không | Data paths và retention khác nhau | Datasource và ingest history |
| Leaf down kéo theo alert down | Không có HA rule evaluator | HA scraper/Alertmanager topology |

### 10.2. Bước 1 — ghi bối cảnh không thể thay đổi giữa phép thử

~~~text
Global Prometheus version + scrape job
Source Prometheus version / endpoint
Exact match[] selectors
honor_labels, honor_timestamps, source_cluster
Source metric name, labels, unit
Global time T, source time T, expected series
Scrape interval, rule interval, timeouts, limits
Grafana datasource / tenant / query type
~~~

Không so source query tại T cũ với global query ở now rồi quy lỗi sai dữ liệu. Timestamps, filters, backend và sự khác biệt cadence phải được ghi rõ.

### 10.3. Bước 2 — xem global /targets

Mở Targets của global và xem **health**, last scrape, last error, scrape duration. Dùng:

~~~promql
up{job="federation-kpi"}
~~~

Nếu target down, điều tra HTTP/TLS/auth/proxy/timeout/limits. Nếu target up, vẫn phải kiểm tra dữ liệu từng **match[]**: source có thể trả response hợp lệ nhưng selector không match series mong đợi.

### 10.4. Bước 3 — gọi source /federate cùng selector

~~~bash
curl -fsS -G 'http://leaf-a:9090/federate' \
  --data-urlencode 'match[]={__name__="service:http_requests:rate5m"}'
~~~

Kiểm tra response có đúng metric name, labels, timestamp, value và sample type. Nếu rỗng, query metric trên leaf bằng PromQL instant tại T gần tương ứng và xem rule evaluation health.

Không dùng matcher quét toàn bộ series chỉ để xác định lỗi của một KPI.

### 10.5. Bước 4 — kiểm tra các tầng nhãn

So ba thứ:

1. Series từ source exposition.
2. Discovered/static target labels của global.
3. Series đã ingest ở global.

Tìm lỗi honor_labels, nhãn bị đổi thành **exported_job**, source_cluster conflict, metric relabeling hoặc external labels được áp sai bối cảnh. Đừng sửa bằng cách sum không labels rồi vô tình cộng lẫn tenants hoặc replicas.

### 10.6. Bước 5 — đối chiếu timestamps và cardinality

~~~promql
timestamp(
  service:http_requests:rate5m{
    service="checkout",
    source_cluster="vn-a"
  }
)
~~~

Cùng với **time()-timestamp(...)**, source rule cadence và global scrape interval, kiểm tra xem sample global có cũ hơn source hay đã stale. Nếu global không còn series, age expression có thể rỗng; cần expected inventory/absence alert.

Một metric recorded mỗi 30s nhưng global scrape 60s không có đầy đủ điểm của source; đây có thể là **hành vi thiết kế**, không phải bug engine.

### 10.7. Bước 6 — xác định tầng đầu tiên sai

~~~text
Exporter data
 -> Leaf scrape/raw TSDB
 -> Leaf recording rule
 -> Source /federate
 -> Global HTTP scrape
 -> Global TSDB labelsets/timestamps
 -> Global PromQL
 -> Grafana transformations / formatting
~~~

Nếu leaf rule không có metric, không cần sửa Grafana. Nếu /federate đúng nhưng global không có, kiểm tra scrape job/labels/limits. Nếu raw PromQL đúng nhưng Stat hiển thị khác, xem transformations và units.

### 10.8. Bước 7 — điều tra HA riêng

~~~promql
count by (service, source_cluster, replica) (
  service:http_requests:rate5m
)
~~~

Phân loại: hai streams có phải cùng target workload không, hay hai clusters khác nhau? Nếu là HA replicas, cần dedup ở backend/query layer hoặc chính sách chọn nguồn rõ. Không mặc định aggregation bỏ replica sẽ giải quyết.

### 10.9. Bước 8 — tìm bottleneck

Với source /federate chậm: matched S, regex, response body, CPU, TSDB, network/proxy. Với global scrape failed: timeout/body/sample limits. Với global queries chậm: global head series, query_range steps, aggregation/grouping.

Tăng mọi giới hạn vô hạn có thể khiến cả source lẫn global hết RAM/CPU, làm gián đoạn local alerts. Tối ưu selector/recording rules trước khi tăng tài nguyên có kiểm soát.

### 10.10. Bước 9 — thử một thay đổi trên lab hoặc bản sao

Ví dụ thứ tự:

1. Sửa selector/metric name đúng.
2. Sửa honor_labels nếu source job/instance bị ghi đè.
3. Chốt quy ước source_cluster/replica.
4. Giữ numerator/denominator cho weighted SLO.
5. Giảm cardinality match[] nếu global chỉ cần KPIs.
6. Điều chỉnh cadence có đánh giá độ phân giải spike.
7. Tạo đường HA/failover riêng nếu cần.

Sau mỗi lần, so **labelsets + sample timestamps + unit + numeric values**. Không chấp nhận sửa thành công chỉ vì response ngắn đi nếu đã mất một cluster hoặc service bắt buộc.

### 10.11. Bước 10 — ghi biên bản và rollback

~~~text
INCIDENT:
  Missing/incorrect metric:
  Source and global identities:
  Exact match[] and scrape job:
  Source exposition:
  Global up, scrape duration, last error:
  Labels/timestamps before and after:
  Data gap or duplicate:
  Root cause:
  Corrective change:
  Verified business value:
  HA/backup/retention implications:
  Rollback path:
~~~

Một kết luận tốt cần phân biệt **độ đúng của selected federation data**, **khả năng truy vấn lịch sử** và **khả năng khôi phục local TSDB**. Đây là những kiểm thử độc lập.

## 11. Những tình huống quyết định kiến trúc

### 11.1. Muốn xem tổng CPU/requests nhiều cụm

Chọn federation **recording rules** khi muốn số liệu tổng quan hiện tại, ít series và drill-down sang leaf. Kiểm tra labels/source_cluster để không lẫn populations.

### 11.2. Muốn raw metrics 365 ngày

Chọn remote_write tới backend có retention/durability/query API phù hợp. Nếu local chỉ giữ 15 ngày, global federation 7 ngày không thể thay long-term raw archive. Kiểm tra WAL backlog/remote ingestion lag và failure policies.

### 11.3. Muốn query raw history ở backend khác từ một Prometheus

Xem remote_read nếu backend hỗ trợ, đồng thời đo network/CPU/query limits và external label matching. Có thể query trực tiếp remote backend bằng Grafana datasource nếu backend có query API tương thích; không nhầm đường đó là remote_read protocol.

### 11.4. Muốn cứu một Prometheus mất disk

Tạo TSDB snapshot nhất quán, copy offsite, backup config/rules, thực hiện restore drill. Không trỏ federation về server chết để kỳ vọng tự tạo lại WAL/blocks.

### 11.5. Muốn alerts tiếp tục khi leaf A chết

Cần **leaf B independent HA scraper/rule evaluator**, Alertmanager HA nếu yêu cầu, routing/query failover. Federation global có thể tiếp tục hiển thị lịch sử đã ingest nhưng không tự scrape exporters thay A.

### 11.6. Global phải biết sự cố 20 giây

Một global scrape interval 60s không bảo đảm thấy spike 20s. Đặt alert ở leaf hoặc thiết kế metrics/window/resolution phù hợp; không nâng đơn vị hoặc tính average để che mất độ phân giải.

### 11.7. Hai HA replicas gửi cùng data

Không cộng toàn bộ labelsets thành throughput tổng. Cần HA dedup/replica label policy và hiểu bên nào thực hiện. Không dùng sum without(replica) thay dedup.

### 11.8. Cần p95 toàn vùng

Không average các p95 leaf. Giữ phân phối (classic histogram buckets có nhãn le hoặc native histograms tương thích), tổng hợp đúng trước histogram_quantile và kiểm tra cùng bucket schema.

### 11.9. Cần dữ liệu chính xác theo phút cho báo cáo tính tiền

Federation tại nhiều scrape timestamps khác nhau có thể có gaps hoặc bỏ điểm; phải kiểm tra yêu cầu business về completeness, dedup, time alignment, Counter reset và nguồn raw/recording. Không dùng global sample 60s để cam kết accounting từng request nếu không có kiểm chứng.

### 11.10. Cần bảo mật dữ liệu theo tenant

Match[] ở client không phải authz tại source. Dùng network/TLS/auth/tenant isolation, tránh expose /federate rộng cho mọi môi trường. Remote backend cũng cần authz/tenant restrictions riêng.

## 12. Lab thực hành: hai leaf và một global Prometheus

### 12.1. Mục tiêu, điều kiện và an toàn

Bài lab có hai chế độ:

- **Tính tay từ dữ liệu giả định:** không cần Prometheus đang chạy.
- **Lab có quyền:** triển khai một Prometheus global để scrape hai leaf test, với metric/recording rules nhỏ và không ảnh hưởng production.

Không bật TSDB admin API hoặc xóa/mount dữ liệu production chỉ để làm lab. Không mở /federate public và không chạy selector bao phủ hàng triệu raw series trên source production.

### 12.2. Topology giả định

~~~text
Applications:
  checkout-vn-a: targets do Leaf A scrape
  checkout-vn-b: targets do Leaf B scrape

Leaf A:
  URL: http://leaf-a:9090
  local raw scrape: 15s
  recording rules: every 30s
  source_cluster at global: vn-a

Leaf B:
  URL: http://leaf-b:9090
  local raw scrape: 15s
  recording rules: every 30s
  source_cluster at global: vn-b

Global:
  URL: http://global:9090
  /federate leaf scrape: every 60s
  selected names:
    service:http_requests:rate5m
    service:http_requests_5xx:rate5m
~~~

Nếu không có đúng DNS/ports ở lab, thay theo môi trường được phép và ghi lại actual configuration. Đây là dữ liệu mô phỏng, không phải topology có thật.

### 12.3. Bài A — tính numerator và denominator

Giả sử sau mỗi leaf recording evaluation:

| Cluster | Total requests/s | 5xx requests/s | Ratio |
|---|---:|---:|---:|
| VN-A | 100 | 1 | 1% |
| VN-B | 10 | 1 | 10% |

Global error ratio đúng:

~~~text
All errors/s = 1+1 = 2
All requests/s = 100+10 = 110
Error ratio = 2/110 = 0.0181818... = 1.82%
~~~

**Đáp án:** không chọn **5,5%** là trung bình đơn giản hai ratios vì traffic không đều. Khi thiếu một cluster, ratio có thể vẫn được tính nhưng **population đã thiếu**; phải alert missing source thay vì gọi ratio đó là toàn region.

### 12.4. Bài B — source /federate trả gì?

Gọi đúng source được phép:

~~~bash
curl -fsS -G 'http://leaf-a:9090/federate' \
  --data-urlencode 'match[]={__name__="service:http_requests:rate5m"}' \
  --data-urlencode 'match[]={__name__="service:http_requests_5xx:rate5m"}'
~~~

Cần kiểm tra metric names, sample values, timestamps và labels. Nếu match sai recording metric name, response có thể hợp lệ nhưng không có series. Đây không phải TSDB data corruption.

### 12.5. Bài C — xác minh labels

Sau khi global scrape, so labelsets:

~~~text
Source leaf sample:
  service="checkout", environment="production"

Global expected:
  service="checkout", environment="production",
  source_cluster="vn-a"
~~~

Nếu global có **job="federation-aggregates"** trong khi source metric là **job="checkout"**, hãy xem honor_labels và nguồn thực đã có job label hay chưa. Không tự thêm job vào recorded metric đã được sum by(service) nếu source chưa có nhãn đó.

### 12.6. Bài D — tính mật độ mẫu

Giả sử:

~~~text
Leaf rule every 30s: 2 points/minute/series
Global scrape every 60s: 1 selected point/minute/series
~~~

Một global series không mặc nhiên chứa đủ cả hai points leaf mỗi phút. Nếu một peak kéo dài 20s chỉ xuất hiện trong một leaf rule evaluation rồi mất, global có thể bỏ lỡ nếu thời gian scrape không trùng. **Kết quả:** không dùng global 60s metric như nguồn phát hiện mọi spike 20s.

### 12.7. Bài E — đối chiếu local và global tại T

Query source:

~~~promql
service:http_requests:rate5m{service="checkout"}
~~~

Query global:

~~~promql
service:http_requests:rate5m{
  service="checkout",source_cluster="vn-a"
}
~~~

Xem **timestamp()** để biết source/global đang so cùng sample hay hai samples gần nhau. Nếu global honor_timestamps true và source recent sample đã được nhập, timestamps có thể trùng; nếu chưa đến kỳ global scrape, global value có thể cũ hơn.

Đừng so dashboard tại now với source tại 5 phút trước rồi kết luận federation trả sai.

### 12.8. Bài F — cố tình tắt honor_labels trong bản sao lab

Thử (chỉ ở lab) đặt:

~~~yaml
honor_labels: false
~~~

và chọn metric source có job/instance. Quan sát xung đột khiến nhãn source đổi sang exported_job/exported_instance, trong khi nhãn job/instance của federation target được áp.

Khôi phục **honor_labels: true** và giải thích ảnh hưởng tới PromQL grouping. Nếu recorded metric không có job/instance vì sum by(service), hãy kiểm tra một metric source khác **có nhãn xung đột thực** thay vì kết luận tính năng không hoạt động.

### 12.9. Bài G — hai replicas cùng workload

Giả sử cả Leaf A và một Leaf A2 HA cùng scrape VN-A, gửi cùng recorded throughput:

~~~text
A  => source_cluster="vn-a", replica="a" -> 100 req/s
A2 => source_cluster="vn-a", replica="b" -> 100 req/s
~~~

Nếu global sum hai raw streams chưa dedup, kết quả VN-A là 200 req/s thay vì 100. **Bài yêu cầu:** chỉ ra rằng bỏ replica bằng sum without(replica) vẫn cộng 100+100, và đề xuất dedup/failover đúng ở backend hoặc nguồn federation.

### 12.10. Bài H — phân biệt ba nguồn lịch sử

Giả sử:

~~~text
Leaf local retention:     30 ngày
Global federation bật:    hôm nay
Global retention:         7 ngày
Remote backend retention: 365 ngày
~~~

**Đáp án:** global không tự có 30 ngày trước hôm nay, dù leaf có raw TSDB; remote backend chỉ có lịch sử đã ingest (nếu remote_write được bật và gửi thành công từ trước). Muốn restore local TSDB còn cần snapshot/backup riêng.

### 12.11. Bài I — chọn snapshot khi mất disk

Nếu Leaf A mất volume và global vẫn có 7 ngày aggregate samples:

- Có thể query aggregate lịch sử đã được global ingest.
- Không phục hồi từ global được raw pod/instance samples đã bị bỏ.
- Không restore được prometheus.yml/rules/Alertmanager từ federation.
- Cần backup snapshot offsite và config/rules để khôi phục A.
- B HA scraper, nếu có, có thể tiếp tục thu thập trong thời gian A khôi phục.

**Không gọi global là bản sao standby đầy đủ của Leaf A.**

### 12.12. Bài J — chọn remote_read đúng yêu cầu

Nếu Prometheus analytics cần raw samples từ remote backend trong 90 ngày, **remote_read** có thể phù hợp khi endpoint/version hỗ trợ; cần xác minh labels, memory/network và query timeouts. Nếu Grafana có datasource tới backend query API, query trực tiếp cũng là một phương án khác.

Federation selected samples không phải backfill 90 ngày, nên không thay remote_read/long-term query path trong tình huống này.

### 12.13. Bài K — native histogram

Nếu leaf chứa native histograms và global không có native sample trong federation response, kiểm tra:

- Phiên bản Prometheus hai phía.
- scrape_native_histograms: true ở global federation scrape.
- Protobuf scrape/exposition compatibility.
- Sample type/mixed families và số liệu raw source.
- Query functions/histogram aggregation đúng semantics.

Không tự convert một histogram thành mean/p95 số thực rồi coi như đã giữ nguyên phân phối.

### 12.14. Bài L — phát hiện source KPI biến mất

Global:

~~~promql
up{job="federation-aggregates"}
~~~

có thể vẫn bằng 1 vì HTTP scrape leaf thành công, nhưng recorded metric checkout đã vắng do leaf rule fail. Dùng absence check cho expected service và đối chiếu rule evaluation failures ở leaf. **Healthy HTTP không đồng nghĩa metric được chọn tồn tại.**

### 12.15. Mẫu báo cáo lab

~~~text
LAB / INCIDENT:
  Source Prometheus / Global Prometheus:
  Exact match[] selectors:
  Leaf rule interval / Global scrape interval:
  Source metric / labels / sample timestamp:
  Global metric / labels / sample timestamp:
  Source and global scrape health:
  Expected numerator/denominator:
  Aggregated output:
  Data gap / HA duplicate check:
  Remote archive requirement:
  TSDB restore requirement:
  Conclusion:
~~~

Người học hoàn thành khi phân biệt được **selected current data** với **raw historical samples**, và chứng minh khi nào cần federation, remote_write, remote_read hoặc snapshot mà không đánh đồng chúng.

## 13. Bài tập kiểm tra kiến thức có đáp án

### 13.1. Bài 1 — định nghĩa federation

**Đề:** Global Prometheus scrape /federate của Leaf A. Nó đang thực hiện remote_write hay remote_read?

**Đáp án:** **Không phải cả hai.** Đây là một scrape pull qua /federate, lấy selected instant series và lưu lại tại local TSDB của global. Remote_write push theo WAL/queue, remote_read fetch raw samples theo query.

### 13.2. Bài 2 — bắt buộc có match[]?

**Đề:** Gọi /federate mà không có match[] để xuất “mọi metrics” có đúng không?

**Đáp án:** Không. Tài liệu yêu cầu ít nhất một **match[]** là instant-vector selector. Không dùng một endpoint không có selector rồi mặc định server trả hết dữ liệu.

### 13.3. Bài 3 — nhiều selectors là AND hay OR?

**Đề:** /federate có match[]=up{job="checkout"} và match[]={__name__="service:http_requests:rate5m"}. Có phải chỉ lấy series khớp cả hai?

**Đáp án:** Không. Nhiều **match[]** tạo **hợp (union)** các selected series, không phải giao.

### 13.4. Bài 4 — PromQL expression trong match[]

**Đề:** Có thể dùng sum(rate(http_requests_total[5m])) trực tiếp làm match[]?

**Đáp án:** Không, vì match[] yêu cầu **instant-vector selector**, không phải biểu thức tính toán. Tạo một recording rule ở leaf, sau đó chọn metric name của rule.

### 13.5. Bài 5 — 30 ngày local history

**Đề:** Leaf có 30 ngày TSDB, global vừa bắt đầu federation. Global có 30 ngày history ngay không?

**Đáp án:** Không. Global chỉ có samples nó bắt đầu scrape và lưu sau khi job hoạt động. /federate không phát lại toàn bộ raw historical samples.

### 13.6. Bài 6 — honor_labels=false

**Đề:** Metric source có job="checkout", instance="api-a:9100". Global scrape target leaf với job="federation", instance="leaf-a:9090", honor_labels false. Điều gì có thể xảy ra?

**Đáp án:** Source labels xung đột đổi sang **exported_job/exported_instance**, còn labels của scrape target global gắn vào job/instance. Bật honor_labels true nếu cần giữ danh tính source trong federation.

### 13.7. Bài 7 — honor_timestamps

**Đề:** Leaf sample tại 12:00:00, global scrape lúc 12:00:40. Với honor_timestamps true và source expose timestamp, global dùng timestamp nào?

**Đáp án:** Có thể giữ **12:00:00** từ source. Với false nó có thể dùng scrape timestamp của global. Muốn kết luận thực tế phải xem sample timestamps và scrape config.

### 13.8. Bài 8 — federation scrape thưa

**Đề:** Leaf scrape application mỗi 15s, global scrape /federate mỗi 60s. Global chắc nhận bốn raw samples/phút/series không?

**Đáp án:** Không. Mỗi lần /federate thường chọn sample hiện tại theo instant-vector semantics, không truyền tất cả điểm 15s giữa hai lần global scrape.

### 13.9. Bài 9 — weighted error ratio

**Đề:** VN-A 100 req/s và 1 error/s; VN-B 10 req/s và 1 error/s. Tỷ lệ lỗi toàn hai cụm?

**Đáp án:** **2/110≈1,82%**, không phải avg(1%,10%)=5,5%. Federate numerator và denominator để global tính weighted ratio.

### 13.10. Bài 10 — metric đã bỏ nhãn instance

**Đề:** Leaf recording rule sum by(service) bỏ instance, sau đó global muốn drill down tới instance qua metric federated. Có được không?

**Đáp án:** Không. Nhãn instance đã bị loại không tự được khôi phục. Query raw data tại leaf hoặc backend lưu raw metrics.

### 13.11. Bài 11 — p95 toàn hai leaf

**Đề:** Leaf A p95=0,2s, Leaf B p95=1s. p95 toàn region chắc là 0,6s?

**Đáp án:** Không. Quantile của hỗn hợp phân phối không bằng mean quantiles. Cần hợp nhất bucket rates/histogram samples theo cách phù hợp rồi tính histogram_quantile.

### 13.12. Bài 12 — global thiếu histogram native

**Đề:** Source có native histogram nhưng global /federate không thấy. Kiểm tra gì?

**Đáp án:** Phiên bản hai phía, **scrape_native_histograms: true** ở global federation job, protobuf scraping và response sample types. Không giả định mọi client ngoài Prometheus xử lý mixed families đúng.

### 13.13. Bài 13 — remote_write khác federation

**Đề:** Ai khởi tạo truyền: global scrape leaf hay leaf đẩy tới receiver?

**Đáp án:** Federation do **global pull** qua /federate. Remote_write do **sender push** theo WAL/queue. Hai đường có chính sách lọc và độ phủ thời gian khác.

### 13.14. Bài 14 — remote_read có lưu local TSDB không?

**Đề:** Querying Prometheus dùng remote_read tới backend R. Có tự có một bản TSDB files ở local để restore khi ổ đĩa hỏng không?

**Đáp án:** Không. Remote_read fetch raw samples/chunks cho query execution, không phải backup/materialization tự động.

### 13.15. Bài 15 — remote query API khác remote_read

**Đề:** Grafana gửi query_range thẳng tới API Prometheus-compatible của backend R. Có phải remote_read protocol?

**Đáp án:** Không. Grafana gọi **query API** của backend, còn remote_read protocol là Prometheus query engine lấy raw samples qua /api/v1/read.

### 13.16. Bài 16 — remote_write lịch sử trước lúc bật

**Đề:** Hôm nay mới bật remote_write; local leaf có 30 ngày compacted blocks. Receiver tự có 30 ngày quá khứ?

**Đáp án:** Không. Remote write không tự re-export toàn bộ compacted blocks trước khi cấu hình. Backfill/import cần quy trình riêng nếu backend hỗ trợ.

### 13.17. Bài 17 — WAL horizon và backup

**Đề:** Remote receiver ngừng 6 giờ, leaf local retention 15 ngày. Có chắc WAL remote_write gửi bù cả sáu giờ khi endpoint hồi phục không?

**Đáp án:** Không. Tài liệu remote-write tuning nêu rủi ro mất samples chưa gửi sau outage vượt khoảng hai giờ. Local retention dài không biến WAL thành queue vô hạn; phải phát hiện data gap.

### 13.18. Bài 18 — snapshot trên cùng disk

**Đề:** A gọi snapshot API thành công, artifact còn trong chính volume A, volume mất hoàn toàn. Có backup an toàn chưa?

**Đáp án:** Chưa. Cần copy offsite, integrity, retention và restore drill ở failure domain khác. Federation global không thay thế bước này.

### 13.19. Bài 19 — skip_head

**Đề:** Snapshot dùng skip_head=true. Có thể thiếu samples mới nhất không?

**Đáp án:** Có. Dữ liệu trong head chưa compact có thể bị bỏ. Phải kiểm tra điểm thời gian cuối cùng sau restore và so với RPO.

### 13.20. Bài 20 — HA double-count

**Đề:** Hai HA Prometheus A/B cùng scrape 100 req/s. Global federate cả hai rồi sum rate. Có thể thấy số bao nhiêu?

**Đáp án:** Gần **200 req/s** nếu cả hai streams được ingest và chưa dedup. sum without(replica) vẫn cộng cả hai; cần HA dedup hoặc nguồn chọn lọc đúng.

### 13.21. Bài 21 — alert dedup

**Đề:** Alertmanager chỉ gửi một notification từ hai HA Prometheus. Global metrics có được dedup chắc chắn?

**Đáp án:** Không. Alertmanager dedup theo alert labels khác hoàn toàn với dedup metric samples ở query/backend.

### 13.22. Bài 22 — nhãn bị xung đột

**Đề:** Global static target đặt source_cluster=vn-a nhưng source metric mang source_cluster=unknown. honor_labels=true. Giá trị nào có thể giữ?

**Đáp án:** **unknown** từ source metric có thể được ưu tiên khi trùng nhãn. Cần thống nhất label contract và kiểm chứng source exposition/global labels.

### 13.23. Bài 23 — cost của selected metrics

**Đề:** 10 leaf, 200 recorded series/leaf, global scrape 60s. Số samples/ngày xấp xỉ?

**Đáp án:** 10×200×(86.400/60)=**2.880.000 samples/ngày** nếu không có gaps/trùng labelsets. Đây không phải bytes disk.

### 13.24. Bài 24 — cost của raw metrics

**Đề:** 10 leaf, 50.000 raw series/leaf, global scrape mỗi phút. Số samples/ngày?

**Đáp án:** 10×50.000×1.440=**720.000.000 samples/ngày** trong mô hình lý tưởng. Cần giảm match[] nếu chỉ muốn KPI; kiểm tra cardinality/source load.

### 13.25. Bài 25 — up có hai nghĩa

**Đề:** Global up của federation target=1, nhưng raw up của checkout=0. Có mâu thuẫn không?

**Đáp án:** Không. Global vẫn có thể scrape Prometheus leaf, trong khi leaf không scrape được exporter checkout. Hai metric up kiểm tra hai đoạn đường khác nhau.

### 13.26. Bài 26 — freshness query rỗng

**Đề:** time()-timestamp(service_metric) trả rỗng; có thể nói age=0 giây và healthy không?

**Đáp án:** Không. Series có thể stale/absent. Kiểm tra source scrape/rule, expected inventory và dùng absent() cho các series bắt buộc.

### 13.27. Bài 27 — vòng federation

**Đề:** A federate mọi metric của B, B federate mọi metric của A. Rủi ro?

**Đáp án:** Vòng dữ liệu, nhãn biến thể, duplicated ingestion và cardinality/CPU tăng. Dùng cây/DAG một chiều và whitelist metrics.

### 13.28. Bài 28 — chọn giải pháp

**Đề:** cần global dashboard 100 KPIs, long-term raw archive 365 ngày và khả năng khôi phục TSDB local A. Chỉ federation đủ chưa?

**Đáp án:** Không. Có thể kết hợp **federation selected KPIs**, **remote_write tới backend durable có 365d retention**, và **TSDB snapshots/backup offsite + configs/rules + restore drills**. HA scrapers và query failover phải được thiết kế riêng nếu có mục tiêu availability.

### 13.29. Tiêu chí đạt

Người học đạt yêu cầu khi trả lời được:

- Federation là pull selected current series, không sao chép raw history.
- Remote_write là push samples, remote_read là fetch raw query data, snapshot là restore artifact.
- match[] là selectors hợp nhau, không phải PromQL expression.
- honor_labels/timestamps có thể đổi labels/timing trong global.
- HA metrics và alerts cần dedup theo các tầng khác nhau.
- Weighted SLO ratio, histogram p95 và Counter reset không được tối ưu sai.
- RPO/RTO, retention và sample freshness phải kiểm chứng riêng.

## 14. Checklist nghiệm thu và nguồn tham khảo

### 14.1. Chọn đúng cơ chế

- [ ] Đã định nghĩa rõ business question: selected KPIs, raw long-term history, query historical backend hay restore local TSDB?
- [ ] Đã phân biệt federation **pull**, remote_write **push**, remote_read **query-time raw fetch**, snapshot **backup artifact**?
- [ ] Đã hiểu federation không tự backfill lịch sử trước khi scrape?
- [ ] Không gọi remote_write là full TSDB backup hoặc remote_read là local TSDB replication?
- [ ] Nếu có yêu cầu HA scrape/alert, đã thiết kế independent replicas, Alertmanager và query failover riêng?
- [ ] Nếu có RPO/RTO, đã chỉ rõ loại dữ liệu và chức năng phải phục hồi?

### 14.2. Kiểm tra source /federate và scrape job

- [ ] Các source Prometheus có endpoint /federate truy cập được qua kênh được phép?
- [ ] match[] luôn có ít nhất một selector hợp lệ?
- [ ] Mọi selector đều là instant-vector selector, không là phép tính PromQL?
- [ ] Nhiều match[] được hiểu là **union** của selected series?
- [ ] Không dùng regex rộng làm lộ dữ liệu hoặc tạo payload/CPU quá lớn?
- [ ] Recording rules tại leaf có tên metric và nhãn đúng?
- [ ] Global đã đặt metrics_path /federate, honor_labels: true khi cần giữ labels nguồn?
- [ ] Đã xác minh honor_timestamps và sample timestamps thực?
- [ ] Có kiểm tra native histogram/protobuf compatibility trước khi federate native samples?
- [ ] Scrape interval, timeout, body_size_limit và sample_limit phù hợp actual workload?
- [ ] Source HTTP auth/TLS và network isolation không cho truy cập metrics trái phép?
- [ ] Có phân biệt global scrape target up với raw up của targets tại leaf?

### 14.3. Kiểm tra labels, recording rules và correctness

- [ ] Cluster/source_cluster, tenant/environment/service có hợp đồng rõ?
- [ ] honor_labels không vô tình che conflict với nhãn từ source?
- [ ] Không bị đổi job/instance thành exported_job/exported_instance ngoài chủ ý?
- [ ] Leaf recording rules đã rate Counter **trước sum**, đúng reset handling?
- [ ] Không dùng rate lần nữa trên recorded rate Gauge?
- [ ] Nếu tính SLO global, đã federate numerator và denominator thay vì average ratios?
- [ ] Nếu tính quantile toàn vùng, đã giữ histogram distribution/bucket le đúng cách?
- [ ] Đã xác định chính xác các dimensions bị bỏ sau aggregation?
- [ ] Có nhìn thấy data gaps và missing services qua expected inventory/absence checks?
- [ ] Đã so source/global labels, timestamps, sample values và units tại mốc tương đương?
- [ ] Không có vòng federation A→B→A khiến data quay về nguồn?

### 14.4. HA và nguy cơ double-count

- [ ] Đã phân biệt hai clusters khác nhau với hai HA replicas scrape cùng targets?
- [ ] Khi federate hai HA replicas, có thiết kế dedup/failover đúng và kiểm thử?
- [ ] Không dùng sum without(replica) như một phép HA dedup?
- [ ] Không drop replica label mù quáng khiến duplicate/out-of-order ingestion?
- [ ] Có kiểm tra metrics dedup tại query/backend tách biệt với alert dedup ở Alertmanager?
- [ ] Khi Leaf A chết, Leaf B vẫn scrape/query/alert trên dữ liệu độc lập?
- [ ] Global/Grafana vẫn query được qua nguồn failover nếu bắt buộc?
- [ ] Có giám sát federation source chết ngay cả khi metric series trở thành stale?

### 14.5. History, durability và DR

- [ ] Đã ghi retention leaf, global, remote backend và backup repository riêng?
- [ ] Không suy dữ liệu historical leaf đã được copy chỉ vì global query có một KPI?
- [ ] Đã có backup/snapshot đúng cơ chế khi cần restore local TSDB?
- [ ] Snapshot đã copy offsite và integrity check, không chỉ nằm trên cùng volume?
- [ ] Đã hiểu ảnh hưởng của skip_head đến data coverage?
- [ ] prometheus.yml, rule files, discovery, secrets, Alertmanager/Grafana configurations được bảo vệ riêng?
- [ ] Có restore drill trên data directory sạch và số đo RPO/RTO thực?
- [ ] Nếu cần long-term raw history, remote_write/backend đã được kiểm thử receiver throughput, lag, retention và loss scenarios?
- [ ] Nếu dùng remote_read, đã xác minh remote labels và query memory/network/timeouts?
- [ ] Không lấy RPO backup bằng độ trễ sample federation hoặc remote write hiện tại?

### 14.6. Checklist vận hành định kỳ

- [ ] Source rule evaluations không bị missed hoặc failed?
- [ ] Global scrape success/latency và sample count được giám sát?
- [ ] Global TSDB active series, disk and resource growth trong ngân sách?
- [ ] Có cảnh báo khi selected KPI biến mất dù federation target vẫn up?
- [ ] Có phiên bản hóa cấu hình global match[] và leaf recording rules?
- [ ] Khi thêm cluster, nhãn source_cluster/replica đúng và không trộn tenant?
- [ ] Có regression test về weighted error ratios và p95 distributions?
- [ ] Có thử incident/failover trong môi trường được phê duyệt?
- [ ] Có tài liệu rollback và người sở hữu từng endpoint, rules, data store?
- [ ] Không thay đổi production config chỉ để thử lab khi chưa có quyền?

### 14.7. Bảng chọn nhanh

| Mục tiêu | Công cụ/cấu trúc phù hợp | Điều không được hứa |
|---|---|---|
| Dashboard vài KPIs toàn region | Hierarchical federation các recording rules | Có mọi raw history |
| Service cần cluster resource metrics | Cross-service federation với selectors scoped | Có mọi metric cluster |
| Lưu nhiều raw samples nhiều tháng | remote_write + backend durable | Không mất một sample trong mọi outage |
| Query raw history ở remote từ local Prometheus | remote_read nếu backend hỗ trợ | Tạo local backup files |
| Grafana query remote backend trực tiếp | Prometheus-compatible query API | Đây là remote_read protocol |
| Restore local TSDB khi mất disk | Snapshot + offsite backup + restore drill | Snapshot tự chứa config/rules |
| Giữ alerts khi một leaf hỏng | HA scrape/rule evaluators + Alertmanager | Federation tự là HA |
| Tránh nhân đôi các replicas | HA dedup/failover có kiểm chứng | sum without(replica) là dedup |
| SLO error ratio toàn region | Federate tổng error/total rates, rồi chia | Mean of ratios đúng |
| Latency p95 toàn region | Merge histogram distributions trước quantile | Average p95 từng leaf đúng |
| Truy vấn mọi raw pod metrics ad hoc | Query leaf hoặc long-term backend phù hợp | Federation few KPI đủ |
| Mất remote receiver kéo dài | Gap monitoring và backfill procedure nếu hỗ trợ | WAL retry vô hạn |

### 14.8. Mẫu báo cáo thiết kế và nghiệm thu

~~~text
Module: OBSERVABILITY_METRICS_PROMETHEUS
Architecture:
  Leaf instances / failure domains:
  Global Prometheus:
  Remote backend (nếu có):
  Backup repository (nếu có):
  Alertmanager / Grafana query routes:

Business semantics:
  KPIs và units:
  Raw source metrics:
  Leaf recording rules:
  Required dimensions:
  Expected clusters/tenants:

Federation:
  Source /federate URLs:
  match[] selectors:
  honor_labels / honor_timestamps:
  Global scrape interval / timeout / limits:
  Expected series and sample cadence:
  HA replica dedup policy:

Other data paths:
  remote_write receivers / retention / lag:
  remote_read backend and matchers:
  TSDB snapshots / RPO / RTO:
  Config/rules backup:

Verification:
  Source and global labels/values/timestamps:
  Missing metrics and gaps:
  Double count checks:
  Histogram/weighted ratio checks:
  Target up and scrape-duration:
  Restore drill, if required:
  Rollback and reviewers:
~~~

Không đánh dấu kiến trúc **PASS** nếu thiếu bằng chứng ở một mục bắt buộc; có thể ghi **NOT VERIFIED** hoặc **CONDITIONAL** với điều kiện cần hoàn thành.

### 14.9. Tài liệu Prometheus chính thức

1. [Prometheus — Federation](https://prometheus.io/docs/prometheus/latest/federation/): hierarchical/cross-service federation, match[], honor_labels và native histograms.
2. [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): scrape_configs, honor_labels, honor_timestamps, metrics_path, params, remote_write và remote_read.
3. [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): head/WAL/blocks, snapshots, retention và các giao thức remote.
4. [Prometheus — Remote Read API](https://prometheus.io/docs/prometheus/latest/querying/remote_read_api/): raw sample/chunk retrieval, external_labels và trạng thái API chưa stable.
5. [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): WAL reader, shards, retry/backpressure và rủi ro mất samples sau outage dài.
6. [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): instant/range queries, TSDB snapshot admin endpoint và các query/status APIs.
7. [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): định nghĩa recording rules và group evaluation.
8. [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): selectors, lookback, timestamps, staleness.
9. [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): sum, on/ignoring và vector matching.
10. [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): rate, increase, timestamp, histogram_quantile và Counter semantics.
11. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): rule evaluation và alert behavior.
12. [Prometheus — Alertmanager High Availability](https://prometheus.io/docs/alerting/latest/high_availability/): HA notification/dedup, khác metrics dedup.
13. [Prometheus — Native histograms specification](https://prometheus.io/docs/specs/native_histograms/): histogram sample model và tương thích.
14. [Prometheus — Remote Write 1.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec/): hướng gửi samples và giao thức.
15. [Prometheus — Remote Write 2.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/): format mới, metadata/histograms và interoperability.
16. [Prometheus — Agent Mode](https://prometheus.io/docs/prometheus/latest/prometheus_agent/): scrape + remote_write mà không có full local query/rule features.
17. [Prometheus — Federation and monitoring design overview](https://prometheus.io/docs/introduction/overview/): mô hình scrape/TSDB/rules độc lập của server.
18. [Prometheus — Prometheus command-line flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): flags như admin API và remote write receiver.

### 14.10. Tài liệu Grafana liên quan

19. [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/): query PromQL qua datasource và cách phân biệt nguồn local/remote.
20. [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): Range/Instant/Both, query inspector và macro.
21. [Grafana — Panel inspect view](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/): kiểm tra actual query, data frames và timestamps.

**Lưu ý phiên bản:** Federation trong Prometheus mới hỗ trợ native histograms với điều kiện scrape config/protobuf phù hợp; mixed sample types có thể gây khó khăn cho clients khác. Remote Read API chưa được coi là stable, Remote Write 2.0 có trạng thái/khả năng phụ thuộc phiên bản và receiver. Trước khi triển khai, đối chiếu tài liệu và hành vi **đúng phiên bản source, global và backend**.

**Kết luận:** **Federation** là cơ chế **Prometheus pull selected current series từ Prometheus khác qua /federate**, thường dùng cho hierarchical/cross-service aggregate views. **remote_write** đẩy dòng samples tới backend, **remote_read** lấy raw samples để query khi cần, còn **snapshot/backup TSDB** tạo một điểm dữ liệu có thể phục hồi theo quy trình. Không cơ chế nào trong ba đường dữ liệu đầu tự sao chép byte-for-byte local TSDB hoặc tự tạo HA scrape/alert. Thiết kế tốt phải chứng minh **đúng nhãn, đúng dữ liệu, đúng timestamps, không double-count**, đồng thời có **retention, backup và failover độc lập** đáp ứng nhu cầu vận hành.
