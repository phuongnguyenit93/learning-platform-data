# Hiểu maxSurge, maxUnavailable và khả năng cấp phát Pod thực tế

> **Chương:** Triển khai Kubernetes  
> **Học phần:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

Khi một Kubernetes Deployment dùng chiến lược `RollingUpdate`, hai tham số `maxSurge` và `maxUnavailable` quyết định controller được phép tạo thêm bao nhiêu Pod mới và tạm thời thiếu bao nhiêu Pod sẵn sàng trong lúc thay phiên bản. Hai giá trị này tạo ra một ngân sách rollout: `maxSurge` ưu tiên giữ capacity bằng cách cho phép chạy dư Pod; `maxUnavailable` cho phép giảm capacity tạm thời để tiết kiệm tài nguyên hoặc thay Pod theo kiểu gần một đổi một.

Giá trị cấu hình không đồng nghĩa cluster chắc chắn cấp phát được đúng số Pod đó. Scheduler còn phải tìm node có đủ CPU/memory request, thỏa affinity/taint/topology, có quota, volume, IP và các điều kiện admission. Pod mới có thể Pending; Pod cũ có thể vẫn đang Terminating; readiness và `minReadySeconds` có thể khiến Pod chưa được tính là Available. Vì vậy, cần tính cả ngân sách rollout lẫn khả năng cấp phát thực tế.

Sau bài học, người học có thể:

- Giải thích `maxSurge` và `maxUnavailable` trong Deployment RollingUpdate.
- Tính giá trị hiệu dụng khi dùng số nguyên hoặc phần trăm.
- Dự đoán số Pod mới, Pod cũ, Pod Available và mức tài nguyên cần trong rollout.
- Hiểu vì sao số Pod nhìn thấy có thể vượt `replicas + maxSurge` khi Pod cũ còn Terminating.
- Đánh giá tác động của readiness, startup probe, `minReadySeconds` và termination grace period.
- Phát hiện rollout bị kẹt do thiếu capacity, quota, scheduling constraint hoặc volume.
- Chọn tham số theo yêu cầu availability, tài nguyên và thời gian phát hành.
- Theo dõi rollout và điều chỉnh an toàn trên Kubernetes.

## 1. RollingUpdate trong Kubernetes Deployment

Deployment quản lý ReplicaSet để duy trì số Pod mong muốn. Khi Pod template thay đổi, Deployment controller tạo ReplicaSet mới và tăng/giảm replica giữa ReplicaSet mới và cũ cho tới khi phiên bản mới đạt số lượng mong muốn.

Trong `spec.strategy.type: RollingUpdate`, controller dùng hai tham số:

- `maxSurge`: số Pod được phép vượt quá số replica mong muốn trong quá trình rollout.
- `maxUnavailable`: số Pod tối đa có thể ở trạng thái không Available so với số replica mong muốn trong quá trình rollout.

Hai tham số điều khiển tốc độ và mức capacity tạm thời. Chúng không bảo đảm Pod mới sẽ schedule được, không tự sửa lỗi ứng dụng và không tự rollback khi rollout thất bại.

### 1.1. `maxSurge` là ngân sách Pod tăng thêm

Giả sử Deployment mong muốn có 10 replica. Nếu `maxSurge: 3`, controller có thể tạo tối đa 3 Pod vượt trên 10 replica trong quá trình thay phiên bản, tức mục tiêu tối đa 13 Pod không ở trạng thái Terminating theo giới hạn surge thông thường.

Surge giúp Pod mới được tạo và kiểm tra sức khỏe trước khi giảm Pod cũ. Đổi lại, cluster phải có tài nguyên để chạy các Pod bổ sung.

### 1.2. `maxUnavailable` là ngân sách capacity có thể thiếu

Với 10 replica và `maxUnavailable: 2`, rollout có thể tạm thời chỉ duy trì tối thiểu 8 Pod Available do chính tiến trình rollout, giả định các Pod còn lại khỏe và không có sự cố ngoài dự kiến.

Giá trị này cho phép controller giảm Pod cũ trước khi Pod mới thay thế hoàn toàn, nhờ đó giảm nhu cầu chạy dư tài nguyên. Đổi lại, capacity phục vụ có thể thấp hơn trong lúc rollout.

### 1.3. Hai tham số phối hợp

| Cấu hình | Hành vi dự kiến | Đổi lại |
|---|---|---|
| `maxSurge > 0`, `maxUnavailable: 0` | Tạo Pod mới trước, chỉ giảm Pod cũ khi Pod mới đủ Available | Giữ capacity tốt hơn nhưng cần tài nguyên surge |
| `maxSurge: 0`, `maxUnavailable > 0` | Giảm Pod cũ rồi tạo Pod mới theo ngân sách unavailable | Ít cần tài nguyên dư nhưng capacity giảm tạm thời |
| Cả hai lớn hơn 0 | Có thể vừa tạo mới vừa giảm cũ theo từng bước | Cân bằng thời gian, capacity và tài nguyên |

Ít nhất một trong hai tham số phải cho phép tiến triển. Không thể đặt đồng thời `maxSurge: 0` và `maxUnavailable: 0` cho một RollingUpdate hợp lệ vì controller không được tạo thêm Pod cũng không được giảm Pod cũ.

## 2. Cách tính giá trị hiệu dụng

Hai tham số nhận số nguyên hoặc phần trăm dạng chuỗi. Nếu dùng phần trăm, Kubernetes tính theo số replica mong muốn của Deployment:

- `maxSurge` làm tròn **lên** (round up).
- `maxUnavailable` làm tròn **xuống** (round down).

Với số replica mong muốn là \(D\), phần trăm surge là \(p_s\), phần trăm unavailable là \(p_u\):

\[
S = \lceil D \times p_s \rceil
\]

\[
U = \lfloor D \times p_u \rfloor
\]

Trong đó \(S\) là số Pod surge hiệu dụng và \(U\) là số Pod unavailable hiệu dụng. Nếu trường được khai báo bằng số nguyên, giá trị đó được dùng trực tiếp.

### 2.1. Ví dụ với mặc định 25%

Kubernetes Deployment mặc định dùng `maxSurge: 25%` và `maxUnavailable: 25%` nếu không khai báo hai trường này trong RollingUpdate. Cách làm tròn tạo ra kết quả khác nhau với workload nhỏ:

| Desired replicas \(D\) | Surge 25% (làm tròn lên) | Unavailable 25% (làm tròn xuống) | Tổng Pod không Terminating tối đa theo surge budget | Mức Available tối thiểu theo rollout budget* |
|---:|---:|---:|---:|---:|
| 1 | 1 | 0 | 2 | 1 |
| 2 | 1 | 0 | 3 | 2 |
| 3 | 1 | 0 | 4 | 3 |
| 4 | 1 | 1 | 5 | 3 |
| 5 | 2 | 1 | 7 | 4 |
| 7 | 2 | 1 | 9 | 6 |
| 10 | 3 | 2 | 13 | 8 |
| 20 | 5 | 5 | 25 | 15 |

*Mức Available tối thiểu là mục tiêu ngân sách do rollout cho phép khi các Pod còn lại hoạt động bình thường; sự cố node, dependency, probe hoặc ứng dụng có thể làm số thực tế thấp hơn.

### 2.2. Vì sao replica nhỏ có kết quả khác trực giác?

Với 3 replica, 25% của 3 là 0,75. Surge được làm tròn lên thành 1, còn unavailable được làm tròn xuống thành 0. Vì vậy, mặc định cho phép tạo một Pod dư và không cho phép rollout chủ động làm giảm số Pod Available.

Với 4 replica, 25% là đúng 1. Controller có thể dùng một Pod surge và một Pod unavailable. Không nên suy ra rằng “25%” luôn có cùng số lượng Pod cho mọi workload; phải tính trên desired replicas thực tế.

### 2.3. Giá trị số nguyên và phần trăm

Ví dụ:

```yaml
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxSurge: 2
    maxUnavailable: 1
```

Hai số nguyên trên tương ứng tối đa 2 Pod surge và 1 Pod unavailable, không phụ thuộc việc desired replicas là 5 hay 20. Nếu muốn tham số co giãn theo quy mô workload, dùng phần trăm:

```yaml
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxSurge: 30%
    maxUnavailable: 10%
```

Với 7 replica, cấu hình phần trăm trên cho \(S=\lceil2,1\rceil=3\), \(U=\lfloor0,7\rfloor=0\). Với 10 replica, \(S=3\), \(U=1\). Kiểm tra giá trị hiệu dụng trước khi phát hành, nhất là với workload có ít replica.

## 3. Mô hình ngân sách Pod trong rollout

Để ước lượng ban đầu, đặt:

- \(D\): số replica mong muốn.
- \(S\): `maxSurge` hiệu dụng.
- \(U\): `maxUnavailable` hiệu dụng.
- \(A_{min}\): mức Available tối thiểu theo ngân sách rollout.
- \(P_{peak}\): số Pod không Terminating tối đa được phép do surge.

Ước lượng cơ bản:

\[
P_{peak} \approx D + S
\]

\[
A_{min} \approx D - U
\]

Đây là giới hạn lập kế hoạch cho rollout, không phải cam kết scheduler sẽ tạo đủ Pod. Số Pod thực tế còn phụ thuộc tiến độ ReplicaSet, readiness, lỗi scheduling, scale event và Pod Terminating.

### 3.1. Ví dụ: 7 replica, mặc định 25%

Với \(D=7\):

- \(S=\lceil7\times0,25\rceil=2\).
- \(U=\lfloor7\times0,25\rfloor=1\).
- Mức surge theo phép tính: \(7+2=9\) Pod không Terminating.
- Mức Available tối thiểu do rollout cho phép: \(7-1=6\).

Một tiến trình có thể tạo hai Pod mới, chờ chúng Ready/Available rồi giảm Pod cũ trong giới hạn. Controller không nhất thiết thực hiện đúng một chuỗi duy nhất như “tạo đủ 2 rồi xóa 1”; bước cụ thể phụ thuộc trạng thái các ReplicaSet và số Pod đã Available.

### 3.2. Ví dụ: ưu tiên không giảm capacity

Với 10 replica, chọn `maxSurge: 3`, `maxUnavailable: 0`:

- Controller được phép có tối đa 13 Pod không Terminating theo surge budget.
- Rollout không chủ động giảm số Available dưới 10 do ngân sách unavailable.
- Nếu 3 Pod mới Pending hoặc chưa Ready, Pod cũ vẫn cần giữ để duy trì capacity.
- Nếu cluster chỉ đủ tài nguyên cho đúng 10 Pod, rollout có thể chờ mãi vì không có chỗ chạy Pod mới.

Đây là cấu hình phù hợp khi giữ capacity quan trọng và cluster đã dự trù tài nguyên surge.

### 3.3. Ví dụ: giới hạn tài nguyên dư

Với 10 replica, chọn `maxSurge: 0`, `maxUnavailable: 2`:

- Không tạo Pod vượt quá desired count theo surge budget.
- Có thể giảm tới hai Pod Available trong quá trình thay thế.
- Khi Pod cũ được giảm, scheduler mới có chỗ để cấp phát Pod mới.
- Capacity phục vụ có thể giảm tạm thời xuống khoảng 8 replica nếu các Pod còn lại khỏe.

Đây là lựa chọn khi tài nguyên cluster chặt và ứng dụng chịu được capacity giảm có kiểm soát. Phải xác minh tải còn lại không vượt khả năng phục vụ.

### 3.4. Đừng coi công thức là số Pod chắc chắn sẽ chạy

`maxSurge` là giới hạn rollout controller được phép dùng, không phải lệnh scheduler phải cấp phát. Nếu không đủ tài nguyên hoặc vi phạm scheduling constraint, Pod mới có thể ở Pending. Ngược lại, số Pod hiển thị trong API có thể cao hơn \(D+S\) khi Pod cũ đang Terminating và chưa thoát process.

## 4. Pod Terminating và số Pod nhìn thấy trong cluster

Một điểm dễ gây nhầm lẫn là số Pod hiển thị bằng `kubectl get pods` có thể vượt `replicas + maxSurge` trong lúc rollout.

Khi Deployment controller giảm một ReplicaSet cũ, Pod được đánh dấu Terminating nhưng process chưa chắc thoát ngay. Thời gian này có thể kéo dài do:

- `terminationGracePeriodSeconds`.
- `preStop` hook.
- Graceful shutdown/drain request và connection.
- Node/kubelet chậm phản hồi hoặc Pod đang bị kẹt termination.

Pod Terminating không được tính giống một Pod active thông thường trong việc giới hạn surge. Vì vậy, controller có thể tạo Pod thay thế trong khi Pod cũ vẫn còn tồn tại ở trạng thái Terminating; tổng số Pod object quan sát được có thể vượt `desired + maxSurge`.

### 4.1. Ví dụ về tổng Pod thực tế

Giả sử Deployment có 10 replica và `maxSurge: 2`. Controller tạo hai Pod mới, sau đó đánh dấu hai Pod cũ là Terminating. Khi hai Pod cũ vẫn đang drain, chúng không còn được tính như Pod active trong surge budget nên controller có thể tạo thêm Pod mới để tiếp tục rollout. Ở một thời điểm, cluster có thể quan sát thấy:

- 10 Pod non-terminating đang active, gồm 8 Pod cũ và 2 Pod mới ban đầu.
- 2 Pod mới được tạo tiếp khi các Pod cũ trước đó vẫn đang Terminating.
- 2 Pod cũ đang Terminating.

Tổng object Pod có thể là 14 trong một khoảng thời gian, dù surge budget là 2. Khi tính capacity node, cần tính cả request của container còn tồn tại trong Pod Terminating cho tới khi tài nguyên thực sự được giải phóng.

### 4.2. Tác động lên tài nguyên

Pod Terminating vẫn có thể chiếm:

- CPU/memory request và limit cho tới khi container kết thúc.
- Pod IP/CNI address.
- Volume attachment hoặc mount.
- Connection tới database, broker và service khác.
- Slot trong quota hoặc giới hạn Pod/node tùy resource và thời điểm giải phóng.

Nếu graceful shutdown kéo dài, rollout có thể cần nhiều tài nguyên hơn phép tính \(D+S\). Đặt grace period phù hợp với request/session thực tế, nhưng không kéo dài vô hạn.

### 4.3. Quan sát các trạng thái riêng biệt

Không chỉ đếm Pod. Phân biệt:

- Pod object tồn tại.
- Pod đang Pending/ContainerCreating/Running/Terminating.
- Container Ready.
- Pod Ready.
- Pod Available theo Deployment (đã Ready liên tục ít nhất `minReadySeconds`).
- ReplicaSet mới đã có đủ `updatedReplicas`.

Một Pod Running chưa chắc Ready; một Pod Ready chưa chắc đã Available nếu `minReadySeconds` chưa hết.

## 5. Readiness, minReadySeconds và tiến độ rollout

### 5.1. Readiness quyết định Pod có được tính phục vụ hay không

Readiness probe xác định container/Pod có sẵn sàng nhận traffic không. Nếu Pod mới chưa Ready, Deployment controller không thể coi nó là một Pod Available để bù cho capacity đã giảm.

Probe nên kiểm tra khả năng phục vụ request thực tế nhưng tránh phụ thuộc optional dependency theo cách làm toàn bộ replica fail readiness. Readiness không thay thế liveness và không đảm bảo ứng dụng đúng nghiệp vụ.

### 5.2. `minReadySeconds`

`minReadySeconds` là khoảng thời gian Pod phải ở trạng thái Ready liên tục trước khi Deployment coi nó là Available. Tham số này giúp tránh promotion quá sớm khi ứng dụng vừa mở cổng nhưng chưa ổn định.

Ví dụ Pod mới Ready sau 20 giây, `minReadySeconds: 30`, thì Deployment cần đợi thêm khoảng 30 giây ổn định trước khi tính Pod là Available. Nếu readiness chuyển false trong khoảng này, thời gian ổn định được tính lại.

### 5.3. Startup probe và thời gian khởi động

Startup probe bảo vệ ứng dụng khởi động chậm khỏi bị liveness kiểm tra quá sớm. Trong rollout, thời gian pull image, init container, mount volume, warm cache và startup có thể làm Pod mới chưa Ready lâu hơn dự kiến.

Tính các khoảng thời gian này vào rollout duration. Nếu Pod khởi động chậm hơn `progressDeadlineSeconds`, Deployment có thể báo tiến độ thất bại dù Pod vẫn đang thử khởi động.

### 5.4. `progressDeadlineSeconds` không tự rollback

Deployment có thể đặt `progressDeadlineSeconds` để xác định thời gian tối đa không có tiến triển được ghi nhận. Khi vượt deadline, controller đặt condition `ProgressDeadlineExceeded`. Kubernetes không tự động rollback Deployment về revision trước chỉ vì condition này xuất hiện.

Release automation/operator cần đọc condition, alert và thực hiện pause/rollback theo policy. Không nhầm `kubectl rollout status` thất bại với việc cluster đã tự quay lại version cũ.

## 6. Tính khả năng cấp phát Pod thực tế

Để rollout thành công, scheduler phải tìm được node phù hợp cho từng Pod mới. `maxSurge` có thể cho phép tạo Pod nhưng không dành sẵn tài nguyên cho Pod đó.

### 6.1. CPU và memory request

Scheduler chủ yếu dùng resource requests để quyết định Pod có thể đặt lên node hay không. Với Pod có request:

- CPU: 500m.
- Memory: 1 GiB.

10 replica cần tối thiểu khoảng 5 CPU và 10 GiB memory request cho workload đó, chưa tính overhead khác. Nếu surge 3, ngân sách lập kế hoạch tăng lên khoảng 6,5 CPU và 13 GiB memory request cho 13 Pod active.

Đây là phép nhân đơn giản theo Pod request. Khi tính effective request của một Pod, áp dụng quy tắc Kubernetes cho tổng request của container chạy đồng thời và request lớn nhất của init container, sau đó tính thêm Pod overhead nếu có. Cộng tiếp sidecar, DaemonSet, workload hệ thống và Pod Terminating còn giữ tài nguyên. CPU limit và memory limit ảnh hưởng runtime/throttling/OOM nhưng không thay thế request khi lập kế hoạch scheduling.

### 6.2. ResourceQuota và LimitRange

Namespace có thể giới hạn tổng CPU/memory request, limit hoặc số Pod. ResourceQuota có thể chặn Pod surge dù node còn tài nguyên. LimitRange có thể áp default request/limit hoặc từ chối Pod nếu cấu hình không hợp lệ.

Kiểm tra quota trước rollout, đặc biệt khi `maxSurge` được tăng. Không chỉ xem `kubectl top nodes`; cần xem request đã được allocate và quota còn lại.

### 6.3. Node selector, affinity và taint

Pod mới có thể Pending dù cluster còn CPU/memory vì:

- `nodeSelector` hoặc required node affinity không khớp node nào.
- Taint không có toleration tương ứng.
- Pod anti-affinity bắt buộc không cho đặt chung node.
- Topology spread constraint không thỏa skew/zone.
- Node pool cần thiết chưa scale kịp hoặc autoscaler không thể tạo node phù hợp.

Kiểm tra event của Pod để biết scheduler từ chối vì điều kiện nào.

### 6.4. Volume và zone

PVC/PV có thể gắn với một zone hoặc node topology. Pod surge có thể không mount được volume do:

- Access mode không cho phép nhiều Pod mount đồng thời theo cách workload yêu cầu.
- Volume attachment limit của node/cloud provider.
- PV topology không tương thích với node được chọn.
- Storage provisioner chưa cấp volume mới.

Ứng dụng stateful cần đánh giá volume semantics và controller phù hợp. `maxSurge` của Deployment không tự giải quyết việc nhiều Pod dùng chung một volume.

### 6.5. Pod IP, CNI và giới hạn node

Surge cần thêm Pod IP. CNI/IPAM có thể hết địa chỉ hoặc node đạt giới hạn số Pod. Một cluster đủ CPU/memory vẫn có thể không tạo được Pod vì hết IP hoặc giới hạn Pod per node.

Kiểm tra capacity mạng và node trước khi chọn surge lớn.

### 6.6. Image pull và admission

Image registry throttling, image pull secret sai, admission policy, quota, webhook timeout hoặc policy security có thể làm Pod không khởi tạo được. Những lỗi này không giải quyết bằng cách tăng `maxSurge`.

## 7. Ví dụ tính capacity cho rollout

Giả sử một Deployment có:

- Desired replicas: 12.
- Mỗi Pod request: 400m CPU và 768 MiB memory.
- `maxSurge: 25%`.
- `maxUnavailable: 0`.

Tính:

- Surge (S=\lceil12\times0,25\rceil=3).
- Unavailable (U=0).
- Pod active tối đa theo surge budget: (12+3=15).
- CPU request cho 15 Pod: (15\times0,4=6) CPU.
- Memory request cho 15 Pod: (15\times768=11.520) MiB, khoảng 11,25 GiB.

Nếu node pool chỉ còn 4 CPU và 8 GiB memory allocatable, rollout không thể tạo đủ 3 Pod surge. Với `maxUnavailable: 0`, controller cần giữ Pod cũ để bảo vệ capacity nên rollout có thể bị chậm hoặc kẹt cho tới khi có tài nguyên.

Nếu giảm `maxSurge` xuống 1, nhu cầu peak theo Pod request là 13 Pod, khoảng 5,2 CPU và 9.984 MiB. Vẫn cần kiểm tra tài nguyên thực tế và scheduling constraints; không được kết luận chắc chắn chỉ từ phép tính tổng cluster vì tài nguyên có thể phân mảnh giữa node/zone.

### 7.1. Capacity phải tính theo node, không chỉ tổng cluster

Cluster có tổng 10 CPU trống nhưng mỗi node chỉ còn 1 CPU, trong khi Pod cần 2 CPU, thì Pod vẫn Pending. Scheduler cần tìm một node đủ request cho từng Pod; tổng tài nguyên toàn cluster không thể thay thế yêu cầu fit trên node.

### 7.2. Tính cả Pod Terminating

Nếu mỗi Pod cũ cần 45 giây để drain, rollout nhanh có thể tạo nhiều Pod Terminating đồng thời. Lập kế hoạch peak cần cộng request của các container chưa dừng và kiểm tra Pod IP/volume attachment còn giữ. Với workload có long-lived connection, drain time có thể là yếu tố chi phối tốc độ rollout.

## 8. Chọn maxSurge và maxUnavailable theo mục tiêu

### 8.1. Giữ capacity và giảm downtime

Chọn `maxUnavailable: 0` và `maxSurge` lớn hơn 0 khi:

- Service cần duy trì đủ replica phục vụ.
- Có capacity dư để chạy Pod mới.
- Pod mới khởi động nhanh và readiness đáng tin.
- Dependency chịu được kết nối đồng thời từ phiên bản cũ và mới.

Rủi ro: nếu cluster không có headroom, Pod mới Pending và rollout không tiến triển. Nếu surge quá lớn, nhiều Pod mới cùng khởi động có thể tạo spike vào database/cache hoặc registry.

### 8.2. Tiết kiệm tài nguyên

Chọn `maxSurge: 0` và `maxUnavailable` lớn hơn 0 khi:

- Cluster không có nhiều tài nguyên dư.
- Ứng dụng chịu được giảm capacity tạm thời.
- Tải có đủ headroom để chạy trên số replica còn lại.
- Có cơ chế load shedding/autoscaling phù hợp.

Rủi ro: latency và queue lag có thể tăng khi số Pod phục vụ giảm. Nếu dependency hoặc workload đã sát giới hạn, rollout có thể làm vi phạm SLO.

### 8.3. Cân bằng

Chọn một giá trị surge vừa phải và unavailable nhỏ khi:

- Có một phần headroom nhưng không đủ để chạy hai fleet hoàn chỉnh.
- Có thể chấp nhận giảm một phần capacity trong thời gian ngắn.
- Muốn rollout tiến triển mà không gây spike quá lớn.

Thử nghiệm trên staging với traffic gần thực tế để xác định tốc độ an toàn.

### 8.4. Gợi ý cấu hình theo tình huống

| Tình huống | Cấu hình gợi ý để bắt đầu | Điều kiện phải kiểm tra |
|---|---|---|
| API cốt lõi, ưu tiên giữ capacity | `maxSurge: 25%`, `maxUnavailable: 0` | Headroom, quota, startup/readiness và dependency load |
| Workload ít replica, cần giữ đủ instance | `maxSurge: 1`, `maxUnavailable: 0` | Có thể chạy thêm ít nhất một Pod và thỏa topology |
| Worker stateless, chịu giảm concurrency | `maxSurge: 0`, `maxUnavailable: 1` | Queue lag, throughput và khả năng xử lý backlog |
| Cluster tài nguyên hạn chế | `maxSurge: 1`, `maxUnavailable: 1` | Capacity còn lại phải đủ cho tải tối thiểu |
| Service có startup rất chậm | Surge nhỏ/vừa, unavailable thấp | Graceful termination, minReadySeconds và rollout deadline |

Đây là điểm khởi đầu, không phải giá trị mặc định cho mọi hệ thống. Phải xác định từ SLO, số replica, Pod request, topology và hành vi dependency.

## 9. Cấu hình Deployment mẫu

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: production
spec:
  replicas: 7
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  revisionHistoryLimit: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 2
      maxUnavailable: 1
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
        version: v2
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: api
          image: registry.example.test/checkout@sha256:REPLACE_WITH_VERIFIED_DIGEST
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 400m
              memory: 768Mi
            limits:
              cpu: "1"
              memory: 1Gi
          startupProbe:
            httpGet:
              path: /startup
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 3
            timeoutSeconds: 1
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /live
              port: http
            periodSeconds: 10
            timeoutSeconds: 1
            failureThreshold: 3
```

Với 7 replica, `maxSurge: 2` và `maxUnavailable: 1` cho phép tối đa hai Pod surge và tối đa một Pod unavailable do ngân sách rollout. `minReadySeconds: 10` yêu cầu Pod mới giữ trạng thái Ready đủ 10 giây trước khi được tính Available. Thay image digest placeholder bằng digest thực đã xác minh và điều chỉnh resource/probe theo số đo.

### 9.1. Ví dụ giữ đủ capacity

```yaml
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxSurge: 2
    maxUnavailable: 0
```

Controller phải có khả năng tạo Pod mới trước khi giảm Pod cũ. Nếu Pod mới không schedule hoặc không Ready, rollout dừng tiến triển và giữ Pod cũ.

### 9.2. Ví dụ không dùng surge

```yaml
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxSurge: 0
    maxUnavailable: 1
```

Controller có thể giảm một Pod cũ rồi tạo Pod mới thay thế. Dùng khi workload chịu được giảm một replica và cluster không có chỗ cho Pod dư.

### 9.3. Recreate không dùng hai tham số này

```yaml
strategy:
  type: Recreate
```

Khi `type: Recreate`, Kubernetes dừng các Pod thuộc Deployment cũ trước khi tạo Pod mới theo semantics của Recreate. `maxSurge` và `maxUnavailable` thuộc RollingUpdate và không điều khiển Recreate.

## 10. PDB, HPA và các giới hạn thường bị nhầm

### 10.1. PodDisruptionBudget không thay thế maxUnavailable

PodDisruptionBudget (PDB) giới hạn số Pod có thể bị gián đoạn bởi voluntary disruption thông qua Eviction API, ví dụ thao tác drain node. PDB không phải bộ điều khiển giới hạn số Pod Deployment được phép xóa trong chính RollingUpdate.

Deployment rollout dùng `maxSurge`/`maxUnavailable` để điều phối thay Pod. Cần cấu hình cả PDB và Deployment strategy, nhưng không dùng PDB để thay thế ngân sách rollout.

### 10.2. HPA thay đổi desired replicas trong lúc rollout

HPA có thể tăng/giảm `spec.replicas` trong khi Deployment đang rollout. Khi \(D\) thay đổi, số surge/unavailable hiệu dụng theo phần trăm cũng có thể thay đổi. Capacity dự kiến ban đầu vì vậy có thể không còn đúng.

Theo dõi HPA desired/current replicas, metric và Deployment status trong suốt rollout. Nếu HPA scale up, số Pod cần schedule có thể tăng; nếu scale down, controller có thể thay đổi tốc độ rollout. Đảm bảo GitOps/pipeline không tranh quyền ghi `spec.replicas` với HPA.

### 10.3. Resource requests và limits

Requests ảnh hưởng scheduling; limits ảnh hưởng giới hạn runtime. Pod có request thấp nhưng limit cao vẫn được schedule dựa trên request, song có thể tranh tài nguyên khi chạy. Pod request quá thấp có thể làm phép tính capacity lạc quan; Pod request quá cao có thể khiến surge Pending dù node có CPU thực tế.

Đặt requests dựa trên usage và headroom thực tế, có tính tới sidecar/init container.

### 10.4. Deployment khác StatefulSet

Các tham số trong bài áp dụng cho Deployment RollingUpdate. StatefulSet có semantics update theo ordinal/partition và cấu hình khác; không sao chép máy móc `maxSurge`/`maxUnavailable` sang StatefulSet. Với database, broker hoặc workload có identity/storage ổn định, cần đọc đúng semantics của controller tương ứng.

## 11. Vì sao rollout bị kẹt?

### 11.1. Pod mới Pending

Nguyên nhân thường gặp:

- Insufficient cpu/memory.
- ResourceQuota exceeded.
- Không đủ node phù hợp với node affinity/selector.
- Taint/toleration không khớp.
- Pod anti-affinity hoặc topology spread không thỏa.
- Hết Pod IP hoặc node đạt giới hạn Pod.
- PVC/PV topology hoặc attach limit không phù hợp.

Hướng xử lý: xem `kubectl describe pod`, scheduler events, quota, node allocatable/request đã dùng và topology. Tăng `maxSurge` không giải quyết thiếu capacity; đôi khi còn làm yêu cầu tài nguyên cao hơn.

### 11.2. Pod mới Running nhưng chưa Ready

Nguyên nhân:

- Readiness endpoint sai hoặc phụ thuộc optional service.
- Startup quá chậm, migration/config lỗi.
- Dependency unavailable hoặc connection pool không mở được.
- App crash sau khi bắt đầu nhận request.
- Probe timeout/threshold không phù hợp.

Hướng xử lý: xem container logs, probe events, application metrics và dependency health. Không giảm Pod cũ khi Pod mới chưa đủ điều kiện Available nếu muốn giữ capacity.

### 11.3. Pod cũ Terminating lâu

Nguyên nhân:

- `preStop` hook chờ quá lâu.
- Graceful shutdown không kết thúc active request/session.
- Process không xử lý SIGTERM đúng.
- Node/kubelet không phản hồi.
- Finalizer hoặc storage detach liên quan.

Hướng xử lý: kiểm tra termination timestamp, hook, active connection, grace period và log shutdown. Tránh force delete nếu chưa hiểu tác động lên request, dữ liệu hoặc volume.

### 11.4. Deployment ProgressDeadlineExceeded

Condition này cho biết Deployment không ghi nhận tiến triển trong thời hạn. Nó không tự cho biết nguyên nhân và không tự rollback. Kiểm tra ReplicaSet events, Pod scheduling/readiness, image pull, quota và controller events; sau đó quyết định sửa config, tăng capacity, pause hay rollback.

## 12. Quan sát số lượng Pod và tiến độ

Trong rollout, theo dõi ít nhất bốn lớp:

1. **Deployment:** desired replicas, updated replicas, ready/available/unavailable và rollout condition.
2. **ReplicaSet:** số replica cũ/mới và revision.
3. **Pod:** phase, Ready condition, node, start/termination time, restart và events.
4. **Application:** request rate, error, latency, business success, dependency saturation và active connection.

Các lệnh tham khảo:

```bash
kubectl get deployment checkout-api -n production -w
kubectl rollout status deployment/checkout-api -n production
kubectl get rs -n production -l app=checkout-api
kubectl get pods -n production -l app=checkout-api -o wide
kubectl describe deployment checkout-api -n production
kubectl describe pod <pod-name> -n production
kubectl get events -n production --sort-by=.lastTimestamp
```

Lệnh dùng placeholder `<pod-name>` cần thay bằng Pod thực tế. `kubectl rollout status` cho biết tiến độ Deployment nhưng cần kết hợp events và metrics để hiểu vì sao rollout chậm.

### 12.1. Các trường cần đọc

- `spec.replicas`: desired replicas.
- `status.replicas`: tổng replica được Deployment ghi nhận.
- `status.updatedReplicas`: replica thuộc Pod template mới.
- `status.readyReplicas`: replica Ready.
- `status.availableReplicas`: replica Available.
- `status.unavailableReplicas`: replica chưa Available theo trạng thái Deployment.

Các trường status có thể cập nhật trễ theo reconciliation. Khi phân tích, đối chiếu ReplicaSet và Pod để hiểu số lượng thực tế.

### 12.2. Không chỉ xem `kubectl top`

`kubectl top` cho biết usage hiện tại, không cho biết toàn bộ scheduling request/allocatable/quota. Để dự báo surge, xem:

- Node allocatable và requests đã được allocate.
- Namespace ResourceQuota.
- Pod requests bao gồm sidecar/init container.
- Pod Pending và scheduler events.
- Pod Terminating chưa giải phóng tài nguyên.
- Autoscaler node pool và thời gian tạo node.

## 13. Ước lượng thời gian rollout

Thời gian rollout không chỉ là số Pod chia cho surge. Nó phụ thuộc vào:

- Thời gian schedule và pull image.
- Init container/startup.
- Thời gian readiness đạt.
- `minReadySeconds`.
- Tốc độ giảm Pod cũ và graceful termination.
- Node autoscaling và volume attach.
- Dependency load trong giai đoạn nhiều version chạy song song.

Ví dụ, nếu mỗi wave tạo 2 Pod, mỗi Pod mất 40 giây để Ready và thêm 10 giây `minReadySeconds`, thời gian tối thiểu của một wave có thể xấp xỉ 50 giây nếu hai Pod khởi động song song và không có bước nào khác chi phối. Nhiều wave, Pod Terminating hoặc scheduling chậm sẽ kéo dài tổng rollout.

Không đặt `progressDeadlineSeconds` thấp hơn thời gian rollout bình thường đã đo. Ngược lại, deadline quá dài làm chậm phát hiện rollout bị kẹt.

## 14. Rollout và autoscaling node

Cluster Autoscaler hoặc node autoscaler có thể tạo node khi Pod Pending do thiếu capacity, nhưng quá trình này không tức thời. Cần tính:

- Node pool có cho phép scale tới giới hạn không.
- Quota cloud còn đủ để tạo VM/node không.
- Instance type có đủ CPU/memory và phù hợp Pod request không.
- Zone/region có capacity không.
- Thời gian provisioning, bootstrap và node Ready.
- Pod topology/volume có cho phép đặt trên node mới không.

Nếu rollout cần surge gấp nhưng node autoscaler mất vài phút để tạo node, Pod cũ vẫn cần phục vụ traffic trong thời gian chờ. Đây là một lý do nên kiểm tra headroom trước khi deploy dịch vụ có SLO cao.

## 15. Tương tác với traffic và graceful shutdown

`maxUnavailable` và `maxSurge` điều khiển replica rollout, không trực tiếp điều khiển connection draining ở load balancer.

Trước khi Pod cũ kết thúc:

- Readiness cần chuyển NotReady để ngừng nhận traffic mới.
- EndpointSlice/Ingress/Load Balancer cần thời gian cập nhật.
- HTTP/1.1, HTTP/2/gRPC và WebSocket/SSE cần drain theo protocol.
- Request đang chạy phải có deadline.
- Outbound dependency chỉ đóng sau khi handler cần nó đã kết thúc.

Nếu Pod cũ Terminating quá lâu, surge có thể làm tổng tài nguyên tăng. Nếu force terminate quá sớm, request và session có thể bị ngắt. Chọn termination grace period và maxSurge cùng nhau, dựa trên thời gian drain thực đo.

## 16. Quy trình chọn tham số

1. Xác định desired replicas ở tải bình thường và tải cao.
2. Xác định capacity tối thiểu cần duy trì theo SLO.
3. Chọn mức unavailable tối đa ứng dụng có thể chịu.
4. Tính surge cần thiết để thay Pod mà không giảm capacity.
5. Tính CPU/memory request peak, quota, Pod IP và volume constraints.
6. Cộng overhead do Pod Terminating/graceful shutdown.
7. Kiểm tra startup/readiness/minReadySeconds và rollout deadline.
8. Kiểm tra HPA, PDB, autoscaler và topology.
9. Chạy thử staging với tải gần production.
10. Theo dõi Pod allocation, SLO và thời gian rollout; điều chỉnh từng tham số.

## 17. Bài thực hành: dự báo và quan sát Pod allocation

Thực hành trên namespace staging với một Deployment stateless. Không thay đổi production trong bài tập.

1. **Tạo baseline.** Deploy 7 replica; ghi CPU/memory request, Ready/Available, node distribution và request rate.
2. **Tính mặc định.** Tính `maxSurge` và `maxUnavailable` 25% cho 7 replica; dự đoán số Pod surge và mức Available tối thiểu.
3. **Đo RollingUpdate với surge.** Cấu hình `maxSurge: 2`, `maxUnavailable: 0`; đổi image digest và quan sát ReplicaSet/Pod.
4. **Ghi Pod lifecycle.** Đếm Pod mới, cũ, Ready, Available và Terminating theo thời gian.
5. **Mô phỏng capacity hạn chế.** Giảm quota hoặc dùng node pool nhỏ trong staging; xác minh Pod Pending và đọc scheduler events.
6. **Thử unavailable budget.** Cấu hình `maxSurge: 0`, `maxUnavailable: 1`; rollout lại và đo mức giảm capacity.
7. **Thử readiness chậm.** Tăng thời gian startup hoặc `minReadySeconds`; quan sát controller chờ Pod Available.
8. **Thử graceful termination.** Cho Pod cũ drain một request dài; đo thời gian Pod Terminating và tài nguyên còn chiếm.
9. **Thử HPA.** Thay đổi tải trong rollout; quan sát desired replicas và tính lại surge budget.
10. **Phân tích rollout stuck.** Tạo một Pod template không schedule được hoặc readiness fail; xác định nguyên nhân và quyết định pause/rollback.
11. **Khôi phục.** Trả quota/capacity/config về trạng thái hợp lệ và hoàn tất rollout.
12. **Báo cáo.** So sánh dự báo với số Pod thực tế, peak CPU/memory request, rollout duration và SLO.

Bảng ghi nhận:

| Chỉ số | Dự báo | Quan sát thực tế |
|---|---:|---:|
| Desired replicas | … | … |
| Effective maxSurge | … | … |
| Effective maxUnavailable | … | … |
| Peak non-terminating Pods | … | … |
| Peak total Pod objects | … | … |
| Available replicas thấp nhất | … | … |
| Pod Pending cao nhất | … | … |
| Pod Terminating đồng thời | … | … |
| CPU request peak | … | … |
| Memory request peak | … | … |
| Rollout duration | … | … |
| Request error/latency impact | … | … |
| Nguyên nhân rollout chậm/kẹt | … | … |

**Tiêu chí hoàn thành:** người học tính đúng giá trị phần trăm và cách làm tròn; dự đoán được surge/unavailable budget; giải thích được chênh lệch giữa giới hạn controller và số Pod quan sát được; xác định được ít nhất một nguyên nhân Pod Pending/Terminating; và chọn được cấu hình phù hợp với capacity cùng SLO.

## 18. Checklist trước RollingUpdate

- [ ] Desired replicas và traffic peak đã được xác định.
- [ ] `maxSurge`/`maxUnavailable` được tính theo cách làm tròn của Kubernetes.
- [ ] Ít nhất một trong hai giá trị cho phép rollout tiến triển.
- [ ] Mức Available tối thiểu đáp ứng capacity/SLO.
- [ ] Cluster có CPU/memory request headroom cho surge.
- [ ] ResourceQuota/LimitRange còn đủ.
- [ ] Node affinity, taint, topology spread và anti-affinity cho phép schedule Pod mới.
- [ ] Pod IP/CNI, node Pod limit và cloud node quota đủ.
- [ ] PVC/PV topology và volume attach limit đã được kiểm tra.
- [ ] Image registry, pull secret và admission policy sẵn sàng.
- [ ] Readiness/startup probe phản ánh đúng khả năng phục vụ.
- [ ] `minReadySeconds` và `progressDeadlineSeconds` dựa trên số đo.
- [ ] Graceful shutdown/termination grace period không làm surge tích tụ quá mức.
- [ ] HPA và PDB được hiểu đúng vai trò; không dùng PDB thay maxUnavailable.
- [ ] Theo dõi Deployment, ReplicaSet, Pod phase/condition và application SLI.
- [ ] Có runbook pause/rollback và kiểm tra schema/data compatibility.

**Nguyên tắc vận hành:** `maxSurge` xác định mức Pod tăng thêm mà rollout có thể dùng; `maxUnavailable` xác định mức capacity có thể thiếu do rollout. Hai giá trị chỉ tạo ngân sách cho controller. Khả năng cấp phát thực tế còn phụ thuộc scheduler, quota, topology, storage, IP và thời gian Pod cũ thoát. Hãy dự báo cả Pod mới lẫn Pod Terminating, sau đó xác minh bằng trạng thái Deployment/ReplicaSet/Pod và metric ứng dụng.
