# VolumeBindingMode, topology và thời điểm chờ Pod được lập lịch

> **Chương: Lưu trữ bền vững.** Bài học thuộc mô-đun `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`: nắm cơ chế điều phối Kubernetes từ Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload trên cluster theo **trạng thái mong muốn** và nguyên tắc vận hành an toàn. Chủ đề này giải thích vì sao PersistentVolumeClaim (PVC) có thể vẫn `Pending` một cách **bình thường**, cách `StorageClass.volumeBindingMode` phối hợp với **topology của node/volume**, và tại sao chờ **Pod được scheduler xem xét** có thể giúp tránh tạo volume ở sai vùng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vai trò của `StorageClass`, `PersistentVolumeClaim` (PVC), `PersistentVolume` (PV), scheduler, CSI provisioner và kubelet trong việc cung cấp storage bền vững cho Pod.
2. So sánh `volumeBindingMode: Immediate` và `volumeBindingMode: WaitForFirstConsumer` (WFFC) về **thời điểm binding/provisioning**, tác động tới `Pending` và ràng buộc topology.
3. Mô tả mối quan hệ giữa `PV.spec.nodeAffinity`, CSI topology keys, `StorageClass.allowedTopologies`, node labels và những ràng buộc scheduling của Pod.
4. Giải thích thứ tự logic **Pod consumer → chọn node khả thi → chọn/cấp PV cùng topology → bind claim → Pod được gắn volume** đối với WFFC; không nhầm “chờ consumer” với “Pod bắt buộc Running trước khi PVC Bound”.
5. Nhận diện bẫy `Pod.spec.nodeName` có thể **bỏ qua scheduler**, khiến claim WFFC không được xử lý như mong muốn; biết dùng `nodeSelector`/node affinity khi muốn giới hạn node trong lab.
6. Phân tích trạng thái `PVC Pending`, `Pod Pending`, `FailedScheduling`, `volume node affinity conflict`, thiếu dung lượng, lỗi CSI attach/mount và cách chẩn đoán đúng tầng.
7. Thực hành lab dùng **StorageClass thật đã được phê duyệt**: tạo PVC, quan sát trạng thái trước consumer, tạo Pod, xác nhận PV topology, thực hiện cleanup và tránh xóa dữ liệu quan trọng.
8. Lựa chọn binding mode phù hợp cho volume theo vùng (zonal block storage), local PV, multi-zone cluster và workload có nhiều ràng buộc scheduling.

## 1. Đặt vấn đề: Pod ở zone B nhưng volume đã nằm ở zone A

Một cụm Kubernetes chạy trên hai availability zone. Ứng dụng có các ràng buộc đặt Pod ở **zone B** vì tuân thủ yêu cầu nền tảng hoặc vì các service liên quan ở đó. Tuy nhiên, PVC có thể đã khiến CSI provisioner tạo một đĩa block ở **zone A**, trước khi scheduler biết Pod thực sự cần chạy ở đâu.

Khi Pod được tạo, scheduler thấy:

- Pod **chỉ phù hợp zone B** theo `nodeSelector`/node affinity;
- PV **chỉ có thể gắn ở zone A** theo topology/node affinity;
- Không có node thỏa **cả hai** điều kiện.

Hệ quả là Pod `Pending` vì ràng buộc không giao nhau, mặc dù node B vẫn còn CPU/RAM và PVC có thể đang `Bound`.

```mermaid
flowchart TB
    PVC["PVC: cần 10Gi"] --> I["Immediate: PV tạo sớm"]
    I --> PVA["PV chỉ gắn được zone A"]
    POD["Pod: nodeSelector zone B"] --> SCH["Scheduler"]
    PVA --> SCH
    SCH --> FAIL["Không có node thỏa cả<br/>Pod constraints + PV topology"]
    PVC --> W["WaitForFirstConsumer: chờ Pod consumer"]
    W --> CHOOSE["Scheduler xem ràng buộc Pod<br/>và chọn node khả thi ở zone B"]
    CHOOSE --> PVB["Provision/bind PV phù hợp zone B"]
    PVB --> OK["Pod được đặt vào node<br/>có thể dùng volume"]
```

**Các zone A/B trong bài chỉ là ví dụ.** Một CSI driver khác có thể dùng node pool, rack, host hoặc topology key riêng thay vì zone. Không suy rằng mọi StorageClass đều tạo đĩa theo availability zone hay mọi loại storage có cùng giới hạn di chuyển.

## 2. Các đối tượng phối hợp khi cấp và dùng volume

| Đối tượng/thành phần | Trách nhiệm | Không tự bảo đảm |
|---|---|---|
| **StorageClass (SC)** | Mô tả provisioner, parameters, reclaimPolicy, allowVolumeExpansion, `volumeBindingMode` và tùy chọn `allowedTopologies`. | Tự chạy driver hoặc bảo đảm mọi node gắn volume được. |
| **PersistentVolumeClaim (PVC)** | Đề xuất nhu cầu storage: dung lượng, accessModes, volumeMode, StorageClass. | Pod đã tồn tại, dữ liệu đã mount hoặc volume ở đúng zone. |
| **PersistentVolume (PV)** | Đại diện một volume/storage resource cụ thể; mang capacity, class, CSI/source, claimRef và có thể có `nodeAffinity`. | Ứng dụng có quyền đọc/ghi hoặc Pod tương thích với node hiện tại. |
| **Scheduler** | Chọn node có thể chạy Pod, tính cả constraints và những volume claim được dùng. | Provisioner/CSI chắc chắn tạo được volume hoặc attach/mount không lỗi. |
| **PersistentVolume controller/binder** | Liên kết PV và PVC theo điều kiện phù hợp; phối hợp với cơ chế binding. | Tự tạo volume khi dùng static provisioner `no-provisioner`. |
| **CSI external-provisioner** | Tạo/xóa volume động từ backend theo StorageClass và topology được hỗ trợ. | Storage backend đủ quota/capacity hay credentials luôn đúng. |
| **CSI external-attacher / kubelet / CSI node plugin** | Điều phối attach (nếu loại volume yêu cầu) và mount vào Pod sau scheduling. | Chuyển dữ liệu của volume giữa zone hay khắc phục topology conflict. |
| **Node labels/topology** | Cho biết node thuộc zone/rack/node pool hoặc topology keys mà driver sử dụng. | StorageClass tự tương thích với mọi node cùng zone label. |

### 2.1 Chú ý tên và thứ tự ràng buộc

- `StorageClass.volumeBindingMode` quyết định **khi nào** bind/provision volume cho claim dùng class đó.
- `StorageClass.allowedTopologies` (nếu có) ràng buộc **những topology mà dynamic provisioning được phép xét**.
- `PV.spec.nodeAffinity` mô tả **node nào có thể sử dụng PV cụ thể đã tồn tại**. Scheduler cần tôn trọng điều kiện này.
- `Pod.spec.nodeSelector/affinity`, taints/tolerations, resources và những volume khác cùng quyết định **node nào hợp lệ cho Pod**.
- CSI driver có thể dùng **driver-specific topology keys**, đăng ký thông tin topology qua node/CSI; không tự giả định `topology.kubernetes.io/zone` là khóa phù hợp cho mọi provisioner.
- `Service` và DNS giúp ứng dụng gọi nhau, **không** quyết định volume được tạo ở zone nào.

**Sai lầm cốt lõi:** coi `PVC Bound` là đủ chứng minh Pod sẽ Running. PVC Bound chỉ nói rằng claim đã gắn với PV; Pod vẫn có thể không schedule/mount nếu topology hoặc khả năng attach không phù hợp.

### 2.2 Hai kiểu nguồn PV

1. **Dynamic provisioning:** một StorageClass trỏ tới CSI provisioner; driver tạo backing volume và PV để đáp ứng claim.
2. **Static provisioning:** quản trị viên hoặc hệ thống hạ tầng đã tạo PV; PVC chọn/bind một PV phù hợp. Với local PV, cấu hình thường có `kubernetes.io/no-provisioner` và PV `nodeAffinity`.

WFFC áp dụng được cho cả **PVC chờ dynamic provisioning** lẫn **PVC chờ bind PV đã tồn tại**, nhưng thời điểm và trách nhiệm khác nhau. Đừng dùng sự kiện `ExternalProvisioning` để kết luận chắc chắn rằng một local PV static sẽ được tạo tự động.

## 3. `volumeBindingMode: Immediate` — bind/provision ngay khi có PVC

Cấu hình dạng:

```yaml
# Trích đoạn StorageClass — chưa đủ thông tin để áp vào cluster.
volumeBindingMode: Immediate
```

Đây là hành vi mặc định của `StorageClass.volumeBindingMode` khi trường bị bỏ qua trong những phiên bản Kubernetes hỗ trợ trường này.

### 3.1 Thời điểm thực hiện

Với dynamic provisioning:

1. Người dùng tạo PVC chỉ định StorageClass Immediate.
2. PV controller/external provisioner xử lý claim, có thể tạo volume ngay theo quy tắc của driver.
3. PVC được bind vào PV nếu provision thành công và các điều kiện phù hợp.
4. Pod consumer có thể được tạo **sau đó**.
5. Scheduler phải chọn node thỏa topology của PV đã bind **cùng** constraints của Pod.

Với static provisioning, PVC có thể bind sớm tới một PV phù hợp trước khi scheduler xét Pod.

```mermaid
sequenceDiagram
    participant O as Người triển khai
    participant API as Kubernetes API
    participant PV as PV controller / CSI provisioner
    participant S as Scheduler
    participant K as Kubelet / CSI node
    O->>API: Tạo PVC dùng StorageClass Immediate
    API->>PV: Quan sát claim mới
    PV->>PV: Chọn PV có sẵn hoặc provision volume
    PV->>API: PVC Bound tới PV
    O->>API: Tạo Pod dùng PVC
    API->>S: Pod cần schedule
    S->>S: Xét PV topology + Pod constraints
    alt Có node phù hợp
        S->>API: Bind Pod vào node
        API->>K: Node xử lý attach/mount
    else Không có giao topology
        S->>API: FailedScheduling; Pod Pending
    end
```

### 3.2 Khi nào Immediate có thể phù hợp?

- Storage backend **không phụ thuộc topology node**, ví dụ một số hệ thống network filesystem hoặc CSI hỗ trợ mount từ nhiều vùng theo thiết kế đã xác minh.
- Workload **không bị ràng buộc vị trí** và có đủ node tương thích với PV đã provision.
- Hệ thống cần chuẩn bị trước PV trước khi Pod consumer xuất hiện, và đã chấp nhận ràng buộc topology.
- Môi trường một zone/hạ tầng nhỏ, không có xung đột topology và yêu cầu vận hành không bắt buộc WFFC.

Immediate **không mặc định sai**. Vấn đề xảy ra khi backend tạo volume có ràng buộc vị trí nhưng scheduler chưa được cung cấp thông tin Pod consumer lúc provisioning.

### 3.3 Trường hợp khó sửa sau khi bind

PVC Immediate có thể `Bound` vào PV zone A, trong khi Pod bắt buộc zone B. Chuyển Pod sang zone A chỉ phù hợp nếu các ràng buộc nghiệp vụ/node cho phép; nếu không, cần thiết kế **volume mới đúng vùng và di chuyển/khôi phục dữ liệu** theo quy trình storage.

**Không** tự sửa `PV.spec.nodeAffinity` để “ép” một volume vật lý zone A thành zone B. Metadata affinity không thể teleport block device sang nơi backend không hỗ trợ attach.

## 4. `WaitForFirstConsumer` — đợi biết Pod tiêu thụ storage

Cấu hình:

```yaml
volumeBindingMode: WaitForFirstConsumer
```

WFFC trì hoãn **binding hoặc dynamic provisioning** cho đến khi scheduler xử lý một Pod dùng PVC, để placement của Pod và PV không tự mâu thuẫn với nhau.

### 4.1 Trình tự logic của WFFC

1. **Tạo StorageClass WFFC** được hỗ trợ bởi provisioner/driver.
2. **Tạo PVC** chỉ định class này. PVC thường ở trạng thái **`Pending`** vì chưa có consumer được scheduler xử lý.
3. **Tạo Pod** (hoặc controller tạo Pod) có volume dùng PVC.
4. Scheduler tìm những node thỏa ràng buộc **Pod**, bao gồm CPU/RAM, selectors, affinity, taints/tolerations và các volume khác.
5. Với **static PV**, scheduler cân nhắc PV hiện có có thể bind và phù hợp node topology. Với **dynamic CSI**, scheduler chọn node khả thi rồi hệ thống provisioning tạo volume ở topology được hỗ trợ.
6. PVC được bind tới một PV phù hợp; nếu cần, volume đã được tạo trên storage backend.
7. Pod được hoàn tất scheduling rồi kubelet/CSI tiến hành attach/mount và khởi động container.

**Không diễn giải sai:** WFFC không nghĩa “Pod phải `Running` trước khi PVC `Bound`”. PVC và node placement được phối hợp **trong quy trình scheduling**; Pod thường chưa chạy trước khi volume có thể sử dụng. Một PVC vẫn Pending khi **chưa có Pod consumer** là hoàn toàn có thể **đúng thiết kế**.

```mermaid
sequenceDiagram
    participant O as Người triển khai
    participant API as Kubernetes API
    participant S as Scheduler VolumeBinding
    participant CSI as External provisioner / PV binder
    participant K as Kubelet
    O->>API: Tạo PVC dùng StorageClass WFFC
    API-->>O: PVC Pending, chờ first consumer
    O->>API: Tạo Pod tham chiếu PVC
    API->>S: Pod cần được schedule
    S->>S: Lọc node: Pod + topology + storage
    S->>API: Chọn node dự kiến cho claim
    Note over S,API: Có thể thấy annotation volume.kubernetes.io/selected-node
    API->>CSI: PVC/node selection được quan sát
    CSI->>CSI: Chọn PV hiện có hoặc provision đúng topology
    CSI->>API: PVC Bound tới PV phù hợp
    S->>API: Bind Pod vào node được chọn
    API->>K: Attach/mount volume và chạy Pod
```

Sơ đồ rút gọn. Bản triển khai có các bước retry, cache, reserve/bind của scheduler và CSI bất đồng bộ; **`volume.kubernetes.io/selected-node` có thể chỉ tồn tại tạm thời** và không phải một API cho người dùng chỉnh tay để điều khiển scheduler.

### 4.2 Vì sao WFFC giảm rủi ro trong multi-zone?

Giả sử:

| Thành phần | Điều kiện |
|---|---|
| Storage backend | Block volume chỉ attach được trong cùng zone. |
| StorageClass | `volumeBindingMode: WaitForFirstConsumer`. |
| PVC | `storageClassName: zonal-wffc`, request 10Gi. |
| Pod | `nodeSelector: topology.kubernetes.io/zone: zone-b`. |
| Node khả thi | Một hoặc nhiều node Ready trong zone B với đủ tài nguyên. |

Nếu driver hỗ trợ dynamic provisioning theo topology, scheduler có thể chọn một node zone B rồi provision volume tương thích zone B. Không phải tạo volume zone A trước khi biết Pod ở đâu.

**Nhưng WFFC không tạo phép màu:** nếu zone B không có capacity, CSI driver không phục vụ zone B, node bị taint không được dung thứ, hoặc Pod có thêm PVC đã bind ở zone A, scheduling vẫn có thể thất bại.

### 4.3 Các trạng thái thường thấy

| Giai đoạn | PVC | Pod | Diễn giải |
|---|---|---|---|
| Đã tạo PVC WFFC, **chưa có Pod** | `Pending` | Chưa có | Có thể hoàn toàn bình thường, chờ consumer. |
| Pod vừa được tạo | `Pending` hoặc đang bind | `Pending` | Scheduler/CSI đang tìm node và provision/bind. |
| Provision/bind thành công | `Bound` | `Pending` / `ContainerCreating` | Kubelet còn phải attach/mount hoặc kéo image. |
| Volume mount, app chạy | `Bound` | `Running` | Không bảo đảm app Ready; còn startup/readiness. |
| Không node nào vừa hợp Pod vừa hợp volume | `Pending` hoặc `Bound` tùy trường hợp | `Pending` | Cần đọc FailedScheduling và constraints. |
| CSI backend lỗi hoặc hết quota | Thường `Pending` trong lúc chờ volume | `Pending` | Đọc PVC events, provisioner và storage backend. |

Đừng báo sự cố chỉ vì PVC `Pending` sau vài giây nếu nó dùng WFFC và chưa có Pod consumer. Nhưng cũng không coi PVC `Pending` **sau khi đã có Pod và FailedScheduling kéo dài** là thành công: cần đọc events, topology và capacity.

## 5. Topology: zone, node, rack và driver-specific keys

### 5.1 Node topology trong Kubernetes

Các node thường có label như:

- `topology.kubernetes.io/zone`;
- `topology.kubernetes.io/region`;
- `kubernetes.io/hostname`;
- topology label riêng theo driver/provider, ví dụ topology key gắn với hạ tầng lưu trữ cụ thể.

**Không giả định mọi node đều có zone label.** Cluster local/on-prem hoặc một số cloud node pool có thể dùng keys khác. Kiểm tra label **trên node thật**.

```bash
kubectl get nodes -o wide
kubectl get nodes \
  -L topology.kubernetes.io/region,topology.kubernetes.io/zone,kubernetes.io/hostname
```

Chỉ dùng lệnh trên để đọc; không thêm/sửa label của node production chỉ để “làm cho scheduling pass”.

### 5.2 PV nodeAffinity là ràng buộc thực tế

Một PV có `spec.nodeAffinity` có thể yêu cầu volume chỉ dùng được bởi node có labels tương ứng. Scheduler sẽ dùng ràng buộc này khi lựa chọn node cho Pod consumer.

Ví dụ **PV local chỉ để minh họa**, **không được apply nếu node chưa có thiết bị/đường dẫn được đội storage chuẩn bị**:

```yaml
apiVersion: v1
kind: PersistentVolume
metadata:
  name: local-pv-example
spec:
  capacity:
    storage: 5Gi
  volumeMode: Filesystem
  accessModes:
    - ReadWriteOnce
  persistentVolumeReclaimPolicy: Retain
  storageClassName: local-wffc-example
  local:
    path: /mnt/local-disk/example
  nodeAffinity:
    required:
      nodeSelectorTerms:
        - matchExpressions:
            - key: kubernetes.io/hostname
              operator: In
              values:
                - REPLACE_WITH_LOCAL_PV_NODE_LABEL
```

Ý nghĩa:

- Volume `local` nằm ở **một node cụ thể** và không tự di chuyển khi Pod cần chạy trên node khác.
- `PV.spec.nodeAffinity` gắn khả năng sử dụng PV với node label đó.
- `persistentVolumeReclaimPolicy: Retain` giữ tài nguyên sau khi PVC bị xóa theo ý nghĩa reclaim, **không phải đảm bảo dữ liệu sẽ tự gắn sang Pod khác**; việc tái sử dụng cần thao tác storage thủ công đúng quy trình.
- PV này chỉ có ý nghĩa khi **đường dẫn local đã tồn tại và được quản trị** trên node, quyền phù hợp và class/claim tương thích.

Đừng tự tạo PV local trỏ tới thư mục bất kỳ trên host; dữ liệu thật có thể bị ghi đè, mount thất bại hoặc bị ảnh hưởng khi node mất.

### 5.3 StorageClass cho local PV

Một StorageClass điển hình cho **static local PV** có thể là:

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: local-wffc-example
provisioner: kubernetes.io/no-provisioner
volumeBindingMode: WaitForFirstConsumer
reclaimPolicy: Retain
```

**Đây là ví dụ cấu hình, không phải thao tác lab được thực thi sẵn.**

- `kubernetes.io/no-provisioner` nghĩa là **Kubernetes không tự provision local volume** theo StorageClass này.
- WFFC cho phép scheduler **chọn PV local đã có** phù hợp node/Pod thay vì binding sớm sai node.
- Nếu **không có PV static phù hợp** hoặc Pod ràng buộc node khác với PV, PVC/Pod có thể Pending mãi.
- Retain cần quản lý lifecycle dữ liệu và cleanup; không xóa PV/PVC production để “thử”.
- Một hệ thống local PV có thể dùng external local static provisioner để hỗ trợ tạo PV resources; đừng nhầm nó với dynamic CSI volume provisioner.

### 5.4 CSI topology và `allowedTopologies`

Một StorageClass của CSI driver có thể giới hạn nơi được provision:

```yaml
# Chỉ là trích đoạn ý tưởng, KHÔNG dùng nguyên xi làm StorageClass thật.
provisioner: REPLACE_WITH_SUPPORTED_CSI_DRIVER_NAME
volumeBindingMode: WaitForFirstConsumer
allowedTopologies:
  - matchLabelExpressions:
      - key: REPLACE_WITH_CSI_TOPOLOGY_KEY
        values:
          - REPLACE_WITH_ALLOWED_TOPOLOGY_VALUE_A
          - REPLACE_WITH_ALLOWED_TOPOLOGY_VALUE_B
```

Ở đây, `allowedTopologies` giới hạn các topology mà provisioner được phép xét. Nhưng **khóa topology phải tương thích với CSI driver thực**. Không phải mọi CSI driver dùng `topology.kubernetes.io/zone` làm key; có driver dùng key riêng.

Các ràng buộc khi chọn node được hình thành từ **giao** của:

1. Node hợp lệ theo Pod selector/affinity, taints/tolerations, CPU/RAM, topology spread, các volume khác;
2. Topology mà CSI driver và StorageClass cho phép;
3. PV đã tồn tại, capacity/quota và khả năng attach;
4. Chính sách scheduler/admission của cluster.

Một `allowedTopologies` rất hẹp có thể khiến không node nào đáp ứng, dù còn nhiều đĩa/capacity ở vùng khác.

### 5.5 CSI topology được công bố qua đâu?

Trong cluster sử dụng CSI, có thể gặp:

- `CSIDriver`: mô tả một số khả năng của driver;
- `CSINode`: thông tin driver trên node, bao gồm topology keys mà driver/node công bố theo hệ thống;
- `CSIStorageCapacity`: thông tin ước lượng capacity theo topology mà một số driver/triển khai cung cấp cho scheduler;
- `PV.spec.csi` và `PV.spec.nodeAffinity`: volume đã provision và ràng buộc topology của nó.

Các đối tượng này **không phải API thay thế nhau**. `CSIStorageCapacity` là tín hiệu cho scheduling khi cơ chế hỗ trợ, không phải bảo đảm tuyệt đối rằng backend sẽ cấp volume ngay; capacity có thể thay đổi và thao tác provision vẫn có thể lỗi.

Lệnh quan sát nếu có quyền:

```bash
kubectl get csidrivers
kubectl get csinodes
kubectl get csistoragecapacities -A
kubectl get storageclasses
```

Không phải cluster nào cũng expose đầy đủ các tài nguyên/đối tượng đó, và quyền RBAC có thể bị giới hạn. Nếu không có quyền cluster-scoped, hỏi đội platform thay vì xin `cluster-admin` cho một bài lab.

## 6. Scheduler quyết định node dựa trên cả storage và compute

Khi Pod dùng PVC, scheduler không chỉ xét CPU/RAM. Nó còn phải giải quyết các volume constraints trước khi hoàn tất việc đặt Pod.

### 6.1 Những yếu tố cần cùng tương thích

| Ràng buộc | Ví dụ | Tác động |
|---|---|---|
| Node selector/required affinity | Pod yêu cầu zone B. | Loại node zone A. |
| Taints và tolerations | Node storage pool có taint riêng. | Pod không có toleration phù hợp không vào node. |
| CPU/RAM request | Pod cần 2 CPU/4Gi. | Node thiếu allocatable không khả thi. |
| Topology spread | `whenUnsatisfiable: DoNotSchedule`. | Có thể loại node dù storage ở đó phù hợp. |
| PVC/PV affinity | PV đã bind chỉ dùng zone A. | Loại node zone B. |
| WFFC dynamic provisioning | CSI chỉ cấp ở một số zone. | Cần node phù hợp nơi có thể provision. |
| Nhiều PVC | Hai claim tới PV ở hai zone khác nhau. | Không có node thỏa cả hai nếu không dùng được cross-zone. |
| Pod affinity/anti-affinity | Cần chạy cùng/khác workload khác. | Có thể tạo xung đột với volume topology. |
| Node readiness/capacity | Node NotReady hoặc không đủ resource. | Không thể schedule/mount an toàn. |

**Điểm chốt:** WFFC **đưa thông tin Pod vào quyết định volume**, nhưng không **nới lỏng** các ràng buộc scheduling khác.

### 6.2 Pod có nhiều PVC: cần giao topology

Ví dụ Pod phải mount cả `data-a` và `logs-b`:

- `data-a` đã Bound vào PV chỉ zone A;
- `logs-b` đã Bound vào PV chỉ zone B;
- hai volume không thể mount ngoài zone tương ứng.

Ngay cả khi Pod có đủ tài nguyên compute, không node nào thỏa cả hai volume. Đổi một PVC mới sang WFFC không tự di chuyển `data-a` đã bound. Cần thay đổi kiến trúc storage, phục hồi/replicate data hoặc điều chỉnh placement theo quy trình an toàn.

### 6.3 `ReadWriteOnce` không có nghĩa “volume tự đi theo Pod”

Access mode xác định một phần cách volume có thể được mount:

| Access mode | Ý nghĩa ở mức API | Không nên suy ra |
|---|---|---|
| `ReadWriteOnce` (RWO) | Volume có thể mount read-write bởi một node tại một thời điểm, theo hỗ trợ CSI/driver. | Pod luôn có thể được gắn trên node/zone bất kỳ; hoặc chỉ có đúng một Pod trên node. |
| `ReadWriteMany` (RWX) | Volume có thể mount read-write bởi nhiều node nếu driver/storage hỗ trợ. | Mọi driver đều hỗ trợ hoặc filesystem đồng bộ ứng dụng là an toàn. |
| `ReadOnlyMany` (ROX) | Nhiều node có thể mount read-only nếu hỗ trợ. | Có thể ghi dữ liệu hoặc tự đổi thành RWX. |
| `ReadWriteOncePod` (RWOP) | Trên tổ hợp CSI/Kubernetes hỗ trợ, giới hạn một Pod dùng PVC theo semantics của tính năng. | Thay thế topology/zone constraints hoặc bảo đảm không có attach delay. |

RWO và RWOP không chuyển volume sang zone khác. Với stateful workload, còn phải cân nhắc **attach/detach, fencing và tính nhất quán dữ liệu** khi Pod bị reschedule sau node failure.

### 6.4 Bẫy `spec.nodeName`: bỏ qua scheduler

Nếu Pod sử dụng PVC thuộc StorageClass WFFC, **không dùng `spec.nodeName` để ép Pod trực tiếp lên node** như mẹo đặt Pod:

```yaml
# KHÔNG dùng ví dụ này với PVC WaitForFirstConsumer.
spec:
  nodeName: node-a
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: data-wffc
```

Khi đặt `nodeName` trực tiếp, Pod có thể **bỏ qua quy trình scheduler**, trong khi WFFC dựa vào scheduler để chọn node và kích hoạt binding/provisioning thích hợp. Kết quả có thể là PVC `Pending` kéo dài, dù Pod đã có nodeName.

Nếu cần giới hạn Pod vào node cụ thể trong lab, dùng **`nodeSelector`** hoặc required node affinity, để scheduler vẫn tham gia:

```yaml
spec:
  nodeSelector:
    kubernetes.io/hostname: REPLACE_WITH_APPROVED_HOSTNAME_LABEL
```

**Không điền `nodeName` hay annotation `volume.kubernetes.io/selected-node` thủ công** để cố vượt qua provisioning. Annotation selected-node do scheduler/điều khiển volume sử dụng và có thể được cập nhật/loại bỏ khi retry.

## 7. Tính bất đồng bộ và thông điệp trong Events

### 7.1 PVC Pending có hai trường hợp rất khác nhau

**Trường hợp hợp lệ:**

- `StorageClass.volumeBindingMode: WaitForFirstConsumer`;
- PVC mới được tạo, **chưa có Pod tham chiếu**;
- PVC Pending, event kiểu **waiting for first consumer to be created before binding**.

Đây là điều kiện chờ theo thiết kế; không cần “sửa storage” bằng cách xóa claim.

**Trường hợp cần điều tra:**

- Pod consumer đã được tạo và scheduler đã xét;
- Pod/PVC Pending kéo dài;
- Events báo thiếu PV phù hợp, không provision được hoặc không node nào thỏa topology/capacity.

Đọc **cả PVC và Pod events**, không chỉ `kubectl get pvc`.

### 7.2 Các thông báo thường gặp và câu hỏi tiếp theo

| Dấu hiệu/Reason | Bước cần hỏi |
|---|---|
| `WaitForFirstConsumer` / waiting for first consumer | Pod consumer đã tồn tại chưa? Có dùng PVC đúng namespace/name không? |
| `ExternalProvisioning` hoặc waiting for a volume to be created | CSI external-provisioner của class có chạy, có quyền và hỗ trợ topology không? |
| `ProvisioningFailed` | Có lỗi capacity/quota, topology parameters, backend API/cloud credentials hay unsupported access mode không? |
| `FailedScheduling` / didn't find available persistent volumes to bind | Có static PV phù hợp dung lượng/accessMode/class/nodeAffinity không? |
| `volume node affinity conflict` | PV chỉ cho node/zone nào, Pod đang yêu cầu node/zone nào? |
| `node(s) had untolerated taint` | Pod cần toleration phù hợp hoặc phải chọn pool khác? |
| `Insufficient cpu/memory` | Dù volume phù hợp, node còn đủ compute requests không? |
| `FailedAttachVolume` | PV/PVC đã Bound, nhưng controller attach lỗi hay bị attach ở node khác? |
| `FailedMount` | CSI node plugin, filesystem, permissions hoặc volume preparation có vấn đề? |
| `Multi-Attach error` | RWO volume còn gắn node khác; cần điều tra detach/fencing, không force detach bừa. |

Reason/message chính xác phụ thuộc Kubernetes/CSI driver và bản triển khai. **Không coi một event là kết luận duy nhất**: đối chiếu timeline Pod/PVC/PV, node, controller logs theo quyền và trạng thái storage backend.

### 7.3 Annotation `selected-node` có ý nghĩa gì?

Ở nhiều luồng WFFC dynamic provisioning, có thể bắt gặp annotation trên PVC:

```text
volume.kubernetes.io/selected-node: <node-name>
```

Nó báo node được chọn trong quá trình provision theo scheduler; volume provisioner dùng thông tin này để tạo volume phù hợp topology. Tuy nhiên:

- Có thể không xuất hiện trong một số giai đoạn hoặc kiểu static binding.
- Có thể được đổi hoặc bỏ khi scheduler/provisioner retry.
- **Không** phải trường cấu hình application owner nên tự đặt để chọn node.
- Nó **không** chứng minh PV đã provision xong hoặc Pod đã gắn volume.

Đọc khi cần và xem cùng PVC events, PV nodeAffinity và Pod scheduling.

## 8. Lab có kiểm soát: quan sát WFFC với StorageClass thật

> **Điều kiện quan trọng:** lab chỉ làm trên cluster đã cấp quyền, có **StorageClass WFFC thật** và CSI driver/local PV đã được platform chuẩn bị. Không tự tạo StorageClass với tên CSI driver giả, không provision đĩa public/production và không xóa claim chứa dữ liệu thật. Việc cấp volume có thể phát sinh chi phí hoặc giới hạn quota.

### 8.1 Bước 1 — Xác minh đúng cluster và StorageClass

Các lệnh chỉ đọc:

```bash
kubectl config current-context
kubectl version
kubectl get storageclasses
kubectl get nodes \
  -L topology.kubernetes.io/zone,kubernetes.io/hostname
kubectl get namespace storage-topology-lab
```

Đọc class **được đội platform phê duyệt**:

```bash
# Thay <approved-wffc-storageclass> bằng tên StorageClass thật.
kubectl get storageclass <approved-wffc-storageclass> -o yaml
```

Xác minh:

- `provisioner` là driver thực/`no-provisioner` được chuẩn bị;
- `volumeBindingMode: WaitForFirstConsumer`;
- `allowedTopologies`, parameters và accessModes tương ứng với tài nguyên sẵn có;
- `reclaimPolicy` là `Delete` hay `Retain` để biết hệ quả cleanup;
- yêu cầu `ResourceQuota`, encryption, volume size minimum và chi phí;
- nếu là static local PV, **phải có PV đã được platform cung cấp**, không thể trông vào `no-provisioner` tạo volume mới.

Nếu cluster không có class WFFC phù hợp, dừng tại phần **phân tích lý thuyết**; đừng sửa StorageClass đang dùng chung chỉ để chạy lab.

### 8.2 Bước 2 — Chuẩn bị namespace riêng

Nếu namespace lab chưa tồn tại và được phép tạo:

```bash
kubectl create namespace storage-topology-lab
```

Lệnh trên là **thao tác ghi**. Nếu namespace đã tồn tại hoặc được dùng chung, cần sự chấp thuận của owner trước khi tạo PVC/Pod trong đó. Với môi trường quota nghiêm ngặt, đọc quota/limits trước:

```bash
kubectl get resourcequota,limitrange -n storage-topology-lab
```

### 8.3 Bước 3 — Tạo PVC WFFC chưa có consumer

Lưu thành `wffc-pvc.yaml`:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: wffc-data
  namespace: storage-topology-lab
  labels:
    app.kubernetes.io/part-of: wffc-lab
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: REPLACE_WITH_APPROVED_WFFC_STORAGECLASS
  resources:
    requests:
      storage: 1Gi
```

Phải thay `REPLACE_WITH_APPROVED_WFFC_STORAGECLASS` bằng **StorageClass thật** đã kiểm tra. Claim 1Gi chỉ phù hợp nếu driver/SC cho phép dung lượng này; nhà cung cấp có thể yêu cầu tối thiểu lớn hơn, quota hoặc loại access mode khác.

Kiểm tra rồi apply khi có quyền:

```bash
kubectl apply --dry-run=server -f wffc-pvc.yaml
kubectl diff -f wffc-pvc.yaml

# LỆNH GHI trên cluster lab:
kubectl apply -f wffc-pvc.yaml

# Quan sát claim khi CHƯA có Pod consumer:
kubectl get pvc wffc-data -n storage-topology-lab
kubectl describe pvc wffc-data -n storage-topology-lab
```

**Kỳ vọng WFFC phổ biến:** PVC chưa Bound và ở trạng thái `Pending`, event chờ consumer. Nếu claim đã Bound ngay, đừng tự tuyên bố cơ chế WFFC sai: kiểm tra class thật, claim/PV được pre-bind hay đã có consumer nào khác, provisioner và controller workflow.

**Lưu ý:** server dry-run/`kubectl diff` không thực hiện việc provision storage thật; `kubectl diff` có thể trả exit code 1 khi có thay đổi dự kiến.

### 8.4 Bước 4 — Tạo một Pod consumer có ràng buộc node qua scheduler

Để quan sát topology, chọn **một node được phép chạy Pod và mount class đó**. Đọc label `kubernetes.io/hostname` trên node, rồi thay placeholder trong manifest. Nếu chưa có thông tin driver/zone, để scheduler tự chọn node có thể phù hợp bằng cách **bỏ cả `nodeSelector`**, thay vì bịa nhãn.

Lưu thành `wffc-consumer.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: wffc-consumer
  namespace: storage-topology-lab
  labels:
    app: wffc-consumer
spec:
  # Bỏ nodeSelector nếu không có node lab đã được platform xác nhận.
  # KHÔNG dùng spec.nodeName với PVC WaitForFirstConsumer.
  nodeSelector:
    kubernetes.io/hostname: REPLACE_WITH_APPROVED_NODE_HOSTNAME_LABEL
  terminationGracePeriodSeconds: 10
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: writer
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "WFFC consumer started"
          echo "lab-data" > /data/check.txt
          cat /data/check.txt
          exec sleep 3600
      resources:
        requests:
          cpu: 20m
          memory: 32Mi
        limits:
          memory: 128Mi
      volumeMounts:
        - name: data
          mountPath: /data
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: wffc-data
```

**Quan trọng:**

- `nodeSelector` là **bộ lọc của scheduler**, không bỏ qua scheduler.
- Giá trị `REPLACE_WITH_APPROVED_NODE_HOSTNAME_LABEL` phải được thay; nếu không, Pod sẽ `Pending` vì không có node match label.
- Pod dùng PVC `wffc-data` **cùng namespace**. Không tham chiếu PVC từ namespace khác như một volume Pod thông thường.
- Dùng image/memory nhỏ cho lab; một số StorageClass/CSI driver không hỗ trợ `fsGroup` hoặc volume permission handling cần cấu hình riêng. Khi có `Permission denied`, xem CSIDriver/FSGroup behavior và chính sách mount, **không tự cho Pod privileged**.
- `busybox:1.36` là image minh họa; trên cluster restricted phải dùng image được phê duyệt/pin digest và cấu hình securityContext phù hợp.
- Không khai báo `hostPath` hoặc `hostNetwork` để “chữa” lỗi storage topology.

### 8.5 Bước 5 — Server dry-run, áp và quan sát binding

```bash
kubectl apply --dry-run=server -f wffc-consumer.yaml
kubectl diff -f wffc-consumer.yaml

# LỆNH GHI, chỉ trong namespace lab:
kubectl apply -f wffc-consumer.yaml

# Quan sát trạng thái Pod/PVC:
kubectl get pod wffc-consumer -n storage-topology-lab -o wide
kubectl get pvc wffc-data -n storage-topology-lab
kubectl describe pod wffc-consumer -n storage-topology-lab
kubectl describe pvc wffc-data -n storage-topology-lab
kubectl get events -n storage-topology-lab \
  --sort-by=.metadata.creationTimestamp
```

**Kỳ vọng thành công:**

1. Scheduler tìm được node phù hợp và provisioning/binding xử lý claim.
2. PVC chuyển từ `Pending` sang `Bound` tới một PV.
3. Pod có `spec.nodeName` do scheduler điền và tiến tới `Running` nếu CSI attach/mount thành công.
4. Log của container ghi và đọc được `lab-data` tại `/data/check.txt`.

**Nếu Pod còn Pending:** không tự thay StorageClass hoặc xoá PVC ngay. Đọc events xem vướng scheduling compute, không tìm PV, topology conflict, thiếu capacity hay provisioner lỗi.

### 8.6 Bước 6 — So Pod node với PV topology

Các lệnh chỉ đọc:

```bash
# Node scheduler đã đặt Pod:
kubectl get pod wffc-consumer -n storage-topology-lab \
  -o jsonpath='{.spec.nodeName}{"\n"}'

# PV được bind:
kubectl get pvc wffc-data -n storage-topology-lab \
  -o jsonpath='{.spec.volumeName}{"\n"}'

# Xem annotation selected-node khi còn tồn tại:
kubectl get pvc wffc-data -n storage-topology-lab \
  -o jsonpath='{.metadata.annotations.volume\.kubernetes\.io/selected-node}{"\n"}'

# Đọc PVC đầy đủ:
kubectl get pvc wffc-data -n storage-topology-lab -o yaml
```

Sau khi lấy tên PV thật từ `.spec.volumeName`, nếu có quyền đọc PV cluster-scoped:

```bash
# Thay <bound-pv-name> bằng giá trị PVC.spec.volumeName.
kubectl get pv <bound-pv-name> -o yaml
kubectl describe pv <bound-pv-name>
```

So:

| Trường | Câu hỏi |
|---|---|
| `Pod.spec.nodeName` | Pod chạy trên node nào? |
| `Node.metadata.labels` | Node thuộc zone/rack/topology nào theo driver? |
| `PVC.spec.volumeName` | PVC được bind vào PV nào? |
| `PV.spec.nodeAffinity` | PV yêu cầu node có labels gì? |
| `StorageClass.allowedTopologies` | Dynamic provisioner được phép chọn topology nào? |
| `PVC.metadata.annotations["volume.kubernetes.io/selected-node"]` | Có thấy node được chọn trong quá trình provisioning không? |
| `PV.spec.csi.driver` | Driver nào quản lý volume (nếu là CSI PV)? |

**Không kỳ vọng mọi PV đều bắt buộc có nodeAffinity**: một số storage network có thể mount nhiều vùng/nhiều node và không cần ràng buộc zone tương tự. Với local PV hoặc zonal block, affinity/topology thường rất quan trọng.

### 8.7 Bước 7 — Kiểm tra file nhỏ và vòng đời PVC/PV

Nếu Pod Running:

```bash
kubectl logs wffc-consumer -n storage-topology-lab -c writer
kubectl exec -n storage-topology-lab wffc-consumer -c writer -- \
  cat /data/check.txt
```

Không tải dữ liệu thật vào volume lab; file chỉ chứa chuỗi `lab-data`. PVC/PV không phải backup, và reclaim policy không bảo đảm dữ liệu được bảo quản nếu cloud/backend xóa volume theo policy.

**Phân biệt với `emptyDir`:** dữ liệu trên PV/PVC có thể tồn tại qua việc **thay Pod** nếu cùng PVC được sử dụng lại hợp lệ và storage backend vẫn giữ dữ liệu. Nhưng nếu volume có `reclaimPolicy: Delete` và PVC bị xóa, backing volume có thể cũng bị xóa theo quá trình reclaim.

### 8.8 Bước 8 — Dọn dẹp có kiểm soát

Đầu tiên đọc reclaim policy của PV/class:

```bash
kubectl get storageclass <approved-wffc-storageclass> -o yaml
kubectl get pvc wffc-data -n storage-topology-lab -o yaml
```

Dòng đầu yêu cầu thay placeholder bằng đúng StorageClass đã dùng. Với PVC đã Bound, xem `PV.spec.persistentVolumeReclaimPolicy` và các finalizers liên quan nếu có quyền.

Sau đó, **chỉ với tài nguyên lab đã xác nhận không có dữ liệu cần giữ**, xóa Pod trước:

```bash
# LỆNH GHI trong lab:
kubectl delete pod wffc-consumer -n storage-topology-lab \
  --ignore-not-found
```

**Chỉ xóa PVC khi chủ sở hữu storage xác nhận có thể xóa volume/dữ liệu** và đã hiểu hậu quả `Delete/Retain`:

```bash
# LỆNH GHI: có thể dẫn tới xóa backing volume khi reclaimPolicy=Delete.
kubectl delete pvc wffc-data -n storage-topology-lab \
  --ignore-not-found
```

Không xóa PV cluster-scoped, StorageClass hay CRD/driver/controller của môi trường. Nếu policy `Retain`, backing PV/volume có thể còn và cần cleanup riêng theo runbook, tránh rò tài nguyên/chi phí.

## 9. Lab phân tích lỗi topology mà không cố tình tạo volume sai

Không cần tạo hai PVC trái zone để “chứng minh” xung đột trên cloud: cách đó có thể cấp đĩa thật gây chi phí. Hãy dùng tình huống giả định để phân tích.

### 9.1 Trường hợp A — Immediate tạo đĩa zone A

| Yếu tố | Giá trị |
|---|---|
| StorageClass | `Immediate`, CSI block zonal. |
| PVC | Tạo trước Pod, PV `Bound` zone A. |
| Pod | `nodeSelector` chỉ zone B. |
| Kết quả | Pod `Pending` do không có node thỏa PV nodeAffinity + Pod selector. |

**Cách xử lý đúng:**

- Xác minh volume thực sự bị giới hạn zone A bằng PV/nodeAffinity/driver docs.
- Nếu chấp nhận chạy Pod zone A, cập nhật placement theo change review.
- Nếu Pod bắt buộc zone B, dùng storage/provisioning đúng topology rồi **di chuyển/khôi phục dữ liệu** an toàn; đừng sửa affinity metadata để giả lập khả năng attach.
- Với claim **mới chưa chứa dữ liệu**, có thể chọn StorageClass WFFC phù hợp ngay từ đầu.

### 9.2 Trường hợp B — WFFC nhưng không có node hợp lệ

| Yếu tố | Giá trị |
|---|---|
| StorageClass | WFFC, CSI chỉ có capacity ở zone A. |
| Pod | Bắt buộc zone B và yêu cầu CPU cao. |
| PVC | `Pending` vì chưa provision được. |
| Kết quả | Pod `Pending`; scheduler không tìm được node/topology phù hợp. |

Đây **không** phải lỗi do WFFC “đợi quá lâu” đơn thuần. Phải kiểm tra `allowedTopologies`, PV/driver capacity và Pod compute constraints. Thay sang Immediate có thể làm PVC Bound ở A **nhưng Pod vẫn không schedule được ở B**, tức chỉ che triệu chứng.

### 9.3 Trường hợp C — Local PV có sẵn ở Node A

| Yếu tố | Giá trị |
|---|---|
| StorageClass | `kubernetes.io/no-provisioner`, WFFC. |
| PV | Static local PV `nodeAffinity` Node A. |
| Pod | Chỉ được chạy ở Node B. |
| Kết quả | Không có PV local nào thỏa Node B; Pod/PVC Pending. |

Không xóa `nodeAffinity` trên local PV để “tự dùng volume trên Node B”. Tạo/chuẩn bị một PV thực ở Node B hoặc đổi placement có kiểm soát.

### 9.4 Trường hợp D — Pod chỉ định `nodeName`

Pod có `spec.nodeName: node-a` từ manifest và PVC WFFC chưa Bound. Nó có thể không đi qua scheduler để kích hoạt delayed binding, khiến PVC chờ mãi.

**Sửa:** bỏ `spec.nodeName` khỏi **Pod template** và dùng nodeSelector/affinity, rồi tạo lại Pod theo quy trình. **Không** chỉnh sửa trực tiếp `Pod.spec.nodeName` của Pod đang chạy để chữa; trường này và các quy tắc update Pod có ràng buộc riêng.

### 9.5 Trường hợp E — Claim Bound, Pod bị `FailedAttachVolume`

Đây thường là **bước sau scheduling**:

- Node đã được chọn và PV/PVC Bound.
- CSI attach/detach controller hoặc node plugin không hoàn thành.
- Có thể do volume đã gắn node khác (RWO), cloud quota, quyền IAM, driver lỗi hoặc node/network.

WFFC không sửa được mọi lỗi attach. Phân biệt **node topology conflict trước scheduling** với **attach/mount error sau scheduling** để chẩn đoán đúng thành phần.

## 10. Runbook phân tích PVC/Pod Pending

### 10.1 Bước đầu: đúng context và đúng resource

```bash
kubectl config current-context
kubectl get storageclasses
kubectl get pvc -n storage-topology-lab
kubectl get pods -n storage-topology-lab -o wide
kubectl get events -n storage-topology-lab \
  --sort-by=.metadata.creationTimestamp
```

Sau đó đọc đúng claim và consumer:

```bash
kubectl describe pvc wffc-data -n storage-topology-lab
kubectl describe pod wffc-consumer -n storage-topology-lab
kubectl get pvc wffc-data -n storage-topology-lab -o yaml
kubectl get pod wffc-consumer -n storage-topology-lab -o yaml
```

**Trình tự câu hỏi:**

1. Claim dùng `storageClassName` nào? Class đó có tồn tại, `volumeBindingMode` gì?
2. Có Pod consumer nào thật sự dùng claim đó trong **cùng namespace** không?
3. Pod có phải do scheduler quản lý hay đã bị ép `spec.nodeName`?
4. Pod có `nodeSelector/affinity/taints/tolerations` khiến không có node phù hợp?
5. PVC đã Bound chưa? Nếu Bound, PV có `nodeAffinity` xung đột với node không?
6. Với WFFC dynamic, CSI provisioner có support topology/capacity, `allowedTopologies` đúng không?
7. Với local static, có PV phù hợp dung lượng/class/access mode/nodeAffinity không?
8. Nếu PV Bound và Pod scheduled, lỗi nằm ở **attach/mount/image/permission** hay không?
9. Có các volume khác trong cùng Pod gây xung đột topology hoặc Multi-Attach không?
10. ReclaimPolicy/chi phí/dữ liệu có cho phép thay PVC/PV không? Nếu không, dừng trước khi xóa.

### 10.2 Ma trận lỗi hay gặp

| Hiện tượng | Giả thuyết | Hướng xử lý |
|---|---|---|
| PVC WFFC Pending, không có Pod | Bình thường đang đợi first consumer. | Không xóa claim; tạo Pod theo kế hoạch. |
| PVC WFFC Pending, Pod Pending không có candidate node | Pod selector/taint/resources và topology không giao. | Đọc FailedScheduling; kiểm tra node labels/compute/storage. |
| PVC Pending, event `ExternalProvisioning` lặp lại | Provisioner chưa tạo được volume hoặc chưa thấy yêu cầu phù hợp. | CSI controller events/logs theo quyền, class, selected-node. |
| `ProvisioningFailed` / no capacity | Backend quota/capacity/allowedTopologies hoặc parameters sai. | StorageClass/CSI backend/capacity, không hạ security. |
| PV Bound zone A, Pod yêu cầu B | `volume node affinity conflict`. | Sửa placement hoặc di chuyển dữ liệu/volume đúng zone. |
| Local PV có `nodeAffinity` nhưng Pod chạy nơi khác | Static PV không thể đi theo node khác. | Cân nhắc nodeSelector đúng node có PV hoặc thêm PV vật lý khác. |
| Pod có `spec.nodeName`, PVC WFFC Pending | Scheduler bị bypass. | Bỏ nodeName, dùng nodeSelector/required affinity qua controller. |
| Pod `Pending` dù volume hợp zone | Không đủ CPU/RAM, taint/anti-affinity, topology spread. | Đọc events thay vì chỉ nhìn PVC. |
| `FailedAttachVolume` sau PVC Bound | CSI attach, Multi-Attach, cloud API, quota hoặc node vấn đề. | Attach/detach status, driver logs, node, không force detach tùy tiện. |
| `FailedMount` sau Pod đã schedule | CSI node plugin/filesystem/permissions. | Pod events, CSI node health và driver docs. |
| WFFC tạo PV ở zone không mong muốn | Pod placement/selected node hoặc topology key/cấu hình CSI. | So Pod node, PV nodeAffinity, StorageClass allowedTopologies. |
| PVC mới dùng class khác với dự định | Default StorageClass hoặc sai `storageClassName`. | Đọc `PVC.spec.storageClassName` và annotation default class. |
| PVC vừa xóa, PV mất luôn | `reclaimPolicy: Delete`. | Kiểm tra backup/retention, không giả định có thể undo. |
| PVC Bound nhưng Pod không ghi được | FS ownership, mountOptions, volumeMode, readOnly hoặc app. | Kubelet events, fsGroup/permissions, Pod securityContext. |

### 10.3 Phân biệt StorageClass và PVC fields

- `volumeBindingMode` là trường **StorageClass**, không đặt trong `PVC.spec` hoặc `Pod.spec.volumes[]`.
- `allowedTopologies` là thuộc tính provisioning của **StorageClass**; nodeAffinity của **PV** giới hạn node dùng volume cụ thể.
- `storageClassName` trong PVC là tên class được yêu cầu; bỏ trống có thể nhận **default StorageClass** theo cấu hình admission, **khác** với `storageClassName: ""` dùng để yêu cầu không dùng class trong một số kịch bản static binding.
- `PVC.spec.volumeName` chỉ rõ PV muốn bind nếu dùng pre-binding; có thể bỏ qua việc chọn PV tối ưu theo topology nếu gán sai. Không dùng pre-binding để vượt constraints scheduler.
- Sửa StorageClass/PVC đã dùng chung không phải phương pháp chữa lỗi topology an toàn; nhiều field bị ràng buộc immutability, và volume đã tồn tại **không tự chuyển zone** khi metadata đổi.

### 10.4 “Scheduler quyết định xong” vẫn không đồng nghĩa ứng dụng phục vụ

Sau PVC Bound và Pod đã có node:

1. Volume attach phải thành công nếu driver yêu cầu.
2. Kubelet/CSI node plugin phải mount được filesystem/volume.
3. Pod securityContext/fsGroup và mount options phải phù hợp.
4. Container image phải pull/chạy được.
5. App phải đọc/ghi được dữ liệu và đạt readiness.
6. Service/EndpointSlice/network phải hướng tới đúng Pod Ready nếu có client.

Đừng chỉ dựa vào PVC Bound để công bố workload production khỏe. Quan sát Pod conditions, events, app log và phép thử thực.

## 11. Thiết kế an toàn cho Deployment, StatefulSet và CronJob

### 11.1 Deployment với một PVC RWO

Nếu Deployment có nhiều replica dùng **cùng một PVC RWO**, behavior phụ thuộc storage driver và vị trí replica. RWO thường cho phép volume được mount read-write bởi **một node** tại một thời điểm, không đồng nghĩa chỉ một Pod trên node.

Các Pod trên **những node khác nhau** có thể gặp Multi-Attach/scheduling conflict khi dùng cùng PVC. Trước khi scale:

- Xác định app có an toàn khi nhiều process đọc/ghi cùng filesystem không.
- Xác nhận accessMode phù hợp (RWX hay RWOP nếu cần bảo đảm một Pod, theo driver).
- Nếu stateful có dữ liệu riêng từng replica, thường dùng StatefulSet `volumeClaimTemplates` để mỗi ordinal có PVC riêng.
- Xem concurrency, PodDisruptionBudget, node failure và storage attach/detach khi rollout.

### 11.2 StatefulSet và volumeClaimTemplates

StatefulSet tạo PVC theo template cho mỗi Pod, giúp dữ liệu của replica/ordinal được quản lý ổn định hơn. Nhưng:

- PVC/PV có thể bị ràng buộc một zone/node cụ thể sau binding.
- Khi Pod được thay, scheduler phải tìm node phù hợp với **PV đã tồn tại**, không tái-provision volume khác chỉ vì StorageClass là WFFC.
- Nếu node/zone không còn khả dụng, **PVC vẫn Bound** nhưng Pod có thể Pending.
- WFFC **giúp việc provision lần đầu** phù hợp placement; không bảo đảm tự chuyển dữ liệu sau thảm họa zone.

Đối với high availability, cần chính sách replication/storage cross-zone, snapshot/backup và diễn tập khôi phục; volume binding mode **không thay DR**.

### 11.3 CronJob/Job ngắn hạn

Job có Pod được tạo theo lịch. Với PVC WFFC chỉ dùng cho Job:

- Claim có thể Pending giữa các lần Job nếu chưa có consumer.
- Khi Job Pod được tạo, scheduler có thể kích hoạt binding/provisioning theo topology.
- Nếu Job xong nhưng PVC/PV vẫn giữ dữ liệu, reclaim/retention phải được quản lý.
- Nếu nhiều Job chạy đồng thời dùng cùng PVC RWO, cần xét access mode/node scheduling và consistency, không giả định volume mount song song được.

### 11.4 Autoscaling và topology

HPA tăng replicas không tự mở rộng volume hoặc làm PV multi-zone. Cluster Autoscaler thêm node cũng không tự sửa một PV đã bind zone A thành volume zone B.

Nếu scheduler không thấy node đủ khả năng cho WFFC volume, autoscaler có thể hoặc không thể giải quyết tùy node group template, CSI capacity/topology và integration. Không hứa “thêm node là PVC chắc chắn Bound”.

## 12. Vận hành StorageClass và vòng đời dữ liệu

### 12.1 Các lựa chọn StorageClass ảnh hưởng điều gì?

| Trường | Ý nghĩa | Cảnh báo |
|---|---|---|
| `provisioner` | Driver/backend tạo PV động hoặc `no-provisioner`. | Không thay bằng tên giả; không mọi driver hỗ trợ topology. |
| `volumeBindingMode` | `Immediate` hoặc `WaitForFirstConsumer`. | Chọn khi thiết kế class; không kỳ vọng sửa class cũ sẽ di chuyển PV đã bind. |
| `allowedTopologies` | Giới hạn nơi có thể provision. | Key và values phải khớp CSI topology thật, không đoán zone. |
| `parameters` | Cấu hình volume theo driver (type, filesystem, encryption...). | Là implementation-specific; có thể chứa giới hạn vùng/hiệu suất/chi phí. |
| `reclaimPolicy` | `Delete` hoặc `Retain` cho PV động theo class. | Có thể xóa backing volume/dữ liệu khi PVC bị xóa. |
| `allowVolumeExpansion` | Cho phép thao tác mở rộng PVC nếu driver hỗ trợ. | Không đồng nghĩa tự resize volume khi Pod cần nhiều dữ liệu; không chuyển zone. |
| `mountOptions` | Tùy chọn mount cho volume. | Sai option có thể làm mount thất bại. |
| Default StorageClass annotation | Class được chọn khi PVC không chỉ định class theo admission. | Nhiều default class hoặc đổi default cần quản trị nhất quán. |

**Không sửa trực tiếp StorageClass dùng chung production** để thử WFFC. Các trường của StorageClass có ràng buộc bất biến; kể cả tạo class mới, những PVC/PV đã Bound không tự đổi class/mode/topology. Thường cần:

1. Tạo **StorageClass mới** được kiểm soát phiên bản.
2. Chuyển những workload/claim **mới** sang class mới.
3. Với dữ liệu cũ, lên kế hoạch snapshot/backup/restore, replication hoặc migration theo cơ chế driver.
4. Soak test trước khi mở rộng, có phương án rollback và tránh mất dữ liệu.

### 12.2 WFFC và bảo vệ dữ liệu không phải cùng một bài toán

WFFC bảo vệ **quyết định placement/provision ban đầu** trước xung đột topology; nó **không** thay thế:

- Backup, snapshot và restore/PITR.
- Multi-zone replication hoặc distributed storage.
- Encryption-at-rest/in-transit do provider/driver hỗ trợ.
- Quy trình fencing/attach an toàn khi node chết.
- Kiểm soát xóa PVC/PV, reclaimPolicy và finalizers.
- Khả năng tự phục hồi ứng dụng, readiness và dữ liệu nhất quán.

Một đĩa zonal WFFC tạo đúng zone B vẫn có thể trở nên không khả dụng nếu **cả zone B sự cố**. Không đồng nghĩa cluster đa vùng có storage đa vùng.

### 12.3 Quy trình thay đổi và kiểm thử an toàn

Trước thay đổi StorageClass hoặc scheduling constraints:

1. Xác định các PVC/PV/Pod/StatefulSet dùng StorageClass hiện tại.
2. Kiểm kê **địa chỉ dữ liệu vật lý và topology** thực tế, capacity/quota, accessModes, reclaimPolicy.
3. Phân tích node pools, zones, Pod affinity/taints và các volume khác.
4. Đánh giá trường hợp quay lại node/zone ban đầu hoặc restore sang vùng khác.
5. Thử với dữ liệu giả và claim mới trên namespace lab, không xóa volume production.
6. Đo thời gian PVC Pending → Bound, Pod Pending → Running, attach/mount và readiness.
7. Kiểm tra scheduler/CSI events và lỗi hiếm như provision retry/insufficient capacity.
8. Đồng bộ Helm/GitOps nguồn chân lý, tránh manual patch gây drift.
9. Có rollback/DR cho dữ liệu, không chỉ rollback manifest.
10. Theo dõi storage capacity/cost và tài nguyên mồ côi sau cleanup.

## 13. Bài tập tình huống

### Tình huống A — PVC WFFC Pending khi chưa tạo Pod

Bạn tạo claim `report-data` dùng StorageClass WFFC. Sau vài phút, `kubectl get pvc` vẫn Pending và event nói waiting for first consumer.

**Câu hỏi:** Có cần xóa PVC hoặc đổi sang Immediate không?

**Gợi ý:** Chưa. Đó có thể là ngữ nghĩa đúng của WFFC. Kiểm tra class thật và đợi Pod consumer hợp lệ được scheduler xử lý; đánh giá status sau khi tạo Pod.

### Tình huống B — Immediate PV zone A và Pod bắt buộc zone B

PVC đã Bound vào PV nodeAffinity zone A. Pod yêu cầu nodeSelector zone B và Pending.

**Câu hỏi:** Có thể sửa `PV.spec.nodeAffinity` sang zone B để chạy không?

**Gợi ý:** Không nên. Metadata không chuyển đĩa thật; cần thay Pod placement nếu phù hợp, hoặc provision volume mới đúng vùng và migrate/restore data.

### Tình huống C — WFFC nhưng Pod có `spec.nodeName`

Claim WFFC chờ mãi, Pod YAML có `nodeName: worker-3`.

**Câu hỏi:** Tại sao ép node có thể khiến binding không tiến triển?

**Gợi ý:** Pod bỏ qua scheduler, mà WFFC cần scheduler chọn node/provision. Bỏ nodeName; dùng nodeSelector/required affinity trong template rồi tạo Pod đúng quy trình.

### Tình huống D — Local PV có nodeAffinity tới node đã hỏng

StatefulSet Pod cần mount PVC Bound tới local PV trên Node X. Node X mất, các node khác còn CPU/RAM.

**Câu hỏi:** WFFC có tự chuyển volume sang Node Y không?

**Gợi ý:** Không. PV đã Bound và local data chỉ ở Node X. Cần DR/replication/restore hoặc thay thế storage phù hợp; không tự xóa PV cũ.

### Tình huống E — Pod cần hai PVC ở hai zone

PVC A chỉ gắn ở zone 1, PVC B chỉ ở zone 2. Pod cần mount cả hai.

**Câu hỏi:** Vì sao thêm node ở zone 1 chưa chắc giải quyết?

**Gợi ý:** Không có node thỏa **giao topology** của cả hai PV nếu chúng chỉ gắn riêng từng zone. Cần kiến trúc storage/placement khác.

### Tình huống F — CSIStorageCapacity báo còn chỗ nhưng ProvisioningFailed

Scheduler chọn node phù hợp, annotation selected-node có giá trị, nhưng CSI backend báo hết quota.

**Câu hỏi:** Tín hiệu capacity có phải cam kết provision được không?

**Gợi ý:** Không. Đây là dữ liệu ước lượng/bất đồng bộ tùy driver. Kiểm tra backend quota, driver event và capacity thực, retry hợp lý; đừng sửa PV nodeAffinity.

### Tình huống G — StorageClass WFFC mới nhưng StatefulSet cũ vẫn Pending

Đội platform tạo StorageClass WFFC mới. StatefulSet cũ có PVC Bound vào PV zone A, Pod giờ bị yêu cầu chạy zone B.

**Câu hỏi:** Vì sao đổi tên class trong template không tự chuyển dữ liệu cũ?

**Gợi ý:** PV/PVC cũ đã bound, không được re-provision chỉ vì class mới tồn tại. Cần kế hoạch migration/restore và xử lý template/claim lifecycle.

### Tình huống H — Bị `FailedAttachVolume` sau PVC Bound

Pod có nodeName do scheduler đặt, PVC Bound, nhưng Pod không chạy và có `Multi-Attach error`.

**Câu hỏi:** Đây là “chưa có first consumer” không?

**Gợi ý:** Không. Volume đã được bind, sự cố ở attach/detach hoặc truy cập storage. Kiểm tra RWO, node cũ, CSI controller, fencing và thời gian detach.

### Tình huống I — Nhầm `storageClassName: ""` với bỏ trống

Một claim định bind PV static nhưng trường `storageClassName` bị xóa khỏi YAML, cluster có default StorageClass.

**Câu hỏi:** Điều gì có thể xảy ra?

**Gợi ý:** Claim có thể được gán default class theo admission, dẫn đến dynamic provisioning khác dự kiến. Muốn tắt class trong ngữ cảnh static phù hợp, phải hiểu semantics `storageClassName: ""`, không suy hai cách là tương đương.

### Tình huống J — Xóa PVC lab làm đĩa thật biến mất

StorageClass dùng `reclaimPolicy: Delete` và người vận hành xóa PVC tưởng chỉ xóa object Kubernetes.

**Câu hỏi:** Cần có kiểm tra nào trước khi cleanup?

**Gợi ý:** PV reclaim policy, backing volume ownership, finalizers, dữ liệu cần giữ/backup, CSI deletion behavior, cloud cost và sự chấp thuận owner.

## 14. Câu hỏi tự kiểm tra

1. `StorageClass.volumeBindingMode` nhận những giá trị nào?
2. `volumeBindingMode` được khai báo trong StorageClass, PVC hay Pod?
3. `Immediate` thường bind/provision ở thời điểm nào?
4. WFFC thường để PVC ở trạng thái gì khi chưa có Pod consumer?
5. WFFC có đòi Pod Running trước khi PVC Bound không?
6. Scheduler cần xét những ràng buộc nào khi một Pod dùng PVC?
7. Vì sao `Immediate` có thể tạo volume ở sai zone của Pod?
8. WFFC có giúp giảm xung đột topology trong dynamic CSI provisioning như thế nào?
9. `PV.spec.nodeAffinity` khác `StorageClass.allowedTopologies` ra sao?
10. Tại sao `allowedTopologies` không nên dùng key zone tự đoán?
11. Có thể dùng WFFC cho local static PV không? Ai tạo PV?
12. `kubernetes.io/no-provisioner` có tự tạo volume khi Pod xuất hiện không?
13. Vì sao `spec.nodeName` nguy hiểm khi dùng PVC WFFC?
14. Khác biệt giữa `nodeName` và `nodeSelector` trong ví dụ WFFC?
15. Annotation `volume.kubernetes.io/selected-node` phản ánh điều gì?
16. Nếu PVC đã Bound mà Pod chưa Running, các bước nào còn chưa hoàn tất?
17. PVC Bound vào PV chỉ zone A có tự chuyển zone khi Pod muốn zone B không?
18. Khi Pod dùng nhiều PVC khác nhau, scheduler cần xét chúng như thế nào?
19. `CSIStorageCapacity` có bảo đảm tạo được volume không?
20. AccessMode `ReadWriteOnce` có đồng nghĩa mỗi PVC chỉ có một Pod không?
21. Khi nào dùng `ReadWriteOncePod` và cần kiểm tra hỗ trợ gì?
22. Tại sao WFFC không thay thế snapshot/backup/DR?
23. `reclaimPolicy: Delete` có hậu quả gì khi xóa PVC?
24. Nếu StorageClass mới có WFFC, PVC cũ Bound có tự thay PV không?
25. Những trường hợp nào khiến Pod Pending dù PV topology đã đúng?
26. Vì sao đôi khi nên giữ Immediate thay vì áp WFFC cho mọi StorageClass?
27. Tại sao Pod có nodeName sau khi scheduler đặt khác với Pod được khai báo nodeName trước scheduling?
28. Trong StatefulSet, WFFC tác động chủ yếu vào lần cấp claim nào?
29. Khi nào `FailedAttachVolume` không phải lỗi binding mode?
30. Trong lab, lệnh nào cho thấy Pod node, PVC PV name và PV nodeAffinity?

**Đáp án ngắn:** (1) Immediate, WaitForFirstConsumer. (2) StorageClass. (3) Khi PVC được tạo/quan sát, trước khi biết Pod. (4) Pending có thể bình thường. (5) Không, scheduler phối hợp binding trước khi Pod thực sự chạy. (6) CPU/RAM, affinity/taints, topology, PV/PVC, các volume khác. (7) Provision trước khi có Pod constraints. (8) Chọn node phù hợp rồi provision/bind theo topology. (9) PV giới hạn dùng volume cụ thể, class giới hạn vùng provisioning. (10) CSI có topology keys riêng. (11) Có; PV thường cần được chuẩn bị static. (12) Không. (13) Bypass scheduler. (14) nodeSelector vẫn cho scheduler xét. (15) Node được chọn tạm cho provisioning, không phải chứng chỉ volume đã mount. (16) Attach/mount, image, app, readiness. (17) Không. (18) Giao của ràng buộc các volume. (19) Không, có thể stale/quota. (20) Không; RWO nói về node theo semantics. (21) Khi cần giới hạn dùng bởi một Pod và CSI/cluster hỗ trợ. (22) Không tự sao lưu/replicate volume. (23) Có thể xóa backing storage. (24) Không. (25) Taints/resources/affinity/CSI attach/app. (26) Storage network không phụ thuộc placement hoặc cần pre-provision. (27) nodeName sau là kết quả scheduler, trước là bypass. (28) Khi PVC mới chưa Bound được tạo cho ordinal. (29) Khi claim đã Bound và lỗi attach. (30) `kubectl get pod -o wide`, `get pvc -o jsonpath`, `get pv -o yaml`.

## Tài liệu tham khảo chính thức

- [Kubernetes: Storage Classes](https://kubernetes.io/docs/concepts/storage/storage-classes/) — `volumeBindingMode`, `allowedTopologies`, provisioner, reclaim policy và lựa chọn mode.
- [Kubernetes: Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — PV/PVC, binding, access modes, nodeAffinity và reclaim.
- [Kubernetes: Local Persistent Volume](https://kubernetes.io/docs/concepts/storage/volumes/#local) — `local` volume, nodeAffinity và StorageClass WFFC.
- [Kubernetes: CSI Volume Drivers](https://kubernetes.io/docs/concepts/storage/volumes/#csi) — CSI driver, attach/mount và lifecycle.
- [Kubernetes: CSIStorageCapacity](https://kubernetes.io/docs/concepts/storage/storage-capacity/) — dữ liệu capacity để hỗ trợ scheduling khi driver triển khai.
- [Kubernetes: Assign Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/) — nodeSelector, affinity và các ràng buộc placement.
- [Kubernetes: Pod Scheduling Readiness](https://kubernetes.io/docs/concepts/scheduling-eviction/pod-scheduling-readiness/) — điều kiện chờ scheduling ở cấp Pod, **khác** WFFC storage.
- [Kubernetes: Debugging Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-pods/) — phân tích Pod Pending, events và lỗi schedule/attach/mount.
- [Kubernetes: StatefulSet](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/) — PVC theo replica và dữ liệu stateful.
- [Kubernetes: Dynamic Volume Provisioning](https://kubernetes.io/docs/concepts/storage/dynamic-provisioning/) — cơ chế tạo PV động và StorageClass.

## Kết luận

**`volumeBindingMode` xác định thời điểm bind/provision volume, còn topology xác định nơi volume thật có thể được sử dụng.** Với `Immediate`, claim có thể Bound trước khi có Pod, nên đĩa bị giới hạn zone có nguy cơ được tạo ở vùng không phù hợp với Pod sau đó. Với **`WaitForFirstConsumer`**, PVC có thể **Pending một cách bình thường** cho tới khi scheduler xử lý Pod dùng claim, kết hợp ràng buộc Pod/node/storage để chọn PV hoặc provision volume phù hợp. Điều đó **không** có nghĩa Pod phải Running trước khi PVC Bound, cũng không bảo đảm driver có đủ capacity. PV `nodeAffinity`, CSI topology, `StorageClass.allowedTopologies` và scheduler constraints phải được xét đồng thời; đặc biệt **tránh `spec.nodeName`** vì nó bỏ qua scheduler mà WFFC dựa vào. Khi sự cố, hãy đọc **StorageClass → PVC events → Pod FailedScheduling → PV nodeAffinity/CSI topology → attach/mount → ứng dụng**, không xóa PVC/PV hoặc sửa node labels khi chưa hiểu dữ liệu và reclaim policy. Đây là nền tảng để vận hành workload lưu trữ bền vững đa node/đa vùng an toàn.
