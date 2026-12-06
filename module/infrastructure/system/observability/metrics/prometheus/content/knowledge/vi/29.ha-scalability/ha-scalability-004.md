# Khử trùng lặp ở tầng truy vấn hoặc hệ thống nhận có hỗ trợ

## 1. Bài toán HA: hai nguồn đều đúng nhưng tổng requests bị nhân đôi

Một cụm production chạy hai Prometheus độc lập để tăng độ sẵn sàng:

- Prometheus A và B cùng scrape những targets với cùng cấu hình, ví dụ `checkout:8080`.
- Cả hai ghi `http_requests_total`, `up` và `http_request_duration_seconds_bucket` vào TSDB riêng.
- Grafana cần một góc nhìn duy nhất khi một trong hai Prometheus restart hoặc gặp sự cố.
- Dữ liệu có thể được đọc qua **query layer** như Thanos Querier hoặc được cả hai Prometheus đẩy tới **remote-write receiver** như Grafana Mimir.

Giả sử hai Prometheus cùng quan sát service checkout có lưu lượng thực là 1.000 requests/s. Một query tổng hợp không nhận biết HA có thể tính **2.000 requests/s**, vì cả hai replicas cùng đại diện cho một tập targets.

Vậy làm thế nào vừa giữ hai nguồn giám sát dự phòng, vừa tránh đếm đôi?

Có hai lựa chọn chủ đạo:

1. **Khử trùng lặp lúc truy vấn (query-time deduplication):** lưu/đọc dữ liệu từ nhiều replicas, sau đó query layer nhận diện nhãn replica và hợp nhất các series trùng logic trước khi đánh giá tổng hợp PromQL.
2. **Khử trùng lặp tại nơi nhận (ingestion-time deduplication):** hệ thống remote-write receiver có HA tracker, chọn một replica leader để chấp nhận samples và loại bỏ samples từ replica còn lại; khi leader ngừng gửi thì chuyển replica.

**Hai cơ chế hoạt động ở hai thời điểm khác nhau, đòi hỏi nhãn và cách cấu hình khác nhau; không phải mọi Prometheus hoặc backend đều tự có khả năng này.**

Bài thuộc chương **HA và mở rộng**, chủ đề trực tiếp **“Khử trùng lặp ở tầng truy vấn hoặc hệ thống nhận có hỗ trợ”** trong module `OBSERVABILITY_METRICS_PROMETHEUS`. Nội dung kết nối scrape, TSDB, PromQL, labels, recording/alerting rules, remote write, Grafana và bài toán cardinality/hiệu năng. Không có `SPECIAL_NOTE` bổ sung.

### Mục tiêu học tập

Sau bài, người học có thể:

- Giải thích HA replicas khác với sharding và với replication nội bộ của backend.
- Nhận biết vì sao một lần `sum` qua hai replicas có thể đếm đôi.
- Thiết kế hai external labels: một nhãn **cluster/HA group chung**, một nhãn **replica riêng**.
- Giải thích dedup query-time trong **Thanos Querier**, các lựa chọn `--query.replica-label`, `dedup` và thuật toán `penalty`/`chain`.
- Giải thích dedup ingestion-time trong **Grafana Mimir HA tracker** (hoặc receiver có hỗ trợ tương tự), leader election và failover.
- Hiểu vì sao Mimir mặc định dùng `cluster` và `__replica__`, còn Thanos có thể dùng `replica` theo cấu hình.
- Phân biệt HTTP `202 Accepted` khi Mimir từ chối một non-elected HA replica với lỗi ingest thật.
- Nêu hệ quả về chi phí lưu trữ, băng thông, query CPU, continuity, RPO và độ chính xác của `rate`.
- Viết một lab cô lập với hai Prometheus và Thanos Querier; so `dedup=false`/`dedup=true`.
- Tránh cách khử trùng lặp sai như `sum without(replica)`, chia đôi kết quả hoặc dùng `max` thay backend HA tracker.
- Chẩn đoán số liệu đếm đôi, series mất, chuyển leader, label mismatch, mixed remote-write requests, out-of-order và Grafana datasource không bật dedup.
- Chọn kiến trúc và checklist triển khai/kiểm chứng theo hệ thống thực.

## 2. “Trùng lặp” có nhiều nghĩa; chỉ một số là trùng HA

Một time series Prometheus được định danh bằng **tên metric và tập labels**. Các samples thuộc series có timestamps và values.

Ví dụ hai replicas:

```text
http_requests_total{
  job="checkout",
  instance="checkout-1:8080",
  cluster="prod-east",
  replica="a"
} 120000

http_requests_total{
  job="checkout",
  instance="checkout-1:8080",
  cluster="prod-east",
  replica="b"
} 120006
```

Ở mức **Prometheus data model**, đây là **hai series khác nhau** vì khác `replica`. Ở mức nghiệp vụ, chúng cùng mô tả một target/application, chỉ bị scrape bởi hai Prometheus dự phòng.

### 2.1. Bốn loại “trùng”

| Tình huống | Có thể khử trùng lặp HA? | Lý do |
| --- | --- | --- |
| Hai Prometheus scrape cùng target và scope, khác nhãn replica | **Có, nếu backend/query layer hỗ trợ** | Hai nguồn dự phòng cho cùng logical signal |
| Hai instances checkout phục vụ các requests khác nhau | **Không** | Hai workloads độc lập; cần cộng rates |
| Cùng một counter sample gửi lại qua retry remote write | Backend cần xử lý idempotency/duplicate timestamps | Không nhất thiết liên quan HA replicas |
| Mimir lưu một sample trên nhiều ingesters do replication factor | **Không phải dedup HA nguồn** | Replication nội bộ để đảm bảo độ bền backend |

### 2.2. HA không phải sharding

**HA replication:** A và B cùng scrape tập targets giống nhau; một trong hai có thể thay thế khi đối tác lỗi.

**Sharding:** A scrape targets 1–1000, B scrape targets 1001–2000; dữ liệu của hai shards khác nhau, **không được loại một shard như replica**.

Nếu cấu hình HA dedup nhầm hai shards là cùng replica group, bạn sẽ **mất một phần metrics thật**.

### 2.3. HA không có nghĩa samples của A và B giống hệt

Hai Prometheus thường scrape lệch nhau vài giây, có thể gặp timeout, jitter, restart, WAL differences hoặc staleness markers khác nhau. Không kỳ vọng các timestamps/values byte-for-byte giống nhau:

```text
A: t=10:00:00 v=100; t=10:00:15 v=120; t=10:00:30 v=142
B: t=10:00:04 v=104; t=10:00:19 v=126; t=10:00:34 v=147
```

Khử trùng lặp HA đúng phải hiểu rằng **hai streams đại diện một logical signal**, không chỉ xóa các samples có cùng timestamp.

### 2.4. Dedupe phải theo scope

Một cặp HA chỉ cùng logical signal nếu các thuộc tính nghiệp vụ giống nhau: `tenant`, `cluster`, `environment`, `job`, `instance`, `service` và các metric labels thực. Chỉ nhãn `replica` được phép dùng để phân biệt hai bản sao của **cùng nhóm**.

Hai clusters khác nhau có cùng `instance="api:8080"` tuyệt đối không nên được gộp thành một series chỉ vì cùng tên instance.

## 3. Vì sao chỉ chạy hai Prometheus chưa đủ để có một dashboard đúng?

```mermaid
flowchart TD
    E["Exporter checkout"] -->|"scrape"| PA["Prometheus A<br/>replica=a"]
    E -->|"scrape"| PB["Prometheus B<br/>replica=b"]
    PA --> Q["Query layer / backend"]
    PB --> Q
    Q --> G["Grafana"]
```

Việc đưa cả hai sources vào query path có thể làm biểu đồ chứa hai series. Nếu Grafana hoặc PromQL cộng chúng mà không biết đây là HA replicas, tổng sai.

### 3.1. Ví dụ `up`

Tại query layer chưa dedup:

```text
up{job="checkout",instance="checkout:8080",cluster="prod-east",replica="a"} 1
up{job="checkout",instance="checkout:8080",cluster="prod-east",replica="b"} 1
```

Query:

```promql
sum(
  up{job="checkout",cluster="prod-east"}
)
```

trả **2**, nhưng mục tiêu là đếm **một logical target đang up**.

Nếu query layer đã nhận diện `replica` và hợp nhất đúng, tại tầng tính PromQL chỉ còn một logical series, nên `sum` trả **1**.

### 3.2. Với counter nghiêm trọng hơn

Giả sử mỗi replica đo `rate(http_requests_total[5m]) ≈ 1000 requests/s` cho cùng checkout traffic. Khi chưa dedup:

```promql
sum(
  rate(http_requests_total{service="checkout"}[5m])
)
```

có thể ra khoảng **2000 requests/s**.

Một dashboard đẹp với số liệu sai có thể gây nhầm lẫn về tải, SLO error budget, autoscaling hoặc capacity planning.

### 3.3. Vì sao `sum without(replica)` không phải HA dedup?

```promql
sum without(replica) (
  up{cluster="prod-east",job="checkout"}
)
```

phép `sum` **vẫn cộng cả hai giá trị 1 + 1 = 2**. Nó chỉ loại nhãn `replica` khỏi grouping key, không “chọn một trong hai”.

Tương tự:

```promql
sum without(replica) (
  rate(http_requests_total[5m])
)
```

vẫn đếm đôi traffic nếu A và B cùng scrape.

### 3.4. Vì sao không chia kết quả cho 2?

```promql
sum(rate(http_requests_total[5m])) / 2
```

Có thể tình cờ đúng khi đúng hai replicas hoạt động, không missing samples và cùng scrape scope. Nếu một replica down, bạn còn 1.000 requests/s mà chia 2 thành 500. Nếu ba replicas hoặc label mismatch, phép chia càng sai.

**Không dùng số replica cố định để sửa double count.**

### 3.5. Vì sao `max without(replica)` chỉ là mẹo rất hẹp?

```promql
max without(replica) (
  up{job="checkout"}
)
```

với một instant gauge `up` 0/1 có thể cho ra 1 nếu bất kỳ replica nào thấy target up. Nhưng:

- Nó chọn giá trị lớn nhất, không tái dựng chuỗi thời gian liên tục.
- Với counters, một replica có thể đếm cao hơn vì scrape timing; lấy max không tương đương merge samples.
- Với histogram quantiles, chọn max không là tổng hợp phân phối đúng.
- Khi replica có sample stale, missing hoặc khác cadence, quyết định theo từng thời điểm có thể gây discontinuity.
- Alerting semantics `up` “ít nhất một replica up” khác `up` “target thật up từ góc nhìn HA đã dedup”.

Dùng các toán tử PromQL theo semantics mong muốn, **không gọi chúng là cơ chế HA dedup tổng quát**.

## 4. So sánh hai nơi khử trùng lặp

```mermaid
flowchart TD
    T["Application/exporter"] --> A["Prometheus A"]
    T --> B["Prometheus B"]
    A -->|"StoreAPI / objects / blocks"| Q["Thanos Querier"]
    B -->|"StoreAPI / objects / blocks"| Q
    Q -->|"Merge HA series at query time"| G["Grafana"]
    A -->|"remote_write"| M["Mimir Distributor + HA tracker"]
    B -->|"remote_write"| M
    M -->|"Elect one replica;<br/>drop other before storage"| S["Mimir Ingester/Storage"]
    S --> QM["Mimir Query API / Grafana"]
```

| Tiêu chí | Query-time (ví dụ Thanos Querier) | Ingestion-time (ví dụ Mimir HA tracker) |
| --- | --- | --- |
| Khi nào chọn một logical signal? | Khi người dùng/ruler thực hiện query | Khi receiver nhận remote-write requests |
| Dữ liệu từ A và B có thể được lưu? | **Có**, các nguồn riêng thường còn cả hai | **Thường chỉ từ elected replica** được ingest |
| Cách nhận diện HA | Nhãn replica được query layer cấu hình | Cluster + replica labels do receiver HA tracker hiểu |
| Mục tiêu chính | Che trùng và lấp gaps khi đọc | Tránh ingest/storage duplicate từ HA pair |
| Chi phí lưu trữ downstream | Có thể gần 2 lần nếu lưu hai bản raw | Giảm số samples/series ingest trùng |
| Chi phí mạng gửi từ Prometheus | Phụ thuộc topology; hai nguồn vẫn có data | Cả hai senders vẫn gửi request/traffic tới receiver |
| Khi leader/source lỗi | Query có thể chọn data replica còn lại | HA tracker đổi elected replica sau timeout |
| Truy vấn lịch sử của cả hai | Có thể vẫn còn | Non-elected samples đã bị drop, không tự lấy lại |
| Cấu hình phía query | Replica label, dedup enable/algorithm | Backend query thường thấy series đã loại replica label |
| Tính đầy đủ của failover | Tùy sample gaps/algorithm/StoreAPI availability | Có thể có gap trong thời gian election |
| Hỗ trợ mặc định của Prometheus lõi | Không tự merge từ hai remote sources | Không có Mimir HA tracker trong Prometheus core |
| Ứng dụng | Thanos Querier/HA-aware query layer | Mimir/Cortex/receiver có HA dedup rõ ràng |

**Điểm quyết định:** Không suy rằng cứ có nhiều replicas và remote write đến một endpoint thì backend mặc định dedup. Kiểm tra tài liệu/cấu hình **cụ thể của backend**.

## 5. Quy ước nhãn nguồn: cluster chung, replica riêng

Hai external labels cần phân biệt:

- **HA cluster ID:** giống nhau giữa các Prometheus replicas cùng scrape một target set.
- **Replica ID:** khác nhau giữa các Prometheus replicas cùng HA cluster.

Ví dụ quy ước dành cho Thanos Querier:

```yaml
# prometheus-a.yml — phần cấu hình liên quan
global:
  scrape_interval: 15s
  external_labels:
    cluster: prod-east
    replica: "a"
```

```yaml
# prometheus-b.yml — phần cấu hình liên quan
global:
  scrape_interval: 15s
  external_labels:
    cluster: prod-east
    replica: "b"
```

Cùng `cluster=prod-east` giúp hai series sau khi bỏ `replica` trở thành cùng logical group. Nhãn `replica` khác nhau giúp lưu/cửa sổ truy vấn phân biệt hai nguồn.

### 5.1. Quy ước của Mimir có mặc định khác

Grafana Mimir HA tracker hiện mặc định nhận:

- Cluster label name: `cluster`.
- Replica label name: `__replica__`.

Do đó một cặp tương thích Mimir mặc định:

```yaml
# Prometheus A gửi Mimir
global:
  external_labels:
    cluster: team-checkout-prod
    __replica__: "a"
```

```yaml
# Prometheus B gửi Mimir
global:
  external_labels:
    cluster: team-checkout-prod
    __replica__: "b"
```

Mimir có thể cấu hình lại nhãn theo tenant qua `ha_cluster_label` và `ha_replica_label`; dùng `replica` thay `__replica__` **chỉ khi backend cũng được cấu hình tương ứng**.

Không tự đổi sang `__replica__` cho Thanos nếu Thanos Querier đang được cấu hình `--query.replica-label=replica`; tên nhãn phải thống nhất đầu cuối.

### 5.2. External labels không ghi đè nhãn sẵn có

Nếu raw series đã có `cluster="staging"`, còn `global.external_labels.cluster="prod-east"`, Prometheus **giữ label cluster hiện có** khi gửi ra hệ thống ngoài. Nó không tự sửa thành prod-east.

Hậu quả: một request remote write có thể chứa series với cluster labels không đồng nhất, dẫn đến Mimir HA tracker xử lý sai nếu dựa vào label của series đầu tiên trong request.

Tốt nhất kiểm tra instrumentation/target relabeling và normalize labels trước khi dựa vào HA dedup.

### 5.3. Nhãn replica phải ổn định nhưng khác nhau

Không dùng:

- Cùng `replica=a` cho cả A và B.
- Hostname chung của service load balancer làm replica ID.
- Dynamic timestamp/UUID mỗi lần khởi động.
- Giá trị từ exporter thay đổi theo request.
- Nhãn quá rộng như “environment=production” làm HA group ID duy nhất.

Hai replica cùng dùng một replica label value có thể bị backend coi là **cùng source**, không thể HA election/dedup đúng. Dynamic replica label gây churn, tạo time series identities mới và tăng cardinality.

### 5.4. Phân biệt nhiều HA groups

```text
cluster=prod-east,  replica=a
cluster=prod-east,  replica=b

cluster=prod-west,  replica=a
cluster=prod-west,  replica=b
```

Hai nhóm prod-east và prod-west **không được merge với nhau**, mặc dù đều có replica a/b. Trong hệ thống multi-tenant, identity HA group thường được tính trong phạm vi tenant; không trộn dữ liệu/nhãn từ tenants khác nhau.

### 5.5. Replica label trong local TSDB có thể không tồn tại

`global.external_labels` được áp dụng khi giao tiếp với hệ thống ngoài, không tự ghi vào mọi series ở TSDB local. Query:

```promql
up{replica="a"}
```

trên local Prometheus A có thể rỗng nếu `replica` chỉ là external label. Nhưng Thanos Sidecar/remote_write có thể thấy nhãn đó ở đường external.

## 6. Khử trùng lặp ở tầng truy vấn: mô hình Thanos Querier

Thanos Querier nhận dữ liệu từ nhiều StoreAPI endpoints, ví dụ:

- Thanos Sidecars cho Prometheus A/B.
- Store Gateways đọc object storage.
- Thanos Receive instances.
- Một Querier khác.
- Thanos Ruler có StoreAPI tương thích.

Querier biết một số labels đại diện **replica identity**. Khi dedup được bật, hai series chỉ khác nhau bởi những replica labels đó sẽ được **merge thành một logical time series** trong query path.

```mermaid
flowchart LR
    EA["Exporter"] --> PA["Prometheus A<br/>cluster=prod-east,replica=a"]
    EA --> PB["Prometheus B<br/>cluster=prod-east,replica=b"]
    PA --> SA["Thanos Sidecar A<br/>StoreAPI"]
    PB --> SB["Thanos Sidecar B<br/>StoreAPI"]
    SA --> Q["Thanos Querier<br/>--query.replica-label=replica"]
    SB --> Q
    Q -->|"dedup=true"| G["Grafana /api/v1/query"]
```

### 6.1. Ví dụ command

```bash
thanos query \
  --http-address="127.0.0.1:19092" \
  --grpc-address="127.0.0.1:19103" \
  --query.replica-label="replica" \
  --endpoint="127.0.0.1:19101" \
  --endpoint="127.0.0.1:19102"
```

Đây là **command lab minh họa**; StoreAPI endpoints 19101/19102 phải thực sự hoạt động trước. Trong production, phải bảo vệ network/gRPC/HTTP TLS/auth theo thiết kế.

### 6.2. Hai cách so query dedup

Không dedup:

```bash
curl -G -fsS 'http://127.0.0.1:19092/api/v1/query' \
  --data-urlencode 'query=up{job="ha-demo"}' \
  --data-urlencode 'dedup=false'
```

Có dedup:

```bash
curl -G -fsS 'http://127.0.0.1:19092/api/v1/query' \
  --data-urlencode 'query=up{job="ha-demo"}' \
  --data-urlencode 'dedup=true'
```

Tài liệu Thanos cho biết tham số `dedup` mặc định bật, **nhưng hiệu lực phụ thuộc replica labels được cấu hình đúng**. Nếu quên `--query.replica-label`, không nên kết luận dedup đang hoạt động chỉ vì gửi `dedup=true`.

### 6.3. Kết quả lý tưởng

```text
dedup=false:
  up{cluster="prod-east",replica="a",job="ha-demo",instance="checkout:8080"} 1
  up{cluster="prod-east",replica="b",job="ha-demo",instance="checkout:8080"} 1

dedup=true:
  up{cluster="prod-east",job="ha-demo",instance="checkout:8080"} 1
```

Series sau dedup không còn nhãn replica để tránh người dùng phải xử lý riêng `a` và `b`. Query `sum by(cluster)(up{job="ha-demo"})` giờ có thể trả số logical targets đúng.

### 6.4. Không phải mọi cặp series khác nhau chỉ bởi replica đều nên merge

Nếu hai sources có data khác nhau do sharding sai, ScrapeConfigs khác, rules khác, labels collision hoặc multi-cluster scope sai, query layer có thể che những khác biệt thực. Quy tắc “chỉ khác replica label” là điều kiện cấu trúc, **chưa chứng minh hai nguồn thực sự giám sát cùng đối tượng**.

### 6.5. Cần suy nghĩ về metric identity trước và sau merge

Trước dedup:

```text
{cluster="prod-east",service="checkout",replica="a",...}
{cluster="prod-east",service="checkout",replica="b",...}
```

Sau loại nhãn replica để nhóm:

```text
{cluster="prod-east",service="checkout",...}
```

Nếu `cluster` cũng bị loại khỏi nhãn query do cấu hình sai, prod-east có thể merge với prod-west. **Chỉ cấu hình đúng replica label là nhãn được phép khác nhau**, không tùy tiện loại nhãn phân biệt workload.

## 7. Thanos algorithms: penalty khác chain, không “chọn nhanh nhất” chung chung

Tài liệu Thanos Querier hiện mô tả hai thuật toán dedup cho overlapping series.

| Thuật toán | Ý tưởng | Khi nào phù hợp |
| --- | --- | --- |
| `penalty` (mặc định) | Ưu tiên một replica một khoảng; tránh chuyển qua lại quá thường xuyên, có penalty window khi lấp gaps | **HA Prometheus replicas** scrape cùng targets với timestamps lệch |
| `chain` | Hợp các điểm 1:1 không dùng penalty, hữu ích khi các nguồn nhận được cùng dữ liệu | Một số deployment receiver-replication, **không hỗ trợ dedup HA groups** theo tài liệu |

### 7.1. Vì sao penalty?

HA Prometheus A và B scrape lệch nhau vài giây. Nếu query merger cứ đan xen từng sample của A/B, counter series có thể có steps nhỏ lạ hoặc apparent resets nếu timing khác nhau. Thuật toán penalty cố giảm việc “flap” liên tục giữa các sources, chỉ chuyển để lấp gap khi có tín hiệu phù hợp.

Điều này **không có nghĩa không bao giờ có gap**: khi một replica ngừng, penalty window, availability và scrape timing vẫn ảnh hưởng điểm có thể trả.

### 7.2. Vì sao chain không thay thế penalty cho HA?

`chain` hợp các điểm rất sát, không có penalty. Thanos docs nêu rõ **deduplication of HA groups is not supported by chain algorithm**. Nó hữu ích cho một số trường hợp receiver được replicate có cùng sample identities/timestamps, không phải lựa chọn mặc định để sửa mọi HA pair.

### 7.3. Tham số liên quan

```bash
# Tùy chọn dùng thuật toán mặc định penalty.
thanos query \
  --query.replica-label="replica" \
  --deduplication.func="penalty" \
  --endpoint="127.0.0.1:19101" \
  --endpoint="127.0.0.1:19102"
```

Các tham số listen addresses phải được thêm nếu triển khai nhiều Thanos services, như lab đầy đủ ở phần sau. Không xem đoạn lệnh rút gọn này là manifest production.

### 7.4. Partial response là vấn đề khác dedup

Thanos Querier có cơ chế **partial response** khi một StoreAPI không trả dữ liệu. Nếu cấu hình chấp nhận partial response, truy vấn có thể trả kết quả với warning và thiếu nguồn.

Kết quả `up=1` hay RPS thấp hơn sau failover có thể là do:

- Backend store/source bị thiếu.
- Partial response cho phép bỏ qua lỗi store.
- Dedup không được bật hoặc replica labels sai.
- Nguồn được chọn có gap.
- Đang query chỉ một replica.

**Bật dedup không biến partial response thành dữ liệu hoàn chỉnh.** Cần giám sát StoreAPI availability và warnings.

## 8. Query dedup trước hay sau `rate`, `sum`?

Với một hệ thống truy vấn HA-aware như Thanos Querier, dedup ở storage/queryable layer được áp để cung cấp logical series cho PromQL engine. Điều này khác với việc PromQL đã tính xong rates cho từng replica rồi chỉ bỏ nhãn replica bằng `sum`.

### 8.1. Cách tính mong muốn

```text
Raw HA replica series A/B
          |
          v
Dedupe at query layer by replica label
          |
          v
One logical counter series
          |
          v
rate(...[5m]) per logical series
          |
          v
sum by(service)(...)
```

### 8.2. Không nên tự giả lập bằng `max(rate(...))`

```promql
max without(replica) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

Đây là **chọn rate lớn nhất** giữa replicas, có thể đủ cho một dashboard giả định cụ thể nhưng **không tương đương sample-level HA merge**: nếu một replica missing hoặc có reset/gap, max có thể thiên lệch; nếu hai series khác workloads do label collision, còn nguy hiểm hơn.

### 8.3. Histogram và percentile

Nếu hai replicas cùng scrape các histogram buckets của service, việc `sum` bucket rates qua cả hai replicas trước khi dedup có thể nhân đôi counts/sums. Một phép `histogram_quantile` có thể tình cờ cho percentile gần tương tự khi nhân đều mọi bucket, nhưng đó **không chứng minh query đúng**; các differences/partial failures hoặc service mixes làm sai quan sát.

Đúng là xử lý replica ở query/receiver layer trước, sau đó mới aggregate histogram buckets theo `le`, `service` và các nhãn scope.

## 9. Khử trùng lặp tại hệ thống nhận: Grafana Mimir HA tracker

Trong mô hình ingestion-time dedup, hai Prometheus A/B cùng scrape và gửi `remote_write`. Hệ thống nhận **nhận diện cặp HA** qua cluster/replica labels, bầu một replica được chấp nhận cho mỗi HA group và loại samples từ replica còn lại.

```mermaid
flowchart LR
    E["Exporter checkout"] --> A["Prometheus A<br/>cluster=team-checkout,__replica__=a"]
    E --> B["Prometheus B<br/>cluster=team-checkout,__replica__=b"]
    A -->|"remote_write"| D["Mimir Distributor<br/>HA tracker"]
    B -->|"remote_write"| D
    D -->|"Accept elected replica"| I["Mimir Ingester/Storage"]
    D -->|"Drop standby samples"| X["Dedup event / 202"]
    I --> Q["Mimir Query API"]
    Q --> G["Grafana"]
```

Mimir mặc định dùng nhãn `cluster` để xác định nhóm Prometheus HA trong một tenant, `__replica__` để phân biệt các replicas. Elected replica có thể là A; miễn A vẫn gửi dữ liệu theo chính sách election, B tiếp tục gửi nhưng dữ liệu B không cần lưu.

### 9.1. Dữ liệu đã chấp nhận có nhãn gì?

Mimir **loại replica label khi ingest** và **giữ cluster label**. Vì vậy series được lưu thường có dạng:

```text
up{cluster="team-checkout-prod",job="checkout",instance="checkout:8080"} 1
```

không còn `__replica__="a"` hoặc `"b"`. Điều này giữ **series identity ổn định** khi elected source đổi. Không coi việc `__replica__` biến mất trong kết quả query là lỗi.

### 9.2. Prometheus A/B không cần leader scrape

A và B vẫn scrape độc lập, ghi TSDB local độc lập và gửi samples từ WAL độc lập. Leader do **receiver** chọn chỉ có nghĩa là một nguồn được chấp nhận để lưu; receiver không ngừng scrape ở source standby.

### 9.3. Khác biệt quan trọng

- Chi phí ingest/storage downstream giảm vì chỉ một nguồn được lưu.
- Cả **hai sender vẫn gửi HTTP remote_write**, nên network egress và sender CPU không tự giảm một nửa.
- Những samples standby đã bị loại **không thể truy vấn lại từ Mimir** nếu source elected có gap sau đó.
- Chuyển elected replica có một khoảng trễ, có thể thiếu samples.
- Cần bật HA tracker, không chỉ thêm labels rồi chờ backend tự đoán HA pair.

## 10. Ví dụ hai Prometheus gửi về một Mimir tenant

Phần common scrape targets (cùng một logical target set):

```yaml
scrape_configs:
  - job_name: checkout
    scrape_interval: 15s
    static_configs:
      - targets: ["checkout.internal:8080"]
```

Target là placeholder; cần service discovery và relabeling thực tế để bảo đảm **A/B scrape cùng scope**, không phải hai tập targets khác nhau.

### 10.1. Source A

```yaml
global:
  external_labels:
    cluster: team-checkout-prod
    __replica__: "a"

remote_write:
  - name: metrics-mimir
    url: "https://mimir-write.example.net/api/v1/push"
    authorization:
      credentials_file: "/etc/prometheus/secrets/mimir-write-token"
```

### 10.2. Source B

```yaml
global:
  external_labels:
    cluster: team-checkout-prod
    __replica__: "b"

remote_write:
  - name: metrics-mimir
    url: "https://mimir-write.example.net/api/v1/push"
    authorization:
      credentials_file: "/etc/prometheus/secrets/mimir-write-token"
```

**Lưu ý:** URL là minh họa; path ingest do provider/gateway công bố. Authentication có thể cần header tenant hoặc identity khác. Nhãn `cluster` là metadata/HA-group identity, **không phải credential hay tenant authorization**.

### 10.3. Không trộn `replica` và `__replica__` một cách tùy tiện

Nếu Thanos Querier được cấu hình `--query.replica-label=replica`, source phải dùng `replica` hoặc cập nhật flag. Nếu Mimir HA tracker dùng mặc định `__replica__`, source phải gửi `__replica__` hoặc cấu hình `ha_replica_label` ở backend. **Tên label là hợp đồng giữa source và hệ thống dedup.**

### 10.4. External labels và local TSDB

`global.external_labels` chỉ thêm labels khi Prometheus giao tiếp với bên ngoài nếu series chưa có key; chúng không tự xuất hiện trong `/api/v1/query` của TSDB local. Vì vậy một query local `up{__replica__="a"}` rỗng không chứng minh remote-write request thiếu label.

## 11. Bật HA tracker trên Mimir 3.x

Một trích đoạn cấu hình theo tài liệu Mimir hiện hành:

```yaml
# Mimir YAML snippet, KHÔNG phải một deployment file đầy đủ.
limits:
  accept_ha_samples: true

distributor:
  ha_tracker:
    enable_ha_tracker: true
    kvstore:
      store: memberlist
```

Cần kết hợp đúng deployment Mimir, tenant, authentication, memberlist/KV, ingesters và object storage. Với Mimir 3.0 trở lên, tài liệu khuyến nghị/dùng mặc định memberlist cho HA tracker; **Cortex và Mimir phiên bản cũ có thể dùng KV backend khác**.

### 11.1. Các cờ/tùy chọn tương ứng

```text
-distributor.ha-tracker.enable=true
-distributor.ha-tracker.cluster=cluster
-distributor.ha-tracker.replica=__replica__
```

Mimir cũng cho phép override tên labels theo tenant:

```yaml
limits:
  accept_ha_samples: true
  ha_cluster_label: cluster
  ha_replica_label: __replica__
```

Đừng paste hai blocks `limits` rời rạc vào YAML thực và kỳ vọng nó tự merge. Đây là các snippets **riêng để giải thích**; khi dùng phải đưa vào một cấu trúc cấu hình hợp lệ.

### 11.2. Kiểm tra trước khi đưa vào production

1. Chốt HA group identity với owner của các Prometheus pairs.
2. Bảo đảm A/B dùng cùng cluster ID và replica IDs khác nhau.
3. Xác nhận metrics thật **không có cluster/replica labels xung đột**.
4. Bật tracker cho đúng tenants.
5. Kiểm tra KV coordination health và elected replica.
6. Gửi một canary qua cả hai senders.
7. Query remote để xác minh một logical series không có replica label.
8. Thử failover có kiểm soát và đo sample gaps.
9. Giám sát ingest rejected reason, không chỉ HTTP 2xx.

## 12. HTTP 202 Accepted: không hẳn là lỗi

Theo tài liệu Mimir, khi batch từ **non-elected** replica bị loại, distributor có thể trả:

```text
HTTP 202 Accepted
replicas did not match, rejecting sample: replica=b, elected=a
```

Đây là dấu hiệu HA dedup đang hoạt động; sender nhận phản hồi 2xx nên không nhất thiết retry. Các samples từ B **không được lưu**, đúng theo policy.

| HTTP code | Ý nghĩa khả dĩ | Cách xử lý |
| --- | --- | --- |
| 200/2xx từ elected source | Backend chấp nhận payload | Query canary và ingest health |
| 202 non-elected replica | Dedupe đúng theo elected state | Không alert lỗi chỉ vì không phải 200 |
| 400 quá nhiều HA clusters | `max-clusters` quota hoặc label churn | Kiểm tra group naming, quota |
| 400 invalid/out-of-order | Lỗi samples/labels/protocol khác | Receiver logs và source identity |
| 401/403 | Authentication/tenant authorization | Secret, token, scope |
| 429 | Rate limit | Quota, retry/backoff |
| 5xx | Receiver/ingester/gateway lỗi | Kiểm tra backend health |

**HTTP 202 không chứng minh dữ liệu của standby đã được lưu.** Cần query canary từ elected replica; phản hồi 202 nói chính xác rằng standby đã bị bỏ qua.

### 12.1. Nếu toàn pipeline 2xx nhưng query không có dữ liệu?

Có thể bạn chỉ quan sát các 202 từ standby, còn elected source thật đang thiếu samples hoặc bị filter. Cũng có thể tenant/datasource sai, remote-write WAL lag, receiver index delay hoặc metric bị `write_relabel_configs` loại bỏ. Dựa vào **elected status + sample-rate + actual remote query** để chẩn đoán.

## 13. Failover của elected replica

Một timeline minh họa:

| UTC | A (elected) | B (standby) | Mimir |
| --- | --- | --- | --- |
| 10:00:00 | gửi | gửi | Chấp nhận A |
| 10:00:15 | gửi | gửi | Chấp nhận A |
| 10:00:20 | A ngừng gửi | B vẫn gửi | B có thể chưa được bầu |
| 10:00:35 | offline | gửi | Đang đợi điều kiện failover |
| 10:00:50 | offline | gửi | Sau timeout có thể elect B |
| 10:01:05 | offline | gửi | B được chấp nhận |

Các mốc là **ví dụ**, không phải số đo. Theo Mimir docs, `ha_tracker_failover_timeout` mặc định khoảng **30 giây** từ lần thấy elected replica; điều kiện thật phụ thuộc timestamps, KV update và scrape/send cadence.

### 13.1. Một lần scrape có thể mất khi chuyển

Với scrape 15s và defaults, tài liệu Mimir ước tính thường thiếu khoảng một lần scrape khi failover. Vì thế tài liệu khuyên `rate` window nên ít nhất **4 × scrape interval**, ví dụ `rate(metric[1m])` khi scrape 15s.

Đây là **khuyến nghị thực hành, không phải cam kết không mất mẫu**. Nếu network outage dài, queue lag hay data skew, khoảng thiếu có thể lớn hơn.

### 13.2. Elected replica không luôn cùng trạng thái Pod

A Pod có thể còn chạy và scrape exporters tốt, nhưng remote write bị backlog mất kết nối. Từ góc nhìn Mimir, A đã ngừng gửi; B có thể được bầu. HA tracker đánh giá **sự hiện diện dữ liệu đến receiver**, không đánh giá chỉ `up`/liveness của Pod.

### 13.3. Leader hồi phục không bắt buộc được bầu lại ngay

Nếu A trở lại, Mimir có thể vẫn giữ B elected cho tới khi B ngừng gửi/timeout hay điều kiện election phù hợp. Đây là chủ ý để giảm flapping; don't hardcode giả định “A luôn primary”.

### 13.4. Non-elected samples không được backfill tự động

Nếu standby B có samples trong khoảng A chết mà Mimir chưa elect B, chúng bị loại theo policy. Những samples đó có thể còn ở TSDB **local B** trong retention, nhưng không tự được truy hồi vào Mimir từ các request đã được 202/dropped. Muốn tái tạo hoàn chỉnh phải có một workflow backfill riêng, có kiểm soát duplicates/out-of-order.

## 14. Trường hợp HA tracker không dedup đúng

### 14.1. Thiếu một trong hai labels

Mimir mặc định chấp nhận samples **không có đủ cả cluster và replica labels** và không dedup chúng. Vì vậy nếu `__replica__` bị thiếu hoặc source raw labels xung đột, backend có thể lưu hai logical streams thay vì chọn một.

### 14.2. Hai senders trùng replica identity

A và B đều `__replica__="a"` khiến receiver không phân biệt nguồn. Hai senders có thể cùng được chấp nhận dưới một identity, gây conflicting samples. Sửa nhãn, không dùng `max_shards` hoặc failover timeout để chữa.

### 14.3. Hai shards bị giả làm HA replicas

Nếu A scrape targets vùng east, B scrape vùng west, nhưng cả hai được gán `cluster="same-HA-group"`, Mimir có thể **loại sạch dữ liệu của một shard thật**. Điều kiện chọn HA group là **scrape scope trùng logic**, không chỉ cùng tên team.

### 14.4. write_relabel_configs loại nhãn HA

```yaml
# Cấu hình SAI khi receiver cần __replica__:
remote_write:
  - url: "https://mimir-write.example.net/api/v1/push"
    write_relabel_configs:
      - action: labeldrop
        regex: "__replica__"
```

`write_relabel_configs` chạy **sau external labels**, nên có thể xóa đúng nhãn vừa bổ sung. Tránh labeldrop mang tính “giảm cardinality” khi chưa đánh giá mất HA identity.

### 14.5. Một request chứa series trộn HA groups

Mimir docs ghi default HA tracker tối ưu bằng cách chỉ xem **cluster/replica labels của series đầu tiên trong một remote-write request**, rồi dùng quyết định đó cho batch. Cách này giả định tất cả series có cùng HA identity.

Nếu một metrics proxy/Federation setup trộn nhiều groups vào cùng request:

```text
series[0]: up{cluster="east",__replica__="a"}
series[1]: up{cluster="west",__replica__="b"}
series[2]: up{job="standalone"}
```

HA decision của series[0] có thể không phù hợp series[1]/series[2]. Đây không phải chuyện giả tưởng; Mimir docs cảnh báo cụ thể với federation/proxy non-standard.

### 14.6. Per-series HA dedup là tính năng experimental

Ở versions tương ứng, Mimir có:

```text
-distributor.ha-tracker.per-sample-dedupe
```

hoặc per-tenant:

```yaml
limits:
  ha_tracker_per_sample_dedupe: true
```

Mỗi series được kiểm tra HA riêng, hữu ích khi một request trộn labels. Đây là **experimental**, cần đối chiếu version, hiệu năng và policy trước deploy. Chuẩn hóa labels/request scope ở upstream vẫn là lựa chọn ưu tiên.

### 14.7. Too many HA clusters

Dynamic `cluster` theo Pod UID/restart sẽ làm Mimir phải theo dõi nhiều HA groups và có thể vượt quota, trả `400 err-mimir-tenant-too-many-ha-clusters`. Dùng HA group ID ổn định theo deployment/target set và chỉnh quota khi thực sự hợp lệ.

## 15. Election state cần KV coordination

Một Mimir deployment có nhiều distributors phải thống nhất replica elected. Nếu mỗi distributor tự bầu một bản khác nhau, dữ liệu A/B có thể đồng thời được lưu, gây mất semantics một logical series.

KV tracker cung cấp trạng thái election/heartbeat theo tenant+cluster:

- Replica đang elected.
- Thời điểm gần nhất nhận dữ liệu elected.
- Thông tin cần chuyển nguồn khi timeout.
- Coordination cho nhiều distributors/scale events.

### 15.1. Không dùng memory-local KV trong production nhiều nodes

Một backend `inmemory` có thể hữu ích để thử trong lab nhưng không thay coordination thực. Dùng KV backend được tài liệu version cụ thể khuyến nghị, theo dõi quorum/partition/latency.

### 15.2. Cortex không giống hệt Mimir

Cortex cũng có **distributor HA tracker** với cluster/replica labels, nhưng tài liệu kiến trúc Cortex mô tả KV Consul/etcd và cảnh báo memberlist không được hỗ trợ trong nhánh ấy. Mimir 3.x docs lại khuyến nghị memberlist.

Không lấy Mimir config áp vào Cortex binary không kiểm chứng.

## 16. Backend replication không phải HA source dedup

Một hệ thống Mimir có thể lưu một sample đã chấp nhận lên nhiều ingesters do replication factor. Đây là **durability replication nội bộ**, không phải việc lưu cả streams từ Prometheus HA pair.

| Cấp | Hai hay nhiều copies của cái gì? | Ai xử lý? |
| --- | --- | --- |
| Prometheus A/B | Hai scrapes cho cùng logical target | HA dedup ở query/receiver |
| Mimir ingesters | Nhiều copies một sample đã được chấp nhận | Replication/quorum của Mimir |
| Object storage regions | Nhiều copies blocks/objects | Backup/DR/storage policy |
| Grafana query services | Nhiều stateless query endpoints | Load balancing/HA không tạo double metrics |

Bật `replication_factor=3` không tự bật HA tracker. Bật HA tracker không thay replication/durability của backend.

## 17. Thanos Receive và Thanos Query không đồng nghĩa Mimir HA tracker

Thanos Receive nhận remote-write traffic, định tuyến/shard và có thể replicate samples theo thiết kế. Thanos Querier thực hiện **query-time** replica dedup. Đừng suy rằng mọi receiver đều elect một HA Prometheus source như Mimir.

Một sơ đồ khác nhau:

```text
Prometheus HA A --> Sidecar A --> Thanos Query
Prometheus HA B --> Sidecar B --> Thanos Query

hoặc

Prometheus remote_write --> Thanos Receive --> StoreAPI --> Thanos Query
```

Với Thanos Querier, cấu hình `--query.replica-label` rất quan trọng. Với Mimir, `distributor.ha_tracker` mới là bộ phận elect replica. `chain` của Thanos dành cho overlapping source samples loại khác, **không hỗ trợ dedup HA groups** theo Thanos docs.

Không tự merge blocks từ hai Prometheus replicas vào cùng TSDB directory để “tránh duplicate”: overlap ranges và compaction semantics có thể làm hỏng dữ liệu.

## 18. Chi phí lưu trữ, network và query

Giả sử 250.000 active series được scrape mỗi 15 giây bởi **mỗi** replica.

\[
250\,000/15 \approx 16\,667\ \text{samples/s/replica}
\]

Hai HA replicas sinh khoảng:

\[
2\times 16\,667\approx 33\,334\ \text{samples/s}
\]

Một replica tạo xấp xỉ:

\[
16\,667\times86\,400 \approx 1{,}44\ \text{tỷ samples/ngày}
\]

| Thành phần | Query-time lưu cả A/B | Ingest-time accept một nguồn |
| --- | --- | --- |
| Local scrape CPU/TSDB | Cả hai Prometheus vẫn scrape | Cả hai vẫn scrape |
| Outbound remote_write | Phụ thuộc kiến trúc; cả hai gửi thì ~2x | A/B vẫn gửi ~2x |
| Samples dài hạn được lưu | Có thể gần 2x | Gần 1x, bỏ standby |
| Query compute | Có chi phí đọc/merge replica samples | Không phải merge hai bản đã lưu |
| Lấp historical gaps từ B | Có thể nếu B samples còn | Không thể lấy B samples đã bị loại |
| Quản trị | StoreAPI/dedup/partial result | KV/election/tenant/timeout |

Con số là **ước tính số mẫu**, không phải bytes/storage billing. Compression, native histograms, index, WAL, ingester replication, retention và pricing sẽ khác.

### 18.1. Tiết kiệm samples không có nghĩa tiết kiệm 50% chi phí

Backend có compute/storage/quota theo nhiều dimensions; Mimir vẫn xử lý inbound traffic từ cả hai. Vì vậy không nên tuyên bố "giảm một nửa hóa đơn" trước khi đo thực tế.

### 18.2. Query-time tốn storage nhưng có nhiều historical data hơn

Khi A bị mất scrape trong một đoạn, dữ liệu của B vẫn có thể tồn tại để Thanos Query lấp gaps. Ngược lại, nếu Mimir đã drop B trước khi detect A failure, khoảng B đó không còn trong backend.

### 18.3. Dedupe không phải bảo đảm exact fidelity

Cả hai mô hình có thể gặp gaps, lệch timestamps, counter jumps hoặc partial responses. Chọn theo mục tiêu data completeness, cost, failover window và query SLO.

## 19. Recording rules và Alertmanager là những lớp riêng

### 19.1. Hai Prometheus có thể đánh giá cùng rule

```yaml
groups:
  - name: checkout-rates
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by(service) (
            rate(http_requests_total[5m])
          )
```

A và B tạo recording series độc lập trong TSDB local. Query/ingest HA dedup có thể làm chúng thành một logical metric, **nhưng** nếu rule expressions hoặc evaluation timings khác, dedup không sửa được semantics không nhất quán.

### 19.2. Grafana, Thanos Ruler và SLO alert queries cần đúng datasource

Nếu Grafana trỏ endpoint không dedup, RPS có thể bị nhân đôi. Nếu Thanos Ruler query Thanos Querier với dedup tắt, alert threshold cũng có thể bị ảnh hưởng. Kiểm tra điểm gửi query trên cả dashboards và global recording/alerting rules.

### 19.3. Alertmanager notification dedup không phải metric dedup

Alertmanager có cơ chế dedup/group **alerts** từ nhiều Prometheus để tránh gửi thông báo trùng. Nó không thay đổi TSDB metrics của Grafana/Thanos/Mimir.

`alert_relabel_configs` có thể loại replica label trên alerts để HA alerts có labelsets giống nhau, nhưng việc đó **không** giải quyết `sum(rate(...))` đếm đôi trong query path.

### 19.4. Ba đường dữ liệu với nhãn replica

| Đường dữ liệu | Vai trò của replica label | Dedup nằm ở đâu? |
| --- | --- | --- |
| Thanos metrics | Phân biệt stored streams | Thanos Querier |
| Mimir remote_write metrics | Election từ HA pair | Mimir Distributor |
| Alert notifications | Có thể cần bỏ replica ở alert labels | Alertmanager/grouping |
| Local Prometheus TSDB | External replica label thường chưa nằm trên raw samples | Không có HA dedup tự động |

## 20. Lab query-time dedup: hai Prometheus và Thanos Querier trên loopback

Mục tiêu lab là **kiểm chứng bằng mắt** rằng hai Prometheus độc lập có hai copies của cùng logical metric, nhưng một Thanos Querier được cấu hình replica label có thể trả **một logical series** khi `dedup=true`.

Các lệnh bên dưới dành cho người học chạy trong **máy lab Linux/WSL có binary Prometheus, promtool, Thanos, curl**. Worker **không thực thi lab** trên repo. Lab không yêu cầu object storage bucket, không có credential production, và tất cả HTTP/gRPC addresses chỉ bind `127.0.0.1`.

### 20.1. Kiến trúc lab

```mermaid
flowchart TD
  A["Prometheus A<br/>19090<br/>cluster=ha-lab,replica=a"] -->|"self-scrape A /metrics"| TA["TSDB A"]
  A --> S1["Thanos Sidecar A<br/>StoreAPI 19101"]
  B["Prometheus B<br/>19091<br/>cluster=ha-lab,replica=b"] -->|"scrape A /metrics"| TB["TSDB B"]
  B --> S2["Thanos Sidecar B<br/>StoreAPI 19102"]
  S1 --> Q["Thanos Querier<br/>HTTP 19092"]
  S2 --> Q
  Q -->|"dedup=true / false"| C["curl query client"]
```

**Cách giảm phụ thuộc:** cả A và B cùng scrape endpoint `/metrics` của Prometheus A tại `127.0.0.1:19090`, nên cả hai nhìn thấy **cùng job/instance/target set**. A tự scrape, B scrape A; có thể có jitter nhưng đây đúng một HA-style duplicated dataset để kiểm chứng query dedup.

**Giới hạn lab:** nếu tắt A thì cả shared exporter target A cũng ngừng, nên đây **không** là mô phỏng đầy đủ failover sau khi primary scrape node biến mất. Để test HA như production, nên thay shared target bằng **exporter độc lập** với cả hai Prometheus. Lab hiện tại chỉ kiểm chứng data identity và cơ chế Thanos Query, không kết luận RPO/RTO production.

### 20.2. Tạo thư mục riêng

```bash
LAB="/tmp/prometheus-ha-dedup-lab"

test ! -e "$LAB" || {
  echo "Lab already exists; choose a new, clean path" >&2
  exit 1
}

mkdir -p "$LAB/a-data" "$LAB/b-data"
```

Không dùng `rm -rf` để tự xóa folder nếu đã tồn tại. Không trỏ `--storage.tsdb.path` vào TSDB production hoặc đang được writer khác dùng.

### 20.3. Cấu hình Prometheus A

Tạo `$LAB/prom-a.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  external_labels:
    cluster: ha-lab
    replica: "a"

scrape_configs:
  - job_name: shared-exporter
    static_configs:
      - targets: ["127.0.0.1:19090"]
```

### 20.4. Cấu hình Prometheus B

Tạo `$LAB/prom-b.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  external_labels:
    cluster: ha-lab
    replica: "b"

scrape_configs:
  - job_name: shared-exporter
    static_configs:
      - targets: ["127.0.0.1:19090"]
```

**So sánh:** toàn bộ `scrape_configs` giống nhau, chỉ nhãn replica khác nhau. Đây là điều kiện cần để query layer coi hai nguồn là HA replicas của cùng tập metrics.

### 20.5. Check YAML

```bash
promtool check config "$LAB/prom-a.yml"
promtool check config "$LAB/prom-b.yml"
```

Nếu lỗi, sửa trước khi start. Không xem config check là test Thanos StoreAPI/protocol compatibility.

### 20.6. Khởi động Prometheus A

Ở terminal A:

```bash
prometheus \
  --config.file="$LAB/prom-a.yml" \
  --storage.tsdb.path="$LAB/a-data" \
  --web.listen-address=127.0.0.1:19090
```

### 20.7. Khởi động Prometheus B

Ở terminal B:

```bash
prometheus \
  --config.file="$LAB/prom-b.yml" \
  --storage.tsdb.path="$LAB/b-data" \
  --web.listen-address=127.0.0.1:19091
```

Chờ cả hai scrape cùng target A vài lần.

### 20.8. Kiểm tra từng Prometheus có `up` riêng

```bash
curl -G -fsS 'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=up{job="shared-exporter"}'

curl -G -fsS 'http://127.0.0.1:19091/api/v1/query' \
  --data-urlencode 'query=up{job="shared-exporter"}'
```

Trên mỗi Prometheus, giá trị gần đúng thường `1` cho instance `127.0.0.1:19090` nếu target hoạt động. **Local** `up` thường chưa có `cluster/replica` nếu nhãn này chỉ đến từ external labels.

### 20.9. Khởi động Thanos Sidecar A

Ở terminal thứ ba:

```bash
thanos sidecar \
  --prometheus.url="http://127.0.0.1:19090" \
  --tsdb.path="$LAB/a-data" \
  --grpc-address="127.0.0.1:19101" \
  --http-address="127.0.0.1:19201"
```

Không khai báo `--objstore.config-file` vì lab này chỉ cần **StoreAPI truy cập live Prometheus**, không cần upload blocks lên object storage. Tùy version, hãy kiểm tra `thanos sidecar --help` và các yêu cầu sidecar/Prometheus tương thích; production có long-term bucket sẽ yêu cầu thêm cấu hình compaction/object storage và bảo mật.

### 20.10. Khởi động Thanos Sidecar B

Ở terminal thứ tư:

```bash
thanos sidecar \
  --prometheus.url="http://127.0.0.1:19091" \
  --tsdb.path="$LAB/b-data" \
  --grpc-address="127.0.0.1:19102" \
  --http-address="127.0.0.1:19202"
```

Sidecar phải lấy đúng external labels từ Prometheus đi kèm. Nếu thấy lỗi không có external labels, kiểm tra `global.external_labels` và config/version; **không tự tạo cùng replica label trên A và B để sửa lỗi**.

### 20.11. Khởi động Thanos Querier

Ở terminal thứ năm:

```bash
thanos query \
  --http-address="127.0.0.1:19092" \
  --grpc-address="127.0.0.1:19103" \
  --query.replica-label="replica" \
  --endpoint="127.0.0.1:19101" \
  --endpoint="127.0.0.1:19102"
```

Querier cần thấy hai StoreAPI endpoints; nếu chưa ready, kiểm tra sidecar logs và readiness. Tất cả cổng đều chỉ loopback.

### 20.12. Truy vấn `dedup=false`

```bash
curl -G -fsS 'http://127.0.0.1:19092/api/v1/query' \
  --data-urlencode 'query=up{job="shared-exporter"}' \
  --data-urlencode 'dedup=false'
```

Kỳ vọng **hai** series, chỉ khác `replica=a` / `replica=b`, cùng `cluster=ha-lab`. Timestamp/value có thể lệch vài giây giữa scrapes.

### 20.13. Truy vấn `dedup=true`

```bash
curl -G -fsS 'http://127.0.0.1:19092/api/v1/query' \
  --data-urlencode 'query=up{job="shared-exporter"}' \
  --data-urlencode 'dedup=true'
```

Kỳ vọng **một logical series** với nhãn `replica` không còn trong output.

### 20.14. So kết quả `count` rõ hơn

```bash
# Khi cả hai stores và scrapes đều đang healthy:
curl -G -fsS 'http://127.0.0.1:19092/api/v1/query' \
  --data-urlencode 'query=count(up{job="shared-exporter"})' \
  --data-urlencode 'dedup=false'

curl -G -fsS 'http://127.0.0.1:19092/api/v1/query' \
  --data-urlencode 'query=count(up{job="shared-exporter"})' \
  --data-urlencode 'dedup=true'
```

Kỳ vọng minh họa:

```text
dedup=false -> 2
dedup=true  -> 1
```

Nếu hai stores chưa ready, một source chưa có sample, label identity khác mong đợi hoặc query frontend khác được dùng, có thể không ra đúng 2/1. Hãy kiểm tra source labels và endpoints trước khi kết luận Thanos dedup sai.

### 20.15. Thử rate của một counter thật

Prometheus A tự expose metrics như `prometheus_http_requests_total` trên `/metrics` (tên/labels phụ thuộc version). Cả A và B scrape **cùng exporter A**.

Sau khi có đủ samples:

```promql
sum(
  rate(prometheus_http_requests_total{
    job="shared-exporter"
  }[2m])
)
```

So kết quả với `dedup=false` và `dedup=true` trên **cùng evaluation timestamp**. Không kỳ vọng chính xác gấp đôi vì hai replicas sample lệch thời gian/counter changes, nhưng `dedup=false` thường tính cả hai logical copies.

### 20.16. Thử sự cố một nguồn

Trong lab, **dừng Prometheus B và Sidecar B**, giữ A đang chạy để target `/metrics` vẫn tồn tại. Quan sát query `dedup=true` tiếp tục có logical series từ A nếu Thanos Query vẫn nhìn thấy StoreAPI A.

Nếu dừng **Prometheus A** trong lab đơn giản này, exporter chung cũng mất, B sẽ scrape `up=0`; đó không phải một HA test lý tưởng. Muốn test kill bất kỳ Prometheus nào trong production-like lab, thay shared target bằng exporter chạy trên tiến trình thứ ba độc lập.

### 20.17. Lab không test toàn bộ hệ thống HA

Bài lab chứng minh series dedup bằng Thanos Query, **không** chứng minh:

- Mimir HA tracker election.
- Thanos object-store compaction/retention/backup.
- Multi-AZ failover networking.
- Alertmanager alert dedup.
- StoreGateway/index cache/long-range query performance.
- RPO/RTO production.
- Native histogram sample merge behavior.

Dùng bài lab này như nền tảng trước khi thực hiện integration tests trên staging thực.

### 20.18. Kết thúc lab

Dừng các process lab có kiểm soát từ terminals. Không xóa TSDB directories trong lúc Prometheus/sidecar còn đọc/ghi, và không expose HTTP/gRPC ports không xác thực ra mạng công khai.

## 21. Lab theo hướng Mimir: ingestion-time dedup trên staging có HA tracker

Không cần cài Mimir vào một máy cá nhân chỉ để hiểu semantics. Nếu tổ chức có **môi trường Mimir staging được cấp quyền**, dùng hai Prometheus test với external labels mặc định Mimir:

```yaml
# Sender A
global:
  external_labels:
    cluster: ha-lab-ingest
    __replica__: "a"
```

```yaml
# Sender B
global:
  external_labels:
    cluster: ha-lab-ingest
    __replica__: "b"
```

Sau đó gửi đúng dữ liệu test tới **cùng tenant** qua `remote_write`; quyền, URL, credentials do owner staging cung cấp.

### 21.1. Kiểm tra trạng thái election

Mimir cung cấp endpoint quản trị trạng thái HA tracker:

```text
GET /distributor/ha_tracker
```

Trang này hiển thị elected replica cho các HA groups. Phải truy cập thông qua đường auth/internal network được cấp phép; **không bật endpoint management công khai** chỉ để dễ kiểm tra.

### 21.2. Kiểm tra 202 của non-elected

Quan sát receiver logs/metrics đã redact, không in tokens. Trong giai đoạn A elected, requests B có thể nhận `202` với thông điệp replica không khớp/elected. Đây là **hành vi mong đợi** của dedup.

### 21.3. Query canary qua Mimir query API

Sử dụng URL/query endpoint do provider công bố; ví dụ một deployment có thể expose:

```bash
curl -G -fsS \
  'https://mimir-query.example.net/prometheus/api/v1/query' \
  --data-urlencode 'query=up{cluster="ha-lab-ingest",job="shared-exporter"}'
```

Đây chỉ là **mẫu URL query**, không mang credential; muốn chạy trên hệ thống thật phải dùng auth/read tenant đúng. Kỳ vọng một logical series sau khi backend đã loại replica label.

### 21.4. Diễn tập chuyển elected

Trong **staging riêng**, ngừng remote-write stream từ elected source A theo runbook hoặc tắt đúng process A mà **không làm mất shared exporter**. Giữ B liên tục gửi. Quan sát tracker đổi elected replica sau timeout, đo số samples bị thiếu và thời gian phục hồi query.

Sau đó cho A trở lại và quan sát nó không nhất thiết được chọn ngay. **Không diễn tập bằng cách tắt Prometheus production**, xóa PVC hay đổi tenant routing thật.

### 21.5. Bảng nghiệm thu

| Bước | Kỳ vọng |
| --- | --- |
| HA tracker enabled đúng tenant | Elected replica được ghi nhận |
| A/B external labels đúng | Cluster ID giống nhau, replica IDs khác |
| Non-elected gửi | Có thể 202 và samples dropped theo policy |
| Query data | Không còn replica label ở stored series |
| Fail elected | B trở thành elected trong window phù hợp |
| Sau failover | Query tiếp tục; đo gap/rate chứ không giả định không mất mẫu |
| Mất cả A/B | Không có data mới, alert phù hợp |
| Tracker KV lỗi | Có monitoring/diagnostic, không nhận lầm 2 bản |

## 22. Mô hình failover của hai chiến lược

### 22.1. Query-time Thanos: khi A mất một khoảng

```text
Thời gian:  t0    t1    t2    t3    t4    t5
Replica A: 100   110   ---   ---   150   160
Replica B: 101   112   122   132   152   162

Thanos Query: có thể hợp nhất để lấp một phần khoảng A thiếu
```

Trên thực tế thuật toán `penalty` có cửa sổ để tránh flapping, nên **không bảo đảm mọi khoảng trống đều được lấp tức thời**. Dữ liệu cả hai nguồn phải còn ở StoreAPIs và query không bị partial response silently missing.

### 22.2. Ingest-time Mimir: A elected, B bị drop

```text
Thời gian:  t0    t1    t2    t3    t4    t5
A elected: 100   110   ---   ---   ---   ---
B standby: drop  drop  drop  drop  152   162
Mimir data: 100  110   ---   ---   152   162
```

Khi Mimir còn xem A là elected, các B samples có thể bị loại. Sau election, B trở thành nguồn được chấp nhận. **Không thể lấy lại các điểm B đã bị drop từ Mimir** chỉ vì chúng đã từng xuất hiện ở sender.

### 22.3. Cửa sổ rate và counter reset

Nếu `rate(metric[1m])` thiếu quá nhiều samples quanh failover, nó có thể trả rỗng hoặc dao động. Một window dài hơn giúp tăng xác suất có đủ mẫu, nhưng cũng làm mượt các biến động ngắn. Cần chọn `rate` window theo scrape interval/SLO và thử nghiệm thực.

### 22.4. Failover không đồng nghĩa exact continuity

Cả query-time và ingestion-time dedup đều có thể bị:

- Timestamps lệch giữa A/B.
- WAL/remote-write lag.
- Network partitions.
- Staleness sau target down.
- Changed scrape labels/targets.
- Counter resets khác nhau giữa nguồn.
- Receiver/backend query partial response.
- Thời điểm scrape mới của elected replica.

Đo **coverage/gaps/late samples và correctness** thay vì chỉ kiểm tra trả HTTP 200.

## 23. Giám sát HA dedup: quan sát cả nguồn, query và receiver

### 23.1. Tầng Prometheus nguồn

- `up` cho targets cần scrape.
- `scrape_duration_seconds` và `scrape_samples_scraped`.
- `prometheus_tsdb_head_series` và WAL/head/disk health.
- Remote-write pending/retry/failed, highest sent timestamps (tên metric theo version).
- Process/pod readiness, restarts, network egress.
- So sampling cadence/counter rates của A/B cùng một target.

### 23.2. Tầng Thanos Query

Theo dõi các nội dung sau bằng metrics/logs thực của Thanos:

- Số StoreAPI endpoints **available** theo cluster/replica.
- Query latency, concurrent queries và timeouts.
- StoreAPI gRPC errors, disconnections, partial responses.
- Query sample/series cardinality trước/sau HA-aware dedup.
- Query `dedup=false` vs `dedup=true` cho canary (trong lab/staging).
- Độ dài gaps khi một source down.
- Replica labels và external labels thực được StoreAPI quảng bá.

**Không tự đặt tên metric Thanos chưa xác minh trên `/metrics`.** Tên và labels có thể thay đổi giữa versions.

### 23.3. Tầng Mimir HA tracker

- HA tracker enabled ở đúng tenants.
- Elected replica theo cluster và số lần chuyển elected.
- KV/memberlist health, latency và communication.
- Số non-elected requests/samples bị drop theo reason.
- HA cluster count so với quota.
- Ingest accepted samples/s và rejected samples/s.
- Queue backlogs ở cả Prometheus A/B.
- End-to-end canary mới nhất query được từ Mimir.

Mimir có option enable metric hiển thị elected replica:

```yaml
distributor:
  ha_tracker:
    enable_elected_replica_metric: true
```

Tài liệu Mimir lưu ý metric này **mặc định bị tắt vì có thể gây cardinality cao**. Không bật rộng toàn bộ tenants mà chưa đánh giá nhu cầu và chi phí.

### 23.4. Giám sát data freshness

Dùng metric canary **cập nhật đều** để so timestamp sample mới nhất ở remote backend với thời điểm hiện tại. Không lấy một metric chỉ emit lúc có traffic rồi coi khoảng trống không event là remote write failure.

Ví dụ trong phạm vi một series đã query:

```promql
time() - timestamp(
  up{cluster="team-checkout-prod",job="checkout"}
)
```

Kết quả là độ tuổi sample hiện được query engine chọn, **không phải RPO/RTO DR đầy đủ**. Với nhiều instances, cần group/aggregate đúng và cảnh báo target disappeared bằng `absent` hoặc inventory-based checks.

### 23.5. Data correctness canary

So các thuộc tính:

| Kiểm tra | Mục đích |
| --- | --- |
| Raw `up` A/B riêng biệt | Xác nhận hai sources đang scrape cùng target |
| Query Thanos `dedup=false` | Kiểm tra replicas có hai labelsets khác nhau |
| Query Thanos `dedup=true` | Kiểm tra logical series count |
| Mimir query cùng metric | Chỉ một series sau ingestion HA tracking |
| `rate` qua failover | Đo mức lệch/gaps |
| Query historical windows | Chứng minh continuity, không chỉ một instant sample |
| Backend HA tracker status | Biết elected replica và chuyển đổi |
| Grafana/Thanos Ruler datasource | Tránh dashboard đúng nhưng rules sai |

## 24. Cardinality và chi phí do nhãn replica

Nếu chưa dedup, một raw metric với 50.000 logical series trong một HA pair có thể tạo **100.000 series identities** nếu mỗi replica là một labelset riêng.

Query-time dedup giúp trình bày một logical view nhưng storage có thể vẫn chứa cả hai. Ingest-time dedup bỏ replica label trước lưu, giảm số series identities thực lưu.

### 24.1. Đừng cố giảm cardinality bằng xóa nhãn trước khi dedup

Nếu backend cần `__replica__` để biết elect source, xóa nó trong `write_relabel_configs` sẽ phá chức năng. Nếu Thanos Querier cần `replica` mà StoreAPI không cung cấp, query-time dedup có thể không diễn ra.

**Nhãn replica là chi phí cần thiết để phân biệt hai nguồn trước khi có cơ chế dedup.**

### 24.2. Tên nhãn cluster phải đủ chi tiết

`cluster=prod` quá rộng nếu có nhiều HA groups thực sự scrape different targets. Một HA group identifier có thể gồm region/team/Prometheus deployment ID ổn định, ví dụ `cluster=payments-prod-east`. Nhưng đừng biến nó thành một value thay đổi theo mỗi restart.

### 24.3. Dynamic labels gây series churn

`cluster=podUID` hoặc `replica=timestamp` tạo identities mới sau deployment, khó so dữ liệu/retention và có thể vượt số HA clusters cho tenant. Chuẩn hóa ở infrastructure config, không ở metric instrumentation.

## 25. Câu hỏi về tính đúng của các loại metrics

### 25.1. Gauge

Hai replicas cùng đo `node_memory_MemAvailable_bytes`; cộng chúng sẽ nhân đôi số bytes available của cùng node. Query dedup đúng giúp một logical memory value; dùng `max` tùy query intent có thể không tương đương vì time skew.

### 25.2. Counter

Counter reset tại ứng dụng xảy ra trên exporter, A và B cùng scrape. Nếu chọn max các counter values, bạn có thể che reset hoặc nhầm một replica lag. Với rate, điều kiện đúng là HA-aware sample merge và counter-rate semantics, không là `sum(rate(A)+rate(B))/2`.

### 25.3. Classic histogram

Hai replicas cùng scrape `_bucket{le="..."}` của service. Cần dedup từng logical bucket series **trước** khi sum rates theo `le`/`service`. Nếu không, counts/sums có thể nhân đôi, p95 có thể tình cờ gần đúng khi scale đồng đều nhưng không nên tin.

### 25.4. Native histogram

Native histograms dùng sample type đặc biệt. Cần kiểm chứng query/receiver thực sự hỗ trợ native histogram trong data path và HA dedup semantics, không tự tin chỉ vì float `up` dedup đúng. Các phiên bản Prometheus/Thanos/Mimir có thay đổi về histogram compatibility.

### 25.5. Recording metrics

Hai Prometheus có thể đánh giá cùng recording rule nhưng khác evaluation timestamps. HA dedup có thể cho một logical recorded series, nhưng nếu rule versions khác nhau, dữ liệu có thể không tương đương. Giữ rule definitions/intervals giống nhau giữa HA pair và kiểm tra output khi rollout.

## 26. Quyền truy cập, tenant isolation và mạng

HA dedup không phải cơ chế bảo mật:

- Cluster label không thay token/IAM.
- Replica label không cấp quyền ghi.
- Backend HA tracker phải nằm **sau hoặc trong đường đã xác thực/ủy quyền** theo provider architecture.
- Thanos Query/StoreAPI giao tiếp qua gRPC; cần TLS/mTLS/network policy khi ra khỏi loopback.
- Dashboard query API cần tenant scoping và quyền đọc tương ứng.
- Multi-tenant backend không được cho tenant A chọn query dữ liệu tenant B chỉ bằng label selector.

Dùng HTTPS/TLS, credentials file/secret mounts, RBAC least privilege, audit logs và network segmentation. Không đặt password/token trực tiếp trong ví dụ config được commit hoặc thử nghiệm bằng production credentials.

### 26.1. Khi HA tracker có lỗi coordination

Không tắt authentication để debug; kiểm tra memberlist/KV network, elected status và logs đã redact. Nếu phải rollback HA tracker ở production, cần đánh giá ngay khả năng lưu đôi và query double count trước khi thay config.

### 26.2. Không mở management endpoints public

Các endpoint như `/distributor/ha_tracker` và Thanos Sidecar HTTP/gRPC phục vụ vận hành; chỉ expose nội bộ hoặc sau gateway phù hợp. Không dùng các URL loopback lab thay cho production topology.

## 27. Lựa chọn kiến trúc theo mục tiêu vận hành

Không có một cách dedup tối ưu tuyệt đối. Chọn theo **SLO dữ liệu, tiền lưu trữ, query latency, yêu cầu lấp gaps, số tenants và hệ thống đang có**.

| Câu hỏi | Ưu tiên query-time (Thanos Querier) | Ưu tiên ingest-time (Mimir HA tracker) |
| --- | --- | --- |
| Có cần giữ lịch sử của **cả hai** HA replicas để cứu gaps? | Thường có lợi | Standby data không được lưu |
| Muốn giảm số samples remote storage phải ingest? | Không phải lợi thế chính | **Có**, nếu HA pair chiếm phần lớn ingest |
| Có StoreAPI/Thanos Sidecars và object storage rồi? | Tận dụng Thanos Query | Cần xem chi phí chuyển kiến trúc |
| Đang dùng Grafana Mimir/Cortex với distributor? | Có thể dùng query layer khác nhưng phức tạp | Dùng HA tracker của receiver nếu được hỗ trợ |
| Có nhiều query users và historical long-range? | Cần sizing queriers + store backend | Query side đơn giản hơn với một series đã lưu |
| Chấp nhận một gap nhỏ khi leader failover? | Có thể giữ cả hai sources để giảm | Phải đo election gap |
| Muốn đơn giản hóa Grafana PromQL? | Query layer cung cấp view đã dedup | Backend query chỉ thấy một logical series |
| Receiver có ingest HA dedup thật không? | Không bắt buộc | **Bắt buộc** |
| Có mixed HA/non-HA labels trong cùng requests? | Cần validate series/store labels | Cần xem Mimir first-series caveat/per-series experimental |
| Cần cấu hình theo tenant/HA tracker status? | Thanos Query replica-label policy | Mimir tenant/cluster election policy |
| Cần biết source A hay B đã cung cấp data tại từng điểm? | Có thể inspect raw replicas với dedup=false | Standby historical points thường không còn |

### 27.1. Nếu đội ngũ vừa dùng Thanos vừa dùng Mimir?

Có thể có nhiều tầng dedup, nhưng không nên **mặc định bật tất cả và tin kết quả**. Ví dụ một pipeline Mimir đã loại `__replica__` khi ingest; nếu đưa output sang Thanos Query sau đó, không còn hai HA replica series để Thanos dedup theo nhãn ấy.

Ngược lại, một hệ thống Thanos lưu cả A/B ở object storage; nếu phía trước đã gộp dữ liệu vào một receiver stream và xóa replica labels sai thời điểm, Thanos Query không thể tái hiện hai nguồn vốn khác nhau.

Vẽ **data flow thực tế** và chỉ rõ mỗi series bị merge/drop ở đâu.

### 27.2. Khi nào không cần dedup?

Nếu A và B **shard** target sets (không trùng), không nên dedup giữa chúng. Nếu chỉ có một Prometheus, hoặc backend chỉ ingest dữ liệu từ một elected source thông qua cơ chế khác, có thể không có HA duplicate cần xử lý. Tránh thêm replica label và HA tracker chỉ vì “là cấu hình production”.

### 27.3. Quan sát đúng metric quan trọng hơn loại công cụ

Đặt tiêu chí đo:

- RPS/error rate sau dedup khớp với application/business telemetry độc lập.
- HA source bị mất một replica nhưng dashboard vẫn hữu ích.
- Không có double counting khi cả hai healthy.
- Độ dài gaps quanh failover nằm trong ngưỡng chấp nhận.
- Query latency và backend storage cost phù hợp ngân sách.
- Mọi series nhận diện tenant/cluster/source được xử lý nhất quán.

## 28. Bảng troubleshooting HA dedup

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra đầu tiên |
| --- | --- | --- |
| Thanos `dedup=true` nhưng có hai series | Thiếu `--query.replica-label` hoặc nhãn khác biệt ngoài replica | Raw labelsets với `dedup=false` |
| Query `sum(up)` từ 1 thành 2 | Querier tắt dedup/Grafana đổi datasource | `dedup` param, datasource URL |
| Hai HA Prometheus có cùng `replica=a` | Replica ID không duy nhất | Effective external labels của A/B |
| Dedupe gộp nhầm hai clusters | Cluster/tenant label thiếu hoặc bị drop | Labelsets ở StoreAPI/query response |
| Query Thanos bị gap dù B có data | Penalty window, backend unavailable, partial response | Raw A/B ranges, StoreAPI warnings |
| Thanos Query không có StoreAPI | gRPC port/TLS/discovery/sidecar readiness | Sidecar logs, endpoints và `/-/ready` |
| Mimir vẫn lưu hai replicas | HA tracker disabled, sai label names, thiếu labels | HA tracker enabled/tenant, sample labels |
| Mimir trả HTTP 202 cho B | B không được bầu, dedup đang hoạt động | Elected replica status |
| Mimir trả 400 too-many-clusters | Cluster ID churn/quota | Group naming, tracker cluster count |
| Một shard mất hoàn toàn | Hai shards bị gán cùng HA cluster | Scrape scope của từng Prometheus |
| Mimir chỉ lưu một số metrics từ batch | HA labels không đồng nhất, first-series shortcut | Kiểm tra toàn batch/mixed requests |
| Failover của Mimir chậm | Tracker timeout/KV/network lag | Elected timestamps, KV health |
| Prometheus sender 401/403 | Auth/tenant, không do HA tracker | Secret/IAM/gateway |
| Remote Write pending tăng | Backend/network chậm, scrape không hẳn sai | Queue/lag/retries |
| Query values nhỏ bất thường sau failover | Gaps, missing elected data | Historical canary/time range |
| Counter rate vọt lên sau đổi source | Timestamp skew/counter samples/series identity | Raw A/B counter progression |
| Grafana trả hai p95/series | Quên dedup hoặc query theo replica | Query params và label grouping |
| Global alert false-positive | Ruler query nguồn không dedup | Rule datasource/Thanos Query flags |
| Alertmanager gửi hai notifications | Alert label replica chưa được xử lý | Alertmanager route/alert relabel (khác metric dedup) |
| Local Prometheus không có `replica` label | Chỉ đặt ở `external_labels` | Query external endpoint/StoreAPI |
| Backend có thể ingest native histogram nhưng query sai | Data type/receiver/dedup compatibility | Actual native histogram query |
| Dữ liệu lưu dài hạn xấp xỉ gấp đôi | Đang giữ cả A/B, không ingest dedup | Kiến trúc query-time vs ingest-time |
| HA tracker elected state đổi liên tục | KV instability, delayed traffic | Tracker logs, network partitions |

### 28.1. Nếu query trả rỗng, có phải dedup làm mất hết data?

Chưa đủ chứng cứ. Kiểm tra source targets scrape có data hay không, đúng tenant, query timestamp, StoreAPI availability, receiver ingestion, filter/labels, retention và partial response. Một query rỗng không tự chứng minh HA dedup “xóa dữ liệu”.

### 28.2. Nếu query trả hai series, nhìn labels thay vì chỉ số lượng

Ví dụ:

```text
up{cluster="prod-east",replica="a",job="api"} 1
up{cluster="prod-east",replica="b",job="api"} 1
```

có thể là HA duplicates.

Nhưng:

```text
up{cluster="prod-east",replica="a",job="api",instance="api-1"} 1
up{cluster="prod-east",replica="b",job="api",instance="api-2"} 1
```

không phải cùng logical target vì `instance` khác nhau. Nếu hai sources bị kỳ vọng giống nhau mà instance sets khác, phải sửa scrape configuration/target discovery trước khi “ép” dedup.

### 28.3. Nếu Mimir báo 202 rất nhiều

Một HA pair active bình thường có thể khiến một phần requests từ non-elected source nhận 202. Đừng đưa toàn bộ 202 vào error budget HTTP như lỗi 5xx. Nhưng cũng **đừng bỏ qua tất cả 202**: cần xác minh elected source còn dữ liệu mới và storage/query canary không có gaps.

## 29. Runbook 1: Grafana RPS tăng gấp đôi sau rollout

Tình huống: sau khi nâng cấp query layer, dashboard `checkout requests/s` tăng từ 1.000 lên gần 2.000, trong khi request logs và business metrics không đổi.

### Bước 1 — Kiểm tra query và datasource thực

Ghi lại dashboard panel query:

```promql
sum by(service) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

Xác minh datasource Grafana là Thanos Query API hay local Prometheus A/B, có thay load balancer/service URL hoặc query parameters gần đây không.

### Bước 2 — Inspect raw series với dedup tắt

Trên Thanos Query của staging hoặc môi trường được cấp phép:

```bash
curl -G -fsS 'https://thanos-query.example.net/api/v1/query' \
  --data-urlencode 'query=http_requests_total{service="checkout"}' \
  --data-urlencode 'dedup=false'
```

Địa chỉ chỉ minh họa, cần auth thực do tổ chức cấp. Đối chiếu labels `cluster,replica,job,instance`, không in credentials ra logs.

### Bước 3 — So kết quả dedup bật

```bash
curl -G -fsS 'https://thanos-query.example.net/api/v1/query' \
  --data-urlencode 'query=http_requests_total{service="checkout"}' \
  --data-urlencode 'dedup=true'
```

Nếu số logical series giảm từ hai xuống một cho mỗi target, cơ chế hoạt động. Nếu không, kiểm tra `--query.replica-label` và còn labels khác nào khác giữa A/B.

### Bước 4 — Kiểm tra RPS tại cùng timestamp

So trên cùng timestamp cố định:

```bash
T='2026-12-06T03:10:00Z'
Q='sum(rate(http_requests_total{service="checkout"}[5m]))'

curl -G -fsS 'https://thanos-query.example.net/api/v1/query' \
  --data-urlencode "query=$Q" \
  --data-urlencode "time=$T" \
  --data-urlencode 'dedup=false'

curl -G -fsS 'https://thanos-query.example.net/api/v1/query' \
  --data-urlencode "query=$Q" \
  --data-urlencode "time=$T" \
  --data-urlencode 'dedup=true'
```

Timestamp minh họa phải được thay bằng mốc source có data. Khi so cùng `time`, `rate` window và labels, bạn giảm nhiễu vì query A/B mở ở hai thời điểm khác nhau.

### Bước 5 — Tìm thay đổi cấu hình

- Thanos Querier khởi động thiếu replica label?
- Datasource Grafana có gửi `dedup=false`?
- Thanos Query mới trỏ đến endpoints của cùng StoreAPI nhiều lần?
- External labels source đổi sau rollout?
- HA pair bị gán cluster/replica sai?
- Query Ruler dùng endpoint khác với Grafana?

### Bước 6 — Khắc phục đúng lớp

Sửa query dedup flag/StoreAPI/replica label configuration theo policy và test rollback. **Không** thêm `/2` vào PromQL production hoặc xóa label để “đẹp đồ thị”.

### Bước 7 — Nghiệm thu

- Raw sources A/B vẫn healthy.
- Query `dedup=false` có 2 sources đúng nhãn.
- Query `dedup=true` có 1 logical series.
- RPS/errors/latency phù hợp independent baseline.
- Grafana và Ruler đều dùng đúng query layer/settings.

## 30. Runbook 2: Mimir đã bật HA tracker nhưng vẫn nhân đôi dữ liệu

Tình huống: Mimir ingestion/active series cao bất thường, query có hai series như A/B hoặc có out-of-order.

### Bước 1 — Xác minh HA tracker có hiệu lực

Đọc Mimir config/runtime overrides đã được owner phê duyệt, bảo đảm:

```yaml
limits:
  accept_ha_samples: true

distributor:
  ha_tracker:
    enable_ha_tracker: true
```

Nhớ rằng từng tenant có thể có override; bật globally không đồng nghĩa mọi tenant được bật theo cách bạn nghĩ nếu còn runtime config khác.

### Bước 2 — Check nhãn A/B

Prometheus A/B phải có cùng `cluster` và khác `__replica__` khi dùng Mimir defaults. Nếu source dùng `replica` thì phải cấu hình backend nhận tên đó.

Kiểm tra **remote-write payload labels** qua source config/receiver logs/metrics đã redact, không chỉ local query vì external labels có thể không xuất hiện local.

### Bước 3 — Check label collision

Raw sample có `cluster` hoặc `__replica__` sẵn trước external labels không? `write_relabel_configs` có drop hoặc overwrite không? Một mixed batch có series không đồng nhất không?

### Bước 4 — Check elected state

Dùng status page `/distributor/ha_tracker` hoặc monitoring tương ứng để biết elected replica. Nếu tracker không bầu gì cho cluster đó, xem missing labels, cluster name, KV/coordination.

### Bước 5 — Kiểm tra HTTP codes theo reason

B phải có thể nhận `202` trong lúc A elected. Nếu cả hai luôn 200, có thể chưa bật HA tracker, request thiếu nhãn HA hoặc backend đang xử lý request khác. Nhưng chỉ dựa HTTP code chưa đủ — đối chiếu actual stored samples.

### Bước 6 — Check mixed requests

Nếu đang federate nhiều clusters vào một Prometheus trước khi remote write, Mimir default first-series optimization có thể quyết định sai trên batch. Đánh giá thiết kế tách senders/scopes hoặc tính năng experimental per-series HA dedup theo version; tránh bật production khi chưa test.

### Bước 7 — Nghiệm thu failover

Ngừng elected sender trong staging, đo `ha_tracker_failover_timeout` và gaps. Đảm bảo B được chọn, query tiếp tục sau timeout, replica label được loại ở stored series và không có double-count.

## 31. Chuyển kiến trúc và xử lý lịch sử khi đổi dedup strategy

### 31.1. Chuyển từ query-time sang ingest-time

Trước đây hệ thống lưu:

```text
up{cluster="prod-east",replica="a",job="api"}
up{cluster="prod-east",replica="b",job="api"}
```

Sau khi bật Mimir HA tracker, backend mới lưu:

```text
up{cluster="prod-east",job="api"}
```

Đây là một **thay đổi schema/label identity theo thời gian**, không chỉ tiết kiệm samples. Trên một query backend kết hợp old/new data, các queries lịch sử có thể thấy nhãn replica cũ và samples mới không có nhãn đó.

Cần kế hoạch query window migration, cutover datasource, retention của dữ liệu cũ và khả năng dedup historical data. Không thể assume metric labels thay đổi mà dashboards/rules/alerts vẫn cho cùng output.

### 31.2. Chuyển từ ingest-time sang query-time

Nếu trước đó Mimir đã drop standby data, việc chuyển sang Thanos Query **không thể tái tạo standby samples lịch sử** từ storage Mimir. Từ thời điểm bắt đầu lưu A/B độc lập về sau, query-time dedup có thể hoạt động nếu sources có replica labels đúng.

### 31.3. Rolling rollout không được tạo split-brain IDs

Nếu chỉ một nửa source replicas đổi `cluster`/`replica`, backend có thể tạm coi chúng là hai HA groups hoặc hai logical series. Lập lịch rollout, đối chiếu sample identities trước/sau, có canary và rollback.

### 31.4. Cần song song hai query views để kiểm chứng

Trong staging, trước cutover:

- View raw A/B không dedup.
- View đã dedup theo strategy cũ.
- View đã dedup theo strategy mới.
- Baseline độc lập từ application request logs, exporter counts hoặc traffic gateway.

So cùng timestamp/window và ghi sai lệch. Đừng dùng chính một query đã dedup làm “ground truth” duy nhất cho strategy mới.

## 32. Checklist trước triển khai HA dedup

### 32.1. Xác định scope đúng

- [ ] Hai Prometheus là **HA replicas scrape cùng target set**, không phải sharded workloads.
- [ ] Scrape configs, target discovery và recording rules tương đương.
- [ ] Cùng cluster/HA group ID ổn định; mỗi replica ID khác nhau.
- [ ] Có owner/tenant và quyền read/write rõ.
- [ ] Không trộn prod-east và prod-west vào cùng HA group khi targets khác.
- [ ] External labels không bị raw labels ghi đè sai nghĩa.
- [ ] Không dùng dynamic timestamp/Pod UID làm cluster/replica ID.

### 32.2. Nếu dùng Thanos Query

- [ ] Both Sidecars/StoreAPI endpoints ready và advertised external labels đúng.
- [ ] `--query.replica-label` khớp tên nhãn của sources.
- [ ] `dedup=true` có hiệu lực ở Grafana/Thanos Ruler.
- [ ] `dedup=false` dùng để inspect raw A/B khi troubleshoot.
- [ ] Thuật toán `penalty` phù hợp HA pairs; không đổi sang `chain` vì nghe có vẻ nhanh.
- [ ] StoreAPI availability, query warnings và partial response được giám sát.
- [ ] Không có labels khác khiến A/B bị coi là hai workloads khác nhau.
- [ ] Có test failover, gaps và sample correctness.

### 32.3. Nếu dùng Mimir HA tracker

- [ ] HA tracker bật ở distributor, đúng tenant/overrides.
- [ ] `cluster`/`__replica__` (hoặc custom names) khớp remote-write samples.
- [ ] Cả A và B gửi về đúng receiver/tenant với auth hợp lệ.
- [ ] KV coordination/memberlist setup đúng version.
- [ ] HTTP 202 non-elected được hiểu là expected dedup, không bị tính thành lỗi generic.
- [ ] Stored series đã loại replica label và giữ cluster label.
- [ ] Không có mixed HA groups trong request khi dùng default first-series optimization.
- [ ] Nếu cần per-series experimental, có test compatibility/performance.
- [ ] Timeout và failover data gaps nằm trong mức chấp nhận.
- [ ] Có monitoring tracker status, KV, rejected reasons và canary.

### 32.4. End-to-end correctness

- [ ] RPS thật không bị nhân đôi khi hai sources healthy.
- [ ] Khi một replica dừng, vẫn có logical metrics sau thời gian failover.
- [ ] Counter `rate` không bị tính sai nghiêm trọng quanh chuyển nguồn.
- [ ] Histogram buckets/native samples giữ semantics.
- [ ] Rules/alerts/global Grafana đều dùng đúng backend/query path.
- [ ] Error budget/SLI baseline có đối chiếu độc lập.
- [ ] Không ghi duplicate sang remote storage không kiểm soát.
- [ ] Có rollback/config version và tài liệu on-call.
- [ ] Đã chạy lab riêng trước thay đổi production.

## 33. Bài tập thực hành và suy luận có đáp án

### Bài 1 — Phát hiện double count

Hai HA replicas cùng đo 1000 RPS. Query `sum(rate(...))` qua backend không dedup ra gần 2000 RPS. Vì sao?

*Đáp án:* Vì có hai series đại diện cùng logical workload; mỗi replica đóng góp khoảng 1000 vào phép sum.

### Bài 2 — Vì sao sum without không đủ?

```promql
sum without(replica) (
  up{job="checkout"}
)
```

trả 2 khi cả hai replicas healthy. Có phải PromQL bug?

*Đáp án:* Không. `sum without` chỉ thay grouping key, không chọn một replica.

### Bài 3 — Chia 2 mọi lúc có đúng?

*Đáp án:* Không. Khi một replica down, chia 2 sẽ báo thấp sai; số replicas có thể thay đổi hoặc có gaps.

### Bài 4 — Hai HA clusters khác nhau

`cluster=prod-east,replica=a` và `cluster=prod-west,replica=b` có nên dedup với nhau?

*Đáp án:* Không, vì chúng giám sát các workloads/cluster khác nhau.

### Bài 5 — Hai shard bị gắn cùng HA cluster

A scrape nửa targets, B scrape nửa còn lại; Mimir HA tracker bầu A và drop B. Hệ quả?

*Đáp án:* Mất metrics của nửa targets B. Chỉ HA-dedup các replicas có cùng logical target set.

### Bài 6 — Nhãn của Mimir mặc định

Nhãn HA mặc định là gì?

*Đáp án:* `cluster` và `__replica__`, có thể cấu hình khác theo tenant.

### Bài 7 — Nhãn của Thanos

Thanos Query chạy `--query.replica-label=replica` nhưng sources dùng `__replica__`. Có dedup đúng không?

*Đáp án:* Không tự động. Cần thống nhất tên nhãn giữa source và query config.

### Bài 8 — HTTP 202 của non-elected Mimir source

B gửi samples và nhận 202 với elected A. Nên retry đến khi 200?

*Đáp án:* Không. Đó là HA dedup expected; cần quan sát A elected vẫn ingest và query có data.

### Bài 9 — Failover gap

Mimir A ngừng gửi, B vẫn gửi nhưng bị drop cho tới timeout. Có bảo đảm không mất điểm nào không?

*Đáp án:* Không; có thể có gap. Đo dữ liệu và chọn rate window phù hợp.

### Bài 10 — Thanos query-time có thể lấp gap không?

A thiếu dữ liệu đoạn 10:05–10:06, B có; Thanos Querier dedup có thể giúp gì?

*Đáp án:* Có thể dùng B để lấp một số gaps tùy `penalty`, StoreAPI availability và sample timing. Không bảo đảm mọi điểm.

### Bài 11 — Thuật toán chain

Có nên dùng `--deduplication.func=chain` cho mọi Prometheus HA pairs?

*Đáp án:* Không. Thanos docs nêu chain không hỗ trợ HA group dedup, thường dành cho các overlapping receive replicas phù hợp.

### Bài 12 — Mimir thiếu replica label

A/B có cluster nhưng không có `__replica__`. Mimir tracker mặc định sẽ dedup?

*Đáp án:* Không; khi thiếu một trong các nhãn HA, samples có thể được chấp nhận mà không dedup.

### Bài 13 — Mixed request

Một remote-write request chứa series đầu từ east/a, series sau từ west/b. Tại sao nguy hiểm?

*Đáp án:* Mimir HA tracker mặc định tối ưu bằng cách quyết định theo series đầu, giả định tất cả HA labels giống nhau. Có thể xử lý sai các series còn lại.

### Bài 14 — Per-series dedup

Mimir có giải pháp gì cho mixed batches?

*Đáp án:* Tính năng `ha_tracker_per_sample_dedupe` experimental ở versions tương ứng, cần kiểm thử; tốt hơn vẫn chuẩn hóa request scope.

### Bài 15 — Backend replication factor

Mimir lưu một accepted sample trên 3 ingesters. Có nghĩa phải bật HA tracker để tránh 3 values không?

*Đáp án:* Không. Đó là storage replication bên trong backend, không phải duplicate nguồn A/B.

### Bài 16 — Recording rule sai hai replicas

A và B chạy hai versions khác nhau của `service:http_requests:rate5m`. Query dedup có sửa ra một series đúng không?

*Đáp án:* Không; query layer chỉ merge streams, không sửa logic rule khác nhau. Đồng bộ rule definitions.

### Bài 17 — Alertmanager dedup

Alertmanager đã gộp hai alerts cùng labels. Grafana RPS còn bị nhân đôi. Tại sao?

*Đáp án:* Alertmanager dedup thông báo, không dedup metric samples.

### Bài 18 — External label xung đột

Raw series có `cluster=staging`, external label `cluster=production`. Khi remote_write, giá trị nào đi?

*Đáp án:* Giữ cluster=staging vì external labels không overwrite key đã có.

### Bài 19 — Lab Thanos

Query `count(up{job="shared-exporter"})` lần lượt `dedup=false` và `dedup=true`. Hai instances đều healthy, kỳ vọng gì?

*Đáp án:* Khoảng 2 và 1 nếu nguồn chia sẻ cùng target identity và Thanos Query có `--query.replica-label=replica`.

### Bài 20 — Chọn mô hình theo dữ liệu

Một đội yêu cầu giữ samples của cả A/B để xem gap lịch sử, sẵn sàng trả thêm chi phí lưu. Chọn hướng nào?

*Đáp án:* Query-time dedup qua Thanos/query layer HA-aware phù hợp mục tiêu giữ cả nguồn hơn; vẫn cần chứng minh correctness/cost.

### Bài 21 — Chọn mô hình theo chi phí

Một đội dùng Mimir, muốn giảm stored active series từ HA duplicates và chấp nhận failover gap nhỏ. Chọn hướng nào?

*Đáp án:* Mimir ingestion-time HA tracker, với labels đúng, KV coordination, 202 monitoring và failover drill.

### Bài 22 — Double count p95

Vì sao p95 có thể trông vẫn hợp lý khi histogram buckets bị nhân đôi?

*Đáp án:* Nếu tất cả buckets nhân cùng hệ số, tỷ lệ phân phối có thể giữ tương tự; nhưng counts/sums, missing-source skew và correctness vẫn sai. Phải dedup trước khi tính p95.

## 34. Câu hỏi phỏng vấn chuyên sâu

**Câu 1.** Query-time dedup khác ingestion-time dedup ở đâu?

*Gợi ý:* Query layer merge stored replicas vs receiver elect one source before storage; khác data retention/gaps/cost.

**Câu 2.** Vì sao `sum without(replica)` không khử được trùng HA?

*Gợi ý:* Nó cộng cả hai values, chỉ bỏ label.

**Câu 3.** Vì sao 2 Prometheus HA replicas cần cluster và replica labels?

*Gợi ý:* Cluster group common; replica identifies redundant source, tránh merge khác clusters.

**Câu 4.** Thanos Querier dùng flag gì để biết replica label?

*Gợi ý:* `--query.replica-label`, HTTP query `dedup` parameter.

**Câu 5.** `penalty` và `chain` khác gì?

*Gợi ý:* Penalty tránh flapping giữa HA scrapes; chain dùng cho một số replicated receive streams và không hỗ trợ HA group dedup.

**Câu 6.** Mimir HA tracker khác Mimir storage replication thế nào?

*Gợi ý:* Dedupe nguồn Prometheus HA trước ingest vs replicate accepted sample giữa ingesters.

**Câu 7.** Vì sao Mimir có thể trả HTTP 202 mà không phải lỗi?

*Gợi ý:* Replica không elected bị loại theo policy HA.

**Câu 8.** Vì sao cần KV store cho HA tracker?

*Gợi ý:* Coordination election state giữa nhiều distributor nodes.

**Câu 9.** Khi A chết, B còn sống, có luôn mất 0 samples không?

*Gợi ý:* Không, timeout/sample timing/remote write lag tạo gaps.

**Câu 10.** Mimir kiểm tra series đầu tiên trong request có rủi ro gì?

*Gợi ý:* Các batches trộn HA groups cần consistency/per-series dedup experimental.

**Câu 11.** Làm sao chứng minh query-time dedup đang bật?

*Gợi ý:* So `dedup=false`/`dedup=true` cùng expression/time, kiểm tra replica labels và logical series count.

**Câu 12.** Một dashboard chỉ có một series có chứng minh HA data đúng không?

*Gợi ý:* Chưa. Có thể chỉ thấy một store/replica, missing labels, partial response hoặc receiver tự bỏ data. Cần baseline và failover test.

## 35. Tổng kết và tài liệu chính thức

### 35.1. Những điều cần ghi nhớ

1. **HA replicas** là nhiều Prometheus cùng scrape một tập targets; không nhầm với **shards** scrape các tập khác nhau.
2. Hai time series chỉ khác replica label có thể đại diện một logical signal; nếu không dedup, `sum(rate(...))` thường **đếm đôi**.
3. **`sum without(replica)` không phải HA dedup**, còn `max` hay chia 2 không sửa được mọi counter/histogram/gap cases.
4. **Query-time Thanos Querier** có thể hợp nhất replicas bằng `--query.replica-label`, sử dụng `dedup=true` và thuật toán `penalty` cho HA-style sources.
5. **Thanos `chain` không được dùng để thay penalty cho HA groups** theo docs; nó phù hợp một số overlapping receiver streams.
6. **Ingest-time Mimir HA tracker** bầu elected replica theo `cluster`/`__replica__`, bỏ standby samples, loại replica label khi lưu và giữ cluster.
7. **Mimir HTTP 202 non-elected** có thể là dedup bình thường; không biến tất cả 202 thành lỗi, cũng không coi 202 là chứng minh standby đã được lưu.
8. **Failover có thể có data gap** vì election timeout; cần đo trong staging và dùng `rate` window đủ sample coverage.
9. **HA tracker thiếu nhãn hoặc labels không đồng nhất** có thể không dedup hoặc loại nhầm dữ liệu; mixed requests là trường hợp đặc biệt cần chú ý.
10. **Chi phí:** query-time có thể giữ hai nguồn nên tốn storage/query hơn nhưng có thể lấp historical gaps; ingest-time giảm stored samples nhưng standby đã bỏ không truy hồi được.
11. **Alertmanager dedup khác metric dedup**, storage replication của Mimir cũng là chuyện khác.
12. **Nghiệm thu bằng dữ liệu thật:** query canary, kiểm tra raw/dedup series, mất một source có kiểm soát, đo gaps, RPS/SLO và quan sát backend.
13. **Bảo mật:** labels HA không thay tenant authorization, endpoints cần TLS/auth/network policy và không expose debug/status công khai.
14. **STEP 4 NEW** chỉ xác nhận bài đã được ghi và đọc lại; chưa đồng nghĩa đã chạy lab/Content QA chuyên môn.

### 35.2. Tài liệu tham khảo

- [Thanos — Querier/Query](https://thanos.io/tip/components/query.md/): `--query.replica-label`, `dedup`, `penalty`/`chain`, StoreAPI aggregation, partial response.
- [Thanos — Sidecar](https://thanos.io/tip/components/sidecar.md/): kết nối Prometheus, TSDB path, StoreAPI, external labels và lựa chọn object storage.
- [Grafana Mimir — Configure high-availability deduplication](https://grafana.com/docs/mimir/latest/configure/configure-high-availability-deduplication/): elected replicas, `cluster`/`__replica__`, timeout, HTTP 202, per-series caveat, KV tracker.
- [Grafana Mimir — Configuration parameters](https://grafana.com/docs/mimir/latest/configure/configuration-parameters/): `enable_ha_tracker`, `accept_ha_samples`, `ha_cluster_label`/`ha_replica_label`, failover và metric options.
- [Grafana Mimir — HTTP API](https://grafana.com/docs/mimir/latest/references/http-api/): `/distributor/ha_tracker` status endpoint và query APIs.
- [Grafana Mimir — Helm HA deduplication](https://grafana.com/docs/helm-charts/mimir-distributed/latest/run-production-environment-with-helm/configure-helm-ha-deduplication/): cấu hình Mimir distributed/Helm theo tenant.
- [Cortex — Architecture](https://cortexmetrics.io/docs/architecture/): distributor HA tracker, elected replica/labels và KV backend version-specific.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `external_labels`, `remote_write`, write relabeling và scrape settings.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): time series identity, sample types và labels.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `sum`, `max` và `without`.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): counter rate, resets và histogram functions.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): consistency của recording series giữa replicas.
- [Prometheus — Alerting](https://prometheus.io/docs/alerting/latest/overview/): alerting pipeline và Alertmanager khác metric dedup.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): queues/WAL/lag/backpressure khi cả HA replicas remote-write.
- [Thanos — Security](https://thanos.io/tip/operating/security.md/): bảo vệ StoreAPI/Query/sidecar trong môi trường mạng thật.
