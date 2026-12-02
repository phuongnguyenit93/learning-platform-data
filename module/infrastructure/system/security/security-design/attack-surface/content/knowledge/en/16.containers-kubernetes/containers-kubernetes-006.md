# Service

Trong Kubernetes, Service là tài nguyên API cung cấp một điểm truy cập ổn định cho một nhóm Pod hoặc một đích dịch vụ bên ngoài. Pod có thể được tạo lại, đổi IP hoặc di chuyển giữa các node; Service cung cấp tên DNS và, với các loại phù hợp, một địa chỉ IP/port ổn định để client không phải theo dõi từng Pod. Service thường được dùng cho giao tiếp service-to-service, truy cập ứng dụng trong cluster và công bố ứng dụng ra mạng bên ngoài.

Service là một phần quan trọng của container và Kubernetes attack surface. Một Service type LoadBalancer hoặc NodePort có thể mở đường truy cập từ bên ngoài; selector quá rộng có thể đưa traffic tới Pod không dự kiến; quyền sửa Service, Pod label hoặc EndpointSlice có thể thay đổi đích của traffic; và một Service trông có vẻ nội bộ vẫn có thể cho phép workload khác trong cluster gọi tới nếu không có kiểm soát mạng và xác thực ở ứng dụng.

Service chủ yếu cung cấp discovery và phân phối traffic ở tầng mạng. Nó không tự xác thực người gọi, không quyết định người dùng nào được đọc dữ liệu và không thay thế NetworkPolicy, workload identity, TLS hay authorization trong ứng dụng. Cần đánh giá Service cùng Pod, namespace, DNS, Ingress/Gateway, load balancer cloud, network policy và quyền Kubernetes API.

Bài học này hướng dẫn cách hiểu Service object, các loại ClusterIP/NodePort/LoadBalancer/ExternalName và headless Service, cách selector và EndpointSlice xác định backend, cách DNS service discovery hoạt động, cách kiểm soát exposure trong cluster và cloud, cách bảo vệ thay đổi cấu hình, đồng thời kiểm thử đường đi traffic trong phạm vi được phê duyệt.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vai trò của Service trong Kubernetes networking và service discovery.
- Phân biệt ClusterIP, NodePort, LoadBalancer, ExternalName và headless Service.
- Hiểu các trường port, targetPort, nodePort, selector và appProtocol.
- Giải thích cách EndpointSlice biểu diễn các backend endpoint.
- Đánh giá tác động của readiness, publishNotReadyAddresses và session affinity.
- Kiểm kê Service, DNS name, listener, endpoint và exposure path.
- Hạn chế truy cập bằng NetworkPolicy, RBAC, cloud firewall và workload identity.
- Bảo vệ Service public/private và tích hợp với Ingress hoặc Gateway API.
- Nhận diện rủi ro selector sai, endpoint giả mạo, DNS và external target.
- Kiểm thử traffic routing, policy và thay đổi Service trong môi trường được duyệt.

## 1. Service trong kiến trúc Kubernetes

Pod là đơn vị triển khai ứng dụng có địa chỉ IP riêng trong cluster. Pod có thể bị thay thế khi rollout, scale, reschedule hoặc node failure. Client không nên phụ thuộc vào IP của một Pod cụ thể.

Service tạo một abstraction ổn định cho tập endpoint. Với Service thông thường có ClusterIP, Kubernetes cấp một virtual IP trong phạm vi cluster. Cơ chế dataplane của cluster chuyển traffic gửi tới IP/port đó tới một endpoint phù hợp. Cơ chế thực thi có thể dùng kube-proxy với iptables, IPVS hoặc nftables, hoặc một dataplane khác như eBPF tùy nền tảng.

Luồng cơ bản:

~~~mermaid
flowchart LR
    C[Client Pod] -->|DNS name / ClusterIP| S[Kubernetes Service]
    S --> E[EndpointSlice]
    E --> P1[Ready Pod A]
    E --> P2[Ready Pod B]
    E --> P3[Ready Pod C]
    P1 --> APP[Application container]
    P2 --> APP
    P3 --> APP
~~~

Service và EndpointSlice là hai đối tượng khác nhau. Service mô tả cách client tiếp cận dịch vụ và cách chọn endpoint; EndpointSlice chứa các địa chỉ endpoint được liên kết với Service. Controller thường duy trì EndpointSlice dựa trên selector và trạng thái Pod. Với Service không có selector, endpoint có thể được quản lý riêng theo cơ chế phù hợp.

### 1.1. Service không phải là lớp authorization

Một Service có thể làm cho Pod có thể được gọi qua địa chỉ ổn định, nhưng không tự xác định caller có quyền nghiệp vụ hay không. Nếu một Pod có thể kết nối tới ClusterIP, điều đó không chứng minh request hợp lệ.

Cần tách các câu hỏi:

- **Discovery:** Client tìm được dịch vụ bằng tên hoặc địa chỉ nào?
- **Reachability:** Network path có cho phép client kết nối tới endpoint không?
- **Authentication:** Backend xác minh caller là ai bằng cách nào?
- **Authorization:** Caller được phép thực hiện thao tác nào trên resource nào?
- **Confidentiality/integrity:** Traffic có được bảo vệ bằng TLS/mTLS không?
- **Operations:** Ai được phép tạo, sửa, expose hoặc xóa Service?

Service giải quyết chủ yếu discovery và routing. Các lớp còn lại cần được thiết kế riêng và phối hợp.

## 2. Cấu trúc Kubernetes Service

Một Service manifest thường khai báo apiVersion, kind, metadata, spec, selector và ports. Tùy type, có thể có thêm trường liên quan tới external traffic, load balancer, session affinity hoặc address family.

Ví dụ ClusterIP tối giản:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: commerce
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: orders-api
    app.kubernetes.io/component: api
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
~~~

Trong ví dụ:

- port là cổng Service mà client sử dụng.
- targetPort là cổng container/Pod endpoint mà traffic được chuyển tới.
- targetPort có thể là số hoặc tên port được khai báo trong Pod.
- selector chọn Pod có label khớp.
- protocol thường là TCP; UDP hoặc SCTP có thể được dùng khi ứng dụng hỗ trợ và cluster cho phép.

Không cần để Service port trùng với container port. Có thể công bố port 80 và chuyển tới port 8080 bên trong Pod. Cần đặt tên port rõ ràng để dễ kiểm kê và tránh nhầm lẫn khi nhiều port được khai báo.

### 2.1. Service selector

Selector thường dùng equality-based label matching để chọn Pod. Ví dụ:

~~~yaml
selector:
  app: billing
  tier: backend
~~~

Chỉ Pod có cả hai label với giá trị tương ứng mới khớp selector. Selector không phải cơ chế xác thực danh tính. Bất kỳ principal nào có quyền cập nhật Pod label hoặc Service selector có thể làm thay đổi tập backend được chọn.

Nên dùng label có namespace rõ ràng như `app.kubernetes.io/name`, `app.kubernetes.io/component` và quản lý chúng qua deployment template. Tránh selector chung chung như `app: api` nếu nhiều ứng dụng hoặc môi trường có thể dùng cùng label.

### 2.2. Named targetPort

Named targetPort cho phép Service tham chiếu tới container port bằng tên:

~~~yaml
ports:
  - name: http
    port: 80
    targetPort: http
~~~

Tên port cần nhất quán trong Pod template. Khi đổi container port, cần cập nhật Pod và Service theo một release có kiểm soát. Kiểm tra EndpointSlice sau rollout để xác minh port endpoint thực tế được công bố đúng.

### 2.3. appProtocol

Trường appProtocol là gợi ý về giao thức ứng dụng cho một Service port. Nó không tự bật TLS, không xác thực peer và không bảo đảm ứng dụng thực sự tuân thủ giao thức đã khai báo. Cần dùng theo khả năng của cluster, proxy hoặc service mesh và kiểm thử behavior thực tế.

## 3. Các loại Service

Kubernetes định nghĩa các type chính: ClusterIP, NodePort, LoadBalancer và ExternalName. Headless Service là Service có `clusterIP: None`, không phải một type độc lập nhưng có semantics discovery khác.

| Type | Mục đích | Exposure điển hình |
|---|---|---|
| ClusterIP | Truy cập nội bộ trong cluster | Virtual IP nội bộ |
| NodePort | Mở một port trên các node | Có thể truy cập qua node address và nodePort |
| LoadBalancer | Tích hợp load balancer bên ngoài cluster | Thường có external hoặc internal cloud LB |
| ExternalName | Cung cấp DNS alias tới hostname ngoài cluster | DNS CNAME, không proxy traffic |
| Headless | Discovery trực tiếp các endpoint | DNS trả về địa chỉ endpoint thay vì ClusterIP |

Type chỉ là một phần của exposure. Một ClusterIP vẫn có thể truy cập từ nhiều namespace nếu network policy cho phép; một LoadBalancer có thể được cấu hình internal theo provider; một NodePort có thể bị chặn ở firewall nhưng vẫn cần được kiểm kê.

## 4. ClusterIP

ClusterIP là type mặc định. Kubernetes cấp một virtual IP nội bộ để các client trong cluster gọi Service. ClusterIP thường không được route trực tiếp từ Internet, nhưng điều đó không đồng nghĩa chỉ một workload được phép truy cập.

### 4.1. Khi nào dùng

- Giao tiếp giữa API và backend.
- Truy cập database hoặc cache trong cluster.
- Internal service endpoint cho worker.
- Backend cho Ingress hoặc Gateway controller.
- Service discovery cho ứng dụng chạy trong cluster.

### 4.2. Rủi ro

- Workload trong namespace khác có thể gọi Service nếu không có NetworkPolicy phù hợp.
- Backend có thể tin mọi request đến từ cluster network.
- Selector quá rộng có thể đưa traffic tới Pod ngoài dự kiến.
- Port hoặc service name có thể bị dò qua DNS và kết nối nội bộ.
- ClusterIP không ngăn workload bị compromise truy cập dịch vụ khác.

### 4.3. Kiểm soát

- Áp dụng default-deny NetworkPolicy theo namespace hoặc workload rồi mở đúng luồng cần thiết.
- Xác thực workload bằng mTLS hoặc identity-aware mechanism khi yêu cầu.
- Backend kiểm tra authorization độc lập.
- Giới hạn quyền list/watch Service, EndpointSlice và Pod.
- Đặt selector cụ thể và quản lý label qua template.
- Không expose management/debug port trong cùng Service với public application port nếu không cần.
- Theo dõi traffic east-west và truy cập khác baseline.

## 5. NodePort

NodePort cấp một port trên các node trong cluster để chuyển traffic tới Service. Port thường được chọn từ dải NodePort do cluster cấu hình; dải mặc định phổ biến là 30000-32767 nhưng có thể thay đổi.

NodePort có thể được dùng bởi load balancer ngoài cluster hoặc trong một số kiến trúc truy cập trực tiếp. Nó làm tăng số điểm mạng cần bảo vệ vì node address và nodePort có thể trở thành đường truy cập.

### 5.1. Rủi ro

- NodePort có thể mở trên nhiều node, không chỉ node đang chạy Pod.
- Firewall hoặc security group cấu hình rộng có thể cho phép Internet truy cập trực tiếp.
- NodePort có thể bypass một số policy ở edge nếu người dùng truy cập thẳng node.
- Lộ node address và port tạo điều kiện dò dịch vụ.
- Một Service nội bộ có thể bị công bố ngoài ý muốn do manifest hoặc chart mặc định.

### 5.2. Kiểm soát

- Chỉ dùng NodePort khi kiến trúc cần.
- Giới hạn inbound bằng cloud security group, firewall hoặc network ACL.
- Không mở dải NodePort rộng ra Internet.
- Rà soát node public IP và route table.
- Kiểm tra external load balancer có phải đường truy cập duy nhất hay không.
- Theo dõi thay đổi Service type và nodePort.
- Ưu tiên private load balancer hoặc gateway đã được quản lý khi phù hợp.

### 5.3. NodePort address và externalIPs

NodePort có thể được bind trên các địa chỉ node theo cấu hình dataplane. Một số triển khai kube-proxy hỗ trợ giới hạn địa chỉ lắng nghe bằng cấu hình `nodePortAddresses`; các dataplane khác có cơ chế riêng. Kiểm tra interface thực tế và firewall thay vì giả định NodePort chỉ mở trên địa chỉ private.

Trường `externalIPs` của Service cho phép khai báo các IP mà network bên ngoài đã định tuyến tới node. Kubernetes không tự cấp phát, sở hữu hoặc thiết lập route cho các IP này. Nếu người có quyền sửa Service khai báo IP không thuộc phạm vi được phép và mạng lại định tuyến IP đó tới cluster, traffic có thể bị nhận hoặc chuyển hướng ngoài dự kiến. Chỉ dùng `externalIPs` khi network owner đã cấp và quản lý địa chỉ; kiểm soát RBAC và đối chiếu route/firewall.

## 6. LoadBalancer

Type LoadBalancer yêu cầu nền tảng cung cấp hoặc tích hợp một load balancer bên ngoài. Trong cloud, controller có thể tạo load balancer, listener, target group/backend pool và health check dựa trên Service manifest cùng annotation/class của provider.

LoadBalancer có thể được tạo ở chế độ public hoặc internal tùy provider và cấu hình. Không giả định mọi Service type LoadBalancer đều public, cũng không giả định nó private chỉ vì backend nằm trong cluster.

### 6.1. Rủi ro

- Public load balancer được tạo ngoài ý muốn.
- Security group hoặc firewall cho phép source quá rộng.
- Listener mở port không cần thiết.
- Health check hoặc backend target cấu hình sai.
- Annotation provider-specific thay đổi scheme, subnet, target type hoặc access policy.
- Load balancer tồn tại sau khi Service bị thay đổi hoặc xóa không đúng cách.
- Client có thể truy cập node/backend trực tiếp ngoài load balancer.
- Cross-zone hoặc cross-network routing làm rộng trust boundary.

### 6.2. Kiểm soát

- Xác định rõ public hay internal trước khi tạo Service.
- Dùng `loadBalancerClass` và annotation theo chuẩn platform được phê duyệt.
- Giới hạn source range nếu implementation hỗ trợ và xác minh policy cloud thực tế.
- Rà soát listener, subnet, security group, target group và health check.
- Dùng TLS tại edge và TLS/mTLS tới backend theo threat model.
- Cấp quyền cloud controller/service account tối thiểu.
- Đối chiếu tài nguyên cloud được tạo với Service object.
- Audit thay đổi scheme, IP, DNS, certificate và firewall.
- Kiểm tra `allocateLoadBalancerNodePorts` và NodePort liên quan nếu provider/controller sử dụng đường backend qua node; không giả định mọi implementation có cùng behavior.

Ví dụ minh họa Service LoadBalancer nội bộ; annotation cụ thể phụ thuộc cloud provider:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: reports-internal
  namespace: analytics
  annotations:
    service.example.com/scheme: internal
spec:
  type: LoadBalancer
  selector:
    app.kubernetes.io/name: reports
  ports:
    - name: https
      port: 443
      targetPort: https
~~~

`service.example.com/scheme` chỉ là placeholder, không phải annotation chuẩn Kubernetes. Phải thay bằng cấu hình được nhà cung cấp hỗ trợ và xác minh load balancer thực tế có internal scheme.

### 6.3. Source ranges và external traffic policy

Một số implementation hỗ trợ giới hạn source IP range qua `loadBalancerSourceRanges`. Không phải cloud controller nào cũng triển khai giống nhau; cần xác minh enforcement ở cloud firewall/security group thay vì chỉ dựa vào YAML.

`externalTrafficPolicy: Local` có thể giữ source IP client trong một số dataplane và chỉ chuyển external traffic tới endpoint trên node nhận traffic. Điều này ảnh hưởng phân phối tải, health check và khả năng có node không có endpoint. `Cluster` có thể chuyển tiếp tới endpoint ở node khác và thường có thể làm thay đổi source IP tùy dataplane. Kiểm tra semantics của nền tảng trước khi chọn.

## 7. ExternalName

ExternalName tạo DNS CNAME từ tên Service trong cluster tới một hostname bên ngoài. Nó không tạo ClusterIP, không tạo proxy và không tự chuyển tiếp kết nối.

Ví dụ:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: partner-api
  namespace: integrations
spec:
  type: ExternalName
  externalName: api.partner.example
~~~

Client tra cứu tên Service sẽ nhận alias DNS tới hostname được chỉ định. Kết nối thực tế từ client tới hostname đó phụ thuộc DNS, routing, egress policy và TLS.

### 7.1. Rủi ro

- Principal có quyền sửa ExternalName có thể đổi đích DNS của ứng dụng.
- Workload có thể bị hướng tới hostname ngoài dự kiến.
- TLS hostname/SNI có thể không khớp tên Service mà client sử dụng.
- DNS resolution có thể thay đổi theo thời gian.
- Egress tới đích bên ngoài có thể vượt policy nếu không giới hạn.
- ExternalName có thể tạo kỳ vọng sai rằng traffic đang được proxy hoặc kiểm soát bởi Service.

ExternalName không phải proxy SSRF theo nghĩa tự fetch URL thay caller, nhưng có thể thay đổi kết quả discovery của ứng dụng. Nếu consumer dùng DNS name này để kết nối, cần kiểm soát đích egress và xác minh TLS hostname.

### 7.2. Kiểm soát

- Chỉ cho phép ExternalName khi có use case rõ ràng.
- Allowlist hostname đích và quản lý thay đổi qua review.
- Dùng egress NetworkPolicy/firewall phù hợp.
- Không dùng ExternalName để thay thế service mesh hoặc TLS validation.
- Theo dõi DNS resolution và certificate.
- Hạn chế RBAC sửa Service trong namespace tích hợp.

## 8. Headless Service

Headless Service được tạo bằng `clusterIP: None`. Thay vì cung cấp virtual IP để proxy tới endpoint, DNS có thể trả về địa chỉ của các endpoint phù hợp. Client hoặc thư viện sẽ tự chọn địa chỉ và thực hiện kết nối trực tiếp tới Pod.

Headless Service thường được dùng với StatefulSet, database cluster hoặc workload cần discovery từng member.

Ví dụ:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: database-peers
  namespace: data
spec:
  clusterIP: None
  selector:
    app.kubernetes.io/name: database
  ports:
    - name: peer
      port: 7000
      targetPort: peer
~~~

### 8.1. Rủi ro và kiểm soát

- DNS có thể trả nhiều Pod IP; client cần xử lý endpoint thay đổi.
- Client kết nối trực tiếp tới Pod nên cần policy bảo vệ từng endpoint.
- Không có ClusterIP proxy path như Service thông thường.
- Cần xác minh TLS identity theo tên/identity của từng Pod.
- Readiness và publishNotReadyAddresses ảnh hưởng endpoint được công bố.
- NetworkPolicy vẫn cần kiểm soát traffic tới Pod.
- Client không được xem địa chỉ Pod là bằng chứng identity.

Với StatefulSet, DNS record có thể gắn với từng Pod qua governing Service. Bảo đảm client xử lý đúng lifecycle khi Pod restart, scale hoặc thay đổi endpoint.

## 9. Selector và EndpointSlice

EndpointSlice là tài nguyên Kubernetes biểu diễn một nhóm endpoint thuộc Service. Kubernetes chia endpoint thành nhiều slice để hỗ trợ scale tốt hơn so với một danh sách endpoint lớn. EndpointSlice thường chứa địa chỉ, port, protocol, address type và điều kiện trạng thái của endpoint.

Các condition có thể bao gồm:

- ready: endpoint có sẵn sàng nhận traffic theo semantics của controller/dataplane hay không.
- serving: endpoint có đang phục vụ hay không, kể cả trong một số trạng thái termination.
- terminating: endpoint đang kết thúc hay không.

Cách sử dụng các condition và hành vi routing phụ thuộc phiên bản Kubernetes cùng dataplane. Không giả định mọi implementation xử lý endpoint terminating giống nhau.

### 9.1. Service có selector

Với Service có selector, controller theo dõi Pod label và trạng thái rồi cập nhật EndpointSlice tương ứng. Khi Pod không còn match hoặc không còn phù hợp, endpoint được cập nhật hoặc loại bỏ theo lifecycle.

Rủi ro có thể xuất hiện nếu:

- Selector khớp Pod ngoài dự kiến.
- Người dùng có quyền sửa label của Pod.
- Workload khác được tạo với label trùng.
- Deployment template thay label mà Service không được cập nhật đúng.
- Readiness probe báo healthy sai hoặc không phản ánh khả năng phục vụ.

### 9.2. Service không có selector

Service không có selector có thể được dùng để đại diện cho backend ngoài cluster hoặc endpoint được quản lý thủ công. Trong trường hợp này, EndpointSlice có thể được tạo và quản lý riêng. Cần kiểm soát quyền sửa EndpointSlice và xác minh địa chỉ đích.

Không cho workload không tin cậy tạo endpoint trỏ tới IP nội bộ nhạy cảm hoặc địa chỉ ngoài allowlist. Kiểm tra egress policy và phạm vi quản trị EndpointSlice.

### 9.3. RBAC và EndpointSlice

EndpointSlice ảnh hưởng trực tiếp tới nơi traffic được gửi. Quyền create, update, patch hoặc delete EndpointSlice cần được giới hạn. Quyền sửa Service selector và Pod labels cũng có thể gián tiếp thay đổi routing.

Cần audit các hành động trên:

- services
- endpointslices
- pods và pod labels
- deployments/statefulsets/daemonsets
- ingress/gateway resources
- networkpolicies
- service-related cloud annotations

Không cấp quyền edit toàn namespace chỉ để một developer đổi port hoặc debug. Dùng Role/RoleBinding với resource và verb tối thiểu.

## 10. DNS service discovery

Kubernetes thường cung cấp DNS record cho Service qua DNS add-on như CoreDNS. Tên đầy đủ thường có dạng:

~~~text
<service>.<namespace>.svc.<cluster-domain>
~~~

Cluster domain thường là `cluster.local` nhưng có thể được cấu hình khác. Trong cùng namespace, client có thể gọi tên Service ngắn; ở namespace khác, cần thêm namespace hoặc FQDN phù hợp.

### 10.1. DNS record

Với Service có ClusterIP, DNS thường trả địa chỉ ClusterIP. Với headless Service, DNS có thể trả địa chỉ của các endpoint. ExternalName trả CNAME tới hostname được khai báo.

Một số Service có named port có thể có SRV record theo quy tắc DNS Kubernetes. Client cần sử dụng record phù hợp với thư viện và protocol.

### 10.2. Rủi ro DNS

- DNS name có thể bị giả mạo hoặc thay đổi qua cấu hình Service.
- ExternalName có thể chuyển client tới hostname khác.
- Search path và short name có thể resolve khác dự kiến nếu client chạy ở namespace khác.
- CoreDNS/configuration bị sửa có thể làm thay đổi service discovery.
- DNS cache có thể giữ endpoint cũ trong một khoảng thời gian.
- Client không kiểm tra TLS hostname có thể kết nối nhầm endpoint.
- Pod có quyền truy cập DNS nội bộ có thể dò tên service và topology.

### 10.3. Kiểm soát DNS

- Hạn chế RBAC sửa Service và CoreDNS configuration.
- Dùng FQDN khi cần tránh ambiguity.
- Không dùng DNS name như bằng chứng authentication.
- Xác minh TLS certificate/SAN của backend.
- Giới hạn DNS exposure và egress theo threat model.
- Theo dõi thay đổi record và cấu hình DNS.
- Cấu hình TTL/cache theo khả năng chịu endpoint change.
- Không để ứng dụng xây hostname từ dữ liệu người dùng mà không allowlist.

## 11. Service và readiness

Endpoint của Service thường được cập nhật dựa trên trạng thái Pod và readiness. Pod chưa sẵn sàng thường không được coi là endpoint nhận traffic thông thường, trừ khi Service được cấu hình đặc biệt như `publishNotReadyAddresses: true`.

Readiness cần phản ánh khả năng nhận request nghiệp vụ. Nếu probe báo ready quá sớm, Service có thể chuyển traffic tới Pod chưa hoàn tất startup. Nếu readiness quá nghiêm ngặt, endpoint có thể bị loại liên tục và gây giảm capacity.

### 11.1. publishNotReadyAddresses

Trường này có thể được dùng trong một số mô hình peer discovery, nơi các Pod cần nhìn thấy nhau trước khi trở nên ready. Nó thay đổi semantics công bố endpoint và có thể làm client gửi traffic tới Pod chưa sẵn sàng.

Chỉ bật khi ứng dụng thực sự cần discovery trước readiness. Cần đánh giá client behavior, stateful bootstrap, authentication và khả năng một Pod chưa sẵn sàng nhận traffic ngoài dự kiến.

### 11.2. Startup, liveness và readiness

Service không thay thế probe. Liveness quyết định process có cần restart; readiness quyết định Pod có nên nhận traffic; startup bảo vệ ứng dụng khởi động chậm. Thiết kế probe sai có thể làm EndpointSlice thay đổi liên tục và tạo churn trong routing.

## 12. Session affinity và traffic policy

Service có thể cấu hình `sessionAffinity: ClientIP` để ưu tiên gửi request từ cùng client IP tới cùng endpoint trong một khoảng thời gian. Đây là cơ chế affinity ở tầng Service, không phải xác thực session hoặc bảo đảm người dùng luôn tới cùng Pod.

Cần cân nhắc:

- Client IP có thể là địa chỉ NAT/proxy dùng chung.
- Một người dùng có thể đổi IP.
- Affinity có thể gây mất cân bằng tải.
- Pod restart hoặc endpoint thay đổi có thể phá vỡ affinity.
- Không lưu state session chỉ trong memory của một Pod nếu cần availability.
- Không dùng ClientIP affinity thay cho session management.

`internalTrafficPolicy: Local` có thể giới hạn traffic nội bộ tới endpoint trên node nhận traffic khi implementation hỗ trợ. Điều này có thể ảnh hưởng phân phối tải và availability nếu node không có local endpoint. Kiểm tra behavior theo phiên bản và dataplane.

## 13. External traffic và client IP

Khi traffic từ ngoài cluster đi vào Service, source IP có thể được giữ hoặc bị thay đổi bởi load balancer, kube-proxy/dataplane và policy external traffic. Không tin X-Forwarded-For hoặc header client IP nếu không xác minh proxy đã thêm header đó.

Các yếu tố cần inventory:

- Load balancer source IP.
- NodePort và node address.
- externalTrafficPolicy.
- Health check node port nếu được dùng.
- Proxy protocol nếu provider hỗ trợ.
- Forwarded header policy.
- Firewall/security group.
- Service mesh ingress gateway.

Nếu ứng dụng dùng IP để rate limit hoặc audit, cần xác định chính xác hop nào được tin và cách xử lý header trùng lặp. IP address không nên là yếu tố duy nhất cho authorization.

## 14. Ingress, Gateway API và Service

Ingress và Gateway API cung cấp lớp routing HTTP/TLS tới backend Service. Service vẫn là đích backend trong nhiều kiến trúc, nhưng exposure được quyết định bởi listener, route, controller và cloud integration.

### 14.1. Ingress

Ingress resource mô tả HTTP(S) routing theo host/path. Cần có Ingress controller để thực thi. Một Ingress object không tự tạo proxy nếu cluster không có controller phù hợp.

Rà soát:

- Hostname và path được expose.
- TLS secret và certificate lifecycle.
- Ingress class/controller.
- Annotation provider/controller-specific.
- Backend Service/port mapping.
- Authentication, WAF và rate limit ở ingress layer.
- Default backend và wildcard host.
- Direct NodePort/LoadBalancer bypass.

### 14.2. Gateway API

Gateway API tách listener, route và backend reference thành các resource như GatewayClass, Gateway, HTTPRoute và các loại route khác. Nó hỗ trợ mô hình phân quyền giữa platform owner và application team thông qua attachment policy và allowedRoutes.

Cần kiểm tra:

- Ai được tạo GatewayClass/Gateway và ai được attach Route.
- Listener hostname, protocol, port và TLS.
- Route parentRefs và backendRefs.
- Namespace/allowedRoutes policy.
- ReferenceGrant nếu backend reference cross-namespace.
- Controller implementation và extension.
- Policy attachment và behavior khi policy không được áp dụng.

Không mặc định mọi controller hỗ trợ toàn bộ tính năng giống nhau. Kiểm tra trạng thái Accepted/Programmed/ResolvedRefs và test traffic thực tế.

### 14.3. Service vẫn cần authorization

Ingress/Gateway có thể áp dụng TLS, authentication hoặc route policy, nhưng backend Service/Pod vẫn có thể được truy cập qua ClusterIP, NodePort hoặc một đường nội bộ khác. Kiểm tra các path bypass và giữ authorization tại backend.

## 15. NetworkPolicy và Service reachability

NetworkPolicy Kubernetes chuẩn kiểm soát traffic L3/L4 tới Pod dựa trên namespace selector, pod selector, IP block và port. Policy chỉ có hiệu lực nếu network plugin/CNI hỗ trợ và thực thi. NetworkPolicy không trực tiếp gắn vào Service object.

### 15.1. Default deny

Có thể áp dụng default-deny ingress và egress cho namespace hoặc workload, sau đó mở các luồng cần thiết. Cần bảo đảm vẫn cho phép DNS, health check, telemetry và dependency traffic cần thiết.

Ví dụ minh họa policy chỉ cho phép Pod trong namespace `frontend` gọi cổng 8080 của Pod có label `app.kubernetes.io/name: orders-api`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-api-ingress
  namespace: commerce
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: orders-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: frontend
      ports:
        - protocol: TCP
          port: 8080
~~~

Policy minh họa cần được kiểm tra với CNI thực tế, label namespace và các luồng khác như monitoring, ingress controller hoặc service mesh. Nếu namespace có default-deny, cần bổ sung các allow rule bắt buộc để tránh gián đoạn.

### 15.2. Service và policy enforcement

Traffic gửi tới ClusterIP cuối cùng được chuyển tới Pod endpoint. Policy thường được thực thi ở Pod/network layer, nhưng thứ tự NAT và enforcement phụ thuộc CNI/dataplane. Kiểm tra behavior của implementation, nhất là khi dùng hostNetwork, external traffic, service mesh hoặc eBPF dataplane.

### 15.3. NetworkPolicy không phải identity policy

NetworkPolicy thường dựa trên label và IP/port, không xác thực user hoặc service principal ở tầng ứng dụng. Một Pod được phép kết nối vẫn có thể gửi request trái phép. Dùng mTLS/workload identity và authorization cho các dịch vụ nhạy cảm.

## 16. RBAC và quyền quản trị Service

Kubernetes RBAC kiểm soát ai có thể đọc hoặc thay đổi resource Service và các resource liên quan. Quyền create/update/patch Service có thể cho phép thay đổi type, selector, port, externalName hoặc annotation. Quyền quản lý EndpointSlice có thể thay đổi backend address.

### 16.1. Quyền cần rà soát

- get/list/watch Service.
- create/update/patch/delete Service.
- get/list/watch/create/update/patch/delete EndpointSlice.
- Patch Pod labels hoặc workload template.
- Quản lý Ingress/Gateway API route.
- Quản lý NetworkPolicy.
- Quản lý Secret chứa TLS certificate.
- Quản lý namespace labels dùng trong policy.
- Quyền cloud IAM của controller tạo load balancer.

Không cấp cluster-admin cho developer chỉ để expose một ứng dụng. Dùng Role/RoleBinding theo namespace và resource/verb cần thiết. Tách quyền deploy application khỏi quyền thay đổi network boundary khi phù hợp.

### 16.2. Namespace và label governance

NetworkPolicy và Service selector thường dựa vào label. Nếu principal có thể sửa namespace label hoặc Pod label quan trọng, họ có thể ảnh hưởng policy selection hoặc endpoint selection. Bảo vệ label nhạy cảm bằng admission policy, RBAC và quy trình deployment.

## 17. Cloud load balancer integration

Khi Service type LoadBalancer được tạo, cloud controller hoặc provider integration có thể tạo tài nguyên ngoài Kubernetes. Điều này mở rộng attack surface sang cloud account/project.

Các tài nguyên liên quan có thể gồm:

- Load balancer và listener.
- Target group/backend pool.
- Security group/firewall rule.
- Subnet và route table.
- Health check.
- Public IP hoặc private IP.
- DNS record.
- Certificate và secret reference.
- IAM role/service account của controller.

Cần đối chiếu Service manifest với tài nguyên thực tế. Annotation sai hoặc controller role quá rộng có thể tạo public exposure, mở port hoặc thay đổi subnet.

### 17.1. Least privilege cho cloud controller

Cloud controller cần quyền tạo và quản lý tài nguyên cần thiết. Hạn chế quyền theo account, region, tag, resource type hoặc scope nếu provider hỗ trợ. Không cấp quyền quản trị toàn account nếu chỉ cần quản lý load balancer của cluster.

### 17.2. Internal load balancer

Internal load balancer giúp giới hạn đường truy cập ở mạng private nhưng không tự xác thực caller. Cần security group, route table, network segmentation, identity và backend authorization. Kiểm tra peering, VPN, transit gateway và shared network có mở rộng caller set ngoài dự kiến không.

## 18. TLS và service-to-service identity

Service object không tự mã hóa traffic. Traffic giữa Pod và Pod thường đi qua network overlay hoặc node network; nếu yêu cầu confidentiality/integrity, cần TLS ở ứng dụng hoặc service mesh.

### 18.1. TLS ở ứng dụng

- Backend cung cấp HTTPS/gRPC TLS phù hợp.
- Client xác minh certificate chain và hostname.
- Private CA được quản lý và xoay vòng.
- Không tắt xác minh certificate để sửa lỗi.
- Secret chứa private key được giới hạn RBAC và mount.
- Cấu hình TLS phù hợp với protocol và client.

### 18.2. mTLS và workload identity

Service mesh hoặc framework có thể cấp identity cho workload và dùng mTLS giữa service. Cần:

- Identity gắn với service account/workload đã xác minh.
- Policy allowlist caller/service.
- Certificate rotation tự động và xử lý revoke.
- Authorization policy theo namespace, service account và operation.
- Kiểm soát bypass khi Pod có thể gọi trực tiếp ngoài mesh.
- Audit thay đổi peer authentication và authorization policy.

mTLS xác minh workload ở tầng kết nối; ứng dụng vẫn cần authorization theo user, tenant và resource.

## 19. DNS, ExternalName và egress control

Service discovery có thể dẫn ứng dụng tới địa chỉ nội bộ hoặc hostname ngoài. Egress control giúp giới hạn workload chỉ kết nối tới đích cần thiết.

Cần:

- Allowlist egress destination theo workload.
- Kiểm soát DNS resolver và cấu hình CoreDNS.
- Giới hạn quyền tạo ExternalName.
- Xác minh hostname và TLS certificate khi kết nối external.
- Chặn metadata endpoint và dải IP nhạy cảm theo policy.
- Theo dõi DNS query bất thường và thay đổi record.
- Không xây dựng destination từ input người dùng.
- Kiểm tra redirect và DNS resolution nếu ứng dụng fetch URL.

NetworkPolicy chuẩn có thể giới hạn egress theo namespace/pod selector, IP block và port; kiểm soát theo FQDN thường cần tính năng CNI hoặc egress gateway riêng. Không giả định NetworkPolicy chuẩn có thể allowlist hostname trực tiếp.

## 20. Service mesh và proxy sidecar

Service mesh có thể thêm proxy sidecar hoặc ambient dataplane để xử lý mTLS, telemetry, retry, timeout và traffic policy. Service vẫn là discovery/routing abstraction; mesh thêm lớp identity và policy giữa workload.

Rủi ro cần xem xét:

- Sidecar injection bị tắt hoặc bypass.
- Proxy policy không áp dụng cho workload mới.
- mTLS permissive mode được giữ lâu hơn cần thiết.
- Authorization policy quá rộng.
- Retry/timeout làm nhân tải hoặc side effect.
- Control plane mesh bị chiếm quyền.
- Certificate hoặc trust root bị lộ.
- HostNetwork hoặc excluded port bỏ qua proxy.

Kiểm kê cả Service, workload, mesh enrollment, peer authentication, authorization policy, egress gateway và control plane. Kiểm thử cả đường traffic qua mesh và các đường có thể bypass mesh.

## 21. Observability và audit Service

Service và EndpointSlice thay đổi có thể làm thay đổi đích traffic. Cần theo dõi cả resource state lẫn network behavior.

Nên ghi nhận:

- Service create/update/delete.
- Type, port, selector, externalName và annotation changes.
- ClusterIP, nodePort, loadBalancer ingress change.
- EndpointSlice create/update/delete và endpoint address changes.
- Selector/Pod label changes ảnh hưởng backend.
- Ingress/Gateway route attachment changes.
- NetworkPolicy và namespace label changes.
- Cloud load balancer, listener, security group và DNS changes.
- RBAC/RoleBinding changes.
- Deployment identity, actor, timestamp và change reference.

Không ghi secret hoặc certificate private key. Audit log Kubernetes cần được cấu hình retention và quyền truy cập phù hợp. Correlate resource change với deployment ID, Git commit hoặc change ticket để xác định thay đổi hợp lệ.

### 21.1. Metrics hữu ích

| Chỉ số | Mục đích |
|---|---|
| Service count by type | Theo dõi số Service public/private và thay đổi bất thường |
| LoadBalancer/NodePort exposure | Phát hiện endpoint mở ngoài dự kiến |
| EndpointSlice endpoint count | Phát hiện Service mất hoặc tăng backend đột ngột |
| Ready endpoint ratio | Theo dõi khả năng phục vụ |
| Service route errors | Phát hiện port/targetPort hoặc endpoint mismatch |
| DNS failure/latency | Theo dõi service discovery |
| NetworkPolicy denials | Phát hiện luồng bị chặn hoặc truy cập bất thường |
| Cross-namespace traffic | Quan sát east-west communication |
| ExternalName changes | Theo dõi thay đổi external target |
| RBAC changes | Phát hiện quyền quản lý Service/EndpointSlice tăng |
| Cloud LB config drift | Phát hiện listener/firewall/subnet lệch baseline |
| TLS/mTLS failures | Theo dõi lỗi identity hoặc certificate |

## 22. Ví dụ: API nội bộ và public entry point

Một hệ thống thương mại điện tử có frontend, orders API và database trong Kubernetes. Chỉ frontend được gọi orders API qua Ingress/Gateway; database chỉ được orders API truy cập. Service database là ClusterIP; orders API là ClusterIP phía sau Gateway. Một Service LoadBalancer riêng chỉ được tạo cho ingress controller.

| Thành phần | Service/exposure | Kiểm soát |
|---|---|---|
| Frontend | ClusterIP phía sau public ingress | Public entry chỉ ở gateway/ingress |
| Orders API | ClusterIP | Chỉ frontend và worker được gọi qua NetworkPolicy |
| Database | ClusterIP hoặc headless tùy kiến trúc | Chỉ orders API/database peer được phép |
| Ingress/Gateway controller | LoadBalancer | Public listener, WAF, TLS và source controls |
| Monitoring | ClusterIP nội bộ | Chỉ monitoring agent được truy cập |
| Admin/debug | Không public Service | Restricted management path và strong identity |

Luồng tham chiếu:

1. Client Internet gọi hostname public.
2. Cloud load balancer chuyển traffic tới ingress/gateway controller.
3. Gateway xác thực request và định tuyến tới orders Service.
4. Service chọn endpoint Pod có label chính xác và readiness phù hợp.
5. Orders API xác minh user/tenant và quyền trên order.
6. Orders API gọi database Service qua network path được NetworkPolicy cho phép.
7. Database xác thực workload và chỉ cho phép thao tác cần thiết.
8. Metrics và audit ghi nhận route, principal và kết quả mà không lộ secret.

Nếu một Pod không liên quan trong namespace khác cố gọi orders Service, NetworkPolicy cần chặn luồng đó. Nếu Pod được phép kết nối nhưng gửi request không có quyền, application authorization vẫn phải từ chối.

## 23. Mẫu hồ sơ kiểm soát Service

YAML sau minh họa cách ghi nhận một Service và các lớp liên quan. Các giá trị cần thay bằng cấu hình đã xác minh trong cluster.

~~~yaml
kubernetes_service:
  id: orders-api
  owner: commerce-platform-team
  namespace: commerce
  service:
    type: ClusterIP
    selector:
      app.kubernetes.io/name: orders-api
      app.kubernetes.io/component: api
    ports:
      - name: http
        protocol: TCP
        port: 80
        target_port: http
    external_name: null
    publish_not_ready_addresses: false
  exposure:
    public: false
    entry_point: approved_gateway
    direct_nodeport: forbidden
    direct_backend_access: restricted
  endpoints:
    source: selector_managed_endpoint_slices
    expected_workload: orders-api
    readiness_required: true
    manual_endpoint_changes: restricted
  network:
    ingress_allowlist:
      - frontend-workload
      - order-worker
    egress_policy: default_deny_with_explicit_allow
    tls_or_mtls: required_by_service_policy
  authorization:
    service_is_auth_boundary: false
    backend_authentication: required
    object_level_authorization: required
  administration:
    service_edit: namespace_role_only
    endpoint_slice_edit: restricted
    pod_label_changes: controlled_deployment
    cloud_controller_permissions: least_privilege
  observability:
    audit_service_changes: true
    audit_endpoint_changes: true
    monitor_public_exposure: true
    log_secrets: false
  review:
    last_verified: "2026-11-28"
    test_suite: kubernetes-service-security
~~~

Các trường như `entry_point`, `ingress_allowlist` và `tls_or_mtls` là metadata kiểm soát tham chiếu, không phải field chuẩn của Kubernetes Service API. Cần map chúng sang NetworkPolicy, RBAC, Gateway/Ingress, mesh và cloud policy tương ứng.

## 24. Kiểm thử Service trong phạm vi được duyệt

Kiểm thử chỉ dùng namespace, Service, Pod, client identity và dữ liệu thử nghiệm đã được cấp. Không tạo LoadBalancer public, mở NodePort hoặc sửa EndpointSlice trong production nếu chưa có phê duyệt riêng.

### 24.1. Inventory và routing

- Liệt kê Service theo namespace và type.
- Đối chiếu selector với Pod label và EndpointSlice.
- Xác minh port, targetPort, protocol và named port.
- Kiểm tra ClusterIP DNS resolution.
- Kiểm tra headless Service trả endpoint như dự kiến.
- Kiểm tra ExternalName resolve đúng hostname được phê duyệt.
- Xác minh không có Service public hoặc NodePort ngoài inventory.

### 24.2. Exposure và network policy

- Kiểm tra NodePort chỉ mở từ source được phép.
- Xác minh LoadBalancer là internal/public đúng thiết kế.
- Kiểm tra security group, firewall, subnet và listener.
- Thử truy cập Service từ namespace/workload không được phép và xác minh bị chặn.
- Xác minh workload được phép vẫn truy cập đúng port.
- Kiểm tra direct Pod IP và node address không tạo đường bypass ngoài dự kiến.
- Xác minh egress tới ExternalName hoặc endpoint ngoài bị giới hạn.

### 24.3. Selector và EndpointSlice

- Kiểm tra label trùng hoặc selector quá rộng trong namespace thử nghiệm.
- Xác minh Pod không mong muốn không trở thành endpoint.
- Kiểm tra readiness transition cập nhật endpoint theo policy.
- Xác minh publishNotReadyAddresses chỉ bật khi có yêu cầu.
- Kiểm tra quyền patch Service và EndpointSlice của role không được phép.
- Kiểm tra manual endpoint không trỏ tới IP ngoài allowlist.

### 24.4. Identity và TLS

- Xác minh Service không được coi là authentication.
- Gọi backend không có token hoặc workload identity hợp lệ và kiểm tra bị từ chối.
- Kiểm tra TLS hostname/SAN và certificate validation.
- Kiểm tra mTLS peer identity và authorization policy nếu dùng service mesh.
- Thay tenant/resource ID trong request thử nghiệm và xác minh backend không cấp quyền ngoài phạm vi.

### 24.5. Cloud integration và lifecycle

- Thay đổi Service type trong môi trường test và xác minh cloud resource được tạo/xóa đúng.
- Kiểm tra annotation không mở public listener ngoài dự kiến.
- Xác minh load balancer health check và target endpoint.
- Kiểm tra cleanup khi Service bị xóa hoặc đổi type.
- Kiểm tra RBAC và audit ghi nhận actor cùng thay đổi.
- Kiểm tra config drift giữa Service manifest và cloud resource.

### 24.6. Điều kiện dừng

Dừng kiểm thử nếu traffic đi tới workload hoặc địa chỉ ngoài scope, public exposure xuất hiện ngoài kế hoạch, EndpointSlice trỏ tới tài nguyên thật không được phép, hoặc thay đổi gây gián đoạn dịch vụ. Ghi namespace, Service name, client identity, thời điểm và kết quả; không ghi secret hoặc dữ liệu nghiệp vụ. Báo đầu mối theo Rules of Engagement.

## 25. Sai lầm thường gặp

**Cho rằng ClusterIP đồng nghĩa chỉ workload tin cậy truy cập được.** ClusterIP là địa chỉ nội bộ, không phải authorization. Dùng NetworkPolicy, identity và backend authorization.

**Dùng selector quá chung.** Pod khác có label trùng có thể trở thành endpoint. Dùng label cụ thể và quản lý qua deployment template.

**Cho rằng Service tự xác thực client.** Service chỉ cung cấp discovery/routing. Backend vẫn phải xác minh caller và quyền.

**Tạo NodePort hoặc LoadBalancer mà không rà soát firewall.** Node và cloud listener có thể mở đường truy cập mới. Kiểm kê network path và source range.

**Giả định LoadBalancer luôn public hoặc luôn private.** Scheme phụ thuộc provider/controller. Xác minh tài nguyên cloud thực tế.

**Dùng ExternalName như proxy.** ExternalName chỉ tạo DNS alias. Client vẫn kết nối trực tiếp tới hostname đích và cần TLS/egress policy.

**Bỏ qua EndpointSlice.** Backend thực tế có thể khác với dự kiến nếu selector, label hoặc endpoint bị sửa. Audit EndpointSlice và RBAC.

**Dùng headless Service mà không kiểm tra client behavior.** Client phải xử lý nhiều địa chỉ và endpoint lifecycle. Kiểm thử DNS caching và failover.

**Bật publishNotReadyAddresses tùy tiện.** Client có thể nhận địa chỉ Pod chưa sẵn sàng. Chỉ bật khi ứng dụng cần discovery trước readiness.

**Dùng DNS name làm danh tính.** DNS chỉ cung cấp discovery, không chứng minh service peer. Dùng TLS/mTLS và workload identity.

**Dựa vào NetworkPolicy mà không xác minh CNI.** Policy có thể không được thực thi nếu plugin không hỗ trợ hoặc cấu hình sai. Test traffic thực tế.

**Cho developer quyền sửa EndpointSlice hoặc label rộng.** Họ có thể chuyển traffic tới backend khác. Giới hạn RBAC và admission policy.

**Bảo vệ ingress nhưng quên đường truy cập trực tiếp.** NodePort, public Pod/host path hoặc backend listener có thể bypass gateway. Rà soát mọi đường mạng.

**Không đối chiếu cloud resource sau deploy.** Annotation hoặc controller có thể tạo listener/security group ngoài dự kiến. Dùng drift detection và audit.

## 26. Quy trình rà soát Kubernetes Service

Một vòng rà soát có thể thực hiện theo trình tự:

1. Liệt kê mọi Service theo cluster, namespace, type, owner và environment.
2. Ghi DNS name, ClusterIP, ports, nodePort, external IP, loadBalancer address và exposure path.
3. Đối chiếu selector với Pod labels và EndpointSlice thực tế.
4. Phân loại Service thành internal, public, partner, headless hoặc external alias.
5. Kiểm tra NodePort, LoadBalancer, externalIPs, annotation và cloud firewall.
6. Rà soát ExternalName, DNS, egress route và TLS hostname.
7. Kiểm tra Ingress/Gateway backend reference và direct access bypass.
8. Xác minh NetworkPolicy, CNI enforcement, namespace labels và workload identity.
9. Rà soát RBAC trên Service, EndpointSlice, Pod labels, Gateway/Ingress và NetworkPolicy.
10. Kiểm tra readiness, publishNotReadyAddresses, session affinity và traffic policy.
11. Đối chiếu cloud load balancer, security group, subnet, listener và health check với manifest.
12. Kiểm thử routing, isolation, authentication và lifecycle trong scope được duyệt.
13. Ghi phát hiện, bằng chứng, Owner, mức ưu tiên và thời hạn khắc phục.
14. Cập nhật attack surface inventory khi Service, endpoint, exposure hoặc cloud integration thay đổi.

Mỗi Service cần có owner, namespace, type, selector, port mapping, endpoint source, DNS name, caller allowlist, exposure path, NetworkPolicy, backend authentication, RBAC owner, cloud resource reference và bằng chứng kiểm thử. Khi các thông tin này được duy trì, tổ chức có thể biết traffic đi qua đâu, endpoint nào đang nhận request và ai có quyền thay đổi đường đi đó.

## Kết luận

Kubernetes Service cung cấp tên và điểm truy cập ổn định cho các Pod hoặc hostname bên ngoài, nhưng đồng thời tạo ra các đường mạng cần được kiểm kê và kiểm soát. Bảo vệ Service cần chọn đúng type và exposure; giữ selector, EndpointSlice và label trong quyền quản lý phù hợp; giới hạn NodePort/LoadBalancer và cloud firewall; kiểm soát ExternalName cùng DNS/egress; áp dụng NetworkPolicy có xác minh CNI; và bảo vệ Service bằng workload identity, TLS/mTLS cùng authorization ở backend. Cần rà soát cả Ingress/Gateway và đường truy cập trực tiếp để tránh bypass. Khi Service inventory được đối chiếu với EndpointSlice, RBAC, network policy và cloud resources, tổ chức có thể giảm truy cập east-west ngoài ý muốn, public exposure sai và thay đổi routing trái phép.
