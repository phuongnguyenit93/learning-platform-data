# Ảnh hưởng của vị trí dữ liệu đến quyết định lập lịch

## Vì sao vị trí dữ liệu ảnh hưởng đến scheduling?

Một Pod không chỉ cần CPU và bộ nhớ để chạy. Ứng dụng có trạng thái còn cần truy cập dữ liệu trên volume. Volume đó có thể nằm trên ổ đĩa cục bộ của một node, trên thiết bị lưu trữ gắn với một vùng sẵn sàng (zone), hoặc trên hệ thống lưu trữ mạng có thể được gắn từ nhiều node. Vì vậy, scheduler phải tìm một node vừa đáp ứng yêu cầu của Pod, vừa có thể sử dụng volume mà Pod cần.

**Data locality (tính gần dữ liệu)** mô tả mức độ gần nhau giữa nơi workload thực thi và nơi dữ liệu được lưu trữ. Đặt Pod gần dữ liệu có thể giảm độ trễ, tăng thông lượng và giảm lưu lượng truyền qua mạng. Tuy nhiên, ràng buộc vị trí dữ liệu cũng thu hẹp tập node có thể chạy Pod. Một workload có thể còn CPU và bộ nhớ trong cluster nhưng vẫn ở trạng thái `Pending` vì volume chỉ có thể sử dụng tại một node hoặc một vùng topology cụ thể.

Trong Kubernetes, quyết định này liên quan đến PersistentVolume (PV), PersistentVolumeClaim (PVC), StorageClass, CSI driver và thông tin topology của volume. Scheduler phối hợp với cơ chế volume binding để lựa chọn node phù hợp với cả Pod lẫn dữ liệu. Hiểu các thành phần này giúp người vận hành cân bằng hiệu năng truy cập, khả năng phục hồi và tính linh hoạt khi mở rộng cluster.

## PV, PVC và StorageClass giữ vai trò gì?

Kubernetes tách yêu cầu sử dụng lưu trữ khỏi cách hệ thống cung cấp lưu trữ:

- **PersistentVolume (PV):** đại diện cho một tài nguyên lưu trữ đã được cấp phát trong cluster. PV mô tả dung lượng, access modes, volume mode, reclaim policy, StorageClass và thông tin nguồn lưu trữ. Với volume phụ thuộc topology, PV còn có thể mang node affinity.
- **PersistentVolumeClaim (PVC):** là yêu cầu lưu trữ của workload. PVC khai báo dung lượng, access modes, volume mode và StorageClass mong muốn. Pod tham chiếu PVC để sử dụng volume.
- **StorageClass:** mô tả loại lưu trữ và provisioner dùng để cấp phát động. Các tham số của StorageClass có thể chọn loại đĩa, hiệu năng, mã hóa, vùng hoặc chính sách khác tùy CSI driver.
- **CSI driver:** tích hợp Kubernetes với hệ thống lưu trữ. Driver có thể tạo volume, gắn volume vào node và mount volume vào Pod theo khả năng của backend.

Ví dụ PVC yêu cầu 20 GiB lưu trữ cho ứng dụng:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: orders-data
  namespace: production
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: fast-zonal
  resources:
    requests:
      storage: 20Gi
```

PVC mô tả nhu cầu, không trực tiếp chỉ định node. Kubernetes tìm PV phù hợp hoặc yêu cầu StorageClass cấp phát một PV mới. Khi PVC được bind với PV, Pod có thể tham chiếu claim đó:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-worker
  namespace: production
spec:
  containers:
    - name: worker
      image: registry.example.com/orders-worker:1.4.0
      volumeMounts:
        - name: data
          mountPath: /var/lib/orders
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: orders-data
```

Pod không cần biết thiết bị lưu trữ vật lý nằm ở đâu. Scheduler và storage controller phối hợp để bảo đảm volume có thể được sử dụng trên node đã chọn. Tuy nhiên, nếu volume bị giới hạn ở một node hoặc một zone, giới hạn đó ảnh hưởng trực tiếp đến quyết định lập lịch.

## Topology của volume và node

Topology là cách mô tả vị trí vật lý hoặc logic của tài nguyên trong hạ tầng. Với cluster nhiều node, các miền topology thường gặp gồm:

| Miền topology | Ví dụ | Ảnh hưởng đến volume |
|---|---|---|
| Node | `kubernetes.io/hostname=worker-a` | Volume cục bộ chỉ có thể được truy cập từ node cụ thể |
| Zone | `topology.kubernetes.io/zone=zone-a` | Volume block theo zone thường chỉ gắn được vào node trong zone đó |
| Region | `topology.kubernetes.io/region=region-1` | Hệ thống lưu trữ có thể giới hạn volume trong một vùng địa lý lớn |
| Rack hoặc miền lỗi tùy chỉnh | Label do tổ chức hoặc CSI driver định nghĩa | Dùng để mô tả vị trí thiết bị và ranh giới lỗi riêng của hạ tầng |

Một volume có thể có giới hạn topology do cách thiết bị được kết nối hoặc do chính sách của nhà cung cấp. Ví dụ, ổ NVMe cục bộ gắn trực tiếp vào `worker-a` không thể tự động chuyển sang `worker-b`. Một volume block trên cloud có thể gắn vào nhiều node trong cùng zone nhưng không hỗ trợ attach trực tiếp từ node ở zone khác. Một hệ thống file mạng có thể cho phép nhiều node ở nhiều zone truy cập, nhưng độ trễ và chi phí truyền dữ liệu có thể khác nhau.

Kubernetes biểu diễn ràng buộc vị trí của PV bằng `spec.nodeAffinity`. Scheduler sử dụng thông tin này để loại các node không thể truy cập volume khỏi tập node phù hợp. Với CSI driver có hỗ trợ topology, driver công bố các topology key và miền mà nó có thể cấp phát hoặc gắn volume.

## Volume binding ảnh hưởng đến thời điểm lập lịch

Một quyết định quan trọng của StorageClass là `volumeBindingMode`. Trường này xác định thời điểm PVC được bind với PV hoặc volume được cấp phát động.

| Chế độ | Thời điểm bind/provision | Hệ quả đối với scheduling |
|---|---|---|
| `Immediate` | Bind hoặc cấp phát ngay khi PVC được tạo | Volume có thể được tạo trước khi biết Pod sẽ chạy trên node hoặc zone nào; trong môi trường có topology, volume có thể không tương thích với node sau đó được chọn |
| `WaitForFirstConsumer` | Chờ đến khi có Pod sử dụng PVC và scheduler đánh giá vị trí phù hợp | Scheduler có thể xét yêu cầu của Pod và topology của volume trước khi bind hoặc cấp phát, giúp chọn vị trí tương thích |

`Immediate` có thể phù hợp với hệ thống lưu trữ không phụ thuộc vị trí node hoặc khi topology không ảnh hưởng đến khả năng sử dụng volume. Với volume theo zone hoặc local volume, `WaitForFirstConsumer` thường giúp tránh cấp phát dữ liệu ở miền không tương thích với workload.

Ví dụ StorageClass dùng CSI provisioner và trì hoãn cấp phát đến khi có Pod tiêu thụ:

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: fast-zonal
provisioner: csi.example.com
volumeBindingMode: WaitForFirstConsumer
allowVolumeExpansion: true
parameters:
  type: premium-ssd
```

Trong ví dụ, `csi.example.com` và `premium-ssd` là giá trị minh họa; cần thay bằng provisioner và tham số mà CSI driver của cluster hỗ trợ. Khi Pod tham chiếu PVC dùng StorageClass này, scheduler xem xét các node phù hợp với Pod. CSI provisioner có thể tạo volume trong topology tương ứng với node được chọn, sau đó PV được bind với PVC.

### Giới hạn topology bằng allowedTopologies

StorageClass có thể dùng `allowedTopologies` để giới hạn miền mà provisioner được phép tạo volume. Ví dụ sau chỉ cho phép cấp phát ở hai zone:

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: fast-zonal
provisioner: csi.example.com
volumeBindingMode: WaitForFirstConsumer
allowedTopologies:
  - matchLabelExpressions:
      - key: topology.kubernetes.io/zone
        values:
          - zone-a
          - zone-b
parameters:
  type: premium-ssd
```

`allowedTopologies` giới hạn nơi provisioner có thể tạo volume; nó không tự bảo đảm mọi node trong các zone đó đều đủ CPU, bộ nhớ hoặc đáp ứng các ràng buộc khác của Pod. Scheduler vẫn phải xét tổng thể các điều kiện. Nếu workload bị node affinity giới hạn vào `zone-c` nhưng StorageClass chỉ cho phép `zone-a` và `zone-b`, không có lựa chọn hợp lệ và Pod có thể không được lập lịch.

Không nên giới hạn một StorageClass vào một zone duy nhất nếu workload cần khả năng được lập lịch ở nhiều zone, trừ khi đó là chủ đích kiến trúc. Giới hạn quá hẹp có thể khiến việc thay thế node hoặc mở rộng cluster không giúp workload phục hồi.

## Scheduler phối hợp với volume như thế nào?

Khi một Pod tham chiếu PVC, scheduler không chỉ kiểm tra tài nguyên node. Cơ chế volume binding phối hợp để kiểm tra volume hiện có, ràng buộc PV và khả năng cấp phát volume mới. Quy trình khái quát gồm:

1. **Nhận Pod:** scheduler quan sát Pod chưa được gán node và xác định các PVC mà Pod tham chiếu.
2. **Lọc node:** loại các node không đáp ứng yêu cầu CPU/bộ nhớ, node selector, node affinity, taint/toleration, topology và những điều kiện scheduling khác.
3. **Kiểm tra volume:** xác định PV có thể bind với PVC hay volume mới có thể được cấp phát trong topology của node ứng viên.
4. **Chọn node:** đánh giá các node còn lại theo chính sách và điểm scheduler; vị trí volume là một điều kiện khả thi trong quyết định này.
5. **Bind hoặc provision:** volume binding hoàn tất việc bind PV/PVC hoặc phối hợp với provisioner để tạo volume theo node đã chọn.
6. **Attach và mount:** khi Pod được gán node, các thành phần CSI và kubelet thực hiện attach nếu backend yêu cầu, rồi mount hoặc publish volume vào Pod.
7. **Khởi chạy workload:** container sử dụng đường dẫn mount được khai báo trong `volumeMounts`.

```mermaid
flowchart TD
    A[Pod tham chiếu PVC] --> B[Scheduler lọc node theo tài nguyên và ràng buộc]
    B --> C[Volume binding kiểm tra PV / PVC / topology]
    C --> D{Có node và volume tương thích?}
    D -->|Không| E[Pod tiếp tục Pending; ghi nhận sự kiện]
    D -->|Có| F[Chọn node]
    F --> G[Bind PV hoặc cấp phát động theo topology]
    G --> H[CSI attach và kubelet mount volume]
    H --> I[Container sử dụng dữ liệu]
```

Scheduler không nhất thiết chọn node có độ trễ lưu trữ thấp nhất. Nó bảo đảm các ràng buộc scheduling và volume có thể thỏa mãn, sau đó xếp hạng node theo các plugin và chính sách được cấu hình. Nếu muốn tối ưu hiệu năng theo khoảng cách tới dữ liệu, kiến trúc cần cung cấp thông tin topology và quy tắc phù hợp; không nên giả định scheduler tự đo latency của từng volume để chọn node tối ưu.

## Local PersistentVolume: dữ liệu gắn với một node

Local volume sử dụng thiết bị hoặc đường dẫn lưu trữ có trên một node cụ thể, chẳng hạn NVMe hoặc SSD gắn trực tiếp. Loại lưu trữ này có thể cho hiệu năng cao và độ trễ thấp vì dữ liệu nằm gần workload, nhưng tính sẵn sàng bị ràng buộc vào node chứa dữ liệu.

PV dùng local volume cần khai báo node affinity để scheduler biết node nào có thể truy cập dữ liệu:

```yaml
apiVersion: v1
kind: PersistentVolume
metadata:
  name: local-orders-01
spec:
  capacity:
    storage: 100Gi
  volumeMode: Filesystem
  accessModes:
    - ReadWriteOnce
  persistentVolumeReclaimPolicy: Retain
  storageClassName: local-storage
  local:
    path: /mnt/nvme/orders-01
  nodeAffinity:
    required:
      nodeSelectorTerms:
        - matchExpressions:
            - key: kubernetes.io/hostname
              operator: In
              values:
                - worker-a
```

PV này chỉ có thể được sử dụng trên node `worker-a`. Nếu Pod có PVC bind với PV đó, scheduler phải chọn node tương thích với `nodeAffinity` của PV. Nếu `worker-a` bị lỗi hoặc không còn khả dụng, Pod không thể đơn giản chuyển sang `worker-b` để tiếp tục dùng cùng đường dẫn local. Cần cơ chế sao chép, phục hồi dữ liệu hoặc quy trình thay thế thiết bị để khôi phục dịch vụ.

StorageClass cho local volume thường dùng `WaitForFirstConsumer` để scheduler biết Pod sẽ chạy ở đâu trước khi chọn hoặc bind PV local phù hợp:

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: local-storage
provisioner: kubernetes.io/no-provisioner
volumeBindingMode: WaitForFirstConsumer
```

Provisioner `kubernetes.io/no-provisioner` thể hiện PV local được quản lý tĩnh thay vì tạo tự động qua CSI provisioner. Quản trị viên phải chuẩn bị và khai báo PV tương ứng với thiết bị có thật trên node.

Local PV phù hợp với workload cần IOPS cao và có khả năng xử lý replica hoặc khôi phục dữ liệu ở tầng ứng dụng. Nó không phù hợp nếu kiến trúc giả định rằng mọi Pod có thể tự do di chuyển giữa các node mà vẫn nhìn thấy cùng một volume.

## Volume theo zone và quyết định đặt Pod

Nhiều hệ thống block storage trên cloud tạo volume trong một zone. Volume có thể được attach vào node trong cùng zone nhưng không thể attach trực tiếp sang node thuộc zone khác. PV do CSI provisioner tạo thường mang node affinity hoặc topology metadata phản ánh zone của volume.

Ví dụ, PVC được provision trong `zone-a` có thể được bind với PV chỉ sử dụng được trong `zone-a`. Khi Pod dùng PVC đó được tạo lại, scheduler phải chọn node thuộc zone tương thích. Nếu Deployment có ba replica nhưng tất cả PVC đều đã gắn với volume trong một zone, workload có thể tập trung vào zone đó dù các zone khác còn tài nguyên.

Với workload stateful chạy nhiều replica, cần thiết kế volume và vị trí replica cùng nhau. StatefulSet có thể dùng `volumeClaimTemplates` để tạo PVC riêng cho từng ordinal. Mỗi PVC có thể được cấp phát trong zone phù hợp với Pod tương ứng; sau khi volume được bind, Pod đó bị ràng buộc bởi topology của volume. Việc mở rộng StatefulSet vì vậy có thể tạo volume ở zone khác nếu StorageClass và scheduler cho phép, nhưng một replica đã có volume ở zone cũ thường không tự chuyển volume sang zone mới chỉ vì Pod được thay thế.

Đối với dữ liệu cần chịu lỗi theo zone, hãy kiểm tra khả năng của backend: volume có thể replicate đồng bộ hoặc bất đồng bộ giữa zone không, có hỗ trợ attach cross-zone không, và thời gian khôi phục khi zone mất là bao lâu. Một volume đơn lẻ trong zone không trở thành đa vùng chỉ vì Pod có anti-affinity hoặc topology spread.

## Kết hợp vị trí dữ liệu với affinity và topology spread

Node affinity, pod affinity, pod anti-affinity và topology spread constraints điều khiển vị trí workload theo label và topology của node/Pod. Storage topology bổ sung ràng buộc từ PV hoặc CSI driver. Các cơ chế này có thể kết hợp, nhưng tất cả điều kiện bắt buộc phải thỏa cùng lúc.

Ví dụ, Pod có thể yêu cầu node thuộc pool `database`, trong khi PVC chỉ có PV ở `zone-a`. Nếu node pool `database` không có node trong `zone-a`, Pod không thể được lập lịch. Tương tự, required pod anti-affinity có thể yêu cầu mỗi replica nằm trên một hostname riêng, nhưng volume topology chỉ cho phép một node duy nhất; replica đầu tiên có thể chạy, các replica tiếp theo bị Pending.

Khi dùng topology spread, cần tính cả tập node đủ điều kiện theo storage. Nếu một zone không có volume phù hợp hoặc provisioner không hỗ trợ zone đó, Pod không thể phân bố đều như mong muốn. Có thể cần dùng preferred anti-affinity hoặc `ScheduleAnyway` thay vì ràng buộc cứng, hoặc thiết kế volume per replica để cấp phát theo zone.

## Access mode và ảnh hưởng đến khả năng đặt Pod

Access mode mô tả cách volume có thể được gắn hoặc truy cập theo khả năng của storage plugin. Các mode thường gặp gồm:

| Access mode | Ý nghĩa khái quát |
|---|---|
| `ReadWriteOnce` (RWO) | Volume có thể được mount read-write bởi một node; nhiều Pod trên cùng node vẫn có thể cùng truy cập tùy driver và cách sử dụng |
| `ReadOnlyMany` (ROX) | Volume có thể được mount read-only bởi nhiều node nếu backend hỗ trợ |
| `ReadWriteMany` (RWX) | Volume có thể được mount read-write bởi nhiều node nếu backend hỗ trợ |
| `ReadWriteOncePod` (RWOP) | Volume chỉ được mount bởi một Pod tại một thời điểm; yêu cầu hỗ trợ phù hợp từ CSI driver và phiên bản Kubernetes |

Access mode ảnh hưởng đến việc PVC có thể bind với PV nào và có thể được sử dụng đồng thời ở đâu. Tuy nhiên, RWO không có nghĩa chỉ một Pod được đọc/ghi; nó giới hạn theo node. Access mode cũng không thay thế cơ chế khóa, đồng bộ hoặc nhất quán dữ liệu của ứng dụng. Nếu nhiều replica cần ghi cùng một tập dữ liệu, phải chọn backend hỗ trợ truy cập tương ứng và thiết kế concurrency ở tầng ứng dụng.

## Volume topology và vòng đời StatefulSet

StatefulSet thường phù hợp với workload cần danh tính Pod ổn định và volume riêng cho từng replica. Mỗi Pod có ordinal và có thể có PVC được tạo từ `volumeClaimTemplates`. Ví dụ:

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
          image: registry.example.com/database:15.4
          volumeMounts:
            - name: data
              mountPath: /var/lib/database
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes: ["ReadWriteOnce"]
        storageClassName: fast-zonal
        resources:
          requests:
            storage: 50Gi
```

Với StorageClass dùng `WaitForFirstConsumer`, mỗi PVC có thể được cấp phát khi Pod tương ứng được lập lịch. Điều này giúp volume được tạo trong topology phù hợp với node đã chọn. Khi Pod `database-1` bị thay thế, StatefulSet tạo lại Pod cùng ordinal và dùng lại PVC đã gắn với ordinal đó. Pod mới phải chạy ở vị trí tương thích với volume cũ.

Không nên hiểu StatefulSet là cơ chế tự sao chép dữ liệu giữa các replica. StatefulSet quản lý danh tính và vòng đời Pod/PVC; tính nhất quán, replication và failover dữ liệu thuộc về database hoặc hệ thống lưu trữ. Khi một zone mất, volume trong zone đó có thể không truy cập được dù StatefulSet vẫn cố tạo lại Pod.

## Ảnh hưởng của topology đến hiệu năng và độ sẵn sàng

Đặt workload gần dữ liệu có thể mang lại lợi ích hiệu năng, nhưng mỗi lựa chọn có đánh đổi:

| Kiểu lưu trữ | Lợi ích về locality | Hạn chế cần tính đến |
|---|---|---|
| Local SSD/NVMe | Độ trễ thấp, thông lượng cao, tránh một phần lưu lượng storage qua mạng | Gắn với node; node lỗi có thể làm dữ liệu không truy cập được; cần replication/backup riêng |
| Block volume theo zone | Hiệu năng ổn định và attach vào nhiều node trong cùng miền zone theo khả năng driver | Pod bị giới hạn ở zone của volume; failover liên zone có thể cần snapshot/replication hoặc thao tác riêng |
| Network file storage đa node | Có thể mount từ nhiều node và hỗ trợ RWX tùy backend | Độ trễ phụ thuộc mạng và dịch vụ lưu trữ; cần kiểm tra throughput, IOPS và semantics chia sẻ |
| Storage đa vùng do nhà cung cấp quản lý | Có thể tăng khả năng phục hồi và giảm ràng buộc zone | Chi phí, độ trễ, chính sách nhất quán và giới hạn attach phụ thuộc dịch vụ |

Nếu ưu tiên hiệu năng, có thể chọn local volume hoặc volume cùng zone với workload. Nếu ưu tiên khả năng phục hồi khi node lỗi, network storage có thể giúp Pod chạy trên node khác mà không cần sao chép dữ liệu ở tầng ứng dụng. Nếu cần chịu lỗi cả zone, phải dùng backend và kiến trúc replication hỗ trợ đa zone. Không có một lựa chọn duy nhất tối ưu cho mọi workload.

## Những nguyên nhân thường khiến Pod Pending do storage

Khi Pod tham chiếu PVC mà không thể lập lịch, cần phân biệt lỗi bind, topology, attach và mount:

| Dấu hiệu hoặc sự kiện | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| PVC `Pending` | Không có PV phù hợp, StorageClass sai hoặc provisioner không hoạt động | PVC events, StorageClass, provisioner và yêu cầu capacity/access mode |
| `volume node affinity conflict` | PV chỉ dùng được ở node/zone khác với node ứng viên | `spec.nodeAffinity` của PV, label node và zone |
| Không có node phù hợp | Storage topology xung đột với node affinity, taints, tài nguyên hoặc topology spread | Pod events, node labels, Pod spec và PV topology |
| Provisioning timeout hoặc thất bại | CSI controller, quyền cloud API, quota hoặc tham số StorageClass sai | PVC events, CSI controller logs, quota và tham số driver |
| Attach volume thất bại | Volume đang attach ở node khác, giới hạn attach hoặc lỗi backend | VolumeAttachment, CSI controller và trạng thái volume của nhà cung cấp |
| Mount thất bại | CSI node plugin, filesystem, quyền hoặc thiết bị chưa sẵn sàng | Pod events, kubelet/CSI node logs và filesystem |

Các lệnh cơ bản để điều tra:

```bash
# Xem Pod, PVC và PV
kubectl get pods -n production -o wide
kubectl get pvc -n production
kubectl get pv

# Đọc sự kiện chi tiết của Pod và PVC
kubectl describe pod orders-worker -n production
kubectl describe pvc orders-data -n production

# Kiểm tra StorageClass và topology của PV
kubectl get storageclass fast-zonal -o yaml
kubectl get pv <pv-name> -o yaml

# Kiểm tra nhãn topology trên node
kubectl get nodes -L kubernetes.io/hostname,topology.kubernetes.io/zone

# Xem các VolumeAttachment nếu driver dùng attach
kubectl get volumeattachment
```

Khi thấy `volume node affinity conflict`, không nên chỉ tăng số replica hoặc xóa Pod. Trước tiên cần xác định PV bị ràng buộc vào node/zone nào, Pod đang bị giới hạn bởi điều kiện gì và backend có hỗ trợ di chuyển hoặc attach volume ở topology khác không. Xóa PVC/PV hoặc tạo volume mới có thể làm mất dữ liệu nếu reclaim policy và quy trình backup chưa được kiểm tra.

## Các lưu ý vận hành quan trọng

- **Không nhầm vị trí volume với nơi Pod đang chạy:** volume có thể ở một zone hoặc node cụ thể, còn Pod được scheduler chọn theo tập điều kiện tổng hợp. Hai vị trí phải tương thích theo khả năng của driver.
- **`WaitForFirstConsumer` không tự mở rộng hạ tầng:** chế độ này giúp phối hợp cấp phát với vị trí Pod, nhưng không tạo node mới hoặc giải quyết thiếu CPU/bộ nhớ.
- **`allowedTopologies` là giới hạn cấp phát:** chỉ liệt kê các miền mà provisioner được phép tạo volume; cần đồng bộ với topology node và yêu cầu phục hồi.
- **Local volume cần kế hoạch cho node failure:** scheduler không thể làm dữ liệu local tự xuất hiện trên node khác.
- **Access mode không định nghĩa tính nhất quán ứng dụng:** backend hỗ trợ RWX không tự giải quyết race condition hoặc khóa dữ liệu.
- **Reclaim policy không phải chính sách backup:** `Delete` có thể xóa volume khi PV được giải phóng tùy provisioner; `Retain` giữ tài nguyên để xử lý thủ công. Cả hai đều cần quy trình backup/restore độc lập.
- **Không dùng `nodeName` để ép Pod vào node khi cần WaitForFirstConsumer:** `nodeName` bỏ qua scheduler, do đó có thể bỏ qua bước volume binding theo node. Dùng `nodeSelector` hoặc node affinity để scheduler xét Pod và volume cùng nhau.
- **Kiểm tra khả năng của CSI driver:** topology keys, multi-attach, volume expansion, snapshots và access modes phụ thuộc driver cùng backend thực tế.

## Quy trình thiết kế vị trí dữ liệu

Khi chọn storage cho workload, nên xác định theo thứ tự:

1. **Đặc tính dữ liệu:** dung lượng, tốc độ đọc/ghi, IOPS, throughput, độ trễ và mức tăng trưởng.
2. **Mô hình truy cập:** một Pod, nhiều Pod cùng node hay nhiều node; filesystem hay block; chỉ đọc hay đọc/ghi.
3. **Phạm vi lỗi cần chịu được:** lỗi container, node, rack, zone hay region; dữ liệu được replicate ở lớp nào.
4. **Topology volume:** local, zonal, regional hoặc network storage; driver công bố topology keys nào.
5. **Thời điểm binding:** chọn `WaitForFirstConsumer` khi vị trí Pod ảnh hưởng đến nơi volume cần được cấp phát; dùng `Immediate` khi topology không phụ thuộc consumer hoặc đã có chủ đích rõ ràng.
6. **Ràng buộc scheduling:** kết hợp node affinity, taints/tolerations, topology spread và volume node affinity sao cho còn đủ node dự phòng.
7. **Phục hồi và vận hành:** kiểm tra backup, snapshot, reclaim policy, attach/detach, khả năng mở rộng volume và quy trình khôi phục khi node/zone lỗi.

Với workload cần hiệu năng cao nhưng chấp nhận quản lý replication ở tầng ứng dụng, local PV có thể phù hợp. Với workload cần di chuyển giữa node trong một zone, volume block theo zone có thể phù hợp. Với ứng dụng cần nhiều replica cùng truy cập file, network storage hỗ trợ RWX có thể là lựa chọn tốt hơn. Với dữ liệu quan trọng cần chịu lỗi zone, phải xác minh backend hỗ trợ replication hoặc cơ chế phục hồi liên zone thay vì chỉ dựa vào scheduler.

Vị trí dữ liệu là một phần của bài toán scheduling vì volume đặt ra giới hạn thực tế về nơi Pod có thể chạy. Khi phối hợp đúng PV/PVC, StorageClass, CSI topology và các ràng buộc node, Kubernetes có thể đặt workload vào vị trí vừa sử dụng được dữ liệu vừa đáp ứng yêu cầu tài nguyên. Thiết kế tốt cần tính cả hiệu năng truy cập lẫn đường phục hồi khi node hoặc miền topology gặp sự cố.
