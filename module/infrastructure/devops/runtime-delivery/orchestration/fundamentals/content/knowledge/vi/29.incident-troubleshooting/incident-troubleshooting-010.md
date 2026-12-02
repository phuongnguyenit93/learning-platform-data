# Cập nhật bị treo, workload không dừng được hoặc không đủ bản sao khả dụng

Trong Kubernetes, một Deployment có thể vẫn tồn tại nhưng ứng dụng không phục vụ được lưu lượng như mong đợi. Bản cập nhật có thể đứng lâu ở trạng thái progressing, Pod cũ có thể ở trạng thái Terminating, hoặc số Pod Ready thấp hơn số bản sao cần thiết. Những biểu hiện này thường liên quan đến quá trình rollout, khả năng lập lịch, kiểm tra sức khỏe, tài nguyên hoặc quá trình kết thúc Pod.

Khi xử lý, cần lần theo trạng thái mong muốn và trạng thái thực tế qua từng lớp: Deployment, ReplicaSet, Pod, node và container. Mục tiêu là xác định controller đang chờ điều kiện nào, nguyên nhân nằm ở đâu và hành động khôi phục nào giữ được mức sẵn sàng cũng như tính toàn vẹn dữ liệu.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Nhận biết các dấu hiệu rollout bị treo, Pod không kết thúc và số bản sao khả dụng không đủ.
- Đọc trạng thái Deployment, ReplicaSet, Pod, Events và điều kiện Progressing/Available để khoanh vùng nguyên nhân.
- Phân biệt lỗi cấu hình rollout, lỗi readiness, lỗi scheduling, lỗi node và lỗi vòng đời Pod.
- Thực hiện quy trình khôi phục có kiểm soát, đánh giá tác động của scale, rollback, force delete và thao tác với finalizer.
- Xác minh ứng dụng đã phục hồi bằng số bản sao Available, kiểm tra lưu lượng và tín hiệu quan sát.

## 1. Hiểu trạng thái rollout và tính khả dụng

Kubernetes vận hành theo mô hình khai báo. Người vận hành khai báo số bản sao, image, cấu hình và chính sách cập nhật trong Deployment. Deployment controller so sánh trạng thái mong muốn với trạng thái hiện tại, tạo hoặc điều chỉnh ReplicaSet; ReplicaSet controller tạo và xóa Pod để đưa số lượng Pod về gần trạng thái được yêu cầu. Scheduler gán Pod chưa được lập lịch vào node, kubelet trên node tạo container và thực hiện các probe.

Vì có nhiều controller và thành phần phối hợp, trạng thái `Running` của Pod chưa đủ để kết luận ứng dụng đã sẵn sàng. Pod có thể đang chạy container nhưng readiness probe thất bại, chưa được đưa vào EndpointSlice hoặc không xử lý được request thực tế.

### 1.1. Các khái niệm cần phân biệt

| Trạng thái hoặc khái niệm | Ý nghĩa | Cách diễn giải khi xử lý sự cố |
|---|---|---|
| Desired replicas | Số bản sao được khai báo trong Deployment hoặc scale target | Số lượng mà controller đang cố đạt tới |
| Ready | Pod đã vượt qua điều kiện sẵn sàng của container và Pod | Pod có thể nhận lưu lượng theo cơ chế Service nếu các điều kiện định tuyến khác cũng đúng |
| Available | Pod đã Ready liên tục ít nhất trong khoảng `minReadySeconds` của Deployment | Điều kiện được Deployment dùng để đánh giá số bản sao khả dụng |
| Updated replicas | Số Pod thuộc ReplicaSet của phiên bản mới | Cho biết rollout đã tạo được bao nhiêu Pod phiên bản mới |
| Unavailable replicas | Số bản sao chưa đạt trạng thái Available theo Deployment | Cho biết mức thiếu hụt khả dụng trong quá trình rollout |
| Terminating | Pod đang được xóa và thực hiện quy trình kết thúc | Pod có thể còn chạy trong thời gian grace period hoặc đang chờ cleanup |
| Progressing | Deployment đang tiến triển hoặc vừa có thay đổi liên quan đến rollout | Cần xem Reason và Message để biết controller đang chờ điều gì |
| ProgressDeadlineExceeded | Deployment không đạt tiến triển trong thời hạn khai báo | Đây là tín hiệu rollout bị đình trệ; controller không tự động rollback chỉ vì điều kiện này |

Các trạng thái `Ready`, `Available` và `Running` không đồng nghĩa. Ví dụ, Pod có thể ở `Running` nhưng readiness probe trả HTTP 503. Khi đó Pod không Ready và không được tính là bản sao khả dụng.

### 1.2. RollingUpdate và Recreate

Deployment hỗ trợ hai chiến lược cập nhật phổ biến:

- `RollingUpdate`: tạo dần Pod phiên bản mới và thu hẹp phiên bản cũ theo các giới hạn `maxSurge` và `maxUnavailable`.
- `Recreate`: xóa Pod của phiên bản cũ trước khi tạo Pod phiên bản mới. Chiến lược này có thể tạo khoảng gián đoạn dịch vụ trong lúc thay phiên bản.

Ví dụ cấu hình RollingUpdate:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
spec:
  replicas: 4
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 1
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      containers:
        - name: api
          image: example/api:v2
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
```

Với bốn bản sao, cấu hình trên cho phép Deployment tạo thêm tối đa một Pod vượt số bản sao mong muốn và cho phép tối đa một bản sao không khả dụng trong quá trình cập nhật. Khi dùng phần trăm, `maxSurge` được làm tròn lên và `maxUnavailable` được làm tròn xuống. Giá trị mặc định của cả hai thường là 25%.

`maxSurge` cần tài nguyên để chạy Pod mới trong lúc Pod cũ vẫn tồn tại. `maxUnavailable` cho phép giảm số bản sao khả dụng tạm thời. Nếu cluster không đủ CPU, RAM, quota hoặc chỗ đặt Pod mới, rollout có thể chờ scheduling. Nếu readiness không đạt, Pod mới không trở thành Available và controller có thể không tiếp tục thu hẹp ReplicaSet cũ.

`minReadySeconds` yêu cầu Pod duy trì trạng thái Ready trong một khoảng thời gian trước khi được tính là Available. `progressDeadlineSeconds` quy định thời gian tối đa Deployment chờ thấy tiến triển. Khi vượt quá thời hạn, Deployment báo `ProgressDeadlineExceeded`; người vận hành cần đọc nguyên nhân và chọn hành động khôi phục.

## 2. Nhận diện ba nhóm sự cố

### 2.1. Cập nhật bị treo

Các dấu hiệu thường gặp:

- `kubectl rollout status` chờ lâu và không hoàn tất.
- Deployment có condition `Progressing=False` với reason `ProgressDeadlineExceeded`.
- ReplicaSet mới đã được tạo nhưng số `READY` thấp hoặc bằng không.
- Pod mới ở `Pending`, `ImagePullBackOff`, `CrashLoopBackOff` hoặc `Running` nhưng chưa Ready.
- Số `updatedReplicas` tăng nhưng `availableReplicas` không tăng tương ứng.

Nguyên nhân thường nằm ở image hoặc cấu hình container, probe, tài nguyên, quota, node selector, affinity, taint/toleration, PVC, secret/config map hoặc phụ thuộc bên ngoài. Một thay đổi cấu hình tưởng nhỏ như đổi port của readiness probe cũng có thể làm tất cả Pod mới không đủ điều kiện nhận traffic.

### 2.2. Workload không dừng được

Pod ở `Terminating` lâu có thể đang thực hiện một trong các công việc sau:

- Chạy `preStop` hook trước khi gửi tín hiệu kết thúc tiến trình.
- Tiến trình trong container đang xử lý `SIGTERM` và hoàn tất request hoặc ghi dữ liệu.
- Chờ hết `terminationGracePeriodSeconds`; sau thời gian này kubelet có thể gửi `SIGKILL` cho tiến trình còn lại.
- Chờ finalizer của một controller hoặc thành phần tích hợp hoàn tất cleanup.
- Node hoặc kubelet không phản hồi, container runtime gặp sự cố, hoặc thao tác tháo volume chưa hoàn tất.

Xóa Pod là quy trình có thời gian ân hạn. API server ghi nhận yêu cầu xóa và đặt `deletionTimestamp`; kubelet trên node thực hiện quá trình kết thúc container. Vì vậy, Pod có thể còn xuất hiện trong danh sách với trạng thái Terminating trong một khoảng thời gian.

Finalizer là cơ chế trì hoãn việc xóa đối tượng API cho đến khi công việc dọn dẹp tương ứng hoàn tất. Finalizer bị kẹt có thể khiến đối tượng không biến mất dù container đã dừng. Xóa finalizer một cách tùy tiện có thể bỏ qua cleanup, để lại tài nguyên bên ngoài hoặc trạng thái dữ liệu không nhất quán.

### 2.3. Không đủ bản sao khả dụng

Ví dụ Deployment yêu cầu bốn replicas nhưng chỉ có hai Pod Available. Service có thể vẫn hoạt động nếu hai Pod còn lại đủ năng lực, nhưng mức dự phòng đã suy giảm và một lỗi tiếp theo có thể gây gián đoạn.

Các nguyên nhân cần kiểm tra:

- Pod mới chưa được tạo hoặc chưa được scheduler đặt vào node.
- Node thiếu CPU/RAM, hết ephemeral storage, bị cordon hoặc có taint không được Pod chấp nhận.
- ResourceQuota hoặc LimitRange ngăn namespace tạo thêm tài nguyên.
- Image không tải được, container crash hoặc cấu hình sai.
- Readiness probe thất bại, `minReadySeconds` chưa hết hoặc ứng dụng chưa kết nối được dependency.
- PVC chưa Bound, volume attach/mount thất bại hoặc storage backend có sự cố.
- Pod bị phân tán bởi topology spread, anti-affinity hoặc yêu cầu zone nhưng cluster không còn vị trí phù hợp.
- Autoscaler chưa bổ sung node, không thể mở rộng node pool hoặc bị giới hạn bởi quota của hạ tầng.

Không nên chỉ nhìn số Pod. Cần xác định chúng phân bố ở node nào, trạng thái từng Pod, EndpointSlice của Service và năng lực xử lý request thực tế.

## 3. Quy trình chẩn đoán ban đầu

Bắt đầu bằng việc ghi nhận namespace, Deployment, thời điểm bắt đầu sự cố, thay đổi gần nhất và mức ảnh hưởng tới người dùng. Tránh thay đổi nhiều cấu hình cùng lúc vì sẽ làm mất dấu nguyên nhân.

### 3.1. Kiểm tra Deployment và rollout

```bash
kubectl get deployment -n production api
kubectl describe deployment -n production api
kubectl rollout status deployment/api -n production --timeout=30s
kubectl rollout history deployment/api -n production
```

Đọc các trường `DESIRED`, `CURRENT`, `UP-TO-DATE`, `AVAILABLE`, strategy và conditions. Trong `describe`, chú ý `NewReplicaSet`, `OldReplicaSets`, Events, `Progressing` và `Available`. Nếu rollout status timeout, đó là giới hạn thời gian của lệnh quan sát; không có nghĩa lệnh đã hủy rollout.

### 3.2. Kiểm tra ReplicaSet và Pod

```bash
kubectl get rs -n production -l app=api
kubectl get pods -n production -l app=api -o wide
kubectl describe pod -n production <pod-name>
```

Đối chiếu ReplicaSet cũ và mới để biết phiên bản nào tạo ra từng Pod. Trong `describe pod`, kiểm tra Events, `Conditions`, `Container States`, `Last State`, restart count, node, image, probe và volume. Một Pod `Pending` thường cần đọc Events để phân biệt thiếu tài nguyên, không khớp selector/taint, quota hay PVC.

### 3.3. Kiểm tra Events và log

```bash
kubectl get events -n production --sort-by=.metadata.creationTimestamp
kubectl logs -n production <pod-name> -c api --tail=100
kubectl logs -n production <pod-name> -c api --previous --tail=100
```

`--previous` hữu ích khi container đã restart và cần xem log của lần chạy trước. Nếu container chưa từng khởi động, log có thể chưa tồn tại; khi đó Events và trạng thái Pod là nguồn thông tin chính.

Các thông báo như `FailedScheduling`, `FailedMount`, `FailedAttachVolume`, `ErrImagePull`, `ImagePullBackOff`, `BackOff`, `Unhealthy` hoặc `FailedCreate` giúp khoanh vùng nhanh. Ghi nhận timestamp vì Events có thể được gộp số lần lặp hoặc hết hạn theo cấu hình cluster.

### 3.4. Kiểm tra Service và EndpointSlice

```bash
kubectl get service api -n production
kubectl get endpointslice -n production -l kubernetes.io/service-name=api
```

Nếu Pod được cho là Ready nhưng không có endpoint phù hợp, kiểm tra label selector của Service, readiness gate, port và trạng thái EndpointSlice. Cần xác nhận traffic có tới được Pod và ứng dụng trả kết quả hợp lệ hay không.

## 4. Xử lý rollout bị treo

Thực hiện theo thứ tự từ xác định nguyên nhân đến thay đổi nhỏ nhất có thể khôi phục dịch vụ.

### 4.1. Pod mới không được lập lịch

Nếu Pod ở `Pending`, đọc Events và kiểm tra tài nguyên node:

```bash
kubectl describe pod -n production <pod-name>
kubectl get nodes
kubectl describe node <node-name>
kubectl get resourcequota -n production
kubectl get pvc -n production
```

Đối chiếu CPU/RAM requests với tài nguyên còn khả dụng, kiểm tra taints, node selectors, affinity, topology spread, quota và trạng thái PVC. Nếu node pool không đủ capacity, có thể bổ sung node hoặc điều chỉnh requests sau khi xác nhận mức tiêu thụ thực tế. Không hạ requests tùy tiện vì Pod có thể được lập lịch nhưng bị thiếu tài nguyên khi chạy.

### 4.2. Image hoặc container khởi động lỗi

Với `ErrImagePull` hoặc `ImagePullBackOff`, kiểm tra tên image, tag, registry, imagePullSecrets, quyền truy cập và kết nối mạng từ node. Với `CrashLoopBackOff`, xem log hiện tại và log `--previous`, exit code, command, args, biến môi trường, ConfigMap, Secret và dependency.

Nếu image mới sai, khôi phục phiên bản đã biết hoạt động hoặc sửa image reference. Không nên xóa hàng loạt Pod để xử lý lỗi image vì ReplicaSet sẽ tạo lại Pod với cùng cấu hình lỗi.

### 4.3. Readiness probe thất bại

Readiness probe xác định container có thể nhận traffic hay chưa. Liveness probe xác định container có cần được khởi động lại hay không; startup probe cho phép ứng dụng có thời gian khởi động trước khi liveness/readiness được đánh giá. Cấu hình sai đường dẫn, port, scheme, timeout hoặc ngưỡng có thể làm Pod không Ready.

Ví dụ, nếu ứng dụng mất 45 giây để nạp dữ liệu nhưng probe bắt đầu quá sớm với ngưỡng thất bại ngắn, container có thể bị restart liên tục hoặc không bao giờ đạt Ready. Kiểm tra thời gian khởi động thực tế, log ứng dụng và endpoint health trước khi thay đổi probe. Không biến readiness thành phép kiểm tra phụ thuộc quá rộng khiến một dependency chập chờn làm toàn bộ Pod ngừng nhận traffic không cần thiết.

### 4.4. Cập nhật cấu hình rollout

Nếu ứng dụng đã được sửa và cấu hình mới hợp lệ, cập nhật Deployment theo quy trình quản lý cấu hình của nhóm. Ví dụ đổi image:

```bash
kubectl set image deployment/api api=example/api:v3 -n production
kubectl rollout status deployment/api -n production --timeout=5m
```

Nếu cần dừng việc tạo thêm thay đổi trong lúc điều tra, có thể pause rollout:

```bash
kubectl rollout pause deployment/api -n production
```

Sau khi đã xác định cấu hình và sẵn sàng tiếp tục:

```bash
kubectl rollout resume deployment/api -n production
```

Pause chỉ dừng tiến trình rollout mới của Deployment; nó không dừng ứng dụng đang chạy và không phải cơ chế đóng băng toàn bộ cluster. Khi sửa manifest bằng GitOps hoặc hệ thống triển khai tự động, cần phối hợp với nguồn cấu hình chuẩn để tránh controller bên ngoài ghi đè thay đổi thủ công.

### 4.5. Rollback khi phiên bản mới gây lỗi

Khi đã xác nhận phiên bản trước hoạt động ổn định và lịch sử rollout còn lưu revision phù hợp:

```bash
kubectl rollout history deployment/api -n production
kubectl rollout undo deployment/api -n production
kubectl rollout status deployment/api -n production --timeout=5m
```

Có thể chỉ định revision nếu đã kiểm tra lịch sử và xác định đúng phiên bản:

```bash
kubectl rollout undo deployment/api --to-revision=3 -n production
```

Rollback tạo một thay đổi mới đưa template của Deployment về revision trước. Nó không tự khôi phục dữ liệu database, schema hoặc thay đổi ngoài phạm vi Deployment. Trước khi rollback, kiểm tra tương thích ngược giữa phiên bản ứng dụng và trạng thái dữ liệu hiện tại. Nếu nguyên nhân nằm ở Secret, PVC, quota hoặc node, rollback image có thể không giải quyết được vấn đề.

## 5. Xử lý Pod không kết thúc

### 5.1. Xác định Pod đang chờ điều gì

```bash
kubectl get pod <pod-name> -n production -o yaml
kubectl describe pod <pod-name> -n production
kubectl get pod <pod-name> -n production -o jsonpath='{.metadata.deletionTimestamp} {.metadata.finalizers} {.spec.nodeName}'
```

Kiểm tra `deletionTimestamp`, `finalizers`, `terminationGracePeriodSeconds`, `preStop`, node đang chứa Pod, Events và trạng thái volume. Nếu Pod còn trên node đang hoạt động, kiểm tra tiến trình có nhận SIGTERM và hoàn tất cleanup hay không. Nếu node mất kết nối, đối chiếu tình trạng node và container runtime trước khi kết luận Pod đã dừng.

### 5.2. Xử lý graceful termination

Ứng dụng nên xử lý `SIGTERM`, ngừng nhận request mới, hoàn tất hoặc từ chối an toàn request đang xử lý, đóng kết nối và flush dữ liệu cần thiết. `preStop` hook có thể thực hiện bước chuẩn bị, nhưng thời gian hook cũng nằm trong ngân sách grace period. Nếu ứng dụng cần thêm thời gian, điều chỉnh `terminationGracePeriodSeconds` theo thời gian shutdown đã đo và kiểm thử.

Đây là đoạn trích từ `spec` của Pod template trong Deployment:

```yaml
spec:
  terminationGracePeriodSeconds: 60
  containers:
    - name: api
      lifecycle:
        preStop:
          exec:
            command: ["/bin/sh", "-c", "sleep 5"]
```

Đây chỉ là ví dụ minh họa. `sleep` không tự bảo đảm request được drain; ứng dụng cần có cơ chế shutdown và readiness phù hợp. Nếu `preStop` hoặc tiến trình shutdown bị treo, cần tìm nguyên nhân thay vì chỉ tăng grace period vô hạn.

### 5.3. Kiểm tra finalizer và thành phần sở hữu

Nếu Pod có finalizer, xác định controller hoặc thành phần nào đã thêm nó và công việc cleanup tương ứng. Kiểm tra controller còn hoạt động không, quyền truy cập API, log controller và tài nguyên bên ngoài cần dọn. Khôi phục controller hoặc hoàn tất cleanup thường là cách an toàn nhất.

Chỉ cân nhắc gỡ finalizer thủ công sau khi xác minh công việc cleanup đã hoàn tất hoặc có phương án xử lý tài nguyên còn sót. Gỡ finalizer quá sớm có thể để lại volume, địa chỉ, tài nguyên cloud hoặc trạng thái ứng dụng chưa được giải phóng.

### 5.4. Force delete là biện pháp cuối

Lệnh sau yêu cầu API server xóa đối tượng Pod mà không chờ grace period:

```bash
kubectl delete pod <pod-name> -n production --grace-period=0 --force
```

Force delete không chứng minh tiến trình container đã dừng trên node. Nếu node bị partition hoặc kubelet không nhận được yêu cầu, tiến trình cũ có thể vẫn chạy trong khi controller tạo Pod mới ở node khác. Với workload ghi dữ liệu hoặc xử lý message, tình huống này có thể gây hai tiến trình cùng hoạt động, ghi trùng hoặc làm sai lệch trạng thái.

Chỉ sử dụng khi đã xác định node không còn chạy workload hoặc đã có biện pháp cô lập/fence node và đánh giá rủi ro dữ liệu. Với workload stateful, cần đặc biệt thận trọng về volume detach, fencing và khả năng một writer duy nhất. Không dùng force delete như cách dọn Pod Terminating hàng loạt.

## 6. Khôi phục số bản sao khả dụng

### 6.1. Xác định mức thiếu hụt và ảnh hưởng

```bash
kubectl get deployment api -n production
kubectl get pods -n production -l app=api -o wide
kubectl get endpointslice -n production -l kubernetes.io/service-name=api
```

Ghi lại số Desired, Ready, Available và số endpoint đang phục vụ traffic. Kiểm tra lỗi có ảnh hưởng mọi zone hay chỉ một node/zone. Nếu chỉ còn một Pod Ready, cần đánh giá tải hiện tại và khả năng chịu lỗi trước khi thao tác tiếp.

### 6.2. Chọn biện pháp khôi phục

| Nguyên nhân đã xác nhận | Hành động thường phù hợp | Điều cần xác minh |
|---|---|---|
| Thiếu capacity trên node | Bổ sung node hoặc capacity, kiểm tra autoscaler và quota | Pod mới được schedule và không gây quá tải node hiện hữu |
| Readiness thất bại do cấu hình | Sửa probe hoặc cấu hình ứng dụng đã xác minh | Pod Ready ổn định và endpoint được cập nhật |
| Image hoặc phiên bản lỗi | Sửa image hoặc rollback | Phiên bản hoạt động tương thích với dữ liệu và dependency |
| PVC chưa Bound hoặc mount lỗi | Kiểm tra StorageClass, PV, CSI và backend lưu trữ | Volume gắn đúng node, dữ liệu còn nguyên vẹn |
| Node NotReady | Khôi phục node hoặc di chuyển workload theo quy trình | Xác định trạng thái tiến trình và volume trên node lỗi |
| Quota hoặc policy chặn tạo Pod | Điều chỉnh quota/policy sau khi xác nhận giới hạn và quyền | Pod được tạo mà không vượt ngân sách tài nguyên |
| Anti-affinity hoặc topology không thể đáp ứng | Kiểm tra ràng buộc phân bố và capacity từng zone | Thay đổi vẫn đáp ứng yêu cầu chịu lỗi và phân vùng |

Có thể scale tạm thời để tăng năng lực khi cluster còn tài nguyên:

```bash
kubectl scale deployment/api --replicas=5 -n production
```

Scale chỉ có ích khi nguyên nhân thiếu hụt đã được hiểu và cluster có capacity. Nếu Pod không Ready do lỗi ứng dụng, tăng replicas có thể chỉ tạo thêm Pod lỗi và tăng áp lực lên dependency. Với HPA, thay đổi replicas thủ công có thể bị autoscaler điều chỉnh lại; cần kiểm tra cấu hình HPA và metric nguồn.

### 6.3. Phân biệt Deployment và PodDisruptionBudget

PodDisruptionBudget (PDB) giới hạn số Pod có thể bị gián đoạn trong các thao tác voluntary disruption thông qua Eviction API, ví dụ drain node theo quy trình chuẩn. PDB không phải cơ chế bảo đảm Deployment luôn có đủ replicas trong mọi tình huống và không thay thế `maxUnavailable` của RollingUpdate.

Khi rollout, Deployment controller điều khiển số Pod cũ/mới theo chiến lược cập nhật của Deployment. Vì vậy, nếu muốn giới hạn mức giảm khả dụng trong rollout, cần cấu hình `maxUnavailable` và `maxSurge` phù hợp. PDB vẫn quan trọng cho hoạt động drain/evict, nhưng phải hiểu đúng phạm vi áp dụng.

Ví dụ PDB:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: api-pdb
  namespace: production
spec:
  minAvailable: 3
  selector:
    matchLabels:
      app: api
```

PDB trên yêu cầu ít nhất ba Pod phù hợp còn khả dụng khi thực hiện eviction được PDB bảo vệ. Cần bảo đảm selector khớp chính xác workload và giá trị `minAvailable` khả thi với số replicas cũng như topology thực tế. PDB có thể khiến `kubectl drain` chờ hoặc bị từ chối nếu không thể evict thêm Pod.

## 7. Kịch bản xử lý mẫu

### Kịch bản A: rollout dừng ở một Pod mới

Deployment `checkout` có bốn replicas. Sau khi cập nhật image, `kubectl rollout status` tiếp tục chờ. `kubectl get pods` cho thấy ba Pod cũ Ready, một Pod mới ở `CrashLoopBackOff`. Events cho thấy container thoát với mã lỗi; log `--previous` chỉ ra ứng dụng thiếu biến môi trường `PAYMENT_ENDPOINT`.

Cách xử lý:

1. Ghi nhận revision và image đang chạy; xác nhận ba Pod cũ vẫn phục vụ và tải chưa vượt năng lực.
2. Kiểm tra nguồn cấu hình, Secret/ConfigMap và manifest của phiên bản mới.
3. Sửa tham chiếu cấu hình hoặc rollback nếu cần khôi phục dịch vụ ngay.
4. Theo dõi rollout status, số Available replicas và EndpointSlice.
5. Sau khi ổn định, kiểm tra lại pipeline để tránh tái diễn cấu hình thiếu.

### Kịch bản B: Pod cũ ở Terminating rất lâu

Deployment có Pod cũ ở Terminating sau khi rollout. Pod có `deletionTimestamp`, node vẫn Ready và finalizer không có. `describe` cho thấy quá trình kết thúc đang chờ. Log ứng dụng cho biết tiến trình đang chờ một request dài hoàn tất; `preStop` cũng tiêu tốn thời gian.

Cách xử lý:

1. Kiểm tra thời gian xử lý request, cơ chế drain và hành vi SIGTERM của ứng dụng.
2. Xác minh Service ngừng gửi request mới tới Pod khi readiness chuyển false.
3. Đợi graceful shutdown trong giới hạn đã cấu hình; nếu cần, điều chỉnh grace period sau khi kiểm thử.
4. Theo dõi Pod mới và số Available replicas để bảo đảm quá trình kết thúc không làm thiếu năng lực phục vụ.
5. Cải thiện xử lý shutdown và giới hạn thời gian request để lần rollout sau kết thúc đúng hạn.

### Kịch bản C: không đủ replicas sau khi rollout

Deployment yêu cầu sáu replicas nhưng chỉ có bốn Pod Available. Hai Pod mới ở Pending. Events cho thấy `Insufficient cpu` và các node còn lại không đáp ứng node affinity. Cluster autoscaler không thêm node vì node pool đã chạm giới hạn.

Cách xử lý:

1. Xác nhận mức tải, mức dự phòng và giới hạn tài nguyên hiện tại.
2. Kiểm tra node pool, quota hạ tầng và requests của Pod.
3. Mở rộng node pool hoặc điều chỉnh giới hạn sau khi đánh giá chi phí và vùng khả dụng.
4. Chỉ điều chỉnh requests hoặc affinity nếu số liệu cho thấy cấu hình hiện tại không còn phù hợp và yêu cầu chịu lỗi vẫn được giữ.
5. Theo dõi Pod được schedule, chuyển sang Ready/Available và xác nhận Service có đủ endpoint.

## 8. Xác minh sau khôi phục

Không kết thúc xử lý ngay khi lệnh rollout trả về thành công. Cần xác minh cả trạng thái Kubernetes và hành vi ứng dụng:

- Deployment có đủ `availableReplicas` theo yêu cầu và condition `Available=True`.
- ReplicaSet mới có đúng số Pod mong muốn; không còn Pod lỗi hoặc Terminating bất thường.
- Pod Ready ổn định qua `minReadySeconds`, restart count không tăng bất thường.
- EndpointSlice có đúng endpoint và traffic tới được các Pod.
- Metrics về error rate, latency, saturation và queue depth trở lại ngưỡng bình thường.
- Log không còn lỗi khởi động, mount, probe hoặc dependency.
- Backup, volume và dữ liệu được xác minh nếu sự cố có liên quan đến workload stateful.
- Autoscaler, quota, node pool và cấu hình rollout đã trở về trạng thái vận hành dự kiến.

Ghi lại timeline, nguyên nhân gốc, tác động, hành động đã thực hiện, quyết định rollback/force delete nếu có và việc cần làm tiếp theo. Bản ghi này giúp phân biệt nguyên nhân ban đầu với các triệu chứng phát sinh trong quá trình khôi phục.

## 9. Phòng ngừa sự cố tái diễn

- Thiết lập readiness, liveness và startup probe theo hành vi thật của ứng dụng; kiểm thử probe trong điều kiện tải và dependency lỗi.
- Định nghĩa `maxSurge`, `maxUnavailable`, `minReadySeconds` và `progressDeadlineSeconds` theo số replicas, capacity và SLO.
- Dành capacity dự phòng cho rollout, autoscaling và node failure; theo dõi quota cùng giới hạn node pool.
- Thiết kế ứng dụng xử lý SIGTERM, drain traffic, đóng kết nối và flush dữ liệu trong thời gian kết thúc có giới hạn.
- Giữ `preStop` ngắn và có mục đích; đo thời gian shutdown thay vì tăng grace period theo cảm tính.
- Kiểm thử PVC, CSI, backup/restore, fencing và quy trình xử lý node mất kết nối cho workload stateful.
- Dùng PDB phù hợp cho thao tác eviction/drain và hiểu rõ PDB không thay thế chính sách RollingUpdate.
- Triển khai theo canary hoặc từng nhóm nhỏ với tiêu chí dừng/rollback rõ ràng khi rủi ro cao.
- Cảnh báo khi số Available replicas thấp hơn ngưỡng, rollout vượt thời gian, Pod Terminating kéo dài hoặc endpoint giảm bất thường.
- Lưu giữ rollout history đủ để hỗ trợ rollback và kiểm soát thay đổi qua nguồn cấu hình chuẩn.

## 10. Những sai lầm thường gặp

- **Coi Pod Running là Pod sẵn sàng.** Phải kiểm tra Ready, Available và endpoint thực tế.
- **Chỉ nhìn Deployment mà bỏ qua ReplicaSet và Pod.** Các lớp này cho biết rollout bị kẹt ở bước tạo, lập lịch, khởi động hay readiness.
- **Tăng replicas khi chưa biết nguyên nhân.** Có thể làm tăng tải lên dependency hoặc tạo thêm Pod lỗi.
- **Xóa Pod lặp lại để chữa CrashLoopBackOff.** Controller sẽ tạo Pod mới với cùng cấu hình chưa được sửa.
- **Force delete Pod khi node chưa được cô lập.** Tiến trình cũ có thể còn chạy và xung đột với bản sao mới.
- **Gỡ finalizer để làm sạch danh sách.** Cleanup bên ngoài có thể chưa hoàn tất.
- **Dùng PDB để kiểm soát rollout.** RollingUpdate cần được cấu hình bằng `maxUnavailable` và `maxSurge`.
- **Rollback mà không xem xét schema dữ liệu.** Phiên bản ứng dụng cũ có thể không tương thích với dữ liệu đã được phiên bản mới thay đổi.
- **Chỉ xác minh rollout status.** Ứng dụng có thể đạt đủ replicas nhưng vẫn lỗi ở Service, dependency hoặc chất lượng request.

## 11. Câu hỏi tự kiểm tra

1. Vì sao Pod ở trạng thái Running vẫn có thể không được tính là Available?
2. `maxSurge` và `maxUnavailable` ảnh hưởng thế nào đến số Pod trong một RollingUpdate?
3. Khi Deployment báo `ProgressDeadlineExceeded`, điều đó có nghĩa controller đã tự rollback hay chưa?
4. Nêu các nguyên nhân phổ biến khiến Pod ở trạng thái Terminating lâu.
5. Vì sao force delete Pod trên một node mất kết nối có thể tạo rủi ro cho workload stateful?
6. PDB bảo vệ những thao tác nào và vì sao nó không thay thế `maxUnavailable` của Deployment?
7. Khi Pod mới ở Pending với Event `Insufficient cpu`, cần kiểm tra những thành phần nào trước khi giảm resource requests?

## 12. Bài tập thực hành

Triển khai một Deployment có bốn replicas và Service tương ứng trong namespace thử nghiệm. Tạo một phiên bản mới với image hoặc readiness probe có lỗi có kiểm soát để quan sát rollout bị đình trệ.

1. Ghi lại trạng thái Deployment, ReplicaSet, Pod, Events và EndpointSlice trước khi cập nhật.
2. Thay image hoặc cấu hình probe, sau đó quan sát `kubectl rollout status`, conditions và số Available replicas.
3. Xác định Pod mới bị lỗi ở bước nào: scheduling, pull image, khởi động container hay readiness.
4. Khôi phục bằng sửa cấu hình hoặc rollback; ghi lại lệnh và lý do lựa chọn.
5. Trong namespace thử nghiệm, tạo một ứng dụng xử lý SIGTERM có thời gian shutdown xác định và quan sát Pod Terminating. So sánh hành vi với grace period.
6. Tạo PDB và thực hiện drain một node thử nghiệm để quan sát giới hạn eviction; ghi rõ khác biệt giữa PDB và chính sách RollingUpdate.
7. Đưa ra checklist xác minh sau khôi phục gồm Available replicas, endpoint, lỗi request, latency và log.

Chỉ thực hiện thao tác xóa cưỡng bức hoặc mô phỏng mất node trong môi trường thử nghiệm có thể khôi phục. Báo cáo cần nêu rõ điều kiện nào khiến bạn chọn chờ, sửa cấu hình, rollback, scale hoặc can thiệp vào node.
