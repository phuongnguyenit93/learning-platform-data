# Quản lý danh tính, đăng ký và thông tin sức khỏe của nút

Trong một cluster Kubernetes, **node (nút)** là máy vật lý hoặc máy ảo cung cấp tài nguyên để chạy Pod. Control plane cần biết máy nào đang tham gia cluster, máy đó được nhận diện bằng danh tính nào, có đủ điều kiện nhận workload hay không và trạng thái sức khỏe gần nhất ra sao. Kubelet trên mỗi node trao đổi với Kubernetes API để đăng ký node, gửi thông tin trạng thái và duy trì tín hiệu hoạt động.

Ba việc này liên quan chặt chẽ nhưng có ý nghĩa khác nhau:

- **Danh tính node** xác định tiến trình kubelet đang kết nối với API server là node nào và được phép thao tác những tài nguyên nào.
- **Đăng ký node** tạo hoặc cập nhật đối tượng Node trong API để cluster có thể quản lý máy đó.
- **Thông tin sức khỏe node** cho biết node đang báo cáo trạng thái nào, còn gửi heartbeat hay không và có điều kiện phù hợp để nhận workload hay không.

Hiểu đúng ba phần giúp người vận hành phân biệt một máy chưa tham gia cluster, một node đã đăng ký nhưng chưa sẵn sàng và một node từng hoạt động nhưng đã mất liên lạc.

## 1. Node trong kiến trúc cluster

Node là đơn vị máy tính mà scheduler có thể chọn để chạy Pod. Mỗi node thường có kubelet, container runtime và các thành phần mạng hoặc lưu trữ cần thiết cho workload. Kubelet là agent chịu trách nhiệm đăng ký node, nhận Pod được gán vào node và báo cáo trạng thái về control plane. Container runtime thực hiện việc chạy container theo yêu cầu của kubelet.

Trong API Kubernetes, mỗi máy tham gia cluster được biểu diễn bằng một đối tượng **Node**. Đối tượng này chứa metadata, cấu hình và trạng thái của máy. Node object là bản ghi quản lý trong API; nó không phải bản thân máy vật lý hay máy ảo. Việc xóa một Node object không tự động tắt hoặc xóa máy bên dưới.

Một luồng tổng quát:

~~~mermaid
flowchart TD
    A["Máy vật lý hoặc máy ảo được cấp phát"] --> B["Kubelet khởi động với cấu hình và thông tin xác thực"]
    B --> C["Xác thực với Kubernetes API"]
    C --> D["Đăng ký hoặc cập nhật đối tượng Node"]
    D --> E["Kubelet gửi Node Status và gia hạn Lease"]
    E --> F["Control plane theo dõi điều kiện và heartbeat"]
    F --> G["Scheduler đánh giá tài nguyên, label và taint"]
    G --> H["Pod được gán vào node phù hợp"]
~~~

Node có thể ở trạng thái tồn tại trong API nhưng chưa nhận workload. Ví dụ, node có thể đang được đánh dấu **unschedulable**, chưa báo **Ready**, thiếu tài nguyên hoặc có taint mà Pod không tolerates. Vì vậy, chỉ nhìn thấy tên node trong kết quả **kubectl get nodes** chưa đủ để kết luận node đã sẵn sàng phục vụ ứng dụng.

## 2. Danh tính của node

### 2.1. Tên node và danh tính kubelet

Mỗi node cần có một tên duy nhất trong cluster. Tên này thường được dùng làm tên của Node object và gắn với danh tính mà kubelet sử dụng khi gọi Kubernetes API.

Trong cấu hình xác thực phổ biến, kubelet dùng client certificate có Common Name theo dạng:

- **system:node:&lt;nodeName&gt;** là danh tính người dùng của kubelet.
- **system:nodes** là nhóm mà danh tính node thuộc về.

Ví dụ, kubelet trên máy **worker-a** có thể được xác thực với danh tính **system:node:worker-a**. Danh tính đó phải khớp với tên Node object mà kubelet được phép đại diện. Nếu chứng chỉ xác định **worker-a** nhưng kubelet lại đăng ký với tên **worker-b**, quá trình xác thực hoặc phân quyền có thể thất bại.

Tên node cần ổn định trong suốt vòng đời tham gia cluster. Nếu máy được thay thế bằng một máy mới, đội vận hành cần xử lý danh tính và đối tượng Node theo quy trình thay thế rõ ràng, tránh để hai máy cùng sử dụng một danh tính.

### 2.2. Chứng chỉ và quá trình xác thực

Kubernetes API server cần xác thực kết nối từ kubelet trước khi cho phép kubelet đăng ký hoặc cập nhật trạng thái node. Cấu hình cluster thường dùng client certificate được ký bởi CA mà API server tin cậy.

Một cách khởi tạo thường gặp là **TLS bootstrapping**:

1. Máy mới được cài kubelet và cấu hình endpoint của API server.
2. Kubelet dùng thông tin xác thực bootstrap ban đầu, chẳng hạn bootstrap token được cấp có giới hạn, để kết nối.
3. Kubelet gửi CertificateSigningRequest (CSR) để xin client certificate cho danh tính node.
4. CSR được một quy trình phê duyệt hợp lệ chấp thuận và chứng chỉ được ký.
5. Kubelet sử dụng client certificate để xác thực trong các lần kết nối tiếp theo.

Cách phê duyệt CSR phụ thuộc cấu hình và chính sách của cluster. Một số cluster có bộ điều khiển tự động phê duyệt các yêu cầu phù hợp với quy tắc đã thiết lập; cluster khác yêu cầu người quản trị xem xét. Với CSR đang chờ, cần kiểm tra requester, signer, nhóm và mục đích trước khi phê duyệt. Không nên phê duyệt hàng loạt CSR chỉ để làm node chuyển sang Ready.

Kubelet cũng có thể được cấu hình để luân chuyển client certificate khi chứng chỉ gần hết hạn. Việc rotation giúp giảm nguy cơ một chứng chỉ dài hạn bị sử dụng vô thời hạn, nhưng cần bảo đảm cơ chế cấp và phê duyệt chứng chỉ hoạt động đúng.

Trong các dịch vụ Kubernetes được quản lý, nhà cung cấp có thể tự động hóa một phần hoặc toàn bộ bootstrap và rotation. Người vận hành vẫn cần hiểu kết quả cần có: mỗi kubelet có danh tính riêng, chứng chỉ hợp lệ và quyền tối thiểu cần thiết.

### 2.3. Phân quyền dành cho node

Xác thực cho biết kubelet là ai; authorization quyết định kubelet được làm gì. Kubernetes có **Node authorizer** để giới hạn quyền của danh tính node đối với các tài nguyên cần thiết cho Pod được gán vào chính node đó. Cơ chế **NodeRestriction admission** bổ sung giới hạn đối với các thay đổi mà kubelet được phép thực hiện trên Node object và Pod.

Những cơ chế này giúp tránh việc một kubelet bị xâm nhập có thể tùy ý đọc dữ liệu của workload trên mọi node hoặc tự thay đổi thông tin của node khác. Cluster cần bật và cấu hình các cơ chế phù hợp; chỉ đặt tên người dùng theo dạng **system:node:...** không tự tạo ra toàn bộ ranh giới bảo vệ.

Danh tính node cũng khác với ServiceAccount của ứng dụng:

| Danh tính | Đại diện cho | Ví dụ phạm vi sử dụng |
|---|---|---|
| Danh tính kubelet/node | Agent quản lý một máy trong cluster. | Đăng ký node, báo cáo trạng thái và truy cập tài nguyên cần thiết cho Pod được gán vào node đó. |
| ServiceAccount | Một tiến trình hoặc workload chạy trong cluster. | Pod gọi Kubernetes API hoặc dịch vụ khác bằng quyền được cấp cho ServiceAccount. |
| Người dùng hoặc nhóm quản trị | Người vận hành hoặc hệ thống quản lý cluster. | Tạo tài nguyên, phê duyệt CSR, gắn nhãn node hoặc thực hiện bảo trì theo RBAC. |

Không dùng chung client certificate hoặc private key của kubelet giữa nhiều máy. Nếu nhiều máy cùng sử dụng một danh tính, control plane khó xác định chính xác máy nào đang thực hiện thao tác và việc thu hồi quyền của một máy có thể ảnh hưởng đến các máy còn lại.

## 3. Đăng ký node vào cluster

### 3.1. Đăng ký tự động và đăng ký trước

Khi kubelet khởi động, nó có thể tự đăng ký Node object với API server nếu được bật chức năng đăng ký node và có đủ quyền. Trong cấu hình kubelet thông dụng, hành vi này được điều khiển bởi tùy chọn **--register-node** (thường mặc định bật). Kubelet có thể gửi tên node, địa chỉ, nhãn, taint ban đầu và thông tin phần cứng hoặc phần mềm.

Một số môi trường tạo Node object trước bằng công cụ quản trị hoặc hệ thống cấp phát hạ tầng. Kubelet sau đó kết nối và cập nhật trạng thái cho đối tượng đã có. Cả hai cách đều cần bảo đảm tên node và danh tính kubelet khớp nhau.

Việc đăng ký thường diễn ra theo trình tự:

1. Cấp phát máy và cài đặt kubelet cùng container runtime.
2. Cấu hình địa chỉ API server, tên node, thông tin mạng và thông tin xác thực bootstrap.
3. Kubelet xác thực với API server; nếu cần, thực hiện quy trình CSR để nhận client certificate.
4. Kubelet tạo Node object hoặc bắt đầu cập nhật Node object đã được chuẩn bị trước.
5. Kubelet gửi Node Status và gia hạn Lease để control plane biết node còn liên lạc.
6. Các thành phần điều khiển đánh giá điều kiện node; scheduler chỉ chọn node khi các ràng buộc và trạng thái cho phép.

**Đăng ký thành công chưa đồng nghĩa node Ready.** Node object có thể được tạo trước khi container runtime hoạt động đúng, mạng Pod sẵn sàng hoặc kubelet báo cáo đủ điều kiện. Khi điều tra lỗi, cần tách bước xác thực, bước tạo Node object và bước chuyển sang trạng thái sẵn sàng.

### 3.2. Các trường thông tin quan trọng của Node object

Node object có ba nhóm thông tin chính:

- **Metadata**: tên, UID, labels, annotations và thời điểm tạo.
- **Spec**: thông tin điều khiển như **providerID**, **podCIDR**, taints và **unschedulable**.
- **Status**: thông tin kubelet hoặc thành phần tích hợp báo cáo, như địa chỉ, tài nguyên, phiên bản phần mềm và conditions.

Một số trường thường được dùng khi vận hành:

| Trường | Ý nghĩa | Cách sử dụng |
|---|---|---|
| **metadata.name** | Tên duy nhất của node trong API. | Đối chiếu với danh tính kubelet và lệnh quản trị. |
| **metadata.labels** | Nhãn mô tả thuộc tính hoặc nhóm node. | Dùng trong **nodeSelector**, node affinity và quy tắc phân nhóm. |
| **spec.providerID** | Định danh máy trong hạ tầng của nhà cung cấp, nếu có. | Liên kết Node object với VM hoặc instance tương ứng. |
| **spec.taints** | Ràng buộc việc đặt Pod lên node. | Ngăn workload không phù hợp được lập lịch nếu không có toleration. |
| **spec.unschedulable** | Cho biết node có bị đánh dấu không nhận Pod mới qua scheduling thông thường hay không. | Dùng trong cordon và quy trình bảo trì. |
| **status.addresses** | Các địa chỉ như Hostname, InternalIP hoặc ExternalIP. | Kiểm tra địa chỉ mà cluster nhận diện cho node. |
| **status.capacity** | Tổng dung lượng tài nguyên node báo cáo. | Thể hiện năng lực tổng thể, ví dụ CPU, memory và số Pod tối đa. |
| **status.allocatable** | Phần tài nguyên có thể cấp cho workload sau khi dành chỗ cho hệ thống. | Scheduler dùng để đánh giá khả năng đặt Pod. |
| **status.conditions** | Các điều kiện sức khỏe và khả năng hoạt động. | Nhận biết Ready, áp lực tài nguyên hoặc vấn đề mạng. |
| **status.nodeInfo** | Thông tin hệ điều hành, kiến trúc, kernel, kubelet và container runtime. | Hỗ trợ tương thích, kiểm tra phiên bản và chẩn đoán. |

Labels là metadata phục vụ phân loại và scheduling, không phải bằng chứng xác thực danh tính. Không nên đưa token, địa chỉ bí mật, thông tin cá nhân hoặc dữ liệu nhạy cảm vào label hay annotation vì các đối tượng này có thể được nhiều người hoặc workload có quyền đọc API quan sát.

### 3.3. Labels, taints và khả năng nhận workload

Labels giúp mô tả node, ví dụ nhóm phần cứng, vùng triển khai hoặc vai trò workload. Pod có thể yêu cầu node có label cụ thể thông qua **nodeSelector** hoặc node affinity.

Taints thể hiện ràng buộc ở phía node. Khi node có taint phù hợp, Pod cần khai báo toleration tương ứng mới có thể được lập lịch lên node đó. Toleration chỉ cho phép Pod chịu được taint; nó không bảo đảm scheduler sẽ chọn node đó hoặc node có đủ tài nguyên.

Ví dụ, đội vận hành có thể gắn label **workload=compute** cho nhóm node tính toán và cấu hình Pod cần label đó. Một nhóm node dành cho workload đặc biệt có thể được bảo vệ bằng taint để Pod thông thường không tự động chạy lên.

Cần phân biệt ba khái niệm:

- Label mô tả node và hỗ trợ chọn node.
- Taint tạo rào cản scheduling hoặc eviction theo hiệu ứng được chỉ định.
- **unschedulable** ngăn scheduler đặt Pod mới theo cách scheduling thông thường, thường được bật bằng **kubectl cordon**.

Không dùng label thay cho taint nếu mục tiêu là ngăn Pod không phù hợp chạy trên node. Pod không có **nodeSelector** vẫn có thể được đặt lên node chỉ mang label; taint mới tạo rào cản cần toleration.

## 4. Thông tin sức khỏe và heartbeat của node

### 4.1. Node Status và các condition

Kubelet định kỳ cập nhật **status** của Node object. Trong đó, **conditions** thể hiện các điều kiện mà control plane dùng để đánh giá node. Một số condition thường gặp:

| Condition | Ý nghĩa khi trạng thái là **True** |
|---|---|
| **Ready** | Node được kubelet báo là sẵn sàng nhận workload theo điều kiện hoạt động của node. |
| **MemoryPressure** | Node đang chịu áp lực về bộ nhớ. |
| **DiskPressure** | Node đang chịu áp lực về dung lượng hoặc inode của đĩa. |
| **PIDPressure** | Node đang chịu áp lực về số lượng process ID. |
| **NetworkUnavailable** | Mạng của node chưa được cấu hình đúng hoặc đang được báo là không khả dụng theo cơ chế tích hợp tương ứng. |

Condition thường đi kèm **status**, **lastHeartbeatTime**, **lastTransitionTime**, **reason** và **message**. Các trường này giúp xác định tình trạng được báo cáo, thời điểm cập nhật và nguyên nhân mà thành phần báo cáo cung cấp.

**Ready=True** là tín hiệu ở cấp node. Nó không chứng minh mọi Pod trên node đều Ready, mọi ứng dụng đều xử lý nghiệp vụ đúng hoặc mọi dependency đều hoạt động. Tương tự, **Ready=False** không tự chỉ ra nguyên nhân duy nhất; cần đọc **reason**, **message**, events và log kubelet hoặc runtime để tìm nguyên nhân cụ thể.

### 4.2. Lease và heartbeat

Để theo dõi việc node còn liên lạc, Kubernetes sử dụng đối tượng **Lease** trong namespace **kube-node-lease**. Mỗi node thường có một Lease mang tên node đó. Kubelet gia hạn Lease định kỳ; thời điểm gia hạn gần nhất giúp control plane nhận biết node còn gửi heartbeat.

Node Status và Lease bổ sung cho nhau:

- Node Status chứa nhiều thông tin chi tiết về tài nguyên, địa chỉ, phiên bản và conditions.
- Lease là tín hiệu heartbeat gọn nhẹ, được cập nhật thường xuyên để control plane phát hiện node mất liên lạc.

Khi control plane không nhận được heartbeat trong khoảng thời gian được cấu hình, node controller có thể chuyển condition Ready sang **Unknown** và thêm taint báo node không thể tiếp cận. Nếu kubelet vẫn liên lạc được nhưng báo lỗi vận hành, node có thể có **Ready=False** cùng reason giải thích.

Mất heartbeat có thể xuất phát từ nhiều nguyên nhân: máy tắt, kubelet dừng, API server không thể truy cập, mạng bị phân đoạn hoặc thông tin xác thực hết hạn. Vì vậy, trạng thái Unknown cho biết control plane không nhận được thông tin mới đáng tin cậy; nó không khẳng định phần cứng đã hỏng.

### 4.3. Node pressure và eviction

Kubelet theo dõi áp lực tài nguyên trên node. Khi bộ nhớ, dung lượng đĩa, inode hoặc số process tiến gần ngưỡng eviction đã cấu hình, kubelet có thể báo condition pressure và thực hiện eviction để bảo vệ node.

Kubernetes cũng sử dụng taint tương ứng, chẳng hạn **node.kubernetes.io/memory-pressure** hoặc **node.kubernetes.io/disk-pressure**, để scheduler tránh đặt thêm workload không phù hợp lên node đang chịu áp lực. Tác động cụ thể phụ thuộc loại taint, toleration và chính sách của cluster.

**capacity** và **allocatable** cũng cần được hiểu đúng. Capacity là tổng tài nguyên node báo cáo; allocatable là phần tài nguyên có thể phân bổ cho Pod sau khi dành phần cần thiết cho hệ thống. Pod khai báo requests quá lớn có thể không được lập lịch dù nhìn vào dung lượng vật lý thấy node vẫn còn tài nguyên. Ngược lại, requests quá thấp có thể khiến scheduler đặt quá nhiều workload lên cùng node, làm tăng nguy cơ tranh chấp và eviction.

Eviction là biện pháp bảo vệ node khi có áp lực, không phải cơ chế sửa lỗi ứng dụng. Ứng dụng vẫn cần khai báo requests/limits phù hợp, xử lý tín hiệu dừng, lưu trạng thái bền vững và có khả năng khởi động lại an toàn.

## 5. Từ trạng thái node đến quyết định của cluster

Scheduler sử dụng nhiều thông tin của node để quyết định Pod có thể chạy ở đâu:

1. **Trạng thái sẵn sàng**: node không ở tình trạng bị đánh dấu NotReady hoặc không thể tiếp cận.
2. **Tài nguyên**: allocatable còn đủ đáp ứng requests của Pod.
3. **Labels và affinity**: node đáp ứng yêu cầu lựa chọn hoặc phân tán.
4. **Taints và tolerations**: Pod chịu được các taint đang áp dụng.
5. **Trạng thái scheduling**: node không bị cordon hoặc đánh dấu unschedulable.

Node có thể vẫn chứa Pod đang chạy dù được cordon. Cordon chỉ ngăn scheduler đặt Pod mới theo cơ chế scheduling thông thường. Để bảo trì và di chuyển workload, người vận hành thường dùng drain để yêu cầu di dời Pod phù hợp trước khi thao tác trên máy.

Một quy trình bảo trì thường có dạng:

~~~mermaid
flowchart TD
    A["Kiểm tra node và workload đang chạy"] --> B["Cordon: ngừng nhận Pod mới"]
    B --> C["Drain: eviction các Pod có thể di dời"]
    C --> D["Bảo trì hoặc thay thế máy"]
    D --> E["Xác minh kubelet, runtime, mạng và heartbeat"]
    E --> F["Uncordon: cho phép scheduling trở lại"]
~~~

Lệnh minh họa:

~~~bash
# Xem trạng thái và địa chỉ các node
kubectl get nodes -o wide

# Xem chi tiết một node
kubectl describe node worker-a

# Ngừng scheduler đặt Pod mới lên node
kubectl cordon worker-a

# Di dời các Pod phù hợp trước khi bảo trì
kubectl drain worker-a --ignore-daemonsets

# Sau bảo trì, cho phép node nhận workload mới
kubectl uncordon worker-a
~~~

**kubectl drain** có thể bị ảnh hưởng bởi PodDisruptionBudget, Pod do DaemonSet quản lý, Pod dùng local storage hoặc các ràng buộc khác. Cần xem trước những Pod sẽ bị eviction và xác nhận workload còn đủ replica ở node khác. Tùy môi trường, lệnh drain có thể cần thêm tùy chọn phù hợp; không nên thêm tùy chọn bỏ qua bảo vệ dữ liệu hoặc disruption chỉ để lệnh chạy qua.

## 6. Chẩn đoán các tình huống thường gặp

Khi node không hoạt động như mong đợi, nên xác định lỗi thuộc bước nào: xác thực, đăng ký, heartbeat, tài nguyên hay scheduling.

| Triệu chứng | Khả năng cần kiểm tra | Hướng kiểm tra |
|---|---|---|
| Máy mới không xuất hiện trong **kubectl get nodes** | Kubelet chưa chạy, sai API endpoint, lỗi DNS/mạng, bootstrap credential hoặc CSR chưa được xử lý. | Kiểm tra log kubelet, cấu hình kết nối API, CSR và sự kiện phía control plane. |
| Node object có nhưng **Ready=False** | Container runtime, kubelet, mạng node, disk/memory pressure hoặc cấu hình hệ thống. | Dùng **kubectl describe node**, đọc conditions, events và log kubelet/runtime. |
| Node chuyển sang **Unknown** | Lease hoặc Node Status không được gia hạn; có thể mất mạng hoặc kubelet dừng. | Kiểm tra Lease, kết nối hai chiều đến API server, thời điểm heartbeat và trạng thái máy. |
| CSR ở trạng thái Pending | Yêu cầu chưa được quy trình phê duyệt xử lý. | Kiểm tra requester, signer, subject và chính sách cấp chứng chỉ trước khi approve. |
| Node Ready nhưng Pod Pending | Thiếu allocatable, taint không được tolerates, affinity hoặc quota. | Đọc events của Pod và đối chiếu requests với node labels/taints. |
| Node báo MemoryPressure hoặc DiskPressure | Workload tiêu thụ tài nguyên cao, log hoặc image chiếm đĩa, ngưỡng eviction. | Kiểm tra metrics, dung lượng filesystem, inode, requests/limits và tiến trình trên máy. |
| Node cũ vẫn tồn tại sau khi máy đã bị thay thế | Node object cũ chưa được dọn hoặc máy mới dùng tên không đúng quy trình. | Đối chiếu providerID, UID, địa chỉ và inventory hạ tầng trước khi xóa đối tượng cũ. |

Một số lệnh hữu ích:

~~~bash
# Danh sách CSR và trạng thái phê duyệt
kubectl get csr

# Xem các Lease được gia hạn trong namespace dành cho node
kubectl get leases -n kube-node-lease

# Xem Pod đang được gán vào node cụ thể
kubectl get pods -A -o wide --field-selector spec.nodeName=worker-a

# Xem sự kiện gần đây trong cluster
kubectl get events -A --sort-by=.lastTimestamp
~~~

Trên máy Linux, người vận hành có thể kiểm tra dịch vụ kubelet và container runtime bằng công cụ quản lý dịch vụ của hệ điều hành, ví dụ **systemctl status kubelet** và log tương ứng. Tên dịch vụ hoặc cách xem log có thể khác giữa các bản phân phối và môi trường Kubernetes được quản lý.

### 6.1. Phân biệt Ready, Running và khả năng phục vụ

Ba tín hiệu thường bị nhầm lẫn:

- **Node Ready**: node được control plane xem là đủ điều kiện hoạt động theo trạng thái kubelet báo cáo.
- **Pod Running**: Pod đã được gán node và có ít nhất một container đang chạy hoặc đang khởi động theo trạng thái vòng đời.
- **Pod Ready**: các điều kiện readiness của Pod đã đạt, nên Pod có thể được đưa vào nhóm endpoint phục vụ tương ứng.

Một node Ready có thể chứa Pod Pending do thiếu tài nguyên hoặc Pod không Ready do lỗi ứng dụng. Một Pod Running có thể chưa phục vụ traffic. Vì vậy, cần kiểm tra đúng lớp trạng thái thay vì suy ra sức khỏe của ứng dụng từ sức khỏe node.

## 7. Thực hành quản lý node an toàn

Một quy trình quản lý node đáng tin cậy cần duy trì danh tính rõ ràng và thông tin sức khỏe có thể kiểm chứng:

- Cấp một danh tính và chứng chỉ riêng cho từng kubelet; bảo vệ private key và giới hạn thời hạn bootstrap credential.
- Duy trì tên node ổn định, duy nhất và khớp với danh tính trong chứng chỉ.
- Bật cơ chế authorization và admission phù hợp để kubelet chỉ thao tác tài nguyên thuộc phạm vi node của nó.
- Theo dõi Lease, Node conditions, sự kiện và mức sử dụng tài nguyên; cảnh báo khi heartbeat ngừng hoặc node chuyển sang pressure.
- Dùng labels và taints có quy ước rõ ràng; không đưa bí mật vào metadata.
- Dùng cordon và drain theo kế hoạch khi bảo trì; kiểm tra PodDisruptionBudget, replica và dữ liệu cục bộ trước khi eviction.
- Khi thay máy, đối chiếu Node object với inventory hoặc providerID để tránh nhầm máy mới với máy cũ.
- Xóa Node object cũ sau khi máy tương ứng đã được decommission theo quy trình hạ tầng. Nếu máy vẫn hoạt động và kubelet còn quyền đăng ký, nó có thể tạo lại Node object.

Đối với CSR, chỉ phê duyệt yêu cầu có nguồn gốc và danh tính đã được xác minh. Việc tự động chấp thuận mọi CSR có thể cho phép một máy không được phép gia nhập cluster hoặc mạo danh node khác.

## 8. Câu hỏi tự kiểm tra

1. Vì sao Node object tồn tại trong API chưa đủ để kết luận máy đã Ready?
2. Tên node trong chứng chỉ kubelet cần liên hệ thế nào với **metadata.name** của Node object?
3. TLS bootstrapping dùng CSR để giải quyết bước nào trong quá trình tham gia cluster?
4. Node authorizer và NodeRestriction góp phần giới hạn quyền của kubelet ra sao?
5. Node Status và Lease khác nhau thế nào trong việc cung cấp thông tin sức khỏe và heartbeat?
6. Khi node chuyển sang Unknown, cần kiểm tra những thành phần nào trước khi kết luận máy đã hỏng?
7. Vì sao cordon không giống drain, và vì sao drain cần xem xét PodDisruptionBudget?
8. Node Ready có bảo đảm mọi Pod trên node đều sẵn sàng phục vụ người dùng không?

Quản lý node hiệu quả đòi hỏi một chuỗi liên tục: xác thực đúng danh tính, đăng ký đúng máy, duy trì heartbeat, báo cáo điều kiện sức khỏe và áp dụng các quyết định scheduling hoặc bảo trì phù hợp. Khi một mắt xích gặp lỗi, người vận hành cần xác định tín hiệu nào đã mất và thành phần nào chịu trách nhiệm cập nhật tín hiệu đó. Đây là cơ sở để cluster chỉ phân bổ workload lên những node phù hợp và xử lý việc node mất liên lạc hoặc cần bảo trì một cách có kiểm soát.

