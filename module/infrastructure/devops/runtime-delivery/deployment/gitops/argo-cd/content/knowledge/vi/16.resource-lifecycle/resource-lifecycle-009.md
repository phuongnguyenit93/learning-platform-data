# Đánh giá namespace, PVC và dữ liệu bền vững trước thay đổi vòng đời

## Mục tiêu và tình huống

Một thay đổi Git có thể chỉ sửa vài dòng nhưng tác động đến dữ liệu đang được ứng dụng sử dụng. Đổi namespace, đổi tên release Helm, xóa Application hoặc tái tạo StatefulSet đều có thể làm thay đổi quan hệ giữa workload và storage. Trạng thái `Synced` chỉ cho biết kết quả đối soát cấu hình trong phạm vi Argo CD; nó không chứng minh dữ liệu cũ còn đọc được hoặc backup có thể phục hồi.

Bài học này thuộc phần vòng đời tài nguyên của DEVOPS_ARGO_CD. Mục tiêu là lập được bản đánh giá trước thay đổi: Namespace nào sẽ bị tác động, PVC nào đang được sử dụng, PVC gắn với PV và volume backend nào, chính sách xóa nào có hiệu lực, và phục hồi dữ liệu bằng cách nào nếu kết quả không đúng kế hoạch.

Tình huống xuyên suốt là ứng dụng `orders` đang lưu dữ liệu ở PVC `orders-data` trong namespace `commerce`. Nhóm vận hành muốn nâng chart, đổi namespace hoặc dừng Application. Trước khi sync, câu hỏi quan trọng không chỉ là “manifest có hợp lệ không”, mà là “sau thao tác, ứng dụng sẽ dùng dữ liệu nào và dữ liệu hiện tại có thể phục hồi không”.

## 1. Tách cấu hình, object và dữ liệu thực

Có ít nhất bốn lớp cần xem riêng:

| Lớp | Ví dụ | Nguồn bằng chứng |
| --- | --- | --- |
| Desired state | Application, Helm values, Kustomize overlay, manifest PVC | Git và manifest đã render tại revision cụ thể |
| Object Kubernetes | Namespace, StatefulSet, PVC, PV | API live, UID, owner reference, finalizer |
| Storage backend | CSI volume, share, disk hoặc bucket liên quan | CSI driver và hệ thống lưu trữ |
| Dữ liệu ứng dụng | Transaction, file upload, schema, metadata nghiệp vụ | Kiểm tra ứng dụng, backup và thử restore |

Git thường lưu yêu cầu tạo storage và cách mount, không chứa nội dung volume. Tạo lại một PVC từ Git có thể cấp một volume rỗng. Tạo lại Deployment thành công có thể chỉ làm ứng dụng khởi động trên volume mới, rồi trông vẫn khỏe mạnh vì ứng dụng tự khởi tạo dữ liệu ban đầu.

Vì vậy, các bằng chứng sau trả lời những câu hỏi khác nhau:

~~~text
Manifest giống trước       → cấu hình được khai báo giống trước
PVC cùng tên               → cùng tọa độ tên trong namespace
PVC cùng UID               → cùng một lần tồn tại của PVC
PV và volume handle khớp   → vẫn liên kết storage đã xác định
Dữ liệu được kiểm tra      → nội dung cần thiết còn sử dụng được
Restore thử thành công     → đường phục hồi đã được kiểm chứng trong phạm vi thử
~~~

Không dùng một dòng ở trên để suy ra tất cả các dòng còn lại.

### 1.1. Chuỗi tác động cần vẽ trước khi sửa

~~~mermaid
flowchart TD
    G[Git và nguồn sinh manifest] --> A[Application / ApplicationSet]
    A --> N[Namespace và workload]
    N --> C[PVC trong namespace]
    C --> V[PV cấp cluster]
    V --> B[Volume trên storage backend]
    W[StatefulSet / operator / garbage collector] --> C
    D[Prune / cascade / xóa Namespace] --> N
    D --> C
    B --> R[Backup, snapshot và đường restore]
~~~

Sơ đồ là danh sách quan hệ cần điều tra, không phải mọi mũi tên đều tồn tại ở mọi hệ thống. Ví dụ PVC của StatefulSet có thể được sinh từ `volumeClaimTemplates` thay vì được Application quản lý trực tiếp bằng một manifest PVC.

## 2. Đánh giá Namespace trước

Namespace là phạm vi của PVC, Pod, Secret và nhiều custom resource. PV và StorageClass là resource cấp cluster. Do đó xóa namespace không có nghĩa trực tiếp xóa PV như một object nằm trong namespace, nhưng PVC trong namespace có thể bị xóa, từ đó kích hoạt chính sách xử lý PV/backend. [Kubernetes Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/).

### 2.1. Namespace do ai quản lý?

Cần xác định:

- Có manifest `kind: Namespace` trong nguồn Git nào?
- Application nào đang nhận tracking đối với Namespace?
- Có Application nền tảng hoặc công cụ khác cùng quản lý metadata của Namespace không?
- Namespace chứa resource của riêng một ứng dụng hay của nhiều nhóm?
- Resource được operator tạo có nằm ngoài danh sách manifest trực tiếp không?
- Có automation dọn môi trường, preview environment hoặc tenant nào có thể xóa Namespace?

`Application.spec.destination.namespace` là thông tin đích. `CreateNamespace=true` hỗ trợ tạo namespace đích nếu thiếu. Không suy từ hai cấu hình đó rằng Namespace chắc chắn được quản lý vòng đời như một manifest Namespace khai báo trong Git.

Hành vi tracking Namespace và `managedNamespaceMetadata` cần đối chiếu phiên bản, manifest và metadata live. Nếu có manifest Namespace tường minh, phải đưa nó vào đánh giá prune/cascade. Tránh tự thêm tracking metadata lên namespace dùng chung để ép ownership. [Argo CD Create Namespace và Namespace Metadata](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#create-namespace).

### 2.2. Xóa Namespace là phạm vi xóa rộng

Xóa Namespace yêu cầu cleanup các resource bên trong, kể cả resource không xuất hiện trong Application đang xem. Thao tác là bất đồng bộ; namespace có thể ở `Terminating` trong khi controller tiếp tục xử lý nội dung. [Quản trị và xóa Namespace](https://kubernetes.io/docs/tasks/administer-cluster/namespaces/#deleting-a-namespace).

Ví dụ:

~~~text
commerce
├── Deployment orders
├── PVC orders-data
├── Secret kết nối database
├── Custom resource do operator quản lý
└── PVC reporting-cache của một Application khác
~~~

Nếu Application `orders` quản lý cả Namespace `commerce` và đợt thay đổi xóa Namespace, phạm vi tác động có thể vượt quá tập resource của `orders`. `Delete=false` trên một PVC là chỉ dẫn cho Argo CD trong một ngữ cảnh cleanup, không phải cơ chế ngăn namespace controller xóa PVC.

Với namespace dùng chung, nên có một chủ sở hữu vòng đời rõ ràng. Việc nhiều Application cùng triển khai vào một namespace không yêu cầu mỗi Application cùng quản lý manifest Namespace đó.

### 2.3. Đổi namespace không phải di chuyển dữ liệu

Đổi `destination.namespace` hoặc namespace của workload tạo ra tập tọa độ resource khác. PVC `commerce/orders-data` và PVC `commerce-v2/orders-data` là hai claim khác nhau.

Một thay đổi như vậy cần được đánh giá như migration:

1. Tạo nơi đích và điều kiện chạy phù hợp.
2. Chuyển hoặc phục hồi dữ liệu bằng cơ chế storage/ứng dụng.
3. Kiểm tra dữ liệu tại nơi đích.
4. Chuyển lưu lượng và quyền ghi theo kế hoạch.
5. Chỉ xử lý tài nguyên cũ sau khi có bằng chứng và phương án quay lại phù hợp.

Không coi việc ứng dụng ở namespace mới đạt `Healthy` là bằng chứng dữ liệu đã được chuyển.

## 3. Đọc chuỗi PVC → PV → backend

PVC là yêu cầu và liên kết sử dụng storage trong namespace. PV biểu diễn storage ở cấp cluster. Sau khi bound, phải xem cả PVC và PV live, không chỉ StorageClass hoặc file YAML.

Một bản kê tối thiểu:

| Thông tin | Vì sao cần |
| --- | --- |
| Cluster, namespace, PVC name và UID | Phân biệt môi trường và lần tồn tại của claim |
| `spec.volumeName`, PV name và UID | Theo liên kết thật từ claim đến volume |
| `PV.spec.claimRef`, gồm UID | Đối chiếu claim được bind có đúng object không |
| StorageClass, CSI driver, volume handle | Tìm storage backend và cơ chế provision |
| Capacity, access modes, volume mode | Biết yêu cầu sử dụng và giới hạn mount |
| Reclaim policy live của PV | Dự kiến xử lý khi claim bị xóa |
| Finalizer, deletion timestamp, owner reference | Nhận biết việc xóa đã bắt đầu hoặc đường GC khác |
| Workload đang mount và controller sinh claim | Hiểu ai dùng và ai có thể xóa claim |
| Backup/snapshot/restore gần nhất | Đánh giá khả năng phục hồi |

Dữ liệu nhạy cảm như Secret của ứng dụng không cần được xuất ra chỉ để kiểm kê quan hệ storage. Ghi volume handle trong hồ sơ nội bộ phù hợp vì nó là thông tin định danh hạ tầng, không phải nội dung cần công khai trong bài báo cáo.

### 3.1. Reclaim policy nằm ở PV thật

| PV reclaim policy | Điều cần dự kiến khi PVC bị xóa |
| --- | --- |
| `Delete` | Với plugin/driver hỗ trợ, PV và storage asset tương ứng có thể bị xóa |
| `Retain` | Volume được giữ để xử lý thủ công; không tự biến thành một PVC mới đã sẵn sàng cho ứng dụng |

PVC bị xóa với PV `Retain` có thể để PV ở trạng thái `Released`. Dữ liệu còn trên backend không đồng nghĩa claim mới cùng tên tự bind lại chính xác. UID của claim cũ vẫn là thông tin cần xem khi lập kế hoạch tái sử dụng.

Storage protection có thể trì hoãn xóa PVC/PV đang sử dụng. Đây là cơ chế phối hợp vòng đời, không phải backup hoặc luật giữ dữ liệu vô thời hạn. [Persistent Volumes: lifecycle, protection và reclaiming](https://kubernetes.io/docs/concepts/storage/persistent-volumes/).

### 3.2. StorageClass không thay thế kiểm tra PV hiện có

PV được provision động lấy reclaim policy từ StorageClass khi tạo; StorageClass không khai báo policy thì mặc định thường là `Delete` theo API. Đổi policy của class không phải bằng chứng mọi PV đã tồn tại đều đổi theo.

StorageClass còn ảnh hưởng binding mode, topology và khả năng expansion. `WaitForFirstConsumer` có thể khiến PVC chờ đến khi có Pod tiêu thụ; expansion cần hỗ trợ và không phải cơ chế thu nhỏ volume. [Storage Classes](https://kubernetes.io/docs/concepts/storage/storage-classes/).

Nếu phương án bảo toàn cần đổi PV hiện tại sang `Retain`, phải xử lý như thay đổi storage có kiểm soát: xác định đúng PV/claim/backend, cập nhật đúng nguồn sở hữu và đọc lại policy live trước thao tác gây xóa. Không đợi PVC đã bị xóa mới xem policy là gì. [Thay đổi reclaim policy của PV](https://kubernetes.io/docs/tasks/administer-cluster/change-pv-reclaim-policy/).

`Retain` vẫn cần chủ sở hữu xử lý volume được giữ, quyền truy cập, mã hóa và cleanup sau này. Nó không ngăn ứng dụng đang mount ghi hỏng hoặc xóa nội dung bên trong filesystem.

### 3.3. Access mode không chứng minh an toàn dữ liệu

`ReadWriteOnce` gắn với việc mount đọc/ghi theo node; không nên diễn giải thành “chỉ có một Pod có thể ghi”. Nhiều Pod trên cùng node có thể cùng truy cập trong những cấu hình phù hợp.

Trong migration database, cần cơ chế phối hợp writer của chính hệ thống, không dựa riêng vào access mode. Mount thành công cũng không chứng minh schema và dữ liệu tương thích với phiên bản ứng dụng mới.

## 4. Kiểm tra nguồn tạo PVC và các đường xóa

Một PVC có thể đến từ:

- Manifest PVC được Argo CD quản lý trực tiếp.
- `volumeClaimTemplates` của StatefulSet.
- Operator tạo PVC từ custom resource.
- Công cụ backup/restore hoặc người quản trị tạo sẵn.
- Một hệ thống khác mà workload hiện tại chỉ tham chiếu.

Điều này quyết định nơi phải sửa chính sách. Annotation đặt trong một file PVC không tồn tại trong tập manifest render sẽ không tự lan sang PVC được StatefulSet hoặc operator sinh ra.

### 4.1. StatefulSet retention khác PV reclaim policy

StatefulSet có thể khai báo:

~~~yaml
spec:
  persistentVolumeClaimRetentionPolicy:
    whenDeleted: Retain
    whenScaled: Retain
~~~

`whenDeleted` điều khiển claim được tạo từ template khi StatefulSet bị xóa; `whenScaled` áp dụng khi scale giảm replica. Giá trị mặc định là `Retain`. Cơ chế này ổn định từ Kubernetes 1.32, nhưng môi trường cũ cần kiểm tra phiên bản/khả năng hỗ trợ.

Nếu policy là `Delete`, controller có thể dùng owner references để PVC được garbage collector xóa theo vòng đời tương ứng. Sau khi PVC bị xóa, reclaim policy của PV tiếp tục quyết định bước storage tiếp theo. Hai policy nằm ở hai tầng. [StatefulSet PVC retention](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/#persistentvolumeclaim-retention).

Ví dụ chuỗi cần đánh giá:

~~~text
Scale StatefulSet từ 3 xuống 1
    → whenScaled của StatefulSet là Delete?
        → PVC của replica bị loại có bị GC không?
            → PV tương ứng là Delete hay Retain?
                → dữ liệu/backend sẽ còn gì?
~~~

Không suy từ câu “StatefulSet thường giữ PVC” rằng mọi StatefulSet/operator trong môi trường đều giữ claim ở mọi thao tác.

### 4.2. Chính sách Argo CD chỉ chặn đúng đường đi của nó

Ví dụ PVC được quản lý trực tiếp:

~~~yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-options: Prune=false,Delete=false
~~~

`Prune=false` liên quan cleanup resource dư khi sync; `Delete=false` liên quan cleanup khi Application bị xóa. Hai option không thay đổi reclaim policy của PV.

`Prune=confirm` hoặc `Delete=confirm` có thể thêm bước xác nhận theo thao tác, nhưng không tạo backup. Cần sync thành công để metadata live có chính sách dự kiến trước khi thực hiện thay đổi vòng đời. [Argo CD Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

Các cơ chế này không bảo vệ trước mọi nguồn xóa:

| Đường tác động | Cần xem thêm |
| --- | --- |
| Namespace bị xóa | Namespace controller và mọi resource bên trong |
| StatefulSet scale/delete | PVC retention và owner reference |
| Operator xóa claim | Chính sách của operator và custom resource |
| Người dùng xóa trực tiếp PVC/PV | RBAC, admission và quy trình storage |
| Backend bị xóa bên ngoài Kubernetes | Quyền và retention tại storage provider |
| Ứng dụng ghi sai dữ liệu | Backup, tính nhất quán và khôi phục ở mức ứng dụng |

### 4.3. Force và đổi tên có thể làm thay đổi storage identity

Trước khi dùng `Force`/`Replace` để vượt một lỗi immutable field, hãy xem resource nào sẽ bị tái tạo. Xóa rồi tạo lại PVC có thể cấp volume mới. Đổi tên claim hoặc thay cách chart sinh tên có thể được render thành “tạo resource mới, resource cũ thành dư”.

Đừng dùng một lần sync thành công sau recreate như bằng chứng việc chuyển dữ liệu đã hoàn tất. Với immutable field liên quan storage, cần phương án migration hoặc restore được kiểm chứng.

## 5. Backup, snapshot và rollback trả lời các câu hỏi khác nhau

### 5.1. Các mức bằng chứng

| Bằng chứng | Điều có thể kết luận | Giới hạn |
| --- | --- | --- |
| PVC Bound | Claim đã có liên kết storage | Không chứng minh nội dung đúng |
| Pod đọc được một file thử | Mount và đường dữ liệu đó hoạt động | Không chứng minh toàn database nhất quán |
| Snapshot readyToUse | Storage snapshot sẵn sàng theo cơ chế driver | Chưa chứng minh ứng dụng restore được |
| Backup job thành công | Công cụ hoàn tất bước backup theo cấu hình | Cần kiểm tra vị trí, quyền, retention và thử phục hồi |
| Restore vào nơi tách biệt, kiểm tra nghiệp vụ đạt | Có bằng chứng phục hồi trong phạm vi đã thử | Cần ghi phiên bản, dữ liệu, thời gian và điều kiện thử |

VolumeSnapshot là API cần CRD/controller và CSI driver hỗ trợ. Snapshot có quan hệ riêng với VolumeSnapshotContent và storage snapshot phía backend; chính sách xóa của snapshot cũng cần được đọc. [Kubernetes Volume Snapshots](https://kubernetes.io/docs/concepts/storage/volume-snapshots/).

VolumeSnapshotClass xác định driver và deletion policy cho snapshot được tạo động. Snapshot bị đặt trong cùng phạm vi namespace hoặc cùng backend không mặc nhiên là bản sao độc lập trước mọi loại sự cố. [Volume Snapshot Classes](https://kubernetes.io/docs/concepts/storage/volume-snapshot-classes/).

### 5.2. Tính nhất quán của dữ liệu

Với database, nhiều file và volume có thể cần cùng một điểm nhất quán. Snapshot storage khi ứng dụng vẫn ghi có thể đòi hỏi cơ chế phối hợp của database, flush/quiesce, transaction log hoặc backup ở mức ứng dụng.

Không áp dụng quy tắc “snapshot đã ready là dữ liệu database chắc chắn tốt” cho mọi driver và database. Quy trình cần theo tài liệu của hệ thống dữ liệu cụ thể.

Trước thay đổi, ghi rõ:

- Điểm thời gian dữ liệu có thể phục hồi.
- Khoảng dữ liệu chấp nhận mất nếu phải restore.
- Thời gian dự kiến để phục hồi và kiểm tra.
- Cách giữ lại bản sao sau khi namespace/cluster/backend nguồn không còn.
- Secret, khóa mã hóa và quyền truy cập cần cho restore.
- Phiên bản ứng dụng/schema tương thích với bản backup.

Khoảng dữ liệu chấp nhận mất thường được gọi là RPO; thời gian phục hồi mục tiêu thường được gọi là RTO. Các giá trị phải đi cùng phép thử và năng lực thực tế, không chỉ là con số trong biểu mẫu.

### 5.3. Rollback Git không quay ngược dữ liệu

Một hook nâng schema có thể chạy trước hoặc trong triển khai. Revert commit có thể đưa Deployment về image cũ, nhưng schema hoặc dữ liệu đã chuyển vẫn giữ trạng thái mới.

Cần quyết định riêng:

~~~text
Khôi phục cấu hình nào?
Khôi phục dữ liệu từ điểm nào?
Phiên bản cũ có đọc được dữ liệu/schema hiện tại không?
Có cần dừng writer trước khi phục hồi không?
Làm thế nào tránh hai nơi cùng nhận ghi?
~~~

`Synced` và `Healthy` không thay thế câu trả lời. Nếu chỉ có khả năng tiến về phía trước sau migration, phải nêu rõ trong kế hoạch thay đổi, không gọi mọi thao tác revert là rollback an toàn.

## 6. Quy trình đánh giá trước thay đổi

### 6.1. Bước 1: mô tả thao tác cụ thể

Không ghi chung “nâng ứng dụng”. Ghi một trigger có thể kiểm chứng:

~~~text
Application: orders-prod
Nguồn: chart orders từ version X sang version Y
Revision đã chốt: ...
Namespace hiện tại: commerce
Namespace sau thay đổi: commerce
Tên StatefulSet/PVC dự kiến: ...
Prune/cascade/recreate có được dùng: ...
Hook hoặc migration dữ liệu: ...
~~~

Nếu thay đổi đổi namespace hoặc tên claim, đánh dấu đây là thay đổi liên kết storage. Nếu xóa ApplicationSet, xem cả Application con và resource của chúng.

### 6.2. Bước 2: render và lập tập thay đổi

So sánh tại revision cụ thể:

- Namespace nào được tạo, cập nhật hoặc mất khỏi desired state.
- PVC nào đổi tên, biến mất hoặc đổi tham số.
- StatefulSet nào đổi tên, template claim hoặc retention policy.
- Chart có chuyển `existingClaim` sang tạo claim mới không.
- Workload đổi `claimName` sang volume nào.
- Secret, ServiceAccount, endpoint và hook liên quan dữ liệu có đổi không.

Không chỉ tìm chuỗi `kind: PersistentVolumeClaim`: claim được sinh bởi StatefulSet/operator có thể không xuất hiện như manifest PVC độc lập.

Diff của Argo CD giúp nhìn cấu hình; inventory live và tài liệu controller giúp hiểu tác động dữ liệu. Một diff không có thay đổi PVC vẫn có thể chứa thay đổi StatefulSet retention hoặc hook ảnh hưởng dữ liệu.

### 6.3. Bước 3: nối từng resource đến backend và backup

Với mỗi tập dữ liệu cần giữ, điền một hàng:

| Tập dữ liệu | Workload/nguồn tạo PVC | PVC UID → PV → backend | Đường xóa có thể xảy ra | Cách phục hồi |
| --- | --- | --- | --- | --- |
| Orders DB | StatefulSet hoặc operator đã xác định | Giá trị live đã chụp | Scale, delete, Namespace, cascade | Backup ID, điểm dữ liệu và kết quả restore |
| Upload | PVC được quản lý trực tiếp | Giá trị live đã chụp | Prune/rename claim | Snapshot/backup đã kiểm chứng |
| Audit | Dịch vụ dữ liệu ngoài cluster | Endpoint và chủ sở hữu | Hook/API hoặc thay credential | Runbook của dịch vụ dữ liệu |

Không điền “Retain nên an toàn” vào cột phục hồi. Retain chỉ là một phần của chính sách vòng đời, không phải chứng cứ restore.

### 6.4. Bước 4: xác định điều kiện dừng và hoàn tất

Ví dụ điều kiện dừng trước sync:

- Chưa biết Namespace dùng chung do ai quản lý.
- Không nối được một PVC quan trọng đến PV/backend.
- Render đổi tên claim ngoài ý định.
- Backup gần nhất chưa đọc được hoặc chưa có bằng chứng restore phù hợp.
- Policy live khác chính sách dùng trong kế hoạch.
- Chưa có cách phối hợp writer khi chuyển dữ liệu.
- Không xác định được tác động của hook migration.

Ví dụ điều kiện hoàn tất:

- Ứng dụng đọc đúng tập dữ liệu đã xác định.
- PVC/PV/backend khớp phương án giữ hoặc chuyển.
- Kiểm tra nghiệp vụ và tính nhất quán đạt.
- Có chủ sở hữu cho volume/snapshot/resource cũ được giữ.
- Không có tài nguyên đang chờ xóa ngoài dự kiến.
- Kế hoạch phục hồi sau thay đổi đã được cập nhật.

Các điều kiện này phục vụ đánh giá kỹ thuật. Việc có cần bước phê duyệt tổ chức riêng hay không phụ thuộc quy trình của môi trường, không được suy từ trạng thái Argo CD.

## 7. Đọc inventory bằng PowerShell

Các lệnh dưới đây là hướng dẫn, cần thay context/namespace theo môi trường. Chúng chỉ đọc metadata và liên kết cần thiết.

### 7.1. Namespace và phạm vi resource

~~~powershell
$targetContext = 'lab-k8s'
$targetNamespace = 'persistent-data-lab'

kubectl --context $targetContext get namespace $targetNamespace -o yaml
if ($LASTEXITCODE -ne 0) { throw 'Không đọc được namespace mục tiêu' }

$resourceKinds = kubectl --context $targetContext api-resources --verbs=list --namespaced=true -o name
if ($LASTEXITCODE -ne 0) { throw 'API discovery không hoàn tất' }

$inventoryFailures = @()
foreach ($resourceKind in $resourceKinds) {
    kubectl --context $targetContext -n $targetNamespace get $resourceKind -o name
    if ($LASTEXITCODE -ne 0) { $inventoryFailures += $resourceKind }
}
if ($inventoryFailures.Count -gt 0) {
    $inventoryFailures
    throw 'Inventory chưa đầy đủ; xác minh các API hoặc quyền list bị lỗi'
}
~~~

Lệnh `get all` không liệt kê mọi resource. Ngay cả vòng lặp discovery trên cũng chỉ bao phủ các API quan sát/list được tại thời điểm đó; lỗi discovery, RBAC hoặc APIService phải được xử lý, không coi danh sách rỗng là namespace chắc chắn trống.

Đọc `deletionTimestamp`, condition và `spec.finalizers` của Namespace nếu nó đang Terminating. Không dùng việc gỡ finalizer Namespace làm bước đầu tiên để dọn một inventory chưa hiểu rõ.

### 7.2. Theo một PVC đến PV

~~~powershell
$pvcName = 'demo-data'
$rawClaim = kubectl --context $targetContext -n $targetNamespace get pvc $pvcName -o json
if ($LASTEXITCODE -ne 0) { throw 'Không đọc được PVC' }

$claim = $rawClaim | ConvertFrom-Json
$pvName = $claim.spec.volumeName
if (-not $pvName) { throw 'PVC chưa có volumeName; kiểm tra Pending/binding trước' }

$rawVolume = kubectl --context $targetContext get pv $pvName -o json
if ($LASTEXITCODE -ne 0) { throw 'Không đọc được PV đã liên kết' }

$volume = $rawVolume | ConvertFrom-Json
[PSCustomObject]@{
    Namespace = $claim.metadata.namespace
    PVC = $claim.metadata.name
    PVC_UID = $claim.metadata.uid
    PVC_Phase = $claim.status.phase
    PVC_DeletionTimestamp = $claim.metadata.deletionTimestamp
    PV = $volume.metadata.name
    PV_UID = $volume.metadata.uid
    ClaimRefUID = $volume.spec.claimRef.uid
    ReclaimPolicy = $volume.spec.persistentVolumeReclaimPolicy
    StorageClass = $claim.spec.storageClassName
    CSIDriver = $volume.spec.csi.driver
    VolumeHandle = $volume.spec.csi.volumeHandle
    PVC_Finalizers = @($claim.metadata.finalizers) -join ','
    PV_Finalizers = @($volume.metadata.finalizers) -join ','
}

if ($volume.spec.claimRef.uid -ne $claim.metadata.uid) {
    throw 'ClaimRef UID không khớp PVC; cần điều tra trước thay đổi'
}
~~~

PV không dùng CSI có thể không có `spec.csi`; cần theo loại volume thực tế thay vì kết luận thiếu handle là không có storage.

Đọc StorageClass theo tên nếu PVC có class, và đọc controller/workload đang tham chiếu claim. Với PVC không có StorageClass, không tự chọn default class rồi coi nó là nguồn gốc của PV hiện tại.

### 7.3. Tìm Pod đang tham chiếu claim

~~~powershell
$rawPods = kubectl --context $targetContext -n $targetNamespace get pods -o json
if ($LASTEXITCODE -ne 0) { throw 'Không đọc được Pod' }

$podList = $rawPods | ConvertFrom-Json
$podList.items | Where-Object {
    @($_.spec.volumes | Where-Object {
        $_.persistentVolumeClaim.claimName -eq $pvcName
    }).Count -gt 0
} | ForEach-Object {
    [PSCustomObject]@{
        Pod = $_.metadata.name
        UID = $_.metadata.uid
        Node = $_.spec.nodeName
        DeletionTimestamp = $_.metadata.deletionTimestamp
        OwnerKinds = @($_.metadata.ownerReferences.kind) -join ','
        OwnerNames = @($_.metadata.ownerReferences.name) -join ','
    }
}
~~~

Không có Pod hiện tại tham chiếu claim không có nghĩa dữ liệu không còn giá trị. Nó có thể là dữ liệu của replica scale xuống, môi trường đang tạm dừng hoặc tập dữ liệu chờ bàn giao.

## 8. Thực hành: chứng minh dữ liệu còn qua thay Pod

### 8.1. Phạm vi và điều kiện

Lab dùng một namespace mới, một PVC mới và dữ liệu thử. Không xóa Namespace, PVC hay PV gốc để chứng minh persistence.

Giả định:

- Kubernetes context là `lab-k8s`.
- Argo CD context là `lab-cd`, control plane ở `argocd`.
- Có StorageClass lab đã được người quản trị xác định và đủ khả năng provision.
- AppProject lab cho phép repository, namespace và loại resource cần thiết.
- Application độc lập, không có hook, auto-sync hoặc Force/Replace.
- Có quyền đọc PV/StorageClass và exec vào Pod lab để kiểm chứng.

Chọn StorageClass thật sau khi đọc policy, provisioner và binding mode. Không tạo một StorageClass tùy ý chỉ để “cho PVC Bound”, vì backend thực tế phụ thuộc driver của cluster.

Tạo Namespace ngoài đường dẫn workload của Application:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: persistent-data-lab
~~~

Apply bằng context lab. Không để namespace này trở thành một resource vô tình bị prune trong bài thử.

### 8.2. PVC và Deployment trong Git

`persistent-demo/pvc.yaml`:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: demo-data
  namespace: persistent-data-lab
  annotations:
    argocd.argoproj.io/sync-options: Prune=false,Delete=false
spec:
  storageClassName: REPLACE_WITH_LAB_STORAGE_CLASS
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
~~~

`persistent-demo/deployment.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: persist-demo
  namespace: persistent-data-lab
spec:
  replicas: 1
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: persist-demo
  template:
    metadata:
      labels:
        app: persist-demo
    spec:
      containers:
        - name: writer
          image: busybox:1.37.0
          command:
            - sh
            - -c
            - |
              set -eu
              if [ ! -f /data/marker.txt ]; then
                date -u > /data/marker.txt
                sync
              fi
              while true; do sleep 3600; done
          readinessProbe:
            exec:
              command: ["sh", "-c", "test -s /data/marker.txt"]
            initialDelaySeconds: 1
            periodSeconds: 2
          volumeMounts:
            - name: data
              mountPath: /data
      volumes:
        - name: data
          persistentVolumeClaim:
            claimName: demo-data
~~~

Image và kích thước là lựa chọn cho ví dụ lab. Nếu môi trường dùng registry nội bộ hoặc image đã được kiểm duyệt, thay bằng image có `sh`, `date`, `sync` và `sha256sum` tương ứng.

Deployment chỉ tạo marker nếu chưa có. Nó không ghi đè marker khi Pod khởi động lại. Một marker cố định được ghi lại mỗi lần start sẽ tạo kết quả giả rằng dữ liệu cũ còn nguyên.

Không đặt PVC vào một wave cần `Bound` xong rồi mới cho Deployment được tạo khi dùng `WaitForFirstConsumer`. Consumer có thể cần tồn tại để provisioning/binding diễn ra. Giữ hai resource trong cùng wave mặc định ở lab và quan sát cơ chế storage.

Commit/push, ghi SHA đầy đủ và tạo Application trỏ vào `persistent-demo` với destination `persistent-data-lab`. Ví dụ:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: persistent-demo
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://github.com/YOUR_ORG/argocd-learning.git
    targetRevision: REPLACE_WITH_FULL_COMMIT_SHA
    path: persistent-demo
  destination:
    server: https://kubernetes.default.svc
    namespace: persistent-data-lab
~~~

`default` chỉ dùng nếu AppProject lab thực tế cho phép; thay bằng project được cấp quyền của môi trường.

### 8.3. Sync và chụp bằng chứng ban đầu

~~~powershell
argocd app sync persistent-demo --argocd-context lab-cd --prune=false --dry-run=false
if ($LASTEXITCODE -ne 0) { throw 'Sync lab thất bại' }

kubectl --context lab-k8s -n persistent-data-lab rollout status deployment/persist-demo --timeout=120s
if ($LASTEXITCODE -ne 0) { throw 'Deployment chưa sẵn sàng; đọc Pod/PVC events' }
~~~

Dùng inventory phần 7 để chụp PVC UID, PV UID, claimRef UID, reclaim policy và backend. Đọc Pod:

~~~powershell
$rawBeforePods = kubectl --context lab-k8s -n persistent-data-lab get pods -l app=persist-demo -o json
if ($LASTEXITCODE -ne 0) { throw 'Không đọc được Pod lab' }

$beforePods = $rawBeforePods | ConvertFrom-Json
$activeBefore = @($beforePods.items | Where-Object { -not $_.metadata.deletionTimestamp })
if ($activeBefore.Count -ne 1) { throw 'Lab cần đúng một Pod đang hoạt động' }

$podNameBefore = $activeBefore[0].metadata.name
$podUidBefore = $activeBefore[0].metadata.uid

$hashBefore = kubectl --context lab-k8s -n persistent-data-lab exec $podNameBefore -- sha256sum /data/marker.txt
if ($LASTEXITCODE -ne 0) { throw 'Không đọc được hash marker' }

$hashBefore
kubectl --context lab-k8s -n persistent-data-lab exec $podNameBefore -- cat /data/marker.txt
if ($LASTEXITCODE -ne 0) { throw 'Không đọc được marker' }
~~~

Giữ lại hash và inventory trong phiên làm việc/hồ sơ lab. Hash marker là bằng chứng cho file thử, không phải kiểm tra toàn bộ filesystem.

### 8.4. Chỉ thay Pod

~~~powershell
kubectl --context lab-k8s -n persistent-data-lab delete pod $podNameBefore --wait=true --timeout=90s
if ($LASTEXITCODE -ne 0) { throw 'Pod cũ chưa xóa hoàn tất; kiểm tra trước khi tiếp tục' }

kubectl --context lab-k8s -n persistent-data-lab rollout status deployment/persist-demo --timeout=120s
if ($LASTEXITCODE -ne 0) { throw 'Deployment chưa phục hồi' }
~~~

Đây là hành động gián đoạn Pod lab. Kubernetes controller tạo Pod thay thế; không cần thay Git revision hay gọi self-heal để tạo lại Pod do Deployment quản lý.

Đọc lại:

~~~powershell
$rawAfterPods = kubectl --context lab-k8s -n persistent-data-lab get pods -l app=persist-demo -o json
if ($LASTEXITCODE -ne 0) { throw 'Không đọc được Pod thay thế' }

$afterPods = $rawAfterPods | ConvertFrom-Json
$activeAfter = @($afterPods.items | Where-Object { -not $_.metadata.deletionTimestamp })
if ($activeAfter.Count -ne 1) { throw 'Chưa có đúng một Pod thay thế' }

$podNameAfter = $activeAfter[0].metadata.name
if ($activeAfter[0].metadata.uid -eq $podUidBefore) { throw 'Chưa chứng minh Pod đã thay thế' }

kubectl --context lab-k8s -n persistent-data-lab wait --for=condition=Ready pod/$podNameAfter --timeout=120s
if ($LASTEXITCODE -ne 0) { throw 'Pod mới chưa Ready' }

$hashAfter = kubectl --context lab-k8s -n persistent-data-lab exec $podNameAfter -- sha256sum /data/marker.txt
if ($LASTEXITCODE -ne 0) { throw 'Không đọc được marker từ Pod mới' }

if (($hashAfter -join '').Trim() -ne ($hashBefore -join '').Trim()) {
    throw 'Hash marker đã khác; cần điều tra đường mount và nội dung'
}
~~~

Đọc lại PVC/PV bằng phần 7 và đối chiếu với baseline. Kết quả cần có:

- Pod UID đã đổi.
- PVC UID và PV đã liên kết vẫn đúng như trước.
- Marker có cùng hash và nội dung.
- Không có PVC/PV nhận deletion timestamp ngoài ý định.

Kết quả chứng minh dữ liệu thử còn qua việc thay Pod trong cấu hình lab này. Nó chưa chứng minh khả năng phục hồi khi mất backend, mất namespace hoặc bị ghi hỏng dữ liệu.

## 9. Thử restore tách biệt nếu môi trường có CSI snapshot

Phần này chỉ áp dụng khi cluster đã có snapshot API/controller và driver hỗ trợ. Nếu chưa có, ghi rõ “chưa kiểm chứng restore qua snapshot”; không thay bằng việc xóa PVC gốc để thử may rủi.

Tập dữ liệu lab hiện chỉ là marker được tạo rồi không ghi tiếp. Điều đó đơn giản hơn database đang có transaction. Không dùng quy trình snapshot marker làm bằng chứng chung về tính nhất quán của database.

### 9.1. Tạo snapshot của volume lab

Đọc VolumeSnapshotClass và chọn class đúng driver, chính sách xóa đã được xác định. Ví dụ:

~~~yaml
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshot
metadata:
  name: demo-data-checkpoint
  namespace: persistent-data-lab
spec:
  volumeSnapshotClassName: REPLACE_WITH_LAB_SNAPSHOT_CLASS
  source:
    persistentVolumeClaimName: demo-data
~~~

Apply manifest bằng context lab. Đọc snapshot:

~~~powershell
kubectl --context lab-k8s -n persistent-data-lab get volumesnapshot demo-data-checkpoint -o yaml
if ($LASTEXITCODE -ne 0) { throw 'Không đọc được VolumeSnapshot' }
~~~

Chờ và xác nhận `status.readyToUse`, content được bind và không có lỗi. Sau đó đọc VolumeSnapshotContent và deletion policy tương ứng. Không coi một object snapshot mới được tạo nhưng chưa ready là điểm phục hồi đã sẵn sàng.

### 9.2. Restore sang PVC mới

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: demo-data-restore-check
  namespace: persistent-data-lab
spec:
  storageClassName: REPLACE_WITH_COMPATIBLE_LAB_STORAGE_CLASS
  dataSource:
    name: demo-data-checkpoint
    kind: VolumeSnapshot
    apiGroup: snapshot.storage.k8s.io
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
~~~

Kích thước cần đáp ứng điều kiện restore của snapshot/driver, không nhỏ hơn yêu cầu nguồn. Class phải tương thích driver, mode và topology; không chọn class chỉ vì tên giống nhau.

Mount PVC mới bằng một Pod kiểm tra, không ghi marker tự khởi tạo:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: restore-check
  namespace: persistent-data-lab
spec:
  restartPolicy: Never
  containers:
    - name: reader
      image: busybox:1.37.0
      command:
        - sh
        - -c
        - |
          set -eu
          test -s /restore/marker.txt
          cat /restore/marker.txt
          sha256sum /restore/marker.txt
      volumeMounts:
        - name: restored
          mountPath: /restore
          readOnly: true
  volumes:
    - name: restored
      persistentVolumeClaim:
        claimName: demo-data-restore-check
~~~

Apply cả PVC và Pod. Với binding mode chờ consumer, Pod này cũng là consumer giúp quá trình binding tiến triển. Đọc trạng thái Pod và log; hash phải khớp file nguồn. Không sửa dữ liệu nguồn trong quá trình kiểm tra.

Bằng chứng restore cần ghi:

| Dữ liệu | Giá trị phải ghi nhận |
| --- | --- |
| Snapshot | Tên/UID, thời điểm, content, driver |
| Nguồn | PVC/PV/backend ban đầu |
| Đích | PVC/PV/backend mới |
| Nội dung | Marker và hash đối chiếu |
| Thời gian | Thời gian đến khi đọc được dữ liệu |
| Giới hạn | Chỉ một file thử, không phải database |
| Cleanup | Snapshot/PVC/volume nào được giữ hoặc xóa sau lab |

Dọn các tài nguyên thử theo policy đã đọc. Đừng xóa namespace gốc như bước cuối tự động khi chưa có quyết định đối với dữ liệu và snapshot còn lại.

## 10. Đánh giá một số thay đổi thường gặp

| Thay đổi | Điều phải đánh giá trước |
| --- | --- |
| Nâng chart Helm | Manifest render đổi tên PVC/StatefulSet, existingClaim, hook và retention không |
| Đổi releaseName hoặc fullnameOverride | Tập resource có bị coi là mới; claim cũ có thành dư không |
| Đổi destination namespace | Kế hoạch chuyển dữ liệu, Secret/identity, writer và cutover |
| Scale StatefulSet xuống | whenScaled, owner references và PV reclaim policy |
| Xóa StatefulSet | whenDeleted và claim do template/operator sinh |
| Xóa Application cascade | Resource được quản lý trực tiếp, Delete option, Namespace và resource của nhóm khác |
| Xóa Application non-cascade | Ai nhận quản lý workload/storage, tracking còn lại và chi phí/tài nguyên lưu giữ |
| Force/Replace để sửa immutable field | Object nào bị tái tạo và volume nào được cấp lại |
| Revert revision sau migration | Tương thích schema/dữ liệu và khả năng phục hồi riêng |
| Đổi StorageClass/capacity | Khả năng driver, immutable field, migration, expansion và topology |
| Đổi cluster đích | Storage có dùng được ở cluster mới không, backup/restore và quyền giải mã |
| Dọn namespace preview | Có dữ liệu được giữ, snapshot nằm cùng namespace hoặc external resource cần cleanup không |

Một thay đổi nhỏ về tên có thể tác động storage nhiều hơn một thay đổi lớn về image. Hãy dùng tập tọa độ resource đã render và liên kết live để đánh giá, thay vì đếm số dòng YAML thay đổi.

## 11. Dấu hiệu cần điều tra thêm

**PVC mới Bound nhưng ứng dụng “mất dữ liệu”.**

So sánh namespace, PVC UID, `volumeName`, PV UID và backend với baseline. Ứng dụng có thể đang dùng volume mới hoặc đường mount khác. Đừng chạy lại job khởi tạo dữ liệu trước khi hiểu nguyên nhân.

**PVC/PV đang Terminating.**

Đọc finalizer, workload đang dùng, owner references và log controller storage. Trạng thái chờ có thể đang phối hợp unmount/cleanup. Gỡ finalizer không tự phục hồi dữ liệu và có thể bỏ qua công việc cần thiết.

**PV Retain còn nhưng claim mới chưa bind.**

Retain không phải cơ chế tự phục hồi. Kiểm tra claimRef UID, class, capacity, mode, topology và runbook tái sử dụng của quản trị storage. Không xóa claimRef ngẫu nhiên để làm UI chuyển xanh.

**PVC Pending trên class WaitForFirstConsumer.**

Kiểm tra có consumer phù hợp và scheduler có thể chọn node hay không. Nếu thiết kế wave đang chờ PVC Bound trước khi tạo consumer, cần sửa quan hệ triển khai thay vì đổi reclaim policy.

**Snapshot ready nhưng restore Pod không đọc được.**

Kiểm tra driver/class/topology, volume mode, kích thước, quyền truy cập và lỗi mount. Với dữ liệu ứng dụng, kiểm tra cả tính nhất quán và phiên bản phần mềm đọc dữ liệu.

**Application đã xóa nhưng volume vẫn tồn tại.**

Đối chiếu ý định non-cascade, Delete=false, Retain, policy operator và snapshot. Đây có thể là retention đúng kế hoạch hoặc tồn dư cần xử lý; cần một chủ sở hữu rõ ràng cho cả hai trường hợp.

## 12. Tự kiểm tra và tiêu chí hoàn thành

**Giữ PVC bằng Delete=false có đủ để xóa Namespace chứa nó không?**

Không. Annotation đó không ngăn mọi đường xóa, đặc biệt cleanup namespace. Phải đánh giá Namespace và reclaim policy của PV cùng với chính sách Argo CD.

**Reclaim policy Retain có thay backup không?**

Không. Nó có thể giữ volume sau khi claim bị xóa, nhưng không tạo bản sao dữ liệu và không tự bảo vệ trước ghi hỏng hoặc sự cố backend.

**Thay Pod mà marker còn có chứng minh backup phục hồi được không?**

Không. Đó là bằng chứng persistence qua vòng đời Pod. Restore vào một volume mới và kiểm tra dữ liệu là phép thử khác.

**Đổi namespace nhưng giữ nguyên tên PVC có dùng lại dữ liệu không?**

Không thể suy ra như vậy. PVC thuộc namespace; claim cùng tên ở nơi mới là object khác và có thể được cấp volume mới.

**Xóa StatefulSet luôn giữ mọi PVC không?**

Không nên dùng giả định đó. Đọc policy retention, owner references, cách operator quản lý và phiên bản Kubernetes thực tế.

**Revert Git sau hook nâng schema có khôi phục dữ liệu cũ không?**

Không tự động. Cấu hình, schema và nội dung dữ liệu có vòng đời khác nhau; cần phương án tương thích hoặc phục hồi riêng.

Bạn hoàn thành bài khi có thể lập một hồ sơ thay đổi với đủ bằng chứng:

- Chủ sở hữu Namespace và phạm vi resource đã rõ.
- Mỗi tập dữ liệu quan trọng được nối từ workload đến PVC/PV/backend.
- Các đường xóa, reclaim policy và retention policy live đã được kiểm tra.
- Manifest render được so sánh ở revision cụ thể, gồm thay đổi tên và nguồn sinh claim.
- Backup/restore có kết quả, thời điểm và giới hạn được ghi nhận rõ.
- Có phương án writer/cutover/khôi phục phù hợp với dữ liệu thực.
- Có người tiếp nhận volume, snapshot và resource cố ý giữ lại.
- Lab phân biệt được persistence qua thay Pod với restore sang volume mới.

Đánh giá vòng đời có dữ liệu bắt đầu từ việc theo đúng liên kết storage và kết thúc bằng kiểm tra dữ liệu sử dụng được. Git là nguồn cấu hình mong muốn; khả năng giữ và phục hồi dữ liệu cần bằng chứng ở cả Kubernetes, storage backend và ứng dụng.
