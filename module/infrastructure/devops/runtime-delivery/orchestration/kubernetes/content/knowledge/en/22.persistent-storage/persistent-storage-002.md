# Khác biệt cấp phát tĩnh với cấp phát động qua CSI

Bạn triển khai ứng dụng xử lý đơn hàng trên Kubernetes. Pod ghi dữ liệu vào `/data`, sau đó bị thay thế khi Deployment cập nhật hoặc node gặp sự cố. Nếu dữ liệu chỉ ở writable layer của container hoặc `emptyDir`, dữ liệu có thể biến mất cùng Pod. Khi cần vòng đời dữ liệu độc lập với Pod, Kubernetes cung cấp **PersistentVolume (PV)**, **PersistentVolumeClaim (PVC)** và **StorageClass**, kết hợp hệ thống lưu trữ qua **Container Storage Interface (CSI)**.

Có hai con đường đáp ứng nhu cầu PVC:

- **Cấp phát tĩnh (static provisioning):** người quản trị/hệ thống hạ tầng **đã tạo volume trong backend** và tạo **PV** đại diện cho volume đó. PVC tương thích được bind vào PV có sẵn.
- **Cấp phát động (dynamic provisioning):** người dùng tạo **PVC** chọn một **StorageClass**. CSI provisioner điều phối CSI driver **tạo volume mới theo yêu cầu**, tạo PV tương ứng và bind PVC.

Khác biệt **không phải** “tĩnh dùng PV, động chỉ dùng PVC”: **cả hai đều dùng PV và PVC** trong mô hình bền vững thông thường. Khác biệt nằm ở **ai tạo backend volume, khi nào tạo, tham số và trách nhiệm dọn dữ liệu**.

Bài thuộc chương **Lưu trữ bền vững** của module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, gắn với mục tiêu điều phối Kubernetes từ Pod/Deployment/Service tới networking, storage, scheduling, RBAC, autoscaling; triển khai, cập nhật, giám sát và khắc phục sự cố theo nguyên tắc **trạng thái mong muốn và vận hành an toàn**.

**Kết thúc bài, bạn có thể:**

- Giải thích đường đi **Pod → PVC → PV → CSI → backend storage**.
- Phân biệt **pre-provisioned CSI PV** với **CSI dynamic provisioning qua StorageClass**.
- Viết manifest PV/PVC tĩnh có `csi.driver`, `volumeHandle` và binding class phù hợp.
- Đọc StorageClass `provisioner`, `parameters`, `volumeBindingMode`, `reclaimPolicy` và `allowVolumeExpansion`.
- Nắm matching giữa PV/PVC theo capacity, accessModes, volumeMode, class, selector, claimRef và topology.
- Phân tích `Immediate` so với `WaitForFirstConsumer` khi lưu trữ bị ràng buộc node/zone.
- Dự đoán hậu quả của xóa Pod/PVC/PV và sự khác nhau giữa reclaim `Retain` với `Delete`.
- Điều tra PVC Pending, ProvisioningFailed, Multi-Attach, mount lỗi, thiếu quota và volume resize.
- Tự thực hành với một PVC động nhỏ trong namespace riêng và kiểm chứng **dữ liệu còn khi tạo lại Pod**.

> **Quy tắc:** PVC khai báo **nhu cầu**, PV đại diện **volume cụ thể**, StorageClass mô tả **chính sách cấp phát**, CSI driver là cầu nối với **backend**. Volume bền không tự đồng nghĩa backup, replication hay bảo đảm tính nhất quán dữ liệu của ứng dụng.

## 1. Các thành phần và ranh giới trách nhiệm

~~~mermaid
flowchart TB
    APP["Ứng dụng: /data"] --> POD["Pod: volumeMount"]
    POD --> CLAIM["PVC: request, accessModes, class"]
    CLAIM --> PV["PV: capacity, CSI handle, reclaim"]
    PV --> CSI["CSI node/controller operations"]
    CSI --> BACKEND["Storage backend: block/file/cloud/NAS"]
    SC["StorageClass"] -.->|"Dynamic provisioning"| PROV["CSI external-provisioner"]
    PROV -.->|"Tạo PV cho volume mới"| PV
    SCHED["Scheduler"] -.->|"Node/zone, WFFC"| PROV
~~~

| Đối tượng | Phạm vi API | Ai thường tạo? | Vai trò |
| --- | --- | --- | --- |
| **PVC** | Namespaced | App/platform team | Xin storage capacity, accessModes, volumeMode, StorageClass |
| **PV** | Cluster-scoped | Admin (tĩnh) hoặc provisioner (động) | Đại diện volume cụ thể có backend identity |
| **StorageClass** | Cluster-scoped | Storage/platform admin | Quy định cách tạo volume mới, binding/reclaim/expansion |
| **CSIDriver** | Cluster-scoped | CSI installer, storage platform | Thông báo một số tính năng của CSI driver |
| **CSI controller/node components** | Thành phần hạ tầng | Storage/platform admin | Create/delete, attach, stage/publish, expand nếu được hỗ trợ |
| **Pod** | Namespaced | Controller/app | Mount PVC và thực hiện I/O |

### 1.1. Mount vào đúng đường dẫn mới có dữ liệu bền

~~~yaml
volumes:
  - name: data
    persistentVolumeClaim:
      claimName: data-claim
containers:
  - name: app
    image: docker.io/library/busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    volumeMounts:
      - name: data
        mountPath: /data
~~~

`/data` được mount từ PVC; dữ liệu ứng dụng ghi vào một path khác như `/var/tmp` trong container không tự được bảo vệ bởi PVC. `emptyDir` sống theo vòng đời Pod, khác volume bền được quản lý độc lập. Một **PVC thuộc namespace** và Pod cần tham chiếu PVC ở **cùng namespace**; app thường không cần biết volumeHandle hay cloud credentials của PV.

### 1.2. CSI không đồng nghĩa dynamic

CSI là giao diện cho storage driver, **không phải một chế độ cấp phát duy nhất**. CSI driver có thể:

1. Nhận **volume đã tồn tại** khi PV tĩnh chứa `spec.csi.volumeHandle`.
2. **Tạo volume mới** khi external-provisioner xử lý PVC qua StorageClass và gọi CSI `CreateVolume`.
3. Thực hiện attach/mount/detach, resize, snapshot nếu driver/backend có capability.

Do đó, nói “static là legacy/in-tree, dynamic là CSI” là sai. CSI hỗ trợ cả static lẫn dynamic khi driver có tính năng cần thiết.

## 2. Static vs dynamic: bảng so sánh thực tiễn

| Tiêu chí | Static provisioning | Dynamic provisioning qua CSI |
| --- | --- | --- |
| Volume backend được tạo lúc nào? | **Trước** PV/PVC binding | **Khi** PVC yêu cầu và đủ điều kiện |
| Ai tạo PV? | Admin/hệ thống hạ tầng | CSI external-provisioner |
| StorageClass bắt buộc? | **Không**; PV/PVC có thể classless | **Có** trong mô hình dynamic thông thường |
| Có dùng CSI? | Có, với CSI handle của volume có sẵn | Có, với StorageClass chọn CSI driver |
| Topology | Admin mô tả và bảo đảm volume/node/zone khớp | Scheduler/provisioner phối hợp tùy binding mode |
| Dung lượng/performance | Đã được cung cấp ở backend | Theo PVC request và driver-specific parameters |
| Self-service | Admin cần chuẩn bị và quản lý inventory | Thường tự động khi StorageClass/driver sẵn sàng |
| Reclaim | PV policy do admin quyết định, hay dùng Retain | PV mới nhận reclaim policy từ StorageClass, mặc định thường Delete |
| Rủi ro | Sai volumeHandle, reuse nhầm dữ liệu, mismatch topology | Quota/cost, chọn nhầm class, xóa claim làm mất backend nếu Delete |
| Use case | Adopt volume có sẵn, migration/recovery, lưu trữ được cấp trước | Workload thông thường, CI/staging, StatefulSet replicas |

~~~text
STATIC:
Admin tạo backend volume → tạo PV CSI trỏ volume đó
    → App tạo PVC phù hợp → PV/PVC Bound → Pod mount volume

DYNAMIC:
Platform cài CSI + StorageClass → App tạo PVC
    → Provisioner gọi CreateVolume → PV được tạo tự động
    → PV/PVC Bound → Pod mount volume
~~~

**Bound không có nghĩa Pod đã mount thành công**. Mount có thể còn phụ thuộc attach limits, CSI node agent, filesystem, node topology và quyền đọc/ghi file.

## 3. Cấp phát tĩnh: PV đại diện volume có sẵn

### 3.1. Chuẩn bị backend trước khi khai báo PV

Storage owner cần xác minh volume đã tồn tại, thuộc đúng account/project/region/zone, có dung lượng và giao thức phù hợp, không đang bị workload khác sử dụng sai mục đích. Cần ghi nhận:

- **CSI driver name** được cài thực tế và khả năng hỗ trợ static volumes.
- **volumeHandle** chính xác do driver/backend cung cấp; không tự đoán từ tên PV.
- Filesystem hoặc raw block, accessModes, topology/attach, encryption và permissions.
- Chính sách reclaim, ownership, backup và cleanup sau khi PVC bị xóa.

Tham chiếu sai volumeHandle hoặc format lại một volume đang có dữ liệu có thể gây **mất dữ liệu không thể khôi phục**. Vì vậy ví dụ PV bên dưới **chỉ là tài liệu, không phải file apply trực tiếp**.

### 3.2. PV tĩnh dùng CSI

~~~yaml
apiVersion: v1
kind: PersistentVolume
metadata:
  name: static-csi-pv-demo
spec:
  capacity:
    storage: 10Gi
  volumeMode: Filesystem
  accessModes:
    - ReadWriteOnce
  persistentVolumeReclaimPolicy: Retain
  storageClassName: ""
  csi:
    driver: REPLACE_WITH_INSTALLED_CSI_DRIVER_NAME
    volumeHandle: REPLACE_WITH_PRECREATED_VOLUME_ID
    fsType: ext4
~~~

Giải thích:

- `capacity.storage: 10Gi` tham gia matching PVC và phải nhất quán với volume thực.
- `volumeMode: Filesystem` sử dụng filesystem; `fsType: ext4` chỉ phù hợp khi OS/driver/backend hỗ trợ. Đừng format volume có dữ liệu sẵn.
- `accessModes: ReadWriteOnce` biểu diễn khả năng volume read-write theo node, **không bảo đảm chỉ một Pod**.
- `persistentVolumeReclaimPolicy: Retain` giữ backend khi PVC bị xóa để admin quyết định reclaim.
- `storageClassName: ""` là **classless**; ghép với PVC explicit empty string.
- `csi.driver` và `csi.volumeHandle` là định danh để driver tìm **volume đã được cấp trước**, không yêu cầu CSI tạo volume mới.

Một số driver cần `volumeAttributes`, secrets references, `nodeAffinity` hoặc thông tin filesystem khác; **không có manifest CSI PV tĩnh dùng cho mọi vendor**.

### 3.3. PVC tương ứng với PV tĩnh

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: static-data
  namespace: storage-static-lab
spec:
  storageClassName: ""
  volumeName: static-csi-pv-demo
  volumeMode: Filesystem
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 10Gi
~~~

`volumeName` yêu cầu bind tới PV cụ thể. Những ràng buộc như **StorageClass, accessModes, volumeMode và kích thước** vẫn phải tương thích; `volumeName` không vượt qua chúng và không thể biến PV không tồn tại thành backend volume. PVC có thể `Pending` khi PV đang bound vào claim khác, có claimRef reserve khác hoặc các thuộc tính không khớp.

Trong cặp classless:

~~~text
PV:  storageClassName: ""
PVC: storageClassName: ""
~~~

**Tại sao explicit empty string?** Nếu PVC **bỏ** `storageClassName`, default StorageClass của cluster có thể được gắn vào PVC, khiến claim không match PV classless như chủ ý. Chuỗi rỗng `""` thể hiện không yêu cầu dynamic StorageClass default.

### 3.4. Static PV vẫn có thể dùng tên StorageClass

Một PV được admin tạo trước có thể khai báo `storageClassName: premium-csi` và match PVC cùng class. Điểm khác biệt vẫn là backend volume/PV **đã tồn tại trước**. Không nhìn `storageClassName` khác rỗng rồi khẳng định PV là dynamic.

### 3.5. `claimRef` và dữ liệu cũ

PV có thể giữ `spec.claimRef` chỉ rõ namespace/name/UID của claim. Với PV `Retain`, khi PVC bị xóa PV thường vào `Released` nhưng còn claimRef để ngăn claim khác tự bind dữ liệu của chủ cũ. Không xóa claimRef để “reuse nhanh” khi chưa có **data sanitization/ownership review**. Việc gán volume cho một tenant khác không chỉ là chỉnh YAML.

### 3.6. Local PV không đồng nghĩa CSI dynamic

StorageClass `provisioner: kubernetes.io/no-provisioner` thường dùng với **local PV static**, có thể kết hợp `volumeBindingMode: WaitForFirstConsumer` và `PV.spec.nodeAffinity`. Local PV không tự chuyển dữ liệu sang node khác khi node hỏng; cần phân biệt với CSI cloud/network-backed storage. `hostPath` không nên được chọn làm mô hình storage bền vững cho production nhiều node.

## 4. Cấp phát động: StorageClass và CSI provisioner

### 4.1. StorageClass minh họa

~~~yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: app-csi-example
provisioner: REPLACE_WITH_INSTALLED_CSI_DRIVER_NAME
reclaimPolicy: Delete
volumeBindingMode: WaitForFirstConsumer
allowVolumeExpansion: true
parameters: {}
# Thay map rỗng bằng parameters theo CSI driver thực tế nếu cần.
# Không tự đoán tên key hoặc giá trị cloud/storage.
~~~

**KHÔNG apply nguyên văn** vì tên driver là placeholder. `provisioner` phải khớp CSI driver được cluster cài; `parameters` phụ thuộc vendor. Không có tham số chung `type: ssd` hay `encrypted: true` hoạt động với mọi CSI driver.

| StorageClass field | Ý nghĩa | Điểm dễ sai |
| --- | --- | --- |
| `provisioner` | Định danh CSI provisioner/driver | Chọn tên không tồn tại khiến PVC không được provision |
| `parameters` | Tùy chọn backend: tier, encryption, topology... theo driver | Copy tham số cloud/vùng khác |
| `reclaimPolicy` | Chính sách dùng để khởi tạo PV dynamic | Mặc định thường `Delete`, có thể xóa đĩa khi xóa PVC |
| `volumeBindingMode` | Thời điểm bind/provision | `Immediate` hoặc `WaitForFirstConsumer` |
| `allowVolumeExpansion` | Cho phép request tăng size | Vẫn cần driver/FS hỗ trợ |
| `mountOptions` | Mount flags cho PV được tạo | Flag không hỗ trợ có thể gây mount fail |
| `allowedTopologies` | Phạm vi topology phù hợp | Không thay node placement/application affinity |

Không chỉnh/xóa StorageClass đang được workloads khác sử dụng để thử nghiệm. Một số field không thể cập nhật tùy API; thay StorageClass cũng không tự sửa PV đã tồn tại.

### 4.2. PVC yêu cầu provision volume mới

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: data
  namespace: storage-dynamic-lab
spec:
  storageClassName: REPLACE_WITH_EXISTING_STORAGECLASS_NAME
  volumeMode: Filesystem
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
~~~

Trình tự khái quát:

1. API server lưu PVC và gắn class được yêu cầu.
2. Bộ điều khiển binding/provisioning xét PV có sẵn phù hợp và chính sách class.
3. CSI external-provisioner, khi đến thời điểm được phép, gọi CSI `CreateVolume` với capacity, parameters và topology.
4. Backend tạo volume và trả volume ID/attributes; provisioner tạo PV mới trỏ tới CSI volumeHandle.
5. PV và PVC vào `Bound`; Pod consumer được đặt node phù hợp và driver xử lý attach/mount.

**Nếu đã có PV tĩnh phù hợp**, PVC cùng StorageClass có thể bind PV đó thay vì tạo volume mới. Dynamic provisioning là khả năng của class, không phải cam kết mọi PVC cùng class đều gây `CreateVolume`.

### 4.3. CSI sidecars và trách nhiệm

| Thành phần | Chức năng | Bắt buộc trong mọi driver? |
| --- | --- | --- |
| CSI controller | Backend operations như Create/DeleteVolume | Tùy capabilities |
| **External-provisioner** | Theo dõi claim và điều phối CSI volume creation/deletion | Cần cho dynamic CSI thông thường |
| External-attacher | VolumeAttachment / attach-detach nếu driver yêu cầu | Không nếu không có controller attach |
| CSI node component | NodeStage/NodePublish hoặc volume publish theo driver | Cần để volume sử dụng được trên node |
| External-resizer | Xử lý expansion qua CSI khi hỗ trợ | Không cho driver không hỗ trợ resize |
| Snapshot controller + external-snapshotter | VolumeSnapshot lifecycle | Không cần cho PVC cơ bản |
| Node driver registrar | Đăng ký CSI driver với kubelet khi triển khai dạng node plugin | Tùy deployment architecture |

~~~mermaid
sequenceDiagram
    participant U as Application
    participant A as Kubernetes API
    participant P as CSI external-provisioner
    participant D as CSI driver/backend
    participant S as Scheduler
    participant N as Kubelet/CSI node
    U->>A: Tạo PVC chọn StorageClass
    A-->>P: Claim cần provision
    Note over P,S: Immediate hoặc đợi Pod consumer theo WFFC
    P->>D: CreateVolume(capacity, parameters, topology)
    D-->>P: volume ID
    P->>A: Tạo PV CSI và bind PVC
    U->>A: Tạo Pod dùng PVC
    S->>A: Chọn node phù hợp
    N->>D: Attach nếu driver cần
    N->>N: NodeStage/NodePublish/mount theo driver
~~~

Sơ đồ mô tả logic, **không phải thứ tự tuyệt đối cho WFFC**: với WFFC, Pod/scheduler tham gia **trước** CreateVolume. Một số CSI calls là optional, và hệ thống CSI thực tế dùng các Kubernetes controllers/sidecars khác nhau để phối hợp. Bound không đồng nghĩa app chắc chắn đọc/ghi được.

## 5. PV/PVC binding: điều kiện tương thích

Một PV thông thường bind với **một PVC tại một thời điểm**. Nhưng **nhiều Pods** có thể mount **cùng một PVC** nếu accessModes, backend và điều kiện node cho phép. Không suy từ 1 PV↔1 PVC rằng 1 PV chỉ có 1 Pod được nhìn thấy.

| Tiêu chí | PV | PVC | Lỗi khi không khớp |
| --- | --- | --- | --- |
| Capacity | `spec.capacity.storage` | `resources.requests.storage` | PV nhỏ hơn yêu cầu |
| Access modes | `accessModes` | `accessModes` | PV không đáp ứng requested modes |
| StorageClass | `storageClassName` | `storageClassName` | Class khác nhau |
| Volume mode | Filesystem hoặc Block | Filesystem hoặc Block | Mismatch hoặc driver không hỗ trợ |
| Selector | PV labels | PVC `selector` | Không có PV có nhãn phù hợp |
| Binding target | PV `claimRef` | PVC `volumeName` | PV đã dành cho claim khác/không phù hợp |
| Topology | PV `nodeAffinity`, driver topology | Pod constraints | PV Bound nhưng không có node có thể mount |
| Backend | CSI driver/volume tồn tại | Pod consumer | PVC Bound nhưng attach/mount fail |

### 5.1. PV lớn hơn claim không tự chia cho nhiều claims

PVC xin **5Gi** có thể bind PV **10Gi** nếu thuộc tính khác phù hợp. Phần capacity dư không tự trở thành PV mới để bind PVC khác. Đây vẫn là binding một-một.

### 5.2. PVC selector và dynamic provisioning

`PVC.spec.selector` thường tìm PV có nhãn tương ứng. Với dynamic provisioning truyền thống của Kubernetes, PVC có **non-empty selector không được dynamic provision**. Vì thế không thêm selector để “chọn SSD”; muốn yêu cầu tier cần chọn **StorageClass có parameters** do platform công bố.

### 5.3. volumeName không bỏ qua yêu cầu kỹ thuật

`PVC.spec.volumeName` định danh PV được mong muốn và thường dùng static binding. Nó không cho phép vượt qua class/volumeMode/access modes/capacity mismatch, cũng không tạo backend volume còn thiếu.

## 6. storageClassName: bỏ field khác `""`

| PVC declaration | Ý nghĩa | Hệ quả |
| --- | --- | --- |
| Bỏ `storageClassName` | Cho admission/defaulting chọn default StorageClass nếu có | Có thể bị thêm class mặc định |
| `storageClassName: ""` | Không chọn class, không dùng default dynamic class | Phù hợp static classless PV |
| `storageClassName: approved-csi` | Chọn class cụ thể | Có thể bind PV cùng class hoặc dynamic provision |
| `storageClassName: wrong-class` | Chọn class không tồn tại/không phù hợp | Có thể Pending hoặc không provision |

**Retroactive defaulting:** trên các phiên bản Kubernetes hỗ trợ, PVC **bỏ field** khi chưa có default class có thể được gán class mặc định khi class xuất hiện sau. PVC explicit `storageClassName: ""` không nên bị gán lại qua cơ chế ấy. Điều này khiến explicit empty string đặc biệt quan trọng khi chuẩn bị static PV.

Nếu cluster có nhiều default StorageClasses do quá trình chuyển đổi, admission có các quy tắc chọn mặc định theo phiên bản, nhưng platform không nên để cấu hình mập mờ lâu dài. Kiểm tra:

~~~bash
kubectl get storageclasses
kubectl get storageclasses -o yaml
kubectl get pvc -A
~~~

Không sửa default class của cluster dùng chung chỉ để thử claim. Với lab, chọn class **tường minh**.

## 7. Immediate và WaitForFirstConsumer

### 7.1. Immediate

~~~yaml
volumeBindingMode: Immediate
~~~

Provisioning/binding có thể xảy ra **ngay khi PVC được tạo**, không đợi Pod consumer. Phù hợp backend không bị ràng buộc node/zone hoặc topology đơn giản. Với volume cloud theo zone, provisioning trước khi biết Pod sẽ schedule ở đâu có thể khiến **PV ở zone A nhưng Pod bị constraints vào zone B** và Pod Pending.

### 7.2. WaitForFirstConsumer (WFFC)

~~~yaml
volumeBindingMode: WaitForFirstConsumer
~~~

WFFC trì hoãn provisioning/binding cho tới lúc có Pod consumer. Scheduler cân nhắc CPU/memory, affinity, taints, topology cùng volume constraints để chọn node phù hợp, sau đó provisioner có thể tạo volume ở topology tương ứng.

~~~mermaid
flowchart TD
    PVC["PVC Pending với WFFC"] --> POD["Pod sử dụng claim"]
    POD --> SCH["Scheduler chọn node/topology"]
    SCH --> PROV["Provisioner tạo volume trong zone phù hợp"]
    PROV --> PV["PV/PVC Bound"]
    PV --> MOUNT["Pod mount volume"]
~~~

**PVC Pending trước khi Pod xuất hiện có thể là hành vi bình thường**, không phải tự động là CSI lỗi. Nếu Pod không schedule vì node resources/taints/affinity, provisioning có thể chưa bắt đầu.

### 7.3. Tránh đặt `spec.nodeName` khi WFFC

Chỉ định `spec.nodeName` trực tiếp có thể bypass scheduler, khiến WFFC không được kích hoạt đúng. Nếu cần chọn node trong cluster thử nghiệm, sử dụng `nodeSelector`/nodeAffinity để scheduler vẫn có cơ hội xử lý:

~~~yaml
# Trích PodSpec minh họa: node phải có label thực tế phù hợp.
spec:
  nodeSelector:
    kubernetes.io/hostname: approved-node-name
~~~

WFFC không đảm bảo có storage capacity hoặc quota đủ, và driver vẫn phải hỗ trợ topology thích hợp. Với **static PV**, WFFC giúp matching/scheduling theo PV nodeAffinity nhưng không tạo volume mới và không “sửa” một PV đã gắn sai zone.

## 8. AccessModes, volumeMode và node topology

| Access mode | Ý nghĩa | Điều không được suy |
| --- | --- | --- |
| **ReadWriteOnce (RWO)** | Volume có thể mount read-write bởi **một node** tại một thời điểm theo mode | Không tự giới hạn chỉ một Pod; cùng node có thể có nhiều Pods dùng một PVC |
| **ReadOnlyMany (ROX)** | Có thể mount read-only từ nhiều nodes nếu storage hỗ trợ | Không biến backend dữ liệu thành immutable |
| **ReadWriteMany (RWX)** | Có thể mount read-write từ nhiều nodes nếu storage hỗ trợ | Không tự cung cấp lock/transaction consistency |
| **ReadWriteOncePod (RWOP)** | Mount read-write bởi tối đa một Pod khi CSI/cluster hỗ trợ | Không phải mode được mọi storage driver hỗ trợ |

### 8.1. Filesystem và Block

`volumeMode: Filesystem` dành cho mount filesystem qua `volumeMounts.mountPath`. `volumeMode: Block` phục vụ raw block device và thường dùng `volumeDevices.devicePath`. Không thay đổi tùy tiện mode của volume đang chứa dữ liệu: thao tác format/raw write có thể gây mất dữ liệu.

### 8.2. Permission không phải access mode

PV/PVC `Bound` và RWO không bảo đảm process có thể ghi `/data`. UID/GID, `fsGroup`, SELinux, filesystem ownership, mount flags và CSI driver có thể gây `Permission denied`.

~~~yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  fsGroup: 10001
~~~

Ví dụ này cần điều chỉnh theo image/CSI implementation. `fsGroup` support và ownership changes có thể phụ thuộc `CSIDriver.spec.fsGroupPolicy`; không dùng `chmod -R 777` trên dữ liệu production như một phương án mặc định.

### 8.3. RWO và Multi-Attach

~~~text
Pod cũ node A  ── attached ── Cloud block volume RWO
Pod mới node B ── muốn attach ── Multi-Attach / chờ detach
~~~

Storage có thể giới hạn số node cùng attach. Khi app cũ hoặc node A vẫn đang ghi, force-delete Pod để ép node B attach có thể gây **split-brain/data corruption**. Cần điều tra attach/detach, node status và thực hiện fencing/runbook storage backend.

## 9. ReclaimPolicy: xóa Pod không giống xóa dữ liệu

### 9.1. Vòng đời riêng biệt

~~~text
Xóa Pod:
  PVC/PV thường vẫn còn; Pod mới có thể sử dụng lại PVC.

Xóa PVC:
  PV được giải phóng theo lifecycle; reclaim policy quyết định cleanup.

Xóa PV:
  Backend behavior phụ thuộc CSI/provisioner/finalizers/reclaim.

Xóa backend volume:
  Dữ liệu có thể mất vĩnh viễn nếu không có backup.
~~~

### 9.2. Retain

~~~yaml
persistentVolumeReclaimPolicy: Retain
~~~

Khi PVC bị xóa, PV Retain thường ở trạng thái `Released`; backend volume **được giữ** để admin kiểm tra, lưu giữ, reclaim hoặc migrate. ClaimRef cũ có thể còn và ngăn claim khác chiếm dữ liệu. **Retain không phải backup hoặc replication**: backend failure/manual deletion vẫn có thể làm mất dữ liệu.

### 9.3. Delete

~~~yaml
persistentVolumeReclaimPolicy: Delete
~~~

Khi PVC bị xóa, controller/provisioner có thể xóa PV và gọi CSI `DeleteVolume` xóa backend. Dynamic PV thường nhận policy này từ StorageClass mặc định nếu không khai báo khác. Xóa namespace cũng xóa PVC trong namespace và **có thể dẫn đến xóa disk thật**.

| Tình huống | Pod | PVC | PV/backend |
| --- | --- | --- | --- |
| Pod restart hoặc recreate | Thay process/Pod | Giữ nguyên | Thường giữ |
| Scale Deployment về 0 | Xóa Pods | Thường còn | Thường còn |
| Xóa PVC với PV Retain | Có thể phải ngừng Pod dùng PVC | Bị xóa sau protection | PV Released, backend còn |
| Xóa PVC với PV Delete | Pod dùng PVC cần kết thúc | Bị xóa | PV/backend có thể bị xóa tự động |
| Xóa namespace | Xóa mọi Pods/PVC namespaced | Bị xóa | Tùy reclaim policies, volume có thể bị xóa |

### 9.4. StorageClass policy khác PV policy

`StorageClass.reclaimPolicy` là template được dùng khi **PV dynamic mới** được tạo; `PV.spec.persistentVolumeReclaimPolicy` là chính sách của **PV cụ thể**. Sửa StorageClass không tự đổi các PV đã tạo. Với static PV, admin nên ghi `Retain`/`Delete` có chủ đích sau khi đánh giá data ownership.

### 9.5. Finalizers không phải phương án cứu dữ liệu

`pvc-protection`/`pv-protection` và CSI provisioner finalizers có thể trì hoãn deletion để bảo vệ tài nguyên đang dùng hoặc bảo đảm dọn backend. PVC/PV `Terminating` có thể đang chờ Pod ngừng sử dụng hoặc driver hoàn tất việc làm sạch. **Không xóa finalizers bằng tay** để “cứu” một deletion kẹt khi chưa hiểu hậu quả; có thể tạo orphan/cleanup inconsistency.

## 10. Resize, snapshots, encryption và backup

### 10.1. Tăng size PVC phải có driver và class phù hợp

Một StorageClass cho phép volume expansion:

~~~yaml
allowVolumeExpansion: true
~~~

Nếu CSI driver/backend hỗ trợ, người dùng có thể tăng dung lượng PVC đã Bound:

~~~bash
# Chỉ là cú pháp minh họa; không thực hiện trên PVC thật khi chưa xác minh.
kubectl -n <NAMESPACE> patch pvc <PVC_NAME> \
  -p '{"spec":{"resources":{"requests":{"storage":"2Gi"}}}}'
~~~

Quá trình expansion có thể gồm thay đổi backend volume size, CSI controller expansion và filesystem resize khi Pod được mount hoặc theo semantics của driver. Nó có thể cần thời gian hoặc có trạng thái chờ. **Không kỳ vọng PVC API có thể giảm (shrink) volume bằng cách hạ `requests.storage`**; đây không phải cách Kubernetes chung để thu nhỏ dữ liệu.

Resize có các rủi ro: hết cloud quota, vượt kích thước backend hỗ trợ, storage bill tăng, filesystem không support online resize hoặc Pod cần remount. Kiểm tra `PVC.status.capacity`, conditions, Events, driver docs và backup trước thao tác.

### 10.2. Snapshot không phải hệ quả tự động của dynamic provisioning

CSI VolumeSnapshot thường cần các CRDs `VolumeSnapshot`, `VolumeSnapshotClass`, `VolumeSnapshotContent` cùng snapshot controller/CSI snapshotter hỗ trợ. Không phải cluster nào cũng cài snapshot components, và tạo PVC/PV **không tự kích hoạt backup hoặc snapshot**.

Ngay cả khi snapshot thành công, cần xác định tính nhất quán:

- **Crash-consistent** có thể đủ với một số filesystem/workload nhưng chưa bảo đảm transaction/application-consistent.
- Snapshot có thể phụ thuộc cùng storage backend và cùng failure domain.
- Snapshot có chi phí/retention và phương án restore riêng.
- Một bản sao ở cùng region/account không thay backup độc lập ở failure domain khác cho dữ liệu quan trọng.

Với database, cần cơ chế flush/checkpoint/quiesce hoặc backup tool chuyên dụng theo engine, cùng **diễn tập restore**.

### 10.3. Encryption và Secret ownership

CSI StorageClass parameters hoặc backend policy có thể hỗ trợ encryption at rest; mạng storage có thể cần TLS/IPsec/mTLS tùy protocol và hạ tầng. Không có bảo đảm rằng mọi PV/PVC đều được mã hóa chỉ vì có CSI driver.

Không đặt storage API credentials hoặc encryption keys plaintext vào một manifest StorageClass/PV chỉ để bài lab chạy. Một số CSI drivers dùng Kubernetes Secrets references hoặc workload/cloud identity với RBAC, rotation và secret manager riêng. Bảo vệ thông tin volumeHandle, storage topology và flow logs theo quy định nội bộ.

### 10.4. RWX không tự đồng nghĩa replication hay ứng dụng có multi-writer an toàn

Storage backend hỗ trợ `ReadWriteMany` có thể cho nhiều Pods ở các node cùng mount shared filesystem; nhưng **application-level locking, distributed transactions, crash recovery** vẫn do ứng dụng/storage semantics đảm nhiệm. Cùng một file database không được thiết kế cho concurrent writers có thể bị hỏng dù RWX claim đã Bound.

## 11. Lab động an toàn: PVC → CSI volume → Pod → dữ liệu còn sau Pod recreation

Lab mặc định **chỉ thử dynamic provisioning** trên namespace riêng. Nó sẽ **có thể tạo một backend volume/disk thật** có tính phí và chịu `reclaimPolicy`. Chỉ chạy trên **cluster thử nghiệm, tài khoản cloud/project được phép** và StorageClass mà platform owner cho phép sử dụng; không có câu lệnh nào cố tạo volume tĩnh hoặc format ổ đĩa đã tồn tại.

### 11.1. Preflight đọc-only

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get storageclasses
kubectl get storageclasses -o wide
kubectl get csidrivers
~~~

Chọn tên StorageClass thực trong cluster, đọc kỹ:

~~~bash
kubectl get storageclass <APPROVED_STORAGECLASS_NAME> -o yaml
~~~

Xác minh các điều kiện:

1. `provisioner` là CSI driver/platform provisioner được cho phép.
2. `volumeBindingMode` là `Immediate` hay `WaitForFirstConsumer`.
3. `reclaimPolicy` là `Delete` hay `Retain`, đặc biệt là hậu quả khi dọn namespace.
4. `allowVolumeExpansion`, topology và parameters có phù hợp node pool không.
5. Storage quota, cloud cost, quyền sử dụng volume loại này và giới hạn số PVC.

**Không chọn StorageClass chỉ vì nó là default.** Default class có thể dùng SSD đắt, encrypted volume yêu cầu key/permission, hoặc tạo disk ở zone khác với nơi lab được phép chạy. Nếu cluster không có CSI dynamic class khả dụng, **dừng phần lab động**; không tự cài CSI driver/cluster operator.

### 11.2. Tạo namespace thử nghiệm

~~~bash
kubectl create namespace storage-dynamic-lab
kubectl get namespace storage-dynamic-lab
~~~

Nếu namespace đã tồn tại và thuộc owner khác, không ghi đè/xóa dữ liệu của họ. Dùng namespace mới theo quy trình tổ chức, đồng thời đổi namespace trong các manifests của lab.

### 11.3. Tạo PVC 1Gi, chọn StorageClass tường minh

Lưu thành `dynamic-pvc.yaml` và **thay placeholder**:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: data
  namespace: storage-dynamic-lab
spec:
  storageClassName: REPLACE_WITH_APPROVED_STORAGECLASS_NAME
  volumeMode: Filesystem
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
~~~

~~~bash
kubectl apply -f dynamic-pvc.yaml
kubectl -n storage-dynamic-lab get pvc data -o wide
kubectl -n storage-dynamic-lab describe pvc data
~~~

**Nếu StorageClass là Immediate**, PVC có thể chuyển `Bound` ngay sau khi backend tạo volume. **Nếu là WaitForFirstConsumer**, PVC `Pending` trước khi có Pod consumer là bình thường; Events có thể báo chờ first consumer. Đừng xóa/tạo lại claim liên tục khi đang chờ scheduler.

### 11.4. Tạo Pod dùng PVC

Lưu `writer.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: writer
  namespace: storage-dynamic-lab
spec:
  automountServiceAccountToken: false
  containers:
    - name: writer
      image: docker.io/library/busybox:1.36
      imagePullPolicy: IfNotPresent
      command: ["sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      volumeMounts:
        - name: persistent-data
          mountPath: /data
  volumes:
    - name: persistent-data
      persistentVolumeClaim:
        claimName: data
~~~

~~~bash
kubectl apply -f writer.yaml
kubectl -n storage-dynamic-lab wait \
  --for=condition=Ready pod/writer --timeout=300s
kubectl -n storage-dynamic-lab get pods,pvc -o wide
~~~

Với WFFC, khi Pod được tạo, scheduler có thể chọn node phù hợp rồi CSI provision volume, PV được tạo và PVC Bound. Một số storage drivers cần hơn thời gian ví dụ để attach/mount; nếu timeout, đọc Events và logs thay vì ngay lập tức xóa PVC hoặc đổi class.

### 11.5. Đọc PV được tạo tự động

~~~bash
kubectl -n storage-dynamic-lab get pvc data -o yaml
kubectl -n storage-dynamic-lab describe pvc data

# Với Bash/Unix shell:
PV_NAME=$(kubectl -n storage-dynamic-lab get pvc data \
  -o jsonpath='{.spec.volumeName}')
echo "$PV_NAME"
kubectl get pv "$PV_NAME" -o yaml
~~~

Quan sát:

- `PVC.status.phase=Bound`, `PVC.spec.volumeName` trỏ PV được provisioner tạo.
- `PV.spec.storageClassName` khớp class đã chọn; `PV.spec.csi.driver` và `volumeHandle` xác định CSI volume.
- `PV.spec.claimRef` trỏ PVC đã bind.
- `PV.spec.persistentVolumeReclaimPolicy` cho biết dữ liệu sẽ bị ảnh hưởng thế nào khi PVC bị xóa.
- `PV.spec.nodeAffinity` có thể thể hiện topology mà PV bị ràng buộc.

**Đừng copy volumeHandle thật vào tài liệu công khai, ví dụ production hoặc ticket không có quyền xem.** Những ID này có thể tiết lộ topology hoặc tài nguyên storage.

### 11.6. Ghi dữ liệu kiểm chứng

~~~bash
kubectl -n storage-dynamic-lab exec writer -- \
  sh -c 'printf "record=kept-across-pods\n" > /data/marker.txt && cat /data/marker.txt'
~~~

Kỳ vọng:

~~~text
record=kept-across-pods
~~~

File được ghi vào `/data` đã mount từ PVC, không phải writable layer của container.

### 11.7. Xóa Pod, giữ nguyên PVC

~~~bash
kubectl -n storage-dynamic-lab delete pod writer --wait=true
kubectl -n storage-dynamic-lab get pvc data -o wide
kubectl get pv "$PV_NAME"
~~~

**Không xóa PVC lúc này.** Kỳ vọng PVC/PV vẫn `Bound` và volume backend vẫn còn. Nếu driver cần detach trước khi mount sang node khác, quá trình sau có thể mất thời gian.

### 11.8. Tạo Pod mới gắn lại cùng PVC

Lưu `reader.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: reader
  namespace: storage-dynamic-lab
spec:
  automountServiceAccountToken: false
  containers:
    - name: reader
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      volumeMounts:
        - name: persistent-data
          mountPath: /data
  volumes:
    - name: persistent-data
      persistentVolumeClaim:
        claimName: data
~~~

~~~bash
kubectl apply -f reader.yaml
kubectl -n storage-dynamic-lab wait \
  --for=condition=Ready pod/reader --timeout=300s
kubectl -n storage-dynamic-lab exec reader -- cat /data/marker.txt
~~~

Kỳ vọng vẫn thấy `record=kept-across-pods` dù Pod `writer` đã bị xóa. Đây là bằng chứng cho thấy **dữ liệu mount PVC tồn tại qua Pod recreation**, không phải bằng chứng storage đã được backup hay có thể survive mất toàn bộ backend.

### 11.9. Quan sát scheduling và topology

~~~bash
kubectl -n storage-dynamic-lab get pods -o wide
kubectl -n storage-dynamic-lab describe pod reader
kubectl get pv "$PV_NAME" \
  -o jsonpath='{.spec.nodeAffinity}{"\n"}'
~~~

Nếu reader chạy node khác và volume là cloud block RWO, controller có thể detach khỏi node cũ rồi attach node mới khi allowed. Nếu driver/zone cấm attach ở node đã chọn, Pod có thể `Pending` hoặc `ContainerCreating` với Events liên quan. Không đổi `nodeAffinity` của PV bằng tay để ép dữ liệu sang zone khác.

### 11.10. Dọn lab và hậu quả reclaim

Trước khi xóa, **kiểm tra lại**:

~~~bash
kubectl -n storage-dynamic-lab get pvc data -o wide
kubectl get pv "$PV_NAME" \
  -o jsonpath='{.spec.persistentVolumeReclaimPolicy}{"\n"}'
~~~

Nếu `Delete`, xóa PVC (kể cả qua xóa namespace) có thể xóa backend volume và file trong lab. Nếu `Retain`, backend volume có thể **còn tồn tại và tiếp tục tính phí** sau khi namespace bị xóa, cần storage admin dọn theo runbook để tránh orphan resources.

**Chỉ khi namespace được tạo riêng cho bài học, dữ liệu demo có thể hủy và owner chấp thuận chi phí/cleanup**, thực hiện:

~~~bash
kubectl delete namespace storage-dynamic-lab
~~~

Việc xóa namespace có thể kéo theo CSI delete hoặc để lại volume cần manual cleanup; không khẳng định đã thu hồi cloud disk chỉ vì namespace biến mất khỏi API. Với lab chạy thật, kiểm tra storage console/quota/billing sau cleanup theo chính sách platform.

## 12. Static provisioning: quy trình thử với volume đã có, không tự tạo đĩa

Phần này là **runbook chuẩn bị tích hợp**, không phải lệnh apply tự động. Chỉ làm nếu một storage admin đã cung cấp volume dành riêng, đã xác nhận dữ liệu không quan trọng và cho phép thử nghiệm. **Không dùng volume production đang chứa dữ liệu để làm bài học.**

### 12.1. Những đầu vào bắt buộc

| Đầu vào | Ai xác nhận? | Vì sao cần? |
| --- | --- | --- |
| Volume backend tồn tại và ID chính xác | Storage admin | Tránh trỏ nhầm đĩa |
| CSI driver name/version và static support | Platform/CSI owner | PV `spec.csi` cần khớp driver |
| Capacity và filesystem/volumeMode | Storage admin | Không mount/format sai |
| Topology, zone, attach mode | Storage admin | Đặt Pod trên node mount được |
| Reclaim policy `Retain` cho lab | Data owner | Tránh tự xóa volume đã cấp trước |
| PVC namespace/name và quyền sử dụng | App/team owner | Đúng claim/tenant |
| Backup/cleanup ownership | Data owner | Có đường khôi phục và dọn tài nguyên |

### 12.2. Bắt đầu bằng manifest mẫu, thay toàn bộ placeholders

Chỉ sau khi những thông tin trên đã được phê duyệt, có thể dùng PV và PVC mẫu ở mục 3.2–3.3, chọn classless hoặc class cụ thể theo thiết kế. Đọc status thay vì suy đoán:

~~~bash
# Chỉ sau khi admin đã TẠO PV/PVC tĩnh đúng quy trình:
kubectl get pv static-csi-pv-demo -o yaml
kubectl -n <APPROVED_NAMESPACE> get pvc static-data -o yaml
kubectl -n <APPROVED_NAMESPACE> describe pvc static-data
~~~

Khi hai object `Bound`, app có thể mount PVC. Tuy nhiên, kiểm tra `PV.spec.nodeAffinity`, `PV.spec.csi.volumeHandle`, `PVC.spec.volumeName` và trạng thái volume trước khi ghi. **Không tự thử ghi random data lên volume còn dữ liệu hoặc format lại filesystem**.

### 12.3. Vì sao static vẫn có thể lỗi dù đã tạo PV?

- Driver không nhận `volumeHandle` hoặc không có volume ở account/zone hiện hành.
- PV capacity/accessModes/volumeMode/storageClassName không khớp PVC.
- PV đang `Bound` hoặc `Released` với claimRef khác.
- Volume đã được attach vào node khác hoặc storage không cho nhiều writers.
- Pod được schedule tới node không thỏa PV nodeAffinity.
- CSI node driver chưa đăng ký, mất quyền mount hoặc filesystem sai.

Static không loại bỏ những điều kiện này; nó chỉ **chuyển trách nhiệm volume creation/inventory sang admin** thay vì provisioner tạo theo PVC.

## 13. Troubleshooting: PVC Pending, Pod Pending, attach/mount failures

### 13.1. Phân loại tình trạng trước khi sửa

~~~bash
kubectl config current-context
kubectl -n <NAMESPACE> get pvc -o wide
kubectl -n <NAMESPACE> describe pvc <PVC_NAME>
kubectl get pv
kubectl get storageclasses
kubectl -n <NAMESPACE> get pods -o wide
kubectl -n <NAMESPACE> describe pod <POD_NAME>
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
~~~

Phân biệt:

1. **PVC Pending:** chưa bind được volume, hoặc WFFC cố ý chờ Pod/scheduler.
2. **PVC Bound + Pod Pending:** volume đã được claim, nhưng scheduler có thể thiếu node thỏa affinity/CPU/memory/taints/topology.
3. **PVC Bound + Pod ContainerCreating:** có thể đang attach/mount, image pull hoặc runtime setup; đọc Events.
4. **Pod Running nhưng app không ghi được:** filesystem/permissions, mount path, disk full, app process, access mode hoặc backend I/O errors.

### 13.2. Ma trận lỗi

| Triệu chứng | Nguyên nhân thường gặp | Hướng khắc phục |
| --- | --- | --- |
| PVC Pending, `storageClassName` trống bất ngờ | Default class không có/chưa apply; static classless sai | Đọc PVC sau admission, phân biệt omitted và explicit `""` |
| `ProvisioningFailed` | CSI driver chưa sẵn, class sai, quota/API credentials, backend hết capacity | PVC Events, SC provisioner/parameters, CSI controller logs |
| PVC Pending trong WFFC | Chưa có Pod consumer hoặc scheduler chưa chọn node | Tạo Pod consumer phù hợp, đọc `FailedScheduling` |
| PVC có selector không provision động | `spec.selector` làm dynamic provisioning không xảy ra | Dùng StorageClass cho tier, bỏ selector nếu không cần prebound PV |
| PVC static không bind PV | Class/capacity/mode mismatch, PV Bound/claimRef | So sánh PV/PVC fields, bảo vệ data ownership |
| PV Bound nhưng Pod Pending | Volume nodeAffinity/zone, taints, requests hoặc access | `describe pod`, PV topology, scheduler Events |
| `Multi-Attach error` | RWO volume đang attach node khác | Xác định Pod writer cũ, đợi detach/fencing theo runbook |
| `FailedMount` hoặc `MountVolume.SetUp failed` | CSI node agent, unsupported mount option, fsType, permissions | Pod Events, driver/node logs, mount flags |
| `volume not found` | CSI volumeHandle sai hoặc backend đã bị xóa | Volume inventory, cloud/provider audit, backup |
| `Permission denied` khi ghi | App UID/GID, fsGroup/SELinux, read-only mount | Container securityContext, driver policy, file ownership |
| Pod mount thành công nhưng `/data` không có dữ liệu cũ | Mount nhầm PVC, app ghi đường khác, backend khác | Pod volumes/mountPath, PVC volumeName, PV volumeHandle |
| PV `Released` không bind claim mới | Retain + claimRef cũ | Data owner xác nhận sanitize/reclaim, không xóa claimRef tùy tiện |
| PVC Terminating lâu | PVC protection, Pod còn dùng, CSI cleanup/finalizer | Liệt kê Pods sử dụng, CSI Events và controller health |
| Volume resize không hoàn tất | Driver/SC không hỗ trợ, quota, filesystem step chờ | PVC conditions, controller/resizer logs, docs |
| `WaitForFirstConsumer` mãi Pending với `spec.nodeName` | Scheduler bị bypass | Sử dụng nodeSelector/affinity thay vì nodeName |
| Cloud cost tiếp tục sau dọn lab | PV Retain/backend orphan | Inventory provider, manual cleanup đúng owner |
| Mất dữ liệu sau xóa namespace | PV Delete dẫn tới CSI DeleteVolume | Restore backup/snapshot nếu có; rà reclaim policy |
| Pod không move zone được | PV nodeAffinity/storage zone cứng | Lên kế hoạch migration/restore, không sửa label để giả zone |

### 13.3. Chẩn đoán theo sự kiện, không đoán từ tên Pod

**PVC Pending do WFFC:**

~~~text
Reason có thể chứa WaitForFirstConsumer
PVC chưa Bound khi chưa có Pod consumer
→ Không kết luận storage backend hỏng.
~~~

**PVC Pending do CSI:**

~~~text
ProvisioningFailed / external provisioner timeout
→ Kiểm tra StorageClass provisioner, CSI controllers,
  storage quota, credentials, cloud/backend API và topology.
~~~

**PVC Bound nhưng Pod không start:**

~~~text
FailedAttachVolume / FailedMount / Multi-Attach
→ Đọc Pod events, CSI node/attacher logs, volume status và node.
~~~

Các reason strings phụ thuộc Kubernetes/driver/version. Luôn đọc **message đầy đủ** và thời điểm xảy ra thay vì chỉ pattern-match một keyword.

### 13.4. Không tự sửa CSI host state để “thử lại”

Trên managed/shared clusters, không xóa `VolumeAttachment`, PV finalizers, CSI DaemonSet, cloud disks, node mount directories hay force-detach volume khi chưa được owner phê duyệt. Những thao tác này có thể phá dữ liệu của nhiều workload và làm mất dấu trạng thái controller. Ưu tiên quan sát API, logs và quy trình escalation cho storage team.

## 14. So sánh trong StatefulSet, Deployment, Job và rolling updates

### 14.1. Deployment sử dụng một PVC có sẵn

Một Deployment có thể mount một PVC xác định trong Pod template. Nhưng khi replicas tăng lên:

- Nhiều Pods sẽ cùng tham chiếu một PVC.
- Với RWO, nhiều Pods có thể dùng cùng node nếu backend cho phép; khác node có thể Multi-Attach.
- Với RWX, app vẫn phải hỗ trợ concurrent writes.
- Không phải workload stateful nào cũng nên dùng **một shared PVC** cho mọi replica.

### 14.2. StatefulSet và volumeClaimTemplates

StatefulSet có thể tạo **PVC riêng cho từng Pod ordinal** qua `volumeClaimTemplates`:

~~~yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: database
spec:
  serviceName: database-headless
  replicas: 2
  selector:
    matchLabels:
      app: database
  template:
    metadata:
      labels:
        app: database
    spec:
      containers:
        - name: app
          image: docker.io/library/busybox:1.36
          command: ["sh", "-c", "sleep 3600"]
          volumeMounts:
            - name: data
              mountPath: /data
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes:
          - ReadWriteOnce
        storageClassName: REPLACE_WITH_EXISTING_STORAGECLASS_NAME
        resources:
          requests:
            storage: 1Gi
~~~

**Không apply ví dụ độc lập**: cần headless Service, image/application phù hợp và cluster storage class thật. Nếu class dynamic, các claims như `data-database-0`/`data-database-1` có thể dẫn tới volume riêng. Với static, admin cần chuẩn bị PV phù hợp cho từng PVC được tạo.

Khi scale down hoặc xóa StatefulSet, PVC retention phụ thuộc `persistentVolumeClaimRetentionPolicy` của StatefulSet và resource management. **Đừng mặc định PVC sẽ bị xóa hoặc luôn được giữ** khi thay đổi replica count; kiểm tra policy thực của StatefulSet và PV reclaimPolicy để hiểu hậu quả.

### 14.3. Job/backup workloads

Job dùng PVC có thể chạy một lần rồi Completed, nhưng PVC vẫn có vòng đời riêng. Nếu một CronJob tạo nhiều Job/PVC liên tục, storage capacity/cost có thể tăng không kiểm soát. Cần TTL/retention policy rõ và bảo đảm cleanup không xóa dữ liệu cần backup.

## 15. Thiết kế StorageClass/CSI an toàn và hiệu quả

| Quyết định | Câu hỏi cần trả lời |
| --- | --- |
| Static hay dynamic? | Volume đã có dữ liệu cần adopt hay app cần tự tạo mới? |
| Block hay file backend? | App cần RWO block hay RWX shared filesystem? |
| Zone/topology | Pod có giới hạn node/zone không? Dùng WFFC phù hợp chưa? |
| ReclaimPolicy | Nếu PVC bị xóa, có được phép xóa luôn backend không? |
| Default StorageClass | Có rủi ro user quên class và cấp disk đắt không? |
| Expansion | Backend/CSI/file system có support tăng size online không? |
| Data protection | Backup/snapshot/restore/DR có owner và test không? |
| Security | Encryption at rest/in transit, Secret/RBAC và access modes ra sao? |
| Quotas/cost | Namespace requests.storage/PVC count, cloud billing và orphan cleanup? |
| Observability | Events, PVC Bound ratio, CSI errors, volume I/O/latency và capacity? |

### 15.1. ResourceQuota có thể chặn PVC mà node vẫn còn CPU

Namespace ResourceQuota có thể giới hạn tổng `requests.storage` và số PVC, kể cả quota theo StorageClass. Một PVC dynamic có thể bị API admission từ chối trước khi CSI được gọi. **Không nhầm quota admission error với ProvisioningFailed** từ storage backend.

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: storage-budget
  namespace: storage-dynamic-lab
spec:
  hard:
    requests.storage: 4Gi
    persistentvolumeclaims: "4"
~~~

Đây là mẫu cho namespace lab, không nên tự áp vào namespace dùng chung. Quota giới hạn claims theo API, **không đồng nghĩa volume backend đã được snapshot hoặc data-at-rest đã được bảo vệ**.

### 15.2. Monitoring và cảnh báo

Theo dõi tỷ lệ PVC Pending quá lâu (phân loại WFFC vs lỗi), số `ProvisioningFailed`, CSI controller/node readiness, attach failures, volume usage, disk latency/IOPS, filesystem free space và capacity theo StorageClass/zone. Với workload stateful, kết hợp app error rate, fsync latency, database replication lag và backup success.

Một PVC `Bound` chỉ mô tả binding thành công, **không phải SLO cho storage I/O**.

## 16. Case studies: chọn sai hướng cấp phát dẫn đến gì?

### Case A — Di chuyển database đã có disk bằng PV tĩnh

Doanh nghiệp có một cloud disk chứa dữ liệu cần đưa vào cluster mới. Admin đã kiểm chứng backup, volumeHandle, filesystem, zone và driver. Nếu tạo PVC dynamic mới cùng size, CSI có thể tạo **disk rỗng**, không phải tự nhận dữ liệu cũ. Giải pháp phù hợp có thể là **tạo PV CSI tĩnh trỏ volume đã tồn tại**, PV Retain, PVC bind chính xác và Pod mount theo runbook.

**Không được tự format disk**, không để hai database instances cùng ghi nếu backend không hỗ trợ. Nếu cần chuyển zone/provider, có thể phải dùng snapshot restore hoặc backup/restore thay vì static attach trực tiếp.

### Case B — PVC Pending sau khi tạo với WFFC

Developer tạo PVC trên StorageClass WFFC, đợi vài phút vẫn `Pending` và kết luận CSI hỏng. Thực tế chưa có Pod nào tham chiếu claim. Khi Pod được tạo, scheduler chọn node phù hợp và provisioner tạo volume.

**Bài học:** phân biệt Pending có chủ đích trước first consumer với ProvisioningFailed. Nếu Pod có `spec.nodeName` bypass scheduler, cần sửa placement bằng nodeSelector/affinity.

### Case C — Xóa namespace thử nghiệm làm mất dữ liệu quan trọng

Một team dùng StorageClass default reclaim `Delete`. PVC chứa dữ liệu mô phỏng trở thành dữ liệu cần giữ. Khi xóa namespace “dọn lab”, CSI driver nhận yêu cầu xóa backend volume. Không có backup độc lập nên dữ liệu có thể mất.

**Bài học:** trước khi xóa namespace/Helm release, inventory PVC/PV và reclaim policy; quyết định Retain/backup/restore theo owner và thiết kế vòng đời.

### Case D — Multi-Attach trong rolling update

Một Deployment có hai replicas cùng dùng một RWO PVC. Pod A chạy node X, Pod B được schedule node Y; volume block chỉ attach read-write tới một node nên Pod B `ContainerCreating` với Multi-Attach.

**Bài học:** RWO là node-level semantics, không phải cơ chế phân tán dữ liệu; cần thiết kế StatefulSet claims riêng, RWX backend phù hợp hoặc chỉ một active writer.

### Case E — Dynamic PVC đắt hơn dự kiến

App team không khai báo `storageClassName` nên admission chọn default SC là premium-IOPS. HPA không tạo disk, nhưng StatefulSet scale thêm replicas dẫn đến PVC mới và nhiều volumes. Chi phí tăng dù request chỉ 1Gi mỗi claim.

**Bài học:** chọn StorageClass rõ ràng, có policy/quotas, cost tags và lifecycle cleanup, đo IOPS/throughput chứ không chỉ capacity.

### Case F — PVC classless không bind vì đã nhận default SC

Admin tạo PV tĩnh `storageClassName: ""`. Developer tạo PVC bỏ field `storageClassName`, cluster tự gán `standard-csi`. PVC Pending vì class không match, dù PV có dung lượng phù hợp.

**Bài học:** với static classless PV, dùng `storageClassName: ""` trên PVC và kiểm tra Pod/PVC after admission; không coi omitted và empty string là giống nhau.

## 17. Câu hỏi tự kiểm tra

**1. Static provisioning có cần PVC không?**  
Trong mô hình PV/PVC phổ biến, có. Admin tạo PV trỏ volume có sẵn; app tạo PVC để bind và Pod mount PVC.

**2. Dynamic provisioning có tạo PV không?**  
Có. CSI provisioner thường tạo backend volume và PV đại diện rồi bind PVC.

**3. CSI có phải chỉ dùng cho dynamic volume không?**  
Không. CSI PV tĩnh có thể trỏ volume pre-provisioned qua `csi.volumeHandle`.

**4. StorageClass `provisioner` dùng để làm gì?**  
Chỉ provisioner/CSI driver chịu trách nhiệm xử lý yêu cầu volume mới theo class.

**5. Vì sao PV static `storageClassName: ""` nên đi cùng PVC `storageClassName: ""`?**  
Để tránh defaulting gắn StorageClass động và gây mismatch.

**6. PVC `Bound` có bảo đảm Pod mount được không?**  
Không. Attach, topology, CSI node agent, filesystem, securityContext và backend health vẫn có thể gây lỗi.

**7. WFFC PVC Pending khi chưa có Pod có chắc là lỗi?**  
Không. WFFC có thể đợi Pod consumer/scheduler để chọn topology trước khi provision.

**8. Vì sao `spec.nodeName` có thể làm WFFC không provision?**  
Vì bỏ qua scheduler, nơi thực hiện chọn node/topology và kích hoạt quá trình binding/provision.

**9. PVC yêu cầu 5Gi bind PV 10Gi; 5Gi dư có thể bind PVC khác không?**  
Không. Binding một-một giữa PV và PVC không tự chia PV.

**10. `ReadWriteOnce` có nghĩa chỉ một Pod duy nhất được mount không?**  
Không. Nó gắn với node theo semantics, nhiều Pods trên cùng node có thể cùng mount khi backend cho phép; RWOP mới hướng tới một Pod.

**11. Vì sao `spec.selector` có thể khiến dynamic provisioning không xảy ra?**  
PVC selector tìm PV có nhãn tương ứng; dynamic provisioning truyền thống không xử lý non-empty PVC selector.

**12. Khi xóa Pod dùng PVC dynamic, dữ liệu sẽ tự mất?**  
Thông thường PVC/PV còn và Pod mới có thể mount lại; nhưng ứng dụng cần thật sự ghi vào volume mount.

**13. Khi xóa PVC có PV reclaimPolicy Delete, điều gì nguy hiểm?**  
Provisioner có thể yêu cầu xóa volume backend, làm mất dữ liệu nếu không có bản sao.

**14. PV Retain là backup?**  
Không. Volume vẫn nằm ở backend cũ; lỗi hardware, thao tác sai hoặc mất vùng có thể phá dữ liệu.

**15. Static volumeHandle có thể tùy đặt theo tên PV không?**  
Không. Phải đúng ID backend mà CSI driver hiểu, tránh trỏ nhầm đĩa.

**16. StorageClass allowVolumeExpansion true là đủ để tăng PVC thành công?**  
Chưa. CSI driver/backend/filesystem/quota phải hỗ trợ và quá trình resize cần hoàn tất.

**17. `Multi-Attach` chứng minh CSI đã tạo disk động sai không?**  
Không. Thường liên quan khả năng attach volume RWO ở nhiều nodes hoặc detach cũ chưa hoàn tất.

**18. StatefulSet `volumeClaimTemplates` cấp mỗi Pod một PVC để làm gì?**  
Mỗi Pod ordinal có claim/data riêng, tránh chia nhầm một RWO claim cho mọi replica; dữ liệu và retention vẫn cần quản lý.

**19. Một PVC động có selector trống, class đúng và driver sẵn có luôn Bound ngay?**  
Không. WFFC, quota, topology, backend capacity, credentials hoặc scheduling có thể trì hoãn/làm thất bại.

**20. Vì sao xóa namespace có thể vẫn tốn chi phí cloud?**  
PV Retain/backend volume có thể còn, hoặc CSI cleanup lỗi tạo orphan; cần inventory cloud/storage sau thao tác.

## 18. Bảng ghi nhớ và tài liệu tham khảo

| Nhu cầu | Trường hoặc lệnh |
| --- | --- |
| Xem PV | `kubectl get pv -o wide` |
| Xem PVC | `kubectl -n <NAMESPACE> get pvc -o wide` |
| Mô tả lỗi binding | `kubectl -n <NAMESPACE> describe pvc <PVC>` |
| CSI driver trên PV | `PV.spec.csi.driver` |
| Volume ID tĩnh | `PV.spec.csi.volumeHandle` |
| Bind PV cụ thể | `PVC.spec.volumeName` |
| Giữ class rỗng tĩnh | `storageClassName: ""` cả PV/PVC |
| Chọn dynamic class | `PVC.spec.storageClassName` |
| Provisioner và parameters | `StorageClass.provisioner/parameters` |
| Topology-aware provisioning | `StorageClass.volumeBindingMode: WaitForFirstConsumer` |
| Volume lifecycle | `PV.spec.persistentVolumeReclaimPolicy` |
| StorageClass reclaim default | `StorageClass.reclaimPolicy` cho PV động mới |
| PVC size | `PVC.spec.resources.requests.storage` |
| Access | `ReadWriteOnce`, `ReadWriteMany`, `ReadWriteOncePod`... |
| Raw block vs mount | `volumeMode: Block/Filesystem` |
| PV node restriction | `PV.spec.nodeAffinity` |
| CSI errors | PVC/Pod Events và CSI controller/node logs |
| Data protection | Backup/restore, VolumeSnapshot nếu cài/supported |
| Stateful claims | `StatefulSet.volumeClaimTemplates` |
| Storage cost | PV/PVC inventory, class/tier, quota, cloud provider billing |

Tài liệu Kubernetes và CSI chính thức cần đối chiếu với **phiên bản cluster, CSI driver, cloud/backend thực tế**:

- [Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — PV/PVC, lifecycle, binding, reclaim, volume modes và expansion.
- [Storage Classes](https://kubernetes.io/docs/concepts/storage/storage-classes/) — provisioner, parameters, reclaimPolicy và volumeBindingMode.
- [Dynamic Volume Provisioning](https://kubernetes.io/docs/concepts/storage/dynamic-provisioning/) — CSI provisioner và PVC tự cấp phát.
- [CSI Volume Types](https://kubernetes.io/docs/concepts/storage/volumes/#csi) — CSI PV và CSI volume sources.
- [Container Storage Interface](https://github.com/container-storage-interface/spec) — CSI interfaces/capabilities.
- [CSI Developer Documentation](https://kubernetes-csi.github.io/docs/) — sidecars, deployment và CSI-specific storage features.
- [Topology Awareness](https://kubernetes-csi.github.io/docs/topology.html) — volume topology và scheduling.
- [Volume Snapshots](https://kubernetes.io/docs/concepts/storage/volume-snapshots/) — snapshot API khi hỗ trợ.
- [StatefulSet](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/) — stable storage và volumeClaimTemplates.
- [Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/) — namespace storage budgets.

**Kết luận:** cấp phát tĩnh và động khác nhau ở **thời điểm/đơn vị chịu trách nhiệm tạo backend volume và PV**, không phải khác nhau ở chuyện có hay không có PV/PVC. **Static** phù hợp khi phải adopt/quản lý một volume đã tồn tại; **dynamic CSI** dùng StorageClass/CSI external-provisioner để tự tạo volume khi PVC yêu cầu, nhất là khi ứng dụng cần self-service. Cả hai vẫn phải xử lý **binding, topology, accessModes, attach/mount, quotas, reclaim policy, bảo vệ dữ liệu và quyền truy cập**. Muốn vận hành Kubernetes an toàn, hãy chọn đúng class và binding mode, kiểm tra events/PV/PVC sau reconcile, dùng backup/restore thực sự và **không xóa PVC/namespace hoặc ép detach/finalizers** trước khi hiểu hậu quả đối với dữ liệu backend.

