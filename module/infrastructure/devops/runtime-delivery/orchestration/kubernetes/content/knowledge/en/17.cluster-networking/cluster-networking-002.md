# Yêu cầu kết nối Pod và vai trò plugin CNI

Khi một Deployment được scale từ một lên nhiều Pod, các Pod có thể được đặt trên những node khác nhau. Để một Pod backend ở node A gọi được Pod database-proxy ở node B, cluster cần một **mô hình địa chỉ và đường truyền nhất quán**, bất kể container runtime hay hạ tầng mạng bên dưới. Kubernetes định nghĩa các yêu cầu kết nối ở mức **mô hình mạng Pod**; thành phần hiện thực hóa kết nối thường là **plugin Container Network Interface (CNI)** cùng hệ thống định tuyến, IPAM và dataplane phù hợp.

Điểm khó là không phải mọi vấn đề “không gọi được dịch vụ” đều do CNI. Một Pod có thể đã có IP và ping/call trực tiếp qua mạng bình thường nhưng gọi `service-name` vẫn lỗi vì DNS, Service selector hoặc dataplane của Service. Ngược lại, DNS có thể trả IP đúng nhưng Pod không có route sang node khác. Bài học này giúp phân biệt từng lớp để thiết kế, triển khai và xử lý sự cố Kubernetes theo **trạng thái mong muốn**, tránh sửa nhầm thành phần.

Bài nằm trong chương **Mạng trong cụm**, thuộc module điều phối Kubernetes từ Pod/Deployment và Service đến networking, lưu trữ, scheduling, RBAC, autoscaling và vận hành an toàn.

**Sau bài học, bạn có thể:**

- Phát biểu các yêu cầu kết nối **container–container trong cùng Pod**, **Pod–Pod cùng node**, **Pod–Pod khác node**, **Pod–Service** và các ngoại lệ như `hostNetwork`.
- Giải thích Pod IP, network namespace, interface ảo, IPAM, route, overlay/underlay, MTU và NAT liên quan thế nào.
- Mô tả luồng **kubelet → CRI runtime → CNI plugin** khi tạo/hủy Pod sandbox và phân biệt phạm vi CNI với kube-proxy/Service, CoreDNS, Ingress/Gateway API.
- Hiểu ý nghĩa của **CNI NetworkPolicy enforcement** và vì sao NetworkPolicy YAML không tự bảo đảm packet bị chặn.
- Thực hành truy vết Pod IP → direct Pod traffic → Service DNS → EndpointSlice bằng namespace thử nghiệm, không cần quyền root trên node.
- Chẩn đoán `FailedCreatePodSandBox`, `NetworkPluginNotReady`, thiếu Pod IP, mất route, IPAM exhaustion, MTU mismatch và các lỗi chỉ xảy ra ở Service/DNS.

> **Ranh giới cần nhớ:** Kubernetes mô tả **mạng Pod phải có hành vi gì**; CNI là một **giao diện và hệ sinh thái plugin** để container runtime thiết lập mạng Pod. CNI không phải một sản phẩm duy nhất và cũng không mặc định cung cấp DNS, LoadBalancer, ingress, policy hay mã hóa mạng.

## 1. Mô hình mạng Kubernetes yêu cầu điều gì?

Đối với Pod sử dụng mạng cluster thông thường, Kubernetes hướng tới các đặc tính:

1. **Mỗi Pod có địa chỉ IP riêng** trong mạng cluster (có thể IPv4, IPv6 hoặc cả hai tùy cấu hình). Các container trong **cùng Pod chia sẻ network namespace** và thường sử dụng cùng Pod IP.
2. **Các Pod có thể liên lạc với nhau qua Pod IP**, kể cả khi ở các node khác nhau, theo đường mạng mà cluster cung cấp; ứng dụng không phải tự tạo port mapping giữa Pod A và Pod B.
3. **Pod trên cùng node và khác node** cần có khả năng liên lạc trực tiếp theo mô hình mạng Pod, không yêu cầu dịch NAT giữa các địa chỉ Pod để biến chúng thành host port. Điều này **không cấm NAT ở mọi luồng trong cluster**: Service VIP thường dùng chuyển đổi đích/điều phối packet, và egress ra ngoài cluster có thể dùng SNAT.
4. **Node và kubelet** cần giao tiếp được với các Pod theo các yêu cầu vận hành có liên quan. Mạng host, firewall và chính sách network cần tính đến traffic phục vụ probes, giám sát và thành phần hệ thống.

Những yêu cầu trên mô tả **đường truyền và địa chỉ**, không phải bảo đảm rằng **mọi cổng của mọi ứng dụng đều mở**. Nếu ứng dụng chỉ listen trên `127.0.0.1` bên trong Pod, Pod khác không thể kết nối tới listener ấy qua Pod IP. Nếu có NetworkPolicy, firewall hoặc mTLS, kết nối có thể bị từ chối **có chủ đích**.

### 1.1. Các đường kết nối phải phân biệt

| Đường kết nối | Địa chỉ thường dùng | Thành phần chính | Khi lỗi cần xem |
| --- | --- | --- | --- |
| Container A → Container B trong **cùng Pod** | `localhost:<port>` | Shared network namespace, socket của ứng dụng | Process có listen đúng port, xung đột port trong Pod |
| Pod A → Pod B **cùng node** | `PodIP_B:<port>` | Interface Pod, host networking/bridge/route, chính sách | CNI setup, route, local forwarding, app listener |
| Pod A → Pod B **khác node** | `PodIP_B:<port>` | IPAM, route hoặc overlay/underlay giữa node, firewall/MTU | Node-to-node reachability, encapsulation, routing, policy |
| Pod → Service ClusterIP | `ServiceIP:<port>` | Service API, EndpointSlice, dataplane Service (proxy/eBPF/…) | Selector, endpoints, targetPort, dataplane; nền tảng Pod network |
| Pod → Service DNS | `service.namespace.svc` | DNS Service/CoreDNS, resolver, Service dataplane | DNS name/search path, CoreDNS, upstream, network policy |
| Client bên ngoài → app | LoadBalancer/Gateway/Ingress/NodePort tùy kiến trúc | Routing từ ngoài, LB/Gateway controller, Service, Pod network | Firewall/cloud LB, route, controller, Service, endpoints |

**Pod IP không phải địa chỉ dài hạn của workload.** Pod mới có thể nhận IP khác sau khi Pod cũ bị xóa; container restart trong cùng Pod thường giữ Pod IP, nhưng network sandbox có thể được dựng lại trong các sự cố. Để client tìm workload ổn định, dùng **Service + DNS** hoặc cơ chế discovery phù hợp, không hardcode Pod IP vào cấu hình ứng dụng.

### 1.2. Một Pod có một network namespace chia sẻ

~~~mermaid
flowchart LR
    subgraph POD["Pod web-0: cùng network namespace"]
       APP["Container app: listen 8080"]
       SIDE["Sidecar: gọi localhost:8080"]
       ETH["Pod eth0: Pod IP"]
       APP <--> SIDE
       APP --- ETH
    end
    ETH --> VETH["Veth/host-side interface theo CNI"]
    VETH --> HOST["Host networking / route / bridge"]
    HOST --> OTHER["Pod khác cùng hoặc khác node"]
~~~

Hai container trong cùng Pod có thể dùng `127.0.0.1` để gọi nhau vì chia sẻ namespace mạng. Chúng cũng chia sẻ **dải port**: nếu hai process cùng bind cùng địa chỉ/port/protocol không tương thích, sẽ xảy ra xung đột. Mỗi Pod bình thường có namespace mạng riêng nên hai Pod khác nhau vẫn có thể dùng port 8080 mà không xung đột host port.

**Lưu ý:** network namespace, veth và nhiều cơ chế dataplane ở đây được mô tả theo Linux. Windows nodes và những runtime/network implementations khác có cấu trúc kỹ thuật tương đương về kết nối nhưng không nhất thiết dùng chính xác veth/iptables như Linux.

## 2. Từ PodSpec tới Pod IP: vai trò của kubelet, CRI và CNI

Giả sử scheduler đã chọn node cho Pod. Kubelet nhận PodSpec và yêu cầu container runtime dựng **Pod sandbox**. Trên các cluster dùng containerd/CRI-O hoặc runtime tương thích, thành phần mạng của CRI runtime sử dụng cấu hình CNI để gọi plugin thích hợp.

~~~mermaid
sequenceDiagram
    participant U as User / Controller
    participant A as API server
    participant S as Scheduler
    participant K as Kubelet
    participant R as CRI runtime
    participant C as CNI plugin / IPAM
    participant N as Node dataplane / network
    U->>A: Tạo Deployment / Pod
    A-->>S: Pod cần đặt trên node
    S->>A: Bind Pod tới node phù hợp
    A-->>K: PodSpec cho node
    K->>R: RunPodSandbox
    R->>C: CNI ADD: network namespace, metadata
    C->>N: Cấu hình interface, IP, routes, policy khi có
    C-->>R: Kết quả network: IP/interface/routes
    R-->>K: Sandbox ready + network information
    K->>R: Create / Start containers
    K->>A: Báo Pod IP / status
~~~

Sơ đồ là mô hình tổng quát. Một số runtime, plugin hoặc môi trường mạng có thể điều phối khác biệt, dùng nhiều plugin theo chuỗi hoặc agent riêng trên node; kết quả vẫn phải đáp ứng mô hình mạng Pod.

### 2.1. Kubelet không phải chính plugin CNI

Kubelet:

- Theo dõi Pod đã được giao cho node.
- Giao tiếp với CRI runtime để tạo sandbox và containers.
- Báo Pod IP và Pod conditions lên API server sau khi có thông tin thích hợp.
- Quản lý vòng đời Pod và cleanup; nó không tự viết một hệ thống overlay/routing xuyên node.

CRI runtime:

- Triển khai API **Container Runtime Interface** mà kubelet gọi.
- Dựng sandbox, kết nối network namespace tới CNI theo cấu hình runtime.
- Gọi CNI plugin hoặc delegating component trong giai đoạn setup/teardown và đưa thông tin lại cho kubelet.

CNI plugin:

- Nhận yêu cầu thêm/xóa attachment mạng của sandbox.
- Thiết lập địa chỉ/interface/routes và gọi cơ chế IPAM phù hợp.
- Tùy giải pháp, phối hợp agent dataplane, overlay, routing, policy và các tính năng khác.

**CRI và CNI là hai giao diện khác nhau.** CRI mô tả giao tiếp kubelet–runtime; CNI mô tả một phần giao tiếp runtime/networking implementation. Không gộp chúng thành “kubelet tự gọi mọi CNI binary” trong mọi bản phân phối.

### 2.2. Các thao tác CNI cần biết

Trong hệ sinh thái CNI, các thao tác thường gặp gồm:

| Thao tác | Mục đích | Thời điểm thường gặp |
| --- | --- | --- |
| `ADD` | Thiết lập network attachment cho container/sandbox | Pod sandbox được dựng |
| `DEL` | Dọn attachment, giải phóng IP và state liên quan | Pod sandbox bị dỡ |
| `CHECK` | Kiểm tra trạng thái attachment khi plugin/chuẩn hỗ trợ | Runtime hoặc hệ thống chẩn đoán cần xác minh |
| `VERSION` | Tra phiên bản giao thức plugin hỗ trợ | Runtime/tool kiểm tra compatibility |

CNI còn có khái niệm **IPAM** (IP Address Management), plugin chain và dữ liệu cấu hình network. Một plugin có thể chỉ xử lý địa chỉ, plugin khác xử lý interface/route, và dataplane thực tế có thể do agent chạy nền quản lý.

### 2.3. CNI config và binary trên node

Ở nhiều bản phân phối Linux, CNI config được đặt trong thư mục tương tự `/etc/cni/net.d` và binary trong `/opt/cni/bin`. Đây là **đường dẫn thường gặp, không phải cam kết cho mọi cluster**. Một số giải pháp cài CNI qua DaemonSet/init container, một số qua node image, operator hoặc tích hợp cloud provider; có thể dùng cấu hình và cơ chế riêng.

**Không tự sửa/xóa CNI config trên node production** để “thử plugin khác”: kubelet/runtime có thể không tạo được Pod sandbox mới, khiến rollout, recovery và network của toàn node bị ảnh hưởng.

### 2.4. Teardown có thể thất bại

Khi Pod bị xóa, runtime thường gọi CNI `DEL` để dọn attachment và IPAM state. Nếu node chết đột ngột, plugin/agent có lỗi hoặc API kết nối gián đoạn, cleanup có thể đến trễ và làm rò IP/route/attachment cho tới khi cơ chế reconciliation/garbage collection phù hợp xử lý.

Do đó “Pod đã biến mất khỏi API” không chứng minh mọi IP hay interface state đã được thu hồi ngay lập tức. IP exhaustion sau một đợt node churn đôi khi cần xem log IPAM và plugin/node agent, không chỉ số Pod hiện còn.

## 3. CNI thực hiện gì và không nhất thiết thực hiện gì?

### 3.1. Những khả năng cơ bản

Plugin/networking solution cần hỗ trợ các yêu cầu kết nối của cluster:

- **Cấp địa chỉ Pod** hoặc phối hợp IPAM để Pod có IP duy nhất trong phạm vi mạng cần thiết.
- **Kết nối network namespace của Pod** với mạng node, ví dụ interface ảo/bridge hoặc kỹ thuật khác.
- **Đặt route phù hợp** để Pod liên lạc được với Pod khác, cùng node lẫn khác node.
- **Duy trì dataplane** theo kiến trúc như routing underlay, overlay encapsulation, eBPF hoặc cloud-native networking.
- **Dọn state** khi Pod ngừng tồn tại, kể cả hỗ trợ cơ chế cleanup khi sự cố.

Những yêu cầu này không có nghĩa **mọi plugin CNI có cùng tính năng**. Có plugin chỉ xử lý CNI networking cơ bản; tính năng NetworkPolicy, L7 observability, encryption, mesh integration, multi-network và service routing phụ thuộc từng giải pháp.

### 3.2. Các chức năng thường bị gán nhầm cho CNI

| Chức năng | Thành phần chịu trách nhiệm ở mức logic | Quan hệ với CNI |
| --- | --- | --- |
| Pod IP và khả năng Pod-to-Pod | CNI + mạng node/underlay | Nền tảng chính |
| Service ClusterIP và endpoint selection | Service/EndpointSlice controllers + Service dataplane | Đòi hỏi Pod network; một số giải pháp CNI cũng thay thế kube-proxy bằng eBPF |
| DNS service discovery | CoreDNS hoặc DNS cluster được cài | DNS queries vẫn đi qua Pod/Service networking |
| NetworkPolicy enforcement | Network plugin/policy engine hỗ trợ | YAML NetworkPolicy không tự thực thi nếu dataplane không enforce |
| Ingress / Gateway API | Ingress/Gateway controller và dataplane tương ứng | Dùng Service/Pod routing bên dưới |
| External LoadBalancer | Cloud controller, LB controller hoặc hạ tầng phù hợp | Cần route từ LB tới Service/endpoints |
| Service mesh mTLS/L7 retries | Sidecar/ambient mesh/dataplane riêng | Có thể tích hợp CNI, nhưng không phải đặc tính bắt buộc của CNI |
| Storage/CSI | CSI driver và storage backend | Mạng Pod có thể ảnh hưởng storage network, nhưng CSI ≠ CNI |

Ví dụ: `kubectl get svc` thấy ClusterIP không đồng nghĩa CNI tự chọn backend Pod cho Service. Dataplane của Service có thể dựa trên kube-proxy (iptables/IPVS/nftables tùy cấu hình/version) hoặc do networking solution triển khai cách khác như eBPF. Điều quan trọng là **vai trò logic**, không suy từ tên một DaemonSet.

## 4. Hai đường dữ liệu: Pod cùng node và khác node

### 4.1. Cùng node

Trên mạng Linux điển hình, Pod có một interface ảo ở network namespace riêng; đầu kia có thể là veth phía host được gắn vào bridge hoặc được host routing/BPF xử lý.

~~~text
Node A
  Pod frontend: eth0 / PodIP 10.42.1.10
       │
       └─ veth / node dataplane ── veth / network attachment
                                      │
                                  Pod API: eth0 / 10.42.1.20
~~~

Hai Pod giao tiếp bằng địa chỉ Pod IP và port ứng dụng. Container không phải publish port lên node kiểu Docker `-p` để Pod khác gọi. Một số plugin triển khai trực tiếp route/eBPF thay vì Linux bridge thông thường; sơ đồ chỉ mang tính minh họa.

### 4.2. Khác node: overlay hoặc routed underlay

~~~mermaid
flowchart LR
    PA["Pod A: 10.42.1.10"] --> NA["Node A dataplane"]
    NA --> X["Node network: overlay tunnel hoặc route underlay"]
    X --> NB["Node B dataplane"]
    NB --> PB["Pod B: 10.42.2.20"]
~~~

Đường đi có thể:

1. **Overlay:** bao gói packet Pod bằng VXLAN/Geneve hoặc phương thức tương đương để truyền giữa IP node, sau đó giải bao gói tại node đích.
2. **Routed/underlay:** mạng bên dưới đã biết route tới Pod CIDR/Pod IP, có thể nhờ BGP, route tables, cloud VPC integration hoặc dataplane chuyên biệt.
3. **Hybrid:** kết hợp route trực tiếp khi có thể và encapsulation hoặc tunnel cho trường hợp khác.

| Đặc điểm | Overlay | Routed/underlay |
| --- | --- | --- |
| Yêu cầu từ hạ tầng | Node có thể liên lạc qua tunnel/protocol cần thiết | Hạ tầng cần route tới Pod network |
| MTU | Header encapsulation giảm MTU hiệu dụng nếu không xử lý phù hợp | Có thể tránh overhead tunnel, nhưng vẫn phải tính toàn đường |
| Chẩn đoán | Tunnel status, encapsulation, firewall node-to-node | Route tables, next hop, BGP/cloud routes, security groups |
| Thay đổi node | Plugin/agent cập nhật state tunnel/endpoint | Cập nhật route/neighbor/prefix hoặc cloud network state |
| Hiệu năng | Phụ thuộc kernel, offload, encapsulation | Phụ thuộc route/underlay và implementation |

Không có kiến trúc nào luôn nhanh hơn hoặc an toàn hơn trong mọi hạ tầng. Việc chọn CNI phải xét cloud/on-prem, số node/Pod, địa chỉ, bảo mật, dual-stack, Windows support, performance, encryption và khả năng quan sát.

### 4.3. MTU ảnh hưởng kết nối khó đoán

Nếu mạng vật lý hỗ trợ MTU 1500 nhưng overlay cần thêm header, MTU của interface Pod có thể cần nhỏ hơn 1500 hoặc có cơ chế path MTU discovery phù hợp. Sai MTU có thể tạo lỗi đặc trưng:

- DNS query nhỏ hoạt động, nhưng HTTP response lớn hoặc TLS handshake lớn bị treo.
- Kết nối TCP establish được nhưng tải dữ liệu chậm hoặc timeout.
- Gói lớn bị drop khi ICMP “fragmentation needed” không đến được nguồn.

Khi xử lý, kiểm tra MTU của Pod interface, node interface, tunnel, firewall và ứng dụng, đồng thời dùng phép đo/path MTU phù hợp. Không mặc định chỉnh MTU xuống một giá trị đoán mò cho toàn cluster.

## 5. Pod IP, IPAM, Pod CIDR và NAT

### 5.1. IPAM giúp tránh trùng địa chỉ

IPAM là cơ chế cấp và thu hồi địa chỉ IP. Một số giải pháp chia **dải IP theo node (PodCIDR)**; giải pháp khác cấp IP trực tiếp từ subnet cloud/VPC hoặc dùng address pool tập trung. Những dữ liệu và đường cấp phát khác nhau làm cách debug **IP exhaustion** cũng khác.

Ví dụ khái niệm:

~~~text
Cluster Pod range giả định:   10.42.0.0/16
Node A được cấp dải:         10.42.1.0/24
Node B được cấp dải:         10.42.2.0/24
Pod A:                       10.42.1.10
Pod B:                       10.42.2.20
~~~

Các IP trên chỉ là ví dụ. Trong cluster thật, `Node.spec.podCIDR` hoặc `podCIDRs` có thể có, nhưng **không phải mọi CNI/IPAM đều dùng trường này như nguồn sự thật duy nhất**. Có cluster dùng subnet/VPC IP hoặc pool riêng nên phải tra đúng cơ chế của plugin.

### 5.2. Pod CIDR và Service CIDR khác vai trò

| Dải | Đối tượng | Vai trò |
| --- | --- | --- |
| **Pod CIDR / Pod address pools** | IP của Pod | Địa chỉ endpoint thực trong mạng Pod |
| **Service CIDR** | Virtual IP của Service dạng ClusterIP | Điểm truy cập logic tới một tập backend; không phải địa chỉ gắn vào từng Pod |
| **Node subnet/IP** | Node host networking | Underlay/tunnel, kubelet và kết nối tới hạ tầng |
| **External egress IP** | IP được nhìn thấy ngoài cluster | Có thể là node IP, NAT gateway hoặc egress gateway theo policy |

Pod CIDR và Service CIDR cần được lập kế hoạch tránh overlap gây xung đột routing, với mạng doanh nghiệp/VPN/VPC và các cluster khác. Mạng dual-stack có thể có cả dải IPv4/IPv6; mỗi cluster cần tài liệu addressing thực tế.

### 5.3. “Không NAT giữa các Pod” không phải “Kubernetes không NAT”

Yêu cầu mạng Pod hướng tới giao tiếp **địa chỉ Pod trực tiếp** giữa Pod với Pod không cần giả lập host-port mapping/NAT để định danh Pod. Nhưng:

- Service ClusterIP được dataplane dịch tới backend theo cơ chế phù hợp; DNAT hoặc eBPF service translation có thể xảy ra.
- Pod ra Internet/VPC bên ngoài có thể dùng **SNAT/masquerade**, proxy hoặc egress gateway.
- NetworkPolicy dựa trên ipBlock có thể chịu ảnh hưởng của việc address translation xảy ra ở bước nào trong packet path.
- Một số topology cloud-native đưa Pod IP vào mạng VPC theo cách khác với overlay dùng node SNAT.

Do đó khi phân tích packet capture phải luôn nói rõ **luồng nào**, **địa chỉ nào**, **điểm quan sát nào**, thay vì khẳng định chung “mạng Kubernetes tuyệt đối không NAT”.

## 6. CNI, Service, EndpointSlice và DNS liên kết ra sao?

Giả sử có Deployment `web` với hai Pod và Service `web` chọn chúng:

~~~mermaid
flowchart LR
    CL["Pod client"] --> DNS["CoreDNS: web.namespace.svc"]
    DNS -.->|"Trả ClusterIP"| CL
    CL --> VIP["Service ClusterIP:80"]
    VIP --> DATAPLANE["Service dataplane: proxy / eBPF / ..."]
    DATAPLANE --> EP["EndpointSlice: Pod IP:targetPort"]
    EP --> P1["Pod web-a"]
    EP --> P2["Pod web-b"]
~~~

Sơ đồ tách hai hoạt động:

1. **Phân giải tên:** client hỏi DNS để lấy Service ClusterIP (hoặc endpoint tùy Service/headless). CoreDNS không tự tạo Pod network route.
2. **Chuyển packet:** client gửi tới ClusterIP; dataplane Service chọn endpoint phù hợp được controllers cung cấp qua EndpointSlice và chuyển tiếp tới Pod IP. Phần mạng Pod phải làm PodIP đích có thể reach được.

### 6.1. Service có thể đúng nhưng backend sai

Nếu Service selector không khớp labels Pod hoặc Pod chưa Ready, EndpointSlice có thể không có endpoint **ready** tương ứng. Client có thể resolve DNS ra ClusterIP đúng nhưng không gọi được app. Đó không nhất thiết là lỗi tạo Pod IP của CNI.

Một lỗi phổ biến khác: `Service.port: 80` nhưng `targetPort: 8080`, trong khi container chỉ listen port 80, dẫn tới connection refused/timeout.

### 6.2. DNS trả tên không có nghĩa mạng đã thông

DNS nội bộ thường cung cấp các tên kiểu:

~~~text
web
web.cni-connectivity-lab
web.cni-connectivity-lab.svc
web.cni-connectivity-lab.svc.cluster.local
~~~

Suffix đầy đủ phụ thuộc cluster DNS domain; **không phải cluster nào cũng dùng `cluster.local`**. Với client cùng namespace, `web` thường đủ vì Pod có resolver search path thích hợp; các Pod dùng `dnsPolicy` tùy chỉnh có thể khác.

Nếu dùng `hostNetwork: true`, Pod dùng namespace mạng host thay vì namespace Pod thông thường. Nó thường dùng node IP, có thể gặp host port conflict, và nếu cần cluster DNS phải cân nhắc `dnsPolicy: ClusterFirstWithHostNet`. Đừng áp dụng giả định mỗi Pod hostNetwork có Pod IP riêng như Pod bình thường.

## 7. NetworkPolicy là khả năng bảo mật cần dataplane thực thi

Kubernetes định nghĩa API `NetworkPolicy` để mô tả traffic ingress/egress được phép đối với những Pod được chọn. **API server có thể chấp nhận NetworkPolicy YAML ngay cả khi networking solution chưa hỗ trợ enforcement**. Việc có resource trong API không chứng minh packet đã bị chặn.

### 7.1. Mặc định allow hay deny?

Nếu không có NetworkPolicy chọn một Pod theo một hướng kết nối, Pod đó **không bị isolated theo hướng ấy bởi NetworkPolicy API**, dù firewall/mesh/cloud security policy khác vẫn có thể chặn traffic. Khi có NetworkPolicy chọn Pod với `policyTypes: [Ingress]`, Pod được cô lập theo ingress và chỉ các kết nối ingress được policy cho phép mới được chấp nhận (cùng với một số hành vi implementation có ngoại lệ).

Các NetworkPolicy **cộng dồn quyền allow**, không có thứ tự ưu tiên deny/allow kiểu firewall rule list. Khi xét một kết nối Pod A → Pod B:

- Egress từ A phải được cho phép **nếu A được NetworkPolicy cô lập egress**.
- Ingress tới B phải được cho phép **nếu B được NetworkPolicy cô lập ingress**.
- Cả hai phía phải thỏa những chính sách có hiệu lực và các cơ chế bảo mật ngoài Kubernetes liên quan.

### 7.2. Ví dụ chỉ cho Pod app=client tới web:80

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: web-allow-only-client
  namespace: cni-connectivity-lab
spec:
  podSelector:
    matchLabels:
      app: web
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: client
      ports:
        - protocol: TCP
          port: 80
~~~

Chính sách này chọn **các Pod `app=web` trong namespace lab** và cô lập chiều ingress, chỉ cho Pod có `app=client` cùng namespace kết nối TCP port 80 (theo enforcement của plugin). Nó **không cô lập egress của client** và không định nghĩa chính sách DNS. Các policy khác có thể mở thêm traffic, vì NetworkPolicy là **additive allow**.

Nếu sau đó bạn dùng policy `default-deny-egress` cho client, cần thêm allow traffic DNS tới DNS service và traffic tới web. Nếu chỉ thấy `nslookup` thất bại sau khi bật default-deny, không thể kết luận CNI Pod-to-Pod routing hỏng.

### 7.3. Điều NetworkPolicy không tự làm

- Không cấp Pod IP, không tạo IP routes, không triển khai CNI.
- Không bảo vệ dữ liệu khi ứng dụng có lỗi auth; không thay mTLS, OAuth hoặc authorization.
- Không mặc định hỗ trợ mọi tính năng L7 như HTTP path/method; API NetworkPolicy cơ bản diễn tả peer/port/protocol chủ yếu ở L3/L4.
- Không đảm bảo mọi plugin triển khai giống nhau với `hostNetwork`, node-to-Pod traffic, NAT order, IPv6 hoặc các trường optional.

Vì vậy xác nhận **CNI implementation và chính sách tổ chức hỗ trợ enforcement** trước khi dùng NetworkPolicy làm boundary bảo mật duy nhất.

## 8. Điều kiện node và quá trình bootstrap mạng

### 8.1. CNI có thể là DaemonSet quan trọng

Nhiều giải pháp networking cài một **node agent DaemonSet** để cấu hình route, interface, eBPF hoặc iptables, cùng thành phần control plane riêng. Agent thường cần quyền host, `hostNetwork`, `hostPath` hoặc capabilities nhất định. Các quyền này có rủi ro cao: một lỗi deploy agent có thể làm nhiều node mất kết nối đồng thời.

Tuy nhiên, **không phải cluster nào cũng có DaemonSet tên “cni”**. Có hệ thống tích hợp vào node image, cloud networking agent hoặc operator với nhãn khác. Không xóa DaemonSet trong `kube-system` vì tưởng đó chỉ là Pod phụ.

### 8.2. CNI không sẵn sàng có thể chặn Pod mới

Đường lỗi điển hình:

~~~text
Node được thêm vào cluster
  → kubelet / CRI runtime sẵn
  → CNI config hoặc node agent chưa sẵn
  → CreatePodSandbox gọi setup network thất bại
  → Pod có thể Pending/ContainerCreating
  → Events: FailedCreatePodSandBox / NetworkPluginNotReady / CNI error
~~~

Điều này khác lỗi `ImagePullBackOff`: container chưa chắc đã được bắt đầu để kéo image nếu sandbox network setup thất bại ở bước trước. Thứ tự log/events thực tế phụ thuộc runtime và kubelet.

### 8.3. Vì sao control plane có thể chạy khi CNI chưa hoàn thiện?

Trong một số kiểu bootstrap như control plane static Pods của kubeadm, thành phần điều khiển có thể dùng `hostNetwork: true` và được kubelet khởi động dựa trên manifest cục bộ. Điều đó giúp khởi động API server và network controllers trước khi mạng Pod thông thường hoàn chỉnh.

Đừng suy ngược rằng mọi workload có thể sửa `hostNetwork: true` để vượt qua lỗi CNI. Hành động này thay đổi network isolation, port binding, Pod IP semantics và security posture; không phải giải pháp chữa lỗi networking production.

### 8.4. IPv4, IPv6, dual-stack và Windows

Pod status có thể có `status.podIP` và `status.podIPs`. Với dual-stack, Pod có thể có cả IPv4/IPv6 theo khả năng của cluster, plugin và cấu hình Services. Ứng dụng phải **listen trên địa chỉ tương ứng** và policy/firewall phải hỗ trợ giao thức IP được sử dụng.

Những plugin giải quyết networking Linux qua veth/iptables không mặc nhiên hỗ trợ Windows nodes. Khi chọn CNI, tra compatibility matrix của phiên bản Kubernetes, runtime, OS/node image, IP family, MTU và NetworkPolicy thay vì chỉ thấy tên plugin trong tài liệu.

## 9. Thực hành: Pod IP và Service DNS trong namespace thử nghiệm

Lab tạo Deployment web với hai Pod, Service ClusterIP và Pod client chỉ chạy BusyBox. Mục tiêu là quan sát **Pod-to-Pod direct** và **Service DNS/routing** trên cùng một nhóm đối tượng, không đụng CNI config/node-level files.

### 9.1. Điều kiện và phạm vi

Cần:

- `kubectl` trỏ tới cluster **thử nghiệm**; quyền tạo namespace, Deployment, Service, Pod.
- Có CNI hoạt động; node pull được image Nginx và BusyBox hoặc có mirror tương thích.
- Namespace `cni-connectivity-lab` không nằm dưới chính sách mạng/PodSecurity chặn ví dụ; nếu admission từ chối, tôn trọng policy và điều chỉnh trong môi trường được phép.

Không cần `privileged`, `hostNetwork`, truy cập shell node hoặc quyền sửa DaemonSet `kube-system`.

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl create namespace cni-connectivity-lab
~~~

### 9.2. Manifest web + Service + client

Lưu thành `cni-connectivity-lab.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: cni-connectivity-lab
  labels:
    app: web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      automountServiceAccountToken: false
      containers:
        - name: nginx
          image: docker.io/library/nginx:stable-alpine
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: cni-connectivity-lab
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
---
apiVersion: v1
kind: Pod
metadata:
  name: client
  namespace: cni-connectivity-lab
  labels:
    app: client
spec:
  automountServiceAccountToken: false
  containers:
    - name: client
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
~~~

Ở một số cluster có Pod Security Admission nghiêm ngặt, image Nginx mặc định hoặc securityContext này có thể không được chấp nhận; không sửa policy của tổ chức chỉ để chạy lab. Có thể dùng image đã phê duyệt và bổ sung securityContext theo môi trường.

~~~bash
kubectl apply -f cni-connectivity-lab.yaml
kubectl -n cni-connectivity-lab rollout status deployment/web --timeout=180s
kubectl -n cni-connectivity-lab wait --for=condition=Ready pod/client --timeout=180s
kubectl -n cni-connectivity-lab get deployments,services,pods -o wide
~~~

Nếu Pod không Ready do registry, admission hoặc CNI, kiểm tra `kubectl describe pod` và Events thay vì chuyển sang bước test network chưa có Pod running.

### 9.3. Quan sát Pod IP và nơi Pod được đặt

~~~bash
kubectl -n cni-connectivity-lab get pods -o wide
kubectl -n cni-connectivity-lab get pods \
  -o custom-columns='NAME:.metadata.name,POD_IP:.status.podIP,NODE:.spec.nodeName,HOST_IP:.status.hostIP'

kubectl -n cni-connectivity-lab get pod client \
  -o jsonpath='{.status.podIP}{"\n"}{.status.podIPs[*].ip}{"\n"}'
~~~

Ghi lại **client PodIP**, **web PodIP**, node của mỗi Pod. Nếu client và một web Pod cùng node, bạn đang kiểm tra mạng nội node; nếu khác node, có thể kiểm tra luôn đường cross-node. **Không tuyên bố đã thử được liên node khi thực tế scheduler đặt các Pod trên cùng node.**

### 9.4. Gọi trực tiếp web Pod IP

Với Bash/Unix shell, lấy tên/IP một Pod backend:

~~~bash
WEB_POD=$(kubectl -n cni-connectivity-lab get pods \
  -l app=web -o jsonpath='{.items[0].metadata.name}')

WEB_POD_IP=$(kubectl -n cni-connectivity-lab get pod "$WEB_POD" \
  -o jsonpath='{.status.podIP}')

echo "Backend Pod: $WEB_POD"
kubectl -n cni-connectivity-lab exec client -- \
  wget -T 5 -qO- "http://$WEB_POD_IP:80/"
~~~

Kỳ vọng trả về nội dung trang Nginx mặc định. Đây là phép thử **Pod-to-Pod trực tiếp**: client không cần lookup Service DNS hoặc dùng ClusterIP. Nếu web Pod ở node khác, đường đi bao gồm mạng liên node do networking solution thiết lập.

Khi thử cross-node, cần ít nhất hai node có thể schedule và một backend ở node khác client. Nếu chưa có, có thể chuẩn bị **môi trường lab** với node affinity/labels đã được cho phép; không sửa node labels, taints hoặc route trên cluster dùng chung để ép kết quả.

### 9.5. Gọi qua Service ClusterIP và DNS

~~~bash
kubectl -n cni-connectivity-lab get service web -o wide
kubectl -n cni-connectivity-lab get endpointslices \
  -l kubernetes.io/service-name=web -o wide

kubectl -n cni-connectivity-lab exec client -- \
  nslookup web

kubectl -n cni-connectivity-lab exec client -- \
  wget -T 5 -qO- http://web:80/
~~~

Ở bước này:

- `nslookup web` kiểm tra phân giải tên Service theo resolver trong namespace.
- `wget http://web:80/` kiểm tra toàn tuyến **DNS → ClusterIP → Service dataplane → Pod endpoint**.
- `EndpointSlice` cho biết địa chỉ endpoint và các điều kiện ready/serving/terminating theo cấu hình và phiên bản; Service selector phải chọn đúng các Pod có label `app=web`.

Đọc resolver config của client:

~~~bash
kubectl -n cni-connectivity-lab exec client -- \
  cat /etc/resolv.conf
~~~

Nếu domain cluster không phải `cluster.local`, search path có thể phản ánh suffix khác. Không hardcode `cluster.local` khi kiểm thử DNS trong mọi môi trường.

### 9.6. Tạo phân biệt lỗi DNS/Service và lỗi Pod IP

So sánh kết quả:

| Direct Pod IP | Service ClusterIP/tên | Khu vực nghi ngờ ban đầu |
| --- | --- | --- |
| Thành công | Thành công | Mạng Pod và Service hiện hoạt động cho đường test |
| Thành công | Tên `web` không resolve | CoreDNS, resolver, DNS Service hoặc policy chặn DNS |
| Thành công | DNS resolve nhưng gọi Service lỗi | Selector/EndpointSlice/targetPort, service dataplane, policy |
| Thất bại | Service cũng lỗi | Pod route/CNI, NetworkPolicy/firewall, app listener, node |
| Thất bại với một Pod, thành công với Pod khác | Service có thể chập chờn | Node-specific route, Pod health, endpoint readiness hoặc policy |

Đây là **heuristic để khoanh vùng**, không phải kết luận tuyệt đối: NetworkPolicy có thể áp dụng khác nhau cho direct Pod IP và service-routed traffic; một Service cũng có thể chọn backend ở node khác. Xem Events, endpoints và packet path thực trước khi quy lỗi.

## 10. Lab tùy chọn: kiểm tra CNI có thực thi NetworkPolicy không?

Chỉ thực hiện trên namespace lab. Bài này **không đòi phải có NetworkPolicy enforcement**; nếu CNI không hỗ trợ thì YAML có thể tạo thành công nhưng thử nghiệm không cho kết quả chặn traffic.

### 10.1. Tạo một Pod không được cấp quyền truy cập

Lưu thành `untrusted-client.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: untrusted
  namespace: cni-connectivity-lab
  labels:
    app: untrusted
spec:
  automountServiceAccountToken: false
  containers:
    - name: client
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
~~~

~~~bash
kubectl apply -f untrusted-client.yaml
kubectl -n cni-connectivity-lab wait --for=condition=Ready pod/untrusted --timeout=180s
kubectl -n cni-connectivity-lab exec untrusted -- \
  wget -T 5 -qO- http://web:80/
~~~

Nếu namespace chưa có chính sách hạn chế và mạng thông, client `untrusted` thường gọi được web trước khi tạo NetworkPolicy.

### 10.2. Tạo chính sách chỉ cho client được vào web

Lưu manifest NetworkPolicy ở mục 7.2 thành `web-networkpolicy.yaml` rồi:

~~~bash
kubectl apply -f web-networkpolicy.yaml
kubectl -n cni-connectivity-lab get networkpolicy
kubectl -n cni-connectivity-lab describe networkpolicy web-allow-only-client
~~~

Thử hai Pod:

~~~bash
# Pod app=client được policy cho phép đến web:80.
kubectl -n cni-connectivity-lab exec client -- \
  wget -T 5 -qO- http://web:80/

# Pod app=untrusted không nằm trong danh sách allow.
kubectl -n cni-connectivity-lab exec untrusted -- \
  wget -T 5 -qO- http://web:80/
~~~

Nếu CNI thực thi ingress NetworkPolicy như mong đợi và không có policy mở thêm, client được phép sẽ thành công, `untrusted` thường timeout/thất bại. **Nếu `untrusted` vẫn thành công**, không chỉ dựa một phép thử để khẳng định plugin “hỏng”: có thể có policy khác cộng dồn allow, policy engine chưa hội tụ, pod labels/namespace khác dự kiến, đường kết nối không như dự đoán hoặc plugin không hỗ trợ. Kiểm tra policy thực tế trước.

**Không triển khai default-deny hoặc policy chặn egress trong namespace sản xuất chỉ để thử nghiệm**, vì có thể làm mất DNS, lưu lượng giám sát, phụ thuộc ứng dụng và kết nối control-plane.

### 10.3. Dọn toàn bộ lab

~~~bash
kubectl delete namespace cni-connectivity-lab
~~~

Chỉ chạy khi chắc chắn namespace được tạo riêng cho bài học, không chứa dữ liệu cần giữ. Lệnh xóa tất cả tài nguyên namespaced trong đó; không động tới CNI plugin hoặc cấu hình node.

## 11. Runbook: Pod không có mạng sau khi schedule

Khi Pod mới ở `ContainerCreating` hoặc `Pending` lâu, cần điều tra theo **chuỗi phụ thuộc**:

~~~text
Pod đã schedule vào node chưa?
  → Sandbox được CRI dựng chưa?
    → CNI config/plugin/agent sẵn chưa?
      → Pod có IP/interface và route chưa?
        → Node-to-node path có thông không?
          → NetworkPolicy/firewall có chặn không?
            → App có listen đúng địa chỉ/port không?
              → Service/EndpointSlice và DNS đúng chưa?
~~~

Lệnh đọc an toàn:

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get pods -A -o wide
kubectl -n <NAMESPACE> describe pod <POD_NAME>
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
kubectl describe node <NODE_NAME>
kubectl get daemonsets -A
~~~

Để tìm thành phần networking, xem tài liệu của **bản phân phối/CNI thực tế** rồi mới lọc DaemonSet/Pod/namespace phù hợp. Đừng tự đoán tên như `calico-node`, `cilium` hoặc `flannel` nếu cluster chưa xác nhận.

### 11.1. Triệu chứng và hướng chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Nơi kiểm tra |
| --- | --- | --- |
| `NetworkPluginNotReady` trên node | CNI chưa được cấu hình hoặc runtime chưa nhận plugin | Node conditions, kubelet/runtime Events/log, trạng thái CNI node agent |
| `FailedCreatePodSandBox` | CNI ADD lỗi, IPAM fail, runtime sandbox fail | Pod Events, kubelet/CRI/CNI logs, error message đầy đủ |
| Pod `Pending` và `FailedScheduling` | Node không đủ CPU/memory, taints/affinity/quota | Scheduler Events; **chưa chắc liên quan CNI** |
| Pod không có `status.podIP` | Sandbox chưa sẵn, CNI/IPAM lỗi, trạng thái chưa đồng bộ | Pod Events, runtime/network agent |
| Pod có IP nhưng không gọi Pod cùng node | CNI attachment/route local, policy, app chỉ listen localhost | Pod listener, labels/policy, node dataplane |
| Pod gọi cùng node được, khác node không được | Overlay/underlay route, tunnel, firewall, MTU, cloud SG | Node-to-node network, tunnel/route state, CNI logs |
| Chỉ gói lớn/TLS/chuyển file bị treo | MTU/path MTU mismatch, firewall chặn ICMP | MTU từng lớp, packet capture theo quyền, path MTU |
| Chỉ một số node tạo Pod mới lỗi | CNI agent/node-specific config, IP pool hết, host network | So sánh node Ready, agent logs, IPAM pool và events |
| IPAM exhaustion | Pool/Subnet/IP allocation đã cạn hoặc cleanup chậm | Plugin-specific IPAM state, subnet capacity, orphaned allocations |
| Direct Pod IP chạy, DNS tên Service lỗi | CoreDNS, resolver `dnsPolicy`, DNS Service hoặc policy | `/etc/resolv.conf`, CoreDNS logs, DNS endpoints |
| DNS trả ClusterIP nhưng Service không chạy | Selector sai, EndpointSlice trống, targetPort, kube-proxy/eBPF | `get svc/endpointslices`, Service dataplane, backend Ready |
| NetworkPolicy YAML có nhưng traffic không bị chặn | Plugin không enforce, policy khác allow hoặc selector không khớp | CNI capability, all policies, Pod labels và đường truyền |
| Pod ra Internet lỗi, Pod-to-Pod bình thường | SNAT/egress gateway, NAT, node firewall, DNS upstream | Default route, security groups, proxy, egress policy |
| hostNetwork Pod chạy nhưng Pod thường lỗi | Host network không cần CNI Pod attachment tương tự | CNI setup/CRI và node agent, đừng “chữa” bằng hostNetwork |

### 11.2. Xác nhận cấp mạng trước khi xem ứng dụng

~~~bash
# Địa chỉ và node của Pod
kubectl -n <NAMESPACE> get pod <POD_NAME> \
  -o custom-columns='NAME:.metadata.name,POD_IP:.status.podIP,NODE:.spec.nodeName,HOST_IP:.status.hostIP'

# Chi tiết conditions và Events
kubectl -n <NAMESPACE> describe pod <POD_NAME>

# Service và endpoint được chọn
kubectl -n <NAMESPACE> get svc
kubectl -n <NAMESPACE> get endpointslices
~~~

Nếu `spec.nodeName` còn trống và Pod `FailedScheduling`, scheduler chưa bind Pod; kiểm tra requests, quota, taints, affinity. Nếu đã có node nhưng Pod sandbox không dựng, mới tập trung vào kubelet/CRI/CNI. Nếu Pod IP có và direct Pod traffic hoạt động, chuyển sang Service/DNS/app.

### 11.3. CNI log và quyền quan sát

Tùy cluster, có thể đọc log thành phần agent **đã xác định chính xác**:

~~~bash
kubectl -n <CNI_NAMESPACE> get pods -o wide
kubectl -n <CNI_NAMESPACE> logs pod/<CNI_POD_NAME> \
  -c <CNI_CONTAINER_NAME> --tail=200
~~~

Đây là **mẫu lệnh thay placeholder**, không phải tên namespace/plugin mặc định. Trên managed cluster, log cần truy cập qua cloud diagnostics hoặc node logging system; quyền đọc `kube-system` có thể được hạn chế. Không yêu cầu mở rộng RBAC tùy tiện nếu đang điều tra trong cluster dùng chung.

### 11.4. Không đánh đồng packet drop với CNI ADD lỗi

Nếu Pod có IP, container Running nhưng HTTP timeout, CNI ADD có thể đã thành công. Kết nối vẫn có thể bị NetworkPolicy, host firewall, application listener, routing, MTU, Service dataplane hoặc TLS chặn. Ngược lại, nếu Pod không tạo được sandbox, debug HTTP port/Ingress không phải bước đầu hiệu quả.

## 12. NetworkPolicy, Service và quan sát khi xảy ra sự cố

### 12.1. Phân biệt ba giả thuyết

**Giả thuyết A — DNS hỏng:** `nslookup web` thất bại; direct Pod IP có thể vẫn chạy. Kiểm tra `dnsPolicy`, `resolv.conf`, CoreDNS Service, NetworkPolicy egress tới DNS và CoreDNS Pod readiness.

**Giả thuyết B — Service hỏng:** `nslookup` trả ClusterIP nhưng `wget web` lỗi trong khi direct Pod IP thành công. Kiểm tra `selector`, `EndpointSlice`, `targetPort`, service dataplane, kube-proxy/eBPF và NetworkPolicy.

**Giả thuyết C — Pod network hỏng:** direct Pod IP giữa hai node thất bại; kiểm tra Pod/node address, CNI route/tunnel, firewall node-to-node, IPAM, MTU và plugin logs. Nhưng phải chắc ứng dụng đang listen trên đúng Pod IP/port và policy không chặn.

### 12.2. Các metric hữu ích

| Metric/tín hiệu | Giải thích |
| --- | --- |
| Tỷ lệ Pod sandbox setup failures | Phát hiện CNI ADD/IPAM/CRI lỗi sau thay đổi hạ tầng |
| Node networking readiness | Nhận biết các node không tạo Pod bình thường |
| IP pool utilization | Cảnh báo subnet/pool gần cạn trước khi rollout/HPA tăng |
| Node-to-node packet loss/RTT | Giám sát underlay/tunnel/route |
| DNS query errors/latency | Phân biệt name resolution với dataplane |
| Service endpoint Ready count | Phát hiện selector/readiness làm Service mất backend |
| NetworkPolicy drop counters | Đối chiếu traffic bị chặn có chủ đích với lỗi route |
| MTU/fragmentation/path PMTU failures | Phát hiện lỗi chỉ xảy ra với packet lớn |
| CNI node agent availability | Phát hiện lỗi tập trung ở node pool hoặc version cụ thể |
| conntrack/flow table pressure | Chẩn đoán drop khi connection churn cao, tùy dataplane |

Những metric cụ thể phụ thuộc CNI plugin, kernel, node exporter và hệ thống observability. Đừng giả định mọi plugin cung cấp cùng tên metric hoặc cấu trúc dashboard.

## 13. Các lựa chọn kiến trúc CNI và rủi ro vận hành

| Lựa chọn | Lợi ích | Rủi ro cần đánh giá |
| --- | --- | --- |
| Overlay tunnel | Độc lập phần nào với route Pod CIDR trong underlay | MTU overhead, encapsulation firewall, troubleshooting nhiều lớp |
| Routed/BGP/cloud-native Pod IP | Pod route có thể tích hợp hạ tầng mạng hiện hữu | Route scale, cấu hình underlay, IP capacity/subnet, cloud quotas |
| eBPF dataplane | Có thể cung cấp forwarding/policy/service acceleration và observability | Kernel compatibility, policy semantics, upgrade path, quyền node rất cao |
| NetworkPolicy enforcement | Segmentation ingress/egress theo labels và ports | Sai selector hoặc thiếu DNS allow có thể chặn ứng dụng |
| In-cluster encryption | Có thể bảo vệ dữ liệu Pod-to-Pod trên đoạn mạng phù hợp | Quản lý key, CPU overhead, MTU và observability tradeoff |
| Dual-stack | Hỗ trợ IPv4/IPv6 migration | Chồng chéo policy, route, app binding, DNS và IPAM |
| Multi-network (ví dụ Multus chain) | Pod có thể có thêm interface/network attachment | Complexity cao, IPAM riêng, policy/route không mặc định giống primary CNI |

Các giải pháp thường gặp gồm Calico, Cilium, Flannel, Antrea và các cloud CNI, nhưng **tính năng thực tế phụ thuộc phiên bản, cấu hình và các thành phần đã cài**. Không gán một tính năng như policy, encryption hoặc kube-proxy replacement cho mọi lần cài đặt chỉ vì tên sản phẩm.

### 13.1. Nâng cấp CNI rủi ro hơn thay một ứng dụng thông thường

CNI agent chạy trên nhiều node, thường có quyền truy cập host networking cao. Một lỗi image/config/upgrade có thể ảnh hưởng **Pod mới lẫn Pod đang chạy**, tùy dataplane và cách agent quản lý state.

Runbook nâng cấp nên gồm:

1. Đọc ma trận tương thích Kubernetes, CRI runtime, OS, kernel, node image, CNI/CSI/networking components.
2. Sao lưu/ghi nhận config CNI, IP pools, policy, route modes, MTU và cluster addressing.
3. Thử trên cluster staging hoặc node pool canary theo hướng dẫn vendor.
4. Theo dõi Pod sandbox creation, node readiness, cross-node routes, Service DNS, NetworkPolicy và egress.
5. Có rollback plan được kiểm chứng, không chỉ “kubectl rollout undo DaemonSet” khi có CRDs/dataplane migrations.
6. Tránh thay đồng thời kubelet/runtime, CNI, kernel, CNI operator và policy nếu không có kế hoạch tương thích rõ.

### 13.2. Least privilege cho node networking agent

Một số CNI cần `hostNetwork`, `hostPath`, capabilities hoặc quyền API liên quan Nodes/Pods/NetworkPolicies. Đây là quyền nhạy cảm; giới hạn RBAC/host access theo tài liệu giải pháp, audit thay đổi CRDs và admission settings, và bảo vệ thông tin IP/flow logs khỏi truy cập ngoài ý muốn.

Không tự bật `privileged: true` cho một Pod ứng dụng chỉ để khắc phục lỗi kết nối. Nếu plugin cần quyền đặc biệt, quyền đó thuộc thành phần hạ tầng có chủ sở hữu rõ ràng.

## 14. Case study: thêm node, scale Deployment và network chỉ lỗi khi khác node

**Bối cảnh:** cluster có hai node. Backend web có hai Pod cùng nằm node A. Một node B mới được thêm vào; HPA tăng số replica khiến một Pod mới được scheduler đặt lên B. Service `web` thỉnh thoảng timeout, nhưng Pod cũ trên A vẫn hoạt động.

**Dữ kiện quan sát giả định:**

~~~text
web-aaa  PodIP 10.42.1.10  Node A  Ready=True
web-bbb  PodIP 10.42.1.11  Node A  Ready=True
web-ccc  PodIP 10.42.2.20  Node B  Ready=True

client Node A -> web-aaa direct: OK
client Node A -> web-bbb direct: OK
client Node A -> web-ccc direct: TIMEOUT
DNS web -> ClusterIP: OK
Service web: lúc OK, lúc TIMEOUT tùy backend được chọn
~~~

### Cách suy luận

1. DNS hoạt động; không hợp lý nếu chỉ “restart CoreDNS” ngay.
2. Service có thể điều phối tới endpoint trên B; timeout trùng với direct Pod IP B cho thấy cần điều tra **đường liên node**.
3. Xem node B có CNI node agent healthy, Pod IP trong pool hợp lệ, route từ A tới B và tunnel/firewall/MTU có thông không.
4. Đối chiếu policy ingress/egress của client và web; xem có rule phụ thuộc CIDR/node labels chỉ đúng với A.
5. Chỉ khi xác định nguyên nhân mới sửa route/CNI config/policy ở nguồn quản lý và theo change control.
6. Xác nhận lại direct A→B, Service traffic qua nhiều backend, error rate và latency, không chỉ test thành công một lần.

**Ngộ nhận cần tránh:** Service timeout là lỗi của Service selector *trong mọi trường hợp*. Service có thể chọn endpoint hợp lệ nhưng **Pod-to-Pod network path tới endpoint đó hỏng**. Phép thử direct Pod IP tách được lớp này.

## 15. Câu hỏi tự kiểm tra

**1. Hai container trong một Pod có cần Service để gọi nhau không?**  
Không. Chúng thường chia sẻ network namespace và có thể gọi qua `localhost:<port>` nếu ứng dụng đang listen phù hợp. Một Service chủ yếu giải quyết discovery/routing giữa Pod/workload.

**2. Hai Pod ở node khác nhau có cần map port host để gọi nhau không?**  
Theo mô hình mạng Pod Kubernetes thông thường, không. CNI/networking solution cung cấp Pod IP và đường truyền trực tiếp; ứng dụng gọi Pod IP/port.

**3. CNI plugin có phải kube-proxy không?**  
Không. CNI là giao diện và plugin thiết lập mạng Pod; Service dataplane là chức năng khác. Một số networking solution tích hợp service routing và thay kube-proxy, nhưng không phải yêu cầu CNI bắt buộc.

**4. Kubelet tự gọi plugin CNI như một container trong PodSpec không?**  
Thông thường kubelet yêu cầu CRI runtime dựng Pod sandbox; runtime hoặc networking integration gọi CNI theo cấu hình. Không khai báo CNI trong từng PodSpec bình thường.

**5. Tại sao Pod đã có IP nhưng `nslookup web` vẫn lỗi?**  
Pod IP routing và DNS là hai lớp khác nhau. Cần kiểm tra CoreDNS, DNS Service, resolver và NetworkPolicy egress tới DNS.

**6. `kubectl get networkpolicy` có resource là chắc chắn traffic bị chặn không?**  
Không. CNI/networking dataplane phải hỗ trợ enforcement; thêm nữa, các policy cộng dồn allow và selector có thể không chọn Pod dự kiến.

**7. Vì sao Pod-to-Pod khác node chỉ lỗi khi HTTP response lớn?**  
Có thể do MTU/path MTU, encapsulation hoặc ICMP cần cho PMTUD bị chặn; cần kiểm chứng packet path và logs, không kết luận từ DNS.

**8. Pod IP có thể dùng làm địa chỉ database endpoint lâu dài không?**  
Không nên. Pod bị thay có thể đổi IP; dùng Service, StatefulSet DNS hoặc cơ chế discovery phù hợp với kiến trúc.

**9. Một Pod dùng `hostNetwork: true` có trải qua networking giống Pod thường không?**  
Không. Nó dùng network namespace host, thường mang node IP và có thể xung đột host ports. Không dùng hostNetwork làm giải pháp phổ quát khi CNI hỏng.

**10. `Node.spec.podCIDR` có phải nguồn chính xác duy nhất của mọi CNI IPAM không?**  
Không. Một số CNI sử dụng node PodCIDR, số khác dùng pools/VPC/subnets riêng. Phải tra mô hình plugin đang triển khai.

**11. `FailedScheduling: Insufficient memory` có nghĩa CNI cấp IP lỗi?**  
Không. Scheduler chưa chọn được node vì request budget/constraints; Pod sandbox networking có thể chưa được tạo.

**12. Vì sao direct Pod IP thành công nhưng gọi Service vẫn lỗi?**  
Có thể Service selector/EndpointSlice/targetPort sai, service dataplane lỗi, hoặc policy chặn đường tới Service. So sánh DNS, VIP và endpoint.

**13. NetworkPolicy `Ingress` cho Pod B có chặn Pod B gọi ra ngoài không?**  
Không tự cô lập egress của B. Cần policy egress chọn B nếu muốn giới hạn chiều đó.

**14. Khi Service DNS resolve đúng nhưng chỉ một số lần gọi timeout, cần kiểm tra gì?**  
EndpointSlice backend readiness, node placement, direct Pod IP từng backend và route/policy cho các node tương ứng.

**15. Vì sao không nên xóa CNI DaemonSet để “reset mạng”?**  
Nó có thể là thành phần thiết yếu điều phối dataplane/IPAM cho cả node; xóa sai gây gián đoạn rộng. Cần runbook và quyền hạ tầng phù hợp.

## 16. Bảng ghi nhớ và tài liệu tham khảo

| Điều cần nhớ | Tín hiệu/công cụ |
| --- | --- |
| Mỗi Pod thông thường có Pod IP | `Pod.status.podIP`, `podIPs` |
| Container cùng Pod dùng chung network namespace | `localhost` và port của process |
| CNI setup của Pod sandbox | CRI runtime + CNI `ADD` |
| Dọn attachment khi Pod bị hủy | CNI `DEL` và plugin cleanup |
| IP Address Management | Pod CIDR, pool/VPC IPAM tùy plugin |
| Cross-node connectivity | Overlay tunnel hoặc routed underlay |
| Service virtual endpoint | `Service.spec.clusterIP` |
| Backend endpoints | `EndpointSlice` với Service name label |
| DNS service discovery | CoreDNS/cluster DNS, `/etc/resolv.conf` |
| Ingress/egress isolation | `NetworkPolicy` nếu plugin enforce |
| Pod sandbox setup failure | `FailedCreatePodSandBox`, kubelet/CRI/CNI logs |
| Missing plugin readiness | `NetworkPluginNotReady`, node conditions |
| Routing theo node | `kubectl get pods -o wide`, kiểm tra node IP/route |
| CNI agent tình trạng | `kubectl get daemonsets -A` và logs plugin đã xác định |
| Không dùng Pod IP làm stable endpoint | Service/DNS hoặc discovery phù hợp |

Nguồn tài liệu chính thức để kiểm chứng theo Kubernetes/runtime/CNI version thực tế:

- [Cluster Networking](https://kubernetes.io/docs/concepts/cluster-administration/networking/) — những thành phần của mô hình cluster networking.
- [Services, Load Balancing, and Networking](https://kubernetes.io/docs/concepts/services-networking/) — Pod, Service, DNS và traffic routing.
- [Network Plugins](https://kubernetes.io/docs/concepts/extend-kubernetes/compute-storage-net/network-plugins/) — cách plugin mạng kết hợp với Kubernetes runtime.
- [Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — isolation, allow rules và phụ thuộc CNI enforcement.
- [Service](https://kubernetes.io/docs/concepts/services-networking/service/) — ClusterIP, targetPort và backend selection.
- [EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/) — discovery endpoint và readiness.
- [DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/) — cluster DNS naming và resolv.conf.
- [CNI Specification](https://github.com/containernetworking/cni/blob/main/SPEC.md) — interface, `ADD`/`DEL`/`CHECK` và cấu trúc plugin.
- [Container Runtime Interface](https://kubernetes.io/docs/concepts/architecture/cri/) — giao tiếp kubelet và runtime.

**Kết luận:** mạng Kubernetes đặt ra yêu cầu **Pod có địa chỉ riêng và có thể kết nối xuyên node** theo mô hình cluster, trong khi CNI/runtime đảm nhận thiết lập attachment mạng, IPAM và dataplane thích hợp. **Service, DNS và NetworkPolicy là các lớp logic bổ sung**, có thể được một networking solution tích hợp nhưng không nên đánh đồng với CNI cơ bản. Khi gặp lỗi, hãy kiểm chứng theo thứ tự **scheduling → sandbox/CNI → Pod IP → đường liên node → policy → Service/EndpointSlice → DNS/ứng dụng**. Cách phân lớp này giúp triển khai, cập nhật, giám sát và khắc phục sự cố workload an toàn, có bằng chứng và không phá hủy các thành phần mạng dùng chung.
