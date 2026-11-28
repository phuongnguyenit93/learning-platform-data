# Container network: bề mặt tấn công của mạng container và Kubernetes

**Container network** là tập hợp cơ chế kết nối, phân giải tên, định tuyến và kiểm soát lưu lượng giữa container, pod, node, service, workload và hệ thống bên ngoài. Mạng container cho phép các thành phần trao đổi dữ liệu mà không cần gắn trực tiếp từng ứng dụng với địa chỉ IP cố định. Trong môi trường Kubernetes, mạng pod, CNI, Service, Ingress/Gateway, DNS và NetworkPolicy phối hợp để đưa request đến đúng workload.

Mạng container đồng thời tạo ra nhiều đường truy cập có thể bị lạm dụng. Một pod bị xâm phạm có thể dò tìm service nội bộ, gọi API quản trị, truy cập database hoặc kết nối ra Internet nếu egress quá rộng. Một cổng container có thể vô tình được publish trên mọi interface của node; một Service hoặc Ingress có thể công bố endpoint ra ngoài dự kiến; DNS nội bộ có thể làm lộ topology; một workload có quyền hostNetwork hoặc hostPort có thể làm suy yếu ranh giới giữa pod và node.

Trong quản lý attack surface, cần kiểm kê cả **đường vào (ingress)**, **đường ra (egress)** và **lưu lượng ngang (east-west)**. Phải xác định ai có thể kết nối đến workload, workload được gọi đích nào, network policy được thực thi ở đâu, danh tính của peer được xác minh ra sao và những đường nào có thể bỏ qua gateway hoặc lớp phân đoạn. Mạng riêng hoặc namespace riêng không tự động tạo ra ranh giới tin cậy; cần kết hợp network control, workload identity, authorization, mã hóa và quyền tối thiểu.

## Container network hoạt động như thế nào?

Container thường dùng network namespace để có giao diện mạng, địa chỉ IP, bảng định tuyến và cổng riêng. Runtime hoặc nền tảng container kết nối namespace đó với mạng host hoặc mạng ảo thông qua veth pair, bridge, overlay, routing hoặc cơ chế do cloud cung cấp.

Trong Kubernetes, mỗi pod có một network namespace dùng chung cho các container trong pod. Các container trong cùng pod thường có thể giao tiếp qua localhost và chia sẻ địa chỉ IP của pod. CNI plugin thiết lập kết nối mạng cho pod và có thể cung cấp routing, overlay, IPAM, NetworkPolicy hoặc các khả năng mở rộng khác. Kubernetes Service cung cấp địa chỉ/định danh ổn định để truy cập một nhóm backend pod; dataplane của cluster chuyển tiếp traffic đến endpoint phù hợp.

~~~mermaid
flowchart TB
    EXT[Client / Internet / partner] --> EDGE[Cloud LB / Ingress / Gateway]
    EDGE --> SVC[Kubernetes Service]
    SVC --> POD[Pod network namespace]
    POD --> APP[Application container]
    POD --> SIDE[Sidecar / proxy]
    APP --> DB[Database Service]
    APP --> API[Internal API]
    POD --> DNS[Cluster DNS]
    POD --> EGRESS[Egress gateway / NAT / firewall]
    EGRESS --> OUT[External service]
    CNI[CNI dataplane] -. connect and enforce .-> POD
    NP[NetworkPolicy] -. restrict traffic .-> CNI
    ID[Workload identity / mTLS] -. authenticate peer .-> SIDE
    OBS[Flow logs / network telemetry] -. observe .-> CNI
~~~

Sơ đồ là mô hình khái quát. Từng nền tảng có thể dùng bridge, routing thuần, VXLAN/Geneve overlay, cloud VPC-native networking, eBPF dataplane, kube-proxy hoặc service mesh. Khi đánh giá, cần xác minh cấu hình thực tế và nơi policy được áp dụng thay vì suy luận chỉ từ kiến trúc logic.

## Các lớp mạng cần kiểm kê

| Lớp | Chức năng | Câu hỏi bảo mật |
|---|---|---|
| Container network namespace | Cô lập interface, route và port của container | Container có chia sẻ network namespace với host hoặc container khác không? |
| Pod network | Cung cấp IP và kết nối cho các container trong pod | Pod nào có thể gọi pod nào? Có hostNetwork hoặc hostPort không? |
| CNI plugin | Kết nối pod với mạng cluster và có thể thực thi policy | CNI nào được dùng, phiên bản nào và có hỗ trợ NetworkPolicy không? |
| Node network | Kết nối workload với interface, route và firewall của node | Pod có thể truy cập dịch vụ host hoặc node khác không? |
| Kubernetes Service | Địa chỉ ổn định và định tuyến đến backend | Service type, selector và EndpointSlice có đúng không? |
| Ingress / Gateway | Nhận traffic vào cluster và định tuyến HTTP/TCP | Host, path, TLS, authentication và upstream có bị mở rộng không? |
| Cluster DNS | Phân giải tên Service và endpoint | Ai có thể truy vấn, thay đổi record hoặc lợi dụng DNS để dò topology? |
| NetworkPolicy / firewall | Giới hạn ingress và egress | Policy có được CNI thực thi và có bị bypass không? |
| Service mesh | Proxy, mTLS, routing và L7 authorization | Có đường trực tiếp bỏ qua sidecar hoặc mesh gateway không? |
| Cloud network | VPC/VNet, subnet, route, security group và private endpoint | Cluster có đường đến metadata, control plane hoặc mạng khác không? |

Một kiểm kê chỉ ghi Service và Ingress là chưa đủ. Cần biết cả địa chỉ node, pod CIDR, service CIDR, route, NAT, endpoint riêng, network attachment bổ sung, host networking và các thành phần có thể tạo kết nối trực tiếp.

## Mô hình ingress, egress và east-west

Ba hướng lưu lượng giúp phân loại đường tấn công:

- **North-south ingress:** request đi từ Internet, mạng đối tác hoặc người dùng nội bộ vào cluster/workload.
- **North-south egress:** request từ workload đi ra Internet, SaaS, API đối tác hoặc mạng on-premises.
- **East-west:** request giữa pod, service, namespace, node hoặc cluster với nhau.

~~~mermaid
flowchart LR
    INTERNET[Internet / partner] -->|Ingress| EDGE[Load balancer / Gateway]
    EDGE --> FRONT[Frontend pods]
    FRONT -->|East-west| BACK[Backend pods]
    BACK -->|East-west| DATA[Database / cache]
    BACK -->|Egress| NAT[NAT / egress gateway]
    NAT --> SAAS[External SaaS / API]
    ADMIN[Admin network] -->|Restricted ingress| CONTROL[Management endpoints]
~~~

Mỗi hướng cần policy riêng. Ingress policy xác định ai được gửi request vào workload; egress policy xác định đích workload có thể gọi; east-west policy giới hạn service dependency. Chỉ bảo vệ ingress không ngăn pod bị xâm phạm gọi dữ liệu hoặc dịch vụ nhạy cảm ở bên trong cluster.

## Docker và container runtime networking

Các runtime container thường cung cấp nhiều kiểu network:

| Kiểu mạng | Đặc điểm | Rủi ro cần xem xét |
|---|---|---|
| Bridge | Container kết nối qua bridge ảo trên host | Container cùng network có thể giao tiếp; port publish có thể mở ra host interface |
| User-defined bridge | Bridge riêng do người vận hành tạo, có DNS nội bộ theo runtime | Thành viên network có thể truy cập lẫn nhau; cần tách nhóm ứng dụng |
| Host network | Container dùng network namespace của host | Cô lập mạng suy giảm; port và interface của host có thể bị tác động |
| Overlay | Kết nối container qua nhiều host | Cần bảo vệ control plane, encryption và policy giữa các node |
| Macvlan / ipvlan | Container có kết nối gần như thiết bị mạng riêng | Tăng khả năng tiếp cận mạng vật lý/VLAN; cần kiểm soát switch, IPAM và ACL |
| None | Không thiết lập kết nối mạng thông thường | Vẫn cần xem xét socket, volume hoặc kênh IPC khác |

### Publish port và exposure trên host

Trong Docker, chỉ thị `EXPOSE` trong image chủ yếu là metadata mô tả cổng ứng dụng; nó không tự tạo firewall rule hoặc công bố cổng ra ngoài. Việc publish port bằng `-p` hoặc cấu hình tương đương tạo ánh xạ từ host đến container. Nếu không chỉ định địa chỉ bind, runtime thường publish trên các interface của host theo mặc định. Khi chỉ cần truy cập từ máy host, có thể bind vào loopback, ví dụ:

~~~bash
docker run -p 127.0.0.1:8080:80 example/web
~~~

Đây chỉ là ví dụ cấu hình; cần xác minh hành vi trên phiên bản runtime, firewall, IPv4/IPv6 và nền tảng triển khai thực tế. Không coi việc không có public IP của container là bằng chứng cổng không thể tiếp cận: cổng host, reverse proxy, port forwarding hoặc route nội bộ vẫn có thể tạo đường vào.

### Host network và quyền host

Container dùng host network có thể bỏ qua một số ranh giới network namespace. Kết hợp với privileged mode, hostPath mount hoặc quyền Linux capabilities rộng, workload có thể tiếp cận tài nguyên host với mức độ lớn hơn thiết kế thông thường. Cần hạn chế host networking/hostPort theo nhu cầu rõ ràng, tách workload đặc quyền và ghi nhận ngoại lệ trong inventory.

## Kubernetes pod networking và CNI

Kubernetes yêu cầu pod có thể giao tiếp theo mô hình mạng của cluster; chi tiết thực hiện do CNI plugin và cấu hình cluster quyết định. CNI thường chịu trách nhiệm cấp IP, kết nối pod, route và có thể thực thi policy.

Các câu hỏi cần xác minh:

- CNI plugin và phiên bản đang chạy là gì?
- Pod IP được cấp từ pod CIDR hay tích hợp trực tiếp với VPC/VNet?
- Traffic pod-to-pod đi qua overlay hay routing thuần?
- Node-to-pod và pod-to-node được kiểm soát ra sao?
- NetworkPolicy được hỗ trợ ở mức nào và có thực sự được enforce?
- Có nhiều network attachment, Multus hoặc secondary interface không?
- IPv4, IPv6 hoặc dual-stack có được bật không?
- MTU, fragmentation và routing có thể ảnh hưởng đến TLS hoặc tunnel không?
- Có traffic nào đi qua host network hoặc interface ngoài policy thông thường không?

Không phải mọi CNI đều triển khai mọi tính năng giống nhau. Kubernetes NetworkPolicy API định nghĩa một tập hành vi chuẩn, nhưng enforcement phụ thuộc plugin. Một số CNI có thêm policy cho FQDN, node, host endpoint hoặc L7; đó là khả năng riêng của implementation và cần được ghi rõ.

## Kubernetes Service và các kiểu công bố

Service cung cấp một điểm truy cập ổn định đến nhóm pod. Cần kiểm kê loại Service, selector, port, targetPort, endpoint và nguồn có thể truy cập.

| Service type / cơ chế | Mục đích | Rủi ro cần kiểm soát |
|---|---|---|
| ClusterIP | Truy cập nội bộ cluster qua virtual IP/DNS | Nhiều pod trong cluster có thể truy cập nếu không có policy |
| NodePort | Mở cổng trên node để chuyển traffic vào Service | Có thể tiếp cận từ mạng node hoặc bên ngoài nếu firewall cho phép |
| LoadBalancer | Cấp load balancer bên ngoài hoặc nội bộ tùy cloud | Có thể tạo public exposure ngoài dự kiến |
| ExternalName | Ánh xạ tên Service sang hostname DNS khác | Có thể tạo đường đến đích bên ngoài hoặc gây nhầm lẫn trust boundary |
| Headless Service | Trả DNS record cho endpoint thay vì virtual IP | Lộ endpoint pod và thay đổi topology khi pod scale |
| Ingress / Gateway | Định tuyến HTTP(S) hoặc giao thức được hỗ trợ vào service | Host/path rule, TLS, auth, default backend và controller exposure |

ClusterIP không có nghĩa chỉ workload được phép gọi mới có thể kết nối; mặc định mạng pod có thể khá mở nếu không có policy. NodePort hoặc LoadBalancer không nhất thiết public trong mọi cấu hình, nhưng cần đối chiếu địa chỉ bind, firewall, subnet và loại load balancer thực tế.

### Selector và EndpointSlice

Service selector xác định pod backend; EndpointSlice phản ánh endpoint được định tuyến. Selector quá rộng có thể đưa pod không liên quan vào pool; selector sai hoặc label bị sửa có thể chuyển traffic đến workload khác. Cần kiểm soát quyền sửa label, Service, EndpointSlice và admission policy; theo dõi endpoint bất thường hoặc endpoint không còn owner.

## Ingress, Gateway và TLS termination

Ingress controller hoặc Gateway API thường là cửa vào HTTP(S) của cluster. Nó có thể thực hiện TLS termination, host/path routing, authentication integration, rate limit và chuyển tiếp đến Service. Cần kiểm kê:

- Load balancer phía trước và loại public/internal.
- IngressClass/GatewayClass, controller và namespace quản lý.
- Hostname, wildcard host, path rule, listener và backend service.
- TLS certificate, secret reference, SNI và quy trình rotation.
- Authentication, authorization, rate limit và request size limit.
- Redirect, rewrite, forwarded header và trust proxy configuration.
- Default backend, status endpoint, admin port và metrics endpoint.
- Đường kết nối trực tiếp đến Service hoặc pod bỏ qua ingress.

Không nên tin header như `X-Forwarded-For`, `X-Forwarded-Proto` hoặc identity header từ bất kỳ client nào. Chỉ chấp nhận header do proxy tin cậy đặt lại, đồng thời bảo đảm backend không thể bị gọi trực tiếp để giả mạo header. TLS kết thúc tại load balancer không tự bảo vệ đoạn từ load balancer đến ingress hoặc backend; cần đánh giá mã hóa ở từng hop.

## Kubernetes NetworkPolicy

NetworkPolicy giới hạn lưu lượng đến và đi từ pod dựa trên selector, namespace, IP block và port/protocol. Policy được khai báo qua Kubernetes API, nhưng chỉ có hiệu lực nếu CNI hỗ trợ và thực thi.

### Default deny

Một policy chọn toàn bộ pod trong namespace và không cho phép rule ingress/egress nào sẽ cô lập cả hai hướng:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: payments
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
~~~

Áp dụng default deny có thể làm gián đoạn DNS, metrics, service discovery hoặc kết nối nghiệp vụ nếu chưa có allow rule tương ứng. Nên triển khai theo namespace/workload, quan sát traffic và bổ sung các luồng cần thiết trước khi mở rộng production.

### Chỉ cho phép ingress từ gateway

Ví dụ sau cho phép pod có label `app: orders` nhận TCP port 8080 từ pod gateway trong namespace `edge`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-from-edge-only
  namespace: business
spec:
  podSelector:
    matchLabels:
      app: orders
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: edge
          podSelector:
            matchLabels:
              app: gateway
      ports:
        - protocol: TCP
          port: 8080
~~~

Trong cùng một peer entry, `namespaceSelector` và `podSelector` kết hợp theo điều kiện AND: pod phải thuộc namespace được chọn và có label được chọn. Nếu đặt thành hai peer entry riêng trong danh sách, chúng tạo các lựa chọn OR. Label namespace và label pod cần được quản lý để caller không thể tự gắn nhãn nhằm vượt policy.

### Chỉ cho phép egress đến DNS và database

Policy minh họa cho workload orders chỉ cho phép DNS trong namespace kube-system và TCP port 5432 đến pod database trong namespace data:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-egress-limited
  namespace: business
spec:
  podSelector:
    matchLabels:
      app: orders
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: data
          podSelector:
            matchLabels:
              app: postgres
      ports:
        - protocol: TCP
          port: 5432
~~~

Ví dụ cần điều chỉnh theo label và kiến trúc DNS/CNI thực tế. CoreDNS có thể dùng label khác, chạy nhiều replica hoặc có đường truy cập khác. NetworkPolicy chuẩn không cung cấp allowlist FQDN portable; rule theo IP có thể khó duy trì khi địa chỉ đích thay đổi. Nếu cần kiểm soát egress theo domain, dùng egress proxy/gateway hoặc tính năng riêng của CNI đã được xác minh.

### Cách các NetworkPolicy kết hợp

Đối với một pod đã bị cô lập theo một hướng, lưu lượng được cho phép là hợp của các rule cho phép từ mọi policy chọn pod đó theo hướng tương ứng. Một policy bổ sung có thể mở thêm traffic; nó không nhất thiết ghi đè policy trước. Ingress và egress được xét độc lập. Cần review toàn bộ policy áp dụng cho pod, namespace label, pod label và các rule IP block.

NetworkPolicy chuẩn chủ yếu kiểm soát L3/L4. Nó không thay thế authentication, TLS, authorization ở ứng dụng hoặc policy L7. Hành vi với hostNetwork, node traffic, service NAT, external IP và traffic qua proxy phụ thuộc implementation; cần kiểm thử bằng CNI thực tế.

## DNS và service discovery

DNS trong cluster giúp workload tìm Service theo tên. Nó cũng có thể tiết lộ tên namespace, service, endpoint hoặc cấu trúc môi trường cho workload có quyền truy vấn. DNS là một phần của bề mặt mạng và cần được quản lý như dịch vụ hạ tầng.

Các điểm cần xem xét:

- Ai có thể truy vấn cluster DNS và zone nội bộ?
- DNS record được tạo từ Service, EndpointSlice hay external integration nào?
- Có quyền tạo Service/ExternalName hoặc thay đổi endpoint không?
- Workload có thể gửi DNS query ra resolver ngoài không?
- DNS egress có bị giới hạn và giám sát không?
- Có thể dùng DNS tunneling hoặc truy vấn bất thường để chuyển dữ liệu ra ngoài không?
- Split-horizon DNS và private zone có phân tách theo môi trường không?
- DNS response có được bảo vệ phù hợp trên các đường kết nối nhạy cảm không?

Không cần coi mọi truy vấn DNS nội bộ là đáng ngờ. Nên lập baseline theo workload và phát hiện volume, domain, entropy hoặc pattern khác thường. Tránh ghi toàn bộ query chứa dữ liệu cá nhân hoặc token vào log; áp dụng retention và access control cho DNS telemetry.

## Egress control và bảo vệ cloud metadata

Workload thường cần gọi API bên ngoài, nhưng egress mở toàn bộ có thể cho phép malware tải payload, gửi dữ liệu ra ngoài hoặc tiếp cận endpoint nhạy cảm. Egress policy nên dựa trên dependency thực tế:

- Chỉ cho phép domain/IP/service cần thiết theo chức năng.
- Dùng egress gateway hoặc proxy để kiểm soát và ghi nhận đích.
- Giới hạn protocol và port; tránh cho workload không cần thiết mở kết nối tùy ý.
- Chặn loopback, link-local, private network hoặc metadata endpoint khi không cần.
- Kiểm tra redirect và DNS resolution trong ứng dụng fetch URL để giảm SSRF.
- Tách workload có nhu cầu Internet khỏi workload xử lý dữ liệu nhạy cảm.
- Giám sát DNS, flow logs, proxy logs và kết nối bất thường.

Cloud metadata service có thể cung cấp credential hoặc thông tin cấu hình cho VM/node. Nếu pod bị SSRF hoặc có đường truy cập đến metadata endpoint của node, attacker có thể tìm cách lấy thông tin nhạy cảm tùy nền tảng và cấu hình. Dùng workload identity thay cho credential node dùng chung khi được hỗ trợ; giới hạn quyền node role; cấu hình metadata protection theo hướng dẫn nhà cung cấp; ngăn pod không cần thiết truy cập địa chỉ metadata qua CNI, host firewall hoặc egress proxy. Cần xác minh tương tác thực tế giữa pod network, host network và metadata endpoint, không giả định NetworkPolicy chuẩn luôn chặn được node/host traffic.

## Service mesh và mTLS

Service mesh có thể cung cấp proxy sidecar hoặc ambient dataplane để quản lý mTLS, identity, routing, retry, telemetry và authorization giữa service. Mesh giúp áp dụng policy east-west nhất quán nhưng không tự loại bỏ mọi đường mạng.

Cần kiểm kê:

- Mesh control plane, data plane, gateway và trust domain.
- Cách workload nhận identity và certificate.
- Peer authentication và authorization policy.
- TLS mode giữa sidecar, gateway và backend.
- Có workload không được inject hoặc bypass proxy không?
- Có cổng admin/metrics/debug của proxy được công bố không?
- Policy có áp dụng cho traffic từ hostNetwork, node hoặc ngoài mesh không?
- Certificate rotation, CA trust và thu hồi identity được vận hành ra sao?

mTLS xác minh peer và mã hóa kênh; authorization policy quyết định peer được gọi operation nào. Nếu backend có thể được truy cập trực tiếp bỏ qua proxy, cần có kiểm soát ở backend hoặc network để không làm mất hiệu lực policy của mesh.

## Host, node và pod isolation

Ranh giới giữa container và node cần được xem xét cùng cấu hình mạng:

- `hostNetwork: true` cho pod dùng network namespace của node.
- `hostPort` mở cổng trên node để chuyển traffic đến pod.
- `hostPath` có thể cho container truy cập file cấu hình hoặc socket trên host.
- Privileged container và Linux capabilities rộng có thể làm suy yếu isolation.
- DaemonSet chạy trên nhiều node có thể tạo network listener hoặc quyền truy cập diện rộng.
- Node-local agent, CNI agent và kubelet có endpoint quản trị cần bảo vệ riêng.

Giảm rủi ro bằng cách tránh hostNetwork/hostPort khi không cần, không chạy container privileged tùy tiện, giới hạn capabilities, không mount host socket hoặc hostPath nhạy cảm, dùng Pod Security Standards/admission control và tách workload hệ thống khỏi workload ứng dụng. Network policy không thay thế kiểm soát runtime và quyền node.

## Cloud network integration

Container network thường kết nối với mạng cloud thông qua VPC/VNet, subnet, route table, security group, firewall, NAT, private endpoint và load balancer. Những lớp này có thể bổ sung hoặc tạo ra đường bypass đối với policy trong cluster.

Các câu hỏi cần kiểm kê:

- Pod IP được ánh xạ trực tiếp vào VPC/VNet hay qua overlay?
- Node subnet có route đến database, management plane hoặc mạng on-premises nào?
- Security group áp dụng cho node, pod hoặc network interface nào?
- Load balancer là public hay internal và có listener không cần thiết không?
- NAT gateway có cho phép egress toàn bộ không?
- Private endpoint nào được workload truy cập?
- Peering, transit gateway hoặc VPN có nối sang account/network khác không?
- Firewall và cloud flow logs có bao phủ traffic liên quan không?
- IPv6 có đường public hoặc egress khác IPv4 không?

Không chỉ dựa vào Kubernetes YAML. Cần đối chiếu IaC và trạng thái cloud thực tế, bởi security group, route, load balancer hoặc endpoint có thể được tạo ngoài quy trình khai báo.

## Các đường tấn công thường gặp qua container network

| Đường tấn công | Điều kiện làm tăng rủi ro | Kiểm soát |
|---|---|---|
| Exposed container port | Publish port trên mọi interface hoặc LB public ngoài dự kiến | Kiểm kê port/listener, bind và firewall |
| East-west lateral movement | Pod-to-pod mặc định mở, không có segmentation | NetworkPolicy/CNI policy và workload authorization |
| SSRF to internal service | Workload fetch URL có egress rộng; internal API tin mạng | URL allowlist, egress control và xác thực nội bộ |
| Metadata access | Pod có thể kết nối metadata endpoint hoặc dùng node credential | Workload identity, metadata protection và giới hạn node role |
| DNS discovery / tunneling | DNS không được giới hạn hoặc giám sát | DNS egress policy, resolver kiểm soát và anomaly detection |
| Host network exposure | Pod dùng hostNetwork/hostPort hoặc quyền host rộng | Admission control, least privilege và host firewall |
| Ingress bypass | Backend Service/NodePort/hostPort có đường trực tiếp | Giới hạn listener và enforce auth ở backend |
| Mesh bypass | Backend có thể truy cập ngoài sidecar/proxy | Network restriction và xác thực ở application |
| Namespace trust confusion | Dựa vào namespace label hoặc tên mà không quản lý quyền sửa | RBAC/admission policy và identity riêng |
| Service selector manipulation | Người có quyền sửa label/Service chuyển traffic sang pod khác | RBAC, admission policy và audit endpoint |
| Public LoadBalancer | Service type hoặc annotation tạo LB công khai | Policy kiểm soát exposure, review và cloud inventory |
| Egress data exfiltration | Pod được kết nối tùy ý ra Internet | Egress allowlist, proxy, flow logs và data controls |

## Thiết kế Container network inventory

Mỗi workload hoặc luồng kết nối quan trọng cần được ghi vào inventory để xác định nguồn, đích, policy và owner.

| Trường | Nội dung cần ghi |
|---|---|
| Network flow ID | Định danh luồng hoặc điểm công bố |
| Cluster / environment | Cluster, account/project, region và môi trường |
| Namespace / workload | Namespace, deployment, pod selector và owner |
| Source | Client, pod, namespace, node, partner hoặc external range |
| Destination | Service, pod, node, endpoint, hostname, port và protocol |
| Direction | Ingress, egress hoặc east-west |
| Exposure | Cluster-only, private, VPN/peering hoặc public |
| Network layer | CNI, bridge/overlay, Service, Ingress/Gateway, mesh hoặc cloud |
| Policy | NetworkPolicy, CNI policy, firewall, security group và route |
| Identity | Workload identity, mTLS peer, token audience và caller |
| Authorization | API/operation/object/tenant permission |
| TLS / certificate | TLS hop, termination point, CA và rotation |
| DNS / discovery | Resolver, service name, record owner và external mapping |
| Host privileges | hostNetwork, hostPort, capabilities, hostPath và privileged flag |
| Egress destinations | Domain, IP range, private endpoint và lý do |
| Data classification | Loại dữ liệu qua luồng và mức nhạy cảm |
| Owner / evidence | Nhóm chịu trách nhiệm, IaC, flow log, test và ngày xác minh |

Không ghi token, private key, secret hoặc payload nhạy cảm vào inventory. Với rule có phạm vi lớn, ghi lý do nghiệp vụ, owner và ngày review; không chỉ lưu tên policy.

## Quy trình khám phá và đánh giá Container network

### 1. Xác định phạm vi

Liệt kê cloud account/project, cluster, node pool, namespace, VPC/VNet, subnet, môi trường và owner. Xác định workload, service, ingress, egress gateway, broker, database và endpoint đối tác thuộc phạm vi. Phân biệt production với môi trường thử nghiệm.

### 2. Thu thập cấu hình mạng

Đối chiếu CNI, pod/service CIDR, Service, EndpointSlice, Ingress/Gateway, NetworkPolicy, service mesh, DNS, security group, route, firewall, NAT và load balancer. Dùng IaC và API inventory theo quyền được cấp; ghi lại nguồn và thời điểm.

### 3. Quan sát traffic thực tế

Kết hợp cloud flow logs, CNI/mesh telemetry, DNS logs, gateway access logs và application traces để xác định source, destination, port, protocol, volume và thời điểm. So sánh với dependency khai báo để phát hiện kết nối chưa được ghi nhận.

### 4. Lập bản đồ ingress

Với từng workload, xác định public/private listener, Service type, Ingress/Gateway route, hostPort, nodePort, port publish và đường truy cập trực tiếp. Kiểm tra TLS, authentication, rate limit và header trust. Xác minh không có backend path bỏ qua gateway.

### 5. Lập bản đồ east-west và egress

Ghi dependency giữa pod/service/namespace, database, DNS, metadata, cloud endpoint và external API. Xác định luồng nào cần thiết, luồng nào đang mở rộng và workload nào có thể truy cập Internet hoặc mạng quản trị. Kiểm tra policy thực tế tại CNI, host và cloud.

### 6. Đánh giá identity và policy

Xác minh workload identity, mTLS, token audience, application authorization, NetworkPolicy và firewall. Kiểm tra namespace/pod selector, quyền sửa label, hostNetwork/hostPort và các khả năng bypass. Phân biệt quyền kết nối với quyền gọi operation.

### 7. Kiểm thử có phạm vi

Dùng namespace, workload và endpoint thử nghiệm. Kiểm tra kết nối được phép/bị chặn, DNS, ingress, egress, cross-namespace, TLS, service mesh và đường trực tiếp. Không quét toàn bộ mạng hoặc thử truy cập tài nguyên ngoài danh sách phê duyệt.

### 8. Ghi nhận, ưu tiên và cập nhật inventory

Ghi flow, source/destination, exposure, policy, identity, owner, bằng chứng và mức ưu tiên. Theo dõi khắc phục, xác minh cấu hình cloud/cluster thực tế và cập nhật khi thêm workload, service, route, network attachment hoặc thay đổi CIDR.

## Ví dụ: phân đoạn frontend, orders và database

Một ứng dụng chạy trong Kubernetes có ba nhóm workload:

- Gateway trong namespace edge nhận HTTPS từ load balancer.
- Orders API trong namespace business xử lý nghiệp vụ.
- PostgreSQL trong namespace data lưu đơn hàng.

Thiết kế dự kiến chỉ cho gateway gọi orders trên TCP 8080 và orders gọi PostgreSQL trên TCP 5432. Database không nhận kết nối từ gateway hoặc workload khác. Orders chỉ được truy vấn DNS và không có egress Internet tùy ý.

| Luồng | Quyết định |
|---|---|
| Load balancer → Gateway | Cho phép HTTPS; TLS và policy xác thực tại edge |
| Gateway → Orders | Cho phép từ identity/selector gateway đã xác minh đến port 8080 |
| Orders → PostgreSQL | Cho phép TCP 5432 từ workload orders |
| Gateway → PostgreSQL | Từ chối |
| Unrelated pod → Orders | Từ chối |
| Orders → Internet tùy ý | Từ chối; chỉ mở qua egress gateway nếu có dependency |
| Orders → Cluster DNS | Cho phép DNS đến resolver được quản lý |

NetworkPolicy có thể thể hiện một phần segmentation này. Cần bổ sung TLS/mTLS và authorization ở Orders API, database authentication, cloud firewall và egress policy theo khả năng CNI. Nếu pod có hostNetwork hoặc traffic đi qua host endpoint, cần xác minh policy có bao phủ đường đó hay không.

### Tình huống cần xác minh

| Tình huống | Kết quả mong đợi |
|---|---|
| Gateway hợp lệ gọi Orders | Kết nối được phép và request được xác thực |
| Pod không thuộc gateway gọi Orders | Network policy chặn hoặc application identity từ chối |
| Orders gọi PostgreSQL | Chỉ kết nối đúng port và identity database |
| Gateway gọi thẳng PostgreSQL | Bị chặn |
| Orders gọi một pod không liên quan | Bị chặn nếu không có dependency |
| Orders phân giải tên service hợp lệ | DNS hoạt động qua resolver đã cho phép |
| Orders kết nối đích Internet không nằm trong allowlist | Bị chặn hoặc chuyển qua egress gateway theo thiết kế |
| Service được tạo LoadBalancer public ngoài phê duyệt | Admission/policy phát hiện và ngăn hoặc cảnh báo |

## Ưu tiên rủi ro Container network

Các yếu tố nên dùng khi xếp hạng:

- Workload có public listener hoặc đường truy cập trực tiếp bỏ qua gateway.
- East-west traffic mở rộng giữa nhiều namespace hoặc toàn cluster.
- Pod xử lý dữ liệu nhạy cảm có egress Internet rộng.
- Workload có thể truy cập metadata endpoint, node API hoặc management network.
- NetworkPolicy được khai báo nhưng CNI không enforce hoặc chưa xác minh.
- hostNetwork, hostPort, privileged hoặc hostPath được dùng rộng.
- Service mesh có thể bị bypass hoặc certificate/identity dùng chung.
- LoadBalancer, NodePort hoặc ingress route không có owner.
- DNS, flow logs hoặc telemetry không đủ để điều tra.
- Cloud route, peering hoặc IPv6 tạo đường kết nối ngoài dự kiến.

| Mức ưu tiên | Dấu hiệu gợi ý | Hành động |
|---|---|---|
| Khẩn cấp | Workload không tin cậy có thể truy cập metadata, management API hoặc dữ liệu nhạy cảm; public exposure ngoài dự kiến | Giới hạn đường truy cập theo quy trình ứng phó, xác minh identity và phạm vi ảnh hưởng |
| Cao | East-west traffic hoặc egress quá rộng, backend bypass gateway hoặc policy không được enforce | Áp dụng segmentation, workload identity và kiểm soát egress |
| Trung bình | Inventory, DNS telemetry, TLS hoặc policy review chưa đầy đủ | Bổ sung kiểm soát và xác minh theo thời hạn |
| Thấp | Luồng có owner, exposure rõ, policy tối thiểu và monitoring đầy đủ | Duy trì rà soát định kỳ |

Đây là khung tham khảo; mức ưu tiên thực tế phụ thuộc dữ liệu, khả năng tiếp cận, quyền workload, kiến trúc mạng và bằng chứng.

## Kiểm thử Container network trong phạm vi được phép

Kiểm thử cần xác định cluster, namespace, workload, service, node range, endpoint, port/protocol và thời gian được phép. Dùng workload thử nghiệm và dữ liệu giả lập. Không quét mạng production ngoài phạm vi hoặc thử truy cập node/metadata của hệ thống khác.

Các trường hợp kiểm tra:

- Chỉ listener được phê duyệt có thể truy cập từ vùng mạng tương ứng.
- Service ClusterIP không thể bị truy cập bởi workload không có quyền theo policy.
- NodePort, LoadBalancer và hostPort không tạo public exposure ngoài thiết kế.
- Ingress/Gateway route, TLS và default backend hoạt động đúng.
- Backend không thể bị gọi trực tiếp để bỏ qua authentication/authorization ở gateway.
- NetworkPolicy được CNI thực thi theo cả ingress và egress.
- Default-deny không vô tình mở rộng rule qua policy khác.
- DNS chỉ hoạt động qua resolver được phê duyệt và có quan sát phù hợp.
- Egress đến Internet, metadata và private network bị giới hạn theo nhu cầu.
- mTLS xác minh workload peer; backend từ chối kết nối không có identity cần thiết.
- Pod không thể dùng hostNetwork/hostPort ngoài ngoại lệ đã phê duyệt.
- IPv4/IPv6, dual-stack và route cloud có cùng mức bảo vệ dự kiến.
- Flow logs, DNS logs và mesh telemetry ghi nhận được kết nối quan trọng mà không lộ secret.
- CNI, ingress controller và service mesh không có cổng quản trị công khai ngoài dự kiến.

Ghi expected result, actual result, source workload, destination, port, policy, request ID, bằng chứng tối thiểu và giới hạn. Nếu một luồng không được phép vẫn kết nối thành công, dừng phép thử tiếp theo trên đích đó và báo theo quy trình của tổ chức.

## Duy trì inventory theo vòng đời

Container network thay đổi thường xuyên khi workload scale, service được tách, namespace mới được tạo, CNI được nâng cấp hoặc cloud network được chỉnh sửa. Cần cập nhật inventory khi:

- Thêm hoặc xóa namespace, deployment, pod label hoặc network attachment.
- Thay CNI, pod CIDR, service CIDR, MTU, overlay hoặc routing.
- Thêm Service, NodePort, LoadBalancer, Ingress, Gateway hoặc hostPort.
- Thay DNS, service discovery, egress gateway, NAT hoặc external dependency.
- Thêm hoặc sửa NetworkPolicy, CNI policy, firewall hoặc security group.
- Thay service mesh, mTLS, trust domain hoặc certificate authority.
- Thay cloud route, peering, private endpoint hoặc IPv6.
- Thay quyền workload, hostNetwork, privileged mode hoặc node pool.
- Phát hiện traffic bất thường, policy bypass hoặc exposure ngoài dự kiến.

Nên đưa kiểm tra network exposure vào code review, admission control, IaC review và release pipeline. Các rule có thể phát hiện Service type LoadBalancer, hostNetwork, hostPort, privileged pod hoặc NetworkPolicy thiếu, nhưng cần đánh giá theo bối cảnh và ngoại lệ đã phê duyệt. Khi ngừng workload, xóa listener, route, DNS record, security group rule và policy cũ; xác minh không còn traffic hợp lệ trước khi thu hồi.

Các chỉ số hữu ích gồm tỷ lệ namespace có default-deny phù hợp, tỷ lệ workload có egress policy, số public listener chưa có owner, số workload hostNetwork/hostPort, số policy chưa được CNI xác minh, số đường backend bypass gateway, số workload có thể truy cập metadata và thời gian xử lý flow không rõ owner.

## Những nhầm lẫn thường gặp

- **Pod có IP riêng nên được cô lập.** IP riêng chỉ là cách định địa chỉ; pod có thể vẫn kết nối đến nhiều workload nếu không có policy.
- **ClusterIP là private nên không cần authorization.** ClusterIP hạn chế cách công bố nhưng không quyết định workload nào được gọi Service.
- **EXPOSE mở firewall cho container.** EXPOSE chủ yếu là metadata; publish port và firewall là cấu hình khác.
- **NetworkPolicy được khai báo là chắc chắn có hiệu lực.** CNI phải hỗ trợ và enforce; cần kiểm thử dataplane thực tế.
- **Default deny ingress cũng chặn egress.** Hai hướng được cô lập độc lập; cần khai báo policy cho cả hai khi mục tiêu là chặn cả hai.
- **Một policy allow ghi đè mọi policy deny.** NetworkPolicy chuẩn dùng mô hình cộng hợp các rule cho phép đối với pod bị cô lập theo hướng đó; cần xem toàn bộ policy áp dụng.
- **Namespace là ranh giới bảo mật tuyệt đối.** Namespace hỗ trợ tổ chức và selector; RBAC, admission, network policy và workload identity mới tạo các kiểm soát tương ứng.
- **Service mesh thay thế NetworkPolicy.** Mesh bảo vệ identity/L7 ở các đường được mesh quản lý; network segmentation vẫn cần thiết và có thể có đường bypass.
- **Private subnet không cần egress control.** NAT, peering và route có thể cho phép workload đi đến nhiều đích.
- **TLS kết thúc ở ingress là đủ.** Đoạn ingress-to-service hoặc service-to-service vẫn cần đánh giá theo dữ liệu và threat model.
- **DNS chỉ phục vụ tìm service.** DNS còn có thể tiết lộ topology, tạo đường egress và mang tín hiệu exfiltration.
- **HostNetwork chỉ là tối ưu hiệu năng.** Nó làm thay đổi ranh giới network namespace và có thể mở rộng khả năng truy cập host.

## Tự kiểm tra

1. Phân biệt ingress, egress và east-west traffic trong cluster.
2. Network namespace, pod network và CNI phối hợp như thế nào?
3. Vì sao ClusterIP không đồng nghĩa với authorization?
4. Phân biệt ClusterIP, NodePort, LoadBalancer, Ingress/Gateway và ExternalName.
5. NetworkPolicy cần điều kiện gì để thực sự được enforce?
6. Default-deny ingress và egress được áp dụng độc lập ra sao?
7. Vì sao cần kiểm tra hostNetwork, hostPort và metadata endpoint?
8. Service mesh và mTLS bảo vệ những gì, và những đường nào có thể bypass?
9. Những trường nào cần ghi trong Container network inventory?
10. Những thay đổi nào cần kích hoạt rà soát lại container network?

## Kết luận

Container network là bề mặt kết nối giữa container, pod, node, service, cluster và mạng cloud. Quản lý an toàn cần lập bản đồ ingress, egress và east-west; hiểu CNI, Service, Ingress/Gateway, DNS, NetworkPolicy, service mesh và cloud routing; đồng thời xác minh identity và quyền ở từng hop. Phân đoạn mạng, egress control, TLS/mTLS, workload identity, giới hạn host networking và telemetry giúp thu hẹp đường truy cập và giảm lateral movement. Khi network inventory được đối soát với cấu hình cluster, cloud và traffic thực tế, tổ chức có thể phát hiện listener ngoài dự kiến, policy bypass và dependency không còn cần thiết trước khi chúng trở thành đường tấn công.
