# Giới hạn tài nguyên, readiness, ổ dữ liệu và phân bố replica

## Mục tiêu và ngữ cảnh

Trong chương **Kubernetes** của module **OBSERVABILITY_METRICS_PROMETHEUS**, việc chạy Prometheus bằng Kubernetes không chỉ là viết một `StatefulSet` có container image. Prometheus duy trì **TSDB Head, WAL, block compaction, query engine, recording/alerting rules** và có thể thêm `remote_write`; toàn bộ chúng chia sẻ CPU, bộ nhớ, ổ dữ liệu và mạng của Pod. Một thay đổi nhỏ ở `resources.limits`, `startupProbe`, `volumeClaimTemplate` hay `affinity` có thể làm hệ giám sát sập chính lúc cluster gặp sự cố.

**Câu hỏi cốt lõi:** Cần đặt request/limit, health probes, PVC và scheduling thế nào để Prometheus **sống sót qua restart, node drain và mất một failure domain**, đồng thời không trở thành nguồn quan sát sai lệch do scrape trễ, WAL replay lâu, OOM, mất local history hoặc hai HA replicas nằm chung node?

Sau bài, người học có thể:

1. Phân biệt `requests` với `limits` của CPU/memory và giải thích `Pending`, CPU throttling, OOMKilled và eviction.
2. Dự toán đầu vào bằng series cardinality, sample rate, retention, active queries, rules và remote-write queues.
3. Phân biệt `/-/healthy`, `/-/ready` và startup probe khi Prometheus replay WAL.
4. Hiểu một Pod Ready không đồng nghĩa scrape/alerting/remote_write/storage đều khỏe.
5. Quyết định dùng `emptyDir` hay `PersistentVolumeClaim`, mỗi replica dùng PVC **riêng**, phân biệt PV/PVC/StorageClass.
6. Xử lý quyền ghi volume, `ReadWriteOnce` vs `ReadWriteOncePod`, zone/node affinity và `WaitForFirstConsumer`.
7. Thiết kế placement hai Prometheus replicas qua pod anti-affinity và topology spread, nhận diện trường hợp hard constraints làm Pod Pending.
8. Hiểu quan hệ `replicas` vs `shards`, nhãn HA, Alertmanager và query federation.
9. Chọn `PodDisruptionBudget` phù hợp và biết nó không ngăn mọi node failure/rolling update.
10. Viết Prometheus Operator `Prometheus` CR dùng `resources`, `storage.volumeClaimTemplate`, `affinity` và `topologySpreadConstraints`.
11. Kiểm tra các probes của Pod do Operator sinh, không nhầm fields của Pod API với fields CRD.
12. Viết dashboard/PromQL theo dõi OOM, throttling, disk pressure, readiness, WAL replay và phân bố replica.
13. Vận hành runbook khi Pod Pending, CrashLoopBackOff, volume mount lỗi, hai replicas chung zone hoặc một node bị drain.
14. Thực hiện lab chỉ đọc và các test staging an toàn, có checklist chấp nhận và rollback.

**Phạm vi:** Bài học dành cho Prometheus **Server mode** triển khai qua **Prometheus Operator** hoặc native `StatefulSet` ở Kubernetes; ví dụ cũng phân biệt ngắn Agent mode vì Agent giữ WAL nhưng **không có local PromQL/rules/TSDB blocks**. Tên fields mặc định và probes có thể thay đổi theo Operator/chart/Kubernetes release. Mọi giá trị RAM, CPU, ổ đĩa và thời gian probe là **ví dụ tính toán**, chưa phải sizing đã benchmark trên cluster thật. Không thực hiện lệnh ghi/xóa/cordon/drain/patch trên production để làm bài.

## 1. Bản đồ phụ thuộc của một Pod Prometheus

### 1.1. Sơ đồ thành phần

```mermaid
flowchart LR
    APP["K8s applications / exporters"] --> SD["Kubernetes SD + ServiceMonitor/PodMonitor"]
    SD --> S["Prometheus Pod: scrape & relabel"]
    S --> TS["Head + WAL"]
    TS --> BLOCK["TSDB blocks / compaction"]
    TS --> Q["PromQL queries + recording/alerting rules"]
    TS --> RW["Remote write queues"]
    RW --> BACK["Long-term backend"]
    Q --> AM["Alertmanager"]
    K["Kube scheduler"] --> POD["Pod requests, limits, affinity, spread"]
    POD --> S
    PV["PVC / CSI / storage topology"] --> TS
    HP["startup, liveness, readiness"] --> POD
```

- CPU bị throttling có thể làm scrape timeout, rule evaluation chậm và compaction backlog.
- Bộ nhớ thiếu có thể khiến Pod bị `OOMKilled`, cần replay WAL sau restart; vòng lặp restart càng làm giảm thời gian thu thập.
- Ổ dữ liệu hết chỗ có thể làm WAL/Head/compaction ghi lỗi, dữ liệu local mất tính toàn vẹn hoặc Prometheus không khởi động.
- PVC tồn tại nhưng không attach/mount được do zone hoặc `ReadWriteOnce` vẫn khiến Pod `Pending`/`ContainerCreating`.
- Readiness fail có thể làm Service không route query, nhưng **không tự đảm bảo** scrape/remote write dừng hoặc tiếp tục theo một cơ chế cụ thể.
- Hai replicas cùng một node hoặc zone có thể cùng chết khi failure domain đó mất, dù `replicas: 2`.

### 1.2. Bốn lớp quyết định phải được phối hợp

| Lớp | Tài nguyên/cấu hình | Triệu chứng nếu sai | Kiểm tra |
| --- | --- | --- | --- |
| Compute | CPU/memory requests/limits | Pending, throttling, OOMKilled | `kubectl describe pod`, cAdvisor metrics |
| Lifecycle | startup/readiness/liveness | CrashLoop vì WAL replay, query service không nhận traffic | Pod events/probes và `/-/ready` |
| Storage | PVC/PV/StorageClass/retention | Data mất sau recreate, mount failure, disk full | PVC/PV status, kubelet volume metrics |
| Placement/HA | Replica count, affinity/spread, PDB, node/zone | Hai Pods chung node, không schedule, drain làm mất tất cả | Pod wide, node labels, topology/PDB |

**Chính sách đúng phải đạt cả bốn lớp.** Hai replicas có anti-affinity nhưng PVC gắn chung một unavailable zone vẫn có thể không đồng thời Ready.

### 1.3. Prometheus replica không tự chia tải

Hai HA Prometheus replicas thường **scrape cùng targets và evaluate cùng rules**, để một replica hỏng thì replica còn lại tiếp tục. Chúng **không** mặc nhiên chia đôi tải CPU/memory/TSDB. Trong Prometheus Operator:
- `spec.replicas: 2`: bản sao HA trong cùng shard.
- `spec.shards: 2`: chia targets thành hai shards; mỗi shard có thể có replicas.
- `replicas × shards` ảnh hưởng tổng số Pods và PVCs.

Ví dụ `replicas=2, shards=3` có thể tạo **sáu Prometheus Pods**, mỗi replica/shard cần capacity riêng và cách query hợp nhất phù hợp. Không tính budget chỉ bằng `replicas` rồi quên `shards`.

## 2. CPU/memory requests và limits: ý nghĩa chính xác

### 2.1. Requests là đầu vào của scheduler

`resources.requests.cpu` và `resources.requests.memory` được scheduler sử dụng để quyết định Pod có thể đặt vào Node nào, cùng với requests của các Pods khác và allocatable resources.

```yaml
resources:
  requests:
    cpu: "1000m"
    memory: "4Gi"
  limits:
    cpu: "3000m"
    memory: "8Gi"
```

Diễn giải ví dụ:
- `1000m` = 1 vCPU **request**.
- `3000m` = 3 vCPU **limit**.
- `4Gi` memory request dành cho scheduling/eviction/QoS considerations.
- `8Gi` memory limit là giới hạn có thể dẫn tới OOM khi vượt (tùy enforcement/runtime).

**Không hiểu request=CPU cứng luôn được cấp đủ performance** khi Node contention hoặc workload/limits bị throttling. Kubernetes scheduler đặt Pod theo **requests**, còn runtime xử lý tranh chấp tài nguyên thực.

### 2.2. CPU limit khác memory limit

| Thuộc tính | CPU | Memory |
| --- | --- | --- |
| Request | Đặt chỗ tương đối để scheduling | Đặt chỗ tương đối để scheduling |
| Limit | Có thể bị **CFS throttling**, quá giới hạn không tự gây OOM | Vượt giới hạn có thể gây **OOM kill** |
| Khi quá tải | Scrape/query/rule chậm, queue/backlog | Process restart, WAL replay, query mất |
| Cách đo | `container_cpu_cfs_throttled_periods_total`/`container_cpu_usage_seconds_total` | `container_memory_working_set_bytes`, restart/OOM reason |
| Khắc phục | Xác định bottleneck, scale/shard/limit policy | Giảm cardinality/queries hoặc cấp memory thực |

Một container không bị OOM có thể **vẫn quá chậm** vì throttling CPU. Ngược lại, memory limit cao không tự giảm memory của TSDB nếu series cardinality tăng.

### 2.3. Có nên đặt CPU limit?

Không có một đáp án chung:
- Một số tổ chức đặt **request CPU đủ lớn** nhưng **không đặt CPU limit cứng** cho Prometheus để tránh throttle query/compaction spike (nếu policy cho phép).
- Một số multi-tenant clusters bắt buộc limits để bảo vệ các workloads khác.
- Dù chọn gì, phải đo `CPU throttling`, tail latency, rule missed iterations, scrape timeouts và node capacity.
- Không bỏ limits bừa bãi trong cluster có `LimitRange`/`ResourceQuota` hay chính sách bảo mật.

Nếu `requests.cpu=500m` nhưng workload đỉnh cần 2 vCPU, limit `500m` có thể gây throttle nghiêm trọng. Ngược lại, để limit rất cao trên Node quá nhỏ cũng không bảo đảm đủ vCPU thực.

### 2.4. Memory request thấp gây eviction dù limit cao

Giả sử Prometheus container:
- Request `2Gi`.
- Limit `10Gi`.
- RSS/working set đang `7Gi`.
- Node bắt đầu memory pressure.

Pod có thể bị xem là ứng viên **eviction** tùy QoS/usage vượt request và Pod Priority khi Node thiếu memory, dù chưa đạt `10Gi` limit. OOMKilled thường phản ánh kernel/cgroup memory limit hoặc memory exhaustion, còn `Evicted` liên quan eviction pressure; phải đọc `kubectl describe pod`/events trước khi kết luận.

### 2.5. Sidecars cũng dùng tài nguyên

Prometheus Operator có thể chạy cùng Pod:
- `prometheus` container.
- `config-reloader` sidecar.
- `thanos-sidecar` nếu cấu hình.
- Proxies/service mesh hoặc init containers tùy môi trường.

`spec.resources` trong Prometheus CR **chủ yếu áp cho container Prometheus**, không nhất thiết cho mọi sidecar. Khi tính Node allocatable và total Pod resource request/limit, cộng đúng các container/sidecar trong **rendered Pod spec**. Đừng coi `resources.memory: 8Gi` là toàn Pod chỉ dùng 8Gi khi còn sidecars.

## 3. Tính sizing từ workload thực

### 3.1. Bắt đầu từ samples/second và active series

Giả sử có 200.000 active series, mỗi series được scrape 15 giây/lần:

\[
R_{\text{ingest}} = \frac{200\,000}{15}
\approx 13\,333\ \mathrm{samples/second}.
\]

Một ngày lý tưởng:

\[
N_{24h} = 13\,333 \times 86\,400 \approx 1{,}152\,000\,000\ \mathrm{samples}.
\]

Con số chỉ là **ước tính float samples** khi series và scrape interval ổn định. Real workloads có series churn, skipped scrapes, native histograms, exemplars và metadata; đo tự metrics `prometheus_tsdb_head_series`, `prometheus_tsdb_head_samples_appended_total`, `scrape_samples_post_metric_relabeling` để xác nhận.

### 3.2. Ảnh hưởng của HA replicas

Nếu **2 replicas scrape cùng 200.000 series**:
- Mỗi Prometheus thường vẫn xử lý khoảng **13.333 samples/s**.
- Tổng ingest ở hai servers khoảng **26.666 samples/s**.
- Disk/CPU/memory **mỗi replica** phải đủ cho full workload; không chia đôi vì “đã có hai replicas”.
- Nếu cả hai `remote_write` về cùng backend, cần hiểu **HA dedup**, replica labels và tính phí ingest/network.

Nếu thay bằng **2 shards × 2 replicas** với target distribution đều, mỗi Pod có thể ingest khoảng nửa sample rate (mô hình), nhưng tổng số Pods và PVCs tăng; rules/global queries cần thiết kế federation hoặc backend tập trung để nhìn đủ dữ liệu.

### 3.3. Ước lượng disk block, không quên WAL/Head

Tài liệu Prometheus gợi ý compressed blocks trung bình khoảng **1–2 bytes/sample** cho float samples. Chọn giả định `1.5 bytes/sample` cho 15 ngày:

\[
D_{\rm blocks} = 13\,333\times86\,400\times15\times1.5
\approx 25.92\ \mathrm{GB}.
\]

Đây là **ước lượng block bytes**, chưa bao gồm:
- `wal/` và checkpoint (peak theo vòng Head/compaction).
- `chunks_head/` và mapped head chunks.
- Index overhead/độ biến động compression/cardinality.
- Dung lượng tạm khi compaction, filesystem reserve.
- Snapshot, WAL replay temp và CSI filesystem overhead.
- Native histogram sample size, exemplars và retention size policy.

Vì vậy không cấp PVC đúng 26 GB rồi gọi là “15 ngày an toàn”. Cần đo footprint thật trong staging/load test và dành headroom theo risk policy.

### 3.4. Một bảng sizing có cơ sở

| Biến đo | Giá trị minh họa | Tác động |
| --- | --- | --- |
| Active series | 200.000 | Memory Head, index, query selectors |
| Sample rate | 13.333/s | WAL writes, block size, ingest CPU |
| Scrape interval | 15s | Network/CPU ingest, scrape latency |
| Query concurrency | 20 | Peak query CPU/RAM |
| Recording rule groups | 120 | Rule evaluation CPU/scheduling |
| Remote write destinations | 2 | Queue shard/RAM/network |
| Local retention | 15d | Disk block capacity |
| WAL replay on restart | Chưa benchmark | Startup probe budget |
| Replicas | 2 | Mỗi replica cần full budget |
| Zones | 2–3 | Failure domains/PV zone constraints |

Không chốt requests/limits từ một công thức tuyến tính duy nhất; series churn, expensive regex PromQL, native histogram và high-cardinality metrics có thể làm chi phí khác xa.

### 3.5. Kỹ thuật đo trước khi thay resource limits

Tạo baseline có:
- CPU usage/request/limit và throttling ratio theo 5m/30m.
- Memory working set, RSS, OOM/restart count.
- `prometheus_tsdb_head_series`, append rate, compaction duration/failures.
- `prometheus_engine_query_duration_seconds` và rule evaluation failures/missed intervals.
- Disk used/free, volume I/O latency và WAL replay duration.
- `scrape_duration_seconds` và `scrape_timeout_seconds`; failed scrapes.
- Remote write pending/lag/failed/retried.
- Số target/series theo job và giai đoạn high traffic/deploy.

Chỉ thay đổi **một nhóm tham số** tại một lần canary và so cùng workload; không tăng CPU, RAM, PVC, shards cùng lúc rồi không biết nguyên nhân thực.

## 4. CPU throttling: Prometheus có thể Ready nhưng mất chất lượng scrape/rules

### 4.1. Tại sao Prometheus nhạy với CPU

Một Pod có thể Ready và trả `/-/healthy=200` nhưng vẫn:
- Query latency p95/p99 tăng vì CPU hạn chế.
- Rule evaluation kéo dài, missed rule iterations.
- Scrape durations dài, timeout và target `up=0` giả do collector overload.
- WAL/head compaction chậm, remote write queue tăng.
- Config reload/service discovery scheduling trễ.

**Không** coi “Pod Ready 2/2” là SLO observability đầy đủ.

### 4.2. Đo CPU throttling trên PromQL

Nếu nguồn metrics kubelet/cAdvisor cung cấp:

```promql
rate(
  container_cpu_cfs_throttled_periods_total{
    namespace="monitoring",
    container="prometheus"
  }[5m]
)
/
clamp_min(
  rate(
    container_cpu_cfs_periods_total{
      namespace="monitoring",
      container="prometheus"
    }[5m]
  ),
  1e-9
)
```

Đây là **tỷ lệ chu kỳ CFS có throttling**, không phải “% CPU time bị mất” hay xác suất bị throttle. Cần lọc `pod`/`instance` khi nhiều replicas. Một vài metrics có thể không còn được export trên cgroup v2/managed Kubernetes; cần xác minh provider.

Lượng CPU tiêu thụ:

```promql
rate(
  container_cpu_usage_seconds_total{
    namespace="monitoring",
    container="prometheus"
  }[5m]
)
```

Đơn vị xấp xỉ **CPU cores**; `1.5` nghĩa tiêu thụ trung bình ~1.5 vCPU trong cửa sổ, không phải 150% giới hạn không biết.

### 4.3. Kết hợp Prometheus self-metrics

```promql
increase(prometheus_rule_group_iterations_missed_total[15m])

increase(prometheus_rule_evaluation_failures_total[15m])

rate(prometheus_tsdb_head_samples_appended_total[5m])

prometheus_tsdb_head_series
```

Tên metrics/labels cần kiểm tra `/metrics` của phiên bản thực; metric `samples_appended_total` có thể có label `type`. Một missed iteration tăng cùng CPU throttling là **bằng chứng tương quan**, chưa đủ để khẳng định CPU limit là nguyên nhân gốc nếu disk I/O/remote storage cũng đang nghẽn.

### 4.4. Cách điều chỉnh có trách nhiệm

1. Xác nhận CPU usage/throttling và Pod resource limits thực, không chỉ Helm values.
2. Xem query hotspots, dashboard fanout, rules chậm, series churn.
3. Tối ưu queries/rules hoặc scrape cardinality theo thiết kế.
4. Nếu workload hợp lệ cần thêm CPU, tăng request; tăng hoặc bỏ CPU limit **chỉ khi policies cho phép**.
5. Kiểm tra Node allocatable và PriorityClass/Quota; xem khả năng schedule lại.
6. Quan sát 30–60 phút trên staging/canary, gồm query latency, scrapes, compaction, remote write và memory.
7. Rollback nếu tác động xấu hoặc làm Nodes thiếu tài nguyên.

Tăng CPU một mình không sửa WAL mount 503 hay PVC filesystem full.

## 5. Bộ nhớ: cardinality, queries và vòng lặp OOM/WAL replay

### 5.1. Prometheus dùng RAM cho những gì?

Không thể ước lượng memory chỉ bằng số Pods:
- Mỗi active series cần metadata/labels và state trong TSDB Head.
- Chunks và WAL/head write buffers.
- Query engine tạo vectors/intermediate aggregations.
- Recording rules và alerting rules có thể chạy nhiều biểu thức lớn.
- Remote write per-destination queues, shard buffers, series caches.
- Go heap/GC, mapped files và filesystem page cache.
- Một số native histogram samples có footprint khác float samples.

Tăng `replicas: 2` không chia đôi RAM của cùng một workload. Mỗi HA replica vẫn có Head, WAL và query state riêng.

### 5.2. Cách đọc `OOMKilled`

```bash
kubectl -n monitoring get pods -o wide
kubectl -n monitoring describe pod prometheus-platform-0
kubectl -n monitoring get pod prometheus-platform-0 \
  -o jsonpath='{.status.containerStatuses[*].lastState.terminated.reason}'
```

Các tên Pod chỉ minh họa; Pod của Operator thường có tên khác. Nếu `lastState.terminated.reason=OOMKilled`, kiểm tra container nào bị OOM, requests/limits, working set, series/query growth và Node pressure. Không kết luận Prometheus container là thủ phạm nếu `config-reloader` hay sidecar bị kill.

### 5.3. Restart làm tăng tải tức thời

Một vòng lặp nguy hiểm:

```mermaid
flowchart TD
  A["Memory limit quá thấp hoặc query/cardinality bùng nổ"] --> B["OOMKilled"]
  B --> C["Pod/container restart"]
  C --> D["TSDB WAL replay và Head rebuild"]
  D --> E["Tăng CPU/I/O, RAM startup"]
  E --> F{"Lại OOM hoặc liveness kill?"}
  F -->|Có| B
  F -->|Không| G["Readiness pass, scrape/query tiếp tục"]
```

Nếu liveness probe quá gắt, Prometheus có thể bị restart **trước khi WAL replay xong**, tạo `CrashLoopBackOff` dù PVC còn nguyên. Không “khắc phục” bằng cách xóa WAL: WAL chứa dữ liệu/metadata cần cho recovery. Xem phần probe và recovery.

### 5.4. Các metrics tham khảo

```promql
prometheus_tsdb_head_series

rate(prometheus_tsdb_head_series_created_total[5m])

container_memory_working_set_bytes{
  namespace="monitoring",
  container="prometheus"
}

increase(kube_pod_container_status_restarts_total{
  namespace="monitoring",
  container="prometheus"
}[15m])
```

Số labels và metric availability khác nhau theo Prometheus/cAdvisor/kube-state-metrics version. Với `series_created_total`, tăng nhanh có thể cho thấy churn và instrumentation mới. Thống kê memory theo working set không đồng nhất với heap Go hoặc RSS; đo cả `process_resident_memory_bytes`, `go_memstats_heap_inuse_bytes` nếu version có.

### 5.5. Quy tắc sizing memory

1. Đo peak thực **theo mỗi replica** trong giờ cao điểm, query burst, rollout và replay.
2. Dành headroom cho số series tăng/churn/native histograms và expensive queries.
3. Đặt memory request gần nhu cầu ổn định theo policy scheduling; đừng để quá thấp so với usage thường xuyên.
4. Đặt limit chỉ sau khi hiểu peak; tránh một giới hạn sát working set khiến OOM liên tục.
5. Giảm cardinality tại ứng dụng/relabeling nếu nguyên nhân là label `user_id`/`request_id` tăng không kiểm soát.
6. Chọn query limits và concurrency phù hợp với SLO, theo version; không chỉ cấp thêm RAM vô hạn.
7. Khi thay memory limits, kiểm tra thêm effect tới Node scheduling và tất cả sidecars.

**Mục tiêu không phải “hết OOM vì limit = 100Gi”**, mà là một ngân sách có bằng chứng, ổn định và không gây ảnh hưởng tenant khác.

## 6. Liveness, readiness và startup probes: ba câu hỏi khác nhau

### 6.1. Ý nghĩa đúng của từng probe

| Probe | Câu hỏi | Hành vi của kubelet khi fail | Prometheus endpoint hay dùng |
| --- | --- | --- | --- |
| `startupProbe` | Process đã hoàn tất khởi động chưa? | Sau ngưỡng fail, kill/restart; trong lúc chờ, liveness/readiness chưa chạy | `/-/ready` |
| `livenessProbe` | Process có cần restart vì không sống được? | Kill/restart nếu thất bại đủ lần | `/-/healthy` |
| `readinessProbe` | Container có sẵn sàng phục vụ yêu cầu qua Service? | Đánh dấu Pod NotReady, loại endpoint khỏi Service; **không tự restart** | `/-/ready` |

Prometheus Management API xác nhận:
- `GET /-/healthy` luôn trả 200 khi server xử lý endpoint này; là health check đơn giản, **không kiểm tra toàn bộ TSDB/network/scrape/rules**.
- `GET /-/ready` trả 200 khi Prometheus sẵn sàng phục vụ query traffic.

**Không** dùng `/-/healthy=200` làm bằng chứng toàn bộ metrics đã được scrape/retained/remote-write thành công. Readiness là lifecycle endpoint, không phải kiểm thử end-to-end dữ liệu.

### 6.2. Tại sao startup probe cần cho WAL replay?

Sau restart, Prometheus mở TSDB và có thể replay WAL/checkpoint, rebuild Head trước khi trả lời queries. Nếu WAL lớn hoặc volume I/O chậm, thời gian khởi động có thể nhiều phút.

Không có startup probe và liveness `failureThreshold` quá thấp, kubelet có thể kill container sau vài chục giây, khiến replay luôn bị ngắt. Một startup probe `httpGet: /-/ready` với cửa sổ đủ rộng giúp **trì hoãn liveness/readiness checks** trong thời gian startup.

### 6.3. Pod spec mẫu: probes minh họa

Fragment dưới đây là **Kubernetes Container spec**, không phải Prometheus Operator `Prometheus.spec` trực tiếp:

```yaml
containers:
  - name: prometheus
    image: quay.io/prometheus/prometheus:v3.0.0
    ports:
      - name: web
        containerPort: 9090
    startupProbe:
      httpGet:
        path: /-/ready
        port: web
      periodSeconds: 10
      timeoutSeconds: 5
      failureThreshold: 120
    readinessProbe:
      httpGet:
        path: /-/ready
        port: web
      periodSeconds: 10
      timeoutSeconds: 5
      failureThreshold: 3
    livenessProbe:
      httpGet:
        path: /-/healthy
        port: web
      periodSeconds: 15
      timeoutSeconds: 5
      failureThreshold: 3
```

**Đây không phải hướng dẫn pin image `v3.0.0` cho sản xuất.** Image chỉ làm ví dụ; dùng phiên bản Prometheus, image digest và chart/Operator version được duyệt. Probe times minh họa; `120 × 10s` cho startup ≈ 20 phút giới hạn theo số lần thử, chưa tính timing/timeout chính xác.

Nếu dùng reverse proxy/`--web.route-prefix`, path có thể thay đổi; kiểm tra endpoint thực của container trước khi áp.

### 6.4. Operator quản lý probes, đừng đặt sai schema

Prometheus Operator thường tự sinh startup/liveness/readiness probes trong StatefulSet. API reference có `spec.maximumStartupDurationSeconds` cho thời gian startup probe dành cho WAL replay (default được tài liệu ghi khoảng **900 giây**, giá trị tự đặt cần lớn hơn **60 giây**).

Ví dụ fragment **Prometheus CR**:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: platform
  namespace: monitoring
spec:
  replicas: 2
  maximumStartupDurationSeconds: 1200
```

`maximumStartupDurationSeconds` là giới hạn startup; **không đảm bảo replay xong trong 1200s** nếu I/O quá chậm hoặc WAL lỗi. Không copy trực tiếp `readinessProbe:`/`startupProbe:` vào `Prometheus.spec` nếu CRD không hỗ trợ đúng fields; xem StatefulSet/Pod **rendered** và khả năng patch của Operator.

### 6.5. Kiểm tra lifecycle bằng chỉ lệnh đọc

```bash
kubectl -n monitoring get pod -o wide
kubectl -n monitoring describe pod prometheus-platform-0
kubectl -n monitoring get pod prometheus-platform-0 -o yaml

kubectl -n monitoring logs prometheus-platform-0 \
  -c prometheus --tail=100
```

Nếu đọc logs giai đoạn crash trước, dùng `--previous` khi có previous container:

```bash
kubectl -n monitoring logs prometheus-platform-0 \
  -c prometheus --previous --tail=100
```

Không khẳng định `/-/ready` fail nghĩa process chết: nó có thể đang replay WAL, không phục vụ queries. Nếu liveness failed liên tục, xem startup probe đã có và có quá ngắn so với replay không.

### 6.6. Readiness fail tác động traffic, không tự ngừng scrape

Readiness probe điều khiển **Pod readiness trong Kubernetes** và EndpointSlices của Services. Nó **không trực tiếp ra lệnh Prometheus ngừng scrape**. Một Prometheus Pod NotReady có thể đang khởi động/chưa queryable, hoặc có vấn đề khác; việc scrape và remote-write tiếp tục hay không phụ thuộc process state thực.

Quan sát song song:
- `/-/ready` status.
- `up` self-scrape từ monitoring độc lập.
- Target scrape status/rules tại chính replica khi queryable.
- Replica khác có tiếp tục phục vụ queries/alerts không.
- Disk/CPU/memory và WAL replay.

### 6.7. Sự khác nhau giữa startup và liveness khi dữ liệu lớn

Nếu WAL replay thực tế p99 = 7 phút:
- Startup window 60s sẽ gây restart loop.
- Startup window 10–15 phút có thể đủ trong điều kiện đo đã kiểm chứng.
- Nhưng tăng đến 1 giờ để che disk corruption hoặc OOM cũng không phải giải pháp đúng.

Cần phân biệt **normal long replay** với **replay stuck** bằng log progress, I/O, filesystem errors, memory và metrics. Đặt ngưỡng theo P95/P99 có headroom, không dùng copy/paste mặc định.

## 7. Ổ dữ liệu: `emptyDir`, PVC, WAL và TSDB

### 7.1. `emptyDir` chỉ tồn tại theo vòng đời Pod

Nếu Prometheus Operator không có `storage` cụ thể, tài liệu Operator nói dùng **`emptyDir`** mặc định. `emptyDir` tồn tại khi Pod được chạy trên node đó, nhưng bị xóa khi Pod bị xóa/được recreate.

Điều đó có nghĩa:
- Container trong cùng Pod restart có thể vẫn thấy `emptyDir` nếu Pod/volume chưa bị hủy.
- Khi Pod bị replace trên node khác hoặc delete/recreate, dữ liệu `emptyDir` mất.
- Remote-write backend có thể giữ samples đã được gửi thành công, nhưng **không tự bảo đảm** local data gap được phục hồi.
- Hai HA replicas có thể giúp tránh mất toàn bộ view nếu một Pod mất lịch sử, nhưng không biến emptyDir thành durability.

**Không** dùng `emptyDir` cho Prometheus cần local historical queries/retention/RPO lâu dài mà chưa chấp nhận data loss chính sách.

### 7.2. PVC cho từng replica là cấu trúc thường dùng

```mermaid
flowchart LR
  P1["Prometheus replica 0"] --> PVC1["PVC replica-0"] --> PV1["PV volume A / zone A"]
  P2["Prometheus replica 1"] --> PVC2["PVC replica-1"] --> PV2["PV volume B / zone B"]
  P1 --> Q["Query + rules + scrape"]
  P2 --> Q
```

Prometheus Operator sinh StatefulSet và có thể tạo **một PVC cho mỗi Pod** thông qua `storage.volumeClaimTemplate`. Cần hai PVC riêng để tránh hai TSDB processes cùng ghi một data directory. Sharing volume chỉ vì hai Pods cùng ứng dụng có thể gây WAL lock conflict/corruption và vi phạm ownership dữ liệu.

### 7.3. Prometheus Operator PVC template

```yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: platform
  namespace: monitoring
spec:
  replicas: 2
  storage:
    volumeClaimTemplate:
      spec:
        accessModes:
          - ReadWriteOnce
        storageClassName: fast-ssd
        resources:
          requests:
            storage: 100Gi
```

Đây là **fragment Prometheus CR** hợp với schema tham khảo; `fast-ssd` là StorageClass giả định, `100Gi` chỉ là mức minh họa. Không áp nguyên trạng nếu StorageClass không tồn tại, không còn capacity hoặc topology không phù hợp. Kubernetes/CSI version và PV reclaim policy phải được kiểm tra.

### 7.4. `ReadWriteOnce` không phải single-Pod lock

Theo Kubernetes:
- `ReadWriteOnce` (RWO): volume có thể mount read-write bởi **một node**, và **nhiều Pods trên cùng node** đôi khi vẫn mount cùng volume.
- `ReadWriteOncePod` (RWOP): khi CSI/Kubernetes hỗ trợ, ràng buộc volume cho **một Pod**, mạnh hơn về single-writer access.
- `ReadWriteMany` (RWX): volume cho phép nhiều nodes read-write, **không có nghĩa hai Prometheus TSDB processes nên dùng chung path**.

Nếu cần bảo đảm strict single-Pod write và CSI hỗ trợ RWOP, cân nhắc RWOP theo storage policy. Không thay accessMode của PVC đang dùng trên production tùy tiện; cần quy trình migration/copy/rollback và hiểu volume support.

### 7.5. PVC giữ dữ liệu qua reschedule không có nghĩa luôn attach được

Một PVC bound vào PV cloud block volume có thể:
- Bị khóa về **zone**: Pod phải schedule vào node cùng zone.
- Có tình trạng **Multi-Attach error** khi volume đang attached với node cũ.
- Chờ CSI attach/detach trong outage node.
- Có I/O latency rất cao dù vẫn mount được.
- Không đủ IOPS/throughput để replay WAL và compaction.

Khi Pod Pending/ContainerCreating, xem **PVC/PV status, nodeAffinity, CSI driver logs/events và topology** trước khi thay CPU/memory.

### 7.6. Bền vững của PVC khác dữ liệu backup

PVC gắn lại được sau Pod restart **không tương đương backup**. PV cloud block vẫn có thể lỗi hoặc bị delete theo reclaim policy; Prometheus TSDB có thể có corruption/snapshot inconsistency.

Nếu RPO/RTO yêu cầu:
- Có HA Prometheus replicas trên failure domains khác nhau.
- Có remote_write/long-term backend theo kiến trúc.
- Có TSDB snapshot/restore được hỗ trợ nếu cần.
- Có backup/retention/key/security policy và test restoration.
- Không copy live WAL/blocks tùy tiện như một backup nhất quán.

## 8. Quyền ghi ổ và lỗi mount

### 8.1. Container Prometheus không phải root

Prometheus Operator storage guide nêu image mặc định thường chạy với UID/GID `65534` (nobody) và không phải mọi PV đều tự cấp quyền ghi. Với NFS/CephFS/CSI, PV root directory có thể thuộc root và permission chặt, gây error `permission denied` lúc mở data directory.

### 8.2. `securityContext` là một phần storage design

Ví dụ:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: platform
  namespace: monitoring
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 65534
    fsGroup: 65534
  storage:
    volumeClaimTemplate:
      spec:
        storageClassName: fast-ssd
        resources:
          requests:
            storage: 100Gi
```

**Các UID/GID là ví dụ theo default image được tài liệu Operator mô tả**, không phải bắt buộc với mọi custom image. Cần biết CSI `fsGroupPolicy`, ownership change behavior và security policy (`PodSecurityAdmission`).

### 8.3. `fsGroup` có giới hạn

`fsGroup` giúp kubelet/CSI cập nhật group ownership hoặc áp supplementary group cho volume theo hỗ trợ. Nhưng với NFS `root_squash` hay CSI policy không cho đổi quyền, `fsGroup` không phải phép màu. Nếu mount đã thành công nhưng process báo `permission denied`:
1. Xem `kubectl describe pod`/events.
2. Kiểm tra UID/GID thực của container image.
3. Xem filesystem permissions/CSI mount semantics trên môi trường được phép.
4. Cấu hình ownership ở storage backend/provisioner khi cần.
5. Không dùng `chmod -R 777` hoặc chạy Prometheus root bừa bãi.

### 8.4. Mount failure khác TSDB corruption

| Triệu chứng | Khả năng | Điều tra |
| --- | --- | --- |
| PVC Pending | StorageClass/provisioner/quota/topology | `kubectl get pvc`, `describe pvc` |
| Pod Pending, PVC Bound | Node CPU/memory/scheduler/affinity | `describe pod`/Node allocatable |
| ContainerCreating + FailedAttachVolume | CSI attach, AZ mismatch, Multi-Attach | Pod events, PV node affinity, CSI |
| Container chạy rồi CrashLoop, permission denied | UID/GID/fsGroup/file perms | Container logs, securityContext |
| CrashLoop, TSDB WAL replay error | WAL/checkpoint/corruption/disk I/O | Logs/TSDB metrics, backup/DR |
| Pod Ready nhưng queries chậm | CPU throttling, I/O, cardinality | Query metrics, disk latency, CPU |

**Không xóa PVC chỉ vì Pod Pending:** Điều đó có thể xóa local TSDB history, tạo một claim mới rỗng và khiến phục hồi khó hơn.

## 9. Dung lượng PVC, retention và hiệu năng TSDB

### 9.1. Retention thời gian khác retention dung lượng

Prometheus Server có chính sách lưu trữ TSDB theo:
- **Time retention**: giữ local blocks trong khoảng thời gian cấu hình.
- **Size retention**: giảm tuổi lưu trữ khi tổng kích thước TSDB vượt ngưỡng (theo semantics thực tế của phiên bản).

Trong Prometheus 3.x, storage TSDB retention có thể khai báo trong **cấu hình Prometheus** theo schema tương ứng, ví dụ:

```yaml
storage:
  tsdb:
    retention:
      time: 15d
      size: 80GB
```

Đây là cấu hình **`prometheus.yml`**, **không phải** cấu hình `Prometheus.spec.storage.volumeClaimTemplate` của Operator. Để dùng Operator/Helm, kiểm tra version CRD/charts cách ánh xạ retention vào Prometheus config; không sao chép `storage.tsdb.retention` vào vị trí PVC template.

### 9.2. Giới hạn lưu trữ theo size không bảo đảm PVC không đầy

Theo tài liệu Prometheus:
- Size-based retention xóa **persisted blocks cũ nhất**; không xóa tùy tiện samples trong Head để lập tức thu nhỏ WAL.
- `wal/`, `chunks_head/` và checkpoint vẫn tiêu tốn dung lượng và có thể peak.
- Retention không phải một disk quota cứng có thể giữ filesystem dưới 100% bất kể spike.
- Background compaction cần I/O và không gian tạm để viết kết quả trước khi dọn các blocks cũ.

Vì vậy, **đặt retention size bằng 100% PVC capacity là rủi ro**. Hãy chừa headroom theo số series/Head/WAL peak và đặc tính storage thực. Một quy tắc khởi đầu có thể giữ retention-size khá thấp hơn PVC size, nhưng tỷ lệ cụ thể phải đo, không copy một % như SLA chung.

### 9.3. Giám sát mức sử dụng PVC

Nếu CSI/kubelet có các metrics:

```promql
kubelet_volume_stats_used_bytes{
  namespace="monitoring"
}

kubelet_volume_stats_capacity_bytes{
  namespace="monitoring"
}

kubelet_volume_stats_available_bytes{
  namespace="monitoring"
}
```

Đối với PVC có metrics đầy đủ:

```promql
100 *
(
  1 -
  kubelet_volume_stats_available_bytes{
    namespace="monitoring"
  }
  /
  kubelet_volume_stats_capacity_bytes{
    namespace="monitoring"
  }
)
```

Đơn vị **% filesystem volume capacity**. Nếu CSI không expose hoặc metric selector trả rỗng, không fill 0 rồi kết luận disk khỏe; dùng CSI/cloud metrics và filesystem monitoring phù hợp.

**Chú ý:** `used_bytes`, `available_bytes` và `capacity_bytes` có semantics tùy volume filesystem/quota. Tránh dùng claim `requests.storage` thay dung lượng thực mà không kiểm tra PV/filesystem status.

### 9.4. Chỉ theo dõi `kubelet_volume_stats_*` là chưa đủ

Một hệ có:
- PVC còn 25% dung lượng.
- WAL fsync latency rất cao.
- Head compaction/truncation chậm.
- Query p99 tăng khi block read.
- Pod restart mất 15 phút để replay WAL.

Đây là sự cố **I/O performance**, không phải đơn thuần thiếu capacity. Cần:
- CSI IOPS/throughput/latency metrics.
- Node disk latency/`iostat` ở môi trường được phép.
- `prometheus_tsdb_compactions_failed_total`, WAL replay duration, head append latency metrics.
- Kubelet events về mount/unmount/CSI errors.
- Query/rule error metrics và load test.

### 9.5. Cẩn trọng khi mở rộng PVC

Một số StorageClass hỗ trợ `allowVolumeExpansion: true` và CSI resize online/offline, nhưng thay `Prometheus.spec.storage.volumeClaimTemplate` **không nhất thiết tự resize các PVC đã tạo**. Tài liệu Operator có quy trình riêng, tùy phiên bản/controller; làm sai có thể khiến StatefulSet reconcile lại hoặc gián đoạn Pod.

Một quy trình an toàn:
1. Xem `kubectl get storageclass`, `allowVolumeExpansion` và CSI driver support.
2. Xác nhận đúng PVCs thuộc từng replica/shard.
3. Snapshot/backup và đánh giá rollback.
4. Thử resize staging theo tài liệu Operator/CSI version.
5. Chỉ rollout từng replica với change approval.
6. Kiểm tra filesystem size **thực trong container**, không chỉ `PVC.spec.requests.storage`.
7. Sau resize, đo WAL/compaction/query và cảnh báo disk.

**Không chạy `kubectl delete pvc` để ép “cấp PVC mới lớn hơn”**: hành động có thể xóa toàn bộ lịch sử cục bộ tùy reclaim policy.

### 9.6. Không dùng local TSDB PVC như backup duy nhất

Hai PVC ở hai zones không nhất thiết tránh được:
- Một lỗi storage backend chung.
- Xóa nhầm namespace/PVCs.
- Một cấu hình relabeling xóa cùng nguồn metrics.
- TSDB corruption do lỗi phần mềm giống nhau.
- Ransomware/credential compromise.

HA Pod placement và PVC persistence là hai thành phần quan trọng của **availability**, nhưng backup/remote-write/retention/restore drills mới giải quyết durability và recovery theo RPO/RTO.

## 10. Storage topology: Pod muốn tách zone nhưng PV đang khóa zone

### 10.1. Cloud block volumes thường bị giới hạn vùng

Nhiều CSI cloud block volumes có topology theo availability zone. Nếu `PVC replica-0` đã bound vào `zone-a`:
- Pod replica-0 thường phải chạy ở node thuộc zone-a để attach volume.
- Pod không thể tùy ý chuyển sang zone-b chỉ vì zone-a không còn nodes.
- Scheduler phải đồng thời thỏa **Pod affinity/spread + PV node affinity + Node capacity**.

Vì thế một cấu hình `topologySpreadConstraints` “rải qua 3 zones” có thể bị **Pending** khi toàn bộ PVC được provision trong cùng zone hoặc zone còn lại thiếu nodes phù hợp.

### 10.2. `WaitForFirstConsumer` là lựa chọn quan trọng

Một StorageClass có:

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: example-zonal-ssd
provisioner: csi.example.org
volumeBindingMode: WaitForFirstConsumer
allowVolumeExpansion: true
```

Đây là **sơ đồ trường StorageClass**, chưa phải manifest production dùng được: `csi.example.org` chỉ là placeholder; driver phải tồn tại và hỗ trợ loại volume/topology. Các parameters/zone topology/allowedTopologies thật tùy nhà cung cấp.

`WaitForFirstConsumer` trì hoãn binding/provisioning để scheduler có thể cân nhắc Pod node/zone constraints khi chọn nơi đặt volume. Nó giúp giảm một loại deadlock do “PV đã cấp trước ở zone không thể chạy Pod”, nhưng **không biến một volume single-zone thành volume multi-zone** và không bảo đảm recovery nếu toàn bộ zone mất.

### 10.3. Một tình huống Pending vì PVC và spread xung đột

Giả sử:
- Cluster có zone A, B.
- `prometheus-0` PVC nằm ở A.
- `prometheus-1` PVC cũng đã bound ở A.
- Cấu hình hard anti-affinity bắt hai replicas ở **khác zone**.

Scheduler không thể đưa replica-1 sang B vì PVC bị khóa ở A, cũng không thể đặt vào A vì hard rule. Pod Pending với events về `volume node affinity conflict` hoặc `pod anti-affinity rules`.

**Không xóa ngay PVC-1** để hết lỗi; sẽ mất dữ liệu của replica-1. Cần plan có backup/restore, PV topology awareness, khả năng di chuyển volume do CSI hỗ trợ và lựa chọn hard/soft placement theo RPO.

### 10.4. Các kiểm tra chỉ đọc

```bash
kubectl -n monitoring get pods -o wide
kubectl -n monitoring get pvc
kubectl get pv
kubectl get storageclass
kubectl -n monitoring describe pod <prometheus-pod>
kubectl -n monitoring describe pvc <pvc-name>
kubectl get nodes -L topology.kubernetes.io/zone
```

Trong Markdown, hai placeholders `<prometheus-pod>` và `<pvc-name>` là ký hiệu **cần thay bằng tên thật**, không dán ký tự dấu góc vào shell (có thể bị hiểu thành redirection). Dùng đúng StorageClass/PV names và events đã quan sát.

### 10.5. Topology-aware HA không chỉ là tách node

Một deployment cần xác định failure domains:
- **Node:** hai replicas ở hai nodes khác nhau, giảm common-node failure.
- **Zone:** nếu storage/K8s hỗ trợ, tách sang hai zones.
- **Region:** một Kubernetes cluster đa vùng có rủi ro chung control plane; multi-region thường cần nhiều clusters/remote backend, không chỉ `topologySpreadConstraints`.
- **Storage backend:** PVs ở hai zones vẫn có thể cùng một backend/control-plane failure.
- **Network/API:** cùng DNS/Ingress/receiver lỗi có thể tác động cả hai replicas.
- **Query/alert path:** phải biết Grafana/query frontend/Alertmanager có HA và labels replica phù hợp.

Không coi `replicas:2` + hai PVC là hệ observability không có single point of failure.

## 11. Đưa replicas lên các nodes/zones khác nhau

### 11.1. Pod anti-affinity: ưu tiên mềm và bắt buộc cứng

Kubernetes có:
- `preferredDuringSchedulingIgnoredDuringExecution`: **ưu tiên** không ở cùng node/zone nếu có khả năng; scheduler vẫn có thể đặt chung khi chật.
- `requiredDuringSchedulingIgnoredDuringExecution`: **không schedule** Pod vào node/zone vi phạm rule, dù Pod phải Pending.
- `topologyKey: kubernetes.io/hostname`: ranh giới node.
- `topologyKey: topology.kubernetes.io/zone`: ranh giới availability zone.

Không đặt hard anti-affinity ở zone nếu cluster thực chỉ có **một** eligible zone và service phải chạy; nó có thể khiến replica thứ hai Pending mãi.

### 11.2. Ví dụ hard tách **node**

Fragment của `Prometheus.spec` qua Operator:

```yaml
affinity:
  podAntiAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      - labelSelector:
          matchLabels:
            operator.prometheus.io/name: platform
        topologyKey: kubernetes.io/hostname
```

Nghĩa: không schedule hai Pods có label `operator.prometheus.io/name=platform` vào cùng node. **Nhưng labelSelector phải khớp Pod labels thực tế do Operator/chart sinh**. Nếu tên resource/operator khác, phải kiểm tra `kubectl get pod --show-labels` và đổi selector. Một selector không match Pod nào khiến rule trông có vẻ áp dụng nhưng thực tế **không ngăn đặt chung**.

Đây là fragment; nó chỉ hoạt động trong `spec.affinity` và phải được render qua CRD đúng version.

### 11.3. Topology spread ưu tiên tách zone

Ví dụ đặt trong `Prometheus.spec.topologySpreadConstraints`:

```yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: ScheduleAnyway
    labelSelector:
      matchLabels:
        operator.prometheus.io/name: platform
```

`ScheduleAnyway` yêu cầu scheduler **ưu tiên** giảm skew, **không đảm bảo** hai replicas luôn khác zone. Nếu đặt `whenUnsatisfiable: DoNotSchedule`, Pod có thể Pending khi không thể thỏa `maxSkew`; phải có đủ eligible zones/node capacity/PV topology, và labelSelector phải đúng.

### 11.4. Dùng hai constraints để tách node và ưu tiên zone

Một chính sách tham khảo:
- Hard pod anti-affinity theo `kubernetes.io/hostname` để tránh cùng node.
- Soft topology spread theo `topology.kubernetes.io/zone` để ưu tiên khác zone.
- PV StorageClass hỗ trợ `WaitForFirstConsumer` để CSI provision volume ở zone tương ứng với Pod placement.
- PDB để bảo vệ một replica khi drain có kiểm soát.
- Monitoring liên tục kiểm tra actual placement, vì soft spread **có thể không được thực hiện**.

Với sites có HA zone là **yêu cầu bắt buộc** và đủ hạ tầng, có thể dùng hard zone separation nhưng phải chấp nhận availability trade-off khi hết nodes hoặc PVs bị ràng buộc sai zone.

### 11.5. `topologySpreadConstraints` không di chuyển Pod đang chạy

Đây là **scheduling constraint** cho placement khi Pod được tạo/schedule. Nếu hai replicas đã ở cùng node/zone, chỉnh preference không tự động “teleport” Pod hiện tại sang zone mới. Việc chủ động reschedule/rollout là thay đổi có rủi ro mất local availability/WAL replay, cần kiểm thử theo runbook và bảo vệ PVC.

### 11.6. NodeSelector/taints/tolerations có thể làm hard rules bất khả thi

Nếu một Prometheus CR có:
- `nodeSelector` chỉ chọn hai nodes trong zone A;
- Hard anti-affinity theo zone yêu cầu hai zones;
- Taint của zone B không có toleration;
- PVC bound chỉ ở zone A;

thì replica thứ hai Pending là kết quả **đúng theo constraints**, không phải lỗi scheduler. Hãy dùng `kubectl describe pod` events để tìm tập constraints xung đột, không “ép” bỏ security/taints tùy tiện.

### 11.7. Tách replicas có thể tăng network cost

Pods ở hai zones có thể tăng:
- Traffic scrape cross-zone nếu targets/SD endpoint ở zone khác.
- Remote write egress/cross-zone.
- Latency query federation/Thanos sidecar/remote endpoints.
- CSI replication/storage fees.

Một thiết kế HA tốt phải đo cost/latency và chấp nhận theo SLO, không chỉ tối ưu địa lý bằng hard rules.

## 12. PodDisruptionBudget (PDB): bảo vệ khỏi drain có kiểm soát

### 12.1. PDB giải quyết tình huống nào?

Kubernetes PodDisruptionBudget bảo vệ số Pods khả dụng trong các **voluntary disruptions** sử dụng **Eviction API**, như `kubectl drain` trong một số workflows.

PDB **không bảo vệ được**:
- Node mất điện.
- Zone mất mạng.
- Kernel panic.
- Kubelet/OOM eviction do memory pressure (involuntary disruptions).
- Một số kiểu Pod/StatefulSet rolling updates không tuân thủ PDB như Eviction API theo docs.

Không coi PDB là HA bảo vệ mọi sự kiện.

### 12.2. Ví dụ PDB cho hai replicas, một shard

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: prometheus-platform
  namespace: monitoring
spec:
  minAvailable: 1
  selector:
    matchLabels:
      operator.prometheus.io/name: platform
```

Bộ selector cần khớp **Pod labels đang chạy**. Khi cả hai replicas Ready, drain hợp lệ có thể evict một Pod (tùy budget/other rules), để lại một Pod phục vụ. Nhưng nếu đã có một replica NotReady, `disruptionsAllowed` có thể về 0 và drain bị chặn; đây là trade-off bảo vệ dịch vụ.

### 12.3. `minAvailable:1` không đủ cho mọi sharded deployment

Nếu có `shards=3` và `replicas=2`, một PDB selector chung với `minAvailable:1` chỉ đòi **tổng một Pod** của cả 6, không đòi một Pod **mỗi shard**. Bạn có thể mất toàn bộ shard B mà vẫn còn nhiều Pods ở shard A.

Với sharding, xác định PDB scopes theo **shard ownership** và labels thực, hoặc giải pháp do Operator/chart cung cấp; kiểm tra behavior cụ thể. Tính budget phải phù hợp với số shard và failure domains.

### 12.4. `minAvailable` và `maxUnavailable` chọn một cách có ý thức

Với hai HA replicas:
- `minAvailable:1` biểu diễn mong muốn một replica còn sẵn sàng.
- `maxUnavailable:1` cũng có thể đạt hành vi tương tự trong một số workloads có đúng hai healthy replicas.
- Nếu một Pod NotReady và một Pod Ready, drain Pod Ready có thể bị PDB chặn.

Khi sử dụng PDB với Pods bị mắc kẹt chưa bao giờ healthy, cần hiểu `unhealthyPodEvictionPolicy` theo Kubernetes version (ví dụ `AlwaysAllow` được khuyến nghị cho drain khỏi các Pod unhealthy theo docs). Không chỉnh PDB để ép xóa tất cả replicas cùng lúc.

### 12.5. Kiểm tra PDB trước maintenance

```bash
kubectl -n monitoring get pdb
kubectl -n monitoring describe pdb prometheus-platform
kubectl -n monitoring get pod -o wide
kubectl -n monitoring get events --sort-by=.lastTimestamp
```

Xem:
- `currentHealthy`, `desiredHealthy`, `disruptionsAllowed`.
- Pod selector có match đúng hai replicas không?
- Replica còn lại đã Ready và query/rules có hoạt động không?
- PVC/CSIs có khả năng attach tại node thay thế không?
- Thời gian WAL replay/terminationGracePeriod có đủ trong drain window không?

**Không chạy `kubectl drain` trên production chỉ để kiểm chứng PDB.** Chỉ làm trong maintenance được phê duyệt và có rollback.

## 13. Prometheus Operator: cấu hình mẫu kết hợp bốn yêu cầu

### 13.1. Một Prometheus CR minh họa

Ví dụ này lựa chọn:
- Hai replicas, một shard.
- CPU request 1 vCPU, memory request 4Gi; limit 3 vCPU và 8Gi.
- PVC riêng 100Gi/replica trên StorageClass `example-zonal-ssd` giả định.
- Hard anti-affinity theo node, soft spread theo zone.
- Startup budget 20 phút để có thời gian WAL replay.
- UID/GID minh họa phù hợp image mặc định; tùy image và CSI thực tế.

```yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: platform
  namespace: monitoring
spec:
  replicas: 2
  shards: 1
  serviceAccountName: prometheus-platform

  serviceMonitorSelector:
    matchLabels:
      monitoring: platform
  serviceMonitorNamespaceSelector:
    matchLabels:
      prometheus-scrape: enabled

  scrapeInterval: 15s
  evaluationInterval: 30s
  maximumStartupDurationSeconds: 1200

  resources:
    requests:
      cpu: "1000m"
      memory: "4Gi"
    limits:
      cpu: "3000m"
      memory: "8Gi"

  storage:
    volumeClaimTemplate:
      spec:
        accessModes:
          - ReadWriteOnce
        storageClassName: example-zonal-ssd
        resources:
          requests:
            storage: 100Gi

  securityContext:
    runAsNonRoot: true
    runAsUser: 65534
    fsGroup: 65534

  affinity:
    podAntiAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        - labelSelector:
            matchLabels:
              operator.prometheus.io/name: platform
          topologyKey: kubernetes.io/hostname

  topologySpreadConstraints:
    - maxSkew: 1
      topologyKey: topology.kubernetes.io/zone
      whenUnsatisfiable: ScheduleAnyway
      labelSelector:
        matchLabels:
          operator.prometheus.io/name: platform
```

**Không dùng YAML này trực tiếp như production-ready manifest.** Nó còn thiếu RBAC/ServiceMonitor/namespace labels, storage provisioning, alerts, networking, secrets, backup và Pod lifecycle policies. Image/Operator version xác định trường được chấp nhận. Đặc biệt, `operator.prometheus.io/name` là selector minh họa theo label convention của Operator; **phải đối chiếu Pod labels thực tế** trước khi áp anti-affinity/spread/PDB. Nếu label không khớp, policy có thể không tách replicas như bạn tưởng.

### 13.2. Tại sao request CPU/memory và PVC size không liên quan trực tiếp?

- `resources.requests.cpu`/`memory` thuộc **container compute scheduling**.
- `storage.volumeClaimTemplate.spec.resources.requests.storage` thuộc **PVC size**.
- Cả hai đều tên `resources.requests` nhưng **khác loại tài nguyên và controller**.
- `storageClassName` + provisioner quyết định PV, topology và I/O budget.
- `maximumStartupDurationSeconds` là thời gian startup/WAL replay, không phải retained history.

Không đặt `storage:100Gi` dưới `resources.limits` hoặc đặt `cpu:2` dưới PVC.

### 13.3. Phải kiểm tra hiệu lực thay vì chỉ đọc Git

Một CR mới được apply nhưng Pods vẫn chạy template cũ có thể do:
- Operator reconcile failure.
- CRD schema không nhận field/version.
- Admission/ResourceQuota/LimitRange từ chối.
- StatefulSet update đang chờ rollout.
- PVC template không tự resize volume hiện có.
- Scheduler không thể đặt Pod vì hard anti-affinity/PV node affinity.

Kiểm tra:

```bash
kubectl -n monitoring get prometheus platform -o yaml
kubectl -n monitoring get statefulset -o wide
kubectl -n monitoring get pods -o wide
kubectl -n monitoring get pvc
kubectl -n monitoring describe prometheus platform
```

Đây là **read-only**. Với clusters không có Prometheus Operator/CRD thì lệnh `get prometheus` có thể thất bại “resource type not found”; đó là dấu hiệu cần xem deployment type, không phải nên cài CRD tự phát.

### 13.4. Pod spec là sự thật cuối cùng

```bash
kubectl -n monitoring get pod <pod-name> -o yaml
```

Thay `<pod-name>` bằng tên Pod thật, không copy placeholder vào shell. Kiểm tra:
- `spec.containers[].resources` theo **từng** container.
- `spec.containers[].startupProbe`, `readinessProbe`, `livenessProbe`.
- `spec.volumes`, `volumeMounts` và data path.
- `spec.affinity`, `topologySpreadConstraints`, `nodeSelector`, `tolerations`.
- `status.containerStatuses` (Ready/RestartCount/LastTerminationState).
- `spec.nodeName` và zone label của node.
- PVC có được bind và attach đúng zone hay không.

Một Helm values file ghi `podAntiAffinity: hard` không đủ nếu chart đã đổi schema hoặc rendered spec không còn rule.

### 13.5. Config bên trong Prometheus khác CR

Prometheus Operator sẽ render một cấu hình Prometheus với `global`, `scrape_configs`, `rule_files`, `alerting`, `remote_write` và TSDB config tùy fields. Người vận hành cần phân biệt:
1. Kubernetes CR `kind: Prometheus` quản lý pods/resources/storage/scheduling.
2. Kubernetes `StatefulSet`/Pod là resources Operator tạo.
3. Prometheus `prometheus.yml` là config **bên trong process** dùng cho scraping/labels/rules/storage runtime.
4. Helm/chart values có thể nằm trên cả CR và resources khác.

**Không sửa file rendered thủ công trong Pod** rồi mong Operator giữ nguyên khi reconcile; dùng nguồn GitOps/CR/Secret phù hợp.

## 14. Nếu tự quản lý StatefulSet: biết trách nhiệm thêm

### 14.1. Kết cấu tối thiểu của một StatefulSet

Khi không có Operator, một `StatefulSet` có thể cung cấp stable identity và `volumeClaimTemplates`, nhưng bạn phải tự quản lý scrape config, rules, RBAC, ConfigMaps, StatefulSet rollout, anti-affinity, PDB và Service.

Đoạn minh họa dưới đây **chỉ là fragment** của `StatefulSet.spec` chứ không thể apply độc lập:

```yaml
serviceName: prometheus-headless
replicas: 2
selector:
  matchLabels:
    app: prometheus
template:
  metadata:
    labels:
      app: prometheus
  spec:
    terminationGracePeriodSeconds: 600
    affinity:
      podAntiAffinity:
        requiredDuringSchedulingIgnoredDuringExecution:
          - labelSelector:
              matchLabels:
                app: prometheus
            topologyKey: kubernetes.io/hostname
    containers:
      - name: prometheus
        image: quay.io/prometheus/prometheus:v3.0.0
        args:
          - --config.file=/etc/prometheus/prometheus.yml
          - --storage.tsdb.path=/prometheus
        resources:
          requests:
            cpu: "1000m"
            memory: "4Gi"
          limits:
            memory: "8Gi"
        ports:
          - name: web
            containerPort: 9090
        startupProbe:
          httpGet:
            path: /-/ready
            port: web
          periodSeconds: 10
          timeoutSeconds: 5
          failureThreshold: 120
        readinessProbe:
          httpGet:
            path: /-/ready
            port: web
          periodSeconds: 10
          timeoutSeconds: 5
        livenessProbe:
          httpGet:
            path: /-/healthy
            port: web
          periodSeconds: 15
          timeoutSeconds: 5
        volumeMounts:
          - name: prometheus-data
            mountPath: /prometheus
volumeClaimTemplates:
  - metadata:
      name: prometheus-data
    spec:
      accessModes:
        - ReadWriteOnce
      storageClassName: example-zonal-ssd
      resources:
        requests:
          storage: 100Gi
```

**Cảnh báo:** Chưa có `prometheus.yml` mount, Service, RBAC, Pod security và network security, nên đây **không phải workload production hoàn chỉnh**. Image/version và paths phải nhất quán. Cấu trúc `volumeClaimTemplates` và `template.spec` phải nằm đúng dưới StatefulSet `spec`; chúng **không** thuộc `Prometheus.spec` CR Operator cùng dạng này.

### 14.2. Vì sao dùng StatefulSet thay vì Deployment thường?

Đối với Prometheus Server có local data:
- StatefulSet tạo stable pod identity (ví dụ `prometheus-0`/`prometheus-1`).
- `volumeClaimTemplates` tạo PVC riêng cho mỗi replica ordinal.
- Khi Pod được recreate với cùng ordinal, controller có thể sử dụng lại PVC được giữ.
- Per-replica TSDB không cần chia sẻ cùng một volume/path.

Deployment **có thể** chạy Prometheus nếu không cần persistence hoặc architecture đặc biệt, nhưng một Deployment dùng một shared RWO PVC không phải giải pháp HA TSDB an toàn. Cần thiết kế volume ownership và restart behavior rõ ràng.

### 14.3. Shutdown grace không phải đảm bảo zero loss

`terminationGracePeriodSeconds: 600` là khoảng thời gian kubelet cho process dừng êm, tính theo lifecycle events. Prometheus cần xử lý shutdown/WAL flush và có thể cần giảm query traffic; nhưng:
- Force delete/Node power loss có thể bỏ qua graceful path.
- Remote-write queue có flush deadline riêng.
- 600s không tự bảo đảm remote receiver có thể nhận toàn bộ backlog.
- Tăng grace quá lớn có thể kéo dài drain/upgrades.

Đo shutdown/restart thực và chọn theo maintenance SLA, không lấy ví dụ 600s làm giá trị chuẩn chung.

### 14.4. Operator có thể tạo nhiều containers

Nếu bạn vừa đặt `terminationGracePeriodSeconds` vừa thêm Thanos sidecar, phải kiểm tra cả sidecar shutdown/ready. PDB `minAvailable:1` và rolling update không tự bảo đảm Grafana endpoint đã route đúng một Ready Pod trong suốt rollout; cần smoke test query/alerts.

## 15. Dashboard và PromQL giám sát bốn lớp

### 15.1. Các nhóm tín hiệu quan trọng

| Nhóm | Metrics tham khảo | Mục tiêu |
| --- | --- | --- |
| CPU | `container_cpu_usage_seconds_total`, `container_cpu_cfs_throttled_periods_total` | Detect throttling |
| Memory | `container_memory_working_set_bytes`, `process_resident_memory_bytes` | Peak/approaching limit |
| Restarts/OOM | `kube_pod_container_status_restarts_total`, `kube_pod_container_status_last_terminated_reason` | Phân biệt restart/reason |
| K8s Ready | `kube_pod_status_ready`, `kube_pod_container_status_ready` | Replica availability |
| Scheduling | Pod phase, `kube_pod_status_unschedulable`, events | Pending vì placement/resources |
| Storage PVC | `kubelet_volume_stats_available_bytes`, `capacity_bytes`, `used_bytes` | Capacity |
| TSDB | `prometheus_tsdb_head_series`, `prometheus_tsdb_compactions_failed_total` | Cardinality/compaction |
| WAL replay | `prometheus_tsdb_data_replay_duration_seconds`, startup logs | Startup budget |
| Rules | `prometheus_rule_group_iterations_missed_total` | Evaluation performance |
| Scrape | `up`, `scrape_duration_seconds` | Collection quality |
| Remote write | `prometheus_remote_storage_samples_pending`, `samples_failed_total` | Delivery health |

Metrics từ kubelet/cAdvisor/kube-state-metrics/Prometheus có thể khác tên, nhãn hoặc bị disable tùy cluster/provider/version. Trước khi dùng expression, kiểm tra metric family/labels trong query Table. **Không** giả sử thiếu series = 0 khỏe.

### 15.2. CPU throttling ratio (phân biệt ratio của CFS periods)

```promql
sum by (namespace,pod,container) (
  rate(container_cpu_cfs_throttled_periods_total{
    namespace="monitoring",
    container="prometheus"
  }[5m])
)
/
clamp_min(
  sum by (namespace,pod,container) (
    rate(container_cpu_cfs_periods_total{
      namespace="monitoring",
      container="prometheus"
    }[5m])
  ),
  1e-9
)
```

Kết quả `0.4` nghĩa khoảng 40% observed scheduling **periods có throttling**, **không** phải 40% CPU cores bị mất. Ngưỡng cảnh báo cần kết hợp latency/rules/scrape.

### 15.3. CPU usage theo Pod

```promql
sum by (namespace,pod) (
  rate(container_cpu_usage_seconds_total{
    namespace="monitoring",
    container="prometheus"
  }[5m])
)
```

Đơn vị vCPU cores. Nếu có hai replicas, giữ `pod` để phát hiện một Pod chậm hay bị tranh chấp, không lấy tổng rồi che replica lỗi.

### 15.4. Memory working set

```promql
container_memory_working_set_bytes{
  namespace="monitoring",
  container="prometheus"
}
```

Nên hiển thị MiB/GiB, so với memory limit của **đúng container** (`kube_pod_container_resource_limits` nếu kube-state-metrics cung cấp). Chú ý labels của hai metrics có thể khác; dùng vector matching có kiểm soát hoặc biểu diễn hai panels thay vì chia bừa.

### 15.5. OOM/restarts

```promql
increase(
  kube_pod_container_status_restarts_total{
    namespace="monitoring",
    container="prometheus"
  }[15m]
)

kube_pod_container_status_last_terminated_reason{
  namespace="monitoring",
  container="prometheus",
  reason="OOMKilled"
}
```

Metric `last_terminated_reason` là gauge phản ánh **lần kết thúc gần nhất** (khi có), không phải Counter số lần OOM; có thể giữ 1 lâu sau khi Pod phục hồi. Để kết luận OOM mới, kết hợp **restart increase**, events và container lastState.

### 15.6. Replica Ready

```promql
kube_pod_status_ready{
  namespace="monitoring",
  condition="true",
  pod=~"prometheus-platform.*"
}
```

Biểu thức dùng tên Pod theo convention minh họa; đừng dùng regex chung để lẫn nhiều Prometheus installations. Với deployment hai replicas, tổng Ready <2 là tín hiệu degradation, nhưng cần expected inventory và tránh thiếu metrics từ KSM làm hiểu sai.

### 15.7. Disk space %

```promql
100 * (
  1 -
  kubelet_volume_stats_available_bytes{namespace="monitoring"}
  /
  kubelet_volume_stats_capacity_bytes{namespace="monitoring"}
)
```

Lọc `persistentvolumeclaim` để chỉ lấy PVCs của Prometheus; nếu nhiều types, giữ per-PVC panels. Nên thêm available bytes trực tiếp để phân biệt một volume 10Gi và một volume 1Ti có cùng 90%.

### 15.8. TSDB cardinality và compaction failures

```promql
prometheus_tsdb_head_series

increase(
  prometheus_tsdb_compactions_failed_total[1h]
)

prometheus_tsdb_data_replay_duration_seconds
```

`prometheus_tsdb_data_replay_duration_seconds` thể hiện dữ liệu replay duration theo version; không gọi nó là một histogram nếu exporter đang cung cấp Gauge. Khi Prometheus chết trong lúc replay, self-metric có thể **không được scrape**; đọc logs/Pod events.

### 15.9. Placement không giải quyết bằng một metrics sum

Để xem hai replicas thực sự ở nodes/zones nào, cách cơ bản và chính xác:

```bash
kubectl -n monitoring get pods -o wide
kubectl get nodes -L topology.kubernetes.io/zone
kubectl -n monitoring get pods --show-labels
```

Nếu xây dashboard placement từ `kube_pod_info` + `kube_node_labels`, phải join theo `node` và `cluster` đúng, tránh many-to-many do trùng instance/node names. Không dựa vào một `sum(kube_pod_status_ready)` để kết luận đã HA trên hai failure domains.

## 16. Alerting rules theo tài nguyên, readiness và lưu trữ

### 16.1. Đặt alerts đúng failure domain

Một alert `PrometheusPodNotReady` do chính Prometheus bị lỗi **tự đánh giá** có thể không đến Alertmanager. Nên có:
- Một Prometheus Server replica khác/independent monitoring stack kiểm tra Pods.
- Kube-state-metrics/kubelet/cAdvisor được scrape độc lập.
- Alertmanager HA và kênh notification không phụ thuộc một Pod đơn lẻ.
- Alert cho **source metrics absent** (KSM/kubelet unreachable), không xem No data là healthy.

Các rules sau là **mẫu YAML staging**, không phải thresholds production được phê duyệt.

### 16.2. Nhóm rules minh họa

```yaml
groups:
  - name: prometheus-kubernetes-resources
    interval: 30s
    rules:
      - alert: PrometheusPodNotReady
        expr: |
          kube_pod_status_ready{
            namespace="monitoring",
            pod=~"prometheus-platform.*",
            condition="true"
          } == 0
        for: 5m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: 'Prometheus Pod chưa Ready: {{ $labels.pod }}'
          description: >-
            Kiểm tra startup/WAL replay, probes, OOM,
            disk pressure và PVC attachment.

      - alert: PrometheusHighCPUThrottling
        expr: |
          (
            sum by (namespace,pod,container) (
              rate(container_cpu_cfs_throttled_periods_total{
                namespace="monitoring",
                container="prometheus"
              }[5m])
            )
            /
            clamp_min(
              sum by (namespace,pod,container) (
                rate(container_cpu_cfs_periods_total{
                  namespace="monitoring",
                  container="prometheus"
                }[5m])
              ),
              1e-9
            )
          ) > 0.4
        for: 15m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: 'Prometheus CPU throttling cao: {{ $labels.pod }}'
          description: >-
            Hơn 40% CFS periods có throttling.
            So query/rule/scrape latency và resource limits.

      - alert: PrometheusPVCFreeSpaceLow
        expr: |
          (
            kubelet_volume_stats_available_bytes{
              namespace="monitoring",
              persistentvolumeclaim=~".*prometheus.*"
            }
            /
            kubelet_volume_stats_capacity_bytes{
              namespace="monitoring",
              persistentvolumeclaim=~".*prometheus.*"
            }
          ) < 0.15
        for: 10m
        labels:
          severity: critical
          team: observability
        annotations:
          summary: 'PVC Prometheus còn dưới 15%: {{ $labels.persistentvolumeclaim }}'
          description: >-
            Xem retention, WAL/Head peak, compaction,
            StorageClass và kế hoạch resize an toàn.

      - alert: PrometheusTSDBCompactionFailed
        expr: |
          increase(prometheus_tsdb_compactions_failed_total[30m]) > 0
        for: 2m
        labels:
          severity: critical
          team: observability
        annotations:
          summary: 'Prometheus TSDB compaction lỗi: {{ $labels.instance }}'
          description: >-
            Kiểm tra PVC filesystem, latency và logs.
            Không xóa WAL/blocks tùy tiện.

      - alert: PrometheusUnexpectedContainerRestarts
        expr: |
          increase(kube_pod_container_status_restarts_total{
            namespace="monitoring",
            container="prometheus"
          }[15m]) > 1
        for: 2m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: 'Prometheus container restart nhiều lần: {{ $labels.pod }}'
          description: >-
            Xem lastState OOMKilled, startup/liveness probes,
            WAL replay và Node/CSI events.
```

**Giới hạn của rules:**
- Regex Pod/PVC chỉ là **minh họa**, phải xác minh tên và labels thực.
- KSM/cAdvisor/kubelet series phải có mặt. Nếu Pod biến mất hẳn, expression `ready == 0` có thể không còn output; cần expected inventory alert riêng.
- Ngưỡng 40% throttled periods và 15% free disk không phải tiêu chuẩn chung.
- `increase` của Counter có thể extrapolate/cho số thập phân, không dùng như audit nguyên bản.
- `for` xử lý điều kiện liên tục, không xác minh căn nguyên.
- Không gọi `PodNotReady` là "ngừng scrape" trước khi kiểm tra process và targets.
- Rules chạy ở **một system monitoring đáng tin** và không tự chịu cùng failure domain với Prometheus đang giám sát.

### 16.3. Kiểm tra rules trước khi deploy

```bash
promtool check rules prometheus-kubernetes-alerts.yml
promtool test rules prometheus-kubernetes-test.yml
```

`test rules` cần test fixture tương ứng, không tự sinh từ alert YAML. Từ môi trường Kubernetes, xác minh `PrometheusRule` được selector của Prometheus monitor chọn và rule engine thực sự load, vì một file YAML hợp lệ chưa có nghĩa hệ đã evaluate.

## 17. Runbook xử lý sự cố theo triệu chứng

### 17.1. Quy trình chung 14 bước

1. **Phạm vi ảnh hưởng:** Alerting tại cluster có còn chạy không? Grafana query được replica nào? Có remote-write/Thanos/Mimir fallback không?
2. **Lấy inventory:** Số replicas/shards dự kiến, Prometheus CR, StatefulSet/Pods/PVCs/PDBs/Nodes.
3. **Xem Pod phase/Ready/restarts:** `Pending`, `ContainerCreating`, `Running NotReady`, `CrashLoopBackOff` hay `OOMKilled` là những nhánh khác nhau.
4. **Đọc Events:** Scheduler, kubelet probes, CSI provisioner/attach, Eviction, ResourceQuota.
5. **Xem resource requests/limits thực:** Từng container, không chỉ CR/Helm values.
6. **Kiểm tra WAL replay:** Logs, startup budget và việc liveness kill trước readiness.
7. **Kiểm tra disk:** PVC Bound/zone/node affinity, available bytes, WAL/Head/compaction pressure.
8. **Kiểm tra volume permissions:** UID/GID/`fsGroup`/CSI policy, không dùng chmod 777.
9. **So placement:** Hai HA replicas có ở nodes và zones độc lập? Có dùng hard rules không thể schedule?
10. **Kiểm tra PDB:** `disruptionsAllowed` và selectors; không drain khi không còn healthy replica.
11. **Kiểm tra data quality:** Scrape duration, `up`, rules missed, query latency, remote_write backlog.
12. **Chọn biện pháp nhỏ nhất:** sửa nguyên nhân gốc (memory, CPU, PVC, CSI, selectors, topology) có canary/approval.
13. **Bảo vệ dữ liệu:** Không delete PVC/WAL/Head, không force delete Pod khi không có RPO plan.
14. **Đối chứng recovery:** Hai replicas Ready, cả hai scrape/rules healthy, PVC history tồn tại, query/alert route hoạt động và actual node/zone placement đúng.

### 17.2. Trường hợp A — Pod Pending vì CPU/memory request

**Tín hiệu:** Pod `Pending`, events `Insufficient cpu` hoặc `Insufficient memory`. PVC có thể Bound.

**Hướng xử lý:** So `requests` với Node allocatable, quota, autoscaler, taints/tolerations và affinity. Giảm request **chỉ khi workload đo được vẫn chạy đủ**, hoặc thêm capacity/scale node pool; không đặt request gần 0 để ép scheduler khi Prometheus thực cần vài GiB.

### 17.3. Trường hợp B — Pod Pending vì hard anti-affinity

**Tín hiệu:** Scheduler báo `didn't match pod anti-affinity rules`, hai replicas yêu cầu nodes khác nhau nhưng cluster chỉ có một eligible node.

**Hướng xử lý:** Xác nhận thiết kế availability vs schedulability. Thêm eligible node/zone hoặc thay hard thành soft có phê duyệt; nếu chấp nhận hai replicas cùng node thì không được báo đạt yêu cầu node-failure HA.

### 17.4. Trường hợp C — PVC Pending/FailedAttach/Multi-Attach

**Tín hiệu:** `volume node affinity conflict`, `FailedAttachVolume`, `Multi-Attach error`, PVC Pending hoặc node/zone mismatch.

**Hướng xử lý:** Kiểm tra StorageClass, `WaitForFirstConsumer`, PV nodeAffinity, CSI topology và attach state. Không xóa PVC; nếu cần volume migration, thực hiện snapshot/restore, storage-specific failover và downtime plan.

### 17.5. Trường hợp D — WAL replay lâu, CrashLoopBackOff

**Tín hiệu:** Logs báo replay đang chạy, startup/liveness probe failure, container bị kill trước readiness.

**Hướng xử lý:** So thời gian replay quan sát với startup window; kiểm tra disk I/O, WAL size, memory, logs errors. Điều chỉnh `maximumStartupDurationSeconds`/probes theo version chỉ khi replay hợp lệ; nếu WAL corrupted hoặc filesystem lỗi, cần TSDB recovery/backup, không chỉ tăng thời gian chờ.

### 17.6. Trường hợp E — OOMKilled sau tăng cardinality

**Tín hiệu:** `lastState.terminated.reason=OOMKilled`, Head series tăng, memory peak gần limit.

**Hướng xử lý:** Tìm labels động `user_id`/`request_id`, queries nặng, remote_write queue và resource budget. Tối ưu instrumentation/limits/query trước; tăng RAM có canary và Node capacity. Không xóa series data từ PVC để chữa OOM.

### 17.7. Trường hợp F — CPU throttling cao nhưng readiness vẫn 200

**Tín hiệu:** Throttled CFS periods >40%, rule missed iterations, query p95 tăng, scrape timeouts.

**Hướng xử lý:** Đối chiếu CPU limit request, query workload, contention, compaction/I/O, head series. Nếu policy cho phép, tăng CPU request/limit hoặc giảm query load; readiness 200 không đủ chứng minh SLO.

### 17.8. Trường hợp G — PVC còn dung lượng nhưng I/O quá chậm

**Tín hiệu:** Volume free 30%, nhưng WAL replay mất 20 phút, compactions/query chậm.

**Hướng xử lý:** Xem storage IOPS/throughput/latency, CSI throttling, noisy neighbor và filesystem. Nâng PVC **size** không mặc định tăng IOPS với mọi StorageClass; cần đo cơ chế của provider, cân nhắc volume tier/storage class, migration và backup.

### 17.9. Trường hợp H — Drain bị PDB chặn

**Tín hiệu:** `kubectl drain` không evict Prometheus Pod vì `disruptionsAllowed=0`.

**Hướng xử lý:** Đảm bảo replica còn lại Ready, query và rules khỏe; nếu nó NotReady, sửa trước. Trong sharded deployment, bảo đảm còn replica cho **mỗi shard**. Không force delete PDB/Pod production để “giải phóng drain” nếu thiếu RTO/RPO được duyệt.

### 17.10. Trường hợp I — Hai replicas cùng zone dù có spread

**Tín hiệu:** `topologySpreadConstraints.whenUnsatisfiable=ScheduleAnyway`, hai Pods cùng zone A; zone B có PVC topology/capacity/taints không phù hợp.

**Hướng xử lý:** Đây có thể là hệ quả đúng của **soft preference**. Kiểm tra eligible domains và placement; nếu yêu cầu HA across zones bắt buộc, thiết kế hard constraint tương ứng cùng PV provisioning/WaitForFirstConsumer, rồi canary. Không tuyên bố “HA zone PASS” chỉ vì có field spread.

### 17.11. Những thao tác cấm/không nên làm

- `kubectl delete pvc`/`kubectl delete pv` để xử lý Pending hoặc full disk khi chưa có backup/RPO.
- Xóa `wal/`/`chunks_head/` thủ công để giảm dung lượng mà không có runbook TSDB recovery chuyên biệt.
- Force delete cả hai HA replicas cùng lúc, bỏ qua PDB/termination grace.
- Bật writable shared RWX volume cho hai TSDB writers.
- Chạy Prometheus root/`chmod -R 777` để chữa storage permissions.
- Tắt tất cả health probes để giấu CrashLoop; phải giải quyết WAL/I/O/memory gốc.
- Giảm memory requests cực thấp để scheduler nhận Pod nhưng lập tức OOM/evict.
- Tăng hard scheduling rules mà không kiểm tra node labels/PV topology.
- Coi một Pod Ready là bằng chứng mọi scrape/rules/Alertmanager/remote_write đều hoạt động.
- Công bố “zero data loss” mà không kiểm chứng samples tại local/remote backend.

## 18. Lab chỉ đọc và ma trận test staging

### 18.1. Điều kiện trước khi bắt đầu

Lab cần Kubernetes có Prometheus Operator/CRD **hoặc** StatefulSet self-managed, với quyền `get/list/describe/logs`. Các thao tác ghi/đổi cấu hình hoặc node-drain thử chỉ thực hiện **trong staging có phê duyệt**. Khi không đủ quyền, đánh dấu `NOT_RUN`.

### 18.2. Bước 1 — Inventory

```bash
kubectl -n monitoring get prometheus
kubectl -n monitoring get statefulsets
kubectl -n monitoring get pods -o wide
kubectl -n monitoring get pvc
kubectl get storageclass
kubectl -n monitoring get pdb
```

Ghi `replicas`/`shards` expected, number of Pods/PVCs, PVC Bound và node assignments. Nếu `get prometheus` không có CRD, kiểm tra xem dùng Helm chart StatefulSet native hay deployment khác.

### 18.3. Bước 2 — Xem resources/probes/volume của một Pod

```bash
kubectl -n monitoring get pod <pod-name> -o yaml
kubectl -n monitoring describe pod <pod-name>
kubectl -n monitoring logs <pod-name> -c prometheus --tail=100
```

Thay `<pod-name>` bằng tên thật. Ghi CPU/memory requests/limits, startup/readiness/liveness fields, PVC mounts, last termination reason và probe events.

### 18.4. Bước 3 — Đối chiếu PV topology với Pod placement

```bash
kubectl get nodes -L topology.kubernetes.io/zone
kubectl get pv
kubectl -n monitoring get pvc -o wide
kubectl -n monitoring get pods -o wide
```

Kiểm tra volume `nodeAffinity`/StorageClass zone, Pods của HA pair có nằm khác nodes/zones không. Không tự cho PASS nếu zone label thiếu hoặc `ScheduleAnyway` chỉ là soft preference.

### 18.5. Bước 4 — Truy vấn tự giám sát

Trên Prometheus query engine có dữ liệu, quan sát:

```promql
prometheus_tsdb_head_series

rate(prometheus_tsdb_head_samples_appended_total[5m])

increase(prometheus_tsdb_compactions_failed_total[1h])

increase(prometheus_rule_group_iterations_missed_total[1h])

kubelet_volume_stats_available_bytes{namespace="monitoring"}

kube_pod_status_ready{namespace="monitoring",condition="true"}

increase(kube_pod_container_status_restarts_total{namespace="monitoring"}[1h])
```

Bản Prometheus gặp lỗi có thể không tự query được; dùng monitoring độc lập. Ghi NaN/No data theo tình huống thay vì fill zero.

### 18.6. Bước 5 — Kiểm tra Startup/WAL replay

Nếu có Pod vừa restart trong staging, đọc logs và `prometheus_tsdb_data_replay_duration_seconds` nếu metric có mặt. Tính startup window từ probes **rendered** và so với replay P95/P99. Không tự restart Pod production chỉ để đo WAL replay.

### 18.7. Bước 6 — Xem PDB budget và failure domain

```bash
kubectl -n monitoring get pdb -o wide
kubectl -n monitoring describe pdb prometheus-platform
kubectl -n monitoring get pods --show-labels
```

Xác nhận `currentHealthy`/`desiredHealthy`/`disruptionsAllowed` và label selector. Với >1 shard, xem PDB có bảo vệ mỗi shard hay chỉ tổng Pods.

### 18.8. Ma trận kiểm thử staging

| Test | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| T1 | Mọi Pods/volumes bình thường | Hai replicas Ready, khác node theo policy, PVC riêng |
| T2 | Một Prometheus replica restart | Replica còn lại query/rules tiếp tục, replica mới replay WAL |
| T3 | Một node bị drain qua Eviction API | PDB giữ ít nhất số Pod khả dụng theo policy |
| T4 | Một zone unavailable mô phỏng | Biết rõ những Pods/PVs bị ảnh hưởng và độ khả dụng còn lại |
| T5 | PVC gần ngưỡng capacity | Disk alert firing trước đầy; compaction vẫn hoạt động |
| T6 | CPU throttling xuất hiện | Có metric/cảnh báo và correlates query/rule/scrape |
| T7 | OOM trong test workload được kiểm soát | Restart reason/logs/probes hữu ích; không xóa data |
| T8 | WAL replay lâu hơn budget giả định | Startup probe xử lý phù hợp hoặc alert cấu hình sai |
| T9 | Hai PV bị ràng cùng zone, hard zone anti-affinity | Pod Pending có events đúng; không delete PVC |
| T10 | Một container sidecar bị resource limit | Phân biệt sidecar vs Prometheus container |
| T11 | HA replicas cùng targets | Không chia đôi ingested data per replica nhầm với sharding |
| T12 | Shards >1 | PDB/placement bảo vệ đúng mỗi shard theo policy |

Không thực thi các fault injections này trên production để “hoàn thành bài”. Trường hợp không thể chạy ghi `NOT_RUN` và nêu lý do.

### 18.9. Mẫu biên bản lab

```text
DATE_UTC:
CLUSTER_AND_K8S_VERSION:
PROMETHEUS_OPERATOR_VERSION / DEPLOYMENT_TYPE:
PROMETHEUS_IMAGE_VERSION:
EXPECTED_REPLICAS / SHARDS / POD_COUNT:
POD_NAMES / NODES / ZONES:
COMPUTE_REQUESTS_LIMITS_PER_CONTAINER:
POD_READY / RESTARTS / LAST_REASON:
STARTUP_READINESS_LIVENESS_PROBE_WINDOWS:
WAL_REPLAY_DURATION:
PVC_NAMES / PV_NAMES / STORAGE_CLASS:
PVC_CAPACITY / AVAILABLE:
VOLUME_TOPOLOGY / FS_GROUP:
ANTI_AFFINITY / TOPOLOGY_SPREAD:
PDB_CURRENT_HEALTHY / DISRUPTIONS_ALLOWED:
CPU_THROTTLING_RATIO:
HEAD_SERIES / APPEND_RATE:
COMPACTION_ERRORS / RULE_MISSED:
SCRAPE_HEALTH / REMOTE_WRITE_HEALTH:
FAILED_TESTS_OR_NOT_RUN:
ROLLBACK_AND_OWNER:
VERDICT: PASS | NEEDS_FIX | INSUFFICIENT_DATA
```

**PASS** chỉ hợp lệ khi các yêu cầu bắt buộc được kiểm chứng bằng dữ liệu thật trong môi trường được phép. Việc viết Markdown không phải kiểm thử cluster đang chạy.

## 19. Bài tập tình huống có đáp án

### Bài 1 — Hai replicas có chia đôi CPU không?

Một Prometheus có 200.000 series, ingest khoảng 13.333 samples/s. Tăng `replicas` từ 1 lên 2 mà không đổi shards.

**Đáp án:** Không chia đôi workload. Hai HA replicas thường cùng scrape targets; mỗi replica vẫn xử lý cỡ 200.000 series và cần resource budget tương ứng. Muốn phân vùng ingest dùng `shards`, đồng thời thiết kế query/rules hợp nhất.

### Bài 2 — CPU request so với limit

Một container request 500m, limit 500m, CPU cần 2 cores lúc compaction. Vì sao Pod vẫn Ready nhưng queries chậm?

**Đáp án:** Có thể bị CPU CFS throttling ở 0,5 core. Readiness không đo SLO query/scrape. Kiểm tra throttled periods, query/rule duration và Node capacity; điều chỉnh theo policy và benchmark.

### Bài 3 — Memory request thấp

Pod request 2Gi, limit 10Gi, dùng 7Gi, Node đang memory pressure. Có thể bị Evicted trước khi đạt limit không?

**Đáp án:** Có. Kubelet eviction phụ thuộc Node pressure, requests/QoS/priority và trạng thái thực. `Evicted` khác `OOMKilled`; đọc Pod status/events.

### Bài 4 — OOMKill và WAL replay

Prometheus restart, replay WAL 8 phút, liveness kill sau 1 phút. Sửa gì trước?

**Đáp án:** Kiểm tra startup probe/`maximumStartupDurationSeconds` và WAL replay logs, disk I/O, memory. Cho startup window phù hợp với replay hợp lệ; không xóa WAL.

### Bài 5 — Healthy=200

`/-/healthy` trả 200, nhưng remote_write samples failed tăng và một số targets timeout. Hệ có healthy end-to-end không?

**Đáp án:** Không. Health endpoint chỉ xác nhận endpoint/process theo semantics, không chứng minh scrape, TSDB, rules hoặc remote delivery hoạt động đầy đủ.

### Bài 6 — Readiness fail

Pod NotReady nhưng container không restart. Đây có phải bug kubelet?

**Đáp án:** Không. Readiness fail chủ yếu loại Pod khỏi Service endpoints; không tự restart. Liveness/startup/exit status kiểm soát restart theo cấu hình.

### Bài 7 — PVC emptyDir mất lịch sử

Prometheus Operator không cấu hình `storage.volumeClaimTemplate`. Pod được delete/recreate, local TSDB history mất.

**Đáp án:** Operator mặc định có thể dùng `emptyDir`; dữ liệu thuộc vòng đời Pod. Nếu yêu cầu local retention qua recreate, cần PVC riêng cho mỗi replica và backup/DR.

### Bài 8 — Hai Prometheus dùng chung RWX PVC

Đội cho hai replicas cùng ghi một `/prometheus` trên một RWX volume để tiết kiệm.

**Đáp án:** Sai thiết kế TSDB; nhiều writers cùng path gây lock/corruption risk. Dùng per-replica PVC, không xem RWX là shared TSDB replication.

### Bài 9 — RWO có giới hạn một Pod không?

Một RWO PVC được mount bởi hai Pods trên cùng Node. Có trái định nghĩa không?

**Đáp án:** Không nhất thiết. RWO giới hạn node read-write, không phải strict single-Pod. Nếu cần single Pod và CSI hỗ trợ, cân nhắc `ReadWriteOncePod`.

### Bài 10 — Hai volumes cùng zone A

Anti-affinity hard yêu cầu hai zones, nhưng cả hai PVC đã Bound vào zone A. Replica-1 Pending.

**Đáp án:** Scheduler không thỏa đồng thời PV node affinity và Pod placement. Không xóa PVC; đánh giá storage topology/WaitForFirstConsumer, migration/restore và hard-vs-soft policy.

### Bài 11 — Soft spread có bảo đảm HA zone?

`whenUnsatisfiable: ScheduleAnyway`; hai replicas cùng zone dù có hai zones.

**Đáp án:** Không, đây là **ưu tiên mềm**. Check node eligibility, PV topology và actual placement; nếu multi-zone bắt buộc, dùng policy cứng có capacity phù hợp.

### Bài 12 — Selector anti-affinity không match

CR dùng `labelSelector.matchLabels` khác với Pod labels Operator thực tế. Hai replicas đặt cùng node.

**Đáp án:** Selector không tìm thấy Pods cần tách. Kiểm tra `kubectl get pod --show-labels` và rendered Pod spec; sửa selector, sau đó kiểm thử scheduling/rollout.

### Bài 13 — PDB và node power loss

`minAvailable:1` nhưng Node bị mất nguồn và hai replicas đang ở đó. PDB có chặn outage không?

**Đáp án:** Không. PDB áp cho voluntary evictions qua Eviction API, không chặn failure bất ngờ. Phải tách node/failure domain.

### Bài 14 — Sharding 3 × replication 2

Prometheus Operator có 3 shards, mỗi shard 2 replicas. PDB chung `minAvailable:1` đủ bảo đảm dữ liệu mọi shard không?

**Đáp án:** Không. Có thể còn một Pod của shard A mà shard B/C mất hết. Cần PDB/policy theo shard ownership hoặc topology bảo đảm đủ mỗi shard.

### Bài 15 — PVC gần 80% còn retention.size=100% PVC

Chỉ xóa oldest blocks theo size, nhưng WAL và Head tăng đột biến. Có thể disk full không?

**Đáp án:** Có. `retention.size` không quản lý WAL/Head như một quota cứng; cần headroom cho peaks/compaction và theo dõi volume free thật.

### Bài 16 — PVC đã nâng requests nhưng filesystem vẫn nhỏ

CR `volumeClaimTemplate` tăng từ 100Gi lên 200Gi, nhưng Pod nhìn 100Gi.

**Đáp án:** Thay CR template không đồng nghĩa PVC/filesystem tự expand. Kiểm tra CSI/StorageClass expansion policy, từng PVC và hướng dẫn Operator version; thực hiện canary/backup.

### Bài 17 — fsGroup không sửa permission denied

PVC mount thành công nhưng Prometheus vẫn không ghi được.

**Đáp án:** `fsGroup` phụ thuộc CSI `fsGroupPolicy`/NFS/storage ownership; kiểm tra UID/GID và permissions tại backend, không chạy root hay chmod 777 bừa bãi.

### Bài 18 — Đủ CPU/RAM nhưng startup mất 20 phút

Pod đang replay WAL trên volume chậm, metrics self-scrape chưa thấy.

**Đáp án:** Query readiness/startup logs và storage I/O. Self-metrics có thể chưa truy cập được; không fill 0 hoặc chỉ tăng CPU. Cần benchmark replay, cải thiện storage và probe budget.

### Bài 19 — PodDisruptionBudget chặn drain

Một replica NotReady, PDB `minAvailable:1` và chỉ có một Pod Ready; drain node chứa Pod Ready thất bại.

**Đáp án:** Đây là bảo vệ có chủ đích. Khôi phục replica NotReady/PVC trước hoặc có maintenance plan được duyệt; không force delete cả hai.

### Bài 20 — Khi nào nghiệm thu HA?

Hai replicas Ready nhưng ở cùng node; PVC khác nhau và `up=1` trên cả hai. Có được báo node-failure HA PASS?

**Đáp án:** Chưa. Cần quan sát actual placement trên hai nodes/failure domains, test failover, PVC attach/replay, alerts/query còn hoạt động và PDB đúng; Ready/`up` không đủ.

## 20. Checklist nghiệm thu Kubernetes Prometheus

- [ ] Đã phân biệt `requests` với `limits`, CPU throttling với OOM/eviction.
- [ ] Có baseline CPU, memory, series, ingest, queries, rules và remote_write theo **từng replica**.
- [ ] Hai HA replicas có đủ capacity cho **cùng workload**, không giả định chia đôi.
- [ ] Các container/sidecars đều được tính tài nguyên trong rendered Pod.
- [ ] Startup probe đủ ngân sách WAL replay đo thực; liveness không giết replay hợp lệ.
- [ ] `/-/healthy` và `/-/ready` được hiểu đúng; Ready không phải end-to-end SLO.
- [ ] PVC riêng cho mỗi replica; không hai TSDB writers cùng data path.
- [ ] Không dùng `emptyDir` nếu local history phải sống qua Pod recreation.
- [ ] Có sizing WAL/Head/compaction **và headroom**, không chỉ 1–2 bytes/sample blocks.
- [ ] StorageClass, `WaitForFirstConsumer`, CSI attach, PV/node/zone affinity được kiểm tra.
- [ ] Biết `ReadWriteOnce` không đồng nghĩa `ReadWriteOncePod`.
- [ ] UID/GID/`fsGroup` và permissions thực hoạt động trên CSI/volume.
- [ ] PVC resize/backup/restore có runbook theo version; không xóa PVC để chữa Pending.
- [ ] Anti-affinity/`topologySpreadConstraints` selectors khớp Pod labels **thực tế**.
- [ ] Hard node/zone requirements phù hợp số Nodes, Zones, PVC topology và quotas.
- [ ] Đã kiểm tra Pods thực sự ở failure domains theo SLO, không chỉ đọc YAML.
- [ ] PDB bảo vệ Eviction API; không nhầm là bảo vệ node power loss.
- [ ] Với sharding, có bảo vệ ít nhất một replica **mỗi shard**.
- [ ] Có alerts CPU throttling, restarts/OOM, disk low, compaction/rule failures và NotReady.
- [ ] Missing metrics/Pod không bị biến thành “0 = khỏe”.
- [ ] Operator CR và StatefulSet/Pod generated được kiểm tra đúng, tránh sửa pod rồi bị reconcile.
- [ ] Đã có staging canary/failover, rollback, notification path độc lập và owner.
- [ ] Không chạy drain/force delete/WAL deletion trên production chỉ để làm bài.
- [ ] Kết luận `PASS / NEEDS_FIX / INSUFFICIENT_DATA` kèm bằng chứng và test chưa chạy.

## 21. Tài liệu tham khảo chính thức

- [Prometheus Operator — API](https://prometheus-operator.dev/docs/api-reference/api/): `resources`, `maximumStartupDurationSeconds`, `storage`, affinity/spread và replicas.
- [Prometheus Operator — Storage](https://prometheus-operator.dev/docs/platform/storage/): `emptyDir`, PVC templates, permissions và resize.
- [Prometheus Operator — High Availability](https://prometheus-operator.dev/docs/platform/high-availability/): replicas, shards và failure domains.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): Head, WAL, blocks, retention và ước lượng bytes/sample.
- [Prometheus — Management API](https://prometheus.io/docs/prometheus/latest/management_api/): `/-/healthy` và `/-/ready`.
- [Kubernetes — Resource management](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): requests/limits, CPU throttling, memory và eviction.
- [Kubernetes — Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/): startup, readiness và liveness.
- [Kubernetes — PersistentVolumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): PVC/PV, RWO/RWOP và access modes.
- [Kubernetes — Topology spread](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/): `maxSkew`, hard/soft placement.
- [Kubernetes — Pod disruption](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/): giới hạn PDB với voluntary evictions.
- [Kubernetes — Local volumes](https://kubernetes.io/docs/reference/storage/volume-types/): PV node affinity và `WaitForFirstConsumer`.
