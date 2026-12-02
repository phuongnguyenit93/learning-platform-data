# Phân biệt mạng nút, mạng workload và địa chỉ dịch vụ

## Vì sao cần phân biệt các lớp địa chỉ?

Trong một Kubernetes cluster, một ứng dụng có thể đồng thời liên quan đến địa chỉ IP của node, địa chỉ IP của Pod và địa chỉ của Service. Ba loại địa chỉ này phục vụ những mục đích khác nhau. Nếu dùng nhầm địa chỉ node thay cho Pod IP, hoặc lưu Pod IP cố định trong cấu hình client, ứng dụng có thể mất kết nối khi Pod được tạo lại hay chuyển sang node khác.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học cần hiểu cách workload giao tiếp, được khám phá qua DNS và nhận lưu lượng qua Service. Nền tảng của việc đó là phân biệt ba lớp:

| Lớp mạng hoặc địa chỉ | Đối tượng đại diện | Mục đích chính |
|---|---|---|
| Mạng nút (node network) | Máy vật lý hoặc máy ảo tham gia cluster | Kết nối node với control plane, node khác, mạng hạ tầng và client bên ngoài |
| Mạng workload (Pod network) | Pod đang chạy trên các node | Cho phép Pod giao tiếp với Pod khác theo mô hình mạng của cluster |
| Địa chỉ dịch vụ (Service address) | Service logic và tập endpoint của nó | Cung cấp điểm truy cập ổn định, che giấu việc Pod IP thay đổi và phân phối lưu lượng tới Pod phù hợp |

Một cluster còn có thể dùng địa chỉ bên ngoài do load balancer hoặc DNS công khai cung cấp. Địa chỉ này là điểm vào từ bên ngoài, không đồng nhất với node IP, Pod IP hay ClusterIP.

## 1. Ba loại địa chỉ thường gặp trong cluster

### Node IP: địa chỉ của máy tham gia cluster

Mỗi node có một hoặc nhiều giao diện mạng và địa chỉ IP trên mạng hạ tầng. Kubernetes thường công bố địa chỉ node qua trường Node status:

- **InternalIP:** địa chỉ node được dùng cho giao tiếp nội bộ trong hạ tầng hoặc cluster.
- **ExternalIP:** địa chỉ có thể dùng để truy cập node từ bên ngoài nếu môi trường cấp và cấu hình địa chỉ đó.
- **Hostname:** tên máy mà Kubernetes ghi nhận cho node.

Node IP thuộc mạng của máy chủ, chẳng hạn subnet của VPC, mạng trung tâm dữ liệu hoặc mạng riêng của doanh nghiệp. Nó thường được dùng cho kết nối node-to-node, truy cập kubelet, đường đi của lưu lượng NodePort và một số luồng điều khiển của cluster.

Node IP tồn tại cùng vòng đời của máy hoặc instance. Khi node được thay thế, địa chỉ có thể thay đổi tùy cách cấp phát hạ tầng.

### Pod IP: địa chỉ của một Pod

Mỗi Pod thông thường có network namespace riêng và được cấp một địa chỉ IP trong Pod network. Các container trong cùng Pod chia sẻ network namespace đó, vì vậy chúng dùng chung địa chỉ IP và không gian cổng mạng. Hai container trong một Pod không thể cùng bind một cặp địa chỉ/cổng giống nhau trong cùng giao thức và namespace.

Pod IP được cấp thông qua tích hợp mạng của node, thường là CNI plugin cùng cơ chế IPAM. Pod có thể được tạo mới khi rollout, tự phục hồi hoặc thay đổi số replica; Pod mới có thể nhận IP khác. Vì vậy, Pod IP thường là địa chỉ dùng cho giao tiếp nội bộ và chẩn đoán, không nên được lưu cố định làm địa chỉ dịch vụ lâu dài.

Theo mô hình mạng Kubernetes, các Pod có thể giao tiếp với các Pod khác bằng địa chỉ Pod mà không cần NAT ở cấp mô hình. CNI plugin hiện thực mô hình này bằng định tuyến trực tiếp, bridge, overlay tunnel hoặc dataplane khác. NetworkPolicy có thể giới hạn những luồng giao tiếp được phép nếu giải pháp mạng hỗ trợ enforcement.

### Service IP: địa chỉ logic ổn định

Service cung cấp một địa chỉ logic ổn định cho một nhóm endpoint. Với Service thông thường, API server cấp một **ClusterIP** từ Service CIDR của cluster. Client truy cập ClusterIP và cổng của Service; dataplane của cluster chọn một endpoint phù hợp rồi chuyển lưu lượng tới Pod IP và target port tương ứng.

ClusterIP thường là địa chỉ ảo do dataplane xử lý, không phải một địa chỉ được gán trực tiếp lên giao diện mạng của một node. Service có thể tồn tại lâu hơn các Pod backend. Khi Pod bị thay thế, tập endpoint được cập nhật nhưng client vẫn dùng cùng tên Service và ClusterIP.

Một số loại Service có thêm địa chỉ truy cập khác như NodePort hoặc LoadBalancer. Những địa chỉ này mở rộng điểm vào của Service nhưng vẫn đại diện cho dịch vụ logic, không phải địa chỉ riêng của từng Pod.

## 2. Mạng nút: mạng của máy chủ trong cluster

Node network là lớp mạng mà hệ điều hành của node sử dụng. Nó gồm các giao diện vật lý hoặc ảo, bảng định tuyến, gateway, firewall và các chính sách mạng của hạ tầng. Trên node Linux, có thể quan sát các thông tin này bằng các công cụ hệ điều hành.

Một node thường cần kết nối tới:

- API server để kubelet đăng ký node, nhận thông tin Pod và gửi trạng thái.
- Các node khác để chuyển tiếp lưu lượng Pod hoặc dữ liệu của control plane theo kiến trúc cluster.
- Registry, DNS, storage backend, metadata service hoặc các dịch vụ hạ tầng tùy workload.
- Client hoặc mạng bên ngoài nếu node được dùng làm điểm nhận lưu lượng.

Node network không phải là Pod network. Một Pod có địa chỉ riêng trong network namespace của nó; node có địa chỉ riêng trên mạng máy chủ. CNI có thể tạo kết nối giữa hai lớp thông qua veth, bridge, route, tunnel hoặc cơ chế dataplane khác.

### Địa chỉ InternalIP và ExternalIP

Có thể xem địa chỉ node bằng:

~~~bash
kubectl get nodes -o wide
kubectl describe node <node-name>
~~~

Trong đầu ra, InternalIP và ExternalIP là địa chỉ mà Kubernetes ghi nhận cho node. Không phải cluster nào cũng có ExternalIP; nhiều cluster chỉ dùng địa chỉ riêng và đưa lưu lượng bên ngoài qua load balancer hoặc gateway.

Một số Pod cần dùng trực tiếp network namespace của node bằng trường hostNetwork. Khi đó Pod chia sẻ mạng host, thường nhìn thấy địa chỉ node và có thể bind cổng trên node. Cấu hình này làm giảm mức cô lập mạng giữa Pod và node, đồng thời có nguy cơ xung đột cổng với tiến trình khác. Chỉ dùng hostNetwork khi có yêu cầu rõ ràng.

Trường hostPort khác với hostNetwork. hostPort ánh xạ một cổng trên node tới cổng của container; Pod vẫn có thể có network namespace và Pod IP riêng. Cả hostPort lẫn hostNetwork đều cần xem xét xung đột cổng và chính sách bảo mật của node.

## 3. Mạng workload: Pod IP và cách Pod giao tiếp

### Network namespace và Pod IP

Mỗi Pod thông thường có một network namespace riêng. CNI plugin được runtime gọi khi tạo Pod sandbox để thiết lập giao diện mạng và cấp địa chỉ IP. Một Pod có thể có interface như eth0 trong network namespace của nó; địa chỉ và route được cấu hình để Pod giao tiếp theo mô hình mạng của cluster.

Các container trong cùng Pod chia sẻ:

- Địa chỉ IP của Pod.
- Network namespace và bảng định tuyến.
- Không gian cổng TCP/UDP.

Điều đó cho phép container phụ trợ giao tiếp với container chính qua localhost. Ví dụ, một sidecar proxy có thể nhận kết nối từ ứng dụng trên loopback trong cùng Pod. Nếu hai container cùng lắng nghe trên một cổng và giao thức, chúng có thể xung đột.

### Pod-to-Pod trên cùng node và khác node

Khi hai Pod nằm trên cùng node, dataplane CNI có thể chuyển lưu lượng qua bridge, route hoặc cơ chế khác tại node. Khi hai Pod nằm trên hai node khác nhau, lưu lượng cần đi qua mạng giữa các node. Tùy CNI, gói tin có thể được đóng gói trong overlay tunnel hoặc định tuyến trực tiếp qua mạng hạ tầng.

~~~mermaid
flowchart LR
    subgraph NA[Node A - Node IP A]
        subgraph PA[Pod A - Pod IP A]
            A[Container A]
        end
        DA[CNI dataplane A]
        A --- DA
    end
    subgraph NB[Node B - Node IP B]
        DB[CNI dataplane B]
        subgraph PB[Pod B - Pod IP B]
            B[Container B]
        end
        DB --- B
    end
    DA <-->|Route hoặc overlay qua node network| DB
~~~

Sơ đồ mô tả quan hệ khái quát. Một CNI có thể dùng eBPF, overlay, routing thuần hoặc cách triển khai khác; không phải cluster nào cũng có bridge theo đúng hình vẽ. Điều quan trọng là Pod IP được định tuyến qua dataplane của cluster và node network cung cấp đường vận chuyển giữa các node.

Pod IP có thể truy cập được từ Pod khác trong cluster, nhưng không mặc định là địa chỉ có thể truy cập trực tiếp từ Internet. Truy cập từ bên ngoài phụ thuộc route, firewall, NAT, gateway và chính sách của môi trường. Client bên ngoài thường dùng Service kiểu LoadBalancer, NodePort hoặc một cổng vào như Ingress/Gateway.

### CNI và NetworkPolicy

Container Network Interface (CNI) là giao diện plugin để runtime cấu hình mạng cho Pod sandbox. CNI plugin hoặc giải pháp mạng của cluster có thể:

- Cấp và thu hồi địa chỉ IP cho Pod.
- Tạo interface và cấu hình route trong network namespace.
- Kết nối Pod với mạng node và mạng Pod trên các node khác.
- Cung cấp hoặc phối hợp thực thi NetworkPolicy.

NetworkPolicy mô tả lưu lượng vào/ra được phép theo selector, namespace, protocol và port. Khả năng thực thi phụ thuộc CNI hoặc network dataplane đang dùng. Việc tạo một NetworkPolicy object trong API không đủ để bảo đảm lưu lượng bị lọc nếu plugin mạng không hỗ trợ enforcement.

NetworkPolicy kiểm soát giao tiếp ở lớp Pod theo phạm vi hỗ trợ của plugin. Nó không thay thế firewall của node, security group của VPC, kiểm soát truy cập API server hay xác thực ở tầng ứng dụng.

## 4. Địa chỉ Service: điểm truy cập ổn định cho workload

Pod IP thay đổi theo vòng đời Pod. Nếu client lưu trực tiếp Pod IP, client phải liên tục cập nhật địa chỉ khi workload rollout hoặc tự phục hồi. Service giải quyết vấn đề này bằng một địa chỉ logic ổn định và một tập backend có thể thay đổi.

Với Service có selector:

1. Người vận hành tạo Service và khai báo selector khớp nhãn Pod.
2. EndpointSlice controller theo dõi Pod và cập nhật EndpointSlice chứa địa chỉ, port cùng trạng thái endpoint.
3. kube-proxy hoặc dataplane thay thế theo dõi Service và EndpointSlice.
4. Khi client gửi lưu lượng tới Service IP và port, dataplane chọn endpoint rồi chuyển tiếp tới Pod.

Service không phải một Pod hay một tiến trình proxy ứng dụng. Nó là API abstraction; việc chuyển tiếp lưu lượng do kube-proxy hoặc dataplane của giải pháp mạng thực hiện. Nhiều cluster dùng iptables, IPVS hoặc nftables; một số CNI thay thế kube-proxy bằng dataplane eBPF.

### Phân biệt ClusterIP, port và targetPort

Một Service có thể có nhiều port. Ba trường thường bị nhầm:

| Trường | Ý nghĩa |
|---|---|
| clusterIP | Địa chỉ ảo ổn định của Service trong cluster |
| port | Cổng client dùng khi gọi Service |
| targetPort | Cổng trên endpoint Pod mà lưu lượng được chuyển tới |
| nodePort | Cổng được mở trên các node cho Service kiểu NodePort hoặc LoadBalancer |

Ví dụ, client gọi Service ở cổng 80, còn ứng dụng trong Pod lắng nghe ở cổng 8080. Service nhận port 80 và chuyển tới targetPort 8080. Nếu targetPort dùng tên, tên đó phải khớp với containerPort được đặt tên trong Pod template.

Trường containerPort chủ yếu mô tả cổng mà container dự kiến sử dụng và hỗ trợ tham chiếu tên cổng. Nó không tự mở socket trong ứng dụng và cũng không bảo đảm tiến trình thực sự lắng nghe ở cổng đó.

## 5. Các loại Service và phạm vi truy cập

| Loại Service | Địa chỉ hoặc điểm vào | Phạm vi sử dụng |
|---|---|---|
| ClusterIP | ClusterIP từ Service CIDR | Mặc định; truy cập trong cluster |
| NodePort | NodeIP:NodePort, cùng Service ClusterIP | Mở một cổng trên các node; cần firewall và route phù hợp |
| LoadBalancer | Địa chỉ ngoài do hạ tầng hoặc controller cấp | Cung cấp điểm vào từ ngoài cluster nếu môi trường hỗ trợ |
| ExternalName | Tên DNS CNAME tới hostname bên ngoài | Ánh xạ tên DNS; không tạo proxy tới Pod |

### ClusterIP

ClusterIP là lựa chọn mặc định cho giao tiếp nội bộ. Các Pod có thể gọi Service bằng tên DNS hoặc ClusterIP. Địa chỉ này ổn định trong vòng đời Service; backend Pod có thể thay đổi mà client không cần biết.

### NodePort

NodePort mở một cổng trên các node trong dải cấu hình của cluster. Client có thể gửi lưu lượng tới địa chỉ node và NodePort; dataplane Service chuyển lưu lượng tới endpoint. NodePort thường được dùng như một điểm vào đơn giản hoặc làm nền cho một số cách triển khai load balancer.

NodePort không đồng nghĩa với Pod IP và không bảo đảm node có thể truy cập từ Internet. Firewall, route, security group và cấu hình mạng hạ tầng vẫn quyết định client bên ngoài có tới được node hay không.

### LoadBalancer

Service kiểu LoadBalancer yêu cầu tích hợp với nhà cung cấp cloud hoặc một controller load balancer trong môi trường tự quản lý. Controller hoặc nhà cung cấp có thể cấp một địa chỉ IP hay hostname bên ngoài, sau đó chuyển lưu lượng tới node hoặc trực tiếp tới Pod tùy kiến trúc.

Không phải mọi cluster đều có bộ điều khiển LoadBalancer. Nếu môi trường không hỗ trợ, Service có thể ở trạng thái chờ địa chỉ ngoài. Cách load balancer giữ source IP, health check và chuyển tiếp traffic phụ thuộc implementation.

### ExternalName

ExternalName ánh xạ tên Service thành một DNS CNAME tới hostname bên ngoài. Nó không tạo ClusterIP, không tạo EndpointSlice backend Pod và không proxy kết nối. Client phải hỗ trợ hành vi DNS này và có thể truy cập hostname đích theo mạng của mình.

## 6. DNS: tìm địa chỉ Service bằng tên

Trong cluster, CoreDNS thường cung cấp DNS service discovery. Pod được cấu hình dùng DNS resolver nội bộ; khi ứng dụng truy vấn tên Service, CoreDNS trả về bản ghi phù hợp.

Một Service tên **catalog** trong namespace **store** thường có tên DNS:

- Trong cùng namespace: **catalog**
- Từ namespace khác: **catalog.store**
- Tên đầy đủ: **catalog.store.svc.cluster.local**

Miền cluster mặc định thường là cluster.local nhưng có thể được cấu hình khác. Vì vậy, khi dùng tên đầy đủ trong ứng dụng hoặc script, cần xác minh cluster domain của môi trường.

Với Service thông thường có ClusterIP, DNS trả về địa chỉ Service. Client sau đó kết nối tới ClusterIP và Service dataplane chọn endpoint. DNS không trực tiếp chọn Pod cho từng kết nối trong trường hợp này.

### Headless Service

Một Service có trường clusterIP đặt thành None được gọi là headless Service. Nó không cấp ClusterIP ảo và không dùng Service VIP để chuyển tiếp lưu lượng. DNS có thể trả về địa chỉ của các endpoint Pod thay vì một ClusterIP duy nhất.

Headless Service thường hữu ích cho StatefulSet hoặc ứng dụng cần khám phá từng thành viên. Mỗi Pod có thể được nhận diện bằng DNS riêng theo tên Pod và Service governing, tùy cấu hình và readiness. Client chịu trách nhiệm chọn endpoint và xử lý việc endpoint thay đổi.

Ví dụ:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: database
  namespace: data
spec:
  clusterIP: None
  selector:
    app: database
  ports:
    - name: db
      port: 5432
      targetPort: 5432
~~~

### DNS và dataplane là hai bước khác nhau

Nếu một ứng dụng phân giải tên Service thành ClusterIP thành công nhưng kết nối vẫn thất bại, lỗi có thể nằm ở Service selector, EndpointSlice, port, NetworkPolicy hoặc dataplane. Ngược lại, nếu tên không phân giải được, cần kiểm tra DNS resolver, CoreDNS và đường truy cập DNS trước khi kiểm tra backend Pod.

## 7. Luồng lưu lượng qua các lớp mạng

### Pod gọi trực tiếp Pod IP

Giả sử Pod A gọi Pod B bằng Pod IP:

1. Ứng dụng trong Pod A tạo kết nối tới Pod IP của B.
2. Gói tin rời network namespace của Pod A qua interface của Pod.
3. CNI dataplane trên node A xác định đường đi tới Pod B.
4. Nếu Pod B ở node khác, gói tin đi qua node network bằng route hoặc overlay tunnel.
5. Node B chuyển gói tin vào network namespace của Pod B.

Luồng này không cần Service VIP. Nó hữu ích cho giao tiếp trực tiếp hoặc chẩn đoán mạng, nhưng không phù hợp làm địa chỉ discovery ổn định nếu Pod có thể được thay thế.

### Pod gọi Service ClusterIP

~~~mermaid
sequenceDiagram
    participant A as Pod client
    participant DNS as CoreDNS
    participant DP as Service dataplane
    participant EP as Pod endpoint
    A->>DNS: Truy vấn catalog.store.svc
    DNS-->>A: ClusterIP của Service
    A->>DP: Kết nối ClusterIP:port
    DP->>EP: Chọn endpoint và chuyển tới PodIP:targetPort
    EP-->>A: Phản hồi qua dataplane
~~~

Service dataplane thường dùng luật chuyển tiếp hoặc cơ chế tương đương để ánh xạ địa chỉ đích từ ClusterIP sang endpoint Pod. Việc chọn endpoint, cân bằng tải, xử lý kết nối và SNAT/DNAT chi tiết tùy backend. ClusterIP thường không phải địa chỉ được bind lên interface; dataplane nhận diện và xử lý nó như một virtual IP.

### Client bên ngoài gọi NodePort hoặc LoadBalancer

Với NodePort, client gửi lưu lượng tới NodeIP:NodePort. Với LoadBalancer, client gửi tới địa chỉ ngoài do load balancer cung cấp. Tùy implementation, load balancer có thể chuyển tiếp tới NodePort trên node hoặc tới endpoint Pod trực tiếp.

Các tùy chọn như externalTrafficPolicy có thể ảnh hưởng việc chọn endpoint và bảo toàn source IP. Với externalTrafficPolicy: Local, lưu lượng bên ngoài được chuyển tới endpoint trên node nhận traffic; nếu node đó không có endpoint local phù hợp, lưu lượng có thể không được phục vụ. Cấu hình này thường được cân nhắc khi cần giữ địa chỉ nguồn client, nhưng cần kết hợp health check và phân bố endpoint phù hợp.

## 8. Ví dụ Deployment và Service

Ví dụ dưới đây triển khai một ứng dụng nghe ở cổng 8080 trong container và cung cấp nó qua Service cổng 80:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: store
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      containers:
        - name: app
          image: example/catalog:v1
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
---
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: store
spec:
  type: ClusterIP
  selector:
    app: catalog
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
~~~

Luồng truy cập:

1. Deployment controller duy trì ba Pod có nhãn app=catalog.
2. Service chọn các Pod mang nhãn đó.
3. EndpointSlice controller cập nhật địa chỉ và port của endpoint phù hợp.
4. Client trong namespace store gọi catalog:80.
5. DNS phân giải tên catalog thành ClusterIP.
6. Service dataplane chuyển kết nối tới một endpoint Pod ở cổng 8080.

Địa chỉ Pod IP có thể thay đổi khi Pod được tạo lại, nhưng client vẫn dùng tên catalog và port 80. Service chỉ đưa endpoint vào tập phục vụ theo trạng thái và chính sách liên quan; readiness probe giúp Kubernetes biết container đã sẵn sàng nhận lưu lượng hay chưa.

## 9. Các CIDR cần quy hoạch

Một cluster thường sử dụng các dải địa chỉ riêng cho:

- **Node network:** subnet của máy chủ hoặc mạng hạ tầng.
- **Pod CIDR:** dải IP cấp cho Pod, có thể được chia thành các dải con theo node.
- **Service CIDR:** dải IP ảo dùng để cấp ClusterIP cho Service.

Các dải này cần được quy hoạch để tránh chồng lấn với nhau và với các mạng mà cluster cần kết nối, như VPC peering, VPN, mạng on-premises hoặc mạng đối tác. Nếu hai mạng có CIDR chồng lấn, router có thể không xác định được đường đi đúng hoặc gói tin bị gửi tới đích sai.

Pod CIDR và Service CIDR thường được cấu hình khi tạo cluster; thay đổi chúng về sau có thể phức tạp và phụ thuộc bản phân phối. Không nên tự chọn dải địa chỉ chỉ dựa trên một ví dụ mà không kiểm tra sơ đồ mạng tổng thể.

Một số CNI dùng Pod IP có thể định tuyến trực tiếp trong mạng hạ tầng; một số dùng overlay và đóng gói lưu lượng. Cách cấp IP, route và yêu cầu firewall khác nhau, vì vậy cần xem tài liệu mạng của cluster trước khi thiết kế kết nối liên cluster hoặc kết nối tới hệ thống bên ngoài.

## 10. Ranh giới bảo mật giữa node, Pod và Service

Ba lớp mạng cũng tạo ra các ranh giới bảo mật khác nhau:

| Ranh giới | Cơ chế thường áp dụng |
|---|---|
| Client bên ngoài tới node | Firewall, security group, ACL, load balancer và chính sách biên |
| Pod tới Pod | NetworkPolicy, CNI dataplane và xác thực/mã hóa ở ứng dụng |
| Client tới Service | Service exposure, ingress/gateway, TLS termination và chính sách truy cập |
| Pod tới Kubernetes API | ServiceAccount, RBAC, network path và chính sách bảo vệ API |
| Pod tới dịch vụ bên ngoài | Egress NetworkPolicy, NAT gateway, firewall và DNS policy |

Service không phải cơ chế xác thực. Một ClusterIP ổn định không có nghĩa mọi Pod đều được phép gọi dịch vụ theo chính sách nghiệp vụ. Cần dùng NetworkPolicy và xác thực ở tầng ứng dụng khi cần giới hạn caller.

Tương tự, NodePort hoặc LoadBalancer chỉ tạo đường vào mạng. Muốn bảo vệ dịch vụ bên ngoài cần thiết kế TLS, xác thực, giới hạn lưu lượng và kiểm soát nguồn truy cập phù hợp.

## 11. Chẩn đoán lỗi theo lớp địa chỉ

Khi ứng dụng không kết nối được, hãy xác định nó đang dùng địa chỉ nào và lỗi xảy ra ở bước nào:

| Triệu chứng | Lớp cần kiểm tra trước | Câu hỏi chẩn đoán |
|---|---|---|
| Node không Ready hoặc không liên lạc được API server | Node network | InternalIP, route, DNS, firewall và kết nối tới API server có hoạt động không? |
| Pod không có IP hoặc ở ContainerCreating lâu | Pod network/CNI | Runtime có tạo sandbox không, CNI/IPAM có cấp IP được không, node có thiếu địa chỉ không? |
| Pod A không kết nối được Pod B bằng Pod IP | Pod network | Route giữa node, CNI dataplane, NetworkPolicy, port và ứng dụng đích có đúng không? |
| Tên Service không phân giải được | DNS | Pod dùng DNS resolver nào, CoreDNS có Ready và nhận truy vấn được không? |
| Tên Service phân giải thành ClusterIP nhưng kết nối thất bại | Service dataplane | Service port/targetPort, selector, EndpointSlice, policy và dataplane có đúng không? |
| Service không có endpoint | Service và workload | Selector có khớp nhãn Pod, Pod có Ready và đúng namespace không? |
| NodePort không truy cập được từ ngoài | Node network và Service exposure | NodeIP có route, firewall có mở NodePort, Service có endpoint và policy cho phép không? |
| LoadBalancer chưa có địa chỉ ngoài | Controller/hạ tầng | Cluster có controller hỗ trợ, subnet và quota load balancer có hợp lệ không? |

### Các lệnh kiểm tra hữu ích

~~~bash
# Xem địa chỉ node và Pod
kubectl get nodes -o wide
kubectl get pods -A -o wide

# Xem Service và EndpointSlice
kubectl get services -A
kubectl get endpointslices -A
kubectl describe service catalog -n store

# Xem policy mạng
kubectl get networkpolicies -A

# Xem thành phần DNS và mạng trong kube-system
kubectl get pods -n kube-system -o wide
kubectl get daemonsets -n kube-system

# Xem sự kiện của Pod và namespace
kubectl describe pod <pod-name> -n <namespace>
kubectl get events -n <namespace> --sort-by=.lastTimestamp
~~~

Từ một Pod client, có thể kiểm tra DNS và kết nối TCP bằng công cụ phù hợp có trong image hoặc một Pod debug được tổ chức cho phép:

~~~bash
# Kiểm tra DNS nếu image có nslookup
nslookup catalog.store.svc.cluster.local

# Kiểm tra kết nối HTTP nếu image có curl
curl -v http://catalog.store.svc.cluster.local:80/
~~~

Không phải image ứng dụng nào cũng có nslookup, curl hoặc shell. Có thể dùng một image debug đã được phê duyệt trong môi trường để kiểm tra, đồng thời bảo đảm Pod debug tuân thủ chính sách bảo mật và NetworkPolicy.

## 12. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Node IP và Pod IP là một | Node IP thuộc máy chủ; Pod IP thuộc network namespace của Pod |
| Pod IP là địa chỉ ổn định cho ứng dụng | Pod có thể bị tạo lại và nhận IP mới; dùng Service DNS cho truy cập ổn định |
| ClusterIP là IP của một Pod proxy | ClusterIP là địa chỉ ảo của Service, được dataplane xử lý |
| DNS chọn Pod backend cho mọi Service | Với Service ClusterIP thông thường, DNS trả ClusterIP; dataplane chọn endpoint |
| Service port phải bằng containerPort | Service port là cổng client gọi; targetPort mới là cổng backend |
| containerPort tự mở cổng trong container | Ứng dụng phải thực sự bind và lắng nghe cổng đó |
| NodePort là Pod IP | NodePort là cổng trên node được dùng làm điểm vào cho Service |
| ExternalName chuyển tiếp TCP tới hostname | ExternalName chỉ tạo ánh xạ DNS CNAME, không proxy traffic |
| NetworkPolicy luôn được thực thi khi tạo object | CNI hoặc dataplane phải hỗ trợ enforcement |
| Pod IP luôn truy cập được từ Internet | Truy cập bên ngoài phụ thuộc route, NAT, firewall và điểm vào được cấu hình |

## 13. Tự kiểm tra mức độ hiểu

1. Một Pod mới được tạo lại và nhận Pod IP khác. Client nên dùng địa chỉ nào để tiếp tục gọi ứng dụng? **Tên DNS hoặc ClusterIP của Service tương ứng.**
2. Node IP khác Pod IP ở điểm nào? **Node IP thuộc mạng của máy; Pod IP thuộc network namespace của Pod và được CNI cấp.**
3. Service có port 80 và targetPort 8080 nghĩa là gì? **Client gọi Service ở cổng 80; dataplane chuyển lưu lượng tới cổng 8080 của endpoint Pod.**
4. CoreDNS trả về ClusterIP thành công nhưng client không kết nối được. Cần kiểm tra gì? **Service selector, EndpointSlice, targetPort, NetworkPolicy và Service dataplane.**
5. Headless Service khác ClusterIP Service như thế nào? **Headless Service không cấp ClusterIP; DNS có thể trả về địa chỉ endpoint Pod để client tự khám phá.**
6. NodePort có tự động làm node truy cập được từ Internet không? **Không. Cần route, firewall/security group và cấu hình mạng bên ngoài cho phép lưu lượng tới node và cổng đó.**

Mạng nút cung cấp đường vận chuyển giữa các máy và tới hạ tầng; mạng workload cấp địa chỉ cho Pod và kết nối Pod theo mô hình của cluster; Service cung cấp điểm truy cập ổn định cho tập endpoint có thể thay đổi. DNS giúp workload tìm Service bằng tên, còn dataplane xử lý việc chuyển lưu lượng tới backend. Khi chẩn đoán, hãy xác định địa chỉ đang được dùng trước, sau đó lần theo node network, Pod network, DNS, Service và endpoint để tìm đúng lớp gây lỗi.
