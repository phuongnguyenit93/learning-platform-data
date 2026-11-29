# Volume attachment, mounting và ảnh hưởng khi chuyển Pod sang node khác

Một Deployment sử dụng PersistentVolumeClaim (PVC) để lưu dữ liệu. Ban đầu Pod chạy trên **node-a**, ghi tệp vào thư mục **/data** và phục vụ bình thường. Khi node-a được bảo trì, controller tạo Pod thay thế trên **node-b**. PVC vẫn hiển thị **Bound**, nhưng Pod mới có thể ở trạng thái **ContainerCreating** với sự kiện **FailedAttachVolume**, **FailedMount**, hoặc **Multi-Attach error**. Trong trường hợp khác, Pod mới được schedule sang một availability zone không tương thích với volume và bị **Pending** ngay từ bước scheduling.

Những hiện tượng này không mâu thuẫn: **PVC được bind với PV**, **volume được attach tới node**, **volume được stage/mount trên node**, **filesystem được expose vào container**, và **ứng dụng có thể đọc/ghi dữ liệu đúng cách** là những giai đoạn khác nhau. Mỗi giai đoạn có controller, điều kiện thành công và rủi ro riêng.

Bài thuộc chương **Lưu trữ bền vững** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Nội dung kết nối storage với Pod, Deployment, Service, networking, scheduling, RBAC và autoscaling; hướng tới thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload theo nguyên tắc **trạng thái mong muốn** và vận hành an toàn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **PersistentVolume (PV)**, **PersistentVolumeClaim (PVC)**, **StorageClass**, **CSI driver**, **VolumeAttachment** và **volumeMounts**.
- Giải thích trình tự **PVC binding/provisioning → scheduling → attach → stage → publish/mount → container sử dụng**, cùng những biến thể của CSI.
- Mô tả vai trò của **attach/detach controller**, **external-attacher** và **kubelet** trong volume lifecycle.
- Hiểu khi nào driver có thao tác attach ở cấp node và khi nào volume có thể mount mà **không có VolumeAttachment**.
- Giải thích **ReadWriteOnce (RWO)**, **ReadWriteOncePod (RWOP)**, **ReadWriteMany (RWX)**, **ReadOnlyMany (ROX)** và sự khác biệt giữa access mode với quyền ứng dụng.
- Dự đoán hậu quả khi Pod thay node **cùng zone**, **khác zone**, **node cũ không phản hồi** hoặc **PVC là local PV**.
- Hiểu **WaitForFirstConsumer**, **Immediate**, PV **nodeAffinity**, topology của CSI và giới hạn của StorageClass khi schedule Pod.
- Nhận diện vì sao **Deployment RollingUpdate với RWO PVC** có thể gây Multi-Attach và vì sao StatefulSet thường phù hợp hơn với dữ liệu riêng từng replica.
- Phân biệt lỗi **Pending/FailedScheduling**, **FailedAttachVolume**, **FailedMount**, **MountVolume.SetUp failed**, permission errors, filesystem errors và lỗi đọc/ghi ở ứng dụng.
- Thực hiện lab an toàn: ghi tệp trên PVC, xóa Pod thử nghiệm, tạo Pod đọc lại dữ liệu, quan sát node và bằng chứng mount; không ép detach hoặc xóa PV thực.
- Xây dựng runbook bảo trì node, failover, cleanup, backup và quy trình khôi phục khi attach/detach bị treo.
- Biết giới hạn của việc dùng storage bền vững: **PV tồn tại không tự tạo replication, backup, transaction consistency hay HA**.

## 2. Sáu khái niệm phải phân biệt

~~~mermaid
flowchart LR
    SC["StorageClass"] --> PVC["PVC"]
    PVC --> PV["PV / CSI volume"]
    POD["Pod cần PVC"] --> SCH["Scheduler chọn node"]
    PV --> ATT["Attach volume tới node nếu driver cần"]
    SCH --> ATT
    ATT --> STG["Node stage / filesystem preparation"]
    STG --> PUB["Node publish / bind mount vào Pod"]
    PUB --> C["Container mountPath"]
    C --> APP["Ứng dụng đọc/ghi"]
~~~

| Thuật ngữ | Ý nghĩa | Câu hỏi vận hành |
| --- | --- | --- |
| **PersistentVolumeClaim** | Yêu cầu volume theo capacity, access modes, StorageClass và selector nếu có | Claim đã **Bound** chưa? |
| **PersistentVolume** | Đại diện tài nguyên lưu trữ với thông tin driver, dung lượng, nodeAffinity, reclaim policy | PV có tương thích node/zone mới không? |
| **Volume binding** | Ghép PVC với PV hoặc provision PV động | Có PV đúng yêu cầu và topology chưa? |
| **Volume attachment** | Thao tác chuẩn bị thiết bị/volume cho một node nếu driver cần | Volume đã được phép attach vào node mới chưa? |
| **Volume staging / mounting** | Driver/kubelet chuẩn bị filesystem và expose vào mount path của Pod | Có lỗi mount, filesystem hoặc quyền không? |
| **Application I/O** | Process mở file, ghi, flush, lock, recovery | Ứng dụng có ghi bền và phục hồi nhất quán không? |

### 2.1. PVC Bound chưa phải Pod Running

~~~text
PVC: Bound
PV:  Bound (đã ghép với PVC)
Pod: ContainerCreating
Event: FailedAttachVolume
~~~

Đây là trạng thái có thể xảy ra: **PVC đã được gắn với một PV từ trước**, nhưng không thể attach hoặc mount PV lên node mà Pod vừa được schedule.

PVC **Bound** cũng không bảo đảm:

- Còn đủ route/storage network giữa node và backend.
- Disk đã được detach khỏi node cũ.
- Filesystem không bị lỗi.
- Linux UID/GID có quyền truy cập thư mục mount.
- Ứng dụng đã phục hồi dữ liệu nhất quán.
- Dung lượng sử dụng trên filesystem còn trống.
- Có bản sao dữ liệu khác khi backend storage gặp sự cố.

### 2.2. Persistent không đồng nghĩa local hay replicated

**Persistent** nói về vòng đời dữ liệu theo tài nguyên lưu trữ, không đồng nghĩa volume di chuyển được giữa mọi node hoặc được replication qua zone.

Ví dụ:

- Cloud block disk thường chỉ attach trong **zone phù hợp** và theo access/capability của provider.
- Một hệ thống shared filesystem có thể phục vụ nhiều nodes qua network.
- **Local PersistentVolume** gắn với một node vật lý; dữ liệu không tự chạy sang node khác chỉ vì Pod được tạo lại.
- Một CSI driver phân tán có thể có replication riêng, nhưng cần xác minh chính sách sao chép và failure domains thực, không đoán từ tên StorageClass.

**Đừng chọn RWO/RWX rồi tự suy ra topology và độ bền**. Access mode, CSI driver implementation, backend architecture và StorageClass phải được xem cùng nhau.

## 3. Các đối tượng trong một Pod dùng PVC

Ví dụ PVC:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: orders-data
  namespace: storage-lab
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
  storageClassName: example-csi
~~~

Trong Pod:

~~~yaml
spec:
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: orders-data
  containers:
    - name: app
      image: example.invalid/orders-api:1.0
      volumeMounts:
        - name: data
          mountPath: /var/lib/orders
          readOnly: false
~~~

- **claimName** là tên PVC trong **cùng namespace với Pod**.
- **volumes[].name** chỉ là tên nội bộ của volume trong Pod, không nhất thiết giống PVC/PV.
- **volumeMounts[].name** liên kết container với volumes[].name.
- **mountPath** là đường dẫn trong filesystem **của container**, không phải địa chỉ thiết bị cloud disk.
- **readOnly: false** thể hiện ý định mount read/write, nhưng quyền access phụ thuộc PVC/PV/CSI/OS.
- **storageClassName: example-csi** là placeholder; phải thay bằng StorageClass được platform xác nhận, không copy để apply vào cluster bất kỳ.

### 3.1. StorageClass thể hiện gì?

Một StorageClass cho CSI thường mô tả provisioner/driver, tham số backend, reclaimPolicy, volumeBindingMode, allowVolumeExpansion và đôi khi allowedTopologies.

~~~yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: example-csi
provisioner: csi.example.invalid
reclaimPolicy: Delete
volumeBindingMode: WaitForFirstConsumer
allowVolumeExpansion: true
~~~

**Đây là mẫu minh họa, không phải StorageClass dùng để cài thử**: provisioner trong ví dụ không tồn tại. StorageClass thường là tài nguyên do đội platform quản lý. Không tạo StorageClass mới, không đổi reclaimPolicy hoặc provisioner thật trong production chỉ để giải quyết một Pod Pending.

### 3.2. PV có nodeAffinity

Một PV có thể ràng buộc node/zone:

~~~yaml
spec:
  nodeAffinity:
    required:
      nodeSelectorTerms:
        - matchExpressions:
            - key: topology.kubernetes.io/zone
              operator: In
              values:
                - zone-a
~~~

Khi Pod dùng PVC đã bind tới PV này, scheduler cần xem **topology của PV** cùng các ràng buộc khác. Nếu node-b nằm tại **zone-b**, một volume chỉ khả dụng zone-a không tự phù hợp với node-b.

Ví dụ này là **đoạn PV.spec**, không đủ để tạo PV đầy đủ; thực tế provisioner/CSI thường thiết lập topology. **Không chỉnh PV nodeAffinity bằng tay để ép schedule** nếu backend vẫn không attach được qua zone khác; thay nhãn không di chuyển dữ liệu vật lý.

## 4. Trình tự từ PVC đến container mount

Các bước xảy ra theo trạng thái mong muốn và cơ chế đồng bộ của nhiều controllers, không phải một transaction chung.

~~~mermaid
sequenceDiagram
    participant U as Người triển khai
    participant API as API Server
    participant PV as PV/PVC & provisioner
    participant S as Scheduler
    participant AD as AttachDetach + CSI attacher
    participant K as Kubelet + CSI node plugin
    participant B as Storage backend
    participant P as Container

    U->>API: PVC và Pod spec
    API->>PV: PVC cần binding/provision
    PV->>B: CreateVolume nếu cần
    B-->>PV: CSI volume identity/topology
    PV->>API: PV + PVC Bound
    API->>S: Pod cần volume
    S->>S: Kiểm tra node, CSI topology, resources
    S->>API: Bind Pod tới node phù hợp
    API->>AD: Volume cần attach nếu driver yêu cầu
    AD->>B: ControllerPublishVolume qua CSI attacher
    B-->>AD: Node attachment ready
    AD->>API: VolumeAttachment status attached
    API->>K: Pod đang chờ mount trên node
    K->>B: NodeStageVolume nếu hỗ trợ
    K->>B: NodePublishVolume cho Pod
    K->>P: Container thấy mountPath
    P->>P: Ứng dụng đọc/ghi
~~~

Sơ đồ là **một luồng CSI attachable điển hình**, không có nghĩa các callbacks luôn theo đúng từng dòng cho mọi driver. Đặc biệt, **không phải CSI driver nào cũng cần ControllerPublishVolume/VolumeAttachment hoặc NodeStageVolume**.

### 4.1. Giai đoạn A: provision và bind

- Nếu PVC dùng PV tĩnh, PV controller có thể bind vào PV phù hợp.
- Nếu PVC dùng dynamic provisioning, external-provisioner có thể gọi **CSI CreateVolume** và tạo PV.
- Một PVC có thể Pending vì không tìm được storage class, capacity, topology hoặc quyền provision phù hợp.
- Khi PVC Bound, thông tin PV/CSI volume identity đã có nhưng việc attach lên node của Pod **có thể chưa diễn ra**.

### 4.2. Giai đoạn B: scheduling

Scheduler xem nhiều điều kiện: resource requests, taints/tolerations, nodeAffinity, topology spread, Pod affinity/anti-affinity, PV nodeAffinity, volume binding và các plugin storage liên quan.

Một Pod có PVC đã Bound có thể bị **FailedScheduling** vì volume không tương thích node đang còn capacity. Khi đó không nên tìm lỗi mount trong container, vì **Pod chưa được gán một node để kubelet mount**.

### 4.3. Giai đoạn C: controller-side attachment (nếu có)

Với CSI volume yêu cầu attach:

1. Kubernetes **attach/detach controller** xác định volume cần gắn vào node.
2. **VolumeAttachment** thường được tạo/cập nhật để đại diện yêu cầu attach đối với CSI volume.
3. **CSI external-attacher** của driver quan sát yêu cầu và gọi **ControllerPublishVolume**.
4. Storage controller/backend thực hiện thao tác attach đến node theo cơ chế riêng.
5. Kết quả được phản ánh qua **VolumeAttachment.status.attached** hoặc lỗi attach.

Đây có thể là bước tốn thời gian do cloud API, network backend, multi-attach restriction hoặc volume đang bận trên node cũ.

### 4.4. Giai đoạn D: node-side staging và publishing

Sau khi node có khả năng truy cập volume, **kubelet/CSI node plugin** có thể thực hiện:

- **NodeStageVolume:** chuẩn bị volume tại một staging path cấp node nếu driver hỗ trợ.
- **NodePublishVolume:** expose volume tại đường dẫn dùng cho Pod/container.
- Với filesystem volume, driver/runtime có thể xử lý mount filesystem, kiểm tra/format nếu thích hợp, quyền và mount options.
- Với **raw block volume**, luồng node publish có semantics thiết bị khác filesystem mount.

Ứng dụng chỉ nhìn thấy **mountPath** sau khi các bước cần thiết hoàn thành.

### 4.5. Tháo khi Pod kết thúc

Khi Pod không còn sử dụng volume theo trạng thái được controller quan sát:

- Kubelet dừng/unpublish mount dành cho Pod khi có thể.
- Driver có thể unstage khỏi node khi không còn cần.
- Attach/detach flow thực hiện **ControllerUnpublishVolume**/detach nếu backend cần.
- VolumeAttachment status/object có thể được cập nhật/xóa theo cơ chế controller.

**Quy trình detach có thể không tức thời**, đặc biệt khi node cũ mất kết nối hoặc storage provider còn ghi nhận attachment cũ. Điều đó ảnh hưởng thời gian Pod mới mount được PVC ở node khác.

## 5. CSI driver có thể không dùng VolumeAttachment

Một sai lầm phổ biến là nghĩ: “Pod có PVC thì phải có VolumeAttachment”.

Trong CSI, driver có thể khai báo rằng **không yêu cầu attach ở controller**. Một số shared network filesystems hoặc drivers khác cho phép node mount trực tiếp bằng thông tin volume mà không cần workflow ControllerPublishVolume.

~~~text
Loại A — volume attachable:
  PVC -> PV -> VolumeAttachment -> ControllerPublish -> NodeStage/Publish

Loại B — driver không cần attach:
  PVC -> PV -> NodeStage/Publish (hoặc NodePublish trực tiếp)
~~~

Để điều tra, xem CSI driver object/driver documentation thay vì khẳng định missing VolumeAttachment là lỗi:

~~~bash
kubectl get csidrivers.storage.k8s.io
kubectl get volumeattachments.storage.k8s.io
~~~

Các lệnh cluster-scoped này có thể bị RBAC chặn; khi đó nhờ đội platform xác minh. Một **CSI driver không cần attach** có thể hoạt động bình thường dù không có VolumeAttachment object.

### 5.1. Kiểm tra driver của PV

~~~bash
kubectl -n storage-lab get pvc orders-data -o wide
kubectl get pv <pv-name> -o yaml
kubectl get csidriver <csi-driver-name> -o yaml
~~~

Thông tin liên quan gồm **PV.spec.csi.driver**, volumeHandle, nodeAffinity, access modes, storageClassName và **CSIDriver.spec.attachRequired** nếu có.

Không chia sẻ **volumeHandle**, secrets hoặc thông tin node/storage backend nhạy cảm ra hệ thống công khai. Với driver in-tree đã được CSI migration hoặc storage đặc thù, API fields và cách điều tra có thể khác; dùng tài liệu hiện thực của cluster.

## 6. Access modes: RWO, RWOP, ROX và RWX

**PVC.spec.accessModes** là khai báo khả năng truy cập volume mà PV/driver phải hỗ trợ. Nó không phải cơ chế cấp quyền UNIX cho user trong container và **không thay thế application locking**.

| Access mode | Tên đầy đủ | Ý nghĩa quan trọng |
| --- | --- | --- |
| **ReadWriteOnce (RWO)** | Read-write bởi một node tại một thời điểm | Có thể được dùng bởi nhiều Pods **trên cùng node**, nếu storage/driver/OS cho phép |
| **ReadWriteOncePod (RWOP)** | Read-write bởi một Pod tại một thời điểm | Hạn chế cấp Pod; dùng với CSI và yêu cầu hỗ trợ/phiên bản phù hợp |
| **ReadOnlyMany (ROX)** | Read-only bởi nhiều nodes | Khả năng mount read-only trên nhiều node theo storage provider |
| **ReadWriteMany (RWX)** | Read-write bởi nhiều nodes | Cho phép nhiều nodes mount read/write, **không tự bảo đảm consistency cho concurrent writers** |

### 6.1. RWO không đồng nghĩa chỉ một Pod

Ví dụ:

~~~text
Node A
  Pod writer-a  -> PVC RWO "data"
  Pod reader-b  -> cùng PVC RWO "data"

Node B
  Pod writer-c  -> cùng PVC RWO "data"
~~~

Tùy driver, hai Pods trên **node A** có thể cùng mount RWO volume. Nếu volume đã attach vào node A theo single-node attach semantics, Pod writer-c trên node B có thể nhận **Multi-Attach error**.

Điều này gây nhầm lẫn khi đọc một Deployment RollingUpdate: hai Pod cùng một node có thể vô tình ghi chung filesystem dù PVC chỉ khai báo **ReadWriteOnce**.

**RWO không phải distributed lock cho một tiến trình ghi duy nhất.** Nếu app/database yêu cầu single writer, cần tránh chạy hai tiến trình ghi đồng thời bằng StatefulSet/replica ownership, RWOP khi phù hợp, và fencing/locking của ứng dụng.

### 6.2. ReadWriteOncePod hạn chế ở cấp Pod

**ReadWriteOncePod** hướng tới ràng buộc chỉ một Pod có thể dùng PVC ở chế độ tương ứng trong cluster. Đây là lựa chọn đáng xem xét cho workload yêu cầu một Pod duy nhất truy cập dữ liệu và sử dụng **CSI driver** đáp ứng các điều kiện hỗ trợ.

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: exclusive-data
  namespace: storage-lab
spec:
  accessModes:
    - ReadWriteOncePod
  resources:
    requests:
      storage: 1Gi
  storageClassName: your-supported-csi
~~~

**Không mặc định** mọi CSI driver/sidecar và mọi Kubernetes version hỗ trợ RWOP đầy đủ. Cần kiểm tra cluster, driver, versions và khả năng provision/bind. Đây là khai báo **PVC**, không thể chỉ sửa một RWO PVC đang Bound thành RWOP tùy tiện để ép mode khác; việc đổi volume access modes thường đòi quy trình migration/volume mới.

Ngay cả với RWOP, ứng dụng vẫn cần crash recovery, fsync, data integrity và quản lý lỗi; RWOP không tự biến single-replica database thành HA.

### 6.3. RWX không phải dữ liệu tự đồng nhất

Với một volume RWX, Pod trên nhiều nodes có thể mount read-write nếu backend cho phép:

~~~text
Node A: Pod A -> /data (RWX)
Node B: Pod B -> /data (RWX)
Node C: Pod C -> /data (RWX)
~~~

Nhưng nếu hai process ghi cùng một file mà không phối hợp, có thể gặp race condition, overwrites, stale caches hoặc vấn đề locking. **RWX nói về khả năng truy cập**, không phải transaction isolation của database.

Đối với Java apps xử lý shared uploads, cần xem atomic rename, filesystem locking, file visibility, POSIX semantics, latency và xử lý đồng thời theo backend NFS/Ceph/CSI thực. Với database, phải dùng storage architecture được database hỗ trợ rõ ràng.

### 6.4. Volume mount readOnly khác access mode

Một Pod có thể khai báo:

~~~yaml
volumeMounts:
  - name: data
    mountPath: /data
    readOnly: true
~~~

Điều này yêu cầu mount chỉ đọc trong container, nhưng không tự thay **PVC.accessModes** hoặc xóa năng lực RW của PV ở nơi khác. Ngược lại, khai báo RWO không đồng nghĩa process có quyền ghi nếu file ownership/permissions không phù hợp.

**Ba tầng khác nhau:** khả năng backend hỗ trợ (access mode), mount flags (readOnly/volumeMounts), và quyền filesystem/application (UID/GID/ACL/locks).

## 7. Multi-Attach và giới hạn một node

Một tình huống điển hình:

~~~text
PV: cloud block disk chỉ cho phép single-node writer
PVC: data-claim, accessModes: ReadWriteOnce

T0: Pod-old chạy node-a, volume đang attach node-a
T1: Pod-old nhận Terminating; kubelet/node chưa hoàn tất unmount/detach
T2: Pod-new được schedule node-b
T3: Controller/CSI cố attach tới node-b
T4: Storage backend vẫn báo attachment tại node-a
    -> Multi-Attach error / FailedAttachVolume
T5: Sau khi detach hợp lệ từ node-a, attach node-b được retry
T6: Mount hoàn tất, Pod-new bắt đầu
~~~

Sơ đồ:

~~~mermaid
sequenceDiagram
    participant O as Pod cũ / node-a
    participant S as Storage backend
    participant C as AttachDetach + CSI
    participant N as Pod mới / node-b

    O->>S: Đang dùng disk RWO
    N->>C: Cần volume trên node-b
    C->>S: Yêu cầu attach node-b
    S-->>C: Từ chối: đang attach node-a
    C-->>N: FailedAttachVolume / Multi-Attach
    O->>S: Unmount + detach sau khi dừng I/O
    C->>S: Thử lại attach node-b
    S-->>C: Attach thành công
    C-->>N: Node mount và start container
~~~

**Không luôn có một lỗi Multi-Attach theo từng dòng**, và tên Event phụ thuộc controller/provider. Nhưng rủi ro chung là **tranh chấp quyền attach** hoặc đường detach chưa hoàn tất.

### 7.1. Vì sao detach không tức thời?

- Pod cũ đang chạy và mở file hoặc filesystem.
- Ứng dụng chưa dừng các luồng ghi, preStop/gracePeriod chưa hoàn tất.
- Kubelet đang unmount, chờ filesystem I/O hoặc CSI NodeUnpublish.
- Storage backend vẫn thấy một attachment chưa được thu hồi.
- Attach/detach controller chưa quan sát trạng thái mới.
- CSI external-attacher không thể gọi cloud/storage API do lỗi mạng/quota/throttle.
- Node cũ **NotReady**, mất kết nối, kubelet không xác nhận đã unmount.
- Finalizer bảo vệ VolumeAttachment/PV khỏi xóa trước khi detach hoàn tất.

Độ trễ có thể từ giây đến nhiều phút hoặc lâu hơn tùy driver/sự cố. **Không có một timeout cố định chung cho mọi Kubernetes storage class**.

### 7.2. Multi-Attach error không nhất thiết có nghĩa volume mất dữ liệu

Một block disk từ chối attach vào node-b trong khi còn attach node-a có thể đang **bảo vệ tính toàn vẹn dữ liệu**, tránh hai nodes độc lập cùng ghi vào filesystem không hỗ trợ multi-writer.

Đừng coi “bỏ qua giới hạn attach” là cách sửa nhanh. Nếu storage cho phép force detach hoặc multi-attach ở cấp provider, thao tác này có thể làm filesystem corruption nếu node cũ vẫn ghi.

### 7.3. Force delete Pod không đồng nghĩa node cũ đã dừng I/O

Lệnh ép xóa Pod API object có thể khiến Kubernetes **không còn hiển thị Pod cũ** nhưng **process trên node đang mất liên lạc vẫn có thể tiếp tục chạy** một thời gian, tùy tình huống.

Đặc biệt với database/single-writer:

- Force delete Pod không phải bằng chứng **disk đã unmount**.
- Không kết luận an toàn chỉ vì ReplicaSet/StatefulSet đã tạo Pod mới.
- Cần **fencing**, xác nhận node cũ mất quyền ghi hoặc xác nhận từ storage backend trước khi buộc attach ở node khác.
- Chỉ thao tác force detach qua runbook được storage/platform team phê duyệt, có bước đảm bảo node cũ không tiếp tục I/O.

**Không đưa lệnh force delete hoặc gỡ finalizer VolumeAttachment thành bước xử lý mặc định cho người học**.

## 8. Scheduling và topology khi Pod chuyển node

Kubernetes scheduler không chỉ chọn node còn CPU/memory. Với PVC, vị trí lưu trữ có thể ràng buộc việc chọn node.

### 8.1. VolumeBindingMode: Immediate

Với một StorageClass:

~~~yaml
volumeBindingMode: Immediate
~~~

Dynamic provisioning hoặc binding có thể xảy ra **trước khi scheduler biết Pod cụ thể sẽ chạy node nào**. Một PV/volume được tạo trong zone-a có thể khiến Pod sau đó chỉ chạy được ở những nodes có topology tương thích zone-a.

Đây không nhất thiết là lỗi; có thể phù hợp với storage có cùng khả năng truy cập mọi node hoặc kiến trúc topology cố định. Nhưng với zonal disks, **provision trước khi biết nơi chạy** có thể làm bài toán scheduling khó hơn.

### 8.2. VolumeBindingMode: WaitForFirstConsumer

~~~yaml
volumeBindingMode: WaitForFirstConsumer
~~~

Với dynamic provisioning, chế độ này trì hoãn binding/provisioning phù hợp cho tới khi có Pod sử dụng PVC được scheduler xem xét, nhờ vậy lựa chọn storage topology có thể đồng bộ với node/zone dự kiến.

Điều quan trọng:

- Nó giúp **chọn topology ban đầu** phù hợp với Pod và constraints.
- Nó **không cho phép một PVC đã Bound ở zone-a tự đổi sang zone-b** mỗi lần Pod chuyển.
- Nếu Pod có hard nodeSelector, nodeAffinity hoặc topologySpreadConstraints mâu thuẫn với storage, Pod vẫn có thể Pending.
- Không set **spec.nodeName** trực tiếp trên Pod dùng PVC cần WaitForFirstConsumer để “ép chọn node”; cách này có thể bypass scheduler và khiến PVC chờ binding. Khi cần định hướng node trong lab, dùng **nodeSelector/nodeAffinity** để scheduler còn tham gia.
- Khả năng provision trong zone nào phụ thuộc CSI driver, StorageClass và allowedTopologies.

### 8.3. allowedTopologies không di chuyển disk đã tạo

Một StorageClass có thể giới hạn vùng được provision:

~~~yaml
allowedTopologies:
  - matchLabelExpressions:
      - key: topology.kubernetes.io/zone
        values:
          - zone-a
          - zone-b
~~~

Đây là ví dụ về **cấu hình provisioning**, không phải lệnh chuyển dữ liệu giữa các zones. Một PV đã provision tại zone-a không tự trở thành volume zone-b sau khi bạn sửa StorageClass.

**Nếu cần chuyển một block volume sang zone khác**, giải pháp thường đòi snapshot/backup/restore, replication hoặc migration được storage provider hỗ trợ. Phải phân biệt điều đó với **di chuyển Pod**.

### 8.4. Ba kịch bản chuyển node

| Kịch bản | Kết quả có thể | Lý do |
| --- | --- | --- |
| node-a → node-b **cùng zone**, disk hỗ trợ attach chuyển node | Có thể detach rồi attach/mount lại và đọc dữ liệu cũ | Topology tương thích; vẫn phải chờ detach |
| node-a zone-a → node-c zone-b, **zonal block PV** | Có thể Pending vì PV nodeAffinity hoặc attach thất bại | Volume không có mặt tại zone-b |
| node-a → node-b bất kỳ với **RWX shared filesystem** | Có thể mount trên cả hai nodes theo storage/network capabilities | Nhiều nodes có thể truy cập backend, nhưng route/permissions vẫn phải đúng |

**Không phải cứ cùng zone là chắc chắn mount thành công.** Driver có thể giới hạn instance type, network segment, attach count, topology key riêng hoặc storage backend đang lỗi.

### 8.5. Local PersistentVolume

Một **local PV** có dữ liệu trên ổ của node-a và thường có nodeAffinity tới node đó:

~~~yaml
spec:
  local:
    path: /mnt/disks/local-data
  nodeAffinity:
    required:
      nodeSelectorTerms:
        - matchExpressions:
            - key: kubernetes.io/hostname
              operator: In
              values:
                - node-a
~~~

Dù PVC mang tên “persistent”, khi node-a mất hoàn toàn, **Pod mới không thể tự đem dữ liệu từ ổ cục bộ node-a sang node-b**. Scheduler cần tôn trọng nodeAffinity; workload có thể Pending cho tới khi node-a quay lại hoặc thực hiện khôi phục dữ liệu.

Không xóa PV/recreate path hoặc đổi hostname label thủ công với hy vọng local disk tự xuất hiện trên node mới.

### 8.6. topologySpreadConstraints/anti-affinity có thể xung đột với PV

Giả sử Deployment muốn hard spread Pod qua hai zones, nhưng tất cả Pod dùng cùng **PVC RWO chỉ attach zone-a**:

~~~text
Scheduler:
  Topology spread yêu cầu Pod mới tới zone-b
  PV nodeAffinity chỉ cho zone-a
  => Không có node thỏa đồng thời mọi hard constraint
~~~

Giải pháp không đơn giản là bỏ PV nodeAffinity hoặc ép attach. Cần xác định kiến trúc dữ liệu có thể chia sẻ giữa zones không, số PVC mỗi replica, loại storage và mục tiêu HA.

## 9. Pod rescheduling và data consistency

Một Pod có thể bị thay vì:

- Node drain/bảo trì.
- Node failure/NotReady.
- Deployment rollout, scale down/up.
- StatefulSet reconcile sau Pod deletion.
- Scheduler placement thay đổi khi Pod mới được tạo.
- Pod eviction do resource pressure.

**Scheduler không “di chuyển tiến trình” đang chạy sang node khác**. Một Pod mới được tạo/schedule; volume cần được truy cập lại theo workflow của node mới.

### 9.1. Dữ liệu có giữ nguyên sau Pod replacement không?

Nếu Pod mới mount **đúng cùng PVC/PV** và storage backend còn dữ liệu nhất quán, các tệp từng ghi có thể tiếp tục tồn tại. Nhưng cần kiểm tra:

1. Pod mới có tham chiếu **đúng PVC name** trong cùng namespace?
2. PVC vẫn **Bound cùng PV** hay đã bị xóa/recreate thành volume mới?
3. PV/backend có còn dữ liệu không; reclaim policy có xóa backend khi PVC bị xóa?
4. File đã thực sự được ghi/flush lên storage chưa?
5. Filesystem có cần journal recovery/fsck không?
6. Ứng dụng có schema/version phù hợp để đọc dữ liệu cũ không?

PVC chỉ là một đối tượng binding; **không phải một bản backup**.

### 9.2. SIGTERM, flush và graceful shutdown

Khi controller yêu cầu dừng Pod theo cách bình thường, process có thể nhận **SIGTERM** và có grace period trước khi bị kill. Ứng dụng Java nên:

- Ngừng nhận request ghi mới hoặc hạ readiness theo quy trình drain.
- Hoàn tất/rollback transaction đang thực hiện.
- Flush dữ liệu, đóng file streams và database connections.
- Dừng background writers.
- Ghi trạng thái phục hồi nhất quán trong storage backend khi có thiết kế tương ứng.
- Thoát trước khi grace period kết thúc.

~~~text
Pod Terminating
  -> app ngừng nhận writes mới
  -> flush/commit & close
  -> kubelet unmount
  -> detach khỏi node cũ
  -> attach/mount trên node mới
  -> app mới kiểm tra/recover dữ liệu
~~~

Trình tự này là mục tiêu vận hành, nhưng **node crash** có thể bỏ qua shutdown sạch. Ứng dụng phải chịu được crash recovery và storage phải cung cấp durability semantics phù hợp.

### 9.3. App-level locks và single-writer

Một tệp **LOCK** do ứng dụng ghi không tự trở thành distributed fencing token; sau node failure, lock có thể stale. Database/JVM application cần chiến lược recovery cụ thể.

- Với SQLite/embedded database trên block volume, cần bảo đảm single-writer process và storage phù hợp.
- Với PostgreSQL/MySQL, nên dùng operator/StatefulSet/replication architecture được hỗ trợ, không chỉ Deployment hai replicas cùng mount một disk RWO.
- Nếu yêu cầu HA across zones, thiết kế replication/consensus/backup ở tầng thích hợp; một PVC zonal không tự cung cấp điều đó.

### 9.4. Readiness sau mount không đồng nghĩa ứng dụng đã phục hồi xong

Khi mount thành công, app có thể cần:

- Replay journal.
- Validate schema.
- Load indexes/checkpoints.
- Kiểm tra transaction log.
- Đồng bộ với replicas khác.
- Kiểm tra quyền đọc/ghi và dung lượng trống.

**ReadinessProbe nên phản ánh khả năng phục vụ thật**, không chỉ điều kiện container đã khởi động và thư mục /data tồn tại.

## 10. Deployment RollingUpdate và StatefulSet với PVC

### 10.1. RWO PVC dùng chung trong Deployment RollingUpdate

Giả sử:

~~~yaml
spec:
  replicas: 1
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
~~~

Deployment có thể tạo **Pod mới trước khi Pod cũ bị gỡ**, vì maxSurge=1. Nếu cả hai Pod dùng **cùng PVC RWO**:

- Pod mới ở **node khác** có thể bị Multi-Attach.
- Pod mới ở **cùng node** có thể đồng thời mount được RWO và cả hai processes ghi vào cùng data directory, gây corruption.
- Rollout có thể kẹt vì Pod mới không Ready nên Pod cũ chưa được xóa, còn attach không thể chuyển.
- Đổi timeout không giải quyết được xung đột quyền sở hữu dữ liệu.

Cần thiết kế **chiến lược rollout phù hợp single writer** thay vì tự tin rằng readiness hay RWO sẽ ngăn mọi concurrent writer.

### 10.2. Khi nào Recreate hợp lý?

Với workload một instance cần dừng hoàn toàn trước khi mount/restart bằng Pod mới, **Deployment.strategy.type: Recreate** có thể phù hợp hơn RollingUpdate:

~~~yaml
spec:
  replicas: 1
  strategy:
    type: Recreate
~~~

Khi đổi Pod template, controller dừng Pods cũ trước khi tạo Pods mới theo chiến lược Recreate; cách này giảm nguy cơ chồng hai phiên bản trong **Deployment rollout do template update**. Tuy nhiên vẫn cần tính đến **node failure, Pod force deletion, detach delay và tình huống controller/lifecycle khác**.

**Recreate không tạo zero downtime**. Nó ưu tiên giảm đồng thời writers hơn khả năng duy trì traffic liên tục. Đối với database, nên cân nhắc operator/StatefulSet và replication thích hợp.

### 10.3. StatefulSet và volumeClaimTemplates

StatefulSet có danh tính Pod ổn định, thường gắn PVC riêng cho từng ordinal:

~~~text
StatefulSet orders-db (replicas=3)
  orders-db-0 -> PVC data-orders-db-0 -> PV-0
  orders-db-1 -> PVC data-orders-db-1 -> PV-1
  orders-db-2 -> PVC data-orders-db-2 -> PV-2
~~~

Khi **orders-db-1** được tạo lại trên node khác, nó có thể tiếp tục tham chiếu **PVC data-orders-db-1**, theo lifecycle/retention policy đã thiết lập. Nhờ đó một replica không vô tình dùng PVC của replica khác.

Nhưng StatefulSet **không tự cung cấp đồng bộ dữ liệu giữa các PVC**; ứng dụng/operator vẫn phải thực hiện replication, leader election, backup và recovery.

### 10.4. VolumeClaim retention là chính sách riêng

PVC do StatefulSet volumeClaimTemplates tạo ra có semantics retention theo policy và phiên bản Kubernetes; mặc định thông dụng là giữ PVC khi Pod bị xóa/recreate để bảo tồn dữ liệu.

Không giả định scale-down hay xóa StatefulSet **luôn xóa PVC**, hoặc **luôn giữ PVC** trong mọi cấu hình. Kiểm tra **persistentVolumeClaimRetentionPolicy** nếu được sử dụng và lifecycle của PVC/PV/reclaimPolicy trước khi dọn tài nguyên.

### 10.5. Không gắn cùng một PVC vào mọi replica khi chưa có thiết kế

Một Deployment 4 replicas với một PVC RWX có thể hợp lệ cho shared files, nhưng ứng dụng phải xử lý concurrent writes. Một Deployment 4 replicas cùng PVC RWO có thể gây Multi-Attach hoặc cùng-node concurrent writes. Một StatefulSet mỗi ordinal một PVC thường rõ hơn cho stateful replica.

**Chọn controller và access mode theo dữ liệu, không chỉ theo số replicas mong muốn.**

## 11. Lab: ghi dữ liệu vào PVC rồi tạo Pod thay thế

Lab sử dụng hai Pod **lần lượt**, không chạy đồng thời, cùng tham chiếu một PVC **RWO**:

~~~mermaid
flowchart LR
    W["Pod storage-writer"] --> PVC["PVC lab-data"]
    PVC --> PV["PV do StorageClass provision"]
    W --> FILE["Ghi /data/checkpoint.txt"]
    FILE --> DEL["Xóa Pod writer có kiểm soát"]
    DEL --> R["Pod storage-reader dùng cùng PVC"]
    PV --> R
    R --> VERIFY["Đọc lại nội dung tệp"]
~~~

Bài tập chứng minh:

1. Dữ liệu được lưu trong backend PVC, không chỉ filesystem tạm của container.
2. Pod mới có thể đọc lại tệp khi mount **đúng cùng claim**, với điều kiện volume/driver/topology/permission đáp ứng.
3. Vị trí node của Pod cũ và mới có thể khác, nhưng việc **chuyển node** không được bảo đảm chỉ bởi lệnh tạo Pod.
4. PVC Bound và Pod Running là các trạng thái riêng; cần quan sát Events và mount.
5. Giữ lại hay xóa PVC sau lab là **quyết định về dữ liệu**, không phải cleanup vô hại.

### 11.1. Điều kiện thực hành

- Cluster **thử nghiệm/namespace lab riêng**. Không sử dụng StorageClass production chứa dữ liệu của người khác.
- Có một **StorageClass được platform phê duyệt** cho dynamic PVC, hỗ trợ access mode **ReadWriteOnce** và filesystem volume; có capacity thử nghiệm **1Gi**.
- Nếu sử dụng StorageClass mặc định, xác minh trước rằng default đó **được phép dùng cho lab** và không tạo tài nguyên chi phí lớn hoặc storage có retention đặc biệt.
- Tài khoản có quyền tạo Namespace (nếu cần), PVC, Pods; đọc PVC, Pod Events và PV metadata theo RBAC được cấp.
- Image **busybox:1.36** có thể pull, có Linux node Ready/schedulable.
- Chỉ ghi nội dung thử nghiệm **không nhạy cảm**; không dùng credentials, token hoặc cơ sở dữ liệu thật.
- Lab không yêu cầu buộc Pod di chuyển node. Thử cross-node là bước nâng cao riêng, chỉ khi storage topology phù hợp và đã xác định node đích.
- Không yêu cầu quyền sửa PV, VolumeAttachment, CSI controller, Node taints hoặc cloud disk attachment.

**An toàn:** ví dụ dùng runAsUser=10001, fsGroup=20001 để tránh root. StorageClass/CSI driver phải hỗ trợ permissions để process non-root ghi mount. Nếu không, lab có thể bị permission denied; cần điều tra driver/fsGroup policy thay vì chmod 0777 trên production.

### 11.2. Bước 1 — Kiểm tra context, StorageClass và node topology

~~~bash
kubectl config current-context
kubectl get storageclasses.storage.k8s.io
kubectl get nodes -L topology.kubernetes.io/zone,kubernetes.io/hostname
kubectl auth can-i create namespaces
~~~

Xác định:

- StorageClass nào được phép cho lab?
- Có default StorageClass hay phải chỉ rõ storageClassName?
- VolumeBindingMode của class là **Immediate** hay **WaitForFirstConsumer**?
- Driver provision có hỗ trợ RWO và fsGroup theo yêu cầu workload?
- Node/zone nào có thể attach volume theo tài liệu provider?

Xem một StorageClass cụ thể:

~~~bash
kubectl get storageclass <approved-storage-class-name> -o yaml
~~~

**Không tự chọn một StorageClass không rõ chi phí hoặc reclaim behavior**. Nếu không có StorageClass phù hợp, có thể học phần mô phỏng bằng YAML mà không apply; không tự cài CSI driver cấp cluster.

### 11.3. Bước 2 — Tạo namespace riêng

~~~bash
kubectl create namespace storage-lab

kubectl auth can-i create persistentvolumeclaims -n storage-lab
kubectl auth can-i create pods -n storage-lab
kubectl auth can-i get events -n storage-lab
kubectl auth can-i get persistentvolumeclaims -n storage-lab
~~~

Nếu **storage-lab** đã có tài nguyên người khác, không ghi đè object trùng tên. Nếu không có quyền tạo namespace, dùng namespace lab được cấp và sửa đồng bộ các trường **metadata.namespace** cùng mọi lệnh **-n**.

### 11.4. Bước 3 — Lưu pvc-lab.yaml

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: lab-data
  namespace: storage-lab
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
~~~

**Manifest trên không khai báo storageClassName**, vì vậy nó dựa vào cơ chế StorageClass mặc định của cluster. **Chỉ apply nếu đã xác minh default StorageClass được phép sử dụng và hỗ trợ RWO trong lab**.

Nếu không có default hoặc cần dùng một class được duyệt, thêm vào spec:

~~~yaml
storageClassName: approved-storage-class-name
~~~

và **thay approved-storage-class-name bằng tên class thực**. Đây là một đoạn YAML thuộc **PVC.spec**, không phải file để apply độc lập.

Chạy:

~~~bash
kubectl apply --dry-run=server -f pvc-lab.yaml
kubectl apply -f pvc-lab.yaml
kubectl -n storage-lab get pvc lab-data -o wide
kubectl -n storage-lab describe pvc lab-data
~~~

**Với WaitForFirstConsumer, PVC có thể vẫn Pending khi chưa có Pod sử dụng.** Đó không nhất thiết là lỗi; dynamic provisioner có thể đợi scheduler chọn topology ở bước tiếp.

### 11.5. Bước 4 — Lưu writer.yaml

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: storage-writer
  namespace: storage-lab
  labels:
    lab: pvc-move
    role: writer
spec:
  restartPolicy: Always
  nodeSelector:
    kubernetes.io/os: linux
  automountServiceAccountToken: false
  terminationGracePeriodSeconds: 30
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    fsGroup: 20001
    seccompProfile:
      type: RuntimeDefault
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: lab-data
  containers:
    - name: writer
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          printf 'marker=persisted-across-pods\nsource=storage-writer\n' > /data/checkpoint.txt
          echo 'Writer created checkpoint; contents are non-sensitive'
          while true; do sleep 30; done
      volumeMounts:
        - name: data
          mountPath: /data
          readOnly: false
      resources:
        requests:
          cpu: 20m
          memory: 24Mi
        limits:
          cpu: 100m
          memory: 96Mi
      readinessProbe:
        exec:
          command:
            - /bin/sh
            - -c
            - test -r /data/checkpoint.txt
        periodSeconds: 5
        failureThreshold: 3
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
~~~

Dòng **printf** chỉ tạo marker thử nghiệm. Nó **ghi đè file /data/checkpoint.txt nếu file đã tồn tại**, vì thế chỉ dùng trên PVC **lab-data mới tạo và xác nhận không chứa dữ liệu quan trọng**. Không tái sử dụng writer manifest với một PVC production.

**Không cần ServiceAccount token** và không có quyền API trong container. Container nhận volume qua mountPath **/data**, không phải hostPath của node.

### 11.6. Bước 5 — Chạy writer và quan sát attach/mount

~~~bash
kubectl apply --dry-run=server -f writer.yaml
kubectl apply -f writer.yaml

kubectl -n storage-lab get pod storage-writer -o wide
kubectl -n storage-lab wait \
  --for=condition=Ready pod/storage-writer --timeout=180s

kubectl -n storage-lab logs pod/storage-writer --tail=20
kubectl -n storage-lab describe pod storage-writer
kubectl -n storage-lab get pvc lab-data -o wide
~~~

Ghi lại tên node và PV:

~~~bash
kubectl -n storage-lab get pod storage-writer \
  -o jsonpath='{.spec.nodeName}{"\n"}'

kubectl -n storage-lab get pvc lab-data \
  -o jsonpath='{.spec.volumeName}{"\n"}'
~~~

Nếu driver yêu cầu attachment và có quyền đọc:

~~~bash
kubectl get volumeattachments.storage.k8s.io
~~~

Lệnh VolumeAttachment **không bắt buộc hiển thị object** cho mọi driver. Không tạo VolumeAttachment thủ công để “giúp kubelet” khi chưa hiểu controller.

### 11.7. Bước 6 — Xác minh tệp trên PVC

~~~bash
kubectl -n storage-lab exec storage-writer -c writer -- \
  cat /data/checkpoint.txt

kubectl -n storage-lab exec storage-writer -c writer -- \
  df -h /data

kubectl -n storage-lab exec storage-writer -c writer -- \
  /bin/sh -c 'test -w /data && echo data-writable'
~~~

Kỳ vọng:

~~~text
marker=persisted-across-pods
source=storage-writer
~~~

**df -h** cho biết một số thông tin filesystem nhìn thấy từ container; không phải bằng chứng storage provider replication hoặc backup. Để xem mount details có thể dùng mount/proc mounts nếu image có công cụ phù hợp, nhưng không thay đổi filesystem từ trong container.

Nếu writer báo **Permission denied**:

- Xem Pod securityContext và CSI fsGroup policy.
- Xác nhận PVC/PV đã mount read-write và filesystem hỗ trợ ownership mong muốn.
- Nhờ đội platform kiểm tra driver/backend.
- **Không chmod/chown tràn lan hoặc thay mount root trên PVC production**.

### 11.8. Bước 7 — Xóa writer có kiểm soát

Sau khi đã đọc được marker:

~~~bash
kubectl -n storage-lab delete pod storage-writer --wait=true

kubectl -n storage-lab wait \
  --for=delete pod/storage-writer --timeout=180s
~~~

Đây là **Pod đơn lẻ của lab**, không phải Pod do Deployment liên tục tái tạo. **Không dùng --force --grace-period=0**; mục tiêu là cho kubelet ngừng container, unmount và detach theo workflow bình thường.

**Xóa Pod API object không bảo đảm mọi detach đã hoàn tất ngay thời điểm wait trở về**. Trong cluster khỏe, controller/CSI sẽ tiếp tục đối soát. Nếu Pod mới chờ attach, đọc Events và chờ logic xử lý bình thường trước khi can thiệp.

Kiểm tra PVC vẫn còn:

~~~bash
kubectl -n storage-lab get pvc lab-data
~~~

PVC không tự bị xóa chỉ vì writer Pod đã bị xóa.

### 11.9. Bước 8 — Lưu reader.yaml

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: storage-reader
  namespace: storage-lab
  labels:
    lab: pvc-move
    role: reader
spec:
  restartPolicy: Always
  nodeSelector:
    kubernetes.io/os: linux
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    fsGroup: 20001
    seccompProfile:
      type: RuntimeDefault
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: lab-data
  containers:
    - name: reader
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          test -r /data/checkpoint.txt
          grep -q 'marker=persisted-across-pods' /data/checkpoint.txt
          echo 'Reader confirmed marker from prior Pod'
          while true; do sleep 30; done
      volumeMounts:
        - name: data
          mountPath: /data
          readOnly: true
      resources:
        requests:
          cpu: 20m
          memory: 24Mi
        limits:
          cpu: 100m
          memory: 96Mi
      readinessProbe:
        exec:
          command:
            - /bin/sh
            - -c
            - test -r /data/checkpoint.txt
        periodSeconds: 5
        failureThreshold: 3
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
~~~

Reader chỉ đọc **/data**. Nó không cần sửa tệp để chứng minh dữ liệu đã tồn tại qua hai đời Pod.

### 11.10. Bước 9 — Chạy reader và kiểm chứng dữ liệu

~~~bash
kubectl apply --dry-run=server -f reader.yaml
kubectl apply -f reader.yaml

kubectl -n storage-lab get pod storage-reader -o wide
kubectl -n storage-lab wait \
  --for=condition=Ready pod/storage-reader --timeout=180s

kubectl -n storage-lab logs pod/storage-reader --tail=20
kubectl -n storage-lab exec storage-reader -c reader -- \
  cat /data/checkpoint.txt
~~~

Kỳ vọng:

~~~text
marker=persisted-across-pods
source=storage-writer
~~~

Ghi lại node mới:

~~~bash
kubectl -n storage-lab get pod storage-reader \
  -o jsonpath='{.spec.nodeName}{"\n"}'
~~~

Nếu node của reader **giống node writer**, lab vẫn chứng minh **persistence qua Pod replacement**, **chưa chứng minh cross-node attachment**. Nếu khác node, đối chiếu PV nodeAffinity và storage backend để hiểu tại sao di chuyển khả thi.

Nếu reader Pending/ContainerCreating, **đừng xóa PVC và tạo lại**; làm vậy có thể xóa dữ liệu đang cần kiểm tra. Đọc Pod Events, PVC/PV và attach trạng thái theo phần troubleshooting.

## 12. Lab tùy chọn: thử node khác mà không sửa hạ tầng

Chỉ áp dụng khi:

- Có **ít nhất hai Linux nodes Ready, schedulable** phù hợp PV topology.
- Storage provider/CSI driver **cho phép attach volume sang node đích**.
- Writer đã được xóa bình thường và volume không còn đang được ứng dụng khác dùng.
- Đây là **namespace/storage hoàn toàn thuộc lab**; không kiểm thử bằng cách cordon/drain node sản xuất.
- Đã xác nhận **PV nodeAffinity** và StorageClass topology.

### 12.1. Chọn node đích dựa trên bằng chứng

~~~bash
kubectl get nodes -L topology.kubernetes.io/zone,kubernetes.io/hostname
kubectl -n storage-lab get pvc lab-data -o wide
kubectl get pv <pv-name> -o yaml
~~~

Giả sử writer ở **node-a zone-a**, và có **node-b zone-a** đủ điều kiện. Bạn có thể tạo reader mới với **nodeSelector** bổ sung:

~~~yaml
spec:
  nodeSelector:
    kubernetes.io/os: linux
    kubernetes.io/hostname: node-b
~~~

Đây là đoạn **Pod.spec**. Thay **node-b** bằng hostname label có thật, và thêm vào **reader.yaml trước khi tạo Pod mới**. Nếu reader đã tồn tại, không sửa một Pod đã schedule bằng cách edit trường không mutable; xóa riêng reader lab sau khi đã ghi nhận kết quả và tạo lại từ file đúng.

**Đừng dùng spec.nodeName để bypass scheduler**, đặc biệt với WaitForFirstConsumer và volume topology.

### 12.2. Những kết quả cần biết trước

| Kết quả | Diễn giải |
| --- | --- |
| Reader chạy trên node-b, marker còn | Driver/volume có thể chuyển attach/mount trong topology đó |
| Reader Pending, Event volume node affinity conflict | Node-b không phù hợp topology PV |
| Reader ContainerCreating, Multi-Attach | Volume còn attach ở node-a hoặc backend chặn đồng thời |
| Reader FailedMount | Node/plugin/filesystem/permissions có vấn đề |
| Reader Running nhưng marker biến mất | Có thể sai PVC/PV, dữ liệu không được lưu như kỳ vọng hoặc mount khác; cần điều tra |
| Reader chạy nhưng Permission denied | Chưa đủ quyền filesystem/mount phù hợp |

**Không khuyến nghị giả lập node failure bằng cách tắt node, force delete Pod, xóa VolumeAttachment hoặc force detach disk trong bài thực hành.** Các kỹ thuật fault injection trên storage cần test plan và fencing được platform/storage team kiểm soát.

### 12.3. Chứng minh cross-node không có nghĩa cross-zone

Nếu node-a và node-b cùng zone-a, volume chuyển được giữa hai node **không chứng minh** volume có thể attach qua zone-b.

Tương tự, một volume RWX mạng cho phép truy cập đa node **không chứng minh** việc mất toàn bộ zone sẽ không ảnh hưởng storage backend. Kiểm tra disaster recovery, replication và failure domain ở tầng storage thực.

## 13. Cleanup có kiểm soát và ReclaimPolicy

**Phân biệt xóa Pod với xóa PVC:**

~~~text
Xóa Pod -> ứng dụng ngừng dùng volume; PVC/PV thường vẫn tồn tại.
Xóa PVC -> PV chuyển sang quy trình reclaim; backend dữ liệu CÓ THỂ bị xóa.
~~~

### 13.1. Dọn Pod của lab

~~~bash
kubectl -n storage-lab delete pod storage-reader --ignore-not-found --wait=true
kubectl -n storage-lab delete pod storage-writer --ignore-not-found --wait=true

kubectl -n storage-lab get pvc lab-data -o wide
~~~

PVC còn tồn tại, vì chúng ta cố ý **chưa xóa dữ liệu lab**.

### 13.2. Kiểm tra PV reclaimPolicy trước khi xóa PVC

~~~bash
kubectl -n storage-lab get pvc lab-data \
  -o jsonpath='{.spec.volumeName}{"\n"}'

kubectl get pv <pv-name> \
  -o jsonpath='{.spec.persistentVolumeReclaimPolicy}{"\n"}'
~~~

Thông dụng:

| Reclaim policy | Khi PVC được xóa | Nguy cơ vận hành |
| --- | --- | --- |
| **Delete** | Provisioner/controller có thể xóa tài nguyên storage backend | **Mất dữ liệu** trên disk được quản lý |
| **Retain** | PV/backend thường được giữ để quản trị viên xử lý thủ công | Còn chi phí/storage và cần quy trình phục hồi/cleanup |
| Policy đặc thù | Phụ thuộc driver/platform và cấu hình | Phải xem documentation và thực tế |

**Đừng mặc định một PVC Delete xong vẫn còn snapshot/data backup.** Storage snapshot, backup, replication là các hệ thống riêng.

### 13.3. Xóa PVC chỉ nếu chấp nhận mất toàn bộ dữ liệu lab

Sau khi đã xác minh **lab-data** chỉ chứa marker giả và có quyền dọn volume/cost:

~~~bash
# Chỉ chạy với PVC lab đã xác nhận không chứa dữ liệu cần giữ:
kubectl -n storage-lab delete pvc lab-data
~~~

Tùy reclaimPolicy, thao tác này **có thể xóa cloud disk hoặc tài nguyên storage**. Nếu không chắc, **dừng tại bước 13.1** và nhờ storage owner xác nhận. Không xóa PVC/PV production, không xóa toàn namespace khi còn dữ liệu người khác.

Chỉ xóa namespace **storage-lab** nếu do bạn tạo riêng, đã kiểm tra tài nguyên và **dữ liệu trên PVC/PV được xử lý theo policy**. Delete namespace có thể kéo theo PVC deletion; không dùng namespace delete như cách dọn dữ liệu “không cần hỏi”.

## 14. Lab giúp quan sát gì và không chứng minh được gì?

| Quan sát thành công | Điều được chứng minh | Điều **chưa** được chứng minh |
| --- | --- | --- |
| PVC Bound | Có PV được ghép/provision | Disk đang attach/mount đúng node |
| Writer Running và ghi marker | App có quyền ghi path mount | Dữ liệu được backup/replicated |
| Reader đọc lại marker | Dữ liệu tồn tại qua Pod replacement trên cùng PVC | Có thể failover cross-zone |
| Reader node khác writer, cùng zone | Có thể chuyển attach/mount giữa hai node thử nghiệm | Mọi node/provider đều hỗ trợ |
| CSI VolumeAttachment attached=true | Controller reported attach thành công | Filesystem mount và app permissions đã đúng |
| Pod Ready | ReadinessProbe hiện đạt | Mọi transaction data đều crash-safe |
| Filesystem df hiển thị 1Gi | Có filesystem/capacity được mount | Còn đủ quota cho mọi dữ liệu, SLO bảo đảm |
| Xóa writer bình thường | Pod được điều khiển xóa theo workflow | Storage backend đã detach tức thời trong mọi tình huống |

Không diễn giải kết quả lab thành khuyến nghị áp dụng trực tiếp cho database production. Cần đánh giá **durability, filesystem semantics, consistency, backup/restore và failure recovery** cho loại dữ liệu cụ thể.

## 15. Chẩn đoán Pod Pending, FailedAttachVolume và FailedMount

Khi một Pod có PVC không khởi động, trước tiên hãy xác định **giai đoạn nào đang bị chặn**.

~~~mermaid
flowchart TD
    A["Pod chưa phục vụ"] --> B{"Pod có spec.nodeName?"}
    B -->|Không| S["FailedScheduling: CPU, taint, PV nodeAffinity, binding"]
    B -->|Có| C{"PVC Bound?"}
    C -->|Không| P["Provisioning/binding/StorageClass/capacity"]
    C -->|Có| D{"Driver yêu cầu attach?"}
    D -->|Có| E{"VolumeAttachment / backend attach thành công?"}
    E -->|Không| F["FailedAttachVolume / Multi-Attach"]
    E -->|Có| G["Node stage/publish mount"]
    D -->|Không| G
    G --> H{"Container thấy mountPath?"}
    H -->|Không| M["FailedMount, CSI node plugin, filesystem"]
    H -->|Có| I{"Ứng dụng đọc/ghi được?"}
    I -->|Không| J["UID/GID, fsGroup, RO mount, ENOSPC, I/O error"]
    I -->|Có| K["Readiness, dữ liệu và nghiệp vụ"]
~~~

Đây là sơ đồ **trình tự chẩn đoán**, không phải cam kết mọi Events nêu đúng tên CSI callback. Một số driver ghi lỗi vào Pod Events hoặc controller logs với cách diễn đạt khác.

### 15.1. Bước 1 — Đọc Pod và Events trong namespace

~~~bash
kubectl -n production get pods -o wide
kubectl -n production describe pod <pod-name>
kubectl -n production get events --sort-by=.metadata.creationTimestamp
~~~

Cần phân biệt:

| Giai đoạn | Dấu hiệu thường gặp | Tầng cần xem |
| --- | --- | --- |
| **Scheduler chưa gán node** | Pending; **FailedScheduling**, volume node affinity conflict | Scheduler/PV topology |
| **PVC chưa bind** | PVC Pending; provisioner events | PVC, StorageClass, CSI provisioning |
| **Attach chưa xong** | ContainerCreating; **FailedAttachVolume**, Multi-Attach | Attach/detach, external-attacher, backend |
| **Node mount chưa xong** | ContainerCreating; **FailedMount**, MountVolume.SetUp failed | Kubelet, CSI node plugin, filesystem |
| **Mount xong, app không đọc/ghi được** | Container Running rồi crash/Readiness false, Permission denied, ENOSPC | Process, filesystem permissions/capacity |
| **App chạy nhưng dữ liệu sai** | Ứng dụng 4xx/5xx, schema errors | PVC identity, DB recovery, schema/version |

**FailedScheduling** và **FailedMount** có thể xuất hiện ở các thời điểm khác nhau trong một lần restart; đọc timeline Events thay vì xem một dòng cuối rồi đoán root cause.

### 15.2. Bước 2 — Kiểm tra claim và PV thực sự đang dùng

~~~bash
kubectl -n production get pvc -o wide
kubectl -n production describe pvc <claim-name>
kubectl -n production get pvc <claim-name> \
  -o jsonpath='{.spec.volumeName}{"\n"}'

kubectl get pv <pv-name> -o yaml
kubectl get storageclass <storage-class-name> -o yaml
~~~

Các trường cần đối chiếu:

- PVC **status.phase**: Pending/Bound/Lost.
- PVC **spec.accessModes**, **resources.requests.storage**, **storageClassName**.
- PV **spec.claimRef**: có đúng PVC UID/namespace/name không?
- PV **spec.csi.driver/volumeHandle** nếu là CSI; xem bảo mật khi xuất output.
- PV **spec.nodeAffinity**: có cho node/zone của Pod mới không?
- PV **spec.persistentVolumeReclaimPolicy** và trạng thái deletion/finalizer.
- StorageClass **provisioner**, **volumeBindingMode**, **allowedTopologies**.
- PVC **Events**: thiếu class, quota, capacity, provisioner timeout hoặc chờ first consumer.

**Nếu PVC Bound tới một PV không như kỳ vọng, không xóa claim để “thử bind lại”**. Việc xóa có thể kích hoạt reclaim và mất dữ liệu. Điều tra nguồn desired state và phương án bảo tồn trước.

### 15.3. Bước 3 — Kiểm tra attachment nếu driver cần

~~~bash
kubectl get volumeattachments.storage.k8s.io
kubectl get volumeattachment <attachment-name> -o yaml
kubectl get csidriver <driver-name> -o yaml
~~~

VolumeAttachment là tài nguyên **cluster-scoped**; quyền đọc có thể không được cấp cho application team. Có thể xem:

- **spec.attacher**: CSI driver được yêu cầu.
- **spec.nodeName**: node mà volume cần attach.
- **spec.source.persistentVolumeName**: PV liên quan, khi field này được dùng.
- **status.attached**: controller báo đã attach hay chưa.
- **status.attachError/detachError**: thông tin lỗi nếu có.
- **deletionTimestamp/finalizers**: object đang trong quá trình cleanup hoặc bị chặn.

Một PV có thể được driver xử lý **không cần VolumeAttachment**. Kiểm tra **CSIDriver.spec.attachRequired** và tài liệu provider trước khi chẩn đoán thiếu object.

**Không tự xóa VolumeAttachment hoặc finalizers như bước retry.** Finalizer có thể bảo vệ dữ liệu khỏi detach không an toàn.

### 15.4. Bước 4 — Đối chiếu vị trí Pod với PV topology

~~~bash
kubectl -n production get pod <pod-name> \
  -o jsonpath='{.spec.nodeName}{"\n"}'

kubectl get nodes -L topology.kubernetes.io/zone,kubernetes.io/hostname
kubectl get node <node-name> -o yaml
~~~

Kiểm tra:

- Node Pod chọn thuộc zone/region nào?
- PV nodeAffinity có giới hạn tới zone/host khác?
- Pod có **nodeSelector/required nodeAffinity** hoặc taints/tolerations làm tập node bị thu hẹp?
- TopologySpreadConstraints yêu cầu zone bất khả thi với PV không?
- Node còn khả năng attach volume theo giới hạn driver/provider không?
- CSI node plugin của driver đã đăng ký hoạt động trên node này chưa?

Một cluster có hai zones không có nghĩa **một PVC zonal được phép chạy Pod ở cả hai zones**.

### 15.5. Bước 5 — Khi mount thành công nhưng app lỗi

Nếu container đã Running, có thể kiểm tra với quyền debug được phê duyệt:

~~~bash
kubectl -n production logs <pod-name> -c <container-name> --tail=100

kubectl -n production exec <pod-name> -c <container-name> -- \
  df -h /var/lib/app
~~~

Tùy image/debug policy:

~~~bash
kubectl -n production exec <pod-name> -c <container-name> -- \
  /bin/sh -c 'test -d /var/lib/app && echo mount-path-present'
~~~

**Sự hiện diện của thư mục không chứng minh nó là filesystem của PVC**: image có thể đã chứa sẵn directory ở đường dẫn đó. Kiểm tra Pod spec/Events, mount information theo công cụ được phép, và thử I/O trên **dữ liệu lab**, không ghi test file tùy tiện vào database production.

Các lỗi ứng dụng thường gặp:

- **Permission denied:** fsGroup/runAsUser, ownership, SELinux/AppArmor, mount flags.
- **Read-only file system:** mount readOnly hoặc PV/filesystem bị remount RO sau I/O errors.
- **No space left on device:** filesystem usage đầy hoặc inode quota hết.
- **Input/output error:** backend/storage network/filesystem lỗi.
- **Filesystem corruption/recovery:** cần runbook driver/OS, không fsck bừa lên volume đang được mount.
- **File not found:** sai mountPath/subPath, nhầm PVC hoặc dữ liệu chưa được ghi bền.

### 15.6. Bước 6 — Khi lỗi nằm ở CSI driver/storage backend

Application team thường không cần được cấp quyền sửa CSI controller. Handoff cho platform/storage team với:

- Namespace, Pod/UID, nodeName, timestamp.
- PVC name/UID, PV name, StorageClass/driver.
- VolumeAttachment name/status nếu có và được phép chia sẻ.
- Pod/PVC Events, lỗi attach/mount, thời điểm bắt đầu.
- Node zone và PV nodeAffinity.
- Bằng chứng Pod cũ còn chạy/Terminating hay node cũ NotReady.
- Dữ liệu có phải **single-writer** và có nguy cơ I/O đồng thời?
- Tên môi trường, mức độ ảnh hưởng và nhu cầu rollback.

Đội platform có thể xem CSI controller/attacher/node-plugin logs, storage backend attachment state, cloud API throttling, volume limits và backend health. **Không chia credentials, snapshots chứa dữ liệu thật hay volumeHandle nhạy cảm ra kênh công khai**.

## 16. Một số lỗi cụ thể và cách hiểu

### 16.1. Multi-Attach trong lúc rollout

~~~text
Warning  FailedAttachVolume
  Multi-Attach error for volume ... Volume is already used by pod(s) ...
~~~

Thông điệp chính xác thay đổi theo Kubernetes version/driver. Cần kiểm tra:

1. Pod mới có dùng **cùng PVC/PV** với Pod cũ không?
2. Pod cũ có còn Running/Terminating và đang dùng volume không?
3. Hai Pod được schedule cùng node hay khác node?
4. StorageClass/driver có giới hạn single-node attach?
5. Deployment dùng RollingUpdate **maxSurge** có tạo overlap không?
6. Có một StatefulSet/Job/Pod khác dùng nhầm PVC không?

Cách khắc phục là **đảm bảo ownership dữ liệu và detach hợp lệ**, không xóa ngẫu nhiên Pod khác hoặc sửa accessMode trên PVC đã Bound.

### 16.2. Volume node affinity conflict

~~~text
0/N nodes are available: volume node affinity conflict ...
~~~

Điều này thường là **ràng buộc scheduling**, chẳng hạn PV có topology chỉ zone-a nhưng các nodes phù hợp với Pod hiện ở zone-b.

Hãy so:

- PV.spec.nodeAffinity.
- Node topology labels.
- Pod nodeSelector/required nodeAffinity và topology spread.
- Taints/tolerations và resource requests.
- StorageClass allowedTopologies / volumeBindingMode ở thời điểm provision.

**Không sửa Node zone label để giả mạo vị trí vật lý**. Nếu volume cần chuyển zone, lập kế hoạch storage migration/restore hợp lệ.

### 16.3. Attach timeout hoặc cloud API error

~~~text
Warning FailedAttachVolume
  AttachVolume.Attach failed for volume ...
~~~

Các nguyên nhân có thể:

- Cloud/storage API timeout/throttle.
- CSI external-attacher không hoạt động hoặc thiếu quyền.
- Disk vẫn được attach node cũ.
- Driver/provider attach limit trên node đích.
- Backend đang bảo trì, volume ở trạng thái lỗi.
- Node identity hoặc topology không phù hợp.

Kiểm tra status và logs được phép; áp dụng retry/backoff của controller theo kiến trúc, không gọi cloud attach/force detach thủ công khi chưa có runbook và xác minh fencing.

### 16.4. FailedMount sau attach thành công

~~~text
Warning FailedMount
  MountVolume.SetUp failed for volume ...
~~~

Attach thành công chỉ giải quyết một bước. Mount vẫn có thể lỗi vì:

- CSI node plugin trên node mới không chạy.
- Filesystem type/mount options không được hỗ trợ.
- Filesystem cần recovery hoặc đang có I/O error.
- Thiết bị block/path chưa sẵn sàng theo driver.
- Mount target/host path do kubelet quản lý có vấn đề.
- Storage network bị gián đoạn.
- Format/staging bị từ chối do volume state.

**Không format lại disk** để sửa một lỗi mount trên PV có dữ liệu. Format sai có thể xóa filesystem đang chứa dữ liệu cần cứu.

### 16.5. Reader đọc được nhưng dữ liệu không mới

Các nguyên nhân gồm:

- Ứng dụng cũ chưa flush/commit trước khi tắt.
- Vẫn có process/Pod khác đang ghi.
- App dùng bộ nhớ đệm hoặc file chưa được sync đúng.
- Pod mới mount **PVC khác** do cấu hình namespace/claimName.
- Backend storage có consistency semantics khác kỳ vọng.
- Application state/DB transaction chưa được recover.

Hãy kiểm tra **PV identity và application-level durability**, không đổ lỗi cho scheduler chỉ vì Pod chuyển node.

## 17. Bảo trì node và failover an toàn

Khi một node cần drain hoặc thay thế, câu hỏi không chỉ là có Pod khác được tạo hay không mà còn **volume có thể di chuyển an toàn và mất bao lâu**.

### 17.1. Trước bảo trì

- Xác định các Pods dùng PVC/PV trên node.
- Phân loại RWO/RWOP/RWX, block/local/network storage.
- Xác minh zone/topology của PV và candidate nodes.
- Kiểm tra có đủ capacity, attach slots, CSI node plugin ở node đích.
- Xem PodDisruptionBudget, StatefulSet/Deployment strategy, leader election.
- Kiểm tra backups/snapshots phục hồi được và có người chịu trách nhiệm.
- Đánh giá ứng dụng có graceful shutdown, SIGTERM handling và crash recovery.
- Xác định nhu cầu **fencing** nếu node có thể mất liên lạc nhưng vẫn ghi disk.
- Đánh giá chi phí downtime, timeout attach/detach và SLO ứng dụng.

### 17.2. Trong quá trình drain được phê duyệt

Kubernetes **kubectl drain** có thể khởi tạo voluntary evictions theo PDB và controller behavior, nhưng bài này **không yêu cầu chạy drain trên node thật**. Với workload stateful, drain nên có runbook của platform team, bảo đảm ứng dụng dừng đúng và storage có thể detach.

**Không chạy kubectl drain trên node dùng chung/production để thử học attach**. Nếu không có môi trường fault-injection riêng, chỉ phân tích manifests/Events từ lab.

### 17.3. Node đột ngột mất kết nối

Một trường hợp nguy hiểm:

~~~text
node-a: không còn heartbeat tới control plane
Pod cũ: API hiển thị Unknown/Terminating hoặc đã bị thay
Storage: có thể vẫn thấy volume attached tới node-a
Process cũ: có thể vẫn chạy hoặc chưa thể xác định
Pod mới node-b: cần cùng volume
~~~

Đây là **tình huống cần xác minh node thực sự ngừng ghi**. Đội storage/platform có thể cần fencing hoặc quy trình mất node được driver/provider hỗ trợ trước khi chấp nhận attach sang node mới.

Force detach khi node cũ còn ghi có nguy cơ **split-brain/dual writers** và hỏng dữ liệu. Không giải quyết chỉ bằng cách đổi mode PVC hay delete VolumeAttachment finalizer.

### 17.4. PDB không bảo đảm volume attach

**PodDisruptionBudget** kiểm soát một số voluntary disruptions theo cách Kubernetes thực thi; nó không làm cloud disk multi-zone hoặc xóa thời gian detach.

PDB có thể khiến drain bị từ chối nếu không đáp ứng availability budget. Nhưng với một node chết bất ngờ, PDB không đảm bảo dữ liệu còn và volume được attach tức thời ở node khác.

### 17.5. Kịch bản HA thực sự

Nếu yêu cầu application vẫn phục vụ khi mất node/zone, cần kiến trúc:

- Nhiều replicas **có dữ liệu đồng bộ theo tầng ứng dụng hoặc storage**.
- Placement qua failure domains.
- Leader election/consensus và fencing nếu dữ liệu single-writer.
- Network endpoint/Service routing chỉ tới backend Ready.
- Storage replication/failover đã được provider hỗ trợ và kiểm thử.
- Backup/restore và RPO/RTO được xác định.

Một Pod duy nhất dùng PVC RWO zonal có thể khôi phục sau node replacement trong cùng zone, nhưng **không tự thỏa yêu cầu HA across zones**.

## 18. Mount permissions, filesystem và raw block volumes

### 18.1. fsGroup và ownership

Ví dụ:

~~~yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    fsGroup: 20001
~~~

Các drivers/filesystem có thể hỗ trợ thay ownership/permissions theo fsGroup hoặc delegation tới CSI driver; **không phải mọi volume đều tự cấp quyền ghi cho UID 10001**. Một số volume lớn có thể phát sinh thời gian mount đáng kể nếu kubelet phải thay ownership đệ quy.

Các tùy chọn như **fsGroupChangePolicy** và cơ chế CSI **VOLUME_MOUNT_GROUP** có thể ảnh hưởng cách áp quyền, tùy platform/driver. Trước khi chỉnh quyền, xác minh CSI driver support và quy trình dữ liệu.

### 18.2. mountPath, subPath và mount collision

Một Pod:

~~~yaml
volumeMounts:
  - name: data
    mountPath: /var/lib/app
~~~

sẽ nhìn filesystem volume tại đường dẫn **/var/lib/app** trong container. Nếu image đã có tệp dưới path đó, mount có thể **che** các tệp image bên dưới, khiến app tưởng dữ liệu bị mất.

**Không mount volume lên thư mục chứa binaries/config quan trọng của image** nếu chưa xác minh cách app dùng path.

Nếu dùng **subPath**, chỉ một thư mục/tệp con của volume được mount vào path container. Nó không tự thay đổi attach constraints, và việc thay path sai có thể gây quyền hoặc file-not-found. Trên shared RWX volume, subPath không thay thế coordination giữa writers.

### 18.3. filesystemVolume và raw block volume khác nhau

Phần lớn lab dùng **Filesystem volumeMode**, trong đó container thấy một thư mục qua volumeMounts.

Một PVC có thể dùng:

~~~yaml
spec:
  volumeMode: Block
~~~

Với raw block, Pod sử dụng **volumeDevices** và devicePath, không phải mountPath thư mục thông thường:

~~~yaml
containers:
  - name: app
    volumeDevices:
      - name: raw-data
        devicePath: /dev/xvdata
volumes:
  - name: raw-data
    persistentVolumeClaim:
      claimName: raw-block-claim
~~~

Đoạn này chỉ minh họa field structure. **Không dùng các lệnh filesystem như mkfs hoặc dd vào raw block device** khi chưa được storage owner phê duyệt; chúng có thể phá hủy dữ liệu. Access mode và topology vẫn cần được xét cho raw block.

### 18.4. Filesystem và mount options có thể tạo lỗi riêng

Các yếu tố cần kiểm tra:

- Filesystem type (ext4/xfs/khác) mà CSI driver/backend hỗ trợ.
- Read-only mount, mount options và permissions.
- Trạng thái filesystem recovery sau crash.
- Dung lượng/inodes đã dùng; không chỉ capacity yêu cầu ban đầu.
- Volume expansion và filesystem resize behavior.
- Bản chất storage network (NFS latency, multipath, node plugin health).
- SELinux/AppArmor/security contexts và container runtime.

**Khi có dữ liệu thật, không format hoặc sửa filesystem trực tiếp trên volume đang attach/mount** nếu không có recovery plan và ownership rõ ràng.

## 19. Mở rộng dung lượng, autoscaling và giới hạn storage

Một Pod được tạo lại trên node mới có thể mount thành công nhưng ứng dụng vẫn không ghi được vì **filesystem đầy**. Những giới hạn này không thể giải quyết chỉ bằng việc đổi node.

### 19.1. PVC request size và capacity thật

PVC có:

~~~yaml
resources:
  requests:
    storage: 1Gi
~~~

không đồng nghĩa ứng dụng **luôn còn 1Gi trống**. Dung lượng đã dùng, filesystem metadata, overhead, backend quotas, inode limits và capacity-reporting semantics có thể khác.

Trên Pod lab hoặc môi trường được phép:

~~~bash
kubectl -n storage-lab get pvc lab-data -o yaml
kubectl -n storage-lab exec storage-reader -c reader -- df -h /data
~~~

Cần so **PVC.status.capacity**, dung lượng filesystem thực và backend storage metrics. Khi I/O báo **ENOSPC**, tăng CPU requests hoặc dời Pod sang node khác không làm volume tự lớn hơn.

### 19.2. Volume expansion

Nếu StorageClass/CSI driver hỗ trợ **allowVolumeExpansion** và quyền API phù hợp, có thể tăng dung lượng yêu cầu của PVC theo quy trình.

Tuy nhiên:

- Không phải StorageClass nào cũng hỗ trợ resize.
- Backend có thể giới hạn dung lượng, quota hoặc zone capacity.
- Filesystem có thể cần bước resize riêng hoặc mount/restart theo driver/version.
- Resize có thể có trạng thái trung gian, Event/error riêng.
- **Không dùng resize như biện pháp sửa filesystem corruption**.
- Shrinking PVC thường không được hỗ trợ theo cách tương tự; tránh thử giảm size trên dữ liệu thật.

Trước khi thay size production, kiểm tra snapshot/backup, quota, billing và hành vi của CSI driver. Bài lab **không thực hiện resize**.

### 19.3. Node attach limits

Ngay cả khi node còn CPU/memory, CSI driver hoặc cloud provider có thể giới hạn **số volume có thể attach cùng lúc**. Scheduler có thể xét giới hạn volume theo thông tin driver/provider; trong tình huống topology thay đổi hoặc thông tin chưa đồng bộ vẫn có thể xuất hiện lỗi attach do vượt giới hạn thực.

Nếu Pod Pending/FailedAttach ở node có nhiều disks, xem:

- Số volume đã attach và giới hạn provider/instance type.
- CSI driver volume limits được scheduler/node báo cáo.
- Multi-Attach hoặc attachment stale từ Pods cũ.
- Khả năng chuyển sang node khác **cùng topology hợp lệ**.

**Tăng replicas bằng HPA không tự tăng attach slots**. Cluster Autoscaler có thể thêm nodes khi cấu hình hỗ trợ, nhưng không tự tạo một zone mới cho PVC đã bound.

### 19.4. Scaling stateful workloads không chỉ là thêm Pods

Một StatefulSet ba replicas với ba PVC riêng có thể cần ba PV mới và node capacity phù hợp. Nếu tăng replicas lên năm:

- PVC-3 và PVC-4 phải được provision.
- Storage backend phải đủ quota/capacity.
- Scheduler cần node phù hợp với topology từng PVC.
- CSI provisioner, attacher và node plugins phải khỏe.
- Ứng dụng cần thêm replica vào replication/consensus hoặc shard membership.

**PV provisioning thành công không có nghĩa stateful replica đã đồng bộ dữ liệu và sẵn sàng phục vụ**.

## 20. Backup, snapshot và disaster recovery

### 20.1. VolumeAttachment không bảo vệ khỏi mất dữ liệu

Attachment/mount là cơ chế truy cập volume, không phải cơ chế backup.

Một PVC có thể vẫn Bound và mount được nhưng:

- Người dùng đã xóa tệp.
- Ứng dụng ghi hỏng dữ liệu.
- Database schema migration không thể rollback.
- Ransomware hoặc process sai xóa dữ liệu.
- Storage backend bị lỗi logic hoặc mất nguyên vùng.
- Dữ liệu cuối cùng chưa được flush khi node crash.

**Không định nghĩa mục tiêu RPO/RTO dựa trên PVC Bound hoặc ReadWriteOnce**.

### 20.2. Snapshot không tự là backup hoàn chỉnh

**VolumeSnapshot** là API/CRD bổ sung của CSI snapshot ecosystem khi được cài và hỗ trợ. Nó có thể tạo snapshot của volume theo semantics của backend.

Nhưng:

- Không phải mọi CSI driver hỗ trợ snapshots.
- Snapshot không mặc định là **application-consistent** với database đang ghi.
- Một snapshot nằm cùng failure domain/storage account có thể không đáp ứng disaster recovery.
- Cần kiểm tra khả năng restore, retention, encryption, access và chi phí.
- Nếu cần point-in-time recovery, có thể phải phối hợp DB WAL/backup/transaction logs riêng.

Không giả định **VolumeSnapshot đã tạo** đồng nghĩa bản sao đã được kiểm thử restore thành công.

### 20.3. RPO, RTO và failover

| Chỉ tiêu | Câu hỏi | Storage attach liên quan thế nào? |
| --- | --- | --- |
| **RPO** | Chấp nhận mất tối đa bao nhiêu dữ liệu? | Phụ thuộc durability, replication, backup, flush |
| **RTO** | Bao lâu dịch vụ phải phục hồi? | Gồm detect failure, reschedule, detach/attach, mount, app recovery |
| **Availability** | Mất node/zone có còn dịch vụ không? | Phụ thuộc volume topology và replica architecture |
| **Consistency** | Dữ liệu có đúng sau crash/concurrent writers? | Phụ thuộc application, filesystem, fencing |
| **Recoverability** | Có phục hồi từ hỏng logic/xóa nhầm không? | Phụ thuộc backup/restore, không chỉ PV lifecycle |

Nếu RTO yêu cầu vài giây nhưng detach/attach một cloud block volume có thể mất nhiều phút, cần thiết kế replication/failover khác, không chỉ chỉnh Deployment restart.

### 20.4. Restore có thể yêu cầu PVC mới

Một backup/snapshot restore có thể tạo **volume/PV/PVC mới**. Ứng dụng phải chuyển **claimName hoặc StatefulSet data binding** theo quy trình đã thiết kế; không tự động thay PVC cũ mà không có phân tích dữ liệu và downtime.

Đừng xóa PVC cũ trước khi xác minh restore mới có dữ liệu hợp lệ, ứng dụng đọc được và rollback window đã được quản lý.

## 21. Checklist vận hành khi Pod dùng PVC chuyển node

### Trước triển khai

- [ ] Workload có cần persistent volume thật hay chỉ cần emptyDir/cache tạm?
- [ ] PVC name, namespace, StorageClass và accessModes đúng?
- [ ] Volume dùng **Filesystem** hay **Block** và Pod dùng volumeMounts/volumeDevices tương ứng?
- [ ] Backend/CSI driver có hỗ trợ access mode, topology và attach behavior mong muốn?
- [ ] StorageClass dùng **Immediate** hay **WaitForFirstConsumer** có phù hợp scheduling?
- [ ] PV nodeAffinity/allowedTopologies có ràng buộc zone/node không?
- [ ] Đã hiểu driver có cần **VolumeAttachment** hay attachRequired=false?
- [ ] Có đủ cloud attach slots, storage capacity và node resources?
- [ ] Mount path không che dữ liệu có sẵn của image và UID/GID có quyền phù hợp?
- [ ] Có kế hoạch backup/restore được kiểm thử trước khi đưa dữ liệu quan trọng vào volume?

### Trước rolling update hoặc bảo trì node

- [ ] Đã xác minh volume single-writer/RWO/RWOP hay RWX?
- [ ] Không tạo **hai writers đồng thời** vào một data directory?
- [ ] Deployment strategy Recreate/RollingUpdate hoặc StatefulSet phù hợp đặc tính dữ liệu?
- [ ] PodDisruptionBudget, readiness, preStop, SIGTERM và graceful shutdown đúng?
- [ ] Có candidate node **cùng topology tương thích PV** và đủ attach capacity?
- [ ] Có phương án nếu Pod mới Pending vì PV nodeAffinity conflict?
- [ ] Đã đánh giá detach delay, node failure, fencing và split-brain?
- [ ] Không dùng force delete Pod hoặc xóa VolumeAttachment/finalizer làm thao tác mặc định?
- [ ] Đã xác định RTO/RPO và storage replication/backup cần thiết?
- [ ] Có runbook và quyền phê duyệt khi backend storage mất kết nối?

### Trong và sau khi Pod chuyển node

- [ ] PVC vẫn Bound **đúng PV**, không vô tình tạo volume mới?
- [ ] Pod mới có spec.nodeName phù hợp PV topology?
- [ ] Nếu CSI cần attach, VolumeAttachment/driver báo attach thành công?
- [ ] Node stage/publish/mount hoàn tất, không có FailedMount?
- [ ] Container thấy đúng volume mount, không chỉ thư mục trống của image?
- [ ] Ứng dụng đọc/ghi theo access mode, mount flags và UID/GID thích hợp?
- [ ] Dữ liệu ứng dụng qua crash recovery và schema validation?
- [ ] Ready endpoints và service traffic chỉ chuyển sau khi app thực sự sẵn sàng?
- [ ] Không còn writer cũ/attachment stale ngoài ý muốn?
- [ ] Storage metrics, I/O latency, disk usage, error rates ổn định?
- [ ] Có audit ghi nhận thay đổi Pod node, PV/VolumeAttachment và thời gian phục hồi?

### Cleanup và retention

- [ ] Không nhầm **xóa Pod** với **xóa PVC/PV**?
- [ ] Đã đọc persistentVolumeReclaimPolicy **Delete/Retain** và hậu quả?
- [ ] Không xóa PVC đang chứa dữ liệu thực chỉ để giải phóng Pod stuck?
- [ ] Không xóa VolumeAttachment/finalizer hoặc format disk khi chưa xác minh fencing/backup?
- [ ] StatefulSet volumeClaim retention đã được xem xét?
- [ ] Đã kiểm thử restore và có ownership cho dữ liệu giữ lại sau khi xóa workload?

## 22. Những nhầm lẫn phổ biến

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “PVC Bound nghĩa volume đã mount thành công” | Binding, attach, mount và app I/O là các giai đoạn khác nhau |
| “Pod chuyển node sẽ tự mang disk vật lý theo” | Tùy CSI driver/backend/topology và quá trình detach/attach |
| “Mọi PVC phải có VolumeAttachment object” | Không phải driver nào cũng cần controller attach |
| “VolumeAttachment attached=true nghĩa Java app đọc được” | Vẫn còn node mount, quyền file và app readiness |
| “RWO chỉ cho một Pod” | RWO giới hạn theo node; nhiều Pods cùng node có thể dùng |
| “RWOP chạy trên mọi driver” | Cần CSI/version/driver hỗ trợ |
| “RWX tự tạo transaction lock” | RWX không thay concurrency control |
| “Đổi accessMode từ RWO sang RWX sẽ chuyển disk thành shared” | Backend/PV phải hỗ trợ; cần migration phù hợp |
| “Cùng zone thì chắc chắn attach được” | Còn quota, backend limits, network, driver health |
| “Khác zone chỉ cần sửa PV nodeAffinity” | Nhãn không di chuyển dữ liệu vật lý |
| “WaitForFirstConsumer tự migrate PV khi Pod chuyển” | Giúp chọn topology ban đầu, không chuyển volume đã Bound |
| “Local PV là storage tự di chuyển giữa các node” | Dữ liệu local gắn với node vật lý |
| “maxSurge=1 luôn an toàn cho Deployment 1 replica với RWO” | Có thể tạo hai writers hoặc Multi-Attach |
| “Recreate bảo đảm zero downtime và không cần fencing” | Có downtime; node failure vẫn có rủi ro |
| “StatefulSet tự replication dữ liệu giữa PVC” | Mỗi ordinal có PVC; app/operator lo replication |
| “Xóa Pod thì PVC cũng tự bị xóa” | PVC thường tồn tại độc lập sau Pod |
| “Xóa PVC chỉ xóa Kubernetes object” | ReclaimPolicy Delete có thể xóa backend volume/data |
| “Force delete Pod xác nhận process cũ đã dừng” | API object có thể biến mất nhưng node cũ vẫn I/O |
| “Xóa finalizer VolumeAttachment sửa attach an toàn” | Có thể bỏ qua cơ chế bảo vệ và gây corruption |
| “Multi-Attach error chứng minh CSI hỏng” | Có thể là cơ chế bảo vệ single-writer |
| “Filesystem mount thành công nghĩa dữ liệu nhất quán” | Cần application recovery/flush/transaction semantics |
| “Ứng dụng thấy /data thì chắc chắn là PVC” | Thư mục có thể tồn tại trong image, cần xác minh mount |
| “Tăng CPU sẽ sửa No space left on device” | Storage capacity/inodes là giới hạn khác |
| “VolumeSnapshot luôn là backup application-consistent” | Cần driver support, quiesce/restore test |
| “PDB bảo đảm disk sẵn sàng trên node khác” | PDB chỉ quản lý một số voluntary disruptions |
| “HPA thêm Pod thì CSI tự tạo storage cho cùng claim” | Claim binding/capacity/attach constraints vẫn áp dụng |
| “Bỏ zone labels giúp volume cross-zone” | Không thay đổi khả năng backend thật |
| “Mount RWO readOnly là đặt PVC thành ROX” | Mount flag và access mode là hai tầng khác |
| “Pod Ready là DB đã qua crash recovery” | Readiness phải kiểm tra đúng ứng dụng |
| “Tạo lại PVC cùng tên luôn trỏ volume cũ” | PVC UID/binding/backend có thể đổi, nguy cơ volume mới trống |

## 23. Câu hỏi tự kiểm tra

1. Phân biệt **PVC Bound**, **VolumeAttachment attached**, **NodePublish/mount** và **application I/O**.
2. Vì sao Pod ContainerCreating vẫn có thể đi cùng PVC Bound?
3. CSI external-provisioner làm việc gì so với external-attacher?
4. Attach/detach controller và kubelet đảm nhiệm những bước nào?
5. **ControllerPublishVolume**, **NodeStageVolume** và **NodePublishVolume** khác nhau ra sao?
6. Vì sao một CSI volume có thể hoạt động mà không có VolumeAttachment?
7. **ReadWriteOnce** giới hạn theo node hay theo Pod? Vì sao điều này quan trọng với RollingUpdate?
8. **ReadWriteOncePod** giải quyết yêu cầu gì và có điều kiện hỗ trợ nào?
9. **ReadWriteMany** có tự đồng bộ concurrent writes giữa hai JVM không?
10. Khi mountPath readOnly=true, PVC accessModes có tự đổi thành ROX không?
11. Vì sao một disk RWO đang attach node-a có thể bị Multi-Attach khi Pod mới ở node-b?
12. Multi-Attach error có thể đang bảo vệ dữ liệu như thế nào?
13. Vì sao xóa cưỡng bức Pod không bảo đảm node cũ đã ngừng ghi?
14. **Fencing** quan trọng thế nào khi node cũ NotReady nhưng storage vẫn báo attachment?
15. VolumeBindingMode **Immediate** và **WaitForFirstConsumer** khác nhau về thời điểm chọn topology?
16. Vì sao không nên dùng **spec.nodeName** để ép node cho PVC WaitForFirstConsumer?
17. PV nodeAffinity theo zone ảnh hưởng Pod schedule như thế nào?
18. Di chuyển Pod giữa hai nodes cùng zone có chứng minh disk dùng được cross-zone không?
19. Một **local PV** có thể tự chuyển dữ liệu sang node khác không?
20. Khi topologySpreadConstraints yêu cầu zone-b nhưng PVC chỉ có zone-a, scheduler xử lý ra sao?
21. Vì sao Deployment replicas=1 với maxSurge=1 vẫn có thể tạo hai writers?
22. Khi nào Deployment Recreate có thể phù hợp hơn RollingUpdate cho single-writer app?
23. StatefulSet volumeClaimTemplates giúp giữ danh tính PVC theo ordinal ra sao?
24. StatefulSet có tự biến ba PVC thành một database replicated không?
25. Trong lab, vì sao phải xóa writer trước khi tạo reader?
26. Nếu reader đọc lại checkpoint ở cùng node, lab đã chứng minh điều gì và chưa chứng minh điều gì?
27. Nếu reader chuyển node và vẫn đọc được marker, những điều kiện storage nào đã được đáp ứng trong lần thử đó?
28. Vì sao **PVC reclaimPolicy Delete** phải được kiểm tra trước cleanup?
29. Khi thấy **volume node affinity conflict**, cần so những fields nào?
30. Nếu VolumeAttachment attached=true nhưng Pod FailedMount, cần điều tra tầng nào?
31. Vì sao filesystem permission error không nhất thiết là lỗi PVC binding?
32. Khi volume có **No space left on device**, nên kiểm tra filesystem usage và expansion support thế nào?
33. Tại sao fsGroup không đảm bảo mọi CSI volume tự có quyền ghi cho user non-root?
34. Với volumeMode Block, Pod dùng volumeMounts hay volumeDevices?
35. Vì sao không được format một PV đang có dữ liệu chỉ để chữa lỗi mount?
36. Snapshot khác backup application-consistent/restore test ở đâu?
37. RPO và RTO liên hệ thế nào với detach/attach delay và data replication?
38. Khi node mất liên lạc, tại sao cần ngăn hai instances cùng ghi vào một volume?
39. Vì sao app Java cần graceful shutdown, flush và crash recovery khi thay node?
40. HPA tăng replicas có làm node attach limit hoặc PV zone constraint biến mất không?
41. Nếu xóa Pod cũ xong nhưng Pod mới vẫn chờ attach, nên thu thập thông tin gì trước khi escalates tới storage team?
42. Khi migration từ zonal disk sang lưu trữ multi-zone, những bước về dữ liệu/backup/restore nào cần được thiết kế thay vì chỉ đổi YAML?

**Ghi nhớ:** **PVC Bound, volume attach vào node, node stage/mount và ứng dụng đọc/ghi là các giai đoạn riêng** trong vòng đời lưu trữ bền vững của Kubernetes. Khi Pod được tạo lại trên node khác, khả năng tiếp tục dùng dữ liệu phụ thuộc **CSI driver, access mode, topology của PV, detach khỏi node cũ, attach/mount trên node mới và tính nhất quán của ứng dụng**. **RWO không đồng nghĩa một Pod**, **RWX không thay application locking**, và một PV zonal/local không tự di chuyển dữ liệu qua failure domain. Chẩn đoán theo **Events → PVC/PV → Pod node/topology → VolumeAttachment nếu có → mount/permissions → application recovery**; tuyệt đối không xóa PVC, force detach hay gỡ finalizer để sửa lỗi khi chưa có quy trình bảo vệ dữ liệu. Với production, phải phối hợp **graceful shutdown, fencing, backup/restore, capacity, observability và desired state**.




