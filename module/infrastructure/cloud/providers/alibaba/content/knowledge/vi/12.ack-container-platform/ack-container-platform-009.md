# CSI driver và sử dụng cloud disk hoặc NAS trong Alibaba Cloud ACK

## 1. Bối cảnh: Pod bị tạo lại thì dữ liệu ở đâu?

Đội vận hành ứng dụng Orders trên **Alibaba Cloud Container Service for Kubernetes (ACK)**. Một Pod ghi file hóa đơn vào thư mục `/data`. Khi node được nâng cấp, Pod bị xóa rồi tạo lại trên node khác; toàn bộ file viết trong lớp filesystem tạm của container không còn. Ở một dịch vụ khác, hai replica API cần cùng đọc và cập nhật thư mục báo cáo, nhưng từng Pod có filesystem riêng nên không nhìn thấy dữ liệu của nhau.

Đây là hai bài toán khác nhau:

- **Dữ liệu bền vững dành cho một workload/stateful replica**: ưu tiên **Alibaba Cloud disk (ESSD/cloud disk)** thông qua CSI, thường với quyền `ReadWriteOnce`, gắn vào node tương thích trong cùng Availability Zone (AZ).
- **Thư mục tệp chia sẻ cho nhiều Pod**: cân nhắc **File Storage NAS** thông qua CSI, với `ReadWriteMany`, giao thức NFS và mount target trong mạng VPC phù hợp.

Trong chương **Nền tảng container ACK** thuộc module **CLOUD_PROVIDERS_ALIBABA**, bài này nối kiến thức Kubernetes với các thành phần Alibaba Cloud như ECS, VPC/vSwitch, cloud disk, NAS, OSS, RAM, mã hóa, giám sát, sao lưu và quản trị chi phí. Trọng tâm là **triển khai và vận hành PersistentVolume bằng Container Storage Interface (CSI)**, không chỉ chạy một lệnh mount trên node.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Diễn giải mối quan hệ `StorageClass → PersistentVolumeClaim (PVC) → PersistentVolume (PV) → CSI driver → dịch vụ lưu trữ`.
2. Phân biệt `csi-plugin` và `csi-provisioner` trên ACK, kiểm tra và nâng cấp theo đúng thứ tự phụ thuộc.
3. Chọn cloud disk hoặc NAS dựa vào kiểu dữ liệu, `ReadWriteOnce/ReadWriteMany`, tính bền vững, AZ và profile I/O.
4. Tạo StorageClass/PVC và mount cloud disk vào Pod; hiểu `WaitForFirstConsumer`, node affinity và giới hạn AZ.
5. Kết nối NAS đã có qua mount target, dùng PV tĩnh hoặc StorageClass NAS động với `subpath/sharepath`.
6. Quản lý quyền truy cập, mã hóa, reclaim policy, mở rộng dung lượng, snapshot/backup và khôi phục.
7. Chẩn đoán Pod `Pending`, PVC `Pending`, `FailedAttachVolume`, `FailedMount`, lỗi NFS và quyền filesystem.
8. Thực hành kiểm tra dữ liệu tồn tại sau khi thay Pod và chia sẻ tệp giữa hai Pod.

## 2. CSI giải quyết điều gì trong Kubernetes?

Filesystem của container thường không phải nơi lưu trạng thái quan trọng lâu dài. Một Pod có thể bị xóa, được điều phối lại, bị thay bởi phiên bản Deployment mới hoặc chạy trên node khác. Kubernetes cung cấp **Volume**, **PV**, **PVC** và **StorageClass** để tách vòng đời dữ liệu khỏi vòng đời container.

```mermaid
flowchart TD
    APP["Pod / Deployment / StatefulSet"] --> PVC["PersistentVolumeClaim<br/>nhu cầu: size, access mode, class"]
    PVC --> SC["StorageClass<br/>driver, tham số, reclaim, binding"]
    SC --> CSI["CSI provisioner/controller"]
    CSI --> PV["PersistentVolume<br/>volumeHandle + topology"]
    PV --> BACKEND["Alibaba Cloud disk hoặc NAS"]
    CSI --> NODE["csi-plugin tại node"]
    NODE --> APP
```

**Cách đọc:** nhà phát triển khai báo PVC, không nhất thiết phải tạo một disk thủ công. Nếu PVC dùng StorageClass cho phép cấp phát động, bộ điều khiển CSI tạo tài nguyên lưu trữ và PV tương ứng. Khi Pod được đặt lên node, CSI node plugin thực hiện các bước attach/stage/publish/mount cần thiết. PV/PVC có vòng đời riêng; xóa Pod **không đồng nghĩa** xóa dữ liệu.

| Thành phần | Vai trò | Có thể thấy bằng |
| --- | --- | --- |
| `StorageClass` | Mẫu cấp phát volume: CSI provisioner, loại disk, reclaim policy, binding mode | `kubectl get sc` |
| `PersistentVolumeClaim` (PVC) | Yêu cầu dung lượng, access mode và class trong namespace | `kubectl get pvc -A` |
| `PersistentVolume` (PV) | Tài nguyên lưu trữ được cấp phát hoặc đăng ký trước; gắn CSI volumeHandle | `kubectl get pv` |
| `Pod.spec.volumes` | Tham chiếu PVC | `kubectl describe pod` |
| `volumeMounts` | Đường dẫn container nhìn thấy volume | `kubectl exec ... -- df -h` |
| CSI controller/provisioner | Tạo, xóa, resize, snapshot và quản lý tập volume theo khả năng driver | ACK Add-ons, events/logs |
| CSI node plugin | Gắn/mount/unmount volume trên node | ACK Add-ons, DaemonSet và events/logs |
| Dịch vụ lưu trữ thật | Cloud disk của ECS hoặc NAS file system/mount target | ECS/NAS Console |

### 2.1. Static provisioning và dynamic provisioning

**Static provisioning:** người quản trị tạo sẵn cloud disk/NAS và định nghĩa PV tham chiếu tài nguyên đó; developer tạo PVC để bind. Hợp với dữ liệu đã tồn tại, cần kiểm soát storage ID hoặc migration.

**Dynamic provisioning:** developer tạo PVC với `storageClassName`; CSI provisioner cấp phát volume/PV theo StorageClass. Hợp với StatefulSet có nhiều replica, môi trường tạo/xóa thường xuyên và hạ tầng tự động hóa.

Hai loại provisioning có thể cùng tồn tại trong một ACK cluster. **Đừng nhầm** mount path trong Pod (như `/data`) với đích NAS mount target hoặc device của cloud disk; chúng nằm ở những lớp khác nhau.

### 2.2. PV không phải dữ liệu nghiệp vụ

PV là đối tượng Kubernetes mô tả storage. Xóa PV/PVC không nhất thiết xóa dữ liệu, nhưng **có thể xóa cả backend storage** nếu reclaim policy và driver yêu cầu. Ngược lại, giữ PV `Retain` cũng **không phải một bản backup** nếu cùng cloud disk bị lỗi logic, ghi đè hoặc bị xóa thủ công.

## 3. Các thành phần CSI trên ACK: kiểm tra trước khi tạo volume

Theo tài liệu ACK cập nhật tháng 9/2026, cụm ACK managed mặc định cài các add-on CSI sau:

- **`csi-plugin`**: chạy trên worker node (thông thường bằng DaemonSet) và thực hiện thao tác filesystem/node như mount/unmount, format khi phù hợp.
- **`csi-provisioner`**: thành phần controller để cấp phát động, resize, delete và snapshot; triển khai dưới dạng Deployment khi ở chế độ unmanaged.
- **`storage-operator`**: quản trị vòng đời các thành phần storage, có thứ tự phụ thuộc khi upgrade.

**Điểm quan trọng:** Cụm ACK mới có thể dùng chế độ **managed `csi-provisioner`**, do ACK quản lý, vì vậy không thấy Pod provisioner trong `kube-system` là **không đủ để kết luận add-on bị thiếu**. Nguồn kiểm tra chính là ACK Console → **Clusters → chọn cluster → Components and Add-ons → Volumes** và các thông tin trạng thái/version.

Các lệnh chỉ đọc hữu ích trên cluster được cấp quyền:

```bash
kubectl get storageclass
kubectl get csidriver
kubectl get pv
kubectl get pvc -A
kubectl get daemonset -n kube-system
kubectl get events -A --sort-by=.lastTimestamp
```

Không dùng lệnh `kubectl delete daemonset csi-plugin` để “reset” storage trong Production. Một thành phần mount đang bị tắt có thể ảnh hưởng nhiều ứng dụng cùng lúc.

### 3.1. Thứ tự nâng cấp CSI

Theo tài liệu quản lý add-on: **`storage-operator → csi-provisioner → csi-plugin`**. Trước khi nâng cấp, kiểm tra Kubernetes version, changelog plugin/provisioner, môi trường đã chuyển từ FlexVolume hay chưa, tính tương thích các PV hiện hữu và lịch bảo trì.

ACK còn lưu ý CSI plugin cần đọc **ECS instance metadata** để xác định Region/AZ/node. Nếu khóa metadata service quá chặt mà không dùng phương án hardened được hỗ trợ, CSI có thể lỗi dù Pod ứng dụng không bị chặn mạng thông thường. Đừng sửa bằng cách mở rộng toàn bộ quyền RAM; kiểm tra hướng dẫn đúng version của add-on.

### 3.2. FlexVolume và thông tin tài liệu cũ

Alibaba Cloud từng sử dụng **FlexVolume**. Các ví dụ có `alicloud/disk`, `alicloud/nas` hoặc `flexVolume:` có thể áp dụng cho cluster cũ; với ACK hiện hành, ưu tiên **CSI**:

```text
Cloud disk CSI: diskplugin.csi.alibabacloud.com
NAS CSI:        nasplugin.csi.alibabacloud.com
OSS CSI:        ossplugin.csi.alibabacloud.com (ngoài phạm vi bài)
```

Việc chuyển từ FlexVolume sang CSI phải tuân theo thủ tục migration và tương thích release; **không đổi bằng cách sửa tên `provisioner` trên StorageClass cũ** khi đang có dữ liệu Production.

## 4. Chọn cloud disk hay NAS: tiêu chí quyết định

| Tiêu chí | Cloud disk (ESSD/ESSD AutoPL...) | File Storage NAS |
| --- | --- | --- |
| Kiểu truy cập | Block device, filesystem trên disk | File share qua NFS |
| Trường hợp chính | Stateful replica cần I/O ổn định: DB, middleware, queue partition | Nhiều Pod cần cùng thư mục: file upload, shared assets, dataset |
| CSI provisioner | `diskplugin.csi.alibabacloud.com` | `nasplugin.csi.alibabacloud.com` |
| Access mode thông dụng | `ReadWriteOnce` (RWO) | `ReadWriteMany` (RWX) |
| AZ | Thường chỉ gắn tới node cùng AZ với disk | NAS dùng chung qua nhiều node/AZ trong phạm vi Region/VPC hỗ trợ |
| Dữ liệu mỗi replica | Thường mỗi replica có disk/PVC riêng | Có thể một PVC chia sẻ giữa nhiều Pod |
| Storage performance | Theo loại ESSD, PL/IOPS/throughput và instance | Theo NAS tier, network, metadata và client concurrency |
| Provisioning | Static hoặc dynamic | Static; dynamic `subpath/sharepath/filesystem` theo CSI version |
| Bảo vệ dữ liệu | Snapshot cloud disk, backup ứng dụng/DB | NAS recycle bin/backup, snapshot theo loại dịch vụ |
| Mạng đến backend | Disk attach đến node ECS | NAS mount target, VPC, NFS permission group, route |
| Reclaim | Xóa PVC có thể xóa cloud disk nếu `Delete` | Tùy StorageClass, `archiveOnDelete`, cách provision NAS |

**OSS không phải một thay thế trực tiếp cho hai loại trên.** Nếu ứng dụng thao tác object qua API, OSS phù hợp ảnh, video, document và dữ liệu lưu trữ lâu dài; mount OSS qua CSI/FUSE có semantics khác filesystem POSIX và cần cân nhắc riêng. `emptyDir` hoặc `hostPath` không thay cloud disk/NAS khi Pod/node bị thay.

### 4.1. Hai tình huống minh họa

**Orders database nội bộ:** một Pod PostgreSQL cần volume riêng, IOPS và latency có thể đo, không muốn hai Pod mount chung cùng volume dữ liệu. Chọn cloud disk `ReadWriteOnce` nếu engine/kiến trúc được thiết kế phù hợp; Production vẫn cần replication/backup. Thông thường doanh nghiệp có thể chọn RDS thay vì tự vận hành PostgreSQL trong ACK.

**Orders API upload hóa đơn:** hai hoặc nhiều Pods trên node khác nhau phải cùng đọc và ghi `/srv/invoices`. Chọn General-purpose NAS NFS + `ReadWriteMany`, nhưng phải thiết kế tên file duy nhất, permission và kiểm soát concurrent writes. Nếu đối tượng là PDF/ảnh thuần, cân nhắc gọi OSS SDK.

## 5. Hiểu đúng RWO, RWX và phạm vi AZ

Kubernetes định nghĩa access mode như sau:

| Mode | Viết tắt | Ý nghĩa chính | Ví dụ |
| --- | --- | --- | --- |
| `ReadWriteOnce` | RWO | Volume được mount read-write từ **một node** tại một thời điểm | Cloud disk |
| `ReadOnlyMany` | ROX | Có thể mount read-only từ nhiều node | Một số nguồn dữ liệu phù hợp |
| `ReadWriteMany` | RWX | Có thể mount read-write từ nhiều node | NAS NFS |
| `ReadWriteOncePod` | RWOP | Chỉ một Pod sử dụng volume nếu driver/cluster hỗ trợ | Workload cần single-Pod writer |

**RWO là giới hạn theo node, không đồng nghĩa tuyệt đối một Pod duy nhất.** Một số trường hợp nhiều Pods trên cùng node vẫn có thể cùng mount volume RWO; không dựa vào RWO như cơ chế lock nghiệp vụ. Nếu muốn một writer duy nhất, chọn kiến trúc StatefulSet/leader election/database locking hoặc RWOP khi thực sự được CSI driver hỗ trợ.

### 5.1. Cloud disk gắn với AZ nào?

Phần lớn Alibaba Cloud disk là tài nguyên **zonal**; disk ở AZ A không được attach vào ECS node ở AZ B. Tài liệu ACK năm 2026 lưu ý ngoại lệ **ESSD zone-redundant cloud disk** nếu Region, disk type và tính năng cluster phù hợp. Không áp dụng ngoại lệ này cho mọi ESSD.

```text
AZ A:
  Pod orders-db-0 -> PVC -> PV -> Cloud disk ở AZ A

AZ B:
  Pod orders-db-1 -> PVC -> PV -> Cloud disk riêng ở AZ B

Pod orders-db-0 bị schedule sang AZ B
  -> cloud disk AZ A thông thường KHÔNG attach được
  -> cần node AZ A hoặc chiến lược DR/migration đúng loại disk
```

Đặt hai replica StatefulSet ở hai AZ **không sao chép dữ liệu giữa hai disk**. Tính nhất quán/replication do database, ứng dụng hoặc dịch vụ backup đảm nhiệm.

### 5.2. NAS chia sẻ qua AZ khác nhau

General-purpose NAS có thể phục vụ client ở nhiều AZ trong cùng Region và network phù hợp. Nó không tự xử lý concurrency an toàn khi hai ứng dụng sửa cùng file; lựa chọn NFSv3/v4.0 và ứng dụng phải có chiến lược locking, atomic rename, retry và kiểm thử. Với Extreme NAS, đặt compute cùng AZ NAS theo hướng dẫn hiệu năng.

**Kết luận:** Cloud disk thường mang tính **volume riêng theo AZ**, NAS mang tính **file share qua mạng**; lựa chọn dựa trên semantics và failure domain, không chỉ so sánh giá GiB.

## 6. Chuẩn bị trước khi triển khai StorageClass

### 6.1. VPC, vSwitch, AZ và capacity

Giả sử một ACK managed Pro cluster trong Region có hai AZ:

```text
VPC orders-prod:      10.42.0.0/16
Node vSwitch AZ A:    10.42.0.0/24
Node vSwitch AZ B:    10.42.1.0/24
Pod/ENI IP pool:      theo CNI (Terway/Flannel) đang dùng
NAS mount target:     endpoint NFS trong cùng VPC
Disk resource:        cloud disk được tạo đúng AZ node
Cloud credentials:    RAM role đã cấu hình theo ACK CSI
```

**Kiểm tra đầu vào:** đủ IP/ENI cho node/Pod; Region/AZ hỗ trợ loại cloud disk yêu cầu; quota số disk/node; RAM Role cho CSI; NAS file system/mount target **Available** và permission group cho phép nguồn NFS; cluster/add-on CSI đúng version.

### 6.2. StorageClass có thể có sẵn

ACK thường cung cấp StorageClass mặc định, ví dụ:

- `alicloud-disk-topology-alltype` – tự chọn loại disk phù hợp, dùng `WaitForFirstConsumer` và được Alibaba Cloud khuyến nghị cho đa AZ.
- `alicloud-disk-essd` – ESSD, mặc định PL1 theo tài liệu hiện hành.
- `alicloud-disk-ssd` hoặc `alicloud-disk-efficiency` – khi Region/type và instance hỗ trợ.

Dùng `kubectl get sc` và `kubectl describe sc <ten-sc>` để xem **cluster thật**; không giả định mọi cluster đều có các tên giống hệt ví dụ. Không sửa StorageClass mặc định do ACK quản lý chỉ để đổi `Delete` sang `Retain`; nên tạo một StorageClass **tên mới** có chính sách của ứng dụng.

### 6.3. Kiểm tra quyền và quyền vận hành

Role điều phối CSI cần quyền cloud disk/NAS phù hợp. Developer Kubernetes cần quyền tạo PVC trong namespace nhưng **không nhất thiết có quyền tạo/xóa disk trực tiếp qua ECS API**. Phân quyền RAM điều khiển dịch vụ cloud và Kubernetes RBAC điều khiển đối tượng cluster. Nếu dùng role KMS/encrypted disk, cần thêm quyền sử dụng khóa theo thiết kế.

## 7. Thực hành cloud disk: StorageClass với WaitForFirstConsumer

Ví dụ dưới đây minh họa một **ESSD** với filesystem `ext4` và reclaim policy bảo toàn backend. Cấu hình chỉ sử dụng trong **cluster lab được phép** và phải đối chiếu quota/loại disk ở AZ trước khi chạy.

```yaml
# disk-sc.yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: orders-essd-retain
provisioner: diskplugin.csi.alibabacloud.com
parameters:
  type: cloud_essd
  fstype: ext4
  performanceLevel: PL1
reclaimPolicy: Retain
allowVolumeExpansion: true
volumeBindingMode: WaitForFirstConsumer
```

**Giải thích:**

- `provisioner`: ACK Disk CSI driver sẽ tạo PV/cloud disk.
- `type: cloud_essd`: chọn ESSD; việc hỗ trợ loại này phụ thuộc AZ/instance family.
- `performanceLevel: PL1`: ví dụ hiệu năng; phải kiểm tra kích thước và hiệu năng tối thiểu của ESSD.
- `reclaimPolicy: Retain`: sau khi PVC bị xóa, disk còn tồn tại để operator quyết định xử lý.
- `allowVolumeExpansion: true`: cho phép mở rộng PVC nếu cluster/CSI/disk đáp ứng điều kiện.
- `WaitForFirstConsumer`: trì hoãn tạo disk cho đến khi scheduler xác định node/AZ của Pod sử dụng PVC.

**Tại sao không `Immediate`?** Với `Immediate`, disk có thể được cấp phát ở AZ A trước khi Pod được đặt lên node. Nếu Pod chỉ có node phù hợp ở AZ B thì PVC đã `Bound` vẫn có thể khiến Pod `Pending` do volume node affinity. `WaitForFirstConsumer` phối hợp CSI và scheduler để tránh lỗi loại này.

### 7.1. PVC yêu cầu cloud disk

```yaml
# disk-pvc.yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: orders-disk-pvc
  namespace: orders-lab
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: orders-essd-retain
  resources:
    requests:
      storage: 20Gi
```

Tài liệu ACK nêu ESSD PL1 mặc định có **dung lượng tối thiểu 20 GiB** cho các class ví dụ. Hãy xác minh giới hạn theo type/PL và billing thực tế; không dùng PVC 1Gi rồi mặc định driver sẽ tạo disk 1Gi ở mọi loại.

Tạo namespace và các tài nguyên:

```bash
kubectl create namespace orders-lab
kubectl apply -f disk-sc.yaml
kubectl apply -f disk-pvc.yaml
kubectl get pvc -n orders-lab
kubectl get sc orders-essd-retain
```

**Hiện tượng bình thường:** nếu StorageClass là `WaitForFirstConsumer`, PVC có thể vẫn `Pending` đến khi Pod đầu tiên sử dụng nó được scheduler đặt vào node. **Đừng vội sửa StorageClass hoặc xóa PVC** chỉ vì thấy Pending ngay sau lệnh apply; hãy đọc events.

### 7.2. Pod đọc/ghi dữ liệu trên disk

```yaml
# disk-pod.yaml - ví dụ Pod thử nghiệm, không phải database Production
apiVersion: v1
kind: Pod
metadata:
  name: orders-disk-check
  namespace: orders-lab
spec:
  restartPolicy: Always
  containers:
    - name: writer
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          while true; do
            date >> /data/heartbeat.txt
            sleep 15
          done
      volumeMounts:
        - name: data
          mountPath: /data
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: orders-disk-pvc
```

Lệnh triển khai:

```bash
kubectl apply -f disk-pod.yaml
kubectl get pods -n orders-lab -o wide
kubectl get pvc -n orders-lab
kubectl get pv
kubectl describe pvc orders-disk-pvc -n orders-lab
kubectl exec -n orders-lab orders-disk-check -- cat /data/heartbeat.txt
```

Khi Pod `Running`, disk được gắn/mount vào node ở AZ đã chọn. Để kiểm tra tính bền vững, trong **lab** có thể xóa Pod rồi tạo lại Pod từ cùng manifest và PVC; dữ liệu trên volume phải tiếp tục tồn tại nếu disk/claim không bị xóa. Nếu scheduler chọn node ở AZ khác với disk hiện có, Pod có thể cần chờ node đúng AZ; đây là giới hạn topology, không phải dữ liệu tự động chuyển vùng.

**Cẩn trọng:** đây là Pod thử nghiệm ghi liên tục. Khi ứng dụng thật dùng cloud disk, cần graceful shutdown và đồng bộ dữ liệu; không xóa node/volume đang chứa database Production như một phép kiểm thử.

## 8. StatefulSet: mỗi replica thường có PVC và cloud disk riêng

Đối với database, queue hoặc Stateful workload, **StatefulSet `volumeClaimTemplates`** tạo PVC riêng cho từng replica. Ví dụ:

```yaml
# Phần trích dẫn từ StatefulSet, không phải manifest đầy đủ
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: orders-stateful
  namespace: orders-lab
spec:
  serviceName: orders-stateful-headless
  replicas: 2
  selector:
    matchLabels:
      app: orders-stateful
  template:
    metadata:
      labels:
        app: orders-stateful
    spec:
      containers:
        - name: app
          image: registry.example.invalid/orders/stateful:v1
          volumeMounts:
            - name: data
              mountPath: /data
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes: [ReadWriteOnce]
        storageClassName: orders-essd-retain
        resources:
          requests:
            storage: 20Gi
```

Tên PVC được sinh có dạng `data-orders-stateful-0`, `data-orders-stateful-1`; mỗi claim có PV/disk riêng. Ví dụ dùng image `.invalid` để **không bị nhầm là triển khai chạy được ngay**; muốn chạy thật phải tạo Service phù hợp, image và entrypoint thật, cấu hình app/data replication.

**Hai disk riêng không tự đồng bộ.** Nếu đây là PostgreSQL replicas, phải cấu hình streaming replication hoặc cơ chế do DB hỗ trợ. Nếu một Pod bị chuyển sang AZ không phù hợp, PVC vẫn gắn theo topology disk; cần scheduling rules, capacity trong AZ và kế hoạch failover dữ liệu.

## 9. Cloud disk và xử lý AZ khi thay Pod hoặc node

### 9.1. Điều gì xảy ra khi node lỗi?

**Cùng AZ:** nếu node A lỗi, cloud disk thường có thể được detach khỏi node hỏng rồi attach sang node B trong **cùng AZ** theo cơ chế được hỗ trợ. Quá trình này có thể mất thời gian do fencing, detach/attach, mount và kiểm tra filesystem.

**Khác AZ:** nếu disk là loại zonal thông thường ở AZ A và scheduler muốn đặt Pod ở AZ B, attach sẽ không thành công. Thêm node ở AZ B **không biến** disk AZ A thành multi-AZ. Để xử lý mất cả AZ, cần replica dữ liệu trên AZ khác, backup/restore hoặc zone-redundant disk **nếu sản phẩm và trường hợp sử dụng thực sự hỗ trợ**.

### 9.2. Dùng `volumeBindingMode` đúng

| Tình huống | `Immediate` | `WaitForFirstConsumer` |
| --- | --- | --- |
| Cluster chỉ một AZ, node cùng AZ | Có thể phù hợp | Cũng dùng được |
| Cluster nhiều AZ | Có nguy cơ disk/provisioning ở AZ khác Pod | **Khuyến nghị** để phù hợp Pod topology |
| PVC chưa có Pod sử dụng | Có thể tạo PV sớm | `Pending` là bình thường |
| Pod có nodeAffinity/selector theo AZ | Phải khớp AZ disk đã tạo | Provisioner chọn AZ theo scheduling |
| PVC/PV đã gắn với disk cũ | Không tự di chuyển disk | Không thay topology sau khi disk đã tạo |

Với nhiều AZ, nên khai báo StorageClass topology phù hợp và kiểm tra node labels bằng `kubectl get nodes -L topology.kubernetes.io/zone`. **Không dùng `spec.nodeName` trực tiếp để ép Pod trên một node với PVC WaitForFirstConsumer**: cách này có thể bỏ qua một phần scheduler và khiến PVC vẫn Pending. Ưu tiên `nodeSelector`, `nodeAffinity` hoặc topology spread constraints.

### 9.3. Limits/quota

Số disk attach được còn phụ thuộc ECS instance type, node, disk family, quota ECS và giới hạn CSI. Trong lúc scale StatefulSet, lỗi attach có thể do hết slot disk của node dù AZ còn storage. Đo số volume/node, dung lượng, IOPS, startup time và dự phòng tài nguyên.

## 10. Mở rộng cloud disk và sao lưu snapshot

### 10.1. Online expansion

Theo tài liệu ACK cập nhật 16/07/2026, cloud disk CSI có thể **mở rộng online** bằng cách tăng yêu cầu dung lượng trong PVC nếu:

- Kubernetes cluster đạt version hỗ trợ (tài liệu nêu 1.16+).
- StorageClass có `allowVolumeExpansion: true`.
- Backend disk loại có thể resize online; basic disk không được hỗ trợ.
- Pod sử dụng disk đang `Running` và driver/filesystem hỗ trợ thao tác resize.
- Operator đã tạo **snapshot/backup trước khi resize**.

Ví dụ trong lab, nâng PVC từ 20Gi lên 40Gi:

```bash
# Chỉ thực hiện khi đã xác nhận snapshot/backup và hỗ trợ resize.
kubectl patch pvc orders-disk-pvc -n orders-lab \
  --type merge -p '{"spec":{"resources":{"requests":{"storage":"40Gi"}}}}'
kubectl get pvc orders-disk-pvc -n orders-lab
kubectl describe pvc orders-disk-pvc -n orders-lab
kubectl exec -n orders-lab orders-disk-check -- df -h /data
```

**Mở rộng không đồng nghĩa thu nhỏ.** Kubernetes PVC không có quy trình shrink phổ thông tương ứng; nếu muốn giảm disk size/chi phí, thường phải copy dữ liệu sang volume mới theo cách có kiểm soát rồi thay workload. Với `StorageClass` hiện có không bật expansion, không tự sửa StorageClass do ACK quản lý; tạo class mới và lập phương án migration phù hợp.

### 10.2. Snapshot của disk volume

ACK hỗ trợ cơ chế Kubernetes `VolumeSnapshot`, `VolumeSnapshotClass` và `VolumeSnapshotContent` qua driver CSI khi tính năng và CRD đã được cài. Snapshot được lưu dựa trên ECS snapshot và **phát sinh phí lưu trữ snapshot**. Có thể dùng `dataSource` của PVC để tạo volume mới từ snapshot theo điều kiện hỗ trợ.

```text
PVC của app -> PV -> Cloud disk
                     |
                VolumeSnapshot
                     |
             ECS disk snapshot
                     |
           PVC mới từ dataSource
                     |
               Pod kiểm thử restore
```

Không cần xóa PVC hiện tại để thử snapshot restore. Tạo **PVC mới và Pod mới trong lab**, kiểm tra checksum/dữ liệu rồi mới lên kế hoạch chuyển ứng dụng. Với database đang ghi liên tục, snapshot ở mức disk có thể cần **quiesce/backup ứng dụng** để đảm bảo nhất quán; không tự cho rằng mọi snapshot là transaction-consistent.

**Chú ý:** loại `VolumeSnapshotClass` do ACK Backup Center quản lý không nên bị sửa/xóa tùy tiện; Kubernetes snapshot CRD/controller và CSI version cần được kiểm tra trước khi tạo manifest.

## 11. NAS: file system và mount target phải tồn tại trước

Khác với cloud disk thông thường được tạo cho từng PVC, cách phổ biến để dùng NAS là:

1. Tạo **General-purpose NAS file system** bằng NAS Console/API.
2. Chọn giao thức **NFS** khi tạo file system để dùng cùng ACK NAS CSI.
3. Tạo hoặc dùng **mount target** ở **cùng VPC** với ACK cluster theo hướng dẫn.
4. Gắn **permission group** cho mount target để cho phép nguồn client/node truy cập.
5. Chọn một thư mục NAS như `/orders` hay `/k8s` (cần có hoặc để CSI tạo theo chế độ).
6. Đăng ký NAS vào ACK bằng PV tĩnh hoặc StorageClass động.

```text
ACK Cluster / VPC orders-prod
    |
    +-- Node AZ A -> Pod A ----+
    |                         |
    +-- Node AZ B -> Pod B ----+--> NAS CSI --> NFS mount target --> NAS file system
                              |
                         shared directory
```

**VPC bắt buộc chú ý:** tài liệu NAS CSI cho ACK yêu cầu mount target trong **cùng VPC** với cluster đối với phương án triển khai được hướng dẫn. Các thiết kế cross-VPC/on-prem hoặc kết nối qua CEN cần xác minh riêng; không coi NAS mount target là endpoint công khai có thể truy cập tùy ý từ Internet.

### 11.1. General-purpose hay Extreme NAS?

| NAS loại | Giao thức/tính chất | Gợi ý lựa chọn |
| --- | --- | --- |
| General-purpose NAS | NFSv3/NFSv4.0 cho file system NFS, hỗ trợ cross-zone mount theo hướng dẫn | Shared web files, volumes RWX, dataset đa node |
| Extreme NAS | NFSv3, tối ưu workload yêu cầu hiệu năng cao theo mức provisioned | Ứng dụng latency thấp, đặt compute cùng AZ để giảm độ trễ |
| SMB NAS | File share cho Windows/SMB | Không dùng trực tiếp ví dụ **NFS NAS CSI** để mount SMB |

Đối với ACK managed CSI trong bài, dùng **NFS**; đừng thay `nasplugin.csi.alibabacloud.com` thành driver SMB mà chưa xác minh tính năng được hỗ trợ.

### 11.2. NFS access controls

NAS mount target và permission group kiểm soát **nguồn IP/CIDR**, mức RO/RW và một số lựa chọn squash. Tuy nhiên, mount thành công không đảm bảo process trong Pod ghi được file: còn **POSIX UID/GID/mode/ACL**, root squash và `securityContext` của container.

Không cấp phép mọi dải IP VPC và root/no_squash rộng rãi chỉ để tránh `Permission denied`; xác định chính xác IP nguồn node/CSI và user ứng dụng.

## 12. NAS tĩnh: PV và PVC chia sẻ từ file system hiện có

**Static NAS PV** phù hợp khi dữ liệu đã nằm trong một thư mục NAS và đội Platform muốn biết chính xác backend nào được mount. Manifest dưới đây dùng **địa chỉ mount target minh họa**; thay bằng địa chỉ thật từ NAS Console trước khi áp dụng.

### 12.1. PV tĩnh `ReadWriteMany`

```yaml
# nas-static-pv.yaml
apiVersion: v1
kind: PersistentVolume
metadata:
  name: orders-nas-pv
spec:
  capacity:
    storage: 5Gi
  accessModes:
    - ReadWriteMany
  persistentVolumeReclaimPolicy: Retain
  storageClassName: ""
  csi:
    driver: nasplugin.csi.alibabacloud.com
    volumeHandle: orders-nas-pv
    volumeAttributes:
      server: "REPLACE_WITH_REAL_NAS_MOUNT_TARGET"
      path: "/orders"
  mountOptions:
    - "nolock,tcp,noresvport"
    - "vers=3"
```

Lưu ý:

- `volumeHandle` phải là tên định danh PV duy nhất và đúng quy tắc driver; ví dụ tĩnh này dùng cùng `metadata.name`.
- `server` phải là **mount target DNS name thực tế**, không có placeholder sau khi vận hành.
- `path: /orders` là NAS directory (General-purpose NAS); với Extreme NAS, root là `/share` và đường dẫn cần bắt đầu bằng `/share`.
- `storage: 5Gi` ở **NAS PV tĩnh** chủ yếu phục vụ việc match PVC; **không phải quota cứng** hạn chế mọi ghi trên NAS thành đúng 5Gi.
- `Retain` giúp bảo toàn backend khi PVC bị xóa, nhưng operator vẫn phải kiểm soát ai được mount/rebind volume và dọn dữ liệu.

### 12.2. PVC gắn chính xác PV tĩnh

```yaml
# nas-static-pvc.yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: orders-nas-pvc
  namespace: orders-lab
spec:
  accessModes:
    - ReadWriteMany
  storageClassName: ""
  volumeName: orders-nas-pv
  resources:
    requests:
      storage: 5Gi
```

`storageClassName: ""` có chủ ý để PVC không dùng default StorageClass của cluster. `volumeName` chỉ rõ PV muốn bind; nếu volume access mode/class/size không khớp, PVC có thể vẫn Pending.

```bash
kubectl apply -f nas-static-pv.yaml
kubectl apply -f nas-static-pvc.yaml
kubectl get pv orders-nas-pv
kubectl get pvc orders-nas-pvc -n orders-lab
```

Khi PVC đã `Bound`, Pod có thể mount; vẫn cần node có network đến NAS mount target, client NFS đúng và permission group/UID hợp lệ.

## 13. NAS với nhiều Pod: một PVC được mount đồng thời

Ví dụ Deployment gồm hai Pod cùng mount `orders-nas-pvc`. Mỗi Pod ghi **file riêng** để tránh tranh chấp ghi cùng tên:

```yaml
# nas-shared-deploy.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-nas-check
  namespace: orders-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-nas-check
  template:
    metadata:
      labels:
        app: orders-nas-check
    spec:
      containers:
        - name: writer
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              while true; do
                echo "$(date) from $(hostname)" >> /shared/$(hostname).txt
                sleep 15
              done
          volumeMounts:
            - name: shared
              mountPath: /shared
      volumes:
        - name: shared
          persistentVolumeClaim:
            claimName: orders-nas-pvc
```

```bash
kubectl apply -f nas-shared-deploy.yaml
kubectl get pods -n orders-lab -l app=orders-nas-check -o wide
kubectl get pvc orders-nas-pvc -n orders-lab
kubectl exec -n orders-lab deployment/orders-nas-check -- ls -l /shared
```

Khi hai Pod chạy trên node khác nhau, thư mục NAS là cùng một dataset. Tên file bao gồm hostname/Pod name giúp demo quan sát được từng writer. Trong Production, nếu hai Pod đồng thời sửa **cùng một file**, ứng dụng phải dùng cơ chế lock/transaction/atomic rename thích hợp. **RWX chỉ nói về khả năng mount, không bảo đảm correctness cho concurrent writes.**

### 13.1. Tại sao hai PVC không mặc định chia sẻ dữ liệu?

Một NAS file system có thể có nhiều PV/PVC. Với cách cấp phát **`subpath`**, mỗi PVC thường trỏ đến thư mục riêng, không nhìn thấy file của PVC khác. Với **`sharepath`**, các PV được tạo từ một StorageClass đều trỏ đến cùng đường dẫn NAS, và nhiều PVC có thể thấy cùng dữ liệu. Chọn đúng mode để tránh vô tình chia sẻ dữ liệu giữa namespaces/ứng dụng.

## 14. NAS động: `subpath`, `sharepath` và `filesystem`

Alibaba Cloud NAS CSI hiện có các mô hình động:

| `volumeAs` | Cách map PV vào NAS | Nên dùng khi | Rủi ro |
| --- | --- | --- | --- |
| `subpath` | CSI tạo một subdirectory riêng cho mỗi PV/PVC trong NAS file system hiện có | Nhiều ứng dụng cần cô lập thư mục nhưng cùng dùng NAS | Không tự là boundary bảo mật tuyệt đối; phải có UID/GID/ACL |
| `sharepath` | Mọi PV tham chiếu cùng directory của StorageClass | Nhiều PVC cần truy cập cùng dataset | Dễ chia sẻ nhầm data giữa namespaces |
| `filesystem` | Tạo NAS file system/mount target riêng theo PVC theo khả năng driver | Yêu cầu cô lập ở mức file system | Thường chi phí và quota cao hơn; không khuyến nghị mặc định |

Theo tài liệu NAS cập nhật tháng 10/2026, `subpath` yêu cầu **CSI plugin phiên bản 1.31.4 trở lên**. Kiểm tra add-on version trước khi dùng, tránh sao chép YAML mới vào cluster CSI cũ.

### 14.1. Ví dụ StorageClass động dùng `subpath`

```yaml
# nas-dynamic-sc.yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: orders-nas-subpath-retain
provisioner: nasplugin.csi.alibabacloud.com
parameters:
  volumeAs: subpath
  server: "REPLACE_WITH_REAL_NAS_MOUNT_TARGET:/k8s"
  archiveOnDelete: "true"
reclaimPolicy: Retain
mountOptions:
  - "nolock,tcp,noresvport"
  - "vers=3"
```

Đường dẫn `:/k8s` là prefix NAS muốn dùng, không phải mount path trong Pod. Với General-purpose NAS, root là `:/`; nếu thư mục `/k8s` chưa tồn tại, phải làm theo khả năng driver (một số trường hợp CSI tự tạo đường dẫn). Với Extreme NAS, đường dẫn phải bắt đầu `/share`.

**`archiveOnDelete` chỉ quan trọng khi reclaim policy là `Delete`**. Với `archiveOnDelete: "true"`, tài liệu NAS mô tả dữ liệu subdirectory được đổi tên thành `archived-{pvName}.{timestamp}` thay vì xóa hẳn khi giải phóng PV; với `false`, có thể xóa vĩnh viễn subdirectory. **`Retain` ở ví dụ này bảo toàn PV/data**, nên không dựa vào archive option như backup.

### 14.2. PVC sử dụng StorageClass NAS động

```yaml
# nas-dynamic-pvc.yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: reports-nas-pvc
  namespace: orders-lab
spec:
  accessModes:
    - ReadWriteMany
  storageClassName: orders-nas-subpath-retain
  resources:
    requests:
      storage: 5Gi
```

```bash
kubectl apply -f nas-dynamic-sc.yaml
kubectl apply -f nas-dynamic-pvc.yaml
kubectl get pvc reports-nas-pvc -n orders-lab
kubectl get pv
```

Với NAS, `5Gi` trong PVC/StorageClass không luôn là quota filesystem cứng. **Directory quota cho dynamic NAS** là tính năng riêng, chỉ được hỗ trợ theo điều kiện của **General-purpose NAS** và CSI version; cần cấu hình các tham số liên quan như `allowVolumeExpansion` và kiểm thử enforcement, không tự cho rằng PVC `5Gi` sẽ chặn mọi ghi ở byte thứ 5Gi.

### 14.3. `sharepath` và isolation

Nếu có yêu cầu hai namespace cùng đọc dataset, có thể dùng `volumeAs: sharepath` với cùng `server:/path`. Nhưng nếu dữ liệu chứa hồ sơ khách hàng, không dùng cùng `sharepath` cho mọi đội chỉ vì đơn giản hơn: dữ liệu có thể đọc/ghi chéo nếu permission group và POSIX/ACL không tách biệt. `subpath` thường là điểm xuất phát tốt hơn cho từng ứng dụng.

## 15. Reclaim policy: thao tác nhỏ có thể xóa cả dữ liệu thật

```text
Pod bị xóa
   └── PVC/PV vẫn tồn tại (thông thường)

PVC bị xóa
   ├── reclaimPolicy = Delete
   │     └── CSI xử lý PV và backend theo driver/type
   │           cloud disk: có thể xóa disk
   │           NAS subpath: có thể archive/xóa directory theo cấu hình
   │
   └── reclaimPolicy = Retain
         └── PV Released, backend storage được giữ lại
               cần operator quản lý thao tác rebind và dọn dữ liệu
```

| Policy | Cloud disk CSI | NAS CSI | Rủi ro |
| --- | --- | --- | --- |
| `Delete` | Xóa PV và cloud disk backing theo quy tắc driver | Tùy `volumeAs` và `archiveOnDelete`, có thể dọn data/subdirectory hoặc whole filesystem trong mode tương ứng | Mất dữ liệu vĩnh viễn nếu chưa backup |
| `Retain` | Giữ cloud disk để operator xử lý | Giữ NAS backend/data và PV cần quản trị | Tồn dư storage tính phí, cần quy trình thu hồi |

**Thực tế quan trọng:** sau khi xóa PVC với `Retain`, PV thường chuyển trạng thái `Released` và còn `claimRef` của PVC cũ. Tạo lại PVC cùng tên **không chắc tự bind lại** PV đó; người vận hành phải làm theo quy trình reclaim/rebind phù hợp với dữ liệu và quyền quản trị. Không xóa `claimRef` hoặc PV thủ công trên Production khi chưa hiểu cơ chế và xác nhận đúng disk/file system.

### 15.1. Quy tắc dọn lab an toàn

1. Sao lưu kết quả cần giữ và kiểm tra tất cả Pod đang dùng PVC.
2. Xóa **Pod/Deployment** thử nghiệm trước, chờ volume unmount.
3. Kiểm tra `kubectl get pvc,pv`, `reclaimPolicy` và backend ID ở ECS/NAS Console.
4. Chỉ xóa PVC sau khi đã hiểu tác động; với `Delete`, backend có thể bị xóa.
5. Với `Retain`, lập kế hoạch giải phóng cloud disk/file riêng và chi phí snapshot khi không còn phụ thuộc.
6. Không xóa NAS mount target khi vẫn có Pod đang mount, vì có thể gây treo I/O trên node.

**Production:** backup/restore và data owner approval phải có trước mọi thay đổi reclaim policy hoặc cleanup.

## 16. Bảo mật đường đi dữ liệu: RAM, Security Group, NAS permission và POSIX

### 16.1. Hai tầng quyền độc lập

**Alibaba Cloud RAM:** CSI controller/node add-on cần quyền gọi API ECS/NAS/KMS theo phạm vi được hỗ trợ để provision/attach/detach volume. Developer dùng Kubernetes RBAC để tạo PVC nhưng không nên tự nhận được quyền quản lý toàn bộ cloud disks của account.

**Quyền tại storage:** NAS permission group giới hạn nguồn IP/CIDR và read/write, trong khi POSIX UID/GID/mode, ACL hoặc root squash giới hạn process nào được thao tác file. Cloud disk đã mount vào Pod có quyền dựa trên filesystem/OS và `securityContext`; encrypted disk còn phụ thuộc cấu hình KMS.

| Kiểm soát | Cloud disk | NAS |
| --- | --- | --- |
| IAM/RAM | Quyền tạo/attach/resize/snapshot disk | Quyền tạo NAS/mount target và thay policy |
| Kubernetes RBAC | Ai được tạo PVC/Pod và gắn volume | Ai được tạo PVC/PV và dùng shared dataset |
| VPC/SG/network | Node phải gắn được disk trong AZ hỗ trợ | Route/DNS/TCP 2049, NFS permission group |
| File permissions | UID/GID, filesystem, mount path | UID/GID/ACL/root squash trên NAS |
| Encryption at rest | Cloud disk encryption/KMS theo type | NAS encryption/KMS theo loại file system |
| Encryption in transit | Disk attach theo cơ chế hạ tầng, app TLS độc lập | NFS thông thường không mặc định có TLS; đánh giá NAS access point/TLS khi cần |
| Audit | ECS API/CSI events và snapshot changes | NAS config changes, filesystem access theo giải pháp logging |

### 16.2. `fsGroup` và thời gian Pod khởi động

Khi container chạy bằng UID không phải root, nhiều đội thêm:

```yaml
# Trích đoạn Pod securityContext, chỉ dùng sau khi kiểm tra ownership.
spec:
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
```

Tuy nhiên, tài liệu NAS CSI cảnh báo `fsGroup` có thể khiến kubelet chạy `chown`/`chmod` đệ quy sau mount. Với thư mục NAS có hàng triệu file, Pod startup có thể chậm đáng kể. Ưu tiên chuẩn hóa owner/group của NAS directory bằng quy trình riêng, kiểm tra `fsGroupChangePolicy` và khả năng driver khi áp dụng.

**Không xử lý lỗi Permission denied bằng cách `chmod -R 777` toàn bộ share**. Cần xem user runtime, root squash, permission group, đường dẫn, mount options và đặc tính NAS thực.

### 16.3. Tính riêng tư và multi-tenancy

Một PVC `ReadWriteMany` có thể được nhiều Pod tham chiếu; đây là cơ chế chia sẻ dữ liệu có chủ đích, không phải boundary cô lập tenant. Với dữ liệu khách hàng thuộc đội khác nhau, nên tách NAS directory/file system, quota, UID/ACL, namespace/RBAC và quyền runtime. Nếu yêu cầu tách biệt mạnh hơn, cân nhắc mỗi workload có cloud disk riêng hoặc NAS filesystem riêng theo chính sách tổ chức.

## 17. Hiệu năng, mở rộng và HA: những gì CSI không làm thay ứng dụng

### 17.1. Cloud disk

- Đo IOPS, throughput, p95/p99 latency và dung lượng theo disk type/PL, kích thước disk và hạn mức ECS instance.
- Dùng `ReadWriteOnce` cho workload cần disk riêng; không biến disk thành shared filesystem chỉ bằng thêm `ReadWriteMany` vào PVC.
- `WaitForFirstConsumer` giải quyết khớp AZ lúc tạo volume, **không biến disk zonal thành volume cross-AZ**.
- Nếu node bị thay, thời gian detach/attach có thể kéo dài; với DB, cần kiểm tra crash recovery và transaction consistency.
- Đối với HPA/replica tăng giảm, cân nhắc StatefulSet và data replication thay vì cho nhiều process cùng viết vào một disk.

### 17.2. NAS

- Đo throughput, IOPS, metadata latency, số file nhỏ, số client và network bandwidth.
- Hai Pods có thể cùng mount NAS RWX, nhưng có thể đụng file locks, race conditions hoặc đọc chưa thấy dữ liệu mới ngay theo cache/coherence semantics.
- NFSv3 thường được tài liệu NAS khuyến nghị cho performance, NFSv4.0 có locking semantics khác; chọn theo nhu cầu và loại NAS.
- NAS qua các AZ có thể tăng độ trễ; Extreme NAS cần đặc biệt quan tâm cùng AZ với compute.
- Không cấu hình một NFS mount target chung mà không giám sát availability, DNS, permission group, timeouts và backup.

### 17.3. HA khác backup

| Sự cố | Cloud disk/PVC | NAS/PVC | Kế hoạch bổ sung |
| --- | --- | --- | --- |
| Pod bị xóa | Data thường còn nếu PVC/backend giữ | Data thường còn trên NAS | Kiểm thử Pod recreate |
| Node lỗi trong cùng AZ | Detach/attach disk sang node phù hợp | Node mới remount NAS | Readiness, restart và timeout |
| Cả AZ lỗi | Disk zonal thường không attach AZ khác | NAS có thể dùng từ AZ khác theo loại/Region và network | Replica/DR và capacity còn lại |
| Người dùng xóa file | File có thể mất | File có thể mất cho mọi Pod | Snapshot, NAS recycle bin/backup |
| Xóa nhầm PVC có `Delete` | Disk có thể bị xóa | Directory/backend có thể bị xóa | Retain/approval/backup trước cleanup |
| DB schema hoặc app ghi sai | Snapshot chưa chắc transaction-consistent | File share không giải quyết correctness | Backup app/database và restore test |

Khả năng bền vững của dịch vụ storage **không đồng nghĩa** ứng dụng đạt RTO/RPO. Mỗi team cần diễn tập lỗi Pod/node, restore từ snapshot/backup và kiểm tra dữ liệu nghiệp vụ.

## 18. Chẩn đoán: Pod Pending, PVC Pending, lỗi mount và quyền

### 18.1. Chuỗi kiểm tra có thứ tự

```text
Pod Pending / ContainerCreating?
  |
  +-- Có PVC? Đúng namespace và storageClassName?
  |
  +-- PVC Pending do WaitForFirstConsumer chưa có Pod schedule?
  |
  +-- CSI driver/provisioner hoạt động? Events thông báo gì?
  |
  +-- Cloud disk đúng AZ, type, quota và số attach slots?
  |         hoặc
  +-- NAS mount target DNS/VPC/permission group/port đúng?
  |
  +-- PV/PVC Bound? VolumeAttachment/Node mount thành công?
  |
  +-- Pod Running nhưng app không đọc/ghi?
            -> UID/GID, ACL, root squash, fsGroup, filesystem
```

Lệnh chẩn đoán chỉ đọc:

```bash
kubectl get pods -A -o wide
kubectl get pvc -A
kubectl get pv
kubectl get sc
kubectl describe pod orders-disk-check -n orders-lab
kubectl describe pvc orders-disk-pvc -n orders-lab
kubectl get events -n orders-lab --sort-by=.lastTimestamp
kubectl get volumeattachments.storage.k8s.io
kubectl get nodes -L topology.kubernetes.io/zone
```

**Kiểm tra Console:** ACK Add-ons/Volumes, ECS Disks (disk AZ, state/attach count) và NAS File Systems/Mount Targets/Permission Groups. Nếu `csi-provisioner` ở chế độ managed, không dùng việc thiếu Pod provisioner trong kube-system làm bằng chứng lỗi.

### 18.2. Những lỗi thường gặp

| Triệu chứng/event | Nguyên nhân cần xét | Hành động |
| --- | --- | --- |
| PVC `Pending` ngay sau tạo với `WaitForFirstConsumer` | Chưa có Pod consumer được scheduler đặt vào node | Tạo Pod hợp lệ; xem scheduling events |
| `pod has unbound immediate PersistentVolumeClaims` | PVC Immediate không bind do class/driver/quota | Xem `kubectl describe pvc`, StorageClass và CSI |
| `FailedAttachVolume` / volume node affinity conflict | Disk zonal sai AZ hoặc node không hỗ trợ | Kiểm tra PV topology, node AZ, scheduling, disk type |
| `InvalidDataDiskCategory.NotSupported` | AZ/instance không hỗ trợ cloud disk type | Đổi loại disk/sc/placement theo dữ liệu Region |
| Cloud disk có slot attach giới hạn | Node đạt giới hạn number of volumes | Kiểm tra instance family, spread workloads/node pool |
| `MountVolume.SetUp failed` với NAS | DNS mount target, SG, NFS port, permission group | Test network, CIFS/NFS type và endpoint |
| `access denied by server while mounting` | Permission group chặn nguồn, sai export path | Xác minh client CIDR, NAS server và `:/`/`:/share` |
| NAS PVC `Bound` nhưng Pod `Permission denied` | POSIX user/group/ACL hoặc root squash | `id`, `stat`, quyền thực tế trong container |
| Pod startup chậm sau mount NAS | `fsGroup` thay quyền đệ quy trên nhiều file | Kiểm tra fsGroup policy/ownership và CSI logs |
| PV `Released` không bind lại | `claimRef` và reclaim lifecycle chưa xử lý | Quy trình reclaim/rebind có review, tránh xóa nhầm data |
| Xóa PVC làm mất disk | StorageClass reclaim `Delete` | Tìm snapshot/backup, sửa chính sách cho lần sau |
| NAS báo I/O treo khi xóa mount target | Target bị xóa khi còn client mount | Khôi phục network/target theo runbook, không force unmount bừa |
| CSI plugin lỗi sau hardening | Metadata access/role hoặc CSI version | Đối chiếu compatibility và RAM, không cấp quyền root tùy tiện |
| Nâng cấp CSI lỗi | Plugin và provisioner lệch version/FlexVolume migration | Kiểm tra `storage-operator → provisioner → plugin` |

**Đặc biệt:** PVC `Bound` chưa đủ để kết luận dữ liệu dùng được; phải kiểm tra Pod mount thành công và request đọc/ghi thực tế. Đồng thời, Pod `Running` chưa đủ chứng minh snapshot/backup khôi phục được.

## 19. Chi phí và quản trị vòng đời

| Khoản phí | Cloud disk | NAS | Ghi chú vận hành |
| --- | --- | --- | --- |
| Storage | Dung lượng provisioned/loại disk và performance | Dung lượng sử dụng hoặc provisioned theo NAS tier | PVC logical size khác billing backend |
| Snapshots/backup | ECS snapshot, backup lịch và storage | NAS snapshot/recycle bin/Cloud Backup theo loại dịch vụ | Đừng đánh đồng retention với HA |
| Compute | ECS nodes, attach và backend application | ECS nodes sử dụng NAS, không phải NAS tự chạy Pod | ECS còn tính phí dù Pod idle |
| Network | Inter-AZ/Region và liên quan hạ tầng theo bảng giá | NFS network traffic, cross-zone/VPC theo tuyến | Kiểm tra Region/route và biểu phí thực tế |
| Add-ons/log | CSI/observability/backup controller | CSI/observability/CNFS nếu dùng | Phí phụ trợ có thể đáng kể |
| Reclaim `Retain` | Disk còn tồn tại và phát sinh phí | NAS data còn tồn tại và phát sinh phí | Kiểm kê PVC/PV/backend orphan |

**Kịch bản FinOps:** một StatefulSet có 10 replica, mỗi replica yêu cầu ESSD 100Gi sẽ có xấp xỉ 10 disk riêng, không phải một disk 100Gi dùng chung. Ngược lại, một NAS file system 1TiB với `subpath` cho 10 PVC có thể vẫn dùng cùng backend; `spec.resources.requests.storage` của từng PVC **không tự bảo đảm** quota hoặc billing 10 × số GiB đã ghi.

Chính sách nên có owner/tag cho PVC/PV, backup trước Delete, Retain cho dữ liệu quan trọng, quy trình dọn disk/NAS không dùng và cảnh báo về quota/cost. Khi chuyển cluster hoặc xóa namespace, kiểm tra reclaim policy **trước** thao tác xóa.

## 20. Bài thực hành: cloud disk giữ dữ liệu và NAS chia sẻ giữa hai Pod

### 20.1. Môi trường lab

Chuẩn bị một ACK managed cluster có CSI add-ons, tối thiểu một ECS worker node, và nếu thử AZ thì có worker nodes ở hai AZ hỗ trợ. Tạo file system **General-purpose NAS NFS** cùng VPC với cluster, mount target khả dụng và permission group cho phép node truy cập. Xác minh tài khoản lab có quota ESSD và ngân sách.

**Không dùng namespace, disk hoặc NAS Production.** Các ID, miền `REPLACE_WITH_REAL_NAS_MOUNT_TARGET` và CIDR ví dụ phải được thay bằng tài nguyên lab được phép; nếu chưa có quota/phí, nộp thiết kế và expected output, không mô tả bài chưa chạy như đã nghiệm thu.

### 20.2. Nhiệm vụ A – Cloud disk

1. Dùng `kubectl get sc` và ACK Add-ons xác nhận driver, CSI version và default StorageClasses.
2. Tạo `orders-essd-retain` StorageClass với `WaitForFirstConsumer`, sau đó tạo PVC `orders-disk-pvc`.
3. Ghi nhận PVC Pending **trước** khi có Pod; lý giải vì sao trạng thái này là hợp lệ.
4. Tạo `orders-disk-check`, xác nhận PVC/PV Bound và disk được tạo trong AZ phù hợp với node.
5. Ghi file rồi xóa **chỉ Pod** (không xóa PVC), tạo lại và kiểm tra dữ liệu vẫn tồn tại.
6. Khi được cho phép, thử resize online từ 20Gi lên 40Gi sau khi có snapshot; xác minh capacity và filesystem.
7. Giải thích nếu node ở AZ A mất toàn bộ thì disk zonal có/không thể mount ở AZ B như thế nào.

### 20.3. Nhiệm vụ B – NAS

1. Xác định NAS type, mount target DNS, Region/VPC, permission group và NFS version.
2. Tạo PV tĩnh `orders-nas-pv` RWX tham chiếu mount target, rồi tạo PVC `orders-nas-pvc`.
3. Chạy Deployment 2 Pod dùng cùng PVC và chứng minh cả hai nhìn thấy hai file khác nhau.
4. Tạo một StorageClass `subpath` động nếu CSI đủ version; tạo PVC `reports-nas-pvc` và quan sát subdirectory/PV được tạo.
5. Giải thích vì sao hai PVC động `subpath` không mặc định cùng dataset còn `sharepath` có thể cùng dataset.
6. Thử trong lab một tình huống `Permission denied` bằng user không có quyền hoặc permission group được kiểm soát, rồi khôi phục chính sách.
7. Đánh giá startup khi thư mục chứa nhiều file và có `fsGroup`; nếu không có dữ liệu đo, chỉ nêu giả thuyết.

### 20.4. Ma trận kiểm thử

| Mã | Hành động | Tiêu chí đạt và bằng chứng |
| --- | --- | --- |
| T01 | CSI Add-ons | `csi-plugin`, `csi-provisioner` có trạng thái hỗ trợ; managed mode không bị hiểu nhầm là thiếu |
| T02 | Cloud disk PVC trước Pod | Pending được giải thích bởi WaitForFirstConsumer |
| T03 | Pod cloud disk Running | PV Bound, disk cùng AZ node, mount `/data` thành công |
| T04 | Thay Pod, giữ PVC | File `heartbeat.txt` còn tồn tại |
| T05 | Resize PVC theo điều kiện | Capacity tăng, dữ liệu còn nguyên, có snapshot trước |
| T06 | NAS static PVC | PV/PVC Bound, mount target và permission đúng |
| T07 | Hai Pods NAS | File từ Pod A nhìn thấy ở Pod B và ngược lại |
| T08 | NAS dynamic subpath | Mỗi PVC có subdirectory/volume phù hợp |
| T09 | NAS permission denied | Chẩn đoán bằng UID/GID/SG/NAS permission group |
| T10 | Reclaim policy | Hiểu Delete/Retain, không xóa backend quan trọng |
| T11 | Failover AZ trong thiết kế | Disk zonal không tự cross-AZ; NAS multi-AZ có điều kiện |
| T12 | Cost review | Đối chiếu disk, NAS, snapshot và resource còn sau cleanup |

**Đầu ra:** sơ đồ CSI/PVC/PV, YAML, thông tin node AZ/disk ID, NAS target, trạng thái `kubectl get` và events, file kiểm chứng, bảng permission, biên bản snapshot/restore và runbook cleanup. Không phải thực hiện xóa VolumeAttachment, PV Production hoặc thử mất cả AZ để đạt yêu cầu bài học.

## 21. Checklist Production

- [ ] Đã phân loại workload cần cloud disk riêng hay NAS shared, và có đánh giá OSS/RDS khi phù hợp.
- [ ] CSI `storage-operator/csi-provisioner/csi-plugin` đúng phiên bản, không còn blocker FlexVolume.
- [ ] Namespace/RBAC và RAM roles cho CSI/developer được giới hạn đúng trách nhiệm.
- [ ] StorageClass do đội quản lý được tạo riêng, không tự sửa class mặc định của ACK.
- [ ] Cloud disk dùng `WaitForFirstConsumer` ở cluster đa AZ và có kế hoạch node affinity/DR.
- [ ] Cloud disk `ReadWriteOnce` không bị nhầm thành một shared filesystem nhiều node.
- [ ] NAS dùng mount target NFS trong VPC phù hợp và permission group giới hạn nguồn.
- [ ] NAS `ReadWriteMany`, UID/GID/ACL, root squash và khóa file được kiểm tra bằng ứng dụng thực.
- [ ] Đã xác minh dynamic NAS `subpath/sharepath` theo CSI version và ranh giới dữ liệu.
- [ ] Reclaim policy `Retain/Delete` được phê duyệt, có runbook reclaim/rebind và cleanup.
- [ ] Đã có snapshot/backup định kỳ và đã **thử khôi phục**, không chỉ bật tính năng.
- [ ] Mở rộng PVC được kiểm chứng đúng driver/StorageClass, không giả định hỗ trợ shrink.
- [ ] Có alert Pod/PVC Pending, FailedMount/FailedAttach, dung lượng, IOPS/latency và chi phí.
- [ ] Có HA nhiều AZ cho ứng dụng và dữ liệu, tách rõ failure domain của cloud disk/NAS.
- [ ] Không xóa NAS mount target hoặc disk đang mount trong lúc ứng dụng phục vụ.

## 22. Nguồn tài liệu Alibaba Cloud tham khảo

Các tài liệu sau được ưu tiên đối chiếu khi vận hành ACK phiên bản hiện hành:

- [ACK – Storage basics](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/storage-basics) — PV/PVC/StorageClass, access modes, static/dynamic provisioning và binding.
- [ACK – Manage csi-plugin and csi-provisioner](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/install-and-upgrade-the-csi-plug-in) — managed/unmanaged mode, add-ons và upgrade order (09/2026).
- [ACK – Use dynamic cloud disk volumes](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-dynamically-provisioned-disk-volumes) — `WaitForFirstConsumer`, ESSD, PVC và scheduling topology.
- [ACK – Disk volume overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/disk-volume-overview-2/) — giới hạn AZ, disk types, attach và security.
- [ACK – Expand a cloud disk online](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/expand-a-disk-volume-without-service-interruptions) — điều kiện online resize và snapshot trước khi đổi.
- [ACK – Create disk volume snapshots](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-volume-snapshots-created-from-disks) — VolumeSnapshot, dataSource và phí snapshot.
- [NAS – Mount a static NFS volume in ACK](https://www.alibabacloud.com/help/en/nas/user-guide/mount-a-statically-provisioned-nas-volume-by-using-nfs) — PV tĩnh và CSI volumeAttributes.
- [NAS – Mount dynamic NFS volumes in ACK](https://www.alibabacloud.com/help/en/nas/user-guide/mount-a-dynamically-provisioned-nas-volume-by-using-nfs) — subpath/sharepath/filesystem, CSI version và `archiveOnDelete` (10/2026).
- [ACK – NAS volume overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/nas-volume-overview-1/) — file system types, CNFS và cấu hình NFS.
- [ACK – Expand NAS volume directory quota](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/expand-a-nas-volume) — directory quota cho General-purpose NAS.
- [ACK – CSI storage FAQ](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/faq-about-csi) — PVC Pending, PV Released, attach/mount troubleshooting.
- [ACK – Backup Center overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/backup-center-overview/) — backup/restore cluster application và disk volumes.

**Ghi chú áp dụng:** Những CIDR, storage sizes, tên file, image và mount target trong bài là giả định phục vụ học tập. Các tính năng CSI, disk type, zone-redundant disk, NAS quota, giá và API có thể thay đổi theo Region, version và loại ACK/ACS. Trước khi triển khai Production, phải xác nhận add-on/version, thử nghiệm trên cluster được phép và kiểm tra dữ liệu end-to-end; **PVC ở trạng thái Bound không thay thế kiểm thử ghi/đọc, snapshot/restore và phục hồi ứng dụng**.
