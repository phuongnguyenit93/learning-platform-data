# Phân biệt dung lượng bổ sung với dung lượng được phép thiếu hụt

## 1. Mục tiêu: hiểu đúng hai giới hạn của Rolling Update

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, bạn học cách lựa chọn chiến lược triển khai theo downtime, tài nguyên và mức rủi ro; thực hành chuyển traffic, kiểm tra sức khỏe, quan sát release, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Bài này tập trung vào hai tham số của chiến lược `RollingUpdate` trong Kubernetes Deployment: **`maxSurge`** và **`maxUnavailable`**.

Hai tham số thường được đặt cạnh nhau nhưng kiểm soát hai giới hạn khác nhau:

- **`maxSurge`** giới hạn số Pod bổ sung có thể được tạo vượt số replica mong muốn trong lúc cập nhật. Nó ảnh hưởng trực tiếp đến capacity tạm thời cần có.
- **`maxUnavailable`** giới hạn số Pod tối đa được phép không khả dụng trong quá trình cập nhật. Nó xác định mức suy giảm số Pod sẵn sàng mà rollout có thể chấp nhận.

`maxSurge` trả lời: *có thể chạy thêm bao nhiêu Pod để thay phiên bản?* `maxUnavailable` trả lời: *có thể chấp nhận thiếu bao nhiêu Pod khả dụng trong lúc thay phiên bản?*

Sau bài học, bạn cần tính được hai giới hạn theo số replica và phần trăm, dự đoán số Pod và tài nguyên cần thiết, giải thích vì sao rollout có thể chậm hoặc giảm capacity, chọn cấu hình phù hợp với SLO và kiểm chứng hành vi bằng trạng thái Deployment, ReplicaSet, Pod và sự kiện Kubernetes.

## 2. Mô hình cơ bản: replica mong muốn, Pod bổ sung và Pod khả dụng

Giả sử Deployment có `replicas: 4`. Trạng thái ổn định trước rollout thường có bốn Pod khả dụng của phiên bản cũ. Khi cập nhật image, Kubernetes tạo ReplicaSet mới và điều chỉnh số Pod của ReplicaSet cũ/mới theo chiến lược đã cấu hình.

Hãy phân biệt ba khái niệm:

1. **Desired replicas:** số replica mà Deployment muốn duy trì, ví dụ 4.
2. **Pod bổ sung (surge):** Pod mới được tạo thêm trong giai đoạn overlap, vượt số replica mong muốn. Pod này tiêu thụ CPU, memory, IP và các tài nguyên liên quan ngay cả khi chưa nhận traffic.
3. **Pod khả dụng (available):** Pod đã Ready và đáp ứng điều kiện `minReadySeconds` của Deployment. Pod mới vừa chuyển sang Ready chưa chắc đã được tính là Available ngay nếu `minReadySeconds` lớn hơn 0.

Trong phạm vi Deployment `RollingUpdate`, có thể dùng hai giới hạn sau để lập kế hoạch:

\[
\text{Pod tối đa theo surge} = R + S
\]

\[
\text{Pod khả dụng tối thiểu theo rollout} = R - U
\]

Trong đó:

- (R): số replica mong muốn (`spec.replicas`).
- (S): giá trị số Pod của `maxSurge` sau khi chuyển đổi phần trăm nếu có.
- (U): giá trị số Pod của `maxUnavailable` sau khi chuyển đổi phần trăm nếu có.

Đây là cách tính giới hạn lập kế hoạch cho rollout. Số Pod thực tế có thể thay đổi theo trạng thái scheduling, readiness, tiến trình scale và thời gian kết thúc Pod. Đặc biệt, Pod đang Terminating có thể vẫn tồn tại trong lúc chờ graceful shutdown; vì vậy tổng số Pod quan sát được trong thời gian ngắn có thể vượt `replicas + maxSurge` cho đến khi các Pod cũ kết thúc.

**Điểm quan trọng:** hai tham số này đo bằng **số Pod hoặc tỷ lệ replica**, không đo trực tiếp CPU, memory hay số request/giây. Muốn biết cluster có đủ tài nguyên hay không, phải quy đổi số Pod bổ sung sang requests thực tế của từng Pod và kiểm tra capacity của node, quota, IP, storage cùng các phụ thuộc khác.

## 3. `maxSurge`: giới hạn Pod được phép tạo thêm

`maxSurge` là số Pod tối đa có thể vượt số replica mong muốn trong quá trình Deployment cập nhật. Giá trị có thể là số nguyên hoặc phần trăm.

Ví dụ với `replicas: 4`:

- `maxSurge: 0`: controller không được tạo Pod vượt tổng số replica mong muốn; thường phải giảm Pod cũ trước khi tạo Pod mới.
- `maxSurge: 1`: có thể có tối đa một Pod bổ sung theo giới hạn surge, tức tối đa 5 Pod không ở trạng thái kết thúc trong ví dụ đơn giản.
- `maxSurge: 2`: có thể có tối đa hai Pod bổ sung, tức tối đa 6 Pod trong ví dụ đơn giản.
- `maxSurge: 50%`: với 4 replica, 50% tương đương 2 Pod bổ sung.

Surge lớn giúp controller tạo nhiều Pod mới song song. Khi Pod mới khởi động nhanh và đủ Ready, rollout có thể tiến triển nhanh hơn. Đổi lại, cluster phải cấp thêm tài nguyên trong giai đoạn hai phiên bản cùng chạy. Nếu node không đủ CPU/memory hoặc namespace chạm ResourceQuota, Pod mới có thể ở trạng thái Pending và rollout chờ.

`maxSurge` không có nghĩa là Kubernetes luôn tạo đúng số Pod bổ sung đó. Đây là **giới hạn trên**, không phải số lượng bắt buộc. Controller chỉ tạo thêm Pod khi tiến trình rollout và trạng thái hiện tại cho phép.

## 4. `maxUnavailable`: giới hạn Pod được phép không khả dụng

`maxUnavailable` là số Pod tối đa được phép không khả dụng trong lúc cập nhật. Nó quyết định Deployment có thể giảm số Pod khả dụng xuống thấp đến đâu trong quá trình thay phiên bản.

Với `replicas: 4`:

- `maxUnavailable: 0`: mục tiêu là giữ đủ 4 Pod khả dụng trong rollout. Controller phải chờ Pod mới trở nên Available trước khi giảm Pod cũ theo tiến trình thông thường.
- `maxUnavailable: 1`: có thể chấp nhận chỉ còn 3 Pod khả dụng trong một giai đoạn rollout.
- `maxUnavailable: 2`: có thể chấp nhận chỉ còn 2 Pod khả dụng.
- `maxUnavailable: 50%`: với 4 replica, cho phép tối đa 2 Pod không khả dụng theo giới hạn rollout.

Giá trị này ảnh hưởng đến capacity phục vụ traffic. Nếu tải hiện tại cần cả 4 Pod mới đáp ứng SLO, đặt `maxUnavailable: 1` có thể khiến 3 Pod còn lại quá tải dù rollout vẫn tuân thủ cấu hình. Nếu ứng dụng có dư capacity, cho phép một số Pod không khả dụng có thể giúp cập nhật tiến triển mà không cần tạo nhiều Pod bổ sung.

`maxUnavailable: 0` không có nghĩa là không bao giờ có request lỗi hoặc hệ thống không thể downtime. Node có thể hỏng, dependency có thể ngừng hoạt động, probe có thể cấu hình sai hoặc ứng dụng có thể không xử lý kết nối đúng cách. Đây chỉ là giới hạn của Deployment controller đối với số Pod khả dụng trong tiến trình rollout.

## 5. Cách Kubernetes diễn giải số nguyên và phần trăm

Hai tham số chấp nhận số nguyên hoặc chuỗi phần trăm. Ví dụ:

```yaml
rollingUpdate:
  maxSurge: 2
  maxUnavailable: 1
```

Hoặc:

```yaml
rollingUpdate:
  maxSurge: 25%
  maxUnavailable: 25%
```

Khi dùng phần trăm, Kubernetes quy đổi dựa trên số replica mong muốn:

- `maxSurge` được làm tròn **lên** để tính số Pod bổ sung.
- `maxUnavailable` được làm tròn **xuống** để tính số Pod không khả dụng.

Ví dụ với `replicas: 5` và cấu hình 25%:

- 25% của 5 là 1,25. `maxSurge` được làm tròn lên thành 2 Pod.
- 25% của 5 là 1,25. `maxUnavailable` được làm tròn xuống thành 1 Pod.

Với Deployment chỉ có một replica, mặc định 25% cũng được quy đổi theo quy tắc này: surge thành 1 Pod, unavailable thành 0 Pod. Điều này cho phép tạo Pod mới trước khi loại Pod cũ, nhưng cần capacity để chạy đồng thời hai Pod.

Theo cấu hình Rolling Update, cần có ít nhất một trong hai giới hạn cho phép controller tiến triển. Không đặt đồng thời `maxSurge: 0` và `maxUnavailable: 0`, vì khi đó controller không có cách tạo thêm Pod hoặc giảm Pod cũ để tiếp tục cập nhật.

Khi lập kế hoạch, luôn quy đổi phần trăm ra số Pod cụ thể theo replica tại thời điểm phát hành. Không chỉ ghi “25%” trong change record rồi giả định mọi Deployment đều có cùng mức tăng/giảm.

## 6. So sánh bằng ví dụ có 4 replica

Giả sử Deployment `checkout` đang có 4 Pod phiên bản v1, tất cả đều Available. Bảng dưới đây so sánh một số cấu hình thường gặp:

| Cấu hình | Pod bổ sung tối đa | Pod khả dụng tối thiểu theo rollout | Ý nghĩa vận hành |
| --- | ---: | ---: | --- |
| `maxSurge: 1`, `maxUnavailable: 0` | 1 | 4 | Ưu tiên giữ đủ Pod khả dụng; cần capacity cho một Pod bổ sung |
| `maxSurge: 0`, `maxUnavailable: 1` | 0 | 3 | Không cần Pod vượt replica; chấp nhận giảm một Pod khả dụng |
| `maxSurge: 1`, `maxUnavailable: 1` | 1 | 3 | Có thể vừa tạo Pod bổ sung vừa chấp nhận thiếu một Pod; linh hoạt hơn nhưng giảm mức dự phòng |
| `maxSurge: 2`, `maxUnavailable: 0` | 2 | 4 | Giữ đủ Pod khả dụng và thay nhiều Pod song song hơn; cần nhiều capacity hơn |
| `maxSurge: 2`, `maxUnavailable: 2` | 2 | 2 | Cho phép rollout mạnh tay; cần chắc chắn hai Pod còn lại đủ phục vụ tải |

Hai giới hạn không phải hai đại lượng cộng lại thành một con số. Ví dụ `maxSurge: 1` và `maxUnavailable: 1` không có nghĩa là “tối đa hai Pod thay đổi”. Một tham số giới hạn Pod bổ sung; tham số còn lại giới hạn mức thiếu hụt khả dụng. Controller phối hợp cả hai cùng trạng thái ReplicaSet để quyết định scale up hoặc scale down.

### 6.1. Khi ưu tiên availability: surge có, unavailable bằng 0

Với 4 replica, `maxSurge: 1` và `maxUnavailable: 0`, tiến trình minh họa như sau:

```text
Ban đầu:       v1 v1 v1 v1             4 Available
Tạo Pod mới:   v1 v1 v1 v1 v2          4 Available + 1 Pod mới
v2 Available:  v1 v1 v1    v2          4 Available
Tạo Pod mới:   v1 v1 v1    v2 v2       4 Available + 1 Pod mới
Tiếp tục:      ...                     cho đến khi chỉ còn v2
```

Controller chờ Pod mới trở nên Available rồi mới có thể giảm số Pod cũ theo giới hạn. Nếu v2 không Ready, tiến trình có thể dừng tại trạng thái 4 Pod v1 cùng một Pod v2 chưa sẵn sàng. Điều này bảo vệ số Pod khả dụng theo rollout, nhưng làm release không tiến triển và vẫn tiêu thụ tài nguyên cho Pod mới.

### 6.2. Khi hạn chế tài nguyên: surge bằng 0, cho phép unavailable

Với `maxSurge: 0` và `maxUnavailable: 1`, tiến trình minh họa:

```text
Ban đầu:        v1 v1 v1 v1       4 Available
Giảm một Pod:   v1 v1 v1          3 Available
Tạo Pod mới:    v1 v1 v1 v2       3 Available + 1 Pod mới
v2 Available:   v1 v1 v2          3 Available
Tiếp tục:       ...               cho đến khi chỉ còn v2
```

Trong mô hình này, controller phải giảm một Pod cũ trước khi có chỗ trong giới hạn replica để tạo Pod mới. Đổi lại, cluster không cần capacity cho Pod vượt replica. Rủi ro là ba Pod còn lại phải gánh tải trong thời gian Pod mới chưa Available. Nếu tải cao hoặc ba Pod không đủ capacity, latency và lỗi có thể tăng.

Các sơ đồ trên là mô hình đơn giản để giải thích giới hạn. Trạng thái thực tế còn phụ thuộc số Pod Ready/Available, Pod đang Terminating, thời gian startup, `minReadySeconds`, lịch scheduling và trạng thái của controller.

## 7. Quy đổi surge thành CPU và memory cần dự phòng

Vì `maxSurge` đếm Pod, cần lấy resource requests của Pod để ước lượng phần capacity bổ sung. Giả sử `checkout` có 4 replica; mỗi Pod khai báo:

```yaml
resources:
  requests:
    cpu: 500m
    memory: 512Mi
  limits:
    cpu: "1"
    memory: 1Gi
```

Tài nguyên requests đang được cấp cho 4 Pod là khoảng 2 CPU và 2 GiB memory. Phần tăng thêm theo surge:

| `maxSurge` | Pod bổ sung | CPU requests bổ sung | Memory requests bổ sung |
| ---: | ---: | ---: | ---: |
| 0 | 0 | 0 | 0 |
| 1 | 1 | 500m | 512Mi |
| 2 | 2 | 1 CPU | 1 GiB |
| 50% của 4 replica | 2 | 1 CPU | 1 GiB |

Đây là phép tính theo requests của ứng dụng, chưa bao gồm overhead của node, DaemonSet, sidecar, hệ thống, Pod đang Terminating hoặc tải của các workload khác. Scheduler dựa chủ yếu vào requests để quyết định Pod có thể đặt lên node hay không; CPU/memory sử dụng thực tế vẫn cần được quan sát để tránh quá tải sau khi Pod đã schedule.

Đừng chỉ tính CPU và memory. Kiểm tra thêm:

- Số IP/Pod network còn khả dụng trong subnet hoặc Pod CIDR.
- ResourceQuota và LimitRange của namespace.
- Giới hạn số Pod trên mỗi node, taint/toleration, affinity và topology spread.
- Ephemeral storage, volume attachment và dung lượng PVC nếu workload cần.
- Kết nối database, connection pool, cache, queue và quota API ngoài.
- Chi phí cloud hoặc giới hạn autoscaler trong thời gian surge.

Nếu cluster chỉ còn capacity cho một Pod bổ sung, đặt `maxSurge: 2` có thể làm Pod thứ hai Pending. Nếu rollout cần giữ `maxUnavailable: 0`, controller không thể giảm Pod cũ để giải phóng chỗ trước khi Pod mới Available; release có thể bị kẹt. Phải giải quyết capacity hoặc điều chỉnh chiến lược sau khi đánh giá lại availability.

## 8. Cấu hình Deployment và cách chọn tham số

Ví dụ dưới đây giữ 4 replica khả dụng trong điều kiện bình thường, cho phép tối đa một Pod bổ sung và đặt mục tiêu không giảm số Pod Available trong rollout:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: demo
spec:
  replicas: 4
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
        version: v2
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: app
          image: registry.example.com/checkout:v2
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 500m
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 1Gi
```

Trong ví dụ:

- `maxSurge: 1` cho phép một Pod vượt số replica mong muốn trong giai đoạn rollout.
- `maxUnavailable: 0` yêu cầu controller cố giữ đủ số Pod Available theo giới hạn rollout.
- `minReadySeconds: 10` yêu cầu Pod duy trì trạng thái Ready trong ít nhất 10 giây trước khi được tính là Available.
- `progressDeadlineSeconds: 600` xác định khoảng thời gian Deployment chờ tiến triển trước khi báo điều kiện `ProgressDeadlineExceeded`.
- `terminationGracePeriodSeconds: 45` cấp thời gian cho container kết thúc có kiểm soát; ứng dụng cần xử lý SIGTERM/drain đúng cách.

`progressDeadlineSeconds` chỉ làm Deployment báo rollout không tiến triển theo thời hạn; nó **không tự động rollback** về phiên bản trước. Người vận hành hoặc pipeline cần xử lý theo runbook.

## 9. Chọn cấu hình theo mục tiêu phát hành

Không có một cặp giá trị tối ưu cho mọi workload. Hãy chọn dựa trên mức tải, SLO, khả năng tương thích, capacity và thời gian khởi động.

| Tình huống | Hướng cấu hình ban đầu | Lý do và điều kiện |
| --- | --- | --- |
| API quan trọng, cần giữ capacity phục vụ, cluster có dư tài nguyên | `maxSurge: 1` hoặc lớn hơn; `maxUnavailable: 0` | Ưu tiên tạo Pod mới rồi mới giảm Pod cũ; cần kiểm chứng surge capacity |
| Cluster giới hạn tài nguyên, ứng dụng còn dư capacity phục vụ | `maxSurge: 0`; `maxUnavailable: 1` hoặc tỷ lệ nhỏ | Tránh tạo Pod vượt replica; phải chứng minh số Pod còn lại gánh được tải |
| Pod khởi động nhanh, workload stateless và có capacity dư | Surge vừa phải; unavailable thấp | Có thể thay nhiều Pod theo đợt mà vẫn duy trì mức phục vụ phù hợp |
| Workload nhạy với tải, mỗi Pod đang gần giới hạn | `maxUnavailable: 0`; surge nhỏ đã được kiểm tra | Tránh giảm capacity; có thể rollout chậm hơn |
| Workload nội bộ có thể giảm công suất trong cửa sổ phát hành | Unavailable cao hơn sau khi đánh giá | Tăng tốc rollout và giảm yêu cầu surge; thông báo rõ mức suy giảm |
| Một replica duy nhất | Surge ít nhất 1 nếu cần tránh khoảng trống do rollout | Cần tài nguyên cho hai Pod và ứng dụng phải hỗ trợ overlap; nếu không, cân nhắc downtime có kiểm soát |

Trước khi tăng `maxUnavailable`, hãy tính capacity còn lại theo tải đỉnh chứ không chỉ tải trung bình. Ví dụ dịch vụ có 4 Pod, nhưng 3 Pod chỉ đủ xử lý 70% tải đỉnh; đặt `maxUnavailable: 1` có thể làm dịch vụ quá tải. Ngược lại, nếu mỗi Pod có nhiều headroom và tải thấp trong maintenance window, chấp nhận một Pod không khả dụng có thể là lựa chọn hợp lý.

Trước khi tăng `maxSurge`, kiểm tra cả tài nguyên ứng dụng lẫn dependency. Nhiều Pod mới có thể đồng thời mở kết nối database, warm cache, gọi API ngoài hoặc chạy startup migration. Capacity của cluster đủ không có nghĩa database và hệ thống phụ thuộc cũng đủ.

## 10. Trình tự rollout và điều kiện làm chậm tiến trình

Với Rolling Update, Deployment controller quản lý ReplicaSet cũ và mới. Một trình tự khái quát:

1. Nhận Pod template mới và tạo ReplicaSet mới.
2. Tăng số Pod của ReplicaSet mới trong giới hạn `maxSurge`.
3. Chờ Pod mới được schedule, khởi động và trở nên Available theo readiness cùng `minReadySeconds`.
4. Khi các giới hạn cho phép, giảm số Pod của ReplicaSet cũ nhưng không vượt mức `maxUnavailable`.
5. Lặp lại cho đến khi ReplicaSet mới đạt số replica mong muốn và ReplicaSet cũ được scale về 0.

Rollout có thể chậm hoặc dừng khi:

- Pod mới Pending do thiếu CPU/memory, quota, IP hoặc không có node phù hợp.
- Image không pull được, registry lỗi hoặc image digest không tồn tại.
- Container crash, startup probe/readiness probe thất bại hoặc ứng dụng khởi động quá lâu.
- `minReadySeconds` làm thời gian chờ Available dài hơn dự kiến.
- Pod cũ không kết thúc do request dài, preStop hoặc `terminationGracePeriodSeconds`.
- Node, network, storage, admission policy hoặc dependency gặp sự cố.
- Cấu hình `maxUnavailable: 0` buộc controller chờ Pod mới Available trong khi Pod mới không thể sẵn sàng.

Khi rollout chậm, không tăng `maxUnavailable` một cách máy móc. Trước tiên xác định nguyên nhân từ Pod events, container logs, probe, scheduling và dependency. Nếu Pod mới lỗi do code hoặc cấu hình, tăng mức thiếu hụt có thể làm giảm thêm số Pod đang phục vụ mà không giải quyết được nguyên nhân.

## 11. Quan sát và xác minh các giới hạn trong Kubernetes

Giả sử Deployment tên `checkout` ở namespace `demo`. Các lệnh sau giúp theo dõi trạng thái. Hãy xác nhận đúng context trước khi chạy trong môi trường thật.

```bash
# Xác nhận cluster/context và trạng thái Deployment.
kubectl config current-context
kubectl -n demo get deployment checkout -o wide
kubectl -n demo describe deployment checkout

# Quan sát ReplicaSet và nhãn phiên bản.
kubectl -n demo get replicasets -l app=checkout
kubectl -n demo get pods -l app=checkout -L version -o wide

# Theo dõi Pod trong khi rollout.
kubectl -n demo get pods -l app=checkout -L version -w

# Theo dõi tiến trình và lịch sử triển khai.
kubectl -n demo rollout status deployment/checkout --timeout=180s
kubectl -n demo rollout history deployment/checkout

# Xem sự kiện mới nhất để tìm nguyên nhân Pending/NotReady.
kubectl -n demo get events --sort-by=.metadata.creationTimestamp
```

Trong `kubectl describe deployment`, chú ý các trường và điều kiện:

- `Replicas`: tổng số replica được controller báo cáo.
- `UpdatedReplicas`: số replica dùng Pod template mới.
- `ReadyReplicas`: số Pod Ready.
- `AvailableReplicas`: số Pod được tính là Available.
- `UnavailableReplicas`: số replica chưa khả dụng theo trạng thái Deployment.
- `Conditions`: đặc biệt là `Progressing`, `Available` và lý do như `ProgressDeadlineExceeded`.

Đối chiếu thêm ReplicaSet cũ/mới và trạng thái Pod. Chỉ nhìn tổng số Pod có thể gây hiểu nhầm vì Pod mới chưa Ready, Pod cũ đang Terminating hoặc Pod thuộc ReplicaSet khác có thể cùng xuất hiện.

### 11.1. Kiểm tra capacity khi Pod mới Pending

Khi Pod không schedule được, kiểm tra `describe pod` và events:

```bash
kubectl -n demo get pods -l app=checkout -o wide
kubectl -n demo describe pod <pod-name>
kubectl get nodes
kubectl top nodes
kubectl -n demo top pods
kubectl -n demo get resourcequota,limitrange
```

Tìm các thông báo như `Insufficient cpu`, `Insufficient memory`, quota vượt giới hạn, không tìm được node phù hợp hoặc không mount được volume. `kubectl top` phản ánh mức sử dụng hiện tại, còn scheduler xét requests và khả năng cấp phát trên node; cần đọc cả hai loại thông tin.

### 11.2. Pause, tiếp tục và rollback

Nếu cần dừng tiến trình để điều tra, Deployment có thể được pause:

```bash
kubectl -n demo rollout pause deployment/checkout
kubectl -n demo rollout status deployment/checkout
```

Sau khi đã xử lý và quyết định tiếp tục:

```bash
kubectl -n demo rollout resume deployment/checkout
```

Nếu release không an toàn, có thể quay lại Pod template trước đó khi lịch sử rollout còn và dữ liệu vẫn tương thích:

```bash
kubectl -n demo rollout history deployment/checkout
kubectl -n demo rollout undo deployment/checkout
kubectl -n demo rollout status deployment/checkout
```

Các lệnh trên là ví dụ cho môi trường lab. `rollout undo` chỉ khôi phục Pod template của Deployment; nó không hoàn tác migration database, cache, event đã phát, giao dịch thanh toán hay side effect ở hệ thống ngoài. Trước rollback phải xác nhận phiên bản cũ chạy được trên schema và dữ liệu hiện tại.

## 12. Phân biệt `maxUnavailable` với PodDisruptionBudget

Hai cơ chế này dễ bị nhầm vì đều nói đến Pod không khả dụng, nhưng chúng áp dụng ở các luồng điều khiển khác nhau:

| Cơ chế | Kiểm soát điều gì? | Ví dụ tác động |
| --- | --- | --- |
| Deployment `maxUnavailable` | Mức Pod không khả dụng mà Deployment controller cho phép trong Rolling Update | Điều chỉnh tốc độ thay Pod cũ bằng Pod mới |
| PodDisruptionBudget (PDB) | Số gián đoạn tự nguyện được phép thông qua cơ chế eviction | Giới hạn số Pod bị evict khi drain node |

PDB không thay thế `maxUnavailable` và không phải công tắc điều khiển tốc độ Rolling Update của Deployment. Khi bảo trì node, PDB có thể khiến eviction phải chờ nếu đã dùng hết ngân sách gián đoạn. Khi Deployment tự cập nhật Pod theo chiến lược của nó, chính `maxSurge` và `maxUnavailable` của Deployment điều khiển tiến trình rollout.

Vì vậy, kiểm tra cả hai nếu lịch phát hành có thể trùng với node drain hoặc bảo trì cluster. Đừng dựa vào PDB để bù cho một cấu hình `maxUnavailable` quá cao.

## 13. Những hiểu lầm thường gặp

**“`maxSurge: 1` nghĩa là chỉ có đúng một Pod mới trong toàn bộ rollout.”** Không đúng. Đây là giới hạn Pod bổ sung đồng thời theo số replica mong muốn. Khi Pod mới trở nên Available và Pod cũ được giảm, controller có thể tạo Pod mới tiếp theo.

**“`maxUnavailable: 0` bảo đảm không downtime.”** Không đúng. Nó chỉ đặt giới hạn cho Deployment controller trong rollout. Sự cố node, probe, network, database, ứng dụng hoặc kết nối dài vẫn có thể gây gián đoạn.

**“`maxSurge: 2` nghĩa là cần thêm đúng hai CPU.”** Không đúng. Nó có nghĩa là có thể cần chạy thêm hai Pod. CPU và memory phải tính theo requests của từng Pod; Pod có thể dùng nhiều hoặc ít hơn giới hạn requests tùy workload.

**“Đặt cả hai bằng 0 sẽ cập nhật chậm nhưng an toàn.”** Không đúng. Controller không có ngân sách để tạo Pod mới hoặc giảm Pod cũ, nên rollout không thể tiến triển. Cần cho phép surge hoặc unavailable lớn hơn 0.

**“PDB đặt `minAvailable` là đủ để kiểm soát Rolling Update.”** Không đúng. PDB kiểm soát eviction tự nguyện; Deployment Rolling Update dùng `maxSurge` và `maxUnavailable`.

**“Rollout status thành công nghĩa là release đúng nghiệp vụ.”** Không đúng. Nó cho biết Deployment đạt trạng thái rollout theo điều kiện Kubernetes. Cần smoke test, metric, log, trace và kiểm tra nghiệp vụ theo release.

**“Rollback image cũ sẽ đưa hệ thống về trạng thái trước phát hành.”** Không đúng nếu v2 đã ghi dữ liệu, đổi schema, phát event hoặc tạo side effect. Phải chuẩn bị tương thích ngược, forward-fix hoặc quy trình phục hồi dữ liệu riêng.

## 14. Bài thực hành: chọn ngân sách rollout cho checkout

Một Deployment `checkout` có 4 replica. Mỗi Pod yêu cầu `500m` CPU và `512Mi` memory. Cluster có capacity bổ sung tương đương 2 Pod ứng dụng trong thời gian phát hành. Dịch vụ cần duy trì ít nhất 4 Pod Available theo mục tiêu vận hành; v1 và v2 đã được kiểm tra tương thích trong thời gian overlap.

Hãy thực hiện các bước sau trong môi trường lab:

1. Tính số Pod tối đa và số Pod Available tối thiểu cho các cấu hình:
   - `maxSurge: 1`, `maxUnavailable: 0`.
   - `maxSurge: 2`, `maxUnavailable: 0`.
   - `maxSurge: 0`, `maxUnavailable: 1`.
   - `maxSurge: 25%`, `maxUnavailable: 25%`.
2. Tính CPU/memory requests bổ sung ở từng cấu hình.
3. Chọn cấu hình đáp ứng yêu cầu giữ 4 Pod Available và không vượt capacity bổ sung.
4. Cập nhật manifest trong namespace lab, quan sát ReplicaSet/Pod và ghi lại thời điểm Pod mới chuyển sang Available.
5. Thử tình huống readiness probe của v2 không thành công; giải thích vì sao rollout dừng và số Pod nào tiếp tục phục vụ.
6. Khôi phục probe, tiếp tục rollout và xác minh chỉ còn phiên bản mới.
7. Ghi bằng chứng: manifest, trạng thái Deployment, Pod events, số replica theo version, capacity và kết quả smoke test.

### Gợi ý lời giải

Với 4 replica:

| Cấu hình | Pod tối đa theo surge | Pod Available tối thiểu | CPU requests tăng thêm | Memory requests tăng thêm |
| --- | ---: | ---: | ---: | ---: |
| Surge 1, unavailable 0 | 5 | 4 | 500m | 512Mi |
| Surge 2, unavailable 0 | 6 | 4 | 1 CPU | 1 GiB |
| Surge 0, unavailable 1 | 4 | 3 | 0 | 0 |
| 25% / 25% | 5 | 3 | 500m | 512Mi |

Nếu yêu cầu phải giữ 4 Pod Available và capacity chỉ đủ thêm 2 Pod, cả hai cấu hình `maxSurge: 1, maxUnavailable: 0` và `maxSurge: 2, maxUnavailable: 0` đáp ứng giới hạn tính toán. Chọn surge 1 nếu muốn giảm lượng tài nguyên bổ sung; chọn surge 2 nếu thời gian rollout quan trọng và cluster/dependency chịu được hai Pod mới khởi động cùng lúc. Cấu hình 25%/25% chỉ giữ tối thiểu 3 Pod Available theo giới hạn, nên không đáp ứng yêu cầu 4 Pod Available. Cấu hình surge 0/unavailable 1 cũng cho phép giảm xuống 3 Pod Available và không đáp ứng yêu cầu đó.

Lời giải là phép tính ngân sách rollout, không phải bảo đảm SLO. Trước khi chốt cần kiểm tra tải thực tế, Pod startup, DB connection, cache warm-up, scheduling và các thành phần khác của cluster.

## 15. Checklist trước khi chốt `maxSurge` và `maxUnavailable`

- [ ] Đã xác định số replica mong muốn tại thời điểm rollout.
- [ ] Đã quy đổi phần trăm thành số Pod theo quy tắc làm tròn lên/xuống.
- [ ] Đã tính số Pod bổ sung tối đa và Pod Available tối thiểu.
- [ ] Đã quy đổi surge sang CPU/memory requests và kiểm tra node capacity, quota, IP, storage.
- [ ] Đã xác nhận số Pod còn lại có đủ khả năng xử lý tải khi `maxUnavailable` lớn hơn 0.
- [ ] Đã kiểm tra readiness, startup, `minReadySeconds`, graceful shutdown và drain kết nối.
- [ ] Đã đánh giá tác động của Pod mới lên database, cache, queue và API ngoài.
- [ ] Đã phân biệt Deployment rollout budget với PodDisruptionBudget.
- [ ] Đã có dashboard theo version và cách tìm nguyên nhân Pending/NotReady.
- [ ] Đã xác định điều kiện pause, resume và rollback; đã kiểm tra tương thích dữ liệu.

`maxSurge` và `maxUnavailable` là hai núm điều khiển ngân sách của Rolling Update. Một núm quyết định mức capacity bổ sung có thể dùng; núm còn lại quyết định mức capacity khả dụng có thể tạm thời thiếu. Chọn chúng bằng phép tính Pod, resource requests, tải thực tế và SLO giúp rollout có tốc độ phù hợp mà vẫn duy trì mức phục vụ mà hệ thống cần.
