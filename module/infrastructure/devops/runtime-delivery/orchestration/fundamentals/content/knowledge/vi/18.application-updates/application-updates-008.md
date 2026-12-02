# Theo dõi tiến độ, dừng cập nhật và nhận diện lỗi triển khai

## Vì sao cần theo dõi rollout?

Khi cập nhật ứng dụng trong Kubernetes, việc gửi manifest mới lên API server chỉ là bước đầu. Deployment controller phải tạo hoặc cập nhật ReplicaSet, Pod mới phải được scheduler đặt lên node, container phải tải image và khởi động, readiness probe phải thành công, rồi các replica cũ mới được thu hẹp theo chiến lược cập nhật.

Một bản cập nhật có thể gặp lỗi ở bất kỳ bước nào: image không tải được, Pod không có node phù hợp, volume không mount, container crash, readiness thất bại, cấu hình không hợp lệ hoặc ứng dụng không thể kết nối dependency. Nếu chỉ nhìn kết quả `kubectl apply` thành công, người vận hành có thể nhầm rằng phiên bản mới đã phục vụ người dùng.

**Theo dõi rollout** là quá trình quan sát tiến độ thay thế replica và xác minh phiên bản mới đã đạt trạng thái khả dụng. Khi phát hiện vấn đề, người vận hành cần biết lúc nào nên tiếp tục chờ, lúc nào tạm dừng rollout để điều tra và lúc nào cần rollback về revision ổn định.

Trong Kubernetes, các thao tác `kubectl rollout status`, `history`, `pause`, `resume` và `undo` hỗ trợ quản lý vòng đời cập nhật của Deployment. Các lệnh này điều khiển hoặc quan sát trạng thái rollout; chúng không thay thế việc kiểm tra request thực tế, dữ liệu và dependency của ứng dụng.

## Deployment tạo revision như thế nào?

Deployment quản lý số replica mong muốn và cập nhật Pod thông qua ReplicaSet. Khi Pod template thay đổi, Deployment controller tạo ReplicaSet mới tương ứng với template mới. ReplicaSet mới tăng số Pod theo chiến lược rollout, trong khi ReplicaSet cũ giảm dần.

Một thay đổi trong `spec.template`, chẳng hạn image, environment variable, command, volume mount hoặc label của Pod, thường tạo revision mới. Thay đổi các trường khác của Deployment như số replica không nhất thiết tạo revision mới vì Pod template không đổi.

Quá trình khái quát:

1. Người vận hành hoặc pipeline cập nhật Deployment.
2. API server lưu desired state mới.
3. Deployment controller nhận ra Pod template đã thay đổi và tạo ReplicaSet mới.
4. ReplicaSet mới tạo Pod; scheduler chọn node đáp ứng yêu cầu.
5. Kubelet và container runtime tải image, tạo container và khởi chạy ứng dụng.
6. Readiness probe xác định Pod có thể nhận traffic hay chưa.
7. Khi Pod mới khả dụng theo điều kiện Deployment, controller tiếp tục điều chỉnh replica cũ và mới.
8. Rollout hoàn tất khi số replica cập nhật, khả dụng và trạng thái mong muốn đáp ứng các điều kiện của Deployment.

```mermaid
flowchart TD
    A[Apply Pod template mới] --> B[Deployment controller]
    B --> C[Tạo ReplicaSet revision mới]
    C --> D[ReplicaSet tạo Pod]
    D --> E[Scheduler chọn node]
    E --> F[Pull image và start container]
    F --> G[Startup / readiness checks]
    G --> H{Pod mới Available?}
    H -->|Chưa| I[Điều tra lỗi / rollout có thể bị kẹt]
    H -->|Rồi| J[Tiếp tục thay replica cũ]
    J --> K{Đủ replica mới và khả dụng?}
    K -->|Chưa| D
    K -->|Rồi| L[Rollout hoàn tất]
```

ReplicaSet cũ thường được giữ lại để hỗ trợ xem lịch sử và rollback. Số revision được giữ phụ thuộc `revisionHistoryLimit` và việc garbage collection của controller.

## Đọc trạng thái Deployment và tiến độ cập nhật

Các trường trong Deployment status giúp phân biệt replica đã được cập nhật với replica thực sự sẵn sàng:

| Trường | Ý nghĩa |
|---|---|
| `replicas` | Số Pod replica hiện được quản lý bởi Deployment |
| `updatedReplicas` | Số replica đang dùng Pod template của revision mới nhất |
| `readyReplicas` | Số replica có condition Ready |
| `availableReplicas` | Số replica đã Ready liên tục ít nhất `minReadySeconds` |
| `unavailableReplicas` | Số replica chưa khả dụng so với số replica mong muốn |
| `observedGeneration` | Generation của Deployment mà controller đã quan sát và xử lý |

Ví dụ Deployment mong muốn ba replica nhưng status có `updatedReplicas: 2`, `readyReplicas: 2`, `availableReplicas: 2`. Điều đó cho biết chỉ hai replica đã cập nhật và khả dụng; chưa thể kết luận rollout hoàn tất. Nếu `updatedReplicas` là 3 nhưng `availableReplicas` vẫn là 2, Pod mới thứ ba có thể đang khởi động, chưa qua readiness hoặc chưa đủ thời gian `minReadySeconds`.

Lệnh cơ bản:

```bash
# Xem trạng thái tổng quan
kubectl get deployment orders-api -n staging

# Xem chi tiết condition, event và chiến lược rollout
kubectl describe deployment orders-api -n staging

# Xem các ReplicaSet và revision liên quan
kubectl get replicasets -n staging -l app=orders-api

# Xem Pod và node đang chạy
kubectl get pods -n staging -l app=orders-api -o wide
```

Khi đọc output, so sánh desired replicas với updated, ready và available replicas. Đồng thời kiểm tra `observedGeneration` đã bắt kịp `metadata.generation` chưa. Nếu chưa, controller có thể chưa xử lý xong thay đổi mới hoặc đang gặp vấn đề.

## Theo dõi bằng kubectl rollout status

`kubectl rollout status` chờ cho đến khi rollout hoàn tất hoặc đạt điều kiện timeout/lỗi. Ví dụ:

```bash
kubectl rollout status deployment/orders-api -n staging --timeout=5m
```

Lệnh trả kết quả thành công khi Deployment hoàn tất rollout theo trạng thái controller. Nếu quá thời gian chờ, lệnh kết thúc với lỗi timeout; điều đó không tự động hủy cập nhật. Người vận hành cần kiểm tra Deployment, ReplicaSet, Pod và events để xác định nguyên nhân.

Mặc định, `rollout status` theo dõi rollout mới nhất. Nếu một rollout khác bắt đầu trong lúc lệnh đang chạy, lệnh có thể chuyển sang theo dõi revision mới. Khi cần kiểm chứng chính xác một revision, dùng `--revision`:

```bash
kubectl rollout status deployment/orders-api -n staging --revision=7 --timeout=5m
```

Nếu revision được chỉ định không còn là revision mới nhất, lệnh có thể báo rằng revision đã bị superseded. Điều này hữu ích trong pipeline: pipeline có thể thất bại rõ ràng nếu một bản cập nhật khác thay thế bản đang được kiểm tra, thay vì vô tình báo thành công cho một rollout khác.

`rollout status` không kiểm tra toàn bộ SLI của ứng dụng. Một Deployment có thể hoàn tất rollout trong khi một số request nghiệp vụ vẫn lỗi, database latency tăng hoặc route bên ngoài chưa được cấu hình đúng. Sau khi lệnh thành công, vẫn cần kiểm tra traffic và metrics từ góc nhìn người dùng.

## Theo dõi lịch sử revision

`kubectl rollout history` hiển thị các revision còn được lưu của workload:

```bash
# Xem lịch sử rollout
kubectl rollout history deployment/orders-api -n staging

# Xem chi tiết Pod template của một revision
kubectl rollout history deployment/orders-api -n staging --revision=6
```

Lịch sử Deployment chủ yếu phản ánh thay đổi trong Pod template. Nó không phải nhật ký đầy đủ của mọi thay đổi trong cluster và không lưu toàn bộ nội dung ConfigMap, Secret, database migration hoặc tài nguyên bên ngoài nếu các nội dung đó không được đóng gói trong revision theo cách phù hợp.

Trường `revisionHistoryLimit` trong Deployment xác định số ReplicaSet revision cũ được giữ lại sau rollout thành công. Mặc định thường là 10. Nếu đặt về 0, các ReplicaSet cũ có thể bị dọn dẹp và khả năng rollback qua Deployment revision sẽ mất. Giá trị nhỏ giúp giảm số đối tượng lưu giữ nhưng làm giảm lựa chọn khôi phục nhanh.

Để kiểm tra template của revision cũ, dùng `rollout history --revision`. Khi cần điều tra sâu, có thể xem ReplicaSet tương ứng và so sánh image, environment, command, probe, resource request/limit và volume mount. Không nên chỉ dựa vào số revision mà không ghi nhận image digest hoặc phiên bản cấu hình trong quy trình release.

## Nhận diện rollout đang tiến triển, bị chậm hoặc bị kẹt

Deployment controller cập nhật các condition trong `.status.conditions`. Những condition thường gặp:

| Condition / reason | Ý nghĩa cần hiểu |
|---|---|
| `Progressing=True`, `NewReplicaSetCreated` | ReplicaSet mới đã được tạo |
| `Progressing=True`, `ReplicaSetUpdated` | Controller đang cập nhật replica |
| `Progressing=True`, `NewReplicaSetAvailable` | ReplicaSet mới đã có Pod khả dụng; rollout có thể hoàn tất |
| `Available=True`, `MinimumReplicasAvailable` | Số replica khả dụng đáp ứng điều kiện tối thiểu của Deployment |
| `Progressing=False`, `ProgressDeadlineExceeded` | Không có tiến triển được ghi nhận trong thời hạn cấu hình |
| `ReplicaFailure=True`, `FailedCreate` | Controller/ReplicaSet không tạo được Pod, thường do quota, admission hoặc giới hạn tài nguyên |

Trường `progressDeadlineSeconds` xác định thời gian Deployment chờ tiến triển trước khi đánh dấu rollout bị stalled. Giá trị mặc định thường là 600 giây. Khi vượt thời hạn, controller đặt condition `Progressing=False` với reason `ProgressDeadlineExceeded`.

`ProgressDeadlineExceeded` không tự rollback Deployment. Controller tiếp tục thử điều hòa desired state; người vận hành hoặc hệ thống release phải quyết định sửa cấu hình, tiếp tục chờ hay rollback. Thời hạn này là tín hiệu phát hiện rollout không tiến triển, không phải bộ đếm tự động hủy rollout.

`minReadySeconds` quy định Pod phải ở trạng thái Ready liên tục trong khoảng thời gian đó trước khi được tính là Available. Giá trị này có thể giúp phát hiện ứng dụng vừa Ready đã lỗi lại, nhưng cũng kéo dài thời gian rollout. Cần chọn `progressDeadlineSeconds` đủ lớn để bao gồm thời gian scheduling, image pull, startup, readiness và `minReadySeconds` trong điều kiện bình thường.

Ví dụ cấu hình Deployment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: staging
spec:
  replicas: 3
  revisionHistoryLimit: 5
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: registry.example.com/orders-api:2.4.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
```

Ví dụ đặt `maxUnavailable: 0` để không chủ động giảm số Pod khả dụng dưới mức mong muốn trong rolling update và cho phép tạo thêm tối đa một Pod vượt số replica. Điều này cần đủ tài nguyên node và quota để tạo Pod surge. Nếu cluster không còn capacity, Pod mới có thể Pending và rollout không tiến triển.

## Nhận diện lỗi theo từng giai đoạn triển khai

Lỗi rollout thường tập trung ở một trong các giai đoạn: tạo Pod, scheduling, tải image, khởi chạy container, readiness hoặc phục vụ traffic.

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không tạo được ReplicaSet/Pod | Admission policy từ chối, quota, RBAC hoặc lỗi cấu hình | `kubectl describe deployment`, events, audit/admission logs |
| Pod `Pending` | Thiếu CPU/memory, taint không có toleration, affinity không khớp, PVC chưa bind | `kubectl describe pod`, node capacity, PVC/PV và scheduling events |
| `ErrImagePull` / `ImagePullBackOff` | Sai image/tag/digest, registry không truy cập được, thiếu imagePullSecret | Pod events, image reference, registry credentials và network |
| `CreateContainerConfigError` | ConfigMap/Secret tham chiếu không tồn tại hoặc key sai | Pod events, `envFrom`, `secretKeyRef`, `configMapKeyRef`, volume references |
| `CrashLoopBackOff` | Process thoát, cấu hình sai, thiếu quyền, dependency hoặc command lỗi | `kubectl logs --previous`, exit code, container args/env và securityContext |
| Readiness probe thất bại | App chưa sẵn sàng, sai port/path, timeout, dependency bắt buộc lỗi | `describe pod`, probe config, app logs và endpoint nội bộ |
| Updated replicas đủ nhưng available thiếu | Pod chưa Ready hoặc chưa qua `minReadySeconds` | Deployment status, Pod conditions và probe events |
| `ProgressDeadlineExceeded` | Rollout không có tiến triển trong thời hạn | Condition, ReplicaSet, Pod, quota, scheduling và logs |
| Rollout thành công nhưng người dùng vẫn lỗi | Service/Ingress route, DNS, app behavior, dependency hoặc dữ liệu | EndpointSlice, gateway logs, SLI, traces và test request |

### Lỗi tạo Pod và admission

Nếu Deployment không tạo được Pod, xem `ReplicaFailure` và events. Namespace có thể đã chạm ResourceQuota hoặc LimitRange; admission policy có thể từ chối image không đạt policy, container privileged hoặc cấu hình bảo mật không hợp lệ. Lỗi này xuất hiện trước khi container khởi chạy nên không thể giải quyết bằng cách tăng readiness timeout.

### Lỗi scheduling

Pod Pending có thể do tổng tài nguyên cluster còn nhưng không có node đơn lẻ đáp ứng CPU/memory request, node selector, affinity, taint/toleration hoặc topology của volume. Xem phần `Events` trong `kubectl describe pod`. Nếu Pod surge cần thêm một node nhưng node pool không scale được do quota hoặc thiếu capacity, rollout sẽ bị chặn.

### Lỗi image và khởi chạy container

`ImagePullBackOff` thường do image reference sai, tag chưa được push, registry không truy cập được hoặc credential không hợp lệ. Nên dùng tag bất biến hoặc image digest để xác định chính xác artifact. `CrashLoopBackOff` là trạng thái backoff sau khi container liên tục thoát; đọc log lần chạy trước để tìm lỗi khởi động thay vì chỉ tăng số replica.

### Lỗi readiness và dependency

Container có thể chạy nhưng không Ready vì endpoint health sai, ứng dụng khởi động chậm, port/path không đúng hoặc dependency bắt buộc tạm lỗi. Readiness thất bại làm Pod không được tính là Available và thường không nhận traffic qua Service. Liveness thất bại có thể khiến container bị restart; cần xác định probe đang kiểm tra sức khỏe tiến trình hay vô tình phụ thuộc vào database/API ngoài.

## Tạm dừng rollout bằng kubectl rollout pause

`kubectl rollout pause` tạm dừng tiến trình rollout của Deployment:

```bash
kubectl rollout pause deployment/orders-api -n staging
```

Trong trạng thái paused, Deployment controller không tiếp tục tiến trình rollout. Cơ chế này hữu ích khi cần đóng băng rollout để điều tra hoặc khi muốn gom nhiều thay đổi Pod template thành một lần rollout. Các thay đổi Pod template được gửi trong lúc Deployment paused chưa kích hoạt rollout mới cho đến khi Deployment được resume.

Pause không phải rollback và không xóa Pod mới đã tạo. Nó cũng không tự dừng CI/CD pipeline, GitOps controller hoặc một hệ thống khác đang ghi desired state. Nếu nguồn cấu hình bên ngoài tiếp tục reconcile, trạng thái có thể bị thay đổi theo nguồn đó. Khi cần dừng một release thực tế, cần dừng hoặc giữ pipeline/reconciler tương ứng bên cạnh thao tác pause Kubernetes.

Sau khi điều tra hoặc hoàn tất các thay đổi cần gom, tiếp tục rollout:

```bash
kubectl rollout resume deployment/orders-api -n staging
kubectl rollout status deployment/orders-api -n staging --timeout=5m
```

Khi resume, Deployment controller tiếp tục xử lý template hiện tại và tiến trình cập nhật. Pause không tạo revision mới; thay đổi Pod template trong lúc paused sẽ được áp dụng khi resume. Không nên giữ Deployment ở trạng thái paused mà không có người chịu trách nhiệm và thời điểm tiếp tục rõ ràng.

### Khi nào nên pause?

- Pod mới cho thấy lỗi nhưng cần thêm thời gian thu thập log và metrics trước khi quyết định rollback.
- Cần ngăn rollout tiến thêm trong lúc xác minh ảnh hưởng đến traffic.
- Muốn thay đổi nhiều trường trong Pod template rồi tạo một rollout sau khi resume.
- Cần phối hợp với nhóm database hoặc platform trước khi tiếp tục release.

Nếu chỉ có một Pod mới bị lỗi và rollout chưa ảnh hưởng đến replica cũ, pause có thể giữ nguyên trạng thái để điều tra. Nếu hệ thống đã có lỗi người dùng nghiêm trọng, pause không thay thế hành động khôi phục; có thể cần rollback ngay theo runbook.

## Rollback về revision ổn định

Khi phiên bản mới gây lỗi và cần khôi phục nhanh, có thể dùng `kubectl rollout undo`. Trước tiên xem lịch sử và chọn revision phù hợp:

```bash
# Xem revision
kubectl rollout history deployment/orders-api -n staging

# Xem chi tiết revision mục tiêu
kubectl rollout history deployment/orders-api -n staging --revision=6

# Quay về revision trước đó
kubectl rollout undo deployment/orders-api -n staging

# Hoặc chỉ định revision cụ thể
kubectl rollout undo deployment/orders-api -n staging --to-revision=6

# Theo dõi quá trình khôi phục
kubectl rollout status deployment/orders-api -n staging --timeout=5m
```

Rollback thay Pod template hiện tại bằng template của revision được chọn. Deployment controller tạo hoặc mở rộng ReplicaSet tương ứng và điều chỉnh replica theo chiến lược rollout. Rollback cũng là một thay đổi desired state mới; cần theo dõi nó như một rollout khác.

Một số điểm cần lưu ý:

- Nếu Deployment đang paused, cần resume trước khi rollback.
- Revision cũ có thể đã bị dọn dẹp nếu `revisionHistoryLimit` thấp hoặc bằng 0.
- `rollout undo` không hoàn tác database migration, message đã gửi, dữ liệu đã ghi hoặc side effect bên ngoài.
- Nếu ConfigMap/Secret dùng cùng tên và nội dung đã bị sửa tại chỗ, rollback Pod template không khôi phục nội dung cũ.
- Nếu image dùng tag mutable, cùng tag có thể trỏ đến artifact khác; rollback đáng tin cậy hơn khi image được pin bằng digest hoặc tag bất biến.
- Với GitOps, thay đổi thủ công bằng `kubectl rollout undo` có thể bị controller reconcile lại theo Git. Cần cập nhật hoặc revert nguồn cấu hình gốc để giữ trạng thái mong muốn.

Rollback chỉ giải quyết phần cấu hình workload được lưu trong revision. Trước release, cần thiết kế tương thích schema và dữ liệu để phiên bản cũ có thể chạy cùng dữ liệu đã được phiên bản mới tạo ra.

## Dừng pipeline và rollback trong môi trường GitOps

Trong quy trình CI/CD truyền thống, pipeline có thể dừng ở bước rollout status nếu Deployment không đạt trạng thái trong timeout. Dừng pipeline không tự xóa manifest đã áp dụng; Kubernetes vẫn tiếp tục điều hòa desired state đã nhận.

Với GitOps, Git thường là nguồn trạng thái mong muốn. Nếu người vận hành pause Deployment hoặc chạy undo trực tiếp, Argo CD, Flux hoặc controller tương tự có thể tiếp tục áp dụng cấu hình trong Git và đưa Deployment về trạng thái đã khai báo. Do đó:

1. Xác định nguồn nào đang sở hữu desired state.
2. Dừng bước release tiếp theo trong pipeline nếu cần.
3. Nếu cần rollback bền vững, revert commit hoặc cập nhật manifest trong Git.
4. Theo dõi trạng thái sync/reconciliation của GitOps controller.
5. Xác minh Deployment và traffic sau khi controller hội tụ.

Không nên vừa sửa trực tiếp cluster vừa để pipeline/GitOps tiếp tục áp dụng một phiên bản khác mà không có quyết định rõ ràng. Hai nguồn điều khiển cùng thay đổi một tài nguyên có thể tạo ra trạng thái dao động và làm khó việc xác định revision thực tế.

## Ví dụ quy trình cập nhật có theo dõi

Giả sử nhóm phát hành `orders-api:2.4.0` lên namespace staging. Có thể thực hiện theo chuỗi:

```bash
# 1. Xác nhận đúng cluster và trạng thái ban đầu
kubectl config current-context
kubectl get deploy orders-api -n staging
kubectl get pods -n staging -l app=orders-api

# 2. Cập nhật image
kubectl set image deployment/orders-api \
  api=registry.example.com/orders-api:2.4.0 \
  -n staging

# 3. Theo dõi rollout với timeout
kubectl rollout status deployment/orders-api -n staging --timeout=5m

# 4. Nếu tiến độ bất thường, xem điều kiện và events
kubectl describe deployment orders-api -n staging
kubectl get rs -n staging -l app=orders-api
kubectl get pods -n staging -l app=orders-api -o wide

# 5. Nếu cần đóng băng để điều tra
kubectl rollout pause deployment/orders-api -n staging

# 6. Sau khi xử lý, resume hoặc rollback theo quyết định
kubectl rollout resume deployment/orders-api -n staging
# Hoặc:
kubectl rollout undo deployment/orders-api -n staging
```

Không nên phụ thuộc vào cờ `--record` để lưu lịch sử release vì cơ chế này đã bị deprecated và không còn là cách ghi nhận đáng tin cậy trên các phiên bản kubectl mới. Thay vào đó, ghi release ID, image digest, commit SHA và người thực hiện vào annotation hoặc hệ thống release log riêng để có thể đối chiếu với revision Kubernetes.

## Chẩn đoán rollout bằng một chuỗi lệnh

Khi rollout bị kẹt, dùng một chuỗi quan sát để xác định tầng lỗi:

```bash
# Deployment status và conditions
kubectl get deployment orders-api -n staging -o yaml
kubectl describe deployment orders-api -n staging

# ReplicaSet theo revision
kubectl get rs -n staging -l app=orders-api -o wide

# Pod, node, phase và readiness
kubectl get pods -n staging -l app=orders-api -o wide
kubectl describe pod <pod-name> -n staging

# Log container hiện tại và lần chạy trước
kubectl logs <pod-name> -n staging -c api
kubectl logs <pod-name> -n staging -c api --previous

# Events gần đây trong namespace
kubectl get events -n staging --sort-by=.metadata.creationTimestamp

# Endpoint của Service
kubectl get endpointslice -n staging \
  -l kubernetes.io/service-name=orders-api

# Lịch sử và revision đang chạy
kubectl rollout history deployment/orders-api -n staging
kubectl rollout status deployment/orders-api -n staging --timeout=30s
```

Lệnh `kubectl logs --previous` hữu ích khi container đã restart và log của lần chạy trước còn được runtime giữ. Nếu container chưa từng chạy, log có thể trống; lúc đó events và trạng thái Pod thường có nhiều thông tin hơn.

Khi endpoint Service không có Pod mới, kiểm tra readiness và EndpointSlice. Nếu Pod Ready nhưng request vẫn lỗi, kiểm tra Service selector, targetPort, Ingress/Gateway route, network policy và ứng dụng. Rollout status chỉ phản ánh tiến độ Deployment, không chứng minh đường đi từ client đến backend hoạt động.

## Xác minh sau rollout bằng traffic và chỉ số ứng dụng

Sau khi Deployment báo hoàn tất, cần xác minh ít nhất:

- Các Pod mới dùng đúng image version hoặc digest dự kiến.
- Số replica Ready và Available đạt mức mong muốn.
- EndpointSlice có endpoint mới và không còn endpoint cũ ngoài dự kiến.
- Request thành công, error rate và p95/p99 latency không vượt ngưỡng.
- Các thao tác nghiệp vụ quan trọng hoạt động, không chỉ endpoint health.
- Database connection, queue lag, cache hit rate và dependency latency không suy giảm bất thường.
- Log/traces không xuất hiện lỗi mới sau rollout.

Có thể kiểm tra image thực tế qua Pod spec và `status.containerStatuses[].imageID`. Trường `imageID` thường thể hiện image đã được runtime kéo về, hữu ích khi tag có thể thay đổi. Đối với release cần tái lập, nên pin image bằng digest và lưu lại digest trong release record.

## Lựa chọn giữa chờ, pause, sửa và rollback

| Tình huống | Hành động thường phù hợp | Lý do |
|---|---|---|
| Pod mới đang pull image, thời gian vẫn trong baseline | Tiếp tục theo dõi | Chưa đủ bằng chứng rollout thất bại |
| Pod Pending do thiếu capacity tạm thời, node autoscaler đang cấp node | Theo dõi capacity và timeout | Có thể phục hồi khi node sẵn sàng |
| Pod mới lỗi probe hoặc crash, ảnh hưởng còn giới hạn | Pause để điều tra nếu cần đóng băng | Giữ trạng thái rollout để thu thập bằng chứng |
| `ProgressDeadlineExceeded` và lỗi cấu hình đã xác định | Sửa template hoặc rollback | Controller không tự rollback khi vượt deadline |
| Error rate/latency nghiệp vụ vượt ngưỡng nghiêm trọng | Rollback theo runbook và xử lý nguồn desired state | Ưu tiên khôi phục dịch vụ |
| Rollout hoàn tất nhưng SLI xấu | Đánh giá rollback hoặc hotfix | Deployment Ready không đồng nghĩa ứng dụng hoạt động đúng |
| Database migration không tương thích phiên bản cũ | Dừng rollout và thực hiện kế hoạch dữ liệu | Rollback Pod template có thể không đủ để phục hồi |

Không nên đặt một quy tắc duy nhất như “mọi rollout timeout đều rollback”. Một rollout có thể chỉ chậm do node mới đang được cấp; ngược lại, một rollout hoàn tất nhanh vẫn có thể gây lỗi nghiệp vụ. Quyết định phải dựa trên mức ảnh hưởng, bằng chứng và khả năng khôi phục.

## Quy trình vận hành đề xuất

1. **Trước cập nhật:** xác nhận cluster/namespace, revision hiện tại, image digest, số replica, endpoint, SLI baseline và revision có thể rollback.
2. **Áp dụng thay đổi:** cập nhật Pod template từ nguồn cấu hình được quản lý; ghi lại commit/release ID và thời điểm bắt đầu.
3. **Theo dõi tiến độ:** dùng `kubectl rollout status` với timeout; quan sát updated/ready/available replicas và Deployment conditions.
4. **Kiểm tra Pod mới:** xác minh scheduling, image, container state, probe, logs, events và volume.
5. **Kiểm tra traffic:** xác minh EndpointSlice, request success, latency và chức năng nghiệp vụ.
6. **Khi có dấu hiệu lỗi:** xác định tầng lỗi; pause nếu cần đóng băng, dừng pipeline hoặc reconciler theo đúng nguồn sở hữu desired state.
7. **Quyết định khôi phục:** sửa cấu hình nếu nguyên nhân rõ và phạm vi an toàn; rollback khi phiên bản mới gây tác động không chấp nhận được.
8. **Theo dõi sau khôi phục:** rollout của revision khôi phục cũng cần đạt Available và SLI trở lại baseline.
9. **Ghi nhận:** lưu revision, image digest, nguyên nhân, thời gian phát hiện, thời gian phục hồi và hành động tiếp theo.

## Những hiểu lầm thường gặp

- **`kubectl apply` thành công nghĩa là rollout thành công:** apply chỉ xác nhận API server chấp nhận thay đổi; Pod mới có thể chưa chạy hoặc chưa Ready.
- **`rollout status` timeout sẽ tự hủy rollout:** timeout chỉ kết thúc lệnh chờ; Deployment controller vẫn tiếp tục điều hòa desired state.
- **`ProgressDeadlineExceeded` tự rollback:** condition đánh dấu rollout stalled; người vận hành hoặc automation phải quyết định hành động.
- **Pause là rollback:** pause chỉ dừng tiến trình rollout; nó không khôi phục Pod template cũ hoặc xóa Pod mới.
- **Undo hoàn tác toàn bộ release:** undo khôi phục Pod template của revision; không đảo ngược database migration, dữ liệu hoặc side effect bên ngoài.
- **Revision history là toàn bộ lịch sử cấu hình:** Deployment revision chủ yếu lưu Pod template và ReplicaSet; không phải bản sao toàn bộ trạng thái cluster.
- **Rollout hoàn tất nghĩa là người dùng không gặp lỗi:** cần xác minh SLI, EndpointSlice và nghiệp vụ thực tế.
- **Sửa trực tiếp cluster luôn giữ được sau rollback:** GitOps hoặc pipeline có thể reconcile lại nguồn cấu hình gốc.

## Câu hỏi tự kiểm tra

- `updatedReplicas`, `readyReplicas` và `availableReplicas` khác nhau thế nào?
- `kubectl rollout status` theo dõi revision nào khi không truyền `--revision`?
- `ProgressDeadlineExceeded` có tự động rollback Deployment không?
- `minReadySeconds` ảnh hưởng thế nào đến `availableReplicas` và thời gian rollout?
- `kubectl rollout pause` khác `kubectl rollout undo` ở điểm nào?
- Vì sao cần resume Deployment trước khi rollback khi Deployment đang paused?
- Những lỗi nào có thể khiến Pod Pending, ImagePullBackOff hoặc CrashLoopBackOff?
- Vì sao rollback Pod template không hoàn tác database migration hoặc nội dung ConfigMap đã sửa tại chỗ?
- Khi dùng GitOps, cần cập nhật nguồn cấu hình nào để rollback không bị reconcile ngược lại?
- Sau khi rollout hoàn tất, cần kiểm tra những chỉ số nào từ góc nhìn người dùng?

Theo dõi rollout có ý nghĩa khi kết hợp trạng thái controller với tình trạng Pod và chất lượng dịch vụ thực tế. `status` cho biết tiến độ, `pause` giúp đóng băng để điều tra, `undo` khôi phục Pod template của revision cũ, còn events/logs/metrics giúp xác định nguyên nhân. Khi hiểu rõ giới hạn của từng thao tác và ghi nhận được revision cùng image/configuration thực tế, đội ngũ có thể dừng một cập nhật lỗi đúng lúc và khôi phục dịch vụ một cách có kiểm soát.
