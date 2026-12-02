# Vai trò của agent nút, container runtime và các thành phần mạng

## Bức tranh tổng thể

Kubernetes chia công việc điều phối container thành nhiều lớp. Control plane lưu và điều phối trạng thái cluster; scheduler chọn node cho Pod; còn trên node, các thành phần chuyên trách biến Pod đã được giao thành container đang chạy và kết nối Pod đó vào mạng. Ba nhóm thành phần cần hiểu ở lớp thực thi là:

- **Node agent (kubelet):** đại diện của node trong cluster, theo dõi Pod được giao cho node và phối hợp để duy trì trạng thái chạy tại node đó.
- **Container runtime:** tải image, tạo môi trường chạy Pod và quản lý vòng đời container thông qua giao diện CRI.
- **Các thành phần mạng:** kết nối Pod vào mạng cluster, cung cấp đường đi cho Service và hỗ trợ phân giải tên dịch vụ.

Các nhóm này phối hợp nhưng có trách nhiệm riêng. Kubelet nhận yêu cầu và điều phối việc thực thi tại node; runtime tạo và quản lý sandbox/container; plugin mạng thiết lập kết nối cho Pod; cơ chế Service chuyển lưu lượng đến các endpoint phù hợp. Hiểu ranh giới này giúp xác định đúng thành phần cần kiểm tra khi Pod không khởi động hoặc ứng dụng không thể giao tiếp.

## 1. Kubelet: agent quản lý Pod trên node

**Kubelet** là agent chạy trên mỗi node Kubernetes. Kubelet giao tiếp với API server để biết Pod nào được gán cho node, sau đó liên tục đối chiếu mô tả Pod với trạng thái thực tế tại máy. Kubelet thường được xem là thành phần thực thi vòng lặp điều phối ở phạm vi một node.

Khi scheduler gán Pod vào node, thông tin binding được ghi qua Kubernetes API. Kubelet trên node đó quan sát Pod được giao và bắt đầu quy trình đồng bộ. Kubelet không tự chọn node cho Pod; quyết định scheduling thuộc về kube-scheduler. Kubelet cũng không thay thế Deployment controller hay ReplicaSet controller; các controller này quản lý số lượng và vòng đời workload ở cấp cluster.

### Những trách nhiệm chính của kubelet

**Theo dõi và đồng bộ Pod.** Kubelet tiếp nhận Pod specification, theo dõi container trong Pod và so sánh cấu hình yêu cầu với trạng thái đang chạy. Nếu container cần được tạo hoặc khởi động lại theo chính sách, kubelet yêu cầu container runtime thực hiện qua CRI.

**Báo cáo trạng thái node và Pod.** Kubelet đăng ký hoặc cập nhật thông tin node, gửi trạng thái sức khỏe và tài nguyên, đồng thời cập nhật trạng thái Pod như trạng thái container, địa chỉ IP và điều kiện sẵn sàng. Kubernetes còn dùng đối tượng Lease trong namespace `kube-node-lease` để theo dõi heartbeat của node. Nếu heartbeat ngừng được cập nhật đủ lâu, control plane có thể đánh dấu node không sẵn sàng.

**Thực hiện health probe.** Kubelet thực hiện các probe được khai báo trong Pod:

- `startupProbe` xác định ứng dụng đã khởi động xong hay chưa. Trong thời gian startup probe chưa thành công, các probe liveness và readiness có thể được trì hoãn.
- `livenessProbe` phát hiện container có cần được khởi động lại hay không. Probe thất bại liên tiếp vượt ngưỡng cấu hình có thể khiến kubelet khởi động lại container.
- `readinessProbe` xác định container có sẵn sàng nhận lưu lượng hay không. Container chưa Ready có thể bị loại khỏi các endpoint phục vụ của Service.

Ba probe trả lời ba câu hỏi khác nhau. Một ứng dụng khởi động chậm không nhất thiết là ứng dụng bị treo; một container còn sống cũng chưa chắc đã sẵn sàng nhận yêu cầu.

**Chuẩn bị tài nguyên cho Pod.** Kubelet phối hợp việc gắn volume, đưa dữ liệu từ Secret hoặc ConfigMap vào Pod, thiết lập các thư mục cần thiết và truyền cấu hình tài nguyên cho runtime. Kubelet cũng theo dõi áp lực tài nguyên trên node. Khi node thiếu bộ nhớ, thiếu dung lượng lưu trữ tạm hoặc chịu áp lực tài nguyên khác, kubelet có thể thực hiện eviction theo chính sách và ngưỡng cấu hình.

**Quản lý Pod tĩnh.** Ngoài Pod được tạo thông qua API, kubelet có thể quản lý static Pod từ manifest trên node. Cơ chế này thường được dùng để chạy một số thành phần control plane trong các cluster tự quản lý. Static Pod do kubelet quản lý trực tiếp; mirror Pod xuất hiện trong API để quan sát không biến static Pod thành workload do Deployment quản lý.

### Kubelet phối hợp với runtime như thế nào?

Kubelet không trực tiếp tạo tiến trình container bằng cách tự gọi `runc` hay thao tác với từng namespace. Kubelet gửi yêu cầu tới container runtime thông qua **Container Runtime Interface (CRI)**. CRI là giao diện gRPC chuẩn hóa giữa kubelet và runtime, giúp Kubernetes có thể làm việc với nhiều triển khai runtime khác nhau.

Ở mức khái quát, kubelet yêu cầu runtime chuẩn bị Pod sandbox, tải image khi cần, tạo container, khởi chạy container và cung cấp trạng thái để kubelet cập nhật lên API server. Khi Pod bị dừng hoặc xóa, kubelet cũng yêu cầu runtime dừng và dọn dẹp các thành phần liên quan.

## 2. Container runtime: tạo và quản lý môi trường container

**Container runtime** chịu trách nhiệm thực thi container trên node. Runtime quản lý image, tạo môi trường cô lập cho Pod, khởi chạy và dừng container, thu thập trạng thái và phối hợp với plugin mạng. Trong Kubernetes, kubelet giao tiếp với runtime qua CRI thay vì phụ thuộc vào một runtime cụ thể.

### CRI và các lớp runtime

CRI cung cấp hai nhóm chức năng chính:

- **Runtime service:** quản lý Pod sandbox và container, ví dụ tạo sandbox, tạo container, khởi chạy, dừng, xóa và truy vấn trạng thái.
- **Image service:** tải image, liệt kê image, kiểm tra image và xóa image theo yêu cầu.

Một số runtime triển khai CRI phổ biến là `containerd` và `CRI-O`. Bên dưới runtime, các công cụ tuân theo chuẩn OCI như `runc` hoặc `crun` có thể được dùng để tạo và chạy container. Cần phân biệt runtime tích hợp CRI với OCI runtime thực hiện các thao tác mức thấp: chúng nằm ở các lớp khác nhau của kiến trúc.

```mermaid
flowchart TB
    K[Kubelet]
    K -->|CRI qua gRPC| R[CRI runtime<br/>containerd hoặc CRI-O]
    R --> I[Image service<br/>pull và quản lý image]
    R --> S[Pod sandbox service]
    R --> C[Container lifecycle]
    S --> O[OCI runtime<br/>runc hoặc crun]
    C --> O
    O --> P[Tiến trình container]
```

Kubernetes từng có cơ chế tích hợp Docker Engine qua `dockershim`. Cơ chế tích hợp này đã bị loại bỏ khỏi kubelet từ Kubernetes 1.24. Điều đó không có nghĩa image được build bằng Docker không dùng được trong Kubernetes: image tuân theo định dạng tương thích OCI vẫn có thể được runtime như containerd hoặc CRI-O tải và chạy. Điểm quan trọng là runtime của node phải cung cấp CRI tương thích.

### Pod sandbox và container

Kubernetes lập lịch **Pod**, không lập lịch từng container độc lập. Vì vậy runtime cần tạo một môi trường nền cho Pod trước khi chạy các container ứng dụng. Môi trường này thường được gọi là **Pod sandbox**.

Sandbox giữ các tài nguyên dùng chung ở cấp Pod, đặc biệt là network namespace để các container trong cùng Pod có thể dùng chung địa chỉ IP và cổng mạng. Một số triển khai sử dụng container hạ tầng thường được gọi là pause container để giữ sandbox tồn tại trong suốt vòng đời Pod. Đây là chi tiết triển khai phổ biến, không phải yêu cầu để mọi runtime phải dùng cùng một cách nội bộ.

Sau khi sandbox sẵn sàng, runtime tạo các container theo Pod specification. Các container trong Pod chia sẻ network namespace; volume được mount theo cấu hình của Pod. PID namespace chỉ được chia sẻ khi Pod bật `shareProcessNamespace`, nên không nên mặc định rằng mọi container trong một Pod luôn nhìn thấy cùng danh sách tiến trình.

### Vòng đời tạo một Pod

Một luồng tạo Pod điển hình gồm các bước:

1. Kubelet nhận Pod đã được gán cho node và kiểm tra các điều kiện cần thiết.
2. Kubelet gọi CRI để yêu cầu runtime tạo Pod sandbox.
3. Runtime chuẩn bị sandbox và gọi tích hợp mạng của nó để cấu hình mạng cho Pod theo cấu hình CNI của node.
4. Runtime tải image nếu image chưa có trên node hoặc chính sách pull yêu cầu tải lại.
5. Runtime tạo và khởi chạy các container trong sandbox theo thứ tự và cấu hình phù hợp.
6. Kubelet theo dõi trạng thái, thực hiện probe và cập nhật Pod status lên API server.
7. Khi readiness condition thỏa mãn, Pod có thể trở thành endpoint sẵn sàng của Service chọn Pod đó.

Các bước trên là mô hình khái quát. Một số thao tác có thể diễn ra song song hoặc được thử lại khi lỗi; Pod có thể ở trạng thái `Pending` hoặc `ContainerCreating` trong khi runtime, volume và mạng đang được chuẩn bị.

### Image, tiến trình và tài nguyên

Image là khuôn mẫu bất biến để tạo container. Runtime cần tải image từ registry và lưu trữ các lớp image trên node; việc xác minh chữ ký và chính sách tin cậy của image phụ thuộc công cụ bảo mật cùng cấu hình bổ sung. Nếu image không tồn tại, sai tên tag, registry không truy cập được hoặc thông tin xác thực không hợp lệ, container có thể không khởi động và Pod events thường ghi nhận lỗi như `ImagePullBackOff` hoặc `ErrImagePull`.

Khi tạo container, runtime phối hợp với cơ chế của hệ điều hành Linux như namespaces và cgroups để cô lập tiến trình, giới hạn hoặc theo dõi tài nguyên. Namespace tạo các góc nhìn cô lập về những tài nguyên như PID, mount, network và IPC; cgroups hỗ trợ đo lường và áp đặt giới hạn CPU, bộ nhớ cùng một số tài nguyên khác. Cách triển khai chi tiết phụ thuộc hệ điều hành và runtime.

`resources.requests` và `resources.limits` được khai báo trong Pod specification. Scheduler dùng requests để đánh giá node có đủ tài nguyên phân bổ hay không. Runtime và kernel thực thi các giới hạn tương ứng, ví dụ giới hạn CPU hoặc xử lý khi container vượt ngưỡng bộ nhớ. Vì vậy, Pod có thể được scheduling thành công nhưng ứng dụng vẫn bị throttling CPU hoặc bị OOMKilled khi chạy.

## 3. CNI: kết nối Pod vào mạng cluster

**Container Network Interface (CNI)** là đặc tả giao diện và hệ sinh thái plugin dùng để cấu hình mạng cho container. Trong Kubernetes, runtime sử dụng plugin CNI khi tạo hoặc xóa kết nối mạng cho Pod sandbox. Kubelet yêu cầu tạo Pod thông qua CRI; việc gọi plugin CNI thuộc trách nhiệm tích hợp mạng của runtime.

Plugin CNI thường đảm nhiệm một số công việc:

- Cấp địa chỉ IP cho Pod, thường thông qua một thành phần quản lý địa chỉ IP (IPAM).
- Tạo hoặc cấu hình giao diện mạng trong network namespace của Pod.
- Kết nối giao diện Pod với mạng của node, chẳng hạn qua cặp veth, bridge, route hoặc overlay tunnel.
- Thiết lập đường đi để Pod có thể giao tiếp với Pod khác, kể cả khi hai Pod nằm trên các node khác nhau.
- Thu hồi địa chỉ IP và tài nguyên mạng khi Pod sandbox bị xóa.

Kubernetes đặt ra mô hình mạng Pod để các Pod có thể giao tiếp với nhau bằng địa chỉ IP theo chính sách mạng của cluster. CNI plugin hiện thực mô hình đó theo cách riêng. Một số giải pháp dùng mạng overlay và đóng gói lưu lượng giữa node; giải pháp khác định tuyến trực tiếp qua mạng hạ tầng. Vì thế, cách quan sát route, interface và encapsulation có thể khác nhau giữa các cluster.

### Ví dụ kết nối Pod trên cùng node và khác node

Khi runtime tạo Pod sandbox, plugin mạng có thể tạo một cặp virtual Ethernet (veth): một đầu đặt trong network namespace của Pod, đầu còn lại kết nối với dataplane trên node. Dataplane định tuyến lưu lượng đến Pod khác trên cùng node hoặc chuyển tiếp qua mạng giữa các node.

```mermaid
flowchart LR
    subgraph N1[Node A]
        subgraph P1[Network namespace Pod A]
            A[eth0 - Pod IP A]
        end
        V1[veth / bridge hoặc dataplane]
        A --- V1
    end
    subgraph N2[Node B]
        V2[Dataplane node B]
        subgraph P2[Network namespace Pod B]
            B[eth0 - Pod IP B]
        end
        V2 --- B
    end
    V1 <-->|Route hoặc overlay tunnel| V2
```

Đây là sơ đồ khái niệm. CNI plugin cụ thể có thể không dùng bridge hoặc veth theo đúng hình vẽ; một số dataplane dựa trên eBPF hoặc cơ chế khác. Điều cần nắm là Pod có network namespace và địa chỉ IP riêng, còn plugin mạng thiết lập đường đi để các Pod liên lạc theo mô hình mạng của cluster.

### NetworkPolicy và trách nhiệm của CNI

Đối tượng `NetworkPolicy` mô tả chính sách cho phép hoặc chặn lưu lượng vào/ra Pod theo selector, namespace, cổng và nguồn/đích. Tuy nhiên, việc tạo đối tượng NetworkPolicy trong API chưa tự động bảo đảm chính sách được thực thi. CNI plugin hoặc giải pháp mạng đang dùng phải hỗ trợ NetworkPolicy và được cấu hình phù hợp. Nếu plugin không hỗ trợ, các policy có thể tồn tại trong API nhưng không tạo ra tác động lọc lưu lượng như mong đợi.

NetworkPolicy cũng không thay thế firewall ở biên mạng, kiểm soát truy cập API hay xác thực ở tầng ứng dụng. Đây là một lớp kiểm soát lưu lượng Pod trong phạm vi mà plugin mạng hỗ trợ.

## 4. kube-proxy và dataplane của Service

Pod IP có thể thay đổi khi Pod bị tạo lại. Client vì thế thường truy cập ứng dụng thông qua **Service** thay vì lưu địa chỉ Pod trực tiếp. Service cung cấp một địa chỉ và tên logic ổn định; tập Pod đích được biểu diễn qua EndpointSlice do control plane cập nhật dựa trên selector và trạng thái endpoint.

Trong kiến trúc Kubernetes phổ biến, **kube-proxy** chạy trên mỗi node, theo dõi Service và EndpointSlice qua API server, rồi lập trình các luật dataplane trên node để chuyển lưu lượng đến endpoint phù hợp. kube-proxy thường không đứng giữa mọi gói tin như một proxy ứng dụng user-space; nó chủ yếu cấu hình cơ chế chuyển tiếp của kernel.

Các chế độ triển khai phổ biến tùy phiên bản và cấu hình gồm:

- **iptables mode:** tạo các luật iptables để chọn endpoint và chuyển tiếp lưu lượng.
- **IPVS mode:** sử dụng IP Virtual Server của Linux để thực hiện cân bằng tải ở lớp mạng.
- **nftables mode:** sử dụng nftables làm backend dataplane trên các phiên bản Kubernetes hỗ trợ.

Một số CNI hoặc giải pháp mạng thay thế dataplane của kube-proxy bằng cơ chế riêng, chẳng hạn eBPF. Vì vậy, không phải cluster nào cũng có Pod kube-proxy đang chạy. Khi chẩn đoán, cần xác định cluster đang dùng kube-proxy hay một triển khai Service dataplane thay thế.

Service có nhiều kiểu sử dụng:

| Loại Service | Mục đích |
|---|---|
| `ClusterIP` | Cấp địa chỉ IP ảo để truy cập dịch vụ bên trong cluster; đây là loại mặc định |
| `NodePort` | Mở một cổng trên các node để chuyển lưu lượng tới Service |
| `LoadBalancer` | Tích hợp với hạ tầng cân bằng tải bên ngoài nếu môi trường có controller hoặc nhà cung cấp hỗ trợ |
| `ExternalName` | Ánh xạ tên Service tới một hostname bên ngoài thông qua DNS, không tạo proxy tới Pod |

kube-proxy hoặc dataplane thay thế xử lý đường chuyển tiếp tới endpoint. Nó không tạo Pod, không tải image và không phân giải tên DNS cho ứng dụng.

## 5. DNS và khám phá dịch vụ

Để client có thể gọi Service bằng tên, cluster thường triển khai **CoreDNS**. CoreDNS nhận truy vấn DNS từ Pod, phân giải tên Service và các bản ghi nội bộ dựa trên dữ liệu cluster, sau đó trả về địa chỉ phù hợp. Cấu hình DNS của Pod thường trỏ tới DNS service trong cluster.

Ví dụ, một Pod có thể gọi Service tên `orders` trong cùng namespace bằng tên `orders`; nếu gọi Service ở namespace khác, có thể dùng dạng `orders.backend` hoặc tên đầy đủ `orders.backend.svc.cluster.local` tùy miền DNS cluster. DNS chỉ giúp tìm địa chỉ Service. Sau khi client nhận ClusterIP, dataplane của Service mới chuyển lưu lượng tới một endpoint Pod.

Vì DNS và Service dataplane là hai lớp khác nhau, cần phân biệt các lỗi:

- Không phân giải được tên: kiểm tra cấu hình DNS của Pod, CoreDNS, NetworkPolicy và khả năng truy cập DNS.
- Phân giải được ClusterIP nhưng kết nối thất bại: kiểm tra Service selector, EndpointSlice, kube-proxy hoặc dataplane thay thế, CNI và chính sách mạng.
- Kết nối tới Pod IP được nhưng qua Service không được: tập trung kiểm tra Service và đường chuyển tiếp của dataplane.

## 6. Luồng từ khai báo workload đến một yêu cầu mạng

Giả sử một Deployment tạo Pod chạy dịch vụ web và một Pod khác gọi dịch vụ đó bằng DNS:

1. Deployment controller và ReplicaSet controller tạo Pod theo số replica mong muốn.
2. Scheduler gán mỗi Pod vào một node phù hợp.
3. Kubelet trên node nhận Pod đã được gán và yêu cầu runtime tạo Pod sandbox qua CRI.
4. Runtime gọi plugin CNI để cấp IP và thiết lập kết nối mạng cho sandbox.
5. Runtime tải image nếu cần, tạo container và khởi chạy tiến trình ứng dụng.
6. Kubelet theo dõi startup/liveness/readiness probe và cập nhật trạng thái Pod.
7. EndpointSlice controller cập nhật endpoint cho Service khi Pod phù hợp selector và đạt điều kiện sẵn sàng.
8. Pod client hỏi DNS; CoreDNS trả về ClusterIP của Service.
9. Lưu lượng từ client tới ClusterIP được dataplane của Service trên node chuyển tới một Pod endpoint. Nếu endpoint nằm trên node khác, CNI dataplane tiếp tục chuyển tiếp gói tin qua mạng giữa các node.

```mermaid
sequenceDiagram
    participant API as API server
    participant K as Kubelet
    participant R as CRI runtime
    participant CNI as CNI plugin
    participant APP as Pod ứng dụng
    participant DNS as CoreDNS
    participant DP as Service dataplane
    API-->>K: Pod đã được gán vào node
    K->>R: Tạo Pod sandbox qua CRI
    R->>CNI: Cấu hình mạng sandbox
    CNI-->>R: Pod IP và kết nối mạng
    R->>R: Tải image, tạo và chạy container
    R-->>K: Trạng thái sandbox/container
    K-->>API: Cập nhật Pod status và readiness
    Note over API,DP: EndpointSlice phản ánh endpoint sẵn sàng
    APP->>DNS: Truy vấn tên Service
    DNS-->>APP: ClusterIP
    APP->>DP: Gửi lưu lượng tới ClusterIP
    DP-->>APP: Chuyển tiếp tới Pod endpoint
```

Sơ đồ kết hợp hai giai đoạn: chuẩn bị Pod trên node và chuyển lưu lượng tới Service. Trong triển khai thực tế, việc cập nhật EndpointSlice, lập trình dataplane và truyền gói tin diễn ra bất đồng bộ; sơ đồ chỉ thể hiện quan hệ trách nhiệm.

## 7. Đọc dấu hiệu lỗi theo đúng thành phần

Khi Pod không chạy hoặc ứng dụng không truy cập được, hãy dựa vào trạng thái và sự kiện để chọn đúng lớp cần kiểm tra.

| Dấu hiệu | Thành phần nên kiểm tra | Hướng tìm nguyên nhân |
|---|---|---|
| Node `NotReady` hoặc heartbeat cũ | Kubelet và node | Kubelet có hoạt động không, node có mất mạng tới API server, hết dung lượng hoặc chịu áp lực tài nguyên không? |
| Pod `Pending` dù đã được tạo | Scheduler và điều kiện node | Pod đã được gán node chưa; requests, taint/toleration, affinity hoặc volume có ngăn scheduling không? |
| Pod `ContainerCreating` kéo dài | Kubelet, runtime, CNI, volume | Events báo lỗi sandbox, cấp IP, mount volume hay khởi tạo runtime? |
| `ErrImagePull` hoặc `ImagePullBackOff` | Runtime và registry | Image reference, kết nối registry, chứng thực và pull policy có đúng không? |
| `CrashLoopBackOff` | Container và ứng dụng | Tiến trình thoát với mã lỗi nào, log có lỗi cấu hình hoặc thiếu dependency không; liveness probe có quá nhạy không? |
| Pod có IP nhưng Pod khác không kết nối được | CNI và NetworkPolicy | Route giữa node, dataplane, MTU và policy có cho phép lưu lượng không? |
| Không phân giải được tên Service | CoreDNS và cấu hình DNS Pod | Pod có dùng đúng DNS server, CoreDNS có Ready và nhận truy vấn được không? |
| Service có ClusterIP nhưng không tới ứng dụng | Service, EndpointSlice và dataplane | Selector có khớp, endpoint có Ready, port/targetPort và kube-proxy hoặc dataplane thay thế có đúng không? |

### Các lệnh kiểm tra từ Kubernetes API

```bash
# Xem trạng thái node và Pod, bao gồm node được gán
kubectl get nodes -o wide
kubectl get pods -A -o wide

# Đọc điều kiện, sự kiện của node hoặc Pod
kubectl describe node <node-name>
kubectl describe pod <pod-name> -n <namespace>

# Kiểm tra Service và EndpointSlice
kubectl get services -n <namespace>
kubectl get endpointslices -n <namespace>
kubectl describe service <service-name> -n <namespace>

# Xem các thành phần hệ thống thường liên quan đến mạng
kubectl get pods -n kube-system -o wide
kubectl get daemonsets -n kube-system

# Đọc log CoreDNS hoặc kube-proxy nếu cluster triển khai các thành phần này
kubectl logs -n kube-system deployment/coredns
kubectl logs -n kube-system daemonset/kube-proxy
```

Tên Deployment/DaemonSet và namespace có thể khác theo bản phân phối Kubernetes. Nếu cluster dùng dataplane thay thế kube-proxy, hãy xem tài liệu vận hành của giải pháp đó.

### Kiểm tra trực tiếp trên node

Khi có quyền truy cập node, có thể dùng các công cụ sau. Cú pháp và đường dẫn phụ thuộc hệ điều hành, runtime và cách cài đặt cluster.

```bash
# Kiểm tra dịch vụ kubelet trên Linux dùng systemd
systemctl status kubelet
journalctl -u kubelet --since "15 minutes ago"

# Kiểm tra Pod sandbox, container và image qua CRI
crictl info
crictl pods
crictl ps -a
crictl images

# Xem giao diện và bảng định tuyến của node
ip addr
ip route
```

`crictl` là công cụ dòng lệnh để kiểm tra runtime tương thích CRI. Nó hữu ích khi Pod xuất hiện trong API nhưng trạng thái thực thi tại node không như mong đợi. Không nên xóa container hoặc sandbox trực tiếp bằng công cụ này như cách sửa lỗi đầu tiên; thao tác ngoài kubelet có thể làm trạng thái thực tế lệch khỏi trạng thái Kubernetes đang quản lý.

## 8. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Kubelet chọn node cho Pod | Scheduler chọn node; kubelet quản lý Pod đã được giao cho node của mình |
| Container runtime là scheduler | Runtime chỉ thực thi container trên node, không quyết định Pod chạy ở node nào |
| Kubelet trực tiếp gọi CNI | Kubelet gọi runtime qua CRI; tích hợp mạng của runtime gọi plugin CNI khi chuẩn bị sandbox |
| CNI và kube-proxy làm cùng một việc | CNI kết nối Pod vào mạng; kube-proxy hoặc dataplane thay thế triển khai đường chuyển tiếp cho Service |
| Service có nghĩa là một proxy process riêng | Service là API abstraction; dataplane của node thực hiện chuyển tiếp theo cách triển khai cluster |
| CoreDNS chuyển tiếp gói tin đến Pod | CoreDNS phân giải tên; dataplane Service và mạng Pod đảm nhận chuyển tiếp lưu lượng |
| Có NetworkPolicy object là policy đã được thực thi | Cần plugin mạng hỗ trợ và triển khai enforcement |
| Container trong cùng Pod có PID namespace chung | Chúng chia sẻ network namespace; PID namespace chỉ dùng chung khi cấu hình `shareProcessNamespace` |
| Docker image không chạy được vì Kubernetes bỏ dockershim | Image tương thích OCI vẫn chạy được với runtime CRI như containerd hoặc CRI-O |

## 9. Tự kiểm tra mức độ hiểu

1. Scheduler đã gán Pod vào Node B. Thành phần nào theo dõi và yêu cầu chạy Pod trên Node B? **Kubelet của Node B.**
2. Kubelet giao tiếp với containerd qua giao diện nào? **CRI, thường được triển khai qua gRPC.**
3. Thành phần nào cấp IP và thiết lập giao diện mạng cho Pod sandbox? **Plugin CNI được runtime gọi trong quá trình tạo sandbox.**
4. Client gọi `catalog` bằng DNS thành công và nhận ClusterIP, nhưng kết nối tới Service thất bại. Nên kiểm tra gì tiếp theo? **EndpointSlice, selector/port của Service và kube-proxy hoặc Service dataplane thay thế; đồng thời kiểm tra CNI và NetworkPolicy nếu đường mạng tới endpoint có vấn đề.**
5. Pod có trạng thái Running nhưng chưa Ready. Điều đó có đủ để kết luận Service sẽ gửi lưu lượng tới Pod không? **Không.** Cần kiểm tra readiness condition và endpoint của Service.
6. Một NetworkPolicy đã được tạo nhưng lưu lượng vẫn đi qua. Nguyên nhân có thể là gì? **Plugin mạng không hỗ trợ hoặc chưa bật thực thi NetworkPolicy, hoặc policy không khớp Pod/namespace/port/đích lưu lượng.**

Kubelet, container runtime và các thành phần mạng tạo thành chuỗi thực thi trên node. Kubelet tiếp nhận Pod và điều phối trạng thái cục bộ; runtime biến Pod specification thành sandbox và tiến trình container; CNI kết nối Pod vào mạng; Service dataplane và DNS giúp workload tìm và truy cập nhau. Khi nắm rõ từng ranh giới, người vận hành có thể lần theo sự cố từ trạng thái Pod, qua runtime và mạng node, đến Service và endpoint thay vì chẩn đoán mọi lỗi như một vấn đề container chung chung.
