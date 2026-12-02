# Phân biệt lớp ghi container, lưu trữ tạm và volume bền vững

Một Pod Kubernetes có thể tạo file trong filesystem của container, dùng thư mục tạm để trao đổi dữ liệu giữa các container, hoặc lưu dữ liệu cần tồn tại sau khi Pod bị thay thế. Ba nhu cầu này có vòng đời khác nhau. Nếu ghi nhầm dữ liệu quan trọng vào lớp ghi của container hoặc `emptyDir`, dữ liệu có thể biến mất khi container hoặc Pod được tạo lại.

Kubernetes cung cấp nhiều cơ chế lưu trữ: image layer và writable layer của container, local ephemeral storage của node, các volume gắn với vòng đời Pod, và PersistentVolume (PV) được quản lý thông qua PersistentVolumeClaim (PVC). Hiểu ranh giới của từng loại giúp chọn đúng nơi lưu cache, file tạm, log, dữ liệu chia sẻ và dữ liệu nghiệp vụ.

## 1. Ba lớp lưu trữ cần phân biệt

| Lớp lưu trữ | Ví dụ | Vòng đời dữ liệu | Phù hợp với |
| --- | --- | --- | --- |
| Lớp ghi của container (writable layer) | File ứng dụng ghi vào filesystem container nhưng không nằm trên volume mount | Gắn với một lần tạo container; mất khi container được tạo lại | File tạm riêng của tiến trình, dữ liệu có thể tái tạo |
| Lưu trữ tạm của Pod/node (ephemeral storage) | `emptyDir` trên đĩa node, container logs, writable layers | Có thể tồn tại qua container restart trong cùng Pod; thường mất khi Pod bị xóa khỏi node hoặc được tạo lại | Cache, scratch space, dữ liệu trung gian, log cục bộ |
| Volume bền vững | PVC gắn với PV, volume do CSI provision | Có thể tồn tại sau khi Pod bị xóa; phụ thuộc claim, reclaim policy và hệ thống lưu trữ | Database, file nghiệp vụ, dữ liệu cần phục hồi |

Không phải mọi volume đều bền vững. `emptyDir`, ConfigMap, Secret và một số volume tạm có vòng đời gắn với Pod. Từ “volume” chỉ cách đưa một nguồn dữ liệu vào filesystem của container; muốn dữ liệu tồn tại qua vòng đời Pod cần chọn loại volume và chính sách lưu trữ phù hợp.

## 2. Filesystem của container: image layer và writable layer

Container image thường được xây dựng từ nhiều filesystem layer. Các layer của image được dùng ở chế độ chỉ đọc. Khi runtime tạo container, nó thêm một **writable layer** riêng để tiến trình có thể tạo, sửa hoặc xóa file trong filesystem của container.

Ví dụ, nếu image chứa `/app/config.yaml` và tiến trình ghi file `/tmp/result.json`, thay đổi đó thường nằm trong writable layer của container, trừ khi đường dẫn được mount từ volume.

```mermaid
flowchart TB
    subgraph C[Filesystem của một container]
        W[Writable layer của container]
        I3[Image layer 3 - chỉ đọc]
        I2[Image layer 2 - chỉ đọc]
        I1[Image layer 1 - chỉ đọc]
        W --- I3
        I3 --- I2
        I2 --- I1
    end
    V[Volume được mount] --> M[Đường dẫn mount trong container]
```

Các layer image có thể được nhiều container dùng chung trên node theo cơ chế của runtime, nhưng writable layer thuộc từng container. Một container khác trong cùng Pod không tự động nhìn thấy file nằm trong writable layer của container đầu tiên. Muốn chia sẻ file, các container cần mount cùng một volume.

### Writable layer tồn tại bao lâu?

Writable layer gắn với instance container. Khi container thoát và kubelet yêu cầu runtime tạo container mới trong cùng Pod, container mới có writable layer mới. Pod có thể giữ nguyên UID, IP và volume, nhưng thay đổi chỉ nằm trong writable layer cũ sẽ không được giữ lại.

Khi Pod bị xóa hoặc được tạo lại trên node khác, writable layer cũ cũng không được chuyển sang Pod mới. Image layer vẫn có thể còn trong cache của node, nhưng cache image không phải nơi lưu dữ liệu ứng dụng.

### Không dùng writable layer làm nơi lưu dữ liệu cần giữ

Các dữ liệu sau không nên chỉ tồn tại trong writable layer:

- File upload của người dùng cần tải lại sau khi Pod restart.
- Database file, transaction log hoặc dữ liệu nghiệp vụ.
- Báo cáo đã tạo nhưng chưa được chuyển tới hệ thống lưu trữ khác.
- File cần được container sidecar hoặc Pod khác đọc.

Writable layer phù hợp với file tạm riêng của tiến trình, file có thể tái tạo từ image hoặc nguồn dữ liệu khác, và dữ liệu không cần chia sẻ. Nếu ứng dụng cần ghi dữ liệu bền vững, hãy mount PVC hoặc đẩy dữ liệu tới một dịch vụ lưu trữ bên ngoài.

## 3. Ephemeral storage: dữ liệu tạm trên node

Kubernetes gọi nhóm lưu trữ cục bộ có vòng đời tạm là **ephemeral storage**. Với cấu hình node phổ biến, các phần sử dụng local ephemeral storage bao gồm:

- Writable layer của container.
- Log do container ghi ra stdout/stderr và được node lưu cục bộ.
- Volume `emptyDir` dùng filesystem của node.

Những dữ liệu này thường tiêu thụ dung lượng đĩa của node. Chúng không có bảo đảm tồn tại sau khi Pod được thay thế hoặc node bị mất. Cần phân biệt local ephemeral storage với volume bền vững được cấp bởi hệ thống lưu trữ bên ngoài.

### emptyDir

`emptyDir` là volume tạm được tạo khi Pod được gán vào node. Volume tồn tại trong thời gian Pod còn ở node đó và được chia sẻ giữa các container trong Pod nếu cùng mount. Dữ liệu trong `emptyDir` vẫn còn khi một container trong Pod restart, nhưng bị xóa khi Pod bị loại khỏi node.

Ví dụ, container xử lý dữ liệu ghi file trung gian vào `/work`; sidecar đọc cùng thư mục để gửi kết quả tới object storage:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: report-worker
spec:
  restartPolicy: OnFailure
  containers:
    - name: generator
      image: example.com/reports/generator:1.0
      volumeMounts:
        - name: work
          mountPath: /work
    - name: uploader
      image: example.com/reports/uploader:1.0
      volumeMounts:
        - name: work
          mountPath: /work
  volumes:
    - name: work
      emptyDir:
        sizeLimit: 2Gi
```

Hai container nhìn thấy cùng nội dung tại `/work`. Nếu `generator` thoát lỗi và được kubelet khởi động lại theo `OnFailure`, dữ liệu đã ghi vào `emptyDir` vẫn còn để lần chạy mới hoặc `uploader` sử dụng. Khi Pod `report-worker` kết thúc và bị xóa, volume này cũng bị thu hồi.

`sizeLimit` đặt giới hạn dung lượng cho `emptyDir`; dung lượng thực tế còn phụ thuộc filesystem và tài nguyên node. Không nên xem `emptyDir` như một ổ đĩa độc lập có dung lượng luôn được bảo đảm.

### emptyDir dùng RAM (tmpfs)

Có thể khai báo `emptyDir.medium: Memory` để dùng tmpfs:

```yaml
volumes:
  - name: shared-memory
    emptyDir:
      medium: Memory
      sizeLimit: 512Mi
```

Volume này lưu dữ liệu trong bộ nhớ, không phải đĩa bền vững. Nội dung vẫn có vòng đời gắn với Pod, nhưng dung lượng sử dụng được tính vào memory của container ghi dữ liệu. Nếu không đặt `sizeLimit`, dung lượng có thể bị giới hạn bởi giới hạn bộ nhớ áp dụng cho Pod/node theo cấu hình. Dùng tmpfs cho dữ liệu tạm cần tốc độ cao nhưng phải tính vào ngân sách RAM và tránh ghi dữ liệu lớn ngoài dự kiến.

### Những volume tạm khác

| Loại | Mục đích | Vòng đời |
| --- | --- | --- |
| `configMap` | Cung cấp cấu hình từ ConfigMap | Được cập nhật theo cơ chế projection; không phải kho dữ liệu ứng dụng |
| `secret` | Cung cấp dữ liệu nhạy cảm cho container | Được quản lý bởi Kubernetes; không dùng thay cho kho lưu trữ dữ liệu nghiệp vụ |
| `projected` | Gộp nhiều nguồn như Secret, ConfigMap và service account token vào một thư mục | Theo vòng đời và cơ chế cập nhật của từng nguồn |
| `emptyDir` | Dữ liệu tạm dùng chung trong Pod | Bị xóa khi Pod rời node |
| CSI ephemeral volume | Volume tạm được CSI driver tạo theo yêu cầu của Pod | Vòng đời gắn với Pod theo hỗ trợ của driver |

Các volume cấu hình có thể được mount dưới dạng file nhưng không phải PersistentVolume. Chúng giúp đưa cấu hình hoặc credential vào container, không phải nơi lưu file do ứng dụng tạo ra lâu dài.

## 4. Quản lý dung lượng ephemeral storage

Node có dung lượng đĩa hữu hạn. Nếu container ghi log quá nhiều, writable layer tăng nhanh hoặc `emptyDir` không được giới hạn, node có thể rơi vào trạng thái `DiskPressure`. Kubelet có thể thu hồi Pod theo chính sách eviction để bảo vệ node.

Kubernetes cho phép khai báo request và limit cho `ephemeral-storage` giống như các tài nguyên khác:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: batch-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: batch-api
  template:
    metadata:
      labels:
        app: batch-api
    spec:
      containers:
        - name: api
          image: example.com/batch/api:1.0
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
              ephemeral-storage: 1Gi
            limits:
              cpu: "1"
              memory: 512Mi
              ephemeral-storage: 3Gi
```

`requests.ephemeral-storage` được scheduler dùng để tính khả năng đặt Pod lên node. `limits.ephemeral-storage` giới hạn lượng local ephemeral storage container được phép dùng theo cơ chế kubelet hỗ trợ. Khi vượt giới hạn, kubelet có thể evict Pod. Đây không phải quota cho PVC và cũng không giới hạn dung lượng của volume mạng bền vững.

Với volume `emptyDir`, có thể khai báo `sizeLimit` riêng. Cần tính cả writable layer, log và các `emptyDir` vào tổng dung lượng node. Log rotation, dọn file tạm và giới hạn kích thước cache giúp tránh tiêu thụ hết đĩa.

### DiskPressure và eviction

Kubelet theo dõi các tín hiệu như dung lượng filesystem, inode và mức sử dụng ephemeral storage. Khi ngưỡng eviction bị vượt, node có thể chuyển condition `DiskPressure` và kubelet có thể evict Pod. Pod bị evict có trạng thái kết thúc; controller của Deployment hoặc StatefulSet có thể tạo Pod thay thế, nhưng file tạm cục bộ của Pod cũ không được chuyển sang Pod mới.

Kubelet ưu tiên eviction dựa trên việc mức sử dụng có vượt request hay không, priority của Pod và mức sử dụng tương đối so với request, cùng các ngưỡng eviction đã cấu hình. QoS class có liên quan đến cách Pod được bảo vệ tài nguyên nhưng không thay thế các tiêu chí eviction này. Vì vậy, request/limit hợp lý và dọn dẹp dữ liệu tạm là một phần của thiết kế workload, không chỉ là tối ưu dung lượng.

## 5. Volume trong Pod: tách dữ liệu khỏi container

Volume là nguồn lưu trữ được khai báo ở cấp Pod và mount vào một hoặc nhiều container. Mỗi container có thể mount volume vào đường dẫn riêng, có thể mount read-only hoặc read-write tùy loại volume và cấu hình.

Điểm quan trọng: volume tồn tại độc lập với vòng đời của container trong cùng Pod. Khi container restart, volume vẫn được gắn với Pod. Nhưng vòng đời volume phụ thuộc loại volume:

- `emptyDir` bị xóa khi Pod bị xóa khỏi node.
- ConfigMap/Secret phản ánh nguồn cấu hình được Kubernetes quản lý.
- PVC tham chiếu tới PersistentVolume và có thể tồn tại sau khi Pod bị xóa.
- `hostPath` trỏ vào filesystem của node; dữ liệu gắn với node đó và không tự di chuyển sang node khác.

### hostPath

`hostPath` mount một đường dẫn từ filesystem của node vào Pod. Nó có thể hữu ích cho agent cần đọc log hoặc dữ liệu node, nhưng có rủi ro về bảo mật và khả năng di chuyển workload.

Nếu Pod bị thay thế trên node khác, cùng đường dẫn có thể chứa dữ liệu khác hoặc không tồn tại. `hostPath` không phải cách thay thế PVC cho dữ liệu cần tồn tại độc lập với node. Chỉ dùng khi có lý do rõ ràng, giới hạn đường dẫn và quyền mount, ưu tiên read-only nếu workload chỉ cần đọc.

## 6. PersistentVolume và PersistentVolumeClaim

Kubernetes tách yêu cầu lưu trữ của ứng dụng khỏi chi tiết triển khai của hệ thống lưu trữ thông qua hai đối tượng:

- **PersistentVolume (PV):** đại diện cho một tài nguyên lưu trữ trong cluster. PV có thể được tạo thủ công hoặc provision động thông qua StorageClass và CSI driver.
- **PersistentVolumeClaim (PVC):** yêu cầu lưu trữ của workload trong một namespace, mô tả dung lượng, access mode và StorageClass mong muốn.

Khi PVC được tạo, Kubernetes tìm PV phù hợp hoặc yêu cầu provisioner tạo PV mới. Khi claim được bind, Pod tham chiếu PVC và mount volume vào container.

```mermaid
flowchart TD
    A[Ứng dụng khai báo PVC] --> B[StorageClass / Provisioner]
    B --> C[CSI driver cấp volume]
    C --> D[PersistentVolume]
    D --> E[PVC được bind với PV]
    E --> F[Pod tham chiếu PVC]
    F --> G[Kubelet / CSI node plugin mount volume]
    G --> H[Container đọc và ghi dữ liệu]
```

PV và PVC tách biệt việc yêu cầu dữ liệu với cách hệ thống lưu trữ thực hiện attach/mount. Khi Pod bị xóa, PVC thường vẫn còn; nếu Pod mới dùng lại PVC đó và volume có thể được gắn vào node mới, dữ liệu có thể được tiếp tục sử dụng.

### Ví dụ PVC và Pod

Tạo claim 20 GiB:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: app-data
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 20Gi
  storageClassName: fast-ssd
```

Pod sử dụng claim:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: app-with-data
spec:
  containers:
    - name: app
      image: example.com/apps/data-writer:1.0
      volumeMounts:
        - name: data
          mountPath: /var/lib/app
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: app-data
```

`fast-ssd` là tên StorageClass ví dụ; cluster phải có StorageClass và CSI provisioner tương ứng. Nếu claim không được bind hoặc volume không thể attach/mount, Pod có thể ở `Pending` hoặc gặp lỗi mount. Hãy kiểm tra PVC, PV, StorageClass và events.

## 7. StorageClass và cấp phát động

StorageClass mô tả cách provisioner tạo volume, ví dụ loại ổ đĩa, hiệu năng, mã hóa, topology hoặc chính sách reclaim. Khi PVC chỉ định `storageClassName`, Kubernetes sử dụng provisioner tương ứng để cấp phát volume nếu không có PV tĩnh phù hợp.

| Thành phần | Vai trò |
| --- | --- |
| StorageClass | Định nghĩa lớp lưu trữ và tham số cho provisioner |
| CSI controller plugin | Thực hiện các thao tác quản lý volume như create, delete, attach tùy driver |
| CSI node plugin | Thực hiện thao tác tại node như stage, publish hoặc unpublish volume |
| PersistentVolume | Đại diện volume được cấp phát và trạng thái binding trong Kubernetes |
| PersistentVolumeClaim | Yêu cầu storage của ứng dụng |

### Immediate và WaitForFirstConsumer

Trường `volumeBindingMode` ảnh hưởng thời điểm volume được provision hoặc bind:

- **`Immediate`:** provision/bind volume ngay khi PVC được tạo. Cách này đơn giản nhưng có thể tạo volume ở topology không phù hợp với node cuối cùng của Pod nếu storage có ràng buộc zone.
- **`WaitForFirstConsumer`:** trì hoãn provision/bind cho tới khi có Pod sử dụng claim. Scheduler có thể phối hợp quyết định node với topology của volume để chọn vị trí phù hợp.

Ví dụ StorageClass:

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: fast-ssd
provisioner: csi.example.com
volumeBindingMode: WaitForFirstConsumer
reclaimPolicy: Delete
allowVolumeExpansion: true
```

Tên provisioner là placeholder; hãy dùng CSI driver thực tế. `reclaimPolicy: Delete` có nghĩa volume backend có thể bị xóa khi PV được giải phóng theo quy trình reclaim. Với dữ liệu quan trọng, cần hiểu rõ chính sách của storage backend và backup trước khi dùng chính sách xóa.

## 8. Access modes và khả năng gắn volume

PVC khai báo access mode để mô tả cách volume cần được gắn. Các mode thường gặp:

| Access mode | Ý nghĩa tổng quát |
| --- | --- |
| `ReadWriteOnce` (RWO) | Volume có thể được mount read-write bởi một node tại một thời điểm; nhiều Pod trên cùng node vẫn có thể cùng dùng tùy driver |
| `ReadOnlyMany` (ROX) | Volume có thể được mount read-only bởi nhiều node |
| `ReadWriteMany` (RWX) | Volume có thể được mount read-write bởi nhiều node |
| `ReadWriteOncePod` (RWOP) | Volume được mount read-write bởi một Pod trong cluster; cần CSI support phù hợp |

Access mode mô tả khả năng và điều kiện binding/mount được hỗ trợ; nó không phải lúc nào cũng là cơ chế khóa ghi ở tầng filesystem hoặc database. Đặc biệt, RWO không đồng nghĩa chỉ một Pod được truy cập volume. Nếu cần ngăn nhiều writer đồng thời, hãy dùng access mode phù hợp, cơ chế khóa và kiến trúc ứng dụng đúng với storage backend.

Không phải mọi CSI driver đều hỗ trợ mọi access mode. Hãy kiểm tra ma trận hỗ trợ của driver trước khi thiết kế workload cần mount volume đồng thời trên nhiều node.

## 9. Vòng đời dữ liệu khi container và Pod thay đổi

| Sự kiện | Writable layer | `emptyDir` | PVC/PV |
| --- | --- | --- | --- |
| Container trong Pod restart | Mất khi container mới được tạo | Còn trong Pod hiện tại | Còn nếu volume vẫn được gắn với Pod |
| Một container trong Pod bị thay thế | Layer của container mới là layer mới | Container mới có thể mount lại cùng volume | Container mới có thể mount lại cùng PVC |
| Pod bị xóa khỏi node | Bị thu hồi cùng container | Bị xóa | PVC/PV thường vẫn tồn tại theo chính sách lưu trữ |
| Pod được tạo lại trên node khác | Không mang layer cũ sang node mới | Không mang `emptyDir` cũ sang Pod mới | Có thể gắn lại volume nếu backend, topology và driver cho phép |
| Node mất hoàn toàn | Dữ liệu local có thể mất | Dữ liệu local có thể mất | Phụ thuộc volume nằm trên storage backend nào và khả năng phục hồi của backend |

```mermaid
flowchart TD
    A[Container đang chạy trong Pod] --> B{Container restart?}
    B -->|Có| C[Writable layer mới]
    B -->|Không| D{Pod bị xóa?}
    C --> E[emptyDir và PVC vẫn gắn với Pod]
    E --> D
    D -->|Có| F[emptyDir và writable layer bị thu hồi]
    D -->|Không| G[Pod tiếp tục dùng volume]
    F --> H{PVC còn tồn tại?}
    H -->|Có| I[Pod mới có thể mount lại PVC]
    H -->|Không| J[Không còn claim để tái sử dụng volume theo cách này]
```

Việc PVC còn tồn tại không tự bảo đảm dữ liệu được bảo vệ trước mọi sự cố. Nếu volume là local storage trên node bị mất, dữ liệu có thể mất cùng node. Nếu backend là hệ thống lưu trữ phân tán hoặc cloud block/file storage, khả năng phục hồi phụ thuộc kiến trúc, replication, snapshot và chính sách của nhà cung cấp.

## 10. Reclaim policy, xóa claim và bảo vệ dữ liệu

Khi PVC được giải phóng, PV áp dụng reclaim policy:

- **`Retain`:** giữ PV và dữ liệu backend để quản trị viên xử lý thủ công hoặc tái sử dụng theo quy trình an toàn.
- **`Delete`:** yêu cầu provisioner xóa volume backend cùng tài nguyên PV khi điều kiện reclaim được đáp ứng.

Chính sách reclaim không thay thế backup. Một lệnh xóa PVC có thể dẫn đến xóa volume backend nếu PV dùng `Delete`. Trước khi xóa claim, scale down StatefulSet hoặc thay StorageClass, cần xác minh claim đang chứa dữ liệu nào và chính sách reclaim thực tế.

Với StatefulSet dùng `volumeClaimTemplates`, mỗi ordinal thường có PVC riêng. Khi scale down hoặc xóa StatefulSet, PVC thường được giữ lại theo mặc định để bảo vệ dữ liệu; hành vi retention có thể được điều chỉnh bằng `persistentVolumeClaimRetentionPolicy` trên phiên bản Kubernetes hỗ trợ. Cần kiểm tra chính sách cụ thể trước khi xóa tài nguyên.

Snapshot, backup và restore là quy trình riêng. CSI snapshot có thể cung cấp điểm khôi phục theo khả năng của driver, nhưng snapshot nhất quán ứng dụng có thể cần freeze hoặc phối hợp với database. Hãy thường xuyên thử restore thay vì chỉ xác nhận backup job đã chạy.

## 11. Chọn nơi lưu dữ liệu theo yêu cầu

| Dữ liệu | Lựa chọn thường phù hợp | Lý do |
| --- | --- | --- |
| File tạm có thể tạo lại khi container restart | Writable layer hoặc `/tmp` trong container | Đơn giản, riêng cho container; chấp nhận mất khi container được tạo lại |
| File trung gian cần tồn tại khi container restart trong cùng Pod | `emptyDir` | Vòng đời dài hơn container nhưng vẫn gắn với Pod |
| Cache dùng chung giữa các container trong Pod | `emptyDir` | Các container mount chung volume |
| Cache có thể tải lại nhưng cần tồn tại qua Pod replacement | PVC hoặc cache service bên ngoài tùy nhu cầu | Có thể gắn lại hoặc dùng dịch vụ cache chuyên dụng |
| Database và file nghiệp vụ | PVC/PV hoặc dịch vụ lưu trữ/database bên ngoài | Tách dữ liệu khỏi vòng đời container và Pod |
| Log cần tìm kiếm tập trung | Gửi tới logging backend | Không phụ thuộc dung lượng local node và dễ truy vấn tập trung |
| Cấu hình và credential | ConfigMap, Secret hoặc external secret manager | Tách cấu hình khỏi image và quản lý theo nguồn riêng |
| File trên host cần agent đọc | `hostPath` giới hạn quyền hoặc giải pháp logging node | Dữ liệu nằm trên node; cần chấp nhận ràng buộc node và bảo mật |

Không phải dữ liệu nào cũng cần PVC. Lưu cache có thể tái tạo vào volume bền vững làm tăng chi phí và phức tạp; ngược lại, lưu database vào `emptyDir` hoặc writable layer có thể gây mất dữ liệu khi Pod được thay thế.

## 12. Chẩn đoán lỗi lưu trữ

Khi Pod không ghi được file, mất dữ liệu sau restart hoặc bị evict, hãy xác định file nằm ở lớp nào và vòng đời nào đã kết thúc.

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| File biến mất sau container restart | File nằm trong writable layer của container | Kiểm tra `volumeMounts`, mount path và log container trước/sau restart |
| File còn sau container restart nhưng mất sau Pod replacement | Dữ liệu nằm trong `emptyDir` hoặc storage cục bộ của Pod | Kiểm tra `volumes`, Pod UID và nơi file được mount |
| PVC ở trạng thái `Pending` | Không có PV phù hợp, StorageClass sai hoặc provisioner/CSI lỗi | `kubectl describe pvc`; kiểm tra StorageClass, events và CSI controller |
| Pod `Pending` do volume topology | Volume bị ràng buộc zone/node hoặc chưa attach được | Kiểm tra PVC/PV, `volumeBindingMode`, node topology và Pod events |
| Pod có `FailedMount` hoặc `FailedAttachVolume` | CSI node/controller plugin, quyền hoặc backend storage lỗi | `kubectl describe pod`; xem VolumeAttachment và log CSI |
| Node có `DiskPressure` | Log, writable layer hoặc `emptyDir` dùng quá nhiều đĩa | `kubectl describe node`; kiểm tra ephemeral-storage và dung lượng filesystem |
| Pod bị evict vì ephemeral storage | Dùng vượt limit hoặc node vượt ngưỡng eviction | Kiểm tra Pod status/events, request/limit, log và `emptyDir` usage |
| Nhiều Pod không mount được RWX | CSI driver hoặc backend không hỗ trợ access mode yêu cầu | Kiểm tra access mode, StorageClass và tài liệu CSI driver |

Các lệnh hữu ích:

```bash
# Xem Pod, volume và sự kiện
kubectl get pods -A -o wide
kubectl describe pod <pod-name>
kubectl get events -A --sort-by=.metadata.creationTimestamp

# Kiểm tra claim, volume và lớp lưu trữ
kubectl get pvc -A
kubectl get pv
kubectl get storageclass
kubectl describe pvc <pvc-name>

# Kiểm tra trạng thái node và dung lượng tạm
kubectl describe node <node-name>

# Xem dung lượng từ bên trong container
kubectl exec <pod-name> -- df -h
kubectl exec <pod-name> -- du -sh /tmp /work /var/lib/app
```

Lệnh `df` và `du` cần đường dẫn thực tế có trong image. Container tối giản có thể không cài các công cụ này; khi đó dùng ephemeral debug container hoặc công cụ quan sát node theo quy trình vận hành của cluster.

## 13. Những nhầm lẫn thường gặp

- **Container restart thì toàn bộ volume của Pod bị xóa:** không đúng. Writable layer bị tạo mới, nhưng volume như `emptyDir` và PVC vẫn gắn với Pod.
- **`emptyDir` là persistent storage vì tồn tại qua container restart:** không đúng. Nó bị xóa khi Pod bị xóa khỏi node.
- **Mọi volume đều bền vững:** không đúng. Vòng đời phụ thuộc loại volume; ConfigMap, Secret và `emptyDir` không phải kho dữ liệu nghiệp vụ bền vững.
- **PVC là dữ liệu và PV chỉ là tên gọi khác:** không đúng. PVC là yêu cầu của ứng dụng; PV đại diện tài nguyên lưu trữ được bind với claim.
- **Pod bị xóa thì PVC tự động bị xóa:** không đúng trong trường hợp thông thường. PVC thường độc lập với Pod; StatefulSet còn có cơ chế retention riêng trên các phiên bản hỗ trợ.
- **ReadWriteOnce nghĩa là chỉ một Pod được mount:** không chính xác. RWO thường giới hạn mount read-write ở một node; nhiều Pod trên cùng node có thể cùng sử dụng tùy driver. RWOP mới giới hạn ở một Pod.
- **PVC còn thì dữ liệu chắc chắn an toàn khi node mất:** không đúng nếu backend là local storage hoặc hệ thống lưu trữ không có khả năng phục hồi phù hợp.
- **Tăng ephemeral-storage limit giải quyết mọi lỗi DiskPressure:** không đúng nếu node không có dung lượng trống hoặc log/file tạm tiếp tục tăng.
- **Backup và snapshot là một:** không hoàn toàn. Snapshot là một cơ chế tạo điểm lưu trữ; backup cần quy trình bảo vệ, giữ bản sao và thử phục hồi phù hợp với ứng dụng.

## Tự kiểm tra

**Tình huống 1:** Một container ghi file `/tmp/result.csv`, sau đó bị restart trong cùng Pod. Vì sao file có thể biến mất? Nếu cần giữ file qua lần restart đó nhưng không cần giữ sau khi Pod bị xóa, nên dùng loại volume nào?

**Tình huống 2:** Một Pod có hai container cần chia sẻ file trung gian. File phải tồn tại khi một container restart nhưng có thể mất khi Pod được tạo lại. Hãy chọn volume và giải thích vòng đời.

**Tình huống 3:** Một database chạy trong Deployment ghi dữ liệu vào writable layer. Khi Pod được thay thế trên node khác, điều gì xảy ra và nên thay đổi thiết kế ra sao?

**Tình huống 4:** PVC ở trạng thái `Pending`, dù cluster còn nhiều CPU và bộ nhớ. Vì sao scheduler không thể tự giải quyết bằng tài nguyên compute còn trống?

**Tình huống 5:** Node chuyển `DiskPressure` và Pod bị evict. Những loại dữ liệu nào có thể đã tiêu thụ local ephemeral storage, và cần giới hạn/giám sát chúng thế nào?

Gợi ý trả lời:

1. File nằm trong writable layer của container; container mới có layer mới. Dùng `emptyDir` nếu cần tồn tại qua container restart nhưng không cần tồn tại sau khi Pod bị xóa.
2. Dùng `emptyDir` và mount vào cả hai container. Volume tồn tại trong vòng đời Pod, độc lập với vòng đời từng container.
3. Dữ liệu trong writable layer không được mang sang Pod mới và có nguy cơ mất. Dùng PVC/PV hoặc database/storage service bên ngoài; thiết kế backup, restore và chính sách truy cập phù hợp.
4. CPU và bộ nhớ không thay thế tài nguyên lưu trữ. PVC cần PV phù hợp hoặc provisioner hoạt động; StorageClass, topology, access mode và CSI driver phải đáp ứng yêu cầu.
5. Writable layer, container logs và `emptyDir` trên đĩa node có thể tiêu thụ ephemeral storage. Khai báo requests/limits, `emptyDir.sizeLimit`, cấu hình log rotation, dọn cache và theo dõi DiskPressure.

Khi chọn nơi lưu dữ liệu, hãy hỏi dữ liệu cần tồn tại qua **container restart**, **Pod replacement** hay cả **node failure**. Writable layer chỉ gắn với container; `emptyDir` gắn với Pod; PVC/PV tách dữ liệu khỏi Pod nhưng độ bền cuối cùng vẫn phụ thuộc storage backend, reclaim policy, backup và khả năng phục hồi.
