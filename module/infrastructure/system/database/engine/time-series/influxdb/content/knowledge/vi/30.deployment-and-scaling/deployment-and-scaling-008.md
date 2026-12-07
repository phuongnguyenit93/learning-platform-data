# Đánh giá Kubernetes và sản phẩm hỗ trợ triển khai cụm

> **Chương:** Triển khai và mở rộng. **Phạm vi:** đánh giá khi nào nên dùng Kubernetes cho InfluxDB, phân biệt nền tảng điều phối với khả năng clustering của database, so sánh các sản phẩm InfluxDB theo thế hệ/edition và chọn công cụ triển khai phù hợp. Trọng tâm là InfluxDB 3 Clustered, InfluxDB 3 Enterprise trên Kubernetes và giới hạn của các bản OSS single-node.

Kubernetes có thể tạo Pod, giữ danh tính workload, gắn persistent volume, phân phối replica, phục hồi container và thực hiện rollout. Những khả năng này rất hữu ích khi vận hành InfluxDB. Tuy nhiên, Kubernetes không tự cung cấp replication, consensus, sharding hay failover ở tầng database. Nếu chạy ba Pod của một bản InfluxDB single-node, bạn có thể có ba tiến trình độc lập; điều đó không tạo thành một database chia sẻ dữ liệu và nhất quán.

Vì vậy, đánh giá triển khai cụm phải trả lời hai câu hỏi riêng:

1. **Sản phẩm InfluxDB có hỗ trợ mô hình cluster/HA cần thiết không?**
2. **Kubernetes và công cụ triển khai có quản lý đúng vòng đời, storage, network, identity và failure domain của sản phẩm đó không?**

Một quyết định đúng phải khớp product, edition, storage engine, giấy phép, workload, đội vận hành và mức hỗ trợ của nhà cung cấp. Không chọn chỉ vì đã có sẵn Kubernetes.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích sự khác nhau giữa Kubernetes replica và database replica.
2. Nhận diện InfluxDB product nào single-node, product nào hỗ trợ cluster.
3. Phân biệt InfluxDB 3 Clustered với InfluxDB 3 Enterprise và các chart tương ứng.
4. Đánh giá StatefulSet, Deployment, PVC, Service, Ingress, PDB và operator.
5. So sánh `kubectl`, `kubit` và Helm khi triển khai InfluxDB Clustered.
6. Xác định các dependency bên ngoài như object storage, PostgreSQL Catalog và WAL storage.
7. Đánh giá khả năng chịu lỗi theo node, zone, storage và network.
8. Chọn chiến lược scale theo từng thành phần ingest, query và compaction.
9. Lập kế hoạch upgrade, drain, scale-down và decommission an toàn.
10. Xây dựng checklist kiểm chứng trước khi đưa cluster vào production.

## 2. Kubernetes làm gì và không làm gì?

Kubernetes quản lý vòng đời của workload và tài nguyên hạ tầng:

- Scheduler chọn node để đặt Pod theo resource request, affinity, taint/toleration và topology.
- StatefulSet tạo Pod có tên/ordinal ổn định và quản lý PVC theo từng replica.
- Deployment phù hợp với workload stateless có thể thay Pod bằng tên mới.
- Service cung cấp endpoint ổn định để client truy cập Pod.
- Ingress hoặc Gateway đưa API ra ngoài cluster và gắn TLS.
- ConfigMap/Secret cung cấp cấu hình và credentials.
- PodDisruptionBudget (PDB) giới hạn số Pod bị gián đoạn tự nguyện cùng lúc.
- Readiness/liveness/startup probes giúp điều phối traffic và phát hiện tiến trình lỗi.

Các tài nguyên này không thay thế cơ chế dữ liệu của InfluxDB. Database phải tự xác định node identity, cách replicate write, metadata/catalog, shard/partition ownership, WAL recovery, query routing và compaction. Chỉ scale `replicas` của một Deployment không đủ để tạo database cluster.

Ví dụ, nếu một StatefulSet tạo ba Pod cùng mount một thư mục dữ liệu mà engine không hỗ trợ multi-writer, việc nhiều tiến trình cùng ghi vào volume có thể gây hỏng dữ liệu. Ngược lại, ba Pod với ba PVC riêng có thể chỉ tạo ba database độc lập. Luôn dùng đúng topology và storage contract do product hỗ trợ.

## 3. Phân biệt sản phẩm trước khi chọn Kubernetes

| Sản phẩm | Mô hình triển khai | Khả năng cluster | Cách đánh giá Kubernetes |
|---|---|---|---|
| InfluxDB 1 OSS 1.13 | Self-managed, single-node | Không hỗ trợ clustering | Có thể chạy một StatefulSet/PVC; không xem replicas là HA database |
| InfluxDB 1 Enterprise | Self-managed, commercial | Có clustered offering | Đánh giá đúng quy trình cluster Enterprise và phiên bản đang dùng |
| InfluxDB OSS 2.x | Self-managed, single-node | Không phải bản cluster HA | Manifest/Helm thường tạo một StatefulSet và PVC |
| InfluxDB 3 Core | Open source, single-node | Không phải cluster phân tán | Dùng cho edge, development hoặc workload chấp nhận một node |
| InfluxDB 3 Enterprise | Self-managed, single-node hoặc multi-node | Có cluster/HA | Có Helm chart Enterprise riêng; tài liệu hiện ghi chart beta |
| InfluxDB Clustered | Commercial, Kubernetes-managed | Clustered deployment | Sản phẩm Kubernetes-first, quản lý bằng AppInstance/kubit và các dependency riêng |
| InfluxDB 3 Cloud / Cloud Serverless | Managed cloud | Do nhà cung cấp vận hành theo dịch vụ | Không tự triển khai database Pod trong Kubernetes của khách hàng |

Hai tên **InfluxDB 3 Enterprise** và **InfluxDB Clustered** cần được kiểm tra như hai lựa chọn sản phẩm/deployment khác nhau. InfluxDB 3 Enterprise có thể chạy single-node hoặc multi-node và có Helm chart riêng; InfluxDB Clustered là offering thương mại triển khai/quản lý bằng Kubernetes, có chart `influxdb3-clustered` và AppInstance. Không thay chart, license hoặc tài liệu của sản phẩm này cho sản phẩm kia.

InfluxDB OSS 1.13 không hỗ trợ clustering; InfluxDB OSS 2.x và InfluxDB 3 Core được định vị là single-node. Kubernetes có thể tăng khả năng phục hồi tiến trình hoặc host, nhưng không biến các bản này thành database HA. Nếu yêu cầu multi-node failover hoặc scale-out database, chọn product có hỗ trợ clustering rõ ràng hoặc dùng dịch vụ managed phù hợp.
## 4. Hai mô hình cluster Kubernetes cần phân biệt

### 4.1 InfluxDB Clustered: AppInstance và kubit

InfluxDB Clustered là product thương mại được triển khai và quản lý trên Kubernetes. Cấu hình cluster được khai báo qua custom resource `AppInstance`. Controller `kubecfg kubit` do InfluxData duy trì đọc AppInstance, render các Jsonnet templates và áp dụng các Kubernetes resources cho InfluxDB.

Mô hình này tách rõ database components và external dependencies:

- **Router:** nhận write request, kiểm tra schema và route dữ liệu tới ingester.
- **Ingester:** nhận Line Protocol, ghi WAL và persist dữ liệu thành Parquet.
- **Querier:** thực thi SQL/InfluxQL và trả kết quả.
- **Compactor:** hợp nhất/compaction Parquet files và cập nhật Catalog.
- **Garbage collector:** dọn dữ liệu hết hạn hoặc file cũ.
- **Catalog service/store:** service quản lý truy cập; PostgreSQL-compatible database lưu metadata.
- **Object storage:** lưu Parquet files.
- **Kubernetes:** quản lý Pod, node placement, volume, network và rollout.

Router gửi dữ liệu tới từ hai ingester trở lên để tăng độ bền ghi. Ingester dùng WAL trên local hoặc attached storage; dữ liệu dài hạn nằm trong object store. Catalog là một dependency quan trọng, không phải một ConfigMap có thể tái tạo tùy ý. Nếu Catalog hoặc object store gặp sự cố, ảnh hưởng có thể lan tới toàn cluster dù các Pod InfluxDB vẫn Running.

### 4.2 InfluxDB 3 Enterprise trên Kubernetes

InfluxDB 3 Enterprise cũng có chart riêng tên `influxdb3-enterprise`. Chart cấu hình các node mode thành những StatefulSet riêng, gán `--node-id` từ tên Pod để danh tính node ổn định qua restart. Các mode gồm ingester, querier, compactor và processing engine tùy cấu hình/version.

Chart này được tài liệu Enterprise đánh dấu **beta**. Vì vậy, trước production cần đánh giá chart release, thay đổi values giữa các phiên bản, upgrade sequencing, support scope và khả năng rollback. Không nhầm chart này với chart `influxdb3-clustered` của product InfluxDB Clustered.

### 4.3 Single-node InfluxDB chạy trong Kubernetes

InfluxDB OSS 2.x hoặc InfluxDB 3 Core có thể được chạy trong Kubernetes cho dev/test, edge hoặc môi trường chấp nhận một node. Dùng StatefulSet và PVC để Pod được gắn lại với dữ liệu sau khi reschedule. Service ổn định cung cấp endpoint cho client.

Mô hình này bảo vệ khỏi một số lỗi ở tầng container/node khi PVC và storage backend còn hoạt động, nhưng database vẫn có một instance. Nếu PVC mất, storage class hỏng hoặc database process không thể khởi động, không có database replica khác tự động tiếp quản. Hãy mô tả rõ đây là single-node deployment có persistent storage, không quảng bá thành HA cluster.

## 5. Chọn công cụ triển khai: kubectl, kubit hay Helm?

Với InfluxDB Clustered, tài liệu khuyến nghị chỉnh sửa AppInstance trực tiếp làm nguồn cấu hình chính, rồi dùng công cụ phù hợp để áp dụng.

| Công cụ | Phù hợp khi | Điều kiện/đánh đổi |
|---|---|---|
| `kubectl apply` | Cluster tiêu chuẩn, đội có quyền cài CRD và quản lý tài nguyên cluster-wide | Đơn giản; cài CRD cần quyền cluster-wide và RBAC tương ứng |
| `kubit local apply` | Air-gapped, hạn chế quyền operator/CRD, muốn preview YAML trước khi apply | Chạy xử lý ở máy quản trị, không cần operator chạy trong cluster; cần CLI và quyền áp dụng resources cần thiết |
| Helm chart `influxdb3-clustered` | Tổ chức đã chuẩn hóa Helm, muốn release/values/upgrade thống nhất | Chart bao gồm kubit operator; cần chuẩn bị quyền, image registry và vòng đời operator |

Ví dụ áp dụng AppInstance bằng kubectl:

```bash
kubectl apply \
  --filename myinfluxdb.yml \
  --namespace influxdb
```

Ví dụ cài chart InfluxDB Clustered:

```bash
helm repo add influxdata https://helm.influxdata.com/
helm repo update

helm install influxdb influxdata/influxdb3-clustered \
  --values values.yaml \
  --namespace influxdb \
  --create-namespace
```

Sau khi thay đổi `values.yaml`, dùng `helm upgrade` với đúng release, namespace và chart version đã pin. Không dùng `helm upgrade` như một lệnh thay thế cho quy trình upgrade database; vẫn phải tuân thủ compatibility, sequencing và graceful shutdown của product.

Đối với air-gapped environment, có thể tải kubit CLI hoặc chart ở máy có Internet, xác minh phiên bản/checksum, chuyển artifact vào môi trường nội bộ và dùng private registry. Khi Helm cài operator, phải mirror cả image của operator lẫn image InfluxDB; chỉ mirror image database là chưa đủ.


## 6. Dependency và sizing của InfluxDB Clustered

Kubernetes cluster chỉ là một phần của topology. Trước khi cài InfluxDB Clustered, chuẩn bị và kiểm tra các dependency bên ngoài:

| Dependency | Vai trò | Điều cần đánh giá |
|---|---|---|
| Kubernetes control plane | Schedule và quản lý workload | Version được product hỗ trợ, capacity, RBAC, node pools |
| Ingress controller | Expose API endpoint | TLS, DNS, timeout, upload/body size, network policy |
| Object storage | Lưu Parquet time-series data | S3/Azure/GCS/S3-compatible, latency, throughput, durability, IAM |
| PostgreSQL-compatible Catalog store | Lưu schema, partition locations và metadata | Version được hỗ trợ, dedicated instance, HA/backup, connection capacity |
| Local/attached WAL storage | Ingester ghi Write-Ahead Log | SSD/NVMe hoặc volume có latency thấp, IOPS và persistence |
| Container registry | Phân phối image | Pull credentials, private mirror, image pinning |
| Identity và TLS | Xác thực client/operator | IdP, certificate lifecycle, secret rotation |

Tài liệu prerequisite hiện yêu cầu `kubectl` 1.27 trở lên cho InfluxDB Clustered, ingress controller và object storage cho Parquet. Catalog cần PostgreSQL hoặc tương thích; tài liệu nêu PostgreSQL 13/14, tối thiểu 4 GB memory và khuyến nghị dedicated instance. Nên đặt Catalog store ở namespace riêng hoặc bên ngoài Kubernetes để giảm nguy cơ xóa nhầm cùng namespace InfluxDB.

Ingester cần local/attached storage cho WAL. Mức khởi điểm tài liệu đề xuất tối thiểu `2Gi` high-speed SSD; dung lượng và tốc độ thực tế phải dựa trên write rate, thời gian persistence, outage window và WAL buffer. WAL volume chậm có thể trực tiếp làm tăng write latency và tạo backlog.

### 6.1 Sizing ban đầu

Tài liệu InfluxData cung cấp sizing tham khảo để bắt đầu thử tải production:

| Thành phần | Mốc tham khảo khởi đầu |
|---|---|
| Nhóm Routers và Ingesters | 3 nodes theo profile tham khảo; ví dụ 8 vCPU, 32 GB RAM mỗi node |
| Queriers | 3 replica; ví dụ 8 vCPU, 32 GB RAM |
| Compactor | 1 replica; ví dụ 8 vCPU, 32 GB RAM |
| Catalog store | 1 PostgreSQL-compatible service; ví dụ 4–8 CPU, 16–32 GB RAM |
| Kubernetes control plane | Ví dụ 2 CPU, 8 GB RAM |

Đây là điểm bắt đầu cho load test, không phải định mức cho mọi workload hoặc cam kết HA. Sizing cần thay đổi theo points/s, kích thước batch, query concurrency, time-range, cardinality, retention, compaction backlog, object-store latency và số client. Ghi lại request/limit, loại instance, storage class và cloud region để có thể tái lập kết quả.

### 6.2 Storage contract và failure domain

Không gom tất cả state vào một volume duy nhất:

- WAL của ingester cần storage có độ trễ ghi thấp và được gắn đúng Pod.
- Parquet data nằm trong object store; cần kiểm tra consistency, availability, lifecycle và quyền.
- Catalog store là PostgreSQL-compatible service có backup/restore riêng.
- Catalog service là workload Kubernetes, có thể được scale theo khuyến nghị của product.
- Kubernetes PV/PVC giữ state cục bộ của các Pod cần persistent state.

## 7. Kiến trúc write/query và điểm cần theo dõi

Luồng tổng quát của InfluxDB Clustered:

```mermaid
flowchart LR
    C[Telegraf / Applications] --> I[Ingress / Service]
    I --> R[Router replicas]
    R --> W[Ingester replicas]
    W --> L[Local WAL volumes]
    W --> O[(Object storage: Parquet)]
    Q[Querier replicas] --> W
    Q --> K[Catalog service]
    K --> P[(PostgreSQL Catalog)]
    Q --> O
    M[Compactor] --> O
    M --> P
```

Router kiểm tra schema qua Catalog và route write tới ingesters. Ingester ghi WAL, giữ dữ liệu mới trong memory để query thấy leading-edge data, rồi persist thành Parquet trên object storage và cập nhật Catalog. Querier kết hợp dữ liệu mới từ ingesters với Parquet partitions từ object store. Compactor tối ưu/ghép các Parquet files và cập nhật vị trí trong Catalog.
Vì thế, không nên chỉ theo dõi CPU của Pod InfluxDB. Một write latency cao có thể bắt nguồn từ Router, Ingester WAL disk, Catalog latency hoặc object store. Query chậm có thể do Querier thiếu CPU/memory, object-store reads/cache miss, Catalog lookup hoặc compaction backlog.

### 7.1 Xác định bottleneck theo đường đi request

| Triệu chứng | Thành phần cần kiểm tra | Chỉ số hoặc bằng chứng |
|---|---|---|
| Write latency tăng, CPU Router cao | Router | CPU, request rate, validation latency, ingress queue |
| Write latency tăng, disk latency cao | Ingester/WAL | WAL fsync/flush latency, disk IOPS, free space, WAL backlog |
| Write bị chậm khi schema thay đổi | Catalog | PostgreSQL connections, CPU, lock/transaction latency, network RTT |
| Query p95/p99 tăng | Querier | CPU, memory, concurrent queries, query queue, cache hit |
| Historical query chậm | Object storage | GET latency, throughput, throttling, request errors |
| Dữ liệu mới persist chậm | Ingester/Compactor | WAL size/age, compaction backlog, Parquet file count |
| Retention/deletion chậm | Catalog/Object store/GC | GC backlog, object delete rate, Catalog pressure |

Đo end-to-end từ client và metrics server cùng lúc. Một Pod `Running` hoặc Service có endpoint không chứng minh write/query path đang khỏe. Dùng load test đại diện cho schema, tag cardinality, batch size, retention và query mix của ứng dụng thật.
## 8. StatefulSet, node identity và graceful shutdown

Với InfluxDB 3 Enterprise, node identity là một phần của catalog. Khi Pod restart, InfluxDB phải đăng ký lại cùng node ID để tiếp tục dùng instance ID và object-store files cũ. Vì vậy, dùng StatefulSet để tên Pod/ordinal ổn định và derive `--node-id` từ Pod name.

Không dùng Deployment với tên Pod ngẫu nhiên cho các node Enterprise có identity gắn với catalog. Mỗi rollout có thể tạo tên Pod mới, khiến database đăng ký node mới trong khi catalog vẫn giữ entry cũ. Kết quả là node stale tích lũy và scale/upgrade trở nên khó quản lý.

### 8.1 Thời gian dừng phải đủ cho WAL flush

Kubernetes gửi SIGTERM trước, chờ `terminationGracePeriodSeconds` rồi mới SIGKILL. Mặc định Kubernetes là 30 giây; node có WAL lớn có thể cần lâu hơn để flush và dừng graceful. Đo shutdown time thực tế trong tải production-like, rồi đặt grace period lớn hơn thời gian quan sát với biên an toàn.

Ví dụ:

```yaml
spec:
  template:
    spec:
      terminationGracePeriodSeconds: 300
```

Tài liệu Enterprise lưu ý chart hiện không đặt giá trị này, nên Pod kế thừa 30 giây mặc định. Cần override trong `values.yaml` và xác minh log cho thấy node hoàn tất shutdown trước khi Pod bị kill.

Không đặt `influxdb3 remove node` trong `preStop` hook. Restart, reschedule, host reboot và rolling upgrade cần giữ node ID; remove node là thao tác decommission vĩnh viễn, có thể xóa catalog entry và object-store prefix sau khi hoàn tất.

### 8.2 PDB và node drain

Node drain từ `kubectl drain`, cluster autoscaler hoặc managed node-pool upgrade cũng evict Pod như rollout. Nếu nhiều ingester/querier bị drain đồng thời, cluster có thể mất capacity hoặc redundancy.

Dùng PDB để giới hạn voluntary disruption, ví dụ với ingester:

```yaml
ingester:
  podDisruptionBudget:
    enabled: true
    maxUnavailable: 1
```

Đặt PDB cho từng node mode theo chart values. Chart chỉ tạo PDB cho mode có hơn một replica; mode chỉ có một replica không được PDB bảo vệ. Với các mode đó, đặc biệt compactor, phải bảo đảm grace period đủ dài và lên lịch bảo trì có kiểm soát. PDB không ngăn mọi sự cố đồng thời như node crash hoặc zone outage; cần thêm failure-domain placement.

### 8.3 Scale-down khác restart

Giảm replica StatefulSet chỉ dừng Pod; node vẫn có trạng thái `stopped` trong catalog. Nếu muốn decommission, thực hiện theo thứ tự:

1. Giảm replica và chờ node dừng graceful.
2. Kiểm tra node state bằng `influxdb3 show nodes`.
3. Xác nhận node ở trạng thái `stopped`.
4. Chạy `influxdb3 remove node` theo đúng quy trình product.
5. Chờ catalog/object-store cleanup hoàn tất trước khi tái sử dụng node ID hoặc ordinal.

Không xóa PVC/object-store prefix hoặc reuse node ID khi node cũ còn ở trạng thái `removing`. `helm uninstall` cũng chỉ xóa Kubernetes resources; catalog và object storage vẫn có thể tồn tại. Việc cài lại cần dùng đúng node IDs và object-store configuration để reattach dữ liệu cũ.
## 9. Scale theo từng thành phần, không scale đồng loạt

InfluxDB Clustered cho phép điều chỉnh replica và resource của từng component thông qua `AppInstance` hoặc `values.yaml` của Helm chart. Không tự ý sửa trực tiếp StatefulSet/Deployment do controller quản lý; thay đổi ngoài nguồn cấu hình có thể bị controller reconcile hoặc tạo topology không nhất quán.

| Thành phần | Khi nào scale | Chiến lược khuyến nghị |
|---|---|---|
| Router | Nhiều write request đồng thời, request queue tăng | Scale ngang để tăng khả năng xử lý concurrent writes; tăng CPU nếu parse Line Protocol là bottleneck |
| Ingester | Write throughput, WAL pressure hoặc persistence backlog tăng | Ưu tiên scale dọc CPU/RAM và WAL storage; scale ngang khi cần phân tán write load, nhưng có thêm coordination overhead |
| Querier | Query concurrency cao hoặc query compute-intensive | Scale dọc để tăng CPU/memory/cache; scale ngang khi cần throughput cho nhiều query đồng thời |
| Compactor | Parquet compaction backlog tăng | Thường ưu tiên một replica với CPU/RAM lớn hơn; nhiều compactor có thể tăng throughput nhưng không hiệu quả bằng scale dọc trong cấu hình khuyến nghị |
| Garbage collector | GC dùng CPU/memory bất thường | Không scale ngang; chỉ xem xét tăng resource dọc khi có bằng chứng |
| Catalog service | Metadata access/availability bottleneck | Duy trì đúng 3 replicas theo khuyến nghị Clustered; scale dọc nếu cần |
| Catalog store (PostgreSQL) | Catalog latency, connection saturation, metadata pressure | Scale theo khả năng của PostgreSQL provider; ưu tiên dedicated, HA và đủ connection/IOPS |
| Object store | GET/PUT latency, throughput hoặc capacity bottleneck | Scale theo dịch vụ object storage, region, quota và network; không scale bằng cách thêm InfluxDB Pod |

Mốc mặc định ban đầu của InfluxDB Clustered là một Router, ba Ingesters, một Querier, một Compactor và một Garbage collector. Đây là baseline để bắt đầu kiểm thử; sizing production phải dựa vào workload thực tế. Tài liệu cũng nêu 3 Ingesters tạo redundancy cho write path. Không tự giảm số ingester chỉ để tiết kiệm tài nguyên nếu yêu cầu durability cần nhiều replica.

### 9.1 Scale ngang qua AppInstance

Ví dụ tăng số Ingester replicas trong AppInstance:

```yaml
apiVersion: kubecfg.dev/v1alpha1
kind: AppInstance
spec:
  package:
    spec:
      resources:
        ingester:
          requests:
            replicas: 6
```

Đây là đoạn minh họa phần cấu hình replica; file thật phải giữ đầy đủ các field và values phù hợp với version/package của cluster. Sau khi sửa AppInstance, apply bằng công cụ triển khai đang dùng. Nếu dùng Helm, sửa values rồi chạy Helm upgrade với chart version đã pin.

### 9.2 Không phải component nào cũng scale ngang

Garbage collector không được thiết kế cho distributed load và không nên scale ngang. Catalog store được quản lý ngoài AppInstance; scale theo PostgreSQL provider. Object store cũng nằm ngoài AppInstance và cần được đánh giá theo backend. Scale Querier để xử lý nhiều query không giải quyết được Catalog quá tải hoặc object storage chậm. Scale Ingester không giải quyết query bottleneck nếu Querier là thành phần bị nghẽn.





Một cluster chỉ có thể chịu lỗi nếu các dependency cũng có khả năng chịu lỗi tương ứng. Ba ingester trong ba Pod nhưng cùng nằm trên một node vật lý hoặc cùng phụ thuộc một zone/object-store endpoint duy nhất vẫn có failure domain chung. Dùng node pool, zone spread, anti-affinity và storage topology để tránh đặt các replica quan trọng cùng một miền lỗi.

## 10. Network, identity và bảo mật Kubernetes

### 10.1 Phân đoạn network

Tách traffic theo chức năng:

- Client/Telegraf/Grafana chỉ truy cập API endpoint qua Ingress/Service được công bố.
- Router giao tiếp với Ingester và Catalog theo port nội bộ do product quy định.
- Querier truy cập Ingester, Catalog service và object storage.
- Compactor truy cập object storage và Catalog.
- Pod InfluxDB truy cập PostgreSQL Catalog, object store, DNS và identity services theo dependency thực tế.
- Kubernetes control plane và node agents chỉ được cấp đường truy cập quản trị cần thiết.

Không expose trực tiếp các Pod nội bộ hoặc PostgreSQL/object storage ra Internet. Dùng NetworkPolicy để giới hạn east-west traffic theo namespace, service account và port. Kiểm tra policy sau khi cài chart vì policy quá chặt có thể làm health check hoặc replication traffic thất bại.

### 10.2 TLS và danh tính

InfluxDB Clustered yêu cầu chuẩn bị Ingress controller và TLS certificate. Tích hợp identity provider để quản lý quyền truy cập cluster; bật TLS cho API endpoint và các kết nối nội bộ theo mô hình bảo mật của môi trường. Kiểm tra hostname/SAN, certificate rotation, CA trust và thời gian hết hạn.

Dùng Kubernetes Secret hoặc secret manager integration cho:

- Registry pull credentials.
- InfluxDB admin token và client tokens.
- Object-store credentials hoặc workload identity references.
- PostgreSQL Catalog credentials.
- TLS certificate/private key.
- License material theo product.

Không commit secret plaintext vào Git hoặc values file. Phân quyền RBAC theo service account, tách operator/deployer khỏi application writer, và audit quyền đọc Secret. Nếu dùng cloud IAM role/workload identity, ưu tiên credential ngắn hạn thay vì access key tĩnh.

### 10.3 Requests, limits và scheduling

Đặt CPU/memory requests đủ để scheduler xếp Pod lên node phù hợp. Đặt limits dựa trên load test và đặc tính memory/CPU của từng component; limit quá thấp có thể gây throttling hoặc OOMKill, còn request quá thấp có thể khiến các Pod quan trọng bị xếp chung node quá tải.

Dùng node pool hoặc node affinity để đặt workload phù hợp với phần cứng:

- Ingester: CPU, memory và local SSD/WAL latency.
- Querier: CPU/memory và network tới object store.
- Compactor: CPU, memory và I/O cho compaction.
- Catalog service: network và latency tới PostgreSQL.
- Ingress/router: network throughput và connection capacity.

Phân tán replica qua node/zone bằng topology spread constraints hoặc pod anti-affinity khi product/chart hỗ trợ. Kiểm tra scheduler events và Pod placement sau mỗi lần scale; replica count cao không có ích nếu mọi Pod nằm trên cùng failure domain.

## 11. Upgrade, rollout và decommission có kiểm soát

### 11.1 Pin chart, image và product version

Pin InfluxDB version, Helm chart version, container image digest và values. Không dùng tag `latest` trong production. Lưu cấu hình AppInstance/values.yaml vào version control, review diff trước khi apply và ghi lại trạng thái trước/sau upgrade.

Với InfluxDB 3 Enterprise Helm chart, một chart-wide image tag có thể khiến tất cả node modes cùng rollout khi chạy một lệnh Helm upgrade. Kubernetes không tự sắp thứ tự upgrade giữa các StatefulSets. Dùng StatefulSet rolling-update partition để giữ các mode chưa đến lượt ở version cũ, rồi upgrade tuần tự theo thứ tự được tài liệu của đúng version khuyến nghị. Không giả định một `helm upgrade` mặc định tự tạo ra database rolling upgrade an toàn.

### 11.2 Kiểm soát disruption trong lúc upgrade

Trước rollout:

1. Xác minh cluster khỏe, không có backlog bất thường ở WAL/compaction.
2. Kiểm tra object store, Catalog và WAL volume.
3. Xác nhận backup/recovery point và quyền restore.
4. Đặt termination grace period theo shutdown time đã đo.
5. Bật PDB phù hợp cho node modes có nhiều replica.
6. Kiểm tra capacity còn lại để Pod mới được schedule khi Pod cũ dừng.
7. Theo dõi logs, node state và write/query SLO sau mỗi bước.

Sau mỗi node mode, chờ các node trở lại `running`, kiểm tra write/query path và mới chuyển sang mode tiếp theo. Không drain nhiều node quan trọng cùng lúc chỉ vì autoscaler hoặc managed node pool bắt đầu bảo trì. PDB hỗ trợ giới hạn voluntary disruption nhưng không thay thế kế hoạch cho zone outage hoặc node crash.

### 11.3 Thay host và decommission

Nếu thay host nhưng giữ dữ liệu, khởi động node mới với cùng node ID và object-store configuration theo quy trình Enterprise. Nếu decommission vĩnh viễn, stop node graceful, xác minh trạng thái `stopped`, sau đó mới remove. Không dùng thao tác remove cho restart/reschedule.

Với InfluxDB Clustered, chỉnh replica/component scale trong AppInstance và apply bằng kubectl/kubit/Helm theo công cụ đã chọn. Không tự chỉnh replica count trực tiếp trên StatefulSet do controller quản lý. Sau scale-down, kiểm tra catalog và resource cleanup thay vì chỉ quan sát số Pod giảm.
## 12. Kiểm chứng production readiness bằng workload thực tế

Không chọn số replica từ một con số chung. Trước khi go-live, xây workload đại diện và đặt tiêu chí chấp nhận đo được:

- Ingest: points/s, bytes/s, batch size, write p95/p99 và tỷ lệ lỗi/reject.
- Query: concurrency, query p95/p99, response bytes, time-range và tỷ lệ query timeout.
- Freshness: thời gian từ write acknowledgment tới khi dữ liệu có thể query.
- Durability: write behavior/WAL persistence và khả năng phục hồi sau restart.
- Storage: WAL disk latency/free space, object-store GET/PUT latency, throughput và throttling.
- Metadata: Catalog latency, PostgreSQL connections, CPU, memory và transaction pressure.
- Compaction: backlog, duration, Parquet file count/size và khả năng bắt kịp ingest.
- Kubernetes: Pod restart/OOM, CPU throttling, pending Pod, PVC attach/mount errors, node pressure và eviction.

### 12.1 Trình tự load test

1. **Baseline:** đo write-only và query-only khi không có workload nền gây nhiễu.
2. **Ramp:** tăng write rate/concurrency từng bước; ghi offered load và achieved load.
3. **Mixed workload:** ingest đồng thời dashboard queries, API reads và background processing.
4. **Burst:** mô phỏng thiết bị reconnect hoặc batch lớn dồn về trong thời gian ngắn.
5. **Soak:** giữ tải production-like đủ lâu để quan sát WAL, compaction, memory và storage growth.
6. **Failure:** restart một Pod/node, drain một worker node, kiểm tra mất một zone hoặc object-store throttling theo kịch bản an toàn.
7. **Upgrade:** chạy rolling upgrade trên staging, kiểm tra graceful shutdown, node identity và compatibility.
8. **Recovery:** phục hồi từ backup và đo RPO/RTO đã cam kết.

Mỗi test phải ghi version, chart, values/AppInstance, schema, data distribution, client version, resource request/limit, node type, storage class, region và query mix. Nếu đổi schema hoặc data distribution, phải chạy lại baseline.

### 12.2 Autoscaling cần tín hiệu đúng

CPU utilization đơn lẻ không phản ánh mọi bottleneck. Router có thể cần thêm CPU để parse Line Protocol; Ingester có thể bị giới hạn bởi WAL disk; Querier có thể bị giới hạn bởi object-store latency; Compactor có thể bị backlog dù CPU chưa chạm ngưỡng. Đặt scale policy dựa trên metrics của component và thử nghiệm có kiểm soát.

Với InfluxDB Clustered, scale replica/resource component qua AppInstance hoặc Helm values theo tài liệu sản phẩm. Kubernetes autoscaling có thể mở rộng worker nodes khi Pod cần thêm capacity, nhưng không nên tự ý scale component replicas bằng HPA nếu product controller yêu cầu quản lý qua AppInstance.

### 12.3 Điều kiện go-live

Chỉ đưa cluster vào production khi:

- Workload đạt write/query SLO ở peak dự kiến và còn headroom.
- Mất một Pod hoặc node không làm mất write durability đã cam kết.
- Node drain/upgrade không làm giảm redundancy dưới ngưỡng chấp nhận.
- WAL và compaction backlog có thể hồi phục sau burst.
- PostgreSQL Catalog và object storage có HA/backup/monitoring riêng.
- Restore drill và quy trình credential rotation đã được thử.
- Alerting phát hiện sớm lỗi Pod, volume, Catalog, object storage và capacity.
- Đội vận hành có runbook cho scale, upgrade, drain, restore và decommission.
## 13. Khung quyết định: chọn Kubernetes và product phù hợp

| Nhu cầu | Lựa chọn nên đánh giá | Lý do và giới hạn |
|---|---|---|
| Muốn OSS, một node, edge hoặc non-critical | InfluxDB 3 Core | Open source, single-node; Kubernetes chỉ quản lý Pod/PVC, không tạo HA database |
| Đang dùng InfluxDB OSS 2.x và cần Flux | Tiếp tục OSS 2.x hoặc lập kế hoạch migration | OSS v2 là single-node; StatefulSet/PVC hỗ trợ vận hành nhưng không cluster |
| Có hệ thống InfluxDB 1.x OSS | Giữ một node hoặc đánh giá Enterprise/migration | OSS 1.13 không clustering; không nhân bản Pod để tạo HA |
| Cần clustered database self-managed và hỗ trợ thương mại | InfluxDB 3 Enterprise | Có single-node/multi-node; Helm chart Enterprise hiện ở beta nên cần kiểm tra support/release trước production |
| Bắt buộc chạy InfluxDB cluster trên Kubernetes, muốn AppInstance/kubit | InfluxDB Clustered | Product thương mại Kubernetes-managed, có external Catalog, object store, WAL storage và ingress |
| Muốn InfluxDB 3 nhưng không muốn vận hành Kubernetes/database nodes | InfluxDB 3 Cloud hoặc Cloud Serverless | Nhà cung cấp vận hành hạ tầng; cần đánh giá API, region, SLA, quota, security và chi phí |
| Đang dùng InfluxDB 1 Enterprise cluster | Đánh giá giữ product hoặc migration có kế hoạch | Cần tính tương thích InfluxQL, Kapacitor, data migration và vận hành cluster hiện hữu |

### 13.1 Khi nào Kubernetes là lựa chọn phù hợp?

Kubernetes phù hợp khi tổ chức đã có platform team và quy trình vận hành cluster; cần chuẩn hóa deployment/upgrade/observability; có khả năng cung cấp persistent storage, object storage, PostgreSQL HA, ingress/TLS và network policy; đồng thời có workload đủ lớn để hưởng lợi từ việc scale component độc lập.

Không nên chọn Kubernetes chỉ vì muốn "thêm replica". Với single-node product, Kubernetes có thể tự động reschedule Pod sau lỗi host nhưng không cung cấp database failover. Nếu ứng dụng nhỏ, một instance đủ tải và đội ngũ không có năng lực vận hành Kubernetes, VM/bare metal hoặc dịch vụ managed có thể giảm nhiều lớp phức tạp.

### 13.2 Các chi phí ẩn cần đưa vào đánh giá

- Chi phí và năng lực vận hành Kubernetes control plane, node pools, CNI, CSI và ingress.
- Object storage, PostgreSQL Catalog, WAL disks, backup, network egress và request costs.
- License/support của InfluxDB Enterprise hoặc InfluxDB Clustered.
- Nhân lực xử lý upgrade, certificate, secret rotation, node lifecycle và incident.
- Khả năng test restore và DR cho cả database lẫn dependency bên ngoài.
- Chi phí observability và load testing để biết khi nào cần scale.

So sánh tổng chi phí sở hữu và thời gian phục hồi, không chỉ so giá CPU/RAM của Pod.
## 14. Sai lầm thường gặp khi triển khai InfluxDB trên Kubernetes

1. **Tăng replicas của OSS/Core để giả lập HA.** Mỗi Pod có thể trở thành database riêng hoặc cùng truy cập volume không được hỗ trợ; chọn product clustered trước.
2. **Dùng Deployment cho node cần stable identity.** Pod name thay đổi có thể tạo node entry mới trong catalog; dùng StatefulSet theo hướng dẫn Enterprise.
3. **Giữ termination grace period mặc định 30 giây.** WAL lớn có thể chưa flush xong khi Kubernetes gửi SIGKILL.
4. **Gọi remove node trong preStop.** Một rollout bình thường có thể biến thành decommission vĩnh viễn.
5. **Scale trực tiếp StatefulSet do controller quản lý.** Với InfluxDB Clustered, thay replica/resource trong AppInstance hoặc Helm values.
6. **Coi Pod Running là cluster healthy.** Catalog, object storage, WAL, query path và client ingest có thể đang lỗi.
7. **Đặt tất cả replica trên cùng node/zone.** Một sự cố hạ tầng có thể làm mất toàn bộ capacity hoặc write redundancy.
8. **Dùng PVC chậm cho WAL.** Write latency và backlog có thể tăng dù CPU còn thấp.
9. **Bỏ qua PostgreSQL Catalog hoặc object storage.** Đây là dependency trọng yếu, có vòng đời, HA và backup riêng.
10. **Nhầm chart Enterprise với chart Clustered.** Tên, AppInstance/operator, values, license và support lifecycle khác nhau.
11. **Dùng chart beta mà không đánh giá upgrade.** Pin version, test staging, đọc release notes và xác nhận support scope.
12. **Dùng secret plaintext trong Git/values.** Secret có thể bị lộ qua repository, CI logs hoặc Helm release metadata.
13. **Autoscale chỉ theo CPU.** Không phát hiện được WAL disk, Catalog, object storage hoặc compaction bottleneck.
14. **Cho rằng Helm uninstall xóa toàn bộ database.** Object storage/catalog có thể còn tồn tại; phải có quy trình decommission riêng.
15. **Không chạy restore drill hoặc failure test.** Backup/HA chỉ có giá trị khi đã chứng minh được phục hồi trong mục tiêu đã đặt.
## 15. Ví dụ kiến trúc tham khảo cho workload production

Giả sử một hệ thống thu thập metrics từ nhiều nhà máy, ingest liên tục và phục vụ dashboard đồng thời. Đội vận hành đã có Kubernetes multi-zone, PostgreSQL service được quản lý, object storage và quy trình SRE. Một phương án để thử nghiệm là InfluxDB Clustered:

- Namespace riêng cho InfluxDB và kubit/operator.
- Ingress endpoint có TLS, DNS và identity integration.
- Router/Ingester/Querier được đặt ở các node pool phù hợp; replica phân tán qua failure domains.
- Ingester có local/attached SSD volume cho WAL, tách PVC theo Pod.
- Object storage riêng cho Parquet với IAM policy giới hạn.
- PostgreSQL-compatible Catalog store chạy dedicated và có backup/HA riêng.
- Catalog service có replica theo cấu hình được tài liệu khuyến nghị.
- Compactor có CPU/memory đủ để không tạo backlog; Garbage collector không scale ngang.
- PDB và termination grace period phù hợp cho các node modes.
- Telegraf và ứng dụng chỉ truy cập API qua endpoint được công bố; token và TLS secret được quản lý tập trung.

Mẫu sizing trong tài liệu prerequisite có profile tham khảo với nhóm Router/Ingester x3, ba Querier và một Compactor, cùng Catalog store và Kubernetes control plane. Mẫu này dùng làm baseline load test; có thể khác cấu hình mặc định ban đầu của cluster (một Router, ba Ingester, một Querier, một Compactor, một Garbage collector). Không sao chép số replica mà chưa chạy thử workload thực tế.

Nếu workload chủ yếu là edge gateway nhỏ, chỉ một node và không yêu cầu failover database, InfluxDB 3 Core trên một StatefulSet/PVC có thể đơn giản hơn. Nếu workload cần HA nhưng đội không muốn vận hành Kubernetes, đánh giá InfluxDB 3 Cloud. Cùng một nhu cầu time-series có thể dẫn tới kiến trúc khác nhau tùy yêu cầu availability và năng lực vận hành.
## 16. Checklist đánh giá trước khi chọn và triển khai

- [ ] Đã xác định InfluxDB product, edition, version và storage engine.
- [ ] Đã xác nhận product có hỗ trợ clustering/HA, không suy luận từ số Pod.
- [ ] Đã phân biệt InfluxDB 3 Clustered với chart InfluxDB 3 Enterprise.
- [ ] Đã xác nhận trạng thái beta/support và license của chart/product.
- [ ] Đã xác định Kubernetes version, kubectl/Helm/kubit version và quyền RBAC.
- [ ] Đã chọn nguồn cấu hình chính: AppInstance hoặc Helm values.
- [ ] Đã pin chart version, image version/digest và lưu cấu hình version control.
- [ ] Đã chuẩn bị ingress, DNS, TLS và network policies.
- [ ] Đã chuẩn bị object storage và xác minh consistency, IAM, capacity, latency.
- [ ] Đã chuẩn bị PostgreSQL Catalog riêng và kế hoạch HA/backup.
- [ ] Đã cấp local/attached high-speed storage cho Ingester WAL.
- [ ] Đã kiểm tra PVC/storage class, attach/mount, IOPS và failure behavior.
- [ ] Đã dùng StatefulSet/stable node ID cho node Enterprise cần giữ identity.
- [ ] Đã phân tán replica qua node/zone/failure domains.
- [ ] Đã đặt CPU/memory requests và limits theo load test.
- [ ] Đã đặt termination grace period theo shutdown/WAL flush time.
- [ ] Đã cấu hình PDB cho node modes có nhiều replica.
- [ ] Đã scale component qua AppInstance/Helm values theo đúng product.
- [ ] Đã có metrics cho Router, Ingester/WAL, Querier, Catalog, object store và Compactor.
- [ ] Đã kiểm thử write-only, query-only, mixed workload, burst và soak.
- [ ] Đã thử node restart, drain và rolling upgrade trên staging.
- [ ] Đã xác minh scale-down/restart/decommission là các thao tác riêng.
- [ ] Đã kiểm thử backup/restore cho database và dependency ngoài cluster.
- [ ] Đã quản lý tokens, TLS keys, registry credentials và object-store secrets an toàn.
- [ ] Đã có runbook, on-call ownership, RPO/RTO và ngưỡng cảnh báo.
- [ ] Đã xác nhận workload đạt SLO và còn headroom trước khi go-live.
## 17. Kết luận

Kubernetes là nền tảng điều phối workload, không phải cơ chế clustering tự động cho InfluxDB. Trước tiên phải chọn đúng product và edition: InfluxDB OSS 1.13, OSS 2.x và InfluxDB 3 Core là single-node; InfluxDB 1 Enterprise có clustered offering; InfluxDB 3 Enterprise hỗ trợ self-managed multi-node; InfluxDB Clustered là product thương mại Kubernetes-managed; Cloud là lựa chọn managed khi không muốn tự vận hành cluster.

Khi chọn InfluxDB Clustered, phải đánh giá cả Kubernetes và dependency ngoài cluster: ingress/TLS, PostgreSQL Catalog, object storage cho Parquet, WAL storage cho Ingester, IAM và registry. Chọn kubectl, kubit hoặc Helm theo quyền, môi trường air-gapped và chuẩn vận hành của tổ chức. Scale từng component theo bottleneck; không scale đồng loạt hoặc chỉnh replica ngoài AppInstance/controller.

Với InfluxDB 3 Enterprise trên Kubernetes, stable node ID, StatefulSet, graceful shutdown, PDB và rollout sequencing là điều kiện quan trọng để tránh tạo node stale hoặc mất write chưa flush. Chart Enterprise hiện được tài liệu đánh dấu beta, nên phải kiểm tra support status và upgrade path. Chỉ đưa hệ thống vào production sau khi load test, failure test, restore drill và runbook chứng minh được SLO/RPO/RTO.

### Tài liệu tham khảo chính thức

- [Which InfluxDB 3 should I use? — Product selection](https://docs.influxdata.com/influxdb3/which-influxdb-3/).
- [InfluxDB 1 OSS — High availability and clustering](https://docs.influxdata.com/influxdb/v1/high_availability/).
- [InfluxDB OSS 2.x — Install, including Kubernetes StatefulSet example](https://docs.influxdata.com/influxdb/v2/install/).
- [InfluxDB 3 Enterprise — Deploy on Kubernetes with Helm](https://docs.influxdata.com/influxdb3/enterprise/install/kubernetes/).
- [InfluxDB 3 Enterprise — Node lifecycle and Kubernetes/StatefulSet guidance](https://docs.influxdata.com/influxdb3/enterprise/admin/node-lifecycle/).
- [InfluxDB Clustered — Install and deploy](https://docs.influxdata.com/influxdb3/clustered/install/).
- [InfluxDB Clustered — Prerequisites and sizing](https://docs.influxdata.com/influxdb3/clustered/install/set-up-cluster/prerequisites/).
- [InfluxDB Clustered — Choose deployment tool and configure AppInstance](https://docs.influxdata.com/influxdb3/clustered/install/set-up-cluster/configure-cluster/).
- [InfluxDB Clustered — Scale your cluster](https://docs.influxdata.com/influxdb3/clustered/admin/scale-cluster/).
- [InfluxDB Clustered — Storage engine architecture](https://docs.influxdata.com/influxdb3/clustered/reference/internals/storage-engine/).
