# Phân biệt xóa workload với xóa dữ liệu và chính sách giữ lại

Trong module `DEVOPS_ORCHESTRATION_FUNDAMENTALS`, người vận hành cần hiểu rằng vòng đời của workload và vòng đời của dữ liệu lưu trữ là hai việc có liên quan nhưng không đồng nhất. Xóa một Deployment thường làm các Pod do nó quản lý kết thúc; thao tác đó không mặc nhiên xóa PersistentVolumeClaim (PVC) độc lập mà Pod đang sử dụng. Ngược lại, xóa PVC có thể giải phóng PersistentVolume (PV) và thậm chí yêu cầu hệ thống lưu trữ bên ngoài xóa volume thật, tùy `reclaimPolicy`.

Để tránh mất dữ liệu ngoài ý muốn, cần lần theo toàn bộ quan hệ từ container và Pod tới PVC, PV, StorageClass, CSI provisioner và thiết bị lưu trữ. Cũng cần phân biệt chính sách giữ PVC của StatefulSet, chính sách thu hồi PV, chính sách giữ snapshot và bản sao lưu. Mỗi chính sách điều khiển một đối tượng và một giai đoạn khác nhau.

## 1. Workload và dữ liệu có vòng đời khác nhau

Workload mô tả cách ứng dụng chạy: image, số replica, cấu hình, tài nguyên và Pod template. Dữ liệu có thể nằm ở nhiều nơi với thời hạn tồn tại khác nhau:

- **Container writable layer:** dữ liệu ghi vào filesystem riêng của container. Nó gắn với vòng đời container và không phải nơi lưu dữ liệu nghiệp vụ cần tồn tại lâu dài.
- **`emptyDir`:** volume tạm được tạo khi Pod được gán vào node. Các container trong Pod có thể cùng mount volume này; dữ liệu tồn tại qua lần restart container khi Pod vẫn còn, nhưng mất khi Pod bị xóa khỏi node.
- **`hostPath`:** đường dẫn trên filesystem của node. Dữ liệu gắn với node cụ thể, không tự di chuyển theo Pod khi Pod được lập lịch sang node khác.
- **PVC/PV:** cách Kubernetes yêu cầu và đại diện cho lưu trữ bền vững. PVC có vòng đời riêng với Pod và có thể tiếp tục tồn tại sau khi workload bị xóa.
- **Snapshot/backup:** bản sao tại một thời điểm hoặc bản sao phục hồi được quản lý theo chính sách riêng; chúng không tự động tồn tại chỉ vì PV còn tồn tại.

Ví dụ, một Deployment `orders-api` có ba Pod cùng mount PVC `orders-data`. Khi xóa Deployment, các Pod kết thúc và volume được tháo khỏi node theo quy trình của CSI. PVC vẫn tồn tại nếu không có cơ chế khác xóa nó. Nếu sau đó người vận hành xóa PVC, PV và thiết bị lưu trữ phía sau có thể được giữ lại hoặc xóa theo reclaim policy.

```mermaid
flowchart TD
    W[Deployment hoặc StatefulSet] --> P[Pod]
    P --> C[Container]
    C --> L[Writable layer của container]
    P --> E[emptyDir / volume tạm]
    P --> Q[PersistentVolumeClaim]
    Q --> V[PersistentVolume]
    V --> B[Storage backend]
    V --> R{reclaimPolicy}
    R -->|Retain| K[Giữ lại PV/backend để xử lý thủ công]
    R -->|Delete| D[Xóa PV và backend theo provisioner]
```

Sơ đồ cho thấy xóa workload ở phía trên không đồng nghĩa tự động đi hết chuỗi tới backend. Quyết định xóa dữ liệu bền vững thường phát sinh khi PVC được xóa và PV chuyển sang giai đoạn thu hồi.

## 2. Container, Pod và volume tạm

Filesystem ghi được của container thuộc về container instance. Nếu container bị thay thế, dữ liệu chỉ nằm trong writable layer không nên được xem là bền vững. Khi cần chia sẻ file tạm giữa các container trong cùng Pod, có thể dùng `emptyDir`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: report-job
spec:
  containers:
    - name: generator
      image: ghcr.io/example/report-generator:1.0.0
      volumeMounts:
        - name: scratch
          mountPath: /work
    - name: uploader
      image: ghcr.io/example/uploader:1.0.0
      volumeMounts:
        - name: scratch
          mountPath: /work
  volumes:
    - name: scratch
      emptyDir: {}
```

Hai container nhìn thấy cùng nội dung tại `/work`. Nếu container `generator` restart trong khi Pod vẫn tồn tại, `emptyDir` vẫn còn. Khi Pod bị xóa và được tạo lại, Pod mới nhận một `emptyDir` mới; dữ liệu cũ không được khôi phục. Nếu Pod bị mất cùng node, dữ liệu tạm cũng có thể mất.

`hostPath` còn phụ thuộc mạnh hơn vào node. Một Pod được tạo lại trên node khác có thể thấy một thư mục khác hoặc không có thư mục đó. Không dùng `emptyDir` hay `hostPath` làm nơi duy nhất lưu database, đơn hàng hoặc dữ liệu cần khôi phục sau sự cố node.

## 3. PVC và PV tách yêu cầu khỏi tài nguyên lưu trữ

PersistentVolumeClaim là yêu cầu lưu trữ do namespace sử dụng. PersistentVolume là tài nguyên lưu trữ được cluster quản lý và có thể đại diện cho volume do quản trị viên tạo sẵn hoặc do provisioner cấp phát động.

- **PVC:** mô tả dung lượng, access mode, StorageClass và đôi khi các thuộc tính khác mà workload cần.
- **PV:** mô tả tài nguyên lưu trữ thực tế mà PVC được bind tới, gồm capacity, access mode, driver/volume source và reclaim policy.
- **StorageClass:** mô tả cách cấp phát động, provisioner, tham số backend, reclaim policy mặc định cho PV được cấp phát qua class và chế độ binding.
- **CSI driver:** kết nối Kubernetes với hệ thống lưu trữ, thực hiện các thao tác như provision, attach, mount, unmount, detach và snapshot khi driver hỗ trợ.

PVC và PV có quan hệ bind. Khi PVC đã bind tới PV, Pod tham chiếu PVC để mount volume. Pod không cần biết chi tiết backend là SAN, cloud disk, NAS hay hệ thống lưu trữ phân tán.

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: orders-data
  namespace: shop
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: durable-retain
  resources:
    requests:
      storage: 20Gi
```

PVC trên yêu cầu 20 GiB và dùng StorageClass `durable-retain`. Nó chưa tự xác định dữ liệu sẽ bị xóa hay giữ lại khi claim được xóa; chính sách thu hồi của PV được cấp phát mới là yếu tố quan trọng ở giai đoạn đó.

## 4. Xóa Deployment có xóa PVC không?

Trong trường hợp thông thường, PVC được tạo độc lập và được Pod tham chiếu qua `persistentVolumeClaim`. Deployment quản lý ReplicaSet và các Pod; nó không mặc nhiên sở hữu PVC đó. Vì vậy, xóa Deployment thường xóa các Pod thuộc workload nhưng để PVC lại.

Ví dụ:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: shop
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: ghcr.io/example/orders-api:1.0.0
          volumeMounts:
            - name: data
              mountPath: /var/lib/orders
      volumes:
        - name: data
          persistentVolumeClaim:
            claimName: orders-data
```

Khi chạy `kubectl delete deployment orders-api -n shop`, Deployment và các Pod do nó quản lý sẽ được xóa theo propagation policy. PVC `orders-data` vẫn tồn tại vì chỉ được Pod tham chiếu, không phải tài nguyên con mặc định của Deployment. Nếu tạo lại Deployment với cùng claim, Pod mới có thể mount lại PVC đó khi volume và node đáp ứng các điều kiện.

Có ngoại lệ do công cụ hoặc controller khác tạo quan hệ sở hữu. Helm chart, operator hoặc script triển khai có thể chủ động xóa PVC khi gỡ release; finalizer hoặc owner reference cũng có thể thay đổi hành vi. Luôn kiểm tra manifest và quy trình quản lý tài nguyên thực tế trước khi giả định claim sẽ được giữ lại.

## 5. StatefulSet và PVC được tạo từ volumeClaimTemplates

StatefulSet thường dùng `volumeClaimTemplates` để cấp một PVC riêng cho mỗi Pod ordinal. Ví dụ ba replica có thể tạo các claim như `data-db-0`, `data-db-1` và `data-db-2`. Mỗi Pod có định danh và volume riêng.

Mặc định, PVC được tạo từ `volumeClaimTemplates` được giữ lại khi StatefulSet scale down hoặc bị xóa. Kubernetes cho phép cấu hình `persistentVolumeClaimRetentionPolicy` để chọn hành vi khi StatefulSet bị xóa (`whenDeleted`) hoặc khi giảm replica (`whenScaled`), với giá trị `Retain` hoặc `Delete` trên các phiên bản hỗ trợ trường này.

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: database
  namespace: shop
spec:
  serviceName: database-peers
  replicas: 3
  persistentVolumeClaimRetentionPolicy:
    whenDeleted: Retain
    whenScaled: Retain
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
          image: ghcr.io/example/database:16
          volumeMounts:
            - name: data
              mountPath: /var/lib/database
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes:
          - ReadWriteOnce
        storageClassName: durable-retain
        resources:
          requests:
            storage: 50Gi
```

Trong ví dụ, mỗi Pod có claim riêng và chính sách giữ PVC khi StatefulSet bị xóa hoặc giảm replica. Nếu đổi một trong hai trường sang `Delete`, PVC tương ứng có thể bị xóa ở sự kiện vòng đời đó; sau đó reclaim policy của PV mới quyết định cách xử lý PV/backend. Hai lớp chính sách này cần được đọc cùng nhau.

Trước khi dùng `persistentVolumeClaimRetentionPolicy`, cần xác nhận phiên bản Kubernetes và schema API của cluster hỗ trợ trường này. Nếu trường không được hỗ trợ, manifest có thể bị từ chối hoặc cấu hình không có hiệu lực như mong đợi.

## 6. `reclaimPolicy`: điều gì xảy ra sau khi PVC bị xóa?

Khi PVC được xóa và không còn được bảo vệ vì đang được Pod sử dụng, PV bind tới claim đó chuyển sang giai đoạn released. `persistentVolumeReclaimPolicy` trên PV quyết định cách xử lý tài nguyên lưu trữ:

| Reclaim policy | Hành vi khái quát | Khi phù hợp |
|---|---|---|
| `Retain` | Giữ PV và dữ liệu backend để quản trị viên xử lý thủ công; PV thường chuyển sang trạng thái `Released` | Dữ liệu quan trọng, cần kiểm tra hoặc tái sử dụng có kiểm soát |
| `Delete` | Xóa PV và yêu cầu provisioner/CSI driver xóa tài nguyên lưu trữ bên ngoài nếu hỗ trợ | Volume có thể được hủy cùng claim theo vòng đời đã định |
| `Recycle` | Cơ chế tái sử dụng đơn giản cũ; đã deprecated và không còn là lựa chọn nên dùng | Tránh dùng trong thiết kế mới |

Với PV được cấp phát động, reclaim policy thường được lấy từ StorageClass tại thời điểm tạo PV. Nếu StorageClass không khai báo `reclaimPolicy`, giá trị mặc định của StorageClass là `Delete`. PV tạo thủ công có thể có chính sách khác; cần xem trực tiếp PV thay vì suy ra chỉ từ PVC.

Ví dụ StorageClass yêu cầu giữ lại volume khi PVC bị xóa:

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: durable-retain
provisioner: csi.example.com
reclaimPolicy: Retain
volumeBindingMode: WaitForFirstConsumer
allowVolumeExpansion: true
```

`csi.example.com` là tên minh họa; cần thay bằng provisioner thực tế của cluster. `WaitForFirstConsumer` trì hoãn binding/provisioning cho tới khi có Pod sử dụng claim, giúp lựa chọn volume phù hợp topology của Pod. Trường này không quyết định giữ hay xóa dữ liệu; `reclaimPolicy` mới đảm nhiệm phần đó.

## 7. Phân biệt Retain và Delete ở tầng backend

Với `Retain`, khi claim bị xóa, Kubernetes không tự động xóa dữ liệu backend. PV thường ở trạng thái `Released` và vẫn giữ thông tin về claim cũ. Quản trị viên cần kiểm tra dữ liệu, quyết định có phục hồi hoặc tái sử dụng không, rồi thực hiện quy trình làm sạch và tái cấp phát phù hợp. Không nên chỉ tạo PVC mới và kỳ vọng nó tự bind vào PV cũ nếu claim reference và trạng thái PV chưa được xử lý.

Với `Delete`, sau khi PVC được xóa, controller/provisioner thực hiện xóa PV và yêu cầu CSI driver xóa volume thực tế nếu backend hỗ trợ. Khi thao tác thành công, dữ liệu trên volume có thể không còn khôi phục được bằng cách tạo PVC mới. Kết quả cuối cùng phụ thuộc driver và hệ thống lưu trữ; cần kiểm tra sự kiện và trạng thái backend khi xóa thất bại.

Reclaim policy không thay thế backup. `Retain` giữ volume sau khi claim mất, nhưng không bảo vệ khỏi hỏng thiết bị, lỗi người dùng, ransomware hoặc thao tác xóa backend thủ công. `Delete` có thể là hành vi mong muốn cho dữ liệu tạm, nhưng phải có backup nếu dữ liệu cần khôi phục.

## 8. Xóa namespace và các tác động dây chuyền

PVC là tài nguyên namespaced. Khi xóa namespace, các PVC trong namespace cũng bị xóa theo quá trình xóa tài nguyên namespaced. PV là tài nguyên cluster-scoped, nên không bị xóa đơn giản chỉ vì namespace biến mất; tuy nhiên, khi PVC bị xóa, reclaim policy của PV có thể kích hoạt việc xóa PV/backend.

Do đó, lệnh xóa namespace có thể dẫn tới mất dữ liệu lưu trữ nếu PVC trong namespace bind tới PV có reclaim policy `Delete`. Với `Retain`, dữ liệu backend có thể còn lại nhưng cần quản trị viên xử lý PV đã released. Xóa namespace sản xuất cần được xem là thao tác có thể ảnh hưởng dữ liệu và cần kiểm tra trước.

Finalizer bảo vệ PVC/PV có thể khiến object ở trạng thái `Terminating` cho tới khi Kubernetes hoặc CSI hoàn tất việc tháo volume và xử lý tài nguyên. Không nên xóa finalizer bằng tay chỉ để làm object biến mất khỏi API; thao tác đó có thể bỏ qua bước detach hoặc cleanup mà driver cần thực hiện.

## 9. Xóa PVC khi Pod vẫn đang sử dụng

Kubernetes có cơ chế PVC protection và PV protection. PVC đang được Pod sử dụng thường có finalizer `kubernetes.io/pvc-protection`, ngăn việc hoàn tất xóa claim cho tới khi không còn Pod sử dụng. PV đang bind cũng có thể được bảo vệ bởi `kubernetes.io/pv-protection`.

Điều này có nghĩa yêu cầu xóa PVC có thể được ghi nhận nhưng object vẫn ở trạng thái `Terminating` trong lúc Pod còn tham chiếu. Khi workload dừng và Pod được xóa, quá trình bảo vệ có thể kết thúc; sau đó PV reclaim policy mới được xử lý. Đây là lý do cần xem `kubectl describe pvc`, `kubectl describe pv` và Events thay vì cho rằng lệnh delete hoàn tất ngay.

## 10. Snapshot không giống backup

Snapshot là ảnh chụp dữ liệu của volume tại một thời điểm, thường được tạo thông qua CSI snapshot support và các API `VolumeSnapshot`, `VolumeSnapshotContent` cùng `VolumeSnapshotClass`. Snapshot hữu ích để tạo điểm khôi phục hoặc clone volume, nhưng không mặc nhiên là một bản backup độc lập.

- Snapshot có thể phụ thuộc vào cùng hệ thống lưu trữ hoặc cùng miền lỗi với volume gốc.
- Snapshot tại một thời điểm có thể chỉ crash-consistent, không bảo đảm ứng dụng đã flush transaction hoặc phối hợp dừng ghi.
- Snapshot của một volume không nhất thiết bảo đảm nhất quán giữa nhiều volume có quan hệ với nhau.
- Backup cần có quy trình lưu bản sao ở vị trí độc lập, xác minh tính toàn vẹn và diễn tập restore.

Với database, cần phối hợp snapshot với cơ chế backup của database, checkpoint, quiesce hoặc hook phù hợp để đạt application consistency. Với workload nhiều volume, cần xác định cách chụp đồng bộ hoặc chấp nhận khoảng thời gian dữ liệu không nhất quán.

`VolumeSnapshotClass` có `deletionPolicy` riêng, thường là `Delete` hoặc `Retain`, quyết định việc giữ `VolumeSnapshotContent` và snapshot backend khi `VolumeSnapshot` bị xóa. Chính sách snapshot tách biệt với reclaim policy của PV; không nên suy ra snapshot sẽ được giữ chỉ vì PV dùng `Retain`.

Ví dụ minh họa một snapshot class:

```yaml
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshotClass
metadata:
  name: snapshot-retain
driver: csi.example.com
deletionPolicy: Retain
```

Driver và API snapshot cần được cài đặt, hỗ trợ trên cluster. `Retain` ở đây áp dụng cho snapshot content/backend theo quy tắc CSI snapshot, không thay đổi reclaim policy của PV gốc.

## 11. Thứ tự xóa an toàn cho workload có dữ liệu

Khi cần gỡ một ứng dụng nhưng giữ dữ liệu, có thể dùng trình tự sau:

1. Xác định workload đang tham chiếu PVC nào; liệt kê cả PVC tạo thủ công và PVC từ `volumeClaimTemplates`.
2. Kiểm tra dữ liệu có cần backup hoặc snapshot trước khi dừng ứng dụng không.
3. Tạm dừng ghi hoặc đưa ứng dụng vào maintenance/drain mode nếu cần tính nhất quán dữ liệu.
4. Chờ transaction hoàn tất, flush dữ liệu và dừng workload theo quy trình graceful shutdown.
5. Xóa Deployment/StatefulSet hoặc scale workload về 0 theo kế hoạch.
6. Xác nhận Pod đã kết thúc và volume đã được tháo khỏi node.
7. Giữ PVC nếu cần tái sử dụng hoặc phục hồi workload sau này.
8. Chỉ xóa PVC khi đã xác nhận dữ liệu có thể bỏ hoặc đã có backup/restore plan.
9. Kiểm tra reclaim policy của PV trước khi xóa claim; xác nhận backend sẽ được giữ hay xóa.
10. Xác minh trạng thái PV, snapshot, backup và tài nguyên lưu trữ sau thao tác.

Nếu mục tiêu chỉ là triển khai phiên bản mới, không cần xóa PVC. Nếu mục tiêu là gỡ hoàn toàn môi trường và xóa dữ liệu, cần xác nhận chính sách `Delete` hoặc thực hiện quy trình xóa backend có kiểm soát. Hai mục tiêu này nên là hai thao tác vận hành riêng biệt.

## 12. Ví dụ kiểm tra trước khi xóa workload

Các lệnh sau chỉ đọc trạng thái, giúp xác định claim và PV liên quan:

```bash
# Xem workload và Pod
kubectl get deployment,statefulset,pods -n shop

# Xem PVC trong namespace
kubectl get pvc -n shop -o wide

# Xem StorageClass và reclaim policy cấu hình
kubectl get storageclass
kubectl get storageclass durable-retain -o yaml

# Xem PV và claimRef
kubectl get pv -o wide
kubectl describe pv <pv-name>

# Xem PVC, finalizer và sự kiện
kubectl describe pvc orders-data -n shop

# Xem Pod nào đang tham chiếu claim
kubectl get pods -n shop -o yaml
```

Để kiểm tra quan hệ nhanh hơn, có thể xem trường `spec.volumes[].persistentVolumeClaim.claimName` trong Pod và đối chiếu với `spec.volumeName` của PVC. PV cho biết `persistentVolumeReclaimPolicy`, `claimRef` và CSI volume handle hoặc thông tin nguồn volume tùy loại driver.

Không nên chạy lệnh xóa PVC chỉ dựa trên tên claim hoặc giả định reclaim policy của StorageClass hiện tại. PV có thể được tạo từ một StorageClass cũ với reclaim policy khác; chính PV đã bind mới phản ánh chính sách áp dụng cho volume đó.

## 13. Khôi phục và tái sử dụng dữ liệu được giữ lại

Với PV `Retain`, sau khi PVC bị xóa, PV thường ở trạng thái `Released` và vẫn tham chiếu claim cũ. Để tái sử dụng, quản trị viên cần xác định volume thuộc workload nào, kiểm tra dữ liệu, quyết định giữ nguyên hay làm sạch, sau đó thực hiện quy trình reclaim phù hợp với loại backend. Một số trường hợp cần tạo PV mới trỏ tới volume hiện có; một số driver có quy trình import hoặc static provisioning riêng.

Không nên xóa `claimRef` hoặc sửa volume handle khi chưa xác nhận danh tính volume và quyền sở hữu dữ liệu. Nếu hai claim cùng được bind hoặc hai Pod ghi đồng thời vào filesystem không hỗ trợ multi-writer, dữ liệu có thể hỏng. Access mode của PVC không tự cung cấp khóa ứng dụng hay cơ chế đồng bộ database.

Với backup/snapshot, quy trình khôi phục thường tạo volume mới từ snapshot hoặc restore backup vào backend đích, sau đó tạo PV/PVC hoặc dùng cơ chế restore do CSI/backup tool hỗ trợ. Cần xác minh dung lượng, topology, access mode, encryption key, quyền truy cập và tính nhất quán ứng dụng trước khi đưa workload trở lại phục vụ.

## 14. Tình huống thực tế: xóa ứng dụng nhưng giữ database

Một môi trường thử nghiệm có Deployment `orders-api` và StatefulSet `orders-db`. API dùng PVC `orders-cache-data` để lưu file tạm có thể tái tạo; database có PVC riêng cho từng Pod. Nhóm muốn xóa API trong khi giữ dữ liệu database để triển khai lại sau.

Đầu tiên, nhóm dừng hoặc xóa Deployment API. Pod API kết thúc, nhưng PVC `orders-cache-data` vẫn còn nếu được tạo độc lập và không có controller khác xóa nó. Nhóm quyết định xóa claim cache vì dữ liệu có thể tạo lại; trước đó kiểm tra PV có reclaim policy `Delete` để biết backend sẽ bị xóa.

StatefulSet database được scale về 0 hoặc xóa theo kế hoạch. Với PVC retention policy `Retain`, các PVC từ `volumeClaimTemplates` vẫn còn. Nhóm xác nhận volume đã detach và giữ PVC/PV. Khi triển khai lại StatefulSet với cùng identity và claim, database có thể mount lại dữ liệu cũ nếu backend, claim và cấu hình tương thích.

Nếu nhóm xóa namespace `shop`, các PVC trong namespace cũng bị xóa. Khi đó PV `Retain` có thể chuyển sang `Released`, còn PV `Delete` có thể dẫn tới xóa backend. Vì vậy, nếu mục tiêu là giữ database để tái sử dụng, cần giữ PVC hoặc thực hiện quy trình export/backup/restore trước khi xóa namespace.

## 15. Những điểm cần nắm vững

- Xóa Deployment thường xóa Pod nhưng không mặc nhiên xóa PVC độc lập mà Pod tham chiếu.
- `emptyDir` gắn với Pod; dữ liệu tồn tại qua restart container nhưng mất khi Pod bị xóa khỏi node.
- PVC là yêu cầu lưu trữ namespaced; PV đại diện cho tài nguyên lưu trữ cluster-scoped; StorageClass mô tả cách cấp phát.
- StatefulSet có thể tạo PVC riêng qua `volumeClaimTemplates`; retention policy quyết định giữ hoặc xóa claim khi StatefulSet bị xóa/scale trong các phiên bản hỗ trợ.
- Xóa PVC mới kích hoạt giai đoạn reclaim của PV; `Retain` giữ tài nguyên để xử lý thủ công, `Delete` yêu cầu provisioner xóa PV/backend theo hỗ trợ của driver.
- Xóa namespace sẽ xóa PVC namespaced; reclaim policy của PV có thể khiến backend bị xóa hoặc được giữ lại.
- PVC/PV protection finalizer có thể giữ object ở `Terminating` trong khi còn Pod sử dụng hoặc driver đang cleanup.
- Snapshot có chính sách giữ riêng và không thay thế backup độc lập hoặc kiểm thử restore.
- Trước khi xóa PVC, cần xác định PV, reclaim policy, dữ liệu, snapshot/backup và cách phục hồi.

Khi phân biệt rõ thao tác xóa workload với thao tác xóa claim và thu hồi volume, người vận hành có thể gỡ ứng dụng, thay phiên bản hoặc dọn môi trường mà vẫn kiểm soát được dữ liệu nào được giữ, dữ liệu nào được xóa và cách khôi phục khi cần.
