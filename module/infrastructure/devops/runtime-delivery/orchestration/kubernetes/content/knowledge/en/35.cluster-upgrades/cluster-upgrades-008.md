# Đánh giá PDB, dung lượng dự phòng và nguy cơ gián đoạn khi luân chuyển node

## Mục tiêu

Trong chương **Nâng cấp cụm**, một đợt nâng cấp Kubernetes không chỉ là thay phiên bản kubelet hoặc thay Node image. Quy trình luân chuyển node (*node rotation*) còn phải bảo đảm các Pod quan trọng tiếp tục phục vụ khi Node cũ được cordon, drain và thay thế. Nếu PodDisruptionBudget (PDB) quá chặt, tác vụ drain có thể bị chặn; nếu PDB quá lỏng, có thể mất quá nhiều replica cùng lúc. Ngay cả khi PDB cho phép eviction, Pod thay thế vẫn có thể `Pending` vì thiếu tài nguyên, ràng buộc zone, volume hoặc quota.

Bài học này kết hợp ba lớp ra quyết định:

1. **Ngân sách gián đoạn:** hiện còn bao nhiêu Pod khỏe và được phép gián đoạn tự nguyện?
2. **Dung lượng dự phòng:** sau khi bỏ một Node khỏi lịch scheduling, còn nơi nào **thực sự** chạy được Pod thay thế?
3. **An toàn dịch vụ:** số replica còn lại, readiness, dữ liệu và đường đi traffic có đáp ứng SLO/RTO trong suốt quá trình không?

Sau bài, bạn có thể đọc và tính PDB, kiểm tra `disruptionsAllowed`, đánh giá resource requests/allocatable, phát hiện rủi ro StatefulSet/PVC/topology, thiết kế trình tự cordon–drain–replace–verify, đồng thời xác minh ứng dụng Kubernetes hội tụ về trạng thái mong muốn một cách an toàn.

## 1. Node rotation làm gián đoạn workload ở những đâu?

Một chu kỳ thay Node thông thường gồm:

```mermaid
flowchart LR
    A["Kiểm tra PDB, capacity,<br/>zone, storage, SLO"] --> B["Chuẩn bị Node mới<br/>hoặc capacity dự phòng"]
    B --> C["Cordon Node cũ<br/>ngăn Pod mới được schedule"]
    C --> D["Drain bằng Eviction API<br/>khi được phép"]
    D --> E["Controller tạo Pod thay thế<br/>Scheduler chọn Node"]
    E --> F["Pull image / mount / init / probes"]
    F --> G["Pod Ready, EndpointSlice và<br/>traffic được xác minh"]
    G --> H["Thay / loại Node cũ<br/>chuyển sang Node tiếp theo"]
```

Đây là **trình tự thiết kế**, không có nghĩa mọi nền tảng nâng cấp node tự động thực hiện đúng từng bước. Managed node group, autoscaler và công cụ bảo trì có thể có phương pháp thay Node khác nhau; phải xác nhận chúng có sử dụng **Eviction API và tôn trọng PDB** hay không.

### Cordon và drain khác nhau

| Thao tác | Tác dụng | Không bảo đảm |
| --- | --- | --- |
| `kubectl cordon <node>` | Đặt `spec.unschedulable=true`, hạn chế scheduler đặt Pod mới lên Node | Không di chuyển Pod đang chạy; không bổ sung capacity |
| `kubectl drain <node>` | Cordon rồi tìm cách evict/delete các Pod phù hợp trên Node; theo mặc định ưu tiên Eviction API khi hỗ trợ | Không bảo đảm Pod thay thế đã Ready; có thể bị PDB chặn, timeout hoặc gặp ràng buộc lưu trữ |
| `kubectl uncordon <node>` | Cho phép scheduler thông thường đặt Pod mới trở lại | Không làm Pod tự động chuyển về Node đó, không khắc phục lỗi kubelet |
| Xóa/thu hồi Node khỏi hạ tầng | Loại bỏ tài nguyên máy/VM | Có thể gây mất dữ liệu, gián đoạn hoặc rủi ro split-brain nếu còn Pod stateful chưa được xử lý |

**Drain thành công không đồng nghĩa dịch vụ còn khả dụng.** Trong một workload nhiều replica, Kubernetes có thể evict Pod rồi controller tạo Pod thay thế; nhưng ứng dụng chỉ khôi phục công suất phục vụ khi Pod mới **Ready** và hệ thống routing đã hội tụ.

Ngược lại, một Node `Ready=True` vẫn có thể không nhận Pod mới nếu đã `SchedulingDisabled`, thiếu CPU/memory requests khả dụng, bị taint `NoSchedule` hoặc không khớp node affinity.

## 2. PodDisruptionBudget bảo vệ điều gì?

**PDB** là đối tượng API `policy/v1` mô tả mức gián đoạn **tự nguyện** mà một nhóm Pod có thể chịu. Eviction API kiểm tra ngân sách này trước khi chấp nhận một số yêu cầu đuổi Pod như `kubectl drain`.

Ví dụ Deployment có 5 replica được chọn bởi `app=checkout-api`:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: checkout-api-pdb
  namespace: shop
spec:
  minAvailable: 4
  selector:
    matchLabels:
      app: checkout-api
```

Khi cả 5 Pod đang khỏe và được tính vào PDB, ngân sách lý thuyết cho phép **1 Pod bị gián đoạn tự nguyện tại một thời điểm**. Nếu 1 Pod đã chưa Ready, thường không còn ngân sách cho eviction Pod khỏe tiếp theo.

`minAvailable` và `maxUnavailable` là hai cách khai báo thay thế nhau; **không khai báo cả hai trong cùng một PDB**.

### Hai cách biểu diễn ngân sách

| Trường | Ý nghĩa | Ví dụ với 5 replica |
| --- | --- | --- |
| `minAvailable: 4` | Yêu cầu ít nhất 4 Pod khỏe | Ban đầu 5 khỏe → cho phép gián đoạn 1 |
| `maxUnavailable: 1` | Cho phép tối đa 1 Pod không sẵn sàng theo ngân sách | Ban đầu 5 khỏe → cho phép gián đoạn 1 |
| `minAvailable: "70%"` | Yêu cầu tỷ lệ tối thiểu Pod khỏe; số Pod làm tròn lên | 70% × 5 = 3,5 → cần 4; cho phép 1 |
| `maxUnavailable: "30%"` | Số Pod được phép không sẵn sàng; tỷ lệ làm tròn lên | 30% × 5 = 1,5 → cho phép 2 |

Với phần trăm, số Pod tính toán theo quy tắc làm tròn của Kubernetes. Ví dụ trên cho thấy `minAvailable: "70%"` và `maxUnavailable: "30%"` **không nhất thiết tương đương tuyệt đối** vì cùng làm tròn lên ở các phía khác nhau.

`maxUnavailable` có ý nghĩa rõ ràng khi các Pod được chọn thuộc **cùng một controller có trường replica** thích hợp. Với nhiều controller hoặc Pod độc lập, nên tránh giả định nó hoạt động như tổng ngân sách tùy ý; xác định thiết kế PDB phù hợp trước khi áp dụng.

### PDB không phải cơ chế chống mọi loại sự cố

| Loại gián đoạn | PDB có thể chặn? | Ghi chú |
| --- | --- | --- |
| `kubectl drain` dùng Eviction API | **Có**, nếu eviction khiến ngân sách bị vi phạm | Có thể đợi/retry đến khi budget được phục hồi |
| Bảo trì chủ động qua công cụ dùng Eviction API | **Có**, nếu công cụ tôn trọng PDB | Phải kiểm tra công cụ quản lý node |
| Node hoặc zone hỏng bất ngờ | **Không** | Không thể ngăn phần cứng/mạng hỏng |
| Pod bị node-pressure eviction | **Không** | Kubelet phản ứng để bảo vệ Node |
| Container bị `OOMKilled` | **Không** | Đây là sự kiện ở container/cgroup |
| Deployment rolling update | **Không trực tiếp** | Deployment controller quản lý bằng `maxSurge`/`maxUnavailable`, không dùng PDB làm rào cản tuyệt đối cho rollout |
| Xóa Pod trực tiếp, bỏ qua Eviction API | **Không** | Có thể làm mất khả dụng dù PDB tồn tại |

**Điểm mấu chốt:** PDB giúp **từ chối/hoãn những eviction tự nguyện đi qua Eviction API**, chứ không cấp thêm replica, thêm Node hoặc bảo vệ trước lỗi đột ngột.

## 3. Cách đọc trạng thái PDB trước và trong drain

Các trường quan trọng:

| Trường | Cách đọc |
| --- | --- |
| `.spec.selector` | Nhóm Pod được PDB bảo vệ trong namespace đó |
| `.status.expectedPods` | Số Pod mà controller liên quan được kỳ vọng có theo tính toán PDB |
| `.status.currentHealthy` | Số Pod được tính là khỏe (thường là Pod với `Ready=True`) |
| `.status.desiredHealthy` | Số Pod khỏe cần giữ theo ngân sách |
| `.status.disruptionsAllowed` | Số eviction tự nguyện mới có thể được chấp nhận theo trạng thái ngân sách hiện tại |
| `.status.disruptedPods` | Các Pod đã được chấp thuận gián đoạn và đang trong quá trình được ghi nhận/hoàn tất |
| `.status.observedGeneration` | Phiên bản cấu hình PDB mà controller đã quan sát |

Xem toàn bộ PDB:

```bash
kubectl get pdb -n shop
kubectl describe pdb checkout-api-pdb -n shop
kubectl get pdb checkout-api-pdb -n shop -o yaml
```

In nhanh số liệu:

```bash
kubectl get pdb checkout-api-pdb -n shop \
  -o jsonpath='{.status.expectedPods}{" expected; "}{.status.currentHealthy}{" healthy; "}{.status.desiredHealthy}{" required; "}{.status.disruptionsAllowed}{" allowed\n"}'

kubectl get pdb checkout-api-pdb -n shop \
  -o jsonpath='{.metadata.generation}{" desired generation / "}{.status.observedGeneration}{" observed generation\n"}'
```

Ví dụ giả định:

```text
NAME               MIN AVAILABLE   MAX UNAVAILABLE   ALLOWED DISRUPTIONS   AGE
checkout-api-pdb   4               N/A               1                     12d
```

**Không coi `disruptionsAllowed=1` là giấy phép đuổi mọi Pod.** Nó là ngân sách của PDB tại một thời điểm, có thể thay đổi khi Pod Ready đổi, replica thay đổi hoặc eviction khác được chấp thuận. Pod cần evict còn phải thỏa điều kiện của Eviction API/controller và các ràng buộc khác.

### Ba trạng thái thường gặp khi luân chuyển Node

Giả sử `expectedPods=5`, `desiredHealthy=4`:

| Tình trạng | `currentHealthy` | `disruptionsAllowed` dự kiến | Hệ quả |
| --- | ---: | ---: | --- |
| 5 Pod Ready, không có eviction đang chờ | 5 | 1 | Có thể thử một eviction phù hợp |
| 4 Pod Ready, 1 Pod không Ready | 4 | 0 | Eviction Pod khỏe tiếp theo thường bị PDB chặn |
| 3 Pod Ready | 3 | 0 | Hệ thống đã dưới mức tối thiểu; ưu tiên khôi phục readiness/capacity |

Trên cluster thực tế, `disruptedPods`, sự kiện đồng thời và trạng thái controller có thể ảnh hưởng tính toán. Dữ liệu trong bảng giả định **không có eviction đang chờ** và status đã hội tụ.

Khi PDB mới tạo/sửa, so `observedGeneration` với `metadata.generation`; trạng thái chưa bắt kịp có thể khiến ngân sách hiển thị chưa phản ánh cấu hình mới.

### Kiểm tra selector có khớp đúng Pod?

```bash
kubectl get pdb checkout-api-pdb -n shop \
  -o jsonpath='{.spec.selector}{"\n"}'

kubectl get pods -n shop -l app=checkout-api \
  --show-labels -o wide
```

Một PDB dùng selector sai có thể không bảo vệ đúng workload, còn selector quá rộng có thể gây tranh chấp hoặc bóp nghẹt eviction của các ứng dụng khác.

**Lưu ý về API `policy/v1`:** một `selector: {}` rỗng có ngữ nghĩa chọn **tất cả Pod trong namespace**; không dùng như “chưa chọn gì”. Không nên tạo nhiều PDB chồng lấn cùng chọn một Pod: eviction cho Pod được nhiều PDB bao phủ có thể bị từ chối.

## 4. PDB tương tác với readiness và Pod không khỏe

PDB dựa trên số Pod được xem là khỏe, nên readiness ảnh hưởng trực tiếp khả năng drain:

- **Readiness probe lỗi** làm Pod mất `Ready`; ngân sách PDB có thể giảm về 0.
- **Pod đang khởi động** nhưng chưa Ready không được tính như Pod khỏe.
- **Pod đang terminating** hoặc đã được ghi nhận eviction có thể khiến ngân sách hiện tại không đủ cho eviction tiếp theo.
- **Một replica đã bị mất do Node failure** có thể khiến bảo trì chủ động các Node còn lại bị chặn — đây là hành vi bảo vệ có chủ đích.

### `unhealthyPodEvictionPolicy`

Một vấn đề thực tế: có Pod đã `Ready=False` từ trước, PDB bảo vệ phần Pod khỏe, nhưng lệnh drain cũng cần dọn Pod không khỏe khỏi Node cũ. Với các phiên bản Kubernetes hỗ trợ, PDB có trường `spec.unhealthyPodEvictionPolicy`:

| Giá trị | Ý nghĩa vận hành |
| --- | --- |
| `IfHealthyBudget` (mặc định thường gặp) | Eviction Pod không khỏe có thể bị chặn nếu số Pod khỏe không đáp ứng ngân sách tương ứng |
| `AlwaysAllow` | Cho phép eviction Pod đang không khỏe, ngay cả khi ngân sách không đủ; **không nới ngân sách cho Pod khỏe** |

Ví dụ chỉ minh họa chính sách:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: checkout-api-pdb
  namespace: shop
spec:
  minAvailable: 4
  unhealthyPodEvictionPolicy: AlwaysAllow
  selector:
    matchLabels:
      app: checkout-api
```

Trường này không biến Pod lỗi thành khỏe và không giải quyết thiếu capacity. Kiểm tra hỗ trợ theo phiên bản cluster và tác động đến yêu cầu khả dụng trước khi thay đổi; một số cluster cũ hoặc cấu hình khác có thể không chấp nhận trường này.

Nếu Pod không Ready do database ngừng hoạt động trên diện rộng, thay đổi PDB để “cho drain đi tiếp” có thể khiến hệ thống đang suy giảm mất thêm replica. Ưu tiên **khôi phục sức khỏe workload** hoặc xử lý nguyên nhân của trạng thái thiếu Ready trước.

## 5. Dung lượng dự phòng: PDB cho phép chưa chắc schedule được

Khi Pod bị evict, controller có thể tạo Pod thay thế. Scheduler chỉ đặt được Pod nếu Node khác đáp ứng đồng thời:

- **CPU và memory requests** nằm trong `Allocatable` chưa bị đặt trước bởi các Pod khác.
- Ràng buộc `nodeSelector`, node affinity, taints/tolerations, topology spread và anti-affinity.
- **Số Pod tối đa trên Node**, IP cho Pod, quota namespace và giới hạn hạ tầng.
- Volume topology, PVC/PV, CSI attach/mount và quyền truy cập storage.
- Runtime, image pull, init container, readiness và các thành phần phụ thuộc.

Capacity cần được tính theo **requests của các Pod sẽ chuyển**, không chỉ theo metrics CPU/RAM đang tiêu thụ tức thời. `kubectl top nodes` có thể thấp trong khi Node không còn khả năng nhận thêm Pod theo requests.

### 5.1. Capacity và số Pod được phân bổ

```bash
kubectl get nodes -o wide
kubectl describe node <node-name>

# Các Pod đang được gán vào Node dự kiến bảo trì
kubectl get pods -A \
  --field-selector spec.nodeName=<node-name> -o wide

# Metrics chỉ có khi Metrics API/Metrics Server khả dụng
kubectl top nodes
kubectl top pods -A --containers
```

`kubectl describe node` hiển thị **Capacity**, **Allocatable** và mục **Allocated resources**. Mục cuối là tổng requests/limits mà scheduler cần xét, **không phải** số RAM/CPU đang dùng tại thời điểm đo.

Để lập dự toán cho một Node cần luân chuyển, tính tổng requests của các Pod cần di chuyển:

```text
CPU cần tái đặt      = tổng effective CPU requests của các Pod cần chuyển
Memory cần tái đặt   = tổng effective memory requests của các Pod cần chuyển
Pod slots cần thêm   = số Pod cần chạy trên các Node khác
```

Effective requests phải tính các quy tắc Kubernetes cho init container, sidecar và Pod-level resource (nếu cluster hỗ trợ); không nên chỉ cộng một container bất kỳ rồi cho là chính xác.

### 5.2. Ví dụ N+1 với requests

Giả sử ba Node cùng zone độc lập về máy chủ, mỗi Node có:

- `Allocatable: 4 CPU và 8 GiB RAM`.
- Tổng requests hiện được phân bổ trên mỗi Node: `3 CPU và 6 GiB RAM`.

Toàn nhóm có 12 CPU/24 GiB allocatable và đang được yêu cầu 9 CPU/18 GiB. Khi một Node bị luân chuyển, hai Node còn lại chỉ có **8 CPU và 16 GiB allocatable**. Dù PDB có thể cho phép eviction, **không thể đặt lại toàn bộ 9 CPU/18 GiB requests** trên hai Node còn lại. Kết quả có thể là Pod thay thế `Pending`.

| Chỉ số | Trước luân chuyển (3 Node) | Trong lúc mất 1 Node (2 Node) |
| --- | ---: | ---: |
| CPU allocatable | 12 CPU | 8 CPU |
| Memory allocatable | 24 GiB | 16 GiB |
| Tổng CPU requests của workload | 9 CPU | 9 CPU cần được phục vụ |
| Tổng memory requests | 18 GiB | 18 GiB cần được phục vụ |
| Đáp ứng đủ về tổng capacity? | Có | **Không** |

Điều này minh họa **N+1**: để chịu được mất một Node mà vẫn tái đặt toàn bộ workload, tài nguyên còn lại phải đủ. Nếu có Node mới sẵn sàng **trước khi drain**, trạng thái sẽ tốt hơn.

Ngay cả khi tổng CPU/RAM đủ, scheduling vẫn có thể thất bại do phân mảnh tài nguyên: ví dụ mỗi Node còn 1 CPU nhưng Pod thay thế yêu cầu 1,5 CPU; không thể ghép hai khoảng trống ở hai Node thành một nơi chạy cho Pod.

### 5.3. Dự phòng theo zone và topology

```bash
kubectl get nodes -L topology.kubernetes.io/zone
kubectl get pods -n shop -l app=checkout-api -o wide
kubectl get deployment checkout-api -n shop -o yaml
```

Hãy đối chiếu Pod → Node → zone:

- Replica có phân bố qua nhiều Node/zone hay dồn ở một miền lỗi?
- Có `topologySpreadConstraints` với `whenUnsatisfiable: DoNotSchedule` khiến Pod mới không thể schedule trong thời gian bảo trì?
- Pod anti-affinity yêu cầu một Pod mỗi Node nhưng Node dự phòng chưa có?
- Node pool có taints/labels khác nhau và Pod toleration/affinity có phù hợp?
- Một zone đang quá tải trong khi zone khác còn trống nhưng Pod không được phép chuyển sang?

Ví dụ topology spread cho ứng dụng stateless:

```yaml
spec:
  topologySpreadConstraints:
    - maxSkew: 1
      topologyKey: topology.kubernetes.io/zone
      whenUnsatisfiable: ScheduleAnyway
      labelSelector:
        matchLabels:
          app: checkout-api
```

`ScheduleAnyway` biến ràng buộc thành ưu tiên phân tán khi có thể, không bảo đảm số replica luôn cân bằng. `DoNotSchedule` có thể giữ Pod `Pending` nếu không đạt điều kiện, nhưng cũng có giá trị khi tổ chức bắt buộc duy trì miền lỗi. Chọn theo yêu cầu dịch vụ, không thay đổi topology cứng chỉ để drain nhanh.

### 5.4. Storage, Node cục bộ và stateful workload

Đối với StatefulSet, khả năng evict Pod rồi tạo lại ở Node khác phụ thuộc thêm vào:

- PVC/PV có `nodeAffinity` hoặc volume thuộc một zone cụ thể.
- CSI hỗ trợ detach/attach an toàn và khoảng thời gian chuyển quyền truy cập volume.
- Volume `ReadWriteOnce` và ứng dụng single-writer có cơ chế fencing để tránh hai writer.
- Local PersistentVolume có thể bị ràng buộc vào Node cũ, không thể chuyển dữ liệu như Pod stateless.
- `emptyDir` và local ephemeral storage mất khi Pod bị xóa/evict; ứng dụng có chấp nhận mất dữ liệu tạm không?
- StatefulSet Pod ordinal và update strategy có thể khiến Pod tiếp theo phải đợi Pod hiện tại Ready.

```bash
kubectl get statefulsets -n shop
kubectl get pvc -n shop
kubectl describe pvc <claim-name> -n shop

kubectl get pv <pv-name> -o yaml
kubectl get storageclasses
```

**Không ép xóa Pod stateful, xóa PVC hoặc dùng cờ bỏ qua cơ chế bảo vệ** để vượt qua một bước drain bị kẹt khi chưa xác nhận tính nhất quán dữ liệu và trạng thái Node/volume.

## 6. Đánh giá đồng thời PDB, rollout strategy và autoscaling

### 6.1. PDB và Deployment rolling update bảo vệ những thời điểm khác nhau

Deployment có `spec.strategy.rollingUpdate.maxSurge` và `maxUnavailable` để điều tiết **rollout**. PDB có `minAvailable` hoặc `maxUnavailable` để điều tiết **eviction tự nguyện**. Chúng cần được đánh giá **cùng nhau** khi luân chuyển Node trong lúc vừa nâng version ứng dụng.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: shop
spec:
  replicas: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 1
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      containers:
        - name: app
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: 80
            periodSeconds: 5
```

Với Deployment ví dụ trên:

- `maxSurge: 1` có thể cần **thêm capacity** để tạo một Pod ngoài 5 replica mong muốn trong lúc rollout.
- `maxUnavailable: 1` là giới hạn số Pod không khả dụng mà Deployment controller cho phép trong quá trình rollout theo chiến lược của nó.
- PDB `minAvailable: 4` có thể cho phép eviction một Pod Ready khi cả 5 healthy.
- Nhưng nếu rollout đã khiến 1 Pod chưa Ready, PDB có thể không còn ngân sách để drain; hoặc drain cùng lúc nhiều Node có thể tạo áp lực lớn lên scheduler.

Vì vậy, **không nên đồng thời nâng ứng dụng, thay Node và chạy thay đổi cấu hình lớn** nếu không có khả năng chịu lỗi được kiểm chứng và kế hoạch phối hợp.

### 6.2. HPA, Cluster Autoscaler và khả năng hội tụ

HPA có thể thay đổi số replica mong muốn khi metrics biến động:

```bash
kubectl get hpa -n shop
kubectl describe hpa <hpa-name> -n shop
```

PDB status có thể thay đổi theo số Pod kỳ vọng và tình trạng Ready. HPA scale down trong lúc Node rotation có thể làm giảm dự phòng thực tế; HPA scale up có thể tạo thêm Pod nhưng cũng cần Node capacity.

Cluster Autoscaler hoặc hệ thống provision Node có thể cung cấp capacity mới, nhưng không tức thời: tạo VM, khởi động kubelet, pull image, join cluster và đáp ứng topology đều mất thời gian. Khi dùng Node group của managed service, phải kiểm tra:

1. Có **surge capacity** khi nâng cấp không, và surge có ở đúng zone/Node pool?
2. Quota VM, subnet IP, giới hạn node count và loại instance có đủ không?
3. Công cụ node replacement tôn trọng PDB hay có thể force terminate khi timeout?
4. Auto scaler có đánh dấu Node cũ không thể nhận Pod mới và tính capacity thay thế đúng không?
5. Pod được tạo lại có thể mount volume, chạy init container và đạt readiness trong thời gian mục tiêu không?

### 6.3. Khi một replica không chịu được gián đoạn

Với Deployment **1 replica**:

- PDB `minAvailable: 1` thường đặt `disruptionsAllowed=0` khi chỉ có đúng 1 Pod Ready; drain bằng Eviction API bị chặn.
- PDB `maxUnavailable: 1` có thể cho phép eviction Pod duy nhất, dẫn tới **thời gian gián đoạn** trước khi Pod thay thế Ready.
- PDB `minAvailable: "100%"` có thể không cho phép eviction nếu chưa có Pod khỏe bổ sung theo cách PDB tính toán.

Không có một cài đặt PDB kỳ diệu bảo đảm một replica vừa có thể bị evict vừa giữ được zero downtime. Cần thêm replica hoặc cơ chế chuyển dịch/HA phù hợp với ứng dụng và storage, đồng thời có dung lượng để chúng chạy.

## 7. Runbook tiền kiểm trước một đợt luân chuyển Node

Phần này dùng lệnh **chỉ đọc**. Giả sử Namespace `shop`, Deployment `checkout-api`, PDB `checkout-api-pdb` và Node `worker-a` là dữ liệu minh họa. Đừng chạy trên đối tượng không tồn tại; thay bằng tài nguyên thực tế.

### Bước 1 — Xác nhận cluster, Node và phạm vi bảo trì

```bash
kubectl config current-context
kubectl cluster-info

kubectl get nodes -o wide
kubectl get nodes -L topology.kubernetes.io/zone

kubectl describe node worker-a
kubectl get pods -A \
  --field-selector spec.nodeName=worker-a -o wide
```

Ghi lại: Node pool, zone, điều kiện `Ready`, taints, labels, workload đang đặt trên Node, và Node đó có chứa thành phần hệ thống hoặc Pod stateful quan trọng không.

Phân biệt Pod do Deployment, DaemonSet, StatefulSet, Job, static Pod hoặc Pod độc lập quản lý. `kubectl drain` không xử lý DaemonSet Pod như Pod workload thông thường; một số loại Pod/volume có thể khiến drain dừng hoặc cần tùy chọn riêng.

### Bước 2 — Rà soát PDB trong các namespace bị ảnh hưởng

```bash
kubectl get pdb -A
kubectl get pdb -n shop
kubectl describe pdb checkout-api-pdb -n shop

kubectl get pdb checkout-api-pdb -n shop \
  -o jsonpath='{.status.currentHealthy}{" healthy / "}{.status.desiredHealthy}{" required; allowed="}{.status.disruptionsAllowed}{"\n"}'
```

Đối chiếu Pod trên Node cần drain với **selector thực** của PDB cùng namespace. Không mặc định PDB tên giống Deployment sẽ chọn đúng Pod.

Các câu hỏi cần trả lời:

- Có workload quan trọng nào **không có PDB**?
- Có PDB `disruptionsAllowed=0`? Vì sao — Pod chưa Ready, minAvailable quá cao hay chỉ có một replica?
- Có PDB chồng lấn cùng chọn một Pod?
- Có PDB `selector: {}` hoặc nhãn quá rộng?
- Pod không khỏe có khiến drain bị chặn và `unhealthyPodEvictionPolicy` có phù hợp không?
- Có đợt rollout, HPA scale hoặc bảo trì khác đang tiêu thụ ngân sách?

### Bước 3 — Kiểm tra khả dụng trước khi mất một Pod

```bash
kubectl get deployment checkout-api -n shop
kubectl describe deployment checkout-api -n shop
kubectl get pods -n shop -l app=checkout-api -o wide

kubectl get deployment checkout-api -n shop \
  -o jsonpath='{.spec.replicas}{" desired, "}{.status.readyReplicas}{" ready, "}{.status.availableReplicas}{" available\n"}'

kubectl get endpointslices -n shop \
  -l kubernetes.io/service-name=checkout-api
```

Hãy đọc selector từ Deployment/Service trước khi dùng `-l app=checkout-api`; đây chỉ là nhãn ví dụ. Nếu ứng dụng đang thiếu Ready replica, gián đoạn thêm có thể vượt giới hạn SLO dù ngân sách PDB trên giấy chưa bị vi phạm.

### Bước 4 — Kiểm tra Node allocatable, requests và topology

```bash
kubectl describe node worker-a

# Thực hiện tương tự với các Node có thể nhận Pod thay thế
kubectl describe node <candidate-node>

kubectl get nodes -L topology.kubernetes.io/zone
kubectl get pvc -n shop
```

Tổng hợp **requests cần tái đặt** và kiểm tra khả năng bin-packing trên **Node cụ thể**, không chỉ tổng capacity toàn cluster. Kiểm tra số Pod tối đa/Node, IP, taints, affinity và PV topology.

### Bước 5 — Xem khả năng bổ sung Node trước khi drain

Trước khi tự bắt đầu drain, xác nhận surge capacity thực sự đã Ready hoặc có thời gian cấp thêm Node đã được chứng minh trong quy trình. Một Node mới `Ready=True` nhưng thiếu CNI, image cache hoặc volume driver sẵn sàng vẫn có thể kéo dài startup.

Nếu quy trình bảo trì tự động do nền tảng kiểm soát, ghi nhận cấu hình node surge, batching, retry/timeout, và bảo đảm không có hai công cụ cùng đuổi Pod ngoài kế hoạch.

### Bước 6 — Định nghĩa tiêu chí cho phép tiếp tục

Ví dụ tiêu chí **GO**:

- Không có incident đang ảnh hưởng các workload quan trọng.
- PDB của các workload liên quan có ngân sách đủ cho **bước eviction dự kiến**, không phải toàn bộ kế hoạch trên lý thuyết.
- Từng Pod cần di chuyển có ít nhất một vị trí có thể schedule, tính cả volume/topology và số Pod slots.
- Số Pod còn lại đủ phục vụ tải trong thời gian chuyển đổi, kể cả burst và thời gian scale.
- Có monitoring, người giám sát và kế hoạch rollback/pause; kiểm thử client-endpoint đang đạt SLO.

Khi một trong các điều kiện không đạt, chuyển sang **NO-GO / hoãn bảo trì** để sửa nguyên nhân, tăng capacity hoặc duyệt phương án chấp nhận gián đoạn có kiểm soát.

## 8. Thao tác drain và các điểm cần dừng

Các lệnh dưới là **ví dụ thao tác có thay đổi cluster**, không phải nội dung yêu cầu bạn chạy trong bài lab. Chỉ thực hiện sau khi đã qua tiền kiểm, có quyền và theo runbook của tổ chức.

```bash
# 1. Cordon ngăn Pod mới được schedule
kubectl cordon worker-a

# 2. Drain với timeout có giới hạn sau khi đánh giá kỹ Pod và dữ liệu cục bộ
kubectl drain worker-a \
  --ignore-daemonsets \
  --timeout=10m

# 3. Quan sát Pod, PDB, Node và endpoint từ terminal khác
kubectl get pdb -n shop
kubectl get pods -n shop -l app=checkout-api -o wide
kubectl get endpointslices -n shop \
  -l kubernetes.io/service-name=checkout-api
```

`--ignore-daemonsets` giúp drain bỏ qua DaemonSet Pod theo ngữ nghĩa công cụ; nó **không xóa** các DaemonSet Pod thông thường. Nếu Pod dùng `emptyDir`, drain có thể dừng và yêu cầu đánh giá dữ liệu cục bộ. `--delete-emptydir-data` cho phép tiến hành dù dữ liệu `emptyDir` bị xóa; **chỉ dùng khi đã chấp nhận mất dữ liệu đó**.

**Không dùng các cờ sau như cách bỏ qua blocker mặc định:**

- `--disable-eviction`: chuyển sang xóa Pod không qua Eviction API, bỏ qua bảo vệ của PDB.
- `--force`: cho phép xử lý một số Pod không có controller được nhận diện; không đồng nghĩa an toàn.
- `--grace-period=0` hoặc force deletion: có thể làm ứng dụng không shutdown đúng cách, gây mất dữ liệu và rủi ro với StatefulSet.
- `--delete-emptydir-data`: có thể làm mất dữ liệu lưu trong volume `emptyDir`.

Nếu nhận `Cannot evict pod as it would violate the pod's disruption budget` hoặc lỗi Eviction API kiểu `429 Too Many Requests`, kiểm tra PDB và readiness **trước khi retry hoặc điều chỉnh cấu hình**. Không kết luận mọi 429 đều xuất phát từ PDB: API server cũng có cơ chế giới hạn lưu lượng.

### Kiểm tra từng Node, không tăng batch khi chưa chứng minh an toàn

Với workload `minAvailable: 4`, tổng 5 replica Ready, drain một Node chứa một Pod có thể được chấp thuận. Nếu Pod thay thế chưa Ready do thiếu capacity, `disruptionsAllowed` có thể về 0. Drain Node tiếp theo ngay lúc đó sẽ bị chặn, hoặc trở nên nguy hiểm nếu công cụ bỏ qua Eviction API.

Trình tự an toàn:

1. Một Node được cordon/drain.
2. Đợi Pod mới schedule, sẵn sàng và traffic đi qua endpoint khỏe.
3. Đọc lại PDB `disruptionsAllowed` và số replica `Ready/Available`.
4. Chỉ khi phục hồi đầy đủ mới tiếp tục Node tiếp theo.

Số Node được luân chuyển đồng thời phải được **tính theo các Pod thực nằm trên từng Node và PDB của tất cả workload liên quan**, không chọn một giá trị batch chung rồi áp dụng cho mọi ứng dụng.

## 9. Ba tình huống rủi ro khi nâng cấp Node

### Tình huống A — PDB chặn drain vì ứng dụng đang suy giảm

Deployment có 3 replica, PDB `minAvailable: 2`. Trước khi bảo trì, một Pod lỗi readiness do database chậm; chỉ còn 2 Pod Ready, nên budget cho eviction Pod khỏe có thể bằng 0.

Nếu cố drain Node chứa Pod Ready, công cụ có thể bị chặn. Điều cần làm là điều tra database/probe/ứng dụng, khôi phục đủ Pod Ready, sau đó đánh giá ngân sách lại. Không hạ `minAvailable` một cách tùy tiện khi dịch vụ đang suy giảm.

Nếu Node cần drain chứa chính Pod không Ready, có thể xem xét `unhealthyPodEvictionPolicy` khi cluster hỗ trợ, nhưng chỉ sau khi hiểu vì sao Pod không khỏe và không ảnh hưởng đến các Pod khỏe.

### Tình huống B — PDB cho phép nhưng không có Node để nhận Pod mới

Có 4 Pod Ready phân bố trên bốn Node; PDB `minAvailable: 3`. Drain Node đầu tiên được chấp thuận. Nhưng các Node khác đều đã gần đầy về CPU requests; Pod thay thế `Pending` với `FailedScheduling: Insufficient cpu`.

PDB không thể cung cấp CPU, nên cần chuẩn bị Node mới, mở rộng Node group, giảm ràng buộc phù hợp hoặc hoãn bảo trì. Nếu tiếp tục drain Node thứ hai bằng cách bỏ qua PDB, ứng dụng có thể mất thêm backend.

### Tình huống C — StatefulSet có PV gắn một zone

StatefulSet chạy database có 3 replica, phân bố trên zone A/B/C; mỗi ordinal có PVC riêng. Một Node zone A cần nâng cấp, nhưng PV của Pod tương ứng ràng buộc zone A và zone A hiện không còn Node khỏe với capacity đủ.

PDB có thể cho phép eviction, song Pod không thể schedule ở zone B/C với PVC cũ. Cần có capacity mới ở zone A hoặc quy trình dịch chuyển dữ liệu/khôi phục volume do ứng dụng và CSI hỗ trợ. Đừng sửa `nodeAffinity` của PV hoặc ép xóa Pod chỉ để thao tác tiến triển; rủi ro dữ liệu thường lớn hơn sự chậm trễ bảo trì.

## 10. Bài thực hành chỉ đọc: mô phỏng quyết định GO/NO-GO

Bài lab không cordon, drain hoặc xóa Node. Thực hiện trên cluster học tập hoặc môi trường được phép quan sát. Nếu cluster không có workload ví dụ, thay bằng tài nguyên thực tế được cấp quyền; **không tự tạo tài nguyên production** chỉ để làm bài.

### 10.1. Chụp dữ liệu điều tra

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get nodes -L topology.kubernetes.io/zone

kubectl get pdb -A
kubectl get deployments -n shop
kubectl get statefulsets -n shop

# Chọn Node đích của kế hoạch, chỉ đọc Pod đang đặt trên Node
kubectl get pods -A \
  --field-selector spec.nodeName=<node-name> -o wide

kubectl describe node <node-name>
```

Với mỗi workload có Pod trên Node dự kiến bảo trì:

```bash
kubectl describe pdb <pdb-name> -n <namespace>
kubectl get deployment <deployment-name> -n <namespace> -o yaml
kubectl get pods -n <namespace> -l app=<app-label> -o wide
```

Nếu PDB hoặc workload không tồn tại, ghi nhận rõ; không suy ra “an toàn” chỉ vì không có PDB.

### 10.2. Tính ngân sách cho một kịch bản mẫu

Giả định có hai Deployment khác nhau:

| Workload | Replica mong muốn | Ready hiện tại | PDB | Eviction budget ban đầu |
| --- | ---: | ---: | --- | ---: |
| `frontend` | 5 | 5 | `minAvailable: 4` | 1 |
| `checkout` | 3 | 2 | `minAvailable: 2` | 0 |

Node `worker-a` đang có một Pod frontend và một Pod checkout. Kết luận: **không nên tiến hành drain Node này như một bước thường lệ**, vì dù frontend có budget 1, checkout không có ngân sách evict Pod Ready. Cần xử lý Pod checkout không Ready hoặc thay đổi kế hoạch bảo trì có đánh giá riêng.

Nếu Pod checkout trên Node là Pod không khỏe, việc xử lý có thể còn phụ thuộc `unhealthyPodEvictionPolicy`. Bảng là dữ liệu giả định; phải đối chiếu PDB status và selector thật trên cluster.

### 10.3. Mô phỏng thiếu capacity sau một Node rotation

Giả sử bốn Node thuộc một nhóm có `Allocatable` mỗi Node là 4 CPU và 8 GiB RAM. Tổng requests đang phân bổ là 12 CPU và 24 GiB. Nếu lấy một Node ra và **không có Node mới trước khi drain**, ba Node còn lại có đúng 12 CPU/24 GiB tổng allocatable. Trên giấy có vẻ vừa đủ, nhưng còn phải xét:

- Requests phân bố có thể không ghép được vào Node còn lại.
- Pod slots và IP addresses.
- DaemonSet/system workload mới khi Node thay thế xuất hiện.
- Taints/affinity/topology và PVC.
- Headroom thực tế để chịu burst, startup/rollout và hỏng thêm một Node.

Vì vậy, tổng tài nguyên vừa đủ **chưa phải GO**. Kiểm chứng khả năng schedule thực tế và mức an toàn vận hành.

### 10.4. Điền bảng quyết định

| Hạng mục | Kết quả đo | GO/NO-GO |
| --- | --- | --- |
| PDB của tất cả Pod liên quan | `currentHealthy`, `desiredHealthy`, `disruptionsAllowed` | Có đủ budget cho eviction dự kiến? |
| Controller/rollout | Ready/Available, `observedGeneration`, revision | Có đang suy giảm hoặc rollout song song? |
| Capacity | Requests cần tái đặt, Node allocatable/headroom | Có chỗ chạy Pod mới không? |
| Topology | Zone, labels, taints, affinity, spread | Scheduler có miền phù hợp không? |
| Storage | PVC/PV, zone, CSI, data safety | Có di chuyển và gắn volume an toàn không? |
| Node management | Surge, drain timeout, provider behavior | Công cụ có tôn trọng PDB và không force ngoài kế hoạch không? |
| Ứng dụng | Error rate, latency, synthetic check | Có chịu được mất một replica tạm thời không? |
| Khôi phục | Monitoring, owner trực, pause/rollback | Có dừng đợt luân chuyển nếu tình hình xấu đi không? |

**Tiêu chí bài tập đạt:** bạn nêu được ít nhất một blocker có bằng chứng và một hành động giảm rủi ro trước khi luân chuyển Node. Không cần tạo sự cố thật để chứng minh hiểu biết.

## 11. Xác minh sau mỗi Node và sau toàn bộ đợt nâng cấp

Sau mỗi bước, phải xác minh cả tầng Kubernetes và tầng ứng dụng:

```bash
kubectl get nodes -o wide
kubectl get pdb -A

kubectl get deployment checkout-api -n shop
kubectl get pods -n shop -l app=checkout-api -o wide

kubectl get endpointslices -n shop \
  -l kubernetes.io/service-name=checkout-api

kubectl get events -n shop --sort-by=.metadata.creationTimestamp
```

Checklist thực tế:

- Node mới đã `Ready=True`, phiên bản/kubelet/runtime phù hợp kế hoạch và Node labels/taints đúng.
- Các Pod quan trọng không bị kẹt `Pending`, `ContainerCreating`, `ImagePullBackOff` hoặc `CrashLoopBackOff`.
- PDB trở lại ngân sách mong đợi; `disruptionsAllowed` được cập nhật và không tồn tại eviction bị kẹt.
- Deployment/StatefulSet đã đạt trạng thái mong muốn; ReplicaSet/Pod mới `Ready` và `Available` theo ngữ nghĩa của controller.
- Service/EndpointSlice chỉ định backend sẵn sàng; kiểm thử client end-to-end và chỉ số lỗi/latency đạt mục tiêu.
- PVC/PV và dữ liệu stateful an toàn, không có lỗi attach/mount kéo dài.
- Node cũ chỉ bị kết thúc hoặc xóa khi quy trình thay thế đã xác nhận không còn workload cần bảo vệ và storage đã được xử lý.
- Nếu phát hiện suy giảm, **dừng luân chuyển Node tiếp theo**, điều tra và khôi phục trước khi tiếp tục.

Kết thúc toàn đợt, so trạng thái phiên bản Node/control plane theo kế hoạch nâng cấp, phân bố workload theo zone, capacity dự phòng và các PDB. Việc tất cả Node hiển thị `Ready` không tự chứng minh ứng dụng hoàn toàn không gián đoạn trong quá trình nâng cấp.

## 12. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Có PDB là drain chắc chắn thành công và không mất traffic” | PDB có thể chặn eviction, không tạo capacity hoặc bảo đảm ứng dụng phục vụ |
| “`disruptionsAllowed=1` nghĩa là có thể drain một Node bất kỳ” | Node có thể chứa nhiều Pod cùng/multiple PDB; phải xét từng Pod |
| “PDB bảo vệ Deployment rolling update” | Rollout dùng `maxSurge/maxUnavailable` riêng; PDB chủ yếu kiểm soát eviction tự nguyện |
| “PDB ngăn Node hoặc zone failure” | Không chống được gián đoạn không tự nguyện |
| “Không có PDB thì mọi thứ vẫn an toàn vì Deployment có replica” | Eviction có thể làm rớt nhiều Pod, readiness/capacity vẫn là rủi ro |
| “Tổng free CPU theo metrics đủ là schedule được” | Scheduler dựa vào requests/allocatable và các constraint; tài nguyên không cộng dồn giữa Node |
| “Chỉ cần Cluster Autoscaler thì luôn có Pod thay thế ngay” | Provision Node, IP, volume và startup có độ trễ/giới hạn |
| “Pod Ready=True trước drain nghĩa là sau drain sẽ Ready” | Pod mới còn phụ thuộc image, volume, config, probe và hạ tầng |
| “`maxUnavailable: 0` cho 1 replica vẫn drain zero downtime” | Không thể evict Pod khỏe duy nhất qua Eviction API nếu budget không cho phép |
| “`--disable-eviction` là cách xử lý PDB bị kẹt” | Cờ này bỏ qua rào bảo vệ PDB và có thể gây gián đoạn |
| “Drain xong có thể xóa ngay Node chứa database” | Cần kiểm tra trạng thái cũ, fencing, PVC, volume attachment và dữ liệu |
| “Nâng Node trước rồi thêm capacity sau” | Nếu workload không thể tái đặt, có thể suy giảm ngay trong giai đoạn chờ |

## 13. Ghi nhớ nhanh

| Câu hỏi vận hành | Nguồn kiểm tra |
| --- | --- |
| PDB cho phép bao nhiêu eviction? | `kubectl describe pdb <name> -n <ns>`, `.status.disruptionsAllowed` |
| Pod nào thuộc ngân sách? | `PDB.spec.selector` và labels/owner của Pod |
| Pod nào đang trên Node định drain? | `kubectl get pods -A --field-selector spec.nodeName=<node>` |
| Controller có đủ Pod Ready? | `kubectl get deployment/statefulset`, conditions, replica counts |
| Node khác có đủ chỗ nhận Pod? | `kubectl describe node`, requests/allocatable, Pod slots và IP |
| Pod mới có bị ràng buộc zone hoặc volume? | Affinity/spread, PVC/PV, StorageClass, CSI |
| Có rollout/HPA/maintenance song song? | `kubectl rollout status`, `kubectl get hpa`, lịch bảo trì |
| Đã sẵn sàng chuyển Node tiếp theo? | PDB budget phục hồi, Pod Ready, capacity, client synthetic checks |
| Nếu drain bị chặn? | Xem PDB/readiness/Event/capacity; **không bỏ qua Eviction API** nếu chưa đánh giá rủi ro |

Quy trình ra quyết định cốt lõi là **đánh giá ngân sách gián đoạn → kiểm tra Pod/Node thực tế → đảm bảo headroom và storage/topology → luân chuyển từng Node có giám sát → xác minh hội tụ trước khi tiếp tục**. PDB là công cụ quan trọng cho gián đoạn tự nguyện nhưng không thể thay thế thiết kế High Availability, dung lượng dự phòng và giám sát người dùng.

### Tài liệu Kubernetes chính thức

- [Configure a PodDisruptionBudget](https://kubernetes.io/docs/tasks/run-application/configure-pdb/)
- [Pod Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/)
- [Safely Drain a Node](https://kubernetes.io/docs/tasks/administer-cluster/safely-drain-node/)
- [`kubectl drain`](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_drain/)
- [Deployments — Rolling Update](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#rolling-update-deployment)
- [Pod Topology Spread Constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/)
- [Storage Classes](https://kubernetes.io/docs/concepts/storage/storage-classes/)
