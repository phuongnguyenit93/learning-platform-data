# Mô hình triển khai Prometheus và dữ liệu bền vững trong Kubernetes

## 1. Vì sao triển khai Prometheus trên Kubernetes không chỉ là tạo một Pod?

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus thu thập metrics dạng chuỗi thời gian qua scrape và service discovery, xử lý relabeling, chạy PromQL, recording/alerting rules, lưu trữ TSDB và tích hợp Grafana. Khi đưa Prometheus vào Kubernetes, hai yêu cầu quan trọng phải giải quyết cùng lúc:

1. **Điều khiển vòng đời tiến trình:** Pod có thể bị reschedule, rolling update, evict, OOM hoặc mất node; Prometheus vẫn cần identity ổn định, cấu hình đúng, quyền khám phá targets và khả năng khởi động lại.
2. **Điều khiển vòng đời dữ liệu:** TSDB cần filesystem ổn định để ghi WAL, `chunks_head`, blocks và compaction; dữ liệu phải sống qua lần tạo lại Pod theo chính sách retention và disaster recovery rõ ràng.

Một manifest khai báo `replicas: 2` **không tự biến Prometheus thành database có replication đồng bộ**. Hai replicas mặc định lưu **hai TSDB độc lập**, có thể scrape cùng targets và cần thiết kế query dedup/alert dedup riêng.

### Tình huống

Bạn có 200.000 active series, scrape mỗi 15 giây, muốn giữ 30 ngày trên cụm Kubernetes. Đội vận hành muốn nâng cấp image Prometheus không mất lịch sử, chịu được một Pod restart và vẫn truy vấn được khi một node lỗi. Những câu hỏi không thể bỏ qua:

- Dùng **Deployment**, **StatefulSet**, **Prometheus Operator** hay **Agent mode**?
- Dữ liệu nằm ở `emptyDir`, PVC, local PV hay remote backend?
- Mỗi replica có volume riêng hay đang vô tình ghi chung một thư mục TSDB?
- PVC 150 GiB có thật sự đủ cho WAL + head + blocks + compaction?
- Khi node chết, volume có attach sang node/zone khác được không?
- Xóa Helm release/StatefulSet có xóa PVC/PV bên dưới không?
- Backup có nhất quán và đã **thử restore** hay chưa?

### Mục tiêu bài học

Sau bài này, người học có thể thiết kế đường lưu trữ phù hợp, viết mẫu StatefulSet/Prometheus CR, tính dung lượng có dự phòng, xác minh PVC/PV và topology, đặt probes/rollout an toàn, phân biệt HA với backup, monitor storage, xử lý `Pending`/`CrashLoopBackOff`/disk full và thực hành khôi phục có kiểm chứng.

## 2. Kiến trúc tổng thể: metrics đi đâu và ai chịu trách nhiệm?

```mermaid
flowchart LR
    E["Ứng dụng / Exporters"] -->|"/metrics scrape"| P["Prometheus Pod<br/>server mode"]
    SD["Kubernetes API<br/>Pods / Services / Endpoints"] -->|"Service discovery"| P
    P -->|"Ghi WAL + blocks"| V["PVC riêng theo Pod"]
    V --> PV["PV / CSI / Disk"]
    P -->|"PromQL API"| G["Grafana"]
    P -->|"Alerting rules"| AM["Alertmanager"]
    P -->|"Remote Write (tùy chọn)"| R["Long-term backend"]
    R --> RG["Global query/ruler"]
```

**Phân biệt hai luồng:** Exporter → Prometheus là **scrape/pull**; Prometheus → remote backend thường là **remote write/push**. PVC là kho TSDB **của tiến trình Prometheus ở node/pod**, không phải nơi tất cả exporters cùng ghi.

### Các tầng trách nhiệm

| Thành phần | Chức năng | Điều không bảo đảm |
| --- | --- | --- |
| Prometheus server | Scrape, TSDB, query, rules | Không tự replicate TSDB giữa replicas |
| StatefulSet | Identity và volume gắn với từng Pod ordinal | Không bảo đảm storage bền vững nếu dùng `emptyDir` |
| PVC | Yêu cầu dung lượng/access mode/class | Không tự sao lưu dữ liệu |
| PV/CSI | Cung cấp volume và lifecycle attach | Không tự tránh mất toàn bộ dữ liệu khi disk/zone lỗi |
| Prometheus Operator | Reconcile CR thành workloads/config | Không tự tạo PVC nếu không khai báo storage |
| Thanos/Mimir/Cortex/remote backend | Lưu trữ/query tập trung tùy kiến trúc | Cần cấu hình HA/retention/dedup riêng |
| Alertmanager | Route/dedup/group notifications | Không thay HA của Prometheus TSDB |

## 3. Chọn mô hình triển khai theo nhu cầu

| Mô hình | Điểm mạnh | Hạn chế | Khi nào hợp lý? |
| --- | --- | --- | --- |
| **Deployment + `emptyDir`** | Nhanh, tiện thử | Pod bị thay có thể mất local TSDB | Lab hoặc dữ liệu không cần giữ |
| **Deployment một replica + PVC** | Đơn giản, có thể persist qua restart | Rollout/attach dễ kẹt; identity không tối ưu cho nhiều replicas | PoC nhỏ có chủ đích |
| **StatefulSet + `volumeClaimTemplates`** | Pod identity ổn định, PVC riêng cho từng ordinal | Phải tự quản lý config, rules, jobs, backup và upgrades | Triển khai thủ công có kinh nghiệm |
| **Prometheus Operator + `Prometheus` CR** | Quản lý StatefulSet, monitors, rules, reconciliation | Phải hiểu CRDs/version và các defaults | Đa số môi trường Kubernetes vận hành lâu dài |
| **Helm kube-prometheus-stack** | Bộ stack Operator/Prometheus/Alertmanager/Grafana tùy chart | Values khác với Prometheus YAML, chart upgrades phức tạp | Triển khai chuẩn hóa qua GitOps/Helm |
| **Prometheus Agent + WAL + Remote Write** | Scrape/forward nhẹ hơn, không giữ queryable TSDB local | Không có local PromQL/recording/alerting rules | Edge clusters thu thập, trung tâm xử lý |

**Hướng lựa chọn:** Nếu cần local query/alerts và retention có ý nghĩa, chọn **Prometheus server mode với PVC**; khi dùng Operator, khai báo `spec.storage.volumeClaimTemplate`. Nếu chỉ scrape-forward, cân nhắc Agent với **WAL riêng** nhưng không gọi nó là local database có retention 30 ngày.

## 4. Deployment, StatefulSet và identity của TSDB

**Deployment** được thiết kế cho workloads có Pod identity thay thế được. Nếu một replica Prometheus trong Deployment dùng `emptyDir`, khi Pod bị xóa/di chuyển dữ liệu trong volume này biến mất. Nếu dùng chung một PVC `ReadWriteOnce` cho nhiều replicas, vẫn không bảo đảm mỗi replica có TSDB độc lập.

**StatefulSet** cung cấp Pod identity theo ordinal:

```text
prometheus-0 --> PVC metrics-prometheus-0 --> PV/disk A
prometheus-1 --> PVC metrics-prometheus-1 --> PV/disk B
```

Khi `prometheus-0` được reschedule, Kubernetes cố gắng gắn lại **đúng PVC của ordinal 0**; nó không lấy data từ PVC của ordinal 1.

### Vì sao không cho hai process ghi chung TSDB?

TSDB được thiết kế với **single writer**, WAL và file locking. Hai Prometheus processes ghi cùng `--storage.tsdb.path` có thể gây lỗi lock, ghi file không nhất quán hoặc hỏng dữ liệu. Không bỏ lock bằng `--storage.tsdb.no-lockfile` để “sửa” lỗi mount chung.

### Headless Service

Một StatefulSet tự quản lý thường cần một **headless Service** phục vụ stable network identity và `serviceName` tương ứng. Đây là phần Kubernetes identity, khác với Service dùng làm frontend load balancing cho Prometheus HTTP API.

## 5. PVC, PV, StorageClass và CSI là gì?

```mermaid
flowchart TD
    S["StatefulSet volumeClaimTemplate<br/>hoặc Operator storage spec"] --> C["PersistentVolumeClaim (PVC)<br/>namespace scoped"]
    C --> SC["StorageClass<br/>provisioner + reclaim + binding"]
    SC --> CSI["CSI driver / PV controller"]
    CSI --> P["PersistentVolume (PV)<br/>cluster scoped"]
    P --> B["Cloud block disk / local volume"]
    C --> M["Mount tại /prometheus"]
    M --> TSDB["WAL + chunks_head + blocks"]
```

- **PVC:** yêu cầu storage, ví dụ 150Gi, access mode `ReadWriteOnce`, storage class `fast-block`.
- **PV:** tài nguyên volume được bind với PVC; có capacity, node affinity và reclaim policy.
- **StorageClass:** policy provisioner/volumeBindingMode/allowVolumeExpansion; một class name trong ví dụ phải tồn tại ở cluster thật.
- **CSI driver:** plugin lưu trữ triển khai attach/mount/resize/snapshot theo khả năng storage provider.

**PVC `Bound` không chứng minh volume thực tế đủ IOPS hoặc đã có backup.** Nó chỉ nói claim đã gắn với một PV thích hợp.

## 6. Lựa chọn volume: block SSD, local disk, mạng hay `emptyDir`?

| Loại | Độ bền qua Pod recreate | Độ trễ/I/O | Rủi ro |
| --- | --- | --- | --- |
| `emptyDir` (node disk) | **Không** bảo toàn khi Pod bị xóa | Có thể nhanh | Pod reschedule mất data |
| PVC trên cloud SSD block | Thường **có**, trong phạm vi provider/AZ | Thường tốt | Attach delays, zone-bound, quotas |
| Local PersistentVolume SSD | **Có nếu node còn và volume được giữ** | Thường rất tốt | Node mất => có thể mất data |
| Network RWX filesystem | Có thể tồn tại độc lập node | Phụ thuộc network/semantics | TSDB có thể không được hỗ trợ |
| Remote long-term backend | Backend tự quản lý redundancy | Query/ingest path khác | Chi phí/sự cố mạng, không thay local WAL |

**Prometheus chính thức cảnh báo TSDB local không hỗ trợ NFS (kể cả AWS EFS) và các filesystem không bảo đảm POSIX semantics cần thiết.** Dù Kubernetes có PVC ReadWriteMany trỏ đến NFS/EFS, không coi điều đó là lựa chọn an toàn cho `--storage.tsdb.path`. Ưu tiên block SSD hoặc local filesystem phù hợp, đo fsync latency/IOPS thực tế. Xem [Prometheus Storage](https://prometheus.io/docs/prometheus/latest/storage/).

## 7. Access modes: `ReadWriteOnce` không có nghĩa “một Pod duy nhất”

| Access mode | Nghĩa chính | Cạm bẫy |
| --- | --- | --- |
| `ReadWriteOnce` (RWO) | Một **node** được mount read-write | Nhiều Pods cùng node có thể cùng access volume |
| `ReadWriteOncePod` (RWOP) | Chỉ **một Pod** được mount read-write với CSI hỗ trợ | Phụ thuộc driver và Kubernetes version |
| `ReadOnlyMany` (ROX) | Nhiều nodes read-only | Không phù hợp TSDB writer |
| `ReadWriteMany` (RWX) | Nhiều nodes read-write | Không cho phép nhiều Prometheus ghi chung TSDB |

**RWOP** là lựa chọn chặt hơn cho **mỗi TSDB chỉ một writer**, nếu CSI driver hỗ trợ. Tuy nhiên RWOP cũng **không làm storage có replication**. Một Pod mất node có thể phải đợi CSI detach/reattach trước khi mount lại.

### Không dùng shared PVC cho HA

```yaml
# Chỉ minh họa anti-pattern:
replicas: 2
volumes:
  - name: tsdb
    persistentVolumeClaim:
      claimName: one-shared-prometheus-pvc
```

Không triển khai mẫu trên. Với HA, cần **hai PVCs riêng** hoặc thiết kế replication/query layer có kiểm soát.

## 8. Mô hình storage theo vòng đời Pod, PVC và PV

```text
Pod restart trong cùng Pod                 -> volume giữ data
Pod bị StatefulSet controller tạo lại      -> ordinal PVC thường được mount lại
StatefulSet scale down / delete            -> PVC thường được giữ mặc định,
                                              nhưng phụ thuộc retention policy
PVC bị xóa                                 -> PV xử lý theo reclaim policy
PV reclaimPolicy=Delete                    -> disk backend có thể bị xóa
PV reclaimPolicy=Retain                    -> PV/disk giữ lại, cần thao tác quản trị
Node/AZ mất vĩnh viễn                      -> PV có thể không truy cập/khôi phục được
```

**Hai loại retention policy hoàn toàn khác nhau:**

1. `StatefulSet.spec.persistentVolumeClaimRetentionPolicy.whenDeleted/whenScaled`: liệu StatefulSet controller có **xóa PVC** khi workload bị xóa/scale down hay không.
2. `PV.spec.persistentVolumeReclaimPolicy` hoặc default từ StorageClass: điều gì xảy ra với **PV/backing disk** khi claim bị giải phóng.

Chế độ mặc định thường là **giữ PVC khi xóa/scale down StatefulSet**, nhưng Kubernetes hiện có tùy chọn `Delete`. Đồng thời, StorageClass có thể mặc định `reclaimPolicy: Delete`. **Phải xem cả hai**, không suy “xóa Pod không mất dữ liệu ⇒ xóa PVC cũng an toàn”.

## 9. `volumeBindingMode` và topology của disk theo availability zone

Một block disk ở zone A không phải lúc nào gắn được Pod ở zone B. Nếu StorageClass dùng `Immediate`, PVC có thể được provision trước khi scheduler chọn node, tạo xung đột zone. `WaitForFirstConsumer` trì hoãn bind/provision cho đến khi biết vị trí Pod.

```yaml
# StorageClass minh họa, không áp dụng nếu cluster chưa có CSI driver tương ứng.
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: fast-block
provisioner: csi.storage.example.invalid
volumeBindingMode: WaitForFirstConsumer
reclaimPolicy: Retain
allowVolumeExpansion: true
parameters:
  tier: ssd
```

Tên provisioner/parameter là **placeholder**, phải thay theo CSI driver thực. Không apply manifest này vào cluster thật chỉ vì đúng YAML. Kubernetes giới thiệu [StorageClass binding modes](https://kubernetes.io/docs/concepts/storage/storage-classes/).

### Tác động của scheduler

1. Pod `prometheus-0` cần PVC `metrics-prometheus-0`.
2. Scheduler chọn node đáp ứng CPU/memory, node affinity, taints/tolerations, zone và volume constraints.
3. CSI provision/bind disk tương thích topology của Pod.
4. Kubelet attach/mount disk, Pod mới có thể start TSDB.

Nếu node zone A down, Pod có thể **Pending ở zone B** vì volume không thể attach cross-zone. Đây là giới hạn topology storage, **không phải Prometheus lỗi**.

## 10. TSDB trong PVC chứa những gì?

```text
/prometheus/                       # --storage.tsdb.path
├── wal/                            # WAL segments và checkpoints
├── chunks_head/                    # memory-mapped head chunks
├── 01XXXXXXXXXXXX.../              # block TSDB (ULID)
│   ├── chunks/
│   ├── index
│   ├── meta.json
│   └── tombstones
├── 01YYYYYYYYYYYY.../
└── lock
```

- **Head:** dữ liệu đang được ingest, phần ở RAM và chunks mmapped.
- **WAL:** bảo vệ data chưa compact; khi crash Prometheus có thể replay.
- **TSDB blocks:** dữ liệu đã compact, chứa chunks/index/metadata.
- **Compaction:** viết block mới rồi xóa source blocks cũ sau khi hoàn tất, tạo **temporary disk amplification**.
- **Tombstones:** đánh dấu xóa dữ liệu; không có nghĩa bytes được giải phóng ngay.

Theo tài liệu Prometheus, WAL lưu theo segments 128 MB, tối thiểu khoảng ba segments, và head thường đi qua block khoảng 2 giờ trước compaction. Đây là **giá trị kiến trúc tham khảo**, không phải lý do cấp PVC chỉ vài trăm MB cho production.

## 11. TSDB không tự nhân bản trong HA

```mermaid
flowchart LR
    A["Targets /metrics"] --> P0["Prometheus replica 0"]
    A --> P1["Prometheus replica 1"]
    P0 --> V0["PVC-0 / TSDB-0"]
    P1 --> V1["PVC-1 / TSDB-1"]
    P0 --> Q["Global query / Thanos / backend"]
    P1 --> Q
    Q --> G["Grafana"]
```

Hai replicas có thể scrape cùng targets để chống mất dữ liệu khi một Prometheus down. Nhưng:

- TSDB-0 và TSDB-1 khác nhau, không replicate WAL/blocks cho nhau.
- Cùng một target có thể cho samples hơi khác thời gian scrape.
- Nếu query cả hai mà không dedup có thể **double count**.
- Nếu đưa cả hai qua remote write, backend phải hiểu replica identity/dedup.
- Khi node 0 chết, replica 1 vẫn có data **của riêng nó**, không chứng minh PVC-0 có thể phục hồi.

**HA ≠ backup ≠ data durability.** Để đủ bền phải thiết kế lưu trữ, backup/remote retention, và thử failover.

## 12. Mô hình triển khai phổ biến: từ lab tới production

**A. Lab:** một Prometheus trong Pod/Deployment + `emptyDir`, retention ngắn, không page production.

**B. Production một replica:** Prometheus Operator CR hoặc StatefulSet + PVC block SSD, dự phòng disk, backup/remote storage và runbook restart. Có **khoảng gián đoạn** nếu node/PVC không attach được.

**C. Production HA hai replicas:** Operator/StatefulSet 2 Pods, mỗi Pod PVC riêng, anti-affinity, hai nguồn scrape; query dedup/ruler/Alertmanager phù hợp và bảo vệ khi một replica down.

**D. Edge Agent:** scrape và Remote Write qua WAL tạm thời, không dùng queryable TSDB 30 ngày ở edge. Receiver trung tâm chịu retention/alerts.

**E. Global dài hạn:** query/store backend như Thanos/Mimir/Cortex theo khả năng đã triển khai, hoặc remote write backend được quản trị. Chỉ thêm sidecar/remote write sau khi xác định data lifecycle và dedup.

Không có một manifest duy nhất đáp ứng đồng thời **tiết kiệm chi phí, zero-downtime, 30 ngày tại chỗ và disaster recovery qua region**. Chọn tradeoff theo RPO/RTO/SLO.

## 13. StatefulSet tự quản lý: ví dụ minh họa có PVC riêng

Ví dụ dưới đây gồm **ConfigMap, headless Service, Service đọc HTTP và StatefulSet một replica**, dành cho namespace `monitoring` đã tồn tại. StorageClass `fast-block` và image tag `YOUR_PINNED_VERSION` là **placeholder** phải thay theo cluster. Mẫu không triển khai sẵn RBAC discovery, TLS/Ingress, backup hay production alerts.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: prometheus-server-config
  namespace: monitoring
data:
  prometheus.yml: |
    global:
      scrape_interval: 15s
      evaluation_interval: 30s
      external_labels:
        cluster: lab-k8s
    scrape_configs:
      - job_name: prometheus-self
        static_configs:
          - targets: ["127.0.0.1:9090"]
---
apiVersion: v1
kind: Service
metadata:
  name: prometheus-headless
  namespace: monitoring
spec:
  clusterIP: None
  selector:
    app: prometheus-server
  ports:
    - name: http
      port: 9090
      targetPort: http
---
apiVersion: v1
kind: Service
metadata:
  name: prometheus-query
  namespace: monitoring
spec:
  type: ClusterIP
  selector:
    app: prometheus-server
  ports:
    - name: http
      port: 9090
      targetPort: http
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: prometheus-server
  namespace: monitoring
spec:
  serviceName: prometheus-headless
  replicas: 1
  selector:
    matchLabels:
      app: prometheus-server
  template:
    metadata:
      labels:
        app: prometheus-server
    spec:
      terminationGracePeriodSeconds: 120
      containers:
        - name: prometheus
          image: prom/prometheus:YOUR_PINNED_VERSION
          args:
            - --config.file=/etc/prometheus/prometheus.yml
            - --storage.tsdb.path=/prometheus
            - --web.listen-address=0.0.0.0:9090
          ports:
            - name: http
              containerPort: 9090
          resources:
            requests:
              cpu: "500m"
              memory: 2Gi
            limits:
              memory: 4Gi
          startupProbe:
            httpGet:
              path: /-/ready
              port: http
            periodSeconds: 10
            failureThreshold: 60
          readinessProbe:
            httpGet:
              path: /-/ready
              port: http
            periodSeconds: 10
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /-/healthy
              port: http
            periodSeconds: 20
            failureThreshold: 6
          volumeMounts:
            - name: config
              mountPath: /etc/prometheus
              readOnly: true
            - name: metrics
              mountPath: /prometheus
      volumes:
        - name: config
          configMap:
            name: prometheus-server-config
  volumeClaimTemplates:
    - metadata:
        name: metrics
      spec:
        accessModes: ["ReadWriteOnce"]
        storageClassName: fast-block
        resources:
          requests:
            storage: 150Gi
```

**Đây là ví dụ để học, không phải production manifest hoàn chỉnh.** Nó cần namespace và StorageClass có thật, image version đã kiểm thử, ServiceAccount/RBAC cho SD khi thêm jobs, network policies, resources được đo theo cardinality, pod security context/volume permissions đúng driver, chống downtime và kế hoạch backup. `memory: 4Gi` có thể **không đủ** cho 200.000 active series và queries lớn; phải benchmark.

### Vì sao tên claim là `metrics`?

StatefulSet tạo PVC theo mẫu gần dạng:

```text
metrics-prometheus-server-0
```

và mount nó vào `/prometheus` cho Pod `prometheus-server-0`. Pod ordinal 1 (nếu scale) có claim **khác**. Không cần và không nên gắn cả hai Pods vào `metrics-prometheus-server-0`.

## 14. Đọc manifest đúng: mỗi phần quyết định điều gì?

| Trường | Ý nghĩa vận hành |
| --- | --- |
| `spec.serviceName` | Liên kết StatefulSet với headless Service identity |
| `selector.matchLabels` | Phải match labels của Pod template |
| `replicas: 1` | Một Pod; không có HA |
| `volumeClaimTemplates` | Tạo PVC riêng cho mỗi Pod ordinal |
| `storageClassName` | Chọn CSI/provisioner policy |
| `resources.requests` | Scheduler dành tài nguyên để đặt Pod |
| `resources.limits.memory` | Container có thể OOM nếu vượt giới hạn |
| `terminationGracePeriodSeconds` | Thời gian cho tiến trình shutdown sạch |
| `startupProbe` | Cho phép TSDB WAL replay trước khi liveness bắt đầu |
| `readinessProbe` | Chỉ chuyển traffic khi Prometheus sẵn sàng |
| `livenessProbe` | Phát hiện process không còn khỏe; không dùng như watchdog của remote receiver |
| `--storage.tsdb.path` | Bắt buộc khớp đường mount volume |

**Lưu ý:** Kubernetes Services trỏ vào Pod qua label selector, không làm query dedup khi có nhiều replicas. Nếu tăng `replicas` lên 2, Service `prometheus-query` có thể load balance request tới **một trong hai TSDB độc lập**, khiến kết quả giữa các lần gọi khác nhau khi data chưa đồng bộ. Để có global query nhất quán cần query aggregation/dedup layer hoặc đường truy cập có chủ đích.

## 15. Operator: cấu hình Prometheus CR thay vì tự sửa StatefulSet

Khi **Prometheus Operator** đã cài và CRD tồn tại:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: metrics-platform
  namespace: monitoring
spec:
  replicas: 2
  serviceAccountName: prometheus-platform
  scrapeInterval: 15s
  evaluationInterval: 30s
  retention: 30d
  retentionSize: 90GB
  externalLabels:
    cluster: production-hcm
  storage:
    volumeClaimTemplate:
      spec:
        storageClassName: fast-block
        accessModes: ["ReadWriteOnce"]
        resources:
          requests:
            storage: 150Gi
  resources:
    requests:
      cpu: "1"
      memory: 4Gi
    limits:
      memory: 8Gi
```

**Chỉ minh họa field được Operator hỗ trợ trong các phiên bản phổ biến**; kiểm tra schema `kubectl explain prometheus.spec.storage` và [Prometheus Operator API reference](https://prometheus-operator.dev/docs/api-reference/api/). CR riêng có thể cần labels/selectors để chọn `ServiceMonitor`/`PodMonitor`/`PrometheusRule`. Không đặt rỗng/null selectors tùy tiện vì ý nghĩa chọn resources có thể thay đổi theo CRD/version.

### Tại sao `replicas: 2` cần 2 PVC?

Operator tạo StatefulSet có hai Pod và **hai PVCs riêng**, mỗi replica có `storage.tsdb.path` của nó. Nếu mỗi PVC 150Gi, chỉ riêng requested storage là **300Gi** (chưa tính snapshots, backend copies và overhead).

### Mặc định khi không khai báo `storage`

Tài liệu Operator cho biết **nếu không cấu hình persistent storage**, Pod có thể dùng `emptyDir` mặc định. Lúc Pod được tạo lại do rolling update/eviction, dữ liệu cục bộ có nguy cơ mất. **Cài Operator/Helm thành công không tự bảo đảm TSDB được persist.** Xem [Prometheus Operator — Storage](https://prometheus-operator.dev/docs/platform/storage/).

## 16. Helm kube-prometheus-stack: hai lớp cấu hình khác nhau

Ở **kube-prometheus-stack**, phần values dành cho Prometheus Operator CR thường có cấu trúc:

```yaml
# values.yaml dành cho chart kube-prometheus-stack (minh họa).
prometheus:
  prometheusSpec:
    replicas: 2
    retention: 30d
    retentionSize: 90GB
    storageSpec:
      volumeClaimTemplate:
        spec:
          storageClassName: fast-block
          accessModes: ["ReadWriteOnce"]
          resources:
            requests:
              storage: 150Gi
```

Đối chiếu:

```text
Helm values:
  prometheus.prometheusSpec.storageSpec.volumeClaimTemplate

Prometheus Operator CR:
  spec.storage.volumeClaimTemplate

Kubernetes StatefulSet:
  spec.volumeClaimTemplates
```

**Ba đường dẫn không thể dùng thay nhau.** Chart khác, release khác hoặc Operator version khác có thể dùng values khác. Luôn đọc `helm show values <chart-version>` và `helm template` trên **chính chart version đã pin** trước khi nâng cấp. Không sửa StatefulSet do Operator quản lý bằng `kubectl edit` như source-of-truth lâu dài; reconciler có thể ghi đè.

### Cảnh báo khi gỡ Helm release

Xóa Helm release có thể xóa CR/StatefulSet tùy release ownership, nhưng **PVC có thể được giữ hoặc xóa** theo policies/version/custom hooks. Đừng giả định “helm uninstall” là an toàn cho dữ liệu. Kiểm tra PVC retention policy, PV reclaim policy và backup **trước** khi chạy bất kỳ thao tác xóa nào.

## 17. Kubernetes ServiceMonitor và PodMonitor chọn ai để scrape?

Prometheus Operator có CRDs như `ServiceMonitor`, `PodMonitor` và `ScrapeConfig` nhằm tạo scrape jobs động, không cần tự viết mọi `kubernetes_sd_configs` trong ConfigMap. Ví dụ đơn giản:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: demo-api
  namespace: monitoring
  labels:
    monitoring: platform
spec:
  namespaceSelector:
    matchNames: ["apps"]
  selector:
    matchLabels:
      app: demo-api
  endpoints:
    - port: metrics
      path: /metrics
      interval: 15s
```

Ở namespace `apps` phải tồn tại **Service** mang label `app: demo-api` và **port name `metrics`**. Prometheus CR cũng phải có `serviceMonitorSelector`/namespace selector phù hợp. Nếu CR chưa chọn ServiceMonitor này, apply ServiceMonitor **không tự làm Prometheus scrape nó**.

### Vì sao ServiceMonitor khác metrics Service?

`ServiceMonitor` chọn Kubernetes **Service** để sinh target discovery/scrape. Nó không thay thế Service expose ứng dụng. `PodMonitor` chọn Pods theo schema tương ứng. Một selector sai hoặc namespace không được phép có thể khiến `Targets` rỗng dù ứng dụng và exporter vẫn hoạt động.

## 18. RBAC, ServiceAccount và mạng cho Kubernetes SD

Prometheus dùng Kubernetes SD để tìm Pods, Services, Endpoints/EndpointSlices và Nodes tùy jobs; cần RBAC **list/watch/get các resources được dùng**, không phải `cluster-admin`.

```yaml
# Ví dụ Role giới hạn namespace apps cho Pod discovery.
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: prometheus-discover-pods
  namespace: apps
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
```

Đây **chỉ là Role**, phải có RoleBinding cho ServiceAccount của Prometheus, và những jobs scrape Services/EndpointSlices/Nodes cần permissions khác phù hợp. Operator có thể tạo Role/ClusterRole từ chart; review quyền thực thay vì copy Role này làm đủ cho mọi mục tiêu.

### Hai đường network riêng

- **Prometheus → Kubernetes API server** để discovery.
- **Prometheus → exporter metrics port** để scrape.

Thêm một đường nữa nếu dùng remote write/Thanos: **Prometheus → remote receiver/object storage**. NetworkPolicy hoặc egress firewall có thể khiến SD thành công nhưng scrape thất bại, hoặc scrape thành công nhưng remote write backlog.

## 19. Resource requests/limits phải theo workload TSDB

Không đo nhu cầu Prometheus chỉ bằng số nodes. Chi phí phụ thuộc:

- **Active series cardinality** và label churn.
- **Samples/s** (số series ÷ scrape interval + recording rules).
- Số targets và response sizes.
- Số concurrent PromQL queries và range query lengths.
- Recording/alerting rules, native histograms, exemplars và index/chunk pressure.
- WAL replay, compaction, remote write caches/batches.

### Mẫu SLO cấp Pod

| Tài nguyên | Đặt theo | Nếu thiếu |
| --- | --- | --- |
| CPU requests | Scrape/query/evaluation baseline + bursts | Schedule được nhưng chậm rule/scrape |
| Memory requests | TSDB head/index + query concurrency | Node memory pressure, eviction |
| Memory limits | Head/query peak và OOM budget | `OOMKilled`, WAL replay kéo dài |
| PVC size | Blocks + WAL/head + compaction + growth | Disk full, write failures |
| IOPS/throughput | WAL fsync, head mmaps, block compaction, queries | High IO wait, missed scrape/rules |

**Memory limit quá thấp có thể phá hủy availability dù PVC còn nhiều dung lượng.** Một lần OOM không nhất thiết làm mất samples đã ghi WAL, nhưng restart/replay sẽ gây gián đoạn và có thể lặp vô hạn nếu memory vẫn thiếu.

## 20. Probes: tránh restart loop trong lúc WAL replay

Khi Prometheus start lại, nó có thể phải replay WAL và load TSDB head/index trước khi sẵn sàng query. Với PVC lớn hoặc disk chậm, quá trình này có thể lâu.

- **Startup probe:** cho phép khởi động/replay trong một ngân sách riêng.
- **Readiness probe** `/-/ready`: chỉ route traffic khi sẵn sàng.
- **Liveness probe** `/-/healthy`: kiểm tra process health, tránh kill quá sớm.
- **terminationGracePeriodSeconds:** cho process shutdown sạch trước khi Pod bị terminate.

```yaml
startupProbe:
  httpGet:
    path: /-/ready
    port: http
  periodSeconds: 10
  failureThreshold: 60
readinessProbe:
  httpGet:
    path: /-/ready
    port: http
  periodSeconds: 10
livenessProbe:
  httpGet:
    path: /-/healthy
    port: http
  periodSeconds: 20
terminationGracePeriodSeconds: 120
```

**Các thông số là minh họa**, cần benchmark recovery thực. Không lấy `/-/ready=200` làm bằng chứng mọi scrape target UP hoặc remote backend đã nhận dữ liệu. Nếu startup probe giết Pod mỗi vài phút trước khi replay xong, vòng `CrashLoopBackOff` có thể tự kéo dài outage.

## 21. Rollout StatefulSet có ảnh hưởng thế nào tới dữ liệu?

```text
Thay image/tag/config
 -> Controller tạo lại Pod theo update strategy
 -> CSI detach/attach/mount PVC cũ
 -> Prometheus replay WAL + open blocks
 -> Readiness -> quay lại nhận query/scrape
```

**StatefulSet bảo toàn PVC**, nhưng **không bảo đảm zero downtime** cho một replica. Nếu một Pod cần mấy phút để attach và replay, local query sẽ gián đoạn trong khoảng đó.

### Khi có hai replicas

Nên đánh giá:

1. Đặt replicas khác nodes/zones khi storage topology cho phép.
2. Theo dõi availability của từng Pod trước khi update Pod tiếp theo.
3. Tách một Service cho nội bộ/management và query layer biết HA để tránh fanout sai.
4. Alertmanager/Prometheus alerting rules có logic dedup/`external_labels` phù hợp.
5. Kiểm tra PVC attach ở zone trước khi Drain node.

**PDB/anti-affinity giúp giảm rủi ro do eviction có chủ đích**, nhưng không ngăn node crash, storage outage hay lỗi control plane.

## 22. PodDisruptionBudget và anti-affinity không thay thế backup

Ví dụ trong kiến trúc HA hai replicas:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: prometheus-ha-pdb
  namespace: monitoring
spec:
  minAvailable: 1
  selector:
    matchLabels:
      app: prometheus-server
```

PDB này chỉ có ý nghĩa khi selector thực sự match Prometheus Pods và workload có đủ replicas. Nó điều chỉnh **voluntary disruptions** qua eviction API, không chặn node failure. Khi dùng Operator/Helm, labels/selector phải theo resources thật; không copy `app: prometheus-server` rồi chắc chắn match CR-generated Pods.

### Anti-affinity

```yaml
affinity:
  podAntiAffinity:
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 100
        podAffinityTerm:
          topologyKey: kubernetes.io/hostname
          labelSelector:
            matchLabels:
              app: prometheus-server
```

`preferred` chỉ là **ưu tiên**, không phải bảo đảm phân tách. Với `requiredDuringSchedulingIgnoredDuringExecution`, có thể khiến Pod Pending nếu cluster nhỏ hoặc PV zone không đáp ứng. Phải cân bằng scheduling availability và yêu cầu tách failure domain.

## 23. Quản lý config/rules bằng source-of-truth, không sửa file data

Trong Kubernetes:

- `prometheus.yml`, recording rules, alerting rules thường đến từ ConfigMap/Secret/Operator reconciliation.
- `/prometheus` là **TSDB data path** trên PVC.
- `/etc/prometheus/...` là nơi mount cấu hình, **không trộn với WAL/blocks**.

ConfigMap thay đổi trên API không đồng nghĩa Prometheus lập tức nạp cấu hình. Cần reload theo controller/config reloader hoặc cơ chế hỗ trợ. Với server có lifecycle HTTP, `POST /-/reload` chỉ hoạt động khi bật flag thích hợp; **đừng mở public endpoint quản trị chỉ để tiện reload**.

### Validation

```bash
promtool check config ./prometheus.yml
promtool check rules ./api.rules.yml
```

Những lệnh này kiểm tra cú pháp và nhiều trường hợp sai schema/PromQL, **không kiểm chứng** ServiceMonitor được chọn, Prometheus có quyền scrape hay TSDB đủ dung lượng. Một thay đổi config cần staging/readback/runtime verification.

## 24. SecurityContext và quyền ghi volume

Container Prometheus có thể chạy dưới non-root UID/GID; nhiều PVCs tạo thư mục root-owned. Dấu hiệu thường gặp:

```text
open /prometheus/lock: permission denied
mkdir /prometheus/wal: permission denied
```

Trong Prometheus Operator, có thể cấu hình:

```yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 65534
    fsGroup: 65534
```

**UID 65534 là ví dụ tương ứng với một số Prometheus images**, không phải contract cho mọi image/version. `fsGroup` chỉ có tác dụng nếu CSI driver/volume hỗ trợ ownership changes; một số storage drivers không đổi ownership như mong đợi.

Không giải quyết bằng `chmod -R 777` hoặc cho container chạy root vĩnh viễn. Chọn quyền filesystem, CSI `fsGroupPolicy` và security context dựa trên image/driver thực, giữ least privilege.

## 25. Network và bảo vệ Prometheus HTTP API

Prometheus web/API có thể lộ label values, target topology, query endpoints và — nếu bật — các API quản trị. Trong môi trường nhiều teams:

1. Dùng ClusterIP/Ingress có TLS/auth khi cần truy cập từ bên ngoài.
2. Giới hạn network policies: Grafana → query service; Prometheus → K8s API/targets; remote write → receiver.
3. Không expose trực tiếp `/-/reload`, `/-/quit` hoặc TSDB admin APIs lên public Internet.
4. Mount secrets ở path riêng và tránh in token vào ConfigMap/logs.
5. Nếu multi-tenant, cần giải pháp backend/quyền query phân tách; label `tenant` đơn thuần không là ACL.
6. Cân nhắc resource limits/query limits để tránh một dashboard query làm OOM toàn bộ server.

**Lưu giữ dữ liệu trên PVC không đồng nghĩa dữ liệu được mã hóa**. Encryption at rest là đặc tính của storage provider/CSI hoặc lớp mã hóa phù hợp, cần kiểm chứng chính sách.

## 26. Mô hình dung lượng: samples/s × retention × bytes/sample

Theo tài liệu Prometheus Storage, dữ liệu blocks nén của nhiều workload thường vào khoảng **1–2 byte/sample** (ước lượng tổng quát, không là cam kết). Công thức bước đầu:

\[
S_{\mathrm{blocks,bytes}}\approx
\mathrm{retentionSeconds}\times
\mathrm{ingestedSamplesPerSecond}\times
\mathrm{bytesPerSample}.
\]

Nếu có `N` active series, mỗi series tạo một sample mỗi `T` giây:

\[
R_{\mathrm{samples/s}}\approx\frac{N}{T}.
\]

**Không lấy mọi series/targets làm đồng nhất:** một exporter có thể có histograms nhiều buckets, target scrape fail, metric relabel drop samples, recording rules sinh thêm data và series churn.

### Ví dụ 200.000 series / 15s / 30 ngày

```text
N_active                  = 200.000 series
scrape interval           = 15s
retention                 = 30d = 2.592.000s
ước tính compressed block = 1,5 B/sample (giả định)

R = 200.000 / 15 = 13.333,33 samples/s
samples 30d = 13.333,33 × 2.592.000
            = 34.560.000.000 samples
blocks = 34.560.000.000 × 1,5
       = 51.840.000.000 bytes
       ≈ 48,28 GiB
```

**48,28 GiB chỉ là phần compressed blocks ước tính, không phải PVC size cần thiết.** Cần cộng index, WAL, `chunks_head`, snapshots, temporary compaction, cardinality growth và filesystem overhead theo số đo thực.

## 27. Dự phòng WAL, head và compaction khác hẳn block estimate

Prometheus ingest samples vào head, ghi WAL để phục hồi và compact thành TSDB blocks. Trong quá trình compaction, **các block nguồn và block kết quả có thể cùng tồn tại** cho đến khi hoàn tất và cleanup.

### Cách lập ngân sách có căn cứ

| Thành phần | Cần dự phòng vì | Cách đo |
| --- | --- | --- |
| TSDB blocks | Retention và active ingest | `prometheus_tsdb_storage_blocks_bytes` |
| WAL/checkpoints | Crash recovery và peak ingestion | `prometheus_tsdb_wal_storage_size_bytes` |
| Head mmap chunks | Head giữ samples hiện tại | `prometheus_tsdb_head_chunks_storage_size_bytes` |
| Compaction temporary | Có lúc block nguồn + đích đồng thời | Disk trend/compaction metrics |
| Growth/cardinality | Deploy mới thêm series, histograms | `prometheus_tsdb_head_series` và samples rate |
| Backups/snapshots local | Snapshot nằm trong data dir nếu chưa offload | Directory size, offsite copy |
| OS/fs/CSI overhead | Metadata filesystem, reserved blocks | Kubelet filesystem stats |

**Tránh đếm trùng một phần:** self-metrics có thể phản ánh các thành phần cùng thuộc một aggregate disk usage. Khi tính tổng sizing, dùng measured filesystem usage và samples rate trend để kiểm chứng bảng dự phòng.

### Cảnh báo 2 giờ

WAL và head disk usage có thể tăng/giảm theo các chu kỳ **khoảng 2 giờ**, trong khi compaction dài hạn tạo temporary spikes khác. Đừng chọn PVC theo một ảnh chụp disk usage vào giờ thấp điểm hoặc chỉ một lần check `df -h`.

## 28. Sizing PVC 150 GiB: có đủ cho kịch bản minh họa không?

Tiếp tục ví dụ mục 26, giả định **để tính**, không phải metric đo production:

| Hạng mục | Dung lượng giả định |
| --- | ---: |
| Compressed blocks 30 ngày ở tải hiện tại | 48,28 GiB |
| Tăng active series/samples rate 50% | +24,14 GiB |
| Blocks dự kiến sau tăng trưởng | **72,42 GiB** |
| WAL + head peak allowance | 18 GiB |
| Extra compaction + fs/metadata allowance | 25 GiB |
| **Tổng kịch bản** | **115,42 GiB** |
| PVC provisioned | **150 GiB** |
| **Dự phòng còn lại** | **34,58 GiB (~23%)** |

Tổng `72,42+18+25=115,42 GiB`. Kịch bản **có vẻ có headroom**, nhưng nếu histogram sample bytes tăng, cardinality/label churn nhảy nhiều lần hoặc tạo snapshots local, số đo thực có thể vượt.

### Vì sao có thể đặt size retention thấp hơn PVC?

Ví dụ Operator CR:

```yaml
spec:
  retention: 30d
  retentionSize: 90GB
  storage:
    volumeClaimTemplate:
      spec:
        storageClassName: fast-block
        resources:
          requests:
            storage: 150Gi
```

`90GB` trong cú pháp Prometheus sử dụng đơn vị dựa trên powers of 2 theo tài liệu, gần **90 GiB**; ở ví dụ này nó nhỏ hơn 80–85% tổng PVC và dành thêm buffer. **Không chọn 90GB như giá trị “đúng cho mọi server”**; phải đo retention thật, volume free và peak.

## 29. Retention time/size là chính sách xóa blocks, không phải hard disk quota

Prometheus hỗ trợ hai loại chính sách:

- **Time retention**: lưu dữ liệu đến một khoảng thời gian, ví dụ `30d`.
- **Size retention**: dọn blocks cũ khi vượt ngưỡng, ví dụ `90GB`.

Nếu cả hai có hiệu lực thì **điều kiện chạm trước sẽ dẫn tới dọn blocks**.

### Với Prometheus server bản hiện hành

Trong `prometheus.yml`, tài liệu mới mô tả cấu hình runtime-reloadable:

```yaml
storage:
  tsdb:
    retention:
      time: 30d
      size: 90GB
```

Ở các triển khai dùng **Prometheus Operator**, các trường tương đương trong CR là `spec.retention`/`spec.retentionSize` như mục 15; Operator sẽ sinh cấu hình/flags theo phiên bản phù hợp. Những bản Prometheus cũ cũng có flags `--storage.tsdb.retention.time`/`--storage.tsdb.retention.size`; theo CLI hiện hành, các flags này **đã được đánh dấu deprecated**. Kiểm tra version và `promtool check config`.

### Tại sao size retention không bảo vệ hết disk?

Theo Prometheus, WAL và `chunks_head` được **tính vào tổng storage size**, nhưng **chỉ các persistent blocks được xóa** để tôn trọng size retention. Nếu WAL/head đã quá lớn, Prometheus không thể giảm chúng bằng cách xóa mọi blocks. Temporary compaction còn có thể khiến disk vượt `retention.size` trong thời gian ngắn.

Prometheus khuyên giới hạn `retention.size` ở mức tối đa khoảng **80–85%** dung lượng disk được cấp để chừa buffer compaction và head/WAL. **80–85% là guideline, không phải hard safety guarantee.**

## 30. Dung lượng “30 ngày” có thể bị rút ngắn dù retention time đúng

Giả sử cấu hình:

```text
retention.time = 30d
retention.size = 90GB
```

Khi data blocks tăng nhanh tới size limit sau 22 ngày, Prometheus có thể **dọn blocks cũ trước 30 ngày**. Do đó:

- Đừng lấy `retention.time=30d` làm cam kết dữ liệu đủ 30 ngày nếu `retention.size` chạm trước.
- Đừng nâng `retention.size` sát PVC để giữ 30 ngày bằng mọi giá, vì rủi ro disk full.
- Nếu business bắt buộc 30 ngày ở workload tăng, **tăng PVC capacity/giảm cardinality** hoặc chuyển một phần lịch sử qua backend.

### Một câu hỏi thiết kế

**Bạn muốn ưu tiên thời gian giữ đủ 30d hay giới hạn chi phí PVC 150Gi?** Cần có policy rõ: ưu tiên giữ lịch sử, ưu tiên availability hay chấp nhận rút retention khi tăng trưởng. Không thể bảo đảm đồng thời với một disk cố định khi ingest không giới hạn.

## 31. Cardinality là yếu tố làm mất ngân sách storage nhanh nhất

Một time series được xác định bởi `__name__` và tập labels. Trong Kubernetes:

```text
http_requests_total{
  namespace="apps",
  service="checkout",
  pod="checkout-7c9b8d7c5-abcde",
  route="/orders/123456",  # NHÃN RỦI RO
  method="GET",
  code="200"
}
```

Nhãn `route` theo raw URL có ID động khiến số series tăng theo requests, trong khi route template `/orders/{id}` giới hạn số giá trị. Pod UID/hash, container ID, client IP, request ID hoặc tenant IDs chưa kiểm soát có thể tạo churn.

### Tác động nhiều tầng

High cardinality không chỉ làm TSDB blocks lớn:

- Tăng RAM head/index và tốc độ WAL append.
- Tăng CPU scrape/relabel, recording rule evaluations.
- Tăng IOPS cho compaction và query.
- Tăng số series khi remote write, backend ingest cost.
- Tăng thời gian WAL replay sau restart.
- Có thể khiến Prometheus OOM trước khi PVC đầy.

**Giải pháp hiệu quả nhất thường nằm ở instrumentation và labels**, không chỉ ở tăng PVC size.

## 32. Kiểm tra cardinality và samples rate bằng PromQL

```promql
# Số active series trong head.
prometheus_tsdb_head_series

# Tốc độ samples được append.
rate(prometheus_tsdb_head_samples_appended_total[5m])

# Số series được tạo trong 15 phút (churn indicator).
increase(prometheus_tsdb_head_series_created_total[15m])

# Số series được xóa khỏi head trong 15 phút.
increase(prometheus_tsdb_head_series_removed_total[15m])

# Số samples/target sau metric relabel.
scrape_samples_post_metric_relabeling
```

**Self-metrics names/labels có thể thay đổi theo phiên bản và chế độ**; kiểm tra `/metrics` trước khi đưa vào Grafana/Alertmanager. Khi có nhiều replicas, hiển thị từng `instance/pod` trước khi tổng hợp.

### Đừng cộng mọi `head_series` rồi coi là global unique cardinality

Hai HA replicas cùng scrape targets sẽ tạo cùng các series logic ở **hai TSDB khác nhau**. `sum(prometheus_tsdb_head_series)` đếm footprint của **hai copies**, không phải số distinct logical series của toàn bộ fleet sau dedup.

## 33. Persistent volume monitoring: kubelet và kube-state-metrics

Một số metrics hữu ích nếu được triển khai:

```promql
# Dung lượng filesystem PVC do kubelet báo (per claim).
kubelet_volume_stats_capacity_bytes{namespace="monitoring"}

# Dung lượng còn trống.
kubelet_volume_stats_available_bytes{namespace="monitoring"}

# Dung lượng đang dùng.
kubelet_volume_stats_used_bytes{namespace="monitoring"}

# PVC đã Bound chưa? Từ kube-state-metrics nếu được scrape.
kube_persistentvolumeclaim_status_phase{
  namespace="monitoring",
  phase="Bound"
}
```

### Phần trăm dùng PVC

```promql
100 *
kubelet_volume_stats_used_bytes{namespace="monitoring"}
/
kubelet_volume_stats_capacity_bytes{namespace="monitoring"}
```

### So sánh với TSDB self-metrics

```promql
prometheus_tsdb_storage_blocks_bytes
prometheus_tsdb_wal_storage_size_bytes
prometheus_tsdb_head_chunks_storage_size_bytes
```

PVC filesystem usage còn gồm overhead/snapshots local/other files, nên **không nhất thiết bằng tổng** các TSDB self-metrics. Một số CSI drivers không expose kubelet volume stats đầy đủ; trong trường hợp đó cần storage provider metrics hoặc node exporter/volume exporter.

## 34. Thiết kế alert dung lượng, không chỉ threshold 95%

Nếu đợi PVC dùng 95% mới cảnh báo, compaction có thể cần thêm dung lượng và gặp `no space left on device` trước khi operator xử lý.

### Một alert mẫu dựa trên dung lượng còn lại

```yaml
groups:
  - name: prometheus-storage-health
    interval: 1m
    rules:
      - alert: PrometheusPVCAlmostFull
        expr: |
          100 *
          (
            1 -
            kubelet_volume_stats_available_bytes{
              namespace="monitoring",
              persistentvolumeclaim=~"metrics-.*"
            }
            /
            kubelet_volume_stats_capacity_bytes{
              namespace="monitoring",
              persistentvolumeclaim=~"metrics-.*"
            }
          ) > 80
        for: 15m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "PVC của Prometheus đã dùng trên 80%"
          description: "Đo growth trend, WAL/head/compaction và capacity."
```

**80% và 15m chỉ là đề xuất minh họa**, phải chỉnh theo growth rate, compaction peak, khối lượng data và thời gian mở rộng volume. Điều kiện `PVCAlmostFull` không tự cảnh báo khi metric **mất hoàn toàn**; cần monitor missing volume metrics/Prometheus process availability độc lập.

### Tốc độ tăng disk và time-to-full

```promql
# Số bytes tăng trung bình mỗi giờ trong 6 giờ vừa qua, có thể âm khi cleanup.
deriv(kubelet_volume_stats_used_bytes{namespace="monitoring"}[6h]) * 3600
```

Tính time-to-full chỉ đáng tin khi tăng trưởng tương đối ổn định. Compaction và retention làm usage dao động; không dự báo tuyến tính từ một sample.

## 35. Snapshot có ba ý nghĩa rất khác nhau

| Loại | Bảo vệ gì? | Điều cần lưu ý |
| --- | --- | --- |
| **Prometheus TSDB admin snapshot** | Snapshot dữ liệu TSDB theo cơ chế Prometheus | Cần admin API và copy ra nơi an toàn; snapshots local vẫn nằm trên PVC |
| **CSI VolumeSnapshot** | Snapshot block volume theo storage provider | Có thể chỉ crash-consistent; CSI support và snapshot topology khác nhau |
| **Object storage long-term blocks** | Lưu bản blocks độc lập, ví dụ sidecar/object store architecture | Cần thiết kế uploader/shipper, retention, dedup, restoration riêng |

**Không gọi PVC là backup**. Nó giúp Pod mới mount lại data, nhưng nếu backend disk bị xóa/corrupt, cùng PVC cũng mất data. Backups phải có bản sao độc lập, kiểm tra restore và bảo vệ khỏi lỗi cùng failure domain.

## 36. Prometheus TSDB snapshot API và rủi ro admin endpoint

Theo Prometheus HTTP API, thao tác tạo snapshot là:

```bash
# CHỈ MÔ TẢ LỆNH DÀNH CHO LAB ĐƯỢC ỦY QUYỀN:
# Yêu cầu Prometheus đã bật --web.enable-admin-api.
curl -XPOST 'http://127.0.0.1:9090/api/v1/admin/tsdb/snapshot'
```

Response trả tên thư mục `snapshots/<timestamp>-<id>` trong `storage.tsdb.path`. API có tham số `skip_head`; mặc định có thể đưa dữ liệu head vào snapshot, còn bỏ head sẽ giảm dữ liệu gần nhất.

**Bốn giới hạn quan trọng:**

1. **Snapshot local vẫn nằm cùng PVC**, nên không chống lỗi xóa PVC/disk. Phải copy off-volume qua cơ chế backup có quyền.
2. Snapshot tiêu thụ **thêm dung lượng tại PVC** trong quá trình tạo/lưu. Không tạo snapshot sát disk full.
3. Nếu dùng `skip_head=true`, bạn chủ động chấp nhận không đưa head data vào snapshot.
4. `--web.enable-admin-api` mặc định tắt; không mở endpoint admin công khai. Thực hiện qua kênh internal được xác thực, có policy xóa snapshots local sau khi offload.

**Không chạy `curl -XPOST` trên Prometheus production chỉ vì bài tập hướng dẫn**, vì tạo snapshot có tác động I/O/disk và có thể tăng rủi ro khi storage đang quá tải.

## 37. CSI VolumeSnapshot và restore sang một PVC mới

CSI snapshots yêu cầu cluster đã có **snapshot CRDs, snapshot controller, VolumeSnapshotClass** và CSI driver hỗ trợ.

```yaml
# Chỉ ví dụ lab: không có backing driver sẽ không hoạt động.
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshot
metadata:
  name: prometheus-pvc-snapshot
  namespace: monitoring
spec:
  volumeSnapshotClassName: fast-block-snapshot
  source:
    persistentVolumeClaimName: metrics-prometheus-server-0
```

Kubernetes có thể restore vào một PVC mới:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: prometheus-restore-lab
  namespace: monitoring
spec:
  accessModes: ["ReadWriteOnce"]
  storageClassName: fast-block
  dataSource:
    name: prometheus-pvc-snapshot
    kind: VolumeSnapshot
    apiGroup: snapshot.storage.k8s.io
  resources:
    requests:
      storage: 150Gi
```

**Đây không phải quy trình restore hoàn chỉnh.** Snapshot ở trạng thái `readyToUse` chưa chứng minh đã restore được TSDB. Cần mount PVC mới vào **một Prometheus test Pod riêng**, xác minh block metadata/PromQL/time ranges, đánh giá WAL replay và thông tin labels.

### Crash consistency khác application consistency

CSI snapshot của volume đang được ghi có thể chỉ là **crash-consistent**. Với TSDB, WAL replay có thể phục hồi, nhưng không hứa sẽ không mất mẫu nếu driver/provider không bảo đảm atomicity, snapshot crash semantics hoặc volume bị tách qua nhiều devices. Nếu muốn giảm rủi ro, dùng Prometheus TSDB snapshot API hoặc quy trình quiesce/backup được kiểm thử.

## 38. Backup không được chỉ là tar thư mục dữ liệu đang ghi

Một lệnh kiểu:

```bash
# MINH HỌA ANTI-PATTERN — KHÔNG chạy trên PVC production đang ghi.
tar -czf prometheus-data.tgz /prometheus
```

có thể copy files giữa lúc compaction/checkpoint, tạo bản backup không nhất quán. Đặc biệt WAL/head chứa phần gần nhất chưa thành blocks ổn định.

### Chiến lược được ưu tiên

1. **Snapshot-aware backup:** tạo TSDB snapshot/CSI snapshot theo policy rõ.
2. **Offsite copy:** đưa backup ra storage khác cluster/failure domain.
3. **Encryption + access control:** backup chứa labels/metrics có thể nhạy cảm.
4. **Retention:** giữ số phiên backup theo RPO/RTO và chi phí, không để snapshot local tích lũy vô hạn.
5. **Restore drill:** định kỳ tạo PVC test từ snapshot, mount và query thành công.
6. **Tài liệu phiên bản:** Prometheus/Operator/Kubernetes/CSI versions phải tương thích khi restore.

Prometheus Storage docs cũng nêu rằng khi backup không qua snapshot và bỏ các thư mục WAL/head, bản blocks có thể nhất quán hơn nhưng phải **chấp nhận mất khoảng thời gian gần nhất** được WAL/head bảo vệ. Không làm thao tác bỏ WAL trên bản gốc production.

## 39. Sự khác biệt giữa RPO, RTO và retention

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Retention** | Giữ được dữ liệu trong bao lâu? | 30 ngày local TSDB |
| **RPO** | Tối đa được phép mất dữ liệu gần thời điểm sự cố? | 5 phút |
| **RTO** | Tối đa cần bao lâu để phục hồi dịch vụ query/scrape? | 30 phút |
| **Availability** | Dịch vụ có đáp ứng được khi một replica/node lỗi? | 99,9% |
| **Durability** | Data vẫn còn sau disk/zone/cluster failure? | Có offsite backup |

Một PVC 150Gi bảo toàn qua Pod restart không có nghĩa đạt **RPO 0** khi backing disk hỏng. Hai HA Prometheus replicas có thể giảm RTO query nhưng không thay backup. Remote long-term storage có thể giúp durability, nhưng cần xét WAL sender/receiver, replication, quota và data visibility.

## 40. Kịch bản node failure và volume zone affinity

```text
Node A (zone 1) chạy prometheus-0 + PVC-0 (block disk zone 1)
Node B (zone 2) chạy prometheus-1 + PVC-1 (block disk zone 2)

Node A mất nguồn:
  - prometheus-1 vẫn query được data nó đã scrape
  - prometheus-0 có thể Pending nếu PVC-0 chưa detach/attach
  - Pod có thể không chạy ở zone 2 nếu disk zone 1 bị ràng buộc
```

**Không gỡ `nodeAffinity` của PV thủ công để ép disk sang zone không hỗ trợ.** Cần xử lý node recover, CSI detach/reattach, restore snapshot sang disk ở zone mới hoặc query qua replica còn sống.

### Rủi ro force delete

Force-delete Pod vẫn có thể khiến process thực trên node cũ chạy chưa dừng; nếu storage bị mount đồng thời vào hai writers, TSDB có nguy cơ hỏng. Trước force-detach/force-delete, xác minh node fencing và CSI semantics theo quy trình SRE/storage.

## 41. Mở rộng PVC: không giống tăng `retention`

Nếu PVC sắp đầy:

1. Kiểm tra `StorageClass.allowVolumeExpansion: true`.
2. Xác minh CSI driver hỗ trợ online/offline filesystem resize và quota backend.
3. Xác định Operator/Helm/controller có **ngăn thay trực tiếp `volumeClaimTemplates`** hay không.
4. Lập kế hoạch cập nhật PVC request dung lượng lớn hơn, giữ thống nhất source-of-truth.
5. Xác minh trạng thái `FileSystemResizePending` nếu có và size thực trong container.
6. Theo dõi disk free và compaction sau resize, không chỉ nhìn `PVC.status.capacity`.

Tài liệu Operator mô tả rằng việc đổi `spec.storage.volumeClaimTemplate` không phải lúc nào tự mở rộng PVC hiện có. Có thể cần **workflow pause reconciliation, patch PVCs rồi recreate StatefulSet theo orphan policy**; đó là thao tác nhạy cảm, phụ thuộc version và owner.

**Bài này không cung cấp lệnh phá hủy/recreate StatefulSet tự động.** Chỉ làm theo runbook của Operator/CSI version sau backup, canary và rollback. Xem [Operator Storage: Resizing volumes](https://prometheus-operator.dev/docs/platform/storage/).

## 42. Xác minh storage bằng `kubectl` chỉ đọc

**Các lệnh sau chỉ để kiểm tra một cluster lab hoặc cluster mà bạn có quyền truy cập**:

```bash
kubectl -n monitoring get pods -o wide
kubectl -n monitoring get statefulsets
kubectl -n monitoring get pvc -o wide
kubectl get storageclass

kubectl -n monitoring describe pod prometheus-server-0
kubectl -n monitoring describe pvc metrics-prometheus-server-0
kubectl -n monitoring get events --sort-by=.lastTimestamp
```

### Những cột quan trọng

| Nơi xem | Field | Đánh giá |
| --- | --- | --- |
| Pod | `STATUS`, `NODE`, `RESTARTS` | Có chạy và ổn định? |
| StatefulSet | `READY` | Có đủ replicas? |
| PVC | `STATUS=Bound`, `CAPACITY`, `STORAGECLASS` | Claim được bind không? |
| PV | `NODE AFFINITY`/`RECLAIM POLICY` | Volume thuộc zone nào, xóa PVC sẽ ra sao? |
| Events | `FailedScheduling`, `FailedAttachVolume` | Lỗi scheduling hay CSI attach? |
| StorageClass | `ALLOWVOLUMEEXPANSION`, `VOLUMEBINDINGMODE` | Có thể resize/provision đúng zone? |

**Không đoán PV name từ PVC slug.** Kubernetes bind PVC tới PV bằng `spec.volumeName`; để tìm PV thực:

```bash
kubectl -n monitoring get pvc metrics-prometheus-server-0 \
  -o jsonpath='{.spec.volumeName}{"\n"}'
```

Trong một số hệ Windows/PowerShell quoting của shell khác Bash; các ví dụ là **Bash** khi chạy trong terminal hỗ trợ Bash. Có thể dùng `kubectl get ... -o yaml` để đọc thay thế, không chạy lệnh delete.

## 43. Quan sát TSDB trực tiếp trên API — chỉ đọc

Từ một Prometheus server có quyền truy cập HTTP nội bộ:

```bash
# Kiểm tra ready/healthy; không xác nhận dữ liệu đầy đủ.
curl -fsS 'http://127.0.0.1:9090/-/ready'
curl -fsS 'http://127.0.0.1:9090/-/healthy'

# Xem trạng thái TSDB / series cardinality nếu API có hỗ trợ.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/tsdb'

# Xem block metadata nếu version hỗ trợ (experimental).
curl -fsS 'http://127.0.0.1:9090/api/v1/status/tsdb/blocks'
```

Thông tin trong API có thể khác theo Prometheus version; endpoint blocks được tài liệu đánh dấu **experimental**. Dữ liệu `/status/tsdb` cũng cần cẩn trọng khi series count lớn.

### Không gọi Admin APIs chỉ để “kiểm tra”

`POST /api/v1/admin/tsdb/delete_series`, `clean_tombstones` hoặc `snapshot` có thể tạo tác động; chúng cần policy khác với **GET status APIs**. Không bật `--web.enable-admin-api` công khai cho dashboard và không chạy delete để giảm disk khi chưa hiểu compaction.

## 44. Lab A — Chọn mô hình từ ba yêu cầu khác nhau

**Bài toán 1:** 30 phút PoC trên một cluster local, không cần lịch sử sau khi xóa Pod.

**Đáp án:** Một Prometheus server dùng `emptyDir` là đủ để học scrape/PromQL; không tuyên bố durability.

**Bài toán 2:** Một cluster production cần 7 ngày local metrics để debug và alert khi mất kết nối trung tâm.

**Đáp án:** Prometheus server mode + PVC block/local SSD phù hợp, Operator/StatefulSet, retention 7 ngày + size budget; HA nếu cần availability; có backup/remote storage theo RPO.

**Bài toán 3:** 100 edge clusters chỉ scrape và forward vào backend tập trung; không query/alert local.

**Đáp án:** Prometheus Agent mode/Remote Write là ứng viên phù hợp. Nó dùng **Agent WAL** nhưng không có queryable local TSDB blocks, nên chính backend chịu retention và alerting.

### Câu hỏi mở rộng

Nếu edge vẫn phải page khi WAN down 2 giờ, **Agent một mình có đáp ứng không?**

**Không.** Cần evaluator local (Prometheus server hoặc một thiết kế cảnh báo độc lập), vì Agent không tính alerting rules local.

## 45. Lab B — Đọc và kiểm tra manifest StatefulSet

**Môi trường:** dùng YAML ở mục 13 trong thư mục lab riêng của người học; bài này không tạo thêm workspace file.

### Các bước

1. Xác nhận namespace `monitoring` và StorageClass `fast-block` là **chỉ định lab**, không áp vào production.
2. Chỉnh image `YOUR_PINNED_VERSION` sang version Prometheus đã kiểm thử.
3. Chạy render/validate schema ở môi trường Kubernetes có quyền:

```bash
kubectl apply --dry-run=client -f prometheus-sts-lab.yaml
kubectl -n monitoring get storageclass fast-block
```

`kubectl apply --dry-run=client` không tạo Kubernetes resources; nó cũng **không kiểm tra được hết admission/CSI topology**. Với cluster phù hợp có thể dùng `--dry-run=server` nếu được phép, hiểu rằng request vẫn gửi đến API server và chịu admission policy.

### Yêu cầu đọc YAML

- Có mấy `replicas`?
- `serviceName` trỏ Headless Service nào?
- `volumeClaimTemplates.metadata.name` là gì?
- Pod mount volume ở path nào?
- Flag `--storage.tsdb.path` có trùng path mount?
- Probe nào cho WAL replay?
- Có field `securityContext` hoặc auth/TLS chưa?

**Đáp án:** Một replica; headless `prometheus-headless`; PVC template `metrics`; mount và flag đều `/prometheus`; `startupProbe` dành startup. YAML còn thiếu phần security/quota/backup để production.

## 46. Lab C — Tính dung lượng PVC theo samples rate

**Giả định** một Prometheus có:

```text
150.000 active series
scrape 30s
retention 20d
compressed block density 2 B/sample
```

Tính:

\[
R=150000/30=5000\ \mathrm{samples/s}.
\]

\[
N=5000\times20\times86400
=8\,640\,000\,000\ \mathrm{samples}.
\]

\[
S_{\mathrm{blocks}}=8.64\,\mathrm{billion}\times2
=17\,280\,000\,000\mathrm{B}
\approx16.09\ \mathrm{GiB}.
\]

### Câu hỏi

Có thể chọn PVC 20Gi vì block estimate chỉ 16,09GiB?

**Không nên.** Còn WAL/head, index, compaction temporary, snapshots, churn/growth và filesystem overhead. Cần đo thực và chọn buffer lớn hơn; 20Gi có thể rất rủi ro dù chỉ nhìn blocks có vẻ vừa.

## 47. Lab D — Tính HA PVC tổng

Một Prometheus CR có:

```yaml
spec:
  replicas: 3
  storage:
    volumeClaimTemplate:
      spec:
        resources:
          requests:
            storage: 200Gi
```

### Đáp án

Kubernetes có thể provision **3 PVCs × 200Gi = 600Gi requested logical capacity** cho 3 replicas. Nó **không** là một PVC 600Gi shared, và cũng **không** bảo đảm 3× độ bền của một TSDB duy nhất. Backup/remote retention/dedup vẫn cần riêng.

### Phí lưu trữ

Giá phải trả còn phụ thuộc class, snapshots, IOPS, throughput, provisioned vs consumed billing, multi-zone replication và remote backend. **Không suy cost thực từ GiB PVC request mà không tra provider billing.**

## 48. Lab E — Mô phỏng Pod restart và kiểm tra dữ liệu có còn

**Chỉ trong namespace/cluster lab được phép**, không restart Prometheus production để chứng minh lý thuyết.

### Trước khi thử

1. Ghi tên Pod, PVC, PV và mount path.
2. Tạo một time series từ exporter lab, xác minh query time range có dữ liệu.
3. Lấy số `prometheus_tsdb_head_series` và điểm đầu/cuối dữ liệu.
4. Đảm bảo PVC `Bound` và cluster có khả năng attach lại volume.

### Mô phỏng sự cố

Dùng một quy trình restart Pod do đội lab phê duyệt (ví dụ rollout workload test). **Không đưa lệnh xóa PVC/PV vào lab**.

### Sau phục hồi

1. Pod mới vẫn là đúng ordinal và PVC ban đầu không đổi.
2. Prometheus replay WAL, chuyển sang `Ready`.
3. Query samples cũ nằm trong retention vẫn còn (không chỉ sample vừa scrape).
4. Các metrics sau restart xuất hiện; có thể có khoảng scrape gap lúc Pod down.
5. Không có duplicate TSDB process/lock và storage events bất thường.

**Quan trọng:** Nếu Pod đã dùng `emptyDir` thì dữ liệu cũ có thể mất sau Pod recreation, dù file config vẫn còn trong ConfigMap.

## 49. Lab F — VolumeSnapshot restore drill có kiểm chứng

**Prerequisites:** CSI driver có snapshot support, namespace lab, SnapshotClass, đủ quota tạo PVC mới và backup policy được chấp thuận.

### Chuỗi hành động hợp lý

```mermaid
flowchart TD
    A["PVC Prometheus lab đang Bound"] --> B["VolumeSnapshot CSI / TSDB snapshot"]
    B --> C["Snapshot status readyToUse"]
    C --> D["PVC mới từ snapshot"]
    D --> E["Prometheus test Pod riêng<br/>đọc đúng PVC mới"]
    E --> F["Đọc block list / PromQL history"]
    F --> G{"Có dữ liệu đúng và đủ?"}
    G -->|Có| H["Ghi kết quả RPO/RTO và offsite copy"]
    G -->|Không| I["Giữ bản gốc, điều tra restore"]
```

### Kiểm thử RPO

Nếu snapshot ở 10:00 và Pod nguồn tiếp tục scrape đến 10:05, volume restore lúc 11:00 **không tự chứa dữ liệu tạo sau snapshot**. Không nhầm **thời điểm restore** với **thời điểm chụp dữ liệu**.

### Các kiểm tra sau restore

- Volume có thể mount, quyền file đúng, không có hai processes cùng writer.
- Blocks/WAL/head (nếu restore có chứa) được Prometheus tiếp nhận và replay.
- Query một metric được ghi trước snapshot trả samples tại mốc phù hợp.
- Retention/configuration version khi restore không xóa ngay các blocks bạn cần.
- Restore test được chạy **cách ly**, không cùng external labels/remote write destination gây duplicate ingest.

**Không ghi đè PVC production bằng snapshot để thử.** Mọi demo restore phải dùng PVC mới và instance test riêng.

## 50. Runbook A — PVC Pending, Prometheus Pod không chạy

**Triệu chứng:** StatefulSet tồn tại, Pod Pending, PVC Pending hoặc không có PV.

### Kiểm tra chỉ đọc

```bash
kubectl -n monitoring get pvc
kubectl -n monitoring describe pvc metrics-prometheus-server-0
kubectl -n monitoring describe pod prometheus-server-0
kubectl get storageclass fast-block -o yaml
kubectl -n monitoring get events --sort-by=.lastTimestamp
```

### Nguyên nhân và xử lý

| Dấu hiệu | Nguyên nhân thường gặp | Hướng khắc phục |
| --- | --- | --- |
| `storageclass not found` | StorageClass sai tên | Dùng class thực được phê duyệt |
| `provisioner not found` | CSI driver/controller thiếu | Sửa CSI deployment |
| `WaitForFirstConsumer` + Pod Pending | Scheduler chưa chọn node | Kiểm resource/affinity/taints/topology |
| `exceeded quota` | PVC requested GiB vượt ResourceQuota | Xin quota/thiết kế size phù hợp |
| `no available topology` | Không có node/zone phù hợp disk | Điều chỉnh placement/storage topology |
| `FailedAttachVolume` | Disk chưa detach từ node cũ | Theo CSI/volume attachment runbook |

**Không ép PV bind bằng sửa `nodeAffinity` hoặc xóa ngẫu nhiên PVC.** Bước trước tiên phải là xác minh claim/PV ownership và reclaim policy.

## 51. Runbook B — Prometheus CrashLoopBackOff do permission/WAL replay

**Triệu chứng:** Pod restart liên tục, logs có `permission denied`, `opening storage failed` hoặc WAL replay kéo dài.

### Trình tự

1. Kiểm `kubectl logs --previous`, container termination reason và Pod events.
2. Đối chiếu `--storage.tsdb.path` với `volumeMounts.mountPath`.
3. Kiểm quyền PVC mount, `runAsUser`/`fsGroup`, CSI `fsGroupPolicy`.
4. Kiểm volume readonly hoặc hết chỗ.
5. Nếu startup probe đang kill Pod quá sớm, điều chỉnh ngân sách startup theo **thời gian WAL replay đo được**.
6. Nếu WAL có lỗi thực, **backup bản data hiện có trước** khi thực hiện recovery có thể làm mất samples.
7. Xác minh Prometheus đã Ready và query lại historical data sau phục hồi.

### Không làm

Không xóa `wal/` hoặc `chunks_head/` trên volume production như cách khắc phục đầu tiên. Việc đó có thể gây mất dữ liệu gần nhất, không sửa nguyên nhân CSI, quyền hay disk-full.

## 52. Runbook C — Disk gần đầy, compaction thất bại

**Triệu chứng:** PVC >85%, `no space left on device`, compaction metrics lỗi, TSDB blocks size không giảm.

### Hướng xử lý theo ưu tiên

1. Xác minh PVC filesystem thực và mức usage, không chỉ `retention.size`.
2. Xem WAL/head và TSDB blocks breakdown; có snapshot local chưa offload không?
3. Đánh giá growth rate/cardinality và retention policy có còn phù hợp.
4. Kiểm `--storage.tsdb.path` có mount đúng PVC không (tránh ghi vào container layer).
5. Nếu cần, lên kế hoạch **resize PVC an toàn** hoặc thêm storage capacity theo CSI/Operator workflow.
6. Giảm high-cardinality metrics qua instrumentation/metric relabel có review tác động SLO.
7. Không tăng retention size nếu disk đã đầy, không xóa file block thủ công khi Prometheus đang chạy.
8. Theo dõi compaction recover và TSDB phục vụ query bình thường sau xử lý.

### Vì sao không chỉ giảm `retention.time`?

Retention cleanup cần background cycles; WAL/head và in-progress compaction vẫn cần không gian. Giảm thời gian giữ có thể không giải phóng disk **ngay lập tức** và có thể vi phạm lịch sử bắt buộc.

## 53. Runbook D — Node chết, PVC stuck attach hoặc Pod Pending

**Tình huống:** `prometheus-0` ở node A mất, Pod mới Pending do `Multi-Attach error`.

### Hướng điều tra

1. Kiểm node A còn chạy process hay đã fenced.
2. Đọc `VolumeAttachment`/CSI controller logs và PVC/PV events.
3. Xác minh disk có thể detach khỏi node cũ và attach tới node mới trong **cùng zone tương thích**.
4. Khi attach thành công, kiểm WAL replay duration và data continuity.
5. Nếu mất cả zone, thực hiện **restore mới ở zone khác** theo provider/DR policy, không cố mount disk không hỗ trợ cross-zone.
6. Nếu có HA replica còn sống, chuyển query/read traffic qua replica đó có dedup/selection phù hợp.
7. Ghi RTO/RPO thực tế và lessons learned.

**Không force delete Pod/VolumeAttachment khi chưa xác minh single-writer/fencing**, vì có thể tạo hai writers cùng block device.

## 54. Runbook E — Operator/Helm thay đổi không đúng ý

**Triệu chứng:** chỉnh `StatefulSet.volumeClaimTemplates` nhưng Operator ghi đè; rollout xóa Pod, PVC chưa tăng; Prometheus CR không select monitors.

### Kiểm tra

- Source-of-truth là `Prometheus` CR hay Helm chart values?
- Trong CRD, field storage là `spec.storage.volumeClaimTemplate`?
- Trong Helm values, field có thể là `prometheus.prometheusSpec.storageSpec`?
- Có đang dùng chart/Operator version khác với hướng dẫn mẫu không?
- PVC hiện đã Bound, capacity thật bao nhiêu? Node có thấy size mới không?
- Nếu đổi storageSpec immutable, Operator có cảnh báo ở logs/events không?
- `ServiceMonitor` selectors có match labels và namespaces không?

### Nguyên tắc

**Không sửa generated StatefulSet theo kiểu khắc phục vĩnh viễn.** Khôi phục source-of-truth và dùng quy trình resize/migration có owner. Backup/rollback phải được lên kế hoạch trước những thay đổi về PVC, retention hay storage class.

## 55. Runbook F — Hai HA replicas báo dữ liệu/alerts trùng

**Triệu chứng:** Query phía Grafana thay đổi ngẫu nhiên giữa replicas, alerts gửi hai lần hoặc remote backend nhìn hai copies.

### Kiểm tra

1. Dữ liệu được query qua Kubernetes Service load balance hay qua HA-aware query backend?
2. Hai Prometheus có external labels `cluster` và `replica` rõ ràng không?
3. Có backend/ruler/Alertmanager dedup theo labels đúng chưa?
4. Các replicas có cùng `scrape_configs` và đồng hồ/NTP ổn định?
5. Remote write có đẩy hai luồng khác labels vào cùng tenant không?
6. Recording rule outputs có cùng tên và semantics không?
7. Có trường hợp một replica bị missing series do RBAC/selector khác không?
8. Hệ thống đã bảo vệ storage riêng cho từng replica chưa?

**Không xóa nhãn replica một cách mù quáng**; nó có thể khiến series collisions/out-of-order. Khi query qua Service random backend, một số dữ liệu/last scrape khác nhau là hành vi có thể xảy ra, không phải luôn lỗi Kubernetes Service.

## 56. Đổi StorageClass thường là migration

PVC đã Bound không thể đổi StorageClass tùy ý: cần backup/restore hoặc migration có kiểm chứng và tránh hai Prometheus writers dùng chung TSDB.

### Kế hoạch migration an toàn

```mermaid
flowchart TD
    A["Audit PVC/PV, RPO/RTO"] --> B["Backup/snapshot nhất quán"]
    B --> C["Restore vào PVC mới trên StorageClass đích"]
    C --> D["Khởi động Prometheus test Pod"]
    D --> E["Kiểm tra query lịch sử + quyền + IOPS"]
    E --> F{"Restore thành công?"}
    F -->|Không| G["Giữ PVC gốc và điều tra"]
    F -->|Có| H["Cutover có quyền, tránh hai writers"]
    H --> I["Theo dõi scrape, TSDB, query và alerts"]
```

Phải xác minh CSI snapshot có phục hồi được qua StorageClass/zones hay không, định danh series/labels có đổi không, và xử lý samples mới phát sinh từ lúc snapshot tới lúc cutover. Nếu cần zero-gap, dùng kiến trúc HA/remote store hoặc kế hoạch replay chuyên biệt; **clone PVC đơn thuần không đem lại zero-gap**.

## 57. Nâng cấp Prometheus, Operator và tương thích dữ liệu

Nâng cấp có thể làm thay đổi format TSDB/WAL, PromQL/rules, native histograms, CRD schema, Helm values, probes và memory. Một bản Prometheus cũ **không nhất thiết đọc được files do version mới ghi**.

### Quy trình

1. Pin image tag/digest và Operator/Helm version.
2. Đọc release notes/compatibility giữa version hiện tại và version mới.
3. Snapshot và **thử restore** trước thay đổi lớn.
4. Canary trong staging hoặc một replica được vận hành tách biệt.
5. Chạy `promtool check config`/`check rules` và kiểm schema CRD.
6. Sau rollout, đo WAL replay, startup duration, query correctness, head series và PVC usage.
7. Lập rollback/restore plan hiểu rõ tương thích dữ liệu, không chỉ đổi lại image tag.

**Rollback image khác rollback dữ liệu.** Nếu định dạng đã đổi, restore từ backup tương thích có thể là phương án đúng.

## 58. Kết hợp local TSDB với backend dài hạn

| Mô hình | Local | Kênh đưa dữ liệu ra ngoài | Phù hợp |
| --- | --- | --- | --- |
| Server + remote_write | PVC TSDB, queries và alerts | Samples gần thời gian thực qua queue/WAL | Local operations + long-term retention |
| Server + Thanos sidecar | PVC TSDB | Upload TSDB blocks lên object storage | Global query/long-term theo block |
| Agent mode | WAL tạm thời, không queryable TSDB | Remote Write | Edge scrape-forward |

### Luồng server + remote write

```text
Exporters -> Prometheus server -> PVC local (7d)
                                 -> remote_write -> central backend (180d)
```

**Remote Write không bảo đảm không mất dữ liệu:** receiver có thể throttling/429, backlog có thể vượt WAL retention và backend query visibility khác ACK. Cần giám sát remote queue/retries/drops.

### Luồng Thanos sidecar

```text
Prometheus TSDB blocks -> sidecar/shipper -> object storage
Thanos Query + Store Gateway -> Grafana
```

Đây chỉ là sơ đồ kiến trúc; vận hành cần block shipping, object credentials, dedup, compactor, retention, querier và backup riêng. **Không đồng nhất Thanos blocks với Remote Write samples**.

### Agent mode

Agent không giữ 30 ngày queryable local TSDB và không đánh giá local recording/alerting rules. Nếu cluster phải page khi WAN mất, một Agent đơn lẻ không đáp ứng.

## 59. Tần suất backup phải dựa trên RPO và khả năng restore

Giả sử:

```text
RPO mong muốn: 1 giờ
RTO mong muốn: 30 phút
Retention local: 7 ngày
Storage chỉ nằm trong cùng một Kubernetes cluster
```

Chụp snapshot **mỗi 24 giờ** không thể bảo đảm RPO 1 giờ khi mất PVC. Kể cả chụp mỗi giờ, cần tính khoảng snapshot đang chạy, offsite copy hoàn tất, tính nhất quán TSDB, chi phí restore và dữ liệu mới chưa backup.

| Nội dung policy | Câu hỏi nghiệm thu |
| --- | --- |
| Cadence | Bao lâu có một snapshot hoàn tất? |
| RPO | Data sau snapshot mới nhất có thể mất bao lâu? |
| RTO | Đã thử provision/mount/replay/query trong deadline chưa? |
| Failure domain | Backup có tách disk/zone/cluster/account không? |
| Data security | Backup có encryption, ACL, retention/audit không? |
| Test | Ai thử restore? Tần suất? Query historical range nào? |
| Dọn dẹp | Snapshot local đã được offload/xóa theo policy? |

**`VolumeSnapshot.status.readyToUse=true` không đồng nghĩa disaster recovery pass.** Nếu chỉ snapshot trong một storage account rồi cả account hỏng, dữ liệu có thể không còn.

## 60. Giám sát độ bền từ node tới người xem dashboard

| Tầng | Tín hiệu | Kết quả khi hỏng |
| --- | --- | --- |
| Scheduler | Pod Pending, FailedScheduling | Prometheus không start |
| CSI/PVC | Attach/mount/resize errors | Không ghi WAL được |
| Process | Restarts, OOMKilled, Ready state | Mất scrape/query tạm thời |
| Head/WAL | Series, append rate, WAL size/replay | Mất data/khởi động chậm |
| Compaction | Errors, block size, disk growth | Disk full hoặc history giảm |
| Scrape/SD | `up`, target count, relabel | Data/labels thiếu |
| Recording/alerting | Rule failures, missed evaluations | Dashboard/alerts sai hoặc im lặng |
| Remote storage | Pending/lag/retries/drops | Local có dữ liệu, remote trễ |
| Query/Grafana | Last-sample age, range gaps | Kết quả người dùng không đầy đủ |
| Backup | Snapshot age, offsite copy, restore drill | Không bảo vệ trước mất disk |

**Pods Ready + PVC Bound vẫn chưa chứng minh một hệ thống bền vững**. Phải đo data continuity, RPO/RTO, phục hồi sau node loss và correctness của các metrics/alerts.

## 61. Bài tập tự đánh giá (có đáp án)

### Bài 1 — StatefulSet có tự persist không?

**Đáp án:** Không. Nếu volume là `emptyDir`, Pod bị thay có thể mất data. Cần `volumeClaimTemplates` hoặc PVC được mount đúng `--storage.tsdb.path`.

### Bài 2 — Operator không khai báo `storage`

**Đáp án:** Theo tài liệu Prometheus Operator, mặc định có thể dùng `emptyDir`. Cần `spec.storage.volumeClaimTemplate` nếu yêu cầu PVC bền vững.

### Bài 3 — Deployment replicas=2 dùng chung một PVC RWO?

**Đáp án:** Không an toàn cho TSDB. RWO thường giới hạn theo **node**, không phải tuyệt đối một Pod. Hai Prometheus writers không được ghi cùng data dir.

### Bài 4 — RWO so với RWOP

**Đáp án:** RWO hạn chế read-write attachment theo node; RWOP hạn chế chặt hơn theo **Pod** khi CSI hỗ trợ. Không access mode nào tạo replication/backup.

### Bài 5 — Hai HA replicas có cùng một TSDB?

**Đáp án:** Không. Hai TSDB độc lập, samples/timestamps có thể khác. Cần HA-aware query/dedup cho dữ liệu tổng hợp.

### Bài 6 — Một PVC của replica A mất nhưng replica B còn

**Đáp án:** Replica B còn dữ liệu nó tự thu thập, không tự restore PVC A. Dùng backup/remote storage nếu cần dữ liệu từng missing interval.

### Bài 7 — `WaitForFirstConsumer`

**Đáp án:** Trì hoãn provisioning/binding PV đến khi có thông tin Pod placement, giúp chọn disk topology phù hợp node/zone.

### Bài 8 — PVC `Bound` chứng minh đủ IOPS?

**Đáp án:** Không. Nó chỉ chứng minh PVC gắn PV. Cần đo latency/IOPS và ảnh hưởng tới TSDB compaction/WAL.

### Bài 9 — Dùng NFS/EFS làm local TSDB?

**Đáp án:** Tài liệu Prometheus không hỗ trợ NFS (kể cả EFS) cho TSDB local. Dùng filesystem phù hợp, ưu tiên SSD block/local theo vận hành.

### Bài 10 — 200.000 series, 15s, 30d, 1,5 B/sample

**Đáp án:** Khoảng **48,28 GiB** compressed blocks, chưa tính WAL/head/index/compaction.

### Bài 11 — Tăng ingestion 50%

**Đáp án:** Blocks ước tính thành **72,42 GiB** nếu retention và density không đổi.

### Bài 12 — Tính PVC forecast

**Đề:** 72,42Gi blocks, 18Gi WAL/head, 25Gi compaction/overhead trên PVC 150Gi.

**Đáp án:** Dùng **115,42Gi**, còn khoảng **34,58Gi** (~23%) trong kịch bản mô phỏng.

### Bài 13 — Retention 30d, size limit chạm trước?

**Đáp án:** Dữ liệu có thể bị xóa sớm hơn 30 ngày. Chính sách time hoặc size chạm trước chi phối việc dọn blocks.

### Bài 14 — `retention.size` là giới hạn cứng cho disk?

**Đáp án:** Không. WAL/head và compaction peak có thể khiến disk usage vượt ngưỡng. Cần headroom.

### Bài 15 — Ngưỡng 80–85%

**Đáp án:** Đây là hướng dẫn Prometheus cho `retention.size` so với disk, không bảo đảm tuyệt đối và không loại trừ backup/snapshot local.

### Bài 16 — Giảm retention dọn data ngay?

**Đáp án:** Không được giả định cleanup tức thời. Dọn blocks ở background/reload/compaction cycles; còn WAL/head và snapshots.

### Bài 17 — Ba replicas, mỗi PVC 200Gi

**Đáp án:** Ba PVC riêng, tổng requested capacity **600Gi**, không phải một PVC 600Gi dùng chung.

### Bài 18 — Vì sao cần startupProbe?

**Đáp án:** Dành thời gian cho WAL replay và TSDB khởi động trước khi liveness được kích hoạt. Timeout/budget phải dựa trên thời gian thực tế.

### Bài 19 — Readiness 200 chứng minh remote write đã thành công?

**Đáp án:** Không. Remote write có queue/retry/receiver path riêng; cần monitor sent timestamp, pending, failed/dropped và remote query.

### Bài 20 — PVC có còn khi StatefulSet bị xóa?

**Đáp án:** Mặc định thường giữ PVC, nhưng `persistentVolumeClaimRetentionPolicy` có thể cấu hình xóa khi delete/scale down. Kiểm cả PV reclaim policy.

### Bài 21 — PV reclaim policy `Delete`

**Đáp án:** Khi PVC bị xóa và volume reclaimed, backing disk có thể bị xóa. Không xóa PVC khi chưa backup và xác minh chính sách provider.

### Bài 22 — CSI snapshot `readyToUse` đã là restore thành công?

**Đáp án:** Không. Phải tạo PVC mới từ snapshot, mount vào Prometheus test và kiểm tra query/TSDB/labels, RPO.

### Bài 23 — `tar` thư mục TSDB đang được ghi?

**Đáp án:** Có nguy cơ backup không nhất quán vì WAL/head/compaction. Dùng snapshot-aware backup và thử restore.

### Bài 24 — RPO 1h, snapshot mỗi 24h?

**Đáp án:** Không đáp ứng RPO 1 giờ nếu đĩa mất trước snapshot kế tiếp; phải thay cadence hoặc bổ sung data replication/stream.

### Bài 25 — Block disk zone A, Pod zone B

**Đáp án:** Có thể Pending do topology. Schedule đúng zone, dùng replica còn sống hoặc restore sang storage hỗ trợ zone khác.

### Bài 26 — Operator ghi đè StatefulSet được sửa tay

**Đáp án:** Operator quản lý generated StatefulSet. Sửa Prometheus CR/Helm values theo source-of-truth.

### Bài 27 — Dùng Helm `storageSpec` trong Prometheus CR trực tiếp?

**Đáp án:** Không. Helm values dùng `prometheus.prometheusSpec.storageSpec` ở một chart version; Operator CR dùng `spec.storage`; StatefulSet dùng `volumeClaimTemplates`.

### Bài 28 — OOM dù PVC chỉ dùng 50%

**Đáp án:** Memory head/index/query/cardinality/remote write có thể quá giới hạn RAM độc lập với disk. Điều tra RSS, series, queries và memory limits.

### Bài 29 — Thêm ServiceMonitor nhưng target vẫn rỗng

**Đáp án:** Kiểm CR selectors, namespace, Service labels/port name, RBAC/network. ServiceMonitor không tự bảo đảm target được scrape.

### Bài 30 — Muốn đổi StorageClass của PVC Bound

**Đáp án:** Không tự sửa tên class. Dùng snapshot/migration sang PVC mới, kiểm thử query/IOPS và cutover tránh hai TSDB writers.

## 62. Checklist nghiệm thu mô hình triển khai và dữ liệu bền vững

### Quyết định kiến trúc

1. Đã xác định Prometheus **server mode** hay **Agent mode** theo yêu cầu local query/alerts?
2. Đã chọn Deployment/StatefulSet/Operator/Helm phù hợp với đội vận hành?
3. Có ghi rõ retention, RPO, RTO, availability và durability theo các định nghĩa khác nhau?
4. Đã biết Agent không có local queryable TSDB blocks/recording rules?
5. Có tránh `emptyDir` cho Prometheus cần giữ dữ liệu qua Pod recreation?
6. Mỗi replica có TSDB/PVC riêng, không hai processes ghi cùng directory?
7. Nếu chạy HA, có query/alert dedup và external labels/replica strategy?
8. Nếu tăng replicas, đã tính chi phí PVC/remote backend theo số copies?
9. Có thiết kế riêng nơi lưu lịch sử dài hạn nếu local PVC không đủ?
10. Không dựa vào một Kubernetes Service load balance để dedup TSDB HA?

### Kubernetes storage và scheduling

11. PVC template có đúng `storageClassName`, capacity, access mode?
12. StorageClass và CSI provisioner tồn tại, được backend hỗ trợ?
13. Có kiểm tra `ReadWriteOnce` không đồng nghĩa chỉ một Pod?
14. Có cân nhắc `ReadWriteOncePod` nếu CSI/cluster hỗ trợ?
15. Có tránh dùng NFS/EFS làm local Prometheus TSDB?
16. StorageClass binding mode phù hợp node/zone, đặc biệt `WaitForFirstConsumer`?
17. Đã kiểm PVC/PV `Bound`, node affinity và volume attachment?
18. Có hiểu hai lớp PVC retention policy vs PV reclaim policy?
19. Không xóa PVC/StatefulSet/Helm release trước khi xem policies và backup?
20. Có backup hoặc DR plan cho node/zone mất vĩnh viễn?
21. Storage data path mount đúng với `--storage.tsdb.path`?
22. Filesystem/CSI hỗ trợ permissions của container UID/fsGroup?
23. Không dùng `--storage.tsdb.no-lockfile` để cho nhiều writers?
24. Có budget CSI detach/attach và volume zone locality khi reschedule?
25. Có hiểu StorageClass migration khác PVC resize?

### Sizing, retention và hiệu năng

26. Đã đo/ước lượng samples/s từ scrape interval, active series và recording rules?
27. Đã đánh giá bytes/sample bằng **workload thật** chứ không xem 1–2 B là bất biến?
28. Có cộng WAL, head, index, compaction và growth vào sizing?
29. Có headroom disk cho WAL/compaction peak, không cấp PVC sát block estimate?
30. `retention.time` và `retention.size` có tương thích mục tiêu lịch sử và PVC?
31. Có biết size retention không là hard disk ceiling?
32. Có dự phòng cho local snapshots và chính sách offload/dọn dẹp?
33. Có theo dõi `prometheus_tsdb_head_series` và churn/cardinality?
34. Có xử lý URL/raw IDs và nhãn high-cardinality trước khi chỉ tăng PVC?
35. CPU/memory requests/limits có dựa trên scrape, TSDB và query workload?
36. StorageClass có đủ IOPS/throughput cho WAL/compaction?

### Vòng đời, bảo mật, recovery

37. `startupProbe` đã cho WAL replay đủ thời gian để tránh restart loop?
38. Readiness/liveness probes không nhầm process health với data completeness?
39. Có graceful termination và rollout/failover plan?
40. Pod topology/anti-affinity/PDB có được kiểm theo actual selectors/CSI zone?
41. RBAC Kubernetes SD có least privilege, đủ để list/watch đúng resources?
42. ServiceMonitor/PodMonitor selectors và metrics port names thực sự match?
43. Config/reload được quản lý từ source-of-truth, không sửa generated StatefulSet?
44. Web/API/admin endpoints được bảo vệ, tokens không nằm trong Git/logs?
45. Backup là snapshot-aware, không tar live TSDB mù quáng?
46. Backups có offsite copy, encryption, retention và ownership?
47. Có **restore drill** vào PVC mới, không ghi đè PVC production?
48. Khi restore, đã kiểm TSDB blocks, WAL replay, query history và time range?
49. Đã kiểm CSI snapshots support, `readyToUse` và topology khi restore?
50. Có RPO/RTO đo được từ diễn tập, không chỉ trên tài liệu?
51. PVC resize có hỗ trợ `allowVolumeExpansion` và workflow Operator phù hợp?
52. Upgrade/rollback có kiểm tra tương thích TSDB/WAL và CRD version?
53. Có runbook PVC Pending, disk full, CrashLoop, node loss, Operator reconcile?
54. Có monitor PVC disk free, sample append rate, WAL/head và compaction errors?
55. Có monitor query freshness, data gaps, alerts và remote write failures?
56. Có một hệ thống độc lập phát hiện khi Prometheus/receiver bị hỏng?
57. Đã test một Pod restart và một node failure **trong staging** với volume thực?
58. Đã test tăng dung lượng/cắt retention khi data growth vượt forecast?
59. Có ghi rõ RPO/RTO với long-term backend nếu chuyển dữ liệu ra ngoài?
60. Chỉ nghiệm thu khi **Pod chạy, PVC bền, data query còn, backup restore được**.

## 63. Tổng kết: Kubernetes quản lý Pod, còn durability cần thiết kế

Một hệ thống Prometheus trên Kubernetes vận hành đúng phải trả lời đồng thời ba câu hỏi:

1. **Tính sẵn sàng:** Khi Pod/node lỗi, workload được reschedule/restart trong bao lâu và query/alert nào còn hoạt động?
2. **Tính bền vững:** TSDB WAL/head/blocks nằm trên PV/PVC nào, dữ liệu có sống qua Pod recreation, disk/zone failure và có bản backup ngoài failure domain không?
3. **Tính đúng và đầy đủ:** Scrape, recording/alerting rules, PromQL, Grafana và remote backend có còn thấy đúng series/timestamps và giữ được retention/RPO/RTO đã cam kết không?

**StatefulSet** cung cấp identity/PVC ổn định, **Prometheus Operator** giảm công việc quản lý reconcile, **StorageClass/CSI** cung cấp volume phù hợp, **retention** giới hạn lịch sử, **snapshots/backups** bảo vệ trước mất volume, còn **HA query/backend** giúp tăng khả năng phục vụ khi một replica mất. Không thành phần nào thay thế hoàn toàn các thành phần khác.

Với workload cần giữ 30 ngày, hãy bắt đầu từ samples/s, ước lượng compressed blocks rồi **dành đủ headroom cho WAL/head/compaction và tăng trưởng**; không coi size retention là hard cap bảo đảm không bao giờ đầy disk. Với hệ thống HA, mỗi replica dùng **PVC riêng**, có dedup rõ và backup độc lập. Với thay đổi lớn — nâng cấp, resize, di chuyển StorageClass — luôn **validate cấu hình, staging/canary, backup/restore drill và rollback theo source-of-truth**.

### Tài liệu chính thức và nơi kiểm chứng

- [Prometheus — Storage: TSDB, WAL, retention, compaction, sizing, backup và cảnh báo NFS](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus — Configuration reference: storage.tsdb.retention và các tham số runtime](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — Command-line flags: storage.tsdb.path và retention](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/)
- [Prometheus — HTTP API: TSDB status, blocks và admin snapshots](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus — Management API: healthy và ready](https://prometheus.io/docs/prometheus/latest/management_api/)
- [Prometheus — Agent mode và giới hạn local TSDB/query](https://prometheus.io/docs/prometheus/latest/prometheus_agent/)
- [Prometheus — Remote Write tuning và WAL backpressure](https://prometheus.io/docs/practices/remote_write/)
- [Prometheus Operator — Storage và PVC provisioning/resizing](https://prometheus-operator.dev/docs/platform/storage/)
- [Prometheus Operator — API reference: Prometheus spec.storage và selectors](https://prometheus-operator.dev/docs/api-reference/api/)
- [Prometheus Operator — Getting started / CRD concepts](https://prometheus-operator.dev/docs/getting-started/introduction/)
- [Kubernetes — StatefulSets, Pod identity, volumeClaimTemplates và PVC retention policies](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/)
- [Kubernetes — Persistent Volumes/PVC và volume binding/resize](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)
- [Kubernetes — StorageClasses và WaitForFirstConsumer](https://kubernetes.io/docs/concepts/storage/storage-classes/)
- [Kubernetes — CSI VolumeSnapshots và lưu ý controller/driver](https://kubernetes.io/docs/concepts/storage/volume-snapshots/)
- [Kubernetes — Configure liveness, readiness và startup probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [Kubernetes — Configure a PodDisruptionBudget](https://kubernetes.io/docs/tasks/run-application/configure-pdb/)
- [Kubernetes — RBAC authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [Kubernetes — Access modes của Persistent Volumes, bao gồm ReadWriteOncePod](https://kubernetes.io/docs/concepts/storage/persistent-volumes/#access-modes)
