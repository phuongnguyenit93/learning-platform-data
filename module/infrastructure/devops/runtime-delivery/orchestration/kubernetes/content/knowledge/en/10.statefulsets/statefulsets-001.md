# Danh tính ổn định và trường hợp ứng dụng cần StatefulSet

> **Chương:** StatefulSet  
> **Mô-đun:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`
>
> Kubernetes điều phối Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC và autoscaling bằng cách liên tục đưa **trạng thái thực tế** về **trạng thái mong muốn**. Với nhiều web API, Pod có thể thay thế nhau; nhưng một số ứng dụng cần biết chính xác replica nào là replica số 0, số 1, hoặc cần mỗi replica gắn với một vùng dữ liệu riêng. **StatefulSet** là controller hỗ trợ kiểu workload đó bằng **danh tính ổn định**, **network identity có thể dự đoán** và **storage gắn với từng replica**.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao **StatefulSet** tồn tại và phân biệt nó với Deployment, ReplicaSet và Job.
2. Nhận diện ba đặc điểm trọng tâm: **tên Pod có ordinal**, **danh tính mạng ổn định về mặt tên**, **volume/PVC gắn với replica**.
3. Nêu chính xác **cái gì ổn định và cái gì không**: Pod name/ordinal và PVC có thể được tái sử dụng; **Pod UID, container ID, Pod IP và node không được bảo đảm giữ nguyên**.
4. Mô tả vai trò của **`spec.serviceName`**, **headless Service**, EndpointSlice và DNS trong việc tìm từng replica.
5. Hiểu cách `volumeClaimTemplates` tạo PVC riêng, giới hạn của `accessModes`, StorageClass, PV reclaim policy và cơ chế giữ/xóa PVC.
6. Trình bày hành vi tạo/xóa Pod có thứ tự, `podManagementPolicy`, rolling update, partition và những tình huống rollout bị chặn bởi readiness.
7. Triển khai một StatefulSet minh họa có **headless Service**, **PVC riêng cho mỗi Pod** và init container ghi dữ liệu định danh; quan sát scale và thay Pod.
8. Đánh giá khi nào nên dùng StatefulSet hoặc một database operator, và vì sao controller này **không tự tạo replication, leader election, quorum, backup hoặc failover ứng dụng**.

## 1. Vì sao Deployment chưa đủ cho mọi workload?

Deployment rất phù hợp với ứng dụng **stateless**: các Pod gần như tương đương nhau, không cần danh tính riêng và có thể thay thế. Ví dụ, nếu một HTTP API gồm ba replica gọi chung một database, client chỉ cần Service đưa request tới bất kỳ replica nào đang Ready.

Ngược lại, hãy tưởng tượng một cụm cơ sở dữ liệu phân tán gồm ba thành viên:

~~~text
member-0   ← nhận diện replica 0, giữ dữ liệu thành viên 0
member-1   ← nhận diện replica 1, giữ dữ liệu thành viên 1
member-2   ← nhận diện replica 2, giữ dữ liệu thành viên 2
~~~

Nếu thành viên `member-1` lỗi, hệ thống có thể muốn **một thành viên thay thế vẫn mang định danh số 1 và dùng lại đúng volume của số 1**, thay vì một Pod mới có tên ngẫu nhiên và bộ dữ liệu ngẫu nhiên. Khi replica cần quan hệ ổn định giữa **định danh – tên mạng – storage**, ta cân nhắc StatefulSet.

### 1.1. Mấu chốt: Pod thay thế được nhưng vai trò thành viên không tùy ý thay

Với Deployment, Pod thường có tên theo ReplicaSet và chuỗi ngẫu nhiên:

~~~text
api-6d8dc6c98c-7wzq2
api-6d8dc6c98c-hvp4m
api-6d8dc6c98c-lbmj7
~~~

Khi một Pod bị xóa, controller tạo Pod khác; ứng dụng thường không quan tâm Pod mới nhận tên nào.

Với StatefulSet tên `ledger` có ba replica, theo cấu hình ordinal bắt đầu mặc định từ 0:

~~~text
ledger-0
ledger-1
ledger-2
~~~

Khi `ledger-1` bị thay thế, StatefulSet muốn quản lý **Pod tên `ledger-1`** chứ không tạo một thành viên với tên ngẫu nhiên. Tên/ordinal đó là một phần của **danh tính logic**, không bảo đảm tiến trình hoặc IP cũ được giữ nguyên.

### 1.2. Bảng đối chiếu Deployment và StatefulSet

| Đặc điểm | Deployment | StatefulSet |
| --- | --- | --- |
| Mục tiêu | Duy trì replica thay thế nhau, thuận tiện rolling update | Duy trì replica có **danh tính cố định theo ordinal** |
| Tên Pod | Thường có suffix động do ReplicaSet tạo | Theo mẫu `<statefulset-name>-<ordinal>` |
| Controller trung gian | Deployment quản lý **ReplicaSet**, ReplicaSet quản lý Pod | StatefulSet controller quản lý **Pod trực tiếp**, không tạo ReplicaSet trung gian |
| Định danh từng replica | Không phải hợp đồng chính của Deployment | Ổn định về **tên và ordinal** trong phạm vi cấu hình |
| Discovery theo từng replica | Thường dùng Service tới bất kỳ Pod Ready | Có thể dùng headless Service cho DNS từng Pod |
| Storage | Có thể khai báo volume/PVC nhưng không tự sinh một PVC riêng theo ordinal từ Pod template | `volumeClaimTemplates` có thể tạo **PVC riêng theo replica** |
| Thứ tự tạo/xóa | Không bảo đảm theo số thứ tự replica | Mặc định `OrderedReady` theo ordinal |
| Khi Pod thay thế | Pod thường có tên khác | Pod dùng lại tên ordinal; UID/IP có thể đổi |
| Ứng dụng điển hình | HTTP API, frontend, stateless worker | Database, broker, member của hệ thống phân tán cần identity |

**Không phải cứ ứng dụng lưu dữ liệu là bắt buộc dùng StatefulSet.** Ví dụ, web API đọc/ghi database bên ngoài vẫn thường chạy bằng Deployment. Một database managed bên ngoài Kubernetes không cần StatefulSet ở cluster của API.

## 2. Ba trụ cột của StatefulSet

StatefulSet thường được nhắc đến với ba tính chất:

1. **Stable, unique network identity:** mỗi replica có tên/ordinal dự đoán được và có thể có DNS riêng qua governing Service.
2. **Stable, persistent storage:** mỗi replica có thể sở hữu PVC riêng và dùng lại PVC đó sau khi Pod bị thay thế.
3. **Ordered, graceful deployment and scaling:** theo chế độ mặc định, controller tạo, scale và xóa thành viên theo một thứ tự định nghĩa.

~~~mermaid
flowchart TB
    ST["StatefulSet ledger, replicas=3"] --> P0["Pod ledger-0"]
    ST --> P1["Pod ledger-1"]
    ST --> P2["Pod ledger-2"]
    P0 --> D0["PVC data-ledger-0"]
    P1 --> D1["PVC data-ledger-1"]
    P2 --> D2["PVC data-ledger-2"]
    H["Headless Service ledger-headless"] -. "DNS / EndpointSlice" .-> P0
    H -. "DNS / EndpointSlice" .-> P1
    H -. "DNS / EndpointSlice" .-> P2
~~~

Đây là **mô hình logic**. PVC cần StorageClass/PV/backend phù hợp để thực sự được bind và mount; headless Service cùng DNS cluster phải hoạt động mới có thể phân giải tên.

### 2.1. Danh tính Pod ổn định không đồng nghĩa tài nguyên vật lý bất biến

| Thuộc tính | Có thể giữ khi `ledger-1` được tạo lại? | Cách hiểu đúng |
| --- | --- | --- |
| **Pod name** | **Có** | Vẫn là `ledger-1` nếu cùng StatefulSet và ordinal đó tiếp tục tồn tại |
| **Ordinal** | **Có** | Replica giữ số thứ tự `1` theo danh tính logic |
| **Tên DNS logic** | **Có**, khi governing Service/DNS được cấu hình đúng | Tên có thể vẫn là `ledger-1.ledger-headless.demo.svc.cluster.local` |
| **PVC gắn với ordinal** | **Thường có** theo chính sách mặc định `Retain` | Pod mới có thể mount lại `data-ledger-1` |
| **Pod UID** | **Không** | Pod được tạo lại là đối tượng mới |
| **Pod IP** | **Không** | CNI có thể cấp IP khác; DNS có thể trỏ sang IP mới |
| **Container ID, RAM, socket TCP đang mở** | **Không** | Các tiến trình/container được tạo mới |
| **Node đang chạy** | **Không** | Scheduler có thể chọn node khác nếu điều kiện storage/topology cho phép |
| **Dữ liệu ứng dụng** | **Có điều kiện** | Chỉ bền nếu backend lưu trữ và ứng dụng bảo đảm; không phải do tên Pod |

**Câu ghi nhớ:** StatefulSet giữ **danh tính logic** của replica; nó **không đóng băng Pod** hay bảo đảm IP vật lý cố định. DNS là một cơ chế trỏ tên ổn định đến endpoint hiện tại, không phải lời hứa không đổi IP.

### 2.2. Ordinal và phạm vi danh tính

Mặc định một StatefulSet `ledger` với `replicas: 3` tạo ordinal `0, 1, 2`. Một số phiên bản Kubernetes hỗ trợ cấu hình `spec.ordinals.start` để bắt đầu từ số khác; với cluster học cơ bản, bạn nên hiểu hành vi **bắt đầu từ 0** trước.

Tên Pod chỉ cần duy nhất trong **namespace**. Hai StatefulSet ở hai namespace khác nhau có thể có Pod cùng tên `ledger-0` mà không xung đột, vì định danh đầy đủ bao gồm namespace.

Khi ứng dụng phân vai theo ordinal, đừng mặc định `-0` **luôn là primary/leader**. StatefulSet đặt tên và quản lý thứ tự Pod, nhưng **leader election là logic riêng của phần mềm/operator**. Primary có thể chuyển sang replica khác trong quá trình failover.

## 3. Những thành phần nào thực sự tạo nên StatefulSet?

Giống nhiều workload Kubernetes, StatefulSet là một API object với `metadata`, `spec` và `status`. Nhưng đường điều khiển có khác Deployment.

~~~mermaid
flowchart LR
    U["Manifest StatefulSet"] --> API["API server"]
    API --> C["StatefulSet controller"]
    C --> P["Pod webstore-0 / -1 / -2"]
    C --> V["PVC riêng theo volumeClaimTemplates"]
    SCH["Scheduler"] -->|"Gán node"| P
    K["Kubelet + runtime/CSI/CNI"] -->|"Chạy, mount, báo trạng thái"| P
    H["Headless Service + EndpointSlice + DNS"] -. "Khám phá từng Pod" .-> P
~~~

| Thành phần | Vai trò |
| --- | --- |
| **StatefulSet controller** | Theo dõi số replica, thứ tự, mẫu Pod và PVC theo danh tính; tạo/thay các Pod tương ứng |
| **Scheduler** | Chọn node cho Pod chưa được gán, xét tài nguyên và topology của volume |
| **Kubelet** | Quản lý container, probe, mounts và Pod status trên node |
| **CSI/StorageClass/PV/PVC** | Cung cấp và gắn nơi lưu dữ liệu theo cấu hình |
| **Headless Service / EndpointSlice / CoreDNS** | Cung cấp discovery tên và địa chỉ endpoint của các thành viên |
| **Ứng dụng hoặc operator** | Chịu trách nhiệm replication, cluster membership, quorum, failover, backup, consistency |

**StatefulSet không tạo ReplicaSet.** Nếu bạn chạy `kubectl get replicasets` và không thấy một ReplicaSet cho StatefulSet, đó là bình thường.

### 3.1. Các trường bạn sẽ gặp

| Trường trong `StatefulSet.spec` | Ý nghĩa |
| --- | --- |
| `replicas` | Số replica mong muốn |
| `serviceName` | Tên governing Service giúp tạo danh tính mạng của Pod |
| `selector` | Selector nhận diện các Pod thuộc StatefulSet; phải khớp Pod template |
| `template` | Pod template: image, probes, env, ports, volumeMounts, resources... |
| `volumeClaimTemplates` | Mẫu để tạo PVC riêng cho các ordinal |
| `podManagementPolicy` | Cách điều phối thứ tự khi scale/tạo/xóa, thường `OrderedReady` hoặc `Parallel` |
| `updateStrategy` | Chiến lược cập nhật Pod khi Pod template thay đổi |
| `minReadySeconds` | Khoảng Ready ổn định trước khi tính Available theo semantics controller |
| `persistentVolumeClaimRetentionPolicy` | Chính sách giữ hoặc xóa PVC khi scale down/xóa StatefulSet nếu phiên bản hỗ trợ |
| `ordinals` | Một số phiên bản cho phép thay ordinal bắt đầu |

**`spec.selector` của StatefulSet thường không thể đổi tùy tiện sau khi tạo.** Selector phải khớp nhãn trong `spec.template.metadata.labels`. Đừng sử dụng selector chồng lấn giữa các controller.

## 4. Danh tính mạng: `serviceName` và headless Service

Một StatefulSet thường đi cùng một **headless Service**. Khi khai báo:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: ledger-headless
  namespace: demo
spec:
  clusterIP: None
  selector:
    app: ledger
  ports:
    - name: peer
      port: 7000
      targetPort: 7000
~~~

và StatefulSet có:

~~~yaml
spec:
  serviceName: ledger-headless
~~~

thì mỗi Pod có thể được tìm theo tên logic:

~~~text
ledger-0.ledger-headless.demo.svc.cluster.local
ledger-1.ledger-headless.demo.svc.cluster.local
ledger-2.ledger-headless.demo.svc.cluster.local
~~~

Ví dụ trên giả định **cluster domain mặc định `cluster.local`**; nhiều cluster dùng domain khác. Dạng tổng quát là:

~~~text
<pod-name>.<governing-service>.<namespace>.svc.<cluster-domain>
~~~

### 4.1. Headless Service khác ClusterIP ở đâu?

| Khía cạnh | Service `ClusterIP` thông thường | Headless Service (`clusterIP: None`) |
| --- | --- | --- |
| Địa chỉ ảo Service | Thường có ClusterIP | **Không có** ClusterIP ảo |
| DNS của tên Service | Thường trả ClusterIP | Có thể trả các địa chỉ endpoint/Pod |
| Chọn backend thông qua VIP | Dataplane kube-proxy/eBPF xử lý | Client/ứng dụng kết nối trực tiếp tới endpoint theo kết quả discovery |
| Mục tiêu | Một điểm truy cập logic đến các backend | Discovery trực tiếp, đặc biệt hữu ích cho member có danh tính |
| StatefulSet cần không? | Có thể dùng thêm cho truy cập dịch vụ | Thường dùng như **governing Service** cho DNS từng Pod |

**Headless Service không phải cơ chế load balancing Service VIP.** Với headless, client có thể nhận nhiều Pod IP và phải quyết định kết nối tới endpoint nào; trình phân giải DNS/thư viện client có thể cache hoặc chọn thứ tự khác nhau.

### 4.2. Tên ổn định, IP thay đổi

Giả sử `ledger-1` có IP ban đầu là `10.244.1.15`. Node lỗi, Pod được tạo lại trên node khác và nhận IP `10.244.3.21`. Tên logic vẫn có thể là:

~~~text
ledger-1.ledger-headless.demo.svc.cluster.local
~~~

nhưng bản ghi DNS khi đã cập nhật có thể trỏ tới IP mới. Bởi vậy ứng dụng nên dựa vào **danh tính tên**, xử lý reconnect và DNS cache/TTL phù hợp, **không hard-code IP** của replica.

### 4.3. DNS readiness, EndpointSlice và thứ tự khởi động

Với headless Service có selector, DNS thường dựa trên EndpointSlice. Các endpoint có điều kiện readiness; thông thường DNS không công bố endpoint chưa Ready theo cách phục vụ thông thường.

Điều này tạo ra tình huống đáng chú ý với phần mềm phân tán:

1. Replica `ledger-0` muốn tìm `ledger-1` qua DNS trước khi Ready.
2. `ledger-1` cũng cần nói chuyện với `ledger-0` để hoàn tất quá trình tham gia cluster.
3. Nếu mọi replica chỉ được DNS công bố **sau khi Ready**, quá trình bootstrap có thể bị kẹt vì logic ứng dụng.

Một số kiến trúc sử dụng `publishNotReadyAddresses: true` trên governing Service để DNS/discovery có thể đưa địa chỉ Pod **chưa Ready** vào tập endpoint:

~~~yaml
spec:
  clusterIP: None
  publishNotReadyAddresses: true
~~~

**Đây không phải cấu hình nên bật mặc định cho mọi dịch vụ.** Nó thay đổi semantics discovery: client có thể nhận địa chỉ member chưa thật sự sẵn sàng, nên giao thức ứng dụng phải tự quản lý trạng thái bootstrap/health. Với lab nginx ở phần thực hành, ta **không cần** bật tùy chọn này.

Ngoài ra, DNS caching và negative caching có thể khiến một tên Pod vừa xuất hiện nhưng client **chưa phân giải được ngay**. DNS tên ổn định không đồng nghĩa cập nhật tức thì. Khi thiết kế peer discovery, cần retry có giới hạn/backoff, cân nhắc cache TTL và hành vi của trình phân giải.

### 4.4. Có thể tạo thêm Service thông thường không?

Có. Với database có ba replica, ta có thể:

- **Headless Service** cho ứng dụng/operator nhận diện từng member.
- **ClusterIP Service** riêng cho client gọi endpoint logic (ví dụ reader pool hoặc primary endpoint do operator/controller chọn).

Nhưng **ClusterIP Service không tự hiểu ai đang là primary**. Nếu cần routing chỉ tới primary, bộ điều khiển/selector/ứng dụng phải duy trì đúng tập backend theo vai trò; đặt tên Service là `primary` không khiến Kubernetes tự làm leader election.

## 5. Danh tính lưu trữ: `volumeClaimTemplates` và PVC theo ordinal

Điểm khác biệt lớn so với Deployment là StatefulSet có thể dùng `volumeClaimTemplates` để tự tạo **một PVC riêng cho mỗi Pod/ordinal**.

Ví dụ một phần:

~~~yaml
spec:
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes:
          - ReadWriteOnce
        resources:
          requests:
            storage: 1Gi
~~~

Với StatefulSet tên `ledger` có các ordinal 0, 1, 2, Kubernetes thường tạo PVC:

~~~text
data-ledger-0
data-ledger-1
data-ledger-2
~~~

Tên được ghép theo mẫu **`<claim-template-name>-<statefulset-name>-<ordinal>`**. Mỗi Pod tương ứng mount PVC của **chính ordinal đó**, nếu được khai báo `volumeMounts` tới volume cùng tên.

~~~mermaid
flowchart LR
    P0["ledger-0"] --> C0["PVC data-ledger-0"] --> V0["PV/backend A"]
    P1["ledger-1"] --> C1["PVC data-ledger-1"] --> V1["PV/backend B"]
    P2["ledger-2"] --> C2["PVC data-ledger-2"] --> V2["PV/backend C"]
~~~

**Lưu ý:** hình có ba backend khác nhau chỉ để minh họa PVC độc lập. Thực tế các PVC có thể được provision từ cùng storage cluster, hoặc qua những node/zone có ràng buộc riêng. StatefulSet không bắt buộc backend vật lý là ba thiết bị độc lập.

### 5.1. PVC không đồng nghĩa dữ liệu tự được nhân bản

Ba PVC khác nhau nghĩa là **ba nơi lưu trữ logic riêng**, không phải ba bản sao tự động của cùng một database. Nếu `ledger-0` ghi vào `data-ledger-0`, `ledger-1` **không tự có dữ liệu đó**. Database/broker phải có cơ chế replication/consensus/log shipping phù hợp.

Nếu chỉ một replica có bản ghi quan trọng và disk của replica đó bị mất không thể khôi phục, việc còn hai PVC khác không bảo đảm có bản sao dữ liệu. **StatefulSet không thay thế backup hoặc mô hình replication.**

### 5.2. Trường hợp Pod bị xóa và được tạo lại

Theo chính sách giữ PVC mặc định, nếu bạn xóa riêng Pod `ledger-1`:

1. Controller nhận ra ordinal `1` không còn Pod.
2. StatefulSet tạo lại **Pod tên `ledger-1`**.
3. Pod mới dùng lại **PVC `data-ledger-1`**, nếu PVC/PV còn và storage có thể gắn được.
4. Container đọc lại dữ liệu trên volume, theo khả năng và logic của ứng dụng.

UID/IP của Pod có thể đổi; dữ liệu cũ trên PVC **có thể còn** vì backend volume có vòng đời độc lập. Nếu volume hỏng, bị xóa hoặc chỉ lưu dữ liệu trong `emptyDir`/container rootfs, không có phép màu nào giúp giữ dữ liệu.

### 5.3. Xóa StatefulSet có xóa PVC không?

Với hành vi **mặc định** của StatefulSet, các PVC tạo từ `volumeClaimTemplates` được **giữ lại** khi xóa StatefulSet hoặc khi scale down. Điều này cố ý giảm nguy cơ mất dữ liệu ngoài ý muốn.

Một số phiên bản Kubernetes có trường:

~~~yaml
spec:
  persistentVolumeClaimRetentionPolicy:
    whenDeleted: Retain
    whenScaled: Retain
~~~

Hai giá trị thường dùng cho mỗi tình huống là **`Retain`** hoặc **`Delete`**, khi API/feature được cluster hỗ trợ. Nếu đổi thành `Delete`, việc xóa StatefulSet hay scale down có thể kích hoạt **xóa PVC tương ứng theo chính sách**, từ đó tác động đến PV/backend lưu trữ. Phải có backup và hiểu rõ semantics của phiên bản/controller trước khi bật.

**Không nhầm hai lớp chính sách:**

- **PVC retention policy của StatefulSet:** PVC do volumeClaimTemplates tạo có được giữ/xóa khi scale down hoặc xóa StatefulSet không.
- **PV reclaim policy:** khi PVC được release/xóa, PV/backend sẽ được xử lý theo `Retain` hay `Delete` của PV/StorageClass/driver.

Sơ đồ:

~~~text
Xóa hoặc scale StatefulSet
   |
   +--> PVC retention policy: Retain → PVC còn
   |
   +--> PVC retention policy: Delete → PVC được yêu cầu xóa
                                            |
                                            v
                                  PV reclaim policy/CSI
                                    Retain / Delete
                                            |
                                            v
                                 Backend volume có còn?
~~~

**`Delete` là một chính sách thu hồi, không phải bằng chứng backend đã được xóa thành công**; controller, CSI, quyền cloud API và finalizer vẫn cần hoàn thành cleanup.

### 5.4. StorageClass, PV binding và topology

PVC có thể cần StorageClass hỗ trợ dynamic provisioning. Khi cluster không có default StorageClass hoặc request không khớp khả năng storage, PVC có thể nằm ở `Pending`, khiến Pod không thể mount và khởi chạy.

Một số StorageClass dùng `volumeBindingMode: WaitForFirstConsumer` để trì hoãn quyết định binding/provisioning tới khi scheduler xét Pod và node phù hợp, nhất là storage có ràng buộc zone. Đây là cơ chế **phối hợp scheduling-storage**, không phải lỗi.

~~~bash
kubectl get storageclasses
kubectl -n demo get pvc
kubectl get pv
kubectl -n demo describe pvc TEN_PVC
kubectl -n demo describe pod TEN_POD
~~~

Khi Pod `ledger-1` phải chạy trên node/zone khác sau sự cố, volume có thể **không attach được** ngay nếu backend giới hạn topology hoặc còn attachment cũ. Điều tra CSI, `FailedAttachVolume`, `FailedMount`, node/zone và access mode trước khi quyết định xóa PVC.

### 5.5. `ReadWriteOnce` không có nghĩa "mỗi lần chỉ một Pod"

Một số access mode quan trọng:

| Access mode | Ý nghĩa khái quát |
| --- | --- |
| `ReadWriteOnce` (RWO) | Volume được mount read-write bởi **một node** tại một thời điểm theo semantics Kubernetes/driver; không phải bảo đảm chỉ một Pod có thể dùng |
| `ReadOnlyMany` (ROX) | Có thể được mount read-only bởi nhiều node khi driver hỗ trợ |
| `ReadWriteMany` (RWX) | Có thể được mount read-write bởi nhiều node khi driver hỗ trợ |
| `ReadWriteOncePod` (RWOP) | Giới hạn read-write mount ở **một Pod** theo khả năng CSI/phiên bản hỗ trợ |

StatefulSet thường gắn **mỗi ordinal với PVC riêng**, tránh nhiều replica đồng thời ghi một filesystem không hỗ trợ. Nhưng PVC riêng cũng **không đồng nghĩa** database replication đã đúng hoặc dữ liệu an toàn sau mất node/disk.

### 5.6. Backup, restore và bảo mật dữ liệu

Đối với database, cần cân nhắc:

- Backup **application-consistent**, transaction log và khả năng point-in-time recovery.
- Snapshot volume với quy trình quiesce/restore tương ứng; snapshot block-level không luôn bảo đảm database nhất quán.
- Mã hóa dữ liệu khi lưu và khi truyền, kiểm soát Secret, ServiceAccount và RBAC.
- Kiểm soát retention khi scale down và khi xóa StatefulSet, tránh cả **xóa nhầm** lẫn **chi phí disk mồ côi**.
- Thử nghiệm restore, không chỉ kiểm tra job backup báo thành công.

Kubernetes quản lý object và lifecycle; **mức bền vững dữ liệu thật** phụ thuộc storage, ứng dụng và vận hành.

## 6. Thứ tự tạo, scale và xóa Pod

StatefulSet mặc định dùng `podManagementPolicy: OrderedReady`. Với ba replica `ledger-0`, `ledger-1`, `ledger-2`:

1. Controller tạo `ledger-0` trước.
2. Thông thường `ledger-0` cần Running và Ready theo điều kiện thì controller mới tiếp tục tạo `ledger-1`.
3. Sau `ledger-1` đạt điều kiện, controller tạo `ledger-2`.
4. Khi scale down từ 3 xuống 2, controller xóa **ordinal cao nhất** (`ledger-2`) trước.
5. Khi xóa cả tập theo quy trình điều khiển, controller áp dụng trật tự ngược phù hợp.

~~~text
Scale up (OrderedReady):
  ledger-0 → Ready
               └→ ledger-1 → Ready
                                └→ ledger-2 → Ready

Scale down:
  ledger-2 → xóa
  ledger-1 → xóa tiếp nếu còn cần giảm
  ledger-0 → thành viên cuối cùng
~~~

Đây là **thứ tự điều phối Pod**, không phải thuật toán leader election hoặc cơ chế sao chép dữ liệu. Nếu readiness phụ thuộc vào sự hiện diện của toàn bộ cụm, `OrderedReady` có thể gây **deadlock bootstrap**: Pod 0 chưa Ready nên Pod 1 chưa được tạo.

### 6.1. `podManagementPolicy: Parallel`

Khi khai báo:

~~~yaml
spec:
  podManagementPolicy: Parallel
~~~

controller có thể tạo/xóa các Pod khi scale **không chờ từng ordinal Ready tuần tự**. Điều này có ích với phần mềm phân tán tự bootstrap được hoặc ứng dụng mà việc khởi động đồng thời không gây rủi ro.

**Giới hạn quan trọng:** `Parallel` điều chỉnh hành vi **scale/tạo/xóa**, **không biến rolling update thành cập nhật tùy ý đồng thời tất cả Pod**. Cơ chế update của StatefulSet vẫn có semantics riêng, đặc biệt theo ordinal và partition.

Không bật `Parallel` chỉ để làm Pod lên nhanh khi ứng dụng đòi hỏi thành viên 0 khởi tạo dữ liệu/cấu hình trước. Ngược lại, không mặc định `OrderedReady` luôn là lựa chọn phù hợp cho hệ thống quorum cần nhiều member cùng chạy để đạt Ready.

### 6.2. Readiness phải phản ánh ứng dụng, không chỉ container Running

Nếu container đã start nhưng chưa hoàn thành recovery từ volume, readiness nên phản ánh điều đó. Tuy nhiên, probe không nên bị thiết kế theo cách mọi replica phải chờ **tất cả replica Ready** trong khi controller chỉ tạo từng Pod theo `OrderedReady`; cần tách **điều kiện có thể tiến hành bootstrap** và **điều kiện đủ nhận traffic**.

Với database hoặc consensus system, startup/readiness/liveness cần phối hợp với phần mềm/operator. Liveness quá gắt có thể giết tiến trình đang replay log hoặc restore snapshot, khiến cluster mãi không hội tụ.

## 7. Cập nhật StatefulSet: RollingUpdate, OnDelete và partition

StatefulSet có `updateStrategy` để điều khiển khi `spec.template` thay đổi. Hai chiến lược thường gặp:

- **`RollingUpdate`:** controller thực hiện cập nhật Pod theo quy tắc StatefulSet.
- **`OnDelete`:** controller **không tự xóa Pod hiện hữu ngay** khi Pod template thay đổi; Pod sẽ dùng template mới khi được xóa/tạo lại theo quản trị.

### 7.1. RollingUpdate mặc định và thứ tự ordinal

Với StatefulSet 3 replica:

~~~text
Before: ledger-0(v1)  ledger-1(v1)  ledger-2(v1)

Update thường từ ordinal cao xuống thấp:
  ledger-2(v1) → ledger-2(v2) → Ready
  ledger-1(v1) → ledger-1(v2) → Ready
  ledger-0(v1) → ledger-0(v2) → Ready

After: ledger-0(v2)  ledger-1(v2)  ledger-2(v2)
~~~

Controller thường chờ Pod được cập nhật đạt điều kiện Running/Ready trước khi tiếp tục tới ordinal thấp hơn. `minReadySeconds` khi được cấu hình có thể thêm thời gian ổn định cần xét. Ở hệ thống database thật, readiness và quá trình chuyển vai trò/rebalance còn cần logic phần mềm.

**Không coi rolling update của StatefulSet là bảo đảm ứng dụng luôn đủ quorum hoặc không gián đoạn.** Điều này phụ thuộc số replica, số member đồng thời khả dụng, leader failover, storage, network và cấu hình update.

### 7.2. Partition: cập nhật một phần ordinal có kiểm soát

StatefulSet hỗ trợ `rollingUpdate.partition`, ví dụ:

~~~yaml
spec:
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      partition: 2
~~~

Với ba Pod ordinal 0, 1, 2, partition = 2 có nghĩa **chỉ các Pod có ordinal từ 2 trở lên** thuộc phạm vi update theo template mới; ordinal 0 và 1 được giữ ở revision trước theo cơ chế partition. Có thể giảm partition dần để tiếp tục rollout.

| `partition` | Với các ordinal 0, 1, 2 | Ý nghĩa |
| ---: | --- | --- |
| 3 | Không Pod nào có ordinal ≥ 3 | Giữ cả ba ở revision trước (trong tập hiện tại) |
| 2 | Chỉ ordinal 2 | Có thể thử bản mới trên một thành viên |
| 1 | Ordinal 1 và 2 | Mở rộng rollout sau khi xác minh |
| 0 | Ordinal 0, 1, 2 | Cập nhật cả tập |

Partition **không phải traffic canary** theo phần trăm request và không tự phân phối vai trò leader/follower. Đừng thử đổi template database ở một thành viên khi chưa xác minh protocol/storage/schema compatibility.

### 7.3. `OnDelete` và hậu quả vận hành

Với `updateStrategy.type: OnDelete`, người vận hành phải chủ động xóa từng Pod thuộc StatefulSet để Pod tương ứng được tạo lại theo template mới. Cách này cho phép phối hợp với quy trình database, nhưng tăng trách nhiệm thao tác:

~~~bash
# Minh họa chỉ đọc:
kubectl -n demo get statefulset ledger -o yaml
kubectl -n demo get pods -l app=ledger -o wide

# Xóa một Pod là thao tác thay đổi, CHỈ khi có quy trình an toàn:
# kubectl -n demo delete pod ledger-2
~~~

**Không xóa nhiều Pod đồng thời** trong hệ thống quorum/primary-replica khi chưa hiểu điều kiện an toàn. Việc delete Pod không tương đương backup hoặc failover được kiểm soát.

### 7.4. Khi cập nhật bị kẹt

Một StatefulSet rolling update có thể bị kẹt nếu Pod template mới khiến một ordinal **không Ready** (image sai, permission, probe sai, dữ liệu không khôi phục được). Vì controller chờ tiến độ theo thứ tự, các ordinal khác có thể chưa được cập nhật.

Đối với một số trường hợp cập nhật hỏng được mô tả trong tài liệu vận hành StatefulSet, **chỉ đổi Pod template về bản cũ chưa chắc đủ để bỏ trạng thái kẹt**. Có thể phải **xóa có chủ đích Pod đang chạy phiên bản lỗi** sau khi sửa template, để controller tạo lại Pod với template đúng. Đây là thao tác có rủi ro mất quorum hoặc gây gián đoạn, nên cần:

1. Xác định đúng Pod/ordinal và PVC tương ứng.
2. Xem trạng thái application replication/quorum và bản backup.
3. Sửa/rollback Pod template về revision đã kiểm thử theo runbook.
4. Chỉ xóa đúng Pod lỗi khi an toàn, tránh xóa PVC.
5. Quan sát PVC mount, readiness, ordinal và ứng dụng hội tụ lại.

Không dùng `kubectl delete pod -l app=ledger --force` trên production để "làm sạch rollout". Bỏ qua bước điều phối có thể gây split brain, mất quorum hoặc volume attach conflict.

## 8. Khi nào thực sự cần StatefulSet?

### 8.1. Các trường hợp phù hợp

| Loại ứng dụng | Tại sao danh tính ổn định hữu ích? | Điều ứng dụng/operator vẫn phải làm |
| --- | --- | --- |
| Database có replica/member | Mỗi member có dữ liệu/PVC và tên peer riêng | Replication, recovery, failover, election, backup |
| Message broker phân tán | Broker ID/địa chỉ member và disk theo replica | Partition placement, replication factor, quorum, rebalancing |
| Hệ thống consensus (Raft/Paxos tương ứng) | Member ID và danh sách peers dự đoán được | Consensus, membership, xử lý thay member và split brain |
| Search/index cluster có node data ổn định | Dữ liệu shard trên volume riêng; peer discovery | Shard allocation, replica recovery, cluster health |
| Distributed cache có persistent log/shard | Node identity ổn định có thể giảm nhầm lẫn | Data ownership, cluster membership, replication, rebalance |
| Workload legacy yêu cầu tên member cố định | Pod ordinal/DNS có thể đáp ứng hợp đồng tên | Khả năng tự phục hồi và ràng buộc storage/network |

**Đặt tên database PostgreSQL, Redis hay Kafka không khiến StatefulSet tự hình thành cluster HA.** Manifest còn phải chứa cấu hình ứng dụng đúng; với hệ thống phức tạp nên cân nhắc **operator chuyên dụng** hoặc dịch vụ managed.

### 8.2. Trường hợp thường không cần StatefulSet

- HTTP frontend/API mà mọi replica thay thế nhau, state nằm ngoài Pod.
- Worker đọc queue nhưng không cần identity/disk riêng; có thể chạy Deployment, và xử lý idempotency trong app.
- Batch job hoàn thành một lần; nên dùng Job/CronJob.
- Node agent chạy trên từng node; nên dùng DaemonSet.
- Một dịch vụ có một PVC để lưu dữ liệu không nhất thiết cần StatefulSet nếu không yêu cầu ổn định identity theo ordinal; **nhưng** vẫn phải phân tích lifecycle/reclaim/attach khi chọn Deployment.
- Database đã được vận hành bởi dịch vụ managed bên ngoài; ứng dụng trên Kubernetes chỉ dùng Service/secret/connection string phù hợp.

### 8.3. Bảng quyết định nhanh

~~~mermaid
flowchart TD
    A["Workload cần chạy trên Kubernetes"] --> B{"Tác vụ có điểm kết thúc?"}
    B -->|Có| J["Job / CronJob"]
    B -->|Không| C{"Cần một Pod trên mỗi node?"}
    C -->|Có| DS["DaemonSet"]
    C -->|Không| D{"Replica thay thế nhau được?"}
    D -->|Có| DEP["Deployment (thường dùng)"]
    D -->|Không| E{"Cần ordinal / DNS riêng / PVC theo member?"}
    E -->|Có| SS["StatefulSet + logic ứng dụng/operator"]
    E -->|Không hoặc chưa rõ| F["Làm rõ state, identity, lifecycle trước khi chọn"]
~~~

**Câu hỏi có giá trị nhất:** *Nếu xóa Pod số 1 rồi tạo lại, ứng dụng có bắt buộc gọi nó là thành viên số 1 và cần chính volume của thành viên số 1 không?* Nếu câu trả lời là có, StatefulSet đáng để cân nhắc. Nếu chỉ cần ba Pod bất kỳ phục vụ request, Deployment thường đơn giản và phù hợp hơn.

## 9. Bài lab: chứng minh danh tính và PVC bền qua Pod recreation

Lab dưới đây dùng **nginx + BusyBox init container** để minh họa storage/danh tính, **không mô phỏng database replication**. Mỗi Pod có PVC riêng, init container ghi **tên Pod và thời điểm khởi tạo lần đầu** vào `index.html` nếu file chưa tồn tại. Nếu xóa Pod rồi StatefulSet tạo lại, nội dung thời điểm ban đầu vẫn ở PVC; bạn thấy tính bền của volume **mà không cần chạy database thật**.

### 9.1. Điều kiện trước khi thực hiện

- Cluster lab có API/KubeDNS/CNI hoạt động, quyền tạo Service, StatefulSet và PVC trong namespace `demo`.
- Có StorageClass cung cấp dynamic provisioning hoặc PV phù hợp để PVC `ReadWriteOnce` 1Gi được bind.
- Có thể pull image `busybox:1.36` và `nginx:stable-alpine` từ registry, hoặc dùng image thay thế đã kiểm thử trong môi trường.
- Namespace `demo` dành cho lab hoặc được cấp phép; **không dùng namespace dùng chung của nhóm nếu không được phép**.
- Lab có thể làm phát sinh disk/PV trong cluster cloud: biết rõ cách dọn PVC và chi phí trước khi tạo.

Đây là **mẫu thực hành**, chưa phải manifest production. Cluster có policy yêu cầu chạy non-root, giới hạn registry, storage quota hoặc Pod Security Standards có thể cần điều chỉnh manifest theo quy định; không nới policy bảo mật chỉ để chạy lab.

### 9.2. Manifest hoàn chỉnh: headless Service + StatefulSet

Lưu thành `webstore-demo.yaml`:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: webstore-headless
  namespace: demo
  labels:
    app: webstore
spec:
  clusterIP: None
  selector:
    app: webstore
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: webstore
  namespace: demo
  labels:
    app: webstore
spec:
  serviceName: webstore-headless
  replicas: 3
  podManagementPolicy: OrderedReady
  updateStrategy:
    type: RollingUpdate
  selector:
    matchLabels:
      app: webstore
  template:
    metadata:
      labels:
        app: webstore
    spec:
      terminationGracePeriodSeconds: 30
      initContainers:
        - name: initialize-page
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              if [ ! -f /data/index.html ]; then
                printf 'Pod=%s\nInitialized=%s\n' "$POD_NAME" "$(date -u)" > /data/index.html
              fi
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
          volumeMounts:
            - name: data
              mountPath: /data
          resources:
            requests:
              cpu: 25m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          volumeMounts:
            - name: data
              mountPath: /usr/share/nginx/html
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 200m
              memory: 128Mi
  volumeClaimTemplates:
    - metadata:
        name: data
        labels:
          app: webstore
      spec:
        accessModes:
          - ReadWriteOnce
        resources:
          requests:
            storage: 1Gi
~~~

### 9.3. Vì sao manifest này minh họa đúng khái niệm?

| Đoạn cấu hình | Ý nghĩa quan sát |
| --- | --- |
| `Service.clusterIP: None` | Headless Service không có VIP ClusterIP |
| `StatefulSet.spec.serviceName: webstore-headless` | Gắn Pod với governing Service để có tên DNS riêng |
| `replicas: 3` | Muốn có `webstore-0`, `webstore-1`, `webstore-2` |
| `podManagementPolicy: OrderedReady` | Tạo theo thứ tự, chờ Pod trước Ready khi scale up |
| `volumeClaimTemplates.metadata.name: data` | Tạo PVC `data-webstore-0`, `data-webstore-1`, `data-webstore-2` |
| `initContainers.initialize-page` | Chỉ ghi nội dung nếu chưa có file trên PVC |
| `valueFrom.fieldRef.metadata.name` | Init container lấy **tên Pod thật** theo Downward API |
| `nginx.volumeMounts` | Nginx phục vụ file có trên PVC tương ứng |
| `readinessProbe` | Pod chỉ được tính Ready khi nginx có thể phục vụ HTTP |

Trong manifest không chỉ định `storageClassName`. PVC sẽ sử dụng **default StorageClass nếu cluster có**, theo semantics của PVC admission/provisioning. Nếu không có default StorageClass hoặc backend phù hợp, PVC có thể `Pending` và bài lab không chạy tới bước Ready; cần kiểm tra/điều chỉnh trong phạm vi lab, **không tự sửa StorageClass production**.

Image `nginx:stable-alpine` là tag có thể được cập nhật theo thời gian. Production nên pin **digest** sau khi kiểm thử. Trong Pod Security Restricted, image nginx chạy theo cấu hình mặc định cũng có thể không đáp ứng yêu cầu non-root/capabilities; hãy dùng image và cổng phù hợp với policy của cluster thay vì tắt chính sách.

### 9.4. Tạo và quan sát thứ tự Pod

~~~bash
# Xác minh context và khả năng lưu trữ, chỉ trên cluster lab.
kubectl config current-context
kubectl cluster-info
kubectl get storageclasses
kubectl get namespaces

# Nếu có quyền và namespace demo chưa tồn tại:
# kubectl create namespace demo

# Áp dụng hai tài nguyên trong file.
kubectl apply -f webstore-demo.yaml

# Theo dõi Pod và PVC (một terminal, Ctrl+C để dừng).
kubectl -n demo get pods -l app=webstore -w
~~~

Trong terminal khác:

~~~bash
kubectl -n demo rollout status statefulset/webstore --timeout=300s
kubectl -n demo get statefulset webstore -o wide
kubectl -n demo get pods -l app=webstore -o wide
kubectl -n demo get pvc -l app=webstore
kubectl -n demo get service webstore-headless -o wide
kubectl -n demo get endpointslices -l kubernetes.io/service-name=webstore-headless
~~~

Kỳ vọng sau khi mọi Pod và volume hoạt động:

~~~text
webstore-0   Ready
webstore-1   Ready
webstore-2   Ready

data-webstore-0   Bound
data-webstore-1   Bound
data-webstore-2   Bound

Service webstore-headless: ClusterIP = None
~~~

**Đây là kỳ vọng, không phải kết quả đã chạy.** Nếu PVC không bind hoặc Pod không Ready, xem troubleshooting ở phần 11; không tự xóa PVC khi chưa biết backend chứa dữ liệu gì.

### 9.5. Kiểm tra từng replica trả đúng tên

Từ một Pod client tạm trong namespace `demo`:

~~~bash
kubectl -n demo run dnscheck \
  --image=busybox:1.36 \
  --restart=Never \
  --command -- sleep 1800

kubectl -n demo wait pod/dnscheck --for=condition=Ready --timeout=120s

# Phân giải tên các thành viên của headless Service.
kubectl -n demo exec dnscheck -- \
  nslookup webstore-0.webstore-headless.demo.svc.cluster.local

kubectl -n demo exec dnscheck -- \
  nslookup webstore-1.webstore-headless.demo.svc.cluster.local

# Gọi trực tiếp từng replica bằng DNS riêng.
kubectl -n demo exec dnscheck -- \
  wget -qO- http://webstore-0.webstore-headless.demo.svc.cluster.local/

kubectl -n demo exec dnscheck -- \
  wget -qO- http://webstore-1.webstore-headless.demo.svc.cluster.local/
~~~

Kết quả minh họa:

~~~text
Pod=webstore-0
Initialized=<thời điểm init-0 lần đầu ghi>

Pod=webstore-1
Initialized=<thời điểm init-1 lần đầu ghi>
~~~

Nếu DNS của Pod chưa phân giải ngay sau khi Pod vừa được tạo, xem readiness/EndpointSlice và thử lại sau một khoảng thời gian ngắn theo quy trình lab. Có thể cluster dùng domain khác `cluster.local`; hãy kiểm tra DNS config thay vì kết luận StatefulSet hỏng.

### 9.6. Xóa một Pod và quan sát identity/PVC giữ nguyên

**Chỉ làm với Pod `webstore-1` thuộc lab**, không làm trên database thật. Trước khi xóa:

~~~bash
kubectl -n demo get pod webstore-1 -o wide
kubectl -n demo get pod webstore-1 -o yaml
kubectl -n demo get pvc data-webstore-1 -o wide
kubectl -n demo exec webstore-1 -c nginx -- \
  cat /usr/share/nginx/html/index.html
~~~

Ghi lại **Pod UID, Pod IP, node và giá trị `Initialized`**. Sau đó xóa đúng một Pod:

~~~bash
kubectl -n demo delete pod webstore-1
kubectl -n demo get pods -l app=webstore -w
~~~

Khi Pod mới mang tên `webstore-1` đã Ready:

~~~bash
kubectl -n demo wait pod/webstore-1 --for=condition=Ready --timeout=180s
kubectl -n demo get pod webstore-1 -o wide
kubectl -n demo get pod webstore-1 -o yaml
kubectl -n demo get pvc data-webstore-1 -o wide
kubectl -n demo exec webstore-1 -c nginx -- \
  cat /usr/share/nginx/html/index.html
~~~

**Kết luận dự kiến:**

- Tên **`webstore-1` vẫn như cũ** do ordinal ổn định.
- **Pod UID khác** do đó là một đối tượng Pod mới.
- Pod IP **có thể khác hoặc tình cờ giống**, không có bảo đảm.
- PVC vẫn là **`data-webstore-1`**, và giá trị `Initialized` ban đầu **có thể giữ nguyên** nếu backend storage bền và init container nhìn thấy file cũ.
- File không bị ghi lại do điều kiện `if [ ! -f ... ]`; do đó chứng minh dữ liệu đã được giữ trên volume.

Kết quả lưu trữ phụ thuộc driver/cluster. Nếu volume chưa attach được hoặc đã bị xóa do chính sách riêng, cần điều tra thay vì coi lab đã chứng minh được tính bền vững.

### 9.7. Scale lên rồi scale xuống: PVC có bị xóa?

~~~bash
# Chỉ trên StatefulSet lab.
kubectl -n demo scale statefulset/webstore --replicas=4
kubectl -n demo rollout status statefulset/webstore --timeout=300s
kubectl -n demo get pods -l app=webstore -o wide
kubectl -n demo get pvc -l app=webstore

# Đưa về 3 replica.
kubectl -n demo scale statefulset/webstore --replicas=3
kubectl -n demo get pods -l app=webstore
kubectl -n demo get pvc -l app=webstore
~~~

Theo **chính sách mặc định giữ PVC**, khi ordinal `3` không còn Pod thì PVC **`data-webstore-3` vẫn có thể còn**. Điều này giúp scale lên lại dùng lại data cũ nhưng cũng có thể phát sinh chi phí storage sau lab. **Không xóa PVC chỉ vì Pod `webstore-3` đã biến mất** nếu chưa xác minh data và retention policy.

### 9.8. Dọn bài lab nhưng không làm mất dữ liệu ngoài ý muốn

~~~bash
# Xóa client Pod tạm.
kubectl -n demo delete pod dnscheck --ignore-not-found

# Xóa StatefulSet và headless Service trong file lab.
kubectl -n demo delete -f webstore-demo.yaml

# Kiểm tra PVC/PV còn sau khi xóa StatefulSet.
kubectl -n demo get pvc -l app=webstore
kubectl get pv
~~~

**Đừng xóa namespace `demo` hoặc toàn bộ PVC bằng lệnh wildcard** nếu namespace dùng chung hoặc chưa hiểu dữ liệu đang giữ. Với StorageClass có PV reclaim policy `Delete`, xóa PVC có thể làm xóa **đĩa cloud thật**. Muốn thu hồi đúng các disk thuộc lab, trước hết đối chiếu tên PVC/PV, `volumeHandle`, reclaim policy, dữ liệu cần giữ và quyền sở hữu rồi dùng quy trình cleanup an toàn của cluster.

Nếu bạn dự kiến chạy lab nhiều lần, hãy đánh dấu các PVC còn lại, vì việc chạy lại StatefulSet cùng tên có thể **tái sử dụng dữ liệu cũ**. Đó là một tính năng quan trọng của StatefulSet, nhưng cũng là nguồn nhầm lẫn nếu người học kỳ vọng môi trường hoàn toàn mới.

## 10. Rollout và vận hành StatefulSet trong hệ thống thật

### 10.1. Update một database không giống update một web API

Với web API stateless, Deployment có thể chạy v1 và v2 cùng lúc sau Service miễn là API tương thích. Với hệ thống dữ liệu:

- Member có thể cần **thứ tự nâng cấp phiên bản** do protocol thay đổi.
- Dữ liệu trên volume có thể được **migration** khi image mới chạy.
- Một replica cần **catch up replication log** trước khi Ready.
- Quorum/leader election có thể giới hạn số member được restart cùng lúc.
- Backward compatibility giữa dữ liệu trên disk và binary cũ có thể không được bảo đảm.

Vì vậy **`kubectl rollout undo` không phải nút khôi phục dữ liệu** cho StatefulSet. Nếu phiên bản mới thay đổi định dạng dữ liệu, quay về image cũ có thể không đọc được disk. Cần có quy trình version upgrade/downgrade của phần mềm và backup/restore.

### 10.2. Tự động hóa bằng operator có thể phù hợp hơn

Một database operator thường quản lý thêm:

1. Khởi tạo cluster database và phân vai leader/follower.
2. Cấu hình replication/quorum, đồng bộ dữ liệu.
3. Tạo backup/snapshot và kiểm thử restore khi có cấu hình tương ứng.
4. Điều phối failover, fencing, rolling upgrade, certificate và endpoint primary.
5. Giám sát health theo **ngữ nghĩa database**, không chỉ Pod Running.

**StatefulSet là một primitive**, còn operator là **logic quản trị miền ứng dụng**. Operator cũng không miễn trách nhiệm đánh giá rủi ro, cấu hình backup hoặc quan sát thực tế; nó chỉ đóng gói quá trình quản lý phức tạp.

### 10.3. Scheduler, zone và storage attach

Khi một thành viên bị thay Pod, scheduler có thể đưa nó sang node khác. Nhưng storage backend có thể là:

- Local PV chỉ có trên một node.
- Cloud block disk chỉ gắn được ở một zone cụ thể.
- Network storage có khả năng mount đa node hoặc có latency khác.

Nếu Pod được schedule không phù hợp với volume topology, có thể gặp `FailedScheduling`, `FailedAttachVolume` hoặc `FailedMount`. Đây không phải lỗi "tên StatefulSet không ổn định"; nó là vấn đề **khả năng gắn dữ liệu** và yêu cầu scheduling. Kiểm tra PV node affinity, StorageClass binding mode, zone, CSI và attachment trước khi can thiệp.

### 10.4. Graceful termination và fencing

Với dịch vụ dữ liệu, việc kill một Pod đang giữ quyền ghi có thể gây:

- Chưa flush/commit đủ dữ liệu.
- Nhiều thành viên cùng tưởng mình là leader/primary.
- Client tiếp tục ghi vào endpoint cũ khi DNS/Service/connection còn cache.
- Volume chưa detach xong trước khi Pod mới trên node khác attach.

Application/operator cần **shutdown, fencing, failover, leases/quorum và retry** phù hợp. `terminationGracePeriodSeconds` cho thêm thời gian kết thúc, nhưng **không tự bảo đảm tính nhất quán dữ liệu** hoặc vô hiệu hóa primary cũ.

### 10.5. RBAC và NetworkPolicy

StatefulSet không bỏ qua các ranh giới an toàn khác:

- **RBAC** giới hạn ai có thể xem/sửa/xóa StatefulSet, Pod, PVC và Secret qua Kubernetes API.
- **NetworkPolicy** (khi CNI hỗ trợ) kiểm soát traffic giữa Pod/namespace và ingress/egress.
- **ServiceAccount** nên dùng quyền tối thiểu; không đưa token admin vào container.
- **Secret** phải được bảo vệ; dữ liệu trong Kubernetes Secret không tự an toàn nếu thiếu cấu hình encryption/kiểm soát truy cập.

Một member có DNS dự đoán được không có nghĩa nên mở cổng dữ liệu cho mọi Pod trong cluster.

## 11. Troubleshooting theo từng lớp

Khi StatefulSet chưa có đủ replica Ready, hãy điều tra từ **API controller → Pod → storage → network → ứng dụng phân tán** thay vì xóa Pod/PVC ngay.

~~~mermaid
flowchart TD
    A["StatefulSet chưa đủ Ready"] --> B["get/describe StatefulSet"]
    B --> C{"Pod ordinal mong muốn đã được tạo?"}
    C -->|Chưa| D["OrderedReady/selector, Pod trước chưa Ready, admission/quota"]
    C -->|Rồi| E{"PVC của ordinal Bound?"}
    E -->|Không| F["StorageClass/PV/CSI, topology, quota"]
    E -->|Có| G{"Pod chạy trên node?"}
    G -->|Không| H["Scheduling, zone, taint, resources, attachment"]
    G -->|Có| I{"App/Pod Ready?"}
    I -->|Không| J["Init, image, logs, probes, data recovery, peer bootstrap"]
    I -->|Có| K["DNS/EndpointSlice, quorum/replication, kết quả nghiệp vụ"]
~~~

### 11.1. Bộ lệnh quan sát

~~~bash
# Xác minh cluster/namespace trước khi điều tra.
kubectl config current-context
kubectl -n demo get statefulsets
kubectl -n demo describe statefulset webstore
kubectl -n demo get statefulset webstore -o yaml

# Pod theo ordinal và nơi chạy.
kubectl -n demo get pods -l app=webstore -o wide
kubectl -n demo describe pod webstore-0

# PVC, StorageClass, PV và Events.
kubectl -n demo get pvc -l app=webstore
kubectl get storageclasses
kubectl get pv
kubectl -n demo get events --sort-by=.metadata.creationTimestamp

# Governing Service và EndpointSlice.
kubectl -n demo get service webstore-headless -o yaml
kubectl -n demo get endpointslices -l kubernetes.io/service-name=webstore-headless -o yaml

# Logs init/app (nếu container tương ứng đã chạy).
kubectl -n demo logs webstore-0 -c initialize-page
kubectl -n demo logs webstore-0 -c nginx --tail=100
~~~

Với StatefulSet và Pod/Service tên khác, thay tất cả tên `webstore` bằng tên thực tế. Khi ứng dụng có controller/operator riêng, cần xem thêm status/events/logs của operator, không chỉ StatefulSet.

### 11.2. Bảng triệu chứng

| Triệu chứng | Nguyên nhân có thể | Bằng chứng ưu tiên |
| --- | --- | --- |
| Chỉ thấy `webstore-0`, không có `-1`/`-2` | `OrderedReady` đang chờ Pod 0 Ready; Pod 0 lỗi | `describe pod webstore-0`, probe/Events |
| Có PVC `Pending`, Pod `Pending` | Không có StorageClass/PV phù hợp, quota, provisioning lỗi | `describe pvc`, `get sc/pv`, CSI events |
| Pod bị `Multi-Attach error` | Volume chưa detach hoặc không hỗ trợ gắn đa node | CSI attachment, node/zone, access mode |
| Pod cùng tên xuất hiện lại nhưng IP khác | **Bình thường** sau Pod recreation | Pod UID mới, DNS/EndpointSlice đã cập nhật chưa |
| Pod mới có file dữ liệu cũ | PVC được tái sử dụng | PVC name và mount path đúng ordinal |
| Pod bị thay và mất dữ liệu | Dữ liệu nằm ở `emptyDir`/rootfs, PVC bị xóa hoặc backend lỗi | Volume spec, PVC/PV, logs/backup |
| Không phân giải được tên Pod DNS | Service không headless/selector sai, endpoint chưa Ready, DNS cache | `get svc/endpointslices`, CoreDNS, `publishNotReadyAddresses` |
| DNS tìm thấy Pod nhưng peer không join | Port/network policy/quorum/protocol/bootstrap lỗi | App logs, NetworkPolicy, peer config, cluster membership |
| Rollout đứng ở một ordinal | Pod update không Ready, data migration/registry/probe lỗi | `get pods` theo ordinal, `describe sts/pod`, app logs |
| Scale down rồi disk vẫn còn | PVC retention mặc định `Retain` | `get pvc/pv`, retention policy |
| Scale up lại thấy dữ liệu cũ | PVC tên ordinal đã có và được tái sử dụng | `data-<statefulset>-<ordinal>`, PVC status |
| Controller có 3 Pod nhưng database không HA | StatefulSet không tự cấu hình replication/leader | DB/operator health, replication status, backup |
| Pod 0 không Ready nên toàn bộ bootstrap đứng | Readiness yêu cầu đủ cluster trong khi `OrderedReady` tạo tuần tự | Pod readiness logic, `podManagementPolicy`, peer discovery |
| Mất quorum sau khi xóa hai member | Thiếu phối hợp ở tầng ứng dụng | Quorum status, leader election, fencing, phục hồi theo runbook |

### 11.3. Một tình huống điển hình: PVC Pending

Bạn chạy:

~~~bash
kubectl -n demo get pods -l app=webstore
kubectl -n demo get pvc -l app=webstore
~~~

và thấy Pod `webstore-0` Pending cùng PVC `data-webstore-0` Pending. Thay vì đổi `replicas` từ 3 xuống 1 hoặc xóa PVC, kiểm tra:

~~~bash
kubectl -n demo describe pvc data-webstore-0
kubectl get storageclass
kubectl -n demo describe pod webstore-0
~~~

Nếu không có default StorageClass, cần **cấu hình rõ StorageClass trong manifest lab** phù hợp cluster, hoặc để quản trị viên cung cấp storage. Nếu sự cố là WaitForFirstConsumer, xem sự phối hợp scheduler, zone và Events. Không sửa StorageClass/PV của workload khác để unblock một bài lab.

### 11.4. Một tình huống điển hình: DNS của ordinal chưa xuất hiện

Pod `ledger-1` vừa được tạo nhưng `nslookup ledger-1.ledger-headless.demo.svc.cluster.local` chưa có kết quả. Kiểm tra:

1. Service `ledger-headless` có đúng `clusterIP: None` không?
2. `spec.serviceName` của StatefulSet có trùng tên governing Service không?
3. Service selector có chọn đúng Pod và đúng namespace không?
4. EndpointSlice có địa chỉ phù hợp và điều kiện readiness thế nào?
5. Client có dùng đúng cluster domain không? DNS cache có trả kết quả âm còn TTL không?
6. Ứng dụng có đòi discovery trước Ready và cần thiết kế bootstrap với `publishNotReadyAddresses` không?

**Đừng vội kết luận StatefulSet không giữ danh tính**: tên Pod và DNS discovery là hai cơ chế phối hợp nhưng có độ trễ điều khiển và cache riêng.

## 12. Case study: PostgreSQL ba replica trên Kubernetes

Một nhóm muốn chạy cơ sở dữ liệu PostgreSQL gồm primary và các standby, cần lưu dữ liệu bền vững và tự phục hồi khi Pod lỗi. Họ dự kiến StatefulSet `pg` có ba Pod:

~~~text
pg-0   → PVC data-pg-0
pg-1   → PVC data-pg-1
pg-2   → PVC data-pg-2
~~~

Những điều StatefulSet **cung cấp**:

- Tên/ordinal Pod theo cấu trúc dự đoán được.
- DNS member qua governing headless Service khi cấu hình đúng.
- PVC riêng theo ordinal để gắn lại vào Pod thay thế.
- Thứ tự thao tác/rolling update ở cấp Pod.

Những điều StatefulSet **không cung cấp**:

- Tự chạy `initdb`, tạo user, xác định primary hay standby.
- Tự cấu hình streaming replication, replication slots và WAL retention.
- Tự chọn leader/primary và đảm bảo chỉ một primary được phép ghi.
- Tự thực hiện fencing để ngăn primary cũ tiếp tục ghi sau partition.
- Tự tạo một Service chỉ trỏ tới primary đúng.
- Tự backup/restore hay bảo đảm failover không mất dữ liệu.

**Hướng thiết kế phù hợp:** dùng một PostgreSQL operator đã được tổ chức kiểm thử, hoặc một giải pháp managed PostgreSQL, thay vì ghép một StatefulSet nginx-like rồi cho rằng database đã có HA. Ngay cả khi dùng operator, cần kiểm tra quorum/synchronous replication policy, backup/restore, recovery time và kết quả failover thực tế.

### 12.1. Khi `pg-1` bị xóa

StatefulSet có thể tạo lại `pg-1` và mount `data-pg-1`, nhưng standby vẫn cần:

1. Mở dữ liệu trên volume an toàn và chạy quy trình recovery.
2. Kết nối tới primary/cluster qua DNS và network policy phù hợp.
3. Catch up WAL/replication, hoặc rebuild nếu dữ liệu đã lỗi thời/không khôi phục được.
4. Chỉ báo Ready khi có thể tham gia hoạt động theo health contract của database.

StatefulSet quản lý **đối tượng Pod/PVC**, không thể tự xác minh tính nhất quán dữ liệu bên trong PostgreSQL.

### 12.2. Khi `pg-0` biến mất

Không được mặc định `pg-1` hoặc `pg-2` tự trở thành primary chỉ vì `pg-0` mang ordinal thấp nhất. **Vai trò primary** do thuật toán failover/operator quyết định. Nếu primary chuyển sang `pg-2`, client phải được định tuyến đến primary mới qua cơ chế Service/controller/operator thích hợp.

**Ghi nhớ:** *Stable identity* tạo địa chỉ/dữ liệu riêng để ứng dụng dễ quản lý member, còn *high availability* là bài toán khó hơn gồm replication, quorum, fencing, routing, monitoring và backup.

## 13. Những ngộ nhận thường gặp

**"StatefulSet giữ Pod IP không đổi."** Sai. Nó giữ **tên và ordinal**; Pod IP có thể đổi khi được tạo lại hoặc schedule sang node khác.

**"StatefulSet đảm bảo Pod UID được giữ nguyên."** Sai. Pod mới là đối tượng mới, có UID mới dù dùng lại tên `ledger-1`.

**"StatefulSet là Deployment cộng PVC."** Không đầy đủ. StatefulSet còn có danh tính ordinal, governing Service, controller trực tiếp và semantics ordered update/scale.

**"StatefulSet luôn chạy trên cùng một node."** Sai. Node có thể đổi nếu scheduler và topology storage cho phép; nếu dùng local PV, ngược lại có thể bị ràng buộc vào node cụ thể.

**"Headless Service là LoadBalancer tốt hơn cho database."** Sai. Headless trả địa chỉ endpoint để discovery, không cung cấp VIP load balancing theo cơ chế ClusterIP thường dùng; chọn đúng backend còn do client/app/operator.

**"Cứ có StatefulSet ba replica là database đã nhân ba dữ liệu."** Sai. Ba PVC riêng không tự đồng bộ dữ liệu; replication là trách nhiệm ứng dụng.

**"StatefulSet tự bầu leader-0."** Sai. Ordinal không phải vai trò primary/leader; leader election cần logic ứng dụng/consensus.

**"Xóa Pod là mất PVC."** Không theo mặc định khi chỉ thay một Pod, nếu PVC còn và backend hoạt động. Nhưng không nên dùng điều này thay backup.

**"Xóa StatefulSet chắc chắn xóa hết disk."** Sai theo chính sách mặc định giữ PVC; cũng có cơ chế retention cấu hình khác. Phải kiểm tra chính sách và resource thật.

**"`ReadWriteOnce` có nghĩa mỗi PVC chỉ cho đúng một Pod."** Sai. Đây là access mode **ở mức node** trong semantics Kubernetes. Cần `ReadWriteOncePod` khi điều kiện hỗ trợ và muốn giới hạn cấp Pod.

**"`podManagementPolicy: Parallel` khiến rolling update tất cả Pod đồng thời."** Sai. Nó ảnh hưởng hành vi scale/tạo/xóa, không thay thế các quy tắc update của StatefulSet.

**"Rollback image tự rollback dữ liệu trong PVC."** Sai. PVC chứa dữ liệu thật; migration/format thay đổi cần kế hoạch restore/downgrade riêng.

**"Pod Running có nghĩa database đã sẵn sàng phục vụ và đủ quorum."** Sai. Cần readiness, trạng thái cluster membership và metric nghiệp vụ.

## 14. Bài tập và câu hỏi tự kiểm tra

### Bài tập 1 — Xác định danh tính Pod và PVC

Một StatefulSet `orders-db` có `replicas: 4` và volumeClaimTemplate tên `data`. Khi dùng ordinal mặc định, bốn Pod và bốn PVC có tên gì?

**Gợi ý đáp án:** Pod: `orders-db-0`, `orders-db-1`, `orders-db-2`, `orders-db-3`. PVC: `data-orders-db-0`, `data-orders-db-1`, `data-orders-db-2`, `data-orders-db-3`.

### Bài tập 2 — Pod bị thay, thứ gì đổi?

Pod `orders-db-1` bị xóa rồi StatefulSet tạo lại. Những thuộc tính nào có thể khác và những thuộc tính nào được kỳ vọng ổn định?

**Gợi ý đáp án:** **Tên Pod/ordinal** ổn định; PVC ordinal có thể được tái sử dụng theo retention mặc định. **UID, IP, container ID, node và kết nối đang mở** không được bảo đảm giữ nguyên.

### Bài tập 3 — Tên DNS từng member

StatefulSet `broker` ở namespace `messaging` có `serviceName: broker-peers`. Giả sử cluster domain là `cluster.local`, tên DNS thành viên ordinal 2 là gì?

**Gợi ý đáp án:** `broker-2.broker-peers.messaging.svc.cluster.local`, khi governing headless Service và endpoint/DNS được cấu hình đúng.

### Bài tập 4 — Vì sao chỉ có Pod 0?

StatefulSet `zk` có ba replica nhưng chỉ thấy `zk-0`, và `zk-0` chưa Ready vì chương trình đợi cả ba member. Có gì cần xem xét?

**Gợi ý đáp án:** Mặc định `OrderedReady` có thể chờ `zk-0` Ready trước khi tạo ordinal tiếp theo. Phải thiết kế bootstrap/readiness phù hợp; trong ứng dụng có khả năng tự bootstrap đồng thời, cân nhắc `podManagementPolicy: Parallel` và cấu hình peer discovery, không bật tùy tiện trên hệ thống thật.

### Bài tập 5 — Chọn controller

Một HTTP API có 6 replica, session nằm trong Redis managed, mỗi replica có thể thay thế nhau. Một hệ thống broker gồm 3 member phải có định danh riêng và disk riêng. Chọn controller nào?

**Gợi ý đáp án:** HTTP API thường dùng **Deployment**. Broker có thể dùng **StatefulSet**, nhưng cần cấu hình replication/cluster membership và operator khi phù hợp.

### Bài tập 6 — Scale down và PVC

StatefulSet `ledger` có bốn Pod/claim. Scale từ 4 xuống 2 theo chính sách PVC retention mặc định. Pod và PVC nào được kỳ vọng còn?

**Gợi ý đáp án:** Pod `ledger-0` và `ledger-1` tiếp tục tồn tại. Các PVC của ordinal 2 và 3 **được giữ lại theo mặc định**, cùng các PVC của ordinal 0 và 1, nếu không có chính sách/custom controller khác xóa chúng.

### Bài tập 7 — Phân biệt retention và reclaim

Một StatefulSet đặt `whenScaled: Delete`, PV tương ứng có `persistentVolumeReclaimPolicy: Retain`. Khi scale down, có thể xảy ra điều gì?

**Gợi ý đáp án:** StatefulSet có thể yêu cầu xóa PVC của ordinal bị giảm; PV/backend có thể **được giữ lại** do reclaim policy `Retain`. Không thể kết luận disk cloud chắc chắn đã bị xóa chỉ vì PVC không còn.

### Bài tập 8 — RollingUpdate partition

StatefulSet `search` có ba replica (ordinal 0, 1, 2), thay image mới và đặt `rollingUpdate.partition: 2`. Thành viên nào có thể được cập nhật theo revision mới?

**Gợi ý đáp án:** Chỉ **ordinal 2** thuộc phạm vi cập nhật; ordinal 0 và 1 ở revision cũ. Cần kiểm tra compatibility và giảm partition có kiểm soát trước khi cập nhật tiếp.

### Bài tập 9 — Có ba PVC thì có HA?

Một database StatefulSet có ba Pod và ba PVC, nhưng không cấu hình replication. Node chứa `db-0` và volume của nó hỏng. Hai Pod còn lại có tự giữ được dữ liệu của db-0 không?

**Gợi ý đáp án:** **Không thể giả định.** PVC riêng không nhân bản dữ liệu. Cần replication, recovery và backup được thiết kế/kiểm thử riêng.

### Bài tập 10 — DNS chưa có record

Pod `db-1` được tạo và còn NotReady. Client truy vấn tên riêng của nó nhưng không thấy IP. Có ít nhất bốn điểm cần kiểm tra nào?

**Gợi ý đáp án:** Governing Service có phải headless, `spec.serviceName` khớp không, Service selector/namespace đúng không, EndpointSlice/readiness thế nào, cluster domain và DNS cache; với bootstrap cần cân nhắc `publishNotReadyAddresses` theo semantics ứng dụng.

### Bài tập 11 — PVC Pending

Sau khi áp dụng StatefulSet, `data-webstore-0` Pending và `webstore-0` chưa chạy. Bạn nên kiểm tra gì trước?

**Gợi ý đáp án:** `kubectl describe pvc`, StorageClass/default storage, `WaitForFirstConsumer`, PV capacity/access mode, CSI events và node/zone constraints. Không sửa ReplicaSet vì StatefulSet không tạo ReplicaSet.

### Bài tập 12 — Leader khác ordinal 0

Ứng dụng dùng Raft bầu `ledger-2` làm leader sau failover, dù `ledger-0` vẫn tồn tại. Đây có phải lỗi StatefulSet?

**Gợi ý đáp án:** Không. Ordinal ổn định **không quyết định leader**. Vai trò leader do cơ chế consensus/failover của ứng dụng; client routing phải theo nguồn xác định leader hiện tại.

## 15. Checklist triển khai StatefulSet an toàn

Trước khi tạo:

- [ ] Đã xác định **vì sao cần identity theo ordinal**, thay vì chỉ vì ứng dụng "có database".
- [ ] Đã chọn đúng context, namespace và nguồn cấu hình GitOps/IaC; có quyền RBAC cần thiết.
- [ ] `spec.selector` khớp nhãn Pod template và không xung đột với controller khác.
- [ ] `spec.serviceName` trùng governing **headless Service** đã tạo, cùng namespace.
- [ ] Đã xác định client cần **DNS từng member** hay một Service logic tới primary/reader.
- [ ] Có StorageClass/PV phù hợp, `accessModes`, capacity, IOPS, topology và backup.
- [ ] Đã hiểu chính sách **PVC retention** và **PV reclaim** khi scale down/xóa.
- [ ] Ứng dụng/operator có replication/quorum/failover/backup thực sự nếu yêu cầu HA.
- [ ] Readiness/startup/liveness phản ánh quá trình bootstrap/recovery, tránh deadlock `OrderedReady`.
- [ ] Có resource requests/limits, node topology và kế hoạch graceful shutdown phù hợp.

Trong vận hành:

- [ ] Theo dõi Pod **theo ordinal**, không chỉ tổng `replicas`.
- [ ] Kiểm tra PVC của đúng ordinal, tình trạng `Bound`, mount và storage health.
- [ ] Kiểm tra EndpointSlice, DNS readiness, network policy và khả năng tìm peer.
- [ ] Biết ảnh hưởng của `OrderedReady` / `Parallel` và `RollingUpdate` / `OnDelete`.
- [ ] Có runbook nâng cấp, partition/rollback với compatibility của data format.
- [ ] Trước khi xóa Pod, xác minh quorum, vai trò leader và quyền sở hữu volume.
- [ ] Không tự ý xóa PVC/finalizer để xử lý Pod Pending hoặc rollout kẹt.
- [ ] Ghi nhận resource còn sau scale down/xóa StatefulSet để tránh chi phí disk mồ côi.
- [ ] Đánh giá sức khỏe **ứng dụng/dữ liệu**, không chỉ số Pod Running/Ready.

## 16. Tổng kết

StatefulSet giải quyết bài toán mà Deployment không đặt làm ưu tiên: **mỗi replica có danh tính logic ổn định**. StatefulSet tạo Pod theo ordinal dự đoán được, liên kết danh tính mạng thông qua governing Service và có thể cấp PVC riêng từ `volumeClaimTemplates`. Khi Pod bị thay thế, **tên/ordinal và PVC** có thể được tái sử dụng, còn **Pod UID, IP, node, RAM và connection** không được bảo đảm giữ nguyên.

| Tính chất | StatefulSet cung cấp | Phần vẫn phải thiết kế riêng |
| --- | --- | --- |
| **Stable identity** | Pod name/ordinal, DNS logic qua headless Service | DNS cache, peer discovery/reconnect |
| **Storage per member** | PVC theo ordinal, cơ chế retention | Backup/restore, replication, data integrity, PV/CSI |
| **Ordered lifecycle** | `OrderedReady`/`Parallel` ở phạm vi tương ứng | Bootstrap/quorum, graceful shutdown và fencing |
| **Rolling update** | Cập nhật theo ordinal, partition/OnDelete | Compatibility phiên bản, migration dữ liệu và quy trình phục hồi |
| **Desired state** | Duy trì số Pod mong muốn và danh tính | Hiểu sức khỏe, vai trò và khả năng phục vụ của từng member |

**Chọn StatefulSet khi ứng dụng thật sự cần tên mạng hoặc storage gắn chặt với từng thành viên.** Chọn Deployment khi các replica có thể thay thế nhau; chọn Job cho công việc hữu hạn. Đối với database/broker phức tạp, hãy sử dụng operator hoặc giải pháp managed đã được kiểm thử và xây dựng kế hoạch backup, quorum, failover và rollback phù hợp. Như vậy bạn khai thác được lợi ích của Kubernetes về điều phối trạng thái mong muốn mà không nhầm **định danh Pod ổn định** với **tính bền vững dữ liệu hay tính sẵn sàng cao tự động**.
