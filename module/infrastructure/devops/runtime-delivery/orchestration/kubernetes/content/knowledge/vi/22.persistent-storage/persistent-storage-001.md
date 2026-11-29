# Quan hệ PersistentVolume, PersistentVolumeClaim và StorageClass

## Mục tiêu bài học

Trong module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, người học tìm hiểu cơ chế điều phối Kubernetes từ Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling. Các hoạt động triển khai, cập nhật, giám sát và khắc phục sự cố workload cần được thực hiện theo **trạng thái mong muốn** và nguyên tắc **vận hành an toàn**.

Ở chương **Lưu trữ bền vững**, chúng ta tập trung vào ba đối tượng quan trọng nhất của mô hình cấp phát volume trong Kubernetes:

- **PersistentVolume (PV)**: tài nguyên lưu trữ đã được cấp hoặc đại diện cho một volume có thể sử dụng trong cluster.
- **PersistentVolumeClaim (PVC)**: yêu cầu lưu trữ của một workload, khai báo dung lượng và những tính chất cần thiết.
- **StorageClass (SC)**: mô tả một **lớp/kiểu lưu trữ** và cách provision volume động, kèm những chính sách liên quan.

Sau bài học, bạn có thể:

1. Mô tả chính xác quan hệ **Pod → PVC → PV → storage backend**, và vị trí của StorageClass.
2. Phân biệt **static provisioning** với **dynamic provisioning**, hiểu vai trò của CSI driver/external provisioner.
3. Giải thích cách PVC được bind tới PV theo dung lượng, access modes, volume mode, StorageClass và ràng buộc khác.
4. Đọc các trạng thái `Pending`, `Bound`, `Released`, `Available` của PV/PVC trong ngữ cảnh phù hợp.
5. Phân biệt `ReadWriteOnce`, `ReadOnlyMany`, `ReadWriteMany`, `ReadWriteOncePod` và tránh hiểu access mode là một quyền UNIX hay chính sách bảo mật dữ liệu.
6. Hiểu `reclaimPolicy`, `volumeBindingMode`, `allowVolumeExpansion`, topology và khác biệt giữa xóa Pod, PVC, PV với xóa dữ liệu thật.
7. Thực hành tạo PVC và Pod trên một StorageClass **đã được nền tảng phê duyệt**, ghi dữ liệu, tạo lại Pod và quan sát dữ liệu còn tồn tại.
8. Phân tích sự cố PVC Pending, không attach/mount được, Multi-Attach, thiếu capacity, sai StorageClass và rủi ro xóa nhầm volume.

> **Nguyên tắc an toàn:** Bài lab chỉ sử dụng một namespace và **một volume mới không chứa dữ liệu thật** trên cluster lab được phép. Không sửa/xóa PVC, PV, StorageClass hoặc volume có sẵn thuộc production. Với StorageClass có `reclaimPolicy: Delete`, **xóa PVC có thể dẫn tới xóa storage backend và dữ liệu không thể phục hồi**. Không thao tác dọn dẹp trước khi đã xác nhận chính sách thu hồi và chủ sở hữu dữ liệu.

## 1. Vì sao cần persistent storage?

Một container có thể ghi file vào filesystem của nó. Nhưng khi container bị khởi tạo lại, Pod bị thay thế hoặc image thay đổi, lớp ghi của container **không phải nơi lưu dữ liệu bền vững đáng tin cậy**.

Kubernetes có nhiều loại volume khác nhau:

| Loại | Mục đích điển hình | Tồn tại sau khi Pod bị xóa? |
| --- | --- | --- |
| Filesystem ghi của container | File tạm, cache ngắn hạn | **Không bảo đảm**, gắn với vòng đời container |
| `emptyDir` | Chia sẻ file giữa container trong **cùng Pod**, scratch/cache | Thường **không**: nội dung mất khi Pod bị xóa khỏi node |
| `configMap` / `secret` volume | Cung cấp cấu hình hoặc dữ liệu nhạy cảm | Nguồn object độc lập Pod, **không phải disk lưu dữ liệu ứng dụng** |
| `persistentVolumeClaim` volume | Dữ liệu ứng dụng cần tồn tại qua thay thế Pod | **Có thể**, tùy PV/backend và vòng đời claim |
| `hostPath` | Truy cập đường dẫn host cho trường hợp đặc thù | Gắn với node, có rủi ro bảo mật; **không phải phương án PV production mặc định** |

Ví dụ một database đang ghi transaction log vào filesystem container. Nếu Deployment rollout làm Pod cũ bị thay thế và không có lưu trữ phù hợp, dữ liệu có thể mất. Cách thiết kế thông thường là ứng dụng mount một volume qua PVC, để dữ liệu tồn tại **độc lập với tuổi thọ của Pod**.

**Nhưng “persistent” không đồng nghĩa “bất tử”:** dữ liệu có thể mất nếu volume bị xóa theo reclaim policy, backend hỏng, người vận hành ghi đè, ứng dụng làm hỏng dữ liệu hoặc không có backup. PV/PVC giúp quản lý vòng đời lưu trữ, **không thay backup, replication, snapshot và kế hoạch disaster recovery**.

### 1.1. Sơ đồ tổng quan

```mermaid
flowchart LR
    POD["Pod\nmount /data"]
    PVC["PVC data-claim\nnamespace app"]
    PV["PV pvc-abc...\ncluster-scoped"]
    BACK["Storage backend\nCSI block/file/network volume"]
    SC["StorageClass fast-ssd\nprovisioner + parameters"]
    CSI["CSI controller/node components\nprovision, attach, mount"]
    POD -->|"volumes.persistentVolumeClaim.claimName"| PVC
    PVC -->|"Bound: volumeName"| PV
    PV -->|"CSI volume handle / driver"| BACK
    PVC -. "storageClassName" .-> SC
    SC -->|"provision động"| CSI
    CSI --> BACK
```

**Đọc sơ đồ cẩn thận:** Pod thường tham chiếu **PVC**, không tham chiếu trực tiếp PV trong manifest. PVC bind tới **một PV**, còn PV đại diện cho tài nguyên backend. StorageClass không phải một volume được mount; nó cung cấp chính sách/cách provision và một số thiết lập của lớp lưu trữ.

## 2. PersistentVolume (PV): tài nguyên lưu trữ ở cấp cluster

PV là một tài nguyên Kubernetes **cluster-scoped**. Nó đại diện cho một volume với những đặc điểm đã khai báo, ví dụ:

- `spec.capacity.storage`: dung lượng được công bố.
- `spec.accessModes`: access modes mà PV hỗ trợ/công bố.
- `spec.volumeMode`: `Filesystem` hoặc `Block`.
- `spec.storageClassName`: lớp lưu trữ liên quan.
- `spec.persistentVolumeReclaimPolicy`: chính sách sau khi claim được giải phóng.
- `spec.csi` hoặc cấu hình nguồn volume khác: driver và định danh volume thực.
- `spec.nodeAffinity`: ràng buộc vị trí với PV cần topology/node cụ thể.

### 2.1. Ví dụ PV tĩnh — chỉ để giải thích cấu trúc

```yaml
# MINH HỌA CẤU TRÚC: không apply khi chưa có storage server thật.
apiVersion: v1
kind: PersistentVolume
metadata:
  name: shared-data-pv
spec:
  capacity:
    storage: 10Gi
  volumeMode: Filesystem
  accessModes:
    - ReadWriteMany
  persistentVolumeReclaimPolicy: Retain
  storageClassName: shared-nfs
  nfs:
    server: 192.0.2.50
    path: /exports/shared-data
```

Giải thích:

- `shared-data-pv` là tên PV trong **toàn cluster**, không có `metadata.namespace`.
- `10Gi` là dung lượng được công bố; backend thật phải có khả năng lưu trữ tương ứng.
- `ReadWriteMany` là một access mode mà backend/driver phải hỗ trợ.
- `Retain` nghĩa là sau khi claim bị xóa, Kubernetes **không tự xóa dữ liệu backend** theo chính sách thu hồi ấy.
- `shared-nfs` là tên lớp kết hợp với PVC; không phải Kubernetes tự cài một NFS server.
- `192.0.2.50` thuộc dải địa chỉ dùng cho tài liệu, không phải NFS server hoạt động.

**Không áp PV NFS này chỉ để thử:** Kubernetes không tạo NFS server, export hoặc kiểm tra backup giúp bạn. Cần một hệ thống NFS thật, bảo mật mạng, quyền mount/UID/GID phù hợp và thông số PV chính xác. Nhiều triển khai production nên dùng **CSI driver** do nền tảng hỗ trợ thay vì cấu hình nguồn volume cũ/tĩnh theo một tutorial.

### 2.2. PV là đối tượng khai báo, không phải toàn bộ dữ liệu

Xem PV:

```bash
kubectl get pv
kubectl describe pv PV_NAME
kubectl get pv PV_NAME -o yaml
```

Kubernetes lưu metadata về volume và binding; dữ liệu thật nằm trên storage backend. Một PV object bị xóa không nhất thiết đồng nghĩa backend đã bị xóa trong mọi trường hợp, và ngược lại một backend có thể bị hỏng dù PV object vẫn báo `Bound`.

Đó là lý do phải phân biệt ba lớp:

1. **Kubernetes PV/PVC API state**.
2. **CSI controller/kubelet attach/mount state**.
3. **Storage backend data state**, gồm snapshot, replication, integrity, permissions và backup.

Một lệnh `kubectl get pv` chỉ cho thấy lớp đầu tiên.

## 3. PersistentVolumeClaim (PVC): yêu cầu lưu trữ của ứng dụng

PVC là tài nguyên **namespaced**. Người phát triển ứng dụng khai báo nhu cầu; không nhất thiết phải biết backend volume ID, đường NFS hay API cloud.

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: data-claim
  namespace: app
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 5Gi
  storageClassName: fast-ssd
```

Manifest này là ví dụ; nó **chỉ chạy** nếu namespace `app` tồn tại, StorageClass `fast-ssd` đã được cấu hình (hoặc PV tĩnh phù hợp tồn tại) và cơ chế provision có khả năng đáp ứng.

### 3.1. Những trường đáng đọc trên PVC

| Trường | Ý nghĩa | Điểm dễ hiểu sai |
| --- | --- | --- |
| `metadata.name` | Tên claim trong namespace | Không phải tên PV hoặc disk backend |
| `metadata.namespace` | Phạm vi claim | Pod ở namespace khác không thể mount PVC này chỉ bằng `claimName` |
| `accessModes` | Kiểu truy cập volume yêu cầu | Không phải quyền UNIX 0644/0755 và không thay RBAC |
| `resources.requests.storage` | Dung lượng tối thiểu cần cấp | Không phải mức sử dụng dung lượng trong filesystem ở thời điểm hiện tại |
| `storageClassName` | Chọn lớp lưu trữ hoặc khớp PV lớp tương ứng | Không tự chứng minh lớp ấy đã được cài/hoạt động |
| `volumeMode` | `Filesystem` hoặc `Block` | Phải tương thích PV và cách sử dụng ở Pod |
| `volumeName` | Chỉ định tên PV khi cần pre-bind | Sai tên/lớp/capacity có thể khiến PVC Pending |
| `selector` | Chọn PV có labels phù hợp cho một số trường hợp static provisioning | Thường không dùng với dynamic provisioning đơn giản |
| `dataSource` / `dataSourceRef` | Một số tình huống tạo từ snapshot/clone/source hỗ trợ | Cần CSI driver, API và quyền tương ứng |

### 3.2. Dung lượng yêu cầu là `storage`, không phải `memory`

```yaml
resources:
  requests:
    storage: 5Gi
```

Đừng nhầm với container resources:

```yaml
resources:
  requests:
    memory: 512Mi
    cpu: 250m
```

Container memory được scheduler/kubelet xử lý theo tài nguyên tính toán; dung lượng PVC được quản lý qua volume binding/provisioning. Một Pod có 5Gi storage volume **không có nghĩa Pod được cộng thêm 5Gi RAM**.

### 3.3. Một PVC thường bind với đúng một PV

Quan hệ binding thông thường là **1 PVC ↔ 1 PV**:

```text
PVC app/data-claim  -- Bound --> PV pvc-1234...
PVC app/log-claim   -- Bound --> PV pvc-5678...
```

Một PV đã bind với một PVC không tự bind thêm PVC thứ hai chỉ vì vẫn còn dung lượng. Ví dụ PV 100Gi bind claim 10Gi **không tạo ra 90Gi có thể cấp tiếp bằng một claim khác** theo cơ chế binding thông thường.

**Nhiều Pod có thể dùng chung một PVC** nếu access mode và backend cho phép; điều đó **khác** với nhiều PVC cùng bind một PV. Đừng lấy `ReadWriteMany` làm bằng chứng có thể tạo nhiều PVC độc lập trỏ vào cùng PV bằng binding tự động.

## 4. StorageClass (SC): mô tả lớp và chính sách cấp phát

StorageClass là tài nguyên **cluster-scoped**, thường do đội nền tảng quản lý. Nó có thể quy định:

- `provisioner`: CSI driver/external provisioner hoặc implementation tương ứng.
- `parameters`: tham số backend, ví dụ loại disk, tier, filesystem hoặc encryption policy.
- `reclaimPolicy`: chính sách thu hồi mặc định cho **PV động được tạo từ class**.
- `volumeBindingMode`: cấp/bind volume ngay hay đợi Pod đầu tiên cần dùng.
- `allowVolumeExpansion`: có cho phép yêu cầu tăng kích thước volume không, khi driver hỗ trợ.
- `mountOptions` và `allowedTopologies` nếu cần.

### 4.1. Ví dụ StorageClass mang tính minh họa

```yaml
# KHÔNG APPLY: provisioner và parameters chỉ là ví dụ,
# phải lấy giá trị từ CSI driver thật của platform.
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: fast-ssd
provisioner: csi.example.net
parameters:
  storageTier: ssd
reclaimPolicy: Delete
volumeBindingMode: WaitForFirstConsumer
allowVolumeExpansion: true
```

Trong manifest trên:

1. `provisioner: csi.example.net` **không phải** một CSI driver thật đã cài trên cluster của bạn. Kubernetes không tự cài driver có tên này.
2. `storageTier: ssd` chỉ minh họa cách truyền tham số. Tên key/value là **driver-specific**.
3. `reclaimPolicy: Delete` có thể khiến backend volume bị xóa khi PVC/PV đi hết vòng đời thu hồi. Không phù hợp cho mọi loại dữ liệu.
4. `WaitForFirstConsumer` giúp trì hoãn quyết định vị trí đến khi scheduler xét Pod dùng PVC.
5. `allowVolumeExpansion: true` cho phép yêu cầu mở rộng theo chính sách; vẫn cần driver/backend hỗ trợ thao tác thật.

**Lớp lưu trữ không đồng nghĩa hiệu năng được bảo đảm.** Tên `fast-ssd` do người vận hành đặt, không tự mang cam kết IOPS/throughput hay availability. Phải đọc tài liệu storage backend, quota, topology và đo workload thực tế.

### 4.2. StorageClass không phải volume dùng chung

Nếu ba PVC cùng đặt `storageClassName: fast-ssd`:

```text
PVC A --SC fast-ssd--> PV A --> backend volume A
PVC B --SC fast-ssd--> PV B --> backend volume B
PVC C --SC fast-ssd--> PV C --> backend volume C
```

Với dynamic provisioning điển hình, mỗi PVC tạo một PV/backend volume **riêng**. Ba claim dùng cùng class không có nghĩa chúng tự chia sẻ file/dữ liệu. Nếu muốn chia sẻ, cần thiết kế backend/access mode và claim tương ứng.

### 4.3. StorageClass mặc định

Một cluster có thể có **default StorageClass**, thường được đánh dấu bằng annotation:

```yaml
metadata:
  annotations:
    storageclass.kubernetes.io/is-default-class: "true"
```

Kiểm tra:

```bash
kubectl get storageclass
kubectl get storageclass -o yaml
```

PVC không chỉ định `storageClassName` có thể được gán default StorageClass qua cơ chế admission; với một số trường hợp PVC đang thiếu class, Kubernetes còn có cơ chế gán mặc định sau khi default class xuất hiện. Hãy đọc **PVC thực tế sau admission** thay vì suy từ file nguồn.

Phân biệt:

```yaml
# Field vắng mặt: có thể được gán StorageClass mặc định.
spec:
  accessModes: [ReadWriteOnce]
  resources:
    requests:
      storage: 1Gi
```

với:

```yaml
# Giá trị chuỗi rỗng tường minh: không dùng default StorageClass.
spec:
  storageClassName: ""
  accessModes: [ReadWriteOnce]
  resources:
    requests:
      storage: 1Gi
```

`storageClassName: ""` thường dùng khi muốn binding với PV **không thuộc StorageClass** và không muốn dynamic provision mặc định. Đây là lựa chọn có chủ đích, không nên thêm vào mọi PVC rồi thắc mắc vì sao dynamic provisioning không chạy.

### 4.4. Ai quản lý StorageClass?

StorageClass là cluster-scoped và có ảnh hưởng đến chi phí, bảo mật dữ liệu, encryption, topology, reclaim policy và khả năng tạo disk. Trong hệ thống nhiều tenant:

- **Platform/storage team** thường quản lý StorageClass và CSI driver.
- **Application team** chọn một class đã được phê duyệt, kích thước và access mode phù hợp.
- **Security/compliance** đánh giá encryption, key management, retention và deletion.
- **FinOps/operations** kiểm soát volume tồn đọng, quota, capacity và chi phí.

Không tự tạo một StorageClass “siêu nhanh” bằng các parameters lấy từ blog rồi áp cluster production khi chưa hiểu CSI driver.

## 5. Static provisioning và dynamic provisioning

### 5.1. Static provisioning: PV có trước

Luồng:

```mermaid
flowchart LR
    Admin["Admin chuẩn bị backend volume\nvà tạo PV"]
    PV["PV Available"]
    PVC["PVC request\nclass/capacity/accessMode phù hợp"]
    Bind["PV controller bind"]
    Pod["Pod mount PVC"]
    Admin --> PV
    PV --> Bind
    PVC --> Bind
    Bind --> Pod
```

Người vận hành tạo PV đại diện cho volume có sẵn. Khi có PVC với các điều kiện phù hợp, hệ thống có thể chọn PV và bind.

Thường dùng khi:

- Phải đưa một volume/dataset có sẵn vào Kubernetes.
- Cần quản lý dữ liệu theo vòng đời riêng với ứng dụng.
- Storage backend chưa hỗ trợ dynamic provisioning phù hợp.
- Có yêu cầu kiểm soát rõ volume identity, topology hoặc retention.

Nhược điểm: cần cấp phát và quản lý capacity/backend thủ công, nhiều bước và dễ có mismatch.

### 5.2. Dynamic provisioning: PVC kích hoạt tạo PV/backend

Luồng điển hình:

```mermaid
flowchart TD
    PVC["PVC yêu cầu 5Gi\nstorageClassName: fast-ssd"]
    SC["StorageClass\nCSI provisioner, parameters"]
    CSI["CSI external-provisioner\nvà CSI driver"]
    B["Storage backend\ntạo volume"]
    PV["Kubernetes PV được tạo\nvà liên kết PVC"]
    POD["Pod sử dụng PVC"]
    PVC --> SC --> CSI --> B
    CSI --> PV
    PV -->|"Bind"| PVC
    POD -->|"claimName"| PVC
```

Trong trường hợp dynamic provisioning thông dụng:

1. Người dùng tạo PVC.
2. Kubernetes nhận biết StorageClass/provisioner của claim.
3. External provisioner/CSI driver phối hợp tạo volume backend.
4. Một PV được tạo với thông tin volume và thường bind tới chính PVC ấy.
5. Pod tham chiếu PVC; kubelet/CSI node plugin phối hợp mount hoặc đưa block device vào container.

Các bước có thể xảy ra theo thứ tự khác khi `volumeBindingMode: WaitForFirstConsumer`, vì việc chọn node/topology được trì hoãn.

### 5.3. So sánh

| Tiêu chí | Static PV | Dynamic PV |
| --- | --- | --- |
| Ai tạo backend ban đầu? | Admin hoặc hệ thống bên ngoài | Provisioner/CSI driver theo yêu cầu PVC |
| PV xuất hiện lúc nào? | Có thể có **trước** PVC | Thường tạo từ nhu cầu PVC |
| Có cần StorageClass? | Có thể có hoặc không tùy class match | Thường **cần class có provisioner hợp lệ** |
| Tính nhất quán | Phụ thuộc thao tác cấp sẵn | Dễ tự động hóa theo policy |
| Kiểm soát dữ liệu có sẵn | Rõ ràng khi chỉ định PV cụ thể | Cần tính năng import/clone/snapshot của driver nếu muốn dùng dữ liệu sẵn |
| Rủi ro khi dọn | Phụ thuộc reclaim policy và backend | Đặc biệt chú ý `Delete` mặc định của nhiều lớp |

**Dynamic không đồng nghĩa luôn nhanh hơn hoặc bền hơn.** Đó là **cách cấp phát**, không phải chỉ số IOPS, khả năng phục hồi hoặc mức độ encryption.

## 6. PVC được bind tới PV theo những điều kiện nào?

Khi lựa chọn PV phù hợp (đặc biệt trong static provisioning), Kubernetes cần đối chiếu các thuộc tính của yêu cầu và volume có sẵn:

1. **Dung lượng:** `PV.spec.capacity.storage` đáp ứng **ít nhất** `PVC.spec.resources.requests.storage`.
2. **Access modes:** PV hỗ trợ những access mode mà PVC yêu cầu.
3. **Volume mode:** `Filesystem` và `Block` phải tương thích với nhu cầu.
4. **StorageClass:** tên class phải phù hợp theo semantics của claim/PV.
5. **Label selector:** nếu PVC có `selector`, PV phải có nhãn tương ứng.
6. **Binding/reservation:** PV không đang được dành cho claim khác không phù hợp.
7. **Topology/volume binding:** với storage topology-aware, scheduler/driver còn phải chọn node và zone có thể dùng volume.

### 6.1. Dung lượng lớn hơn không bị chia nhỏ tự động

```text
PV: 20Gi, ReadWriteOnce, class fast-ssd
PVC A: yêu cầu 5Gi, ReadWriteOnce, class fast-ssd

Nếu A bind vào PV 20Gi:
  - A được gắn với **toàn PV** theo binding.
  - Không tự sinh một PV còn dư 15Gi cho PVC B.
  - Mức sử dụng filesystem và capacity report phụ thuộc backend.
```

Đừng lập kế hoạch capacity bằng cách lấy `20Gi - 5Gi = 15Gi` rồi cho rằng Kubernetes có thể tự bind claim khác vào phần “dư”.

### 6.2. Pre-binding bằng `volumeName`

Khi cần PVC dùng **một PV đã biết**, có thể khai báo:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: import-data
  namespace: app
spec:
  storageClassName: ""
  volumeName: existing-pv
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 5Gi
```

Đây là **ví dụ minh họa**, chỉ hợp lệ về mặt sử dụng khi có PV `existing-pv` phù hợp và chưa bị bind trái với claim. Pre-binding có thể giữ/chọn một volume cụ thể nhưng không bỏ qua mọi kiểm tra class/capacity/access/volume mode; topology có thể vẫn chặn Pod về sau.

Không đặt `volumeName` tới PV của team khác để thử. Một PV chứa dữ liệu thật phải có owner, backup và quy trình import/reclaim riêng.

### 6.3. Reservation bằng `PV.spec.claimRef`

Ở phía PV, người vận hành cũng có thể dùng `claimRef` để dành PV cho một PVC cụ thể. Khi tái sử dụng một PV với reclaim policy `Retain`, `claimRef` có thể còn thông tin của claim đã xóa; PV không tự trở thành Available cho claim mới.

**Không xóa `claimRef` tùy tiện** khi volume còn dữ liệu. Hành động đó có thể cho claim khác bind tới dataset cũ, gây mất quyền riêng tư hoặc ghi đè dữ liệu. Việc tái sử dụng cần quy trình xác nhận, backup/sanitization và ownership.

## 7. AccessModes: cách sử dụng volume, không phải chmod

Access mode là một thuộc tính Kubernetes quan trọng khi chọn/cấp volume.

| Mode | Viết tắt | Ý nghĩa ở mức Kubernetes | Lưu ý |
| --- | --- | --- | --- |
| `ReadWriteOnce` | RWO | Volume có thể được mount **read-write bởi một node** tại một thời điểm | **Không có nghĩa chỉ một Pod**: nhiều Pod trên cùng node có thể dùng được tùy driver/backend |
| `ReadOnlyMany` | ROX | Nhiều node có thể mount volume **read-only** | Backend/driver phải hỗ trợ; Pod mount readOnly đúng cách |
| `ReadWriteMany` | RWX | Nhiều node có thể mount volume **read-write** | Phù hợp shared filesystem, nhưng không tự bảo đảm concurrency safety |
| `ReadWriteOncePod` | RWOP | Volume được giới hạn cho **một Pod** trên toàn cluster | Áp dụng với CSI volumes và yêu cầu thành phần CSI đủ phiên bản/tính năng |

**RWO là “once per node”, không phải “once per Pod”.** Nếu bạn cần bảo đảm một PVC chỉ được dùng bởi một Pod trong Kubernetes, hãy xem `ReadWriteOncePod` khi CSI/platform hỗ trợ, chứ không tự suy RWO cung cấp ranh giới đó.

### 7.1. Những lỗi điển hình khi hiểu sai access mode

- Xin `ReadWriteMany` từ một lớp chỉ cung cấp block disk RWO: PVC có thể `Pending` vì không có volume phù hợp.
- Dùng RWO PVC cho nhiều Pod trên **nhiều node**: có thể gặp **Multi-Attach** hoặc mount conflict.
- Chạy hai database writer cùng truy cập một RWX filesystem: mount được **không đồng nghĩa database hỗ trợ multi-writer**.
- Nhầm `ReadOnlyMany` với việc Kubernetes kiểm tra từng API update: access mode không phải access-control policy thay cho POSIX ACL/UID/GID hoặc quyền ứng dụng.

### 7.2. Access mode không bảo đảm hỗ trợ của mọi driver

Một StorageClass có tên `shared` không tự bảo đảm RWX. Cần đọc:

- Loại backend: block, network filesystem, distributed storage.
- CSI driver và các access modes được hỗ trợ.
- Hệ điều hành node, filesystem, mount options.
- Chiến lược scale/attach trên đa node hoặc đa zone.
- Data integrity, locking, backup và điều kiện lỗi.

`kubectl get storageclass` không có field “accessModesSupported” chuẩn liệt kê trọn khả năng của mọi driver. Thông tin này thường đến từ **tài liệu CSI/backend của platform** và kiểm thử thực tế.

### 7.3. Tương quan với Deployment/StatefulSet

**Deployment** dùng một PVC RWO chung cho nhiều replica có thể gặp vấn đề khi replicas chạy ở các node khác nhau. Nếu workload là database có state riêng theo replica, **StatefulSet + volumeClaimTemplates** thường phù hợp hơn: mỗi ordinal có PVC riêng, với quy tắc lifecycle/retention cần cấu hình theo phiên bản.

Đừng dùng `replicas: 3` của Deployment trỏ cùng một claim RWO và cho rằng ba Pod đã có ba disk riêng.

## 8. VolumeMode: Filesystem và Block

### 8.1. Filesystem (phổ biến)

Với `volumeMode: Filesystem`, Pod thường mount volume vào một đường dẫn, ví dụ `/data`.

```yaml
spec:
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: data-claim
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: data
          mountPath: /data
```

Đây là **đoạn Pod spec**. Hệ thống phối hợp attach/mount/formating phù hợp với volume backend và cấu hình CSI driver; không phải mọi volume đều hỗ trợ filesystem/mount options giống nhau.

### 8.2. Raw Block

Với `volumeMode: Block`, Pod sử dụng `volumeDevices` thay vì `volumeMounts`:

```yaml
# TRÍCH ĐOẠN minh họa, chỉ dùng với PVC Block và app hỗ trợ raw device.
spec:
  volumes:
    - name: raw-disk
      persistentVolumeClaim:
        claimName: raw-disk-claim
  containers:
    - name: app
      image: your-approved-block-aware-image:version
      volumeDevices:
        - name: raw-disk
          devicePath: /dev/xvdb
```

Raw Block không tự tạo filesystem hoặc mount path. Ứng dụng phải hiểu thiết bị block, quyền và quy tắc ghi an toàn; các thao tác tạo filesystem/`mkfs` **có thể xóa dữ liệu**. Không thử raw block trên volume sản xuất.

### 8.3. Không tráo `volumeMounts` và `volumeDevices`

Một PVC `volumeMode: Block` không phải đối tượng để mount như folder `/data` bằng `volumeMounts`. Ngược lại, muốn chia sẻ folder cần một PVC Filesystem phù hợp. Kiểm tra `PVC.spec.volumeMode` và `PV.spec.volumeMode` trước khi khắc phục lỗi mount.

## 9. Gắn PVC vào Pod: tham chiếu theo namespace

Một Pod trong namespace `app` dùng PVC cùng namespace:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: data-reader
  namespace: app
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  containers:
    - name: reader
      image: busybox:1.36
      command:
        - /bin/sh
        - -c
        - |
          cat /data/marker.txt
      volumeMounts:
        - name: app-data
          mountPath: /data
          readOnly: true
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
  volumes:
    - name: app-data
      persistentVolumeClaim:
        claimName: data-claim
        readOnly: true
```

**Điều kiện:** PVC `app/data-claim` phải tồn tại, Bound hoặc có khả năng provision/bind, và hỗ trợ kiểu mount. Ví dụ này không phải manifest chạy ngay trên mọi cluster.

### 9.1. PVC không được tham chiếu trực tiếp chéo namespace

Pod ở namespace `frontend` không thể chỉ đặt `claimName: data-claim` rồi lấy PVC `database/data-claim`. `claimName` được tra trong **namespace Pod**.

Điều này giúp quản lý vòng đời và phân quyền namespaced, nhưng **không phải ranh giới bảo mật storage hoàn chỉnh**. Nếu cùng một backend được export/nhúng vào nhiều volume hoặc ứng dụng có credential chung, việc cô lập dữ liệu còn phụ thuộc CSI/backend, IAM, encryption và quyền filesystem.

### 9.2. Quyền file trong container

Mount thành công không bảo đảm user trong container có quyền ghi:

- UID/GID và quyền folder của backend có thể không khớp.
- Một số volume hỗ trợ `fsGroup` hoặc cơ chế thay đổi ownership, những volume khác xử lý khác nhau.
- NFS có thể có `root_squash`, ACL và mapping UID/GID.
- `readOnly` trong Pod volume mount khác với access mode ROX/RWO ở PV.

**Không chữa `Permission denied` bằng `privileged: true` hoặc `chmod -R 777` trên volume có dữ liệu thật.** Hãy xác minh owner, securityContext, mount options và CSI behavior theo runbook.

## 10. VolumeBindingMode và topology-aware scheduling

StorageClass thường có:

```yaml
volumeBindingMode: Immediate
```

hoặc:

```yaml
volumeBindingMode: WaitForFirstConsumer
```

### 10.1. Immediate

Với `Immediate`, quá trình binding/provisioning thường diễn ra **khi PVC được tạo** (nếu đủ điều kiện), trước khi có Pod.

Ưu điểm: claim có thể Bound sớm. Rủi ro trên storage phụ thuộc zone/node: volume có thể được tạo ở vị trí mà Pod sau này không thể schedule vì Pod có node affinity/topology khác.

### 10.2. WaitForFirstConsumer

Với `WaitForFirstConsumer`, Kubernetes đợi Pod đầu tiên dùng PVC xuất hiện và được scheduler xem xét, rồi quyết định volume binding/provisioning theo topology của **node mà Pod có thể chạy**.

```mermaid
flowchart TD
    A["PVC Pending\nStorageClass WaitForFirstConsumer"]
    B["Pod tham chiếu PVC"]
    C["Scheduler xét CPU/RAM,\naffinity, taints và storage topology"]
    D["Chọn node/zone phù hợp"]
    E["CSI provision/bind PV\nở topology tương ứng"]
    F["Pod có thể attach/mount volume"]
    A --> B --> C --> D --> E --> F
```

Điểm hay bị hiểu sai: **PVC Pending trước khi có Pod là hành vi có thể bình thường** với `WaitForFirstConsumer`, không tự động là lỗi driver. Nếu khi có Pod vẫn Pending, cần đọc Events và topology.

### 10.3. Không dùng `spec.nodeName` để ép lịch khi có WaitForFirstConsumer

Nếu Pod khai báo thẳng:

```yaml
spec:
  nodeName: worker-a
```

thì Pod có thể **bỏ qua scheduler thông thường**, làm quá trình deferred binding/provisioning của `WaitForFirstConsumer` không diễn ra như mong đợi; PVC có thể Pending. Khi muốn ràng buộc node, hãy cân nhắc `nodeSelector` hoặc node affinity để scheduler vẫn chọn node hợp lệ.

### 10.4. PV nodeAffinity và zone conflict

Một PV đã có có thể bị giới hạn vào một node/zone:

```yaml
# Trích đoạn PV có ràng buộc zone
spec:
  nodeAffinity:
    required:
      nodeSelectorTerms:
        - matchExpressions:
            - key: topology.kubernetes.io/zone
              operator: In
              values:
                - zone-a
```

Nếu Pod bắt buộc chạy zone-b, scheduler có thể báo `volume node affinity conflict`. Không sửa nhãn node/zone giả để ép mount: phải thiết kế lại placement, chọn volume phù hợp hoặc **di chuyển dữ liệu an toàn** theo quy trình storage.

## 11. Vòng đời PV/PVC và chính sách thu hồi

### 11.1. Các phase cần biết

| Resource | Phase phổ biến | Ý nghĩa cơ bản |
| --- | --- | --- |
| PVC | `Pending` | Chưa được bind với PV; có thể đang đợi provisioner/scheduler hoặc lỗi |
| PVC | `Bound` | Đã liên kết với PV | Không tự bảo đảm Pod mount được hoặc dữ liệu khỏe |
| PVC | `Lost` | Claim có vấn đề nghiêm trọng với PV tương ứng | Cần kiểm tra chi tiết, tránh ghi tiếp thiếu kiểm soát |
| PV | `Available` | PV có thể được bind với claim phù hợp | Còn phụ thuộc capacity, mode, class, selector |
| PV | `Bound` | PV đã liên kết PVC | Một PV không tự chia cho nhiều PVC |
| PV | `Released` | Claim cũ đã được xóa, volume chờ xử lý reclaim/reuse | **Có thể vẫn chứa dữ liệu cũ** |
| PV | `Failed` | Hệ thống thất bại trong tác vụ reclaim hoặc trạng thái liên quan | Cần điều tra theo driver/backend |

Trạng thái thay đổi **bất đồng bộ**; một lần `kubectl get pvc` ngay sau apply không đủ để kết luận thành công/thất bại.

### 11.2. ReclaimPolicy: Delete và Retain

`persistentVolumeReclaimPolicy` trên **PV** quyết định xử lý PV/backend sau khi claim bị xóa theo cơ chế Kubernetes:

| Chính sách | Ý nghĩa vận hành | Rủi ro |
| --- | --- | --- |
| `Delete` | Thường xóa PV object và yêu cầu storage provisioner xóa backend volume | **Mất dữ liệu** nếu xóa PVC không chủ đích |
| `Retain` | Giữ PV/backend dữ liệu để admin xử lý/reuse theo quy trình | Tốn chi phí tồn đọng; có thể lộ dữ liệu cũ nếu tái bind sai |
| `Recycle` | Chính sách lịch sử, không còn là lựa chọn phù hợp cho quản trị hiện đại | Không thiết kế mới dựa vào nó |

**Rất quan trọng:** `StorageClass.reclaimPolicy` thường dùng để tạo **giá trị ban đầu trên PV được provision động**. Khi volume đã tồn tại, phải xem **`PV.spec.persistentVolumeReclaimPolicy` thực tế**, đừng chỉ nhìn StorageClass hiện tại và suy ngược chính sách của một PV cũ.

### 11.3. Xóa Pod khác xóa PVC

Giả sử:

```text
Pod web-0 --> PVC app-data --> PV pvc-xyz --> disk volume-123
```

Các hành động rất khác nhau:

1. **Xóa Pod:** Pod biến mất, PVC/PV và backend volume thường vẫn tồn tại; controller có thể tạo Pod khác.
2. **Xóa Deployment:** PVC độc lập thường không tự bị xóa chỉ vì Deployment bị xóa; phụ thuộc công cụ/quy trình dọn khác.
3. **Xóa PVC:** phá liên kết claim; có thể kích hoạt `Delete` hoặc giữ lại theo `Retain`, tùy PV/backend và trạng thái bảo vệ.
4. **Xóa PV:** ảnh hưởng object cluster và có thể tương tác với cơ chế CSI/finalizers/reclaim. Không được xem đây là thao tác vô hại.
5. **Xóa storage backend disk bằng cloud console:** Kubernetes có thể còn PV/PVC Bound nhưng Pod mount lỗi hoặc dữ liệu đã mất.

**Không có quy tắc “xóa Pod là xóa data” hoặc “xóa PV không thể xóa data” áp dụng cho mọi tình huống.** Phải đọc reclaim policy và hành vi của CSI/backend.

### 11.4. PVC/PV protection và finalizers

Kubernetes có cơ chế bảo vệ PVC đang được Pod sử dụng và PV đang bound thông qua finalizers tương ứng; CSI còn có finalizers liên quan việc xóa backend. Vì vậy:

- Lệnh xóa PVC có thể để object ở `Terminating` cho đến khi không còn Pod sử dụng.
- Xóa PV/volume có thể cần chờ CSI controller hoàn tất thao tác backend.
- **Không gỡ finalizers một cách cưỡng bức** để làm biến mất object khi chưa hiểu backend state: có thể tạo volume mồ côi hoặc phá bảo đảm dọn dữ liệu.

Nếu delete bị treo, điều tra Pod đang dùng PVC, VolumeAttachment/CSI logs theo quyền, finalizers và storage backend health trước khi chỉnh metadata.

### 11.5. Retain: tái sử dụng volume không đồng nghĩa dữ liệu đã sạch

Với `Retain`, PV có thể chuyển sang `Released` và vẫn giữ `claimRef` cũ. Việc reclaim/rebind cần:

1. Xác nhận owner dữ liệu và quyền reuse.
2. Backup/snapshot hoặc quy trình lưu trữ theo chính sách.
3. Kiểm tra có Pod còn mount volume không.
4. Sanitize dữ liệu khi chuyển tenant, hoặc cố ý giữ nguyên data nếu là phục hồi.
5. Sửa PV/claim reservation **theo runbook**, không tự xóa `claimRef` ngẫu nhiên.
6. Kiểm chứng data integrity và quyền filesystem sau mount.

Kubernetes không tự “xóa sạch dữ liệu” cho Retain PV trước khi người khác đọc được. Đây là vấn đề quản trị và bảo mật, không chỉ cấu hình YAML.

## 12. Thay đổi dung lượng PVC và những giới hạn

Một StorageClass có:

```yaml
allowVolumeExpansion: true
```

có thể cho phép tăng yêu cầu storage của PVC khi **CSI driver/backend và các điều kiện khác hỗ trợ**.

Ví dụ từ 5Gi lên 8Gi:

```bash
# CHỈ MINH HỌA: thao tác này thay đổi chi phí/capacity.
kubectl patch pvc data-claim -n app \
  --type=merge \
  -p '{"spec":{"resources":{"requests":{"storage":"8Gi"}}}}'
```

**Không chạy lệnh trên với PVC có dữ liệu thật nếu chưa có backup và change approval.**

### 12.1. Tăng kích thước không luôn hoàn tất tức thì

Quá trình có thể gồm:

1. PVC request mới được API chấp nhận.
2. Controller/CSI backend mở rộng block volume.
3. Node/kubelet hoặc driver mở rộng filesystem khi điều kiện phù hợp.
4. PVC status phản ánh capacity thực và các condition liên quan.

Trong một số trường hợp, backend đã lớn hơn nhưng filesystem chưa được resize hoàn toàn hoặc cần hoạt động mount/restart theo driver. Đọc `PVC.status.capacity` và Events thay vì chỉ tin giá trị `spec.resources.requests.storage`.

### 12.2. Thu nhỏ PVC thường không được hỗ trợ trực tiếp

Không giả định có thể giảm 8Gi xuống 5Gi chỉ bằng patch. Thu nhỏ block/filesystem có thể phức tạp hoặc không được API/driver hỗ trợ. Nếu cần giảm chi phí, thường phải **tạo volume mới nhỏ hơn, di chuyển dữ liệu có backup và kiểm chứng**, rồi mới thu hồi volume cũ theo runbook.

### 12.3. Capacity và quota

Một namespace có thể chịu `ResourceQuota` về số PVC hoặc tổng requested storage theo class. Cloud account/storage backend cũng có quota riêng, volume count limit, IOPS quota và capacity constraints.

PVC `Pending` có thể do **quota** chứ không phải thiếu PV; nếu admission từ chối tạo claim, object PVC thậm chí chưa tồn tại. Cần đọc cả Events và kết quả `kubectl apply`.

## 13. CSI driver và trách nhiệm điều phối

**Container Storage Interface (CSI)** cho phép nhà cung cấp storage tích hợp với Kubernetes qua controller/node components. Các hành động liên quan gồm provision/delete, attach/detach khi cần, stage/publish volume tới node, expand và snapshot/clone khi driver hỗ trợ.

```mermaid
flowchart LR
    A["PVC / Pod / PV"]
    AP["Kubernetes controllers\nscheduler + kubelet"]
    EC["CSI external controllers\nprovisioner, attacher, resizer..."]
    NC["CSI node plugin\nmount / publish volume"]
    B["Storage backend\ncloud disk / filesystem"]
    A --> AP
    AP --> EC --> B
    AP --> NC --> B
```

Không phải mọi CSI driver đều cần **attach** theo cùng cách. Network filesystem hoặc một số loại volume có thể khác block disk một-node. Khả năng snapshot, clone, online expansion, topology, access modes và encryption là **driver/backend-specific**.

### 13.1. Phân biệt các lớp khi gặp sự cố

| Lớp | Tín hiệu | Nơi tìm nguyên nhân |
| --- | --- | --- |
| API/admission | PVC bị từ chối tạo, quota, schema không hợp lệ | `kubectl apply`, ResourceQuota, Events |
| Binding/provisioning | PVC Pending, `ProvisioningFailed`, thiếu StorageClass | `describe pvc`, SC, CSI provisioner |
| Scheduling/topology | Pod Pending, `volume node affinity conflict` | `describe pod`, PV affinity, SC binding mode |
| Attach | Pod được chọn node nhưng volume không attach, Multi-Attach | Pod Events, VolumeAttachment, CSI controller |
| Mount/filesystem | `FailedMount`, mount timeout, filesystem error | Pod Events, CSI node plugin, storage node |
| Permissions | `Permission denied` trong container | UID/GID, `fsGroup`, NFS ACL/backend |
| Application/data | Database corruption, I/O error, latency cao | App logs/metrics, backend diagnostics, backup/replication |

**PVC Bound không chứng minh Pod đã mount được volume hoặc ứng dụng có quyền đọc/ghi.** Binding chỉ là một bước của chuỗi vận hành.

### 13.2. Kiểm tra driver/StorageClass theo quyền

```bash
kubectl get storageclass
kubectl describe storageclass STORAGE_CLASS_NAME
kubectl get csidrivers
kubectl get pvc -A
```

Ở cluster dùng chung, đọc metadata theo quyền được cấp; không liệt kê/xem dữ liệu volume của namespace khác nếu không cần. CSI controller có thể chạy trong namespace/system deployment do platform quản lý; **không restart CSI DaemonSet** để sửa một PVC Pending khi chưa có bằng chứng.

## 14. Thực hành A — Đọc quan hệ PV/PVC/StorageClass mà không thay đổi cluster

Phần này là **chỉ đọc**. Nếu tài khoản không có quyền xem PV/StorageClass cluster-scoped, nhờ platform cung cấp thông số đã được phê duyệt thay vì tăng quyền tùy tiện.

### 14.1. Xác nhận context và storage classes

```bash
kubectl config current-context
kubectl cluster-info
kubectl get storageclass
kubectl get storageclass -o wide
```

Quan sát:

- Tên StorageClass và class nào được đánh dấu default nếu có.
- `PROVISIONER`: CSI driver/provisioner thực.
- `RECLAIMPOLICY`: thông số trên StorageClass.
- `VOLUMEBINDINGMODE`: `Immediate` hay `WaitForFirstConsumer`.
- `ALLOWVOLUMEEXPANSION`: đã bật hay chưa.

**Không chọn class chỉ vì thấy `(default)`.** Có class mặc định dùng storage đắt tiền hoặc `Delete` không phù hợp với dữ liệu cần giữ.

### 14.2. Đọc một StorageClass được phép dùng

```bash
kubectl get storageclass STORAGE_CLASS_NAME -o yaml
kubectl describe storageclass STORAGE_CLASS_NAME
```

Trả lời trước khi tạo PVC:

1. Driver/provisioner nào thật sự vận hành?
2. StorageClass có yêu cầu topology/zone nào không?
3. Volume được cấp với reclaim policy nào?
4. Có quota/cost limit của team không?
5. Driver hỗ trợ RWO/RWX/RWOP nào?
6. Có auto-expansion, snapshot/backup và encryption phù hợp không?

### 14.3. Đọc PV và PVC sẵn có trong namespace được phép

```bash
kubectl get pvc -n YOUR_NAMESPACE
kubectl get pvc -n YOUR_NAMESPACE -o wide
```

Nếu đã biết claim được phép quan sát:

```bash
kubectl describe pvc YOUR_CLAIM -n YOUR_NAMESPACE
kubectl get pvc YOUR_CLAIM -n YOUR_NAMESPACE -o yaml
```

PVC có `spec.volumeName` là tên PV đã bind hoặc được pre-bind. Nếu bạn có quyền:

```bash
kubectl describe pv PV_NAME
```

Đối chiếu các field:

| PVC | PV hoặc StorageClass |
| --- | --- |
| `PVC.metadata.namespace/name` | `PV.spec.claimRef.namespace/name` |
| `PVC.spec.volumeName` | `PV.metadata.name` |
| `PVC.spec.storageClassName` | `PV.spec.storageClassName` và `SC.metadata.name` |
| `PVC.spec.resources.requests.storage` | `PV.spec.capacity.storage` |
| `PVC.spec.accessModes` | `PV.spec.accessModes` |
| `PVC.spec.volumeMode` | `PV.spec.volumeMode` |
| `PVC.status.phase=Bound` | `PV.status.phase=Bound` khi nhất quán |
| — | `PV.spec.persistentVolumeReclaimPolicy` là điều cần xem trước cleanup |

Đây là cách **truy vết quan hệ thật**, không cần truy cập file dữ liệu của workload khác.

## 15. Thực hành B — PVC mới, Pod ghi dữ liệu và Pod được tạo lại

Phần này có thao tác **tạo và xóa tài nguyên**, chỉ chạy trên cluster/namespace lab do bạn sở hữu. Mục đích là chứng minh dữ liệu trên PVC có thể tồn tại qua vòng đời Pod.

### 15.1. Điều kiện phải được xác nhận trước

- Một **StorageClass CSI đang hoạt động** đã được platform cho phép dùng để tạo volume nhỏ trong lab.
- StorageClass hỗ trợ `ReadWriteOnce`, `Filesystem` và capacity ít nhất `1Gi` trong quota hiện tại.
- Cluster có node Linux phù hợp, có thể pull image `busybox:1.36`, CSI node plugin hoạt động.
- Đã xác minh **reclaim policy và chi phí/xóa dữ liệu**. Volume tạo mới chỉ chứa chuỗi lab, không chứa dữ liệu thật.
- Nếu StorageClass dùng `WaitForFirstConsumer`, đã hiểu PVC có thể Pending cho tới khi tạo Pod.
- Không có NetworkPolicy/admission khác làm Pod lab không khởi tạo, hoặc đã được platform cung cấp cấu hình phù hợp.

Kiểm tra cluster và namespace chưa bị sử dụng:

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get storageclass
kubectl get namespace pv-pvc-lab
```

Chỉ khi namespace `pv-pvc-lab` **chưa có** và bạn được quyền:

```bash
kubectl create namespace pv-pvc-lab
```

Nếu tên đã thuộc nhóm khác, chọn tên lab duy nhất khác và thay **mọi** chỗ `pv-pvc-lab` trong các manifest/lệnh. **Không tái sử dụng hoặc xóa namespace của team khác.**

### 15.2. Tạo PVC mới bằng StorageClass thật

Tạo file `pvc-lab.yaml`:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: lesson-data
  namespace: pv-pvc-lab
  labels:
    lesson: persistent-storage
spec:
  storageClassName: REPLACE_WITH_APPROVED_STORAGE_CLASS
  accessModes:
    - ReadWriteOnce
  volumeMode: Filesystem
  resources:
    requests:
      storage: 1Gi
```

**Bắt buộc thay** `REPLACE_WITH_APPROVED_STORAGE_CLASS` bằng tên StorageClass **thật, được phép**. Không apply nguyên placeholder. Kiểm tra class bằng:

```bash
kubectl get storageclass STORAGE_CLASS_NAME -o yaml
```

Nếu cluster dùng một default StorageClass đã được duyệt, bạn có thể **bỏ toàn bộ field `storageClassName`** trong manifest để dùng default. Nhưng đừng tự đổi thành `storageClassName: ""` — điều đó có ý nghĩa khác.

Áp sau khi sửa:

```bash
kubectl apply --dry-run=server -f pvc-lab.yaml
kubectl apply -f pvc-lab.yaml

kubectl get pvc lesson-data -n pv-pvc-lab -o wide
kubectl describe pvc lesson-data -n pv-pvc-lab
```

Kết quả có thể:

- `Bound`: dynamic provisioner đã tạo/bind PV hoặc claim bind PV tĩnh phù hợp.
- `Pending`: có thể bình thường khi class `WaitForFirstConsumer` và **chưa có Pod**, hoặc là lỗi provisioning/quota/class khác.

Đọc Events để phân biệt. Đừng liên tục xóa/tạo PVC nếu nó chờ đúng cơ chế topology.

### 15.3. Tạo Pod mount PVC và ghi marker

Tạo file `pod-volume-lab.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: volume-lab-pod
  namespace: pv-pvc-lab
  labels:
    lesson: persistent-storage
spec:
  restartPolicy: Always
  automountServiceAccountToken: false
  containers:
    - name: writer
      image: busybox:1.36
      command:
        - /bin/sh
        - -c
        - |
          if [ ! -f /data/marker.txt ]; then
            printf 'persistent-volume-lab\n' > /data/marker.txt
          fi
          echo "Marker content:"
          cat /data/marker.txt
          exec sleep 3600
      volumeMounts:
        - name: data
          mountPath: /data
      resources:
        requests:
          cpu: "20m"
          memory: "24Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: lesson-data
```

Lưu ý:

1. Pod **không tham chiếu trực tiếp PV**; chỉ biết PVC `lesson-data`.
2. Cả Pod và claim cùng namespace `pv-pvc-lab`.
3. Pod tạo `marker.txt` **chỉ nếu file chưa tồn tại**, tránh ghi đè khi tạo lại.
4. Không dùng `hostPath`, `privileged`, host network hay quyền Kubernetes API.
5. Một Pod duy nhất dùng PVC RWO; không thử hai writer đồng thời.
6. Container `sleep 3600` có thể kết thúc sau một giờ và được restart theo policy; nội dung PVC vẫn độc lập với vòng đời container.

Áp:

```bash
kubectl apply --dry-run=server -f pod-volume-lab.yaml
kubectl apply -f pod-volume-lab.yaml
kubectl get pod volume-lab-pod -n pv-pvc-lab -o wide
kubectl describe pod volume-lab-pod -n pv-pvc-lab
```

Nếu PVC dùng `WaitForFirstConsumer`, quan sát nó chuyển từ Pending sang Bound sau khi scheduler xử lý Pod:

```bash
kubectl get pvc lesson-data -n pv-pvc-lab
kubectl get pv
kubectl get pod volume-lab-pod -n pv-pvc-lab -o wide
```

Chờ Pod Ready (nếu đã đủ điều kiện):

```bash
kubectl wait --for=condition=Ready pod/volume-lab-pod \
  -n pv-pvc-lab --timeout=180s
```

Nếu không Ready, kiểm tra `describe pod` và `describe pvc`. Việc Pod còn `ContainerCreating` có thể do attach/mount/chờ image; không tự kết luận file đã được ghi vào PVC.

### 15.4. Kiểm chứng dữ liệu đã lưu

```bash
kubectl exec -n pv-pvc-lab volume-lab-pod -- \
  cat /data/marker.txt

kubectl get pvc lesson-data -n pv-pvc-lab -o yaml
```

Kỳ vọng:

```text
persistent-volume-lab
```

Đọc `PVC.spec.volumeName` để biết PV tương ứng:

```bash
kubectl get pvc lesson-data -n pv-pvc-lab \
  -o jsonpath='{.spec.volumeName}{"\n"}'
```

Nếu có quyền PV:

```bash
kubectl describe pv PV_NAME
```

Đối chiếu PV `claimRef` với PVC lab. PV được tạo động thường có metadata/CSI volume handle do provisioner quản lý; **không copy volume handle vào tài liệu/chat public** nếu tổ chức xem đó là metadata hạ tầng nội bộ.

### 15.5. Xóa **chỉ Pod** rồi tạo lại

Đây là bước quan trọng để thấy **vòng đời Pod ≠ vòng đời PVC**.

```bash
# Xóa đúng Pod lab, KHÔNG xóa PVC.
kubectl delete pod volume-lab-pod -n pv-pvc-lab \
  --wait=true

# PVC vẫn phải tồn tại trong namespace.
kubectl get pvc lesson-data -n pv-pvc-lab
```

Tạo lại cùng manifest:

```bash
kubectl apply -f pod-volume-lab.yaml
kubectl wait --for=condition=Ready pod/volume-lab-pod \
  -n pv-pvc-lab --timeout=180s

kubectl exec -n pv-pvc-lab volume-lab-pod -- \
  cat /data/marker.txt
```

Kỳ vọng file vẫn có:

```text
persistent-volume-lab
```

Nếu Pod mới được schedule tới node khác mà backend là RWO block disk, CSI cần detach/attach phù hợp; có thể có độ trễ. `RWO` không cho phép mount read-write đồng thời trên nhiều node. Không force detach disk trên production để làm lab nhanh.

### 15.6. Điều đã và chưa được chứng minh

| Quan sát | Điều được chứng minh | Điều **chưa** được chứng minh |
| --- | --- | --- |
| PVC trở thành `Bound` | Kubernetes đã liên kết PVC tới PV | Mount/read/write hoạt động chắc chắn |
| Pod `Ready`, đọc file thành công | Đường mount và IO tối thiểu hoạt động | Backend chịu được lỗi disk/zone |
| Xóa Pod, PVC còn `Bound` | Claim tồn tại độc lập với Pod | Dữ liệu sẽ tồn tại nếu xóa PVC |
| Pod mới đọc được marker | Dữ liệu tồn tại qua việc thay thế Pod trong thử nghiệm | Có backup, snapshot, replication hoặc RPO/RTO đạt yêu cầu |

**Lab này không được dùng như bài test disaster recovery.** Một lần đọc marker trên cùng volume không đủ để chứng minh khả năng khôi phục dữ liệu khi backend/region hỏng.

### 15.7. Dọn lab: xem reclaim policy **trước khi xóa PVC**

Trước khi dọn:

```bash
kubectl get pvc lesson-data -n pv-pvc-lab -o wide
kubectl get pvc lesson-data -n pv-pvc-lab \
  -o jsonpath='{.spec.volumeName}{"\n"}'
```

Lấy tên PV từ output (thay `PV_NAME` bằng giá trị thật), sau đó:

```bash
kubectl get pv PV_NAME \
  -o jsonpath='{.spec.persistentVolumeReclaimPolicy}{"\n"}'
kubectl describe pv PV_NAME
```

**Chỉ khi** chắc chắn volume là lab trống/không cần giữ và đã được phép xóa backend, thực hiện:

```bash
kubectl delete pod volume-lab-pod -n pv-pvc-lab \
  --wait=true

# CẢNH BÁO: nếu PV reclaimPolicy=Delete, thao tác này có thể
# dẫn tới xóa backend volume và dữ liệu lab.
kubectl delete pvc lesson-data -n pv-pvc-lab
```

Nếu PV dùng `Retain`, xóa PVC có thể để lại **PV Released và volume backend còn tồn tại, có chi phí**. Cần làm việc với platform/storage team để thu hồi đúng quy trình — **không tự xóa PV hoặc finalizer để “dọn cho sạch”**.

Sau khi xác nhận không còn resource/dữ liệu cần giữ:

```bash
# Chỉ xóa namespace nếu chính bạn đã tạo riêng và không có dữ liệu khác.
kubectl delete namespace pv-pvc-lab
```

**Không được xóa namespace trước khi kiểm tra PVC/PV reclaim policy.** Xóa namespace sẽ xóa tất cả tài nguyên namespaced bên trong, bao gồm các PVC nếu có, và có thể kích hoạt deletion ngoài dự đoán.

## 16. Troubleshooting: claim Pending, Pod Pending, FailedAttach và FailedMount

### 16.1. Quy trình kiểm tra cơ bản

```bash
kubectl config current-context
kubectl get pvc -n NAMESPACE -o wide
kubectl describe pvc CLAIM_NAME -n NAMESPACE
kubectl get pods -n NAMESPACE -o wide
kubectl describe pod POD_NAME -n NAMESPACE
kubectl get storageclass
kubectl get events -n NAMESPACE \
  --sort-by=.metadata.creationTimestamp
```

Nếu biết PV và có quyền:

```bash
kubectl get pv PV_NAME -o yaml
kubectl describe pv PV_NAME
```

Phân biệt lỗi bằng **giai đoạn**: admission → PVC binding/provision → scheduler → attach → mount → application I/O.

### 16.2. PVC Pending: chưa được bind

| Dấu hiệu | Khả năng | Việc nên làm |
| --- | --- | --- |
| `storageclass.storage.k8s.io ... not found` | PVC tham chiếu StorageClass không tồn tại | Kiểm tra tên SC đã được phê duyệt |
| `no persistent volumes available for this claim` | Không có PV static phù hợp, hoặc dynamic provision không chạy | Kiểm tra class, capacity, access/volume modes, selectors |
| Event `waiting for first consumer` | `WaitForFirstConsumer` chưa có Pod được scheduler xét | Tạo/kiểm tra Pod dùng PVC và ràng buộc node |
| `ProvisioningFailed` | CSI provisioner/backend từ chối hoặc lỗi | Xem quota, topology, driver, backend events theo quyền |
| Cần RWX nhưng class chỉ hỗ trợ RWO | Access mode/backend không tương thích | Chọn lớp/filesystem hỗ trợ RWX hoặc thiết kế lại |
| Yêu cầu 1Ti trên tier không đủ capacity | Backend hết dung lượng/quota | Giảm yêu cầu hợp lý, nâng capacity theo phê duyệt |
| PVC có `selector` nhưng dynamic provisioning không diễn ra | Selector thường dành cho PV có nhãn phù hợp; dynamic provision path không tự đáp ứng tùy trường hợp | Xem binding requirements; bỏ selector nếu không cần |
| PVC thiếu class và không có default | Không có class/provisioner được chọn | Xác định class có sẵn, static PV hoặc chính sách default |
| `storageClassName: ""` | Cố ý không dùng default SC | Xác nhận có PV class rỗng phù hợp |

**Một PVC Pending là trạng thái**, chưa đủ để biết nó lỗi. Event như “waiting for first consumer” là một gợi ý quan trọng rằng **tạo Pod** mới là bước tiếp theo, chứ không phải xóa PVC.

### 16.3. Pod Pending: volume và scheduler

Ví dụ Event:

```text
Warning  FailedScheduling  0/3 nodes are available:
3 node(s) had volume node affinity conflict.
```

Đây là **ví dụ**, câu chữ khác theo phiên bản scheduler và storage driver. Nếu PV bị giới hạn zone A còn Pod node affinity chỉ chọn zone B, không node nào thỏa cả hai. Kiểm tra:

- `PV.spec.nodeAffinity`.
- `SC.volumeBindingMode`, `allowedTopologies` nếu có.
- Pod `nodeSelector`, node affinity, tolerations và CPU/memory requests.
- Node labels/zone thực tế.

Đừng đổi node labels “cho khớp” mà không di chuyển dữ liệu. Topology của storage là **ràng buộc vật lý**, không đơn thuần metadata.

### 16.4. Multi-Attach

Ví dụ:

```text
Warning  FailedAttachVolume  Multi-Attach error for volume ...
```

Thường gặp khi:

- PVC RWO block disk đang gắn với node A, Pod mới đòi mount read-write trên node B.
- Pod cũ chưa dừng/detach xong nhưng rollout đã đưa Pod mới lên node khác.
- Driver/backend áp giới hạn attach phù hợp thiết kế.

Hướng xử lý:

1. Xem Pod nào đang dùng claim và đã được schedule ở node nào.
2. Xem Pod cũ có đang `Terminating`/chờ detach không.
3. Kiểm tra volume attachment events/controller theo quyền.
4. Chờ detach/attach an toàn hoặc sửa rollout/stateful workload design.
5. Nếu cần nhiều node ghi đồng thời, chọn backend/access mode **RWX thật** hoặc kiến trúc dữ liệu khác.

**Không force detach một volume còn đang được writer sử dụng**: có thể gây corruption hoặc mất dữ liệu.

### 16.5. FailedMount hoặc timeout

Một Pod có `spec.nodeName` và PVC Bound nhưng bị `ContainerCreating` với `FailedMount`:

- CSI node plugin không hoạt động trên node.
- Device/volume attach chưa hoàn tất.
- Driver, filesystem, mount options hoặc credential backend lỗi.
- Node không kết nối tới NFS/storage network.
- Dữ liệu/filesystem đã bị hỏng.

Chỉ khi có quyền và runbook phù hợp mới xem CSI node/controller logs, `VolumeAttachment` và backend diagnostics. Không tự restart kubelet, CSI DaemonSet hay xóa finalizers trên production.

### 16.6. Permission denied sau khi mount thành công

Nếu container thấy thư mục `/data` nhưng không ghi được:

```text
sh: can't create /data/file: Permission denied
```

đó có thể là vấn đề **POSIX permissions, UID/GID, `fsGroup`, SELinux/AppArmor, mount read-only hoặc backend ACL**. Nó khác PVC Pending và khác `FailedAttachVolume`.

Kiểm tra:

```bash
kubectl describe pod POD_NAME -n NAMESPACE
kubectl get pod POD_NAME -n NAMESPACE -o yaml
```

Nếu được quyền, kiểm tra owner/mode bên trong container và chính sách của CSI/backend. Hạn chế dùng root container hoặc `chmod 777` làm workaround; có thể làm lộ dữ liệu cho process khác.

### 16.7. PVC Terminating lâu

Một claim `Terminating` có thể vẫn được Pod sử dụng hoặc đang chờ CSI cleanup. Trước khi can thiệp:

1. Tìm Pod sử dụng PVC trong namespace.
2. Xác minh owner/controller còn tạo lại Pod không.
3. Xem PV reclaim policy và finalizers.
4. Kiểm tra CSI/backend, operation lỗi và bảo vệ dữ liệu.
5. Chỉ thực hiện repair metadata khi runbook có quy trình đảm bảo backend state.

Không tự gỡ `kubernetes.io/pvc-protection` hay finalizer của CSI chỉ để object biến mất khỏi `kubectl get`.

## 17. Những ngộ nhận dễ gây mất dữ liệu

| Ngộ nhận | Thực tế | Hệ quả nếu hiểu sai |
| --- | --- | --- |
| “PV và PVC là cùng một object.” | PV cluster-scoped, PVC namespaced và bind 1:1 theo cơ chế thông thường | Sửa/xóa sai đối tượng |
| “StorageClass là một disk được mount.” | SC mô tả lớp/cách provision; PV/backend mới là volume | Sai tư duy cấp phát |
| “PVC dùng `fast-ssd` tức mọi Pod chia sẻ disk.” | PVC khác nhau thường sinh PV/backend riêng | Dữ liệu không xuất hiện như dự đoán |
| “Pod mất thì PVC luôn mất.” | PVC thường độc lập tuổi thọ Pod | Tạo thêm volume thừa hoặc mất công phục hồi |
| “Xóa PVC không xóa disk.” | `Delete` có thể xóa backend | **Mất dữ liệu** |
| “PV có `Retain` thì dữ liệu đã được sao lưu.” | Retain chỉ giữ volume để xử lý riêng | Không có DR/backup |
| “`ReadWriteOnce` chỉ một Pod.” | RWO chủ yếu giới hạn **một node** | Multi-writer không mong muốn hoặc hiểu sai attach |
| “`ReadWriteMany` tự bảo đảm database multi-writer.” | RWX là khả năng mount, không là giao thức concurrency | Corruption dữ liệu |
| “PVC Bound nghĩa là ứng dụng đọc ghi được.” | Bind chưa bảo đảm attach/mount/permissions | Incident bị bỏ sót |
| “PVC Pending là lỗi ngay.” | `WaitForFirstConsumer` có thể cố ý đợi Pod | Xóa/tạo lại không cần thiết |
| “Dùng `spec.nodeName` giúp volume WFFC bind nhanh.” | Bỏ qua scheduler có thể làm binding không chạy | Pod/PVC mắc kẹt |
| “Capacity 100Gi của PV bind 10Gi còn dư 90Gi cho claim khác.” | Không tự chia phần thừa qua binding PVC khác | Overcommit sai |
| “Có `allowVolumeExpansion` thì giảm size được.” | Expansion thường là tăng, shrink không được hỗ trợ trực tiếp | Nguy cơ phá dữ liệu |
| “StorageClass hiện tại `Retain` nghĩa mọi PV cũ Retain.” | Xem policy trên **PV thật** | Xóa nhầm dữ liệu |
| “Đổi label zone giúp disk di chuyển zone.” | Topology storage là ràng buộc thực | Lỗi mount/availability |
| “Xóa PVC rồi apply lại sẽ tự tìm dữ liệu cũ.” | Dynamic claim mới có thể sinh volume **mới, rỗng** | Mất liên kết dữ liệu |
| “`chmod -R 777` sửa mọi lỗi permission.” | Có ACL/SELinux/root_squash/driver rules | Rò rỉ dữ liệu |
| “Namespace đảm bảo dữ liệu volume cô lập tuyệt đối.” | Cần CSI/backend/IAM/encryption/ACL | Đánh giá thiếu threat model |

## 18. Vận hành an toàn: bảo vệ dữ liệu, chi phí và desired state

### 18.1. Không giao vòng đời dữ liệu cho lệnh dọn Pod

Trong GitOps hoặc Helm, một PVC có thể được khai báo cùng ứng dụng, nhưng cách release uninstall/prune xử lý claim phụ thuộc công cụ và cấu hình. Đừng giả định:

- “Helm uninstall luôn giữ PVC”.
- “GitOps prune luôn an toàn”.
- “Xóa StatefulSet luôn xóa toàn bộ PVC”.
- “Đặt `Retain` ở StorageClass hôm nay sẽ sửa mọi PV đã có”.

Hãy kiểm tra **manifests**, `PV.reclaimPolicy`, PVC retention policy nếu dùng StatefulSet, hooks/finalizers của operator và quy trình backup. Với StatefulSet, các chính sách tự động xóa PVC theo scale-down/xóa StatefulSet **phụ thuộc API/version/config**, nên cần review cụ thể trước khi bật.

### 18.2. Phân quyền quản lý PV/SC/CSI

PV/StorageClass là tài nguyên cluster-scoped; người có quyền rộng có thể ảnh hưởng storage của nhiều tenant. Một mô hình trách nhiệm:

- App developer có thể tạo PVC trong namespace theo quota/class đã phê duyệt.
- Platform team quản lý StorageClass, CSI controllers và driver settings.
- Storage owner quản lý PV import/reclaim/resize có rủi ro.
- Security/compliance quản lý encryption, keys, data retention, access review.

Đừng cấp cluster-admin chỉ để một nhóm ứng dụng tạo PVC. Dùng RBAC, ResourceQuota và admission policies phù hợp.

### 18.3. Thực hiện backup/snapshot độc lập

Snapshot (nếu CSI hỗ trợ) có thể hữu ích cho rollback/backup cục bộ, nhưng **snapshot không tự tương đương backup độc lập khỏi failure domain**. Khi đánh giá RPO/RTO cần:

- Cấu hình VolumeSnapshotClass/driver support và quyền phù hợp.
- Tính nhất quán application: flush, quiesce, database-aware backup hoặc freeze theo nhu cầu.
- Lưu bản sao ngoài cùng failure domain/region nếu yêu cầu DR.
- Thử **restore** và xác minh dữ liệu; không chỉ xem snapshot object đã Ready.
- Có chính sách bảo vệ snapshot, encryption, expiration và quyền xóa.

Không thực hiện destructive restore vào PVC production đang có writer chỉ để test.

### 18.4. Theo dõi dung lượng thật

PVC `requests.storage: 10Gi` không có nghĩa filesystem đang sử dụng 10Gi. Metrics cần theo dõi:

- Dung lượng tổng/đã dùng/còn trống của filesystem qua kubelet/CSI metrics nếu có.
- IOPS, throughput, latency, queue depth ở backend.
- Volume attach/mount errors và CSI operation latency.
- PVC Pending lâu, PV Released tồn đọng, reclaim failures.
- Chi phí volume snapshot/disk chưa dùng.
- Data integrity/replication status khi backend hỗ trợ.

Không chờ `DiskPressure` trên node để phát hiện một PVC database đã đầy; local ephemeral storage và persistent volume là những phạm vi khác nhau.

### 18.5. Kế hoạch rollback và thay đổi StorageClass

Đổi StorageClass của một ứng dụng **không tự chuyển dữ liệu của PVC cũ** sang backend khác. Với nhiều field của PVC/StorageClass, cập nhật trực tiếp bị hạn chế hoặc không tự provision lại.

Quy trình migration thường cần:

1. Tạo volume/PVC mới theo class mới.
2. Backup/snapshot/clone hoặc đồng bộ dữ liệu bằng cách phù hợp.
3. Dừng/quiesce writer nếu yêu cầu consistency.
4. Chuyển Pod template/claimName hoặc StatefulSet theo quy trình hỗ trợ.
5. Kiểm chứng ứng dụng, dữ liệu và performance.
6. Có phương án rollback và khoảng thời gian giữ volume cũ an toàn.
7. Chỉ xóa PVC/PV cũ sau khi chủ dữ liệu đã xác nhận.

Không patch tên `storageClassName` trên PVC Bound rồi kỳ vọng backend volume được chuyển loại đĩa tự động.

## 19. Checklist trước khi tạo hoặc xóa PVC

- [ ] Đã xác minh context, namespace, workload owner và dữ liệu có giá trị gì.
- [ ] Đã xác định **PV cluster-scoped**, **PVC namespaced**, **StorageClass cluster-scoped**.
- [ ] Hiểu Pod tham chiếu PVC bằng `claimName`, không tham chiếu PV trực tiếp trong Pod spec thông thường.
- [ ] Đã phân biệt static và dynamic provisioning, biết CSI driver/provisioner thực.
- [ ] StorageClass được phê duyệt và có quota/capacity đủ cho yêu cầu.
- [ ] Đã xác nhận class mặc định nếu dùng; biết `storageClassName: ""` không dùng default.
- [ ] `requests.storage`, accessModes và volumeMode phù hợp backend thật.
- [ ] Không hiểu RWO là độc quyền một Pod; cân nhắc RWOP khi cần và CSI hỗ trợ.
- [ ] Không giả định RWX tự giải quyết synchronization hoặc consistency của ứng dụng.
- [ ] Đã xét `volumeBindingMode` và topology/nodes/zone trước khi tạo Pod.
- [ ] Không dùng `spec.nodeName` để bypass scheduler khi cần `WaitForFirstConsumer`.
- [ ] Đã kiểm tra PVC/PV binding, `PV.spec.claimRef` và `PVC.spec.volumeName`.
- [ ] Đã kiểm tra `PV.spec.persistentVolumeReclaimPolicy` **trên PV thật**, không chỉ trên StorageClass.
- [ ] Đã có backup/snapshot/restore test nếu dữ liệu quan trọng.
- [ ] Không force-delete Pod đang dùng volume hoặc xóa finalizers nếu chưa xác định trạng thái attach/detach.
- [ ] Đã kiểm tra ứng dụng có quyền mount/đọc/ghi theo UID/GID/ACL; không dùng quyền root vô cớ.
- [ ] Nếu có nhiều replica, đã kiểm tra attach limits, multi-node access và mô hình StatefulSet/Deployment.
- [ ] Nếu mở rộng, đã xác nhận `allowVolumeExpansion` và CSI support, theo dõi cả controller resize và filesystem resize.
- [ ] Nếu cần đổi class/volume, đã lập kế hoạch **migration dữ liệu**, không chỉ đổi tên SC.
- [ ] Đã có monitoring capacity/latency, VolumeAttachment/CSI failures và chi phí volume mồ côi.
- [ ] Mọi thay đổi được đồng bộ vào GitOps/Helm/Operator và có phương án rollback an toàn.
- [ ] Lệnh cleanup chỉ áp vào resource lab/thực sự được phép, không xóa PVC production.

## 20. Câu hỏi tự kiểm tra

1. Trong chuỗi Pod → PVC → PV → storage backend, đối tượng nào thuộc namespace và đối tượng nào cấp cluster?
2. StorageClass có phải là một volume vật lý mà Pod mount trực tiếp không?
3. Static provisioning khác dynamic provisioning ở bước nào?
4. Nếu PVC yêu cầu 5Gi và bind PV 20Gi, có thể dùng phần dư 15Gi để bind một PVC thứ hai tự động không?
5. `storageClassName: ""` khác trường không khai báo `storageClassName` thế nào?
6. Vì sao một PVC `Pending` có thể là trạng thái bình thường khi StorageClass dùng `WaitForFirstConsumer`?
7. Tại sao đặt `spec.nodeName` trực tiếp có thể làm rối deferred binding?
8. Những yếu tố nào được đối chiếu khi PVC bind PV?
9. `ReadWriteOnce` là giới hạn theo node hay theo Pod?
10. Khi nào cân nhắc `ReadWriteOncePod`? Có điều kiện CSI gì?
11. Vì sao `ReadWriteMany` không bảo đảm database có thể có nhiều writer?
12. `volumeMode: Filesystem` khác `volumeMode: Block` ở cách Pod dùng volume thế nào?
13. PVC ở namespace `frontend` có thể mount trực tiếp bởi Pod ở namespace `payments` bằng `claimName` không?
14. Vì sao Pod bị xóa và tạo lại có thể vẫn thấy dữ liệu trong PVC?
15. Tác động có thể xảy ra khi xóa PVC mà PV có `persistentVolumeReclaimPolicy: Delete`?
16. Với `Retain`, PV Released có phải đã được xóa sạch dữ liệu không?
17. Vì sao phải xem reclaim policy trên PV thực thay vì chỉ SC hiện tại?
18. Một PVC `Bound` có chứng minh Pod đã attach/mount thành công không?
19. Điều gì thường gây lỗi `Multi-Attach` với RWO block volume?
20. Tại sao không force-detach volume còn writer đang hoạt động?
21. `allowVolumeExpansion: true` có nghĩa luôn có thể giảm kích thước PVC không?
22. Khi một PV chỉ dùng được ở zone A nhưng Pod phải chạy zone B, nên xử lý ra sao?
23. Vì sao StorageClass có cùng tên ở hai cluster không chắc có cùng hiệu năng hoặc reclaim behavior?
24. CSI driver đóng vai trò gì trong provisioning, attach và mount?
25. Vì sao một filesystem report `Permission denied` không nhất thiết là lỗi binding?
26. Nếu PVC `Terminating` lâu, vì sao không nên tự xóa finalizers?
27. Snapshot có luôn là backup đầy đủ ngoài failure domain không?
28. Vì sao không đổi tên `storageClassName` trên PVC Bound để chuyển dữ liệu sang disk tier mới?
29. Lab tạo lại Pod đã chứng minh điều gì và chưa chứng minh điều gì về disaster recovery?
30. Trước khi chạy `kubectl delete namespace` với namespace có PVC, bước kiểm tra an toàn quan trọng nhất là gì?

**Gợi ý trả lời:** (1) PVC/Pod namespaced, PV/StorageClass cluster-scoped; (2) không; (3) PV/backend cấp trước hay do provisioner cấp theo PVC; (4) không; (5) rỗng tường minh tránh default, field thiếu có thể nhận default; (6) đợi Pod/scheduler chọn topology; (7) bypass scheduler nên binding không được kích hoạt đúng; (8) capacity, mode, access modes, class, selector/binding/topology; (9) một node, không mặc nhiên một Pod; (10) khi cần giới hạn một Pod và driver CSI hỗ trợ; (11) filesystem concurrency khác giao thức database; (12) mount folder so với thiết bị raw block; (13) không; (14) PVC/PV độc lập tuổi thọ Pod; (15) có thể xóa backend và dữ liệu; (16) không; (17) SC chỉ đặt mặc định ban đầu cho PV động; (18) không; (19) volume còn attach node cũ, Pod cần node khác; (20) nguy cơ corruption; (21) không; (22) sửa topology hợp lệ hoặc migrate storage an toàn; (23) khác provisioner/parameters; (24) tích hợp backend với Kubernetes; (25) có thể là quyền filesystem/ACL; (26) có thể đang bảo vệ data/cleanup backend; (27) không; (28) cần migration/clone/backup; (29) dữ liệu sống qua thay Pod, chưa xác minh DR; (30) kiểm tra PVC hiện có và reclaim policy của PV cùng owner/backup.

## Tổng kết

**PersistentVolume, PersistentVolumeClaim và StorageClass là ba lớp có trách nhiệm khác nhau.** PV đại diện cho lưu trữ ở phạm vi cluster; PVC là yêu cầu namespaced của ứng dụng và thường bind **một-một** với PV; StorageClass mô tả lớp lưu trữ và cách provision volume, thường qua CSI. Pod sử dụng lưu trữ bằng cách mount **PVC cùng namespace**, không cần biết chính xác backend volume ID.

Với **static provisioning**, PV/backend có trước; với **dynamic provisioning**, PVC kích hoạt provisioner tạo volume khi đủ điều kiện. Cả hai đều phụ thuộc access modes, dung lượng, volume mode, class, topology và chính sách bind. `WaitForFirstConsumer` giúp phối hợp storage topology với scheduler; `PVC Bound` vẫn chưa chứng minh Pod mount/read/write được.

Về vận hành, điều quan trọng nhất là **không đánh đồng vòng đời Pod với vòng đời dữ liệu**. Xóa Pod thường không xóa PVC, nhưng **xóa PVC với PV có reclaim policy `Delete` có thể xóa luôn dữ liệu backend**. `Retain` giữ dữ liệu để quản trị thủ công nhưng không phải backup. Hãy đọc PVC/PV/StorageClass thực tế, kiểm tra CSI/scheduler/Events, thử restore, giám sát capacity và áp dụng quy trình cleanup có phê duyệt để đạt lưu trữ bền vững **đúng nghĩa và an toàn**.
