# Đánh giá chế độ truy cập, khả năng dùng chung và giới hạn gắn volume

Khi nhiều Pod cần đọc hoặc ghi dữ liệu bền vững, việc chọn đúng PersistentVolume (PV), PersistentVolumeClaim (PVC) và chế độ truy cập ảnh hưởng trực tiếp đến khả năng lập lịch, tính sẵn sàng và tính nhất quán dữ liệu. Một volume có thể chỉ cho phép gắn đọc/ghi trên một node, cho phép nhiều node đọc/ghi đồng thời, hoặc giới hạn ở một Pod duy nhất. Những khác biệt này quyết định cách thiết kế Deployment, StatefulSet và cách xử lý khi Pod được chuyển sang node khác.

Trong Kubernetes, các chế độ `ReadWriteOnce`, `ReadOnlyMany`, `ReadWriteMany` và `ReadWriteOncePod` mô tả cách volume được yêu cầu sử dụng. Chúng phải phù hợp với khả năng của storage backend và CSI driver. Chọn chế độ truy cập chỉ dựa trên số replica có thể dẫn đến lỗi multi-attach, Pod `Pending`, mount thất bại hoặc nhiều tiến trình ghi dữ liệu theo cách ứng dụng không kiểm soát được.

## Phân biệt access mode và volume mode

`accessModes` mô tả cách volume có thể được truy cập theo node hoặc Pod. `volumeMode` mô tả dữ liệu được cung cấp dưới dạng filesystem hay block device. Hai thuộc tính này giải quyết hai câu hỏi khác nhau.

| Thuộc tính | Câu hỏi | Giá trị thường gặp |
|---|---|---|
| `accessModes` | Có thể mount volume theo kiểu đọc/ghi và phạm vi node/Pod nào? | `ReadWriteOnce`, `ReadOnlyMany`, `ReadWriteMany`, `ReadWriteOncePod`. |
| `volumeMode` | Volume được đưa vào container dưới dạng filesystem hay thiết bị block? | `Filesystem`, `Block`. |

Nếu không khai báo `volumeMode`, Kubernetes mặc định là `Filesystem`. Với `Filesystem`, volume thường được mount vào một thư mục trong container qua `volumeMounts`. Với `Block`, thiết bị block thô được đưa vào container qua `volumeDevices`; ứng dụng chịu trách nhiệm làm việc với thiết bị đó và định dạng dữ liệu phù hợp.

Ví dụ PVC yêu cầu filesystem và quyền đọc/ghi từ một node:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: database-data
  namespace: production
spec:
  accessModes:
    - ReadWriteOnce
  volumeMode: Filesystem
  resources:
    requests:
      storage: 20Gi
  storageClassName: fast-block
```

PVC yêu cầu một volume 20 GiB, dùng filesystem và access mode `ReadWriteOnce`. StorageClass `fast-block` phải tồn tại và provisioner phía sau phải hỗ trợ yêu cầu đó. Việc PVC được tạo thành công chưa có nghĩa volume đã được cấp phát hoặc mount thành công.

## Bốn chế độ truy cập chính

Kubernetes định nghĩa các access mode sau:

| Access mode | Ý nghĩa | Mô hình thường gặp |
|---|---|---|
| `ReadWriteOnce` (RWO) | Volume có thể được mount đọc/ghi bởi một node. Nhiều Pod trên cùng node vẫn có thể truy cập volume đó. | Disk block gắn vào một node để chạy database hoặc workload có trạng thái. |
| `ReadOnlyMany` (ROX) | Volume có thể được mount chỉ đọc bởi nhiều node. | Phân phối dữ liệu tham chiếu hoặc nội dung tĩnh đến nhiều node. |
| `ReadWriteMany` (RWX) | Volume có thể được mount đọc/ghi bởi nhiều node. | Shared filesystem cho nhiều replica cần cùng truy cập dữ liệu. |
| `ReadWriteOncePod` (RWOP) | Volume chỉ được mount bởi một Pod tại một thời điểm trong toàn cluster. | Workload cần giới hạn quyền sử dụng volume ở đúng một Pod. |

### ReadWriteOnce không có nghĩa là một Pod

RWO thường bị hiểu nhầm là chỉ một Pod được dùng volume. Phạm vi của chế độ này là **một node**. Nếu nhiều Pod cùng chạy trên một node và dùng cùng PVC RWO, chúng có thể cùng truy cập volume. Nếu các Pod nằm trên những node khác nhau, storage driver có thể không cho phép gắn volume đọc/ghi đồng thời và một Pod có thể gặp lỗi multi-attach hoặc không mount được.

Do đó, RWO thường phù hợp với workload có một writer node, nhưng không tự đảm bảo chỉ có một tiến trình ghi. Nếu nhiều Pod trên cùng node cùng ghi vào một filesystem, ứng dụng vẫn phải quản lý đồng bộ và khóa dữ liệu.

### ReadWriteOncePod giới hạn ở một Pod

RWOP siết chặt hơn RWO: chỉ một Pod được sử dụng volume tại một thời điểm, kể cả khi các Pod ở cùng node. Chế độ này hữu ích khi cần bảo vệ volume khỏi việc hai Pod cùng gắn và ghi trong quá trình rollout hoặc thay thế Pod.

RWOP yêu cầu volume được cung cấp qua CSI và phải được CSI driver cùng các thành phần liên quan hỗ trợ. Trước khi chọn, hãy xác minh phiên bản Kubernetes và ma trận tương thích của driver đang sử dụng. Không nên giả định mọi loại volume tích hợp sẵn đều hỗ trợ RWOP.

### ReadOnlyMany và ReadWriteMany

ROX cho phép nhiều node mount volume ở chế độ chỉ đọc. Nó phù hợp khi nhiều replica cần dùng chung dữ liệu không thay đổi trong thời gian chạy. Nếu một Pod cần đọc từ volume ROX, có thể khai báo thêm `readOnly: true` trong `volumeMounts` để thể hiện rõ ý định ở phía Pod.

RWX cho phép nhiều node cùng mount volume đọc/ghi. Các backend thường hỗ trợ mô hình này gồm NFS, CephFS và một số dịch vụ file storage của cloud. Tuy nhiên, hỗ trợ RWX phụ thuộc backend, CSI driver, cấu hình và hệ thống file. Không phải mọi block storage đều hỗ trợ nhiều node ghi đồng thời.

RWX cũng không tự cung cấp cơ chế khóa nghiệp vụ hoặc đảm bảo ứng dụng không ghi đè dữ liệu của nhau. Nhiều replica có thể nhìn thấy cùng filesystem, nhưng ứng dụng phải dùng cơ chế đồng bộ, file locking, transaction hoặc giao thức phối hợp phù hợp với loại dữ liệu.

## Access mode là yêu cầu và tín hiệu cho storage, không phải cơ chế phân quyền ứng dụng

Access mode được dùng trong quá trình đối chiếu PVC với PV và để thể hiện cách volume được phép sử dụng theo khả năng mà storage cung cấp. Nó không thay thế quyền filesystem, Unix permission, ACL, RBAC hay chính sách bảo vệ dữ liệu ở tầng ứng dụng. Đặc biệt, access mode không tự cưỡng chế write protection sau khi volume đã được mount; backend và cách mount thực tế vẫn phải bảo đảm chế độ chỉ đọc khi đó là yêu cầu bảo mật.

Một số điểm cần nhớ:

- PVC yêu cầu access mode; PV được chọn phải đáp ứng yêu cầu đó.
- StorageClass và provisioner phải có khả năng cấp volume tương ứng với mode được yêu cầu.
- Access mode không tự mã hóa dữ liệu, khóa file hoặc xác thực user bên trong container.
- Không xem `ReadOnlyMany` là cơ chế phân quyền ghi đầy đủ; nếu container chỉ được đọc, khai báo `readOnly: true` trên volume mount và cấu hình quyền phù hợp ở backend/filesystem.
- `readOnly: true` trên `volumeMounts` yêu cầu mount đó ở chế độ chỉ đọc, kể cả khi PVC/PV hỗ trợ đọc/ghi.
- Việc khai báo `ReadWriteMany` không biến một block device đơn node thành shared filesystem có thể ghi đồng thời.

Vì vậy, phải kiểm tra tài liệu của storage provider và CSI driver để biết mode nào thực sự được hỗ trợ, cùng những giới hạn về hệ thống file, attach và mount.

## PVC được ghép với PV như thế nào?

Khi một PVC được tạo, Kubernetes tìm PV phù hợp hoặc yêu cầu StorageClass cấp một PV động. Quá trình binding xét dung lượng, access mode, volume mode, StorageClass và các ràng buộc khác. Với volume có topology, vị trí node và zone cũng có thể ảnh hưởng đến việc cấp phát hoặc lập lịch.

Ví dụ một PV khai báo RWO:

```yaml
apiVersion: v1
kind: PersistentVolume
metadata:
  name: database-pv
spec:
  capacity:
    storage: 20Gi
  volumeMode: Filesystem
  accessModes:
    - ReadWriteOnce
  persistentVolumeReclaimPolicy: Retain
  storageClassName: fast-block
  csi:
    driver: csi.example.com
    volumeHandle: database-volume-001
```

`csi.example.com` và `volumeHandle` chỉ là giá trị minh họa. Trong hệ thống thật, volume phải tồn tại và driver phải được cài đặt, cấu hình đúng. Trường `persistentVolumeReclaimPolicy` quy định xử lý PV sau khi PVC bị xóa; nó độc lập với access mode. `Retain` không làm volume trở thành shared, cũng không giới hạn số Pod được sử dụng.

Khi PVC và PV đã `Bound`, điều đó chỉ xác nhận quá trình binding thành công. Volume vẫn có thể thất bại ở bước attach, stage hoặc mount khi Pod được lập lịch lên node.

## Gắn volume qua CSI: từ attach đến mount

Với storage backend cần attach, Kubernetes phối hợp giữa attach/detach controller, CSI controller plugin, kubelet và CSI node plugin. Luồng tổng quát như sau:

1. Scheduler chọn node cho Pod, có xét đến các ràng buộc volume và topology.
2. Attach/detach controller xác định volume cần gắn vào node. Với CSI driver có hỗ trợ attach, controller gọi CSI `ControllerPublishVolume` để yêu cầu backend attach volume.
3. Kubelet trên node phối hợp với CSI node plugin để chuẩn bị volume. Driver có thể thực hiện `NodeStageVolume` để stage thiết bị hoặc filesystem.
4. CSI node plugin thực hiện `NodePublishVolume` để đưa volume vào đường dẫn mount mà Pod sử dụng.
5. Container runtime khởi chạy container với volume được mount tại `mountPath`.
6. Khi Pod rời node, Kubernetes và driver thực hiện unpublish, unstage và detach theo vòng đời volume.

```mermaid
flowchart TD
    A[PVC Bound với PV] --> B[Scheduler chọn node cho Pod]
    B --> C{CSI driver cần attach?}
    C -->|Có| D[ControllerPublishVolume: attach backend]
    C -->|Không| E[Kubelet chuẩn bị volume]
    D --> E
    E --> F[NodeStageVolume nếu driver sử dụng]
    F --> G[NodePublishVolume: mount vào Pod]
    G --> H[Container sử dụng volume]
    H --> I[Pod rời node hoặc bị xóa]
    I --> J[NodeUnpublish / NodeUnstage]
    J --> K[ControllerUnpublishVolume nếu có attach]
```

Không phải CSI driver nào cũng cần một bước attach riêng. Driver có thể khai báo rằng không cần attach, khi đó Kubernetes bỏ qua phần attach/detach controller tương ứng. Các bước stage cũng phụ thuộc cách triển khai của driver. Tuy nhiên, mọi workload vẫn cần volume được chuẩn bị và publish thành công trước khi container sử dụng.

`VolumeAttachment` là API object cluster-scoped được dùng trong quy trình attach của volume cần controller attach. Có thể quan sát object này để biết Kubernetes đang yêu cầu gắn volume vào node nào và trạng thái attach ra sao. Nó không phải bản thân filesystem mount bên trong Pod.

## Giới hạn attach và lỗi Multi-Attach

Nhiều block storage chỉ cho phép một node attach volume theo chế độ đọc/ghi tại một thời điểm. Khi Pod cũ chưa detach hoàn toàn nhưng Pod mới đã được lập lịch sang node khác, controller có thể báo lỗi `Multi-Attach` hoặc volume vẫn đang được sử dụng ở node cũ.

Tình huống thường gặp:

1. Pod database đang chạy trên node A và sử dụng PVC RWO.
2. Node A mất kết nối hoặc Pod bị thay thế.
3. Deployment/StatefulSet tạo Pod mới và scheduler chọn node B.
4. Backend chưa hoàn tất detach volume khỏi node A.
5. CSI driver từ chối attach volume vào node B hoặc quá trình attach bị chờ.

Kubernetes cần bảo đảm thứ tự detach/attach phù hợp với driver và backend. Việc detach có thể mất thời gian do node không phản hồi, API cloud bị chậm hoặc volume còn được giữ bởi tiến trình trên node cũ. Không nên tự ý force-detach volume đang có writer hoạt động vì có thể gây hỏng filesystem hoặc mất dữ liệu.

Ngoài giới hạn một node, storage provider có thể giới hạn số volume attach trên mỗi node. Một Pod có thể chưa được lập lịch hoặc không mount được khi node đã đạt giới hạn thiết bị. Cần xem quota theo loại máy, giới hạn CSI và số volume hệ thống đã sử dụng.

## Topology và vị trí của volume

Một số volume chỉ có thể attach trong một zone hoặc một tập node nhất định. Ví dụ, block disk được tạo ở zone `zone-a` thường chỉ attach được vào node thuộc zone đó. Pod dùng PVC này cần được lập lịch vào node tương thích.

StorageClass có thể dùng `volumeBindingMode: WaitForFirstConsumer` để trì hoãn việc cấp phát/bind volume đến khi có Pod sử dụng. Scheduler có thể phối hợp quyết định node với topology của volume, giúp tránh tạo disk ở zone không phù hợp với workload.

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: zonal-block
provisioner: csi.example.com
volumeBindingMode: WaitForFirstConsumer
allowVolumeExpansion: true
parameters:
  type: premium
```

Provisioner và parameter trong ví dụ là placeholder của một CSI driver. `WaitForFirstConsumer` không biến volume thành multi-zone; nó chỉ phối hợp thời điểm binding/provisioning với quyết định scheduling. Nếu Pod có node affinity hoặc topology constraint quá chặt, việc cấp phát vẫn có thể không tìm được vị trí phù hợp.

Với PV tĩnh hoặc volume có topology cố định, PV có thể chứa `nodeAffinity` để giới hạn node có thể sử dụng. Hãy kiểm tra topology của PV và StorageClass trước khi thay đổi node selector hoặc chuyển workload sang zone khác.

## Chọn chế độ truy cập theo kiểu workload

### Database hoặc workload một writer

Database chạy một instance thường dùng PVC RWO trên block storage. StatefulSet giúp mỗi replica có một PVC riêng thông qua `volumeClaimTemplates`, nhờ đó mỗi Pod có volume và vòng đời dữ liệu ổn định. Nếu chỉ chạy một writer, RWO thường là lựa chọn phù hợp khi driver hỗ trợ.

Ví dụ StatefulSet một replica với claim template RWO:

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: database
  namespace: production
spec:
  serviceName: database
  replicas: 1
  selector:
    matchLabels:
      app: database
  template:
    metadata:
      labels:
        app: database
    spec:
      containers:
        - name: database
          image: postgres:16
          volumeMounts:
            - name: data
              mountPath: /var/lib/postgresql/data
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes:
          - ReadWriteOnce
        storageClassName: fast-block
        resources:
          requests:
            storage: 50Gi
```

Nếu StatefulSet tăng replica, mỗi ordinal có PVC riêng. Đây thường là thiết kế đúng cho database cluster mà mỗi instance quản lý data directory riêng. Không nên gắn cùng một data directory của database vào nhiều replica và để các tiến trình tự ghi đồng thời nếu database không được thiết kế cho mô hình đó.

### Nhiều replica cùng đọc/ghi một tập file

Nếu nhiều Pod trên nhiều node cần cùng truy cập filesystem, chọn backend và CSI driver hỗ trợ RWX. Ví dụ điển hình là NFS hoặc dịch vụ shared file storage. Tất cả replica có thể mount cùng PVC, nhưng ứng dụng cần xử lý đồng thời và locking phù hợp.

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: shared-content
  namespace: production
spec:
  accessModes:
    - ReadWriteMany
  storageClassName: shared-filesystem
  resources:
    requests:
      storage: 100Gi
```

Deployment có thể mount claim này ở nhiều replica:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: content-api
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: content-api
  template:
    metadata:
      labels:
        app: content-api
    spec:
      containers:
        - name: api
          image: registry.example.com/content/api:v1.0.0
          volumeMounts:
            - name: content
              mountPath: /srv/content
      volumes:
        - name: content
          persistentVolumeClaim:
            claimName: shared-content
```

`shared-filesystem` phải được cấu hình với provisioner hỗ trợ RWX. Một PVC RWX có thể được mount bởi nhiều Pod, nhưng hiệu năng, cache consistency, file locking, quyền POSIX và giới hạn throughput phụ thuộc backend. Nếu ứng dụng cần transaction hoặc đồng bộ dữ liệu phức tạp, database hoặc object storage có thể phù hợp hơn việc chia sẻ file trực tiếp.

### Phân phối dữ liệu chỉ đọc

Khi nhiều node cần đọc cùng dữ liệu tĩnh, ROX có thể phù hợp nếu backend hỗ trợ. Một Pod cũng có thể mount volume ở chế độ chỉ đọc bằng `readOnly: true`:

```yaml
volumeMounts:
  - name: reference-data
    mountPath: /opt/reference
    readOnly: true
```

Thuộc tính này áp dụng cho mount của container. Nó giúp tránh ghi nhầm từ workload đó, nhưng không thay thế kiểm soát quyền ghi ở các client khác hoặc trên storage backend.

## Các giới hạn khác ngoài access mode

Access mode không phải yếu tố duy nhất quyết định volume có sử dụng được hay không. Cần xem xét đồng thời:

| Giới hạn | Ảnh hưởng | Cách kiểm tra |
|---|---|---|
| CSI driver không hỗ trợ mode | PVC không bind được hoặc provisioner từ chối yêu cầu. | Tài liệu driver, StorageClass và event của PVC. |
| Giới hạn attach trên node | Pod không thể gắn thêm volume dù node còn CPU/RAM. | `VolumeAttachment`, event Pod và giới hạn provider/driver. |
| Topology/zone | Volume không thể attach vào node ở zone khác. | PV `nodeAffinity`, StorageClass, node label và event. |
| Filesystem semantics | Nhiều writer có thể gặp race, cache hoặc locking không như mong muốn. | Tài liệu backend, kiểm thử ứng dụng và cơ chế lock. |
| Dung lượng và hiệu năng | Volume có thể đầy hoặc không đạt IOPS/throughput cần thiết. | PVC/PV capacity, metric storage và cảnh báo backend. |
| Quyền filesystem | Container không đọc/ghi được dù volume đã mount. | UID/GID, mode bit, ACL, `fsGroup` và log ứng dụng. |
| Trạng thái attach cũ | Pod mới chờ volume được detach khỏi node trước. | Event, `VolumeAttachment`, trạng thái node và log CSI. |
| VolumeMode không tương thích | Ứng dụng mong filesystem nhưng PVC cung cấp block hoặc ngược lại. | `volumeMode`, `volumeMounts` và `volumeDevices`. |

Nếu dùng `Filesystem`, Kubernetes hoặc CSI driver có thể format thiết bị mới theo filesystem mặc định được hỗ trợ. Nếu dùng `Block`, container nhận thiết bị thô và phải có ứng dụng hiểu định dạng block. Không thể thay đổi cách dùng bằng cách chỉ đổi tên `mountPath`.

## Chẩn đoán lỗi attach và mount

Khi Pod ở `Pending` hoặc báo `ContainerCreating` lâu, hãy kiểm tra theo thứ tự từ claim đến node:

```bash
# Xem trạng thái PVC và PV
kubectl get pvc -n production
kubectl get pv

# Xem yêu cầu và sự kiện của PVC
kubectl describe pvc database-data -n production

# Xem Pod, node được gán và sự kiện mount
kubectl get pods -n production -o wide
kubectl describe pod <pod-name> -n production

# Xem StorageClass và volume binding mode
kubectl get storageclass
kubectl describe storageclass fast-block

# Xem các VolumeAttachment nếu driver sử dụng attach
kubectl get volumeattachment
kubectl describe volumeattachment <attachment-name>
```

Các dấu hiệu thường gặp:

- **PVC `Pending`:** kiểm tra StorageClass, provisioner, access mode, dung lượng yêu cầu, quota và topology.
- **Pod có event `FailedAttachVolume` hoặc `Multi-Attach error`:** kiểm tra volume còn gắn ở node khác, RWO/RWOP, trạng thái node cũ và giới hạn attach.
- **Pod có event `FailedMount`:** kiểm tra CSI node plugin, filesystem, quyền truy cập, thiết bị và log kubelet/driver.
- **Pod đã chạy nhưng ứng dụng báo permission denied:** kiểm tra UID/GID, quyền thư mục, ACL và `fsGroup` nếu phù hợp.
- **Volume mount được nhưng dữ liệu không nhất quán:** kiểm tra số writer, file locking, cache và khả năng chia sẻ thực tế của backend.

Không xóa hoặc chỉnh sửa thủ công `VolumeAttachment`, PV hay dữ liệu backend chỉ để làm Pod chạy lại. Trước khi force-detach hoặc xóa volume, cần xác nhận node cũ không còn writer và hiểu chính sách phục hồi của storage provider. Thao tác sai có thể gây filesystem corruption hoặc mất dữ liệu.

## Quy trình chọn access mode

Khi thiết kế một workload mới, có thể đi theo trình tự sau:

1. Xác định số Pod cần truy cập cùng một volume và chúng có thể nằm trên nhiều node hay không.
2. Xác định số writer thực tế, có cần một Pod duy nhất, một node duy nhất hay nhiều node cùng ghi không.
3. Chọn access mode phù hợp: RWO cho một node, RWOP cho một Pod, ROX cho nhiều node chỉ đọc, RWX cho nhiều node đọc/ghi.
4. Xác minh CSI driver và storage backend hỗ trợ mode, filesystem, topology và attach pattern đó.
5. Kiểm tra giới hạn attach trên node, quota, dung lượng và hiệu năng.
6. Kiểm thử rollout, reschedule, node failure, detach/attach và khôi phục trước khi đưa vào production.
7. Thiết kế quyền filesystem và cơ chế đồng bộ dữ liệu ở tầng ứng dụng.

Một số câu hỏi giúp đánh giá nhanh:

- Nếu một Pod được thay thế trên node khác, volume có thể detach và attach lại trong thời gian chấp nhận được không?
- Nếu hai replica cùng mount volume, backend có hỗ trợ mô hình đó và ứng dụng có xử lý đồng thời an toàn không?
- Nếu volume chỉ được phép có một writer, có nên dùng RWOP để ràng buộc ở mức Pod không?
- Nếu nhiều replica chỉ cần đọc dữ liệu, có thể dùng ROX hoặc một cơ chế phân phối dữ liệu chỉ đọc không?
- Nếu volume bị giới hạn theo zone, scheduler và StorageClass có phối hợp để chọn node đúng topology không?

## Ghi nhớ

RWO cho phép đọc/ghi từ một node và có thể được nhiều Pod trên cùng node sử dụng; RWOP giới hạn ở một Pod; ROX cho phép nhiều node đọc; RWX cho phép nhiều node đọc/ghi. Khả năng thực tế phụ thuộc storage backend và CSI driver. Access mode không thay thế quyền filesystem hoặc cơ chế đồng bộ dữ liệu của ứng dụng.

Binding PVC thành công chưa đảm bảo volume đã attach và mount được. Cần xét topology, giới hạn attach, trạng thái detach, filesystem/block mode và quyền truy cập. Khi gặp lỗi, lần theo trạng thái PVC, PV, Pod, event và VolumeAttachment để xác định vấn đề nằm ở provision, attach, stage, mount hay ứng dụng sử dụng dữ liệu.
