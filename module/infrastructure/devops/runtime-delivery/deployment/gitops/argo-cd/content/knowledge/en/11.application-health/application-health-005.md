# Xác định ảnh hưởng của readiness, rollout và điều kiện Kubernetes

Khi Argo CD báo ứng dụng đang `Progressing` hoặc `Degraded`, nguyên nhân thường nằm trong tiến trình hội tụ mà Kubernetes đang thực hiện: Pod mới chưa Ready, replica chưa Available, controller chưa quan sát cấu hình mới hoặc rollout đã vượt thời hạn tiến độ. Muốn xử lý đúng, cần nối được trạng thái Pod với status của workload và tiêu chí health mà Argo CD đang dùng.

Bài học thuộc chương **Sức khỏe ứng dụng** của module **DEVOPS_ARGO_CD**, tập trung vào cách đọc readiness, rollout và conditions. Deployment là ví dụ chính; những loại workload hoặc Custom Resource khác cần được đánh giá theo hợp đồng của chính controller tương ứng.

## 1. Chuỗi ảnh hưởng từ Pod tới health ứng dụng

```mermaid
flowchart LR
    A[Git thay Pod template] --> B[Deployment controller xử lý rollout]
    B --> C[Pod mới được tạo và khởi động]
    C --> D[Readiness và readiness gates]
    D --> E[Ready replicas]
    E --> F[minReadySeconds và Available replicas]
    F --> G[Deployment status và conditions]
    G --> H[Argo CD health assessment]
```

Đây là quan hệ dữ liệu và điều khiển, không phải một thao tác tức thời. Mỗi lớp cần thời gian quan sát và cập nhật. Cấu hình đã khớp Git có thể cùng tồn tại với health chưa đạt, vì controller vẫn đang tạo và đánh giá workload.

Cần tách ba kết luận:

- **Manifest khớp:** cấu hình desired và live đã hội tụ trong phạm vi so sánh.
- **Rollout đạt tiêu chí:** workload đã triển khai các Pod theo trạng thái đích và chiến lược của nó.
- **Ứng dụng phục vụ đúng:** các luồng sử dụng thực tế đã được kiểm chứng.

Bài này tập trung vào lớp thứ hai và những tín hiệu Kubernetes cung cấp cho Argo CD.

## 2. Running, ContainersReady và Ready không đồng nghĩa

Pod phase như `Pending` hoặc `Running` là một bản tóm tắt vòng đời. Conditions thể hiện các trạng thái chi tiết hơn. Một Pod ở phase Running vẫn có thể chưa Ready.

Những condition thường cần xem:

| Condition | Câu hỏi hỗ trợ điều tra |
|---|---|
| `PodScheduled` | Pod đã được đặt lên node chưa? |
| `Initialized` | Các bước init container cần thiết đã hoàn tất chưa? |
| `ContainersReady` | Những container cần thiết đã đạt điều kiện sẵn sàng chưa? |
| `Ready` | Pod đã đạt điều kiện được xem là sẵn sàng của nó chưa? |

Nếu có `readinessGates`, Pod còn cần các custom condition đó đạt `True`. Khi condition được yêu cầu nhưng chưa có, nó không được coi là đã đạt. Vì vậy, có trường hợp container đã Ready nhưng Pod chưa Ready vì một gate bên ngoài chưa hoàn thành. [Pod Lifecycle và readiness gates](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/#pod-readiness).

Ví dụ trạng thái rút gọn, mang tính minh họa:

```yaml
status:
  phase: Running
  conditions:
    - type: ContainersReady
      status: "True"
    - type: platform.example.com/traffic-attached
      status: "False"
    - type: Ready
      status: "False"
```

Cần tìm thành phần chịu trách nhiệm cập nhật gate `traffic-attached`, không chỉ sửa HTTP readiness của container.

## 3. Readiness, liveness và startup ảnh hưởng khác nhau

| Probe | Mục tiêu | Khi không đạt cần hiểu gì? |
|---|---|---|
| Readiness | Quyết định khả năng sẵn sàng của container/Pod | Pod có thể bị loại khỏi tập backend sẵn sàng theo mô hình Service thông thường |
| Liveness | Phát hiện tình trạng cần khởi động lại container | Sau ngưỡng lỗi, kubelet có thể restart container |
| Startup | Cho ứng dụng thời gian khởi động theo điều kiện riêng | Các probe liveness/readiness chờ startup đạt khi đã cấu hình |

Readiness thất bại tự nó không phải yêu cầu restart container. Liveness cấu hình quá gắt có thể tạo vòng restart làm ứng dụng không bao giờ hoàn tất khởi động. [Kubernetes Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/).

Đoạn cấu hình minh họa cho một ứng dụng có endpoint phù hợp:

```yaml
ports:
  - name: http
    containerPort: 8080
startupProbe:
  httpGet:
    path: /startupz
    port: http
  periodSeconds: 5
  failureThreshold: 24
readinessProbe:
  httpGet:
    path: /readyz
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3
livenessProbe:
  httpGet:
    path: /livez
    port: http
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
```

Đây là hợp đồng giả định của ứng dụng ví dụ, không phải bộ đường dẫn chuẩn cho mọi image. Trước khi dùng, kiểm tra endpoint, cổng, chi phí và ý nghĩa phản hồi thực tế.

### Đừng tối ưu chỉ để probe xanh

Nếu `/readyz` luôn trả thành công ngay lúc mở socket, tín hiệu có thể đi trước khả năng phục vụ thật. Nếu nó yêu cầu mọi dependency tùy chọn luôn hoàn hảo, một lỗi nhỏ có thể làm toàn bộ Pod rút khỏi traffic.

Đề xuất để đội ứng dụng định nghĩa readiness theo khả năng xử lý request mà Pod được giao, có thời gian chờ và giới hạn tài nguyên phù hợp. Việc thay probe nên được review như thay đổi hành vi triển khai, không chỉ là sửa một field kỹ thuật.

## 4. Ready replicas khác Available replicas

Deployment có những số đếm phục vụ các câu hỏi khác nhau:

| Field | Cách đọc |
|---|---|
| `spec.replicas` | Số Pod mong muốn |
| `status.replicas` | Số replica mà Deployment đang báo trong phạm vi nó quản lý |
| `status.updatedReplicas` | Số replica theo Pod template đích |
| `status.readyReplicas` | Số replica đang Ready |
| `status.availableReplicas` | Số replica đạt điều kiện Available |
| `status.observedGeneration` | Generation mà controller đã xử lý/quan sát |

Các field không nhất thiết bằng nhau trong một rollout. Đọc theo định nghĩa API và chiến lược hiện hành, thay vì chỉ tìm một con số tổng Pod. [Deployment API](https://kubernetes.io/docs/reference/kubernetes-api/apps/deployment-v1/).

`minReadySeconds` đặt khoảng thời gian Pod mới cần duy trì sẵn sàng, không có container crash, để được xem là Available. Vì vậy, Pod vừa Ready có thể chưa được tính vào Available ngay.

Ví dụ giả định Deployment cần ba replica, `minReadySeconds: 20`:

```text
t0: Pod thứ ba chưa Ready → ready 2, available 2

t1: Pod thứ ba vừa Ready → ready 3, available có thể vẫn 2

t2: Đã đạt khoảng sẵn sàng yêu cầu → available 3
```

Khi thấy Argo CD còn chờ availability trong khoảng này, kiểm tra cấu hình thời gian trước khi kết luận controller bị kẹt.

## 5. Rollout là một tiến trình thay đổi tập replica

Deployment thường tạo rollout khi Pod template đổi, ví dụ image, env hoặc annotation/label bên trong `spec.template`. Chỉ scale replica không tạo cùng kiểu thay đổi phiên bản Pod template.

Chiến lược RollingUpdate có hai tham số quan trọng:

```yaml
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxUnavailable: 0
    maxSurge: 1
```

Với ví dụ cần ba replica, cấu hình trên biểu đạt mục tiêu giữ availability trong lúc cho phép một replica bổ sung để thay dần. Nếu Pod mới không Ready, tiến trình có thể giữ Pod cũ và không thể hoàn tất bản mới.

Một snapshot giả định:

| Tập replica | Số lượng | Tình trạng |
|---|---|---|
| ReplicaSet cũ | `3` | Đang Available |
| ReplicaSet mới | `1` | Container chạy nhưng chưa Ready |
| Desired của Deployment | `3` | Mục tiêu phiên bản mới chưa đạt |

Dịch vụ có thể còn phục vụ nhờ bản cũ, nhưng rollout bản mới chưa hoàn thành. “Vẫn có ba Pod khỏe” không chứng minh ba Pod của phiên bản mới đã được triển khai.

Đây là suy luận từ snapshot và strategy minh họa; cần đối chiếu số replica thực, revision và event trong tình huống cụ thể. [Deployment RollingUpdate](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#rolling-update-deployment).

### Dung lượng cluster là điều kiện của chiến lược

Nếu dùng `maxUnavailable: 0` và cần thêm Pod mới nhưng quota hoặc node capacity không còn chỗ, rollout có thể chờ. Hạ tiêu chí health không tạo thêm dung lượng. Cần xem requests, quota, scheduling và mục tiêu availability trước khi đổi strategy.

Tương tự, Pod cũ chậm kết thúc có thể giữ tiến trình chưa hoàn tất hoặc tiếp tục dùng tài nguyên. Đọc termination, lifecycle của ứng dụng và trạng thái replica; không chỉ đếm Pod mới đã được tạo.

## 6. Generation giúp xác định status có mới không

Khi spec thay đổi, `metadata.generation` biểu diễn thế hệ cấu hình của resource. Controller báo `status.observedGeneration` để cho biết nó đã quan sát tới generation nào theo hợp đồng của resource đó.

Snapshot minh họa:

```yaml
metadata:
  generation: 12
status:
  observedGeneration: 11
  availableReplicas: 3
```

Số Available có thể vẫn phản ánh cấu hình trước. Chưa nên dùng nó để khẳng định generation `12` đã hoàn tất. Với Deployment, Argo CD xem việc controller chưa theo kịp generation là một lý do chờ rollout.

Đối với CRD, không phải controller nào cũng công bố hoặc sử dụng observedGeneration giống nhau. Health check cần đọc đúng hợp đồng status, tránh lấy condition `Ready=True` còn sót từ cấu hình cũ để xác nhận cấu hình mới. [Hướng dẫn health và observedGeneration](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/#using-k8s-observedgeneration-field).

Không sửa status bằng tay để làm hai generation bằng nhau. Đây là dữ liệu quan sát của controller; cần tìm vì sao controller chưa xử lý hoặc chưa báo trạng thái mới.

## 7. Đọc conditions bằng type, status, reason và message

Một condition thường có:

```yaml
- type: Progressing
  status: "False"
  reason: ProgressDeadlineExceeded
  message: ReplicaSet did not make sufficient progress
```

Đọc theo bốn phần:

1. `type`: trạng thái nào đang được nói tới?
2. `status`: condition đó đúng, sai hay chưa biết?
3. `reason`: mã nguyên nhân để phân loại.
4. `message`: ngữ cảnh cụ thể hỗ trợ điều tra.

Không gom mọi condition thành một boolean “healthy”. Với Deployment:

| Dấu hiệu | Cách hiểu cần kiểm tra |
|---|---|
| `Available=True` | Có mức availability theo tiêu chí Deployment; chưa tự chứng minh rollout mới hoàn tất |
| `Progressing=True` | Có thể đang tiến triển hoặc đã hoàn tất; cần xem reason |
| `Progressing=False`, reason deadline | Rollout không đạt tiến độ trong ngưỡng quy định |
| `ReplicaFailure=True` | Có vấn đề như không tạo được replica; xem reason/message/event |

Ví dụ, `Progressing=True` với `NewReplicaSetAvailable` khác `Progressing=True` với `ReplicaSetUpdated`. Cùng một status nhưng ý nghĩa giai đoạn khác nhau. [Deployment conditions](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#deployment-status).

## 8. progressDeadlineSeconds là tín hiệu thất bại tiến độ

`progressDeadlineSeconds` đặt ngưỡng để Deployment báo rollout không tiến triển đủ theo cơ chế controller. Khi vượt ngưỡng, condition có thể mang `ProgressDeadlineExceeded`.

Điều không nên suy ra:

- Không phải cứ có deadline là Kubernetes tự quay về image cũ.
- Không phải chờ hết deadline mới được điều tra lỗi hiển nhiên như image không tồn tại.
- Không phải tăng deadline sẽ sửa readiness path sai hoặc quota thiếu.
- Không phải mọi lệnh timeout đều có cùng ý nghĩa với deadline của Deployment.

Kubernetes báo condition khi rollout bị đình trệ; controller vẫn có thể tiếp tục xử lý và phục hồi khi nguyên nhân được sửa. [Deployment progress deadline](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#failed-deployment).

Đề xuất đặt deadline theo thời gian khởi động, tiến độ rollout và điều kiện thực tế đã đo. Với `minReadySeconds`, kiểm tra yêu cầu hợp lệ của API và dành đủ thời gian cho các bước cần thiết. Đừng đặt một con số tùy ý rồi coi mọi lần vượt ngưỡng là lỗi hạ tầng.

### Phân biệt ba loại thời gian

| Mốc thời gian | Ai sử dụng? | Khi hết thời gian có nghĩa gì? |
|---|---|---|
| Probe timeout/ngưỡng lỗi | Kubelet và probe | Lần hoặc chuỗi kiểm tra không đạt theo cơ chế probe |
| Deployment progress deadline | Deployment controller | Báo tiến trình rollout không đạt yêu cầu |
| Timeout lệnh chờ | CLI/pipeline | Client dừng chờ; chưa tự kết luận hành động trong cluster đã dừng |

Không thay đổi cả ba cùng lúc để “cho đủ lâu” mà chưa biết bước nào đang chờ.

## 9. Argo CD diễn giải status Deployment thế nào?

Với health check Deployment built-in trong mã nguồn stable hiện hành, các nhánh quan trọng gồm:

- Deployment paused được đánh giá theo trạng thái tạm dừng.
- Generation chưa được controller quan sát khiến health chờ.
- Condition progress deadline là một dấu hiệu Degraded.
- Thiếu replica theo template mới, còn replica cũ hoặc thiếu availability có thể khiến health Progressing.
- Khi các điều kiện kiểm tra tương ứng đã đạt, health có thể Healthy.

Đây là mô tả logic theo nguồn đã kiểm tra, cần đối chiếu bản Argo CD đang cài và custom health override nếu có. [Mã nguồn health Deployment của Argo CD](https://github.com/argoproj/argo-cd/blob/stable/gitops-engine/pkg/health/health_deployment.go).

Argo CD không cần trực tiếp gọi HTTP readiness endpoint của từng Pod để suy ra mọi phần health Deployment; nó sử dụng dữ liệu resource và logic health. Nếu muốn giải thích message đang chờ, nối nó với field Deployment cụ thể rồi đi xuống ReplicaSet/Pod gây ra field đó.

Một Pod cũ lỗi trong lịch sử hoặc tài nguyên con không liên quan không tự quyết định health cha chỉ vì nằm trong cây hiển thị. Ngược lại, nếu status cha không phản ánh lỗi quan trọng của con, cần xem lại hợp đồng health thay vì dựa hoàn toàn vào màu của từng node.

## 10. Phương pháp điều tra từ trên xuống

### Bước 1: chốt đúng bản đang quan sát

```bash
argocd app get payments-staging --refresh
argocd app manifests payments-staging
kubectl get deployment payments -n payments-staging -o yaml
```

Đối chiếu revision, image và Pod template. Nếu Git vừa thay liên tiếp nhiều bản, snapshot số replica có thể thuộc một đợt hội tụ khác với bản bạn đang điều tra.

### Bước 2: đọc rollout và conditions

```bash
kubectl rollout status deployment/payments -n payments-staging --timeout=60s
kubectl describe deployment payments -n payments-staging
kubectl get replicasets -n payments-staging
```

`kubectl rollout status` theo dõi tiến độ rollout, nhưng cần lưu ý bản rollout mới có thể xuất hiện trong lúc theo dõi. Khi cần kết luận cho một revision cụ thể, phối hợp mốc triển khai và tùy chọn lệnh theo quy trình kiểm tra. [kubectl rollout status](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_rollout/kubectl_rollout_status/).

### Bước 3: xác định Pod nào thuộc tập mới

```bash
kubectl get pods -n payments-staging -l app=payments -o wide
kubectl get pods -n payments-staging -l app=payments --show-labels
```

Label `app=payments` là ví dụ; thay bằng selector thật. Dùng owner reference, ReplicaSet và image thực tế để phân biệt Pod cũ/mới. Tổng số Pod trong namespace không đủ chứng minh tiến độ của một Deployment.

### Bước 4: đọc lỗi của Pod cụ thể

```bash
kubectl describe pod POD_NAME -n payments-staging
kubectl logs POD_NAME -n payments-staging -c api
kubectl logs POD_NAME -n payments-staging -c api --previous
kubectl get events -n payments-staging --sort-by=.metadata.creationTimestamp
```

Thay Pod/container theo đối tượng thật. `--previous` hữu ích khi có lần container trước đã kết thúc; không phải Pod nào cũng có log trước. Events có thời gian lưu và không phải nhật ký đầy đủ mọi thay đổi.

## 11. Suy luận từ các snapshot minh họa

Giả sử desired replica là `3`:

| Snapshot | Dữ liệu quan trọng | Câu hỏi tiếp theo |
|---|---|---|
| A | generation `10`, observed `9`, available `3` | Controller đã xử lý spec mới chưa? |
| B | observed đã mới, updated `1`, total `4`, available `3` | Pod mới vì sao chưa giúp rollout tiếp? |
| C | updated `3`, ready `3`, available `2` | Có đang chờ minReadySeconds hoặc một Pod mất ổn định không? |
| D | available `3`, updated `1`, old Pod còn phục vụ | Availability hiện có có đến từ bản cũ không? |
| E | reason `ProgressDeadlineExceeded` | Nguyên nhân thiếu tiến độ là image, probe, quota hay dependency? |

Các dòng là dữ liệu giả định phục vụ cách đọc, không phải đầu ra bắt buộc của mọi rollout. Với mỗi snapshot, hãy nêu phần đã chứng minh và phần chưa đủ dữ liệu; tránh đoán nguyên nhân chỉ từ một số đếm.

## 12. Không áp nguyên quy tắc Deployment cho mọi workload

StatefulSet có thứ tự, identity và các chiến lược cập nhật riêng. `partition` có thể chủ động giữ một phần Pod ở phiên bản trước; `OnDelete` có hành vi khác RollingUpdate. Một kết luận “updated phải bằng tất cả replica mới là đúng” cần được đặt trong chiến lược thực sự khai báo. [StatefulSets update strategies](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/#update-strategies).

DaemonSet cần xem việc cập nhật trên các node phù hợp, còn Job cần xem hoàn thành/thất bại thay vì phục vụ liên tục. Với Custom Resource, điều kiện Ready chỉ có ý nghĩa theo hợp đồng của operator.

Bài học không yêu cầu chuyển mọi resource về cùng một kiểu status. Điều cần thống nhất là biết state nào được controller báo, state đó thuộc generation nào và Argo CD diễn giải ra sao.

## 13. Lab: quan sát Ready, Available và rollout mới bị chặn

Thực hành trong namespace lab do bạn quản lý. Image dùng cho minh họa có thể thay bằng HTTP server nội bộ tương đương. Chọn artifact cố định nếu quy trình lab yêu cầu tái tạo chính xác.

Deployment nền trong Git:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: rollout-health-lab
  namespace: gitops-rollout-lab
spec:
  replicas: 2
  minReadySeconds: 15
  progressDeadlineSeconds: 120
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: rollout-health-lab
  template:
    metadata:
      labels:
        app: rollout-health-lab
      annotations:
        lab.example.com/revision: v1
    spec:
      containers:
        - name: web
          image: nginx:stable-alpine
          command:
            - /bin/sh
            - -c
            - sleep 20; exec nginx -g 'daemon off;'
          ports:
            - name: http
              containerPort: 80
          startupProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 2
            timeoutSeconds: 1
```

Lệnh khởi động cố ý chờ để tạo thời gian quan sát, không phải khuyến nghị chèn sleep vào ứng dụng production. `nginx:stable-alpine` là tag minh họa của lab; dùng image được phép trong môi trường thực hành.

Tạo Application trỏ vào thư mục Git chứa Deployment với destination `gitops-rollout-lab`, dùng sync thủ công và có cơ chế tạo Namespace phù hợp. Bảo đảm cluster có chỗ cho hai replica nền và một replica surge.

### Lượt A: quan sát khởi động và availability

Bắt đầu sync rồi đọc liên tiếp những snapshot:

```bash
argocd app get rollout-health-lab --refresh
kubectl get deployment rollout-health-lab -n gitops-rollout-lab -o yaml
kubectl get pods -n gitops-rollout-lab -l app=rollout-health-lab
```

Ghi lại các thời điểm: container bắt đầu chạy, startup đạt, Pod Ready và Deployment availableReplica đạt `2`. Khoảng chờ Available cần được giải thích bằng `minReadySeconds` và tiến trình quan sát, không chỉ bằng thời gian sleep.

### Lượt B: tạo rollout có readiness sai

Thay trong Git:

```diff
-        lab.example.com/revision: v1
+        lab.example.com/revision: v2
```

Đồng thời chỉ đổi path của **readinessProbe**:

```diff
           readinessProbe:
             httpGet:
-              path: /
+              path: /definitely-missing-readiness-path
```

Giữ startupProbe ở `/`. Như vậy Pod mới có thể khởi động được nhưng không đạt readiness theo cấu hình cố ý sai. Với nginx mặc định, xác minh path thử không tồn tại trong image/cấu hình lab của bạn.

Review và sync, sau đó kiểm tra:

- ReplicaSet mới và Pod mới đã xuất hiện chưa?
- Pod cũ còn Available không?
- Updated, Ready và Available khác nhau như thế nào?
- Conditions thay đổi ra sao khi tiến độ không đạt?
- Argo CD message đang chờ field nào?

Không yêu cầu toàn operation phải kết thúc thành công trước khi quan sát; operation có thể đang chờ health. Chỉ dựa vào resource đã apply không đủ kết luận rollout đạt.

### Lượt C: sửa có truy vết

Đưa readiness path về `/` trong Git, tạo thay đổi rõ ràng rồi sync theo quy trình lab. Xác minh generation mới được quan sát, các replica theo template sửa đạt availability và replica cũ được xử lý theo strategy.

Nếu có nhiều rollout nối tiếp, mô tả đúng ReplicaSet nào thuộc bản lỗi và ReplicaSet nào thuộc bản sửa; không dùng tên “mới nhất” mà thiếu revision.

## 14. Chọn hành động theo nguyên nhân

| Bằng chứng | Hành động nên đánh giá |
|---|---|
| Pod Pending vì quota hoặc requests | Giải quyết capacity/quota hoặc cấu hình tài nguyên có căn cứ |
| Startup cần lâu hơn ngưỡng đã đo | Điều chỉnh startup probe dựa trên hành vi thật |
| Readiness path/cổng sai | Sửa hợp đồng probe trong nguồn Git |
| Readiness đúng nhưng dependency lỗi | Xử lý dependency hoặc khả năng phục vụ theo thiết kế |
| Container restart do liveness | Kiểm tra nguyên nhân và độ phù hợp của phép kiểm tra |
| Available thấp trong minReadySeconds | Tiếp tục quan sát khoảng ổn định hợp lệ |
| Old replica không kết thúc | Kiểm tra termination, lifecycle và tiến trình controller |
| Status chưa theo generation | Điều tra controller và dữ liệu quan sát |
| DeadlineExceeded | Xử lý nguyên nhân thiếu tiến độ, không coi đó là rollback tự động |

Giảm tiêu chí readiness chỉ để Argo CD xanh có thể đưa Pod chưa phục vụ được vào traffic. Tăng thời gian chờ chỉ hợp lý khi tiến trình đang có tiến độ phù hợp và nhu cầu đó được kiểm chứng.

## 15. Cách báo cáo một vấn đề health đủ rõ

Một báo cáo nên nối được bốn tầng bằng chứng:

```text
Revision và Pod template cần triển khai
    → generation/controller đã quan sát
    → replica, conditions và Pod gây chờ
    → health/message Argo CD tại thời điểm đó
```

Ghi rõ ảnh hưởng tới người dùng: bản cũ còn phục vụ hay đã thiếu backend, phạm vi và thời gian. Sau khi sửa, kiểm tra cả rollout hội tụ và đường phục vụ phù hợp. Readiness cùng status Kubernetes giúp Argo CD đánh giá khả năng triển khai; chúng phát huy giá trị khi được đọc đúng theo controller, generation và chiến lược thực tế.