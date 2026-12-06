# Kiểm chứng failover và tránh coi TSDB cục bộ là cơ sở dữ liệu phân tán

Một hệ thống chạy hai Prometheus Server A và B. Cả hai đều scrape cùng danh sách targets, cùng tính recording/alerting rules, nhưng sử dụng **hai ổ đĩa và hai TSDB độc lập**. Khi A gặp sự cố, B vẫn tiếp tục scrape và cảnh báo. Tuy nhiên sau khi A khởi động lại, người vận hành truy vấn trực tiếp A thấy **một khoảng trống dữ liệu** trong thời gian nó ngừng hoạt động. Nhìn vào giao diện B, khoảng trống đó không tồn tại. Vậy hệ thống có HA hay không? Liệu cần copy WAL của B sang A, gắn chung một PVC cho hai Pod, hoặc cho một load balancer chọn ngẫu nhiên A/B để dữ liệu “tự đồng bộ”?

**Không.** Prometheus có thể đạt **high availability của việc thu thập và cảnh báo** nhờ các replica hoạt động độc lập, nhưng **TSDB cục bộ không phải cơ sở dữ liệu phân tán với replication/consensus**. Hai Prometheus không tự chuyển block/WAL cho nhau, không tự bầu leader, không đảm bảo một truy vấn trên từng replica có dữ liệu giống nhau và không tự tái tạo lịch sử ở replica vừa hỏng. Muốn có **trải nghiệm truy vấn thống nhất**, cần lớp query/merge/dedup phù hợp (chẳng hạn Thanos Querier với replica labels); muốn **lưu trữ bền vững, truy vấn toàn cục hoặc dài hạn**, cần thiết kế thêm backend/remote storage, đối chiếu giới hạn và cơ chế chịu lỗi của chính backend đó.

Đây là bài thuộc chương **HA và mở rộng** trong module `OBSERVABILITY_METRICS_PROMETHEUS`: vận hành Prometheus từ scrape/discovery/relabeling, TSDB và PromQL, recording/alerting rules, remote storage, Grafana đến kiểm soát cardinality và hiệu năng. Trọng tâm là **kiểm chứng failover bằng bằng chứng thực** và tránh suy từ “có hai Pod” sang “đã có distributed TSDB”.

**Quy tắc quan trọng:** phải định nghĩa **đang failover cái gì** — scrape, rule evaluation, notification, query access, query completeness, historical durability hay toàn bộ vùng khả dụng — rồi kiểm thử từng mục độc lập. Một hệ có thể vượt thử nghiệm “Pod B còn Running” nhưng vẫn thất bại về data completeness, duplicate alerts hoặc recovery.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **HA cho ingest/scrape** với **replicated distributed database** và **durable long-term storage**.
2. Giải thích vì sao mỗi Prometheus Server có **Head, WAL, blocks, retention và lịch sử samples riêng**, kể cả khi hai replica scrape cùng targets.
3. Thiết kế hai replica độc lập: cùng scrape scope/rules, tách storage và failure domain, có external labels phân biệt nguồn.
4. Kiểm tra **query continuity** khi một replica down, nhận diện khoảng trống khi query trực tiếp replica gặp sự cố.
5. Phân biệt load balancer đơn giản, sticky sessions và **query aggregation có HA dedup**.
6. Nhận diện **double counting** khi cộng dữ liệu từ hai replica, tránh nhầm duplicate HA với hai phân vùng traffic khác nhau.
7. Hiểu Alertmanager HA: gửi alerts tới từng peer, gossip, dedup notifications và nguyên tắc **fail-open**, không hứa exactly-once.
8. Phân biệt `replicas` với `shards` trong Prometheus Operator: một loại cho HA, loại kia phân chia targets để mở rộng quy mô.
9. Lập ma trận failure domains, xác định **RPO/RTO** theo nhu cầu và quan sát được qua phép thử an toàn.
10. Xây runbook kiểm chứng failover, phục hồi, backup/restore, query freshness, alert dedup và điều kiện rollback.

## 2. Hai replica Prometheus thực chất hoạt động như thế nào?

```mermaid
flowchart TB
    APP["Targets /metrics: service A, B, C"] --> S1["Prometheus A: scrape + rules"]
    APP --> S2["Prometheus B: scrape + rules"]
    S1 --> T1["TSDB A: Head, WAL, blocks, PVC A"]
    S2 --> T2["TSDB B: Head, WAL, blocks, PVC B"]
    S1 --> AM["Alertmanager HA cluster"]
    S2 --> AM
    T1 --> Q["Query layer có HA dedup"]
    T2 --> Q
    Q --> G["Grafana / global PromQL"]
```

Không có mũi tên đồng bộ TSDB A → TSDB B. Hai replicas **tự lấy mẫu từ exporters** và ghi vào **TSDB riêng**. Nếu A mất điện, B không cần “nhận quyền leader” để bắt đầu scrape: **B đã scrape từ trước đó**. Đây là **active-active collection**, không phải một cặp primary/standby với storage replication.

| Thành phần | Tính chất | Không được suy |
|---|---|---|
| Scrape của A và B | Từng process chủ động scrape | Một replica scrape hộ replica kia |
| Local Head/WAL | Riêng từng process/TSDB path | Hai WAL tự đồng bộ |
| Local blocks/retention | Riêng từng ổ/volume | Block xuất hiện ở A sẽ xuất hiện ở B |
| Rule evaluation | Mỗi Server tự đánh giá | Pending/firing state được chia sẻ như Raft |
| External labels | Gắn identity khi giao tiếp với hệ ngoài | Cùng labelset là có data replication |
| Alertmanager HA | Gossip trạng thái silences/notifications | Replicate toàn bộ TSDB hoặc chính xác một notification tuyệt đối |
| Query aggregator | Hợp nhất/dedup dữ liệu khi được cấu hình | Tự viết samples còn thiếu ngược lại vào TSDB A |
| Remote storage | Một hệ lưu riêng có giao thức tích hợp | Mặc định durable/consistent không cần thiết kế |

### 2.1. Mất một replica: điều gì còn, điều gì mất?

Giả sử A dừng từ 10:00 đến 10:10; B vẫn khỏe:

```text
Thời gian       A local TSDB            B local TSDB
09:59           Có samples               Có samples
10:00–10:10     Không append mới         Vẫn append
10:10           Bắt đầu append lại      Vẫn append

Query trực tiếp A: có khoảng trống 10 phút.
Query trực tiếp B: có data 10 phút (nếu B scrape thành công).
Query hợp nhất A+B có dedup: có thể đi qua khoảng trống của A bằng B.
```

**Từ “có thể” quan trọng:** query layer cần lấy được B, đúng identity/replica labels, đúng dedup semantics; B cũng phải có samples thực. Hệ không đạt global RPO/RTO chỉ nhờ A và B có cùng deployment template.

### 2.2. Mất cả hai replica

Nếu A và B cùng down vì chung power zone, network partition, credential hoặc Kubernetes node pool, **không replica nào scrape được**, bất kể có bao nhiêu Grafana dashboards. Query layer không thể dựng lại samples chưa từng được ghi. Giải pháp không phải “thêm một label replica” mà là **tách failure domains và giám sát độc lập**.

## 3. Đừng coi TSDB local là distributed database

Tài liệu Prometheus chính thức xác định **local storage không được clustered hoặc replicated**. TSDB được quản lý như một cơ sở dữ liệu **single-node**:

- Head nhận samples mới và quản lý các series đang hoạt động.
- WAL ghi append log phục vụ phục hồi local khi process restart.
- Blocks, index và chunks chứa dữ liệu lịch sử được compact theo lifecycle local.
- Retention xóa blocks theo chính sách **của riêng replica**.
- Snapshot có thể dùng cho backup, nhưng backup/restore là **quy trình riêng**, không phải live replication.

### 3.1. Các giả định sai phải loại bỏ

| Giả định | Vì sao sai |
|---|---|
| “Đặt `replicas: 2` là local TSDB đã replicated.” | Operator tạo hai processes/storage riêng, không sao chép TSDB |
| “Kubernetes Service cân bằng A/B sẽ trả dữ liệu hoàn chỉnh.” | Service thường chỉ định tuyến tới **một** backend mỗi request |
| “B có sample lúc A down nên A sẽ tự nhận lại khi lên.” | Không có local block/WAL replication A ← B |
| “Gắn một PVC RWO vào hai Pod cho HA lưu trữ.” | Hai TSDB writers đồng thời vào cùng path không được hỗ trợ, có nguy cơ lỗi/khóa/corruption |
| “Remote write bật là đảm bảo durable distributed TSDB.” | Sender/receiver/queue/retention/quota/HA dedup còn cần thiết kế |
| “Thanos Querier đã dedup tức là A được backfill.” | Dedup diễn ra ở **lớp truy vấn**, không sửa dữ liệu gốc |
| “Alertmanager HA là distributed storage của metrics.” | Nó giải bài toán phân phối/dedup **alert notifications**, không lưu Prometheus samples |

### 3.2. WAL không phải cross-node replication protocol

Khi A restart, **A đọc WAL của chính A** để phục hồi local append chưa thành block; A không tự tải WAL của B. Không rsync trực tiếp thư mục `wal/`, `chunks_head/` hoặc `index` giữa hai TSDB đang hoạt động rồi hy vọng hợp nhất thành một cơ sở dữ liệu. Những thao tác đó có thể phá tính nhất quán của Head, index, refs và block compaction.

### 3.3. Backup đúng mục tiêu

Prometheus có **TSDB snapshot API** khi được bật có chủ đích. Snapshot/backup giúp khôi phục bản lưu ở thời điểm nhất định, có thể có **RPO là khoảng thời gian từ snapshot tới sự cố**; nó không tự cấp HA real-time query. Chạy backup thủ công trong production cần quyền, storage budget, chính sách bảo mật và kiểm thử restore.

**Không dùng `kubectl cp` trên thư mục TSDB đang ghi rồi coi đó là snapshot nhất quán.** Hãy dùng cơ chế snapshot phù hợp hoặc quy trình backup được tài liệu storage support.

## 4. Phân biệt availability, consistency và durability

Một dịch vụ monitoring production thường cần tối thiểu ba tiêu chí:

| Thuộc tính | Câu hỏi kỹ thuật | Bằng chứng cần có |
|---|---|---|
| **Collection availability** | Có còn ít nhất một nơi scrape target? | `up`/scrape freshness trên replica còn sống |
| **Query availability** | Người dùng còn truy vấn được ở endpoint chung? | Query layer route tới nguồn khỏe, HTTP success, data đúng |
| **Data completeness** | Có còn mẫu trong khoảng outage được yêu cầu? | So timestamps, gaps, expected samples, labels |
| **Alert delivery** | Alert quan trọng còn được gửi khi A ngừng? | Rule firing trên B, Alertmanager peer nhận và notification |
| **Historical durability** | Nếu mất ổ/zone có thể đọc lại lịch sử? | Backup/remote storage, restore drill, retention policy |
| **Correct aggregation** | Số liệu có bị cộng trùng từ A/B không? | Có query raw và dedup baseline đối chiếu |
| **Recovery** | Hệ bình thường lại sau bao lâu? | RTO đo trong diễn tập, không chỉ Pod Ready |

**Failover thành công một tầng không chứng minh các tầng khác.** Ví dụ Grafana vẫn trả HTTP 200 nhưng biểu đồ thiếu 10 phút; đó là **query availability có thể đạt nhưng data completeness chưa đạt**.

## 5. Failure domains: tránh HA cùng một điểm lỗi

Hai replica nên khác nhau ở những điểm có thể làm chúng ngừng đồng thời:

| Phạm vi | Ví dụ lỗi | Biện pháp |
|---|---|---|
| Process/Pod | Crash, OOM, lỗi startup flags | Replicas độc lập, readiness/liveness hợp lý |
| Node | Reboot, disk full, kernel/network | Anti-affinity, PV/disk riêng và placement khác node |
| Availability zone | Mất nguồn/zone | Phân tán Pod và storage có topology phù hợp |
| Cluster control plane | Mất API server hoặc rollout sai | Bảo đảm scraper chạy khi API khó truy cập, kế hoạch recovery |
| Network path | Cả hai đi cùng một NAT/proxy/DNS lỗi | Redundant paths, kiểm thử từ từng replica |
| Credentials/expiry | Token scrape/remote expired chung | Secret rotation, staging, cảnh báo trước hạn |
| Configuration | Một rule/relabel/selector sai triển khai cả A/B | Canary, validation, phased rollout/rollback |
| Receiver/query | Cả A/B khỏe nhưng cùng remote backend down | Query/receiver HA riêng, tập trung vào dependency |
| Operator/automation | Controller tạo hai Pod có lỗi image/args giống nhau | Version pinning, change windows và emergency rollback |

**Anti-affinity là điều kiện cần có thể hữu ích, chưa phải chứng minh HA.** Hai Pod trên hai nodes nhưng cùng AZ, cùng shared storage gateway hoặc chung route tới targets vẫn có **correlated failure**.

## 6. Hai replicas độc lập: cấu hình minh họa

Ví dụ cả A và B scrape cùng exporter targets và cùng rule files, nhưng có **external replica label khác nhau**.

**Prometheus A — cấu hình chính:**

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  external_labels:
    cluster: production-eu1
    prometheus_replica: a

rule_files:
  - /etc/prometheus/rules/*.yml

scrape_configs:
  - job_name: checkout
    static_configs:
      - targets:
          - checkout-1:8080
          - checkout-2:8080
        labels:
          service: checkout

alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: prometheus_replica
  alertmanagers:
    - static_configs:
        - targets:
            - alertmanager-1:9093
            - alertmanager-2:9093
            - alertmanager-3:9093
```

**Prometheus B:** dùng **cùng nội dung trên** ngoại trừ:

```yaml
global:
  external_labels:
    cluster: production-eu1
    prometheus_replica: b
```

Đây là **đoạn khác biệt**, không phải file cấu hình B hoàn chỉnh độc lập: B phải mang cùng `scrape_configs`, `rule_files` và danh sách Alertmanager như A, đồng thời có `storage.tsdb.path`/volume riêng tại startup. Để tránh cấu hình drift, render A/B từ một template đã review rồi diff các trường được phép khác.

### 6.1. Vai trò của `external_labels`

`cluster` định danh cùng một nhóm dữ liệu/cluster; `prometheus_replica` định danh replica khác nhau cho query/remote storage. External labels được áp vào dữ liệu khi giao tiếp với hệ ngoài như remote storage hoặc Thanos sidecar/federation, **không tự xuất hiện trên mọi local instant-vector query**.

Nếu A và B có **cùng** `cluster` và **cùng** `prometheus_replica`, backend có thể không phân biệt hai nguồn. Nếu đổi `cluster` khác nhau cho hai replicas của **cùng một cluster**, lớp query có thể coi chúng thành **hai cụm khác nhau** và không dedup như ý định.

### 6.2. Tại sao `alert_relabel_configs` lại bỏ replica?

Trong ví dụ, hai Prometheus đánh giá cùng rule trên cùng targets và có cùng `cluster`. External label `prometheus_replica` làm alerts outbound khác nhãn, khiến Alertmanager có thể xem là **hai alert instances riêng biệt**.

`alert_relabel_configs` được áp **sau external labels**, do đó:

```yaml
alert_relabel_configs:
  - action: labeldrop
    regex: prometheus_replica
```

giúp hai alerts có bộ labels nhận dạng giống nhau **trước khi gửi**. Không xóa `cluster` nếu alert cùng tên của hai clusters thực sự khác nhau. Và **không áp `labeldrop` ở `metric_relabel_configs`** chỉ để dedup alert: điều đó thay đổi TSDB/metric labels, không tương đương với alert-only relabeling.

### 6.3. Lưu trữ tách biệt trong startup

```bash
# Mẫu khởi động lab A/B; yêu cầu hai config/ports/data paths độc lập.
prometheus \
  --config.file=/lab/prometheus-a.yml \
  --storage.tsdb.path=/lab/data-a \
  --web.listen-address=127.0.0.1:9090

# Terminal khác:
prometheus \
  --config.file=/lab/prometheus-b.yml \
  --storage.tsdb.path=/lab/data-b \
  --web.listen-address=127.0.0.1:9091
```

Các lệnh chỉ cho môi trường **lab** đã chuẩn bị config và quyền ghi. **Không** trỏ cả hai `--storage.tsdb.path` về cùng thư mục. Cùng host chỉ giúp học hành vi process failure, **không** chứng minh node/zone-level HA.

## 7. HA không phải primary/standby bầu leader

Prometheus A/B active-active collection không cần một cơ chế leader election để scrape:

```text
T0: A scrape mỗi 15s; B cũng scrape mỗi 15s.
T1: A mất; B vẫn đang scrape theo lịch, không chờ promote.
T2: A trở lại; A tiếp tục scrape, B vẫn scrape.
```

“Failover” ở đây có nhiều nghĩa:

- **Ở lớp ingest:** không cần chuyển quyền scrape nếu một replica vẫn làm từ đầu.
- **Ở lớp query:** query endpoint/aggregator phải chuyển sang dữ liệu B khi A mất.
- **Ở lớp notification:** Alertmanager cluster phải nhận alerts từ B và tiếp tục routing.
- **Ở lớp storage recovery:** A **không** tự lấp khoảng lịch sử của nó; cần truy vấn B/long-term backend hoặc giải pháp backfill có kiểm soát.

**Không thiết kế test bằng cách chờ một Prometheus leader đổi trạng thái**, vì không có consensus leader để đổi trong mô hình HA cơ bản này.

## 8. Load balancer đơn giản có đủ cho HA query?

Một LB có thể phát hiện A down và định tuyến request mới sang B:

```text
Grafana ──LB──┬─ Prometheus A (trống dữ liệu 10 phút khi vừa restart)
              └─ Prometheus B (đủ data trong cùng 10 phút)
```

Khi A restart thành công, LB có thể trả một request cho A, request kế tiếp cho B. Kết quả:

- Dashboard **nhảy hoặc có gaps** theo backend.
- Biểu thức `increase`/`rate` ở hai nguồn có timestamps và scrape jitter khác nhau.
- Một lần query trả series từ A **không được tự ghép** với dữ liệu B.
- Query `/api/v1/query_range` dùng một backend cụ thể và không tự fill gaps của backend đó.

**Sticky sessions** có thể giảm dao động khi refresh, nhưng không tạo HA dedup/data completeness. LB vẫn có ích cho **HTTP availability**, không thay thế lớp query hợp nhất.

### 8.1. Khi nào LB + sticky có thể tạm chấp nhận?

Với nhu cầu dashboard không yêu cầu merged historical data và người vận hành hiểu mỗi replica là một nguồn độc lập, sticky sessions có thể là giải pháp giới hạn. Phải ghi rõ **“best-effort HA query, có thể có gaps khi failover”**, không quảng bá thành TSDB replicated.

### 8.2. Tại sao query từng replica có thể khác nhau dù không có outage?

Hai replicas scrape cùng targets nhưng **không hoàn toàn đồng thời**: response timing, scrape jitter, network failures, target labels và local rule evaluation state có thể khác. Vì thế hai TSDB có thể chứa **samples khác timestamps/values**, nhất là các metrics thay đổi nhanh hoặc counters reset. Truy vấn trực tiếp A và B không phải phép kiểm tra “hai copy phải byte-identical”.

## 9. Lớp truy vấn có HA dedup: giải bài toán nào?

Một query layer như **Thanos Querier** có thể truy xuất nhiều Prometheus replicas (thông qua Thanos sidecar/StoreAPI) và thực hiện **deduplication theo nhãn replica**. Thay vì chuyển từng request đến duy nhất A hoặc B, Querier thu dữ liệu cần thiết từ cả hai nguồn rồi **hợp nhất series tương ứng** theo thuật toán được cấu hình.

```mermaid
flowchart LR
    P["Grafana / API client"] --> Q["Thanos Querier: merge + dedup"]
    Q --> SA["Thanos sidecar A / StoreAPI"]
    Q --> SB["Thanos sidecar B / StoreAPI"]
    SA --> A["Prometheus TSDB A"]
    SB --> B["Prometheus TSDB B"]
```

Ví dụ cấu hình ở mức khái niệm của Thanos Querier:

```bash
thanos query \
  --http-address=0.0.0.0:9090 \
  --endpoint=sidecar-a:10901 \
  --endpoint=sidecar-b:10901 \
  --query.replica-label=prometheus_replica
```

**Đây là mô tả cách thiết lập query layer**, không phải hướng dẫn triển khai production hoàn chỉnh: sidecars, endpoint DNS/TLS, labels và khả năng tương thích API phải tồn tại. Mỗi Prometheus có external labels `cluster=production-eu1` và `prometheus_replica=a/b` tương ứng.

### 9.1. Dedup là ở thời điểm đọc, không phải sao chép dữ liệu

Một series service-level gửi từ hai replicas có thể xuất hiện:

```text
http_requests_total{cluster="production-eu1",
                    service="checkout",
                    prometheus_replica="a"} 1000

http_requests_total{cluster="production-eu1",
                    service="checkout",
                    prometheus_replica="b"} 1001
```

Khi Querier biết `prometheus_replica` là **replica label**, nó có thể hợp nhất hai chuỗi và dùng dữ liệu B cho đoạn A bị thiếu. **Không** vì thế mà A được cập nhật sample tại timestamp đã bỏ lỡ. Query trực tiếp TSDB A vẫn có gap.

### 9.2. Bỏ qua dedup sẽ double count

Giả sử mỗi replica scrape cùng traffic của dịch vụ và ghi lại rate ~100 req/s. Nếu kết quả hiển thị là:

```text
{cluster="production-eu1",prometheus_replica="a",service="checkout"} 100
{cluster="production-eu1",prometheus_replica="b",service="checkout"} 100
```

Thì:

```promql
sum by (cluster, service) (
  rate(http_requests_total[5m])
)
```

có thể cho ~200 req/s **khi query trên nguồn HA chưa dedup**, dù traffic thật là ~100 req/s. Phải bảo đảm **HA dedup xảy ra đúng phía Query layer hoặc receiver trước khi aggregate** (tùy sản phẩm/kiến trúc). Không giải quyết bằng cách luôn lấy `max` giữa mọi source vì phép đó không bảo toàn semantics cho mọi loại metric, counter resets và shard splits.

### 9.3. Test dedup bật/tắt

Một số lớp query như Thanos Querier hỗ trợ tham số `dedup` ở query API. Trong môi trường **lab có Thanos**, chạy cùng selector ở chế độ tắt/bật dedup:

```bash
curl -sS --get 'http://querier-lab:9090/api/v1/query' \
  --data-urlencode 'query=http_requests_total{service="checkout"}' \
  --data-urlencode 'dedup=false'

curl -sS --get 'http://querier-lab:9090/api/v1/query' \
  --data-urlencode 'query=http_requests_total{service="checkout"}' \
  --data-urlencode 'dedup=true'
```

Đây là tính năng **của Thanos Query endpoint**, không phải tham số dedup chuẩn mà một Prometheus Server local bắt buộc hỗ trợ. Kỳ vọng (với hai nguồn HA có labels đúng): **không dedup → hai series; có dedup → một series logic**. Xem dữ liệu thật và series identities trước khi kết luận: hai replica không đồng nhất scrape coverage có thể tạo những chuỗi khác nhau thực sự.

### 9.4. Dedup không bảo đảm dữ liệu hoàn hảo

- Nếu **cả A và B mất scrape** cùng khoảng, Querier không thể tạo sample từ hư không.
- Nếu external labels định danh sai, Querier có thể gộp hai sources độc lập **không nên gộp**, hoặc không nhận ra replicas cần gộp.
- Nếu một source bị stale, bị chặn network hoặc bị lệch clock, query có thể khác dự kiến.
- Thanos có nhiều chiến lược dedup/merge; thuật toán có thể ưu tiên một nguồn rồi dùng nguồn kia sau độ trễ để tránh nhảy replica liên tục.
- Dedup **không thay thế HA của chính Querier/StoreAPI**, cũng không đảm bảo long-term durability nếu không có storage backend và backup phù hợp.

### 9.5. Query theo `region` hay theo `replica`?

`region`/`cluster` thường là **business/source partitions** cần giữ khi query. `prometheus_replica` là **HA identity** dùng để dedup. Đừng khai báo `region` là replica label nếu mỗi vùng scrape traffic riêng: Querier có thể gộp mất data giữa vùng, làm tổng traffic sai.

## 10. Federation không tự giải quyết tất cả bài toán HA

Hierarchical federation cho phép Prometheus tầng trên scrape các metrics từ tầng dưới qua `/federate`. Nhưng nếu tầng trên scrape **cả hai HA replicas** mà không có quy tắc chọn/dedup, dữ liệu vẫn có thể **trùng**.

| Kiến trúc | Khi A down | Điều còn cần thiết |
|---|---|---|
| Parent chỉ federate A | Parent mất dữ liệu A trong outage | Đổi target sang B hoặc có cơ chế failover |
| Parent federate cả A+B | Có data từ B | Phân biệt replica và tránh double counting |
| Parent qua LB A/B | Query/federate thường đến một backend | Gap/jitter khi đổi backend, không phải merge |
| Thanos Querier có HA dedup | Có thể ghép gaps từ B | Config replica label, StoreAPI reachability |
| Remote-write backend có HA tracking | Có thể loại duplicate tại ingest | Bật/kiểm tra đúng producer/receiver HA policy |

**Không lẫn “dữ liệu được tổng hợp” với “đã replicated”.** Một recording rule tại parent tính `sum by(service)` trên hai replica raw chưa dedup có thể **nhân đôi** sample rate. Thực hành đúng là xác định data lineage và HA identity trước khi aggregate.

## 11. Remote write có tự mang lại HA storage không?

Cả A và B có thể `remote_write` tới một backend:

```text
Prometheus A ──remote_write──┐
                              ├── Central Receiver / TSDB
Prometheus B ──remote_write──┘
```

Điều này tạo **hai luồng ghi** từ các nguồn scrape tương tự nhau. Backend phải quyết định:

- Có chấp nhận cả hai luồng thành hai series khác labels không?
- Có **HA dedup/tracking tại ingestion** theo cặp cluster/replica không?
- Có từ chối duplicate/out-of-order sample của cùng labelset không?
- Có quota/tenant/throttle cho hai writers không?
- Có durability/replication và retention bảo đảm nào không?

Các backend như Mimir/Cortex/Thanos Receive/managed metrics có chính sách HA, dedup, storage và tenant khác nhau. **Không mặc định mọi remote receiver đều có HA tracker hoặc automatically dedup.** Phải đọc đúng tài liệu product/version và kiểm thử end-to-end.

### 11.1. Remote write không làm TSDB local thành distributed TSDB

Remote write đọc dữ liệu mới và gửi qua WAL queue/shards/batches tới receiver. Thành công gửi sang receiver **không** đồng nghĩa A/B đã chia sẻ local WAL hay blocks. Nếu receiver down lâu, còn có rủi ro backlog, WAL retention và thiếu data ở backend. Do đó cần **tách mục tiêu local HA** và **mục tiêu durability của hệ lưu tập trung**.

### 11.2. Không vô tình mất replica identity

```yaml
global:
  external_labels:
    cluster: production-eu1
    prometheus_replica: a
```

Nhãn `prometheus_replica` cho backend/query layer biết data thuộc nguồn nào. Nếu `write_relabel_configs` drop hoặc ghi đè nhãn này mà chưa có cơ chế HA tracking thay thế, backend có thể gặp trùng labelsets hoặc không thể dedup như ý. Ngược lại, nếu metrics raw đã có label trùng tên, external labels **không luôn ghi đè**; cần kiểm tra labels thực ở receiver.

## 12. Alerting HA: hai Prometheus gửi alert tới Alertmanager

Hai Prometheus replicas **đánh giá rules độc lập**. Cấu hình khuyến nghị là mỗi Prometheus gửi alert tới **tất cả Alertmanager instances** của cluster, không gửi chỉ qua một LB đơn lẻ:

```yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: prometheus_replica
  alertmanagers:
    - static_configs:
        - targets:
            - alertmanager-1:9093
            - alertmanager-2:9093
            - alertmanager-3:9093
```

Khi A ngừng hoạt động, B vẫn đánh giá rules và gửi alerts (nếu đủ dữ liệu). Alertmanager peers trao đổi silences và notification state qua **gossip** để giảm notification trùng. Nhưng **Alertmanager HA không đồng bộ Prometheus alert rule pending state** và **không replicate metrics TSDB**.

### 12.1. Alertmanager cluster không phải consensus quorum

Alertmanager HA không yêu cầu leader Raft để gửi thông báo. Tài liệu mô tả mô hình **fail-open**: khi mạng partition/split-brain, ưu tiên **không bỏ sót cảnh báo**, chấp nhận có thể **gửi trùng notifications**. Mục tiêu là **at-least-once delivery**, không đảm bảo exactly-once trong mọi sự cố.

**Không dùng yêu cầu “chỉ một email duy nhất trong mọi partition” làm tiêu chí HA tuyệt đối.** Tiêu chí thực tế phải chấp nhận duplicate có giới hạn hoặc xử lý idempotency ở downstream, miễn không làm mất thông báo nghiêm trọng.

### 12.2. Mất một Alertmanager peer

```text
Prometheus A ──alert──► AM1, AM2, AM3
Prometheus B ──alert──► AM1, AM2, AM3

AM1 down:
  AM2/AM3 còn nhận và gửi alert.
  Silences/notification state còn chia sẻ trong cluster theo giao thức.
```

Nhưng nếu Prometheus chỉ cấu hình gửi tới AM1 qua một địa chỉ không dự phòng, HA Alertmanager không được khai thác như ý. Kiểm tra danh sách Alertmanager targets thực và peering health, không chỉ số Pods.

### 12.3. Mất một Prometheus có thể ảnh hưởng thời điểm cảnh báo

Rule có `for: 5m` cần theo dõi một điều kiện đủ 5 phút **trên từng process**. A và B đánh giá vào thời điểm hơi khác; nếu A down, B có thể đang `pending` hoặc `firing` theo tiến trình riêng. Không hứa failover giữ nguyên pending state từng millisecond. Cần thử alerts thật ở lab và đo thời gian notification.

### 12.4. Alert identity phải khớp

Giữ khác `cluster` nếu các nguồn khác cluster; bỏ replica label trên **alert path** qua `alert_relabel_configs` nếu hai replicas phát cùng một alert identity. Nếu B dùng rule name/severity/service khác A, Alertmanager sẽ coi khác alert instances; lỗi này không được sửa chỉ bằng giao thức gossip.

## 13. Tầng tự giám sát: ai sẽ phát hiện Prometheus mất?

Một Prometheus không thể tự đánh giá rule của mình **sau khi chính nó dừng**. Điều này đặc biệt nguy hiểm khi cả hai replicas cùng mất:

- Alert `up{job="prometheus"}==0` trong A không chạy khi A đã chết.
- B có thể phát hiện A nếu **B scrape A** và target A vẫn được discover.
- Nhưng nếu A/B cùng mất, cần **monitor độc lập** ngoài cặp đó.

Thiết kế:

```mermaid
flowchart LR
    X["External Prometheus / blackbox"] --> A["Prometheus A /-/ready + metrics"]
    X --> B["Prometheus B /-/ready + metrics"]
    X --> Q["Global Querier / health"]
    X --> AM["Alertmanager peer health"]
```

**Giám sát ngoài** có thể là Prometheus thứ ba ở failure domain khác, blackbox/exporter bên ngoài hoặc một dịch vụ monitoring độc lập. Chọn theo blast radius/rủi ro được chấp nhận.

### 13.1. `up` không đủ để phát hiện target biến khỏi discovery

`up{job="prometheus-ha"}=0` báo target đã có trong danh sách scrape nhưng lần scrape thất bại. Nếu target biến hẳn khỏi service discovery hoặc selector sai, series `up` có thể **biến mất**, không tạo một sample 0 mới. Dùng expected inventory/explicit target list hoặc `absent`/blackbox check riêng.

### 13.2. Alert minh họa khi thiếu replica

Trên monitor **độc lập** có danh sách hai targets A/B cố định:

```yaml
groups:
  - name: external-prometheus-ha-monitor
    rules:
      - alert: PrometheusHAReplicaUnavailable
        expr: |
          (
            sum(up{job="prometheus-ha"} == bool 1)
            or vector(0)
          ) < 2
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Số Prometheus replicas khỏe thấp hơn 2"
          description: "Kiểm tra targets A/B và coverage; không coi đây là query dedup test."
```

Trong ví dụ **expected=2 là cố định**, và mỗi target trả một `up`. Nếu job chứa nhiều clusters hoặc nhiều exporter targets, cần lọc/đếm theo nhóm chính xác; không dùng ngưỡng 2 toàn hệ. Điều kiện `or vector(0)` giúp tránh việc mất toàn bộ samples bị hiểu “không có dữ liệu, không fire”; monitor độc lập vẫn phải còn khả năng đánh giá và gửi alert.

### 13.3. Tách liveness khỏi data completeness

`/-/ready` trả HTTP 200 chỉ nói process có thể phục vụ API theo readiness check. Nó **không** chứng minh targets scrape đủ, TSDB không bị thiếu samples hay global query layer dedup đang đúng. Cần kết hợp application synthetic series, scrape success, query freshness và expected targets.

## 14. Prometheus Operator: `replicas` khác `shards`

Theo API Prometheus Operator:

- `spec.replicas` là **số replicas mỗi shard** để HA trong phạm vi shard.
- `spec.shards` là **số nhóm phân phối scrape targets** để mở rộng quy mô.
- Số Prometheus Pods được Operator quản lý theo mô hình thông thường là **`replicas × shards`**.

```yaml
# Trích đoạn CRD minh họa, không phải manifest production đầy đủ.
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: observability
  namespace: monitoring
spec:
  replicas: 2
  shards: 3
```

Kết quả về mặt ý tưởng: **6 Prometheus Pods**, bố trí thành **3 shards**, mỗi shard có **2 replicas**. Mỗi shard scrape tập targets của nó; hai replicas trong cùng shard **scrape trùng scope để HA**.

```text
Shards                Replicas                       Số Pod
shard 0       prometheus-0-a, prometheus-0-b          2
shard 1       prometheus-1-a, prometheus-1-b          2
shard 2       prometheus-2-a, prometheus-2-b          2
Tổng                                              6
```

**Không suy rằng tất cả 6 Pods đều scrape toàn bộ targets**. Operator sharding có chiến lược phân bổ targets theo discovery labels và cấu hình cụ thể; cần xem config/runtime targets của từng shard.

### 14.1. Scale replicas không phải scale capacity ingest toàn cục

Tăng `replicas: 1 → 2` cho cùng shard thường **nhân đôi công việc scrape** trên cùng tập targets để có dự phòng. Nó không chia đôi số series trên từng replica. Với exporter đắt hoặc quotas nghiêm ngặt, còn cần đo tải cộng thêm tại exporters/network.

### 14.2. Scale shards phân chia tải nhưng làm query khó hơn

Tăng `shards: 1 → 3` nhằm chia phạm vi targets mỗi shard và giảm Head/cardinality **mỗi process**, nhưng queries toàn cục cần hợp nhất data **qua cả ba shard**. Đây vẫn không phải replicated TSDB. Nếu mất toàn bộ replicas của shard 1, dữ liệu targets shard 1 có thể mất trong khi shards 0,2 khỏe.

### 14.3. Thay đổi shards cần migration policy

Operator tài liệu nêu sharding thay đổi phân phối targets nhưng **không tự di chuyển lịch sử TSDB blocks** giữa shards mới/cũ. Khi scale down, có thể mất đường truy cập tới dữ liệu lịch sử trên shard bị loại nếu không có retention/query-layer strategy. Một số phiên bản Operator có cơ chế **shard retention** với feature gate/chính sách riêng; kiểm tra API tương ứng, không mặc định feature tồn tại.

### 14.4. Anti-affinity và storage

Operator/Kubernetes có thể triển khai anti-affinity/zone spreading/StatefulSets, nhưng cần xác nhận **từng Pod dùng một PVC/TSDB path riêng** và placement thực phân tán. `replicas: 2` trên giấy không đảm bảo hai Pod không nằm chung node nếu scheduling không ràng buộc như mong muốn.

## 15. HA và scalability là hai trục độc lập

| Kiến trúc | High availability | Khả năng chia tải ingest | Truy vấn toàn cục |
|---|---|---|---|
| 1 Prometheus Server | Một điểm lỗi | Không | Có trong local scope |
| 2 replicas cùng scrape | Dự phòng một replica | **Không** giảm tải mỗi process | Cần query layer hoặc lựa chọn backend |
| 3 shards, mỗi shard 1 replica | Không dự phòng shard lỗi | Có thể chia tải targets | Cần query aggregation |
| 3 shards × 2 replicas | Dự phòng trong từng shard | Có chia tải theo shard | Cần merge **và** HA dedup |
| 2 replicas + remote write | Dự phòng thu thập | Không nhất thiết chia tải | Tùy receiver/query architecture |
| Thanos sidecar + Querier | Có thể tăng độ đầy đủ truy vấn | Không trực tiếp giảm scrape workload | Có merge/dedup query |

**Không thay `replicas` bằng `shards` rồi gọi “HA hơn”.** Shards giải capacity, replicas giải availability trong từng shard; kết hợp chúng cần mô hình truy vấn và vận hành phù hợp.

## 16. Xây tiêu chí failover trước khi thử

Một ca kiểm chứng phải ghi **điểm bắt đầu**, **mức lỗi đưa vào**, **dữ liệu chứng minh**, **ngưỡng chấp nhận** và **thủ tục phục hồi/rollback**. Không chỉ hỏi “restart B có thành công không?”.

| Thành phần | Tiêu chí thành công ví dụ trong lab | Điều không được suy |
|---|---|---|
| Scrape | B còn `up=1` cho các targets quan trọng suốt khoảng A down | Local TSDB A không mất data |
| Query availability | Global Querier trả dữ liệu từ B khi A không reachable | Truy vấn một backend bất kỳ có đủ lịch sử |
| Query completeness | Không có khoảng trống trong synthetic metric ở global query do mất riêng A | Cả A và B có data giống hệt từng timestamp |
| Dedup | Một workload scrape trùng được xem như một nguồn logic | Mọi backend auto-dedup |
| Alerting | B còn evaluate alert và AM peers nhận thông báo | Exactly-once notification mọi tình huống |
| Recovery | A trở lại, scrape và rule evaluation tiếp tục | A tự nhận 10 phút missed samples |
| Storage | Data A tồn tại qua process restart cùng PVC | Chịu được mất hẳn node + disk + PVC |
| Failure-domain | Mất một node/zone không làm cả hai replica dừng | Đã chịu được lỗi cấu hình chung |

### 16.1. Ghi RPO/RTO theo từng dịch vụ

- **RPO (Recovery Point Objective)**: khoảng dữ liệu được phép mất theo yêu cầu nghiệp vụ. Với local A, 10 phút A ngừng scrape thường tạo **gap 10 phút** không tự lấp trong A. Với **global query từ A+B**, RPO quan sát được có thể tốt hơn nếu B liên tục thu mẫu và được query.
- **RTO (Recovery Time Objective)**: thời gian cho chức năng mong muốn phục hồi; cần đo riêng **HTTP query**, **dữ liệu có ý nghĩa**, **alerts đến người nhận**, không chỉ Pod phase Running.
- **Detection time**: mất bao lâu để hệ ngoài phát hiện A down?
- **Failover gap**: có mất dữ liệu thực sự ở global view hoặc chỉ chậm một vài kỳ scrape/refresh?

**RPO/RTO của distributed monitoring không phải một con số duy nhất** nếu các chức năng có các failure domains và dependencies khác nhau.

### 16.2. Ví dụ tiêu chí có số (chỉ để diễn tập)

```text
Scrape interval:                    15s
Synthetic exporter phát Counter:   tăng đều 1/s
Thời gian A down:                  5 phút
Global query availability target:  phục hồi trong <=60s sau khi query layer phát hiện A lỗi
Alert delivery target:             <=3 phút sau sự kiện firing có thể quan sát
Target data loss trên global view: không thiếu toàn bộ 5 phút nếu B khỏe
```

Những ngưỡng **<=60s** và **<=3 phút** là giả định bài tập; không phải cam kết Prometheus/Thanos hay khuyến nghị SLO phổ quát. Chọn theo monitoring criticality, timeout/query-layer/cache và Alertmanager route configuration.

## 17. Chuẩn bị lab HA: không cần Kubernetes production

Một lab an toàn có thể chạy Prometheus A/B trên **hai process với TSDB directories riêng**, một exporter sinh counter đều, và một dịch vụ monitor thứ ba/Thanos Querier nếu muốn kiểm tra merged view.

### 17.1. Tập dữ liệu giả định

Exporter phục vụ:

```text
# HELP lab_events_total Tổng sự kiện đã tạo
# TYPE lab_events_total counter
lab_events_total{service="demo"} 12345
```

Đây là exposition ví dụ. Trong lab, exporter thật có thể tự tăng giá trị theo thời gian; việc gửi một file tĩnh `12345` mãi không chứng minh tính liên tục/tốc độ.

Các quan sát cần có:

- A và B cùng scrape `lab_events_total` và cùng `up{job="lab-exporter"}`.
- Mỗi process có data path/port/instance identity riêng.
- Nếu dùng query aggregator, external labels `cluster` giống nhau, `prometheus_replica` khác nhau.
- A/B scrape targets tương tự nhau, không bị lệch relabeling; có logs cho cả hai.
- Có quy trình dừng **chỉ A** và khôi phục A, không ảnh hưởng exporter/B.
- Một **điểm quan sát độc lập** ghi lại time series và trạng thái của cả hai.

### 17.2. Kiểm tra config trước khi chạy

```bash
prometheus --version
promtool check config /lab/prometheus-a.yml
promtool check config /lab/prometheus-b.yml
```

Hai cấu hình phải khác `global.external_labels.prometheus_replica`, web listen-address/TSDB path và các chi tiết endpoint lab khác có chủ đích; **không khác** job scrape scope/rule selectors nếu đang mô phỏng full HA duplicate scraping.

### 17.3. Tại sao không dùng chung localhost trong Kubernetes?

Trong hai containers khác Pods, `127.0.0.1` chỉ loopback của chính Pod/container network namespace; không phải tự trỏ tới replica kia. Các địa chỉ `prom-a:9090`, `prom-b:9090` là **DNS tên service lab giả định**; cần kiểm tra thực tế qua Kubernetes Service/port-forward trước khi dùng.

## 18. Baseline trước fault injection

**T0** phải là thời điểm cả A và B healthy, query-layer (nếu có) khỏe và app targets đều `up=1`. Lưu kết quả riêng từng nguồn:

```bash
curl -sS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="lab-exporter"}'

curl -sS --get 'http://127.0.0.1:9091/api/v1/query' \
  --data-urlencode 'query=up{job="lab-exporter"}'
```

Query Counter và rate:

```promql
lab_events_total{service="demo"}
```

```promql
rate(lab_events_total{service="demo"}[5m])
```

Kiểm tra ít nhất **nhiều kỳ scrape** trước khi xem `rate`: một Counter có một sample duy nhất trong cửa sổ sẽ không đủ để ước lượng tốc độ.

### 18.1. Lưu query_range để chứng minh liên tục

```bash
# Dùng start/end là timestamps Unix của cửa sổ lab được ghi thực.
# Các số sau chỉ minh họa cú pháp API và cần thay bằng thời gian thật.
curl -sS --get 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=lab_events_total{service="demo"}' \
  --data-urlencode 'start=1800000000' \
  --data-urlencode 'end=1800000600' \
  --data-urlencode 'step=15s'
```

**Phân biệt API step với scrape interval:** `step=15s` là các thời điểm query expression được đánh giá; nó **không tạo samples mới**. Query range với instant selector có thể trả giá trị cũ theo lookback khi chưa stale; để kiểm tra độ tươi thực, xem **sample timestamps** và metric `timestamp(...)`, không chỉ số hàng/điểm trong Grafana.

### 18.2. Ghi baseline trong bảng

| Mốc | Nguồn | Query HTTP | `up{job="lab-exporter"}` | Counter timestamp | Alert firing? |
|---|---|---|---|---|---|
| T0 | A | *Đo thực* | *Đo thực* | *Đo thực* | *Đo thực* |
| T0 | B | *Đo thực* | *Đo thực* | *Đo thực* | *Đo thực* |
| T0 | Global Querier | *Đo thực* | *Đo thực* | *Đo thực* | *Đo thực* |

Nếu không có global query layer, ghi rõ **“chưa triển khai unified view”**; không tuyên bố query failover đầy đủ chỉ vì có hai URL A/B.

## 19. Diễn tập A down: chỉ trên lab hoặc phạm vi đã phê duyệt

**Không dùng các lệnh dừng, kill Pod, network partition trên production khi chưa có change approval, rollback và owner.** Trong lab, có thể dừng **chỉ process A** đã khởi chạy thủ công; lệnh phụ thuộc cách start.

```bash
# Trong terminal nơi đang chạy Prometheus A lab:
# Ctrl+C để gửi SIGINT và dừng process A có kiểm soát.
# Không dừng Prometheus B hay exporter.
```

Sau đó quan sát:

1. **A query endpoint** không còn reachable hoặc readiness fail.
2. **B endpoint** còn trả query, tiếp tục nhận samples `lab_events_total`.
3. **Global Querier** còn trả metric từ B nếu backend vẫn reachable và dedup config đúng.
4. **External monitor** phát hiện A down trong detection SLO.
5. **Alerting**: nếu condition đang firing, B tiếp tục gửi alerts tới Alertmanager.
6. **Bản ghi sự kiện**: lưu T_fail, T_detect, T_global_healthy và batch/query failures nếu có.

### 19.1. Tránh tự gây lỗi giả

Nếu exporter nằm cùng process/node với A và cũng bị dừng, B có thể mất scrape target, khiến thí nghiệm không còn là **“mất riêng Prometheus A”**. Exporter phải là một service độc lập.

### 19.2. Thử query B khi A down

```bash
curl -sS --get 'http://127.0.0.1:9091/api/v1/query' \
  --data-urlencode 'query=lab_events_total{service="demo"}'
```

Counter vẫn tăng ở B; nhưng nếu endpoint B trả HTTP 200 với vector **rỗng** do scrape/selector sai, bài test **chưa đạt**.

### 19.3. Không trộn dữ liệu A/B vào một query thủ công thiếu dedup

Không tự tạo tổng:

```promql
sum by (service) (
  rate(lab_events_total[5m])
)
```

trên backend có **hai nguồn tương đương** mà chưa có HA dedup: kết quả có thể gần gấp đôi. Dùng query layer cấu hình replica labels và test `dedup=true/false` (nếu sản phẩm hỗ trợ) để xác minh.

## 20. Khôi phục A: data continuity không giống query availability

Sau khi hoàn tất khoảng outage, khởi động lại **A** bằng **cùng TSDB path A** (không dùng B). Kiểm tra:

1. A phát hiện/replay WAL local theo chính WAL A.
2. A query trở lại HTTP 200 với dữ liệu trước outage và mới sau restart.
3. **Khoảng A đã tắt** không tự có samples mới, trừ những tình huống source/ingestion đặc biệt khác được thiết kế riêng.
4. B tiếp tục có samples qua khoảng đó.
5. Global Querier vẫn hiển thị một chuỗi logic nếu HA dedup hoạt động.
6. Không xuất hiện duplicate service traffic sau khi A trở lại.
7. Alerts/silences/notification routing không bất ngờ lặp đáng kể ngoài chính sách.

### 20.1. Cửa sổ gap minh họa

```text
A:
08:58 ● ● ● ●
08:59 ● ● ● ●
09:00 -- A down --
09:01 [không ghi]
09:02 [không ghi]
09:03 [không ghi]
09:04 -- A lên --
09:05 ● ● ● ●

B:
08:58 ● ● ● ●
08:59 ● ● ● ●
09:00 ● ● ● ●
09:01 ● ● ● ●
09:02 ● ● ● ●
09:03 ● ● ● ●
09:04 ● ● ● ●
09:05 ● ● ● ●
```

**Một instant selector có lookback có thể giữ sample cũ trong một thời gian nếu không có staleness marker phù hợp**; query_range khi xem chỉ mỗi giá trị có thể trông như vẫn có data. Để chứng minh **sample mới không được tạo**, so timestamps, `count_over_time` của cửa sổ nguồn, và chọn khoảng kiểm tra đủ xa so với lookback. Không lấy “đường line chart không đứt” làm bằng chứng tuyệt đối.

### 20.2. Phân biệt mất lịch sử local và không query được một thời gian

- Lúc A down, **HTTP endpoint A unavailable**.
- Sau A lên, query endpoint available, nhưng **samples thuộc outage vẫn thiếu trong A**.
- B và global query layer có thể cho **data completeness** tốt hơn nếu B thu đủ.
- Nếu mất cả A/B, cả hệ không có samples của khoảng đó; query layer không thể tái tạo chúng.

**Không kết luận TSDB A “tự phục hồi lịch sử” chỉ vì Grafana datasource chung đã hiển thị liên tục.** Grafana có thể đang đọc B hoặc dedup view.

## 21. Thử từng lớp failover riêng

| Fault đưa vào | Thứ cần tiếp tục | Thứ không thể yêu cầu tự động |
|---|---|---|
| Dừng process A | B scrape và gửi alert | Local A có thêm samples khi tắt |
| Dừng A, query qua LB | HTTP query chọn B | LB tự ghép dữ liệu B vào A |
| Dừng A, query qua Querier | B cung cấp data, dedup view không gap vì A | Querier copy block từ B sang A |
| Dừng Thanos sidecar A | Querier còn truy cập B | A TSDB hết lỗi sidecar |
| Dừng Alertmanager peer 1 | Peers còn lại gửi notification | Exactly-one notification nếu gossip partition |
| Partition mạng A ↔ target | B scrape nếu đường mạng khác | A biết dùng B làm scrape proxy |
| Mất một node chứa A | B còn chạy trên node khác | A PVC được clone từ B |
| Mất cả AZ chứa A/B | Monitoring còn nếu có cụm khác | Hai replica cùng AZ bảo đảm HA zone |
| Receiver remote write down | Local A/B TSDB có thể tiếp tục | Remote backend lập tức có samples hoặc replay vô hạn |
| Sai config chung A/B | Canary/rollback giới hạn blast radius | Hai replicas tự sửa lỗi YAML giống nhau |

### 21.1. Lỗi đơn lẻ và lỗi tương quan

Chạy **chỉ một lỗi tại một thời điểm** để chứng minh failover cơ bản. Sau đó kiểm tra những **correlated failures** quan trọng riêng: mất cả node pool, cùng auth secret, cùng DNS, cùng release rollback. Các phép thử network partition hoặc mất zone cần môi trường có khả năng khôi phục và phê duyệt riêng.

### 21.2. Không biến production thành môi trường chaos test

Một bài học hướng dẫn test command không có nghĩa mọi người được phép `kubectl delete pod` hoặc chặn mạng production. Dùng staging/lab có quy mô đủ đại diện, chấp nhận sai số do traffic và có khả năng khôi phục rõ ràng. Khi production cần kiểm chứng, dùng change window/observability owner và giới hạn fault scope.

## 22. Đo RTO và freshness đúng bằng timestamp

Giả sử A down vào `T_fail` và global query sau đó tiếp tục trả data từ B. Muốn định lượng:

```text
T_fail          : lúc process A không còn phục vụ/scrape
T_detect        : external monitor báo A down
T_global_ok     : lúc global query trả data đúng từ B
T_A_restart     : lúc A process được khởi động lại
T_A_scrape_ok   : lúc A scrape thành công trở lại
```

Các độ trễ đo:

```text
Detection delay       = T_detect - T_fail
Global query recovery = T_global_ok - T_fail
A collection recovery = T_A_scrape_ok - T_A_restart
```

Những công thức là **định nghĩa phép đo**, không phải Prometheus bảo đảm một thời gian cụ thể.

### 22.1. Kiểm tra freshness một series

```promql
time() - timestamp(up{job="lab-exporter"})
```

Biểu thức dùng **timestamp mẫu được query chọn** làm cơ sở; khi sample stale/hết lookback, series có thể **không còn xuất hiện** thay vì cho số trễ tăng mãi. Cần thêm alert về expected series **missing/absent**.

### 22.2. Không nhầm giá trị Counter với timestamp

`lab_events_total` tăng từ 10.000 → 10.100 chứng minh exporter đã sinh thêm events, nhưng nếu Prometheus không scrape trong 5 phút, mức tăng có thể được thấy thành một bước nhảy **sau khi scrape lại**. Counter value *không* chứng minh Prometheus có samples tại mọi thời điểm giữa hai lần đọc.

Để kiểm tra gap, dùng:

```promql
count_over_time(
  lab_events_total{service="demo"}[5m]
)
```

Đây là số **samples thực trong range vector** tại thời điểm query, không phải số request/events. Nếu scrape đều 15s thì khoảng 5 phút có xấp xỉ 20 samples, tùy biên thời gian và tính đều; thiếu vài samples không tự động đồng nghĩa mất hoàn toàn khả năng monitoring.

### 22.3. Tách các loại gap

| Loại gap | Biểu hiện | Có tự sửa bởi query dedup không? |
|---|---|---|
| A process down, B scrape khỏe | Gap chỉ ở A | **Có thể che ở query** bằng B |
| Exporter down, cả A/B scrape thất bại | `up=0` cùng lúc; application metric stale | Không có data thực để fill |
| Thất bại network riêng A→exporter | Gap tại A; B vẫn nhận | Query dedup có thể dùng B |
| Query layer chỉ nhìn thấy A | Global query mất B dù B khỏe | Không, cần sửa StoreAPI/discovery |
| Cả A/B local TSDB mất | Mất cả local histories | Query dedup không tạo dữ liệu |
| Remote receiver backlog sau outage | Remote freshness trễ | Backend query sẽ có lag, không phải local TSDB HA |

## 23. Dashboard chứng minh HA hoạt động

Một dashboard tốt phải phân tách **replicas** và **logical cluster view**. Tối thiểu:

| Panel | Nguồn dữ liệu | Cách diễn giải |
|---|---|---|
| Prometheus A/B scrape health | External monitor `up` | Từng replica còn endpoint reachable? |
| HTTP readiness A/B | Blackbox/Service probes | Có trả API không? |
| Application scrape `up` trên từng A/B | Query trực tiếp từng replica | Replica nào còn scrape target? |
| App sample freshness | Per-replica timestamp metrics | Có samples mới đúng lịch? |
| Query availability | Thanos Querier / global API | Request global còn thành công? |
| Dedup on/off series count | Query layer | Hai replica có bị double count không? |
| Query errors/latency | Querier / Grafana datasource | Merge/query có timeout hoặc incomplete không? |
| TSDB Head/append rate per replica | Self-metrics của từng Prometheus | Process khỏe, nhận samples mới? |
| Alert firing per replica | Rules API/alert metrics | B còn tính rules khi A down? |
| Alertmanager peer health | Cluster/status metrics | Peer có thể route notifications? |
| Remote-write queue/backlog | Nếu có remote backend | Có chậm/mất samples ở đường remote? |
| PVC free bytes/disk errors | Node/storage metrics | Volume riêng đủ chỗ và healthy? |

### 23.1. PromQL mẫu trên hệ quan sát độc lập

```promql
# External monitor scrape cả A và B bằng job riêng.
up{job="prometheus-ha"}
```

```promql
# Tỷ lệ scrape thất bại của từng Prometheus trong 5 phút
# chỉ có ý nghĩa khi up series tồn tại.
1 - avg_over_time(up{job="prometheus-ha"}[5m])
```

```promql
# Số replica được scrape thành công ở thời điểm hiện tại.
# Ví dụ một cặp cố định; kiểm tra expected inventory riêng.
sum(up{job="prometheus-ha"} == bool 1)
```

```promql
# Tốc độ samples appended trên từng process được external monitor scrape.
rate(
  prometheus_tsdb_head_samples_appended_total{
    job="prometheus-ha"
  }[5m]
)
```

**Cảnh báo về nhãn:** khi Prometheus tự scrape exporters và khi external monitor scrape Prometheus A/B, các nhãn `job`/`instance` có thể khác. Không copy selector `job="prometheus-ha"` vào một deployment khác rồi diễn giải empty vector thành zero; lấy labels thật ở datasource.

### 23.2. Đừng cộng metric của hai replica thành tải thực

Nếu A/B cùng ghi 10.000 samples/s từ **cùng** workload, cộng `rate(prometheus_tsdb_head_samples_appended_total[5m])` trên cả hai cho **20.000 samples/s tổng công việc của hai processes**, không phải 20.000 **unique application samples/s**. Có thể dùng số tổng để sizing **collector CPU/storage/network**, nhưng không dùng nó để báo “traffic service tăng gấp đôi”.

## 24. Alerting: bộ tín hiệu độc lập

Một hệ HA tốt cần cảnh báo về **mất một replica** trước khi mất cả cặp, và có cảnh báo bên ngoài khi **cả hai** không còn reachable.

### 24.1. Mất một hoặc hai replicas

Trên external monitor có đúng hai static targets A/B:

```yaml
groups:
  - name: monitoring-ha
    interval: 30s
    rules:
      - alert: PrometheusHAReplicaDegraded
        expr: |
          (
            sum(up{job="prometheus-ha"} == bool 1)
            or vector(0)
          ) == 1
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Chỉ còn một Prometheus replica được external monitor scrape"

      - alert: PrometheusHABothUnavailable
        expr: |
          (
            sum(up{job="prometheus-ha"} == bool 1)
            or vector(0)
          ) == 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "External monitor không scrape thành công replica nào"
```

**Giới hạn:** nếu cả A/B biến khỏi discovery nhưng external monitor vẫn khỏe, `or vector(0)` giữ số lượng về 0 để cảnh báo; nhưng nếu chính external monitor cũng down, **rules không thể chạy**. Bố trí một kênh giám sát heartbeat/độc lập cho nó khi yêu cầu nghiêm ngặt.

### 24.2. Alert thiếu data không đồng nghĩa no errors

```promql
# Ví dụ kiểm tra absence của một series canary.
absent(
  lab_events_total{service="demo"}
)
```

Kết quả chỉ nói **không có series phù hợp tại thời điểm query trong datasource đó**. Nó không chứng minh lỗi nằm ở scrape, relabel, TSDB, query layer hay remote receiver. Runbook phải tìm nguyên nhân theo chặng.

### 24.3. Alert thiếu coverage trong sharded cluster

Nếu một shard mất cả hai replicas, global query có thể vẫn có data từ shards khác. **Không** dùng tổng số Pods Running hoặc số series aggregate để chứng minh cả shards có coverage. Giám sát **expected shard IDs/target partitions** và ít nhất một healthy replica cho mỗi shard.

## 25. RPO/RTO của backup, remote storage và query dedup khác nhau

| Cơ chế | Đối tượng bảo vệ | Hạn chế cần ghi |
|---|---|---|
| Replicas cùng scrape | Sự liên tục thu thập/alerts khi một process mất | Không tự đồng bộ data vào replica hỏng |
| Local PVC bền vững | Local WAL/blocks qua Pod restart/reschedule hợp lệ | Mất volume/zone vẫn có thể mất local data |
| TSDB snapshots/backups | Khôi phục data đến snapshot checkpoint | RPO bằng khoảng chưa backup; restore cần thời gian |
| Remote write | Gửi samples mới vào hệ khác | Queue lag/WAL retention/receiver HA policy cần thiết kế |
| Thanos sidecar + object store | Lưu blocks theo vòng đời và query lịch sử | Chưa bảo đảm samples vừa append được upload ngay |
| Thanos Querier dedup | Trải nghiệm query thống nhất HA replicas | Không sửa TSDB local hay tạo samples nếu cả hai mất |
| Backend distributed có replication thật | Tùy cấu hình backend, có thể tăng durability | Cần đánh giá quorum/consistency/retention theo sản phẩm |

### 25.1. Ví dụ snapshot mỗi 6 giờ

Giả sử bản snapshot gần nhất lúc 12:00, TSDB A mất hẳn disk lúc 15:00. Nếu không có bản sao/lớp lưu khác, restore từ snapshot có thể mất **khoảng 3 giờ dữ liệu A ghi sau snapshot** (RPO thực tế trong ví dụ); mức tối đa theo lịch có thể gần 6 giờ. Đây là giả định backup hoàn chỉnh và còn đọc được, không tính data A trùng ở B.

Nếu B vẫn có lịch sử đó, **global query có thể tiếp tục hiển thị** nhưng backup của A **không được tự cập nhật**. Có thể cần phục hồi A như một replica mới thu thập từ hiện tại, không phải import raw blocks từ B đang chạy.

### 25.2. Khôi phục TSDB không phải thao tác gắn shared volume

Khi một volume hỏng, cần:

1. Xác nhận replica còn lại/các backend còn dữ liệu để giữ monitoring liên tục.
2. Xác định có backup/snapshot hợp lệ và policy phục hồi riêng process không.
3. Dựng process mới với **volume riêng** và khôi phục theo công cụ đúng version.
4. Kiểm tra TSDB mở được, WAL replay, block metadata và corruption alerts.
5. Chạy query test trên bản restore và so global query view.
6. Giữ bảo mật/retention/compliance của dữ liệu metrics.

Không chép trực tiếp các `chunks_head/`/`wal/` giữa hai TSDB đang sống; không đổi lock policy để hai processes cùng ghi vào một thư mục.

## 26. Thực hành tính toán — một lỗi replica, một lỗi cả cặp

**Dữ kiện:**

```text
Một job có 40.000 series ổn định.
Scrape interval của A và B: 15 giây.
Mỗi replica có local TSDB riêng và scrape đầy đủ.
Outage 1: A down 10 phút, B khỏe.
Outage 2: A và B cùng down 10 phút.
```

### 26.1. Mỗi replica ghi gần bao nhiêu samples/s?

```text
40.000 / 15 ≈ 2.666,7 samples/s trên mỗi replica.
Tổng công việc ingest cả A+B ≈ 5.333,3 samples/s.
Nhưng số samples logic không trùng theo workload ≈ 2.666,7/s.
```

Đây là mô hình **mọi series có một sample mỗi scrape thành công**, chưa tính metrics tự sinh, recording rules, native histogram types, scrape failures hoặc churn.

### 26.2. Outage 1: A down 10 phút

```text
Số samples A không thể scrape: ~2.666,7 × 600 = 1.600.000.
Số samples B vẫn có thể scrape: ~1.600.000.
Global query có dedup và B healthy: có thể giữ coverage liên tục.
A local TSDB sau restart: vẫn thiếu khoảng 1,6 triệu sample events đó.
```

**Không suy rằng dedup tự copy 1,6 triệu samples B sang A.**

### 26.3. Outage 2: cả A/B down 10 phút

```text
Logical samples không được thu: khoảng 1.600.000.
Query layer không thể tạo lại các samples này.
Nếu có hệ scrape thứ ba độc lập thì nó là một nguồn khác,
không phải tác dụng mặc định của A/B HA.
```

Con số đếm logical sample events khác **số lần scrape từ cả hai**: trong outage 2 tổng công việc đáng lẽ A+B có thể là 3,2 triệu sample events, nhưng logical coverage của target mất tương ứng 1,6 triệu sample events.

### 26.4. Câu hỏi về RPO

1. **A tự phục hồi 10 phút data thiếu nhờ WAL B không?** Không.
2. **Global query có thể không gap ở outage 1 không?** Có nếu query B đúng và dữ liệu B đầy đủ.
3. **Ở outage 2 có thể không gap tự nhiên không?** Không, nếu không có nguồn thứ ba/ingest mechanism khác.
4. **HA có làm giảm một nửa CPU của mỗi Prometheus không?** Không; A/B vẫn scrape trùng targets.
5. **Snapshots A và B có cùng ULID blocks không?** Không nên giả định; mỗi TSDB tạo blocks/compaction riêng.

## 27. Bài thực hành A — nhận diện HA thật trong bốn thiết kế

Cho bốn phương án:

**Phương án A:** hai Pod cùng dùng một PVC và cùng `--storage.tsdb.path`.

**Phương án B:** hai Prometheus Servers có cùng scrape targets, mỗi Pod có PVC riêng, chạy trên hai nodes, Alertmanager cluster và Thanos Querier có HA dedup.

**Phương án C:** một Prometheus Server, hai Kubernetes Services cùng trỏ tới Pod đó.

**Phương án D:** ba Prometheus shards, mỗi shard có một replica, tổng ba Pods; global query dùng Thanos Query.

| Câu hỏi | A | B | C | D |
|---|---|---|---|---|
| Có hai độc lập local TSDB writers hợp lệ? | **Không** (shared path sai) | Có | Không | Có, nhưng chia targets |
| Một replica scrape hỏng, cùng scope vẫn được thu? | Không thể tin cậy | **Có thể** | Không | **Không**, nếu shard đó chỉ có một replica |
| Có giảm ingest load trên mỗi process? | Không | Không: vẫn scrape trùng | Không | Có thể: chia targets |
| Có query hợp nhất? | Không nêu | Có, với dedup | Không | Có, nhưng thiếu redundancy mỗi shard |
| Có local TSDB được replicate tự động? | Không | **Không** | Không | Không |

**Đáp án:** B là mô hình điển hình **collection HA + unified query** trong các điều kiện đã mô tả. Tuy nhiên B vẫn cần kiểm tra failure-domain thực (hai nodes có cùng AZ không?), durability của storage, receiver/query HA và đúng config/labels.

### 27.1. Chọn kiến trúc với yêu cầu 200.000 series/cluster

Nếu mỗi Prometheus có thể scrape toàn bộ 200.000 series an toàn, **2 replicas cùng scope** có thể phục vụ HA. Nếu mỗi process chỉ được budget ~80.000 series, chỉ tăng replicas **không** giảm cardinality/process; cần **shards** rồi nhân replicas từng shard, và query layer hợp nhất.

Không lấy “3 shards × 2 replicas = 6 Pods” rồi kết luận giá/CPU tự giảm. Tổng số scrape có thể vẫn gần **2 lần mỗi logical target**, cộng overhead query/dedup.

## 28. Bài thực hành B — xác minh query dedup bằng hai replica labels

Giả lập dữ liệu đang có ở Querier:

```text
http_requests_total{cluster="eu1",service="payments",prometheus_replica="a"} 10000
http_requests_total{cluster="eu1",service="payments",prometheus_replica="b"} 10004
http_requests_total{cluster="us1",service="payments",prometheus_replica="a"} 8000
```

**Bước 1:** xác minh query-layer được cấu hình `--query.replica-label=prometheus_replica` và cả ba data sources có external labels đúng.

**Bước 2:** khi query **không dedup**, xem ba source series còn phân biệt bởi `cluster`/`prometheus_replica` không.

**Bước 3:** khi query **có dedup**, mong đợi hai logical groups (`eu1/payments` và `us1/payments`), chứ không phải một group gộp EU/US.

**Bước 4:** nếu cần traffic tổng hai clusters, dùng query rate và `sum` **sau khi dedup**:

```promql
sum by (service) (
  rate(http_requests_total{service="payments"}[5m])
)
```

**Cảnh báo:** những giá trị Counter mẫu 10.000/10.004/8.000 chỉ là snapshots; không thể suy tốc độ req/s từ một sample. Bài test thực cần nhiều samples và data source timestamps thực.

### 28.1. Kiểm tra khi label contract sai

Nếu một replica có `cluster="eu1"` còn replica kia có `cluster="europe-1"`, Querier có thể coi đó là **hai nguồn độc lập** vì chúng khác nhiều hơn `prometheus_replica`. Tương tự, nếu đặt `prometheus_replica="a"` cho hai nguồn **khác cluster**, Querier không nên gộp cluster do `cluster` vẫn khác; nếu thiếu cluster labels, có nguy cơ merge sai.

**Tiêu chí đạt:** chứng minh query dedup hợp nhất đúng HA group mà không hợp nhất khác clusters/shards.

## 29. Bài thực hành C — alerting HA không phải exactly-once

Giả sử có:

```text
Prometheus A/B:
  Cùng alert rule HighErrorRate
  Cùng scrape target/rule expression
  External labels cluster=eu1, prometheus_replica=a/b
Alertmanager peers: am1, am2, am3
```

### Phần A: identity

**Nếu không có `alert_relabel_configs`:** alerts A/B có thể khác nhau ở `prometheus_replica`, gây hai alert identities. **Nếu có `labeldrop prometheus_replica` ở alert path:** alerts còn cùng identity (nếu các labels khác giống nhau), thuận lợi cho Alertmanager dedup.

### Phần B: mất A

B vẫn có thể evaluate HighErrorRate và gửi tới peers. **Không khẳng định B tiếp nối `for` state của A** vì rule state được theo dõi từng process.

### Phần C: mất am1

am2/am3 còn có thể nhận và gửi thông báo nếu network/gossip cluster hoạt động. Không cần đợi một Alertmanager “leader” được bầu.

### Phần D: partition am1 khỏi am2/am3

Theo fail-open, có thể có **duplicate notifications** ở hai partition; đánh giá sự kiện là **đảm bảo không bỏ sót thông báo hơn là exactly-once**. Nếu nghiệp vụ không chịu được duplicate, tích hợp nhận alert nên hỗ trợ dedup/idempotency riêng.

### Bảng kết quả

| Fault | Bằng chứng cần lấy | Tiêu chí phù hợp |
|---|---|---|
| A down | Rule B firing, notification qua AM cluster | Không mất alert coverage do mất riêng A |
| am1 down | Alerts đến am2/am3 | Vẫn route được |
| Partition giữa peers | Notification logs và peer health | Có thể duplicate, không kỳ vọng exactly-once |
| Đổi labels sai | Hai alert instances thay vì một | Sửa alert relabeling |
| B và A cùng down | External monitor phát hiện | Không kỳ vọng local rules tự gửi |

## 30. Bài thực hành D — phân biệt mất process với mất storage

Một TSDB A có retention 15 ngày và snapshot 1 lần/ngày. B có TSDB riêng, cũng retention 15 ngày. Điều gì xảy ra?

| Sự cố | Đáp án |
|---|---|
| A process restart, PVC A còn | Local WAL replay và các blocks còn, có thể phục hồi local data |
| A Pod bị xóa nhưng PVC được gắn lại đúng Pod | Có thể giữ local TSDB, phụ thuộc storage orchestration |
| Mất hẳn PVC A | Dữ liệu A mất nếu không có backup/remote copies |
| Mất PVC A, B khỏe | Có thể query B, nhưng A không tự khôi phục blocks từ B |
| Mất cả PVC A/B | Phải dựa vào backups/remote storage nếu có |
| Restore snapshot A hôm qua | Có thể thiếu data sau snapshot của A; không tự replay từ B |
| Shared PVC cho A/B cùng ghi | Không hỗ trợ như replication/HA và có rủi ro phá dữ liệu |

**Kết luận:** “2 replicas” **không thay** backup/restore; “có backup” **không thay** continuous collection HA. Cần cả hai khi yêu cầu vừa có availability vừa có historical durability.

## 31. Bài thực hành E — ma trận Prometheus Operator shards × replicas

Tính số Pods và điều gì còn khi một Pod hỏng:

| `shards` | `replicas` | Tổng Pods | Khi mất một Pod |
|---:|---:|---:|---|
| 1 | 1 | 1 | Toàn bộ scrape job có thể mất |
| 1 | 2 | 2 | Replica còn lại có thể tiếp tục scrape cùng scope |
| 2 | 1 | 2 | Một nhóm targets của shard lỗi mất |
| 2 | 2 | 4 | Replica của shard bị lỗi có thể tiếp tục |
| 4 | 2 | 8 | Tối đa một replica mất trong từng shard vẫn có coverage nếu các replica còn lại khỏe |

**Lưu ý:** Bảng giả định targets được sharding đúng, mỗi shard có cùng scope giữa replicas, không có component chung bị lỗi. Nếu một exporter target bị chặn mạng từ cả hai replicas của shard đó, `replicas:2` vẫn không giải quyết.

### 31.1. Thử thay `shards` theo hướng an toàn

1. Lấy baseline targets của từng shard và tổng số logical targets.
2. Xem Operator version, sharding strategy và selectors/`__tmp_hash` custom.
3. Xác nhận số replicas của mỗi shard và PV/storage identity.
4. Trên staging, tăng shards với mục tiêu phân tải, kiểm tra coverage không thiếu/không trùng ngoài ý định.
5. Đảm bảo query layer nhận tất cả shards và dedup đúng replicas **trong mỗi shard**.
6. Không scale-down production nếu chưa có kế hoạch tiếp tục query lịch sử từ shards bị loại.

## 32. Runbook A — một Prometheus replica down

**Triệu chứng:** A không reachable, B còn Running/Ready.

1. **Xác nhận lỗi:** external monitor/blackbox cho A, logs/process/PVC/CPU/OOM và sự kiện deploy.
2. **Kiểm tra B:** query trực tiếp B, `up` của application targets và sample freshness.
3. **Kiểm tra global query:** còn query được B, không bị dính load-balancing tới A hoặc StoreAPI timeout kéo dài.
4. **Kiểm tra HA dedup:** không xuất hiện duplicate metric series hoặc lưu lượng gấp đôi.
5. **Kiểm tra Alertmanager:** B còn đánh giá rules, peers còn nhận alerts, không có unexpected silence.
6. **Chống lỗi tương quan:** tạm hoãn rollout có thể tác động B, xác nhận node/zone B khỏe.
7. **Khôi phục A:** dùng đúng image/config, TSDB path A riêng, không dùng PVC B.
8. **Xác minh sau phục hồi:** A scrape lại, local gaps được ghi nhận và global view vẫn đủ.
9. **Postmortem:** detection delay, query availability, data coverage, notification gaps, storage cause.

**Không làm:** gắn PV B sang A khi B còn chạy; rsync WAL/Head B→A; tắt HA dedup để “xem A đã có data”.

## 33. Runbook B — global query trả dữ liệu thiếu hoặc trùng

### 33.1. Data bị thiếu

1. Xác nhận metric còn ở A hoặc B khi query trực tiếp.
2. Kiểm tra sidecar/StoreAPI health từng nguồn, Querier endpoint list và network timeouts.
3. Kiểm tra external labels `cluster/prometheus_replica` thực tế.
4. So dedup bật/tắt để xác định nhóm series nào bị merge/missing.
5. Kiểm tra query time range/lookback/staleness và target health.
6. Nếu mất cả A/B, báo **data gap thực**, không cố tạo điểm bằng fill-zero không có ngữ nghĩa.

### 33.2. Data bị double count

1. Query raw với dedup tắt để xem hai replicas cùng logical workload.
2. Kiểm tra Querier có `--query.replica-label` đúng tên nhãn không.
3. Xem hai sources có cùng `cluster`/`service` nhưng khác replica label đúng không.
4. Xác minh không gộp sai **hai shards khác nhau** (chúng không phải HA replicas của cùng scope).
5. Nếu remote receiver thực hiện ingest-time HA dedup, kiểm tra config/tracking và out-of-order rejects.
6. Sau sửa, so rates/histograms/numerator-denominator SLO với baseline.

**Không chữa bằng `sum without(prometheus_replica)` đơn thuần**: bỏ nhãn trong aggregation **không loại bỏ duplicated samples**, mà thường cộng cả hai lần.

## 34. Runbook C — cả hai replicas cùng mất hoặc Alertmanager tách mạng

### 34.1. A và B cùng không truy cập được

Ưu tiên xác định lỗi **chung** trước:

- Có chung node pool/zone không?
- Có lỗi DNS/NetworkPolicy/ingress hoặc credential rotation không?
- Có rollout dùng image/config sai cho cả hai không?
- Có hết dung lượng PV/storage backend dùng chung không?
- Có mất toàn bộ exporter/target network không?

Khôi phục một đường **collection** trước nếu an toàn, rồi query-layer và alerting. Từ góc nhìn SLO, ghi nhận khoảng thiếu data, không khẳng định các samples tồn tại nếu chưa kiểm tra source/remote/backup.

### 34.2. Alertmanager split-brain

Kiểm tra peer membership/health và logs, nhưng nhớ **fail-open có thể gây duplicate notifications**. Không cố ép Alertmanager thành chế độ “single leader” khi kiến trúc được thiết kế khác. Ưu tiên network restoration và đảm bảo ít nhất một peer có thể gửi alert, đồng thời thông báo hệ thống downstream về khả năng duplicate.

### 34.3. Cảnh báo từ ngoài

Một hệ monitoring bị mất hoàn toàn không thể phát alert nội bộ, nên **external monitor/heartbeat** là yêu cầu cho monitoring hạ tầng trọng yếu. Đảm bảo tuyến báo ra ngoài không phụ thuộc hoàn toàn vào hai replica đang hỏng.

## 35. Ngộ nhận thường gặp và tác động thực tế

| Ngộ nhận | Hiểu đúng |
|---|---|
| “Hai Pods có cùng scrape config là một database cluster.” | Hai collectors với local TSDB độc lập |
| “Kubernetes Service đã tự merge A/B metrics.” | Service định tuyến request, không dedup TSDB |
| “Chạy replicas=2 làm tải scrape mỗi process giảm nửa.” | Mỗi replica scrape đầy đủ target scope |
| “Thanos Querier sửa TSDB replica mất data.” | Query-time merge/dedup; không backfill local |
| “Đặt hai writers lên chung PVC là có HA.” | Cùng path không hỗ trợ concurrent TSDB writers |
| “HA luôn exactly-once alerts.” | Alertmanager fail-open, có thể duplicate khi partition |
| “Prometheus có Raft leader tự thay thế.” | Active-active scraping, không có consensus TSDB replication |
| “Thêm shards là có redundancy.” | Shards chia targets; muốn HA cần replicas per shard |
| “Remote write nghĩa là receiver chắc chắn durable.” | Phụ thuộc receiver/queue/replication/retention thực |
| “Chỉ cần `/-/ready` 200 là hoàn thành failover.” | Còn phải đo query data, freshness, alerts |
| “A restart sẽ tự lấp gap bằng WAL của B.” | A chỉ replay WAL/blocks của A |
| “Ngưỡng `up == 0` phát hiện mọi target biến mất.” | Target có thể biến khỏi discovery, cần expected inventory |
| “Một global `sum(rate(...))` trên A+B là traffic đúng.” | Có thể gấp đôi khi chưa HA dedup |
| “HA Alertmanager lưu lịch sử time series.” | Nó xử lý silences/notification logs |
| “Nếu mất cùng vùng, query layer vẫn tạo data.” | Không có samples khi tất cả collectors cùng mất |
| “Backup TSDB là liên tục replicating storage.” | Backup có RPO, restore có RTO |
| “Cùng external labels ở A/B là hợp lý để dedup.” | Phải khác **replica label**, giống những source labels phù hợp |
| “`shards: 3, replicas: 2` là 3 Pods.” | Là 6 Pods trong mô hình Operator thông thường |
| “Dùng `max` thay dedup cho mọi loại metric.” | Có thể làm sai Counter/histogram/coverage |
| “Alert pending state được sync giữa Prometheus A/B.” | Rule state là của từng process |

## 36. Bảng nghiệm thu failover thực tế

Một thay đổi HA chỉ được xem là nghiệm thu kỹ thuật khi có **bằng chứng từ cả hai lần chuyển trạng thái**: A healthy → A down → A recovered. Bảng ghi kết quả cần phản ánh phép đo thực, không dùng “assumed PASS”.

| Bằng chứng | Trước thử | A down | A recovered | Đạt khi |
|---|---|---|---|---|
| A readiness | Healthy | Unreachable | Healthy | Fault đúng scope, phục hồi được |
| B readiness | Healthy | Healthy | Healthy | B không mất theo A |
| Exporter health qua B | `up=1` | `up=1` | `up=1` | B scrape liên tục |
| Query B sample timestamp | Tươi | Tươi | Tươi | Không bỏ mất source samples |
| Global query HTTP | 2xx | 2xx từ B | 2xx | Query layer chọn nguồn khỏe |
| Global query sample coverage | Đủ | Đủ theo SLO | Đủ | A gap được query-layer bù bằng B |
| Global logical series count | 1 | 1 | 1 | Không nhân đôi khi A trở lại |
| A local series gap | Không | Không query được | Có gap lịch sử | Ghi nhận giới hạn local HA |
| Alert B firing/notifications | Hoạt động | Hoạt động | Hoạt động | Không mất alert coverage |
| Alertmanager peers | Khỏe | Khỏe | Khỏe | Ít nhất một tuyến thông báo duy trì |
| External monitor | Healthy | Alarm A down | Resolved | Tự phát hiện lỗi ngoài A/B |
| PVC A/B | Riêng biệt | B còn | A mount đúng | Không gắn shared TSDB |
| RTO/RPO | Baseline | Đo từ timestamps | Tổng kết | Không vượt mục tiêu được duyệt |

### 36.1. Định nghĩa failover gap dùng trong báo cáo

**Không dùng** “số phút A down” trực tiếp làm độ mất data toàn hệ. Cần báo hai con số riêng:

- **Local gap A:** thời gian A không có samples thật.
- **Global logical gap:** thời gian query tổng hợp không có samples nào từ A hoặc B cho cùng logical workload.

Ví dụ A down 8 phút và B khỏe có thể cho **local gap A ≈ 8 phút**, trong khi global logical gap **xấp xỉ 0 phút do mất riêng A** (vẫn có jitter/timeout tùy môi trường). Nếu cả A/B mất, global gap không thể tự tránh.

### 36.2. Phân biệt nguồn xác nhận

Một lời khẳng định “PASS” nên kèm địa chỉ/identity **nguồn bằng chứng**: external monitor, endpoint A, endpoint B, Thanos Querier và Alertmanager logs. Không dùng một ảnh Grafana duy nhất để chứng minh tất cả các layers.

## 37. Checklist production trước và sau diễn tập

| Hạng mục | Tiêu chí đạt |
|---|---|
| Phạm vi lỗi | Có một fault scenario duy nhất và owner |
| Quyền thay đổi | Có approval/change window nếu không phải lab |
| Binary/version | A/B được pin và kiểm tra phiên bản phù hợp |
| Scrape scope | Hai replicas cùng shard scrape đúng cùng targets |
| Target identities | Nhãn `job`/`instance` không xung đột ngoài ý định |
| Storage separation | A/B có độc lập TSDB paths, PVCs, locks |
| Failure-domain | Khác nodes/AZ nếu mục tiêu yêu cầu |
| External labels | Cùng logical `cluster`, khác `prometheus_replica` |
| Alert relabel | Replica label chỉ bị loại trên alert path khi cần dedup |
| Alertmanager | Prometheus gửi tới các peers, gossip health có monitor |
| Query layer | Querier lấy cả A/B và hiểu replica labels |
| Dedup proof | Raw = 2 sources; logical view = 1 series/HA group |
| Shard proof | Shard sets không bị dedup nhầm với replicas |
| Source health | Exporter/canary hoạt động độc lập khỏi A |
| External monitor | Có thể phát hiện cả A/B down khi local rule engines ngừng |
| Baseline | Lưu `up`, Counter timestamps, query_range, alert logs |
| Query freshness | Đo tuổi sample thực, xử lý empty/stale |
| Query continuity | Có query trong outage và sau A recovered |
| Data gaps | Ghi rõ local gap A và global logical gap |
| Alert delivery | B firing, AM tiếp nhận và thông báo, duplicate policy rõ |
| Remote write | Nếu bật, backlog/HA tracker/receiver retention được kiểm tra |
| Object store | Nếu dùng Thanos, uploads và khả năng query lịch sử được đo |
| Snapshot | Backup/restore policy độc lập với scrape HA |
| RPO/RTO | Đặt ngưỡng cho query, data completeness, notifications |
| Rollback | Có lệnh/manifest cũ, đảm bảo B không bị thay đổi khi A lỗi |
| Post-test | A và B đều scrape, query dedup vẫn đúng |
| Evidence | Lưu timestamps, dữ liệu và sai số của phép đo |
| No destructive shortcut | Không copy WAL/TSDB đang live hay share writable volume |
| Sign-off | Chủ sở hữu monitoring và storage xác nhận các giới hạn còn lại |

## 38. Câu hỏi tự kiểm tra

1. **Hai replicas Prometheus có phải một distributed TSDB không?** Không.
2. **A down, B còn scrape; A có tự lấy data đã mất từ B không?** Không.
3. **B cần bầu làm primary mới bắt đầu scrape khi A mất không?** Không, B đã scrape từ trước.
4. **WAL của A có tự chứa mẫu B đã scrape không?** Không.
5. **Hai writers có được dùng chung một `--storage.tsdb.path` không?** Không.
6. **Một Kubernetes Service cân bằng A/B có hợp nhất gaps không?** Không, chỉ điều phối requests.
7. **Sticky session có bảo đảm global data completeness không?** Không.
8. **Thanos Querier dedup hoạt động ở đâu?** Lớp truy vấn trên nhiều sources.
9. **Bật dedup có sửa local TSDB A không?** Không.
10. **Nếu thiếu `--query.replica-label`, điều gì có thể xảy ra?** Hai series HA tồn tại song song/double counting.
11. **Có nên coi `cluster` là replica label?** Không nếu cluster định danh nguồn độc lập cần giữ.
12. **Hai source A/B cùng Counter tăng có thể cộng như hai services không?** Không nếu cùng logical workload.
13. **`replicas:2` của Operator giảm cardinality trên mỗi process không?** Không khi hai replica cùng scrape.
14. **`shards:3,replicas:2` thường tạo mấy Prometheus Pods?** Sáu.
15. **Mất một shard chỉ có một replica ảnh hưởng gì?** Mất coverage của target partition đó.
16. **Scale down shards có tự chuyển blocks sang shard còn lại không?** Không, cần policy/migration.
17. **Alertmanager cluster có replicate metrics TSDB không?** Không.
18. **Alertmanager HA bảo đảm exactly-once notification mọi partition không?** Không, có fail-open.
19. **Vì sao cần `alert_relabel_configs` bỏ replica label?** Để hai alerts từ HA sources có cùng identity ở Alertmanager.
20. **Có nên bỏ `cluster` trong alert relabel không?** Không nếu hai clusters phải là alert identities khác.
21. **Hai Prometheus có chia sẻ `for` pending state không?** Không.
22. **A tự alert khi chính nó đã chết được không?** Không.
23. **`up==0` có bắt được target biến khỏi discovery không?** Không luôn; cần expected inventory/absence.
24. **HTTP `/-/ready` 200 chứng minh metric freshness không?** Không.
25. **Query_range có `step=15s` có tạo 15s samples mới không?** Không.
26. **Vì sao cần xem `timestamp(...)` và `count_over_time(...)`?** Để quan sát tuổi và số mẫu thực, tránh bị lookback/line chart đánh lừa.
27. **Hai replicas scrape cùng 40.000 series mỗi 15s có tạo bao nhiêu work samples/s?** Xấp xỉ 5.333/s, nhưng logical rate ~2.667/s.
28. **Khi A mất 10 phút, local A thiếu bao nhiêu sample events theo bài toán?** Xấp xỉ 1,6 triệu.
29. **Nếu B khỏe suốt outage đó, global query có thể không mất coverage không?** Có, nếu Querier/labels/dedup đúng.
30. **Nếu A/B cùng down 10 phút, Querier có dựng lại samples chưa từng scrape không?** Không.
31. **Backup snapshot có thay thế replicas không?** Không; RPO/RTO khác.
32. **Một replica khỏe có bảo đảm cả cluster HA khỏe không?** Không; còn query, storage, alerting và network.
33. **Một PVC còn là đủ khi Pod chuyển node không?** Cần xác minh storage class, PV binding và lịch trình reschedule.
34. **Remote write hai luồng A/B chắc chắn auto HA dedup không?** Không; kiểm tra receiver product/config.
35. **Thành công cuối cùng cần những bằng chứng nào?** Scrape continuity, query/data completeness, đúng dedup, alert routing, RTO/RPO và storage/failure-domain.

## 39. Tài liệu tham khảo chính thức và nguồn kiểm chứng

- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB local không clustered/replicated; Head/WAL/blocks, snapshots, retention và remote storage interfaces.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `external_labels`, `alert_relabel_configs`, `alertmanagers`, scrape targets và relabeling.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): quy tắc `for`, labels, rule evaluation.
- [Prometheus — Alertmanager High Availability](https://prometheus.io/docs/alerting/latest/high_availability/): gossip, fail-open, at-least-once notification, cách gửi alerts tới các Alertmanager peers.
- [Prometheus — Alertmanager](https://prometheus.io/docs/alerting/latest/alertmanager/): routing, silencing, grouping, dedup và vai trò của cluster.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `query`, `query_range`, `status/config`, `buildinfo`, TSDB snapshot API.
- [Prometheus — PromQL Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `count_over_time`, `timestamp`, `absent`.
- [Prometheus — PromQL Basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): vector selectors, timestamps, lookback, stale samples.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): WAL queue/backpressure và giới hạn đường đẩy dữ liệu tới receiver.
- [Thanos — Querier](https://thanos.io/tip/components/query.md/): query federation, global view, HA replica labels, deduplication và những giới hạn của LB.
- [Thanos — Sidecar](https://thanos.io/tip/components/sidecar.md/): query StoreAPI cho local Prometheus, block uploads và external labels.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/): `spec.replicas` × `spec.shards`, giới hạn re-sharding lịch sử.
- [Prometheus Operator — Sharding](https://prometheus-operator.dev/docs/platform/sharding/): phân phối targets, topology, shard retention theo operator version/feature gate.
- [Prometheus Operator — High availability](https://github.com/prometheus-operator/prometheus-operator/blob/main/Documentation/platform/high-availability.md): HA replicas, failure domains, query behavior và mục tiêu khác với sharding.
- [Kubernetes — Assigning Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/): node affinity/anti-affinity và spread/scheduling theo topology.

**Ghi nhớ:** hai Prometheus replicas cùng scrape là **dự phòng thu thập đang hoạt động song song**, không phải **một distributed TSDB có replication**. Mỗi process lưu **Head, WAL và blocks riêng**; replica vừa outage không tự nhận lại lịch sử của replica khỏe. **Query layer có HA dedup** có thể hợp nhất dữ liệu và che gaps ở global view nhưng không sửa local TSDB, trong khi **Alertmanager gossip HA** xử lý thông báo theo fail-open chứ không replicate metrics. Phân biệt **replicas (HA)** với **shards (chia tải)**, bảo vệ bằng failure-domain placement/backup/remote storage tương ứng, và chỉ nghiệm thu khi đã đo rõ **collection continuity, query/data completeness, alert delivery, RPO/RTO, double counting và khả năng phục hồi**.
