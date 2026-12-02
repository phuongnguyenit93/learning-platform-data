# Mở rộng, thu nhỏ và quản lý vòng đời PVC theo chính sách

## Mục tiêu học tập

Trong module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, người học tìm hiểu cơ chế điều phối Kubernetes từ Pod, Deployment, Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; đồng thời thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload theo **trạng thái mong muốn** và nguyên tắc **vận hành an toàn**.

Ở chương **StatefulSet**, bài này tập trung vào tình huống rất dễ gây mất dữ liệu: **tăng hoặc giảm số replica của StatefulSet có volume riêng cho từng Pod**. Sau bài học, bạn có thể:

1. Giải thích vì sao StatefulSet duy trì tên Pod, ordinal và danh tính mạng ổn định khi scale.
2. Dự đoán thứ tự tạo/xóa Pod với `OrderedReady` và ảnh hưởng của `Parallel`.
3. Phân biệt vòng đời **Pod**, **PersistentVolumeClaim (PVC)**, **PersistentVolume (PV)** và dữ liệu trên storage backend.
4. Cấu hình `persistentVolumeClaimRetentionPolicy` bằng `whenScaled` và `whenDeleted`, hiểu rõ mặc định `Retain` và hệ quả khi chọn `Delete`.
5. Thực hành scale up/down, giữ và tái sử dụng PVC, đồng thời chẩn đoán các lỗi `Pending`, PVC không `Bound` hoặc Pod không `Ready`.
6. Lập checklist bảo vệ dữ liệu, backup, quorum và quyền thao tác trước một đợt thu nhỏ workload stateful.

> **Cảnh báo quan trọng:** Scale down có thể chấm dứt tiến trình đang sở hữu dữ liệu; chính sách `Delete` có thể làm mất PVC và, tùy `reclaimPolicy` của PV/CSI, mất cả dữ liệu thật. Chỉ chạy lệnh có khả năng xóa storage trong **cluster lab với dữ liệu có thể bỏ**. `StatefulSet` không tự quản lý replication, leader election, backup hay nhất quán của database.

## 1. Vì sao StatefulSet khác Deployment khi scale?

`Deployment` thường quản lý các Pod tương đối thay thế được cho nhau thông qua ReplicaSet. `StatefulSet` quản lý trực tiếp một tập Pod có **danh tính ổn định**: mỗi Pod gắn với một **ordinal** (số thứ tự), tên cố định và, khi cấu hình `volumeClaimTemplates`, một PVC riêng.

Giả sử StatefulSet có tên `web`, trong namespace `stateful-lab` và số replica bằng 3, với ordinal bắt đầu từ 0:

| Ordinal | Tên Pod | Tên PVC từ template `data` | Danh tính DNS điển hình |
| --- | --- | --- | --- |
| 0 | `web-0` | `data-web-0` | `web-0.web-headless.stateful-lab.svc.cluster.local` |
| 1 | `web-1` | `data-web-1` | `web-1.web-headless.stateful-lab.svc.cluster.local` |
| 2 | `web-2` | `data-web-2` | `web-2.web-headless.stateful-lab.svc.cluster.local` |

Ví dụ này giả sử Service headless tên `web-headless`, tên miền cluster mặc định `cluster.local` và không thay đổi `spec.ordinals.start`. Kubernetes hỗ trợ cấu hình ordinal bắt đầu khác 0 trên những phiên bản có tính năng tương ứng; khi đó hãy tính dải ordinal thực tế thay vì luôn mặc định bắt đầu tại 0.

**Danh tính ổn định không có nghĩa một tiến trình hoặc địa chỉ IP không bao giờ thay đổi.** Pod `web-1` có thể bị tạo lại trên node khác và nhận Pod IP mới, nhưng vẫn mang tên `web-1` và có thể được gắn lại cùng PVC `data-web-1` nếu hạ tầng storage cho phép.

```mermaid
flowchart TB
    S["StatefulSet web: replicas=3"]
    H["Headless Service web-headless"]
    S --> P0["Pod web-0"]
    S --> P1["Pod web-1"]
    S --> P2["Pod web-2"]
    P0 --> C0["PVC data-web-0"]
    P1 --> C1["PVC data-web-1"]
    P2 --> C2["PVC data-web-2"]
    C0 --> V0["PV / backend volume 0"]
    C1 --> V1["PV / backend volume 1"]
    C2 --> V2["PV / backend volume 2"]
    H -.-> P0
    H -.-> P1
    H -.-> P2
```

StatefulSet controller tạo/duy trì Pod theo ordinal, **không tạo ReplicaSet** để giữ lịch sử như Deployment. Khi cần thay Pod theo một template mới, StatefulSet dùng `updateStrategy` riêng; chủ đề ở đây là scale và lưu trữ, nhưng rollout vẫn có thể tác động đến Pod và tính sẵn sàng.

## 2. Ba lớp vòng đời: Pod, PVC và PV

Trước khi đặt chính sách xóa, phải phân biệt đối tượng nào đang được quản lý:

- **Pod** chạy ứng dụng, có thể được thay thế khi scale, reschedule, rollout hoặc xảy ra lỗi. Khi Pod bị xóa, tiến trình và filesystem tạm của Pod không còn.
- **PVC** là yêu cầu sử dụng storage trong một namespace. StatefulSet có thể sinh PVC từ `volumeClaimTemplates` với tên gắn ordinal, ví dụ `data-web-2`.
- **PV** là tài nguyên cluster-scoped đại diện volume được cấp phát hoặc quản lý. PVC thường bind với một PV; hành vi với volume thật còn phụ thuộc `StorageClass`, CSI driver và `persistentVolumeReclaimPolicy`.

| Hành động | Pod | PVC từ volumeClaimTemplates (mặc định) | PV và dữ liệu thật |
| --- | --- | --- | --- |
| Xóa một Pod rồi controller tạo lại | Pod mới có cùng tên/ordinal | Thường **giữ nguyên và tái sử dụng** | Giữ theo PVC/PV hiện hữu |
| Scale từ 3 xuống 1 | `web-2` rồi `web-1` bị chấm dứt theo chính sách quản lý Pod | **Retain** theo mặc định | Không tự xóa chỉ vì Pod giảm |
| Scale từ 1 trở lại 3 | `web-1`, `web-2` được tạo lại | PVC cũ có thể được gắn lại | Dữ liệu cũ có thể xuất hiện trở lại |
| Xóa object StatefulSet | Pod được xử lý theo propagation policy | **Retain** theo mặc định | Không tự mất chỉ vì StatefulSet biến mất |
| Xóa **PVC** | Pod đang dùng volume có thể bị ảnh hưởng | Claim bị xóa theo quy trình API/GC | `Retain` hoặc `Delete` của PV và CSI quyết định bước tiếp theo |

**Điểm cốt lõi:** “Pod đã biến mất” khác hoàn toàn “PVC đã bị xóa”, và “PVC đã bị xóa” cũng khác “dữ liệu trên backend đã bị xóa vật lý”.

### 2.1. volumeClaimTemplates hoạt động như thế nào?

Trong `StatefulSet.spec.volumeClaimTemplates`, mỗi entry định nghĩa mẫu PVC. Controller tạo một PVC cho **mỗi ordinal** ứng với mỗi template. Tên PVC được xây từ:

```text
<volumeClaimTemplate.metadata.name>-<statefulSet.metadata.name>-<ordinal>

data-web-0
data-web-1
data-web-2
```

Khác với `spec.volumes[].persistentVolumeClaim.claimName` trỏ đến một PVC có sẵn theo tên, `volumeClaimTemplates` được thiết kế tạo claim riêng cho từng ordinal. Nếu ứng dụng cần dữ liệu độc lập ở mỗi replica, đây là cơ chế thường gặp.

Ví dụ phần cấu hình:

```yaml
spec:
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes:
          - ReadWriteOnce
        resources:
          requests:
            storage: 1Gi
```

Nếu không khai báo `storageClassName`, PVC thường dùng **StorageClass mặc định** của cluster khi phù hợp. Cluster lab phải có provisioner/StorageClass thích hợp; nếu không, claim có thể `Pending`. `ReadWriteOnce` cho phép gắn volume đọc/ghi bởi một node tại một thời điểm theo ngữ nghĩa access mode, **không đồng nghĩa chỉ có một Pod có thể truy cập volume trong mọi hoàn cảnh**. Khi cần hạn chế gắn chỉ một Pod và CSI hỗ trợ, đánh giá `ReadWriteOncePod` cùng các yêu cầu tương thích.

### 2.2. Headless Service và địa chỉ mạng

StatefulSet dùng `spec.serviceName` để gắn với một Service thường được khai báo **headless**:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: web-headless
spec:
  clusterIP: None
  selector:
    app: web-stateful
  ports:
    - name: http
      port: 80
      targetPort: 80
```

Headless Service cung cấp cơ chế DNS cho những Pod có tên ổn định, nhưng không tự biến các container thành một cluster database nhất quán. Theo cấu hình mặc định, DNS endpoint có thể chịu ảnh hưởng của trạng thái readiness; khi ứng dụng cần peer discovery **trước khi Ready**, cần tìm hiểu `publishNotReadyAddresses` và các rủi ro của việc công bố endpoint chưa sẵn sàng. Tên miền `cluster.local` có thể khác ở cluster tùy chỉnh.

## 3. Scale up: ordinal, thứ tự và readiness

Ví dụ `web` có 1 replica (`web-0`) và được scale lên 3:

```bash
kubectl scale statefulset/web -n stateful-lab --replicas=3
```

Với `podManagementPolicy: OrderedReady` (mặc định), StatefulSet thường:

1. Đảm bảo `web-0` đang tồn tại và đạt điều kiện cần của controller.
2. Tạo `web-1`, chờ Pod này ở trạng thái `Running` và `Ready` theo ngữ nghĩa quản lý Pod.
3. Sau đó tạo `web-2` và chờ tương tự.

```text
Thời gian  ─────────────────────────────────────────────────>

web-0  [Running + Ready]────────────────────────────────────>
web-1                  [Create → Starting → Ready]───────────>
web-2                                             [Create → Ready]──>
```

Với thứ tự này, nếu `web-1` kẹt vì PVC chưa Bound, image lỗi hoặc readiness probe thất bại, `web-2` có thể **chưa được tạo**. Đó có thể là hệ quả của `OrderedReady` chứ không phải scheduler tự bỏ qua Pod.

### 3.1. `podManagementPolicy: Parallel` có nghĩa gì?

Khi cấu hình:

```yaml
spec:
  podManagementPolicy: Parallel
```

Controller được phép tạo/xóa nhiều Pod khi scale mà **không cần chờ** từng Pod trước đạt Running/Ready. Điều này có thể giảm thời gian scale cho ứng dụng mà các replica không có phụ thuộc startup tuần tự.

Tuy nhiên:

- `Parallel` không đảm bảo mọi Pod sẵn sàng cùng lúc, cũng không tự xử lý volume attach hay ràng buộc storage topology.
- Nó thay đổi **ngữ nghĩa thứ tự trong quản lý Pod khi scale**, không phải lời hứa mọi hành vi rolling update đều trở nên song song theo cùng cách.
- Không chọn `Parallel` chỉ để “chữa” lỗi readiness. Nếu replica có phụ thuộc thứ tự hoặc leader/follower, thay đổi này có thể làm tình huống phức tạp hơn.
- `podManagementPolicy` là quyết định tạo StatefulSet cần được thiết kế trước; không nên giả định có thể sửa tùy ý trên một object đang chạy.

## 4. Scale down: Pod nào biến mất và dữ liệu nằm ở đâu?

Giả sử StatefulSet `web` có 3 replica với dải ordinal `0,1,2`; lệnh:

```bash
kubectl scale statefulset/web -n stateful-lab --replicas=1
```

khi dùng `OrderedReady`, controller giảm từ ordinal cao xuống thấp: **`web-2`, rồi `web-1`**. `web-0` vẫn là replica được giữ lại. Trước khi Pod biến mất, container được cho cơ hội thực hiện quy trình termination có kiểm soát theo `terminationGracePeriodSeconds` và các hook/tín hiệu liên quan.

**Không mặc định đây là thao tác dữ liệu an toàn.** Một database ở `web-2` có thể đang là leader hoặc giữ partition/chunk dữ liệu chưa được nhân bản đầy đủ. Kubernetes không tự chuyển shard, đồng bộ transaction, cân bằng replica hay bảo đảm quorum.

### 4.1. Với chính sách mặc định `Retain`

Khi scale 3 xuống 1, thông thường các PVC `data-web-1` và `data-web-2` **vẫn tồn tại**:

```bash
kubectl get pods -n stateful-lab -l app=web-stateful
kubectl get pvc -n stateful-lab
```

Lúc này một claim có thể đang `Bound` dù không có Pod sử dụng. Nếu scale lên lại 3, controller sẽ **tái sử dụng PVC cùng tên** khi claim còn phù hợp, thay vì coi các ordinal ấy là kho dữ liệu hoàn toàn mới.

**Lợi ích:** giảm nguy cơ mất dữ liệu chỉ do điều chỉnh số replica. **Đổi lại:** storage có thể tiếp tục phát sinh chi phí sau khi đã scale down, và dữ liệu cũ có thể không tương thích với phiên bản ứng dụng mới hoặc topology dữ liệu mới.

### 4.2. Đừng nhầm scale với xóa PVC

`kubectl scale` sửa `.spec.replicas`. Nó **không phải** `kubectl delete pvc`. Việc claim bị xóa hay được giữ phụ thuộc vào chính sách retention của StatefulSet, owner references, controller và garbage collection; việc volume bên dưới bị xóa hay giữ lại còn do PV/CSI quyết định.

Vì vậy, trước khi scale down cần quyết định **số Pod**, **PVC nào còn cần giữ**, **khả năng rollback bằng cách scale up**, **backup**, và **chi phí storage** như những quyết định riêng.

## 5. Chính sách vòng đời PVC: `whenScaled` và `whenDeleted`

Kubernetes hỗ trợ trường:

```yaml
spec:
  persistentVolumeClaimRetentionPolicy:
    whenDeleted: Retain
    whenScaled: Retain
```

Chính sách này áp dụng cho **PVC sinh từ `volumeClaimTemplates` của StatefulSet**. Trên các phiên bản Kubernetes hỗ trợ tính năng này (đã ổn định từ Kubernetes v1.32), hai trường có thể dùng giá trị **`Retain`** hoặc **`Delete`**. Nếu không đặt, hành vi mặc định là **`Retain`**.

### 5.1. Ý nghĩa từng trường

- **`whenScaled`:** chính sách với PVC của những ordinal bị loại khỏi dải replica khi **scale down** StatefulSet.
  - `Retain`: giữ các PVC đó cho mục đích scale up hoặc phục hồi.
  - `Delete`: Kubernetes đặt các quan hệ owner reference/garbage collection thích hợp để các PVC của Pod bị giảm replica được xóa **sau khi Pod tương ứng chấm dứt** theo quy trình.
- **`whenDeleted`:** chính sách khi **đối tượng StatefulSet bị xóa**.
  - `Retain`: giữ PVC từ `volumeClaimTemplates` để có thể phục hồi/tiếp tục quản lý thủ công.
  - `Delete`: cho phép Kubernetes xóa các PVC do StatefulSet tạo khi StatefulSet bị xóa theo cơ chế owner reference/garbage collection.

| `whenScaled` | `whenDeleted` | Scale 3 → 1 | Xóa StatefulSet |
| --- | --- | --- | --- |
| `Retain` | `Retain` | Giữ PVC của `web-1`/`web-2` | Giữ PVC còn tồn tại |
| `Delete` | `Retain` | Xóa PVC của những ordinal bị giảm theo quy trình | Giữ PVC còn lại khi xóa StatefulSet |
| `Retain` | `Delete` | Giữ PVC của ordinal bị giảm | Xóa PVC thuộc phạm vi chính sách khi StatefulSet bị xóa |
| `Delete` | `Delete` | Xóa PVC của ordinal bị giảm | Xóa PVC còn lại khi StatefulSet bị xóa |

**Đây là chính sách về tài nguyên PVC**, không phải một chính sách trực tiếp bảo đảm dữ liệu sẽ được xóa khỏi thiết bị hay bảo đảm khôi phục được. PVC do người vận hành tạo thủ công và các PVC nằm ngoài `volumeClaimTemplates` không đương nhiên chịu cùng chính sách.

### 5.2. Controller và ownerReferences

StatefulSet controller dùng `metadata.ownerReferences` trên PVC để biểu diễn vòng đời theo chính sách. Ví dụ với `whenScaled: Delete`, controller điều chỉnh ownership của PVC tương ứng với Pod ordinal sắp bị loại trước khi Pod bị chấm dứt; garbage collector có thể xóa PVC sau khi đối tượng chủ sở hữu phù hợp biến mất.

Điều này có những hệ quả vận hành:

1. **Xóa diễn ra bất đồng bộ.** Không nên giả định ngay sau khi `kubectl scale` trả về thì PVC/PV đã biến mất.
2. **Không force-delete Pod đang sử dụng volume** chỉ để làm nhanh quá trình scale; có thể gây rủi ro với dữ liệu, attach/detach hoặc quyền sở hữu.
3. Nếu controller, garbage collector hoặc node đang lỗi, thứ tự thực tế có thể chậm hoặc cần người vận hành kiểm tra.
4. Trước khi thay policy từ Retain sang Delete trên hệ thống đang có PVC, hãy đọc tài liệu theo đúng phiên bản và quan sát owner references; thay đổi có thể dẫn đến việc các PVC đáp ứng điều kiện chính sách bị đưa vào quá trình xóa.

Kiểm tra chính sách và owner references:

```bash
kubectl get statefulset web -n stateful-lab \
  -o jsonpath='{.spec.persistentVolumeClaimRetentionPolicy}{"\n"}'

kubectl get pvc data-web-1 -n stateful-lab -o yaml
kubectl describe statefulset web -n stateful-lab
```

### 5.3. `whenDeleted: Delete` khác xóa namespace

Khi xóa **object StatefulSet**, `whenDeleted` quyết định chính sách retention của PVC từ template. Nhưng nếu bạn **xóa cả namespace**, Kubernetes cũng sẽ xóa mọi PVC namespaced trong đó, **kể cả khi StatefulSet đặt `Retain`**. Do vậy:

- `kubectl delete statefulset web -n stateful-lab` và
- `kubectl delete namespace stateful-lab`

không tương đương về bảo vệ dữ liệu. **Không xem `whenDeleted: Retain` là hàng rào chống lại thao tác xóa namespace.**

## 6. PV reclaimPolicy: lớp thứ hai quyết định dữ liệu backend

PV có trường `spec.persistentVolumeReclaimPolicy`, thường gặp:

| `reclaimPolicy` của PV | Khi PVC bị xóa, điều thường xảy ra | Trách nhiệm còn lại |
| --- | --- | --- |
| `Delete` | Kubernetes và provisioner/CSI thường yêu cầu xóa PV và volume trên backend theo khả năng của driver | Xác minh driver, snapshot/backup và thời điểm xóa thật |
| `Retain` | PV và volume bên dưới được giữ lại để quản trị/thu hồi thủ công | Xử lý PV `Released`, tham chiếu claim cũ, dữ liệu tồn dư và tái sử dụng an toàn |

Hai chính sách độc lập nhưng liên quan:

```text
StatefulSet whenScaled/whenDeleted
           |
           v
      Giữ hoặc xóa PVC
           |
           v
  PV reclaimPolicy: Retain / Delete
           |
           v
   Volume và dữ liệu trên storage backend
```

Ví dụ `whenScaled: Delete` kết hợp với PV `reclaimPolicy: Delete` có thể dẫn đến **xóa volume thật** khi scale xuống. Ngược lại, `whenScaled: Retain` giữ PVC nên `reclaimPolicy` chưa được kích hoạt chỉ do Pod giảm replica.

Kiểm tra chính sách bằng lệnh chỉ đọc:

```bash
kubectl get storageclass
kubectl get pvc -n stateful-lab -o wide
kubectl get pv
kubectl describe pvc data-web-0 -n stateful-lab
```

Đừng suy ra PV của một PVC chỉ bằng tên gần giống nhau: hãy xem `spec.volumeName` của PVC, `claimRef` của PV và `storageClassName`. Với CSI/backend ngoài cluster, cần kiểm tra log provisioner và hệ thống lưu trữ khi xác định volume thật còn hay đã bị xóa.

**Backup và snapshot là chủ đề riêng:** giữ PVC không thay thế backup; snapshot PV không mặc định bảo đảm nhất quán database nếu ứng dụng vẫn đang ghi. Với dữ liệu quan trọng cần thiết kế application-consistent backup, restore drill, mã hóa và mục tiêu RPO/RTO.

## 7. Thực hành: scale StatefulSet mà vẫn giữ dữ liệu

Bài lab minh họa **Retain** trước; phần `Delete` được tách thành thử nghiệm **tùy chọn có cảnh báo xóa dữ liệu**. Không chạy trên StatefulSet production. Các yêu cầu:

- Cluster lab có node `Ready`, DNS/CNI bình thường, namespace được phép tạo.
- Có **StorageClass mặc định hỗ trợ dynamic provisioning**, hoặc bạn chủ động thêm `storageClassName` phù hợp vào mẫu PVC.
- Có đủ dung lượng/capacity và quyền `get/list/watch/create/update/delete` với các tài nguyên lab.
- Image `nginx:1.27-alpine` và `busybox:1.36` phải truy cập được từ các node; các version ở đây chỉ là ví dụ cho lab.

### 7.1. Chuẩn bị namespace và kiểm tra storage

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get storageclass
kubectl create namespace stateful-lab
```

**Nếu namespace đã tồn tại với dữ liệu của người khác, hãy chọn tên lab khác và sửa đồng nhất trong toàn bộ ví dụ.** Nếu không có StorageClass phù hợp, không nên áp manifest rồi xóa PVC ngẫu nhiên để “chữa” lỗi Pending; hãy chuẩn bị hạ tầng storage đúng trước.

### 7.2. Tạo Headless Service và StatefulSet

Lưu thành `stateful-scale-demo.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: web-headless
  namespace: stateful-lab
spec:
  clusterIP: None
  selector:
    app: web-stateful
  ports:
    - name: http
      port: 80
      targetPort: 80
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: web
  namespace: stateful-lab
spec:
  serviceName: web-headless
  replicas: 2
  podManagementPolicy: OrderedReady
  persistentVolumeClaimRetentionPolicy:
    whenDeleted: Retain
    whenScaled: Retain
  selector:
    matchLabels:
      app: web-stateful
  template:
    metadata:
      labels:
        app: web-stateful
    spec:
      terminationGracePeriodSeconds: 30
      initContainers:
        - name: seed-content
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              if [ ! -f /data/index.html ]; then
                printf 'created-by=%s\n' "$HOSTNAME" > /data/index.html
              fi
          volumeMounts:
            - name: data
              mountPath: /data
      containers:
        - name: nginx
          image: nginx:1.27-alpine
          ports:
            - name: http
              containerPort: 80
          volumeMounts:
            - name: data
              mountPath: /usr/share/nginx/html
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
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes:
          - ReadWriteOnce
        resources:
          requests:
            storage: 1Gi
```

**Giải thích thiết kế:**

- Headless Service và `serviceName` cung cấp danh tính mạng ổn định cho `web-0`, `web-1`.
- Init container chỉ ghi file `index.html` **khi chưa có**, để lần tạo lại Pod không ghi đè dữ liệu đang được giữ trên PVC.
- `volumeClaimTemplates` tạo `data-web-0`, `data-web-1`, mỗi claim yêu cầu `1Gi`. Việc provision và giới hạn vật lý thuộc StorageClass/CSI.
- `whenDeleted: Retain` và `whenScaled: Retain` đặt chính sách giữ PVC tường minh để quan sát trong bài học.
- NGINX dùng volume để phục vụ HTTP; đây chỉ là **mẫu kiểm tra file persistence**, không phải cấu hình lưu trữ dữ liệu production.

### 7.3. Khởi tạo và quan sát

```bash
kubectl apply -f stateful-scale-demo.yaml

kubectl rollout status statefulset/web \
  -n stateful-lab --timeout=180s
kubectl get statefulset,pods -n stateful-lab -o wide
kubectl get pvc -n stateful-lab
kubectl get pv
```

Khi đủ hạ tầng, kỳ vọng hai Pod `web-0`/`web-1` Ready và hai PVC `data-web-0`/`data-web-1` Bound. Nếu PVC `Pending`, hãy kiểm tra StorageClass, volume binding mode, provisioner và node topology trước khi thực hiện bước kế tiếp.

Kiểm tra nội dung file:

```bash
kubectl exec -n stateful-lab web-0 -c nginx -- \
  cat /usr/share/nginx/html/index.html

kubectl exec -n stateful-lab web-1 -c nginx -- \
  cat /usr/share/nginx/html/index.html
```

Kỳ vọng `created-by=web-0` và `created-by=web-1` tương ứng. Đây là cách chứng minh hai ordinal dùng dữ liệu riêng; không chứng minh hiệu năng hay độ bền của storage backend.

### 7.4. Scale từ 2 lên 3

Mở một terminal để theo dõi, nếu muốn:

```bash
kubectl get pods -n stateful-lab -l app=web-stateful -w
```

Trong terminal khác:

```bash
kubectl scale statefulset/web -n stateful-lab --replicas=3
kubectl rollout status statefulset/web \
  -n stateful-lab --timeout=180s
kubectl get pods -n stateful-lab -l app=web-stateful -o wide
kubectl get pvc -n stateful-lab
```

Với `OrderedReady`, `web-2` được tạo sau khi các ordinal trước đáp ứng điều kiện cần. PVC mới **`data-web-2`** được tạo và bind nếu provisioner hoạt động. Ngắt watch bằng **Ctrl+C** sau khi quan sát.

### 7.5. Scale xuống 1 với `Retain`

```bash
kubectl scale statefulset/web -n stateful-lab --replicas=1
kubectl get pods -n stateful-lab -l app=web-stateful -w
```

Quan sát `web-2` và `web-1` đi vào Terminating rồi biến mất; ngắt watch khi đã ổn định. Kiểm tra:

```bash
kubectl get statefulset web -n stateful-lab
kubectl get pods -n stateful-lab -l app=web-stateful
kubectl get pvc -n stateful-lab -o wide
```

Kỳ vọng chỉ còn Pod `web-0`, nhưng **ba PVC** `data-web-0`, `data-web-1`, `data-web-2` vẫn tồn tại với chính sách `Retain`. Nếu Pod còn ở trạng thái Terminating, chờ quy trình thông thường; không force-delete để làm nhanh lab.

### 7.6. Scale lên lại 3 và xác minh tái sử dụng dữ liệu

```bash
kubectl scale statefulset/web -n stateful-lab --replicas=3
kubectl rollout status statefulset/web \
  -n stateful-lab --timeout=180s

kubectl exec -n stateful-lab web-1 -c nginx -- \
  cat /usr/share/nginx/html/index.html
kubectl exec -n stateful-lab web-2 -c nginx -- \
  cat /usr/share/nginx/html/index.html
kubectl get pvc -n stateful-lab -o wide
```

Với các PVC cũ vẫn Bound, Pod mới theo ordinal sẽ dùng lại claim tương ứng. File được init container ghi một lần vẫn tồn tại vì bước init **không ghi đè** khi file đã có. Lưu ý: giữ PVC không thay thế backup, và nội dung file trong demo không mô phỏng đầy đủ database consistency.

### 7.7. Xác minh khi một Pod được tạo lại

Có thể thử trên **cluster lab**, khi `whenScaled/whenDeleted` còn `Retain`:

```bash
kubectl delete pod web-0 -n stateful-lab --wait=true
kubectl wait --for=create pod/web-0 -n stateful-lab --timeout=120s
kubectl wait --for=condition=Ready pod/web-0 \
  -n stateful-lab --timeout=180s

kubectl exec -n stateful-lab web-0 -c nginx -- \
  cat /usr/share/nginx/html/index.html
```

Kết quả mong đợi là file vẫn thuộc `web-0`. Nếu Pod kẹt do volume chưa detach khỏi node cũ, hãy chẩn đoán CSI/VolumeAttachment thay vì xóa PVC. Khi Pod có định danh ổn định và PVC còn đó, controller có thể tạo lại Pod mà không cần khởi tạo kho dữ liệu mới.

## 8. Thử nghiệm `whenScaled: Delete` — chỉ khi chấp nhận mất dữ liệu

**Phần này là tùy chọn và có khả năng xóa volume.** Chỉ chạy sau khi đã quan sát cơ chế `Retain`, và chỉ với những PVC `data-web-*` được tạo cho lab mà bạn sẵn sàng xóa vĩnh viễn. Nếu không chắc PV/StorageClass có `reclaimPolicy` nào hoặc dữ liệu có cần giữ không, **bỏ qua phần này**.

Trong lab, sửa chính sách chỉ cho trường hợp scale down:

```bash
kubectl patch statefulset web -n stateful-lab \
  --type=merge \
  -p '{"spec":{"persistentVolumeClaimRetentionPolicy":{"whenDeleted":"Retain","whenScaled":"Delete"}}}'

kubectl get statefulset web -n stateful-lab \
  -o jsonpath='{.spec.persistentVolumeClaimRetentionPolicy}{"\n"}'
```

Sau khi xác nhận cluster hỗ trợ tính năng và tất cả các PVC lab thực sự có thể bỏ:

```bash
# CẢNH BÁO: lệnh này sẽ kích hoạt xóa PVC của ordinal giảm theo policy
kubectl scale statefulset/web -n stateful-lab --replicas=1

kubectl get pods -n stateful-lab -l app=web-stateful -w
```

Sau khi Pod `web-2` và `web-1` đã chấm dứt, ngắt watch và kiểm tra:

```bash
kubectl get pvc -n stateful-lab
kubectl get pv
kubectl describe statefulset web -n stateful-lab
```

Kỳ vọng PVC của những ordinal bị giảm sẽ được dọn **bất đồng bộ**; thời điểm PV/backend biến mất còn phụ thuộc garbage collector và CSI/reclaim policy. Nếu `reclaimPolicy: Delete`, dữ liệu trên volume có thể bị xóa; nếu `Retain`, PV và backend có thể tồn tại dưới dạng cần thu hồi quản trị.

**Không đổi `whenScaled` về `Retain` và cho rằng đã khôi phục dữ liệu bị xóa.** Khi claim/volume đã mất, tạo PVC mới cùng tên không làm các byte cũ tự xuất hiện. Muốn khôi phục dữ liệu cần backup/snapshot còn dùng được và quy trình restore phù hợp.

## 9. Khi xóa StatefulSet: chính sách `whenDeleted` và dọn dẹp

Với manifest ban đầu, `whenDeleted: Retain`: thao tác xóa riêng StatefulSet không có nghĩa PVC tự biến mất. Ví dụ lệnh dọn tài nguyên chỉ khi đã hoàn tất lab:

```bash
kubectl delete statefulset web -n stateful-lab
kubectl delete service web-headless -n stateful-lab
kubectl get pvc -n stateful-lab
```

**Không tự động xóa namespace ở bước này** nếu mục tiêu là giữ PVC để xem xét hoặc phục hồi. Khi bạn xóa namespace `stateful-lab`, Kubernetes xóa **mọi PVC namespaced bên trong**, bất kể `whenDeleted: Retain` đã đặt trong StatefulSet trước đó.

Nếu có mục tiêu **xóa hoàn toàn dữ liệu lab**, cần một quyết định tường minh sau khi:

1. Xác nhận không có backup/dữ liệu cần giữ.
2. Xác nhận PVC cụ thể nào được phép xóa và chúng không còn được Pod sử dụng.
3. Kiểm tra PV `reclaimPolicy` và tác động lên backend.
4. Xóa từng PVC lab hoặc namespace lab **chỉ sau bước xác minh** theo chính sách tổ chức.
5. Kiểm tra PV/CSI không để lại volume tính phí hoặc dữ liệu nhạy cảm ngoài dự kiến.

Không nên thực hiện `kubectl delete pvc --all` trong namespace dùng chung hay dùng force deletion để “dọn nhanh”. Nếu đã áp `whenDeleted: Delete` trên StatefulSet, xóa StatefulSet có thể khởi phát dọn PVC theo policy; đây là hành động phá dữ liệu cần được review trước.

## 10. Rủi ro vận hành thường gặp khi scale StatefulSet

### 10.1. Ứng dụng stateful cần hiểu topology dữ liệu

StatefulSet chỉ giúp ổn định danh tính và storage; nó **không biết** node nào là primary, shard nào có bản sao, transaction nào đã commit. Trước khi scale down database, message broker hoặc hệ thống phân tán, cần xem:

- **Quorum:** thu nhỏ có làm mất đa số nút cần thiết cho consensus không?
- **Replication:** replica sắp xóa đã được đồng bộ sang nơi khác đầy đủ chưa?
- **Leader/partition:** đã chuyển vai trò leader và cân bằng dữ liệu trước khi chấm dứt Pod chưa?
- **Graceful shutdown:** ứng dụng có xử lý `SIGTERM`, `preStop` và `terminationGracePeriodSeconds` đúng không?
- **Rollback:** PVC được giữ có chứa dữ liệu tương thích khi tăng replica trở lại không?

Việc đổi `replicas: 3` thành `replicas: 1` có thể đúng theo Kubernetes API nhưng **sai nghiêm trọng về nghiệp vụ/dữ liệu**.

### 10.2. OrderedReady bị chặn vì Pod chưa Ready

Với `podManagementPolicy: OrderedReady`, nếu `web-1` chưa Ready, việc tạo `web-2` có thể bị hoãn. Dùng:

```bash
kubectl get pods -n stateful-lab -o wide
kubectl describe pod web-1 -n stateful-lab
kubectl get pvc -n stateful-lab
kubectl get events -n stateful-lab \
  --sort-by=.metadata.creationTimestamp
```

Kiểm tra theo thứ tự: PVC Bound chưa, Pod đã được scheduler chọn node chưa, CSI attach/mount có lỗi không, image có kéo được không, readiness có đúng không. Chuyển sang `Parallel` không sửa được sự cố PVC/CSI và có thể làm nhiều Pod cùng lỗi.

### 10.3. Storage topology và khả năng di chuyển Pod

PVC dùng volume ở một zone/node có thể **không gắn được** khi Pod bị đặt sang vùng không tương thích. `StorageClass.volumeBindingMode: WaitForFirstConsumer` có thể giúp phối hợp provision với quyết định scheduling ban đầu, nhưng không đảm bảo volume có thể di chuyển tùy ý sau đó.

Các ràng buộc `nodeAffinity` của PV, khả năng attach/detach CSI, access mode, topology, taints/tolerations và quota đều có thể khiến Pod `Pending` dù CPU/RAM của cluster còn nhiều. Không cố xóa PVC để buộc hệ thống tạo volume mới khi chưa có backup.

### 10.4. Resize PVC không đơn giản là sửa volumeClaimTemplates

Trong nhiều phiên bản Kubernetes, phần lớn field của `StatefulSet.spec`, bao gồm `volumeClaimTemplates`, **không thể sửa trực tiếp** sau khi tạo như những field linh hoạt của Deployment. Muốn tăng dung lượng storage:

1. Kiểm tra StorageClass có `allowVolumeExpansion: true` và CSI/PV hỗ trợ mở rộng.
2. Lên kế hoạch chỉnh kích thước **PVC hiện hữu** theo quy trình được hỗ trợ.
3. Xác định có cần filesystem resize, restart Pod hay bước ứng dụng hay không.
4. Giải quyết sự khác biệt giữa kích thước PVC đang tồn tại và template dành cho các ordinal tạo trong tương lai theo hướng dẫn của cluster/ứng dụng.

Không xóa StatefulSet/PVC rồi tạo lại một cách mù quáng để đổi `storageClassName` hoặc kích thước. Chỉ làm khi có kế hoạch di chuyển/backup được kiểm thử.

### 10.5. HPA và node autoscaling không hiểu dữ liệu ứng dụng

HPA có thể thay `replicas` của StatefulSet qua scale subresource khi cấu hình phù hợp, nhưng metric CPU không tự nói rằng thêm/bớt một database replica là an toàn. Node autoscaler cũng chỉ giải quyết năng lực máy theo mô hình của nó, không thực hiện rebalancing hoặc backup của ứng dụng.

Với StatefulSet, chỉ tự động scale khi phần mềm stateful hoặc operator đã định nghĩa cách thêm/bớt thành viên, phân phối dữ liệu, kiểm tra quorum và xử lý PVC an toàn. Nếu không, dùng quy trình thay đổi có người giám sát.

## 11. Bảng khắc phục sự cố

| Triệu chứng | Nguyên nhân có thể | Kiểm tra / hướng xử lý |
| --- | --- | --- |
| PVC `Pending` sau khi tạo StatefulSet | Không có StorageClass/provisioner, thiếu capacity, binding mode hoặc topology | `kubectl describe pvc`, `kubectl get storageclass`, Events và CSI logs |
| Pod `Pending` dù PVC đã Bound | Node affinity của PV, attach limit, taints, tài nguyên hoặc topology | `kubectl describe pod`, PV node affinity, scheduler events |
| Chỉ có `web-0`, chưa thấy `web-1` | `OrderedReady` đang chờ ordinal trước Ready | Kiểm tra Pod thấp hơn, readiness, PVC và Events |
| Scale xuống nhưng PVC còn nguyên | `whenScaled: Retain` hoặc đang chờ cleanup | Xem policy, owner references và trạng thái Pod |
| PVC biến mất sau scale down | `whenScaled: Delete` được bật, GC xử lý claim | Xem owner refs, PV reclaim và backup; không thử scale up để “lấy lại dữ liệu” |
| Xóa StatefulSet nhưng PVC vẫn còn | `whenDeleted: Retain` | Đây có thể là hành vi đúng; quyết định retention thủ công |
| Xóa namespace khiến PVC bị xóa | Namespace deletion thu gom tài nguyên namespaced | Dùng backup/restore nếu cần; không dựa vào `whenDeleted: Retain` |
| PV báo `Released` sau xóa PVC | `persistentVolumeReclaimPolicy: Retain` | Quy trình thu hồi PV/backend có kiểm soát |
| Pod mới không mount được volume cũ | CSI attach/detach, accessMode, node/zone, claimRef | Events, PVC/PV, VolumeAttachment và CSI logs |
| Scale down làm cluster dữ liệu mất quorum | Ứng dụng phân tán không đủ thành viên | Khôi phục topology theo runbook ứng dụng, không chỉ chỉnh replica |
| Tăng PVC size nhưng dung lượng không đổi | Driver/StorageClass không hỗ trợ, filesystem resize chưa hoàn tất | PVC conditions/Events, CSI, hướng dẫn volume expansion |
| StatefulSet không cập nhật volumeClaimTemplates | Trường không hỗ trợ sửa trực tiếp | Lập kế hoạch cập nhật PVC/migration riêng, tránh xóa dữ liệu |

Lệnh điều tra chỉ đọc:

```bash
kubectl get statefulset web -n stateful-lab -o yaml
kubectl describe statefulset web -n stateful-lab
kubectl get pods,pvc -n stateful-lab -o wide
kubectl describe pvc data-web-0 -n stateful-lab
kubectl get pv -o wide
kubectl get events -n stateful-lab \
  --sort-by=.metadata.creationTimestamp
```

Nếu node hoặc CSI có vấn đề, cần kết hợp log kubelet/provisioner/attacher và sự kiện control plane trong quyền truy cập được cấp. Không tự thay đổi PV `claimRef`, xóa finalizer hoặc force-delete VolumeAttachment khi chưa hiểu trạng thái attach và dữ liệu đang ghi.

## 12. Checklist trước khi tăng, giảm replica hoặc thay retention policy

- [ ] Xác nhận đúng kubeconfig context, namespace, StatefulSet và nguồn khai báo GitOps/Helm/operator.
- [ ] Xác định ordinal thực tế, `spec.replicas`, `podManagementPolicy`, update strategy và tình trạng readiness.
- [ ] Ghi rõ những Pod/PVC sẽ bị ảnh hưởng khi scale, nhất là ordinal cao bị giảm.
- [ ] Kiểm tra replication, leader, quorum, partition và sự đồng bộ dữ liệu **ở tầng ứng dụng**.
- [ ] Xác định `persistentVolumeClaimRetentionPolicy.whenScaled` và `whenDeleted`, không suy đoán từ tên StatefulSet.
- [ ] Đọc StorageClass, CSI, PV `reclaimPolicy` và khả năng backup/restore; xác nhận tác động xóa volume trên backend.
- [ ] Trước khi bật `Delete`, chứng minh dữ liệu có thể bỏ hoặc backup đã được **kiểm thử phục hồi**.
- [ ] Xem node capacity, quota, PVC binding mode, storage topology, access modes và giới hạn attach/detach.
- [ ] Dự trù thời gian scale/termination; tránh force-delete Pod hoặc PVC khi hệ thống còn ghi dữ liệu.
- [ ] Theo dõi điều kiện Pod/PVC, Events và sức khỏe ứng dụng, không chỉ số replica trong `kubectl get statefulset`.
- [ ] Khi scale up lại, xác minh dữ liệu cũ còn phù hợp, ứng dụng boot an toàn, endpoint và replication hoạt động.
- [ ] Đồng bộ thay đổi với source of truth để controller khác không ghi đè `replicas` hoặc retention policy.

## 13. Câu hỏi tự kiểm tra

1. Với StatefulSet `web` có 3 replica bắt đầu ordinal 0, scale xuống 1 thường chấm dứt những Pod nào?
2. Nếu `whenScaled` để mặc định, PVC `data-web-2` có bị xóa chỉ vì `web-2` bị scale down không?
3. Khi scale từ 1 lên 3, điều gì khiến `web-2` có thể sử dụng lại dữ liệu cũ?
4. `podManagementPolicy: Parallel` có đảm bảo database tự phân phối dữ liệu và giữ quorum không?
5. Vì sao `whenScaled: Delete` kết hợp PV `reclaimPolicy: Delete` có rủi ro mất dữ liệu lớn?
6. `whenDeleted: Retain` có giữ được PVC khi bạn xóa **cả namespace** hay không?
7. StatefulSet quản lý ReplicaSet giống Deployment không?
8. Vì sao một Pod có tên/DNS ổn định vẫn có thể đổi địa chỉ IP sau khi được tạo lại?
9. Khi PVC `Pending`, vì sao đổi số replica hoặc xóa claim tùy tiện không phải cách xử lý đầu tiên?
10. Vì sao HPA scale StatefulSet theo CPU có thể không an toàn cho database phân tán?
11. Việc giữ PVC có được coi là bản backup đáng tin cậy nếu volume hỏng hoặc bị mã độc sửa dữ liệu không?
12. Tại sao không nên xóa rồi tạo lại StatefulSet/PVC chỉ để thay dung lượng hoặc StorageClass?

**Gợi ý:** (1) `web-2` và `web-1`; (2) không, mặc định `Retain`; (3) PVC theo tên/ordinal còn tồn tại và có thể gắn lại; (4) không; (5) claim bị GC xóa có thể kích hoạt xóa volume vật lý; (6) không, namespace deletion xóa tài nguyên namespaced; (7) không, StatefulSet trực tiếp quản lý Pod; (8) Pod mới có IP mới nhưng ordinal/tên ổn định; (9) cần kiểm tra StorageClass/provisioner/topology và Events; (10) Kubernetes không biết topology dữ liệu; (11) không; (12) nguy cơ mất dữ liệu hoặc thay volume ngoài ý muốn.

## Tổng kết

StatefulSet duy trì **danh tính Pod theo ordinal** và có thể cấp một **PVC ổn định cho mỗi replica** qua `volumeClaimTemplates`. Khi mở rộng, `OrderedReady` thường tạo Pod theo thứ tự tăng dần và chờ Ready; khi thu nhỏ, controller xử lý các ordinal cao trước. Thứ tự Pod chỉ giải quyết một phần của bài toán điều phối, **không thay thế điều kiện nhất quán dữ liệu, replication hay quorum của ứng dụng**.

Vòng đời lưu trữ cần đọc theo hai lớp: **`persistentVolumeClaimRetentionPolicy.whenScaled/whenDeleted` quyết định giữ hay xóa PVC do StatefulSet tạo**, còn **`persistentVolumeReclaimPolicy` của PV và CSI** quyết định hậu quả tiếp theo với volume backend. Mặc định `Retain` giảm rủi ro xóa dữ liệu do scale nhầm, nhưng không phải backup và cũng không bảo vệ PVC khi xóa namespace. Vì vậy, mọi lần scale down hoặc đổi sang `Delete` phải đi kèm kiểm tra ordinal, backup, topology dữ liệu, StorageClass/CSI, khả năng phục hồi và quan sát thực tế sau thay đổi.
