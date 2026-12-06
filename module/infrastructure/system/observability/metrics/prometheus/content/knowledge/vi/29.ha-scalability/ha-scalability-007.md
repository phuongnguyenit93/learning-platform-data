# Chia đích theo job, vùng hoặc hashmod và hệ quả đối với truy vấn

Giả sử một hệ thống có **12.000 targets** chạy ở ba vùng. Một Prometheus duy nhất trước đây đủ CPU, RAM và disk, nhưng hiện phải scrape hàng triệu series mỗi 15 giây; query dashboard toàn cục bắt đầu chậm, WAL và TSDB head tăng, exporter timeout thường xuyên. Nhóm vận hành quyết định chia targets cho nhiều Prometheus. Sau khi triển khai, CPU trên mỗi instance giảm thật, nhưng dashboard <code>sum(rate(http_requests_total[5m]))</code> ở một instance chỉ hiện **một phần traffic**, và cảnh báo error ratio theo toàn hệ thống sai. Một replica vừa bị restart làm dữ liệu từ một shard biến mất khỏi nguồn query.

Đây là hệ quả thường gặp khi nhầm **sharding** (chia tải dữ liệu), **replication/HA** (dự phòng thu thập) và **global querying** (tập hợp dữ liệu từ nhiều nơi). Chia target đúng không tự tạo một tập PromQL toàn cục; phải thiết kế song song đường ingest, nhãn, query layer, recording/alerting rules và vòng đời lưu trữ.

Bài thuộc chương **HA và mở rộng** của module **OBSERVABILITY_METRICS_PROMETHEUS**, nối các kiến thức scrape/discovery/relabeling, PromQL, metric design, TSDB, Grafana, recording/alerting rules và cardinality. Trọng tâm là **ba cách chia đích theo job, vùng hoặc <code>hashmod</code>** cùng những hệ quả có thể kiểm chứng đối với dữ liệu, truy vấn và độ tin cậy.

> **Phạm vi:** địa chỉ, số series và tên dịch vụ trong ví dụ chỉ là dữ liệu minh họa. Cấu hình thay đổi scrape targets cần thử trên sandbox hoặc triển khai qua GitOps có phê duyệt. Không được dùng lệnh xóa TSDB hoặc thay đổi Prometheus production chỉ để kiểm chứng lý thuyết.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **scale up**, **sharding targets**, **HA replicas**, **federation** và **query federation/global query layer**.
2. Giải thích vì sao cách chia theo job, vùng, hash khác nhau về cân bằng tải, ownership và failure domain.
3. Dùng target relabeling <code>hashmod</code> kết hợp <code>keep</code>, hiểu <code>modulus</code>, <code>source_labels</code> và nhãn tạm <code>__tmp_...</code>.
4. Cấu hình hai shards phân vùng **không chồng lấp** và xác nhận một target thuộc đúng một shard khi không áp dụng HA replicas.
5. Hiểu khi nào hash theo <code>__address__</code>, service identity hay namespace/pod ổn định, và vì sao thay modulus gây **reshuffling**.
6. Đọc mô hình Prometheus Operator <code>shards × replicas</code> và phân biệt <code>__tmp_hash</code> với <code>__tmp_disable_sharding</code>.
7. Tính chi phí theo target count, sample ingestion, histogram payload, TSDB head series và tải scrape thực.
8. Phân tích hệ quả truy vấn tại một shard: <code>sum</code>, <code>avg</code>, <code>count</code>, <code>rate</code>, error ratio và p95 khi thiếu nguồn.
9. Chọn giữa PromQL global query qua Thanos Querier/compatible query layer, Remote Write vào backend tập trung và hierarchical federation.
10. Thiết kế recording/alerting rules theo phạm vi local/global; không tính rate trên tổng Counter hay trung bình p95 của shards.
11. Quản lý external labels gồm <code>cluster</code>, <code>region</code>, <code>shard</code>, <code>replica</code> để ngăn dữ liệu trùng hoặc xung đột.
12. Hiểu ảnh hưởng khi scale từ N lên N+1 shards: không tự di chuyển lịch sử TSDB, data gap nếu query path không bao phủ old shard.
13. Giám sát số targets, scrape failures, samples/s, head series, rule/query latency và tỷ lệ thiếu dữ liệu theo shard.
14. Triển khai canary, fault tests và rollback mà không âm thầm mất metrics cho SLO.

## 2. Một sơ đồ, ba khái niệm khác nhau

~~~mermaid
flowchart TB
    subgraph Sources["Các targets nguồn"]
        T1["Targets job API, vùng VN"]
        T2["Targets job API, vùng SG"]
        T3["Targets batch / node"]
    end
    subgraph Partition["Sharding: phân chia trách nhiệm"]
        S0["Shard 0<br/>một phần targets"]
        S1["Shard 1<br/>phần targets còn lại"]
    end
    T1 --> S0
    T2 --> S1
    T3 --> S1
    subgraph HA["HA: dự phòng mỗi shard"]
        R0["Shard 0 / replica A"]
        R0B["Shard 0 / replica B"]
        R1["Shard 1 / replica A"]
        R1B["Shard 1 / replica B"]
    end
    S0 -. "cùng target set" .-> R0
    S0 -. "cùng target set" .-> R0B
    S1 -. "cùng target set" .-> R1
    S1 -. "cùng target set" .-> R1B
    R0 --> Q["Global query / remote backend"]
    R0B --> Q
    R1 --> Q
    R1B --> Q
    Q --> G["Grafana / SLO / global alerting"]
~~~

Sơ đồ minh họa khái niệm; trên một cluster được quản lý, mỗi replica của shard là **tiến trình Prometheus độc lập** với WAL/TSDB riêng. Đường query chỉ hợp lệ nếu query layer đã biết cách truy vấn **toàn bộ shards** và xử lý **HA duplicate** đúng.

| Khái niệm | Điều thay đổi | Điều không tự có |
|---|---|---|
| **Vertical scaling** | Nâng CPU/RAM/disk một Prometheus | Không tạo dự phòng khi instance đó lỗi |
| **Target sharding** | Mỗi Prometheus scrape một **tập con** targets | Không có bản sao dữ liệu của shard khác |
| **HA replication** | Hai hay nhiều replicas scrape **cùng targets** | Không chia tải scrape; tổng chi phí ingest có thể tăng |
| **Query federation** | Một endpoint query nhiều Prometheus/backend | Không tự sửa duplicate labels hay lịch sử đã mất |
| **Remote Write** | Gửi samples từ nhiều Prometheus đến backend nhận | Không tự bảo đảm backend dedup/HA/retention nếu chưa cấu hình |
| **Scrape federation <code>/federate</code>** | Prometheus cấp trên pull selected current series | Không di chuyển đủ lịch sử raw samples |

Với **hai shards, hai replicas mỗi shard** sẽ có bốn Prometheus processes. Nếu mỗi shard nắm một nửa targets và có hai HA replicas, mỗi target thông thường được scrape **hai lần** (một lần bởi mỗi replica của shard mình), không phải một lần và cũng không phải bốn lần.

## 3. Bài toán sizing trước khi quyết định sharding

Cho toàn bộ targets:

~~~text
N    = số targets
S_i  = số series/target i (trung bình tại một scrape)
I_i  = scrape interval của target i (giây)
R    = số HA replicas trên mỗi shard
K    = số shards

Samples/s trên một replica không shard:
  ~= Σ_i(S_i / I_i)

Nếu chia đều K shards, mỗi replica:
  ~= tổng toàn hệ thống / K

Tổng samples/s của toàn HA fleet:
  ~= R × tổng toàn hệ thống
~~~

Ví dụ **12.000 targets × 1.000 series**, scrape mỗi 30s:

~~~text
Tổng active series (không nhân HA): 12.000.000
Samples/s trên một Prometheus:       12e6 / 30 = 400.000
4 shards, không HA:                  ~100.000 samples/s mỗi shard
4 shards × 2 replicas HA:            ~100.000 samples/s mỗi replica
Tổng samples/s cả fleet HA:          ~800.000
~~~

Phép chia đều chỉ là **giả định**. Một vài targets như JMX exporter hoặc classic histograms có thể xuất 20.000 series và scrape mất 8 giây, trong khi targets khác chỉ xuất 50 series/0,1 giây. Chia **số targets đều** không đồng nghĩa CPU, bytes, head series và disk đều.

Trong thực tế đo thêm: <code>scrape_samples_scraped</code>, <code>scrape_duration_seconds</code>, head series, chunks/WAL, disk free, CPU/memory, remote write queue và độ trễ rule evaluation.

## 4. Chia theo job: đơn giản, có ownership rõ

Khi workloads khác bản chất, có thể phân theo <code>job_name</code> hoặc nhóm chức năng:

| Prometheus | Jobs được giao | Đặc tính |
|---|---|---|
| <code>prom-apps</code> | <code>checkout</code>, <code>billing</code>, <code>api</code> | HTTP requests/latency, SLI critical |
| <code>prom-platform</code> | <code>node</code>, <code>kubelet</code>, <code>coredns</code> | Hạ tầng, dashboards cluster |
| <code>prom-batch</code> | <code>batch</code>, <code>jmx</code>, <code>db-exporter</code> | Scrape chậm, collector nặng |

**Ưu điểm:** mỗi nhóm có owner, giới hạn sample_limit/scrape_timeout/retention riêng; ranh giới alerting và blast radius dễ giải thích. Khi <code>db-exporter</code> chậm, Prometheus chuyên batch có thể bị áp lực mà nhóm API vẫn độc lập.

**Nhược điểm:** rất khó cân bằng nếu <code>job="api"</code> chiếm 80% samples toàn hệ thống, hoặc một job có pod cardinality biến động nhanh. Lúc đó cần thêm shards **bên trong job** hoặc chia theo vùng.

### Mẫu cấu hình ý tưởng cho một shard apps

~~~yaml
# prometheus.yml chỉ chứa các jobs được shard apps sở hữu.
global:
  scrape_interval: 30s
  external_labels:
    cluster: prod-vn
    shard: apps
    replica: a

scrape_configs:
  - job_name: checkout
    scrape_interval: 15s
    static_configs:
      - targets: ["checkout-1:8080", "checkout-2:8080"]
  - job_name: billing
    scrape_interval: 15s
    static_configs:
      - targets: ["billing-1:8080", "billing-2:8080"]
~~~

Đây **không phải** một tệp hợp nhất được chạy trên mọi Prometheus. Shard platform và batch có cấu hình riêng, bảo đảm không vô tình cùng scrape các targets này trừ khi đó là HA replicas có chủ đích.

## 5. Hệ quả truy vấn khi chia theo job

Trên <code>prom-apps</code>:

~~~promql
sum(rate(http_requests_total{job="checkout"}[5m]))
~~~

có thể đúng cho checkout nếu job này được thu **đủ và chỉ tại một shard**. Nhưng:

~~~promql
sum(rate(process_cpu_seconds_total[5m]))
~~~

trên riêng <code>prom-apps</code> chỉ phản ánh CPU của apps mà instance đó giữ, **không có CPU từ các shards khác**. Query global cần backend hoặc query layer tập hợp tất cả partitions.

Một dashboard có thể đặt nhiều datasource riêng để drill-down theo job, nhưng **một panel muốn <code>sum by(environment)(...)</code> cho mọi job** không được giải quyết bằng cách query một datasource riêng lẻ. Cần truy vấn hợp nhất với phạm vi được xác nhận.

## 6. Chia theo vùng: hợp với topology và failure domain

Một hệ thống có nhiều AZ, region hoặc datacenter thường có Prometheus **gần nơi target chạy**:

~~~text
Region VN      Prometheus VN      → only VN targets
Region SG      Prometheus SG      → only SG targets
Region EU      Prometheus EU      → only EU targets

                              Global query / remote storage
                                         ↓
                                   SLO multi-region
~~~

**Lợi ích:** giảm cross-region scrape traffic, tránh mất toàn bộ giám sát khi đường liên vùng lỗi, phân tách quota/cost/security, hỗ trợ owner/incident theo vùng.

**Giới hạn:** một region có thể lớn hơn nhiều region khác; nếu mỗi vùng chỉ có một Prometheus, region lớn vẫn quá tải. Có thể chia **nội vùng** bằng hashmod và dùng HA replicas cho mỗi shard.

### Vì sao giữ nhãn <code>region</code>?

~~~promql
# Chỉ có ý nghĩa global nếu query layer thấy đủ các shards/vùng.
sum by (service, region) (
  rate(http_requests_total[5m])
)
~~~

Nhãn <code>region</code> làm rõ provenance. Nếu mọi vùng đều gửi series <code>http_requests_total{service="checkout",instance="api:8080"}</code> mà không phân biệt cluster/region, backend tập trung có nguy cơ **label collision** hoặc lẫn dữ liệu.

Đồng thời, <code>region</code> không tự bảo đảm tính đúng đắn: dữ liệu ở một vùng có thể thiếu khi scrape hoặc query layer mất kết nối. Dashboard global phải có cách thể hiện **partial response** và health của từng nguồn.

## 7. Không dùng địa chỉ mạng như một phép định danh vùng tuyệt đối

Lọc targets theo CIDR/address hoặc region label có thể sai nếu:

- Service discovery trả proxy/load balancer IP khác vùng thực của pod.
- DNS thay đổi, pod IP được cấp lại hoặc NAT khiến address không đại diện workload.
- Kubernetes metadata thiếu <code>topology.kubernetes.io/zone</code> hoặc label cũ được dùng nhầm.
- Cross-zone scrape không mong muốn xảy ra sau khi pod được reschedule.

Nếu cần sharding theo zone, dùng metadata topology **được kiểm chứng** và policies điều phối pods/shards, thay vì một regex IP tự chế. Khi zone quá ít targets nhưng nặng CPU, cần kết hợp phân vùng zone với **bộ lọc hash** bên trong zone.

**Tình huống khó:** một target chuyển zone trong quá trình deploy. Nếu chỉ lọc theo region, trách nhiệm của nó có thể chuyển từ Prometheus A sang B; cả hai cần được giám sát để tránh khoảng trống hoặc trùng scrape trong rollout. Nhãn series <code>region</code> cũng có thể thay đổi làm phát sinh series identity mới.

## 8. <code>hashmod</code> chia targets như thế nào?

<code>hashmod</code> là một **target relabeling action**. Nó:

1. Đọc các giá trị trong <code>source_labels</code> theo thứ tự.
2. Nối các giá trị với <code>separator</code> (mặc định dấu chấm phẩy <code>;</code>).
3. Tính **hash MD5** của chuỗi sau khi nối theo triển khai Prometheus hiện hành.
4. Lấy phần dư của hash cho <code>modulus</code> (số nguyên dương).
5. Ghi kết quả vào <code>target_label</code>, thường là nhãn tạm <code>__tmp_hashmod</code>.
6. Dùng rule <code>keep</code> theo <code>shard ID</code> để chỉ giữ một phần targets.

~~~text
key(target) = concat(source_labels, separator)
bucket(target) = MD5(key) % K
keep target if bucket(target) == shard_id
~~~

Với K=4, các bucket là 0, 1, 2, 3. Quy tắc này **ổn định với cùng input và modulus**, nhưng không bảo đảm bốn bucket có **số series, bytes hay scrape duration bằng nhau**.

## 9. Mẫu hai shards bằng <code>hashmod</code> + <code>keep</code>

Giả sử **hai Prometheus processes độc lập** cùng có cấu hình <code>scrape_configs</code> trỏ tới discovery list, chỉ khác rule keep:

~~~yaml
# Cấu hình cho SHARD 0, dùng trong sandbox.
global:
  scrape_interval: 30s
  external_labels:
    cluster: lab-vn
    shard: "0"
scrape_configs:
  - job_name: api-targets
    static_configs:
      - targets:
          - "api-a:8080"
          - "api-b:8080"
          - "api-c:8080"
          - "api-d:8080"
    relabel_configs:
      - action: hashmod
        source_labels: [job, __address__]
        separator: ";"
        modulus: 2
        target_label: __tmp_shard
      - action: keep
        source_labels: [__tmp_shard]
        regex: "0"
~~~

Trên **SHARD 1**, dùng **cùng tập targets và cùng hash input/modulus**, chỉ đổi:

~~~yaml
global:
  external_labels:
    cluster: lab-vn
    shard: "1"
scrape_configs:
  - job_name: api-targets
    static_configs:
      - targets: ["api-a:8080", "api-b:8080", "api-c:8080", "api-d:8080"]
    relabel_configs:
      - action: hashmod
        source_labels: [job, __address__]
        separator: ";"
        modulus: 2
        target_label: __tmp_shard
      - action: keep
        source_labels: [__tmp_shard]
        regex: "1"
~~~

**Yêu cầu bất biến:** hai shards phải có **cùng danh sách discovery targets và cùng thuật toán key**. Nếu shard 0 dùng <code>[job,__address__]</code> nhưng shard 1 dùng <code>[__address__]</code>, một target có thể xuất hiện trên cả hai hoặc không thuộc shard nào.

<code>__tmp_shard</code> là nhãn tạm chỉ phục vụ relabeling, thường bị xóa khỏi target labels sau giai đoạn này; **nó không phải** nhãn <code>shard</code> tự động xuất hiện trong mọi metric. <code>global.external_labels.shard</code> được thêm vào dữ liệu khi giao tiếp với bên ngoài (remote write/federation/alerts), không mặc nhiên tồn tại trên raw local TSDB series.

## 10. <code>hashmod</code> chia theo target, không chia từng metric

Điều cần nhớ: target relabeling chạy **trước HTTP scrape**. Khi một target vào shard 0, shard 0 scrape **toàn bộ metrics** của endpoint đó (trừ những samples bị metric relabeling/drop ở bước sau). Không có chuyện tự động chia một exporter có 50.000 series thành 25.000 series cho mỗi shard chỉ bằng <code>hashmod</code> trên <code>__address__</code>.

| Mong muốn | Khả thi bằng <code>hashmod</code> target? | Giải pháp thích hợp |
|---|---|---|
| Mỗi target được scrape ở đúng một shard | Có, nếu config đồng nhất | Hash + keep |
| Chia exporter endpoint thành hai nửa metrics | Không tự động | Tách endpoint/collector hoặc phân tách instrumentation |
| Cân bằng số targets gần đồng đều | Xấp xỉ khi nhiều keys phân bố ngẫu nhiên | Đo thực tế, chọn số shards phù hợp |
| Cân bằng tải theo series/payload/CPU | Không bảo đảm | Đo + nhóm workload nặng, tách riêng jobs |
| Giữ cùng target trên hai Prometheus để HA | Không bằng hai bucket khác nhau | Tạo hai replicas có cùng shard assignment |
| Có global query khi tất cả targets đã được chia | Không tự động | Querier/federation/remote backend |

Nếu một JMX exporter mất 15 giây để xử lý và trả 100.000 series, hash chỉ đưa **toàn bộ chi phí** ấy vào đúng một shard. Cân bằng hash trên số targets có thể vẫn để một shard nóng và các shard khác rảnh.

## 11. Chọn <code>source_labels</code> ổn định để phân shard

Một lựa chọn key phải đáp ứng **duy nhất đối với đơn vị cần chia** và **ổn định qua các lần service discovery**.

| Hash input | Ưu điểm | Rủi ro |
|---|---|---|
| <code>__address__</code> | Có sẵn trên target, thường phân biệt host:port | Pod IP/port thay đổi khi rollout; target chuyển shard |
| <code>job,__address__</code> | Phân biệt cùng endpoint xuất hiện ở nhiều jobs | Nếu job đổi tên, toàn key đổi; có thể scrape trùng mục tiêu |
| <code>namespace,pod_name</code> từ Kubernetes <code>__meta_...</code> | Có thể ổn định khi địa chỉ container thay đổi | Replica/rolling pods đổi tên; không áp dụng mọi discovery |
| <code>namespace,service,endpoint</code> | Có thể phù hợp mô hình service ownership | Nhiều endpoint dùng cùng key làm chúng dồn về một shard |
| <code>region,service</code> | Gom targets cùng service/vùng | Dễ **skew**: service lớn bị dồn vào một bucket |
| <code>instance</code> | Dễ nhận biết sau scrape | Giá trị có thể được gán lại; trong target relabel phase phải kiểm tra đã tồn tại |
| Random mỗi scrape | Không có | **Không được dùng**: gây churn và target flapping |

**Chú ý thời điểm relabeling:** các nhãn <code>__meta_*</code> chỉ có ở **target relabeling** khi service discovery cung cấp; các nhãn tạm bắt đầu bằng <code>__</code> không tồn tại trong TSDB samples sau scrape. Do đó, muốn hash trên metadata phải tính hash **trước khi các nhãn metadata bị loại bỏ**.

### Ví dụ chọn một key theo Kubernetes metadata

~~~yaml
# Trích đoạn relabel_configs trong scrape job dùng kubernetes_sd_configs.
relabel_configs:
  - action: hashmod
    source_labels:
      - __meta_kubernetes_namespace
      - __meta_kubernetes_pod_name
    separator: "/"
    modulus: 4
    target_label: __tmp_shard_bucket
  - action: keep
    source_labels: [__tmp_shard_bucket]
    regex: "2"
~~~

Đoạn YAML trên chỉ là **phần relabeling**; cần cấu hình Kubernetes discovery, RBAC, port/path và selectors thực tế. Nếu mỗi pod có nhiều ports/containers với cùng namespace + pod name, **tất cả endpoints của pod ấy có thể vào cùng shard**; điều này có thể là chủ đích hoặc là tải lệch.

## 12. Thứ tự relabeling có thể thay đổi kết quả chia

Relabel rules chạy **tuần tự**, kết quả rule trước là input của rule sau. Cùng một target có thể vào shard khác nếu bạn đổi <code>__address__</code> trước khi hash:

~~~yaml
relabel_configs:
  # Ví dụ minh họa: sửa địa chỉ theo metadata.
  - source_labels: [__meta_kubernetes_pod_ip, __meta_kubernetes_pod_container_port_number]
    separator: ":"
    regex: "(.+):(.+)"
    replacement: "$1:$2"
    target_label: __address__
    action: replace

  # Hash giá trị __address__ SAU khi đổi.
  - source_labels: [job, __address__]
    separator: ";"
    modulus: 4
    target_label: __tmp_shard_bucket
    action: hashmod

  - source_labels: [__tmp_shard_bucket]
    regex: "2"
    action: keep
~~~

Nếu triển khai shard khác tính hash **trước** khi thay <code>__address__</code>, assignment có thể lệch. Tất cả shards cần đồng nhất thuật toán, thứ tự rule, separators, regex và danh sách discovery.

**Không đổi mỗi shard một bộ relabel rules bằng thao tác thủ công.** Sử dụng cùng một template/GitOps nguồn sự thật, chỉ parameterize <code>shard_id</code> và <code>modulus</code>, kiểm thử tập kết quả trước rollout.

## 13. <code>hashmod</code> không phải consistent hashing

Với N shards:

~~~text
bucket = MD5(key) % N
~~~

Khi tăng N từ 4 lên 5, phần dư của **nhiều keys** thay đổi, kể cả khi key không đổi. Đây là **resharding**: các targets chuyển ownership giữa các Prometheus. Không giống một consistent-hash ring có thể cố gắng giới hạn số keys phải chuyển.

| Thay đổi | Tác động dự kiến |
|---|---|
| Giữ nguyên key và modulus | Assignment ổn định, ngoại trừ discovery thay đổi |
| Đổi <code>modulus: 4</code> → <code>5</code> | Nhiều targets đổi bucket |
| Đổi input <code>__address__</code> → <code>pod_name</code> | Hầu hết hash keys đổi theo quy luật mới |
| Đổi separator <code>;</code> → <code>/</code> | Hash bytes khác, bucket có thể đổi |
| Đổi <code>job_name</code> khi key chứa <code>job</code> | Target assignments thay đổi |
| Replica B dùng config khác replica A | HA không còn scrape cùng tập targets, mất redundancy |

Việc resize shards là **thay đổi topology có rủi ro mất continuity**, không chỉ tăng một số integer. Cần kiểm thử canary, query coverage, lưu trữ cũ và alerting trước khi chuyển.

## 14. Shard identity và replica identity là hai nhãn khác nhau

Mô hình nhãn minh họa:

~~~text
{cluster="prod-vn", shard="0", replica="a"}  ← shard 0, replica A
{cluster="prod-vn", shard="0", replica="b"}  ← shard 0, replica B
{cluster="prod-vn", shard="1", replica="a"}  ← shard 1, replica A
{cluster="prod-vn", shard="1", replica="b"}  ← shard 1, replica B
~~~

**<code>shard</code>** nói series thuộc phần partition nào; **<code>replica</code>** nói instance HA nào thu cùng tập targets.

- Khi global query, **giữ tất cả shards** để có đủ tập metrics.
- Với các replicas của **cùng shard**, chọn cơ chế HA dedup phù hợp tại query/backend.
- Không dedup across shards dựa trên một nhãn quá rộng như chỉ <code>cluster</code>.
- Không drop nhãn <code>shard</code> để “giảm cardinality” nếu query path cần nó cho source identity và provenance.
- Không đưa label <code>replica</code> vào business SLI aggregation như một chiều nghiệp vụ; nhưng cần giữ nó trong dữ liệu/metadata tới giai đoạn dedup.

Trong thực tế Thanos, Cortex/Mimir, VictoriaMetrics hoặc dịch vụ tương thích có **cách khai báo replica labels và HA tracker/dedup riêng**. Không có một hàm PromQL “xóa nhãn replica rồi tự loại duplicates” an toàn trong mọi trường hợp.

## 15. Prometheus Operator: <code>shards × replicas</code>

Prometheus Operator hỗ trợ khai báo:

~~~yaml
# Fragment conceptual của một Prometheus CR trong Kubernetes:
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: metrics-prod
  namespace: monitoring
spec:
  shards: 4
  replicas: 2
  # Các selector, storage, RBAC, image, resources khác phải
  # được định nghĩa theo CRD và deployment thực tế.
~~~

Theo tài liệu Operator, số StatefulSets có thể là <code>shards</code> và tổng số Prometheus pods là **<code>shards × replicas</code>**: ví dụ 4×2 = **8 pods**. Mỗi pair replicas của một shard **cùng scrape targets** thuộc shard ấy; shards khác scrape tập con còn lại.

Trong cấu hình sharding mặc định do Operator tạo, hash input thường là:

| Resource | Key mặc định được tài liệu Operator nêu |
|---|---|
| <code>ServiceMonitor</code> | <code>__address__</code> |
| <code>PodMonitor</code> | <code>__address__</code> |
| <code>ScrapeConfig</code> | <code>__address__</code> trong các phiên bản Operator hỗ trợ |
| <code>Probe</code> | <code>__param_target__</code> |

Đây là hành vi **Prometheus Operator**, không phải tính năng mà một Prometheus tự phát hiện lệnh <code>spec.shards</code> trong <code>prometheus.yml</code>. Nếu không có Operator, bạn phải tự tạo các scrape configs/relabel rules và vận hành lifecycle tương ứng.

### Lưu ý về version

Các trường <code>shardingStrategy</code>, <code>shardRetentionPolicy</code> và các feature gates cho topology-aware/retained shards không có ở mọi phiên bản CRD. Khi dùng Operator, **kiểm tra API schema/Operator version đang deploy**, không copy cấu hình từ trang docs mới nhất vào một cluster cũ rồi giả định Kubernetes sẽ chấp nhận.

## 16. Operator custom sharding: nhãn <code>__tmp_hash</code>

Trong <code>ServiceMonitor</code> hoặc <code>PodMonitor</code>, Operator cho phép đặt nhãn tạm <code>__tmp_hash</code> để **cung cấp key đầu vào** cho cơ chế shard assignment. Đây là **khác** với việc tự tính một bucket integer bằng <code>hashmod</code>.

~~~yaml
# ServiceMonitor conceptual: shard theo namespace/pod thay vì address.
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: checkout
  namespace: monitoring
spec:
  selector:
    matchLabels:
      app: checkout
  endpoints:
    - port: metrics
      relabelings:
        - sourceLabels:
            - __meta_kubernetes_pod_namespace
            - __meta_kubernetes_pod_name
          separator: "/"
          targetLabel: __tmp_hash
~~~

Operator dùng giá trị <code>__tmp_hash</code> làm **input key** cho hash phân shard của nó, thay vì default key khi được cung cấp. Đừng set <code>__tmp_hash</code> bằng một giá trị hằng như <code>"checkout"</code> cho mọi pod nếu muốn cân bằng; toàn bộ pod có cùng key có thể **dồn vào một shard**.

Mẫu trên phụ thuộc việc ServiceMonitor endpoint thật sự có metadata pod và port được định nghĩa chính xác. Không phải mọi resource/service discovery đều expose cùng <code>__meta_...</code>; xác minh qua target discovery và cấu hình được Operator generate.

## 17. Operator: khi nào scrape target ở mọi shard?

Theo tài liệu Operator, đặt nhãn tạm <code>__tmp_disable_sharding</code> với giá trị **không rỗng** có thể làm target được scrape **bởi tất cả shards**:

~~~yaml
# Fragment ServiceMonitor endpoints/relabelings, không phải config hoàn chỉnh:
endpoints:
  - port: metrics
    relabelings:
      - targetLabel: __tmp_disable_sharding
        replacement: "true"
~~~

**Đây là ngoại lệ có chủ đích**, không phải mặc định cho metrics thường. Có thể phù hợp một số singleton exporters cần hiện diện ở mọi shard, nhưng phải cân nhắc:

- Với K shards và R replicas, một target loại này có thể bị scrape **K×R lần**, gây nhiều series copies, network/exporter load.
- Nếu global query **cộng dồn** mọi copies, request/s hoặc node resource có thể bị **nhân lên K lần**.
- Query dedup HA replicas **không tự giải quyết** copies xuất hiện giữa các shards khác nhau.
- Một mô hình thay thế là chỉ scrape singleton ở một shard, rồi cung cấp qua query layer cho các global rules.

**Không bật <code>__tmp_disable_sharding</code> đại trà** chỉ để sửa một dashboard query tại shard riêng không thấy metric; phải sửa **query architecture** hoặc phân quyền nguồn phù hợp.

## 18. Topology-aware sharding là một nhánh riêng của Operator

Operator mới có cơ chế **topology-aware sharding** theo các giá trị zone/region, với một số khả năng được đánh dấu **Beta và yêu cầu feature gate**. Nó có thể đặt Prometheus pods vào zone tương ứng và giữ scrape targets trong zone ấy nhằm giảm traffic cross-zone.

So sánh:

| Kiểu | Đầu vào phân bố | Khi cần |
|---|---|---|
| Address hashing | <code>__address__</code> hoặc probe target | Cân bằng target gần ngẫu nhiên |
| Custom hashing | <code>__tmp_hash</code> từ metadata | Giữ affinity với workload key |
| Topology-aware | Zone labels + scheduling rule | Giảm cross-zone network/cross-failure-domain dependencies |

Topology-aware **không có nghĩa** mọi zone sẽ có cùng targets/samples. Ví dụ zone A có 20.000 series/target còn zone B chỉ 500 series/target, zone A vẫn có thể quá tải dù mỗi zone có hai Prometheus.

Không dùng các fields topology từ một version docs mới khi Operator version/CRD hiện tại chưa hỗ trợ. Kiểm tra compatibility matrix và thử manifest trên staging.

## 19. Vì sao sharding không tạo khả năng HA?

Với hai shards không replica:

~~~text
Targets A ──> Shard 0
Targets B ──> Shard 1
~~~

Nếu Shard 1 lỗi, toàn bộ Targets B **không có Prometheus nào scrape**; dữ liệu mất cho đến khi Shard 1 quay lại hoặc có failover/resharding. Shard 0 khỏe **không giúp** quan sát Target B.

Với HA 2 replicas cho mỗi shard:

~~~text
Targets A ──> Shard 0 / replica a
         └──> Shard 0 / replica b
Targets B ──> Shard 1 / replica a
         └──> Shard 1 / replica b
~~~

Một replica lỗi thì replica còn lại của **cùng shard** vẫn scrape target set. Tuy nhiên, nếu cả hai replicas dùng cùng node, cùng PVC hoặc cùng failure domain, một lỗi hạ tầng vẫn có thể làm mất cả cặp. Cần thiết kế pod anti-affinity/zone placement, volumes độc lập, readiness và network một cách phù hợp.

**HA không hoàn toàn zero-gap**: failover và dedup query layer có thể có khoảng lệch vài samples, clock skew hoặc thay đổi timestamp. Cần thử failover và đánh giá ảnh hưởng tới alert <code>for</code>, native histogram, SLO.

## 20. Truy vấn cục bộ trên shard khác truy vấn toàn cục

Giả sử shard 0 giữ 60% API pods, shard 1 giữ 40%:

~~~text
Shard 0: requests/s = 600; errors/s = 12
Shard 1: requests/s = 400; errors/s =  4
~~~

Query chạy trên **riêng shard 0**:

~~~promql
sum(rate(http_requests_total[5m]))
~~~

trả khoảng **600 requests/s**, không phải 1.000. Nếu dashboard ngầm xem đây là global, báo cáo traffic thấp 40%. Query error ratio chỉ ở shard 0 sẽ ra 12/600=2%; global ratio đúng là:

~~~text
(12 + 4) / (600 + 400) = 16/1000 = 1,6%
~~~

Các nhãn service, code và vùng trong ví dụ được rút gọn để minh họa. Trong production, mỗi phép tính phải có selectors tương ứng để không lẫn 4xx/5xx hoặc metrics của các applications khác.

**Không “chữa” bằng cách nhân kết quả của shard 0 với 2**; hash targets không cân theo traffic, jobs/vùng có thể không đều, và số shards thay đổi sẽ làm phép ước lượng càng sai.

## 21. Ba hướng xây global query layer

Có ba phương án phổ biến, mỗi phương án có trade-off riêng:

| Phương án | Truy vấn toàn cục thực hiện ở đâu? | Điểm mạnh | Giới hạn |
|---|---|---|---|
| **Thanos Querier + sidecars/StoreAPI** | Querier đọc dữ liệu của các shards, hỗ trợ HA replica dedup nếu cấu hình đúng | Giữ raw labels, global PromQL, có thể gắn object storage | Cần vận hành sidecars, StoreAPI, cache/availability và dedup |
| **Remote Write tới backend tập trung** | Backend tập trung như Mimir/Cortex/VictoriaMetrics hoặc dịch vụ tương thích | Tập trung ingest, retention/query và multi-cluster | Cần quản lý remote queue, HA dedup, tenancy, cost, time series identity |
| **Hierarchical federation <code>/federate</code>** | Prometheus trên cùng chỉ pull selected current series từ nguồn | Phù hợp ít recorded metrics cấp vùng/service | Không copy full history/raw; chịu scrape cadence, nhãn/timestamp và cardinality |

Không mặc định “có Thanos” là đã dedup đúng. Ví dụ Thanos Querier có cấu hình **replica labels**; nếu khai báo sai và bỏ qua cả <code>shard</code>, truy vấn có thể âm thầm mất một phần dữ liệu. Đối với backend Remote Write, backend có thể yêu cầu nhãn cluster/replica hoặc HA tracker riêng; **phải đọc tài liệu sản phẩm cụ thể**.

### Điểm kiểm tra bắt buộc

1. Tập sources có bao gồm **mọi shards** đang hoạt động?
2. HA replicas được nhận diện theo nhãn gì? Có dedup đúng **trong cùng shard** không?
3. Hệ thống có phân biệt raw series thuộc shard 0 và shard 1 khi trước/sau reshard?
4. Khi một StoreAPI/remote receiver không sẵn sàng, query trả **partial result có warning** hay fail rõ?
5. Query layer có truy cập được dữ liệu lịch sử của shards đã được scale down không?
6. Lộ trình ghi vào remote backend có bảo đảm samples/tenant/timestamps và native histogram types cần thiết không?

Không đưa global SLO alert vào production nếu chưa có câu trả lời rõ cho những câu hỏi này.

## 22. Global PromQL: luôn lấy <code>rate</code> trước <code>sum</code>

Giả sử Counter được scrape độc lập ở nhiều pod/shards:

~~~promql
# ĐÚNG: phát hiện reset của từng Counter series trước khi cộng.
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)

# SAI VỀ THỨ TỰ cho nhiều Counters có thể reset:
rate(
  (sum by (service) (http_requests_total{environment="prod"}))[5m:]
)
~~~

Subquery sai ở ví dụ thứ hai có thể sinh ra một “Counter tổng” ảo: khi một pod reset, tổng có thể giảm và <code>rate</code> hiểu nhầm sự kiện reset của toàn tổng. Với sharding, pod có thể chuyển ownership trong reshard làm biểu thức còn dễ sai hơn.

**Điều kiện để biểu thức đúng ở global query:** các dữ liệu gốc từ **mọi shards cần thiết** phải có mặt; HA replicas phải được dedup theo đúng hợp đồng. Nếu chỉ thấy shard 0, cú pháp PromQL vẫn chạy nhưng kết quả **không phản ánh toàn bộ service**.

## 23. Global error ratio phải tổng numerator và denominator

Với HTTP status code:

~~~promql
sum by (service) (
  rate(http_requests_total{environment="prod",code=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

Không lấy <code>avg(shard_error_ratio)</code> để tính error ratio toàn hệ thống nếu traffic các shard khác nhau.

Ví dụ:

| Shard | Requests/s | Errors/s | Error ratio |
|---|---:|---:|---:|
| 0 | 900 | 9 | 1% |
| 1 | 100 | 9 | 9% |
| **Global** | **1.000** | **18** | **1,8%** |

Trung bình hai tỷ lệ shard là **5%**, sai so với **1,8%** vì traffic của shard 0 gấp chín lần. Cần tổng rates trước rồi chia một lần.

Nếu denominator không tồn tại hoặc bằng 0, không mặc định biến **No data thành healthy 0%**. Với global alerts, thêm cảnh báo riêng cho **thiếu shard/thiếu scrape data** và thiết kế zero-traffic semantics theo SLO.

## 24. Global average và p95 không phải trung bình các kết quả shard

### Average

Nếu shard 0 có 900 requests latency trung bình 0,2 giây và shard 1 có 100 requests latency trung bình 1,0 giây:

~~~text
Global average = (900×0,2 + 100×1,0) / (900+100)
               = 0,28 giây

Trung bình đơn giản shard averages = (0,2+1,0)/2
                                    = 0,6 giây (SAI)
~~~

Nếu có histogram <code>_sum</code> và <code>_count</code>, tính theo rates của **tổng sum/tổng count**:

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_sum[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)
~~~

### P95 classic histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Đây là cách cộng **bucket rates** từ mọi shards, sau đó mới tính quantile. **Không** lấy trung bình p95 của từng shard rồi gọi đó là global p95.

### P95 native histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

Đòi query engine/storage hỗ trợ native histogram và các histogram schemas có thể aggregate hợp lệ. Khi nhiều loại schema mixed/không tương thích, cần kiểm annotations/warnings và dữ liệu thực, không giả định kết quả numeric luôn đúng.

## 25. Recording rules tại shard: chỉ tính những gì shard thật sự biết

Một rule ở mỗi shard:

~~~yaml
groups:
  - name: shard-local-slis
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, region) (
            rate(http_requests_total[5m])
          )
      - record: service:http_requests_5xx:rate5m
        expr: |
          sum by (service, region) (
            rate(http_requests_total{code=~"5.."}[5m])
          )
~~~

Mỗi recorded series ở đây là **partial aggregate của shard**, không phải rate của toàn service nếu service bị chia trên nhiều shards. Khi gửi tới global query/backend, cần giữ nhãn **shard identity** tại tầng external labels hoặc hợp đồng ingest tương đương, để hai giá trị partial không đè vào cùng time series identity.

Sau khi query layer đã **dedup replicas** và thấy mọi shard:

~~~promql
# Global request rate:
sum by (service) (service:http_requests:rate5m)

# Global 5xx ratio:
sum by (service) (service:http_requests_5xx:rate5m)
/
sum by (service) (service:http_requests:rate5m)
~~~

Không dùng <code>rate(service:http_requests:rate5m[5m])</code> lần nữa: recorded metric đã là **rate/giây**, rate thêm lần nữa sẽ biến nó thành “đạo hàm của rate”.

### Cảnh báo về dấu nhãn shard

<code>global.external_labels</code> được áp dụng khi truyền dữ liệu ra ngoài (Remote Write/federation/sidecar), **không tự thêm vào mọi local TSDB series**. Vì vậy hai shards chạy cùng recording rule có thể tạo các partial series **cùng labelset trong từng local TSDB độc lập**. Chúng chỉ an toàn khi phía global **bổ sung/giữ shard identity trước khi hợp nhất**, và dedup chỉ loại các **replicas tương ứng**. Nếu backend không phân biệt shard, hai partial series có thể collision hoặc bị coi nhầm là duplicates.

## 26. Recording rules và alerting rules đặt ở đâu?

| Loại rule | Nơi đánh giá thích hợp | Vì sao |
|---|---|---|
| Pod/container CPU hoặc memory | Local shard đang scrape target | Có đủ chuỗi pod của shard; phát hiện nhanh |
| Scrape failure <code>up==0</code> | Local shard + monitoring độc lập của chính Prometheus | Phân biệt pod lỗi và mất cả shard |
| Per-shard recording rate và histogram bucket rates | Local shard | Giảm lượng raw data cho global |
| Global 5xx ratio theo toàn service | Global query layer/Ruler/backend có dữ liệu tất cả shards | Không bỏ thiếu một phần traffic |
| SLO multi-region/latency p95 toàn hệ thống | Global query/Ruler | Cần tổng numerator/denominator hoặc buckets từ nhiều vùng |
| Shard availability và missing coverage | Monitoring/query bên ngoài các shards được giám sát | Một shard down không thể tự cảnh báo đáng tin |

Nếu hai HA replicas cùng evaluate alert rules, Alertmanager có thể nhận notifications từ cả hai; cần **thiết kế external labels/Alertmanager dedup** để không tạo nhiều incidents cho một sự cố. Nhưng cũng không được xóa nhãn để làm hai nguồn khác nhau bị coi là cùng một alert.

**Một rule local có thể hợp lệ về PromQL nhưng sai phạm vi nghiệp vụ.** Chẳng hạn ngưỡng global <code>sum(rate(errors_total[5m])) > 100</code> không nên chạy độc lập ở từng shard rồi tin rằng tổng hệ thống được phát hiện.

## 27. Khi một shard biến mất, truy vấn có thể âm thầm sai

Tưởng tượng sau một lỗi mạng:

~~~text
Global source inventory: shards 0, 1, 2, 3
Hiện query được:        shards 0, 1, 3
Không query được:       shard 2
~~~

Một query như:

~~~promql
sum(rate(http_requests_total[5m]))
~~~

có thể **vẫn trả một con số** nếu hệ thống query trả partial data thay vì fail. Con số ấy chỉ từ ba shards, gây sai giảm traffic và error ratio, nhưng đồ thị có thể không hiện lỗi rõ.

### Cách chống “partial success”

1. Quan sát **tập Prometheus/StoreAPI/shard đang được query**, theo expected inventory.
2. Kiểm tra HTTP API warnings/annotations/partial-response semantics của **query product/version thực**.
3. Với SLO critical, ưu tiên chế độ **fail rõ thay vì partial silent** hoặc hiển thị cảnh báo incomplete data.
4. Alert khi mất một shard hoặc có nguồn đang stale; có monitoring độc lập trên từng instance.
5. Test ngắt một nguồn trong sandbox và xem Grafana/alerts/recording rules có phân biệt thiếu dữ liệu hay không.

Không dùng <code>or vector(0)</code> như bản vá chung cho việc thiếu shard: nó có thể biến missing telemetry thành “0 lỗi”, dẫn tới cảnh báo sai.

## 28. Truy vấn qua nhiều shards và HA replicas: lỗi đếm đôi

Giả sử có shard 0/1 và mỗi shard có replicas A/B:

~~~text
Shard 0A: 600 requests/s
Shard 0B: 600 requests/s  ← B scrape cùng targets với A
Shard 1A: 400 requests/s
Shard 1B: 400 requests/s  ← B scrape cùng targets với A
~~~

Nếu query backend trả mọi samples mà **không HA dedup**:

~~~text
sum(...) = 600 + 600 + 400 + 400 = 2.000 req/s  (SAI)
~~~

Giá trị đúng sau dedup replicas:

~~~text
shard 0 = 600 req/s
shard 1 = 400 req/s
global  = 1.000 req/s
~~~

**Không dùng <code>max by(service)</code> để “dedup”** vì nếu shards khác nhau có rates 600 và 400, max chỉ giữ 600, cũng sai. Dedup HA là bước nhận diện **cặp replicas của cùng một series**, không phải phép aggregate ngẫu nhiên trên các số liệu khác nhau.

## 29. Duplicate labels khi ghi Remote Write từ nhiều shards

Mẫu định danh external:

~~~yaml
global:
  external_labels:
    cluster: prod-vn
    shard: "0"
    replica: "a"
~~~

Với replicas/shards khác nhau, đổi nhãn <code>shard</code> và <code>replica</code> tương ứng. Remote backend cần biết:

- Nên giữ <code>shard</code> để các partial aggregates thuộc các partitions khác nhau **không bị coi cùng series**.
- Có thể dedup <code>replica</code> trong **cùng shard**, theo cơ chế HA của backend.
- Nhãn <code>cluster</code> tránh collision giữa hai clusters có cùng <code>instance</code> hoặc <code>job</code>.
- Không drop shard và replica labels trong <code>write_relabel_configs</code> theo cảm tính; hệ quả có thể là duplicate timestamp/out-of-order hoặc double count.

Đặc biệt, một backend có HA tracker thường yêu cầu cặp **cluster label/replica label** theo cấu hình riêng; điều này có thể khác mô hình Thanos Querier replica labels. **Đọc tài liệu backend**, không suy rằng tất cả các hệ thống tự dedup chỉ vì nhãn có tên <code>replica</code>.

## 30. Chia theo region: lỗi khi đặt alert toàn hệ thống tại mỗi nguồn

Ví dụ:

~~~text
VN:  lỗi 5xx / tổng requests = 2 / 100 = 2%
SG:  lỗi 5xx / tổng requests = 8 / 100 = 8%
~~~

Nếu ngưỡng global là <code>error ratio > 5%</code>, tại VN rule không fire, tại SG rule fire. Nhưng global ratio = (2+8)/(100+100)=5%, tức **không vượt 5%** trong ví dụ này.

Một alert **per-region** có thể đúng và cần thiết để xử lý sự cố SG; nhưng không được gán tên/ý nghĩa “GlobalHighErrorRatio” cho rule chỉ query region SG.

Giải pháp:

- Đặt alert per-region ở nguồn theo tiêu chí local rõ ràng.
- Đặt alert global ở Ruler/query layer có đủ dữ liệu cả hai vùng.
- Khi một vùng mất kết nối, có tín hiệu **missing region data** riêng; không tính global ratio trên phần còn lại mà coi đầy đủ.
- Ghi nhãn <code>scope=region</code> hoặc <code>scope=global</code> nếu contract alerts cho phép, tránh nhầm người trực.

## 31. Scale shards không tự di chuyển lịch sử TSDB

Prometheus lưu dữ liệu local trên TSDB/WAL của từng process. Khi đổi <code>shards: 2</code> thành <code>shards: 3</code>:

1. Operator hoặc controller cập nhật relabel assignments cho targets.
2. Nhiều targets đổi shard do <code>hash % 3</code> khác <code>hash % 2</code>.
3. Shard mới bắt đầu scrape những targets được giao ở **hiện tại**.
4. Các raw samples lịch sử đã nằm ở shard cũ **không tự copy** sang shard mới.
5. Global query lịch sử cần tiếp cận đúng kho chứa samples cũ (old shard TSDB, object store hoặc backend có giữ dữ liệu).

Theo tài liệu Prometheus Operator, tăng/giảm số shards **không reshard dữ liệu lịch sử**. Khi giảm shards, pods của shard bị loại có thể không còn được truy vấn; một số phiên bản Operator có **shard retention policy** thử nghiệm/Beta để giữ nguồn dữ liệu cũ trong thời gian cấu hình, nhưng phải xác nhận feature gate/version.

### Trước và sau chuyển ownership

~~~text
Trước đổi từ 2 → 3 shards:
  Target X → shard 1, data lịch sử 12:00–13:00 ở TSDB shard 1

Sau đổi:
  Target X → shard 2, data mới 13:01 trở đi ở TSDB shard 2

Nếu query chỉ trỏ tới shard 2:
  lịch sử trước 13:01 có thể TRỐNG dù thực ra vẫn còn ở shard 1
~~~

Đồng thời, nếu external label <code>shard</code> là một phần series identity ở global backend, một target chuyển shard có thể xuất hiện như **một chuỗi mới** (<code>shard="1"</code> → <code>shard="2"</code>). Cần hiểu điều này khi query <code>rate()</code> trên cửa sổ cắt qua thời điểm migrate.

## 32. Giai đoạn handoff có thể gây gaps hoặc double scrape

Resharding không nhất thiết là thao tác đồng bộ nguyên tử trên mọi Prometheus replicas/shards. Nếu:

~~~text
12:00:00  Old shard vẫn scrape Target X.
12:00:02  New shard cũng bắt đầu scrape Target X.
12:00:05  Old shard nhận config mới và ngừng scrape X.
~~~

có thể có **overlap** vài scrapes. Ngược lại nếu old shard ngừng trước khi new shard bắt đầu, có thể có **gap**. Hai tình huống đều ảnh hưởng TSDB/query:

| Hiện tượng | Ảnh hưởng |
|---|---|
| Overlap old/new shards | Hai bản series cùng thời gian nhưng shard labels khác; global <code>sum</code> có thể đếm đôi |
| Gap giữa ownership | Cửa sổ <code>rate</code> thiếu samples hoặc cần chờ tối thiểu hai điểm tại shard mới |
| Shard label đổi | Query theo <code>shard</code> lịch sử có boundary mới |
| Counter reset sau rollout ứng dụng | Rate phải phát hiện reset từng instance, không tính raw Counter sum |
| New shard chưa nhận rule files | Recorded rates tại global có thể thiếu tạm thời |
| Old shard bị scale down ngay | Lịch sử không còn query được nếu chưa remote-backup hoặc retained |

**Đừng chọn dashboard tạm thời “giảm traffic” làm bằng chứng ứng dụng thật sự ít requests** trong thời gian đổi sharding. Cần đối chiếu source inventory, target assignments và query warnings.

### Mốc cutover nên được ghi nhận

Ghi timestamp UTC, phiên bản config, số shards/replicas, sample rate theo shard, old/new owner của nhóm canary, query layer đang đọc những sources nào và phạm vi dữ liệu trước/sau. Khi báo SLO tuần/tháng, cần biết có data gap hay double-count window do migration hay không.

## 33. Quy trình thay đổi từ 2 lên 3 shards có kiểm soát

| Pha | Hành động | Cổng PASS |
|---|---|---|
| **Inventory** | Liệt kê targets thật và cost theo job/region | Không còn target chưa rõ owner |
| **Capacity** | Đo series/target, samples/s, scrape duration, disk head, remote queue | Có lý do tăng shard và budget |
| **Query readiness** | Xác nhận global querier/backend đọc mọi old/new shards | Có HA dedup chính xác |
| **Historical plan** | Object storage/retained shards/backup theo phiên bản | Lịch sử không mất âm thầm |
| **Config** | Cùng hash key, modulus mới, shards IDs 0..N-1, HA replica config | Không shard thiếu hoặc dư keep rule |
| **Canary/simulation** | So target assignment trước/sau trên tập target mẫu | Biết mức độ reshuffle/overlap |
| **Rollout** | Điều phối Operator/GitOps theo runbook | Runtime config và target health được readback |
| **Observe** | Scrape success, no-data, sample rate, series/churn, query warnings | Không quá tải/mất tín hiệu |
| **Alerting** | Test local/global rules và Alertmanager dedup | Không paging sai |
| **Handover** | Chốt cutover UTC và hợp đồng query | Dashboard/SLO owner xác nhận |
| **Rollback** | Có config cũ và đường đọc dữ liệu đã ghi trên shards mới | Không mất cả current/historical coverage |

Nếu dùng Operator, việc thay <code>spec.shards</code> là thay đổi CRD, không tự dịch chuyển WAL hoặc blocks. Với manual hashmod, **mỗi shard** phải nhận cùng modulus và key trong cùng kế hoạch; không được sửa một file đơn lẻ rồi cho rằng topology đã hoàn tất.

## 34. Tránh phân vùng bị thiếu hoặc bị lặp

Với 4 shards ID 0,1,2,3, bất biến mong muốn của **một target bình thường**:

~~~text
count(shards_that_keep(target)) = 1
~~~

Nếu có R replicas per shard:

~~~text
count(prometheus_replicas_that_scrape(target)) = R
~~~

Ngoại lệ rõ ràng (target có chủ đích scrape bởi tất cả shards, như <code>__tmp_disable_sharding</code>) cần được đánh dấu riêng và loại khỏi kỳ vọng bình thường.

Một kiểm thử tốt so tập targets sau relabeling của từng shard:

~~~text
Union of assigned targets across shards = expected target inventory
Intersection between distinct shards     = empty (trừ exceptions)
Assignment per HA replica of one shard   = identical
~~~

**Đừng dùng mỗi tổng số targets** để kết luận. Ví dụ hai shards mỗi shard có 100 targets và inventory có 200 targets, nhưng nếu 20 targets bị scrape ở cả hai và 20 targets khác không được scrape ở đâu, tổng vẫn bằng 200 mà hệ thống sai.

## 35. Query coverage check phải có nguồn inventory độc lập

Một query như:

~~~promql
# Tỷ lệ scrape thành công trong những series up đang hiện diện.
avg by (shard) (up{job=~"api.*"})
~~~

chỉ thấy **những target series đã được ingest** vào backend/query layer. Nếu cả một shard mất kết nối, có thể **không có dòng nào** cho shard ấy và mức trung bình của shards còn lại vẫn cao.

Muốn phát hiện thiếu shard:

- Dùng inventory cấu hình dự kiến (K shards × R replicas, với expected owner endpoints).
- Monitor từng Prometheus process từ bên ngoài (blackbox/self-scrape từ hệ thống quan sát độc lập).
- Đếm sources/StoreAPI endpoints đang healthy ở query layer, so với inventory.
- Dùng Alertmanager/ruler khác failure domain nếu lỗi cần được phát hiện khi Prometheus chính đang down.
- So snapshot discovered/active/dropped targets theo shard để phát hiện target gaps.

Ví dụ kiểm tra per-shard nếu dữ liệu **đã được gắn nhãn <code>shard</code> ở global backend**:

~~~promql
# Tập metrics có thể phân tích những shards đang hiện diện.
count by (shard) (up{job="api-targets"})

# Tỷ lệ scrape success trong những up series thực sự tồn tại.
avg by (shard) (up{job="api-targets"})
~~~

**Không dùng số dòng trả về của query này như một source inventory hoàn chỉnh**: series của shard đã biến mất có thể không còn trong vector và không được đếm; expected shard IDs phải đến từ hệ thống quản trị độc lập.

## 36. Metrics và API để đọc trạng thái thực

Trên **mỗi Prometheus shard/replica**, dùng các truy vấn/GET chỉ đọc:

~~~bash
# READ-ONLY: build/version.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/buildinfo'

# READ-ONLY: effective config, gồm target relabeling.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'

# READ-ONLY: active targets và lastScrape/health/lastError.
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active'

# READ-ONLY: dropped targets, nếu API/version hỗ trợ.
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=dropped'
~~~

Các metrics thiết yếu:

~~~promql
# Scrape health của targets còn được discovery theo dõi.
up

# Thời gian scrape gần nhất theo target.
scrape_duration_seconds

# Số samples trả mỗi scrape.
scrape_samples_scraped

# Samples còn lại sau metric relabeling.
scrape_samples_post_metric_relabeling

# Tổng samples/s append vào TSDB head của process.
sum(rate(prometheus_tsdb_head_samples_appended_total[5m]))

# Head series của process.
prometheus_tsdb_head_series

# Series created/s.
rate(prometheus_tsdb_head_series_created_total[5m])
~~~

Trên Thanos/backend tương ứng, theo dõi **store endpoint health, query warnings/partial responses, dedup settings, object-store/remote queue lag, global recording-rule evaluation**. Tên metric cụ thể của Thanos/Mimir/remote backend khác Prometheus; phải dùng dashboards theo version, không tự bịa tên metric khi chưa xác minh.

## 37. Hệ quả TSDB, network và cardinality

Sharding giảm tải **trên mỗi shard**, nhưng tổng lượng data của cả fleet không tự giảm:

~~~text
Shards K=4, replicas R=2
Target X bình thường thuộc một shard

Mỗi lần target X xuất 1.000 samples:
  replica A ingest ~1.000 samples
  replica B ingest ~1.000 samples

Tổng across HA fleet ~2.000 samples cho cùng một lần scrape
~~~

Nếu Remote Write của **cả hai replicas** đều gửi dữ liệu và remote backend không dedup ở ingest, network/storage có thể nhân theo R. Nếu backend có HA tracker dedup, chi phí băng thông/queue sender vẫn có thể tồn tại ngay cả khi downstream chỉ giữ một bản.

Ngoài ra, cardinality không đơn giản là số targets:

- Classic histogram buckets nhân số series theo nhãn/bucket layout.
- <code>pod_uid</code>, <code>request_id</code>, raw path hoặc labels động gây high churn.
- Một target xuất quá nhiều series không được chia nhỏ bằng target hashmod.
- Quy tắc metric relabeling giảm ingest **sau HTTP scrape**, không tránh chi phí exporter/network.
- Recording rules và alert state tạo thêm time series; scale shards làm chúng xuất hiện ở nhiều TSDB local.

Một thiết kế tốt phải kiểm tra **p95 scrape duration, active series, samples/s, bytes/sample, remote queue và retention** theo shard, không chỉ nhìn <code>Targets: 500/500 UP</code>.

## 38. Lab A — Chọn giữa job, region và hashmod bằng bảng tình huống

Không cần Prometheus runtime. Hãy xét ba workloads:

| Nhóm | Targets | Series/target | Scrape interval | Samples/s ước tính |
|---|---:|---:|---:|---:|
| Critical APIs, vùng VN | 300 | 8.000 | 15s | 160.000 |
| Node exporters, vùng SG | 600 | 500 | 60s | 5.000 |
| Batch/JMX, nhiều vùng | 100 | 4.000 | 120s | ~3.333 |
| **Tổng** | **1.000** | — | Khác nhau | **~168.333** |

### Bài toán 1: chia thành ba Prometheus theo job

Mỗi Prometheus sẽ chịu một nhóm trên. **Rõ ownership**, nhưng shard API VN nhận **160.000 samples/s** còn node shard chỉ 5.000: tải **mất cân bằng nghiêm trọng**.

### Bài toán 2: chia theo region

Phù hợp network/failure domain nhưng 300 API targets vẫn tập trung vùng VN, không giải quyết hết CPU/memory nếu vùng này vượt budget. Cần **thêm hashmod bên trong region VN**.

### Bài toán 3: chia nhóm API VN thành bốn buckets

Nếu targets và series đồng đều trong nhóm, mỗi API shard khoảng:

~~~text
300 targets / 4 = ~75 targets/shard
160.000 samples/s / 4 = ~40.000 samples/s/shard
~~~

Chỉ là kỳ vọng phân bố khi hash đủ đều; thực tế hashmod không biết target cost. Cần thống kê <code>scrape_samples_scraped</code> theo target và kiểm tải thật.

**PASS lab A** khi người học giải thích được vì sao sharding theo job/region có tính vận hành rõ nhưng dễ skew, và hashmod giảm skew targets **không tự sửa cardinality của một exporter quá nặng**.

## 39. Lab B — Hai shards dùng hashmod, kiểm kê không trùng targets

**Giới hạn:** lab này chỉ trên **hai Prometheus sandbox độc lập**, cùng tập fixture targets, không dùng các endpoints production. Nếu không có sandbox, chỉ đọc YAML và làm phép tập hợp trên giấy.

### Bước 1 — Cấu hình hai biến thể

~~~yaml
# Common target set, dùng trong hai sandbox.
scrape_configs:
  - job_name: demo-api
    scrape_interval: 30s
    static_configs:
      - targets: ["demo-a:9100", "demo-b:9100", "demo-c:9100", "demo-d:9100"]
    relabel_configs:
      - action: hashmod
        source_labels: [job, __address__]
        modulus: 2
        target_label: __tmp_hashmod
      - action: keep
        source_labels: [__tmp_hashmod]
        regex: "0"
~~~

Trên shard 1, giữ **nguyên mọi giá trị** ngoại trừ:

~~~yaml
# Rule keep thay thế cuối danh sách (shard 1):
- action: keep
  source_labels: [__tmp_hashmod]
  regex: "1"
~~~

Đây là ví dụ riêng cho <code>relabel_configs</code> shard 1, **không dán một rule trôi nổi vào root config**. Nếu cả hai Prometheus cùng giữ <code>regex: "0"</code>, chúng scrape cùng tập target, shard 1 có thể không có một nửa dữ liệu.

### Bước 2 — Validate trước khi apply

~~~bash
# Trên máy/sandbox có Prometheus promtool.
promtool check config /etc/prometheus/prometheus.yml
~~~

### Bước 3 — Readback sau khi sandbox reload

~~~bash
# READ-ONLY trên SHARD 0:
curl -fsS 'http://SHARD0_HOST:9090/api/v1/targets?state=active'
curl -fsS 'http://SHARD0_HOST:9090/api/v1/targets?state=dropped'

# READ-ONLY trên SHARD 1:
curl -fsS 'http://SHARD1_HOST:9090/api/v1/targets?state=active'
curl -fsS 'http://SHARD1_HOST:9090/api/v1/targets?state=dropped'
~~~

So hai tập <code>activeTargets[].discoveredLabels.__address__</code> hoặc nhãn target được version trả về. Nếu thực tế dùng relabel đổi address, chọn **key định danh sau chuẩn hóa** để so hai inventories, không đếm các metric <code>up</code> đơn thuần.

### Bước 4 — Tính tập hợp

~~~text
E = {demo-a, demo-b, demo-c, demo-d}  (expected)
A = tập targets còn lại trên shard 0
B = tập targets còn lại trên shard 1

PASS khi:
  A ∪ B = E
  A ∩ B = ∅
  Mỗi target được gán đúng một shard
~~~

**Không cần buộc <code>|A|=|B|=2</code>**. Hashmod không hứa chia đều chính xác trên tập bốn targets. Chứng minh **phủ đủ, không trùng** quan trọng hơn giả định mỗi bucket luôn có hai phần tử.

## 40. Lab C — Thêm HA replicas nhưng không nhân đôi SLO

**Mục tiêu:** triển khai conceptual **2 shards × 2 replicas** trên staging hoặc phân tích cấu hình CRD nếu không có cluster.

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: lab-prometheus
  namespace: monitoring
spec:
  shards: 2
  replicas: 2
~~~

YAML là **fragment**, thiếu những cấu hình chuẩn khác của Prometheus CRD (monitor selectors, storage, permissions, image...). Không áp nguyên xi vào production.

Kỳ vọng:

~~~text
Shard 0 replica A: T0
Shard 0 replica B: T0   (cùng target set)
Shard 1 replica A: T1
Shard 1 replica B: T1   (cùng target set)

T0 ∩ T1 = ∅
T0 ∪ T1 = tất cả expected targets
~~~

Kiểm tra:

1. Số pods được operator tạo có phù hợp 2×2 không?
2. Hai replicas của **cùng shard** có danh sách targets sau relabel giống nhau không?
3. Hai shards có tập targets không trùng trừ exceptions không?
4. Query global có **HA dedup** đúng cặp replicas không?
5. Thử query request rate với/không dedup trong sandbox; kỳ vọng tổng sai gần gấp đôi nếu mọi replica bị cộng hai lần.
6. Tắt tạm **một replica** trong staging bằng công cụ đã được quản trị cho phép; replica còn lại có tiếp tục scrape/serve dữ liệu không?
7. Tắt cả shard trong một bài fault test **chỉ ở môi trường cô lập**, xem global query báo incomplete/No data ra sao.

**PASS lab C** khi người học phân biệt được: **mất replica != mất shard**, giữ đủ target coverage và không double count global.

## 41. Lab D — Kiểm thử global ratio và p95 bằng số liệu

Một dataset đã **dedup HA**, gồm:

| Shard | Requests/s | 5xx/s | Latency tổng (seconds/s) | Observations/s |
|---|---:|---:|---:|---:|
| A | 900 | 9 | 180 | 900 |
| B | 100 | 9 | 100 | 100 |

Đáp số:

~~~text
Requests/s toàn cục = 1.000
5xx/s toàn cục      = 18
Error ratio         = 18 / 1.000 = 1,8%
Mean latency        = (180 + 100) / (900 + 100) = 0,28s
~~~

Nếu cả hai replicas được query nhưng không dedup, tất cả counts có thể bị nhân đôi; tỷ lệ 5xx trong ví dụ đơn giản **vẫn bằng 1,8%**, nên nhìn mỗi ratio có thể **không phát hiện** duplication. Nhưng traffic totals/SLO event counts và nhiều phép tính khác đã sai.

**Không thể suy p95 chỉ từ average latency**. Để tính global p95, cần raw observations hoặc histogram buckets/schemas từ cả hai shards, cộng đúng phân phối rồi mới tính quantile.

**PASS lab D** khi giải thích được cả error-ratio weighting, weighted mean và lý do “trung bình shard p95” không đúng về thống kê.

## 42. Lab E — Mô phỏng resize từ 2 thành 3 shards

**Không đổi <code>modulus</code> trên production để làm bài lab.** Dùng sandbox hoặc tập targets synthetic, so trước/sau ở hai trạng thái:

~~~text
Trước:
  K=2, buckets 0 và 1
  mỗi target có old_owner = hash(key) % 2

Sau:
  K=3, buckets 0, 1 và 2
  mỗi target có new_owner = hash(key) % 3
~~~

### Các câu cần trả lời

1. Có bao nhiêu targets đổi owner? Không mặc định chỉ targets của shard mới thay đổi.
2. Shards cũ có tiếp tục giữ **historical blocks** được truy vấn không?
3. Trong handoff có overlap hoặc gap scrape của target nào?
4. Remote backend có nhãn shard khác trên cùng raw series trong giai đoạn chuyển không?
5. Recording rules trên shard mới có đủ hai raw samples trong cửa sổ rate chưa?
6. Khi ngắt shard cũ, dashboard lịch sử có bị trống ở những ngày trước cutover không?
7. Rollback K=2 có làm các targets lại đổi owner và sinh gaps lần hai không?

### Kết quả cần nộp

~~~text
Target key | owner K=2 | owner K=3 | source scrape count | history readable? | ghi chú
...
~~~

**PASS lab E** khi báo cáo được ownership cũ/mới, có đường truy vấn dữ liệu lịch sử cũ và không che khoảng thiếu bằng <code>or vector(0)</code>.

## 43. Lab F — Đo imbalance thực thay vì chỉ đếm targets

Giả sử sau khi hash 200 targets vào hai shards:

| Chỉ tiêu | Shard 0 | Shard 1 |
|---|---:|---:|
| Active targets | 100 | 100 |
| Head series | 4.000.000 | 800.000 |
| Samples/s append | 90.000 | 18.000 |
| Scrape p99 | 7s | 0,4s |
| CPU | 90% | 25% |

Đếm targets cho thấy **cân bằng 50/50**, nhưng chi phí thật lệch **5× series và samples/s**. Nguyên nhân có thể là job JMX/histogram/cardinality cao hoặc một exporter response lớn lọt vào shard 0.

Kế hoạch xử lý hợp lý:

1. Xác định targets nóng bằng <code>scrape_samples_scraped</code> và scrape duration.
2. Kiểm tra Metric/Label design ở nguồn: raw user IDs, pod churn, buckets nhiều.
3. Chia riêng nhóm exporter nặng thành job/pool có quota riêng.
4. Chỉ tăng K hoặc thay hash key khi có đánh giá resharding/history/query.
5. Đo lại samples/s, head series, CPU và duration sau canary.

**PASS lab F** khi không kết luận cân bằng tải chỉ từ số targets, và biết cách ưu tiên giảm cardinality tại nguồn trước khi thêm Prometheus vô hạn.

## 44. Case study — Hai shards cùng scrape một tập targets

Một nhóm dùng hai cấu hình hashmod độc lập, nhưng khi copy file đã quên đổi <code>regex: "0"</code> thành <code>regex: "1"</code> ở shard thứ hai.

~~~yaml
# Sai: cả SHARD 0 lẫn SHARD 1 dùng rule này.
- action: hashmod
  source_labels: [job, __address__]
  modulus: 2
  target_label: __tmp_hashmod
- action: keep
  source_labels: [__tmp_hashmod]
  regex: "0"
~~~

Hệ quả:

- Cả hai instances scrape **cùng bucket 0**.
- Bucket 1 không có instance nào chịu trách nhiệm scrape; mất giám sát nửa targets trong mô hình lý tưởng.
- Nếu mỗi shard xuất external label khác nhau, backend có thể nhìn như hai bộ series khác nhau của bucket 0 và **đếm đôi**.
- <code>up</code> trên hai shards đều có thể bằng 1 cho những targets bucket 0, khiến người trực nhầm hệ thống khỏe.
- Một số dashboard local chỉ query bucket 0, còn data của bucket 1 **không tồn tại**, dù tổng số active scrapes có vẻ bình thường.

**Cách điều tra:** lấy <code>/api/v1/targets?state=active</code> của **cả hai instances**, so <code>__address__</code> và expected inventory; kiểm lại cùng modulus, hash key, separator, thứ tự relabel và regex keep. Không chỉ nhìn status <code>config reload successful</code> hay số targets bằng nhau.

**Khắc phục:** sửa shard 1 giữ bucket 1, validate config, rollout có kiểm soát và giám sát hết một vài scrape cycles. Các samples chưa từng scrape trong giai đoạn lỗi **không thể tự sinh trở lại** bằng cách sửa keep rule.

## 45. Case study — Global traffic giảm sau khi một shard mất kết nối

Một query layer đang đọc shards 0–3. Shard 2 mất mạng nhưng query UI vẫn trả HTTP 200 với **partial data**. Dashboard:

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

đột ngột giảm từ 10.000 còn 7.500 requests/s. Nhóm vận hành tưởng traffic giảm vì hệ thống backend lỗi hoặc vì chiến dịch kết thúc, nhưng thực tế khoảng 25% target set không còn được truy vấn.

### Quy trình xử lý

1. Kiểm tra dashboard/query API có trả **warning/partial response** không.
2. Kiểm StoreAPI/remote backend/Prometheus sources theo expected shard IDs, không chỉ nhìn query result.
3. So CPU/memory/TSDB health của Shard 2 và đường mạng tới query layer.
4. Đối chiếu HA replica B của shard 2: nếu còn hoạt động, query layer có route được không?
5. Nếu cả shard mất, kích hoạt incident về **monitoring coverage**, không chuyển missing series thành healthy 0.
6. Trong lúc điều tra, báo rõ dashboards/SLO đang **không đầy đủ dữ liệu**; các quyết định nghiệp vụ cần xem coverage.
7. Sau khi phục hồi, kiểm so sánh series count/samples/s, timestamps và alert status trước khi đóng incident.

**Bài học:** query trả con số không có nghĩa nó đủ nguồn; sharding tạo ra trách nhiệm phát hiện **thiếu partition** ở tầng global.

## 46. Case study — Scale down shards làm mất lịch sử dashboard

Từ <code>shards: 4</code>, đội vận hành giảm xuống <code>shards: 2</code> sau giờ thấp điểm và chỉ giữ hai StatefulSets mới. Dashboard Last 30d bỗng trống một phần dữ liệu của ngày cũ.

### Cơ chế

Các historical blocks của targets trước đó thuộc shard 2/3 **không được di chuyển tự động** sang shard 0/1. Nếu pods/PVC/StoreAPI của shards cũ bị gỡ mà không có object store/retention policy phù hợp, query layer không còn truy cập một phần lịch sử.

### Bài học và phục hồi

- Trước scale down, kiểm khả năng truy cập historical blocks từ tất cả old shards.
- Nếu dùng Operator phiên bản hỗ trợ, cân nhắc **retained shards policy** theo tài liệu chính thức; tính năng này có thể Beta và yêu cầu feature gate.
- Nếu có long-term object store, kiểm blocks đã được upload thành công và query layer tìm thấy chúng.
- Không mặc định PVC xóa rồi có thể khôi phục từ WAL; hãy thực hiện backup/restore theo runbook.
- Không tăng retention trên shards mới rồi kỳ vọng dữ liệu ở shards cũ xuất hiện.
- Nếu dữ liệu thật sự mất, nêu rõ phạm vi timestamp/series và ảnh hưởng SLO; phục hồi từ backup hoặc long-term source nếu có.

**Bài học:** shard count là **topology lưu trữ và query** chứ không chỉ tham số cân bằng CPU.

## 47. Runbook xử lý sai lệch query sau sharding

### Bước 1 — Xác định câu hỏi đang được trả lời

Một query <code>sum by(service)(...)</code> là **local**, **regional** hay **global**? Nó lấy dữ liệu từ datasource nào? Có HA dedup không? Không debug query label trước khi biết phạm vi data.

### Bước 2 — Kiểm inventory các shards và replicas

~~~text
Expected shards: 0,1,2,3
Expected replicas/shard: a,b
Expected sources: 8 Prometheus processes

Actual active sources: ...
Actual query-visible stores: ...
Actual errors/warnings: ...
~~~

Tập dữ liệu nào không được query? Những sources nào trả errors? Đối chiếu với bảng ownership targets.

### Bước 3 — Kiểm các nhãn định danh

Kiểm <code>cluster</code>, <code>region</code>, <code>shard</code>, <code>replica</code>, <code>job</code>, <code>instance</code> và việc external labels được thêm **sau local ingestion**. Tránh drop labels gây collision hoặc bị coi là HA duplicates.

### Bước 4 — Kiểm toán học truy vấn

- Counter: <code>rate</code> theo series trước <code>sum</code>.
- Error ratio: tổng error rates chia tổng request rates.
- Mean latency: tổng <code>_sum</code> rates chia tổng <code>_count</code> rates.
- Histogram quantile: tổng bucket rates/native histogram rồi tính quantile.
- Recorded rate: không gọi <code>rate()</code> lần hai.
- No data: không tự ép thành 0 để che thiếu shard.

### Bước 5 — Xem mốc rollout/reshard

Đã đổi <code>modulus</code>, key, region mapping hay cluster label gần đây? Một target chuyển shard có thể mất continuity ở một source local trong khi historical blocks còn ở shard cũ. Kiểm cutover UTC.

### Bước 6 — Kiểm performance/retention

CPU quá tải, scrape timeout, remote queue pending hoặc local retention size đều có thể khiến selected data không còn đầy đủ. So <code>scrape_samples_scraped</code>, head series, disk và query warnings.

### Bước 7 — Sửa một nguyên nhân mỗi lần

Khi có lỗi, không đồng thời đổi modulus, labels, relabel order, query dedup và <code>or vector(0)</code>. Chọn **một** giả thuyết có bằng chứng, thực hiện canary, đo trước/sau và giữ đường rollback.

### Bước 8 — Đóng sự cố bằng coverage evidence

Sự cố chỉ được đóng khi **expected targets/shards được truy vấn đầy đủ**, HA dedup đúng, recording/global alerts dùng đúng phạm vi, và historical horizon không bị thu hẹp ngoài dự kiến. CPU thấp hoặc một panel hiển thị số không đủ để kết luận PASS.

## 48. Bảng chẩn đoán nhanh

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra |
|---|---|---|
| Một shard có 90% CPU, shard kia 20% | Hash cân target count nhưng không cân scrape cost | Samples/target, exporter duration, hist buckets |
| Hai shards scrape cùng targets | Same keep regex hoặc khác hash key/order | Active targets intersection |
| Một nhóm targets không được scrape | Thiếu bucket keep, discovery khác hoặc relabel drop | Expected vs union active |
| Global requests/s thấp hơn local tổng thực | Thiếu shard hoặc query partial | Query-visible sources, warnings |
| Global requests/s gấp đôi | HA replicas chưa dedup hoặc shared target trên mọi shards | Replica labels/disable-sharding exceptions |
| Rate có spike quanh rollout | Target đổi shard, Counter resets hoặc duplicate window | Cutover timestamp, raw per-series |
| Global 5xx ratio khác cách tính đúng | Trung bình ratio shards không theo traffic | Tổng tử/tổng mẫu |
| Global p95 khác dự kiến | Trung bình shard p95 hoặc bucket/schema mismatch | Raw buckets/native histogram aggregation |
| Query <code>avg</code> quá cao | Trung bình averages không theo counts | Tổng sum/count |
| Alert global chỉ fire ở SG | Rule đang chạy local SG | Rule scope, datasource |
| Mất một Prometheus replica nhưng data vẫn đủ | HA còn replica khác | Query dedup, target coverage |
| Mất cả shard thì dữ liệu biến mất | Sharding không có HA fallback | Expected sources và monitoring độc lập |
| Sau scale down mất lịch sử | Old shard blocks không query được | Retained policy/object storage/backup |
| Scale K→K+1 tạo series churn | Modulus/hash assignment thay đổi | Old/new ownership, external labels |
| Query ở shard đơn lẻ trống | Target thuộc shard khác | Hash bucket ownership |
| Một target bị scrape K×R lần | <code>__tmp_disable_sharding</code> | Generated relabel configs/targets |
| Custom Operator sharding dồn một shard | <code>__tmp_hash</code> hằng hoặc key sai | SD metadata, distribution |
| Query labels thiếu <code>shard</code> local | Chỉ khai báo external_labels | Query tại backend/federation, không local |
| Remote write series collision | Drop shard/replica/cluster sai | write_relabel + backend HA config |
| Backend có data nhưng UI không cảnh báo partial | Query có partial-response policy | API warnings/sidecar health |
| Thêm shards nhưng WAL tăng tổng | HA replicas/extra rules/remote writer | Fleet total samples/s và queues |
| Target count đều nhưng bytes lệch | Heavy exporter/histograms/cardinality | Payload/network/TSDB metrics |

## 49. Bài tập tự đánh giá có đáp án

**1. Sharding khác HA replication ở đâu?**

**Đáp án:** sharding chia tập targets thành các partitions; HA replication tạo bản sao scrape cùng tập targets trong từng partition. Shard khác **không** tự dự phòng target của shard lỗi.

**2. Có 4 shards và 2 HA replicas mỗi shard, tổng số Prometheus processes là bao nhiêu?**

**Đáp án:** **8**, theo mô hình <code>K × R</code>.

**3. Một target bình thường trong mô hình trên được scrape mấy lần mỗi interval?**

**Đáp án:** **2 lần**, một lần từ mỗi HA replica của shard mà nó được phân.

**4. <code>hashmod</code> thao tác trên targets hay từng metric sample?**

**Đáp án:** trên **target labels trong target relabeling**, trước HTTP scrape; không tự chia sample set của một endpoint.

**5. Hash key và bucket được tính ra sao?**

**Đáp án:** nối các <code>source_labels</code> bằng separator, hash (MD5 trong triển khai Prometheus thông dụng), rồi <code>hash % modulus</code>.

**6. Khi <code>modulus: 4</code>, các giá trị shard bucket hợp lệ là gì?**

**Đáp án:** **0,1,2,3**.

**7. <code>modulus: 0</code> có hợp lệ với hashmod không?**

**Đáp án:** **không**, modulus phải là số nguyên dương.

**8. <code>source_labels</code> và <code>separator</code> có cần giống nhau trên tất cả shards không?**

**Đáp án:** **có** nếu muốn mỗi target được phân đúng một shard. Khác key đầu vào có thể gây overlap/gaps.

**9. Vì sao <code>__tmp_shard</code> thường không thấy trong raw local TSDB samples?**

**Đáp án:** đó là nhãn nội bộ tạm dùng cho relabeling; nhãn bắt đầu bằng <code>__</code> bị loại khỏi target labelset sau giai đoạn xử lý.

**10. Dùng <code>__address__</code> làm key có ổn định khi pod IP đổi không?**

**Đáp án:** không nhất thiết. Pod IP đổi làm key/hash bucket có thể đổi; nên xét metadata identity nếu muốn affinity ổn định hơn.

**11. Tăng <code>modulus</code> từ 4 sang 5 có chỉ đưa vài targets mới sang shard 4 không?**

**Đáp án:** không. Phần dư của **nhiều keys cũ** đổi, gây resharding.

**12. Hashmod có tự chia số samples/giây đều theo các shards không?**

**Đáp án:** không. Nó chia theo hash target key, không theo series count, scrape duration, bytes hoặc CPU.

**13. Vì sao chia jobs đôi khi dễ vận hành hơn hashmod?**

**Đáp án:** ownership rõ, tách policy/rule/scrape interval và failure domain theo chức năng; nhưng dễ tải lệch nếu một job rất lớn.

**14. Chia theo region có lợi ích nào ngoài cân bằng targets?**

**Đáp án:** giảm cross-region traffic, gần exporter, tách failure domain và data ownership; không đảm bảo region lớn nhẹ CPU.

**15. Nếu một region chứa 80% series, chỉ có một Prometheus cho region ấy đã đủ scale chưa?**

**Đáp án:** chưa chắc. Cần đo/đề xuất nhiều shards **trong region**, hoặc giảm cardinality/ingest.

**16. Prometheus Operator mặc định hash key nào cho ServiceMonitor/PodMonitor?**

**Đáp án:** thường là <code>__address__</code>, theo tài liệu Operator hiện hành; kiểm tra CRD/Operator version thật.

**17. Operator Probe resources thường shard theo key nào?**

**Đáp án:** <code>__param_target__</code> (đối tượng probe).

**18. Trong Operator, <code>__tmp_hash</code> có ý nghĩa gì?**

**Đáp án:** cung cấp **key để Operator tính shard assignment** khi được set trong target relabeling, không mặc định là bucket ID final.

**19. <code>__tmp_disable_sharding: "true"</code> làm gì?**

**Đáp án:** theo Operator docs, target được scrape **bởi mọi shards**, nên phải cân nhắc duplicate/cost và HA replicas.

**20. Topology-aware sharding luôn sẵn ở mọi Operator version không?**

**Đáp án:** không. Một số release coi là **Beta/feature gate**, cần kiểm tra version, CRD và zones.

**21. Query <code>sum(rate(http_requests_total[5m]))</code> trên shard 0 có đo toàn service không?**

**Đáp án:** chỉ khi mọi targets cần tính đều thuộc shard 0; thông thường nó chỉ phản ánh **tập con**.

**22. Cách xây một global query là gì?**

**Đáp án:** Thanos/compatible query layer đọc mọi shards, remote write vào backend tập trung hoặc federation selected recorded series; mỗi cách cần dedup/coverage riêng.

**23. Khi query toàn cục Counter, nên đặt <code>rate</code> trước hay sau <code>sum</code>?**

**Đáp án:** **<code>rate</code> trước <code>sum</code>**, để xử lý resets từng Counter series.

**24. Hai shards có error ratios 1% và 9%, có thể lấy trung bình 5% làm global ratio không?**

**Đáp án:** không, nếu traffic khác nhau. Cần cộng error rates rồi chia tổng request rates.

**25. Global mean latency tính thế nào từ histogram?**

**Đáp án:** <code>sum(rate(_sum[W])) / sum(rate(_count[W]))</code> với nhãn và phạm vi tương ứng, không trung bình đơn giản means của shards.

**26. Global p95 có thể lấy <code>avg(p95_shard)</code> không?**

**Đáp án:** không. Tổng hợp bucket rates/native histograms rồi mới gọi <code>histogram_quantile</code>.

**27. Một shard mất nhưng global query vẫn trả số, nên kết luận hệ thống vẫn đủ data không?**

**Đáp án:** không. Phải kiểm warnings/partial response và expected shard inventory.

**28. Dùng <code>or vector(0)</code> để “sửa” thiếu shard có đúng không?**

**Đáp án:** không; nó có thể che **No data** và tạo false healthy.

**29. Không dedup HA replicas có thể làm request/s sai thế nào?**

**Đáp án:** thường tăng gần theo số replicas nếu chúng scrape cùng targets và mọi copies được cộng. Phải dedup **cùng shard, cùng series**.

**30. Có thể dùng <code>max by(service)</code> để dedup mọi shard/replica không?**

**Đáp án:** không; max làm mất partial aggregates của shards khác, gây thiếu global total.

**31. Vì sao cần nhãn <code>shard</code> khi federation/remote write partial recording rules?**

**Đáp án:** giúp giữ provenance, ngăn collision giữa partial series từ các shards; vẫn cần dedup nhãn <code>replica</code> theo backend.

**32. Khai báo <code>external_labels.shard</code> có khiến local PromQL thấy nhãn ấy trên mọi raw metric không?**

**Đáp án:** không. External labels thường thêm khi trao đổi bên ngoài; local TSDB vẫn giữ labels gốc.

**33. Sau scale từ 2 lên 3 shards, lịch sử cũ có tự được chuyển tới shard mới không?**

**Đáp án:** **không**. Old TSDB/object store vẫn chứa các blocks cũ; query layer phải đọc đúng nguồn.

**34. Trong handoff, cùng một target được hai shards scrape vài giây có ảnh hưởng gì?**

**Đáp án:** có thể tạo overlapping samples và double-count khi query không phân biệt/khử trùng đúng; cần theo dõi mốc cutover và số target owners.

**35. Ba bất biến quan trọng nhất khi kiểm phân vùng là gì?**

**Đáp án:** **union** các shards bằng inventory expected; **intersection** các shards bình thường rỗng; các **replicas trong cùng shard** có target set giống nhau.

**36. Nếu target count hai shards bằng nhau nhưng head series chênh năm lần, có phải sharding cân bằng?**

**Đáp án:** chưa. Cần đo samples/s, scrape latency, CPU/memory/disk và nguyên nhân series/cardiinality, không chỉ số targets.

**37. Local alert của shard SG có thể tự đại diện global error ratio không?**

**Đáp án:** không nếu service có traffic ở nhiều shards/regions; cần global ruler/query hoặc phân biệt rõ scope=region.

**38. Khi một shard hoàn toàn down, ai nên phát hiện?**

**Đáp án:** hệ thống quan sát độc lập/query layer kiểm expected sources hoặc lớp monitoring ngoài failure domain của shard, không trông chờ shard down tự gửi alert.

**39. Vì sao giảm số shards có nguy cơ làm mất dashboard lịch sử?**

**Đáp án:** shard bị scale down có thể không còn queryable, trong khi các historical blocks chưa được tự copy tới shards mới.

**40. Khi bắt đầu sharding, việc cần làm trước khi sửa YAML là gì?**

**Đáp án:** đo baseline và inventory, đặt target ownership/HA/query contracts, tính budget, xác minh backup/historical path và có canary/rollback.

## 50. Checklist nghiệm thu sharding, HA và truy vấn

| Nhóm | Câu hỏi / bằng chứng cần có |
|---|---|
| **Scope** | Đã xác định rõ local, regional hay global query cho từng dashboard/alert? |
| **Inventory** | Có expected list tất cả targets/jobs/regions và owner? |
| **Sharding method** | Job, region hoặc hashmod có lý do về capacity/network/failure domain? |
| **Shard count** | K được chọn từ samples/s, head series, scrape duration, CPU/disk, không chỉ target count? |
| **Hash key** | <code>source_labels</code>, separator, modulus giống nhau qua shards; key đủ ổn định? |
| **Coverage** | Union active targets bằng expected list; intersection giữa shards rỗng trừ exceptions? |
| **Replicas** | Tất cả replicas của một shard có cùng target set? |
| **HA fault domain** | Replicas có hạ tầng, volumes và failure domains độc lập phù hợp? |
| **Operator** | CRD/version hỗ trợ <code>shards</code>, <code>replicas</code>, topology/retention nếu dùng? |
| **Operator override** | <code>__tmp_hash</code> là key, <code>__tmp_disable_sharding</code> chỉ cho exceptions? |
| **Identity** | Cluster/region/shard/replica labels nhất quán tại global query/backend? |
| **Dedup** | Chỉ dedup HA replicas **trong cùng shard**, không bỏ dữ liệu shard khác? |
| **Missing shard** | Query cảnh báo partial/không đầy đủ, SLO không coi missing thành 0? |
| **Counter** | <code>rate</code> theo raw series trước <code>sum</code>; có tính cutover/reset? |
| **Error ratio** | Tổng numerator rates chia tổng denominator rates đúng labels/window? |
| **Average** | Tổng <code>_sum</code> chia tổng <code>_count</code>, không avg của averages? |
| **P95** | Tổng histogram buckets/native hist của mọi shard rồi mới tính quantile? |
| **Recording** | Local partial values có shard provenance và global rollup đúng? |
| **Alerting** | Local/global rules và Alertmanager dedup được phân định rõ? |
| **Historical data** | Old shard TSDB/object store còn truy vấn được sau resize/scale down? |
| **Cutover** | Có mốc UTC, kế hoạch overlap/gaps và kiểm historical discontinuity? |
| **Network** | Cross-zone/region scrape traffic nằm trong budget/security? |
| **Cardinality** | Histogram buckets/churn/dynamic labels và head được đo từng shard? |
| **Remote Write** | Có HA semantics/queue/lag phù hợp nếu dùng backend tập trung? |
| **Readback** | <code>/api/v1/targets</code>, config, self-metrics và global query có evidence? |
| **Canary** | Đã thử fail một replica, fail cả shard, resize và rollback trong sandbox? |
| **Rollback** | Config cũ, đường đọc dữ liệu old/new blocks, owner và trigger rõ ràng? |
| **Handover** | SLO/dashboards/capacity teams chấp nhận topology/giới hạn dữ liệu? |

Khi thiếu bằng chứng ở một mục trọng yếu, ghi **chưa nghiệm thu**, không lấy việc pods đều Running làm chứng minh dữ liệu toàn cục đúng.

## 51. Tài liệu tham khảo chính thức và đào sâu

Ưu tiên đọc tài liệu **đúng phiên bản Prometheus, Prometheus Operator và query backend đang chạy**, đặc biệt với các tính năng Operator Beta/feature gates:

- [Prometheus — Configuration and relabel_config](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): <code>relabel_configs</code>, <code>hashmod</code>, <code>modulus</code>, <code>source_labels</code>, internal labels, <code>external_labels</code>, scrape interval/timeout.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): <code>job/instance</code>, <code>up</code>, scrape metrics và định danh target.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): label matchers, range/instant selectors, lookback và staleness.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): <code>rate</code>, <code>histogram_quantile</code>, <code>histogram_avg</code> và native histogram.
- [Prometheus — Aggregation operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): <code>sum</code>, <code>avg</code>, <code>count</code>, label grouping.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): local partial aggregates, evaluation interval và recording names.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): phạm vi alert expression, <code>for</code> và nguy cơ thiếu dữ liệu.
- [Prometheus — Federation](https://prometheus.io/docs/prometheus/latest/federation/): hierarchical/cross-service federation, scrape selected current series.
- [Prometheus — Remote Write tuning](https://prometheus.io/docs/practices/remote_write/): queue/WAL, remote backend và chi phí ingestion.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): local TSDB/WAL/blocks/retention và historical data.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): <code>/api/v1/targets</code>, <code>/api/v1/status/config</code> và query APIs để readback.
- [Prometheus Operator — Sharding](https://prometheus-operator.dev/docs/platform/sharding/): <code>spec.shards × spec.replicas</code>, hash defaults, <code>__tmp_hash</code>, <code>__tmp_disable_sharding</code>, topology-aware Beta và retained shards policy.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/): kiểm CRD fields/version cụ thể, shardingStrategy, shards, replicas, ServiceMonitor/PodMonitor relabelings.
- [Thanos — Querier](https://thanos.io/tip/components/query.md/): global query, StoreAPI, replica dedup và partial-response modes; kiểm tài liệu phù hợp Thanos release.
- [Thanos — Sidecar](https://thanos.io/tip/components/sidecar.md/): kết nối Prometheus local TSDB với global query/storage, external labels.
- [PromLabs — Hashing and sharding on label values](https://training.promlabs.com/training/relabeling/writing-relabeling-rules/hashing-and-sharding-on-label-values/): ví dụ hashmod/keep và cách tính bucket qua MD5/modulus.
- [Grafana Labs — Relabeling và hashmod](https://grafana.com/blog/how-relabeling-in-prometheus-works/): minh họa cách nhãn tạm, hash và target-level filtering hoạt động.

Không có lệnh thay đổi Prometheus CRD, relabeling, remote storage hoặc production nào được chạy khi tạo bài. Các hostname <code>SHARD0_HOST</code>, <code>demo-a:9100</code>, tỷ lệ lỗi và số series trong bài chỉ là fixtures minh họa.

## 52. Kết luận

**Chia targets theo job** giúp ownership rõ và quản lý nhóm ứng dụng; **chia theo vùng** tôn trọng network/failure domain; **<code>hashmod</code>** phân một tập targets lớn bằng hash key và modulus, kết hợp keep rule tại từng shard. Ba cách có thể phối hợp, nhưng mỗi cách đánh đổi giữa tải lệch, label identity, chi phí vận hành và tính ổn định khi targets đổi địa chỉ. Hash target không tự chia nhỏ exporter quá nặng hoặc sửa cardinality nhãn động.

Điểm cốt lõi: **sharding và HA là hai chiều khác nhau**. Sharding phân một target vào một tập con; HA replication scrape cùng targets trên nhiều replicas của tập con đó. Với Prometheus Operator, số pods theo <code>shards × replicas</code>, custom key có thể dùng <code>__tmp_hash</code> và một số targets có thể được scrape bởi mọi shard qua <code>__tmp_disable_sharding</code> nếu có lý do. HA replicas cần dedup theo đúng series **nhưng không được dedup bỏ các shards khác**.

Một local Prometheus chỉ thấy dữ liệu **của shard nó sở hữu**. Global SLO cần query layer/backend đọc đủ shards, xử lý HA duplicates và cảnh báo dữ liệu partial; các phép tính phải đúng: <code>rate</code> trước <code>sum</code>, error ratio từ **tổng tử/tổng mẫu**, mean từ sum/count và p95 từ **histogram buckets/native histogram được tổng hợp**. Đặt global alert tại một shard riêng lẻ sẽ cho kết quả sai phạm vi.

Cuối cùng, thay số shards là **thay đổi topology và đường truy vấn lịch sử**, không chỉ thêm CPU. Đổi modulus có thể phân lại nhiều targets, tạo overlap/gaps và tách continuity; historical blocks ở shards cũ **không được chuyển tự động**. Hãy giữ đường query tới lịch sử, đo samples/series/CPU thực, kiểm inventory union/intersection, canary failover/reshard và chuẩn bị rollback trước rollout. Một topology thành công không chỉ có pods khỏe: nó phải **giữ đầy đủ telemetry, tránh đếm đôi, truy vấn đúng và phục hồi được khi lỗi một thành phần**.
