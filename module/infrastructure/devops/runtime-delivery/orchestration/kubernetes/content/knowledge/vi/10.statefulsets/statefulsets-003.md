# VolumeClaimTemplate cùng dữ liệu bền vững theo từng Pod

Một Deployment tạo ba Pod có thể thay chúng bằng những Pod mang tên khác khi cập nhật hoặc khi node hỏng. Với ứng dụng stateless, điều đó thường không quan trọng; nhưng database, hàng đợi hoặc dịch vụ lưu trạng thái cần biết **mỗi replica sở hữu dữ liệu nào**, và dữ liệu ấy có còn khi container hoặc Pod bị thay thế hay không. Đây là bài toán mà **StatefulSet** kết hợp với **`volumeClaimTemplates`**, PersistentVolumeClaim (PVC), PersistentVolume (PV) và CSI/storage backend giúp giải quyết.

Bài học thuộc chương **StatefulSet**, trong module vận hành Kubernetes từ Pod, Deployment, Service tới networking, lưu trữ, scheduling và khắc phục sự cố. Mục tiêu không chỉ là làm cho Pod chạy được, mà còn bảo đảm trạng thái mong muốn của workload có thể hội tụ **mà không vô tình xóa, dùng nhầm hoặc ghi đè dữ liệu bền vững**.

Sau bài học, bạn sẽ:

- Phân biệt **danh tính ổn định của Pod**, **PVC riêng theo từng Pod**, PV và nơi dữ liệu thật sự được lưu.
- Hiểu Kubernetes tạo PVC từ `volumeClaimTemplates` theo **tên template + tên StatefulSet + ordinal**.
- Nắm tác động của việc xóa Pod, reschedule, rolling update, scale xuống/lên và xóa StatefulSet đối với PVC.
- Phân biệt `persistentVolumeClaimRetentionPolicy` của StatefulSet với `persistentVolumeReclaimPolicy` của PV/StorageClass.
- Giải thích được những ràng buộc về `StorageClass`, access mode, CSI, topology, attach/mount, backup và quyền truy cập.
- Dùng `kubectl` thực hành ghi dữ liệu trên hai Pod, xóa và tái tạo Pod, scale xuống/lên rồi xác minh dữ liệu vẫn ở đúng ordinal.
- Chẩn đoán PVC `Pending`, Pod `Pending`/`ContainerCreating`, lỗi attach/mount và các thao tác có nguy cơ làm mất dữ liệu.

> **Nguyên tắc xuyên suốt:** StatefulSet giúp duy trì **danh tính Pod và ánh xạ tới volume**, không tự cung cấp cơ chế nhân bản database, backup hay bảo đảm không mất dữ liệu. Độ bền dữ liệu thực tế còn phụ thuộc CSI driver, storage backend, chính sách retention, thao tác của người vận hành và kiến trúc ứng dụng.

## 1. Vì sao StatefulSet cần volume riêng theo từng Pod?

Giả sử một ứng dụng có ba bản sao, mỗi bản sao giữ file trạng thái riêng:

~~~text
store-0  →  dữ liệu của replica 0
store-1  →  dữ liệu của replica 1
store-2  →  dữ liệu của replica 2
~~~

Nếu cả ba Pod dùng chung một đường dẫn ghi mà ứng dụng không được thiết kế để chia sẻ, có thể xảy ra tranh chấp khóa file, hỏng dữ liệu hoặc ghi đè trạng thái của nhau. Nếu chỉ dùng `emptyDir`, dữ liệu tồn tại trong đời sống của Pod nhưng biến mất khi **Pod bị xóa và thay thế**.

StatefulSet cung cấp hai thuộc tính hữu ích:

1. **Danh tính ổn định:** Pod thường có tên `<statefulset-name>-<ordinal>`, chẳng hạn `store-0`, `store-1`, `store-2`. Ordinal mặc định bắt đầu từ 0; một số phiên bản hỗ trợ cấu hình ordinal bắt đầu khác.
2. **Storage ổn định:** `volumeClaimTemplates` có thể tạo **PVC riêng cho từng Pod**, và Pod cùng ordinal tái tạo thường tiếp tục tham chiếu cùng PVC khi PVC vẫn tồn tại.

Điểm quan trọng là **Pod name có thể giữ nguyên nhưng Pod UID thay đổi** sau khi Pod bị xóa và tạo lại. PVC tồn tại như một **đối tượng độc lập** trong namespace và được tham chiếu lại thông qua tên xác định. Dữ liệu thực nằm trên volume backend, không nằm trong metadata của Pod.

### So sánh nhanh các kiểu lưu trữ

| Cách cấp dữ liệu | Khi container trong cùng Pod restart | Khi Pod bị xóa rồi tạo Pod mới | Dùng cho dữ liệu lâu dài? |
| --- | --- | --- | --- |
| Filesystem ghi trong lớp writable của container | Không nên dựa vào việc được giữ sau container restart | Không | **Không** |
| `emptyDir` | Thường còn khi container restart, vì gắn với Pod | **Mất** khi Pod bị xóa | Không dành cho dữ liệu cần bền vững |
| `hostPath` | Có thể còn trên node cũ | Phụ thuộc node/đường dẫn; không portable, có rủi ro bảo mật | Tránh dùng làm giải pháp stateful chung |
| PVC gắn với PV | Dữ liệu tồn tại qua container restart nếu storage hoạt động đúng | Có thể gắn lại vào Pod khác theo access mode, topology và lifecycle policy | **Có thể**, nếu backend và quy trình bảo vệ dữ liệu phù hợp |
| `volumeClaimTemplates` trong StatefulSet | Giữ volume theo PVC tương ứng | PVC theo ordinal thường được tái sử dụng nếu chưa bị xóa | **Mẫu chuẩn** để mỗi Pod có volume bền vững riêng |

**PVC không phải một ổ đĩa mới được tạo ở mỗi lần restart.** Kubernetes tạo/điều phối tài nguyên claim; backend storage và CSI driver thực hiện các thao tác cần thiết để cấp, gắn và mount volume.

## 2. Kiến trúc: StatefulSet → Pod ordinal → PVC → PV → storage backend

Luồng điển hình với một template tên `data` và hai replica:

~~~mermaid
flowchart TD
    STS["StatefulSet: store; replicas=2"] --> POD0["Pod: store-0"]
    STS --> POD1["Pod: store-1"]
    T["volumeClaimTemplates: data"] --> PVC0["PVC: data-store-0"]
    T --> PVC1["PVC: data-store-1"]
    POD0 -->|"Mount /data"| PVC0
    POD1 -->|"Mount /data"| PVC1
    PVC0 --> PV0["PV A"]
    PVC1 --> PV1["PV B"]
    PV0 --> BACK["CSI driver + storage backend"]
    PV1 --> BACK
~~~

Đối với mỗi Pod ordinal và mỗi claim template, StatefulSet controller bảo đảm tồn tại một PVC theo **quy ước tên**:

~~~text
<claimTemplateName>-<statefulSetName>-<ordinal>
~~~

Ví dụ:

| Thành phần | Ordinal 0 | Ordinal 1 |
| --- | --- | --- |
| StatefulSet | `store` | `store` |
| Pod | `store-0` | `store-1` |
| Tên claim template | `data` | `data` |
| PVC tạo từ template | `data-store-0` | `data-store-1` |
| Mount path trong container | `/data` | `/data` |
| PV/backend | Một volume phù hợp riêng | Một volume phù hợp riêng |

Nếu khai báo **hai** claim template tên `data` và `logs`, StatefulSet hai replica có thể tạo **bốn PVC**: `data-store-0`, `logs-store-0`, `data-store-1` và `logs-store-1`. Số claim tăng theo **số template nhân số ordinal** khi các đối tượng tương ứng đã được tạo.

### Ba vai trò cần phân biệt

- **PVC** là yêu cầu tài nguyên lưu trữ từ phía workload, thường ghi dung lượng, access mode, StorageClass và volume mode. PVC thuộc namespace.
- **PV** là tài nguyên cấp cluster mô tả volume đã được cấp hoặc đã có sẵn. PV thường gắn với một PVC qua quá trình binding.
- **CSI driver / storage backend** chịu trách nhiệm kỹ thuật cấp phát, attach/detach, stage/publish, mount hoặc các bước tương đương theo loại volume.

`volumeClaimTemplates` **không tự bảo đảm storage được provision**: StorageClass, CSI provisioner, quyền backend, topology và nguồn lực lưu trữ phải đáp ứng. Một Pod có PVC `Pending` có thể chưa chạy được dù cấu hình StatefulSet hợp lệ về cú pháp.

## 3. Manifest hoàn chỉnh: Headless Service và volumeClaimTemplates

Ví dụ tạo một StatefulSet tên `store` với hai Pod. Mỗi Pod dùng riêng một PVC 1 GiB, mount ở `/data`. Thay `REPLACE_WITH_STORAGE_CLASS_NAME` bằng StorageClass phù hợp **trước khi apply**.

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: store-headless
  namespace: sts-volume-lab
  labels:
    app: volume-demo
spec:
  clusterIP: None
  selector:
    app: volume-demo
  ports:
    - name: peer
      port: 8080
      targetPort: 8080
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: store
  namespace: sts-volume-lab
  labels:
    app: volume-demo
spec:
  serviceName: store-headless
  replicas: 2
  podManagementPolicy: OrderedReady
  selector:
    matchLabels:
      app: volume-demo
  template:
    metadata:
      labels:
        app: volume-demo
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: writer
          image: docker.io/library/busybox:1.36
          imagePullPolicy: IfNotPresent
          command:
            - sh
            - -c
            - 'while true; do sleep 3600; done'
          volumeMounts:
            - name: data
              mountPath: /data
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes:
          - ReadWriteOnce
        storageClassName: "REPLACE_WITH_STORAGE_CLASS_NAME"
        resources:
          requests:
            storage: 1Gi
~~~

Đây là manifest **lab**, không phải cấu hình database production. Container chỉ ngủ để cho phép chạy lệnh ghi/đọc file bằng `kubectl exec`; nó **không lắng nghe cổng 8080**. Headless Service trong ví dụ phục vụ minh họa danh tính mạng, không phải endpoint ứng dụng HTTP có thể gọi được. Với hệ thống thật, cần container chạy ứng dụng, probes, cấu hình bảo mật, backup và cách điều phối replicas theo phần mềm lưu trạng thái.

### Các trường cần hiểu

| Trường | Mục đích |
| --- | --- |
| `kind: StatefulSet` | Tạo workload có danh tính Pod ổn định |
| `spec.serviceName` | Trỏ đến governing Service, thường là Headless Service cho danh tính DNS |
| `spec.replicas: 2` | Mong muốn hai Pod ordinal |
| `podManagementPolicy: OrderedReady` | Chế độ tạo Pod theo thứ tự và chờ điều kiện tương ứng |
| `spec.selector.matchLabels` | Chọn Pod mà StatefulSet quản lý; phải khớp Pod template labels |
| `spec.template.spec.containers[].volumeMounts` | Gắn volume tên `data` vào `/data` trong container |
| `spec.volumeClaimTemplates[].metadata.name` | Tên template, dùng trong tên PVC và `volumeMounts[].name` |
| `accessModes: [ReadWriteOnce]` | Yêu cầu mode truy cập được backend/CSI hỗ trợ |
| `storageClassName` | Chỉ định StorageClass/provisioner và chính sách cấp phát |
| `resources.requests.storage` | Dung lượng yêu cầu của **mỗi PVC**, không phải tổng dung lượng toàn StatefulSet |

Không cần khai báo `spec.volumes` thủ công để tham chiếu claim template trong Pod template; StatefulSet tạo volume tương ứng cho Pod từ PVC theo ordinal. Nếu có volume khác với cùng tên `data` trong Pod template, cấu hình có thể không đúng ý định; hãy tránh trùng tên.

### Tại sao cần Headless Service?

StatefulSet thường kết hợp Service với `clusterIP: None` để có danh tính mạng ổn định:

~~~text
store-0.store-headless.sts-volume-lab.svc.cluster.local
store-1.store-headless.sts-volume-lab.svc.cluster.local
~~~

DNS thực tế còn phụ thuộc domain cluster (không phải nơi nào cũng là `cluster.local`), trạng thái endpoint/Pod readiness, cấu hình CoreDNS và Service. DNS theo Pod giúp thành viên của hệ thống phân tán nhận diện replica, nhưng **không làm dữ liệu tự đồng bộ giữa PVC**. Một số hệ thống cần khám phá peer trước khi Pod Ready; khi đó phải thiết kế cẩn thận cơ chế DNS/readiness, có thể sử dụng `publishNotReadyAddresses` nếu phù hợp ứng dụng.

## 4. Danh tính ổn định của Pod và cơ chế tái sử dụng PVC

StatefulSet giữ một quan hệ logic:

~~~text
Ordinal 0 → Pod store-0 → PVC data-store-0 → PV/backend volume A
Ordinal 1 → Pod store-1 → PVC data-store-1 → PV/backend volume B
~~~

Nếu `store-0` bị xóa trong khi StatefulSet vẫn muốn hai replicas:

1. Controller quan sát thiếu ordinal 0.
2. Pod `store-0` mới được tạo khi đáp ứng các điều kiện điều phối.
3. Pod mới có thể có **cùng tên** nhưng **UID mới**.
4. StatefulSet tái sử dụng **PVC `data-store-0` đang tồn tại**.
5. Kubelet/CSI trên node được chọn mount volume tương ứng; file trên backend vẫn có nếu storage còn nguyên và mount thành công.

~~~mermaid
sequenceDiagram
    participant O as Operator
    participant API as Kubernetes API
    participant ST as StatefulSet controller
    participant K as Kubelet / CSI
    participant V as PV / backend
    O->>API: DELETE Pod store-0
    API-->>ST: Pod store-0 không còn
    ST->>API: Tạo Pod store-0 mới (UID khác)
    API-->>K: Pod store-0 được schedule
    K->>V: Attach/mount PVC data-store-0
    V-->>K: Dữ liệu cũ theo PVC/PV
    K-->>API: Pod mới chạy và được báo status
~~~

Sơ đồ là luồng khái niệm. Các bước attach/detach có thể khác theo loại CSI driver, và Pod mới có thể phải chờ Pod cũ ngừng sử dụng volume hoặc chờ node giải phóng attachment.

**Ổn định danh tính không đồng nghĩa Pod được di chuyển nguyên vẹn từ node A sang node B.** Pod mới được tạo với UID mới; dữ liệu được gắn lại nhờ PVC/backend. Trên một số hệ thống lưu trữ local hoặc zonal, volume có thể chỉ khả dụng ở một node/vùng nhất định, nên reschedule sang nơi khác không luôn thành công.

## 5. Ba kiểu vòng đời: restart container, thay Pod, scale StatefulSet

| Hành động | Tên Pod / UID | PVC theo ordinal | Dữ liệu |
| --- | --- | --- | --- |
| Container crash và kubelet restart trong Pod | Cùng Pod UID | PVC vẫn mount theo Pod | Thường được giữ nếu volume/backend còn tốt |
| Xóa riêng Pod `store-0` | Pod mới thường vẫn tên `store-0`, UID khác | `data-store-0` được tái sử dụng nếu còn | Được giữ theo dữ liệu trên volume |
| Rolling update thay Pod template | Pod cùng ordinal được thay có kiểm soát, UID mới | PVC theo ordinal thường được dùng lại | Không phải migration dữ liệu; ứng dụng phải tương thích |
| Scale từ 2 xuống 1 (mặc định) | `store-1` bị xóa | PVC `data-store-1` **được giữ** theo chính sách mặc định | Không bị xóa chỉ vì scale xuống |
| Scale từ 1 lên 2 (PVC cũ còn) | `store-1` mới | Gắn lại `data-store-1` | Dữ liệu cũ của ordinal 1 có thể xuất hiện |
| Xóa StatefulSet (chính sách mặc định) | Các Pod do StatefulSet quản lý thường bị xóa theo cascade | PVC được giữ theo mặc định | Backend phụ thuộc PV/StorageClass và các thao tác tiếp theo |
| Xóa PVC | Đối tượng PVC bị xóa, sau các bước bảo vệ/cleanup | Claim không còn | PV/backend có thể được xóa hoặc giữ tùy `reclaimPolicy` |
| Xóa namespace chứa PVC | Xóa tài nguyên namespaced gồm PVC | Claim bị xóa | Có thể làm mất dữ liệu backend nếu reclaim là `Delete` |

Những hàng “được giữ” giả định PVC không bị thao tác bởi người quản trị, GitOps, operator hoặc chính sách retention cấu hình khác. Không coi việc dữ liệu có trên backend là bảo đảm không thể bị hỏng: ứng dụng vẫn có thể ghi sai hoặc xóa file.

### OrderedReady và Parallel

Với `podManagementPolicy: OrderedReady` (mặc định), StatefulSet thường tạo Pod theo thứ tự ordinal tăng và chờ Pod trước đạt Ready trước khi tiếp tục; khi scale xuống, nó thường xử lý ordinal cao trước. Điều này có ích khi ứng dụng phụ thuộc vào thứ tự thành viên.

`podManagementPolicy: Parallel` cho phép tạo/xóa Pod ít phụ thuộc thứ tự hơn, hữu ích khi các replica có thể khởi động độc lập. Tuy nhiên, `Parallel` **không biến PVC thành volume dùng chung** và không loại bỏ ràng buộc của StorageClass/CSI. Các thao tác rolling update cũng có cơ chế và quy tắc thứ tự riêng; đừng đồng nhất `podManagementPolicy` với `updateStrategy`.

## 6. PVC được giữ hay bị xóa? Hai chính sách dễ nhầm

Một trong những lỗi nghiêm trọng nhất khi vận hành StatefulSet là nhầm **StatefulSet PVC retention** với **PV reclaim**.

### 6.1. StatefulSet: persistentVolumeClaimRetentionPolicy

Trong các phiên bản Kubernetes hỗ trợ, StatefulSet có thể khai báo:

~~~yaml
spec:
  persistentVolumeClaimRetentionPolicy:
    whenDeleted: Retain
    whenScaled: Retain
~~~

Hai trường quyết định điều gì xảy ra với PVC được **tạo từ `volumeClaimTemplates`**:

- `whenDeleted`: hành vi với PVC khi **StatefulSet bị xóa**.
- `whenScaled`: hành vi với PVC của những ordinal bị loại bỏ khi **StatefulSet scale xuống**.

Các giá trị thông dụng là `Retain` và `Delete`. Mặc định là **`Retain` cho cả hai**, và nếu một cluster cũ chưa hỗ trợ field này thì vẫn phải kiểm tra semantics thực tế của phiên bản đó. Đừng sao chép policy này vào cluster có API chưa hỗ trợ mà không kiểm tra.

| `whenDeleted` | `whenScaled` | Xóa StatefulSet | Scale xuống |
| --- | --- | --- | --- |
| Retain | Retain | Giữ PVC từ claim templates | Giữ PVC của ordinal bị xóa |
| Delete | Retain | Xóa các PVC thuộc policy sau quá trình dọn phù hợp | Giữ PVC khi scale xuống |
| Retain | Delete | Giữ PVC khi xóa StatefulSet | Xóa PVC của ordinal bị scale xuống theo controller |
| Delete | Delete | Xóa PVC theo policy khi StatefulSet bị xóa | Xóa PVC theo policy khi scale xuống |

Kubernetes thực hiện chính sách Delete thông qua cơ chế **owner references** và controller/garbage collection. Khi scale xuống, controller cần gắn owner reference phù hợp cho PVC của các Pod sắp bị loại bỏ, để PVC bị dọn sau khi Pod liên quan hoàn tất. Những tình huống force delete Pod hoặc controller bị gián đoạn có thể làm việc xử lý phức tạp hơn: không xem bảng này như cam kết xóa hoàn toàn tức thời và tuần tự trong mọi sự cố.

**Cảnh báo quan trọng:** với `whenScaled: Delete`, việc giảm replicas có thể **xóa dữ liệu của replica bị loại bỏ** nếu PV/backend dùng reclaim `Delete`. Tác vụ autoscaler, GitOps hoặc người vận hành thay replicas có thể vô tình kích hoạt điều đó. Chỉ chọn policy Delete nếu đã có quy trình bảo vệ và khôi phục dữ liệu thật sự được kiểm chứng.

### 6.2. StorageClass/PV: persistentVolumeReclaimPolicy

Khi **PVC bị xóa**, PV tương ứng chuyển sang bước xử lý theo `persistentVolumeReclaimPolicy` của PV. Những lựa chọn cần biết:

- **`Delete`:** hệ thống sẽ cố xóa PV và tài nguyên volume backend theo cơ chế provisioner/CSI. Nhiều StorageClass cấp phát động dùng `Delete` mặc định nếu không cấu hình khác.
- **`Retain`:** PV và dữ liệu trên backend được giữ để người quản trị xử lý, nhưng PV thường ở trạng thái `Released` và không tự động sẵn sàng cho PVC mới chỉ vì cùng tên.

~~~mermaid
flowchart TD
    STS["StatefulSet: scale/delete"] --> RP{"PVC retention policy"}
    RP -->|"Retain"| PVC["PVC còn tồn tại"]
    RP -->|"Delete"| DELPVC["Yêu cầu xóa PVC"]
    DELPVC --> PV{"PV reclaimPolicy"}
    PV -->|"Delete"| D["Provisioner/CSI cố xóa volume backend"]
    PV -->|"Retain"| R["PV Released; backend được giữ để quản trị thủ công"]
    PVC --> USE["Pod cùng ordinal có thể tái sử dụng PVC"]
~~~

**Hai policy độc lập:** StatefulSet retention quyết định **giữ hay xóa claim**, còn PV reclaim quyết định **xử lý volume khi claim đã bị xóa**. Không đánh đồng `whenDeleted: Retain` với `reclaimPolicy: Retain`.

### 6.3. Retain không phải backup

Nếu StatefulSet và PVC vẫn còn, ứng dụng có thể xóa file, ghi sai hoặc corruption dữ liệu. Nếu cluster bị mất toàn bộ storage backend, PVC chỉ là metadata còn trỏ tới volume đã không khả dụng. Vì vậy cần chiến lược backup/snapshot, kiểm tra tính nhất quán ứng dụng và **diễn tập restore**, thay vì chỉ bật Retain.

### 6.4. Xóa namespace khác với xóa StatefulSet

Một namespace chứa PVC có vòng đời riêng. Khi xóa cả namespace, Kubernetes dọn **tất cả tài nguyên namespaced**, bao gồm các PVC đã được giữ sau thao tác xóa StatefulSet; lúc đó reclaim policy có thể dẫn đến xóa volume backend. Vì vậy:

~~~bash
# LỆNH NGUY HIỂM: không chạy trên namespace thật nếu chưa kiểm tra dữ liệu.
# kubectl delete namespace production
~~~

Không sử dụng việc “StatefulSet mặc định Retain” để kết luận rằng **xóa namespace vẫn giữ dữ liệu**. Trước mọi thao tác xóa namespace hoặc Helm release cần kiểm tra biểu đồ owner, PVC, PV và phương án sao lưu.

## 7. StorageClass, CSI, access mode và topology

### 7.1. Chọn StorageClass trước khi triển khai

Trước khi áp dụng `volumeClaimTemplates`, kiểm tra StorageClass thực tế:

~~~bash
kubectl get storageclasses
kubectl get storageclasses \
  -o custom-columns='NAME:.metadata.name,PROVISIONER:.provisioner,BINDING:.volumeBindingMode,ALLOW_EXPANSION:.allowVolumeExpansion,RECLAIM:.reclaimPolicy'
~~~

| Thuộc tính | Ý nghĩa với StatefulSet |
| --- | --- |
| `provisioner` | Driver/provisioner sẽ cấp volume; phải hoạt động và có quyền với backend |
| `volumeBindingMode` | `Immediate` hoặc `WaitForFirstConsumer`, ảnh hưởng thời điểm binding/topology |
| `reclaimPolicy` | Chính sách mặc định áp lên PV được cấp phát từ StorageClass |
| `allowVolumeExpansion` | Cho phép yêu cầu mở rộng PVC khi backend/CSI hỗ trợ |
| `parameters` | Cấu hình backend, hiệu năng, mã hóa, loại volume… tùy driver |
| `allowedTopologies` | Giới hạn vùng/node có thể cung cấp volume, nếu cấu hình |

Nếu `storageClassName` bị bỏ qua, PVC có thể dùng default StorageClass theo hành vi hệ thống. Nếu ghi `storageClassName: ""`, yêu cầu thường **không dùng** default StorageClass để dynamic provision; lúc đó cần PV tĩnh phù hợp. Trong lab, nên ghi **một StorageClass cụ thể**, tránh kết quả khác nhau giữa các cluster.

### 7.2. Immediate và WaitForFirstConsumer

Với `volumeBindingMode: Immediate`, provisioner có thể tạo/bind volume ngay sau khi PVC được tạo, trước khi Pod được scheduler chọn node. Nếu backend chỉ hỗ trợ một vùng, volume có thể không thích hợp với node muốn schedule.

Với `WaitForFirstConsumer`, Kubernetes có thể trì hoãn provision/binding đến khi có **Pod consumer** và thông tin scheduling đủ để chọn topology. Đây là hành vi **đúng thiết kế**, không phải mọi PVC `Pending` đều là lỗi.

~~~text
StatefulSet tạo PVC data-store-0
      ↓
StorageClass = WaitForFirstConsumer
      ↓
Scheduler xét Pod store-0 và topology
      ↓
CSI provision/bind volume phù hợp với node được chọn
      ↓
Kubelet/CSI mount volume → Pod chạy
~~~

Nếu bạn kiểm tra PVC **trước khi Pod consumer được tạo/schedule**, việc nó chưa `Bound` có thể bình thường. Khi Pod đã chờ lâu, hãy xem `kubectl describe pvc`, events của Pod, thông tin CSI và node/topology.

### 7.3. ReadWriteOnce, ReadWriteOncePod và ReadWriteMany

| Access mode | Ý nghĩa cần hiểu | Lưu ý |
| --- | --- | --- |
| `ReadWriteOnce` (RWO) | Volume có thể được mount read-write bởi **một node** tại một thời điểm theo semantics hỗ trợ | **Không** có nghĩa bảo đảm chỉ một Pod; nhiều Pod trên cùng node vẫn có thể dùng một volume trong một số trường hợp |
| `ReadWriteOncePod` (RWOP) | Khi driver và hệ thống hỗ trợ, hạn chế volume chỉ có **một Pod** được dùng read-write trong cluster | Phụ thuộc CSI và phiên bản/sidecar tương thích; phù hợp khi cần chặn nhiều Pod cùng sử dụng |
| `ReadWriteMany` (RWX) | Có thể mount read-write từ nhiều node khi backend hỗ trợ | Không có nghĩa các ứng dụng tự đồng bộ file hay tránh race condition |
| `ReadOnlyMany` (ROX) | Có thể mount read-only trên nhiều node nếu được hỗ trợ | Không phù hợp cho replica cần ghi dữ liệu riêng |

Trong mô hình StatefulSet, **mỗi Pod được cấp một PVC riêng** ngay cả khi access mode cho phép chia sẻ rộng hơn. RWO thường đủ cho disk riêng per replica, nhưng cần giải quyết việc Pod cũ chưa detach và Pod mới có thể đang chờ attach vào node khác. Nếu yêu cầu strict single-Pod-writer, xem khả năng RWOP của driver; không tự suy rằng RWO đã cung cấp khóa ứng dụng.

### 7.4. Topology và giới hạn di chuyển Pod

Một PV có thể là disk theo **availability zone** hoặc local volume có node affinity. Khi node cũ chết:

- Controller có thể muốn tạo lại `store-0`.
- Scheduler không thể chọn node ở vùng không truy cập được volume.
- CSI có thể cần chờ detach trước khi attach sang node mới.
- Nếu storage chỉ local trên node cũ, dữ liệu không tự chuyển sang node khác.

Điều này lý giải vì sao StatefulSet + PVC **không tự đồng nghĩa high availability**. HA của database còn đòi hỏi replication giữa replica, cơ chế leader election/quorum, recovery và storage phù hợp topology.

## 8. Kích thước PVC, mở rộng dung lượng và tính bất biến của template

`volumeClaimTemplates` là **khuôn mẫu cho các PVC được tạo**, không phải một “nhóm PVC” mà bạn có thể thay đổi đồng loạt qua mọi trường.

### 8.1. Có thể thay đổi template trực tiếp không?

Không nên giả định `kubectl apply` sửa `volumeClaimTemplates[].spec.resources.requests.storage` sẽ khiến PVC của StatefulSet đang chạy tự mở rộng. Với StatefulSet, các trường có thể cập nhật của `spec` bị giới hạn và **`volumeClaimTemplates` nói chung không được sửa trực tiếp** sau khi tạo StatefulSet qua thao tác update thông thường.

Khi cần mở rộng storage, phải dùng quy trình hỗ trợ của StorageClass/CSI, thường là cập nhật **yêu cầu dung lượng của từng PVC đang tồn tại** nếu `allowVolumeExpansion: true` và driver hỗ trợ.

~~~bash
# Chỉ kiểm tra thông tin, không thay đổi dữ liệu:
kubectl -n <NAMESPACE> get pvc
kubectl -n <NAMESPACE> get pvc <PVC_NAME> -o yaml
kubectl get storageclass <STORAGE_CLASS_NAME> -o yaml
~~~

Ví dụ tăng **một PVC** từ 1 GiB lên 2 GiB (chỉ áp dụng sau khi kiểm tra support matrix và backup):

~~~bash
kubectl -n <NAMESPACE> patch pvc <PVC_NAME> --type=merge \
  -p '{"spec":{"resources":{"requests":{"storage":"2Gi"}}}}'
~~~

Kubernetes/CSI có thể xử lý mở rộng volume và filesystem qua nhiều bước; Pod có thể cần thao tác bổ sung tùy backend. Quan sát `PVC.status.capacity`, conditions, events và filesystem thực bên trong container.

**Cảnh báo:** mở rộng PVC đang tồn tại không tự chỉnh `volumeClaimTemplates` vốn bất biến. Nếu StatefulSet sau đó scale lên ordinal mới, PVC mới có thể tiếp tục nhận **dung lượng từ template cũ**. Cần thiết kế migration hoặc quy trình quản lý dung lượng đồng nhất để tránh các replica có quota khác nhau. Thu nhỏ PVC thường **không được hỗ trợ** bằng thao tác giảm requests thông thường.

### 8.2. Thay StorageClass hoặc kiến trúc storage

Không thể coi đổi một chuỗi `storageClassName` trong template là đủ để chuyển dữ liệu từ disk cũ sang disk mới. PVC đã bind có ràng buộc chặt với PV/backend; migration thường cần:

1. Xác định snapshot/backup nhất quán và khả năng restore thực tế.
2. Cấp volume/PVC mới với StorageClass phù hợp.
3. Chuyển dữ liệu bằng cơ chế phù hợp ứng dụng (replication, dump/restore, filesystem copy có quiesce).
4. Kiểm tra dữ liệu và quyền truy cập.
5. Chuyển workload sang cấu hình mới có rollback plan.

Việc thay đổi tên StatefulSet, claim template hoặc ordinal cũng có thể làm **tên PVC được yêu cầu khác đi**. Không thử “đổi tên StatefulSet rồi apply” với giả định nó sẽ tự gắn các PVC cũ.

## 9. Rolling update StatefulSet có giữ PVC không?

StatefulSet có thể cập nhật Pod template, chẳng hạn image hoặc environment, mà vẫn giữ ánh xạ storage theo ordinal. Với `updateStrategy: RollingUpdate` theo cơ chế mặc định, controller thường thay Pod **theo thứ tự ordinal giảm** và chờ Pod được cập nhật đạt Ready trước khi xử lý Pod tiếp theo (các tùy chọn update/partition và hành vi phiên bản có thể ảnh hưởng chi tiết).

~~~text
Trước update:
  store-0 (image A) → PVC data-store-0
  store-1 (image A) → PVC data-store-1

Trong update:
  store-1 (image B, Pod UID mới) → PVC data-store-1 cũ
  store-0 (image A)              → PVC data-store-0 cũ

Sau update:
  store-0 (image B) → PVC data-store-0 cũ
  store-1 (image B) → PVC data-store-1 cũ
~~~

Thay image **không tự chuyển schema dữ liệu**, không chạy migration an toàn thay ứng dụng và không đảm bảo hai phiên bản có thể đọc chung định dạng data. Cần kiểm chứng tương thích data format, protocol, replication và kế hoạch rollback.

### Một số chiến lược liên quan

- **RollingUpdate:** controller chủ động thay Pod theo quy tắc StatefulSet.
- **OnDelete:** controller không tự thay Pod chỉ vì Pod template đổi; khi người vận hành xóa Pod thích hợp, Pod mới có thể được tạo từ template hiện tại. Cần runbook rõ ràng.
- **Partitioned rolling update:** giới hạn những ordinal được tự động cập nhật để triển khai theo nhóm/canary. Phải đọc docs đúng phiên bản để hiểu phạm vi ordinal được thay.

Với `OrderedReady`, một Pod mới lỗi readiness có thể khiến rollout đứng lại. StatefulSet có thể cần **can thiệp thủ công** để phục hồi sau một Pod template lỗi; không nên mặc định chỉ rollback template là mọi Pod sẽ tự được thay đúng như Deployment. Bảo vệ dữ liệu quan trọng hơn việc ép tiến độ bằng cách xóa Pod hàng loạt.

## 10. Bài thực hành: chứng minh hai Pod có hai bộ dữ liệu riêng

Lab này tập trung vào **ghi/đọc file và vòng đời PVC**. Chỉ làm trên cluster thử nghiệm có đủ quyền và **StorageClass hỗ trợ dynamic provisioning** hoặc backend đã được chuẩn bị. Dùng namespace riêng `sts-volume-lab`.

### 10.1. Preflight cluster và StorageClass

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get storageclasses
kubectl get csidrivers
~~~

Chọn một StorageClass có khả năng cấp volume cho node đang chạy, hỗ trợ `ReadWriteOnce` và còn đủ dung lượng. Kiểm tra `reclaimPolicy` vì phần cuối sẽ dọn namespace lab; trong môi trường nhiều StorageClass, không lấy đại một class chưa được kiểm chứng.

Tạo namespace:

~~~bash
kubectl create namespace sts-volume-lab
~~~

Lưu manifest ở mục 3 thành `stateful-volume-lab.yaml`, **thay `REPLACE_WITH_STORAGE_CLASS_NAME` bằng tên thật**. Nếu không có StorageClass/CSI phù hợp, đánh dấu bước storage **BLOCKED**; không nên ép dùng `hostPath` hoặc volume tạm chỉ để lab trông có vẻ thành công.

### 10.2. Tạo StatefulSet và xác minh tên PVC

~~~bash
kubectl apply -f stateful-volume-lab.yaml
kubectl -n sts-volume-lab get statefulset,service,pods
kubectl -n sts-volume-lab get pvc
kubectl -n sts-volume-lab rollout status statefulset/store --timeout=300s
~~~

Kỳ vọng sau khi hội tụ:

~~~text
Pod: store-0   PVC: data-store-0   → Bound
Pod: store-1   PVC: data-store-1   → Bound
StatefulSet: store                → READY 2/2
~~~

Nếu `OrderedReady` và `store-0` chưa Ready, Pod `store-1` có thể chưa được tạo; vì thế PVC `data-store-1` cũng có thể chưa xuất hiện ngay. Nếu dùng StorageClass `WaitForFirstConsumer`, quan sát thời điểm PVC chuyển từ Pending sang Bound theo scheduling là một phần bình thường của quá trình.

Đọc thông tin thực tế:

~~~bash
kubectl -n sts-volume-lab get pvc \
  -o custom-columns='NAME:.metadata.name,STATUS:.status.phase,VOLUME:.spec.volumeName,CLASS:.spec.storageClassName,REQUEST:.spec.resources.requests.storage'

kubectl get pv
kubectl -n sts-volume-lab get pods -o wide
kubectl -n sts-volume-lab describe statefulset store
~~~

Với StorageClass cấp phát động, mỗi PVC thường được bind tới một PV tương ứng. Tên PV có thể là chuỗi do provisioner tạo, **không cần giống tên PVC**.

### 10.3. Ghi file riêng trên mỗi Pod

Đặt giá trị khác nhau vào cùng đường dẫn trên hai Pod:

~~~bash
kubectl -n sts-volume-lab exec store-0 -- sh -c 'echo replica-zero > /data/identity.txt; sync'
kubectl -n sts-volume-lab exec store-1 -- sh -c 'echo replica-one > /data/identity.txt; sync'
~~~

Đọc lại:

~~~bash
kubectl -n sts-volume-lab exec store-0 -- cat /data/identity.txt
kubectl -n sts-volume-lab exec store-1 -- cat /data/identity.txt
kubectl -n sts-volume-lab exec store-0 -- hostname
kubectl -n sts-volume-lab exec store-1 -- hostname
~~~

Kỳ vọng:

~~~text
store-0 /data/identity.txt → replica-zero
store-1 /data/identity.txt → replica-one
~~~

Đây là bằng chứng hai Pod có **không gian lưu trữ riêng** qua PVC của từng ordinal. Nó chưa chứng minh dữ liệu được nhân bản giữa các replica hoặc volume backend có khả năng phục hồi khỏi hỏng hóc.

### 10.4. Xóa Pod store-0 và đọc lại dữ liệu

Trước khi xóa, ghi lại UID:

~~~bash
kubectl -n sts-volume-lab get pod store-0 -o jsonpath='{.metadata.uid}{"\n"}'
kubectl -n sts-volume-lab get pvc data-store-0
~~~

Xóa đúng Pod trong namespace lab:

~~~bash
kubectl -n sts-volume-lab delete pod store-0 --wait=true
kubectl -n sts-volume-lab rollout status statefulset/store --timeout=300s
kubectl -n sts-volume-lab get pod store-0 -o jsonpath='{.metadata.uid}{"\n"}'
kubectl -n sts-volume-lab exec store-0 -- cat /data/identity.txt
~~~

Kỳ vọng: Pod mới lại có tên `store-0`, **UID thay đổi**, nhưng đọc được `replica-zero` vì PVC `data-store-0` vẫn tồn tại và được mount lại.

Nếu Pod không trở lại Ready, **không xóa PVC để “tạo lại từ đầu”**. Kiểm tra trạng thái PV/PVC, CSI attach/detach, node affinity, access mode, events và dữ liệu quan trọng trước khi thực hiện bất kỳ thao tác phá hủy nào.

### 10.5. Scale xuống rồi scale lên

Với chính sách PVC mặc định **Retain**:

~~~bash
kubectl -n sts-volume-lab scale statefulset/store --replicas=1
kubectl -n sts-volume-lab wait --for=delete pod/store-1 --timeout=180s
kubectl -n sts-volume-lab get pvc data-store-0 data-store-1
~~~

Sau scale, `store-1` bị xóa nhưng **PVC `data-store-1` vẫn còn**. Kiểm tra rõ ràng; đừng xem việc Pod biến mất là dữ liệu đã bị xóa.

Scale trở lại:

~~~bash
kubectl -n sts-volume-lab scale statefulset/store --replicas=2
kubectl -n sts-volume-lab rollout status statefulset/store --timeout=300s
kubectl -n sts-volume-lab exec store-1 -- cat /data/identity.txt
kubectl -n sts-volume-lab get pvc data-store-1
~~~

Kỳ vọng: `store-1` lại sử dụng `data-store-1` và đọc được `replica-one`. Bằng chứng này đặc biệt quan trọng vì một số người dùng nhầm `scale down` với việc dọn cả PVC. Nó đúng theo **policy Retain mặc định**; nếu cluster/StatefulSet đã cấu hình `whenScaled: Delete` thì kết quả sẽ khác và **không nên thực hiện thử nghiệm trên dữ liệu quan trọng**.

### 10.6. Kiểm tra storage backend, reclaim và retention trước khi dọn

~~~bash
kubectl -n sts-volume-lab get statefulset store -o yaml
kubectl -n sts-volume-lab get pvc -o wide
kubectl -n sts-volume-lab get pvc data-store-0 -o yaml
kubectl get pv
~~~

Trong PV liên kết, xem `spec.persistentVolumeReclaimPolicy`. Với reclaim `Delete`, xóa PVC có thể dẫn đến **xóa luôn volume backend**. Với `Retain`, volume có thể còn trên backend và cần xử lý thủ công để không rò rỉ tài nguyên/chi phí.

Chỉ khi toàn bộ dữ liệu là dữ liệu thử nghiệm **không cần giữ**:

~~~bash
kubectl delete namespace sts-volume-lab
~~~

**Cảnh báo:** lệnh trên xóa PVC trong namespace lab; việc PV/backend được giữ hay xóa tùy reclaim policy. Không làm điều tương tự trên namespace nhóm, staging hoặc production nếu chưa có phê duyệt và backup.

## 11. Điều tra lỗi provisioning, scheduling và mount

Khi StatefulSet không tạo đủ Pod hoặc Pod không vào trạng thái Ready, phân tích theo chuỗi:

~~~text
StatefulSet desired replicas
    ↓
Pod ordinal và PVC từ volumeClaimTemplates
    ↓
StorageClass / dynamic provisioner / PV binding
    ↓
Scheduler chọn node phù hợp topology
    ↓
CSI attach / mount / permission
    ↓
Container chạy, đọc/ghi dữ liệu và readiness
~~~

Những lệnh đọc an toàn:

~~~bash
kubectl -n <NAMESPACE> get statefulset <NAME> -o yaml
kubectl -n <NAMESPACE> get pods,pvc -o wide
kubectl get pv
kubectl get storageclass
kubectl get csidrivers
kubectl get csinodes
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
kubectl -n <NAMESPACE> describe pvc <PVC_NAME>
kubectl -n <NAMESPACE> describe pod <POD_NAME>
~~~

| Triệu chứng | Nghi ngờ cần kiểm tra | Cách xử lý có căn cứ |
| --- | --- | --- |
| PVC `Pending`, không có PV | StorageClass sai, thiếu default class/provisioner, quota/dung lượng backend | `describe pvc`, kiểm tra `StorageClass.provisioner` và CSI controller logs |
| PVC `Pending` với `WaitForFirstConsumer` | Đang chờ Pod consumer/scheduler topology | Kiểm tra Pod đã được tạo chưa, node/affinity/topology và Events |
| `store-1` chưa xuất hiện dù replicas=2 | `OrderedReady` đang chờ `store-0` Ready; PVC đầu hoặc Pod đầu lỗi | Điều tra ordinal thấp trước khi nghĩ controller bỏ sót |
| Pod `Pending` và `FailedScheduling` | Volume node affinity conflict, zone, capacity, taints, resources | Xem Pod events, PV nodeAffinity và node/zone phù hợp |
| Pod `ContainerCreating` lâu | CSI attach/mount, volume đang được dùng trên node cũ, CNI hoặc image | Phân biệt `FailedMount`, `FailedAttachVolume`, sandbox và image events |
| `Multi-Attach error` | Backend/RWO giới hạn attach, Pod cũ chưa detach, reschedule sang node khác | Kiểm tra Pod cũ/node cũ, CSI controller và VolumeAttachment, không force detach thiếu kiểm soát |
| Pod chạy nhưng `Permission denied` ở `/data` | UID/GID, filesystem permissions, `fsGroup`, SELinux hoặc mount options | Đối chiếu securityContext, CSI support và quyền filesystem |
| Pod tái tạo nhưng file “mất” | PVC khác tên/UID, claim bị xóa, ứng dụng ghi ngoài `mountPath`, storage backend đổi | Xem `volumeMounts`, tên claim, PV binding, policy và dữ liệu thực |
| Scale xuống khiến PVC biến mất | `whenScaled: Delete` hoặc automation dọn PVC | Kiểm tra `persistentVolumeClaimRetentionPolicy`, Events và audit trước khi scale tiếp |
| Xóa StatefulSet nhưng còn PV/PVC | Chính sách retention/reclaim cho phép giữ hoặc GC chưa xử lý xong | Phân biệt claim retention và PV reclaim, kiểm tra `deletionTimestamp`/finalizers |
| StorageClass không cho resize | `allowVolumeExpansion`, driver không hỗ trợ, PV/backend ràng buộc | Dùng migration/backup thay vì sửa template trái API |
| Replica cập nhật image nhưng lỗi schema dữ liệu | Phiên bản ứng dụng không tương thích format trên PVC cũ | Dừng rollout, kiểm tra kế hoạch migration/restore, không xóa PVC |

### 11.1. Dựa vào Events và condition, không kết luận từ một chữ Pending

PVC Pending khi `WaitForFirstConsumer` có thể là bình thường; nhưng Pod Pending do `FailedScheduling` và `volume node affinity conflict` là vấn đề topology. Với `OrderedReady`, một Pod đầu không Ready khiến Pod tiếp theo không xuất hiện. Điều này có thể tạo cảm giác StatefulSet “chỉ triển khai một replica”, trong khi nguyên nhân nằm ở Pod ordinal trước đó.

### 11.2. Đọc CSI driver và dữ liệu cấp volume

`kubectl get csidrivers` và `kubectl get csinodes` cho biết một phần thông tin driver/capability đang được đăng ký. Nếu lỗi attach/mount, cần đọc log đúng **CSI controller** và **CSI node plugin** theo bản phân phối. Không tự suy tên DaemonSet/namespace CSI khi plugin khác nhau.

Đối với lỗi quyền backend, cần kiểm tra cloud IAM/node identity, Secret của CSI driver, quyền trên hệ lưu trữ và mount option. Quyền đọc Kubernetes API của Pod không tự đảm bảo quyền đọc volume backend.

### 11.3. Không force delete Pod khi volume đang ghi

Một Pod cũ trên node mất kết nối có thể vẫn còn process ghi vào volume dù control plane không nhận được heartbeat. Nếu force delete để tạo Pod mới trên node khác mà backend không có fencing/đảm bảo single writer phù hợp, có nguy cơ split-brain và hỏng dữ liệu. Chỉ làm theo runbook của ứng dụng, storage driver và hạ tầng sau khi xác minh trạng thái node, volume attachment và khả năng fencing.

## 12. Backup, phục hồi, tính nhất quán và bảo mật dữ liệu

### 12.1. StatefulSet không nhân bản dữ liệu giữa PVC

Ba Pod có ba PVC riêng không có nghĩa ba bản dữ liệu giống nhau. Kubernetes không tự sao chép file từ `data-store-0` sang `data-store-1`. Nếu ứng dụng cần HA, nó phải có cơ chế riêng: primary/replica, quorum, log replication, consensus hoặc một hệ thống database phân tán được vận hành đúng.

### 12.2. Snapshot không tự bảo đảm backup nhất quán ở tầng ứng dụng

CSI VolumeSnapshot có thể hỗ trợ chụp trạng thái volume khi driver/backend và các CRD/controller liên quan được cài. Tuy nhiên:

- Snapshot cấp volume thường chỉ bảo đảm những ngữ nghĩa mà backend/driver cung cấp; database đang ghi có thể cần checkpoint/quiesce hoặc cơ chế backup riêng để có tính nhất quán ứng dụng.
- Snapshot của **nhiều PVC** trong một cụm database không mặc nhiên tạo thành một snapshot nhất quán xuyên replicas.
- Snapshot đặt cùng hệ backend có thể không bảo vệ khỏi sự cố mất toàn backend, lỗi quyền hoặc xóa nhầm cả snapshot.
- Phải kiểm tra **khôi phục thử** vào namespace/cluster riêng và xác minh ứng dụng đọc được dữ liệu.

Chính sách dữ liệu cần chỉ rõ RPO/RTO, mã hóa at rest/in transit, retention, off-site copy, quy trình diễn tập khôi phục và người chịu trách nhiệm.

### 12.3. SecurityContext và quyền filesystem

Ứng dụng chạy non-root có thể gặp `Permission denied` khi mount PVC do file ownership/GID trên backend không phù hợp. Tùy CSI driver và filesystem, có thể cân nhắc các trường trong `securityContext` như `runAsUser`, `runAsGroup` và `fsGroup`. Nhưng hành vi áp dụng `fsGroup` còn phụ thuộc driver, `CSIDriver.fsGroupPolicy`, mount options và cơ chế volume cụ thể.

Không giải quyết bằng cách `chmod -R 777` toàn bộ volume production. Điều đó tạo lỗ hổng quyền truy cập và có thể tốn thời gian với filesystem lớn. Ưu tiên đặt quyền sở hữu, group, securityContext và cấu hình CSI đúng theo mô hình ứng dụng.

### 12.4. Không tiết lộ dữ liệu qua debug

Các lệnh `kubectl exec`, `kubectl cp`, log và thao tác snapshot có thể làm lộ file database, token hoặc dữ liệu cá nhân. Áp dụng RBAC tối thiểu cho `pods/exec`, `pods/log`, PVC/Secret; kiểm soát quyền cloud/storage backend và tránh đưa nội dung volume vào log công khai.

## 13. Kịch bản vận hành: yêu cầu, quyết định và rủi ro

### Kịch bản A: Pod store-0 bị xóa và tạo lại

**Quyết định:** không cấp PVC mới nếu `data-store-0` vẫn tồn tại và có thể mount; StatefulSet tái sử dụng claim cũ.  
**Kiểm tra:** Pod UID thay đổi, tên PVC và PV binding không đổi, nội dung file giữ nguyên.  
**Rủi ro:** Pod cũ chưa detach, node/zone không truy cập volume hoặc ứng dụng khởi động với format data không tương thích.

### Kịch bản B: Scale từ 3 xuống 1 trong giờ thấp tải

**Quyết định:** đọc `whenScaled` trước. Nếu mục đích chỉ tạm giảm replica và có thể scale lên lại, `Retain` là lựa chọn an toàn hơn về mặt giữ dữ liệu.  
**Kiểm tra:** PVC của ordinal 1 và 2 còn hay không, PV reclaim policy và backup hiện có.  
**Rủi ro:** `whenScaled: Delete` có thể dẫn đến xóa volume khi giảm replicas; ứng dụng có thể cần thao tác loại thành viên khỏi cluster trước khi scale.

### Kịch bản C: Muốn tăng dung lượng tất cả các replica

**Quyết định:** kiểm tra `allowVolumeExpansion`, CSI support và mức sử dụng thực; lập kế hoạch mở rộng từng PVC.  
**Kiểm tra:** tất cả PVC đã yêu cầu và thực nhận dung lượng mới, filesystem được mở rộng, quy trình thay Pod/scale lên về sau dùng đúng capacity.  
**Rủi ro:** thay template trực tiếp thường không được hỗ trợ; mở rộng PVC cũ không làm template cho ordinal mới tự tăng.

### Kịch bản D: Xóa ứng dụng sau khi kết thúc một môi trường

**Quyết định:** xác định môi trường có cần giữ/khôi phục dữ liệu không, kiểm tra `whenDeleted`, PV reclaim, backup và chính sách xóa namespace.  
**Kiểm tra:** danh sách PVC/PV/backend volume và snapshot được ghi nhận trước khi xóa.  
**Rủi ro:** xóa namespace sau khi StatefulSet Retain vẫn có thể xóa PVC và backend nếu reclaim `Delete`.

### Kịch bản E: Replica 1 không thể chạy trên node mới

**Quyết định:** điều tra `FailedAttachVolume`, `Multi-Attach`, topology và zone trước khi force-delete Pod cũ.  
**Kiểm tra:** volume attachment, PV node affinity, CSI node/controller logs, node cũ đã ngừng ghi.  
**Rủi ro:** double-writer, split-brain hoặc mount không nhất quán gây hỏng dữ liệu.

## 14. Câu hỏi tự kiểm tra

**1. StatefulSet tên `store` có claim template `data` và replicas=3. Tên PVC mặc định là gì?**  
`data-store-0`, `data-store-1` và `data-store-2`. Mỗi PVC phục vụ Pod cùng ordinal tương ứng.

**2. Xóa `store-0` rồi StatefulSet tạo Pod mới. Pod mới có cùng UID không?**  
Không. Pod mới có thể dùng lại tên `store-0` nhưng có UID mới; PVC `data-store-0` còn tồn tại sẽ được tái sử dụng.

**3. Scale từ hai replica xuống một replica có xóa PVC của ordinal 1 không?**  
Theo chính sách mặc định `whenScaled: Retain` thì **không**. Nếu cấu hình `whenScaled: Delete` ở phiên bản hỗ trợ, controller sẽ xử lý xóa PVC phù hợp.

**4. Khi StatefulSet `whenDeleted: Retain`, xóa cả namespace có chắc không mất volume không?**  
Không. Namespace deletion xóa PVC namespaced; PV/backend chịu chính sách reclaim, có thể là `Delete`.

**5. ReadWriteOnce có bảo đảm tuyệt đối chỉ một Pod ghi vào volume không?**  
Không. RWO chủ yếu là giới hạn mount read-write theo node, không phải single-Pod exclusivity. Có thể cân nhắc RWOP nếu CSI/cluster hỗ trợ và ứng dụng yêu cầu.

**6. Vì sao PVC còn Pending khi StorageClass dùng WaitForFirstConsumer?**  
Nó có thể đang chờ Pod được scheduler chọn node/topology. Cần đọc events của PVC, Pod và thông tin provisioning trước khi kết luận lỗi.

**7. Pod store-1 không xuất hiện, trong khi replicas=2. Kiểm tra gì trước?**  
Với `OrderedReady`, xem `store-0` đã được tạo và Ready chưa; nếu không, controller có thể chưa chuyển sang ordinal 1.

**8. Có thể sửa `volumeClaimTemplates` từ 1Gi lên 10Gi để mở rộng mọi PVC đang chạy không?**  
Không nên giả định: template là trường thường bất biến khi update StatefulSet. Cần thực hiện quy trình mở rộng PVC theo StorageClass/CSI; còn phải quản lý template cho các ordinal mới.

**9. PVC `Bound` có chứng minh Pod đã mount volume và ghi file được không?**  
Chưa. Cần xem Pod events, CSI attach/mount, trạng thái container và thử ghi/đọc theo quyền thích hợp.

**10. StatefulSet có ba PVC có tự tạo ba bản sao của database không?**  
Không. Mỗi PVC độc lập; replication/quorum là trách nhiệm của database hoặc tầng ứng dụng.

**11. Xóa PVC khi PV reclaimPolicy=Retain thì PV tự được PVC mới cùng tên sử dụng không?**  
Không mặc nhiên. PV thường chuyển trạng thái Released và còn claimRef; quá trình tái sử dụng cần quy trình quản trị và kiểm chứng dữ liệu rõ ràng.

**12. Vì sao không nên force-delete Pod lưu dữ liệu trên node mất kết nối?**  
Node cũ có thể vẫn ghi; Pod mới mount volume từ nơi khác có thể gây double-writer hoặc split-brain nếu backend/app không có fencing an toàn.

## 15. Bảng ghi nhớ và tài liệu tham khảo

| Cần nhớ | Quy tắc hoặc lệnh |
| --- | --- |
| Tên Pod của StatefulSet | `<statefulSetName>-<ordinal>` |
| Tên PVC từ claim template | `<templateName>-<statefulSetName>-<ordinal>` |
| Claim template | `StatefulSet.spec.volumeClaimTemplates[]` |
| Gắn claim vào container | `spec.template.spec.containers[].volumeMounts[]` với tên claim template |
| Retention khi xóa StatefulSet | `persistentVolumeClaimRetentionPolicy.whenDeleted` |
| Retention khi scale xuống | `persistentVolumeClaimRetentionPolicy.whenScaled` |
| Default retention | `Retain` / `Retain` |
| Xử lý PV khi PVC bị xóa | `PV.spec.persistentVolumeReclaimPolicy` |
| StorageClass được chọn | `PVC.spec.storageClassName` |
| Chế độ bind liên quan topology | `StorageClass.volumeBindingMode` |
| Xem StatefulSet và Pod | `kubectl get statefulset,pods -n <NAMESPACE>` |
| Xem PVC và PV | `kubectl get pvc -n <NAMESPACE>` / `kubectl get pv` |
| Kiểm tra provisioning/mount | `kubectl describe pvc` / `kubectl describe pod` |
| Kiểm tra CSI | `kubectl get csidrivers,csinodes` |
| Thử persistence | Ghi file, thay Pod/scale rồi đọc lại qua cùng PVC |

Tài liệu chính thức để đối chiếu theo phiên bản Kubernetes và driver đang sử dụng:

- [StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/) — Pod identity, volumeClaimTemplates, lifecycle, update strategy và PVC retention.
- [Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — PV/PVC binding, access modes, reclaim, resize và quản lý volume.
- [Storage Classes](https://kubernetes.io/docs/concepts/storage/storage-classes/) — dynamic provisioning, WaitForFirstConsumer và reclaimPolicy.
- [CSI Volume Drivers](https://kubernetes-csi.github.io/docs/) — CSI architecture, capabilities, snapshot và các thành phần sidecar.
- [Volume Snapshots](https://kubernetes.io/docs/concepts/storage/volume-snapshots/) — VolumeSnapshot CRD/controller và thao tác snapshot.
- [StatefulSet Basics](https://kubernetes.io/docs/tutorials/stateful-application/basic-stateful-set/) — thực hành nhận diện Pod và storage ổn định.

**Kết luận:** `volumeClaimTemplates` là cầu nối giữa **danh tính ổn định theo ordinal của StatefulSet** và **PVC riêng cho từng Pod**. Nó cho phép Pod được thay thế mà tiếp tục truy cập volume trước đó nếu claim/backend còn hợp lệ, nhưng không tự cung cấp backup, replication hay bảo đảm failover xuyên node/zone. Vận hành an toàn đòi hỏi hiểu đồng thời **PVC retention**, **PV reclaim**, **CSI/topology**, **readiness**, **backup/restore** và hậu quả của mọi thao tác scale hoặc delete.
