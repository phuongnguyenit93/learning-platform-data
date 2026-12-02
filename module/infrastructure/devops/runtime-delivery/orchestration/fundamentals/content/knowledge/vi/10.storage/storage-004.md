# Phân biệt cấp phát tĩnh, cấp phát động và lớp dịch vụ lưu trữ

## Vì sao cần cơ chế cấp phát lưu trữ cho workload?

Container có thể bị tạo lại khi ứng dụng cập nhật, Pod bị thay thế hoặc node gặp sự cố. Dữ liệu ghi trong filesystem của container thường không có vòng đời độc lập với container. Với workload cần giữ dữ liệu qua nhiều lần khởi chạy, Kubernetes cần một cơ chế tách yêu cầu lưu trữ của ứng dụng khỏi cách hạ tầng tạo và quản lý ổ đĩa hoặc hệ thống tệp.

Kubernetes sử dụng **PersistentVolume (PV)** để biểu diễn tài nguyên lưu trữ có thể được Pod sử dụng và **PersistentVolumeClaim (PVC)** để ứng dụng yêu cầu dung lượng cùng các đặc tính truy cập. **StorageClass** mô tả một lớp dịch vụ lưu trữ và cách cấp phát tài nguyên thuộc lớp đó. Từ ba đối tượng này hình thành hai cách cung cấp phổ biến:

- **Cấp phát tĩnh (static provisioning):** quản trị viên hoặc hệ thống hạ tầng tạo tài nguyên lưu trữ trước, sau đó khai báo PV để workload yêu cầu thông qua PVC.
- **Cấp phát động (dynamic provisioning):** workload tạo PVC tham chiếu StorageClass; provisioner tích hợp với storage backend tự tạo volume và PV phù hợp.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học cần hiểu sự khác nhau giữa hai cách cấp phát, vai trò của StorageClass và vòng đời PV/PVC để chọn cách lưu trữ phù hợp với workload, khả năng của cluster và yêu cầu vận hành.

## PV, PVC và StorageClass có vai trò gì?

Ba đối tượng giải quyết ba phần của bài toán lưu trữ:

- **PersistentVolume (PV)** là tài nguyên lưu trữ ở phạm vi cluster. PV mô tả dung lượng, access mode, volume mode, reclaim policy và thông tin kết nối đến backend như CSI volume.
- **PersistentVolumeClaim (PVC)** là yêu cầu lưu trữ trong một namespace. PVC mô tả dung lượng cần dùng, access mode, volume mode và StorageClass mong muốn. Pod tham chiếu PVC để sử dụng volume.
- **StorageClass** là tài nguyên cấp cluster mô tả một lớp lưu trữ, gồm provisioner, tham số của backend, reclaim policy, chế độ binding và khả năng mở rộng dung lượng.

Có thể hình dung mối quan hệ:

~~~mermaid
flowchart TD
    App[Pod / workload] --> Claim[PersistentVolumeClaim]
    Claim -->|Được bind với| PV[PersistentVolume]
    PV --> Backend[(Storage backend)]
    Class[StorageClass] -.->|Chính sách cấp phát động| Provisioner[CSI provisioner]
    Provisioner -->|Tạo volume và PV| Backend
    Provisioner --> PV
~~~

PVC là hợp đồng giữa ứng dụng và nền tảng: ứng dụng yêu cầu dung lượng và cách truy cập, còn nhóm nền tảng quyết định tài nguyên thực tế được cung cấp từ đâu. Ứng dụng thường không cần biết tên ổ đĩa vật lý, địa chỉ hệ thống lưu trữ hoặc chi tiết nhà cung cấp.

Phạm vi của các đối tượng cũng khác nhau:

| Đối tượng | Phạm vi | Người thường quản lý |
| --- | --- | --- |
| StorageClass | Cấp cluster | Nhóm nền tảng hoặc quản trị cluster |
| PersistentVolume | Cấp cluster | Nhóm nền tảng, provisioner hoặc controller lưu trữ |
| PersistentVolumeClaim | Theo namespace | Nhóm sở hữu workload |
| Pod | Theo namespace | Nhóm triển khai ứng dụng |

Kubernetes không tự cung cấp dung lượng lưu trữ vật lý chỉ bằng cách tạo PV hoặc PVC. Backend phải tồn tại hoặc có provisioner/CSI driver có khả năng tạo và gắn volume. Nếu backend, driver hoặc quyền truy cập chưa sẵn sàng, PVC hoặc Pod có thể ở trạng thái chờ.

## Cấp phát tĩnh: chuẩn bị volume trước khi workload yêu cầu

Với cấp phát tĩnh, quản trị viên hoặc hệ thống lưu trữ tạo volume trước. Sau đó, một PV được khai báo để đại diện cho volume đó trong Kubernetes. Nhóm ứng dụng tạo PVC phù hợp để nhận volume đã có.

Quy trình tổng quát:

1. Quản trị viên tạo hoặc xác định một volume trên storage backend.
2. Quản trị viên khai báo PV với dung lượng, access mode, volume mode, StorageClass và thông tin nhận diện volume.
3. Nhóm ứng dụng tạo PVC với yêu cầu phù hợp.
4. Kubernetes tìm PV đáp ứng yêu cầu và bind PV với PVC.
5. Pod tham chiếu PVC; kubelet cùng CSI node plugin chuẩn bị và mount volume vào container.
6. Khi PVC bị xóa, reclaim policy của PV quyết định cách xử lý tài nguyên lưu trữ.

Cấp phát tĩnh phù hợp khi volume đã được chuẩn bị theo quy trình riêng, cần gắn với dữ liệu có sẵn, cần kiểm soát chặt vị trí hoặc cấu hình backend, hoặc môi trường không có provisioner tự động.

### Ví dụ PV và PVC cấp phát tĩnh

Ví dụ sau dùng CSI driver giả định tên **csi.example.com** và một volume đã tồn tại trên backend với mã nhận diện **vol-001**. Tên driver và volumeHandle chỉ là giá trị minh họa, phải thay bằng thông tin của CSI driver thực tế.

~~~yaml
apiVersion: v1
kind: PersistentVolume
metadata:
  name: catalog-data-static
  labels:
    purpose: catalog-data
spec:
  capacity:
    storage: 100Gi
  volumeMode: Filesystem
  accessModes:
    - ReadWriteOnce
  persistentVolumeReclaimPolicy: Retain
  storageClassName: ""
  csi:
    driver: csi.example.com
    volumeHandle: vol-001
    fsType: ext4
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: catalog-data
  namespace: shop
spec:
  accessModes:
    - ReadWriteOnce
  volumeMode: Filesystem
  storageClassName: ""
  selector:
    matchLabels:
      purpose: catalog-data
  resources:
    requests:
      storage: 80Gi
~~~

Trong ví dụ:

- PV đại diện cho volume 100 GiB đã tồn tại trên backend.
- PVC yêu cầu 80 GiB và cùng access mode, volume mode.
- Selector trong PVC giới hạn việc ghép vào PV có label purpose=catalog-data, tránh bind nhầm một PV tĩnh khác cũng đủ dung lượng.
- Cả hai dùng storageClassName rỗng để chỉ rõ không chọn StorageClass và không yêu cầu cấp phát động.
- Kubernetes có thể bind PVC với PV nếu các điều kiện khác cũng phù hợp.
- Reclaim policy Retain giữ lại tài nguyên lưu trữ khi PVC được giải phóng để quản trị viên xử lý thủ công.

PVC không nhất thiết nhận toàn bộ dung lượng yêu cầu đúng bằng PV. Một PV có dung lượng bằng hoặc lớn hơn yêu cầu có thể phù hợp, miễn các điều kiện khác đều thỏa. Trong ví dụ, PV 100 GiB có thể đáp ứng PVC 80 GiB.

Một PV CSI tĩnh thực tế có thể cần thêm thông tin do driver yêu cầu, ví dụ volume attributes, secret reference hoặc topology. Không sao chép nguyên manifest minh họa vào production nếu chưa đối chiếu tài liệu của CSI driver và thông tin volume thực tế.

### Kubernetes bind PV với PVC như thế nào?

Quá trình binding dựa trên nhiều thuộc tính, không chỉ dung lượng. Kubernetes xét các điều kiện như:

- PVC yêu cầu dung lượng không vượt quá dung lượng PV.
- Access mode và volume mode phù hợp.
- StorageClass của PVC và PV tương thích.
- Selector của PVC, nếu có, khớp label của PV.
- Các ràng buộc topology và điều kiện của volume cho phép sử dụng tại vị trí workload.

Khi đã bind, quan hệ PV/PVC là một-một: một PV không thể đồng thời được bind cho nhiều PVC. PVC có thể ở trạng thái **Pending** nếu chưa tìm được PV phù hợp. Khi bind thành công, PVC và PV chuyển sang **Bound**.

Có thể quan sát bằng:

~~~bash
kubectl get pv
kubectl get pvc -n shop
kubectl describe pvc catalog-data -n shop
kubectl describe pv catalog-data-static
~~~

Nếu PVC Pending, hãy kiểm tra event, class, dung lượng, access mode, volume mode, selector và trạng thái PV. Một PV có thể ở trạng thái Available nhưng vẫn không phù hợp với PVC đang chờ.

## Cấp phát động: tạo volume khi PVC được yêu cầu

Cấp phát động giúp nhóm ứng dụng yêu cầu lưu trữ mà không cần quản trị viên tạo sẵn từng PV. PVC tham chiếu StorageClass; provisioner của StorageClass gọi storage backend để tạo volume mới và cung cấp PV tương ứng.

Quy trình thường diễn ra như sau:

1. Nhóm ứng dụng tạo PVC và chỉ định StorageClass.
2. Kubernetes xác định provisioner và tham số trong StorageClass.
3. CSI external-provisioner hoặc thành phần tích hợp tương ứng yêu cầu storage backend tạo volume.
4. Khi backend tạo volume thành công, provisioner tạo PV đại diện cho volume.
5. PV được bind với PVC.
6. Pod tham chiếu PVC; CSI controller/node plugin phối hợp attach và mount volume khi cần.

Cấp phát động phù hợp với cluster có CSI driver và storage backend tích hợp, nơi workload thường xuyên tạo hoặc xóa PVC, hoặc nhóm nền tảng muốn cung cấp các lớp lưu trữ tự phục vụ có chính sách thống nhất.

### StorageClass cho cấp phát động

Ví dụ StorageClass sau mô tả lớp lưu trữ SSD hiệu năng cao. Provisioner và tham số là giá trị giả định; tên và tham số thực tế phụ thuộc CSI driver.

~~~yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: fast-ssd
provisioner: csi.example.com
parameters:
  tier: performance
  media: ssd
reclaimPolicy: Delete
allowVolumeExpansion: true
volumeBindingMode: WaitForFirstConsumer
~~~

Các trường đáng chú ý:

- **provisioner:** tên CSI provisioner hoặc plugin cấp phát chịu trách nhiệm tạo volume.
- **parameters:** tham số đặc thù mà driver dùng để chọn loại backend, hiệu năng, mã hóa hoặc tính năng khác.
- **reclaimPolicy:** quy định cách xử lý volume khi PVC được giải phóng; StorageClass thường đặt Delete hoặc Retain.
- **allowVolumeExpansion:** cho phép yêu cầu mở rộng dung lượng PVC nếu driver và backend hỗ trợ.
- **volumeBindingMode:** quyết định thời điểm bind hoặc cấp phát volume. WaitForFirstConsumer trì hoãn thao tác đến khi có Pod sử dụng PVC để scheduler có thể xét topology của Pod và storage.

StorageClass là tài nguyên cấp cluster. Quản trị viên có thể cung cấp nhiều lớp như **standard**, **fast-ssd**, **archive** hoặc **shared-rwx**. Tên lớp chỉ là quy ước; đặc tính thật phải được xác định bằng cấu hình provisioner và hợp đồng dịch vụ của tổ chức.

### PVC yêu cầu cấp phát động

Khi PVC chỉ định StorageClass **fast-ssd**, provisioner tương ứng có thể tạo volume theo tham số của lớp đó:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: reports-data
  namespace: analytics
spec:
  storageClassName: fast-ssd
  accessModes:
    - ReadWriteOnce
  volumeMode: Filesystem
  resources:
    requests:
      storage: 200Gi
~~~

PVC yêu cầu 200 GiB. Nếu provisioner, backend và quota cho phép, một volume được tạo và PV tương ứng được bind. Nếu driver không hoạt động, tham số không hợp lệ hoặc backend hết dung lượng, PVC có thể vẫn Pending và event sẽ cung cấp dấu hiệu để chẩn đoán.

Nếu cluster có StorageClass mặc định và PVC bỏ qua trường storageClassName, Kubernetes có thể gán lớp mặc định cho PVC. Nếu muốn yêu cầu một PV tĩnh không dùng StorageClass, có thể đặt rõ **storageClassName: ""**. Cần phân biệt trường bị bỏ qua với chuỗi rỗng: bỏ qua có thể dùng lớp mặc định, còn chuỗi rỗng chỉ định không dùng lớp.

## StorageClass là lớp dịch vụ lưu trữ

StorageClass cho phép nhóm nền tảng đóng gói các đặc tính lưu trữ thành những lựa chọn có tên. Ứng dụng chọn lớp dựa trên yêu cầu, còn nền tảng ánh xạ lớp đó đến backend, CSI driver và chính sách phù hợp.

Ví dụ về danh mục dịch vụ:

| Lớp lưu trữ | Đặc tính có thể cung cấp | Workload phù hợp |
| --- | --- | --- |
| standard | Dung lượng phổ thông, chi phí cân bằng | Dịch vụ nội bộ, dữ liệu ít yêu cầu IOPS |
| fast-ssd | SSD, độ trễ thấp, IOPS cao hơn | Database giao dịch, workload cần I/O nhanh |
| archive | Dung lượng lớn, tối ưu chi phí, truy cập chậm hơn | Dữ liệu lưu trữ dài hạn hoặc ít truy cập |
| shared-rwx | Backend hỗ trợ mount read-write từ nhiều node | Nội dung chia sẻ, ứng dụng cần filesystem dùng chung |

Đây là ví dụ thiết kế dịch vụ, không phải các StorageClass được Kubernetes tạo sẵn. Nhóm nền tảng phải công bố rõ dung lượng tối thiểu/tối đa, hiệu năng dự kiến, access mode hỗ trợ, topology, chi phí, khả năng mở rộng, mã hóa, backup và quy trình phục hồi cho từng lớp.

StorageClass không tự bảo đảm dữ liệu được sao lưu, không tự tạo replication ở cấp ứng dụng và không thay thế kế hoạch khôi phục thảm họa. Những đặc tính đó phải được cung cấp bởi storage backend, CSI driver, dịch vụ backup hoặc kiến trúc dữ liệu của workload.

### Chọn StorageClass mặc định

Cluster có thể đánh dấu một StorageClass là mặc định bằng annotation:

~~~yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: standard
  annotations:
    storageclass.kubernetes.io/is-default-class: "true"
provisioner: csi.example.com
parameters:
  tier: general
reclaimPolicy: Delete
volumeBindingMode: WaitForFirstConsumer
~~~

Khi PVC không chỉ định storageClassName, lớp mặc định có thể được gán tự động. Việc chọn lớp mặc định cần thận trọng: nếu lớp mặc định có chi phí cao hoặc chính sách reclaim Delete, workload không khai báo class có thể vô tình tạo tài nguyên không phù hợp.

Có thể xem các lớp lưu trữ bằng:

~~~bash
kubectl get storageclass
kubectl describe storageclass fast-ssd
kubectl get storageclass -o yaml
~~~

Nên công bố rõ lớp nào là mặc định, lớp nào dành cho workload đặc biệt và ai có quyền tạo hoặc sửa StorageClass.

## Immediate và WaitForFirstConsumer: thời điểm bind volume

StorageClass có trường **volumeBindingMode** để kiểm soát thời điểm PV được bind hoặc volume được cấp phát.

- **Immediate:** PV được bind hoặc volume động được cấp phát ngay khi PVC được tạo, trước khi biết Pod sẽ chạy ở node nào.
- **WaitForFirstConsumer:** việc bind hoặc cấp phát được trì hoãn cho đến khi có Pod sử dụng PVC. Scheduler có thể phối hợp chọn node và storage phù hợp với topology.

Immediate đơn giản và phù hợp với backend không phụ thuộc topology của node hoặc khi volume có thể được mount từ mọi node phù hợp. Với lưu trữ gắn với zone hoặc topology cụ thể, cấp phát ngay có thể tạo volume ở zone không có node phù hợp cho Pod. Khi đó Pod có thể không được lập lịch.

WaitForFirstConsumer cho phép scheduler xét các ràng buộc như node affinity, tài nguyên, taint/toleration và topology của storage trước khi quyết định vị trí. Chế độ này thường hữu ích cho block storage theo zone. PVC có thể vẫn ở trạng thái Pending cho đến khi Pod tham chiếu được tạo; đây có thể là hành vi mong đợi, không nhất thiết là lỗi.

~~~mermaid
flowchart TD
    PVC[PVC được tạo] --> Mode{volumeBindingMode}
    Mode -->|Immediate| Create[Bind PV hoặc cấp phát volume ngay]
    Create --> Bound[PVC Bound]
    Bound --> Pod[Pod được lập lịch]
    Mode -->|WaitForFirstConsumer| Wait[Chờ Pod sử dụng PVC]
    Wait --> Schedule[Scheduler xét node và topology]
    Schedule --> Provision[Bind hoặc cấp phát volume phù hợp]
    Provision --> Bound2[PVC Bound]
    Bound2 --> Run[Pod chạy trên node phù hợp]
~~~

Khi dùng WaitForFirstConsumer, không nên chỉ nhìn PVC Pending rồi kết luận provisioner hỏng. Hãy kiểm tra Pod có được tạo hay không, event scheduling, topology và log CSI provisioner.

## CSI: cầu nối giữa Kubernetes và storage backend

Container Storage Interface (CSI) là giao diện chuẩn để Kubernetes tích hợp với nhiều hệ thống lưu trữ. CSI driver thường có các thành phần chạy trong cluster:

- **Controller plugin:** thực hiện thao tác ở phía storage backend như tạo, xóa, attach hoặc detach volume theo khả năng driver.
- **Node plugin:** chạy trên node và thực hiện thao tác cần thiết để stage, publish hoặc unpublish volume cho Pod.
- **External provisioner:** theo dõi PVC và yêu cầu controller của CSI driver tạo volume khi cấp phát động được dùng.
- Các sidecar khác có thể hỗ trợ attach, resize, snapshot hoặc các chức năng bổ sung tùy driver.

Không phải mọi CSI driver đều hỗ trợ mọi tính năng. Khả năng tạo volume, attach, mở rộng, snapshot, clone và access mode phải được kiểm tra theo tài liệu driver cùng storage backend.

Có thể quan sát thành phần CSI trong cluster bằng cách tìm các Pod và DaemonSet do nền tảng triển khai, thường trong namespace hệ thống. Tên namespace, nhãn và cách triển khai không giống nhau ở mọi cluster.

## Reclaim policy và vòng đời dữ liệu

Khi PVC bị xóa, PV có thể được giải phóng khỏi claim. **Reclaim policy** quyết định cách Kubernetes hoặc provisioner xử lý volume phía sau.

Hai chính sách phổ biến:

- **Delete:** khi PV được giải phóng, provisioner có thể xóa volume backend tương ứng. Đây thường là mặc định của StorageClass nếu không cấu hình khác.
- **Retain:** giữ lại volume sau khi PVC bị xóa để quản trị viên kiểm tra, sao lưu hoặc tái sử dụng theo quy trình thủ công.

Với Retain, PV thường chuyển sang trạng thái Released và vẫn tham chiếu claim cũ. Quản trị viên cần xử lý dữ liệu và metadata cũ trước khi PV có thể được dùng lại. Không nên xóa dữ liệu hoặc xóa volume backend cho đến khi xác định đúng chủ sở hữu và yêu cầu lưu giữ.

Ví dụ, dữ liệu database production thường cần quy trình lưu giữ và backup nghiêm ngặt hơn volume cache tạm. Reclaim policy phải phù hợp với mục đích dữ liệu, không chỉ dựa vào loại workload.

Xóa PVC không đồng nghĩa dữ liệu đã được backup. Retain cũng không phải bản backup: nó giữ nguyên volume tại backend, nhưng không bảo vệ trước hỏng thiết bị, xóa nhầm hoặc lỗi dữ liệu. Cần snapshot, backup độc lập và kiểm thử phục hồi theo yêu cầu RPO/RTO.

## Mở rộng dung lượng và các ràng buộc sử dụng

Một số StorageClass cho phép mở rộng PVC khi backend và CSI driver hỗ trợ. PVC có thể được cập nhật để tăng trường requests.storage; giảm dung lượng thường không được hỗ trợ theo cơ chế mở rộng PVC tiêu chuẩn.

Ví dụ tăng yêu cầu từ 200 GiB lên 300 GiB:

~~~yaml
spec:
  resources:
    requests:
      storage: 300Gi
~~~

Khi mở rộng, cần kiểm tra:

- StorageClass có allowVolumeExpansion: true.
- CSI driver và backend hỗ trợ resize.
- Filesystem có thể cần thao tác mở rộng sau khi block volume được tăng dung lượng.
- PVC và filesystem trong Pod đã phản ánh dung lượng mới hay chưa.
- Backend còn đủ dung lượng và quota.

Access mode cũng cần được chọn theo cách workload sử dụng dữ liệu. ReadWriteOnce (RWO) thường cho phép mount read-write từ một node tại một thời điểm; nhiều Pod trên cùng node vẫn có thể dùng chung volume tùy driver và cách triển khai. ReadWriteMany (RWX) cho phép nhiều node mount read-write nếu backend hỗ trợ. ReadWriteOncePod (RWOP) giới hạn volume read-write cho một Pod tại một thời điểm khi CSI driver hỗ trợ. Access mode không tự bảo đảm ứng dụng ghi đồng thời an toàn; ứng dụng vẫn cần cơ chế khóa và nhất quán dữ liệu.

## Chọn cấp phát tĩnh hay cấp phát động?

| Tiêu chí | Cấp phát tĩnh | Cấp phát động |
| --- | --- | --- |
| Thời điểm tạo backend | Tạo trước khi PVC yêu cầu | Tạo khi PVC tham chiếu StorageClass |
| Ai chuẩn bị volume | Quản trị viên hoặc hệ thống hạ tầng | Provisioner/CSI driver phối hợp backend |
| Mức tự phục vụ | Thấp hơn, cần phối hợp với nhóm lưu trữ | Cao hơn, workload yêu cầu qua PVC |
| Kiểm soát từng volume | Có thể chỉ định volume đã tồn tại | Dựa trên chính sách và tham số StorageClass |
| Phù hợp | Dữ liệu có sẵn, môi trường đặc biệt, volume được cấp theo quy trình riêng | Workload thường xuyên tạo PVC, nền tảng nhiều tenant, cấp phát theo nhu cầu |
| Điểm cần quản lý | Ghép đúng PV/PVC và theo dõi tài nguyên đã chuẩn bị | Driver, StorageClass, quota, chi phí và vòng đời volume |

Hai cách không loại trừ nhau. Một cluster có thể dùng cấp phát động cho phần lớn workload và cấp phát tĩnh cho volume dữ liệu đã tồn tại hoặc các trường hợp cần kiểm soát thủ công.

## Chẩn đoán lỗi cấp phát và gắn volume

Khi workload không sử dụng được lưu trữ, hãy xác định lỗi xuất hiện ở bước nào: PVC chưa bind, provisioner không tạo được volume, volume chưa attach, hay kubelet không mount được volume.

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| PVC Pending với Immediate | Không có PV phù hợp hoặc provisioner không cấp phát được | Kiểm tra StorageClass, event, quota và CSI provisioner |
| PVC Pending với WaitForFirstConsumer | Chưa có Pod sử dụng claim hoặc scheduler chưa chọn được node/topology | Kiểm tra Pod, event scheduling và topology |
| PVC không bind với PV tĩnh | Sai class, access mode, volume mode, dung lượng hoặc selector | So sánh spec của PVC và PV |
| Pod Pending hoặc ContainerCreating kèm FailedAttachVolume | Backend hoặc CSI controller không attach được volume | Kiểm tra event, quyền backend, attachment và controller log |
| Pod kèm FailedMount | Node plugin, filesystem, secret hoặc cấu hình mount có vấn đề | Kiểm tra kubelet, CSI node plugin, volume attributes và event |
| Mở rộng PVC không hoàn tất | Driver/backend không hỗ trợ hoặc resize đang lỗi | Kiểm tra StorageClass, CSI controller, PVC condition và log |
| Volume biến mất sau khi xóa PVC | Reclaim policy Delete đã xóa backend volume | Kiểm tra policy, lịch sử thao tác và bản backup |

Các lệnh thường dùng:

~~~bash
# Kiểm tra PVC, PV và StorageClass
kubectl get pvc -n shop
kubectl describe pvc catalog-data -n shop
kubectl get pv
kubectl get storageclass

# Xem Pod và event liên quan đến attach/mount
kubectl get pods -n shop -o wide
kubectl describe pod <pod-name> -n shop
kubectl get events -n shop --sort-by=.lastTimestamp

# Kiểm tra thông tin volume trong PV
kubectl describe pv <pv-name>
~~~

Với cluster tự quản lý, tiếp tục kiểm tra log của CSI controller và CSI node plugin. Với cluster do nhà cung cấp quản lý, một số thành phần có thể không hiển thị cho người dùng; cần dùng event, metric và công cụ hỗ trợ của nền tảng.

Không nên xóa và tạo lại PVC ngay khi thấy Pending. Nếu PVC đang gắn với dữ liệu quan trọng, thao tác xóa có thể kích hoạt reclaim policy và làm mất volume. Trước khi thay đổi claim, cần xác minh trạng thái PV, policy, backend volume và bản backup.

## Nguyên tắc thiết kế dịch vụ lưu trữ cho cluster

- Tách yêu cầu lưu trữ của ứng dụng khỏi chi tiết backend bằng PVC.
- Dùng cấp phát tĩnh khi volume đã tồn tại hoặc cần kiểm soát từng tài nguyên; dùng cấp phát động cho nhu cầu tự phục vụ qua StorageClass.
- Xây dựng StorageClass theo đặc tính và cam kết dịch vụ thực tế, công bố rõ hiệu năng, access mode, topology, chi phí và backup.
- Chọn Immediate hoặc WaitForFirstConsumer dựa trên topology và cách scheduler cần phối hợp với volume.
- Chọn reclaim policy theo mức độ quan trọng của dữ liệu và quy trình lưu giữ.
- Kiểm tra CSI driver hỗ trợ tính năng nào trước khi thiết kế resize, snapshot, clone hoặc RWX.
- Theo dõi quota lưu trữ, dung lượng backend, trạng thái provisioner, attach và mount.
- Duy trì backup độc lập và kiểm thử restore; không xem PV hoặc PVC là bản sao lưu.
- Xác minh trạng thái PV/PVC trước khi xóa claim hoặc thay đổi chính sách.

Cấp phát tĩnh cho phép quản trị viên chuẩn bị và công bố các volume đã có. Cấp phát động dùng StorageClass cùng CSI provisioner để tạo volume theo yêu cầu PVC. StorageClass đóng vai trò danh mục lớp dịch vụ, còn PV/PVC kết nối nhu cầu của workload với tài nguyên backend. Hiểu đúng các cơ chế này giúp cluster cung cấp lưu trữ có thể dự đoán, quản lý vòng đời dữ liệu và vận hành workload có trạng thái an toàn hơn.
