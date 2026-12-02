# Tách nhu cầu lưu trữ của ứng dụng khỏi cách cấp phát hạ tầng lưu trữ

## 1. Vì sao cần tách nhu cầu ứng dụng khỏi hạ tầng?

Một ứng dụng cần lưu dữ liệu bền vững thường chỉ biết mình cần bao nhiêu dung lượng, đọc hay ghi, dùng một Pod hay nhiều Pod và dữ liệu phải tồn tại bao lâu. Ứng dụng không nên phải biết volume được tạo từ ổ SSD của nhà cung cấp cloud nào, nằm ở zone nào, được gắn qua giao thức gì hoặc do nhóm hạ tầng quản lý bằng hệ thống nào.

Kubernetes tách hai nhóm trách nhiệm đó bằng các lớp trừu tượng:

- **PersistentVolumeClaim (PVC):** yêu cầu lưu trữ của workload. PVC mô tả dung lượng, access mode, volume mode và có thể chỉ định StorageClass.
- **PersistentVolume (PV):** tài nguyên lưu trữ được Kubernetes biểu diễn để cấp cho một claim. PV chứa thông tin về volume thực tế, dung lượng, cách truy cập, chính sách thu hồi và topology nếu có.
- **StorageClass:** mô tả một nhóm dịch vụ lưu trữ và cách provision volume tương ứng. StorageClass kết nối yêu cầu của PVC với provisioner/driver và tham số của hạ tầng.
- **Container Storage Interface (CSI):** giao diện chuẩn để Kubernetes phối hợp với driver lưu trữ bên ngoài nhằm tạo, xóa, attach, mount và quản lý volume theo khả năng của backend.

Ứng dụng tham chiếu PVC trong Pod. Nhóm nền tảng có thể thay đổi StorageClass hoặc CSI driver để dùng loại hạ tầng khác mà không cần sửa đường dẫn mount trong ứng dụng, miễn là các yêu cầu về dung lượng, access mode, volume mode, hiệu năng và topology vẫn được đáp ứng.

Mô hình trách nhiệm:

```mermaid
flowchart TB
    APP[Ứng dụng trong Pod] -->|mount tại /var/lib/app| PODVOL[Pod volume reference]
    PODVOL --> PVC[PersistentVolumeClaim<br/>Nhu cầu của workload]
    PVC --> BIND[Binding / Provisioning]
    BIND <--> PV[PersistentVolume<br/>Tài nguyên lưu trữ trong Kubernetes]
    PVC -. chọn chính sách .-> SC[StorageClass<br/>Chính sách và loại dịch vụ]
    SC --> CSI[CSI provisioner / driver]
    CSI --> INFRA[Hạ tầng lưu trữ<br/>SSD, network disk, NAS, cloud volume]
    PV --> INFRA
```

Sự tách lớp này giúp workload mô tả nhu cầu bằng API Kubernetes, còn nền tảng quyết định cách đáp ứng nhu cầu đó. Đây là một ranh giới quản lý, không phải lời hứa rằng mọi StorageClass đều có hiệu năng hoặc hành vi giống nhau.

## 2. PVC: ứng dụng khai báo mình cần gì

PVC là object namespaced. Pod chỉ có thể tham chiếu PVC trong cùng namespace. PVC thường khai báo ba yêu cầu chính:

- **Dung lượng:** thông qua `resources.requests.storage`.
- **Access mode:** cách workload cần đọc/ghi volume, ví dụ ReadWriteOnce hoặc ReadWriteMany.
- **Volume mode:** volume được cung cấp như filesystem hay block device.

PVC cũng có thể chỉ định StorageClass để chọn dịch vụ lưu trữ. Ví dụ:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: orders-data
  namespace: production
spec:
  accessModes:
    - ReadWriteOnce
  volumeMode: Filesystem
  storageClassName: fast-ssd
  resources:
    requests:
      storage: 20Gi
```

PVC trên yêu cầu 20 GiB, kiểu filesystem, chế độ ReadWriteOnce và StorageClass có tên `fast-ssd`. Ứng dụng chưa chỉ định volume nằm trên ổ vật lý nào, nhà cung cấp nào hoặc phải gọi API cloud nào.

Khi Pod cần dùng claim, khai báo volume và mount path:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-api
  namespace: production
spec:
  containers:
    - name: api
      image: example/orders-api:1.4.0
      volumeMounts:
        - name: orders-data
          mountPath: /var/lib/orders
  volumes:
    - name: orders-data
      persistentVolumeClaim:
        claimName: orders-data
```

Ứng dụng đọc/ghi tại `/var/lib/orders` như một thư mục trong filesystem. Kubernetes kết nối mount path này với PVC, sau đó với PV và volume được provision. Khi Pod bị xóa và Pod khác tham chiếu cùng PVC được tạo, dữ liệu vẫn tồn tại theo vòng đời của volume và backend.

PVC là yêu cầu lưu trữ, không phải bản sao dữ liệu và cũng không phải thư mục trên node. Nếu claim chưa được bind hoặc volume chưa mount thành công, Pod có thể chưa khởi động được.

### Phân biệt dữ liệu bền vững và dữ liệu tạm

Không phải mọi dữ liệu của container đều cần PVC:

- **Container writable layer:** dữ liệu ghi vào filesystem riêng của container; không nên dùng làm nơi lưu dữ liệu cần tồn tại qua việc thay container hoặc Pod.
- **`emptyDir`:** volume tạm được tạo cho Pod, có thể được nhiều container trong cùng Pod dùng chung. Dữ liệu tồn tại qua lần restart container, nhưng bị xóa khi Pod bị loại khỏi node.
- **ConfigMap, Secret và projected volume:** cung cấp cấu hình hoặc dữ liệu nhạy cảm cho Pod; chúng không thay thế kho dữ liệu ứng dụng có khả năng ghi bền vững.
- **PVC:** tham chiếu volume lưu trữ bền vững có vòng đời độc lập với một Pod cụ thể, theo reclaim policy và chính sách của backend.

Ví dụ, cache có thể đặt trong `emptyDir` nếu ứng dụng có thể tái tạo; dữ liệu đơn hàng hoặc database cần PVC và một chiến lược backup riêng. Chọn sai loại volume có thể làm dữ liệu biến mất khi Pod được thay thế hoặc làm tăng chi phí lưu trữ không cần thiết.

## 3. PV: biểu diễn tài nguyên lưu trữ đã được cấp

PV là object cấp cluster, không thuộc một namespace cụ thể. PV mô tả volume có thể được sử dụng bởi PVC tương thích. Các thuộc tính thường gặp:

| Thuộc tính | Ý nghĩa |
|---|---|
| `capacity.storage` | Dung lượng volume được công bố |
| `accessModes` | Các kiểu truy cập volume hỗ trợ |
| `volumeMode` | Filesystem hoặc Block |
| `storageClassName` | StorageClass mà PV thuộc về |
| `persistentVolumeReclaimPolicy` | Cách xử lý PV sau khi claim được giải phóng |
| `claimRef` | PVC đã được bind với PV |
| `nodeAffinity` | Ràng buộc node/topology có thể truy cập volume |
| `csi` hoặc loại volume khác | Chi tiết nguồn lưu trữ và driver tương ứng |

PV có thể được tạo theo hai cách:

- **Static provisioning:** quản trị viên hoặc hệ thống hạ tầng tạo PV trước, trỏ tới volume đã tồn tại. PVC sau đó tìm một PV đáp ứng yêu cầu.
- **Dynamic provisioning:** PVC yêu cầu một StorageClass; provisioner tạo volume mới và Kubernetes tạo PV tương ứng để bind với claim.

Ví dụ PV tĩnh dùng CSI (minh họa, tên driver và volume handle phụ thuộc môi trường):

```yaml
apiVersion: v1
kind: PersistentVolume
metadata:
  name: orders-data-pv
spec:
  capacity:
    storage: 20Gi
  volumeMode: Filesystem
  accessModes:
    - ReadWriteOnce
  persistentVolumeReclaimPolicy: Retain
  storageClassName: ""
  csi:
    driver: csi.example.com
    volumeHandle: volume-7f31a2
    fsType: ext4
```

PV ví dụ trên đại diện cho một volume có sẵn do CSI driver quản lý. `volumeHandle` là định danh mà driver hiểu; nó không phải đường dẫn ứng dụng sử dụng. StorageClass rỗng cho biết PV này không thuộc một StorageClass có tên. PVC muốn bind với PV classless cần khai báo `storageClassName: ""` rõ ràng.

Trong môi trường production, không tự tạo PV với volume handle giả hoặc dùng lại một volume đang được workload khác ghi dữ liệu. Việc trỏ nhầm volume có thể gây hỏng dữ liệu hoặc truy cập trái phép.

## 4. StorageClass: chọn dịch vụ lưu trữ và chính sách cấp phát

StorageClass là object cấp cluster. Nó cho biết provisioner nào sẽ tạo volume và có thể mang các tham số đặc thù của driver. Nhờ đó, PVC chỉ cần tham chiếu tên StorageClass thay vì nhúng chi tiết cloud provider vào Pod.

Ví dụ minh họa:

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: fast-ssd
provisioner: csi.example.com
parameters:
  media: premium-ssd
  performance-tier: high
reclaimPolicy: Delete
allowVolumeExpansion: true
volumeBindingMode: WaitForFirstConsumer
```

Các trường có ý nghĩa:

- `provisioner`: tên provisioner/CSI driver chịu trách nhiệm cấp volume.
- `parameters`: tham số do driver định nghĩa, ví dụ loại disk, tier hiệu năng, mã hóa hoặc filesystem. Các giá trị này không có tính di động giữa mọi driver.
- `reclaimPolicy`: chính sách thu hồi PV được tạo từ StorageClass.
- `allowVolumeExpansion`: cho phép yêu cầu mở rộng PVC nếu driver và filesystem hỗ trợ.
- `volumeBindingMode`: thời điểm bind/provision volume so với việc lập lịch Pod.

Một cluster có thể cung cấp nhiều StorageClass, ví dụ:

| StorageClass | Mục tiêu | Đặc điểm cần xác minh |
|---|---|---|
| `fast-ssd` | Database hoặc workload nhạy với độ trễ | IOPS, throughput, latency, giới hạn dung lượng và zone |
| `standard-hdd` | Dữ liệu ít truy cập hoặc batch | Chi phí, throughput tuần tự, độ trễ và khả năng mở rộng |
| `shared-nfs` | Nhiều Pod cần đọc/ghi cùng filesystem | RWX, locking, throughput chia sẻ và độ sẵn sàng NAS |
| `encrypted-block` | Dữ liệu cần mã hóa ở lớp volume | Cách quản lý key, phạm vi mã hóa và quy trình rotation |

Tên class chỉ là nhãn lựa chọn; không thể suy ra chính xác hiệu năng hoặc tính năng chỉ từ tên. Cần đọc chính sách nền tảng và thông số của CSI driver. Một PVC dùng cùng tên StorageClass ở hai cluster khác nhau vẫn có thể được cấp bởi backend và tham số khác nhau.

Nếu PVC bỏ qua `storageClassName`, cluster có thể gán StorageClass mặc định nếu đã cấu hình. Nếu khai báo `storageClassName: ""`, PVC yêu cầu PV không thuộc StorageClass có tên và không dùng dynamic provisioning qua default class. Hai trường hợp này có ý nghĩa khác nhau.

## 5. Static provisioning và dynamic provisioning

### Static provisioning

Quản trị viên chuẩn bị volume ở backend, sau đó tạo PV đại diện cho volume đó. PVC phù hợp được bind với PV. Cách này hữu ích khi:

- Volume đã tồn tại và chứa dữ liệu cần giữ.
- Hạ tầng yêu cầu cấp phát hoặc kiểm duyệt thủ công.
- Cần gắn workload vào một volume cụ thể.
- Cluster dùng thiết bị hoặc storage đặc thù không có dynamic provisioner.

Nhược điểm là quản trị viên phải theo dõi vòng đời PV, dung lượng và quan hệ giữa claim với volume. Nếu số lượng workload lớn, tạo PV thủ công sẽ tăng gánh nặng vận hành.

### Dynamic provisioning

Khi PVC yêu cầu một StorageClass, provisioner có thể tự tạo volume backend và PV tương ứng. Luồng tổng quát:

1. Workload tạo PVC với dung lượng, access mode và StorageClass.
2. Kubernetes tìm PV phù hợp hoặc kích hoạt dynamic provisioner theo StorageClass.
3. CSI controller gọi API backend để tạo volume.
4. Provisioner công bố PV đại diện cho volume mới.
5. PV và PVC được bind.
6. Khi Pod được schedule, kubelet và CSI node plugin thực hiện các thao tác cần thiết để volume có thể được mount hoặc publish trên node.

Dynamic provisioning giúp nhóm ứng dụng tự khai báo nhu cầu theo chính sách có sẵn, trong khi nhóm nền tảng kiểm soát driver, loại dịch vụ và tham số cho phép.

Sơ đồ luồng cấp phát động:

```mermaid
sequenceDiagram
    participant App as Workload
    participant API as Kubernetes API
    participant Prov as External provisioner / CSI controller
    participant Backend as Storage backend
    participant Node as Kubelet / CSI node plugin
    App->>API: Tạo PVC với StorageClass
    API-->>Prov: Thông báo claim cần cấp phát
    Prov->>Backend: CreateVolume
    Backend-->>Prov: Volume ID
    Prov->>API: Tạo PV và bind PVC
    API-->>App: PVC Bound
    App->>API: Tạo Pod tham chiếu PVC
    API-->>Node: Pod được gán node
    Node->>Backend: Attach/Stage/Publish theo driver
    Backend-->>Node: Volume sẵn sàng
    Node-->>App: Container thấy mount path
```

Tên và thứ tự thao tác CSI thực tế phụ thuộc loại volume và driver. Với một số backend, thao tác attach không cần thiết; với volume mạng, node plugin có thể mount trực tiếp. Sơ đồ thể hiện trách nhiệm chính chứ không phải trace chính xác cho mọi triển khai.

## 6. Binding: PVC được ghép với PV nào?

Kubernetes bind một PVC với một PV phù hợp. Một PV đã bind chỉ phục vụ claim đó tại một thời điểm; một PVC được bind với một PV. Việc ghép nối xem xét các thuộc tính như:

- Dung lượng PV phải đáp ứng ít nhất dung lượng PVC yêu cầu.
- Access modes của PV phải tương thích với yêu cầu PVC.
- Volume mode phải tương thích.
- StorageClass phải khớp, trừ các trường hợp classless được khai báo rõ.
- Selector của PVC (nếu có) phải khớp labels trên PV.
- Khi lập lịch Pod sử dụng claim, scheduler còn phải xét node affinity/topology của PV để chọn được node có thể truy cập volume.

Trạng thái thường gặp:

| PVC phase | Ý nghĩa |
|---|---|
| `Pending` | Chưa tìm được PV phù hợp hoặc đang chờ dynamic provisioning/binding |
| `Bound` | Đã được ghép với một PV |
| `Lost` | Volume/PV đã bind bị mất hoặc không còn đáp ứng trạng thái mong đợi |

PV có các phase như `Available`, `Bound`, `Released` và `Failed`. `Released` nghĩa là claim trước đã được giải phóng nhưng volume chưa sẵn sàng để bind cho claim khác. Với reclaim policy `Retain`, PV thường cần được quản trị viên xử lý và chuẩn bị lại trước khi tái sử dụng.

PVC ở `Pending` không nhất thiết là lỗi. Nếu StorageClass dùng `WaitForFirstConsumer`, claim có thể chờ tới khi scheduler biết Pod sẽ chạy ở đâu để cấp volume đúng topology. Ngược lại, nếu class dùng `Immediate`, volume có thể được provision/bind ngay khi PVC được tạo, trước khi có Pod tiêu thụ.

## 7. Volume topology và WaitForFirstConsumer

Nhiều loại block storage gắn với một zone hoặc một nhóm node cụ thể. Ví dụ, một volume được tạo trong `zone-a` có thể chỉ attach được vào node trong zone đó. Nếu Pod bị ép chạy ở `zone-b`, workload sẽ không thể dùng volume.

StorageClass có thể chọn:

- `Immediate`: provision/bind volume ngay khi PVC được tạo.
- `WaitForFirstConsumer`: trì hoãn provision/bind tới khi có Pod sử dụng PVC; scheduler có thể xét đồng thời tài nguyên Pod và topology storage.

Ví dụ:

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: zonal-ssd
provisioner: csi.example.com
volumeBindingMode: WaitForFirstConsumer
allowVolumeExpansion: true
```

Với `WaitForFirstConsumer`, khi Pod tham chiếu PVC, scheduler xác định node phù hợp. Provisioner có thể tạo volume ở topology tương thích với node đó. Cơ chế này giúp tránh tình huống volume được tạo ở zone không có node phù hợp với Pod.

Tuy nhiên, `WaitForFirstConsumer` không thể giải quyết mọi xung đột. Nếu node affinity, taint, resource requests hoặc topology spread không có nghiệm, Pod vẫn Pending. Nếu workload cần chạy ở nhiều zone nhưng volume là block volume đơn zone, thiết kế cần cân nhắc StatefulSet replica, volume riêng cho từng replica hoặc storage phân tán phù hợp.

Khi kiểm tra volume topology, xem node labels, PV node affinity, StorageClass binding mode, event của Pod/PVC và thông tin topology do CSI driver công bố.

## 8. Access modes và volume modes

### Access modes

Access mode mô tả cách volume có thể được mount/claim theo khả năng của backend:

| Access mode | Ý nghĩa tổng quát |
|---|---|
| `ReadWriteOnce` (RWO) | Có thể mount read-write bởi một node. Nhiều Pod trên cùng node có thể dùng volume nếu backend và cách mount cho phép. |
| `ReadOnlyMany` (ROX) | Có thể mount read-only bởi nhiều node. |
| `ReadWriteMany` (RWX) | Có thể mount read-write bởi nhiều node. |
| `ReadWriteOncePod` (RWOP) | Giới hạn volume read-write cho một Pod trong toàn cluster; cần CSI support phù hợp. |

RWO không đồng nghĩa chỉ một Pod được truy cập. Nếu nhiều Pod cùng node dùng một claim, backend có thể cho phép vì điều kiện RWO giới hạn theo node. RWX cũng không tự giải quyết xung đột ghi đồng thời; ứng dụng vẫn cần locking, transaction hoặc cơ chế nhất quán phù hợp.

Access mode là điều kiện khai báo và ghép claim với volume; nó không thay thế quyền truy cập ở hệ điều hành, file permission, database lock hoặc chính sách bảo mật của backend. Khả năng thực tế phụ thuộc driver và loại storage.

### Volume modes

- `Filesystem`: volume được trình bày như filesystem và mount vào đường dẫn trong container. Đây là kiểu mặc định.
- `Block`: volume được trình bày như thiết bị block thô. Ứng dụng phải hiểu cách đọc/ghi block device và chịu trách nhiệm quản lý định dạng dữ liệu phù hợp.

Ví dụ PVC dùng block mode:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: raw-disk
spec:
  accessModes:
    - ReadWriteOnce
  volumeMode: Block
  storageClassName: block-ssd
  resources:
    requests:
      storage: 50Gi
```

Pod sử dụng block volume sẽ khai báo `volumeDevices` thay vì `volumeMounts`:

```yaml
containers:
  - name: database
    image: example/database:3.2
    volumeDevices:
      - name: data
        devicePath: /dev/database-disk
volumes:
  - name: data
    persistentVolumeClaim:
      claimName: raw-disk
```

Chọn sai volume mode hoặc access mode có thể khiến PVC không bind được hoặc driver từ chối mount. Cần xác minh driver và backend hỗ trợ tổ hợp mà workload yêu cầu.

## 9. Vòng đời dữ liệu: Pod, PVC, PV và backend

Một điểm quan trọng là vòng đời Pod không đồng nhất với vòng đời dữ liệu:

- Xóa Pod thường không xóa PVC mà Pod đang tham chiếu.
- Pod mới có thể tham chiếu lại cùng PVC để tiếp tục dùng dữ liệu.
- Xóa PVC làm claim được giải phóng; PV chuyển sang trạng thái phụ thuộc reclaim policy.
- Reclaim policy quyết định cách xử lý PV sau khi PVC được giải phóng.
- Backend storage có thể còn tồn tại hoặc bị xóa tùy provisioner, reclaim policy và chính sách của driver.

Hai reclaim policy phổ biến:

| Policy | Hành vi |
|---|---|
| `Delete` | Khi PVC được xóa và PV được giải phóng, provisioner có thể xóa PV cùng volume backend tương ứng. |
| `Retain` | Giữ lại tài nguyên lưu trữ và dữ liệu để quản trị viên xử lý thủ công trước khi tái sử dụng. |

Ví dụ, StorageClass dùng `Delete` có thể phù hợp cho volume tạm theo vòng đời ứng dụng, nhưng rất nguy hiểm nếu nhóm vận hành xóa nhầm PVC chứa dữ liệu production. Với dữ liệu quan trọng, cần chọn reclaim policy, backup và quy trình xóa có kiểm soát.

Không nên xem `Retain` là backup. Nó chỉ giữ volume sau khi claim được giải phóng; nó không bảo vệ khỏi hỏng filesystem, xóa dữ liệu bên trong, ransomware hoặc sự cố backend.

### StatefulSet và volume riêng cho từng replica

Với workload có danh tính ổn định và cần volume riêng, StatefulSet hỗ trợ `volumeClaimTemplates`. Kubernetes tạo PVC riêng cho từng ordinal Pod:

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: database
  namespace: production
spec:
  serviceName: database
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
        - name: db
          image: example/database:3.2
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
            storage: 100Gi
```

Kubernetes tạo các claim riêng, ví dụ `data-database-0`, `data-database-1` và `data-database-2`. Khi Pod ordinal được tạo lại, StatefulSet có thể gắn lại claim tương ứng. Việc scale StatefulSet xuống không mặc nhiên xóa các PVC được tạo từ volumeClaimTemplates; cần xem chính sách PVC retention và quy trình lưu giữ dữ liệu của phiên bản/cấu hình đang dùng.

## 10. Mở rộng dung lượng, snapshot và backup

### Mở rộng PVC

Nếu StorageClass cho phép mở rộng và CSI driver/backend hỗ trợ, PVC có thể được tăng dung lượng bằng cách cập nhật `resources.requests.storage`. Kubernetes không hỗ trợ thu nhỏ PVC theo quy trình resize thông thường.

Ví dụ tăng từ 20Gi lên 40Gi:

```yaml
spec:
  resources:
    requests:
      storage: 40Gi
```

Sau khi cập nhật, CSI controller có thể mở rộng volume backend. Filesystem cũng có thể cần được mở rộng bởi kubelet/driver khi volume được gắn. Trạng thái resize phụ thuộc backend, filesystem và driver; cần theo dõi PVC conditions và event. Không nên giả định dung lượng tăng đã sẵn sàng chỉ vì manifest đã được cập nhật.

### Snapshot

Kubernetes hỗ trợ API snapshot thông qua CSI VolumeSnapshot khi cluster cài các thành phần snapshot cần thiết và CSI driver hỗ trợ tính năng này. Snapshot có thể dùng để tạo bản sao point-in-time của volume và tạo PVC mới từ snapshot nếu driver hỗ trợ.

Snapshot không mặc nhiên là backup đầy đủ:

- Snapshot có thể nằm trên cùng backend hoặc cùng failure domain với volume gốc.
- Snapshot crash-consistent không nhất thiết tương đương application-consistent.
- Database có thể cần quiesce, flush hoặc cơ chế backup riêng.
- Cần kiểm tra thời gian lưu giữ, mã hóa, quyền truy cập và khả năng restore.

Backup cần có bản sao độc lập theo mục tiêu RPO/RTO và được kiểm thử khôi phục định kỳ. PVC/PV chỉ mô tả cách gắn storage; chúng không tự tạo chiến lược backup.

## 11. CSI: ranh giới giữa Kubernetes và nhà cung cấp storage

CSI cho phép Kubernetes dùng nhiều loại hệ thống lưu trữ thông qua driver. Một triển khai CSI thường có hai nhóm thành phần:

- **CSI controller plugin:** thực hiện các thao tác quản lý volume ở phía control plane hoặc kết nối với backend, ví dụ tạo, xóa, attach/detach, snapshot hoặc resize.
- **CSI node plugin:** chạy trên worker node và thực hiện các thao tác cần thiết để stage/publish volume vào môi trường Pod.

Các thành phần phụ trợ như external-provisioner, external-attacher, external-resizer và snapshot-controller/sidecar phối hợp với CSI driver để thực hiện các chức năng tương ứng. Không phải driver nào cũng hỗ trợ toàn bộ tính năng.

Khi Pod không mount được volume, lỗi có thể nằm ở nhiều lớp:

1. PVC chưa bind với PV.
2. Provisioner không tạo được volume do quota, credentials hoặc backend API.
3. Controller attach thất bại do volume đang được gắn nơi khác hoặc node không tương thích.
4. CSI node plugin không mount được filesystem hoặc thiết bị.
5. Permission, filesystem hoặc security context không cho container truy cập đường dẫn.

Đừng chỉ kiểm tra trạng thái Pod. Cần đối chiếu PVC, PV, StorageClass, event, CSI controller logs, CSI node plugin logs và trạng thái backend.

## 12. Bảo mật và phân quyền đối với dữ liệu

Việc tách PVC khỏi hạ tầng không tự động đảm bảo dữ liệu được bảo mật. Cần thiết kế quyền ở nhiều lớp:

- **Kubernetes RBAC:** kiểm soát ai được tạo, đọc, sửa hoặc xóa PVC, PV, StorageClass và Secret chứa thông tin xác thực.
- **Namespace và quota:** giới hạn workload có thể yêu cầu bao nhiêu storage và loại StorageClass nào được dùng theo chính sách admission.
- **Filesystem permissions:** đặt UID/GID, `runAsUser`, `fsGroup` và quyền thư mục phù hợp với ứng dụng và CSI driver.
- **Backend access control:** giới hạn ai hoặc node nào có thể attach/mount volume.
- **Encryption:** mã hóa dữ liệu at rest và in transit nếu backend/driver hỗ trợ; quản lý key và rotation.
- **Backup/restore access:** phân quyền đọc snapshot và khôi phục volume, tách biệt khỏi quyền chạy ứng dụng.

Không cấp quyền quản trị PV hoặc StorageClass cho mọi nhóm ứng dụng nếu họ chỉ cần tạo PVC. Nhóm ứng dụng thường cần quyền khai báo claim trong namespace; nhóm nền tảng kiểm soát StorageClass, CSI driver và chính sách backend.

## 13. Quy trình chọn lớp lưu trữ cho workload

Trước khi tạo PVC, xác định nhu cầu ứng dụng:

1. **Tính chất dữ liệu:** dữ liệu tạm, cache có thể tái tạo, dữ liệu bền vững hay dữ liệu cần lưu giữ lâu dài?
2. **Dung lượng và tăng trưởng:** dung lượng khởi đầu, tốc độ tăng, giới hạn tối đa và nhu cầu resize.
3. **Mẫu truy cập:** đọc nhiều, ghi nhiều, truy cập tuần tự/ngẫu nhiên, IOPS và throughput.
4. **Số nơi truy cập:** một node, nhiều Pod cùng node hay nhiều node; filesystem hay block device?
5. **Độ sẵn sàng và topology:** volume có phụ thuộc zone/node không? Workload có cần phân bố nhiều zone?
6. **Bảo vệ dữ liệu:** reclaim policy, snapshot, backup, mã hóa, retention và quy trình restore.
7. **Chi phí và vận hành:** giá theo dung lượng/IOPS, phí snapshot, quota, giới hạn attach và trách nhiệm hỗ trợ.

Sau đó chọn StorageClass phù hợp theo chính sách nền tảng, tạo PVC và tham chiếu claim trong Pod. Kiểm chứng binding, topology, mount, quyền truy cập và hiệu năng thực tế bằng workload đại diện.

## 14. Chẩn đoán khi PVC hoặc Pod không sử dụng được storage

Các lệnh thường dùng:

```bash
# Xem claim trong namespace
kubectl get pvc -n production

# Xem lý do PVC chưa bind
kubectl describe pvc orders-data -n production

# Xem PV và trạng thái reclaim
kubectl get pv
kubectl describe pv <pv-name>

# Xem StorageClass
kubectl get storageclass
kubectl describe storageclass fast-ssd

# Xem Pod đang tham chiếu claim và event mount
kubectl describe pod <pod-name> -n production

# Xem event gần đây trong namespace
kubectl get events -n production --sort-by=.lastTimestamp
```

Một số dấu hiệu thường gặp:

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| PVC ở Pending, không có PV | Không có PV phù hợp hoặc dynamic provisioner chưa hoạt động | StorageClass, provisioner, quota, PVC event |
| PVC Pending với WaitForFirstConsumer | Chưa có Pod tiêu thụ để scheduler xác định topology | Pod tham chiếu claim, scheduler event, node topology |
| PVC Pending với Immediate | Volume provision/binding thất bại hoặc class không tồn tại | StorageClass, CSI controller, backend API |
| Pod Pending dù PVC đã Bound | Node không đáp ứng tài nguyên, affinity hoặc PV node affinity | Pod event, scheduler, PV nodeAffinity |
| Pod ở ContainerCreating và có FailedMount | Attach/mount, CSI node plugin, filesystem hoặc permission lỗi | Pod event, kubelet và CSI node logs |
| Pod bị lỗi khi ghi dữ liệu | Read-only mount, permission, filesystem đầy hoặc backend lỗi | Security context, df, filesystem, backend metrics |
| PVC bị Lost hoặc PV Released | Volume/PV không còn gắn với claim hiện tại | PV claimRef, reclaim policy và trạng thái backend |
| Resize không hoàn tất | Driver/backend hoặc filesystem chưa mở rộng | PVC conditions/events, CSI resizer và node plugin |

Khi sửa lỗi, không xóa PVC hoặc PV chỉ để thử tạo lại. Trước hết xác định dữ liệu đang nằm ở đâu, reclaim policy là gì và volume backend có bị xóa khi claim được giải phóng hay không.

## 15. Tình huống thực hành: chuyển workload sang lớp storage khác

Một dịch vụ `orders` dùng PVC 20Gi từ StorageClass `standard`. Nhóm nền tảng muốn chuyển dữ liệu sang loại SSD có IOPS cao hơn. Ứng dụng chỉ tham chiếu claim `orders-data`, không biết tên thiết bị hay API của nhà cung cấp.

Một quy trình chuyển đổi có kiểm soát có thể gồm:

1. Xác nhận dữ liệu hiện tại, dung lượng sử dụng, yêu cầu consistency và cửa sổ bảo trì.
2. Tạo PVC mới với StorageClass `fast-ssd` và dung lượng phù hợp.
3. Provision volume mới và xác nhận PVC ở `Bound`.
4. Thực hiện sao chép dữ liệu bằng job hoặc công cụ backup/restore phù hợp; với database cần quy trình đảm bảo consistency.
5. Kiểm tra quyền, checksum, dữ liệu và hiệu năng trên volume mới.
6. Chuyển workload sang claim mới bằng rollout hoặc quy trình failover đã kiểm thử.
7. Theo dõi ứng dụng và giữ volume cũ theo chính sách retention trong thời gian xác nhận.
8. Chỉ xóa claim/volume cũ sau khi đã xác minh dữ liệu và được phép theo quy trình vận hành.

Thay `storageClassName` trên PVC đang Bound không phải cách chung để di chuyển volume sang backend khác. StorageClass được dùng khi provision/bind; chuyển đổi backend thường cần tạo volume mới và di chuyển dữ liệu. Cách cụ thể phụ thuộc tính năng của driver và ứng dụng.

## 16. Nguyên tắc vận hành cần ghi nhớ

- Ứng dụng khai báo nhu cầu qua PVC; nền tảng cung cấp StorageClass, PV và CSI driver.
- Chọn access mode, volume mode và topology theo khả năng thực tế của backend.
- Không đồng nhất xóa Pod với xóa dữ liệu; theo dõi riêng vòng đời PVC, PV và volume backend.
- Hiểu rõ reclaim policy trước khi xóa PVC, đặc biệt với `Delete`.
- Dùng `WaitForFirstConsumer` khi topology của volume cần phối hợp với quyết định scheduling.
- Không xem `ReadWriteOnce` là cơ chế khóa ứng dụng; thiết kế transaction/locking riêng nếu nhiều tiến trình có thể ghi.
- Có backup và diễn tập restore; snapshot không thay thế bản sao độc lập.
- Theo dõi dung lượng, IOPS, latency, attach limit, CSI errors và thời gian mount.
- Xác minh quyền truy cập từ container sau mount; PVC Bound không có nghĩa ứng dụng chắc chắn đọc/ghi thành công.

## 17. Tự kiểm tra

1. Vì sao PVC giúp ứng dụng không phải khai báo trực tiếp loại ổ đĩa hoặc API của cloud provider?
2. Phân biệt PV và PVC về phạm vi và trách nhiệm.
3. StorageClass tham gia vào dynamic provisioning như thế nào?
4. Khi nào nên dùng static provisioning thay vì dynamic provisioning?
5. `WaitForFirstConsumer` giải quyết vấn đề gì khi volume có topology theo zone?
6. `ReadWriteOnce` có đồng nghĩa chỉ một Pod được dùng volume không? Phân biệt với `ReadWriteOncePod`.
7. Nếu Pod bị xóa nhưng PVC còn tồn tại, dữ liệu có bị xóa theo không? Reclaim policy tác động ở giai đoạn nào?
8. Vì sao snapshot không thay thế hoàn toàn backup?
9. Nếu PVC đã Bound nhưng Pod gặp `FailedMount`, cần kiểm tra những lớp nào?
10. Vì sao không thể đơn giản đổi `storageClassName` của PVC đang Bound để chuyển backend?

**Gợi ý trả lời:**

1. PVC biểu đạt dung lượng, access mode và volume mode; StorageClass/CSI quyết định cách hạ tầng cung cấp volume.
2. PV là tài nguyên lưu trữ cấp cluster; PVC là yêu cầu namespaced của workload và được bind với một PV.
3. PVC tham chiếu StorageClass; provisioner/CSI driver dùng cấu hình class để tạo volume backend và PV tương ứng.
4. Static provisioning phù hợp khi volume đã tồn tại, cần giữ dữ liệu hoặc phải cấp phát thủ công.
5. Nó trì hoãn bind/provision cho tới khi có Pod để scheduler xét node và topology tương thích.
6. RWO giới hạn mount read-write theo một node, nhiều Pod cùng node có thể dùng; RWOP giới hạn một Pod read-write trên toàn cluster nếu CSI hỗ trợ.
7. Xóa Pod thường không xóa PVC. Reclaim policy được áp dụng khi PVC được giải phóng; `Delete` có thể xóa volume backend, còn `Retain` giữ lại để xử lý.
8. Snapshot có thể cùng failure domain, có thể chỉ crash-consistent và cần quy trình restore; backup cần bản sao độc lập và kiểm thử khôi phục.
9. Kiểm tra PVC/PV, node topology, attach/detach, CSI controller/node plugin, kubelet, filesystem và permission.
10. StorageClass dùng trong quá trình provision/bind. Chuyển backend thường cần volume mới, sao chép dữ liệu và chuyển workload.
