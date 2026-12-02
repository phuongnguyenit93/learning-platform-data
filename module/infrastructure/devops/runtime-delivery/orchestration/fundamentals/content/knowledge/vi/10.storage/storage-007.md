# Quản lý gắn, tháo và chuyển volume khi workload đổi nút

## Vì sao volume cần một vòng đời riêng?

Pod có thể bị thay thế khi rollout, tự phục hồi, scale hoặc khi node cần bảo trì. Pod mới có thể được lập lịch trên một node khác. Nếu workload sử dụng dữ liệu bền vững, Kubernetes phải phối hợp để volume được tháo khỏi node cũ và gắn vào node mới trước khi container sử dụng nó.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, lưu trữ là một phần của vòng đời workload. Người vận hành cần hiểu quan hệ giữa PersistentVolumeClaim (PVC), PersistentVolume (PV), scheduler, CSI driver, kubelet và container runtime. Các thành phần này phối hợp để dữ liệu tồn tại qua vòng đời Pod, đồng thời hạn chế việc một volume bị nhiều node sử dụng đồng thời ngoài khả năng của storage backend.

Ba thao tác thường bị nhầm lẫn:

- **Attach:** gắn thiết bị hoặc volume vào node ở lớp hạ tầng lưu trữ. Với một số CSI driver, thao tác này được thực hiện qua controller.
- **Mount:** đưa filesystem hoặc thiết bị vào một đường dẫn trên node và sau đó vào đường dẫn mà container nhìn thấy.
- **Detach:** tháo volume khỏi node sau khi các Pod đã ngừng sử dụng và thao tác unmount hoàn tất.

Không phải mọi loại storage đều có bước attach riêng. Một volume block thường cần attach trước khi mount; một hệ thống file mạng có thể chỉ cần mount từ node. Chi tiết phụ thuộc loại volume và CSI driver.

## 1. Phân biệt PVC, PV và volume trong Pod

Kubernetes tách yêu cầu lưu trữ của ứng dụng khỏi tài nguyên lưu trữ thực tế:

| Đối tượng | Vai trò |
|---|---|
| PersistentVolume (PV) | Đại diện cho một tài nguyên lưu trữ có vòng đời độc lập với Pod |
| PersistentVolumeClaim (PVC) | Yêu cầu dung lượng, access mode và có thể cả StorageClass của workload |
| StorageClass | Mô tả cách provision volume động, provisioner và một số tham số lưu trữ |
| Pod volume | Tham chiếu PVC hoặc một loại volume khác trong Pod specification |
| volumeMount | Gắn volume vào đường dẫn bên trong container |

PVC được tạo trong một namespace và có thể được Pod cùng namespace tham chiếu. Khi PVC được bind với PV, quan hệ claim-volume được ghi nhận trong API. Pod dùng PVC đó không trực tiếp chọn thiết bị lưu trữ bên dưới; nó khai báo tên claim và đường dẫn mount.

Ví dụ:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: app-data
  namespace: demo
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: fast-block
  resources:
    requests:
      storage: 20Gi
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: app
  namespace: demo
spec:
  replicas: 1
  selector:
    matchLabels:
      app: app
  template:
    metadata:
      labels:
        app: app
    spec:
      containers:
        - name: app
          image: example/app:v1
          volumeMounts:
            - name: data
              mountPath: /var/lib/app
      volumes:
        - name: data
          persistentVolumeClaim:
            claimName: app-data
~~~

PVC yêu cầu 20 Gi từ StorageClass fast-block. Khi claim được bind, Pod tham chiếu claim và nhìn thấy nội dung volume tại /var/lib/app. Nếu Pod bị thay thế, PVC và PV vẫn tồn tại theo chính sách lưu trữ; Pod mới có thể sử dụng lại claim sau khi volume được chuẩn bị trên node đích.

Trường volumeMounts.mountPath là đường dẫn trong container. Đường dẫn này khác với vị trí thiết bị hoặc filesystem được mount trên host node. Kubelet và CSI driver quản lý các đường dẫn trên node; ứng dụng chỉ cần truy cập đường dẫn trong container.

## 2. Access mode quyết định cách volume có thể được sử dụng

Access mode mô tả khả năng truy cập mà PV hỗ trợ và PVC yêu cầu. Cần phân biệt khả năng mount với việc ứng dụng có thể ghi an toàn đồng thời hay không.

| Access mode | Ý nghĩa tổng quát |
|---|---|
| ReadWriteOnce (RWO) | Volume có thể được mount read-write bởi một node tại một thời điểm |
| ReadOnlyMany (ROX) | Volume có thể được mount read-only bởi nhiều node |
| ReadWriteMany (RWX) | Volume có thể được mount read-write bởi nhiều node |
| ReadWriteOncePod (RWOP) | Volume được mount read-write bởi một Pod duy nhất trong cluster |

RWO thường bị hiểu nhầm là chỉ một Pod được sử dụng. Thực tế, RWO giới hạn ở một node; nhiều Pod trên cùng node có thể cùng sử dụng volume nếu driver và filesystem cho phép. RWOP là access mode chặt hơn, giới hạn một Pod và yêu cầu hỗ trợ từ CSI driver cùng phiên bản Kubernetes phù hợp.

Không phải storage backend nào cũng hỗ trợ mọi access mode. Ví dụ, một volume block gắn vào một node thường hỗ trợ RWO; một hệ thống file phân tán hoặc NFS có thể hỗ trợ RWX. Cần xác minh khả năng thực tế của CSI driver và storage backend.

Access mode được dùng để đối chiếu khả năng của PV/PVC và các ràng buộc mount; nó không phải một khóa phân tán hay ACL áp dụng đồng nhất cho mọi backend. Nếu nhiều Pod ghi cùng một dữ liệu, ứng dụng vẫn cần khóa, transaction hoặc cơ chế phối hợp phù hợp. RWX cho phép nhiều node mount volume, nhưng không tự giải quyết xung đột ghi ở tầng ứng dụng. RWOP chỉ áp dụng cho CSI volume và cần driver cùng phiên bản Kubernetes hỗ trợ.

## 3. Topology lưu trữ ảnh hưởng đến việc chọn node

Một volume có thể chỉ tồn tại hoặc chỉ gắn được ở một vùng, một zone hoặc một tập node. Scheduler phải xét ràng buộc này cùng với requests CPU/bộ nhớ, node affinity, taints và các điều kiện placement khác.

Một số thông tin topology có thể xuất hiện trong:

- **PV nodeAffinity:** giới hạn node có thể truy cập PV, thường gặp với local PV hoặc volume gắn với zone cụ thể.
- **StorageClass allowedTopologies:** giới hạn topology mà provisioner được phép tạo volume.
- **CSINode:** công bố thông tin về CSI driver trên node và một số giới hạn liên quan.
- **Node labels:** nhãn region, zone hoặc topology do cluster cung cấp.

Ví dụ PV gắn với một zone:

~~~yaml
apiVersion: v1
kind: PersistentVolume
metadata:
  name: data-volume
spec:
  capacity:
    storage: 20Gi
  accessModes:
    - ReadWriteOnce
  persistentVolumeReclaimPolicy: Retain
  storageClassName: fast-block
  csi:
    driver: example.csi.storage.io
    volumeHandle: volume-12345
  nodeAffinity:
    required:
      nodeSelectorTerms:
        - matchExpressions:
            - key: topology.kubernetes.io/zone
              operator: In
              values:
                - zone-a
~~~

Tên CSI driver và volumeHandle trong ví dụ chỉ minh họa. Khi PV có nodeAffinity tới zone-a, Pod dùng claim bind với PV đó chỉ có thể được lập lịch lên node phù hợp với topology. Nếu mọi node trong zone-a đều không sẵn sàng, Pod có thể Pending dù các zone khác còn tài nguyên.

### Immediate và WaitForFirstConsumer

StorageClass có trường volumeBindingMode quyết định thời điểm bind hoặc provision volume:

- **Immediate:** volume được bind hoặc provision ngay khi PVC được tạo. Với storage có topology, volume có thể được tạo ở một zone trước khi scheduler biết Pod sẽ chạy ở đâu.
- **WaitForFirstConsumer:** trì hoãn bind/provision cho tới khi có Pod sử dụng claim. Scheduler có thể phối hợp yêu cầu của Pod với topology của storage để chọn vị trí phù hợp.

Ví dụ:

~~~yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: fast-block
provisioner: example.csi.storage.io
volumeBindingMode: WaitForFirstConsumer
allowVolumeExpansion: true
parameters:
  type: premium
~~~

Provisioner và parameters phải thay bằng cấu hình của CSI driver trong môi trường. WaitForFirstConsumer đặc biệt hữu ích với volume có ràng buộc zone hoặc local storage. Nó không làm volume di chuyển tự do giữa các zone; nó giúp chọn topology ngay từ lúc tạo/bind.

## 4. CSI và các thành phần tham gia attach/mount

Container Storage Interface (CSI) là chuẩn giao tiếp để Kubernetes và các thành phần lưu trữ tích hợp với driver. Một CSI deployment thường có controller-side components và node-side components.

| Thành phần | Trách nhiệm |
|---|---|
| Attach/detach controller trong Kubernetes | Theo dõi Pod và volume cần gắn trên node; tạo hoặc xóa yêu cầu attach tương ứng |
| external-attacher | Theo dõi VolumeAttachment và gọi CSI controller RPC để attach/detach volume |
| CSI controller plugin | Thực hiện thao tác storage ở lớp control plane, ví dụ ControllerPublishVolume và ControllerUnpublishVolume |
| kubelet | Quản lý vòng đời Pod và mount volume trên node |
| CSI node plugin | Thực hiện thao tác node-side như NodeStageVolume, NodePublishVolume, NodeUnpublishVolume và NodeUnstageVolume |
| Storage backend | Cung cấp thiết bị hoặc filesystem thực tế và lưu dữ liệu bền vững |

Không phải mọi CSI driver đều cần controller attach. Trường attachRequired của CSIDriver cho biết volume có cần quy trình attach/detach hay không. Với driver không yêu cầu attach, kubelet có thể thực hiện quy trình mount node-side mà không cần VolumeAttachment cho thao tác đó.

### VolumeAttachment

Với volume cần attach, Kubernetes sử dụng đối tượng VolumeAttachment để biểu diễn yêu cầu gắn một volume vào một node. Đối tượng này thường được tạo bởi attach/detach controller và được external-attacher xử lý. Trạng thái attached cho biết thao tác attach đã được driver xác nhận.

Có thể xem:

~~~bash
kubectl get csidrivers
kubectl get csinodes
kubectl get volumeattachments
kubectl describe volumeattachment <volume-attachment-name>
~~~

VolumeAttachment là đối tượng cấp cluster, không nằm trong namespace. Nó hữu ích khi chẩn đoán lỗi attach, nhưng không nên xóa thủ công chỉ để làm Pod chạy tiếp. Xóa object khỏi API không tự bảo đảm storage backend đã tháo volume an toàn.

## 5. Quy trình từ PVC tới filesystem trong container

Với một CSI driver hỗ trợ attach và staging, quá trình chuẩn bị volume thường gồm các bước sau:

1. **PVC được bind:** claim được liên kết với PV hoặc provisioner tạo volume động.
2. **Pod được lập lịch:** scheduler chọn node đáp ứng tài nguyên, affinity và topology của volume.
3. **Attach:** attach/detach controller tạo VolumeAttachment; external-attacher gọi ControllerPublishVolume của CSI driver để gắn volume vào node.
4. **Stage:** kubelet gọi node plugin NodeStageVolume nếu driver hỗ trợ staging, thường để chuẩn bị thiết bị hoặc filesystem tại một đường dẫn chung trên node.
5. **Publish:** kubelet gọi NodePublishVolume để đưa volume vào đường dẫn cụ thể mà Pod sử dụng.
6. **Container mount:** container runtime thiết lập mount để ứng dụng nhìn thấy volume tại volumeMount.mountPath.

~~~mermaid
flowchart TD
    PVC[PVC được bind với PV] --> S[Scheduler chọn node theo Pod và volume topology]
    S --> VA[VolumeAttachment nếu driver cần attach]
    VA --> CA[CSI ControllerPublishVolume]
    CA --> ST[NodeStageVolume nếu driver hỗ trợ]
    ST --> PU[NodePublishVolume]
    PU --> M[Volume xuất hiện trong container]
    M --> APP[Ứng dụng đọc và ghi dữ liệu]
~~~

Các bước cụ thể phụ thuộc CSI driver. Một số driver không có bước staging hoặc không yêu cầu attach; một số backend dùng filesystem mạng và chỉ cần mount. Kubernetes và CSI driver tự điều phối các RPC này, người vận hành thường quan sát thông qua Pod events, VolumeAttachment và log của CSI components.

## 6. Điều gì xảy ra khi workload chuyển sang node khác?

Giả sử Pod dùng PVC trên node A. Pod bị thay thế và Pod mới cần chạy trên node B. Nếu volume hỗ trợ attach lại giữa hai node, quy trình tổng quát là:

1. Pod cũ được đánh dấu kết thúc.
2. Scheduler có thể chọn node B cho Pod mới dựa trên tài nguyên, access mode và topology của PV trong khi node A đang dọn dẹp volume.
3. Kubelet trên node A dừng container và tháo volume khỏi mount path của Pod.
4. Nếu driver dùng staging, kubelet tháo volume khỏi staging path trên node A.
5. Attach/detach controller cùng external-attacher hoàn tất detach khỏi node A.
6. Sau khi volume được giải phóng, volume được attach vào node B nếu driver yêu cầu.
7. Kubelet và CSI node plugin trên node B stage/publish volume.
8. Container của Pod mới bắt đầu sử dụng dữ liệu tại mount path.

~~~mermaid
sequenceDiagram
    participant A as Node A / Kubelet
    participant C as CSI Controller
    participant B as Node B / Kubelet
    participant V as Storage Backend
    A->>A: Dừng Pod cũ và NodeUnpublish
    A->>A: NodeUnstage nếu driver hỗ trợ
    A->>C: Yêu cầu detach khỏi node A
    C->>V: ControllerUnpublishVolume
    V-->>C: Xác nhận đã detach
    C-->>B: Volume có thể attach vào node B
    B->>C: Yêu cầu attach volume
    C->>V: ControllerPublishVolume
    V-->>C: Xác nhận đã attach
    B->>B: NodeStage và NodePublish
    B->>B: Container sử dụng volume
~~~

Việc chuyển node không có nghĩa dữ liệu được sao chép từ node A sang node B. Nếu backend hỗ trợ attach lại, cùng một volume bền vững được gắn lần lượt vào node mới. Nếu dùng local PV gắn với ổ đĩa vật lý của một node, volume không thể tự chuyển sang node khác; scheduler phải giữ Pod ở node phù hợp hoặc workload cần cơ chế sao chép dữ liệu riêng.

Các thao tác unmount, detach và attach có thể mất thời gian và diễn ra bất đồng bộ với việc lập lịch. Pod mới có thể đã được gán node B nhưng vẫn ở Pending hoặc ContainerCreating trong lúc volume còn gắn với node A; thao tác attach sẽ chờ hoặc được thử lại theo cơ chế của controller/driver. Đây là trạng thái chuyển tiếp cần quan sát, không nhất thiết là lỗi dữ liệu.

## 7. Unmount, unstage và detach khi Pod dừng

Khi Pod ngừng sử dụng volume, node-side teardown thường diễn ra theo thứ tự ngược với publish:

- **NodeUnpublishVolume:** tháo volume khỏi đường dẫn riêng của Pod.
- **NodeUnstageVolume:** tháo volume khỏi staging path trên node nếu driver có dùng staging.
- **ControllerUnpublishVolume:** detach volume khỏi node ở lớp storage controller nếu driver yêu cầu.

Kubelet cần hoàn tất unmount trước khi volume được detach khỏi node. Nếu node mất kết nối đột ngột, kubelet có thể không gửi được xác nhận teardown. Controller hoặc storage backend có thể vẫn thấy volume đang gắn vào node cũ.

Với một volume block RWO, backend thường không cho phép attach read-write đồng thời vào node khác khi attachment cũ chưa được giải phóng. Khi đó Pod mới có thể nhận event Multi-Attach error hoặc ở trạng thái ContainerCreating/Pending trong lúc hệ thống chờ detach.

### Tại sao không nên force detach ngay?

Nếu node cũ chỉ tạm thời mất kết nối nhưng vẫn đang chạy, volume có thể vẫn được mount và ứng dụng cũ có thể tiếp tục ghi dữ liệu. Ép detach rồi attach cùng volume vào node mới có thể tạo hai writer hoặc làm filesystem bị hỏng.

Trước khi force detach, cần xác minh node cũ đã được fencing: ví dụ đã tắt máy qua hạ tầng, xác nhận instance không còn ghi I/O hoặc áp dụng cơ chế fencing chính thức của storage platform. Sau đó làm theo quy trình recovery của CSI driver và nhà cung cấp lưu trữ. Xóa VolumeAttachment bằng tay không thay thế fencing và không phải cách sửa Multi-Attach an toàn.

## 8. Access mode và hành vi khi đổi node

Access mode ảnh hưởng trực tiếp khả năng volume được dùng bởi Pod trên node mới:

| Tình huống | Điều cần lưu ý |
|---|---|
| RWO: Pod chuyển từ node A sang node B | Cần tháo khỏi node A trước khi attach read-write vào node B nếu backend chỉ hỗ trợ một node |
| RWO: nhiều Pod cùng node | Có thể được phép vì RWO giới hạn theo node, nhưng ứng dụng và filesystem vẫn phải hỗ trợ chia sẻ |
| RWOP: Pod cũ kết thúc, Pod mới dùng claim | Chỉ Pod mới được sử dụng sau khi quyền dùng volume của Pod cũ được giải phóng |
| RWX: Pod trên nhiều node | Backend phải hỗ trợ mount read-write đa node và semantics chia sẻ phù hợp |
| ROX: nhiều node đọc | Các node có thể mount read-only nếu driver/backend hỗ trợ |
| Local PV | Pod bị ràng buộc vào node chứa dữ liệu; không có detach/attach để chuyển sang node khác |

Không nên suy ra từ access mode rằng volume chắc chắn có thể chuyển đổi tức thời. Backend, CSI driver, trạng thái node cũ, topology và giới hạn attach đều có thể ảnh hưởng.

## 9. StatefulSet và vòng đời volume của từng replica

StatefulSet thường dùng volumeClaimTemplates để tạo một PVC riêng cho từng ordinal. Ví dụ, replica database-0 có claim riêng, database-1 có claim khác. Khi Pod được tạo lại với cùng ordinal, StatefulSet có thể dùng lại claim tương ứng, giữ dữ liệu bền vững qua vòng đời Pod.

~~~yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: database
  namespace: data
spec:
  serviceName: database
  replicas: 2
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
          image: example/database:v1
          volumeMounts:
            - name: data
              mountPath: /var/lib/database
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
~~~

Ví dụ giả định headless Service tên database đã được tạo trong namespace data. StatefulSet cung cấp danh tính ổn định và claim gắn với ordinal, nhưng không tự sao chép dữ liệu giữa các replica. Nếu Pod database-0 chuyển node, claim của database-0 vẫn là claim đó; volume cần được detach/attach hoặc mount lại theo khả năng của backend. Nếu node topology không phù hợp, Pod có thể Pending.

Với Deployment stateless, nhiều replica thường không cần chia sẻ cùng PVC. Nếu nhiều replica cùng tham chiếu một claim RWO nhưng bị scheduler đặt lên các node khác nhau, có thể phát sinh Multi-Attach. Với dữ liệu riêng từng replica, StatefulSet và volumeClaimTemplates thường phù hợp hơn. Với dữ liệu chia sẻ đa node, cần backend hỗ trợ RWX và ứng dụng quản lý truy cập đồng thời.

## 10. Các giới hạn ảnh hưởng đến attach/detach

Ngay cả khi Pod và PV hợp lệ, thao tác gắn volume vẫn có thể bị trì hoãn bởi:

- **Attach limit của node:** cloud provider hoặc CSI driver giới hạn số volume có thể gắn vào một node.
- **Topology:** volume chỉ hỗ trợ một số zone hoặc node nhất định.
- **Volume còn gắn ở node cũ:** kubelet chưa unmount hoặc controller chưa hoàn tất detach.
- **CSI controller hoặc node plugin lỗi:** sidecar hoặc plugin không hoạt động, RPC timeout hoặc credentials sai.
- **Storage backend bận:** thao tác attach/detach chậm do API nhà cung cấp hoặc hệ thống lưu trữ.
- **PVC/PV chưa bind:** claim chưa được cấp volume hoặc StorageClass/provisioner gặp lỗi.
- **Filesystem hoặc thiết bị lỗi:** node không thể mount, filesystem cần kiểm tra hoặc thiết bị không xuất hiện.

Pod có thể hiển thị ContainerCreating trong lúc volume mount chưa hoàn tất. Events của Pod thường nêu lỗi cụ thể như attach volume failed, mount failed, Multi-Attach hoặc timeout. Không nên chỉ dựa vào trạng thái Pod; hãy kiểm tra cả PVC, PV, VolumeAttachment và CSI plugin.

## 11. Chẩn đoán vòng đời volume

Bắt đầu bằng việc xác định claim, volume, Pod cũ và Pod mới:

~~~bash
# Xem Pod và node đang chạy
kubectl get pods -n <namespace> -o wide

# Xem PVC và trạng thái bind
kubectl get pvc -n <namespace>
kubectl describe pvc <claim-name> -n <namespace>

# Xem PV, reclaim policy và node affinity
kubectl get pv
kubectl describe pv <pv-name>

# Xem yêu cầu attach ở cấp cluster
kubectl get volumeattachments
kubectl describe volumeattachment <volume-attachment-name>

# Xem CSI driver và thông tin node
kubectl get csidrivers
kubectl get csinodes

# Xem events của Pod
kubectl describe pod <pod-name> -n <namespace>
kubectl get events -n <namespace> --sort-by=.lastTimestamp

# Xem các Pod CSI trên cluster
kubectl get pods -A -o wide
~~~

Các dấu hiệu phổ biến:

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| PVC Pending | Chưa có PV phù hợp hoặc provisioner không hoạt động | StorageClass, provisioner, quota, topology và PVC events |
| Pod Pending với thông báo volume node affinity conflict | Node được chọn không nằm trong topology của PV | PV nodeAffinity, node labels, zone và scheduling constraints |
| Multi-Attach error | Volume RWO vẫn gắn vào node khác | Pod cũ, VolumeAttachment, trạng thái node cũ và backend attachment |
| FailedAttachVolume | ControllerPublishVolume hoặc thao tác attach của provider thất bại | VolumeAttachment events, external-attacher logs và trạng thái backend |
| FailedMount | NodeStage/NodePublish hoặc mount filesystem thất bại | CSI node plugin, kubelet events, device path, filesystem và mount options |
| Pod ContainerCreating kéo dài | Attach/mount chưa hoàn tất hoặc CSI node plugin lỗi | Pod events, VolumeAttachment, CSI controller/node pods |
| Detach không hoàn tất | Node cũ không phản hồi hoặc unmount còn tồn tại | Node condition, kubelet logs, backend attachment và quy trình fencing |
| Volume gắn được nhưng dữ liệu không như mong đợi | Nhầm PVC, filesystem hoặc ứng dụng chưa flush dữ liệu | Claim-to-PV binding, volumeHandle, mount path và log ứng dụng |

Khi điều tra, cần phân biệt lỗi control plane (VolumeAttachment/CSI controller), lỗi node-side (kubelet/CSI node plugin) và lỗi backend. Một lỗi attach không nhất thiết là lỗi filesystem; một lỗi mount không nhất thiết là lỗi scheduling.

## 12. Thực hành chuyển Pod dùng RWO volume sang node khác

Một bài thực hành an toàn có thể dùng workload thử nghiệm và volume không chứa dữ liệu quan trọng:

1. Tạo PVC với StorageClass và access mode phù hợp.
2. Tạo Pod hoặc Deployment một replica dùng claim đó.
3. Quan sát Pod được gán node nào và volume được mount vào container.
4. Kiểm tra PV, PVC và VolumeAttachment nếu driver yêu cầu attach.
5. Xóa Pod thử nghiệm theo cách graceful hoặc thực hiện một rollout có kiểm soát.
6. Quan sát Pod cũ kết thúc, endpoint mount được tháo và attachment cũ được giải phóng.
7. Để controller tạo Pod mới; kiểm tra scheduler chọn node phù hợp và volume được attach/mount lại.
8. Đọc lại dữ liệu kiểm thử để xác nhận dữ liệu bền vững qua việc thay Pod.

Không nên cố tình tắt node hoặc xóa VolumeAttachment trong môi trường production chỉ để tái hiện Multi-Attach. Muốn thử tình huống node mất kết nối, hãy dùng cluster lab, dữ liệu có thể bỏ và quy trình recovery đã được phê duyệt.

## 13. Các nguyên tắc an toàn khi vận hành

- **Không nhầm Pod replacement với data migration.** Pod mới dùng lại volume bền vững nếu backend hỗ trợ; dữ liệu không tự được sao chép sang một volume mới.
- **Không force detach khi node cũ còn có thể ghi.** Xác minh fencing trước khi buộc tháo volume single-writer.
- **Không xóa VolumeAttachment để che lỗi.** Trước hết phải xác nhận trạng thái thật ở storage backend và CSI controller.
- **Chọn access mode theo cách ứng dụng sử dụng dữ liệu.** RWO, RWX và RWOP có ý nghĩa khác nhau; backend phải hỗ trợ mode yêu cầu.
- **Tính topology ngay từ đầu.** Storage zone, local PV, node affinity và StorageClass có thể giới hạn vị trí Pod.
- **Theo dõi attach limit.** Một node có thể còn CPU và bộ nhớ nhưng không còn slot để gắn thêm volume.
- **Kiểm thử quy trình khôi phục.** Cần biết thời gian detach/attach, cách xử lý node mất kết nối và mức độ nhất quán dữ liệu của backend.
- **Bảo vệ dữ liệu bằng backup và replication.** PV giữ dữ liệu qua vòng đời Pod nhưng không thay thế backup, snapshot hoặc replication ở tầng ứng dụng.

## 14. Tự kiểm tra mức độ hiểu

1. Attach và mount khác nhau thế nào? **Attach gắn volume vào node ở lớp storage; mount đưa filesystem/thiết bị vào đường dẫn trên node và container.**
2. Pod bị thay từ node A sang node B có làm dữ liệu tự sao chép không? **Không. Nếu backend hỗ trợ, cùng volume được detach khỏi A rồi attach/mount vào B.**
3. RWO có nghĩa chỉ một Pod được dùng volume không? **Không. RWO giới hạn một node tại một thời điểm; nhiều Pod cùng node có thể sử dụng nếu driver và ứng dụng hỗ trợ.**
4. Vì sao Pod mới có thể gặp Multi-Attach sau khi Pod cũ bị xóa? **Attachment cũ chưa được giải phóng hoặc node cũ chưa unmount; backend chưa cho phép attach read-write vào node mới.**
5. WaitForFirstConsumer giải quyết vấn đề gì? **Nó trì hoãn bind/provision để scheduler phối hợp chọn topology của volume với node chạy Pod.**
6. Local PV có thể tự chuyển sang node khác không? **Không. Local PV gắn với node chứa dữ liệu; cần giữ Pod ở node đó hoặc dùng cơ chế sao chép dữ liệu khác.**
7. Khi nào force detach là nguy hiểm? **Khi node cũ vẫn có thể truy cập volume và ghi dữ liệu; cần fencing trước để tránh hai writer và hỏng filesystem.**

Vòng đời volume là sự phối hợp giữa claim, PV, scheduler, CSI controller, kubelet và storage backend. Khi workload đổi node, Kubernetes cần tháo mount khỏi Pod cũ, giải phóng attachment nếu có, rồi gắn và mount volume trên node mới phù hợp. Topology và access mode quyết định nơi volume có thể chạy; CSI driver hiện thực thao tác attach/mount; ứng dụng vẫn phải bảo vệ tính nhất quán dữ liệu. Chẩn đoán đúng từng lớp và xác minh node cũ đã ngừng ghi trước khi force detach là điều kiện quan trọng để giữ an toàn dữ liệu.
