# Liên kết từng bản sao với dữ liệu bền vững tương ứng

Một ứng dụng có trạng thái thường chạy nhiều bản sao nhưng mỗi bản sao cần nhận diện được dữ liệu mà nó sở hữu. Ví dụ, một cụm cơ sở dữ liệu có các thành viên `db-0`, `db-1` và `db-2`; mỗi thành viên cần một vùng lưu trữ riêng để có thể khởi động lại hoặc được tạo lại mà vẫn tìm thấy dữ liệu trước đó.

Trong Kubernetes, `StatefulSet` kết hợp danh tính Pod ổn định với `volumeClaimTemplates` để tạo một PersistentVolumeClaim (PVC) riêng cho từng ordinal. PVC được bind với PersistentVolume (PV), rồi Pod mount volume tương ứng vào container. Khi Pod bị thay thế, StatefulSet có thể tạo Pod mới với cùng ordinal và dùng lại PVC đã gắn với ordinal đó.

Mối liên kết này giúp giữ dữ liệu qua vòng đời Pod. Nó không tự nhân bản dữ liệu giữa các bản sao, không bầu leader và không bảo đảm database nhất quán. Ứng dụng vẫn phải quản lý replication, quorum, phục hồi và tính toàn vẹn dữ liệu của chính nó.

## 1. Danh tính ổn định và dữ liệu riêng theo bản sao

Với Deployment, các Pod thường có thể thay thế cho nhau. Pod mới có thể nhận tên và vị trí khác; ứng dụng stateless không cần nhận diện một bản sao cụ thể. Với StatefulSet, mỗi Pod có ordinal ổn định bắt đầu từ `0`:

| StatefulSet | Pod | PVC được tạo từ claim template `data` | Vai trò của liên kết |
| --- | --- | --- | --- |
| `db` | `db-0` | `data-db-0` | Dữ liệu của thành viên ordinal 0 |
| `db` | `db-1` | `data-db-1` | Dữ liệu của thành viên ordinal 1 |
| `db` | `db-2` | `data-db-2` | Dữ liệu của thành viên ordinal 2 |

Tên PVC được tạo theo mẫu `<claim-template>-<statefulset-name>-<ordinal>`. Mỗi PVC được bind với một PV theo StorageClass và điều kiện tương ứng. Vì vậy, có thể lần theo mối quan hệ từ ordinal của Pod đến claim và volume đang giữ dữ liệu của thành viên đó.

```mermaid
flowchart TD
    STS[StatefulSet db] --> P0[Pod db-0]
    STS --> P1[Pod db-1]
    STS --> P2[Pod db-2]
    P0 --> C0[PVC data-db-0]
    P1 --> C1[PVC data-db-1]
    P2 --> C2[PVC data-db-2]
    C0 --> V0[PV / Volume 0]
    C1 --> V1[PV / Volume 1]
    C2 --> V2[PV / Volume 2]
```

Đây là quan hệ một claim cho mỗi ordinal trong ví dụ. PVC và PV có vòng đời riêng; Pod tham chiếu claim, còn claim được bind tới volume. Pod không lưu dữ liệu trực tiếp trong đối tượng StatefulSet.

### Ba lớp danh tính cần phân biệt

- **Pod name và ordinal:** nhận diện vị trí logic của thành viên trong StatefulSet, ví dụ `db-1`.
- **Pod UID:** nhận diện một lần tạo Pod cụ thể. Khi `db-1` bị xóa và tạo lại, tên/ordinal có thể giữ nguyên nhưng UID thay đổi.
- **PVC/PV identity:** PVC có tên gắn với claim template, StatefulSet và ordinal; PV đại diện tài nguyên lưu trữ được bind. Volume backend giữ dữ liệu theo chính sách của hệ thống lưu trữ.

Do đó, Pod mới có thể có UID khác nhưng vẫn mount PVC `data-db-1`. Đây là cơ sở để ứng dụng tìm lại dữ liệu của thành viên ordinal 1 sau khi Pod được thay thế.

## 2. StatefulSet và volumeClaimTemplates

`volumeClaimTemplates` khai báo mẫu PVC mà StatefulSet dùng để tạo claim cho từng Pod. Mỗi phần tử trong danh sách gồm metadata của claim và yêu cầu lưu trữ như access mode, dung lượng và StorageClass.

Khi StatefulSet có ba replica và một claim template tên `data`, controller tạo các claim tương ứng `data-db-0`, `data-db-1` và `data-db-2`. Mỗi Pod nhận volume có tên `data` trong Pod spec; Kubernetes kết nối volume đó với PVC được tạo cho đúng ordinal.

### Ví dụ StatefulSet có dữ liệu riêng cho từng bản sao

Ví dụ dưới đây gồm một headless Service để discovery và một StatefulSet có ba replica. Mỗi Pod nhận một PVC 20 GiB từ StorageClass `fast-ssd`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: db-headless
  labels:
    app: database
spec:
  clusterIP: None
  selector:
    app: database
  ports:
    - name: peer
      port: 5432
      targetPort: 5432
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: db
spec:
  serviceName: db-headless
  replicas: 3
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
          image: example.com/data/database:1.0
          ports:
            - name: peer
              containerPort: 5432
          volumeMounts:
            - name: data
              mountPath: /var/lib/database
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes:
          - ReadWriteOnce
        storageClassName: fast-ssd
        resources:
          requests:
            storage: 20Gi
```

Image, cổng, đường dẫn dữ liệu và StorageClass trong ví dụ là giá trị minh họa. Khi triển khai thật, cần dùng image và cấu hình của database, khai báo probe, tài nguyên CPU/bộ nhớ, thông tin xác thực, chính sách bảo mật và StorageClass do cluster cung cấp.

Các thành phần phối hợp như sau:

1. StatefulSet controller tạo các Pod có ordinal `db-0`, `db-1`, `db-2`.
2. Với mỗi ordinal, controller tạo PVC từ template `data`.
3. PersistentVolume controller và CSI provisioner tìm PV phù hợp hoặc cấp phát volume mới theo StorageClass.
4. PVC được bind với PV. Pod tương ứng tham chiếu PVC và scheduler chọn node phù hợp với tài nguyên cùng topology của volume.
5. Kubelet và CSI node plugin thực hiện attach/mount theo khả năng của driver; container nhìn thấy volume tại `/var/lib/database`.

Trong cấu hình này, `db-0` sử dụng claim `data-db-0`, `db-1` dùng `data-db-1`, còn `db-2` dùng `data-db-2`. Không có một PVC dùng chung cho cả ba Pod.

## 3. Vì sao cần headless Service?

StatefulSet yêu cầu `serviceName` trỏ tới Service quản lý network identity ổn định cho các Pod. Headless Service (`clusterIP: None`) thường được dùng để DNS có thể công bố địa chỉ từng Pod thay vì chỉ một ClusterIP đại diện.

Ví dụ, Pod `db-0` trong namespace `data` có thể được nhận diện bằng tên:

```text
db-0.db-headless.data.svc.cluster.local
db-1.db-headless.data.svc.cluster.local
db-2.db-headless.data.svc.cluster.local
```

Tên DNS này kết hợp với ordinal giúp các thành viên tìm nhau khi ứng dụng cần peer discovery. Service không quyết định dữ liệu nào thuộc về Pod; việc liên kết dữ liệu được thực hiện qua PVC riêng theo ordinal.

Một số hệ thống cần khám phá thành viên trước khi chúng sẵn sàng. Khi đó có thể cân nhắc `publishNotReadyAddresses`, nhưng client phải biết cách xử lý thành viên chưa hoàn tất khởi tạo. Không nên công bố endpoint chưa sẵn sàng nếu ứng dụng coi mọi endpoint là có thể nhận request.

## 4. Dữ liệu tồn tại qua những sự kiện nào?

Điểm cốt lõi của mô hình là PVC không gắn với một lần tạo Pod duy nhất. PVC được giữ theo tên và ordinal, nên StatefulSet có thể dùng lại claim khi Pod được tạo lại.

| Sự kiện | Pod identity | PVC/PV | Dữ liệu |
| --- | --- | --- | --- |
| Container trong Pod restart | Pod UID không đổi | Claim và volume tiếp tục được mount | Dữ liệu trên volume còn nguyên; writable layer của container được tạo lại |
| Pod bị xóa rồi tạo lại cùng ordinal | Pod UID mới, tên Pod thường giữ nguyên | PVC theo ordinal được dùng lại nếu còn tồn tại | Pod mới có thể mount lại dữ liệu trước đó |
| Pod bị reschedule sang node khác | Pod mới vẫn mang ordinal cũ | CSI/backend cần detach/attach hoặc mount lại volume theo topology | Dữ liệu còn nếu backend hỗ trợ truy cập từ node mới và không mất dữ liệu |
| StatefulSet tăng replica | Có ordinal mới | Tạo PVC mới cho ordinal mới | Thành viên mới bắt đầu với volume riêng; ứng dụng cần khởi tạo hoặc đồng bộ dữ liệu |
| StatefulSet giảm replica | Pod có ordinal cao nhất thường bị xóa trước theo chính sách mặc định | PVC thường được giữ lại mặc định | Dữ liệu vẫn còn để có thể tái sử dụng nếu scale up lại |
| Pod bị xóa nhưng PVC bị xóa thủ công | Pod có thể được tạo lại | Claim cũ không còn; claim mới có thể được tạo | Dữ liệu phụ thuộc reclaim policy và trạng thái PV/backend; không được mặc định là còn |

```mermaid
sequenceDiagram
    participant C as StatefulSet controller
    participant A as API server
    participant S as Scheduler
    participant K as Kubelet / CSI
    participant V as Persistent volume
    C->>A: Tạo Pod db-1 và PVC data-db-1
    A->>V: Bind PVC với PV
    S->>A: Gán db-1 vào node phù hợp
    K->>V: Attach / mount volume
    Note over K,V: Container đọc và ghi dữ liệu
    C->>A: Pod db-1 cũ bị xóa
    Note over V: PVC/PV được giữ lại
    C->>A: Tạo Pod db-1 mới
    S->>A: Lập lịch Pod mới
    K->>V: Mount lại PVC data-db-1
    Note over K,V: Thành viên mới tiếp tục từ dữ liệu đã lưu
```

Việc mount lại thành công còn phụ thuộc storage backend, CSI driver, access mode, topology và tình trạng node cũ. Nếu node cũ chỉ mất kết nối mà vẫn có thể ghi, hệ thống cần xử lý detach/fencing an toàn trước khi volume được gắn cho Pod mới.

## 5. StatefulSet không tự nhân bản dữ liệu

Mỗi PVC trong `volumeClaimTemplates` là vùng lưu trữ riêng cho một ordinal. StatefulSet bảo đảm danh tính và liên kết claim theo Pod; nó không sao chép dữ liệu giữa các PVC.

Ví dụ, nếu `db-0` ghi một bản ghi vào `data-db-0`, bản ghi đó không tự xuất hiện trong `data-db-1` hoặc `data-db-2`. Việc sao chép có thể do database thực hiện thông qua replication protocol, log shipping hoặc cơ chế đồng bộ riêng.

| Thành phần | Trách nhiệm |
| --- | --- |
| StatefulSet | Duy trì Pod có ordinal ổn định và tạo claim theo ordinal |
| PVC/PV và CSI | Liên kết Pod với volume và thực hiện cấp phát, attach, mount |
| Headless Service/DNS | Cung cấp network identity để các thành viên tìm nhau |
| Database hoặc ứng dụng stateful | Replication, leader election, quorum, recovery, transaction consistency |
| Backup/snapshot system | Tạo điểm khôi phục và bảo vệ dữ liệu trước lỗi logic hoặc lỗi lưu trữ |

Nếu yêu cầu dữ liệu được sao chép qua nhiều thành viên, cần cấu hình database hoặc ứng dụng để thực hiện. Ba PVC riêng biệt không đồng nghĩa có ba bản sao dữ liệu giống nhau.

## 6. Chọn StorageClass và topology phù hợp

StorageClass quyết định provisioner và loại storage được cấp. Mỗi claim trong StatefulSet được provision độc lập, vì vậy các volume có thể được đặt ở các zone khác nhau tùy chính sách của provisioner và topology mà scheduler chọn.

### Immediate và WaitForFirstConsumer

- **`Immediate`:** PVC có thể được provision/bind ngay khi tạo. Với storage gắn theo zone, volume có thể được cấp ở zone không phù hợp với node mà Pod cần chạy.
- **`WaitForFirstConsumer`:** trì hoãn provision/bind tới khi có Pod sử dụng claim. Scheduler có thể phối hợp yêu cầu tài nguyên và topology để chọn node trước khi provisioner tạo volume phù hợp.

Ví dụ StorageClass cho CSI driver có hỗ trợ topology:

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: fast-ssd
provisioner: csi.example.com
volumeBindingMode: WaitForFirstConsumer
allowVolumeExpansion: true
reclaimPolicy: Retain
```

`csi.example.com` là placeholder. StorageClass thực tế cần dùng provisioner và tham số do nền tảng cung cấp. `WaitForFirstConsumer` giúp chọn topology khi cấp volume mới; nó không di chuyển volume đã được tạo ở zone khác.

### Ràng buộc topology của volume

Một số block volume chỉ có thể attach trong một zone. Khi PV được tạo, Kubernetes có thể lưu node affinity/topology của PV. Pod sử dụng PVC đó phải được lập lịch vào node thỏa điều kiện volume.

Điều này có thể tạo ra tình huống:

- `db-0` có volume ở `zone-a` nên Pod phải chạy trên node phù hợp trong `zone-a`.
- `db-1` có volume ở `zone-b` nên Pod phải chạy trong `zone-b`.
- Nếu `zone-a` mất hoàn toàn, `db-0` không thể tự chuyển volume sang `zone-b` nếu backend không hỗ trợ di chuyển hoặc replication/failover.

Vì vậy, cần thiết kế topology của Pod và storage cùng nhau. Với database phân tán, mỗi replica có thể nằm ở zone khác nhau, nhưng volume riêng của replica cũng phải có khả năng phục hồi theo thiết kế của backend và database.

## 7. Access mode và quyền sử dụng volume

Access mode trong PVC mô tả cách volume có thể được mount. Một số mode thường gặp:

| Access mode | Ý nghĩa tổng quát | Lưu ý khi dùng với StatefulSet |
| --- | --- | --- |
| `ReadWriteOnce` (RWO) | Mount read-write từ một node tại một thời điểm | Thường dùng cho block volume riêng của từng Pod; nhiều Pod trên cùng node vẫn có thể cùng mount tùy driver |
| `ReadWriteOncePod` (RWOP) | Mount read-write bởi một Pod trong cluster | Có thể giúp ngăn nhiều Pod cùng mount claim; cần CSI support phù hợp |
| `ReadWriteMany` (RWX) | Mount read-write từ nhiều node | Dùng khi ứng dụng thực sự cần chia sẻ filesystem và backend hỗ trợ nhiều writer |
| `ReadOnlyMany` (ROX) | Mount read-only từ nhiều node | Phù hợp dữ liệu dùng chung chỉ đọc |

Với database, mô hình phổ biến là một PVC riêng cho mỗi thành viên và mỗi Pod ghi vào vùng dữ liệu của chính nó. Không nên mount cùng một thư mục dữ liệu database read-write vào nhiều tiến trình độc lập chỉ vì backend hỗ trợ RWX; filesystem hoặc database có thể không an toàn khi nhiều instance cùng ghi.

RWO cũng không phải distributed lock. Nó giới hạn cách mount theo node, không thay thế cơ chế đảm bảo một database member duy nhất có quyền ghi dữ liệu. Với sự cố phân vùng mạng, cần fencing hoặc cơ chế ownership của ứng dụng/storage để tránh hai tiến trình cùng ghi.

## 8. Scale up và scale down

### Scale up

Khi tăng `replicas` từ ba lên bốn, StatefulSet tạo Pod mới `db-3` và PVC `data-db-3`. PVC này được provision theo StorageClass. Volume ban đầu có thể rỗng; database cần quy trình gia nhập cụm và đồng bộ dữ liệu từ các thành viên hiện có.

Scale up không tự clone nội dung `data-db-2` sang `data-db-3`. Nếu ứng dụng cần bootstrap từ snapshot hoặc stream replication, cơ chế đó thuộc về database hoặc quy trình khởi tạo riêng.

### Scale down

Với chính sách quản lý Pod mặc định `OrderedReady`, StatefulSet thường kết thúc Pod có ordinal cao nhất trước. Khi giảm từ bốn replica xuống ba, Pod `db-3` bị xóa. PVC `data-db-3` được giữ lại theo mặc định để bảo vệ dữ liệu.

Nếu scale up lại, StatefulSet có thể dùng lại claim cùng tên cho ordinal `3`. Ứng dụng phải kiểm tra dữ liệu cũ còn phù hợp để gia nhập cụm hay cần reinitialize. Không nên giả định dữ liệu đã lưu luôn đồng bộ với trạng thái hiện tại của cụm sau một thời gian dài bị scale down.

### PVC retention policy

StatefulSet có thể cấu hình `persistentVolumeClaimRetentionPolicy` trên các phiên bản Kubernetes hỗ trợ. Hai trường điều khiển thời điểm claim được giữ hay xóa:

| Trường | Phạm vi |
| --- | --- |
| `whenDeleted` | Hành vi với PVC khi StatefulSet bị xóa |
| `whenScaled` | Hành vi với PVC gắn với ordinal bị loại khi scale down |

Các giá trị là `Retain` hoặc `Delete`; mặc định là `Retain`. Ví dụ giữ PVC trong cả hai trường hợp:

```yaml
spec:
  persistentVolumeClaimRetentionPolicy:
    whenDeleted: Retain
    whenScaled: Retain
```

Nếu đặt `Delete`, controller có thể xóa PVC tương ứng với StatefulSet khi điều kiện được kích hoạt. Sau đó reclaim policy của PV quyết định cách xử lý tài nguyên lưu trữ backend. `Delete` ở tầng PVC retention và `Delete` ở PV reclaim policy là hai quyết định khác nhau, cần hiểu cả hai trước khi áp dụng.

Không nên chọn `Delete` chỉ để tiết kiệm dung lượng nếu dữ liệu cần phục hồi hoặc có thể cần dùng lại khi scale up. Cần có backup, quy trình xóa và xác nhận dữ liệu rõ ràng.

## 9. Thay thế Pod và phục hồi dữ liệu an toàn

Khi một Pod bị lỗi, StatefulSet có thể tạo Pod thay thế cùng ordinal. Quy trình phục hồi nên được nhìn qua hai phần:

1. Kubernetes tạo lại danh tính Pod và kết nối claim tương ứng.
2. Ứng dụng đọc dữ liệu từ volume, kiểm tra trạng thái nội bộ, phục hồi log và tham gia lại cụm theo giao thức của ứng dụng.

Ví dụ, `db-1` bị xóa do lỗi container. Pod mới `db-1` được tạo với UID khác và mount lại `data-db-1`. Database khởi động, đọc WAL hoặc journal, phục hồi giao dịch chưa hoàn tất rồi kết nối với các peer. PVC giúp giữ file dữ liệu; database đảm bảo file đó được khôi phục về trạng thái nhất quán.

### Node cũ mất kết nối

Nếu node cũ chỉ bị phân vùng mạng, container database có thể vẫn chạy và ghi vào volume. Control plane có thể tạo Pod thay thế sau khi đánh dấu node không sẵn sàng, nhưng volume chưa chắc đã được detach an toàn. Cho Pod mới mount cùng volume khi Pod cũ còn ghi có thể gây hỏng dữ liệu hoặc split-brain.

Trước khi cưỡng bức detach hoặc failover, cần xác định:

- Node cũ đã tắt hay chỉ mất liên lạc với control plane?
- Storage backend có xác nhận volume không còn được ghi từ node cũ không?
- Database đã chuyển quyền leader hoặc loại thành viên cũ khỏi quorum chưa?
- Có cơ chế fencing để ngăn tiến trình cũ tiếp tục ghi không?

StatefulSet và PVC không tự giải quyết các câu hỏi này. Việc phục hồi phải phối hợp với database, CSI driver và hệ thống lưu trữ.

## 10. Backup, snapshot và khôi phục

PVC giữ dữ liệu qua vòng đời Pod, nhưng không thay thế backup. Dữ liệu vẫn có thể bị xóa do lỗi ứng dụng, thao tác quản trị, mã độc, hỏng filesystem hoặc sự cố storage backend.

Các cơ chế thường dùng:

- **Backup ở tầng ứng dụng/database:** dùng công cụ dump, backup log hoặc cơ chế snapshot nhất quán do database hỗ trợ.
- **Volume snapshot:** CSI snapshot tạo điểm khôi phục cho volume nếu driver hỗ trợ. Với database đang ghi, cần đảm bảo snapshot nhất quán theo yêu cầu của ứng dụng.
- **Replication:** database duy trì bản sao dữ liệu giữa các thành viên. Replication tăng khả năng sẵn sàng nhưng có thể sao chép cả thao tác xóa hoặc lỗi logic; không thay thế backup độc lập.
- **Restore drill:** định kỳ khôi phục vào môi trường thử nghiệm, xác minh dữ liệu và thời gian phục hồi (RTO/RPO).

Với StatefulSet nhiều replica, cần quyết định backup từng PVC hay dùng cơ chế backup toàn cụm của database. Snapshot riêng từng volume tại các thời điểm khác nhau có thể không tạo ra một bản sao nhất quán giữa các thành viên.

## 11. Vận hành và kiểm tra liên kết Pod-PVC-PV

Khi một thành viên không khởi động hoặc không thấy dữ liệu cũ, hãy xác minh từng mắt xích thay vì chỉ kiểm tra Pod:

```bash
# Xem StatefulSet và Pod theo ordinal
kubectl get statefulset db
kubectl get pods -l app=database -o wide

# Xem claim theo từng ordinal
kubectl get pvc
kubectl describe pvc data-db-1

# Xem PV đã bind và topology
kubectl get pv
kubectl describe pv <pv-name>

# Xem Pod đang mount claim nào và sự kiện
kubectl describe pod db-1
kubectl get events --sort-by=.metadata.creationTimestamp

# Xem log ứng dụng sau khi mount volume
kubectl logs db-1 -c database
```

Các dấu hiệu thường gặp:

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Pod `Pending`, PVC `Pending` | Không có PV phù hợp, StorageClass/provisioner lỗi hoặc chờ consumer | Kiểm tra PVC events, StorageClass và CSI controller |
| Pod `Pending`, PVC `Bound` | Node không thỏa PV topology, thiếu tài nguyên hoặc affinity/taint không phù hợp | Kiểm tra PV node affinity, Pod events và node labels |
| `FailedAttachVolume` hoặc `Multi-Attach error` | Volume còn được gắn vào node khác, attach/detach chưa hoàn tất hoặc backend báo lỗi | Kiểm tra VolumeAttachment, node cũ, CSI controller và storage backend |
| Pod mới chạy nhưng không thấy dữ liệu cũ | PVC sai, claim bị xóa/tạo lại, mount path không đúng hoặc dữ liệu chưa được restore | Kiểm tra Pod volume spec, PVC UID, PV và mount path trong container |
| `db-1` mount nhầm dữ liệu của `db-0` | Cấu hình dùng PVC chung hoặc volumeMount/claim mapping sai | Kiểm tra `volumeClaimTemplates`, tên claim và Pod spec |
| Scale up tạo Pod mới nhưng database không gia nhập cụm | Discovery, credential, replication hoặc bootstrap của ứng dụng lỗi | Kiểm tra DNS, peer configuration và log database |
| PVC biến mất sau khi scale down hoặc xóa StatefulSet | Retention policy được đặt `Delete` hoặc PVC bị xóa thủ công | Kiểm tra `persistentVolumeClaimRetentionPolicy`, PVC events và PV reclaim policy |

Khi xem dữ liệu, hãy xác nhận claim và PV đang được Pod sử dụng thực sự. Tên Pod giống lần trước không chứng minh dữ liệu đã được giữ; cần kiểm tra PVC UID, PV binding và volume backend.

## 12. Những nhầm lẫn thường gặp

- **StatefulSet tạo một PVC dùng chung cho tất cả replica:** không đúng. Mỗi ordinal nhận PVC riêng từ `volumeClaimTemplates`.
- **Tên Pod giữ nguyên nghĩa là UID và tiến trình cũ vẫn còn:** không đúng. Pod được tạo lại có UID mới, nhưng có thể dùng lại PVC theo ordinal.
- **PVC riêng cho từng replica tự tạo replication:** không đúng. PVC tách vùng lưu trữ; database hoặc ứng dụng phải sao chép dữ liệu.
- **Xóa Pod sẽ xóa PVC:** không đúng trong trường hợp mặc định. PVC thường được giữ để Pod mới cùng ordinal dùng lại.
- **Scale down luôn xóa dữ liệu ordinal bị loại:** không đúng. Mặc định PVC thường được giữ; retention policy có thể thay đổi hành vi trên phiên bản hỗ trợ.
- **RWO bảo đảm chỉ một Pod có thể truy cập volume:** không chính xác. RWO thường giới hạn read-write theo node; RWOP mới giới hạn theo Pod khi driver hỗ trợ.
- **PVC còn tồn tại nghĩa là volume luôn attach được ở bất kỳ node nào:** không đúng. Topology, access mode, backend và trạng thái attach/detach có thể giới hạn vị trí.
- **StatefulSet tự xử lý failover database:** không đúng. Nó quản lý Pod và claim; failover, quorum và quyền ghi thuộc về ứng dụng/database.
- **Snapshot của từng PVC tại thời điểm bất kỳ luôn tạo backup nhất quán của cả cụm:** không đúng. Cần phối hợp với database hoặc dùng cơ chế backup nhất quán ở tầng ứng dụng.

## Tự kiểm tra

**Tình huống 1:** StatefulSet `db` có ba replica và claim template `data`. Hãy liệt kê tên ba Pod và ba PVC tương ứng.

**Tình huống 2:** Pod `db-1` bị xóa và StatefulSet tạo Pod mới cùng tên. Vì sao Pod mới có thể tiếp tục dùng dữ liệu trước đó dù Pod UID đã thay đổi?

**Tình huống 3:** Một StatefulSet được scale từ bốn replica xuống ba. Điều gì thường xảy ra với PVC của ordinal `3`, và điều gì quyết định claim đó có bị xóa?

**Tình huống 4:** Pod `db-2` ở `Pending` với PVC `Bound`, nhưng volume chỉ nằm trong `zone-a` trong khi các node còn tài nguyên ở `zone-b`. Vì sao Pod chưa chạy được?

**Tình huống 5:** Ba Pod có ba PVC riêng nhưng dữ liệu trên `db-0` không xuất hiện ở `db-1`. Đây có phải lỗi của StatefulSet không? Thành phần nào cần thực hiện replication?

Gợi ý trả lời:

1. Pod: `db-0`, `db-1`, `db-2`; PVC: `data-db-0`, `data-db-1`, `data-db-2`.
2. PVC được liên kết với StatefulSet và ordinal, không gắn với Pod UID. Pod mới có UID khác nhưng có thể mount lại claim `data-db-1` nếu claim và volume còn tồn tại, đồng thời storage backend cho phép attach.
3. Pod `db-3` thường bị xóa trước; PVC `data-db-3` được giữ lại theo mặc định. `persistentVolumeClaimRetentionPolicy.whenScaled` có thể đặt `Delete` trên phiên bản hỗ trợ; reclaim policy của PV quyết định xử lý volume backend sau khi claim bị xóa.
4. PV có ràng buộc topology và chỉ có thể attach trong `zone-a`. Scheduler phải thỏa đồng thời điều kiện node và volume; node ở `zone-b` không phù hợp dù còn CPU và bộ nhớ.
5. Không nhất thiết là lỗi StatefulSet. StatefulSet tạo danh tính và claim riêng; database hoặc ứng dụng phải cấu hình replication để đồng bộ dữ liệu giữa các thành viên.

Khi thiết kế ứng dụng có trạng thái, hãy xác định dữ liệu thuộc về từng ordinal, tạo PVC riêng cho từng bản sao bằng `volumeClaimTemplates`, rồi kiểm tra vòng đời claim, topology và chính sách retention. StatefulSet giúp một thành viên tìm lại vùng dữ liệu của nó sau khi Pod được thay thế; ứng dụng và hệ thống lưu trữ vẫn chịu trách nhiệm bảo đảm dữ liệu được đồng bộ, nhất quán và có thể phục hồi.
