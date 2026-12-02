# Nhận diện vai trò của lớp mạng và giải pháp mạng bổ sung

Một ứng dụng trong Kubernetes thường gồm nhiều Pod chạy trên các node khác nhau. Các Pod cần gọi nhau, tìm dịch vụ bằng tên ổn định, nhận lưu lượng từ bên ngoài và truy cập những hệ thống ngoài cluster. Kubernetes cung cấp các đối tượng mạng và một mô hình kết nối chung; các thành phần mạng như CNI plugin, DNS, Service proxy, Ingress/Gateway và service mesh đảm nhiệm những phần việc khác nhau để hoàn thiện đường đi của lưu lượng.

Hiểu vai trò từng lớp giúp chọn đúng giải pháp và xác định vị trí lỗi. Ví dụ, Pod có thể đã được cấp IP nhưng không gọi được Pod ở node khác do lỗi routing; Service có thể tồn tại nhưng không có endpoint sẵn sàng; DNS có thể phân giải đúng nhưng NetworkPolicy chặn kết nối; hoặc Ingress đã nhận request nhưng không chuyển tiếp được tới backend.

## 1. Mô hình mạng cơ bản của Kubernetes

Kubernetes đặt ra một số nguyên tắc mạng cho Pod:

- Mỗi Pod có một địa chỉ IP riêng trong mạng Pod của cluster.
- Các Pod có thể giao tiếp với nhau qua mạng cluster mà không cần NAT địa chỉ nguồn giữa Pod với Pod theo mô hình mạng Kubernetes.
- Các node có thể giao tiếp với Pod theo mô hình mạng cluster; chi tiết đường đi do CNI và hạ tầng mạng triển khai.
- Các container trong cùng Pod dùng chung network namespace, bao gồm địa chỉ IP và cổng mạng. Chúng có thể giao tiếp qua `localhost`.
- Địa chỉ IP của Pod có thể thay đổi khi Pod được tạo lại. Ứng dụng nên dùng Service hoặc cơ chế discovery phù hợp thay vì lưu cố định Pod IP.

Mô hình này tạo ra một mạng logic thống nhất cho workload. Kubernetes không bắt buộc mọi cluster phải dùng cùng một cách triển khai dataplane; cluster có thể dùng overlay, định tuyến trực tiếp, tích hợp mạng cloud hoặc kết hợp nhiều cơ chế.

### Những phạm vi giao tiếp thường gặp

| Phạm vi | Ví dụ | Thành phần liên quan |
| --- | --- | --- |
| Container trong cùng Pod | API container gọi sidecar qua `localhost` | Network namespace của Pod |
| Pod tới Pod | `frontend` gọi `backend` qua Pod IP | CNI, routing, NetworkPolicy |
| Pod tới Service | Client gọi `orders.default.svc.cluster.local` | Service, EndpointSlice, kube-proxy hoặc dataplane thay thế, DNS |
| Client bên ngoài vào cluster | Người dùng gọi API qua HTTPS | Load balancer, Ingress controller hoặc Gateway |
| Pod đi ra hệ thống ngoài | Workload gọi database hoặc API bên ngoài | CNI, route, NAT/egress gateway, firewall, DNS |

```mermaid
flowchart LR
    U[Client bên ngoài] --> LB[Load balancer]
    LB --> GW[Ingress / Gateway]
    GW --> S[Service]
    S --> P1[Pod backend A]
    S --> P2[Pod backend B]
    P1 <-->|Pod network / CNI| P2
    P1 --> DNS[CoreDNS]
    P1 --> E[External API / database]
```

Sơ đồ thể hiện các lớp thường gặp. Đường đi thực tế phụ thuộc loại Service, cấu hình dataplane, CNI, hạ tầng cloud và chính sách bảo mật của cluster.

## 2. CNI: kết nối mạng cho Pod

Container Network Interface (CNI) là giao diện tiêu chuẩn để runtime gọi plugin mạng khi thiết lập hoặc gỡ network namespace của Pod sandbox. Trong Kubernetes, kubelet phối hợp với container runtime; runtime gọi CNI plugin để cấu hình kết nối mạng của Pod trên node.

Một triển khai CNI thường đảm nhiệm các công việc như:

1. Tạo interface cho Pod và kết nối interface đó với dataplane của node.
2. Cấp địa chỉ IP cho Pod thông qua thành phần IP Address Management (IPAM).
3. Thiết lập route, bridge, tunnel hoặc quy tắc chuyển tiếp để Pod liên lạc trong cluster.
4. Có thể triển khai NetworkPolicy, mã hóa mạng, quan sát lưu lượng hoặc các tính năng nâng cao khác tùy plugin.

CNI là giao diện tích hợp; Kubernetes không tự cung cấp một plugin CNI duy nhất cho mọi cluster. Quản trị viên chọn và cài một giải pháp phù hợp với hạ tầng, yêu cầu hiệu năng, chính sách mạng và mô hình vận hành.

### Overlay và routed/underlay networking

Hai mô hình thường gặp để kết nối Pod giữa các node:

| Mô hình | Cách hoạt động | Ưu điểm | Đánh đổi |
| --- | --- | --- | --- |
| Overlay | Đóng gói gói tin Pod bên trong gói tin vận chuyển qua mạng node, thường dùng VXLAN hoặc Geneve | Có thể tạo mạng Pod logic trên hạ tầng IP hiện có; giảm yêu cầu thay đổi router vật lý | Thêm overhead đóng gói, cần tính MTU và chẩn đoán thêm lớp tunnel |
| Routed / underlay | Mạng hạ tầng định tuyến trực tiếp tới Pod CIDR hoặc địa chỉ Pod | Có thể giảm overhead encapsulation và tận dụng routing của hạ tầng | Cần tích hợp route, IPAM và giới hạn bảng định tuyến với mạng bên dưới |
| Cloud VPC-native | Pod nhận địa chỉ hoặc interface từ mạng VPC/VNet của nhà cung cấp | Tích hợp với route, firewall và công cụ mạng cloud | Phụ thuộc giới hạn IP, interface và cơ chế cấp phát của nền tảng cloud |

Không có mô hình tốt nhất cho mọi cluster. Overlay thường dễ triển khai trên hạ tầng mạng không hỗ trợ route Pod CIDR; routed networking có thể phù hợp khi tổ chức kiểm soát được fabric và muốn tránh encapsulation. VPC-native phù hợp với nền tảng cloud có tích hợp CNI riêng. Cần kiểm tra MTU, số lượng địa chỉ IP, khả năng mở rộng route và yêu cầu bảo mật.

### Ví dụ một số họ CNI

| Giải pháp | Vai trò thường gặp |
| --- | --- |
| Calico | CNI, routing hoặc overlay tùy cấu hình, và thực thi NetworkPolicy |
| Cilium | CNI dựa trên eBPF, NetworkPolicy, quan sát lưu lượng và có thể thay thế một số chức năng kube-proxy |
| Flannel | Mạng Pod đơn giản, thường dùng overlay; các tính năng policy thường cần thành phần khác |
| Cloud CNI của nhà cung cấp | Cấp IP và kết nối Pod theo mạng VPC/VNet hoặc dataplane riêng của cloud |

Khả năng cụ thể thay đổi theo phiên bản và cấu hình. Khi lựa chọn, hãy kiểm tra tài liệu triển khai của giải pháp đang dùng thay vì suy ra mọi tính năng chỉ từ tên sản phẩm.

## 3. Service: địa chỉ ổn định cho nhóm Pod

Pod IP không ổn định qua vòng đời của Pod. `Service` cung cấp một điểm truy cập ổn định cho nhóm Pod được chọn bằng label selector. Khi Pod được thay thế hoặc readiness thay đổi, các endpoint của Service được cập nhật theo trạng thái workload.

Khi tạo Service kiểu ClusterIP, Kubernetes cấp một địa chỉ IP ảo ổn định trong phạm vi cluster. Client gọi Service bằng IP hoặc DNS; dataplane chuyển tiếp lưu lượng tới một endpoint phù hợp.

### Các loại Service chính

| Loại Service | Mục đích | Cách truy cập |
| --- | --- | --- |
| `ClusterIP` | Truy cập dịch vụ bên trong cluster; là loại mặc định | ClusterIP hoặc DNS nội bộ |
| `NodePort` | Mở một cổng trên các node để truy cập Service | `NodeIP:NodePort`, thường kết hợp với load balancer |
| `LoadBalancer` | Yêu cầu tích hợp load balancer bên ngoài hoặc của cloud | Địa chỉ IP/hostname do môi trường cung cấp |
| `ExternalName` | Ánh xạ tên Service tới một hostname bên ngoài qua DNS CNAME | DNS name của Service |
| Headless Service | Không cấp ClusterIP; công bố DNS cho các endpoint | DNS trả về địa chỉ endpoint, thường dùng với StatefulSet |

### Ví dụ Service cho API

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders
spec:
  type: ClusterIP
  selector:
    app: orders
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
```

Service trên nhận kết nối TCP cổng 80 và chuyển tới cổng 8080 của các Pod có label `app: orders` và đủ điều kiện làm endpoint. `port` là cổng của Service; `targetPort` là cổng đích trong Pod. Nếu selector không khớp label hoặc không có Pod sẵn sàng, Service có thể tồn tại nhưng không có endpoint phục vụ.

### EndpointSlice

EndpointSlice lưu thông tin các endpoint thuộc Service theo từng nhóm. Control plane cập nhật EndpointSlice khi Pod được tạo, xóa hoặc thay đổi trạng thái sẵn sàng. Dataplane sử dụng thông tin endpoint để chuyển tiếp lưu lượng.

```bash
kubectl get services
kubectl get endpointslices -l kubernetes.io/service-name=orders
```

Khi Service không hoạt động, cần kiểm tra selector và EndpointSlice trước khi kết luận lỗi nằm ở CNI hoặc kube-proxy. Service không tự khởi chạy Pod; workload controller chịu trách nhiệm duy trì Pod.

## 4. Service dataplane: kube-proxy và các giải pháp thay thế

Service IP là địa chỉ ảo. Để gói tin tới ClusterIP được chuyển đến một Pod endpoint, cluster cần một dataplane thực hiện ánh xạ và cân bằng lưu lượng.

Trong mô hình phổ biến, `kube-proxy` theo dõi Service và EndpointSlice rồi lập trình các quy tắc chuyển tiếp trên node. Các chế độ thường gặp gồm:

- **iptables:** dùng các quy tắc netfilter để chuyển tiếp và phân phối kết nối tới endpoint.
- **IPVS:** dùng Linux IP Virtual Server để thực hiện cân bằng ở tầng mạng với các thuật toán được hỗ trợ.
- **Dataplane thay thế:** một số CNI dùng eBPF hoặc cơ chế riêng để xử lý Service, có thể không cần kube-proxy.

Kube-proxy không phải proxy HTTP chạy trong đường đi của từng request theo nghĩa reverse proxy thông thường. Nó chủ yếu cấu hình dataplane trên node. Một số CNI có thể thay thế chức năng này; không nên giả định cluster nào cũng có kube-proxy Pod.

## 5. DNS và Service Discovery

CoreDNS thường cung cấp DNS nội bộ cho cluster. Khi Service được tạo, DNS có thể công bố tên dạng:

```text
<service>.<namespace>.svc.cluster.local
```

Ví dụ Service `orders` trong namespace `commerce` có thể được truy cập qua `orders.commerce.svc.cluster.local`. Pod cùng namespace thường có thể gọi bằng tên ngắn `orders`, tùy search domain trong cấu hình DNS của Pod.

DNS giúp ứng dụng tìm dịch vụ theo tên thay vì phải biết ClusterIP hoặc Pod IP. Khi endpoint thay đổi, Service DNS vẫn giữ tên ổn định; dataplane sử dụng endpoint hiện hành.

### Headless Service và StatefulSet

Headless Service được khai báo bằng `clusterIP: None`. Thay vì trả về một ClusterIP đại diện, DNS có thể trả về địa chỉ của các endpoint. Kết hợp với StatefulSet, mỗi Pod có thể có tên DNS ổn định theo ordinal, hữu ích cho các ứng dụng cần nhận diện từng thành viên.

Ví dụ tên thường gặp:

```text
db-0.db-headless.data.svc.cluster.local
db-1.db-headless.data.svc.cluster.local
```

Khả năng DNS công bố endpoint còn phụ thuộc trạng thái readiness và cấu hình Service, bao gồm `publishNotReadyAddresses` nếu ứng dụng cần khám phá thành viên chưa sẵn sàng. Cần cân nhắc kỹ vì công bố endpoint chưa sẵn sàng có thể khiến client kết nối tới Pod chưa thể phục vụ.

### DNS không thay thế kết nối mạng

Phân giải tên thành công chỉ chứng minh DNS trả về bản ghi. Nó không bảo đảm:

- Endpoint còn hoạt động.
- NetworkPolicy cho phép kết nối.
- Route, firewall hoặc dataplane không bị lỗi.
- Ứng dụng đang lắng nghe đúng cổng và giao thức.

Vì vậy, khi DNS trả về đúng IP nhưng request thất bại, hãy kiểm tra kết nối TCP/UDP, Service endpoint, policy và ứng dụng theo từng lớp.

## 6. Ingress và Gateway: đưa lưu lượng từ bên ngoài vào cluster

Service kiểu ClusterIP chỉ cung cấp điểm truy cập nội bộ. Để công bố ứng dụng HTTP/HTTPS ra bên ngoài, cluster thường sử dụng LoadBalancer cùng Ingress controller hoặc Gateway implementation.

### Ingress

Ingress là API mô tả quy tắc định tuyến HTTP/HTTPS tới Service, thường theo hostname và path. Bản thân Ingress resource chỉ là cấu hình; cần có Ingress controller để quan sát resource và thực thi routing bằng reverse proxy hoặc load balancer.

Ví dụ:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: shop
spec:
  ingressClassName: public
  rules:
    - host: shop.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: shop-web
                port:
                  number: 80
```

Ingress controller cần được cài đặt và cấu hình với class tương ứng. Tên `public` trong ví dụ phải khớp với `IngressClass` thực tế. TLS có thể được khai báo trong Ingress và cần Secret chứa chứng thư theo cấu hình controller.

### Gateway API

Gateway API là bộ API mạng có vai trò rõ hơn và khả năng mở rộng cao hơn cho nhiều loại routing. Các đối tượng cốt lõi thường gặp:

| Đối tượng | Vai trò |
| --- | --- |
| `GatewayClass` | Chỉ định controller/implementation quản lý loại Gateway |
| `Gateway` | Mô tả điểm vào, listener, cổng, giao thức và cấu hình liên quan |
| `HTTPRoute` | Định nghĩa quy tắc định tuyến HTTP tới backend |
| `GRPCRoute`, `TLSRoute`, `TCPRoute`, `UDPRoute` | Các loại route cho giao thức tương ứng, tùy API version và implementation hỗ trợ |

Gateway API phù hợp khi cần phân chia trách nhiệm giữa nhóm quản trị hạ tầng và nhóm phát triển ứng dụng, hoặc cần các tính năng routing phức tạp. Ingress vẫn được sử dụng rộng rãi; lựa chọn phụ thuộc khả năng của controller và nhu cầu của tổ chức.

### LoadBalancer, NodePort và đường vào từ Internet

Load balancer bên ngoài thường đưa lưu lượng tới NodePort hoặc dataplane được tích hợp với Service `LoadBalancer`. Ingress/Gateway nhận lưu lượng HTTP/HTTPS rồi chuyển tiếp tới Service backend. Với giao thức TCP/UDP hoặc yêu cầu L4, có thể dùng Service `LoadBalancer` hoặc Gateway implementation hỗ trợ giao thức tương ứng.

Không nên nhầm LoadBalancer, Ingress và Service: LoadBalancer cung cấp điểm vào từ mạng ngoài; Ingress/Gateway áp dụng quy tắc routing; Service đại diện cho nhóm endpoint backend.

## 7. NetworkPolicy: kiểm soát Pod nào được giao tiếp

NetworkPolicy là API khai báo chính sách mạng ở tầng L3/L4 cho Pod. Chính sách có thể giới hạn ingress (lưu lượng vào Pod) và egress (lưu lượng đi ra từ Pod) theo namespace, Pod selector, IP block và cổng.

Một điểm quan trọng: NetworkPolicy resource chỉ có tác dụng khi CNI hoặc thành phần mạng của cluster hỗ trợ thực thi NetworkPolicy. Việc API server chấp nhận manifest không đồng nghĩa dataplane đang áp dụng policy.

### Cách policy áp dụng

- Pod được một hoặc nhiều NetworkPolicy chọn sẽ trở thành Pod bị cô lập theo hướng ingress hoặc egress mà policy chỉ định.
- Các rule cho phép của nhiều policy được cộng gộp (additive); một policy khác không thể tạo rule deny để ghi đè rule allow theo cách ACL ưu tiên thứ tự.
- Nếu không có policy nào chọn Pod cho một hướng, hướng đó mặc định cho phép mọi kết nối theo mô hình NetworkPolicy chuẩn.
- Một khi Pod bị cô lập theo một hướng, lưu lượng chỉ được phép nếu có rule phù hợp trong tập policy chọn Pod đó.

### Ví dụ: chỉ cho frontend gọi backend

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-to-orders
  namespace: commerce
spec:
  podSelector:
    matchLabels:
      app: orders
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
```

Policy này chọn Pod `app: orders` trong namespace `commerce` và chỉ cho phép ingress TCP cổng 8080 từ Pod `app: frontend` trong cùng namespace. Các kết nối khác tới Pod được chọn sẽ bị chặn theo hướng ingress nếu không có policy khác cho phép.

Để tạo default deny, có thể chọn tất cả Pod trong namespace bằng `podSelector: {}` và khai báo hướng ingress/egress cần cô lập nhưng không thêm rule cho phép. Sau đó bổ sung các policy allow cần thiết. Cần kiểm tra các luồng phụ thuộc như DNS, metrics, health check và truy cập dịch vụ ngoài để tránh chặn nhầm.

NetworkPolicy chuẩn không cung cấp kiểm soát theo URL, HTTP method, JWT hoặc nội dung request. Các yêu cầu L7 cần Ingress/Gateway, service mesh hoặc firewall/proxy phù hợp.

## 8. Service mesh và giải pháp mạng bổ sung

Service mesh bổ sung lớp điều khiển lưu lượng giữa các dịch vụ, thường thông qua proxy dữ liệu ở mỗi Pod hoặc một kiến trúc proxy khác. Mesh có thể cung cấp mTLS, xác thực workload, retry, timeout, circuit breaking, traffic splitting và telemetry.

Các thành phần phổ biến:

- **Data plane:** proxy xử lý lưu lượng thực tế giữa workload, ví dụ sidecar proxy hoặc proxy được triển khai theo mô hình ambient.
- **Control plane:** phân phối cấu hình, chứng thư, chính sách và thông tin discovery tới proxy.
- **Identity và mTLS:** xác thực workload và mã hóa kết nối dịch vụ với dịch vụ.
- **Traffic management:** chia tỷ lệ traffic giữa phiên bản, timeout, retry, giới hạn kết nối và circuit breaking.
- **Observability:** cung cấp metric, trace và log cho các kết nối giữa dịch vụ.

Service mesh không thay thế CNI hoặc Service. CNI cung cấp kết nối IP cơ bản; Service và DNS giúp định vị backend; mesh bổ sung chính sách và điều khiển lưu lượng ở tầng ứng dụng hoặc transport. Một số mesh tích hợp sâu với CNI/eBPF hoặc gateway, nhưng ranh giới trách nhiệm vẫn cần được hiểu rõ.

### Khi nào cần service mesh?

Mesh hữu ích khi có nhiều dịch vụ cần mTLS hai chiều, chính sách định danh nhất quán, traffic splitting hoặc telemetry xuyên suốt. Với cluster nhỏ, ít dịch vụ hoặc yêu cầu mạng đơn giản, chi phí vận hành proxy, chứng thư, control plane và debug có thể lớn hơn lợi ích.

Retry cần được cấu hình cẩn thận. Nếu client tự retry và mesh cũng retry, số request có thể tăng đột biến. Retry thao tác ghi không idempotent có thể gây tác dụng phụ trùng lặp. Hãy xác định timeout tổng, giới hạn retry và chính sách circuit breaker theo ngân sách độ trễ của ứng dụng.

## 9. Egress và kết nối tới hệ thống bên ngoài

Pod thường cần gọi API bên ngoài, cơ sở dữ liệu nằm ngoài cluster hoặc dịch vụ cloud. Đường đi egress có thể bao gồm:

1. Pod gửi gói tin qua interface được CNI cấu hình.
2. Node hoặc dataplane định tuyến gói tin ra mạng bên ngoài.
3. Nếu mạng ngoài không định tuyến được Pod CIDR, node hoặc egress gateway có thể thực hiện SNAT để dùng địa chỉ có thể định tuyến.
4. Firewall, security group, NAT gateway hoặc proxy kiểm tra và chuyển tiếp lưu lượng.
5. DNS phân giải hostname đích trước khi kết nối.

Với workload cần địa chỉ nguồn ổn định để allowlist, có thể dùng NAT gateway, egress gateway hoặc giải pháp SNAT có kiểm soát. Cần kiểm tra nhà cung cấp CNI/cloud có giữ nguyên Pod IP, dùng node IP hay địa chỉ egress riêng.

Egress NetworkPolicy có thể giới hạn Pod chỉ được gọi tới CIDR hoặc cổng cần thiết nếu CNI hỗ trợ. Tuy nhiên, policy L3/L4 không hiểu hostname hoặc URL theo cách tổng quát; quản lý egress theo domain có thể cần proxy hoặc giải pháp chuyên dụng.

## 10. Chọn giải pháp theo nhu cầu

| Nhu cầu | Thành phần thường dùng | Điều cần xác minh |
| --- | --- | --- |
| Cấp IP và kết nối Pod giữa các node | CNI plugin | IPAM, routing, overlay/underlay, MTU, hiệu năng và hỗ trợ NetworkPolicy |
| Gọi dịch vụ bằng tên ổn định | Service và CoreDNS | Selector, EndpointSlice, DNS search domain và TTL/cache |
| Truy cập dịch vụ nội bộ cluster | ClusterIP | Dataplane Service, endpoint và policy |
| Công bố ứng dụng HTTP/HTTPS | LoadBalancer kết hợp Ingress hoặc Gateway | Controller, TLS, hostname, routing và health check |
| Cấp địa chỉ ngoài cho dịch vụ L4 | Service `LoadBalancer` hoặc NodePort với LB | Hỗ trợ cloud, firewall, source IP và health check |
| Phân đoạn mạng giữa Pod | NetworkPolicy với CNI hỗ trợ | Hướng ingress/egress, namespace selector, DNS và rule cho phép |
| mTLS, traffic splitting, telemetry liên dịch vụ | Service mesh | Identity, proxy overhead, retry, certificate lifecycle và vận hành |
| Egress có IP nguồn ổn định | NAT gateway hoặc egress gateway | SNAT, route, allowlist và log/audit |

Nên bắt đầu từ yêu cầu cụ thể: kết nối Pod, discovery, công bố dịch vụ, phân đoạn bảo mật hay điều khiển L7. Tránh cài thêm nhiều lớp nếu một thành phần hiện có đã đáp ứng mục tiêu và được vận hành tốt.

## 11. Chẩn đoán sự cố theo từng lớp

Khi request không đi được từ client tới backend, hãy lần theo đường đi của lưu lượng thay vì thay đổi đồng thời nhiều cấu hình.

| Triệu chứng | Lớp cần kiểm tra | Dấu hiệu và lệnh gợi ý |
| --- | --- | --- |
| Pod không nhận IP hoặc không lên `Running` | CNI / IPAM | `kubectl describe pod`; log CNI và kubelet trên node; kiểm tra dải IP còn trống |
| Pod gọi Pod khác trên node khác thất bại | CNI / routing / MTU / NetworkPolicy | Thử kết nối Pod IP; kiểm tra route, tunnel, policy và MTU |
| Service tồn tại nhưng không có backend | Selector / EndpointSlice / readiness | `kubectl get endpointslices`; kiểm tra label và Pod `Ready` |
| Gọi Service bằng IP được nhưng bằng tên thất bại | CoreDNS / DNS config | `kubectl exec` kiểm tra `/etc/resolv.conf`, truy vấn DNS và log CoreDNS |
| DNS trả đúng IP nhưng kết nối bị timeout | Dataplane / policy / firewall / app | Kiểm tra TCP/UDP, NetworkPolicy, route, port listener và log ứng dụng |
| Pod gọi Internet thất bại | Egress / NAT / DNS / firewall | Kiểm tra DNS, route mặc định, SNAT, NAT gateway và egress policy |
| Truy cập ngoài cluster vào Ingress lỗi | LoadBalancer / Ingress controller / Gateway | Kiểm tra địa chỉ LB, controller Pod, IngressClass/Gateway, TLS và backend Service |
| Chỉ một số node không truy cập được Service | Node dataplane / CNI agent | So sánh route, kube-proxy hoặc eBPF map, agent và firewall giữa node tốt/xấu |

Các lệnh cơ bản:

```bash
# Kiểm tra Pod, node và Service
kubectl get pods -A -o wide
kubectl get services -A
kubectl get endpointslices -A

# Xem DNS và NetworkPolicy
kubectl get pods -n kube-system
kubectl get networkpolicies -A

# Xem cấu hình và sự kiện
kubectl describe pod <pod-name>
kubectl describe service <service-name>
kubectl get events -A --sort-by=.metadata.creationTimestamp

# Kiểm tra cấu hình Ingress/Gateway
kubectl get ingress,ingressclass -A
kubectl get gateways,httproutes -A
```

Một số lệnh có thể trả về “resource type not found” nếu cluster chưa cài CRD Gateway API hoặc chưa bật loại tài nguyên tương ứng. Kiểm tra tài nguyên thực sự được cài trước khi coi đó là lỗi của ứng dụng.

## 12. Những nhầm lẫn thường gặp

- **CNI và Service làm cùng một việc:** không đúng. CNI kết nối Pod vào mạng; Service cung cấp điểm truy cập ổn định cho nhóm endpoint.
- **Service tự tạo hoặc tự sửa Pod:** không đúng. Workload controller quản lý Pod; Service chỉ chọn và công bố endpoint.
- **CoreDNS chuyển tiếp gói tin tới backend:** không đúng. DNS phân giải tên; dataplane Service và mạng mới chuyển tiếp kết nối.
- **Ingress resource tự mở cổng Internet:** không đúng. Cần Ingress controller và thường cần load balancer hoặc điểm vào mạng phù hợp.
- **NetworkPolicy được áp dụng chỉ vì API server nhận manifest:** không đúng nếu CNI không hỗ trợ thực thi policy.
- **NetworkPolicy kiểm soát URL và HTTP method:** không đúng. NetworkPolicy chuẩn chủ yếu giới hạn L3/L4; kiểm soát L7 cần proxy, gateway hoặc mesh.
- **Service mesh thay thế toàn bộ mạng Pod:** không đúng. Mesh bổ sung điều khiển và bảo mật lưu lượng, còn mạng Pod cơ bản vẫn cần được triển khai.
- **DNS phân giải thành công nghĩa là dịch vụ khỏe:** không đúng. Cần kiểm tra endpoint, route, policy và ứng dụng.
- **Mọi cluster đều chạy kube-proxy:** không đúng. Một số dataplane CNI có thể thay thế các chức năng Service của kube-proxy.

## Tự kiểm tra

**Tình huống 1:** Hai Pod ở hai node khác nhau không thể gọi nhau bằng Pod IP. Những thành phần nào thuộc lớp mạng cần kiểm tra trước?

**Tình huống 2:** Service `orders` có ClusterIP và DNS phân giải đúng, nhưng request timeout. Bạn sẽ kiểm tra EndpointSlice, NetworkPolicy và dataplane theo thứ tự nào?

**Tình huống 3:** Một tổ chức muốn chỉ cho frontend gọi backend qua TCP 8080, đồng thời muốn mã hóa và xác thực danh tính giữa các dịch vụ. NetworkPolicy và service mesh đảm nhiệm phần nào?

**Tình huống 4:** Ứng dụng truy cập được bằng ClusterIP trong cluster nhưng người dùng Internet không truy cập được. Những lớp công bố dịch vụ nào cần kiểm tra?

Gợi ý trả lời:

1. Kiểm tra CNI/IPAM, Pod interface và route giữa node, overlay/underlay, MTU, firewall và NetworkPolicy. Xác nhận hai Pod có IP và trạng thái mạng đúng.
2. Kiểm tra EndpointSlice có endpoint sẵn sàng và đúng port; kiểm tra policy ingress/egress; sau đó kiểm tra kube-proxy hoặc dataplane thay thế, route và listener của backend.
3. NetworkPolicy giới hạn kết nối L3/L4 tới TCP 8080 từ Pod frontend. Service mesh có thể cung cấp mTLS, xác thực workload, quản lý chứng thư và telemetry; cần cấu hình hai lớp phù hợp để không chặn luồng hợp lệ.
4. Kiểm tra Service type, địa chỉ LoadBalancer, firewall/security group, Ingress controller hoặc Gateway, listener, TLS, route tới backend Service và endpoint readiness.

Khi thiết kế mạng cho workload, hãy phân biệt lớp kết nối Pod, lớp Service/discovery, lớp công bố dịch vụ và lớp bảo mật/điều khiển lưu lượng. CNI, Service, DNS, Ingress/Gateway, NetworkPolicy và service mesh bổ sung cho nhau; chọn đúng vai trò giúp cluster dễ vận hành và sự cố dễ khoanh vùng.
