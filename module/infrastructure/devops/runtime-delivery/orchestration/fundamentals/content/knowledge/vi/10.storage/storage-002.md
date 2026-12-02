# Xác định dữ liệu cần tồn tại khi workload bị thay thế

Pod và container trong Kubernetes có vòng đời thay đổi thường xuyên. Container có thể được khởi động lại, Pod có thể bị xóa để rollout phiên bản mới, node có thể được drain hoặc gặp sự cố, và controller có thể tạo Pod thay thế để duy trì số replica. Vì vậy, dữ liệu được ghi bên trong workload cần được phân loại theo thời gian tồn tại mong muốn.

Một file tạm chỉ dùng trong một lần xử lý có thể được lưu trong filesystem của container hoặc **emptyDir**. Dữ liệu cần tồn tại qua lần container restart nhưng chỉ cần trong vòng đời Pod có thể đặt trong volume gắn với Pod. Dữ liệu nghiệp vụ phải tồn tại khi Pod bị thay thế cần được lưu trên PersistentVolume, dịch vụ lưu trữ bên ngoài hoặc hệ thống dữ liệu có cơ chế bền vững tương đương. Cấu hình và bí mật cũng có vòng đời riêng, thường được cung cấp qua ConfigMap hoặc Secret thay vì lưu như dữ liệu nghiệp vụ.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, xác định đúng vòng đời dữ liệu giúp người học chọn loại storage phù hợp, thiết kế workload stateful, tránh mất dữ liệu khi rollout hoặc tự phục hồi, và xây dựng quy trình backup/restore có thể kiểm chứng.

## 1. Bắt đầu từ câu hỏi: dữ liệu phải tồn tại đến khi nào?

Trước khi chọn volume, cần xác định dữ liệu nào được phép mất và dữ liệu nào phải được giữ lại. Một ứng dụng thường có nhiều nhóm dữ liệu:

- **Dữ liệu tạm trong một lần chạy:** file trung gian, nội dung giải nén, cache có thể tạo lại, socket hoặc file scratch.
- **Dữ liệu dùng chung trong vòng đời Pod:** file tạm cần được chia sẻ giữa các container trong cùng Pod, ví dụ init container tạo file để container chính sử dụng.
- **Dữ liệu cần tồn tại qua container restart:** trạng thái hoặc file mà tiến trình cần đọc lại khi kubelet tạo container mới trong cùng Pod.
- **Dữ liệu cần tồn tại qua Pod replacement:** dữ liệu nghiệp vụ, database files, upload hoặc checkpoint cần giữ khi Pod cũ bị xóa và Pod mới được tạo.
- **Dữ liệu cần tồn tại qua sự cố node hoặc zone:** dữ liệu phải được lưu trên storage backend có khả năng truy cập từ node khác hoặc vùng khác theo mục tiêu khôi phục.
- **Bản sao phục hồi dài hạn:** backup hoặc snapshot có thể khôi phục sau lỗi ứng dụng, thao tác xóa nhầm, hỏng dữ liệu hoặc sự cố hạ tầng.

Bảng dưới đây giúp nối yêu cầu vòng đời với lựa chọn lưu trữ:

| Loại dữ liệu | Container restart | Pod bị thay thế | Node mất hoặc Pod chuyển node | Lựa chọn thường gặp |
|---|---|---|---|---|
| File scratch, cache có thể tạo lại | Có thể mất | Mất | Mất | Writable layer hoặc emptyDir |
| File chia sẻ giữa container trong cùng Pod | Còn nếu Pod còn | Mất | Mất theo Pod | emptyDir |
| File cần qua container restart nhưng không cần qua Pod replacement | Còn nếu volume vẫn gắn với Pod | Mất nếu volume gắn với Pod không bền | Phụ thuộc loại volume | Pod volume hoặc emptyDir |
| Dữ liệu nghiệp vụ cần qua Pod replacement | Không nên phụ thuộc filesystem container | Phải còn | Phải xét topology và backend | PVC/PV hoặc dịch vụ lưu trữ bên ngoài |
| Dữ liệu cần khôi phục sau xóa nhầm/hỏng dữ liệu | Phải còn trong bản backup | Phải còn trong bản backup | Phải còn ngoài node/vùng lỗi | Backup, snapshot và quy trình restore |

Không có loại volume nào tự động đáp ứng mọi mục tiêu. Ví dụ, PVC có thể giúp dữ liệu tồn tại qua Pod replacement nhưng không tự bảo vệ dữ liệu khỏi lệnh xóa, lỗi ứng dụng ghi dữ liệu sai hoặc sự cố làm hỏng backend.

## 2. Vòng đời của filesystem container

Mỗi container có một filesystem riêng, thường gồm image layers chỉ đọc và writable layer dành cho thay đổi lúc chạy. File được ứng dụng ghi vào đường dẫn không mount volume thường nằm trong writable layer của container.

Khi container bị restart trong cùng Pod, runtime tạo container instance mới. Writable layer của instance cũ không phải nơi lưu dữ liệu bền vững; file chỉ ghi ở đó có thể mất. Pod object có thể giữ nguyên UID và Pod IP, nhưng điều đó không làm filesystem của container cũ trở thành storage lâu dài.

~~~mermaid
flowchart TD
    A["Pod tồn tại"] --> B["Container instance A"]
    B --> C["Ghi file vào writable layer"]
    C --> D["Container kết thúc hoặc bị restart"]
    D --> E["Container instance B được tạo"]
    E --> F["Writable layer mới"]
    F --> G["File chỉ nằm ở layer cũ không còn"]
~~~

Ví dụ, ứng dụng ghi file upload vào đường dẫn **/app/uploads** nhưng không mount volume tại đường dẫn đó. Khi container restart hoặc Pod được thay thế, file upload có thể biến mất. Nếu file upload là dữ liệu người dùng cần giữ, ứng dụng phải ghi vào PVC, object storage hoặc một dịch vụ dữ liệu phù hợp.

Filesystem container phù hợp với:

- Binary và thư viện có sẵn trong image.
- File tạm có thể tạo lại.
- Cache cục bộ không phải nguồn dữ liệu chính.
- File log khi hệ thống thu thập log có cơ chế khác; thông thường nên ghi log ra stdout/stderr để runtime và nền tảng logging thu thập.

Không nên dùng writable layer làm nơi lưu database files, file upload hoặc trạng thái nghiệp vụ cần giữ.

## 3. emptyDir: dữ liệu tạm trong vòng đời Pod

emptyDir là volume được tạo khi Pod được gán lên node. Các container trong cùng Pod có thể mount cùng volume để chia sẻ file. Volume tồn tại trong vòng đời Pod và được giữ qua container restart, nhưng bị xóa khi Pod bị loại khỏi node hoặc vòng đời Pod kết thúc.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: report-worker
spec:
  initContainers:
    - name: prepare
      image: busybox:1.36
      command: ["sh", "-c", "mkdir -p /work && echo ready > /work/state.txt"]
      volumeMounts:
        - name: workdir
          mountPath: /work
  containers:
    - name: worker
      image: example/report-worker:1.0
      volumeMounts:
        - name: workdir
          mountPath: /work
  volumes:
    - name: workdir
      emptyDir: {}
~~~

Trong ví dụ, init container tạo file **state.txt** trước khi container worker khởi động. Cả hai cùng nhìn thấy file qua volume **workdir**. Nếu container worker restart trong khi Pod vẫn tồn tại, file vẫn nằm trong emptyDir. Nếu Pod bị xóa và controller tạo Pod mới, emptyDir của Pod mới là volume mới và file cũ không còn.

### 3.1. Dùng emptyDir khi nào?

- Tạo file trung gian giữa init container và container chính.
- Giữ cache có thể tạo lại trong thời gian Pod tồn tại.
- Lưu nội dung tạm khi xử lý request hoặc batch.
- Chia sẻ dữ liệu tạm giữa sidecar và container chính trong cùng Pod.

Không dùng emptyDir cho dữ liệu cần tồn tại sau Pod replacement, sau node mất hoặc sau khi workload được chuyển sang node khác.

### 3.2. emptyDir trên bộ nhớ

Có thể dùng **medium: Memory** để tạo emptyDir dựa trên tmpfs:

~~~yaml
volumes:
  - name: fast-scratch
    emptyDir:
      medium: Memory
      sizeLimit: 256Mi
~~~

Cách này hữu ích cho file tạm cần truy cập nhanh, nhưng dữ liệu tiêu thụ RAM và được tính vào mức sử dụng memory của Pod/container theo cách Kubernetes và cgroup quản lý. Nếu không đặt sizeLimit, lượng dữ liệu có thể bị giới hạn bởi tài nguyên bộ nhớ khả dụng và các giới hạn khác của Pod/node. Dùng memory-backed emptyDir cho file lớn có thể làm tăng rủi ro OOM hoặc MemoryPressure.

## 4. Volume trong Pod và các loại storage khác nhau

Pod có trường volumes để khai báo nguồn lưu trữ, còn từng container dùng volumeMounts để gắn volume vào đường dẫn trong filesystem của container. Một volume có thể được mount vào nhiều container trong cùng Pod.

Một số loại volume thường gặp:

| Loại volume | Vòng đời và đặc điểm | Trường hợp sử dụng |
|---|---|---|
| emptyDir | Gắn với vòng đời Pod; xóa khi Pod kết thúc trên node. | File tạm, cache, trao đổi file trong Pod. |
| configMap | Cung cấp cấu hình từ ConfigMap; không phải storage dữ liệu nghiệp vụ. | File cấu hình, tham số ứng dụng. |
| secret | Cung cấp dữ liệu nhạy cảm từ Secret; cần quản lý quyền truy cập và mã hóa phù hợp. | Credential, certificate, token. |
| hostPath | Truy cập đường dẫn trên filesystem của node; gắn với node cụ thể. | Một số agent hoặc workload hạ tầng có yêu cầu đặc biệt. |
| PVC/PV | Dùng storage được quản lý độc lập với vòng đời container/Pod theo backend và policy. | Database, file upload và dữ liệu cần qua Pod replacement. |
| CSI ephemeral volume | Volume do CSI driver cung cấp theo vòng đời Pod. | Storage tạm hoặc tích hợp chuyên biệt do driver hỗ trợ. |

hostPath không phải lựa chọn mặc định cho dữ liệu cần bền vững. Nếu Pod được tạo trên node khác, đường dẫn có thể không tồn tại hoặc chứa nội dung khác. Dùng hostPath cũng tạo ràng buộc bảo mật và phụ thuộc node; cần lý do rõ ràng và kiểm soát quyền truy cập.

ConfigMap và Secret có thể được mount thành file hoặc đưa vào environment variables, nhưng chúng là nguồn cấu hình. Thay đổi ConfigMap/Secret không đồng nghĩa ứng dụng tự reload. Environment variables chỉ được đọc lúc container khởi động; volume mount có thể được cập nhật theo cơ chế của Kubernetes nhưng ứng dụng phải có khả năng đọc lại. Không lưu dữ liệu người dùng hoặc database state trong ConfigMap/Secret.

## 5. PersistentVolume và PersistentVolumeClaim

Kubernetes tách yêu cầu lưu trữ khỏi chi tiết storage backend:

- **PersistentVolume (PV):** đại diện cho một tài nguyên storage có vòng đời độc lập với Pod.
- **PersistentVolumeClaim (PVC):** yêu cầu của workload về dung lượng, access mode và có thể cả StorageClass.
- **StorageClass:** mô tả loại hoặc chính sách cấp phát storage, thường gắn với provisioner/CSI driver.

~~~mermaid
flowchart TD
    A["Pod template tham chiếu PVC"] --> B["PersistentVolumeClaim"]
    B --> C{"Có PV phù hợp?"}
    C -->|"Có"| D["Bind PVC với PV"]
    C -->|"Không và có dynamic provisioner"| E["StorageClass / CSI provisioner"]
    E --> F["Tạo storage backend và PV"]
    F --> D
    D --> G["Kubelet / CSI node plugin mount volume"]
    G --> H["Container đọc và ghi dữ liệu"]
~~~

PVC có thể được tạo trước và bind với PV có sẵn, hoặc dynamic provisioner tạo PV dựa trên StorageClass. Khi Pod tham chiếu PVC đã bind, kubelet và CSI driver thực hiện attach/mount theo loại storage và node.

Ví dụ PVC yêu cầu 20Gi storage:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: catalog-data
  namespace: production
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: fast-ssd
  resources:
    requests:
      storage: 20Gi
~~~

Pod hoặc workload tham chiếu PVC bằng tên claim:

~~~yaml
volumes:
  - name: data
    persistentVolumeClaim:
      claimName: catalog-data
~~~

PVC không chứa dữ liệu trực tiếp. Nó là yêu cầu và liên kết tới PV/storage backend. Dữ liệu được lưu trên hệ thống storage mà PV đại diện.

### 5.1. Dynamic provisioning và StorageClass

StorageClass cho phép cluster tự động cấp phát storage khi có PVC phù hợp. Một số thuộc tính quan trọng:

- Provisioner hoặc CSI driver tạo volume.
- parameters mô tả loại đĩa, tier hoặc tính năng của backend.
- reclaimPolicy quy định cách xử lý PV sau khi PVC bị xóa.
- volumeBindingMode ảnh hưởng thời điểm binding và tương tác với topology.
- allowVolumeExpansion quyết định có thể mở rộng dung lượng qua PVC hay không, tùy driver.

Ví dụ StorageClass có thể dùng **WaitForFirstConsumer** để trì hoãn binding/provisioning cho đến khi scheduler biết Pod sẽ chạy ở topology nào. Điều này giúp chọn storage phù hợp với zone/node của Pod. Nếu volume đã bị ràng buộc một zone, Pod mới có thể không chạy được ở zone khác nếu backend không hỗ trợ truy cập đa vùng.

### 5.2. PVC có thể tồn tại qua Pod replacement

Khi Pod bị xóa, PVC thường vẫn tồn tại vì PVC là đối tượng độc lập với Pod. Pod mới có thể tham chiếu cùng claim và mount lại dữ liệu. Quá trình này có thể mất thời gian vì volume phải được detach khỏi node cũ rồi attach/mount trên node mới.

Việc gắn lại còn phụ thuộc:

- Access mode và khả năng của CSI driver.
- Storage backend có thể được truy cập từ node mới hay không.
- Topology, zone và node affinity của PV.
- Node cũ đã nhả volume hay chưa.
- Backend có đang trong trạng thái lỗi hoặc đang phục hồi không.

PVC giúp tách dữ liệu khỏi Pod, nhưng không bảo đảm mọi Pod replacement đều tức thì hoặc có thể chuyển volume sang bất kỳ node nào.

## 6. Access mode và truy cập đồng thời

PVC khai báo access mode để mô tả cách volume có thể được mount. Những mode thường gặp:

| Access mode | Ý nghĩa khái quát | Lưu ý |
|---|---|---|
| ReadWriteOnce (RWO) | Có thể mount read-write bởi một node. | Không đồng nghĩa chỉ một Pod; nhiều Pod trên cùng node có thể cùng dùng tùy backend. |
| ReadOnlyMany (ROX) | Có thể mount read-only bởi nhiều node. | Backend và driver phải hỗ trợ. |
| ReadWriteMany (RWX) | Có thể mount read-write bởi nhiều node. | Cần filesystem/backend hỗ trợ chia sẻ và xử lý đồng thời. |
| ReadWriteOncePod (RWOP) | Giới hạn volume read-write cho một Pod. | Yêu cầu CSI driver hỗ trợ; hữu ích khi cần single-Pod attachment. |

Access mode là điều kiện matching và mount do storage system/Kubernetes thực thi. Nó không thay thế khóa, transaction hoặc cơ chế đồng bộ trong ứng dụng. RWX chỉ cho phép nhiều node mount theo khả năng backend; nó không tự bảo đảm hai tiến trình ghi cùng file sẽ không xung đột.

Ví dụ, hai replica cùng ghi một file cấu hình hoặc database file trên RWX volume có thể làm hỏng dữ liệu nếu ứng dụng không được thiết kế cho multi-writer. Nếu workload cần một database writer duy nhất, hãy dùng kiến trúc database phù hợp, leader election hoặc storage access mode/claim được thiết kế cho mô hình đó.

ReadWriteOnce cũng cần được hiểu chính xác: đây là read-write một node, không phải một Pod. Nếu cần ràng buộc chỉ một Pod, xem xét RWOP và khả năng hỗ trợ của CSI driver.

## 7. StatefulSet và danh tính storage ổn định

Deployment phù hợp với nhiều ứng dụng stateless, nơi các replica có thể thay thế nhau. Với workload cần danh tính ổn định và storage riêng cho từng replica, StatefulSet thường phù hợp hơn.

StatefulSet cung cấp:

- Tên Pod ổn định theo ordinal, ví dụ db-0, db-1.
- Thứ tự tạo, cập nhật và xóa theo chính sách của StatefulSet.
- Network identity ổn định thường kết hợp với headless Service.
- PVC riêng được tạo từ volumeClaimTemplates cho từng ordinal.

Ví dụ StatefulSet với một volume claim cho mỗi replica:

~~~yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: ledger
  namespace: production
spec:
  serviceName: ledger
  replicas: 2
  selector:
    matchLabels:
      app: ledger
  template:
    metadata:
      labels:
        app: ledger
    spec:
      containers:
        - name: database
          image: example/ledger-db:1.0
          ports:
            - name: db
              containerPort: 5432
          volumeMounts:
            - name: data
              mountPath: /var/lib/ledger
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes:
          - ReadWriteOnce
        storageClassName: fast-ssd
        resources:
          requests:
            storage: 50Gi
~~~

StatefulSet này có thể tạo các claim tương ứng như **data-ledger-0** và **data-ledger-1**. Khi Pod **ledger-0** bị thay thế, Pod mới có cùng ordinal/name nhưng UID mới và có thể mount lại PVC **data-ledger-0**. PVC riêng giúp giữ dữ liệu của replica đó qua vòng đời Pod.

StatefulSet không tự biến ứng dụng thành database phân tán an toàn. Ứng dụng vẫn cần replication protocol, quorum, leader election, backup, failover và quy trình khôi phục dữ liệu phù hợp. StatefulSet quản lý danh tính và vòng đời Pod/PVC; tính nhất quán của dữ liệu do ứng dụng và hệ thống storage đảm nhiệm.

Khi scale StatefulSet xuống, PVC đã tạo có thể vẫn còn tùy chính sách retention. Khi xóa StatefulSet, PVC cũng không nên bị giả định là tự động xóa hoặc tự động giữ trong mọi cấu hình. Cần kiểm tra **persistentVolumeClaimRetentionPolicy** của StatefulSet và reclaim policy của PV trước thao tác xóa hoặc scale.

## 8. Reclaim policy: điều gì xảy ra khi PVC bị xóa?

Khi PVC bị xóa, PV có thể được xử lý theo reclaim policy:

| Reclaim policy | Hành vi khái quát | Rủi ro cần biết |
|---|---|---|
| Retain | PV chuyển sang trạng thái Released và tài nguyên storage có thể được giữ lại để quản trị viên xử lý. | Cần quy trình reclaim hoặc tạo claim mới; PV cũ không tự động trở lại Available. |
| Delete | PV và storage backend được provisioner xóa theo khả năng driver. | Dữ liệu có thể bị xóa vĩnh viễn nếu không có backup/snapshot. |

Reclaim policy áp dụng sau khi PVC bị xóa, không phải khi Pod bị xóa. Xóa Pod nhưng giữ PVC thường không giải phóng PV. Với dynamic provisioning, reclaim policy có thể được lấy từ StorageClass; cần kiểm tra policy thực tế trên PV.

Trước khi xóa PVC, hãy xác định:

1. PVC có đang được Pod hoặc StatefulSet sử dụng không?
2. PV nào đang bind với PVC?
3. Reclaim policy là Retain hay Delete?
4. Backend có snapshot/backup đã kiểm chứng không?
5. Có yêu cầu giữ dữ liệu phục vụ điều tra hoặc khôi phục không?

Không dùng lệnh xóa PVC như một cách “restart storage” khi chưa hiểu reclaim policy. Một thao tác tưởng như dọn tài nguyên có thể xóa luôn dữ liệu backend.

## 9. Phân loại dữ liệu và chọn nơi lưu

Một ứng dụng thực tế nên phân loại dữ liệu theo khả năng tái tạo, thời gian giữ và yêu cầu nhất quán.

| Nhóm dữ liệu | Ví dụ | Nơi lưu phù hợp | Điều cần bảo đảm |
|---|---|---|---|
| Cache có thể tạo lại | Cache kết quả truy vấn, file thumbnail tạm | Memory cache hoặc emptyDir | Có thể mất và được tạo lại; không là nguồn dữ liệu chính. |
| File tạm theo Pod | File trung gian, workspace của job | emptyDir | Chỉ cần tồn tại trong vòng đời Pod. |
| Cấu hình | Feature flag, endpoint, tham số | ConfigMap hoặc hệ thống cấu hình | Có versioning/reload rõ ràng; không lưu bí mật trong ConfigMap. |
| Bí mật | Password, API token, certificate | Secret hoặc secret manager tích hợp | RBAC, encryption at rest, rotation và giới hạn quyền đọc. |
| File người dùng | Upload, tài liệu, ảnh | Object storage hoặc PVC tùy workload | Bền vững, phân quyền, backup và truy xuất độc lập Pod. |
| Database state | Data files, WAL, index | PVC/PV hoặc database service | Durability, fsync, consistency, backup và recovery. |
| Checkpoint batch | Tiến độ xử lý, checkpoint | PVC hoặc database/object storage | Ghi checkpoint nguyên tử và có thể tiếp tục an toàn. |
| Log và audit | Application logs, audit events | stdout/stderr và hệ thống log tập trung | Lưu giữ, tìm kiếm, chống mất và chính sách retention. |

Không phải dữ liệu nào cũng cần PVC. Object storage thường phù hợp với file lớn hoặc dữ liệu cần truy cập từ nhiều replica; database service có thể phù hợp hơn cho dữ liệu có transaction. Chọn storage theo cách ứng dụng đọc/ghi, tính nhất quán, throughput, latency, khả năng mở rộng và mục tiêu phục hồi.

## 10. Backup, snapshot và khôi phục

Persistent storage bảo vệ dữ liệu qua một số vòng đời Pod, nhưng không thay thế backup. Nếu ứng dụng xóa nhầm dữ liệu, ghi dữ liệu hỏng hoặc bị tấn công, lỗi có thể được ghi xuống volume bền vững ngay lập tức.

Cần phân biệt:

- **Replication:** tạo bản sao hoạt động để tăng khả năng sẵn sàng; lỗi logic hoặc xóa nhầm có thể lan sang bản sao.
- **Snapshot:** ghi nhận trạng thái volume tại một thời điểm theo khả năng storage driver; không phải mọi snapshot đều nhất quán ở cấp ứng dụng.
- **Backup:** bản sao phục vụ khôi phục, thường cần được lưu ở vị trí độc lập với hệ thống nguồn.
- **Restore:** quy trình đưa dữ liệu trở lại môi trường có thể sử dụng và xác minh tính đúng đắn.

Với database, snapshot khi tiến trình đang ghi có thể chỉ đạt mức crash-consistent. Để đạt application-consistent, cần cơ chế freeze/quiesce, checkpoint, backup API hoặc quy trình database-native phù hợp. Với nhiều volume có quan hệ dữ liệu, cần snapshot group hoặc phối hợp backup để các volume phản ánh cùng một mốc nhất quán.

Một quy trình backup/restore có thể gồm:

1. Xác định RPO (mức mất dữ liệu tối đa chấp nhận) và RTO (thời gian khôi phục mục tiêu).
2. Chọn cách backup phù hợp: database-native, CSI snapshot, volume backup hoặc object storage replication.
3. Lưu bản backup ở miền lỗi độc lập, có mã hóa và quyền truy cập riêng.
4. Ghi metadata cần thiết: thời điểm, ứng dụng, PVC/PV, phiên bản schema và key quản lý.
5. Kiểm thử restore định kỳ trong môi trường tách biệt.
6. Xác minh dữ liệu, tính nhất quán và khả năng ứng dụng khởi động sau restore.
7. Đo thời gian khôi phục thực tế và cập nhật runbook.

Snapshot nhanh không đồng nghĩa có thể khôi phục thành công. Chỉ khi đã thử restore và kiểm tra ứng dụng mới có bằng chứng rằng quy trình bảo vệ dữ liệu hoạt động.

## 11. Ví dụ: phân biệt dữ liệu tạm và dữ liệu cần giữ khi Pod bị thay thế

Một ứng dụng xử lý hóa đơn có ba loại dữ liệu:

- File PDF đang render: có thể tạo lại nếu job thất bại.
- File upload của khách hàng: phải tồn tại qua rollout và thay Pod.
- Database chứa trạng thái hóa đơn: phải có durability và backup.

Thiết kế có thể tách như sau:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: invoice-api
  namespace: production
spec:
  replicas: 2
  selector:
    matchLabels:
      app: invoice-api
  template:
    metadata:
      labels:
        app: invoice-api
    spec:
      containers:
        - name: api
          image: example/invoice-api:2.1
          volumeMounts:
            - name: scratch
              mountPath: /tmp/render
            - name: uploads
              mountPath: /srv/uploads
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: 1Gi
        - name: uploads
          persistentVolumeClaim:
            claimName: invoice-uploads
~~~

PVC **invoice-uploads** được tạo riêng và quản lý vòng đời độc lập với Pod. emptyDir scratch chỉ dùng cho file render tạm. Database có thể là dịch vụ độc lập hoặc workload stateful có PVC và backup riêng.

Với hai replica cùng mount một claim, cần xem access mode và khả năng backend. Nếu dùng RWO, hai Pod chỉ có thể cùng mount read-write khi phù hợp với quy tắc một node và driver; không nên giả định RWO hỗ trợ hai Pod trên hai node. Nếu cả hai replica cần ghi upload từ nhiều node, cần backend hỗ trợ RWX hoặc object storage. Dù dùng RWX, ứng dụng vẫn cần xử lý tên file trùng, ghi đồng thời, atomic rename và quyền truy cập.

Nếu upload chỉ được lưu trên PVC RWO gắn với một node, rollout có thể bị chậm khi Pod mới cần volume trong lúc Pod cũ chưa nhả attachment. Thiết kế storage phải phù hợp với chiến lược rollout và số replica, không chỉ với dung lượng cần lưu.

## 12. Kiểm tra storage trước và sau khi thay Pod

Trước khi rollout hoặc xóa Pod, hãy xác định dữ liệu cần giữ và volume nào đang được mount. Sau khi Pod mới được tạo, xác minh claim và nội dung dữ liệu theo quy trình phù hợp.

Các lệnh thường dùng:

~~~bash
# Liệt kê Pod và PVC trong namespace
kubectl get pods -n production -o wide
kubectl get pvc -n production

# Xem PVC được bind với PV nào
kubectl describe pvc invoice-uploads -n production
kubectl get pv

# Xem StorageClass và reclaim policy
kubectl get storageclass
kubectl describe pv <pv-name>

# Xem volume và mount trong Pod
kubectl describe pod <pod-name> -n production
kubectl get pod <pod-name> -n production -o yaml

# Kiểm tra StatefulSet và claim
kubectl get statefulset -n production
kubectl get pvc -n production -o wide
~~~

Khi kiểm tra một Pod mới, xác nhận:

- Pod mới tham chiếu đúng PVC.
- PVC vẫn Bound với PV mong muốn.
- Volume đã attach/mount thành công trên node mới.
- Application process có quyền đọc/ghi đúng đường dẫn.
- Dữ liệu cần giữ thực sự hiện diện và có thể đọc được.
- Ứng dụng khôi phục transaction hoặc checkpoint an toàn sau khi khởi động.

Không nên chỉ kiểm tra PVC ở trạng thái Bound rồi kết luận dữ liệu đã an toàn. Bound xác nhận claim đã gắn với một PV; nó không xác nhận file còn nguyên vẹn, ứng dụng đọc được, backup có thể restore hoặc dữ liệu nhất quán.

## 13. Những hiểu lầm thường gặp

- **“Container restart không làm mất dữ liệu.”** Pod có thể giữ nguyên UID nhưng writable layer của container được tạo lại; file chỉ lưu trong layer cũ có thể mất.
- **“emptyDir là persistent storage.”** emptyDir tồn tại qua container restart nhưng chỉ trong vòng đời Pod trên node.
- **“PVC bị xóa khi Pod bị xóa.”** PVC là object độc lập; xóa Pod thường không xóa PVC, trừ các chính sách hoặc thao tác khác tác động đến claim.
- **“PVC Bound nghĩa là dữ liệu được backup.”** Bound chỉ thể hiện claim đã bind với PV; backup và restore là quy trình riêng.
- **“ReadWriteOnce nghĩa là chỉ một Pod.”** RWO là read-write một node; nhiều Pod trên cùng node có thể cùng mount tùy backend. RWOP mới thể hiện giới hạn một Pod.
- **“ReadWriteMany bảo đảm nhiều writer không xung đột.”** RWX cho phép mount từ nhiều node nếu backend hỗ trợ; ứng dụng vẫn cần khóa và cơ chế nhất quán.
- **“StatefulSet tự quản lý tính nhất quán database.”** StatefulSet quản lý danh tính Pod và PVC; replication, quorum, backup và recovery thuộc ứng dụng/database.
- **“PersistentVolume luôn di chuyển được sang node khác.”** Topology, zone, access mode, CSI driver và backend có thể giới hạn vị trí mount.
- **“Snapshot là backup đầy đủ.”** Snapshot có thể chỉ crash-consistent và vẫn nằm trong cùng miền lỗi; cần backup độc lập và kiểm thử restore.
- **“Storage còn dung lượng nghĩa là đủ hiệu năng.”** IOPS, throughput, latency, attach limit và network path cũng có thể trở thành bottleneck.

## 14. Câu hỏi tự kiểm tra

1. Vì sao file trong writable layer có thể mất khi container restart dù Pod UID không đổi?
2. emptyDir khác PVC như thế nào về vòng đời khi Pod bị thay thế?
3. Khi nào nên dùng object storage thay vì PVC cho file upload?
4. RWO khác RWOP ở điểm nào, và vì sao RWO không đồng nghĩa chỉ một Pod?
5. StatefulSet giúp quản lý danh tính và PVC của replica như thế nào?
6. Reclaim policy Retain và Delete tạo ra rủi ro khác nhau ra sao khi xóa PVC?
7. Vì sao PVC Bound không đủ chứng minh dữ liệu đã được bảo vệ?
8. Snapshot crash-consistent khác application-consistent như thế nào?
9. Khi hai replica cùng mount RWX volume, ứng dụng phải xử lý những vấn đề gì?
10. Khi Pod mới được tạo trên node khác, cần kiểm tra những điều kiện nào để volume có thể được mount lại?

Để xác định dữ liệu cần tồn tại khi workload bị thay thế, hãy bắt đầu từ yêu cầu nghiệp vụ và thời gian lưu giữ, sau đó chọn nơi lưu phù hợp với vòng đời đó. Writable layer và emptyDir phục vụ dữ liệu tạm; PVC/PV tách dữ liệu khỏi vòng đời Pod; StatefulSet hỗ trợ workload cần danh tính và claim ổn định; backup/restore bảo vệ dữ liệu trước những lỗi vượt quá khả năng tự phục hồi của cluster. Khi hiểu rõ các ranh giới này, đội ngũ có thể rollout và thay Pod mà không vô tình biến dữ liệu nghiệp vụ thành dữ liệu tạm.

