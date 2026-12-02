# Theo dõi độ trễ API, sức khỏe etcd và hoạt động controller

## Mục tiêu

Trong chương **Vận hành control plane**, việc một Pod chưa được tạo, Deployment rollout chậm hoặc lệnh `kubectl` phản hồi lâu không nhất thiết bắt nguồn từ Node hoặc ứng dụng. Kubernetes vận hành theo **trạng thái mong muốn**: kube-apiserver tiếp nhận và xử lý yêu cầu, etcd lưu trạng thái cluster, controller liên tục quan sát chênh lệch giữa `spec` và `status` rồi thực hiện hành động hội tụ. Khi một mắt xích chậm hoặc không khả dụng, nhiều workload cùng bị ảnh hưởng.

Sau bài này, bạn có thể:

- Phân biệt **API availability**, **độ trễ xử lý API**, **độ trễ mạng từ client**, **độ trễ lưu trữ etcd** và **độ trễ reconcile của controller**.
- Đọc `/livez`, `/readyz`, số lỗi API, phân vị latency và metrics liên quan API Priority and Fairness (APF), khi cluster cho phép truy cập.
- Nhận biết tín hiệu sức khỏe etcd: quorum/leader, proposal, WAL fsync, backend commit, database size và alarm.
- Theo dõi khả năng reconcile qua `observedGeneration`, condition, Event, leader election, workqueue depth/retry/latency của controller.
- Khoanh vùng tình huống API chậm, etcd mất quorum, admission webhook gây nghẽn hoặc controller không hội tụ.
- Xây dựng bảng kiểm chỉ đọc, cảnh báo có ngữ cảnh và nguyên tắc can thiệp an toàn cho cả cluster tự quản lý lẫn managed Kubernetes.

Phạm vi bài gắn với mục tiêu module Kubernetes: triển khai, cập nhật, giám sát và khắc phục sự cố workload trên cluster, bảo đảm sự hội tụ của Pod, Deployment, Service và các tài nguyên liên quan.

## 1. Ba mắt xích của control plane

```mermaid
flowchart LR
    C["kubectl / controller / client"] --> A["kube-apiserver<br/>API, authn/authz, admission, APF"]
    A <-->|"đọc và ghi trạng thái"| E["etcd<br/>quorum, WAL, backend DB"]
    M["kube-controller-manager<br/>reconcile nhiều controller"] <-->|"watch / GET / UPDATE"| A
    S["kube-scheduler<br/>chọn Node cho Pod"] <-->|"watch / bind"| A
    A --> W["Đối tượng API<br/>spec / status / conditions"]
    W --> N["Kubelet, Node, workload"]
```

Ba lớp có vai trò khác nhau:

| Lớp | Chức năng chính | Triệu chứng khi gặp vấn đề | Tín hiệu cần ưu tiên |
| --- | --- | --- | --- |
| **kube-apiserver** | Cổng vào API, xác thực/phân quyền, admission, điều phối request, đọc/ghi dữ liệu | `kubectl` timeout, HTTP 429/5xx, API call chậm, watch gián đoạn | `/readyz`, request rate/error, latency theo verb/resource, inflight/APF |
| **etcd** | Lưu trữ nhất quán các đối tượng trạng thái của control plane | Lệnh đọc/ghi dữ liệu có thể chậm hoặc lỗi; controller không cập nhật được trạng thái | Quorum/leader, latency WAL fsync và backend commit, pending proposals, database size/alarm |
| **Controller** | Quan sát và điều chỉnh tài nguyên để trạng thái thực hội tụ về mong muốn | Deployment thiếu replica, status không cập nhật, Pod không được thay thế | Conditions, `observedGeneration`, Event, controller logs, workqueue depth/retry/processing latency |

**Scheduler** cũng là thành phần control plane quan trọng nhưng có nhiệm vụ riêng: chọn Node cho Pod đang chờ scheduling. Pod `Pending` vì thiếu CPU, taint hoặc affinity có thể xuất hiện ngay cả khi API, etcd và controller đều khỏe. Vì vậy, khi điều tra phải xác định **bước nào đang nghẽn** thay vì coi mọi độ trễ là “control plane chậm”.

Một sự cố backend có thể lan truyền: etcd I/O chậm khiến API ghi dữ liệu chậm, làm queue request tăng, khiến controller cập nhật chậm và cuối cùng Deployment không đạt số replica mong muốn. Ngược lại, controller lỗi riêng lẻ có thể gây chậm hội tụ dù API và etcd vẫn hoạt động bình thường.

## 2. Tiền kiểm: đúng cluster, quyền và mô hình triển khai

Trước khi đọc metrics hoặc log:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes
kubectl get --raw='/readyz'
```

Các lệnh này chỉ dùng để đọc. Trên cluster có RBAC hoặc endpoint được bảo vệ, `get --raw` có thể trả `Forbidden` hoặc không được cung cấp qua API endpoint bạn đang truy cập; điều đó **chưa đủ** để kết luận control plane hỏng. Nếu `kubectl cluster-info` không kết nối được, cần kiểm tra DNS/TLS, VPN, proxy, API load balancer và mạng từ máy đang dùng trước khi kết luận API server không khỏe.

### 2.1. Cluster tự quản lý và managed Kubernetes khác nhau

| Khả năng quan sát | Cluster tự quản lý | Managed Kubernetes |
| --- | --- | --- |
| `kubectl get`, `describe`, status/conditions | Thường có theo RBAC | Thường có theo RBAC |
| `/readyz` và `/livez` qua API endpoint | Có thể truy cập nếu được cho phép | Tùy nhà cung cấp và quyền |
| Metrics kube-apiserver | Có thể scrape từ control plane có cấu hình bảo mật phù hợp | Có thể chỉ được xuất qua dịch vụ monitoring do nhà cung cấp hỗ trợ |
| Metrics/logs etcd | Có thể truy cập qua thành phần control plane được quản trị | Thường không truy cập trực tiếp etcd |
| Metrics/logs kube-controller-manager | Có thể cấu hình scrape secure endpoint | Có thể bị ẩn hoặc cung cấp dưới dạng log/metric tổng hợp |
| Quyền sửa tham số, restart thành phần | Phụ thuộc vai trò quản trị | Thường do nhà cung cấp vận hành, người dùng không có quyền |

**Không có lệnh `kubectl get etcd-health` hay `kubectl get controller-workqueue` chuẩn áp dụng được cho mọi cluster.** Độ bao phủ phụ thuộc cấu hình telemetry, cơ chế bảo vệ endpoint, RBAC và loại sản phẩm. Khi dữ liệu không khả dụng, ghi nhận rõ giới hạn quan sát rồi dùng status, Event, log và chỉ số do nền tảng hỗ trợ.

## 3. Đo độ trễ và tỷ lệ lỗi của kube-apiserver

### 3.1. Availability không đồng nghĩa latency tốt

Hai endpoint kiểm tra sức khỏe API thường gặp:

- `/livez`: liveness của tiến trình API server; hữu ích cho nhận biết thành phần có nên được khởi động lại bởi cơ chế quản lý tương ứng hay không.
- `/readyz`: mức sẵn sàng xử lý lưu lượng; có thể gồm các check phụ thuộc như kết nối storage/etcd và hook hoàn tất khởi tạo.

Ví dụ:

```bash
kubectl --request-timeout=5s get --raw='/livez'
kubectl --request-timeout=5s get --raw='/readyz'
kubectl --request-timeout=5s get --raw='/readyz?verbose'
```

Kết quả `ok` tại `/readyz` cho biết readiness check tại thời điểm gọi đạt, **không bảo đảm mọi API request có latency thấp**, không thay thế giám sát tỷ lệ lỗi và không phải kết luận về khả dụng đầu cuối của ứng dụng. Với cluster có nhiều kube-apiserver đặt sau load balancer, một request có thể chỉ đi tới **một instance**; cần kiểm tra từng instance qua telemetry của control plane nếu có.

Khi API không đáp ứng, chính lệnh `kubectl get --raw` cũng có thể không chạy được. Khi đó dùng health metric/log của load balancer hoặc công cụ của nhà cung cấp.

### 3.2. Phân biệt các dạng độ trễ

| Độ trễ | Phần đo được | Khi nào tăng |
| --- | --- | --- |
| **Client-observed latency** | Thời gian từ ứng dụng/`kubectl` gửi request đến khi nhận phản hồi | Mạng, TLS, proxy, load balancer, retry, API processing |
| **API request latency** | Thời gian server xử lý request theo cách instrumented của kube-apiserver | Admission, queue, storage, handler, kích thước object/request |
| **APF queue wait** | Thời gian request chờ được nhận xử lý khi API Priority and Fairness áp dụng | Tải API cao, chia sẻ priority level, request concurrency |
| **Etcd operation latency** | Thời gian etcd xử lý các thao tác và commit liên quan | Disk fsync, CPU, network giữa etcd members, quorum, DB |
| **Controller reconcile latency** | Thời gian controller xử lý trạng thái mới, đưa ra thay đổi và quan sát kết quả | Workqueue backlog, retry, API errors, logic controller, dependency |

Một request `LIST` nhiều đối tượng có thể chậm khác `GET` một đối tượng. API `WATCH` là kết nối lâu dài; không nên gộp ý nghĩa thời lượng của watch với thời gian đọc/ghi ngắn khi đánh giá p99 của API.

### 3.3. Metrics và truy vấn PromQL

Khi hệ thống monitoring đã thu thập metrics kube-apiserver, một số chỉ số thường gặp là:

| Metric | Loại | Cách đọc |
| --- | --- | --- |
| `apiserver_request_total` | Counter | Số yêu cầu theo `verb`, `resource`, `code` và các nhãn đang được xuất |
| `apiserver_request_duration_seconds_bucket` | Histogram buckets | Ước lượng phân vị p50/p95/p99 request latency |
| `apiserver_current_inflight_requests` | Gauge | Số yêu cầu đang được xử lý đồng thời theo nhóm liên quan |
| Các metric `apiserver_flowcontrol_*` | Counter/histogram/gauge tùy metric | Request chờ, bị từ chối hoặc chịu APF flow control, nếu phiên bản/cấu hình cung cấp |
| Metrics admission webhook | Histogram/counter tùy phiên bản | Thời gian chờ webhook, lỗi hoặc từ chối request |

**Tên metrics và labels có thể thay đổi theo phiên bản Kubernetes và chính sách xuất metrics.** Hãy xác nhận metric thực tế trong Prometheus/monitoring trước khi sao chép dashboard hoặc alert.

Ước lượng p99 của các thao tác API phổ biến, tách theo verb và resource:

```promql
histogram_quantile(
  0.99,
  sum by (le, verb, resource) (
    rate(apiserver_request_duration_seconds_bucket{
      verb=~"GET|LIST|POST|PUT|PATCH|DELETE"
    }[5m])
  )
)
```

Đơn vị kết quả là **giây**. Kết quả có ý nghĩa khi có đủ traffic trong cửa sổ quan sát và bucket phù hợp; nhóm có rất ít request có thể cho p99 nhiễu. Khi chạy nhiều API server, tổng hợp series từ các instance đúng cách nhưng vẫn giữ phân tách resource/verb hoặc priority level để không che một nhóm request bị lỗi.

Tỷ lệ HTTP 5xx theo verb/resource:

```promql
sum by (verb, resource) (
  rate(apiserver_request_total{code=~"5.."}[5m])
)
/
clamp_min(
  sum by (verb, resource) (
    rate(apiserver_request_total[5m])
  ),
  0.000001
)
```

Truy vấn này tính tỷ lệ xấp xỉ trong các nhóm được chọn. Cần xem đồng thời **request rate tuyệt đối** vì mẫu số rất nhỏ có thể làm tỷ lệ trông nghiêm trọng; lỗi 4xx như `403`, `404` hoặc `429` có ngữ nghĩa khác 5xx. HTTP `429 Too Many Requests` có thể liên quan APF/throttling và cần kiểm tra riêng, không được tự xem là etcd lỗi.

Lưu lượng API theo verb/resource:

```promql
sum by (verb, resource) (
  rate(apiserver_request_total[5m])
)
```

Số request đang xử lý:

```promql
sum by (request_kind) (
  apiserver_current_inflight_requests
)
```

Nhãn `request_kind` có thể khác ở phiên bản metric thực tế; xem nhãn trước khi dùng query. Với APF, kiểm tra chỉ số request wait/rejected theo priority level và flow schema nếu hệ thống có xuất; queue tăng kèm 429 hoặc latency tăng là dấu hiệu cần điều tra, **không tự xác nhận** nguyên nhân là thiếu CPU.

### 3.4. Tại sao API chậm?

| Tín hiệu | Giả thuyết ưu tiên | Bằng chứng cần tìm |
| --- | --- | --- |
| API p99 tăng trên nhiều resource và nhiều verb, etcd commit/fsync chậm | Nút thắt storage/etcd | Etcd leader/quorum, WAL/backend latency, disk metrics |
| Chỉ request `CREATE`/`UPDATE`/`PATCH` chậm, liên quan một nhóm resource | Admission webhook, validation, storage của resource tương ứng | Webhook timeout/error, audit/log API, request latency theo resource |
| Queue APF tăng, 429 tăng khi request rate lớn | Quá tải hoặc phân bổ priority/concurrency chưa phù hợp | APF metrics, API client gây burst, thay đổi traffic |
| `kubectl` từ một máy chậm nhưng API metrics bình thường | Kết nối client → API server/load balancer, DNS/proxy | RTT, timeout, TLS, mạng, ảnh hưởng theo client |
| `LIST` lớn chậm, `GET` bình thường | Chi phí xử lý dữ liệu/query/page, quá nhiều đối tượng | Kích thước list, pagination, watch/cache, traffic từ controller |
| API requests thành công nhưng Deployment không hội tụ | Controller hoặc scheduler/workload dependency | `observedGeneration`, condition, workqueue, Pod Events |

Thứ tự kiểm tra tốt là **xác định nhóm request chậm**, đối chiếu request rate/lỗi, sau đó nhìn sang APF, admission và etcd. Không tăng timeout chung hoặc restart control plane khi chưa có bằng chứng.

## 4. Sức khỏe etcd: quorum, leader, disk và dữ liệu

### 4.1. etcd và yêu cầu quorum

Etcd là kho key-value nhất quán dựa trên thuật toán đồng thuận Raft. Các thành viên voting phải đạt **quorum** để cluster xử lý các thao tác cần đồng thuận. Số lỗi thành viên tối đa có thể chịu trước khi mất quorum thường là:

```text
quorum = floor(N / 2) + 1
số thành viên voting có thể mất = N - quorum
```

| Số thành viên voting | Quorum | Số thành viên có thể mất mà vẫn còn quorum |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |

Không phải cứ một member `healthy` nghĩa là cluster có quorum; phải xét **toàn nhóm voting**, leader và khả năng liên lạc với nhau. Các thành viên đặt trong cùng một zone hoặc cùng nhóm đĩa cũng có thể chịu lỗi đồng thời. Bổ sung member không phải lúc nào cũng tăng chịu lỗi và thao tác membership sai có thể khiến quorum mất, do đó là công việc quản trị cần kế hoạch riêng.

### 4.2. Những metrics etcd đáng theo dõi

| Metric thường gặp | Tín hiệu |
| --- | --- |
| `etcd_server_has_leader` | Member hiện có nhận biết leader hay không; `0` là tín hiệu cần điều tra |
| `etcd_server_leader_changes_seen_total` | Số lần member quan sát leader thay đổi; tăng bất thường có thể cho thấy mất ổn định |
| `etcd_server_proposals_pending` | Số proposal chờ xử lý; tăng kéo dài có thể chỉ ra nghẽn |
| `etcd_server_proposals_failed_total` | Proposal thất bại; cần phân tích đồng thời quorum/leader |
| `etcd_disk_wal_fsync_duration_seconds_bucket` | Độ trễ đồng bộ WAL xuống storage |
| `etcd_disk_backend_commit_duration_seconds_bucket` | Độ trễ commit backend database |
| `etcd_mvcc_db_total_size_in_bytes` | Dung lượng backend database theo phiên bản etcd |

Trên các phiên bản etcd khác nhau, metric size/debug hoặc labels có thể thay đổi. Một số metric có thể được kube-apiserver hoặc dịch vụ monitoring nhà cung cấp đổi tên, không xuất trực tiếp. Ngoài ra, metrics từ **một member** không thay thế việc quan sát **mọi member**.

Ví dụ truy vấn p99 fsync WAL (PromQL):

```promql
histogram_quantile(
  0.99,
  sum by (le, instance) (
    rate(etcd_disk_wal_fsync_duration_seconds_bucket[5m])
  )
)
```

Ví dụ truy vấn p99 backend commit:

```promql
histogram_quantile(
  0.99,
  sum by (le, instance) (
    rate(etcd_disk_backend_commit_duration_seconds_bucket[5m])
  )
)
```

Kết quả là giây. Kết hợp với disk I/O latency, `proposals_pending`, leader changes và API request p99 để xác định ảnh hưởng. **Không đặt ngưỡng alert tùy ý cho mọi cụm**; phải dựa vào SLO, baseline, quy mô cluster và hướng dẫn của nền tảng.

### 4.3. Kiểm tra endpoint health/status khi có quyền etcd

Trong cluster tự quản lý, người có quyền admin control plane đôi khi có thể dùng `etcdctl` với client certificate hợp lệ để kiểm tra tình trạng etcd. Ví dụ dưới đây **chỉ là mẫu lệnh**, không phải lệnh thực thi trực tiếp từ workstation thông thường:

```bash
etcdctl \
  --endpoints=https://127.0.0.1:2379 \
  --cacert=/path/to/etcd-ca.crt \
  --cert=/path/to/etcd-client.crt \
  --key=/path/to/etcd-client.key \
  endpoint health

etcdctl \
  --endpoints=https://127.0.0.1:2379 \
  --cacert=/path/to/etcd-ca.crt \
  --cert=/path/to/etcd-client.crt \
  --key=/path/to/etcd-client.key \
  endpoint status --write-out=table

etcdctl \
  --endpoints=https://127.0.0.1:2379 \
  --cacert=/path/to/etcd-ca.crt \
  --cert=/path/to/etcd-client.crt \
  --key=/path/to/etcd-client.key \
  alarm list
```

`127.0.0.1:2379` chỉ đúng nếu đang chạy ở nơi endpoint etcd lắng nghe trên localhost; thay bằng endpoint hợp lệ theo cấu hình cluster. Đừng đưa client key/certificate vào log, ticket hoặc kho mã. Với cụm etcd nhiều member, đánh giá **từng endpoint** và quorum, không chỉ một endpoint gần nhất. Tài liệu và lệnh sẵn dùng khác nhau giữa phiên bản etcd và sản phẩm managed.

Các lệnh `endpoint health`, `endpoint status`, `alarm list` được dùng để **đọc** tình trạng. Các thao tác `member remove`, `defrag`, `compact`, thay quota hoặc phục hồi snapshot **có tác động vận hành** và không thuộc quy trình chẩn đoán chỉ đọc của bài này.

### 4.4. Các kịch bản lỗi etcd quan trọng

**Mất quorum hoặc leader không ổn định.** API có thể báo lỗi lưu trạng thái, timeout hoặc không thực hiện được thao tác ghi. Kiểm tra leader changes, `has_leader`, đường mạng giữa member, tình trạng máy/volume của từng member và yêu cầu quorum. Không thay đổi membership khi chưa xác định được số voting member còn hoạt động và kế hoạch phục hồi.

**WAL fsync hoặc backend commit chậm.** API request ghi dữ liệu có thể tăng latency dù HTTP endpoint `/livez` còn hoạt động. Kiểm tra latency storage, IOPS, disk saturation và sự trùng khớp thời gian với API p99. Không kết luận etcd lỗi chỉ vì CPU kube-apiserver cao.

**Database tăng nhanh hoặc alarm quota.** API ghi dữ liệu có thể bị giới hạn khi backend đạt mức dung lượng cấu hình; cần xem DB size, alarm, tốc độ tăng dữ liệu và hướng dẫn của nhà cung cấp. Compact/defrag là thao tác cần bảo trì được đánh giá trước, đặc biệt trên cluster đang phục vụ production.

**Etcd không quan sát trực tiếp được.** Trên managed Kubernetes, có thể chỉ có chỉ số API latency và sự kiện của nền tảng. Khi nghi vấn etcd, ghi lại timeline, request failures và metrics liên quan để trao đổi với đội vận hành control plane hoặc nhà cung cấp; không tự coi thiếu metrics etcd là cluster hỏng.

## 5. Theo dõi hoạt động controller và tiến độ reconcile

### 5.1. Controller điều khiển theo `spec` và `status`

Controller thường lặp lại quy trình:

1. Đọc/watch đối tượng liên quan từ API server.
2. So sánh trạng thái hiện tại với trạng thái mong muốn trong `spec`.
3. Tạo, sửa hoặc xóa tài nguyên thích hợp thông qua API.
4. Cập nhật `status`, condition và sự kiện liên quan khi cần; tiếp tục retry nếu thất bại.

```mermaid
flowchart TD
    A["Deployment spec đổi<br/>metadata.generation tăng"] --> B["Controller nhận watch/queue item"]
    B --> C["Reconcile với ReplicaSet/Pod hiện tại"]
    C --> D["Gửi request tới kube-apiserver"]
    D --> E["Trạng thái quan sát cập nhật"]
    E --> F["observedGeneration và conditions"]
    F --> G{"Đã hội tụ?"}
    G -- "Chưa" --> B
    G -- "Rồi" --> H["Ready/Available theo mục tiêu"]
```

Nếu API/etcd chậm, controller có thể không ghi được thay đổi. Nhưng khi API request metrics bình thường mà `observedGeneration` hoặc workqueue tăng mãi, cần điều tra controller/logic/ràng buộc workload thay vì đổ lỗi cho etcd.

### 5.2. Dùng đối tượng API để phát hiện reconcile chậm

Ví dụ Deployment `checkout-api` trong namespace `shop`:

```bash
kubectl get deployment checkout-api -n shop -o wide
kubectl describe deployment checkout-api -n shop

# So phiên bản spec với phiên bản controller đã xử lý
kubectl get deployment checkout-api -n shop \
  -o jsonpath='{.metadata.generation}{" desired / "}{.status.observedGeneration}{" observed\n"}'

# Số replica mong muốn và đang sẵn sàng
kubectl get deployment checkout-api -n shop \
  -o jsonpath='{.spec.replicas}{" desired; "}{.status.updatedReplicas}{" updated; "}{.status.readyReplicas}{" ready; "}{.status.availableReplicas}{" available\n"}'

# Điều kiện controller báo cáo
kubectl get deployment checkout-api -n shop \
  -o jsonpath='{range .status.conditions[*]}{.type}{"\t"}{.status}{"\t"}{.reason}{"\t"}{.message}{"\n"}{end}'

kubectl rollout status deployment/checkout-api -n shop --timeout=90s
```

Đọc đúng ý nghĩa:

| Quan sát | Hướng suy luận |
| --- | --- |
| `observedGeneration < metadata.generation` kéo dài | Controller chưa quan sát/xử lý đầy đủ spec mới, hoặc không cập nhật được status |
| `observedGeneration` đã bắt kịp nhưng `readyReplicas` thấp | Controller đã xử lý, Pod/scheduling/image/probe/storage/app còn vấn đề |
| `Progressing=False`, `ProgressDeadlineExceeded` | Rollout không đạt tiến triển đúng hạn; cần xem Pod/ReplicaSet Event |
| `ReplicaFailure=True` | Có lỗi khi tạo/xóa replica; có thể do quota, admission, API, RBAC |
| Controller log báo watch/relist/retry liên tục | Tìm API 429/5xx, network, queue hoặc lỗi thực thi |

**`observedGeneration` không phải chỉ số “số lần reconcile”**. Khi chưa có thay đổi spec, hai giá trị bằng nhau là bình thường; khi thay đổi mới xảy ra, chênh lệch ngắn hạn không mặc định là lỗi. Phải quan sát qua thời gian và đối chiếu Event/controller metrics.

Không phải mọi loại tài nguyên đều có cùng condition hoặc `observedGeneration`; ví dụ Node, Pod, custom resources có schema và controller khác nhau.

### 5.3. Workqueue metrics và controller-manager

Các controller sử dụng workqueue để xử lý tài nguyên cần reconcile. Khi cấu hình monitoring xuất metrics từ kube-controller-manager hoặc controller riêng, các tên thường gặp:

| Metric | Dùng để hiểu |
| --- | --- |
| `workqueue_depth` | Số item đang chờ xử lý tại thời điểm đo |
| `workqueue_adds_total` | Tốc độ enqueue đối tượng |
| `workqueue_retries_total` | Tần suất reconcile thất bại/cần retry |
| `workqueue_queue_duration_seconds_bucket` | Thời gian item chờ trong queue |
| `workqueue_work_duration_seconds_bucket` | Thời gian thực thi xử lý item |

Ví dụ PromQL tổng số item chờ theo tên queue:

```promql
sum by (name) (workqueue_depth)
```

Tốc độ retry:

```promql
sum by (name) (rate(workqueue_retries_total[5m]))
```

P99 thời gian chờ trong queue:

```promql
histogram_quantile(
  0.99,
  sum by (le, name) (
    rate(workqueue_queue_duration_seconds_bucket[5m])
  )
)
```

Tên queue, label và tập metrics có thể khác giữa Kubernetes release và thư viện controller-runtime/client-go. Một queue sâu trong khoảnh khắc burst không nhất thiết là lỗi; **depth tăng kéo dài cùng queue latency, retries và stale status** mới là dấu hiệu nghẽn cần điều tra.

Metrics controller-manager trên cluster tự quản lý thường được expose qua secure endpoint (ví dụ cổng 10257 nếu dùng cấu hình tiêu chuẩn), cần thiết lập TLS, authentication và monitoring phù hợp. Trên managed cluster, endpoint có thể không truy cập trực tiếp. Không mở metrics endpoint ra Internet hoặc tắt xác thực để tiện debug.

### 5.4. Leader election và tình trạng controller

Trong cấu hình nhiều instance controller-manager, **leader election** giúp quyết định instance chịu trách nhiệm thực thi controller tại một thời điểm. Một instance không phải leader có thể vẫn đang chạy nhưng không xử lý công việc chính.

Kiểm tra control-plane component logs/metrics qua kênh được cấp quyền và đối chiếu sự kiện đổi leader. Không suy diễn rằng “đang có nhiều process controller-manager” nghĩa là tất cả đang reconcile độc lập.

Nếu controller quản lý bởi Deployment hoặc operator riêng, kiểm tra cả Pod Ready, restart, `Lease` bầu leader (nếu có), log, workqueue và quyền RBAC. Sự cố RBAC hoặc API admission cũng có thể khiến controller hoạt động nhưng không cập nhật được đối tượng.

## 6. Phân biệt tắc nghẽn trong toàn bộ đường điều khiển

```mermaid
flowchart TD
    A["Workload không hội tụ / kubectl chậm"] --> B{"API truy cập và ready?"}
    B -- "Không / không rõ" --> C["Kiểm tra network/TLS/LB, livez/readyz,<br/>API logs và nền tảng"]
    B -- "Có" --> D{"API request latency/lỗi cao?"}
    D -- "Có" --> E{"APF queue / admission / etcd?"}
    E --> E1["Đối chiếu request breakdown,<br/>webhook, etcd quorum/disk"]
    D -- "Không" --> F{"observedGeneration bắt kịp?"}
    F -- "Không" --> G["Controller leader/workqueue/logs,<br/>API watch/retry/RBAC"]
    F -- "Có" --> H["Pod scheduling, runtime, volume,<br/>readiness và ứng dụng"]
    C --> V["Khắc phục theo nguyên nhân<br/>và xác minh end-to-end"]
    E1 --> V
    G --> V
    H --> V
```

Bảng phân loại nhanh:

| Triệu chứng | API | etcd | Controller | Ưu tiên kiểm tra |
| --- | --- | --- | --- | --- |
| Hầu hết API call timeout/5xx | Có vấn đề | Có thể liên quan | Có thể bị ảnh hưởng | Endpoint readiness, LB, API metrics; etcd quorum/storage |
| API `POST/PATCH` chậm, `GET` tương đối bình thường | Mutation bị chậm | Có thể bình thường | Có thể chậm thứ cấp | Admission webhook, APF, storage write |
| API p99 tăng cùng WAL fsync p99 | Chậm | I/O có dấu hiệu chậm | Lag thứ cấp | Disk I/O, etcd member/leader/quorum |
| API healthy, Deployment `observedGeneration` không bắt kịp | Nhìn chung ổn | Chưa có bằng chứng lỗi | Có dấu hiệu lag | Leader, workqueue, controller logs, RBAC |
| Deployment observed đúng, Pod Pending `Insufficient cpu` | Bình thường | Bình thường | Đã tạo Pod | Scheduler, Node requests, affinity/taints |
| Chỉ một người dùng chạy `kubectl` chậm | Có thể bình thường | Có thể bình thường | Có thể bình thường | Client network, auth plugin, proxy, VPN |

Đây là các **giả thuyết để kiểm chứng**, không phải bảng quy kết nguyên nhân tự động. Ví dụ, API có thể “healthy” ở aggregate nhưng một nhóm resource CRD cụ thể gặp lỗi vì conversion webhook.

## 7. Quy trình xử lý sự cố control plane theo bằng chứng

### Bước 1 — Ghi triệu chứng và phạm vi

Ghi **cluster/context**, thời điểm UTC, hành động thất bại, namespace/resource, mã HTTP hoặc lỗi client, số lượng người dùng/workload bị ảnh hưởng. Phân biệt “lệnh kubectl mất 10 giây” với “API metrics p99=10 giây”: hai con số có điểm đo khác nhau.

```bash
kubectl config current-context
kubectl cluster-info
kubectl --request-timeout=5s get --raw='/readyz?verbose'
kubectl get nodes
kubectl get deployments -A
```

`kubectl get deployments -A` có thể tốn tải nếu cluster có rất nhiều đối tượng; ở môi trường lớn, chọn namespace liên quan để giảm số request và tránh làm nghẽn control plane đang gặp sự cố.

### Bước 2 — Tách lỗi availability, latency và authorization

Nếu kube-apiserver trả `401`/`403`, kiểm tra xác thực, token/cert, RBAC và endpoint được yêu cầu. Nếu trả `429`, xem throttling/APF. Nếu `5xx` hoặc timeout diện rộng, xem API health, LB, etcd và log server theo quyền.

**Không biến lỗi `Forbidden` khi lấy `/metrics` thành “API không khỏe”.** Nó chỉ cho biết danh tính hiện tại không được phép xem nguồn đó.

### Bước 3 — Đối chiếu rate, error, duration

Trong monitoring:

1. So p95/p99 latency theo **verb/resource** với baseline bình thường và mức traffic hiện tại.
2. So tỷ lệ HTTP 5xx/429 theo cùng phân nhóm.
3. Xem APF wait/rejections, inflight, admission latency và nhóm client tạo tải lớn.
4. Kiểm tra độ trễ từ phía client và API load balancer nếu chỉ một vị trí gặp lỗi.

Không đọc dữ liệu bằng cách liên tục gọi `kubectl get --raw=/metrics` trên toàn cluster; trả về có thể rất lớn. Dùng hệ thống scrape/monitoring đã được cấu hình hợp lệ.

### Bước 4 — Kiểm tra etcd nếu có tín hiệu storage

Tìm sự tương quan về thời gian giữa API latency với:

- Member có leader hay không, leader changes và pending/failed proposals.
- WAL fsync/backend commit latency theo member.
- Disk utilization/I/O và database size/alarm.
- Tình trạng quorum, mạng giữa etcd members và Node/volume của control plane.

Nếu thiếu quyền/khả năng xem etcd trên managed cluster, ghi lại các chỉ số API và timestamp để chuyển cho đội vận hành nhà cung cấp. **Không thử sửa membership etcd bằng suy đoán**.

### Bước 5 — Kiểm tra controller và trạng thái tài nguyên

```bash
kubectl get deployment checkout-api -n shop -o yaml
kubectl describe deployment checkout-api -n shop
kubectl get replicasets -n shop -l app=checkout-api
kubectl get pods -n shop -l app=checkout-api -o wide
kubectl get events -n shop --sort-by=.metadata.creationTimestamp
```

Thay selector ví dụ `app=checkout-api` bằng `.spec.selector` thực tế của Deployment. So `generation/observedGeneration`, conditions, queue/retry và log controller. Khi status đã cập nhật và Pod được tạo, chuyển sang scheduler/Node/Pod/container thay vì tiếp tục tìm lỗi control plane chung.

### Bước 6 — Chọn hành động phục hồi an toàn

| Kết quả điều tra | Hướng xử lý cần đánh giá |
| --- | --- |
| API bị nghẽn do client gửi quá nhiều request | Giảm poll/list liên tục, dùng watch và backoff hợp lý, điều chỉnh client; xem APF theo chính sách |
| Admission webhook timeout | Khôi phục webhook/backend, kiểm tra TLS/Service/EndpointSlice, timeout/failurePolicy theo đánh giá rủi ro |
| Etcd disk chậm hoặc DB đầy | Kiểm tra storage và quota, capacity, chính sách compaction/defrag/backup theo quy trình quản trị |
| Etcd mất quorum | Xử lý kết nối/member/storage theo runbook phục hồi quorum và bản sao lưu đã kiểm chứng |
| Controller workqueue backlog/retries | Khắc phục lỗi API/RBAC/dependency, kiểm tra leader election, log controller và giới hạn workqueue |
| Scheduler không đặt Pod | Kiểm tra requests/allocatable, taints/tolerations, topology, PV, quota |

Trong production, các thay đổi vào API Priority and Fairness, admission webhook, cấu hình etcd hoặc tham số controller có thể ảnh hưởng toàn cluster. Cần kế hoạch đánh giá và rollback; không tắt admission/security hoặc xóa dữ liệu etcd chỉ để làm chỉ số latency giảm tạm thời.

### Bước 7 — Xác minh phục hồi

Không dừng ở việc `/readyz` trả `ok`. Cần xác nhận:

- API error rate và latency theo resource/verb trở về baseline/SLO ở mức tải bình thường.
- Etcd có quorum/leader ổn định, disk WAL fsync/backend commit và alarms trở về tình trạng chấp nhận được.
- Controller queue không tăng kéo dài; retry giảm, `observedGeneration` bắt kịp `metadata.generation` khi có thay đổi mới.
- Workload đạt số replica Ready/Available mong muốn, Service/EndpointSlice phục vụ traffic, synthetic test và latency người dùng trở về ngưỡng mục tiêu.
- Alert được đóng sau khi hết thời gian quan sát chống tái diễn, không chỉ sau một mẫu metric tốt.

## 8. Ba ví dụ điều tra

### Tình huống A — Deployment update chậm vì etcd disk I/O

Một hệ thống giám sát báo `PATCH deployments` p99 tăng trong 15 phút. Cùng thời gian, `etcd_disk_wal_fsync_duration_seconds` tăng mạnh, `proposals_pending` tăng, trong khi request rate không thay đổi đáng kể.

Cách khoanh vùng:

1. Xác nhận nhiều API instance có cùng hiện tượng và phân loại HTTP error.
2. Kiểm tra etcd member/leader/quorum, WAL/backend latency theo từng member.
3. Đối chiếu I/O storage, health VM/volume và các thao tác backup/maintenance gần thời điểm lỗi.
4. Khi storage phục hồi, theo dõi API p99, controller retries và Deployment status để xác minh hiệu ứng lan truyền đã kết thúc.

Chỉ từ tương quan metrics chưa chứng minh nguyên nhân gốc; nếu có admission webhook chậm cùng lúc, cần phân tách bằng dữ liệu chi tiết.

### Tình huống B — API vẫn nhanh nhưng controller không tạo replica

Deployment chuyển từ 2 lên 3 replica, `metadata.generation` tăng nhưng `status.observedGeneration` không cập nhật qua nhiều chu kỳ. API `GET` và `PATCH` tổng quát vẫn nhanh, etcd không có dấu hiệu bất ổn; queue của một controller tăng và log báo lỗi phân quyền.

Hướng ưu tiên: kiểm tra controller leader, credentials/RBAC, quan hệ watch/retry và trạng thái deployment controller. Không chỉnh requests hoặc tăng thêm Node khi chưa thấy Pod nào được tạo.

### Tình huống C — API mutation chậm do admission webhook

Các thao tác `CREATE` trên Pod có latency cao, nhưng `GET` và etcd WAL fsync bình thường. Log API cho thấy webhook timeout; Service/EndpointSlice của webhook thiếu backend Ready.

Hướng xử lý: chẩn đoán workload webhook, xác minh TLS/Service/endpoint/replica; khôi phục webhook theo quy trình. Thay `failurePolicy: Ignore` có thể làm giảm lỗi gửi request nhưng bỏ qua bước kiểm tra admission, là thay đổi bảo mật/chính sách cần cân nhắc riêng.

## 9. Bài thực hành chỉ đọc: dựng bảng sức khỏe control plane

Bài lab này **không restart kube-apiserver, không thay đổi etcd membership, không tạo tải lớn hoặc thay config control plane**. Sử dụng cluster học tập hoặc quyền quan sát phù hợp. Phần PromQL là mẫu truy vấn khi Prometheus/managed monitoring đã được thiết lập.

### 9.1. Quan sát API từ `kubectl`

```bash
kubectl config current-context

kubectl --request-timeout=5s get --raw='/livez'
kubectl --request-timeout=5s get --raw='/readyz?verbose'

# Kiểm tra một đối tượng ở namespace có quyền xem
kubectl get deployments -n shop
```

Ghi lại HTTP result, thời gian quan sát, mức độ ảnh hưởng theo client và lý do nếu endpoint bị từ chối truy cập. Không ép tài khoản sử dụng quyền admin chỉ để xem metrics.

### 9.2. Phân tích metrics có sẵn

Tạo bảng (hoặc dashboard tạm trong công cụ quan sát được cấp quyền) với:

| Lớp | Chỉ số quan sát | Câu hỏi |
| --- | --- | --- |
| API | Request rate, 5xx/429 rate, p95/p99 theo verb/resource | Tăng ở tất cả request hay một nhóm? |
| API / APF | Inflight và queue wait/rejection nếu có | Có nghẽn do tải/concurrency không? |
| Etcd | Has leader, leader changes, proposal pending | Quorum và leader có ổn định không? |
| Etcd | WAL fsync/backend commit p99 và DB size | Storage có chậm hoặc đạt quota? |
| Controller | Workqueue depth, retries, queue duration | Controller nào chậm xử lý? |
| Workload | `generation`, `observedGeneration`, conditions, ready replicas | Trạng thái mong muốn đã hội tụ chưa? |

Nếu không có metrics etcd/controller do managed cluster hạn chế, ghi `Không được cung cấp`; sử dụng báo cáo health/telemetry chính thức của nhà cung cấp cùng trạng thái API workload.

### 9.3. Bài tập suy luận từ ba mẫu giả lập

| Mẫu | API p99 | Etcd WAL fsync | Controller queue / status | Nhánh điều tra ưu tiên |
| --- | --- | --- | --- | --- |
| A | Tăng trên GET/WRITE | Tăng trên nhiều member | Queue tăng, status lag | Etcd storage/network/quorum, API lan truyền |
| B | Bình thường | Bình thường | Một queue retry cao, observedGeneration chậm | Controller leader/RBAC/reconcile |
| C | Tăng chủ yếu CREATE/UPDATE | Bình thường | Status có thể lag thứ cấp | Admission/APF/request path |

Ba mẫu là dữ liệu giả định, không phải kết quả đo cluster thật. Hãy nêu **hai bằng chứng cần kiểm tra** trước khi xác nhận nguyên nhân của từng mẫu, rồi chọn một tín hiệu end-to-end để chứng minh workload đã phục hồi.

### 9.4. Mẫu ghi nhận sự cố

| Nội dung | Dữ liệu cần ghi |
| --- | --- |
| Thời gian | UTC và múi giờ của dashboard/client |
| Cluster / phạm vi | Context, managed/self-managed, vùng ảnh hưởng |
| Triệu chứng người dùng | Lệnh/API/workload lỗi, request rate và thời điểm |
| API | `/readyz`, p95/p99, 5xx/429, APF/admission |
| Etcd | Leader/quorum, WAL/backend latency, DB/alarm; hoặc giới hạn truy cập |
| Controller | Queue/retry, leader, observedGeneration, conditions |
| Giả thuyết | Nêu rõ bằng chứng ủng hộ và bác bỏ |
| Hành động | Thay đổi nào, ai thực hiện, thời gian, rollback |
| Xác minh | API latency, status hội tụ, replica/Service và synthetic test |

Khi lưu log/metrics, tránh lộ client certificate, token, Secret, payload audit hoặc thông tin định danh nhạy cảm. Không công bố raw request body trong báo cáo nếu không cần thiết.

## 10. Cảnh báo và các ngộ nhận thường gặp

### Gợi ý thiết kế cảnh báo

- Cảnh báo API p99 và tỷ lệ lỗi theo **SLO/traffic thực tế**; chia theo verb/resource hoặc đường API quan trọng.
- Cảnh báo `/readyz` thất bại kéo dài hoặc số instance API Ready giảm so với quorum/capacity thiết kế, nếu nền tảng cung cấp tín hiệu này.
- Cảnh báo leader changes liên tục, member không thấy leader, pending proposals kéo dài hoặc etcd disk latency bất thường.
- Cảnh báo controller queue depth/queue age/retry tăng bền vững, đi kèm tài nguyên `observedGeneration` chậm hội tụ.
- Kết hợp symptom alert từ người dùng, ví dụ synthetic check và error rate, để biết tình huống thực sự ảnh hưởng dịch vụ hay chỉ là một queue backlog ngắn.

Không đặt một giá trị p99 cố định cho mọi cluster mà không xét request mix, tải, quy mô và SLO. Cảnh báo nên có thời gian duy trì đủ để tránh báo động khi workload tăng đột biến ngắn.

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “`/readyz` trả ok nghĩa là API không chậm” | Readiness khác latency percentile và error rate |
| “`kubectl` timeout nghĩa là etcd lỗi” | Có thể do client network, TLS, APF, admission, API LB hoặc etcd |
| “Một etcd member healthy nghĩa là còn quorum” | Phải kiểm tra toàn bộ thành viên voting và leader |
| “Tăng vCPU API sẽ giải quyết mọi p99” | Nếu etcd disk, webhook hoặc APF nghẽn, cần sửa đúng nút thắt |
| “`observedGeneration` nhỏ hơn generation luôn là sự cố” | Chênh lệch ngắn khi vừa đổi spec là bình thường; kéo dài mới đáng chú ý |
| “Queue sâu một lúc là controller hỏng” | Cần so queue duration, retry, incoming rate và tình trạng hội tụ |
| “Deployment đủ replicas nghĩa control plane khỏe” | Workload cũ có thể vẫn chạy trong khi request API mới đang lỗi |
| “Managed Kubernetes cho phép đọc metrics etcd bằng kubectl” | Nhà cung cấp có thể ẩn etcd hoàn toàn, cần monitoring/support chuyên biệt |
| “Giảm timeout webhook hoặc bỏ kiểm tra admission luôn an toàn” | Thay đổi này ảnh hưởng chính sách và an toàn toàn cluster |
| “etcd defrag hoặc member remove là lệnh đọc để chẩn đoán” | Đó là thao tác quản trị có tác động, không được thử khi chưa có kế hoạch |

## 11. Bảng kiểm trước khi kết luận

| Câu hỏi | Nguồn quan sát |
| --- | --- |
| API còn sẵn sàng nhận request? | `/livez`, `/readyz`, API/load balancer health |
| Request nào chậm, lỗi mã gì? | `apiserver_request_duration_seconds`, `apiserver_request_total` |
| Có chờ hoặc từ chối do APF? | `apiserver_flowcontrol_*` nếu có |
| Có admission webhook làm chậm? | Webhook metrics/logs, Service/EndpointSlice của webhook |
| Etcd còn quorum/leader? | etcd endpoint status, has_leader/leader changes, provider health |
| Etcd storage có chậm hoặc đầy? | WAL fsync/backend commit, DB size/alarm, storage metrics |
| Controller có đang reconcile? | Leader, workqueue depth/retries/queue duration, logs |
| Workload đã hội tụ? | `metadata.generation`/`status.observedGeneration`, condition, Ready/Available replicas |
| Dịch vụ thực sự phục hồi? | Service/EndpointSlice, synthetic tests, latency/error rate người dùng |

Hướng điều tra ổn định là **đo đúng triệu chứng → khoanh vùng API → xác minh etcd → kiểm tra controller → đối chiếu scheduler/Pod/ứng dụng → xác minh end-to-end**. Cách làm này giúp xác định đúng thành phần gây chậm hội tụ trong Kubernetes mà không tạo thêm áp lực hoặc gián đoạn lên control plane.

### Tài liệu Kubernetes chính thức

- [Control Plane Components](https://kubernetes.io/docs/concepts/overview/components/#control-plane-components)
- [Kubernetes API Concepts](https://kubernetes.io/docs/reference/using-api/api-concepts/)
- [API Priority and Fairness](https://kubernetes.io/docs/concepts/cluster-administration/flow-control/)
- [Component Health Checks](https://kubernetes.io/docs/reference/using-api/health-checks/)
- [Kubernetes Metrics Reference](https://kubernetes.io/docs/reference/instrumentation/metrics/)
- [Cluster Troubleshooting](https://kubernetes.io/docs/tasks/debug/debug-cluster/)
- [etcd Operations Guide](https://etcd.io/docs/v3.5/op-guide/)
