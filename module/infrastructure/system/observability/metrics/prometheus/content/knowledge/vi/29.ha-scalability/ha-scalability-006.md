# Phân biệt nhân bản để dự phòng với chia đích để phân tải

## 1. Bài toán: thêm hai Prometheus nhưng vì sao tải không giảm?

Một nhóm vận hành Prometheus thu thập metrics của 400 targets. Prometheus hiện tại quản lý khoảng 600.000 active series, phải đánh giá recording/alerting rules, phục vụ dashboard Grafana và ghi vào local TSDB. Khi CPU/RAM tăng, họ tạo một Prometheus thứ hai với **cùng scrape configuration** và ngạc nhiên vì **mỗi máy vẫn scrape cả 400 targets**. Tổng request tới exporters tăng gần gấp đôi; vấn đề ingestion trên từng máy **không hề được chia đôi**.

Trong một sự cố khác, nhóm chia 400 targets thành hai tập, Prometheus A scrape 200 và Prometheus B scrape 200. Tải trên từng máy giảm; nhưng khi B chết, **toàn bộ 200 targets của B mất đường thu thập**. Họ đã **chia tải**, chưa tạo **dự phòng**.

Hai hành động trông giống nhau — “thêm Prometheus” — thực chất phục vụ **hai mục tiêu khác nhau**:

- **Nhân bản để dự phòng (HA replication):** từ hai hay nhiều Prometheus **độc lập** thu thập **cùng tập targets**; một instance lỗi, instance khác vẫn có dữ liệu của cùng tập đó.
- **Chia đích để phân tải (target sharding):** phân chia toàn bộ tập targets thành các **tập con khác nhau**; mỗi Prometheus xử lý một phần ingestion, giúp giảm series/CPU/RAM/WAL trên một process.

Một kiến trúc vừa muốn xử lý nhiều targets vừa cần chống mất instance thường kết hợp **mỗi shard có ít nhất hai HA replicas**. Tuy nhiên cần thiết kế đúng đường query, rules, Alertmanager, nhãn nguồn và capacity dự phòng.

Bài thuộc chương **HA và mở rộng**, module `OBSERVABILITY_METRICS_PROMETHEUS`. Kiến thức được kết nối với scrape/discovery/relabeling, time-series identity, PromQL, recording/alerting rules, local TSDB, federation/remote storage, Grafana, cardinality và vận hành.

**Sau bài, người học có thể:**

1. Diễn giải chính xác HA replication khác target sharding như thế nào.
2. Tính số Prometheus và chi phí scrape/ingestion của topology \(S\) shards × \(R\) replicas.
3. Xác định phạm vi lỗi và mức độ mất dữ liệu khi một instance, một shard hoặc cả một fault domain bị sự cố.
4. Thiết kế target ownership theo tĩnh, service discovery, target relabeling hoặc hashmod.
5. Hiểu `cluster`/`shard`/`replica` trong `external_labels` và ảnh hưởng lên series identity.
6. Phân biệt **HA dedup trong query layer** với **Alertmanager dedup của notifications**.
7. Tránh gộp hai replicas thành tổng traffic gấp đôi hoặc thiếu một shard mà báo SLI tốt giả tạo.
8. Bố trí recording/alerting rules theo phạm vi local shard và global query tier.
9. Thực hành lab có **hai exporters, bốn Prometheus địa phương và một Prometheus global**.
10. Lập kế hoạch migration, failover testing, capacity headroom và runbook vận hành.

## 2. Ba hình thức mở rộng dễ bị nhầm

### 2.1. Một Prometheus đơn

~~~mermaid
flowchart LR
    T["400 targets"] --> P["Prometheus P0"]
    P --> TS[("TSDB P0")]
    TS --> G["Grafana / alerts"]
~~~

Mọi targets phụ thuộc P0. Đơn giản và dễ điều hành, nhưng:

- Một instance lỗi có thể làm ngừng scrape/đánh giá rules trên toàn bộ tập targets.
- Head cardinality, WAL, compaction và query working set tập trung vào một process/volume.
- Khi muốn tăng công suất, có thể **scale up** CPU/RAM/IOPS nhưng vẫn có một failure domain nếu không thêm HA.

### 2.2. Hai HA replicas: cùng dữ liệu

~~~mermaid
flowchart TB
    T["400 targets"] --> A["Prometheus A (replica=a)"]
    T --> B["Prometheus B (replica=b)"]
    A --> VA[("TSDB A")]
    B --> VB[("TSDB B")]
    VA --> Q["Query / HA dedup theo backend"]
    VB --> Q
~~~

**Mỗi replica vẫn phải scrape 400 targets.** Replicas có local TSDB riêng và nên chạy trên các fault domains độc lập. Khi A chết, B vẫn đang scrape — **nếu** B thực sự có khả năng truy cập exporter và không cùng gặp sự cố chung.

HA không làm hai processes cùng ghi một WAL hoặc một thư mục `/prometheus`. Chia chung một filesystem writable **không phải HA** và có nguy cơ phá hỏng TSDB.

### 2.3. Hai shards: mỗi máy một phần dữ liệu

~~~mermaid
flowchart TB
    T["400 targets"] --> PART["Chia ownership / partition"]
    PART -->|"200 targets"| S0["Prometheus shard 0"]
    PART -->|"200 targets"| S1["Prometheus shard 1"]
    S0 --> V0[("TSDB shard 0")]
    S1 --> V1[("TSDB shard 1")]
    V0 --> Q["Global query / federation / remote backend"]
    V1 --> Q
~~~

Mỗi shard có thể cần xử lý ít targets và series hơn. Nhưng:

- Nếu shard 0 chết, **200 targets của shard 0 bị mất đường thu thập** nếu chưa có HA replica.
- Truy vấn trên shard 1 chỉ thấy **tập con dữ liệu**, không phải toàn hệ thống.
- Muốn tổng hợp tất cả targets, cần query layer/aggregation có thể nhìn đủ shards.

### 2.4. Bảng so sánh trực tiếp

| Tiêu chí | HA replication | Target sharding |
| --- | --- | --- |
| **Mục tiêu** | Availability, chống mất một instance | Capacity/scale-out ingestion, giảm tải từng instance |
| **Tập targets** | Các replicas của một shard **trùng nhau** | Các shards **khác nhau**, thường mong muốn disjoint |
| **Samples/series trên từng Prometheus** | Xấp xỉ bằng một bản gốc cho cùng dataset | Xấp xỉ bằng phần được phân công, phụ thuộc phân bố |
| **Tổng tải exporters** | **Tăng** vì được scrape bởi nhiều replicas | Không bắt buộc tăng nếu mỗi target có đúng một owner |
| **Tổng CPU/disk ingest toàn hệ thống** | Tăng theo số replicas | Không tự giảm tổng ingestion, cộng overhead vận hành |
| **Nếu một instance lỗi** | Replica khác có thể tiếp tục cùng tập targets | Tập targets của shard lỗi mất scrape nếu không có dự phòng |
| **Đường query** | Cần dedup khi kết hợp replicas | Cần fan-out/aggregation để lấy đầy đủ shards |
| **Alerting** | Cần xử lý duplicate notifications | Cần scope rules đúng theo shard/global |
| **Dữ liệu lịch sử** | Mỗi replica có local history riêng | Mỗi shard có local history của tập targets riêng |
| **Có thể kết hợp?** | Có | Có |

**Thông điệp chính:** *Thêm một bản sao giống hệt* giúp dự phòng nhưng **không phân tải**. *Chia đôi targets* giúp phân tải nhưng **không tự tạo dự phòng**.

## 3. Nhìn ở mức time series và local TSDB

### 3.1. Một target được hai replicas scrape

Service `api-a` có Counter:

~~~text
http_requests_total{
  job="checkout-api",
  instance="api-a:8000",
  method="GET",
  status="200"
} 42000
~~~

Hai Prometheus A/B scrape mục tiêu đó mỗi 15 giây. Chúng lưu dữ liệu:

~~~text
TSDB A: metric labels như trên; samples tại t=0,15,30,... (với lệch pha thực)
TSDB B: metric labels như trên; samples tại t=2,17,32,... (với lệch pha thực)
~~~

**Mỗi replica có một bản time series độc lập**, timestamps có thể khác, Counter values cũng có thể khác nhẹ do thời điểm scrape. Không cần hai replicas lấy samples ở đúng từng mili giây để HA có ích. Nhưng khi tổng hợp query mà không dedup, việc đếm hai replicas sẽ tạo **hai bản quan sát cùng một tải nghiệp vụ**.

### 3.2. Hai shards chia targets

~~~text
Shard 0: api-a, api-c, api-e
Shard 1: api-b, api-d, api-f
~~~

Khi chạy query tại shard 0:

~~~promql
sum(rate(http_requests_total{job="checkout-api"}[5m]))
~~~

kết quả là **RPS của api-a, api-c, api-e**, không phải tổng của cả sáu instances. Nếu dùng nó làm SLO toàn cluster mà quên shard 1, kết quả sai nhưng PromQL vẫn có thể trả giá trị hợp lệ.

### 3.3. Local labels và external labels

Đặt trên Prometheus `shard0-a`:

~~~yaml
global:
  external_labels:
    cluster: prod-east
    shard: "0"
    replica: a
~~~

`cluster` chỉ cụm; `shard` chỉ tập target ownership; `replica` phân biệt bản sao của **cùng shard**.

Lưu ý `global.external_labels` thường được đưa vào dữ liệu **khi tương tác với bên ngoài** như federation, remote write hoặc alerting, chứ không nhất thiết làm local raw series trong TSDB có các nhãn ấy. Khi query chính Prometheus `shard0-a`, một series ứng dụng có thể **không hiện `replica`**; khi gửi dữ liệu ra query tier, các nhãn ấy có thể xuất hiện. Luôn kiểm tra đường dữ liệu thực trước khi viết selectors.

### 3.4. Replica identity vừa hữu ích vừa nguy hiểm

Khi query layer thấy:

~~~text
http_requests_total{cluster="prod-east",shard="0",replica="a",instance="api-a:8000"}
http_requests_total{cluster="prod-east",shard="0",replica="b",instance="api-a:8000"}
~~~

nó có thể biết hai bản này thuộc **cùng logical data source**. Nhưng nếu chạy:

~~~promql
sum without (replica) (
  rate(http_requests_total{cluster="prod-east"}[5m])
)
~~~

PromQL **cộng hai tốc độ**, thường gần gấp đôi traffic thật; `without(replica)` chỉ loại label khỏi **grouping key**, không phải phép HA dedup.

Tầng query có hỗ trợ HA dedup phải được cấu hình rõ **label nào phân biệt replicas** và **những labels còn lại định danh cùng nguồn**. Prometheus độc lập không tự hình thành một tầng dedup toàn cụm chỉ vì có external label `replica`.

### 3.5. Tại sao không dùng chung TSDB giữa replicas?

TSDB local quản lý Head, WAL, chunks, block compaction, retention và locks. Hai Prometheus đồng thời mở **cùng một thư mục dữ liệu writable** không phải mô hình replication được hỗ trợ. Phương án an toàn:

~~~text
Prometheus shard0-a → volume shard0-a riêng
Prometheus shard0-b → volume shard0-b riêng
Prometheus shard1-a → volume shard1-a riêng
Prometheus shard1-b → volume shard1-b riêng
~~~

Chúng cùng scrape source datasets tương ứng, nhưng **không chia filesystem ghi dữ liệu**. Các công cụ snapshot/backup/remote storage có semantics khác và không thay thế yêu cầu này.

## 4. Nhân bản HA: thiết kế đúng để chống lỗi

### 4.1. Điều kiện tối thiểu của một cặp HA

Để A/B thực sự là dự phòng:

1. **Scrape dataset giống nhau**: cùng service discovery, target filters, metric relabeling và label contracts cho ứng dụng.
2. **Process độc lập**: không chung local TSDB, không đẩy một process làm slave passive không scrape.
3. **Fault domains phù hợp**: khác node/availability zone khi mục tiêu chịu lỗi một node/AZ.
4. **Capacity độc lập**: một replica còn lại phải đủ tài nguyên để scrape/query/rule workload của nó khi bạn mất replica kia.
5. **Data paths được quan sát**: nhận biết instance nào mất, không chỉ thấy một replica còn query được.
6. **Alerting/query topology rõ**: HA notifications dedup khác với metrics query dedup.

Hai replicas đặt cùng một host, cùng volume, cùng NIC hoặc cùng AZ có thể **không** chống được lỗi toàn bộ host/AZ. Từ “HA” không tự đảm bảo không mất metrics.

### 4.2. Active-active, không phải “standby không scrape”

Mô hình HA Prometheus phổ biến là **hai replicas cùng scrape**:

~~~text
Exporter /metrics ← scrape ← Prometheus A
                 ← scrape ← Prometheus B
~~~

Nếu A chết, B không cần nhận lệnh để bắt đầu scrape: B vốn đã scrape. Đây là lý do HA có thể giảm scrape gaps khi mất instance, nhưng phải chi trả thêm:

- HTTP scrape requests tới exporters và network.
- CPU/Head/WAL/chunks/storage ở **mỗi** replica.
- Remote-write egress hoặc query/federation input khi đưa cả hai replicas vào tầng tổng hợp.
- Sự phức tạp của rule evaluation và alert dedup.

**Đừng gọi hai replicas “chia tải” chỉ vì có hai Pod Prometheus.** Nếu cả hai chọn tất cả targets, mỗi pod vẫn có toàn bộ dữ liệu.

### 4.3. Giới hạn về HA và availability

HA không chống được mọi lỗi chung:

- Source exporter DOWN → cả hai replicas đều không có dữ liệu mới.
- Network policy/DNS chung sai → cả hai có thể mất scrape cùng lúc.
- Cấu hình relabeling sai được deploy đồng loạt → cả hai cùng bỏ targets.
- Alertmanager/remote receiver chung lỗi → đường notifications/query có thể vẫn hỏng.
- Data schema/cardinality explosion → cả hai cùng OOM dù là HA.

Do đó cần test **common-mode failures**, cấu hình canary, quản lý thay đổi và monitoring bên ngoài.

### 4.4. Alertmanager chỉ dedup được alerts cùng identity

Hai Prometheus HA replicas có thể tự chạy **cùng alerting rules** và gửi alerts đến Alertmanager. Để tránh duplicate notifications, Alertmanager thường dedup theo alert label sets/fingerprint. Nếu `external_labels.replica` khác nhau và được đưa vào outgoing alert labels, hai alert có thể **không cùng identity**.

Một mẫu cấu hình có chủ đích ở các replicas:

~~~yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: replica
  alertmanagers:
    - static_configs:
        - targets:
            - "alertmanager-a:9093"
            - "alertmanager-b:9093"
~~~

Ý nghĩa: **chỉ đối với alert gửi ra**, bỏ nhãn `replica` để cùng alert logic có thể cùng label fingerprint. Mọi nhãn khác dùng phân biệt `cluster`/`shard`/`service` nên giữ theo thiết kế. Cấu hình này **không xóa replica label khỏi remote write samples** hoặc tự dedup PromQL query.

Đây là skeleton, cần kiểm tra alert rule labels, external labels, Alertmanager HA routing/grouping và scrape target reality. Nếu hai replicas đánh giá rules khác population hoặc labels còn khác nhau, chúng vẫn có thể gửi alerts khác identity dù đã bỏ `replica`.

### 4.5. Dedup notifications không làm hết data double count

| Vấn đề | Công cụ/cơ chế |
| --- | --- |
| Hai alert instances giống nhau sinh hai notifications | Alertmanager grouping/dedup, đồng nhất alert labels sau alert relabel |
| Hai HA metrics series cùng một Counter làm `sum(rate)` tăng gấp đôi | Query layer/backend có HA dedup hoặc chọn đúng replica |
| Một shard mất hoàn toàn và SLO chỉ tính trên shard còn sống | Coverage/inventory checks, query toàn bộ shards, HA replicas mỗi shard |
| Một process chết làm mất scrape targets của nó | HA replication của **chính shard đó**, độc lập fault domain |

Đừng dùng từ “dedup” mà không nói dedup **mẫu dữ liệu** hay **notifications**.

## 5. Chia đích (target sharding): một owner cho mỗi target logic

### 5.1. Đơn vị phân chia hợp lý là gì?

Một Prometheus scrape target được nhận diện qua service discovery, `__address__`, scheme/metrics path và các labels sau relabeling. Để chia tải, cần một hàm hoặc quy tắc gán:

\[
\mathrm{owner}(t)\in\{0,\ldots,S-1\}
\]

với mỗi target logic \(t\) và \(S\) shards.

**Yêu cầu về tập targets:**

- **Coverage:** mọi expected target được gán ít nhất một shard.
- **Không chồng ngoài HA:** một target không nên được scrape bởi hai **shards khác nhau** do lỗi quy tắc partition.
- **Cùng kết quả trong HA pair:** hai replicas của shard 0 đều tính `owner(t)=0` cho cùng những targets.
- **Ổn định phù hợp:** khi targets tăng/giảm hoặc số shards thay đổi, dự đoán được chuyển dịch ownership.
- **Có thể quan sát:** kiểm chứng target count, samples/s, Head series và series churn theo shard.

“Mỗi target đúng một shard” **không có nghĩa chỉ một Prometheus process scrape target** nếu shard có hai HA replicas; khi ấy **hai replicas của cùng một shard** đều scrape target.

### 5.2. Cách 1: phân công tường minh bằng nhãn target

Với bốn targets:

~~~yaml
scrape_configs:
  - job_name: demo-app
    static_configs:
      - targets: ["app-a:8000", "app-b:8000"]
        labels:
          owner_shard: "0"
      - targets: ["app-c:8000", "app-d:8000"]
        labels:
          owner_shard: "1"
    relabel_configs:
      - source_labels: [owner_shard]
        regex: "0"
        action: keep
      - action: labeldrop
        regex: owner_shard
~~~

Đây là config dùng ở **shard 0**. Shard 1 dùng cùng danh sách/discovery nhưng thay `regex: "1"`. Replicas A/B của cùng shard dùng **quy tắc keep giống nhau**.

Lưu ý:

- `owner_shard` là label target dùng để partition; `labeldrop` loại nó khỏi sample labels trước ingest nếu không cần cho identity.
- Nhãn chỉ dùng để phân hoạch vẫn có thể được giữ nếu data contract cần, nhưng không được gắn giá trị thay đổi theo lần scrape.
- Trong hệ thống động, nên dùng metadata từ discovery (team/service/namespace/shard assignment) thay danh sách tĩnh.
- Nếu đội khác thay `owner_shard` ở discovery, target có thể chuyển shard; cần quan sát cả target cũ/mới và rollback khi cần.

### 5.3. Cách 2: phân hoạch bằng `hashmod` trong target relabeling

Ví dụ cho **shard 0 trong hai shards**:

~~~yaml
scrape_configs:
  - job_name: demo-app
    # Service discovery hoặc static_configs phải cấp cùng universe targets
    # cho tất cả shards.
    static_configs:
      - targets:
          - app-a:8000
          - app-b:8000
          - app-c:8000
          - app-d:8000
    relabel_configs:
      - source_labels: [__address__]
        modulus: 2
        target_label: __tmp_shard
        action: hashmod
      - source_labels: [__tmp_shard]
        regex: "0"
        action: keep
~~~

Trên **shard 1** chỉ đổi `regex: "1"`. `hashmod` dựa trên hash các source labels, lấy modulo 2; `__tmp_shard` là nhãn tạm được Prometheus bỏ trước khi ingest như một metric label thông thường.

Ưu điểm: không phải gán thủ công từng target. Nhưng:

- **Không bảo đảm** hai target khác nhau sẽ vào hai shards khác nhau; có thể cùng rơi một bucket.
- Phân bố **số targets** chưa chắc cân bằng **samples/s, series cardinality, scrape duration hay network bytes**.
- Nếu danh tính `__address__` không ổn định do Pod IP đổi, target có thể chuyển shard.
- Đổi `modulus` từ 2 sang 3 có thể đổi ownership của **nhiều targets**; đây là một **migration**, không phải phép mở rộng không có tác dụng phụ.
- Không tự tạo HA replicas. Hai replicas cùng shard phải có modulus/label inputs/keep regex **đồng nhất**.

### 5.4. Hash trên địa chỉ hay logical identity?

Nếu địa chỉ IP/port thay đổi thường xuyên nhưng một workload có stable service identity, có thể cân nhắc hash trên những discovery labels đã chuẩn hóa. Ngược lại, hash trên duy nhất `service` có thể dồn tất cả targets của một service lớn vào cùng shard.

**Thiết kế tốt cần dữ liệu:** liệt kê targets, samples/s, scrape duration, active series và churn theo logical service; rồi chọn partition key/weights. Không chuyển toàn bộ một team có hàng triệu series vào một shard chỉ vì tên team cố định.

### 5.5. Partitioning khác label-based filtering ở query

Một shard dùng target `keep` đã **không scrape** các targets bị loại. Nó không có raw samples của chúng. Việc chạy:

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

trên shard 0 chỉ tính tập còn lại; query filter `{shard="1"}` không thể lấy dữ liệu của shard 1 từ TSDB shard 0. Tầng tổng hợp phải truy cập **nhiều nguồn** hoặc một backend đã chứa đủ dữ liệu.

### 5.6. Chia đều targets không đồng nghĩa chia đều tải

| Target | Samples/s | Active series |
| --- | ---: | ---: |
| `db-exporter` | 5.000 | 100.000 |
| `app-a` | 200 | 3.000 |
| `app-b` | 200 | 3.000 |
| `app-c` | 200 | 3.000 |

Hai shards mỗi shard “hai targets” có thể rất lệch nếu `db-exporter` được đặt chung một shard với app-a. Nên phân bố theo **series/cardinality, ingestion throughput, query/rules và disk I/O**, đồng thời giữ tính ổn định. Cardinality chưa chắc tỷ lệ tuyến tính với samples/s hoặc CPU; một target nhiều series nhưng interval dài có profile khác target có ít series scrape mỗi giây.

### 5.7. Shard scaling là thay ownership, không chỉ thêm máy

Khi tăng từ 2 lên 3 shards:

1. Ghi snapshot inventory, target count và samples/s theo owner hiện tại.
2. Chọn partitioning mới và dự báo target nào chuyển owner.
3. Tạo shards mới với volume/permissions/limits và HA nếu cần.
4. Kiểm tra cấu hình mới trên canary trước khi cắt traffic.
5. Thiết kế thời điểm cutover tránh **không target nào scrape** hoặc **các shards cùng scrape ngoài ý muốn**.
6. Xác minh source labels/recording rules/Alertmanager và query layer.
7. Đo coverage/double-count, không chỉ quan sát `up=1` của các pods mới.

Hai nguồn cùng scrape tạm trong migration có thể **có chủ đích** để bảo vệ coverage, nhưng phải cô lập label identities hoặc query/dedup để tránh tổng sai. Không tuyên bố “không hề mất dữ liệu” nếu chưa kiểm tra timestamps/gaps.

## 6. Ghép cả hai mục tiêu: \(S\) shards × \(R\) replicas

### 6.1. Topology 2 shards × 2 replicas

~~~mermaid
flowchart TB
    T["Tập targets toàn hệ thống"] --> OWN["Ownership partition"]
    OWN -->|"shard=0"| T0["Targets nhóm 0"]
    OWN -->|"shard=1"| T1["Targets nhóm 1"]
    T0 --> P0A["shard0-a"]
    T0 --> P0B["shard0-b"]
    T1 --> P1A["shard1-a"]
    T1 --> P1B["shard1-b"]
    P0A --> D0A[("TSDB 0a")]
    P0B --> D0B[("TSDB 0b")]
    P1A --> D1A[("TSDB 1a")]
    P1B --> D1B[("TSDB 1b")]
    D0A --> Q["HA-aware global query/backend"]
    D0B --> Q
    D1A --> Q
    D1B --> Q
    Q --> G["Grafana / global alerts"]
~~~

Mỗi target được gán **một shard**, nhưng được scrape bởi **R replicas của shard đó**. Trong topology 2×2 có **4 Prometheus processes và 4 TSDB volumes**.

| Component | Tập targets | Vai trò |
| --- | --- | --- |
| `shard0-a` | Nhóm 0 | Replica A của shard 0 |
| `shard0-b` | Nhóm 0 | Replica B của shard 0 |
| `shard1-a` | Nhóm 1 | Replica A của shard 1 |
| `shard1-b` | Nhóm 1 | Replica B của shard 1 |

Mỗi HA pair vẫn chạy song song; nếu `shard0-a` chết, `shard0-b` vẫn scrape nhóm 0. Nếu **cả `shard0-a` và `shard0-b` chết**, tập nhóm 0 bị mất đường thu thập. Shard 1 không tự tiếp quản nhóm 0 nếu không có **cơ chế tái phân công/failover** được thiết kế riêng.

### 6.2. Số processes

Với \(S\) shards, \(R\) replicas mỗi shard:

\[
N_\mathrm{Prometheus}=S\times R.
\]

Ví dụ 3 shards × 2 replicas = **6 Prometheus processes**. Nếu query tier chạy Prometheus riêng hoặc một backend khác, **không tính nó là shard scrape replica**.

### 6.3. Ingestion theo mỗi process và toàn hệ thống

Gọi \(I\) là số samples/giây từ targets nếu chỉ scrape **một lần**, không tính overhead. Khi chia đều:

\[
I_\mathrm{mỗi\ process}\approx\frac{I}{S},
\]

và do mỗi shard có \(R\) HA replicas:

\[
I_\mathrm{toàn\ bộ\ local\ TSDB}\approx R\times I.
\]

**Điều kiện:** tất cả targets scrape cùng cadence, phân bố sample load đều, không có lost/duplicate ngoài HA, và không tính self-scrape, recorded samples, query tier hoặc remote-write storage.

**Ví dụ:** \(I=80.000\) samples/s, \(S=4\), \(R=2\):

~~~text
8 Prometheus processes = 4 shards × 2 replicas
Mỗi process ingest ≈ 20.000 samples/s
Tổng append samples/s của 8 process ≈ 160.000 samples/s
Tổng raw source metric throughput (logic) vẫn ≈ 80.000 samples/s
~~~

Trong khi một Prometheus đơn ingest 80.000 samples/s, mỗi process mới chỉ ingest khoảng 1/4; **nhưng toàn hệ thống ghi hai bản vì HA**. Remote write từ mỗi replica có thể tạo additional egress và backend load nếu không có cơ chế HA dedup tại đích.

### 6.4. Scrape request rates

Với \(T\) targets, mỗi target scrape một lần mỗi \(s\) giây, \(R\) replicas:

\[
\mathrm{scrapes/s}_\mathrm{toàn\ hệ\ thống}
\approx\frac{T\times R}{s}.
\]

Ví dụ \(T=600\), \(s=15\), \(R=2\):

~~~text
40 scrapes/s cho một bản logic
80 scrapes/s khi chạy 2 HA replicas
~~~

Đổi \(S\) từ 2 sang 4 **không đổi tổng scrapes/s** nếu chỉ chia cùng tập targets; đổi \(R\) từ 1 sang 2 tăng tổng scrapes/s gần gấp đôi. Nếu scrape intervals khác nhau giữa jobs, phải tính theo từng job rồi cộng.

### 6.5. RAM/CPU và disk không tuyến tính hoàn toàn

Phần ingestion có thể chia theo \(1/S\) trên process, nhưng:

- Mỗi Prometheus có Go runtime, scrape/rule scheduler và một phần overhead nền.
- Query load có thể tập trung ở vài shards, hoặc fan-out chạy trên mọi replicas.
- Head series/series churn phân bố không đều, ảnh hưởng RAM và WAL metadata.
- TSDB block compaction, cache và restart/replay có profile phụ thuộc loại series.
- Recording rules trên từng shard có thể chạy nhiều lần, tạo additional series; global rules có query cost riêng.

Vì vậy không hứa “tăng shards gấp đôi là CPU/RAM mỗi máy giảm chính xác 50%”. Đo thực tế tại planned peak và reserve headroom.

### 6.6. Một công thức availability mang tính giả định

Giả sử xác suất một replica không sẵn sàng trong thời điểm quan sát là \(p\), lỗi giữa các replicas **hoàn toàn độc lập**, và mỗi shard có \(R\) replicas. Xác suất cả \(R\) replicas của một shard đều không sẵn sàng trong mô hình lý tưởng:

\[
P(\mathrm{shard\ down})=p^R.
\]

Nếu \(S\) shards cũng độc lập, xác suất tất cả shard groups có ít nhất một replica sống:

\[
P(\mathrm{full\ scrape\ coverage})=(1-p^R)^S.
\]

Ví dụ \(p=0{,}01\), \(S=3\), \(R=2\):

\[
(1-0{,}01^2)^3\approx99{,}97\%.
\]

**Không dùng con số này làm SLA thực tế.** DNS, exporter, network policies, chung AZ, cấu hình lỗi và storage backend có thể gây **correlated/common-mode failures**; hai replicas không độc lập tuyệt đối. Công thức chỉ cho thấy bản chất dự phòng theo số replicas, không thể thay fault-injection testing và SLO từ telemetry.

## 7. Phạm vi lỗi: phân biệt “mất replica” với “mất shard”

### 7.1. Bảng tình huống trong topology 2×2

| Sự cố | Tập targets còn ít nhất một replica scrape? | Nguy cơ còn lại |
| --- | --- | --- |
| `shard0-a` ngừng | Có: `shard0-b` | Query tier/dedup phải thấy bản B; cảnh báo không ngừng |
| `shard0-a` và `shard0-b` cùng ngừng | **Không** cho nhóm 0 | Mất nhóm targets 0; global SLO thiếu population |
| `shard1-a` ngừng | Có: `shard1-b` | Tải remote/query có thể đổi; alert routing cần ổn định |
| Source exporter của nhóm 1 chết | Cả A/B vẫn scrape nhưng `up=0` | HA Prometheus không phục hồi ứng dụng |
| Node/AZ chứa cả `shard0-a`/`shard0-b` mất | **Không** cho nhóm 0 | Đặt replicas cùng fault domain là rủi ro |
| Global query tier chết | Scrape ở shards vẫn tiếp tục | Dashboard/global rules hỏng nếu không có HA query tier |
| Alertmanager chung chết | Local Prometheus có thể còn đánh giá alerts | Notifications có thể không đến người trực |
| Discovery sai khiến một target không được gán shard | **Không** cho target đó | Cần inventory/target coverage checker độc lập |
| Cả hai replicas của một shard cùng OOM vì labels | **Không** cho shard đó | Lỗi tương quan, cần sửa instrumentation/cardinality |

### 7.2. Sống trên một replica khác với không gián đoạn dữ liệu

Nếu `shard0-a` lỗi, `shard0-b` đã scrape cùng targets, nhưng người dùng query có thể vẫn bị No data nếu datasource bị **pin cố định vào A**. Query tier cần fan-out/failover/dedup phù hợp hoặc Grafana datasource được cấu hình có cơ chế chuyển đổi.

HA chỉ có giá trị end-to-end khi đường **scrape → storage → query/alerts** được thiết kế đủ dự phòng. “Có hai pods Ready” không chứng minh Grafana và người trực còn truy cập dữ liệu.

### 7.3. Data gaps có thể vẫn xảy ra

Hai replicas có lịch scrape độc lập, clock skew và network paths khác nhau. Khi một replica ngừng, dữ liệu của replica còn lại có thể có lệch pha/cadence; query layer dedup/failover có thể hiển thị thay đổi ngắn hạn tùy implementation. Cần định nghĩa scrape coverage và query SLO theo dữ liệu có thực, không hứa zero gaps tuyệt đối.

### 7.4. Mất nguồn khác với giá trị 0

Nếu shard 1 ngừng và global query trả:

~~~promql
sum(rate(http_requests_total[5m]))
~~~

thì nó vẫn có thể trả một số dương từ shard 0. Không phải traffic thật giảm 50%; **population đo đã mất một phần**.

Để báo cáo SLO đúng, cần expected-source inventory, alert khi shard/replica không xuất hiện, kiểm tra completeness của numerator/denominator trước khi tính tổng và phân biệt “0 request” với “No data”.

## 8. Truy vấn dữ liệu sau khi sharding hoặc replication

### 8.1. Một Prometheus local không thấy tất cả shards

Trong topology 2×2, truy vấn `http_requests_total` tại `shard0-a` chỉ thấy targets nhóm 0; tại `shard1-a` chỉ thấy targets nhóm 1. Truy vấn local của một replica không phải query toàn cluster.

Với một Global Prometheus scrape federation từ mỗi shard/replica:

~~~yaml
scrape_configs:
  - job_name: federate-shards
    metrics_path: /federate
    honor_labels: true
    params:
      'match[]':
        - '{__name__=~"service:.*"}'
    static_configs:
      - targets:
          - shard0-a:9090
          - shard0-b:9090
          - shard1-a:9090
          - shard1-b:9090
~~~

Prometheus nguồn đưa `external_labels` (chẳng hạn `shard` và `replica`) vào federation output. `honor_labels: true` giữ source labels `job`/`instance` nếu chúng xung đột với labels target của Global. Global lưu **những samples được lựa chọn** ở cadence federation riêng.

Đây là cách **tập hợp dữ liệu**, nhưng **không tự dedup HA replicas**. Nếu giữ cả A và B, global query có cả hai bản series cho cùng target logic.

### 8.2. Đếm đôi khi dùng PromQL trực tiếp

Giả sử:

~~~text
shard0-a: RPS thực nhóm 0 ≈ 2
shard0-b: RPS thực nhóm 0 ≈ 2  (bản sao)
shard1-a: RPS thực nhóm 1 ≈ 4
shard1-b: RPS thực nhóm 1 ≈ 4  (bản sao)
~~~

Trên Global **chưa có HA dedup**:

~~~promql
sum(rate(demo_business_requests_total[2m]))
~~~

trả khoảng **12 RPS**, trong khi tổng traffic logic chỉ **6 RPS**. Đây là **đếm đôi HA**, không phải thước đo traffic đã thật sự tăng.

Trong lab mà cả replicas A đang khỏe, một phép đối chiếu có kiểm soát:

~~~promql
sum(
  rate(demo_business_requests_total{replica="a"}[2m])
)
~~~

trả gần **6 RPS**. Nhưng selector `{replica="a"}` **không tự chuyển sang B khi A chết**, vì vậy **không được dùng nó làm giải pháp HA query production**. Khi đã có dedup-aware query layer, dùng cấu hình dedup của chính backend đó để chọn/failover replicas.

### 8.3. Vì sao `max without(replica)` chỉ là xấp xỉ tùy tình huống?

Một số dashboards thử:

~~~promql
max without (replica) (
  rate(demo_business_requests_total[2m])
)
~~~

Với các series có labels khác `replica` giống nhau, biểu thức lấy **giá trị rate lớn nhất** trong các replicas, thay vì cộng hai. Trong dữ liệu ổn định, điều này có thể gần với một bản source. Nhưng nó **không phải HA dedup tổng quát**, vì:

- Giữa replicas có scrape jitter, Counter reset lệch, staleness và gaps.
- `max` có thể chọn bản khác nhau giữa timestamps, gây spike hoặc sai xu hướng.
- Khi metric Gauge hoặc Histogram có semantics khác, “lấy max” không tương đương chọn một stream nhất quán.
- Nếu có replica khác là nguồn logic độc lập nhưng thiếu label shard/cluster, có thể gộp **nhầm**.

Không đánh đồng phép aggregation PromQL với dedup theo replica identity/timestamps của hệ thống lưu trữ/query chuyên dụng.

### 8.4. Giữ đúng dữ liệu đầu vào của một SLI

Để đo tỷ lệ lỗi:

~~~promql
sum(rate(http_requests_total{status=~"5.."}[5m]))
/
sum(rate(http_requests_total[5m]))
~~~

Nếu cả hai replicas của mỗi shard bị tính hai lần **đều nhau**, tỷ lệ có thể trông vẫn gần đúng vì cả tử và mẫu đều nhân đôi. Nhưng không thể dựa vào sự may mắn đó:

- Một replica của shard 0 bị mất, shard 1 vẫn có hai → weights các nhóm khác nhau.
- Một replica bị scrape gaps, Counter resets hoặc missing series.
- Một shard bị mất hẳn → tỷ lệ chỉ tính những shards còn lại.
- Mỗi cluster có error ratio và request volume khác nhau; nhân đôi không đều làm kết quả sai.

Do đó phải **dedup hoặc chọn logic một bản cho mỗi nguồn** trước khi tính global SLI, rồi kiểm tra expected-source coverage.

### 8.5. Alert và recording metrics ở global cần đầy đủ population

Nếu một rule tạo:

~~~yaml
groups:
  - name: global-slo
    rules:
      - record: global:http_requests:rate5m
        expr: |
          sum(
            rate(http_requests_total[5m])
          )
~~~

trên Global federation chưa dedup, recorded metric sẽ chứa **tổng đã đếm đôi**. Query sau đó dù chọn `replica` hay chạy dedup ở một backend downstream **không sửa được giá trị aggregate đã bị tính sai**.

Đây là lý do chọn lớp query/recording có **HA-aware data view** trước khi tạo metric tổng hợp xuyên shard. Recording chỉ được thực hiện khi tập dữ liệu đã được chuẩn hóa.

### 8.6. Khi nào dùng federation, remote write hoặc query layer?

| Nhu cầu | Hướng phù hợp | Cần thận trọng |
| --- | --- | --- |
| Một ít KPI tổng hợp từ mỗi shard | Federation với `match[]` hẹp | Honor labels, replica double count, data resolution |
| Query raw metrics từ nhiều shards | Query layer có fan-out | Dedup và source availability; network/query cost |
| Nhiều cluster, retention dài | Remote write vào long-term backend chuyên dụng | Receiver quotas, backlog, HA dedup, chi phí storage |
| Chỉ truy vấn tại một shard khi incident | Trực tiếp local Prometheus của shard | Không thấy targets shard khác |
| Dashboard service-wide HA | Query layer HA-aware và coverage checks | Không trỏ cố định một replica |

**Federation không phải Thanos/Mimir/Cortex tự động**: scrape `/federate` chỉ chuyển các samples được chọn vào local TSDB của Global. Một layer federation đơn giản không tự xử lý HA query dedup.

## 9. Alerting và recording rules ở topology có nhiều shards/replicas

### 9.1. Quy tắc phân chia trách nhiệm

| Rule type | Chạy ở đâu? | Vì sao |
| --- | --- | --- |
| Alert exporter down theo target | Mỗi HA replica của shard sở hữu target | Phát hiện target DOWN; Alertmanager dedup notifications |
| Alert CPU/latency của một instance app | HA replicas của shard tương ứng | Dữ liệu local đủ để đánh giá per-target |
| Recording per-service trong một shard | Local shard, nếu scope được định nghĩa đúng | Giảm expensive queries ở global |
| SLO toàn cluster, bao gồm nhiều shards | Query/aggregation tier HA-aware | Cần dữ liệu đủ population và dedup |
| Alert một shard/replica biến mất | Monitoring **độc lập** có expected inventory | Shard đã chết không tự alert được về chính nó |
| Remote write queue lag | Sender/receiver monitoring thích hợp | Bảo vệ data freshness trên tầng query |

Một rule local:

~~~yaml
groups:
  - name: per-target-health
    interval: 30s
    rules:
      - alert: CheckoutTargetDown
        expr: up{job="demo-business"} == 0
        for: 2m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Target ứng dụng không được scrape thành công"
~~~

Có thể chạy cùng rule ở replicas A/B của một shard. Nếu một replica chết, replica còn lại vẫn đánh giá alert cho targets của shard đó. Nhưng Alertmanager phải nhận được notifications theo đường mạng của cả hai, và phải chuẩn hóa identity/labels thích hợp.

### 9.2. Không đặt global alert ở từng shard rồi giả định đầy đủ

Ví dụ mỗi shard chạy:

~~~promql
sum(rate(http_requests_total[5m]))
/
sum(rate(http_requests_total{status=~"5.."}[5m]))
~~~

Đây còn **đảo ngược tử/mẫu** so với error ratio mong muốn. Ngay khi sửa thành:

~~~promql
sum(rate(http_requests_total{status=~"5.."}[5m]))
/
sum(rate(http_requests_total[5m]))
~~~

thì trên shard 0 nó chỉ là **error ratio của shard 0**, không phải cả service nếu targets service phân bố nhiều shards. Dùng đúng numerator/denominator trên toàn population ở global query tier, và kiểm tra khi một shard vắng mặt.

### 9.3. Recording rule output có thể nhân nhiều lần

Giả sử `shard0-a` và `shard0-b` chạy cùng recording rule:

~~~yaml
groups:
  - name: service-rates
    rules:
      - record: shard:demo_business_requests:rate2m
        expr: |
          sum by (job) (
            rate(demo_business_requests_total[2m])
          )
~~~

Khi federation/remote write từ cả hai replicas, có hai versions của cùng metric logic (thường có `replica=a/b`). Nếu global `sum` cả hai, recorded series **vẫn bị đếm đôi**. Nên áp dụng HA-aware selection/dedup hoặc chỉ thu nhận một logical recording source có failover rõ. Không để mỗi replica tự đổi tên recording metric rồi cộng lại như metrics độc lập.

### 9.4. Alert identity, external labels và Alertmanager

Ví dụ một alert ở HA pair có labels:

~~~text
alertname="CheckoutTargetDown"
cluster="prod-east"
shard="0"
instance="api-a:8000"
replica="a"
~~~

Ở replica B chỉ khác `replica=b`. Nếu Alertmanager thấy cả hai bản như hai alert identities khác nhau, có thể có notifications trùng. Dùng `alert_relabel_configs` **chỉ loại label replica dành cho dedup alert**, theo security/routing contract và kiểm tra qua Alertmanager UI.

**Không xóa `shard` tùy tiện** khỏi alerts nếu các shards có thể có cùng `instance` names; ngược lại cũng không giữ `replica` vào fingerprint khi mong muốn thông báo duy nhất từ HA pair.

### 9.5. Alertmanager HA cũng khác Prometheus HA

Chạy nhiều Alertmanager instances tạo một lớp dự phòng **notification delivery**; nó không làm Prometheus scrape thêm targets, không chia Prometheus TSDB và không hợp nhất metrics. Phải cấu hình Alertmanager mesh/peers/receivers theo môi trường và test de-duplication/notifications, đặc biệt khi replicas gửi alerts cùng thời điểm.

### 9.6. Khi alerting mất dữ liệu đầu vào

Nếu một shard chết, một global alert SLO chạy trên những shards còn lại có thể vẫn **không firing**, vì tỷ lệ từ nhóm còn lại tốt. Vì vậy nên có **đường cảnh báo riêng về availability của Prometheus shards/replicas**:

- Theo dõi expected replica inventory từ nguồn độc lập.
- Theo dõi thành công scrape/federation/remote write của từng shard.
- Theo dõi data freshness của từng logical target group.
- Khi không đủ coverage, đánh dấu **No data / observability degraded**, không âm thầm xem là traffic=0 hoặc error ratio=0%.

Một hệ thống giám sát không thể chỉ dựa chính các rules đang chạy bên trong instance đã chết để thông báo instance ấy không còn hoạt động.

## 10. Lập capacity cho HA, sharding và query aggregation

### 10.1. Baseline cần đo trước khi thiết kế

Từ từng Prometheus:

~~~promql
# Active series trong Head.
prometheus_tsdb_head_series

# Samples append/giây.
rate(prometheus_tsdb_head_samples_appended_total[5m])

# Series identities mới/giây.
rate(prometheus_tsdb_head_series_created_total[5m])

# CPU cores dùng/giây của tiến trình.
rate(process_cpu_seconds_total[5m])

# RSS bytes.
process_resident_memory_bytes

# Scrape duration và size theo job/target.
scrape_duration_seconds
scrape_samples_scraped
~~~

Đọc thêm: rule evaluation duration/missed iterations, query range latency/QPS, WAL/compaction, disk free/IOPS và remote-write queue. Các self-metrics cụ thể có thể khác theo phiên bản; xác minh `/metrics` của instance đang chạy trước khi đưa vào alerts.

### 10.2. Một baseline số liệu minh họa

Giả sử ban đầu:

| Thông số một Prometheus đơn | Giá trị đo/giả định |
| --- | ---: |
| Targets | 800 |
| Samples/s | 60.000 |
| Active series | 1.200.000 |
| CPU ở giờ peak | 7,5 cores |
| RSS peak | 22 GiB |
| Local retention | 15 ngày |

Nếu chia **4 shards**, **2 HA replicas** mỗi shard, với phân bố lý tưởng cân bằng:

| Thông số | Mỗi process (ước lượng) | Toàn hệ thống |
| --- | ---: | ---: |
| Prometheus processes | — | **8** |
| Targets/process | 200 | **1.600 lượt target membership qua hai replicas** |
| Samples/s | 15.000 | **120.000 samples/s được ghi qua các process** |
| Active Head series | 300.000 | **2.400.000 copies series** |
| CPU peak | **Không suy chính xác** từ 7,5/4 | Có overhead mỗi process và rule/query riêng |
| RSS peak | **Không suy chính xác** từ 22/4 | Head + runtime/query/page-cache mỗi process |
| Retention | 15 ngày ở từng volume nếu yêu cầu | Dữ liệu được sao chép theo HA pairs |

Hệ thống có 800 targets logic, nhưng vì mỗi target được hai replicas scrape, tổng target membership across processes là khoảng 1.600. Con số “toàn hệ thống 2,4 triệu copies series” là phép tính **đếm qua các TSDB khác nhau**, không phải 2,4 triệu metric identities khác nhau sau dedup.

### 10.3. Tránh phép chia sai về RAM/CPU

Không dự báo “22 GiB / 4 = 5,5 GiB RAM” rồi đặt 6 GiB limit cho mỗi process. Runtime, Go heap/GC, Head indices, mmap page cache, queries/recording rules, remote write buffers và uneven cardinality làm chi phí không tuyến tính.

Cần thử load đại diện theo từng shard **khi cả replicas hoạt động**, và khi một replica chết thì query traffic/alert routing có chuyển vào bản còn lại làm resource pressure tăng không. RTO/WAL replay trên một shard cũng cần được thử.

### 10.4. Disk và network cần nhân đúng thành phần

Với \(R=2\), mỗi target thường nhận hai scrape HTTP requests cho cùng cadence. Local TSDB storage samples (trước compression/retention) của các HA replicas gần gấp hai tổng dataset logic.

Remote-write egress có thể cũng gấp hai nếu **cả hai replicas** gửi lên backend; backend có khả năng HA dedup/ingest dedup hay không tùy sản phẩm/cấu hình. Không giả định remote_write từ cả hai replicas luôn được tính một lần vào billing/storage.

Query layer có thể fan-out tới \(S\times R\) backends khi cần global raw query; query results có thể được dedup theo replica labels nếu backend hỗ trợ. Tính năng này có chi phí CPU/memory/network riêng, không miễn phí.

### 10.5. Bốn kịch bản stress/failure cần kiểm chứng

1. **Baseline:** mọi shards/replicas chạy đủ, đo Head/RSS/CPU/IOPS/network và query SLO.
2. **Peak/growth:** samples/s, series churn, query QPS tăng theo forecast; xác minh không missed rules/scrapes.
3. **Single replica loss:** dừng `shard0-a`, xác minh B tiếp tục scrape và global query/alerts chuyển đường đúng.
4. **Full shard outage:** dừng A/B của shard 0, xác minh hệ thống **báo degraded coverage** thay vì báo SLO giả tốt.

Nếu cần, thêm **AZ failure** hoặc **remote storage outage** để kiểm tra correlated failures. Không chạy stress cực đoan, gây lỗi storage hoặc tạo nhãn vô hạn trên production.

### 10.6. Ngưỡng cần scale-out là ngưỡng hiệu năng đo được

Sharding đáng cân nhắc khi:

- One-process Head series/churn/CPU/RAM đã vượt benchmark ở planned peak sau khi tối ưu metric labels và queries.
- WAL/compaction/volume IOPS và restart/replay RTO trên một TSDB quá lớn.
- Cần failure isolation giữa nhóm services hoặc clusters.
- CPU query không thể cách ly bằng query tier/limits dù ingestion còn đủ.
- Kế hoạch growth vượt headroom trong lead time nâng công suất.

Nhưng nếu vấn đề duy nhất là **mất một Prometheus process gây gián đoạn**, hãy xét **HA replication** trước; tăng số shards đơn thuần chỉ làm nhiều partitions dễ mất dữ liệu nếu không dự phòng.

Các tỷ lệ CPU 70–75%/memory 75% thường dùng làm **guardrail nội bộ có thể chọn**, không phải “Prometheus hard limits”. Số series tối đa cũng không có một hằng số đúng cho mọi phiên bản/metric schemas.

## 11. Khi nào cần thay đổi kiến trúc query và retention?

### 11.1. Sharding không tự tạo query federation

Sharding phân tải việc **scrape/ingest**, nhưng Grafana datasource trỏ tới một shard sẽ chỉ thấy phần dữ liệu đó. Cần lựa chọn rõ:

- Query trực tiếp từng shard cho điều tra cục bộ, filter được `shard` logic.
- Federation lấy **recorded metrics có giới hạn**, biết rõ chưa dedup HA và resolution.
- Query tier/backend chuyên dụng có fan-out, HA dedup, cache/scale và chính sách retention.
- Remote write đưa dữ liệu từ từng shard/replica tới remote backend được thiết kế cho dữ liệu lớn/long-term query.

Không gọi mọi endpoint có thể truy vấn dữ liệu là “HA-aware dedup layer”. Cần chứng minh nó biết `replica` label, xử lý gaps và không double count.

### 11.2. Remote write không phải sharding và không tự giảm local Head

Nếu `shard0-a` và `shard0-b` đều remote write:

~~~yaml
remote_write:
  - url: https://metrics-backend.example.invalid/api/v1/write
~~~

thì mỗi process vẫn scrape targets shard 0 và vẫn append vào local TSDB. Remote write còn tạo queue/buffer, CPU serialization, network egress và ảnh hưởng receiver/long-term backend. **Bật remote write không làm 2 replicas chia đôi ingest load**, cũng không xóa nhu cầu local retention/TSDB headroom.

### 11.3. Federation nhiều cấp làm dữ liệu thêm thưa

Ví dụ source scrape 10s, regional federation 30s, global federation 60s. Global không tự có mọi raw samples 10s; nó chỉ có samples được các lượt federation chọn. Vì vậy recording/alerting SLO ngắn hạn thường nên chạy gần nguồn hoặc trong query tier có dữ liệu và semantics phù hợp.

### 11.4. Shard mới không mang theo local history cũ

Khi đổi ownership target từ shard 0 sang shard 1, shard 1 **không tự sở hữu historical blocks** của target đã từng nằm ở shard 0. Grafana query một tháng từ shard 1 có thể chỉ thấy history sau cutover. Đối với long-term queries, cần storage/query architecture có thể truy vấn lịch sử qua ownership changes hoặc migration được hỗ trợ.

Không copy một TSDB đang mở từ shard cũ sang shard mới rồi để cả hai ghi cùng directory. Không xóa block/WAL để “làm sạch” dữ liệu sau migration mà chưa theo quy trình snapshot/retention chính thức.

## 12. Lab Docker Compose: hai targets, hai shards, hai HA replicas/shard

### 12.1. Mục tiêu và topology thực hành

Lab xây mô hình nhỏ, **không phải benchmark performance**:

~~~mermaid
flowchart TB
    E0["Exporter0: 2 RPS"] --> P0A["shard0a"]
    E0 --> P0B["shard0b"]
    E1["Exporter1: 4 RPS"] --> P1A["shard1a"]
    E1 --> P1B["shard1b"]
    P0A --> GL["Global Prometheus /federate"]
    P0B --> GL
    P1A --> GL
    P1B --> GL
    GL --> R["PromQL: ~12 RPS naive vs ~6 RPS one logical copy"]
~~~

**Tổng cộng 7 containers:** 2 Python exporters, 4 Prometheus scrape processes (hai HA replicas cho mỗi shard) và 1 Prometheus global để quan sát toàn bộ replicas. Mỗi Prometheus có **named TSDB volume riêng**. Tài nguyên host cần đủ chạy nhiều processes; dừng lab nếu máy học có ít RAM/CPU hoặc đã có Prometheus khác chiếm ports.

Mô hình chọn **static owner_shard labels** thay vì `hashmod` trong lab để đảm bảo exporter0 vào shard 0 và exporter1 vào shard 1 trên mọi lần chạy. `hashmod` được trình bày ở mục 5 và phù hợp để thử độc lập; với đúng hai targets nó **không đảm bảo** mỗi bucket nhận một target.

**Điều lab chứng minh:**

1. Replicas A/B trong **cùng shard** đều có dữ liệu của đúng exporter đã phân công.
2. Shard 0 **không** scrape exporter1; shard 1 **không** scrape exporter0.
3. Global federation nhận **4 series sets** phân biệt bằng `shard`/`replica`.
4. `sum(rate(...))` trên Global **đếm đôi** traffic khi không có HA dedup.
5. Dừng một replica không làm exporter mất toàn bộ đường scrape; dừng cả một shard thì có.
6. Global query chỉ dựa vào những series hiện có có thể **âm thầm thiếu một shard**.

Không dùng bài lab để suy CPU/RAM sản xuất hoặc HA uptime. Code không cố tạo high-cardinality explosion, không làm đầy volume và không kết nối Internet ngoại trừ lúc tải image/package.

### 12.2. File và sơ đồ thư mục

Tạo bảy file **trong thư mục lab riêng**:

~~~text
ha-vs-sharding-lab/
  app.py
  shard0a.yml
  shard0b.yml
  shard1a.yml
  shard1b.yml
  global.yml
  compose.yaml
~~~

Các file `shard0a.yml` và `shard0b.yml` chỉ khác `replica`; các file `shard1a.yml` và `shard1b.yml` tương tự. Giữ chúng tách biệt để không cần thêm công cụ templating/environment variable substitution mà Prometheus runtime không nhất thiết hỗ trợ.

### 12.3. Giá trị synthetic và SLI dự kiến

Mỗi exporter cập nhật một Counter theo nhịp 5 giây:

| Exporter | HTTP 200/tick | HTTP 500/tick | Tổng/tick | RPS logic |
| --- | ---: | ---: | ---: | ---: |
| `exporter0` (shard 0) | 9 | 1 | 10 | **2 RPS** |
| `exporter1` (shard 1) | 18 | 2 | 20 | **4 RPS** |
| **Tổng** | **27** | **3** | **30** | **6 RPS** |

Tỷ lệ lỗi toàn logic:

\[
\frac{3}{30}=10\%.
\]

Khi có hai HA replicas mỗi shard, **mỗi replica sẽ thấy toàn bộ Counter của exporter trong shard**. Global **không dedup** sẽ có RPS:

~~~text
shard=0, replica=a: 2 RPS
shard=0, replica=b: 2 RPS
shard=1, replica=a: 4 RPS
shard=1, replica=b: 4 RPS
-------------------------
Naive sum:           12 RPS (đếm đôi)
Logical traffic:      6 RPS
~~~

Tỷ lệ lỗi naive vẫn có thể **10%**, vì tử/mẫu đều đếm đôi như nhau. Đây là **bẫy quan trọng**: ratio trông đúng **không chứng minh dataset đã dedup**. Khi một HA replica hoặc cả shard mất, weights có thể lệch và ratio trở nên sai.

### 12.4. File `app.py`: exporter có Counter và Gauge

~~~python
import os
import time
from prometheus_client import Counter, Gauge, start_http_server

PROFILE = os.getenv("PROFILE", "0")
if PROFILE not in ("0", "1"):
    raise ValueError("PROFILE must be 0 or 1")

EVENTS_PER_TICK = {
    "0": {"200": 9, "500": 1},
    "1": {"200": 18, "500": 2},
}

requests = Counter(
    "demo_business_requests",
    "Synthetic requests for comparing HA and target sharding.",
    ["status"],
)
queue_depth = Gauge(
    "demo_business_queue_depth",
    "Synthetic bounded queue depth.",
)

ok = requests.labels(status="200")
errors = requests.labels(status="500")

start_http_server(8000, addr="0.0.0.0")
tick = 0
while True:
    tick += 1
    ok.inc(EVENTS_PER_TICK[PROFILE]["200"])
    errors.inc(EVENTS_PER_TICK[PROFILE]["500"])
    queue_depth.set((tick + int(PROFILE)) % 11)
    time.sleep(5)
~~~

Prometheus Python client xuất Counter `demo_business_requests` thành `demo_business_requests_total`. Các status labels chỉ có `"200"` và `"500"`; Gauge không có nhãn request ID. Nếu muốn chứng minh dữ liệu phát sinh từng exporter, dùng `instance` do target scrape config gắn.

### 12.5. File `shard0a.yml`

~~~yaml
global:
  scrape_interval: 10s
  evaluation_interval: 30s
  external_labels:
    cluster: ha-lab
    shard: "0"
    replica: a

scrape_configs:
  - job_name: local-self
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: demo-business
    static_configs:
      - targets: ["exporter0:8000"]
        labels:
          owner_shard: "0"
          service: checkout
          environment: lab
      - targets: ["exporter1:8000"]
        labels:
          owner_shard: "1"
          service: checkout
          environment: lab
    relabel_configs:
      - source_labels: [owner_shard]
        regex: "0"
        action: keep
      - action: labeldrop
        regex: owner_shard
~~~

File này scrape chỉ `exporter0`; hai targets đều có trong cấu hình đầu vào, nhưng `keep` loại `exporter1` **trước scrape**. `owner_shard` chỉ giúp phân hoạch, bị drop khỏi target labels ở trước ingest. `shard="0"` là **external label** để query tier phân biệt dataset logic; nó không cần được gắn thành application metric label raw tại local TSDB.

### 12.6. File `shard0b.yml`

~~~yaml
global:
  scrape_interval: 10s
  evaluation_interval: 30s
  external_labels:
    cluster: ha-lab
    shard: "0"
    replica: b

scrape_configs:
  - job_name: local-self
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: demo-business
    static_configs:
      - targets: ["exporter0:8000"]
        labels:
          owner_shard: "0"
          service: checkout
          environment: lab
      - targets: ["exporter1:8000"]
        labels:
          owner_shard: "1"
          service: checkout
          environment: lab
    relabel_configs:
      - source_labels: [owner_shard]
        regex: "0"
        action: keep
      - action: labeldrop
        regex: owner_shard
~~~

So với `shard0a.yml`, **chỉ `replica` khác**. Đây là hai Prometheus HA replicas có cùng target ownership. Nếu một file dùng `regex: "1"` thì nó **không còn** là replica đúng của shard 0 nữa.

### 12.7. File `shard1a.yml`

~~~yaml
global:
  scrape_interval: 10s
  evaluation_interval: 30s
  external_labels:
    cluster: ha-lab
    shard: "1"
    replica: a

scrape_configs:
  - job_name: local-self
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: demo-business
    static_configs:
      - targets: ["exporter0:8000"]
        labels:
          owner_shard: "0"
          service: checkout
          environment: lab
      - targets: ["exporter1:8000"]
        labels:
          owner_shard: "1"
          service: checkout
          environment: lab
    relabel_configs:
      - source_labels: [owner_shard]
        regex: "1"
        action: keep
      - action: labeldrop
        regex: owner_shard
~~~

Khác shard 0 ở **`external_labels.shard="1"`** và `keep regex "1"`. Replica A của shard 1 chỉ scrape `exporter1`.

### 12.8. File `shard1b.yml`

~~~yaml
global:
  scrape_interval: 10s
  evaluation_interval: 30s
  external_labels:
    cluster: ha-lab
    shard: "1"
    replica: b

scrape_configs:
  - job_name: local-self
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: demo-business
    static_configs:
      - targets: ["exporter0:8000"]
        labels:
          owner_shard: "0"
          service: checkout
          environment: lab
      - targets: ["exporter1:8000"]
        labels:
          owner_shard: "1"
          service: checkout
          environment: lab
    relabel_configs:
      - source_labels: [owner_shard]
        regex: "1"
        action: keep
      - action: labeldrop
        regex: owner_shard
~~~

`shard1a`/`shard1b` giống target ownership và chỉ khác external label `replica`. Khi kiểm tra `/targets`, cả hai phải có **cùng exporter1 target UP** nhưng không có exporter0 target đang được scrape.

### 12.9. File `global.yml`: federation không tự dedup HA

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: global-self
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: federate-shards
    metrics_path: /federate
    honor_labels: true
    scrape_interval: 15s
    scrape_timeout: 10s
    params:
      'match[]':
        - '{__name__=~"demo_business_.*"}'
    static_configs:
      - targets:
          - "shard0a:9090"
          - "shard0b:9090"
          - "shard1a:9090"
          - "shard1b:9090"
~~~

**Vì sao `honor_labels: true`?** Source Prometheus xuất `job="demo-business"` và `instance="exporter0:8000"` hoặc exporter1. Global scrape targets `shard0a:9090`... có `job="federate-shards"`; nếu honor=false, các business labels có thể đổi thành `exported_job`/`exported_instance`, làm queries sai.

Khi source đưa `external_labels={cluster,shard,replica}` vào `/federate`, Global có **bốn series identities phân biệt** cho cùng hai exporters logic. Đây chính là dụng ý để quan sát **double counting**. Global là một Prometheus local TSDB, **không phải một HA-aware query layer**.

### 12.10. File `compose.yaml`

~~~yaml
services:
  exporter0:
    image: python:3.12-slim
    working_dir: /app
    environment:
      PROFILE: "0"
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  exporter1:
    image: python:3.12-slim
    working_dir: /app
    environment:
      PROFILE: "1"
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  shard0a:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/shard0a.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=6h
    volumes:
      - ./shard0a.yml:/etc/prometheus/shard0a.yml:ro
      - data-shard0a:/prometheus
    ports:
      - "127.0.0.1:19090:9090"
    depends_on: [exporter0, exporter1]

  shard0b:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/shard0b.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=6h
    volumes:
      - ./shard0b.yml:/etc/prometheus/shard0b.yml:ro
      - data-shard0b:/prometheus
    ports:
      - "127.0.0.1:19091:9090"
    depends_on: [exporter0, exporter1]

  shard1a:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/shard1a.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=6h
    volumes:
      - ./shard1a.yml:/etc/prometheus/shard1a.yml:ro
      - data-shard1a:/prometheus
    ports:
      - "127.0.0.1:19092:9090"
    depends_on: [exporter0, exporter1]

  shard1b:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/shard1b.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=6h
    volumes:
      - ./shard1b.yml:/etc/prometheus/shard1b.yml:ro
      - data-shard1b:/prometheus
    ports:
      - "127.0.0.1:19093:9090"
    depends_on: [exporter0, exporter1]

  global:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/global.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=6h
    volumes:
      - ./global.yml:/etc/prometheus/global.yml:ro
      - data-global:/prometheus
    ports:
      - "127.0.0.1:9090:9090"
    depends_on: [shard0a, shard0b, shard1a, shard1b]

volumes:
  data-shard0a:
  data-shard0b:
  data-shard1a:
  data-shard1b:
  data-global:
~~~

Lab có **năm TSDB volumes riêng cho năm Prometheus processes**. Không có cặp nào ghi chung volume. Host ports chỉ mở ở `127.0.0.1`, không publish exporter ports trực tiếp. Tên `latest`, cài Python package lúc startup và retention 6h để bài dễ thử; production cần pin versions/digests, quản lý secrets, bảo vệ Prometheus HTTP APIs, backup/restore và storage resources.

**Giới hạn lab:** chạy đồng thời năm Prometheus có overhead CPU/RAM đáng kể so với hai exporters nhỏ. Không chạy trên máy chung đang thiếu tài nguyên. Có thể giảm số targets/không chạy Grafana để thử an toàn; tránh stress không kiểm soát hoặc làm đầy volume.

### 12.11. Khởi động, kiểm tra cấu hình

Trong thư mục chứa bảy file:

~~~bash
docker compose up -d
docker compose ps

docker compose logs --tail=50 exporter0
docker compose logs --tail=50 exporter1
docker compose logs --tail=50 shard0a
docker compose logs --tail=50 shard0b
docker compose logs --tail=50 shard1a
docker compose logs --tail=50 shard1b
docker compose logs --tail=50 global
~~~

Kiểm tra Prometheus config syntax:

~~~bash
docker compose exec shard0a \
  promtool check config /etc/prometheus/shard0a.yml
docker compose exec shard0b \
  promtool check config /etc/prometheus/shard0b.yml
docker compose exec shard1a \
  promtool check config /etc/prometheus/shard1a.yml
docker compose exec shard1b \
  promtool check config /etc/prometheus/shard1b.yml
docker compose exec global \
  promtool check config /etc/prometheus/global.yml
~~~

**Các UI/API trong trình duyệt:**

~~~text
Global query: http://127.0.0.1:9090/
Shard 0 A:    http://127.0.0.1:19090/
Shard 0 B:    http://127.0.0.1:19091/
Shard 1 A:    http://127.0.0.1:19092/
Shard 1 B:    http://127.0.0.1:19093/
~~~

Docker Compose `depends_on` chủ yếu quyết định thứ tự khởi động, **không** đảm bảo exporters đã cài xong `prometheus-client` hoặc Prometheus sources đã Ready. Một vài lượt `up=0` lúc khởi động không chứng minh sharding sai; đọc container logs, `/targets` và chờ dữ liệu có đủ samples trước khi tính `rate[2m]`.

### 12.12. Bước A — Kiểm chứng target ownership

Ở `shard0a` và `shard0b`:

~~~promql
up{job="demo-business"}
~~~

Kỳ vọng **chỉ có**:

~~~text
{job="demo-business",instance="exporter0:8000",...} 1
~~~

Ở `shard1a` và `shard1b` cùng biểu thức, kỳ vọng chỉ có:

~~~text
{job="demo-business",instance="exporter1:8000",...} 1
~~~

Chạy thêm:

~~~promql
# Trên shard0a/shard0b: phải rỗng.
up{job="demo-business",instance="exporter1:8000"}

# Trên shard1a/shard1b: phải rỗng.
up{job="demo-business",instance="exporter0:8000"}
~~~

**Diễn giải:** `up=1` xác nhận một target đang được scrape thành công. Query rỗng cho target bị filter bởi `relabel_configs.keep` có nghĩa shard đó **không có target ấy**, **không** có nghĩa exporter đã down. Muốn đánh giá exporter1 DOWN/UP, truy vấn shard 1, nơi sở hữu target.

### 12.13. Bước B — HA replicas cùng scrape một target

Trên cả hai `shard0a` và `shard0b`:

~~~promql
demo_business_requests_total{job="demo-business"}

sum(
  rate(demo_business_requests_total{job="demo-business"}[2m])
)
~~~

Kỳ vọng gần **2 RPS** ở **mỗi** shard0 replica. Tương tự, trên cả `shard1a` và `shard1b`, gần **4 RPS** ở mỗi replica.

Hai giá trị gần nhau không có nghĩa cùng một TSDB. Nếu mở `/status`, `/targets` hoặc xem volumes trong Compose, mỗi process vẫn độc lập. Counter timestamp có thể lệch nhẹ do không đồng bộ scrape.

### 12.14. Bước C — External labels đi vào Global federation

Trên Global query (port 9090):

~~~promql
demo_business_requests_total
~~~

Kỳ vọng có series phân biệt:

~~~text
{cluster="ha-lab",shard="0",replica="a",instance="exporter0:8000",status="200",...}
{cluster="ha-lab",shard="0",replica="b",instance="exporter0:8000",status="200",...}
{cluster="ha-lab",shard="1",replica="a",instance="exporter1:8000",status="200",...}
{cluster="ha-lab",shard="1",replica="b",instance="exporter1:8000",status="200",...}
~~~

Mỗi exporter còn có `status="500"` nên toàn bộ dataset dự kiến có **8 Counter series trên Global** (2 exporters × 2 HA replicas × 2 status), cộng Gauge series nếu query khác. `job="demo-business"` từ nguồn phải được giữ vì `honor_labels: true`.

Kiểm tra số series theo shard/replica:

~~~promql
count by (shard, replica) (
  demo_business_requests_total
)
~~~

Kỳ vọng gần **2 Counter series** mỗi shard/replica khi đã ingest ổn định; đây là số **time series**, không phải request count hay samples/s.

### 12.15. Bước D — Xem tổng RPS bị đếm đôi

Trên Global:

~~~promql
# Query SAI nếu gọi là tổng RPS nghiệp vụ logic.
sum(
  rate(demo_business_requests_total[2m])
)
~~~

Kỳ vọng gần **12 RPS** khi cả bốn replicas khỏe.

~~~promql
# Đúng *trong lab khi cả replica a đang khỏe*.
sum(
  rate(demo_business_requests_total{replica="a"}[2m])
)
~~~

Kỳ vọng gần **6 RPS**. Việc chỉ chọn replica A là **kiểm chứng số học**, không tự failover.

Phân rã:

~~~promql
sum by (shard, replica) (
  rate(demo_business_requests_total[2m])
)
~~~

Kỳ vọng:

~~~text
{shard="0",replica="a"} ≈ 2 RPS
{shard="0",replica="b"} ≈ 2 RPS
{shard="1",replica="a"} ≈ 4 RPS
{shard="1",replica="b"} ≈ 4 RPS
~~~

**Tại sao có thể dao động?** Exporters tăng Counter mỗi 5s, source scrape mỗi 10s, Global scrape mỗi 15s; hai replicas không đồng bộ phase, `rate()` extrapolate và cần ít nhất hai samples trong cửa sổ. Hãy đọc xu hướng ổn định, không bắt mọi giá trị phải bằng chính xác hai chữ số thập phân ngay sau startup.

### 12.16. Bước E — Tỷ lệ lỗi có thể trông đúng dù đếm đôi

Trên Global:

~~~promql
# Naive; cả hai replicas bị nhân đôi như nhau khi khỏe.
sum(
  rate(demo_business_requests_total{status="500"}[2m])
)
/
sum(
  rate(demo_business_requests_total[2m])
)
~~~

Kỳ vọng gần **10%**. Với mẫu logic, chọn A:

~~~promql
sum(
  rate(demo_business_requests_total{
    status="500",replica="a"
  }[2m])
)
/
sum(
  rate(demo_business_requests_total{replica="a"}[2m])
)
~~~

cũng gần **10%**. Đừng suy luận “ratio đúng nên pipeline đã dedup”. Thử thay đổi error ratio/traffic theo từng shard hoặc mất một replica thì weighting có thể sai. **Kiểm tra numerator, denominator và số logical series**, không chỉ tỷ số cuối cùng.

### 12.17. Bước F — Dừng một replica của shard 0

Trong **lab cô lập**:

~~~bash
docker compose stop shard0a
~~~

Trên `shard0b` (port 19091):

~~~promql
up{job="demo-business"}

sum(rate(demo_business_requests_total[2m]))
~~~

Kỳ vọng exporter0 **vẫn được scrape** và RPS của nhóm 0 gần 2. Trên Global:

~~~promql
# Kiểm tra khả năng gọi federation tới từng Prometheus source.
up{job="federate-shards"}

# Tổng số federation sources đang UP trong lab khi đủ 4 targets tĩnh.
sum(up{job="federate-shards"})
~~~

Sau một lượt scrape, `up{instance="shard0a:9090",job="federate-shards"}` có thể là 0, ba nguồn còn lại là 1; tổng xấp xỉ **3**.

Khi mẫu của `shard0a` dần không đủ trong cửa sổ `rate[2m]`, naive sum trên Global có thể giảm về khoảng **10 RPS** (shard0-b 2 + shard1-a 4 + shard1-b 4). Nhưng điều đó **không** có nghĩa business traffic thật giảm; exporter0 vẫn chạy. Dữ liệu từ replica A dần trở thành stale/không đủ samples để query.

Phép lựa chọn chỉ replica A trong mục 12.15 lúc này sẽ **thiếu shard 0**, trả gần **4 RPS** sau khi các series A cũ không còn đóng góp. Đây là chứng minh nó **không phải HA failover query**.

Phục hồi:

~~~bash
docker compose start shard0a
~~~

Sau startup và scrape/federation ổn định, kiểm tra target `up` và số series theo `shard,replica` trở lại. Local TSDB cũ của `shard0a` vẫn trong named volume; nó có thể có khoảng trống trong thời gian process dừng, không được giả định tự backfill.

### 12.18. Bước G — Dừng **cả hai** replicas của shard 0

~~~bash
docker compose stop shard0a shard0b
~~~

`exporter0` vẫn chạy nhưng **không còn Prometheus scrape nó** trong topology lab. Trên `shard1a`/`shard1b`, `exporter1` vẫn có data. Trên Global, sau khi các samples nhóm 0 không còn đóng góp:

~~~promql
sum(up{job="federate-shards"})

sum by (shard, replica) (
  rate(demo_business_requests_total[2m])
)
~~~

Kỳ vọng tổng federation sources UP chỉ còn **2**, và RPS naive có thể khoảng **8** (hai bản của exporter1 ×4 RPS); traffic logic hệ thống vẫn là 6 RPS, nhưng Global **không còn đo được exporter0**. Nếu chỉ dùng RPS từ series có mặt, bạn có thể tưởng workload đã đổi mà bỏ qua sự cố quan sát.

Phục hồi:

~~~bash
docker compose start shard0a shard0b
~~~

**Đây là khác biệt HA và sharding:** dừng một replica chưa mất nhóm targets; dừng cả replicas của cùng shard thì nhóm đó không còn đường scrape.

### 12.19. Bước H — Exporter DOWN khác Prometheus replica DOWN

Khi tất cả shard processes đã phục hồi, dừng exporter0:

~~~bash
docker compose stop exporter0
~~~

Trên `shard0a` và `shard0b`:

~~~promql
up{job="demo-business"}
~~~

Kỳ vọng `up{instance="exporter0:8000"}=0` sau scrape thất bại. Nhưng trên Global:

~~~promql
up{job="federate-shards"}
~~~

vẫn có thể **đều bằng 1** vì bốn Prometheus sources còn chạy và `/federate` trả response. Đây là **hai lớp health khác nhau**. Global lab chỉ federate `demo_business_*`, **không federate upstream `up`**, nên không thể từ global federation target health suy trạng thái exporter0.

Khôi phục:

~~~bash
docker compose start exporter0
~~~

Counter của exporter0 reset khi Python process restart; `rate()` có logic xử lý Counter reset. Đây không phải lỗi HA replication.

### 12.20. Bước I — Có thể thử một phép chọn replica fallback trong lab

Một **phép PromQL minh họa, không thay HA dedup chuyên dụng**:

~~~promql
sum(
  rate(demo_business_requests_total{replica="a"}[2m])
  or on (cluster, shard, job, instance, status, service, environment)
  rate(demo_business_requests_total{replica="b"}[2m])
)
~~~

Phép `or on(...)` ưu tiên **series bên trái** nếu có matching identity theo labels chỉ định; chỉ lấy bản B nếu bản A **không có** series phù hợp trong instant query. Với lab Counter đơn giản và labels nhất quán, nó có thể duy trì tổng gần 6 RPS sau khi A thực sự vắng mặt trong cửa sổ rate.

**Những giới hạn quan trọng:**

- Không làm merge samples/timestamps giữa hai replicas, không chọn bản tốt nhất khi A đang tồn tại nhưng dữ liệu stale hoặc thiếu.
- Không có chính sách HA dedup chuyên dụng cho native histograms, resets, freshness hay downsampling.
- Một label quan trọng bị bỏ khỏi `on(...)` có thể làm match sai; thiếu label contract có thể che vấn đề.
- Không phát hiện thiếu **cả hai replicas** một shard; Global vẫn chỉ tính những shard còn lại.

Vì vậy đây chỉ là **bài tập ngữ nghĩa set operator**, không phải cấu hình query production được khuyến nghị. Dùng HA-aware query layer/remote backend và coverage monitoring cho nhu cầu thật.

### 12.21. Bước J — Quan sát tải scrape và Head series

Trên mỗi shard Prometheus:

~~~promql
scrape_samples_scraped{job="demo-business"}

scrape_duration_seconds{job="demo-business"}

prometheus_tsdb_head_series

rate(prometheus_tsdb_head_samples_appended_total[5m])

rate(process_cpu_seconds_total[5m])

process_resident_memory_bytes
~~~

Kỳ vọng `shard0a` và `shard0b` có **số samples/scrape gần như nhau**, vì cùng một exporter; `shard1a`/`shard1b` cũng tương tự. Nhưng tổng Head series có self-metrics, recorded outputs nếu có và phiên bản runtime; **không** kỳ vọng nó chính xác là 2 Counter series.

Với chỉ hai exporters, lab quá nhỏ để suy năng lực CPU/RAM/IOPS; mục tiêu là xác nhận **ownership và nhân bản**. Đừng benchmark storage saturation bằng cách nhân số labels lên vô hạn.

### 12.22. Kết thúc lab

~~~bash
docker compose down
~~~

`docker compose down` **không xóa named volumes** theo mặc định. Nếu chạy lại ngay, có thể thấy dữ liệu cũ trong retention 6h, kể cả sau các lượt thử dừng/restart. Chỉ xóa volume khi xác nhận hoàn toàn là **dữ liệu lab có thể bỏ**, tuyệt đối không áp dụng thao tác xóa WAL/Head/blocks lên production.

## 13. Kết luận rút ra từ lab

### 13.1. Bảng phân biệt quan sát được

| Thử nghiệm | Điều thay đổi | Điều không thay đổi |
| --- | --- | --- |
| Tạo `shard0b` từ `shard0a` | Thêm bản local TSDB và scrape requests | Tập targets của mỗi replica vẫn là exporter0 |
| Tạo `shard1a/b` | Tập exporter1 được scrape bởi shard 1 | Shard 0 không tự scrape exporter1 |
| Global federate cả A/B | Query thấy `replica=a/b` | Không tự HA dedup |
| Naive Global sum | RPS khoảng 12 | Traffic nghiệp vụ logic khoảng 6 RPS |
| Chọn replica A khi cả A/B UP | Kết quả khoảng 6 RPS | Không có failover tự động khi A mất |
| Dừng `shard0a` | Một source federation DOWN | `shard0b` vẫn scrape exporter0 |
| Dừng `shard0a+b` | Nhóm 0 mất toàn bộ scrape path | Exporter0 có thể vẫn chạy |
| Dừng `exporter0` | Cả replicas shard 0 thấy source target DOWN | Cả bốn Prometheus processes có thể vẫn hoạt động |

### 13.2. Những kết luận **không hợp lệ**

- “Có hai Prometheus cùng config nghĩa là mỗi máy phải scrape một nửa targets.”
- “Hai shards tự cho HA vì vẫn có hai processes.”
- “`up=1` của federation target chứng minh mọi exporter trong source UP.”
- “`sum without(replica)` là phép HA dedup.”
- “Tỷ lệ lỗi sau naive sum vẫn đúng nghĩa là dữ liệu không bị đếm đôi.”
- “Dừng một shard mà Global query vẫn trả số chứng minh SLO cả hệ thống bình thường.”
- “Remote write sang backend nghĩa là local TSDB không cần RAM/WAL nữa.”
- “Tăng `hashmod.modulus` không thay đổi ownership và không cần migration plan.”

### 13.3. Khi nào một bài lab chưa chứng minh HA thật?

Lab chạy mọi containers trên **một máy** và cùng Docker daemon/network, nên khi host/Docker chết, tất cả mất. Nó minh họa **độc lập process và local volumes**, chứ không tạo fault domains thật. Production cần anti-affinity/multi-node/multi-AZ, bảo vệ network/Alertmanager/query tier và diễn tập failure modes ở hạ tầng đại diện.

## 14. Kế hoạch chuyển từ một Prometheus sang 2 shards × 2 HA replicas

### 14.1. Không đổi topology trong một bước mù

Một migration cần bảo toàn **source coverage, time-series identity, alert semantics và query continuity**. Các đích:

~~~text
Trước:
    Single Prometheus → 100% targets, một TSDB.

Sau:
    Shard0-a/b → khoảng 50% targets, hai TSDB độc lập.
    Shard1-a/b → khoảng 50% targets, hai TSDB độc lập.
    HA-aware query/backend → 100% logical dataset, không double-count.
~~~

Nếu chỉ tạo bốn Prometheus rồi đổi Grafana datasource sang một trong chúng, kết quả sẽ **thiếu phần targets ở shard khác**. Nếu trỏ Grafana sang Global federation thu cả hai replicas nhưng chưa dedup, kết quả có thể **gấp đôi**.

### 14.2. Giai đoạn 0 — Inventory và kiểm chứng data contract

Ghi lại:

- Expected targets từ service discovery/CMDB, kể cả targets có thể biến mất.
- Target cardinality/samples/s/scrape duration theo job, không chỉ target count.
- Metric/label contracts `job`, `instance`, `cluster`, `environment`, `service`, `replica`, `shard`.
- Recording/alerting rules: local per-target hay global SLO?
- Grafana datasources, dashboards, query_range patterns, alert routing, long-term retention.
- CPU/RAM/IOPS/network/compaction và WAL replay RTO tại planned peak.
- Các fault domains mong muốn chống chịu: process, node, AZ hay region.

Không chọn ngẫu nhiên hai nửa target theo tên alphabetical nếu một exporter lớn chiếm phần lớn active series. Định lượng partition load theo telemetry trước.

### 14.3. Giai đoạn 1 — Chuẩn bị shards và HA pairs

1. Tạo shard configs với cùng universe targets, gán mỗi target **đúng một shard**.
2. Cho A/B của mỗi shard chạy cùng `keep` rule, riêng `replica` external label.
3. Dùng **volume độc lập** cho mọi process; cấu hình retention/disk headroom và resource limits.
4. Trải replicas trên independent nodes/AZ theo yêu cầu availability.
5. Kiểm tra scrape target ownership qua `/targets` và query `up` per shard.
6. Đảm bảo secrets, network policies, TLS/SD access không chỉ hoạt động ở một replica.

Một cấu hình trông đúng ở ConfigMap nhưng B không truy cập được exporter do khác AZ/network policy là **HA giả**. Test thật cả hai replicas.

### 14.4. Giai đoạn 2 — Dual run có kiểm soát

Có thể tiếp tục Prometheus cũ trong lúc các shards mới bắt đầu scrape, nhằm có cơ sở so sánh. Tuy nhiên:

- Cả old và new đều có thể scrape targets → tăng HTTP load tới exporters.
- Nếu old và new cùng remote write vào backend mà không có source identity/dedup policy, có thể **nhân đôi số liệu**.
- Nếu cả hai đồng thời gửi alerts, có thể **duplicate notifications** nếu alert labels/routing khác.
- Khi query gồm cả old và new, phải phân biệt nguồn data và không `sum` mọi bản.

Do đó nên cô lập canary/datasource, thử metric nhỏ, giữ `external_labels` và data source identifiers rõ. **Chỉ tắt old sau khi toàn bộ logical targets, alerts và queries đã được xác nhận.**

### 14.5. Giai đoạn 3 — Chuyển query và alerts

- Với **per-target alerts**, đảm bảo ownership sang đúng shard, hai replicas chạy cùng rules, Alertmanager dedup hoạt động.
- Với **global alerts**, chuyển sang HA-aware query view đã nhìn đủ shards; không chạy cùng rule ở nhiều layers mà không có label/routing strategy.
- Grafana chuyển sang query tier có thể fan-out tất cả shards và dedup replicas, hoặc nguồn recorded metrics hợp lệ.
- Kiểm tra global RPS, error ratio, latency SLI và source coverage trước/sau cutover.
- Thử mất `shard0-a`, mất cả shard0 pair và mất query endpoint; ghi kết quả theo SLO.

### 14.6. Giai đoạn 4 — Bảo vệ lịch sử và rollback

Nếu targets chuyển từ Prometheus cũ sang shards mới, lịch sử dữ liệu của chúng vẫn có thể nằm trong TSDB cũ. Các lựa chọn tùy backend:

- Giữ old TSDB **read-only/queryable** tới hết retention để đối chiếu lịch sử, không gửi alerts trùng.
- Query layer đọc cả old/new với time-aware source selection, tránh duplicate trong giai đoạn overlap.
- Dùng long-term storage hoặc công cụ migration/backfill **được backend hỗ trợ**, kiểm tra metadata/labels.
- Ghi cutover timestamp và hướng xử lý dashboards lịch sử.

Rollback không phải chỉ đổi `keep regex` ngược: ownership thay đổi tạo hai nguồn historical series; dữ liệu/labels có thể bị chia đoạn. Không xóa WAL/chunks/blocks thủ công và không giả định remote write sẽ tự backfill dữ liệu từ trước cấu hình.

### 14.7. Một kế hoạch cân bằng mới có thể làm đổi nhãn `shard`

Với nguồn được đánh `external_labels.shard="0"`, nếu một target chuyển sang shard 1, samples mới trên query tier có `shard="1"`. Nếu backend coi `shard` là một label thuộc **metric identity** (không loại nó trong normalization/query view), logical time series có thể chia thành **hai identities lịch sử**.

Vì vậy thiết kế trước:

- `shard` là metadata hạ tầng dùng để tìm và giám sát owners, hay là nhãn truy vấn nghiệp vụ?
- Query/dedup backend có cơ chế loại/chuẩn hóa label ownership cho logical view không?
- Các recording rules có `by(shard)` gây ngắt chuỗi sau rebalance không?
- Cách đọc historical data across ownership changes là gì?

**Đừng gán nhãn shard rồi cho rằng việc chuyển shard hoàn toàn vô hình với PromQL.** HA replica label và shard ownership label có các semantics khác nhau.

## 15. Observability cho chính lớp HA/sharding

### 15.1. Bốn yêu cầu đo độc lập

Một hệ thống 2×2 phải biết:

1. **Coverage:** mọi expected target có owner shard đúng và ít nhất một replica scrape được?
2. **Replica health:** tất cả replicas còn sống/Ready, TSDB append/rules/query còn khỏe?
3. **Workload balance:** samples/s, Head series/churn, CPU/RAM/IOPS/queries phân bố giữa shards ra sao?
4. **Global correctness:** query tier có đủ shards, dedup replicas và báo đúng khi mất population?

Mỗi yêu cầu cần nguồn telemetry thích hợp; không thể dùng một biểu đồ `up` từ một Prometheus duy nhất để chứng minh cả bốn.

### 15.2. Từ local Prometheus: self-metrics quan trọng

~~~promql
# Số series trong Head ở từng instance.
prometheus_tsdb_head_series

# Số samples append mỗi giây.
rate(prometheus_tsdb_head_samples_appended_total[5m])

# Tốc độ tạo series mới, theo version được triển khai.
rate(prometheus_tsdb_head_series_created_total[5m])

# CPU cores trung bình mỗi giây thực.
rate(process_cpu_seconds_total[5m])

# RSS memory bytes.
process_resident_memory_bytes

# Rule group duration và missed iterations nếu có.
prometheus_rule_group_last_duration_seconds
rate(prometheus_rule_group_iterations_missed_total[5m])
~~~

Đây là self-metrics thông dụng; một số metric names/labels có thể khác theo phiên bản. Kiểm tra `/metrics` trước khi dựa chúng làm alerts. Với chỉ những metrics này, không suy ra chính xác độ đầy đủ target inventory; cần gắn nguồn expected target list riêng.

### 15.3. So A/B của cùng shard

Khi mỗi replica scrape cùng target set và config:

~~~text
Số targets UP của shard0a ≈ shard0b
Samples/s của shard0a ≈ shard0b
Head series của shard0a ≈ shard0b
Scrape duration có thể dao động nhẹ
Rule durations có thể khác do CPU/cache/phase
~~~

Sai lệch đáng kể giữa A/B có thể do:

- Một replica không được cập nhật scrape config sau rollout.
- Network policy/AZ đặc biệt làm một replica không tới được exporters.
- Remote write/queries nặng chỉ trên một replica.
- Khác version/feature flags/metric relabel rules.
- Một replica vừa restart và Head/history chưa có đủ.

Không ép **CPU/RSS phải bằng nhau tuyệt đối**; mục tiêu là sample coverage và capacity SLO, không phải đồ thị trùng từng byte.

### 15.4. So tải giữa shards

Nếu shard0 Head series 800.000 còn shard1 100.000, dù cùng 200 targets, partition có thể lệch. Đo per-shard:

| Tín hiệu | Cần xem |
| --- | --- |
| `targets/shard` | Có cân target counts không? |
| `samples/s/shard` | Tỷ trọng ingestion thực |
| `head_series/shard` | Cardinality/RAM pressure |
| `series_created/s` | Churn/rollout hay label explosion |
| `scrape_samples_scraped` | Exporter nào nặng hơn |
| `scrape_duration_seconds` | Exporter HTTP/network chi phí cao |
| CPU/RSS/quota | Process nào bão hòa trước |
| WAL/compaction/disk | Có đủ Head/retention/failover margin |
| Rule duration/misses | Alerting có kịp lịch |

Một shard nặng hơn không có nghĩa phải rebalance ngay nếu cả hai vẫn đạt SLO/headroom và rebalance có chi phí lịch sử. Đặt ngưỡng theo forecast và lead time, không theo sự chênh lệch thẩm mỹ của hai cột.

### 15.5. Health của Global federation trong lab

~~~promql
# Global scrape được bao nhiêu source Prometheus (4 targets tĩnh).
sum(up{job="federate-shards"})

# Mỗi source đang DOWN hay UP.
up{job="federate-shards"}

# Số series business phân bố theo shard/replica.
count by (shard, replica) (
  demo_business_requests_total
)
~~~

Trong lab, `sum(up)==4` cho biết bốn federation source HTTP endpoints đang scrape được; **không đủ** chứng minh exporter0/exporter1 đều UP nếu Global chỉ chọn business samples mà không federate upstream `up`. Muốn kiểm tra business source health, truy vấn trực tiếp shard owners hoặc federate một tập upstream health metrics có scope rõ.

### 15.6. Một ví dụ cảnh báo xuống replica

Trên Global lab:

~~~yaml
groups:
  - name: replication-health
    rules:
      - alert: PrometheusShardReplicaUnreachable
        expr: up{job="federate-shards"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Không liên lạc được một Prometheus replica"
~~~

Đây là **ví dụ alert rule nếu Global được cấu hình chạy rule files tương ứng**; lab `global.yml` ở mục 12.9 chưa gắn rule file nên nó không tự hoạt động. Với production, query layer/monitoring phải biết expected replicas theo inventory. Một target **biến mất khỏi discovery** có thể không còn `up=0` để alert; cần expected inventory/heartbeat hoặc external monitoring.

### 15.7. Một chỉ báo cảnh báo coverage tối thiểu

Vì lab có đúng bốn targets federation được khai báo tĩnh:

~~~promql
sum(up{job="federate-shards"}) < 4
~~~

Mốc `4` **chỉ đúng cho topology lab cố định**. Với môi trường thực tế có targets động, khi số replicas tăng/giảm thì giá trị 4 sẽ không còn phù hợp. Phải có nguồn **số replicas kỳ vọng**, lý tưởng là theo từng shard/cluster, hoặc controller có thể xác nhận danh sách targets được phân công. Không lấy điều kiện này làm bằng chứng độ đầy đủ dữ liệu ở cấp exporter.

### 15.8. Phát hiện nguồn mất hẳn khỏi discovery

Trong Prometheus, `up` chỉ có cho những scrape targets hiện được quản lý/thấy trong khoảng query. Nếu discovery vô tình bỏ toàn bộ targets của shard 0, tổng `sum(up)` có thể giảm nhưng không mô tả **target nào bị thiếu**. Cần:

- Inventory/desired target count từ Kubernetes/SD/CMDB.
- So sánh danh sách targets được phân công theo inventory với các targets thực sự được scrape.
- Health của cả replicas theo shard.
- Cảnh báo thiếu series bằng `absent_over_time` khi biết một nguồn bắt buộc phải tồn tại.

Không dùng `absent_over_time(metric{shard="0"}[5m])` nếu metric local không có label `shard` và chỉ được bổ sung ở federation/remote layer; kiểm tra label schema của **nơi chạy PromQL**.

## 16. Phân biệt các bài toán kiến trúc đi kèm

### 16.1. Query isolation không phải target sharding

Nếu ingress/samples/s còn khỏe, nhưng dashboard query_range dài làm CPU/rules trễ, có thể cần **query isolation** hoặc giới hạn query concurrency trước, thay vì chia thêm scrape shards. Shards làm một raw query toàn cluster trở nên phức tạp hơn vì cần fan-out/dedup.

### 16.2. HA application khác HA Prometheus

Nếu service checkout chạy 10 replicas và bản thân ứng dụng có load balancing/failover, điều đó **không tạo HA cho Prometheus**. Ngược lại, hai Prometheus replicas không tự làm checkout application sẵn sàng hơn. Cần đo availability từng hệ: business service, exporter, Prometheus scrape, query tier, Alertmanager và remote store.

### 16.3. Phân vùng theo cluster khác phân vùng theo target

Có thể dùng một Prometheus per-cluster và mỗi cluster có HA pair — đó là sharding **theo ranh giới cluster** nếu tập targets khác nhau. Nhưng một cluster rất lớn vẫn có thể cần **nhiều scrape shards bên trong**. Giữ `cluster`/`shard`/`replica` rõ để query global và alerts không nhầm logical scopes.

### 16.4. Horizontal Pod Autoscaler không tự biết target ownership

Tăng số replicas của một Deployment từ 1 lên 3 **không có nghĩa mỗi replica được một phần targets**. Nếu cả ba dùng cùng config, bạn vừa tạo **ba bản scrape giống nhau**. Muốn shard phải có cơ chế phân phát khác nhau (target relabeling, operator shard assignment hoặc hệ thống có coordinator).

Nếu dùng Prometheus Operator hoặc sản phẩm quản lý shards, kiểm tra **các tính năng phiên bản cụ thể** và cấu hình thực được sinh ra thay vì suy rằng mọi controller đều dùng một thuật toán hash ổn định.

### 16.5. Failover của Alertmanager/query tier có khác mục tiêu

| Component HA | Bảo vệ |
| --- | --- |
| Prometheus scrape replicas | Tiếp tục scrape/evaluate local rules khi một scrape process chết |
| Query tier replicas | Cho Grafana/API còn điểm truy cập khi một query endpoint chết |
| Alertmanager HA | Giảm nguy cơ mất đường xử lý/phát notifications |
| Remote store replicas | Tính sẵn sàng/lưu dữ liệu dài hạn theo backend thiết kế |
| Exporter/app HA | Dịch vụ nghiệp vụ và instrumentation source tiếp tục sẵn sàng |

Mỗi lớp bảo vệ một phần khác nhau của đường quan sát. Không áp một chữ “HA” cho toàn hệ thống nếu còn một failure domain quan trọng chưa được giải quyết.

## 17. Bảo mật, phân quyền và giới hạn triển khai nhiều replicas/shards

### 17.1. Nhiều Prometheus nghĩa là nhiều endpoint cần bảo vệ

Khi từ một Prometheus mở rộng thành 4 scrape processes và global query tier, số endpoint HTTP nội bộ tăng: `/metrics`, `/targets`, `/api/v1/query`, `/federate`, `/-/reload` (nếu bật reload), các config/status APIs và endpoints phụ thuộc phiên bản.

Rủi ro:

- Một endpoint query không auth cho phép người không có quyền đọc labels chứa business/internal metadata.
- Một user gửi expensive PromQL đến từng shard làm CPU/RAM/query working set bão hòa.
- Một cấu hình remote write thiếu TLS/auth làm dữ liệu/identity bị lộ trên đường gửi.
- Một exporter vô tình chứa `user_id`, `email`, raw URL hoặc token trong labels, rồi nhân bản đến nhiều TSDB và remote storage.
- Một admin endpoint bị mở sai network boundary cho phép sửa/tắt giám sát ngoài ý muốn.

**HA/sharding không tự tạo security isolation.** Cần kế hoạch network, TLS, authentication, authorization, quotas và audit theo từng component.

### 17.2. Nhãn `tenant` không phải bằng chứng người gửi

Nếu một exporter tự xuất:

~~~text
http_requests_total{tenant="finance",cluster="prod-east"} 50
~~~

không thể dùng nhãn `tenant="finance"` làm credential hay authorization proof. Source chưa xác thực có thể tự khai nhãn, federation/remote write có thể tiếp tục mang nhãn giả đến query tier. Hãy thực thi tenant access control tại hệ thống định danh/proxy/backend đáng tin và kiểm tra label ownership.

### 17.3. Hạn chế truy cập và secrets

Với scrape có TLS/auth:

~~~yaml
scrape_configs:
  - job_name: service-secure
    scheme: https
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/scrape-token
    tls_config:
      ca_file: /etc/prometheus/certs/internal-ca.pem
    static_configs:
      - targets: ["service.internal.example:443"]
~~~

Đây là skeleton tùy môi trường. Không hardcode secrets vào Git/Markdown; mount từ secret manager, giới hạn quyền đọc và làm rotation. Replicas ở các AZ khác nhau phải **đều nhận credentials hợp lệ**, nếu không HA pair có thể chỉ scrape thành công ở một phía. Không dùng `insecure_skip_verify: true` để chữa lỗi certificate production.

### 17.4. Label cardinality và PII nhân theo replication

Một metric có `session_id` thay đổi ở từng request làm nhiều time series mới, và \(R=2\) replicas có nghĩa áp lực Head/WAL/metadata có thể xảy ra **ở cả hai**. Sharding có thể giảm số series trên từng process nhưng **không sửa lỗi cardinality tại nguồn**; HA còn tăng tổng local TSDB consumption.

Để giảm rủi ro, đặt nhãn miền hữu hạn (route template, method, status class, service, environment), dùng tracing/logging cho request/session identifiers và review high-cardinality metric families trước khi mở rộng.

### 17.5. Alert routing và bảo vệ người trực

Nếu alerts từ hai replicas khác `replica`, Alertmanager có thể tạo hai notifications. Nếu bỏ quá nhiều labels (ví dụ `cluster`/`service`) để dedup, hai sự cố khác nhau có thể bị gộp sai.

Quy tắc:

1. Quy định **identity logic của alert** theo service/target/cluster/shard phù hợp.
2. Bỏ **chỉ** label replica dùng phân biệt bản sao khi thật sự muốn HA dedup.
3. Kiểm tra route, group_by, repeat_interval và receiver permissions ở Alertmanager.
4. Test một bản replica chết và cả pair chết: notifications có đến đúng đội không?

Không coi việc có hai Prometheus alert senders là bảo đảm người trực sẽ nhận thông báo khi cả hai cùng mất kết nối đến một Alertmanager.

### 17.6. Fault domain và lưu trữ

Đặt `shard0-a` và `shard0-b` ở hai availability zones nhưng cả hai dùng một shared storage/NFS writable sẽ tạo một điểm lỗi chung nguy hiểm, **không phải thiết kế TSDB HA được hỗ trợ**.

Mỗi process cần writable local TSDB riêng, disk/headroom/backup/restore theo nhu cầu. Remote long-term storage có thể giúp truy vấn lịch sử, nhưng cần có HA/retention/repair semantics riêng, không thay thế hoàn toàn việc bảo vệ local ingestion ở mỗi replica.

## 18. Troubleshooting và runbook sự cố HA/sharding

### 18.1. Ma trận triệu chứng → nguyên nhân → kiểm chứng

| Triệu chứng | Nghi vấn | Kiểm tra đầu tiên |
| --- | --- | --- |
| Thêm 2 Prometheus nhưng CPU mỗi máy không giảm | Cả hai cùng scrape toàn targets → HA, không shard | `/targets`, scrape configs, target count per process |
| Sau chia tải chỉ còn nửa RPS trên Grafana | Datasource trỏ một shard | Query tier/backend, logical coverage |
| Sau bật HA RPS tăng gấp đôi | Query cộng cả replica A/B | `sum by(shard,replica)(rate(...))` |
| Error ratio vẫn đúng dù RPS x2 | Tử/mẫu cùng nhân đôi | Kiểm tra raw numerator/denominator và logical series |
| RPS biến mất một nửa khi một replica chết | Query chỉ chọn replica A | Query failover/dedup, datasource endpoints |
| Cả replicas của một shard chết, Global vẫn trả RPS | Chỉ còn dataset shard khác | Expected-shard coverage, source health |
| Hai replicas có target counts khác nhau | Config/discovery/network policy drift | So `/targets` A/B, labels, relabeling |
| Shard 0 RAM cao hơn shard 1 nhiều | Ownership lệch active series/churn | Head series, samples/s, heavy exporters |
| `hashmod` phân bố hai targets cùng bucket | Hash modulo không bảo đảm chia đều mỗi nhóm nhỏ | Inspect dropped/kept targets |
| Đổi modulus làm many targets dịch chuyển | Hash mapping đã đổi | Dry-run/new ownership map, migration |
| HA alerts gửi hai notifications | `replica` còn trong alert identity | Alertmanager labels, `alert_relabel_configs` |
| Alerts của hai incidents bị gộp | Đã bỏ nhầm `cluster/shard/service` | Alert labels/Alertmanager routing |
| Global SLO sai sau shard migration | Missing population, double counted old/new | Source inventory, cutover timestamps, labels |
| Historical graph chỉ có từ ngày đổi shard | Old local TSDB vẫn ở shard trước | Query tier/historical migration plan |
| Global federation `up=1` nhưng app DOWN | Source Prometheus khỏe, exporter không khỏe | Per-shard upstream `up` |
| Shard query thấy series nhưng Global No data | Federation selector/filter/lag | `/federate`, `match[]`, external labels |
| Remote-write storage có hai copies | A/B cùng gửi, không có HA dedup at destination | Remote labels/receiver policy |
| Global rule tính thiếu error ratio | Query tier chỉ thấy một số shards | Expected source inventory |
| Cả HA pair OOM | Common-mode cardinality explosion | Metric labels, Head created-series rate |
| Một replica chạy khác rules vì rollout drift | Config/version không đồng nhất | Rule files, `/rules`, versions, logs |
| Replica B Ready nhưng không có samples mới | Target network/SD/trust failure | `up` và sample freshness trên B |
| Query/alerts cùng sụp khi query tier hỏng | Query tier không HA hoặc clients pin endpoint | Query endpoint failover topology |

### 18.2. Sự cố “mất một replica”

Quy trình:

1. Xác nhận replica nào mất (cluster/shard/replica identity, timestamps).
2. Kiểm tra replica cùng shard có `up`/raw samples và rule evaluations không.
3. Xác nhận global query/remote storage/query tier còn dùng được bản còn lại **không double-count**.
4. Kiểm tra Alertmanager notifications còn đúng theo service identity.
5. Xem logs, OOM/disk/network/config của replica chết; không sửa WAL/blocks bằng tay.
6. Phục hồi process/volume với restart/replay phù hợp và quan sát resync/freshness.
7. Thử truy vấn sau khi cả hai replicas trở lại: không có series collision/duplicate.
8. Ghi nguyên nhân và kế hoạch ngăn sự cố chung.

**Không cần di chuyển target ownership từ shard 0 sang shard 1** chỉ vì `shard0-a` chết, nếu `shard0-b` đã là HA replica đang scrape. Di chuyển tùy tiện có thể sinh duplicate/unexpected labels.

### 18.3. Sự cố “mất cả shard”

Tình huống `shard0-a` và `shard0-b` đều chết:

1. Kích hoạt incident **observability coverage degraded**; không báo business traffic giảm là bình thường.
2. Liệt kê expected targets của shard 0 để xác định services mất telemetry.
3. Kiểm tra common-mode failure: AZ, network, credentials, config, cardinality/OOM, disk.
4. Xem khả năng **khôi phục HA pair** hoặc failover ownership theo runbook đã phê duyệt.
5. Nếu cần tái phân công targets sang shard khác, kiểm tra capacity/headroom của shard nhận, external labels và query identity.
6. Cảnh báo SLO toàn hệ thống có thể **không đủ input**; dùng monitoring ngoài và ghi rõ data gap.
7. Sau phục hồi, kiểm tra timestamp gaps/series churn và lịch sử ở TSDB/remote store.
8. Điều tra vì sao hai replicas cùng mất; điều chỉnh fault-domain separation.

**Không tự đổi all targets sang shard 1** khi shard 1 đang gần RAM/IOPS limit, vì có thể gây lỗi cascade làm mất cả hệ thống.

### 18.4. Sự cố “HA chưa failover ở dashboard”

Nếu A chết nhưng B vẫn scrape:

- Nếu Grafana trỏ trực tiếp A, datasource còn phụ thuộc A.
- Nếu Global federate A/B, Global có thể còn B nhưng query selector `replica="a"` bỏ B.
- Nếu remote backend chưa cấu hình HA dedup/failover đúng, query result có thể trống/đếm đôi.

Sửa ở **query path/routing** với backend hỗ trợ, không chỉ khởi động thêm Prometheus C cùng config. Tạo thêm C không tự sửa dashboard đang pin A.

### 18.5. Sự cố “RPS x2 sau rollout”

Thử trên query tier:

~~~promql
sum by (cluster, shard, replica) (
  rate(http_requests_total[5m])
)
~~~

Nếu A/B của cùng shard có rates gần nhau, tổng across all replicas có thể gấp đôi logic. Kiểm tra:

1. Số replicas thực và external labels.
2. Backend có HA dedup đang bật không?
3. Có phát thêm duplicate từ **old single Prometheus** trong dual-run không?
4. Query có lựa chọn datasets logic đúng không?
5. Recording rule output có đã bị tổng hợp sai trước khi đến dashboard không?

Không khắc phục bằng cách chia đôi cuối cùng **mọi** KPI, vì khi một replica mất, số sao chép không đồng đều; kết quả lại sai. Sửa nguyên nhân duplication tại source selection/dedup layer.

### 18.6. Sự cố “mất target sau tăng shards”

Với hashmod:

1. Xác nhận tất cả shards dùng **cùng universe targets** từ discovery.
2. Xác nhận modulus **cùng một giá trị**, keep regex đúng shard ID.
3. Xác nhận source labels used for hash stable, nhất là `__address__`/UID.
4. Xác nhận A/B của mỗi shard có cùng config.
5. So inventory expected với union of observed target sets.
6. Kiểm tra targets thuộc **đúng một shard** và có đủ HA replicas.
7. Nếu cần rollback, tính ảnh hưởng cutover/historical labels trước.

Đừng dùng `count(up)` của một shard để kết luận “không thiếu targets”, vì chính target bị loại khỏi discovery không có `up` series để đếm.

### 18.7. Sự cố “recording/alerts toàn hệ thống khác trước”

Khả năng:

- Rule đã chuyển từ one-process full dataset sang một shard **partial dataset**.
- Global query chưa dedup replicas, tạo recorded metric gấp đôi.
- Khi đổi shard, `shard` label mới làm group-by khác.
- Lệch evaluation cadence/scrape windows tạo những khoảng samples không đủ.
- Alert relabeling bỏ quá nhiều labels hoặc chưa bỏ `replica`.

Đối chiếu **raw numerator/denominator và labels ở từng shard/replica**, sau đó so recorded outputs và alert labels. Không chỉ so một tỷ số cuối vì tử/mẫu có thể cùng bị nhân đôi.

### 18.8. 12 bước runbook khi cần quyết định mở rộng

1. Ghi workload hiện tại và growth forecast: targets, active series, samples/s, churn, rule/query QPS.
2. Phân loại vấn đề: **availability**, **ingestion capacity** hay **query isolation**.
3. Đo headroom CPU/RAM/IOPS/network và WAL replay RTO.
4. Nếu chủ yếu thiếu availability, thiết kế HA pair với independent fault domains.
5. Nếu chủ yếu quá tải scrape/TSDB, thiết kế target shards và cân load by series/throughput.
6. Nếu cả hai, chọn topology \(S\times R\), reserve resources cho mỗi process.
7. Xác nhận source/external labels và HA dedup/alert routing contracts.
8. Tách local per-target rules khỏi global SLO rules cần đủ population.
9. Dựng canary/dual-run tách dữ liệu; tránh đánh đồng old/new metrics.
10. Fault-inject một replica và cả một shard trong môi trường thích hợp.
11. So query correctness/coverage, alert notifications, storage and replay SLO.
12. Rollout có rollback, owners và monitoring kỳ review tiếp theo.

**Kết quả mong muốn:** biết vì sao cần mỗi Prometheus mới, mỗi process chịu tập targets nào và failure nào được bảo vệ. Nếu chưa trả lời được ba câu ấy, chưa đủ điều kiện mở rộng an toàn.

## 19. Câu hỏi và bài tập tự kiểm tra

1. “Nhân bản để dự phòng” khác “chia đích để phân tải” ở mục tiêu chính nào?
2. Khi tạo Prometheus B với **cùng** scrape configs như A, mỗi process có bao nhiêu targets so với trước?
3. Vì sao nhân bản HA có thể làm HTTP scrape traffic tới exporters tăng gần gấp đôi?
4. Khi phân 400 targets thành hai shards, mỗi shard có 200 targets, điều gì xảy ra khi shard 1 chết và không có HA?
5. Nếu có bốn Prometheus processes, có đủ kết luận chúng tương đương 4 shards không?
6. Điểm khác giữa local TSDB của hai HA replicas và shared filesystem là gì?
7. Time-series identity được xác định bởi metric name và thông tin gì?
8. Nếu A/B cùng scrape một exporter vào hai local TSDB độc lập, timestamp của chúng có bắt buộc bằng nhau không?
9. Tại sao `sum without(replica)(rate(metric[5m]))` không phải phép HA dedup?
10. `replica` external label mang ý nghĩa gì trong HA pair?
11. `shard` external label mang ý nghĩa gì?
12. `cluster`, `shard`, `replica` nên có uniqueness/ownership contract ra sao?
13. Vì sao local query trên shard0-a có thể không hiện labels chỉ được khai báo trong `global.external_labels`?
14. Một replica gửi alert `replica=a` và bản B gửi `replica=b` có thể tạo vấn đề gì?
15. `alert_relabel_configs` dùng để bỏ label replica khi gửi alerts có tự dedup PromQL data không?
16. Alertmanager HA giúp dự phòng phần nào, có thể thay Prometheus scrape HA không?
17. Hai replicas cùng node/AZ có bảo vệ được sự cố mất node/AZ đó không?
18. Kể ba common-mode failures ảnh hưởng cả HA pair dù có hai processes.
19. Mục tiêu của target ownership trong sharding là gì?
20. Vì sao “mỗi target đúng một shard” không đồng nghĩa “mỗi target chỉ được một process scrape”?
21. Thứ tự nào trong `relabel_configs` khiến shard 0 giữ target có `owner_shard=0`?
22. `action: labeldrop` sau keep có vai trò gì trong mẫu lab?
23. `hashmod` dựa trên `__address__` có bảo đảm hai targets phân đều vào hai shards không?
24. Khi đổi modulus từ 2 sang 3, vì sao phải coi là migration?
25. Vì sao phân chia theo số targets bằng nhau vẫn có thể lệch RAM/samples/s?
26. Với \(S=4\), \(R=2\), có bao nhiêu Prometheus scrape processes?
27. Nếu raw logical ingestion \(I=80.000\) samples/s chia đều 4 shards, mỗi process ingest xấp xỉ bao nhiêu?
28. Với dữ liệu câu 27, tổng samples/s append qua 8 local Prometheus processes xấp xỉ bao nhiêu?
29. Với 600 targets scrape 15s, 2 HA replicas, tổng HTTP scrape requests/s xấp xỉ bao nhiêu?
30. Tăng \(S\) từ 2 lên 4 với cùng tập targets và \(R=2\) có tự tăng tổng scrape requests/s không?
31. Tăng \(R\) từ 1 lên 2 với cùng targets và intervals thường làm tổng scrape requests/s biến đổi thế nào?
32. Công thức \(P(\mathrm{shard\ down})=p^R\) đòi giả thiết nào quan trọng?
33. Vì sao công thức availability lý tưởng không thể dùng làm SLA production?
34. Khi `shard0-a` chết nhưng `shard0-b` còn sống, có cần chuyển các targets sang shard 1 không?
35. Nếu Grafana datasource pin vào `shard0-a`, `shard0-b` còn sống có đủ để Grafana query thành công không?
36. Khi cả hai replicas của shard 0 chết, Global có thể vẫn trả RPS đúng/không? Vì sao?
37. Sự khác nhau giữa “exporter DOWN” và “Prometheus replica DOWN” là gì?
38. Trong lab, `exporter0` được scrape bởi những Prometheus nào?
39. Trong lab, `exporter1` được scrape bởi những Prometheus nào?
40. Trong lab, Counter của exporter0 tăng 9 OK+1 error mỗi 5s; RPS logic là bao nhiêu?
41. Với exporter1 tăng 18 OK+2 error mỗi 5s, RPS logic là bao nhiêu?
42. Tổng RPS logic và tỷ lệ lỗi toàn lab là bao nhiêu?
43. Khi Global federate cả bốn HA replicas nhưng không dedup, naive `sum(rate(...))` kỳ vọng bao nhiêu RPS?
44. Vì sao error ratio naive trong lab vẫn có thể bằng 10% dù RPS bị nhân đôi?
45. Trong lab, lựa chọn `{replica="a"}` cho kết quả gần đúng khi nào, và nó thiếu điều gì?
46. Một phép `or on(...)` giữa replica A và B giải quyết được bài toán gì và **không** giải quyết được bài toán nào?
47. Khi dừng `shard0a`, `shard0b` còn gì? Global federation `up` có thể thay đổi thế nào?
48. Khi dừng cả `shard0a` và `shard0b`, Global có thể bị sai về population như thế nào?
49. Vì sao `up=1` của federation target không chứng minh exporter trong shard đang khỏe?
50. Tại sao chuyển target sang shard mới có thể làm lịch sử metric bị chia thành hai identities?
51. Một recording rule global bị tính trên dữ liệu **chưa dedup** có thể gây hậu quả gì?
52. Làm sao Alertmanager dedup khác với query layer HA dedup?
53. Nếu toàn bộ shard 1 biến mất khỏi discovery, chỉ query `sum(rate(...))` có phát hiện không?
54. Vì sao không xóa live WAL/blocks hoặc dùng shared TSDB writable khi cần HA?
55. Nêu năm bước tối thiểu của rollout an toàn từ single Prometheus sang 2 shards ×2 replicas.

**Đáp án định hướng:**

- (1) Availability vs giảm ingestion/Head load trên từng process. (2) Cả A và B vẫn scrape toàn bộ targets. (3) Mỗi replica thực hiện lượt HTTP scrape riêng.
- (4) Không còn scrape 200 targets shard1. (5) Không: có thể là 4 replicas cùng một dataset. (6) Mỗi replica có WAL/Head/blocks/volume độc lập, không cùng ghi một path.
- (7) Toàn bộ label pairs. (8) Không, lịch scrape lệch pha. (9) `sum` cộng hai replica rates dù bỏ label khỏi grouping.
- (10) Replica ID của cùng shard. (11) Target ownership partition ID. (12) `cluster` phân biệt cụm, `shard` phân hoạch, `replica` phân biệt A/B, stable và không trùng ngoài ý muốn.
- (13) External labels được thêm trong external communication, không nhất thiết thành labels của local raw series. (14) Alerts khác fingerprint có thể duplicate notifications.
- (15) Không, chỉ xử lý alert labels outbound. (16) Bảo vệ đường xử lý notifications, không scrape exporter thay Prometheus.
- (17) Không bảo vệ node/AZ chung. (18) Network/DNS chung, cùng config sai, cardinality/OOM hoặc exporter/backend lỗi.
- (19) Đảm bảo mọi expected target được phân vào shard phù hợp, không thiếu hoặc overlap ngoài HA. (20) Mỗi shard có \(R\) HA replicas đều scrape cùng targets.
- (21) `source_labels:[owner_shard], regex:"0", action:keep`. (22) Loại nhãn partition khỏi ingested business series nếu không cần.
- (23) Không. (24) Modulo đổi ownership của nhiều targets. (25) Exporters có series count, cadence và payload khác nhau.
- (26) \(4\times2=8\). (27) \(80.000/4=20.000\) samples/s. (28) \(2\times80.000=160.000\) samples/s, chưa overhead.
- (29) \(600\times2/15=80\) scrapes/s. (30) Không, nếu R và tập target/cadence không đổi. (31) Gần gấp đôi.
- (32) Lỗi replica độc lập, p phù hợp và R replicas. (33) Common-mode failures, network/AZ/config và query/alerts còn ràng buộc.
- (34) Không, B vốn scrape nhóm 0. (35) Không, cần query endpoint failover hoặc query tier phù hợp.
- (36) Có thể trả một số từ shard còn lại, nhưng **không đủ** đại diện toàn cluster. (37) Exporter DOWN → upstream `up=0` ở cả replicas; process DOWN → source federation endpoint unavailable.
- (38) `shard0a` và `shard0b`. (39) `shard1a` và `shard1b`. (40) 10/5=2 RPS.
- (41) 20/5=4 RPS. (42) 6 RPS; 3/30=10% errors. (43) 12 RPS. (44) Tử và mẫu bị nhân đôi cùng tỷ lệ khi hai replicas khỏe và dữ liệu cân đối.
- (45) Khi các replicas A của mọi shard khỏe; không tự failover sang B. (46) Có thể fallback khi A **vắng mặt** theo matching labels; không dedup lịch sử, sửa freshness/gaps hay hỗ trợ full shard loss.
- (47) B tiếp tục scrape exporter0; Global `up` của source shard0a có thể thành 0. (48) Mất toàn bộ nhóm 0 nhưng Global vẫn tính shard1.
- (49) Một Prometheus nguồn có thể khỏe trong khi exporter nó scrape DOWN. (50) `shard` hoặc source identity mới là một phần metric identity ở query/backend.
- (51) Recorded metric có thể lưu giá trị đã nhân đôi, downstream dedup không sửa phép cộng đã sai. (52) Dedup alerts theo labels/fingerprint vs dedup raw metric replicas theo identity/time series.
- (53) Không, query chỉ cộng những series đang có; cần inventory expected. (54) TSDB concurrency/recovery/data loss risk, phải dùng volume riêng/backup đúng quy trình.
- (55) Inventory; partition plan; HA pair independent fault domains; canary data/query/dedup/alerts; failure tests, cutover/rollback và historical retention plan.

## 20. Checklist thiết kế HA và sharding

### 20.1. Trước khi thêm Prometheus

- [ ] Đã xác định vấn đề chính là **availability**, **ingestion/TSDB capacity** hay **query isolation**.
- [ ] Có baseline targets, samples/s, Head series/churn, CPU/RAM/IOPS/network và rules/query SLO.
- [ ] Có expected target inventory độc lập với các series `up` hiện diện.
- [ ] Có growth forecast, fault-domain/RTO/RPO và ngân sách/độ trễ rollout.
- [ ] Không áp dụng số series tối đa “kinh nghiệm truyền miệng” như một hard limit của Prometheus.

### 20.2. HA replication

- [ ] Hai replicas của mỗi shard có cùng target ownership, scrape jobs, relabel rules và metric label semantics.
- [ ] Replicas có TSDB volumes riêng, không cùng ghi WAL/Head/blocks.
- [ ] Đặt replicas trên independent nodes/AZ/fault domains đủ bảo vệ sự cố đã chọn.
- [ ] Mỗi replica đủ CPU/RAM/disk/network để scrape và đánh giá rules của toàn shard.
- [ ] `external_labels.cluster/shard/replica` có identity contract thống nhất.
- [ ] Query/backend có HA dedup/failover thực sự, không dùng `sum without(replica)` như dedup.
- [ ] Alertmanager nhận alert identity đồng nhất từ replicas, chỉ bỏ nhãn replica khi hợp lý.
- [ ] Thử dừng từng replica và quan sát dữ liệu/notifications end-to-end.

### 20.3. Target sharding

- [ ] Mọi expected target được gán **đúng một logical shard**, trừ overlap chủ đích có kiểm soát.
- [ ] Hai replicas của cùng shard dùng cùng partition key/hash/keep regex.
- [ ] `hashmod`/discovery outputs đã được dry-run, kiểm tra distribution theo samples/s và active series.
- [ ] Tăng/giảm modulus có cutover plan vì ownership có thể thay đổi.
- [ ] Target assignments không dựa vào IDs biến động liên tục nếu không có migration policy.
- [ ] Monitoring per shard theo targets, samples/s, cardinality, churn, CPU/RAM và WAL.
- [ ] Khi mất cả shard có plan phục hồi hoặc reassign có kiểm tra capacity headroom.
- [ ] Không chạy global service-level rules trên một shard partial dataset rồi gọi là toàn hệ thống.

### 20.4. Query, recording, alerts và SLI

- [ ] Grafana/global API thấy **đủ shards** và **một logical copy mỗi source**.
- [ ] Query labels `job/instance/cluster/shard/replica` có contract rõ, `honor_labels` đúng ở federation.
- [ ] Không có duplicate từ cả old Prometheus và new shards trong dual-run.
- [ ] SLO numerator/denominator tính trên cùng population đã dedup, không điền zero cho missing shards.
- [ ] Một recorded metric đã bị double-count không bị downstream “sửa” bằng chia đôi tùy tiện.
- [ ] Local per-target alerts và global aggregate alerts có owner/điểm chạy rõ.
- [ ] Alertmanager routing/grouping và duplicate notifications được test cả khi một replica chết.
- [ ] Monitoring độc lập phát hiện khi Prometheus/query tier mất hoàn toàn.

### 20.5. Storage, bảo mật và migration

- [ ] Có retention/backup/replay plan cho từng TSDB; không dùng shared writable volume.
- [ ] Volume/network/TLS/auth/secrets được cấu hình tương đương trên tất cả HA replicas.
- [ ] External labels không chứa token/PII, không dùng labels tự khai báo làm authorization.
- [ ] Remote write queues và backend HA/retention/dedup được benchmark nếu có.
- [ ] Dữ liệu lịch sử khi đổi shard hoặc source labels đã có phương án query/migration/rollback.
- [ ] Không chạy canary không cách ly gây double-count vào production metrics/alerts.
- [ ] Có test single replica loss, full shard outage, exporter outage, query tier outage.
- [ ] Sau rollout, dữ liệu đúng, alerts đúng, scrape coverage đủ và resource headroom được đo lại.

## 21. Tài liệu tham khảo và kết luận

Các tài liệu nên đọc theo đúng phiên bản phần mềm đang triển khai:

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) — `scrape_configs`, `external_labels`, `relabel_configs`, `hashmod`, `alert_relabel_configs`, timeouts và limits.
- [Prometheus — Federation](https://prometheus.io/docs/prometheus/latest/federation/) — `/federate`, `match[]`, `honor_labels: true`, hierarchical federation.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/) — định danh time series bằng metric name và labels.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/) — labels `job` và `instance`, scrape targets.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/) — recording metrics, scope và evaluation.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) — `for`, alert labels và cấu hình rules.
- [Prometheus — Alertmanager](https://prometheus.io/docs/alerting/latest/alertmanager/) — grouping, inhibition, silences, duplicate notifications và HA deployment.
- [Prometheus — Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/) — `sum by/without`, `or on` và vector matching.
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate`, `increase` và counter resets.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/) — Head, WAL, chunks, blocks, retention, TSDB limitations.
- [Prometheus — Remote storage integrations](https://prometheus.io/docs/prometheus/latest/storage/#remote-storage-integrations) — remote write/read, gửi metrics đến backend.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/) — queue/shards/retries, WAL và shipping overhead.
- [Prometheus — Instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/) — metric label cardinality và trách nhiệm source.
- [Prometheus — Security model](https://prometheus.io/docs/operating/security/) — HTTP/API trust boundaries và xác thực.
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/) — cấu hình datasource và PromQL queries trên nhiều lớp.

**Kết luận:** **Nhân bản HA** nghĩa là **nhiều Prometheus thu thập cùng tập targets để có bản dự phòng**; nó tăng tổng scrape/TSDB cost và đòi hỏi query/alert dedup. **Chia đích bằng sharding** nghĩa là **mỗi shard sở hữu một tập targets khác nhau để giảm ingestion/Head load trên một process**; nó không tạo dự phòng cho shard chết. Muốn cả hai, thiết kế \(S\) shards × \(R\) replicas, mỗi instance có TSDB độc lập, nhãn `cluster/shard/replica` nhất quán, phân hoạch target đủ và cân bằng, query layer nhìn **đủ shards và chỉ một bản logic của mỗi HA pair**, Alertmanager dedup thông báo đúng identity, cùng cảnh báo coverage khi mất cả shard. **Thành công không được đo bằng số Prometheus Pods**, mà bằng việc dữ liệu đầy đủ, SLO/alerts đúng, một lỗi đơn lẻ không làm mất năng lực quan sát cam kết, và tải ingestion thực sự được phân bố theo kế hoạch.
