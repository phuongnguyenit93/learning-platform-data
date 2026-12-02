# Tạm dừng, tiếp tục và quay lui rollout

## Mục tiêu bài học

Trong module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, người học nắm cơ chế điều phối Kubernetes từ Pod, Deployment, Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; đồng thời thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload trên cluster theo **trạng thái mong muốn** và nguyên tắc **vận hành an toàn**.

Trong chương **ReplicaSet và Deployment**, bài này tập trung vào ba thao tác kiểm soát quá trình cập nhật Deployment:

- **Tạm dừng rollout** bằng `kubectl rollout pause` để gom nhiều thay đổi của Pod template mà chưa khởi động một lần rollout mới.
- **Tiếp tục rollout** bằng `kubectl rollout resume` để Deployment controller xử lý Pod template mới nhất sau thời gian tạm dừng.
- **Quay lui rollout** bằng `kubectl rollout undo` để khôi phục Pod template từ revision trước khi một lần cập nhật gặp lỗi hoặc không đạt mục tiêu.

Sau bài học, bạn có thể giải thích quan hệ Deployment–ReplicaSet–Pod, phân biệt `pause` với scale hay suspend của workload khác, đọc revision history và conditions, thực hành một lần rollout thành công rồi quay lui bản cập nhật lỗi, đồng thời biết những giới hạn khi rollback trong production.

> **Phạm vi:** Các lệnh làm thay đổi workload chỉ nên thực hiện trên một cluster/namespace **lab** đã được phép sử dụng. Không sao chép lệnh `pause`/`undo` sang production khi chưa có kế hoạch thay đổi, đánh giá dữ liệu và giám sát người dùng. Bài tập dùng `kubectl` với cú pháp shell kiểu Bash.

## 1. Ôn lại mô hình Deployment, ReplicaSet và Pod

Deployment là tài nguyên khai báo **trạng thái mong muốn** của một ứng dụng không trạng thái theo tập Pod template, số replica và chiến lược cập nhật. Deployment controller quản lý các **ReplicaSet**; mỗi ReplicaSet giữ số Pod ứng với một Pod template nhất định.

```mermaid
flowchart TD
    D["Deployment: replicas, selector, Pod template"]
    D --> OLD["ReplicaSet A: template cũ"]
    D --> NEW["ReplicaSet B: template mới"]
    OLD --> OP1["Pod phiên bản cũ"]
    OLD --> OP2["Pod phiên bản cũ"]
    NEW --> NP1["Pod phiên bản mới"]
    NEW --> NP2["Pod phiên bản mới"]
    S["Service selector"] -. "chọn Pod có label khớp" .-> OP1
    S -. "chọn Pod có label khớp" .-> NP1
```

Khi thay đổi trường thuộc `spec.template` của Deployment, controller thường tạo một ReplicaSet mới (hoặc tái sử dụng ReplicaSet tương ứng với template cũ trong trường hợp rollback) rồi điều chỉnh số replica giữa các ReplicaSet. **Đổi riêng `spec.replicas` không phải thay đổi Pod template**, vì vậy scale thông thường không tạo revision rollout mới.

Các đối tượng có vai trò khác nhau:

| Thành phần | Chịu trách nhiệm | Điểm cần nhớ khi rollout |
| --- | --- | --- |
| Deployment | Chiến lược cập nhật, template mong muốn, tổng số replica, lịch sử và điều kiện tiến độ | Là điểm thao tác chính khi pause/resume/undo |
| ReplicaSet | Duy trì số lượng Pod phù hợp với template và selector của nó | Revision history thường được biểu diễn qua những ReplicaSet được giữ lại |
| Pod | Chạy container trên node cụ thể | Pod cũ và Pod mới có thể tồn tại đồng thời khi RollingUpdate |
| Service | Chọn backend dựa trên label và khả năng sẵn sàng của endpoint | Service không tự phân biệt revision trừ khi selector/chính sách traffic quy định |
| Scheduler/kubelet | Lập lịch Pod và chạy container theo spec | Rollout có thể kẹt do capacity, image, volume hoặc readiness, dù Deployment spec hợp lệ |

**Không chỉnh trực tiếp ReplicaSet do Deployment quản lý** để cố quay lui. Deployment controller có thể ghi đè điều chỉnh đó trong lần reconciliation sau. Thao tác qua Deployment hoặc hệ thống GitOps/Helm quản lý Deployment.

### 1.1. Revision là gì?

Một **revision** của Deployment gắn với một phiên bản **Pod template** đã được Deployment controller xử lý. Lịch sử thường xem qua:

```bash
kubectl rollout history deployment/rollout-demo -n rollout-lab
kubectl rollout history deployment/rollout-demo \
  -n rollout-lab --revision=2
```

Lệnh thứ hai là ví dụ xem **revision 2 nếu thực sự tồn tại**; không được giả định một số revision cố định trong mọi cluster.

Điểm quan trọng:

- Revision **không** phải Git commit và cũng không phải lịch sử mọi field của Deployment.
- Rollback tập trung khôi phục **Pod template**, không tự khôi phục số replica, mọi annotation cấp Deployment hay cấu hình Service/ConfigMap/Secret/PVC bên ngoài.
- Số revision có thể tăng khi Pod template thay đổi; khi undo, controller có thể tạo một lần cập nhật mới để trở về template cũ, nên không suy ra revision hiện tại chỉ từ tag image.
- Nếu các ReplicaSet cũ đã được dọn theo `revisionHistoryLimit` hoặc lịch sử chưa từng được tạo, bạn có thể **không còn revision** để rollback bằng `rollout undo`.

## 2. Rollout bình thường diễn ra như thế nào?

Với chiến lược `RollingUpdate`, Deployment controller thay Pod cũ bằng Pod mới từng bước. Những tham số quan trọng:

| Trường | Vai trò | Điểm lưu ý |
| --- | --- | --- |
| `spec.replicas` | Số replica mong muốn | HPA hoặc controller khác có thể thay đổi qua scale subresource |
| `strategy.type: RollingUpdate` | Cập nhật từ từ giữa ReplicaSet cũ và mới | Đây là cơ chế mặc định phổ biến của Deployment |
| `maxSurge` | Số Pod tối đa có thể tạo **vượt** replica mong muốn trong lúc rollout | Cần capacity và quota để khởi chạy Pod mới |
| `maxUnavailable` | Số Pod tối đa có thể không available trong lúc rollout | Giá trị 0 giảm nguy cơ mất capacity nhưng không chứng minh zero downtime |
| `minReadySeconds` | Khoảng Pod cần duy trì Ready trước khi được tính available | Readiness nhất thời chưa chắc đủ |
| `progressDeadlineSeconds` | Khoảng giới hạn cho tiến độ rollout trước khi đánh dấu thất bại tiến độ | **Không** tự kích hoạt rollback |
| `revisionHistoryLimit` | Số ReplicaSet cũ giữ làm lịch sử (theo quy tắc controller) | Đặt quá thấp có thể khiến không rollback được |

Ví dụ một Deployment có `replicas=3`, `maxSurge=1` và `maxUnavailable=0` thường hướng tới giữ ít nhất ba replica available trong quá trình tạo thêm tối đa một Pod mới rồi mới hạ Pod cũ. Nhưng nếu image lỗi, readiness thất bại, quota không cho tạo Pod thứ tư hoặc Service/network có vấn đề, rollout có thể không tiến triển đúng mục tiêu.

### 2.1. Các trạng thái nên xem cùng nhau

```bash
kubectl get deployments -n rollout-lab
kubectl get deployment rollout-demo -n rollout-lab -o wide
kubectl describe deployment rollout-demo -n rollout-lab
kubectl get replicasets -n rollout-lab -l app=rollout-demo -o wide
kubectl get pods -n rollout-lab -l app=rollout-demo -o wide
```

Trong Deployment status, phân biệt:

- `.spec.replicas`: replica mong muốn.
- `.status.replicas`: tổng replica mà controller ghi nhận.
- `.status.updatedReplicas`: replica thuộc Pod template hiện tại.
- `.status.readyReplicas`: replica có trạng thái Ready.
- `.status.availableReplicas`: replica đáp ứng tiêu chí available.
- `.status.conditions`: các điều kiện như `Available` và `Progressing` cùng `reason`/`message`.
- `.metadata.generation` và `.status.observedGeneration`: giúp nhận biết controller đã quan sát bản spec mới chưa.

**Available=True không luôn có nghĩa bản mới đã rollout xong.** Các Pod cũ vẫn có thể đang phục vụ trong khi Pod mới gặp `ImagePullBackOff`. Để chờ **hoàn thành revision rollout**, ưu tiên `kubectl rollout status` thay vì chỉ chờ condition `Available`.

## 3. Tạm dừng rollout với kubectl rollout pause

### 3.1. Cú pháp

```bash
kubectl rollout pause deployment/rollout-demo -n rollout-lab
```

Lệnh này đánh dấu Deployment ở trạng thái paused (qua `spec.paused`) để Deployment controller **không khởi tạo một revision rollout mới** cho các thay đổi Pod template đang được gom trong thời gian tạm dừng.

Ví dụ bạn cần đồng thời đổi:

1. Image từ phiên bản A sang B.
2. CPU/memory requests và limits.
3. Cấu hình probe hoặc Pod template annotation.

Nếu sửa từng bước khi Deployment không paused, mỗi thay đổi Pod template có thể khiến controller bắt đầu xử lý một revision riêng, tiêu tốn tài nguyên và tạo ra trạng thái trung gian không mong muốn. **Pause rồi thay nhiều trường trước khi resume** giúp gom các thay đổi vào một Pod template đích.

### 3.2. Pause không đồng nghĩa đóng băng cả Deployment

| Câu hỏi | Đáp án |
| --- | --- |
| Pod hiện tại có bị dừng khi `pause` không? | **Không** chỉ vì Deployment được pause; các Pod đang chạy vẫn tiếp tục hoạt động bình thường |
| Có thể sửa `spec.template` khi paused không? | **Có**; các thay đổi được ghi vào Deployment spec, nhưng rollout mới không được bắt đầu theo cơ chế đã pause |
| Có thể scale số replica khi paused không? | **Có**; pause không khóa hoạt động scale. HPA cũng có thể tiếp tục cập nhật scale tùy cấu hình |
| Pause có chặn scheduler, kubelet hay Service không? | **Không**; những thành phần đó tiếp tục điều phối Pod đang tồn tại |
| Pause có tự bảo vệ app khỏi sự cố hạ tầng không? | **Không**; container/node có thể lỗi, Pod có thể bị thay thế bởi controller theo các ràng buộc còn áp dụng |
| Pause có hủy một bản rollout đang dở không? | **Không phải nút hủy/rollback**; tránh dựa vào pause để phục hồi bản cập nhật đã phát hành |
| Có thể `rollout undo` khi Deployment đang paused không? | **Không**; cần resume trước khi rollback được controller xử lý |

Pause **không** phải cơ chế đóng băng traffic, không phải `PodDisruptionBudget`, không phải `HPA scale-to-zero`, và không phải cách chặn mọi controller tác động đến Pod.

### 3.3. Kiểm tra trạng thái pause

```bash
kubectl get deployment rollout-demo -n rollout-lab \
  -o jsonpath='{.spec.paused}{"\n"}'

kubectl get deployment rollout-demo -n rollout-lab -o yaml
kubectl rollout history deployment/rollout-demo -n rollout-lab
```

Nếu `.spec.paused` là `true`, bạn cần một bước `resume` có chủ đích để triển khai những thay đổi template đã tích lũy. **Không dùng timeout của `rollout status` như bằng chứng bản template mới đã ra Pod khi Deployment còn paused**: quan sát revision/ReplicaSet/Pod và so sánh image thực tế.

## 4. Tiếp tục rollout với kubectl rollout resume

Sau khi cập nhật xong Pod template và đã kiểm tra manifest, chạy:

```bash
kubectl rollout resume deployment/rollout-demo -n rollout-lab

kubectl rollout status deployment/rollout-demo \
  -n rollout-lab --timeout=180s
```

Lệnh `resume` gỡ trạng thái paused và cho Deployment controller xử lý template **đang được lưu trong API**. Nó không chọn ngẫu nhiên một revision trước đó, cũng không đảm bảo image mới có thể pull hoặc ứng dụng vượt readiness probe.

### 4.1. Khi nào không nên resume ngay?

Nếu trong thời gian pause bạn đã nhập sai image, xóa một biến môi trường quan trọng hoặc đặt resources quá lớn, **resume sẽ triển khai chính template lỗi đó**. Nên:

1. So sánh Pod template với phiên bản thay đổi đã review.
2. Sửa lỗi **ngay khi vẫn paused** nếu nhận ra sai.
3. Xác nhận capacity, quota, image registry, probes và chiến lược rollout.
4. Sau đó mới resume và giám sát từng ReplicaSet/Pod.

Nếu đang paused trong production, cũng cần kiểm tra **ai đã sửa Deployment trong khoảng đó**, đặc biệt khi GitOps/Helm hay CI/CD có thể đồng thời reconcile trạng thái mong muốn.

## 5. Quay lui rollout với kubectl rollout undo

Khi một lần cập nhật không đáp ứng tiêu chí, có thể quay về **Pod template của revision trước**, nếu revision đó còn trong lịch sử:

```bash
# Xem các revision còn lưu
kubectl rollout history deployment/rollout-demo -n rollout-lab

# Quay lại revision trước theo lịch sử rollout
kubectl rollout undo deployment/rollout-demo -n rollout-lab

# Theo dõi trạng thái sau khi quay lui
kubectl rollout status deployment/rollout-demo \
  -n rollout-lab --timeout=180s
```

Nếu cần chọn một revision cụ thể, xác nhận trước revision đó thật sự tồn tại:

```bash
kubectl rollout history deployment/rollout-demo -n rollout-lab
kubectl rollout history deployment/rollout-demo -n rollout-lab --revision=1

# Chỉ dùng khi revision 1 là bản mong muốn và còn được giữ lại
kubectl rollout undo deployment/rollout-demo \
  -n rollout-lab --to-revision=1
```

`rollout undo` không phải “quay ngược thời gian cluster”. Nó tạo ra trạng thái mong muốn mới cho Deployment dựa vào lịch sử **Pod template**, và controller cần thời gian thực hiện reconcile để có đủ Pod theo template đó. Lệnh undo thành công ở cấp API **không đồng nghĩa** rollback đã hoàn tất hay ứng dụng đã phục vụ lại.

### 5.1. Cái gì được và không được rollback?

| Thay đổi | `kubectl rollout undo` xử lý? | Việc cần làm thêm |
| --- | --- | --- |
| `spec.template.spec.containers[].image` | Có, nếu template cũ còn lịch sử | Theo dõi Pod mới/cũ, image thực tế, readiness |
| `spec.template` resources, env, probes, annotations | Có, theo template được khôi phục | Kiểm tra external dependencies và Pod rollout |
| `spec.replicas` | **Không phải lịch sử Pod template** | Dùng scale/HPA/manifest để điều chỉnh riêng |
| `strategy.rollingUpdate`, `minReadySeconds` | Không được khôi phục chỉ bằng rollback template | Review Deployment spec đang áp dụng |
| Service selector, Ingress, Gateway, NetworkPolicy | Không | Khôi phục cấu hình từng tài nguyên nếu là nguyên nhân |
| ConfigMap/Secret được tham chiếu theo tên | Không tự khôi phục **nội dung** bản cũ | Có kế hoạch versioning/rollback cấu hình riêng |
| Database schema, dữ liệu hoặc migration | Không | Thiết kế backward-compatible migration và kế hoạch dữ liệu độc lập |
| Tài nguyên đã bị xóa ngoài Deployment | Không | Khôi phục từ source of truth/backup phù hợp |

**Cảnh báo dữ liệu:** Một app mới có thể đã ghi dữ liệu theo schema mới trước khi bị rollback. Đưa image cũ lên không sửa schema hoặc đảo ngược dữ liệu đã ghi. Trong hệ thống stateful hoặc có migration, cần chiến lược **expand–migrate–contract**, backward compatibility và quy trình phục hồi dữ liệu riêng.

### 5.2. Khi nào undo không làm được hoặc không đủ?

- Deployment đang `paused`: phải **resume** trước; nếu còn Pod template nháp sai, hãy đánh giá cách sửa nó trước khi mở lại rollout.
- `revisionHistoryLimit` quá thấp hoặc các ReplicaSet cũ không còn: revision mục tiêu có thể đã bị dọn.
- Lịch sử revision có nhưng image tag cũ đã bị xóa khỏi registry: Pod mới vẫn có thể `ImagePullBackOff`.
- Lỗi nằm ở database, Secret, ConfigMap, CNI, CSI, Node hoặc Service: đổi Pod template không giải quyết nguyên nhân gốc.
- Hệ thống GitOps/Helm có desired state khác: sau `kubectl rollout undo`, reconciler có thể áp lại version “lỗi” nếu source of truth chưa được sửa.
- App có thay đổi không tương thích: rollback image có thể làm lỗi dữ liệu hoặc kết nối với service mới.

Trong production, sau khi khôi phục dịch vụ cần **đồng bộ lại nguồn khai báo trạng thái mong muốn** (Git/Helm/CI/CD), ghi nhận incident và kiểm chứng rollback không bị tự động ghi đè.

## 6. Phân biệt pause, resume, undo và restart

| Lệnh | Mục đích | Có tạo revision mới? | Điều không nên nhầm |
| --- | --- | --- | --- |
| `kubectl rollout pause deployment/NAME` | Tạm ngừng triển khai template mới | Không, do bản thân lệnh pause | Không chặn scale, scheduler hoặc lỗi Pod |
| `kubectl rollout resume deployment/NAME` | Cho phép controller xử lý những sửa đổi khi paused | Có thể tạo revision mới nếu Pod template đã đổi | Không bảo đảm tiến độ/health |
| `kubectl rollout undo deployment/NAME` | Khôi phục template của revision cũ | Controller thực hiện cập nhật tới template được chọn | Không khôi phục dữ liệu và các tài nguyên ngoài template |
| `kubectl rollout restart deployment/NAME` | Kích hoạt tạo Pod mới qua thay đổi annotation Pod template | Thường tạo một revision rollout mới | Không thay image về revision cũ |
| `kubectl rollout status deployment/NAME` | Theo dõi việc rollout hoàn thành/thất bại | Không, đây là thao tác quan sát | Thành công chưa phải test end-to-end |
| `kubectl scale deployment/NAME` | Thay số replica mong muốn | Không chỉ vì scale | Không chọn lại image cũ hoặc mới |

Các lệnh trong bài tập dùng loại tài nguyên **Deployment**. Các workload khác như StatefulSet và DaemonSet có chiến lược/cách hỗ trợ lệnh rollout riêng; không mặc định sao chép chính xác mọi kết luận của Deployment sang chúng.

## 7. Thực hành A: pause để gom thay đổi, rồi resume

### 7.1. Chuẩn bị

Cần cluster lab có CNI, node đủ capacity, quyền tạo namespace/Deployment, image registry có thể truy cập, và kubeconfig trỏ đúng cluster:

```bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create deployments.apps -n default
```

Tạo namespace chuyên dụng:

```bash
kubectl create namespace rollout-lab
```

Nếu namespace này **đã tồn tại và có dữ liệu người khác**, không tiếp tục với tên đó; dùng một namespace lab riêng được phép, sửa đồng nhất trong lệnh và manifest.

### 7.2. Viết Deployment mẫu

Tạo file `rollout-demo.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: rollout-demo
  namespace: rollout-lab
  labels:
    app: rollout-demo
spec:
  replicas: 3
  revisionHistoryLimit: 5
  progressDeadlineSeconds: 180
  minReadySeconds: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: rollout-demo
  template:
    metadata:
      labels:
        app: rollout-demo
    spec:
      containers:
        - name: web
          image: nginx:1.27-alpine
          ports:
            - containerPort: 80
              name: http
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 3
            timeoutSeconds: 2
          resources:
            requests:
              cpu: "50m"
              memory: "64Mi"
            limits:
              cpu: "200m"
              memory: "128Mi"
```

Các image tag sử dụng trong bài lab chỉ để minh họa; khi triển khai thật, chọn bản còn được bảo trì, quét lỗ hổng và cân nhắc ghim image digest để tránh tag thay đổi. Manifest không có Service vì trọng tâm là cập nhật Pod template; kiểm tra traffic thực tế cần thêm Service/smoke test riêng.

Áp dụng:

```bash
kubectl apply -f rollout-demo.yaml
kubectl rollout status deployment/rollout-demo \
  -n rollout-lab --timeout=180s
kubectl get deployment,replicaset,pods -n rollout-lab -o wide
kubectl rollout history deployment/rollout-demo -n rollout-lab
```

Khi rollout ban đầu hoàn tất, Deployment có ba replica Ready/available theo điều kiện của manifest. Nếu chưa, xem events và readiness thay vì tiếp tục cố ý tạo bản lỗi.

### 7.3. Tạm dừng và sửa nhiều trường của Pod template

```bash
kubectl rollout pause deployment/rollout-demo -n rollout-lab

# Sửa image của container web
kubectl set image deployment/rollout-demo \
  web=nginx:1.28-alpine -n rollout-lab

# Sửa requests/limits của cùng container
kubectl set resources deployment/rollout-demo \
  -n rollout-lab -c web \
  --requests=cpu=100m,memory=64Mi \
  --limits=cpu=300m,memory=128Mi
```

Những lệnh `set image`/`set resources` sửa `spec.template` **trên Deployment**, nhưng khi paused, controller chưa triển khai revision mới cho các sửa đổi này.

Kiểm tra:

```bash
kubectl get deployment rollout-demo -n rollout-lab \
  -o jsonpath='{.spec.paused}{"\n"}'

kubectl get deployment rollout-demo -n rollout-lab \
  -o jsonpath='{.spec.template.spec.containers[0].image}{"\n"}'

kubectl get replicasets -n rollout-lab -l app=rollout-demo -o wide
kubectl get pods -n rollout-lab -l app=rollout-demo \
  -o custom-columns='NAME:.metadata.name,IMAGE:.spec.containers[0].image'
kubectl rollout history deployment/rollout-demo -n rollout-lab
```

Kỳ vọng khi pause hoạt động và không có tác nhân khác thay đổi Deployment:

- `spec.paused=true`.
- Deployment spec đã ghi image mới `nginx:1.28-alpine` cùng resources mới.
- Pod hiện có vẫn chạy template cũ `nginx:1.27-alpine` và ReplicaSet mới chưa bắt đầu rollout chỉ vì hai lần sửa này.

**Chỉ quan sát khi paused** chưa đủ kết luận ảnh hưởng của thay đổi khi resume. Cần kiểm tra lại ngay sau khi unpause.

### 7.4. Resume và theo dõi revision mới

Mở **Terminal A**:

```bash
kubectl get pods -n rollout-lab -l app=rollout-demo --watch -o wide
```

Trong **Terminal B**:

```bash
kubectl rollout resume deployment/rollout-demo -n rollout-lab
kubectl rollout status deployment/rollout-demo \
  -n rollout-lab --timeout=180s

kubectl get deployment,replicaset,pods -n rollout-lab -o wide
kubectl rollout history deployment/rollout-demo -n rollout-lab
```

Kiểm tra các Pod mới dùng image `nginx:1.28-alpine` và resources mới, Pod cũ giảm dần theo chiến lược cập nhật. Nếu pipeline CI/CD có nhiều deployment đồng thời, việc theo dõi revision cụ thể với `--revision=N` có thể giúp tránh kết luận nhầm khi một người khác tạo revision mới giữa chừng.

Ngắt watch bằng **Ctrl+C** sau khi xem xong. Không dựa vào số revision cứng: hãy đọc output thực tế vì môi trường có thể từng chạy Deployment này trước đó.

## 8. Thực hành B: tạo cập nhật lỗi và quay lui

Chỉ bắt đầu khi Deployment ở bài thực hành A đã hoàn tất revision dùng `nginx:1.28-alpine`. Bây giờ cố ý thay sang một tag không tồn tại để quan sát Deployment không thể đạt readiness:

```bash
kubectl set image deployment/rollout-demo \
  web=nginx:lesson-no-such-tag-999 -n rollout-lab

kubectl get pods -n rollout-lab -l app=rollout-demo -w
```

Quan sát một thời gian ngắn rồi nhấn **Ctrl+C**. Nếu image không có trong registry, Pod mới thường gặp `ErrImagePull` hoặc `ImagePullBackOff`. Pod cũ có thể vẫn available theo `maxUnavailable=0`, cho nên Service (nếu có) vẫn có backend nhưng bản mới **không triển khai xong**.

Trong terminal khác, kiểm tra:

```bash
kubectl rollout status deployment/rollout-demo \
  -n rollout-lab --timeout=45s

kubectl describe deployment rollout-demo -n rollout-lab
kubectl get pods -n rollout-lab -l app=rollout-demo -o wide
kubectl get events -n rollout-lab \
  --sort-by=.metadata.creationTimestamp
kubectl rollout history deployment/rollout-demo -n rollout-lab
```

Lệnh `rollout status` có thể trả **exit code khác 0** khi hết timeout vì revision mới chưa available. Nếu đợi lâu hơn mốc `progressDeadlineSeconds` và controller xác định không có tiến độ, Deployment có thể có `Progressing=False`, `reason=ProgressDeadlineExceeded`. **Kubernetes không tự rollback chỉ vì vượt deadline**; người vận hành hoặc hệ thống triển khai phải quyết định phản ứng tiếp theo.

### 8.1. Quay lui về revision gần nhất

```bash
kubectl rollout undo deployment/rollout-demo -n rollout-lab
kubectl rollout status deployment/rollout-demo \
  -n rollout-lab --timeout=180s

kubectl get deployment,replicaset,pods -n rollout-lab -o wide
kubectl rollout history deployment/rollout-demo -n rollout-lab
```

Nếu revision gần nhất là bản dùng `nginx:1.28-alpine` ở thực hành A, Deployment được hướng tới template đó. Sau khi controller reconcile, kiểm tra Pod đã thực sự trở về image và resources mong muốn; không suy ra thành công chỉ từ dòng `rolled back`.

Lưu ý riêng của lab: manifest `rollout-demo.yaml` trên đĩa vẫn chứa image gốc `nginx:1.27-alpine`. Nếu ngay sau khi undo bạn chạy lại `kubectl apply -f rollout-demo.yaml`, có thể tạo một lần rollout **khác** trở về image trong file. Đây là ví dụ trực quan rằng **source of truth cần được đồng bộ** với trạng thái mong muốn hiện tại.

### 8.2. Chọn revision có chủ đích

Nếu muốn quay về một revision cũ hơn, trước tiên xem lịch sử rồi chọn số revision thực tế:

```bash
kubectl rollout history deployment/rollout-demo -n rollout-lab
kubectl rollout history deployment/rollout-demo \
  -n rollout-lab --revision=1
```

Chỉ khi revision 1 còn tồn tại và là bản cần khôi phục, thực hiện:

```bash
kubectl rollout undo deployment/rollout-demo \
  -n rollout-lab --to-revision=1
kubectl rollout status deployment/rollout-demo \
  -n rollout-lab --timeout=180s
```

Không chạy `--to-revision=1` như một thói quen: revision 1 có thể là bản cũ không còn tương thích, không còn ReplicaSet hoặc image đã bị xóa khỏi registry.

## 9. Nếu Deployment bị kẹt giữa pause, resume và undo

### 9.1. Kiểm tra điều kiện và ReplicaSet trước khi hành động

```bash
kubectl get deployment rollout-demo -n rollout-lab -o yaml
kubectl describe deployment rollout-demo -n rollout-lab
kubectl get replicasets -n rollout-lab -l app=rollout-demo -o wide
kubectl get pods -n rollout-lab -l app=rollout-demo -o wide
kubectl get events -n rollout-lab \
  --sort-by=.metadata.creationTimestamp
```

Đặt câu hỏi:

1. `spec.paused` có phải `true` không?
2. `status.observedGeneration` đã theo kịp `metadata.generation` chưa?
3. Có bao nhiêu `updatedReplicas`, `readyReplicas` và `availableReplicas`?
4. ReplicaSet nào là template mới, template nào vẫn có Pod phục vụ?
5. Pod mới không Ready vì `ImagePullBackOff`, `CrashLoopBackOff`, readiness probe, scheduling, quota, CNI hay volume?
6. Có người/công cụ khác đang áp manifest hoặc thay `spec.replicas` liên tục không?

### 9.2. Các tình huống sai thường gặp

| Triệu chứng | Giả thuyết | Hướng xử lý |
| --- | --- | --- |
| Đã `set image` nhưng không có ReplicaSet mới | Deployment đang paused | Kiểm tra `spec.paused` và quyết định thời điểm resume |
| Resume rồi Pod vẫn không tạo được | Quota/capacity/taint/affinity hoặc template sai | Đọc Events, Deployment conditions và Pod describe |
| `rollout status` timeout nhưng `Available=True` | Pod cũ vẫn available, Pod mới không Ready | So updated/available replicas và status revision mới |
| `ProgressDeadlineExceeded` | Không có tiến độ đủ lâu theo `progressDeadlineSeconds` | Xử lý nguyên nhân, cân nhắc sửa template hoặc undo; không chờ tự rollback |
| `rollout undo` báo không thể khi paused | Chưa resume Deployment | Kiểm tra các sửa đổi đang chờ, sửa nếu cần rồi resume trước khi rollback |
| `rollout undo` báo không tìm thấy revision | ReplicaSet cũ bị xóa, lịch sử chưa có hoặc sai số revision | Xem `rollout history`, `revisionHistoryLimit` và Git/Helm history |
| Rollback xong nhưng app vẫn lỗi | Lỗi ở ConfigMap/Secret/DB/Service/network hoặc image cũ không tương thích | Khôi phục các thành phần phụ thuộc theo phương án riêng |
| Image lỗi xuất hiện lại sau undo | CI/CD, Helm hoặc GitOps reconcile bản spec lỗi | Sửa source of truth và phối hợp người quản lý pipeline |
| Rollout cứ dừng do không đủ chỗ | `maxSurge` cần capacity hoặc `maxUnavailable` quá chặt | Đánh giá Pod requests, quota, node capacity và trade-off downtime |
| HPA làm số replica thay đổi trong lúc pause | Pause không khóa scale | Kiểm tra HPA và chính sách autoscaling, đừng kết luận pause hỏng |

### 9.3. Phân biệt nguyên nhân từ rollout và nguyên nhân từ workload

Deployment controller điều chỉnh ReplicaSet; nó không kéo image và không tự chạy readiness probe. Nếu ReplicaSet mới đã tạo Pod:

- Pod chưa được gán node: xem `FailedScheduling`, resources, taints/tolerations, node selector và storage topology.
- Pod chờ image: xem Events của container, image/tag/digest, registry credentials, mạng node và rate limit.
- Pod `CrashLoopBackOff`: xem `kubectl logs`, exit code, command/args, liveness/startup probe và cấu hình.
- Pod `Running` nhưng chưa Ready: xem readiness probe, dependencies, port, policy và application logs.

Chỉ khi phân biệt đúng lớp gặp lỗi mới chọn được hành động sửa spec, bổ sung capacity hay rollback.

## 10. Xử lý production: rollback có kiểm soát

Một quy trình vận hành đáng tin cậy không nên chỉ là “nhìn thấy lỗi rồi bấm undo”:

1. **Định nghĩa tín hiệu dừng rollout:** lỗi HTTP, latency, SLO, readiness, crash count, số Pod unavailable, cảnh báo hạ tầng và phản hồi nghiệp vụ.
2. **Xác định revision đã phát hành và revision dự định khôi phục:** ghi image digest, chart/Git commit, các biến cấu hình và migration đã triển khai.
3. **Kiểm tra trạng thái Deployment và phụ thuộc:** Service, EndpointSlice, ConfigMap/Secret, network, storage, DB và HPA.
4. **Đánh giá an toàn dữ liệu:** đã có migration/ghi dữ liệu không tương thích chưa, phiên bản cũ còn dùng được không? Nếu không, chọn roll-forward hoặc biện pháp phục hồi khác.
5. **Thực hiện rollback theo một nguồn điều khiển rõ ràng:** qua GitOps/Helm hoặc `kubectl rollout undo` theo runbook; tránh nhiều người cùng sửa spec.
6. **Chờ controller cập nhật:** dùng `kubectl rollout status` với timeout hữu hạn, theo dõi Pod revision và condition thực tế.
7. **Kiểm thử end-to-end:** kiểm tra luồng Service/Ingress/Gateway, database, message processing và dashboard SLO; rollout complete không bảo đảm ứng dụng hoạt động đúng.
8. **Cập nhật source of truth:** nếu thao tác bằng `kubectl` khẩn cấp, đồng bộ manifest Git/Helm để không tái triển khai sự cố.
9. **Ghi nhận incident và phòng ngừa:** nguyên nhân gốc, tín hiệu phát hiện, kế hoạch canary/progressive delivery và chính sách retention.

Trong hệ thống quan trọng, có thể dùng chiến lược canary/blue-green hoặc progressive delivery controller chuyên dụng; `pause/resume/undo` của Deployment là công cụ nền tảng, **không tự mang tính năng phân tích lưu lượng theo phần trăm hay tự động rollback dựa trên SLO**.

### 10.1. Vì sao giữ revision history không phải backup?

`revisionHistoryLimit` giữ lại ReplicaSet theo chính sách của Deployment controller, thuận tiện cho quay lui Pod template. Nó **không sao lưu**:

- Nội dung Secret/ConfigMap ở thời điểm trước đó.
- Dữ liệu và schema database, PVC/PV, volume application.
- Gateway/Ingress/Service, NetworkPolicy hoặc tài nguyên cluster khác.
- Mọi revision vô thời hạn, đặc biệt sau khi lịch sử được dọn.

Với production, cần lịch sử Git/Helm, image registry có chính sách giữ digest, backup dữ liệu và diễn tập khôi phục độc lập với lệnh `kubectl rollout undo`.

### 10.2. Hệ thống khai báo trạng thái mong muốn

Khi dùng GitOps, sửa tay `spec.template`/undo trực tiếp trong cluster có thể bị reconciler ghi đè. Một cách tổ chức:

- **Bình thường:** thay manifest trong Git, chạy review, pipeline triển khai, theo dõi rollout.
- **Sự cố khẩn cấp:** thực hiện thao tác được runbook cho phép, lưu thời điểm/revision, hạn chế concurrent writers, xác nhận dịch vụ hồi phục.
- **Sau khẩn cấp:** cập nhật commit/charts/source of truth theo trạng thái ổn định và rà soát vì sao quá trình kiểm thử trước triển khai không phát hiện lỗi.

Nếu có HPA, phân biệt thay đổi replica do HPA với thay đổi template do rollout; nếu có controller khác tự chỉnh image/annotations, xác định thứ tự sở hữu field và cách đồng bộ chính sách.

## 11. Dọn tài nguyên lab

Các lệnh dưới đây chỉ hợp lệ khi namespace `rollout-lab` **do chính bạn tạo riêng** và không chứa tài nguyên cần giữ:

```bash
kubectl delete -f rollout-demo.yaml
kubectl delete namespace rollout-lab
```

Lệnh `kubectl delete -f` xóa resource có tên/kind/namespace trong manifest, **không** quay về image phiên bản cũ. Lệnh xóa namespace có thể xóa toàn bộ tài nguyên namespaced trong đó. Nếu namespace được dùng chung, chỉ xóa đúng Deployment lab và bỏ lệnh xóa namespace.

## 12. Checklist trước khi pause/resume/undo

- [ ] Đang dùng đúng kubeconfig context và namespace, đúng Deployment không thuộc workload người khác.
- [ ] Hiểu Pod template hiện tại, revision đang serving và source of truth (Git/Helm/CI/CD).
- [ ] Xác định mục đích: **gom thay đổi** (pause), **triển khai thay đổi đã gom** (resume) hay **quay về Pod template trước** (undo).
- [ ] Nếu paused, xác nhận tất cả thay đổi chờ triển khai hợp lệ trước khi resume.
- [ ] Đã đánh giá requests/limits, maxSurge/maxUnavailable, node capacity, quota và readiness.
- [ ] Đã xem `rollout history`, `revisionHistoryLimit` và image digest của revision cần khôi phục.
- [ ] Nếu có database migration hoặc thay ConfigMap/Secret/Service, đã có kế hoạch khôi phục riêng.
- [ ] Có timeout, người chịu trách nhiệm quan sát `rollout status`, Events và chỉ số ứng dụng.
- [ ] Có smoke test và tiêu chí quyết định tiếp tục/rollback/roll-forward.
- [ ] Khi hoàn tất, đã đồng bộ source of truth để tránh lần reconcile tiếp theo tái phát lỗi.

## 13. Câu hỏi tự kiểm tra

1. Vì sao Deployment có thể chứa nhiều ReplicaSet nhưng chỉ một `spec.template` mong muốn hiện tại?
2. Khi thay image và requests trong lúc Deployment paused, Pod cũ có ngay lập tức bị thay không? Vì sao?
3. Pause có làm HPA ngừng scale, Service ngừng route hoặc kubelet ngừng restart container không?
4. Trường `spec.paused` và `status.observedGeneration` cho bạn những loại thông tin khác nhau như thế nào?
5. Nếu `Available=True` nhưng image mới gặp `ImagePullBackOff`, rollout có thực sự hoàn tất không? Dùng lệnh gì để xác nhận?
6. Khi `progressDeadlineSeconds` bị vượt, Kubernetes có tự chạy `rollout undo` không?
7. Vì sao `kubectl rollout undo` không khôi phục lại Secret, Service selector hoặc database schema cũ?
8. Nếu Deployment đang paused và muốn quay lại revision cũ, cần cân nhắc điều gì trước khi resume?
9. `kubectl rollout restart` khác `kubectl rollout undo` ở điểm nào?
10. Vì sao một rollback thành công trong Kubernetes API vẫn có thể bị GitOps áp lại image lỗi?

**Gợi ý:** (1) ReplicaSet cũ giữ lịch sử/Pod đang chuyển tiếp còn Deployment khai báo một template mới nhất; (2) không, pause giữ controller khỏi tạo rollout template mới; (3) không; (4) spec.paused là ý định ngừng rollout, observedGeneration cho biết controller đã quan sát generation nào; (5) không, kiểm tra `rollout status`, updated/ready replicas và Events; (6) không; (7) undo chỉ khôi phục Pod template từ revision; (8) resume có thể triển khai ngay thay đổi nháp, nên xem/sửa chúng trước; (9) restart tạo Pod mới bằng thay template, undo trở lại template đã ghi lịch sử; (10) nguồn khai báo ngoài cluster khác với live state, cần đồng bộ.

## Tổng kết

Trong Kubernetes, Deployment giữ trạng thái mong muốn của ứng dụng và điều khiển các ReplicaSet/Pod theo chiến lược rollout. **`kubectl rollout pause`** giúp tạm ngưng khởi tạo revision từ các sửa đổi Pod template, **`kubectl rollout resume`** cho phép controller xử lý template mới nhất và **`kubectl rollout undo`** khôi phục Pod template của revision trước nếu lịch sử còn được giữ.

Ba thao tác này không thay thế nhau: pause không phải freeze toàn cluster; resume không bảo đảm rollout thành công; undo không phục hồi dữ liệu hay mọi tài nguyên phụ thuộc. Để vận hành an toàn, hãy theo dõi **revision, điều kiện Deployment, trạng thái Pod/ReplicaSet và sức khỏe ứng dụng**, đặt timeout, hiểu giới hạn của `revisionHistoryLimit` và đồng bộ source of truth sau xử lý. Khi đó rollback trở thành một bước có kiểm soát trong quy trình triển khai và khắc phục sự cố, thay vì một lệnh thử vận may.
