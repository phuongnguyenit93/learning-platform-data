# Service NodePort và phạm vi truy cập qua node

Một API chạy dưới Deployment có ba Pod trong Kubernetes. Các Pod có IP riêng, có thể được tạo lại ở node khác và thay đổi IP sau mỗi đợt rollout. Nếu client phải nhớ từng Pod IP, việc triển khai và thay Pod sẽ làm đứt kết nối. **Service** cung cấp một điểm truy cập logic ổn định tới các Pod phù hợp. Trong những kiểu Service, **NodePort** bổ sung khả năng gửi lưu lượng tới một **cổng trên địa chỉ IP của node**, rồi chuyển tiếp tới Pod backend.

Ví dụ, client có đường mạng tới một worker node có thể thử gọi **http://NODE_IP:31234**. Tuy nhiên, **NodePort không tự biến một IP node thành địa chỉ Internet công khai**. Việc truy cập được hay không phụ thuộc routing, firewall, security group, node addresses, cơ chế Service proxy và các Pod backend sẵn sàng. Cũng không có nghĩa node nhận request bắt buộc đang chạy Pod backend.

Bài thuộc chương **Service và DNS** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Nội dung gắn cơ chế điều phối Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC và autoscaling với triển khai, giám sát và xử lý sự cố an toàn theo nguyên tắc **trạng thái mong muốn**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích Service **type: NodePort**, mối quan hệ giữa ClusterIP, Node IP, nodePort và Pod endpoint.
- Phân biệt **port**, **targetPort**, **nodePort**, **containerPort** và **hostPort**; tránh gọi nhầm địa chỉ hoặc cổng.
- Mô tả đường đi client → Node IP:NodePort → Service proxy/dataplane → EndpointSlice → Pod.
- Hiểu vì sao **một NodePort có thể được truy cập trên nhiều node phù hợp**, kể cả node không chạy Pod backend cục bộ khi dùng chính sách Cluster.
- So sánh **externalTrafficPolicy: Cluster** và **Local**, tác động tới node có/không có endpoint local và việc bảo toàn client source IP.
- Phân biệt **DNS tên Service bên trong cluster** với việc truy cập NodePort từ mạng ngoài; hiểu các điều kiện routing, NAT, firewall và CNI.
- Kiểm tra **Service selector**, Pod labels, readiness và EndpointSlice trước khi kết luận networking hỏng.
- Nhận biết điểm khác nhau giữa **NodePort**, **ClusterIP**, **LoadBalancer**, **Ingress** và **Gateway API**.
- Thực hành tạo Deployment, Service NodePort, khám phá cổng được cấp, thử DNS/ClusterIP và kết nối qua node trong môi trường an toàn.
- Chẩn đoán lỗi connection timeout, connection refused, không có backend, sai cổng, nguồn IP thay đổi và sự cố khi node/Pod bị thay thế.
- Áp dụng nguyên tắc bảo mật và vận hành: kiểm soát mạng truy cập, TLS/authentication, RBAC, resource requests, rolling update và giám sát.

## 2. Service NodePort thực sự là gì?

Một **Service type NodePort** có Service IP trong cluster tương tự ClusterIP và thêm **một cổng ở phạm vi node** cho mỗi Service port được yêu cầu.

~~~mermaid
flowchart LR
    C["Client có đường mạng tới node"] --> NP["Node IP : NodePort"]
    NP --> S["Service routing / dataplane"]
    S --> ES["Ready endpoints từ EndpointSlice"]
    ES --> P1["Pod api-a : 8080"]
    ES --> P2["Pod api-b : 8080"]
    ES --> P3["Pod api-c : 8080"]
    DNS["DNS api.ns.svc.cluster.local"] --> CIP["ClusterIP : 80"]
    CIP --> S
~~~

Sơ đồ thể hiện **hai cách truy cập cùng một Service**:

- **Bên trong cluster:** client có thể gọi **ClusterIP:port** hoặc tên DNS Service, ví dụ **api.demo.svc.cluster.local:80**.
- **Qua địa chỉ node:** client có đường mạng phù hợp có thể gọi **NodeIP:nodePort**, ví dụ **192.0.2.10:31234**. Địa chỉ 192.0.2.10 ở đây chỉ là IP tài liệu để minh họa, không phải node IP thực.

Kubernetes định nghĩa Service và endpoints ở control plane; dataplane có thể được thực hiện bởi **kube-proxy** qua iptables/IPVS/nftables theo môi trường, hoặc **cơ chế thay thế** như eBPF của một số CNI. Vì thế không nên kết luận NodePort không hoạt động chỉ vì lệnh **ss -lnt** không cho thấy một ứng dụng đang LISTEN trên nodePort.

### 2.1. NodePort không tạo Pod, không tạo một load balancer công khai

| Thành phần | Vai trò | Điều không tự làm |
| --- | --- | --- |
| Deployment | Duy trì Pod replicas | Không tự tạo địa chỉ truy cập bên ngoài |
| Pod | Chạy container, có địa chỉ mạng của Pod | Không có IP/port ổn định qua mọi lần thay thế |
| Service NodePort | Cung cấp ClusterIP và nodePort để định tuyến tới endpoints | Không tự cấp public IP, DNS công khai hoặc TLS |
| EndpointSlice | Chứa các endpoints và trạng thái liên quan của Service | Không tạo routing từ Internet đến node |
| Node/CNI/dataplane | Cung cấp đường mạng và thực thi forwarding phù hợp | Không đảm bảo firewall bên ngoài mở |
| LoadBalancer/Ingress/Gateway | Có thể cung cấp entrypoint/routing lớp cao hơn tùy triển khai | Không thay kiểm soát bảo mật hoặc tính sẵn sàng backend |

**NodePort là một thành phần kết nối**, không phải toàn bộ giải pháp phơi dịch vụ ra Internet an toàn.

## 3. Bốn loại cổng rất dễ nhầm

Một manifest tối thiểu:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: api-nodeport
  namespace: demo
spec:
  type: NodePort
  selector:
    app.kubernetes.io/name: api
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: 8080
      nodePort: 31234
~~~

Giả sử Pod ứng dụng lắng nghe trên TCP 8080.

| Trường | Trong ví dụ | Được sử dụng ở đâu? |
| --- | --- | --- |
| **Service.spec.ports[].port** | **80** | ClusterIP và DNS Service, ví dụ api-nodeport.demo.svc:80 |
| **Service.spec.ports[].targetPort** | **8080** | Cổng của Pod backend mà dataplane chuyển tới |
| **Service.spec.ports[].nodePort** | **31234** | Cổng được dùng cùng **địa chỉ node** trong đường truy cập NodePort |
| **Pod.containerPort** | Thường khai báo **8080** | Metadata mô tả cổng container; có thể dùng tên để tham chiếu |
| **Pod.hostPort** | Không cấu hình trong ví dụ | Cổng host được gắn cho Pod khi dùng hostPort; không phải NodePort |

Đường đi:

~~~text
Client ngoài cluster (đã có đường mạng):
  http://NODE_IP:31234

NodePort forwarding -> Service backend:
  PodIP:8080

Client trong cluster qua Service DNS:
  http://api-nodeport.demo.svc.cluster.local:80
  -> PodIP:8080
~~~

**NodePort 31234 không phải cổng ứng dụng bắt buộc phải listen trên host process.** Container vẫn chỉ cần listen trên Pod IP/port **8080**, và Service dataplane chịu trách nhiệm chuyển tiếp.

### 3.1. targetPort dùng tên của container port

Đây là cách phổ biến khi Pod khai báo cổng có tên:

~~~yaml
# Trong Deployment.spec.template.spec.containers[]
ports:
  - name: http
    containerPort: 8080
~~~

~~~yaml
# Trong Service.spec.ports[]
ports:
  - name: http
    protocol: TCP
    port: 80
    targetPort: http
~~~

Khi **targetPort: http**, Kubernetes giải quyết tới cổng container mang tên **http** của các Pod được chọn. Tên cổng giúp thay đổi cổng thực tế giữa các phiên bản container mà giữ cách tham chiếu logic; phải kiểm tra các Pod thật có tên cổng hợp lệ và đúng protocol.

**containerPort không tự mở firewall hoặc tạo Service.** Nó là một khai báo trên container. Ứng dụng phải thực sự lắng nghe cổng tương ứng; nếu không, request tới PodIP:targetPort có thể thất bại dù EndpointSlice vẫn có endpoint.

### 3.2. hostPort khác NodePort

**hostPort** gắn một cổng trên node với một Pod cụ thể và có thể ảnh hưởng khả năng xếp nhiều Pod cùng cổng lên cùng node. **NodePort** được quản lý bởi Service và dataplane, thường có thể chuyển tới **nhiều Pods ở nhiều nodes**. Không dùng hostPort như phép thay thế trực tiếp cho NodePort khi cần Service load distribution và backend động.

### 3.3. port và nodePort không mặc định bằng nhau

Một lỗi thường gặp là gọi:

~~~text
http://NODE_IP:80
~~~

khi Service có **port: 80** nhưng **nodePort: 31234**. Truy cập node qua NodePort phải dùng **31234**. Cổng 80 dùng với **ClusterIP/tên DNS Service**, trừ khi có một thành phần khác trên node hoặc bên ngoài map cổng 80 tới NodePort.

## 4. NodePort được cấp phát thế nào?

Trong cấu hình Kubernetes thông dụng, dải NodePort mặc định là **30000–32767**. Dải thực tế do API server cấu hình bằng **--service-node-port-range**, nên **không được mặc định hóa bằng suy đoán trong mọi cluster**.

### 4.1. Để Kubernetes tự chọn cổng

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: api-nodeport
  namespace: demo
spec:
  type: NodePort
  selector:
    app: api
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
~~~

Khi không khai báo **nodePort**, Kubernetes phân bổ một cổng trong dải được cấu hình, rồi lưu cổng đó trong Service object.

Kiểm tra:

~~~bash
kubectl -n demo get service api-nodeport
kubectl -n demo get service api-nodeport -o yaml
kubectl -n demo get service api-nodeport \
  -o jsonpath='{.spec.ports[0].nodePort}{"\n"}'
~~~

**Không dự đoán nodePort từ tên Service hoặc port 80.** Hãy đọc giá trị đã được API server gán.

### 4.2. Tự chọn nodePort khi thật sự cần

~~~yaml
ports:
  - name: http
    protocol: TCP
    port: 80
    targetPort: http
    nodePort: 31234
~~~

Cổng thủ công phải thuộc dải được phép và không bị Service khác giữ trong phạm vi áp dụng của cụm/protocol. Nếu không hợp lệ hoặc xung đột, API server có thể từ chối request. Kubernetes có những cơ chế cấp phát ưu tiên các vùng trong dải theo phiên bản/cấu hình, nhưng **không nên dựa vào thuật toán chọn cổng tự động như một API ổn định**.

**Khuyến nghị lab:** để API server cấp cổng tự động, đọc lại từ Service rồi mới thử kết nối. Với production, quản lý cổng theo nguồn cấu hình và quy trình thay đổi mạng.

### 4.3. Nhiều ports và protocols

Service có thể khai báo nhiều **spec.ports**. Mỗi Service port NodePort phù hợp có thể nhận **nodePort** riêng. Protocol cần khớp luồng sử dụng: **TCP**, **UDP** và trong những môi trường hỗ trợ **SCTP** có semantics khác nhau.

Ví dụ API dùng HTTP trên TCP; **curl HTTP/TCP không thể kiểm tra một Service UDP**. Tên cổng và protocol trong Service/Pod phải được đặt đúng, tránh trùng lặp và nhầm listener.

### 4.4. Đổi type hoặc sửa port có hệ quả

- Đổi Service **NodePort → ClusterIP** sẽ bỏ đường truy cập NodePort khi controller/dataplane hội tụ, có thể làm client bên ngoài mất kết nối.
- Đổi **nodePort** có thể yêu cầu cập nhật ACL, monitoring, reverse proxy và client config bên ngoài.
- Xóa/tạo lại Service thay vì cập nhật có thể làm cổng được cấp phát khác đi; đừng phụ thuộc tên Service để suy cổng không thay đổi.
- Một **LoadBalancer** Service thường có thể sử dụng NodePort trong những cách triển khai, nhưng cơ chế cấp phát có cấu hình riêng như **allocateLoadBalancerNodePorts** và phụ thuộc triển khai load balancer. Không đồng nhất LoadBalancer với NodePort thuần.

## 5. Đường đi lưu lượng qua nhiều node

Giả sử có ba worker nodes:

~~~text
worker-a: Node IP 10.0.10.11; Pod api-1 (Ready)
worker-b: Node IP 10.0.10.12; không có Pod api
worker-c: Node IP 10.0.10.13; Pod api-2 (Ready)

Service:
  type: NodePort
  port: 80
  targetPort: 8080
  nodePort: 31234
  externalTrafficPolicy: Cluster
~~~

Khi dataplane được cấu hình bình thường và các node có đường mạng phù hợp, cả ba địa chỉ:

~~~text
10.0.10.11:31234
10.0.10.12:31234
10.0.10.13:31234
~~~

đều có thể là điểm vào NodePort. Request tới **worker-b** có thể được proxy chuyển tới **api-1** trên worker-a hoặc **api-2** trên worker-c. **Node nhận kết nối không cần có Pod backend cục bộ khi externalTrafficPolicy=Cluster**.

~~~mermaid
sequenceDiagram
    participant C as Client trong mạng được phép
    participant N as worker-b / NodePort
    participant K as Service dataplane
    participant P as Pod api-2 / worker-c
    C->>N: TCP tới 10.0.10.12:31234
    N->>K: Xử lý rule NodePort
    K->>P: Forward tới PodIP:8080
    P-->>K: Response HTTP
    K-->>C: Response qua đường mạng phù hợp
~~~

Sơ đồ là mô hình logic. Cách NAT, chọn endpoint, xử lý session và đường về phụ thuộc Service implementation, topology và mạng.

### 5.1. Không suy rằng mọi request sẽ luân phiên đều các Pod

NodePort/Service thường phân phối kết nối qua các endpoints theo dataplane. **Không có bảo đảm HTTP requests luân phiên chính xác từng Pod**, đặc biệt khi ứng dụng dùng persistent TCP connections, keep-alive, HTTP/2 hoặc session affinity.

Nếu cùng một client gửi nhiều HTTP requests trên một kết nối lâu dài, chúng có thể đến cùng backend. Để kiểm chứng readiness hoặc sự phân bố traffic, quan sát metrics/logs và nhiều kết nối thực tế, không chỉ chạy curl hai lần rồi kết luận load balancing hỏng.

### 5.2. Không phải mọi node address đều có thể truy cập

**NodePort được định nghĩa trên các địa chỉ node phù hợp với cấu hình Service proxy**, nhưng client vẫn cần có đường mạng đến địa chỉ đó. Node có thể có:

- InternalIP thuộc mạng VPC/private subnet.
- ExternalIP hoặc NAT bên ngoài, nếu nền tảng cấp.
- Nhiều network interfaces; proxy có thể bị giới hạn địa chỉ nhận NodePort.
- Firewall/security group/network ACL chỉ cho phép một phần lưu lượng.

Nếu client ngoài Internet không route được tới **10.0.10.12**, NodePort không tự biến địa chỉ private này thành public endpoint.

## 6. Service selector, EndpointSlice và readiness

NodePort **không tự quyết định Pod backend bằng tên Deployment**. Với Service thông thường có selector, Service controller theo dõi các Pod khớp nhãn và quản lý EndpointSlices tương ứng.

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: api-nodeport
  namespace: demo
spec:
  type: NodePort
  selector:
    app.kubernetes.io/name: checkout-api
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

Pod template:

~~~yaml
metadata:
  labels:
    app.kubernetes.io/name: checkout-api
spec:
  containers:
    - name: api
      image: example.invalid/checkout-api:1.0.0
      ports:
        - name: http
          containerPort: 8080
~~~

Phải kiểm tra:

1. **Service.spec.selector** có khớp **Pod labels** trong cùng namespace không?
2. Container có **listen thực tế** trên targetPort?
3. Pod có **Ready** theo readinessProbe không?
4. EndpointSlice có endpoint hợp lệ và port backend phù hợp?
5. Pod được network policy/dataplane cho phép nhận lưu lượng?

### 6.1. Xem EndpointSlice

~~~bash
kubectl -n demo get service api-nodeport -o wide
kubectl -n demo get pods -l 'app.kubernetes.io/name=checkout-api' -o wide
kubectl -n demo get endpointslices \
  -l 'kubernetes.io/service-name=api-nodeport'
kubectl -n demo get endpointslices \
  -l 'kubernetes.io/service-name=api-nodeport' -o yaml
~~~

Trong EndpointSlice, xem endpoint addresses, **conditions.ready**, các condition khác nếu có, **nodeName** và ports. Với Service có selector, EndpointSlices có thể được controller cập nhật khi Pod được tạo, sẵn sàng hoặc bị xóa.

**Một Pod Running không mặc định là endpoint Ready.** Nếu readinessProbe thất bại, backend đó có thể bị loại khỏi việc chọn endpoint phục vụ traffic thông thường dù Pod còn chạy.

### 6.2. Không có Ready endpoints thì NodePort vẫn có thể tồn tại

~~~text
Service NodePort:
  nodePort = 31234
  selector = app=api
  Ready endpoints = 0
~~~

Service object có thể được tạo bình thường và nodePort đã cấp phát, nhưng **không có Pod Ready phù hợp để phục vụ**. Client có thể gặp timeout, reset, từ chối kết nối hoặc lỗi tương đương tùy dataplane; không phải cứ có nodePort là request có thể thành công.

**publishNotReadyAddresses** có những mục đích đặc biệt, nhất là một số ứng dụng peer discovery. Không bật nó để che readiness lỗi của API thông thường.

### 6.3. Không nhầm selector với quyền truy cập

Selector chọn backend, **không phải ACL**. Service được chọn đúng Pod không có nghĩa bất kỳ client nào được phép gọi. Quyền truy cập phải được thực thi bằng routing/firewall, security group, NetworkPolicy (nếu CNI hỗ trợ), authentication, TLS và chính sách nền tảng phù hợp.

## 7. externalTrafficPolicy: Cluster và Local

Một cấu hình quan trọng của Service NodePort là **spec.externalTrafficPolicy**. Nó điều khiển cách xử lý **traffic từ đường truy cập bên ngoài Service** trên node khi phân phối tới backend. Hai giá trị chính là **Cluster** và **Local**.

### 7.1. Cluster — có thể đi tới endpoint trên node khác

~~~yaml
spec:
  type: NodePort
  externalTrafficPolicy: Cluster
~~~

Đây thường là giá trị mặc định nếu không khai báo.

- Node nhận kết nối NodePort có thể chuyển tới **Ready endpoint trên bất kỳ node phù hợp nào trong cluster**.
- Node **không chạy Pod backend** vẫn có thể phục vụ vai trò điểm vào, nếu NodePort dataplane và network path hoạt động.
- Có thể phát sinh **đường đi cross-node**, thêm hop hoặc network overhead.
- Đường lưu lượng có thể liên quan SNAT để đảm bảo response quay về đúng client. **IP mà ứng dụng nhìn thấy có thể không phải IP gốc của client**, tùy dataplane và đường mạng.
- Việc nhiều node chấp nhận NodePort không đồng nghĩa các node đó có backend Ready tại chỗ.

Sơ đồ ví dụ:

~~~mermaid
flowchart LR
    C["Client"] --> NB["Node B : 31234"]
    NB --> PR["NodePort / Service proxy"]
    PR --> PA["Pod Ready trên Node A : 8080"]
    PR --> PC["Pod Ready trên Node C : 8080"]
~~~

### 7.2. Local — chỉ sử dụng backend cục bộ cho traffic ngoài

~~~yaml
spec:
  type: NodePort
  externalTrafficPolicy: Local
~~~

Với **Local**, node nhận lưu lượng NodePort chỉ chuyển tới các backend **Ready và được xem là local trên chính node đó** theo semantics của dataplane/controller.

- Nếu node có Pod backend local sẵn sàng, request có thể được chuyển tới Pod đó.
- Nếu node **không có local endpoint phù hợp**, request NodePort thường không thể phục vụ tại node ấy, **không tự chuyển sang Pod ở node khác**.
- Chính sách này giúp bảo toàn **địa chỉ nguồn client** trong các luồng mạng phù hợp, vì thường tránh SNAT cross-node do Service proxy.
- **Local không thể khôi phục source IP đã bị proxy/NAT ở phía trước thay đổi.** Nếu upstream load balancer là proxy TCP/HTTP và tự NAT, ứng dụng vẫn có thể thấy IP của proxy.
- Lưu lượng có thể **không đều giữa các Pod**: số lượng kết nối tới mỗi node do cách client/upstream chọn node quyết định, chứ không phải Service tự dàn đều mọi connection trên toàn cluster.

~~~mermaid
flowchart LR
    C["Client"] --> NA["Node A : 31234"]
    C --> NB["Node B : 31234"]
    NA --> P["Pod api trên Node A"]
    NB --> X["Không có Ready Pod local"]
    X --> FAIL["Không có backend local để phục vụ"]
~~~

**Điểm dễ nhầm:** với **externalTrafficPolicy: Local**, node có thể vẫn hiển thị port/service configuration bình thường nhưng không có endpoint local; từ phía client, kết nối tới node đó có thể thất bại. Không kết luận toàn Service hỏng chỉ qua một node.

### 7.3. Bảng so sánh

| Vấn đề | externalTrafficPolicy: Cluster | externalTrafficPolicy: Local |
| --- | --- | --- |
| Node không có Pod backend local | Có thể forward tới Pod ở node khác | Không dùng backend ở node khác cho traffic ngoài |
| Cross-node hop do Service proxy | Có thể có | Tránh forward cross-node theo policy này |
| Client source IP tại Pod | Có thể bị thay qua SNAT/NAT | Có khả năng bảo toàn IP nguồn nếu upstream không NAT |
| Cách phân phối khi upstream gọi nhiều nodes | Có thể tiếp tục chọn endpoints toàn cluster | Chỉ chọn local endpoints mỗi node |
| Chạy sau khi Pod bị dời sang node khác | Nhiều node vẫn có thể vào Service | Node cũ không còn local endpoint sẽ không phục vụ |
| Phù hợp | Điểm vào linh hoạt khi node nào cũng có thể nhận traffic | Yêu cầu client IP, locality hoặc kiểm soát đường đi |
| Rủi ro | Cross-node cost, source IP mất | Một số nodes không có backend local, cần upstream chọn node đúng |

### 7.4. healthCheckNodePort không phải sức khỏe tự động của NodePort thuần

Với **Service type LoadBalancer** và **externalTrafficPolicy: Local**, Kubernetes có cơ chế **healthCheckNodePort** cho những triển khai load balancer phù hợp để nhận diện node có endpoint local. **Đừng giả định một Service type NodePort thuần tự sinh health check công khai để thiết bị bên ngoài biết node nào có Pod Ready.**

Nếu bạn dùng một reverse proxy hoặc load balancer tự quản để gửi traffic tới NodePort Local, hãy cấu hình **health checks, node selection và drain** cho phù hợp. Một node không có local endpoints cần được loại khỏi danh sách upstream phục vụ traffic, hoặc client phải lựa chọn node khác.

### 7.5. internalTrafficPolicy là câu chuyện khác

**spec.internalTrafficPolicy** điều khiển cách chọn backend khi client truy cập đường **Service nội bộ (ClusterIP)** trong những phiên bản hỗ trợ. Nó không phải tên khác của **externalTrafficPolicy**. Một Service có thể có chính sách nội bộ và bên ngoài khác nhau.

Không kết luận rằng đặt **internalTrafficPolicy: Local** sẽ sửa vấn đề NodePort từ một client ngoài cluster; cần đọc đúng lưu lượng đang đi theo đường nào.

## 8. Phạm vi truy cập: Node IP, routing, NAT và firewall

NodePort thường được mô tả ngắn gọn là **NodeIP:NodePort**, nhưng client phải thực sự đến được Node IP đó.

### 8.1. InternalIP không mặc định là public IP

~~~text
Cluster trong VPC:
  worker-a InternalIP: 10.10.1.21
  worker-b InternalIP: 10.10.2.32
  NodePort: 31234

Client cùng VPC có routing và firewall cho phép:
  10.10.1.21:31234 -> có thể kiểm tra

Client ngoài Internet:
  10.10.1.21:31234 -> private IP thường không route được công khai
~~~

Để client Internet tới được node, phải có kiến trúc mạng thích hợp: public IP, NAT/port forwarding, VPN/private connectivity hoặc load balancer được cấu hình cụ thể. **Kubernetes không tự cấp public endpoint chỉ vì Service type=NodePort**.

### 8.2. nodePortAddresses

Ở những triển khai có kube-proxy, cấu hình **--nodeport-addresses** hoặc **nodePortAddresses** trong cấu hình kube-proxy có thể giới hạn **những địa chỉ node/CIDR** mà NodePort xử lý. Mặc định và cách áp dụng có thể khác theo cluster và dataplane.

Ví dụ node có cả một interface private và một interface quản trị. Nền tảng có thể chỉ cho NodePort hoạt động trên dải private mà không nhận qua địa chỉ quản trị. Không suy từ output **kubectl get svc** rằng mọi interface của node đều có thể dùng NodePort.

**Lưu ý:** đây là cấu hình hạ tầng cấp cluster. Bài lab không sửa kube-proxy hoặc cấu hình CNI, và không đề nghị thay những giá trị này trong production khi chưa đánh giá security và networking.

### 8.3. Các tầng thường cần cho phép

~~~mermaid
flowchart TD
    C["Client"] --> R["Route/VPN/LB/NAT tới Node IP"]
    R --> F["Cloud security group / NACL / host firewall"]
    F --> NP["NodePort dataplane"]
    NP --> N["Network policy / CNI / Pod network"]
    N --> P["Ready Pod : targetPort"]
    P --> A["Ứng dụng listen đúng port"]
~~~

Một TCP timeout có thể xảy ra ở bất kỳ tầng nào. Các trường hợp cần kiểm tra:

- Địa chỉ client dùng là **Node InternalIP** không reachable từ nơi đang đứng.
- Cloud security group/NACL hoặc host firewall chặn port/protocol.
- NodePort bị giới hạn tới địa chỉ khác qua nodePortAddresses.
- Cluster networking/CNI dataplane không hoạt động hoặc không route tới PodIP.
- NetworkPolicy chặn traffic tới Pod (nếu CNI thực thi policy).
- Service selector không có endpoints Ready.
- Ứng dụng không listen đúng targetPort hoặc chỉ listen loopback trong container.
- Node dùng **externalTrafficPolicy: Local** nhưng không có local backend.

### 8.4. Source IP và NAT không đồng nhất giữa môi trường

Ứng dụng có thể nhìn thấy client IP khác kỳ vọng vì:

- Client đi qua reverse proxy/L7 LB ở phía trước.
- NAT ở edge/VPC hoặc node.
- Service proxy triển khai SNAT cho đường cross-node.
- Kết nối đi qua tunnel/overlay hoặc cơ chế khác.

**Không tin tưởng một HTTP header do client gửi để quyết định quyền truy cập** nếu proxy chưa thiết lập trust boundaries và ghi đè header đúng cách. Nếu ứng dụng cần client IP cho audit/rate limiting, cần kiểm chứng **source IP thật ở Pod** và cơ chế **X-Forwarded-For/Forwarded/PROXY protocol** (nếu dùng) phù hợp với hệ thống đứng trước.

### 8.5. kind, minikube và môi trường local

Trong **kind**, nodes thường chạy trong containers của Docker; IP nội bộ của node container có thể không route trực tiếp từ host, tùy OS và network setup. Trong **minikube**, việc dùng **minikube service --url** hoặc một tunnel có thể tạo đường truy cập đặc thù cho môi trường dev.

Đừng coi lỗi không kết nối được **NodeIP:NodePort từ laptop** là bằng chứng NodePort hỏng nếu môi trường local không có route. Ngược lại, việc **kubectl port-forward** thành công chỉ chứng minh đường API/port-forward tới backend, **không kiểm thử đường NodePort qua IP node**.

## 9. NodePort và DNS Service

Kubernetes thường triển khai DNS nội bộ qua CoreDNS hoặc một cơ chế DNS phù hợp. Với Service bình thường có ClusterIP, tên DNS trong cluster có dạng:

~~~text
<service>.<namespace>.svc.<cluster-domain>
~~~

Ví dụ khi cluster-domain là **cluster.local**:

~~~text
api-nodeport.demo.svc.cluster.local
api-nodeport.demo.svc
api-nodeport
~~~

Tên ngắn chỉ phân giải như dự kiến trong đúng ngữ cảnh namespace/search domains của Pod và chính sách DNS. Domain thực của cluster **không bắt buộc là cluster.local**, dù đây là cấu hình phổ biến.

### 9.1. DNS của NodePort thường trả về ClusterIP, không phải danh sách Node IP

Ví dụ Service có:

~~~yaml
spec:
  type: NodePort
  clusterIP: 10.96.123.45
  ports:
    - port: 80
      targetPort: 8080
      nodePort: 31234
~~~

Từ Pod trong cluster, truy vấn DNS **api-nodeport.demo.svc.cluster.local** thường trả về **ClusterIP 10.96.123.45** (giả sử IPv4 SingleStack và cluster DNS cấu hình bình thường).

**DNS không tự trả về mọi Node IP kèm NodePort**, và không tự tạo bản ghi DNS công khai cho Internet. Một DNS server bên ngoài có thể được cấu hình riêng để trỏ tới public IP/LB hoặc một tập node, nhưng đó là bài toán hạ tầng DNS và health checking độc lập.

### 9.2. Thử DNS khác thử NodePort

Trong Pod:

~~~bash
nslookup api-nodeport.demo.svc.cluster.local
~~~

Thử qua Service DNS:

~~~text
http://api-nodeport.demo.svc.cluster.local:80/
~~~

Thử qua NodePort từ mạng được phép:

~~~text
http://REACHABLE_NODE_IP:31234/
~~~

Ba phép thử trên kiểm tra những tầng khác nhau. DNS Service giải quyết tên; ClusterIP test Service nội bộ; NodePort test routing tới node và dataplane bên ngoài đường ClusterIP.

### 9.3. Headless Service không giống NodePort

Một Service **clusterIP: None** (headless) có DNS semantics khác, thường dùng cho trực tiếp endpoints/StatefulSet discovery; nó không phải đường NodePort thông thường. Không áp dụng công thức “DNS của NodePort trỏ ClusterIP” cho headless Service hoặc những Service đặc biệt mà không kiểm tra type và spec.

## 10. So sánh NodePort với ClusterIP, LoadBalancer, Ingress và Gateway

| Cơ chế | Điểm vào chủ yếu | Công dụng | Điều kiện cần |
| --- | --- | --- | --- |
| **ClusterIP** | ClusterIP hoặc DNS nội bộ | Giao tiếp Service-to-Service trong cluster | Client có đường mạng tới Service/cluster |
| **NodePort** | Node IP : nodePort | Lộ cổng Service qua node trên mạng phù hợp | Routing, firewall, nodePort dataplane và endpoints |
| **LoadBalancer Service** | IP/hostname LB do nền tảng cấp | Điểm vào có thể được quản lý bởi cloud/bare-metal LB | LB controller/implementation, policy mạng |
| **Ingress** | HTTP/HTTPS qua Ingress controller | Routing host/path, TLS và reverse proxy theo tính năng controller | Ingress controller và entrypoint |
| **Gateway API** | Các listener/routes của Gateway implementation | Mô hình routing và ownership linh hoạt | Gateway controller, GatewayClasses và cấu hình |
| **hostPort/hostNetwork** | Port/network của Pod trên node | Trường hợp agent/workload đặc thù | Kiểm soát placement, va chạm cổng, bảo mật |

**Ingress/Gateway không thay thế Pod Service backend**. Chúng thường route tới Service hoặc endpoints theo controller; điểm vào thực có thể dùng LoadBalancer, NodePort, hostNetwork hoặc mô hình khác. NodePort có thể là một tầng bên dưới, nhưng client bên ngoài không nhất thiết cần biết số NodePort nếu đã có reverse proxy/LB phía trước.

### 10.1. Khi nào chọn NodePort?

Phù hợp để:

- Thực hành cơ chế Service và forwarding trong môi trường lab.
- Dịch vụ nội bộ có đường mạng riêng tới node và policy được kiểm soát.
- Điểm vào phía sau thiết bị LB/reverse proxy tự quản với health checks và security rõ ràng.
- Một thành phần tạm thời trong kiến trúc cụ thể đã đánh giá mở cổng, monitoring và node lifecycle.

Không nên chọn chỉ vì “nhanh nhất để lên Internet” mà không xem authentication, TLS, DDoS/rate limiting, IP node biến động, tường lửa và vận hành khi node bị thay.

### 10.2. NodePort không tự cung cấp TLS, xác thực hay domain

NodePort có thể forward **TCP bytes** của HTTPS nếu ứng dụng/proxy ở backend thực hiện TLS, nhưng Kubernetes Service không tự:

- Phát hành certificate.
- Kiểm tra HTTP auth.
- Chặn request theo host/path.
- Phân tích JWT.
- Cấp DNS tên miền công khai.
- Rate limit người dùng.

Cần một tầng ứng dụng/proxy/controller hoặc cơ chế bảo mật nền tảng thực sự cung cấp những tính năng này.

## 11. Phân bố traffic và thay đổi Pod/node

### 11.1. Pod di chuyển giữa nodes

Giả sử Deployment scale hoặc rollout đưa Pod từ worker-a sang worker-c. Khi các Pod mới Ready, EndpointSlice được cập nhật và dataplane hội tụ.

- Với **Cluster**, client tiếp tục gọi một node có đường mạng, kể cả nếu node đó không còn local Pod; dataplane có thể chọn endpoint ở node khác.
- Với **Local**, nếu worker-a không còn local Ready endpoint, request tới NodePort của worker-a có thể thất bại. Client/LB cần chuyển sang node có backend local.

NodePort không tự cung cấp cho client danh sách node cần ưu tiên trong Local mode.

### 11.2. Node mất kết nối

Nếu node nhận traffic mất khả năng truy cập, client gọi trực tiếp **NodeIP:NodePort** đó sẽ gặp lỗi, dù Service vẫn có Pod backend trên nodes khác. Không có cơ chế NodePort tự động chuyển **địa chỉ Node IP cố định ở phía client** sang một node mới.

Để có entrypoint chịu lỗi, cần DNS/LB/VIP hoặc cơ chế bên ngoài quản lý tập nodes và health checks phù hợp.

### 11.3. externalTrafficPolicy và khả năng cân bằng

Một external LB phân phối đều số **connections tới node** không đồng nghĩa Pod endpoints nhận traffic đều:

- Ở **Cluster**, mỗi node có thể tiếp tục phân phối connections tới các endpoints toàn cluster.
- Ở **Local**, số Pod Ready trên từng node khác nhau; một node ít Pod nhưng nhận nhiều traffic có thể làm Pod local quá tải.
- TCP keep-alive, session affinity và backend response time cũng ảnh hưởng phân phối.

Nếu yêu cầu định tuyến tối ưu theo topology, phải đánh giá **LB policy, trafficDistribution (nếu dùng), proxy/CNI behavior, ứng dụng và metrics thực**, không suy đoán từ một giá trị externalTrafficPolicy.

## 12. An toàn khi sử dụng NodePort

NodePort mở thêm **bề mặt truy cập mạng tới node** trên các địa chỉ mà dataplane cho phép. Rủi ro có thể tăng nếu nodes có public IP hoặc security group mở cổng rộng.

Nên áp dụng:

- **Không thử trên production hoặc cluster public** chỉ để thực hành. Dùng mạng lab/private và namespace riêng.
- Kiểm soát **security groups, NACLs, host firewalls, network routes**; chỉ cho dải client cần thiết.
- Dùng **TLS** và **authentication/authorization** ở ứng dụng hoặc tầng proxy, không dựa vào Service type.
- Cấu hình **NetworkPolicy** khi CNI hỗ trợ; kiểm chứng cách NAT ảnh hưởng source CIDR matching và ingress policy.
- Dùng **RBAC** tối thiểu cho quyền tạo/sửa Service/Deployment và quyền đọc cluster-scoped Node.
- Không cấu hình Service selector quá rộng khiến NodePort lộ backend không mong muốn.
- Giám sát **NodePort được cấp, số endpoints Ready, error rates, TCP resets/timeouts** và thay đổi của nodes.
- Nếu chỉ cần truy cập debugging tạm thời, cân nhắc **kubectl port-forward** qua quyền API được kiểm soát; đừng mở NodePort ra ngoài vì tiện.
- Đảm bảo xóa Service NodePort sau lab để giải phóng cổng và bề mặt truy cập.

**NetworkPolicy không phải một tường lửa thay thế cho security group/node firewall.** Hiệu lực và địa chỉ nguồn được áp dụng phụ thuộc dataplane, CNI và NAT; cần thử từ đúng phía mạng thực tế.

## 13. Các tầng cần xác minh trước khi chẩn đoán

Thay vì kết luận “NodePort lỗi” sau một lần curl thất bại, hãy đi từ trong ra ngoài:

~~~mermaid
flowchart TD
    A["Ứng dụng chạy và listen targetPort?"] --> B{"Pod Ready?"}
    B -->|Không| X["Xem logs, probes, resource, startup"]
    B -->|Có| C{"Service selector và EndpointSlice đúng?"}
    C -->|Không| Y["Sửa labels/selector/targetPort"]
    C -->|Có| D{"ClusterIP/DNS nội bộ gọi được?"}
    D -->|Không| Z["Kiểm tra Cluster DNS, CNI, dataplane, policies"]
    D -->|Có| E{"NodeIP:NodePort gọi được từ mạng phù hợp?"}
    E -->|Không| F["Kiểm tra routing, firewall, NodePort addresses, externalTrafficPolicy"]
    E -->|Có| G["Theo dõi latency, phân phối và source IP"]
~~~

Bằng cách này, lỗi ứng dụng/backend được tách khỏi lỗi routing tới node. Nếu ClusterIP nội bộ chạy tốt nhưng NodePort không kết nối được, phạm vi điều tra sẽ hẹp hơn nhiều.

## 14. Lab: Deployment HTTP và Service NodePort trong namespace riêng

Lab tạo **Deployment hai replicas** phục vụ HTTP 8080 và **Service type NodePort** ánh xạ **port 80 → targetPort 8080**. Kubernetes tự cấp **nodePort** để tránh chọn nhầm một cổng đã được sử dụng.

Ứng dụng trả JSON có **Pod name**, **Node name** và **remote_addr** mà container quan sát. Điều này giúp phân biệt node nhận kết nối và Pod backend thực tế; địa chỉ remote_addr chỉ là địa chỉ sau các bước NAT/proxy đã xảy ra.

**Điều kiện trước khi thử:**

- Dùng **cluster thử nghiệm/namespace lab được cấp**, không dùng production. Nếu nodes có public IP, cần xác nhận bảo vệ mạng vì NodePort có thể tạo đường truy cập từ ngoài.
- Có kubectl với context đúng, quyền tạo Namespace, Deployment và Service; quyền xem Pods/EndpointSlices trong namespace.
- Nodes Linux có thể kéo image **python:3.12-alpine**; không cần xây dựng image.
- Không cần Kubernetes cluster-admin, sửa kube-proxy, sửa Node labels/taints hoặc mở firewall toàn Internet.
- Truy cập NodePort từ máy của bạn chỉ khả thi khi địa chỉ node thực sự reachable và ACL cho phép. Nếu không, vẫn có thể hoàn thành phần ClusterIP/DNS, rồi ghi nhận phần NodePort chưa được xác minh từ mạng đó.

### 14.1. Bước 1 — Kiểm tra context và quyền

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl auth can-i create namespaces
kubectl create namespace nodeport-lab
kubectl auth can-i create deployments -n nodeport-lab
kubectl auth can-i create services -n nodeport-lab
kubectl auth can-i get endpointslices.discovery.k8s.io -n nodeport-lab
~~~

Nếu namespace **nodeport-lab** đã tồn tại, chỉ dùng khi được dành riêng cho lab và không có các tên object sắp tạo thuộc người khác. Nếu không có quyền tạo namespace, dùng namespace thử nghiệm được cấp và sửa toàn bộ **metadata.namespace** cùng các lệnh **-n**.

**Không mở security group hoặc firewall rộng ra 0.0.0.0/0 chỉ để chạy lab.** Nếu chưa có mạng client đáng tin cậy đi được tới node, bạn có thể kiểm tra Service nội bộ trước.

### 14.2. Bước 2 — Lưu file nodeport-demo.yaml

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: nodeport-web
  namespace: nodeport-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: nodeport-web
  template:
    metadata:
      labels:
        app.kubernetes.io/name: nodeport-web
    spec:
      nodeSelector:
        kubernetes.io/os: linux
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: web
          image: python:3.12-alpine
          command: ["python", "-u", "-c"]
          args:
            - |
              import json
              import os
              from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

              class Handler(BaseHTTPRequestHandler):
                  def do_GET(self):
                      if self.path == "/":
                          status = 200
                          payload = {
                              "pod": os.environ.get("POD_NAME"),
                              "node": os.environ.get("NODE_NAME"),
                              "remote_addr": self.client_address[0]
                          }
                          body = (json.dumps(payload) + "\n").encode()
                          content_type = "application/json"
                      elif self.path in ("/readyz", "/livez"):
                          status = 200
                          body = b"ok\n"
                          content_type = "text/plain"
                      else:
                          status = 404
                          body = b"not found\n"
                          content_type = "text/plain"
                      self.send_response(status)
                      self.send_header("Content-Type", content_type)
                      self.send_header("Content-Length", str(len(body)))
                      self.end_headers()
                      self.wfile.write(body)

              ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
          env:
            - name: PYTHONDONTWRITEBYTECODE
              value: "1"
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
            - name: NODE_NAME
              valueFrom:
                fieldRef:
                  fieldPath: spec.nodeName
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 3
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              memory: 128Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
---
apiVersion: v1
kind: Service
metadata:
  name: nodeport-web
  namespace: nodeport-lab
spec:
  type: NodePort
  externalTrafficPolicy: Cluster
  selector:
    app.kubernetes.io/name: nodeport-web
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
~~~

**Các chủ ý trong manifest:**

- **Deployment replicas: 2** duy trì hai Pod nhưng không bắt buộc chúng ở hai nodes; scheduler quyết định placement.
- **Service selector** khớp Pod label **app.kubernetes.io/name: nodeport-web**.
- HTTP server thực sự lắng nghe **0.0.0.0:8080** bên trong container, không chỉ khai báo containerPort.
- **targetPort: http** trỏ tới named container port 8080.
- **Service port: 80** dùng khi client gọi ClusterIP/tên DNS Service.
- **NodePort** được API server tự cấp vì không có field nodePort trong YAML.
- **externalTrafficPolicy: Cluster** cho phép NodePort nhận traffic trên node không có local backend nếu mạng/dataplane hoạt động.
- Pod không cần quyền Kubernetes API, không dùng root, host network/host path hay privileged và có requests/limits nhỏ.
- **/readyz** và **/livez** không gọi dependency bên ngoài, giúp lab tập trung vào Service routing.
- Ứng dụng **không cung cấp TLS/auth**, vì vậy chỉ dùng trên mạng thử nghiệm tin cậy.

### 14.3. Bước 3 — Dry-run và triển khai

~~~bash
kubectl apply --dry-run=server -f nodeport-demo.yaml
kubectl apply -f nodeport-demo.yaml
kubectl -n nodeport-lab rollout status \
  deployment/nodeport-web --timeout=180s
kubectl -n nodeport-lab get deployments,pods,services -o wide
~~~

**--dry-run=server** kiểm tra API validation/admission, không bảo đảm network routing hoặc backend sẽ chạy. Nếu rollout timeout, kiểm tra **describe pod**, events, image pull, node resources và readiness trước khi thử NodePort.

### 14.4. Bước 4 — Tìm NodePort thực tế

~~~bash
kubectl -n nodeport-lab get service nodeport-web
kubectl -n nodeport-lab get service nodeport-web -o yaml
kubectl -n nodeport-lab get service nodeport-web \
  -o jsonpath='{.spec.clusterIP}{"\n"}{.spec.ports[0].port}{"\n"}{.spec.ports[0].targetPort}{"\n"}{.spec.ports[0].nodePort}{"\n"}'
~~~

Ví dụ minh họa (giá trị cổng tùy cluster):

~~~text
ClusterIP: 10.96.123.45
Service port: 80
targetPort: http (named port, ánh xạ tới containerPort 8080)
NodePort: 31234
~~~

Đây **không phải output thực của bạn**. Hãy dùng giá trị từ API server, đặc biệt **nodePort** được cấp tự động.

Đọc thêm node IP và Pod placement:

~~~bash
kubectl get nodes -o wide
kubectl -n nodeport-lab get pods \
  -l 'app.kubernetes.io/name=nodeport-web' -o wide
~~~

Nếu Pod chỉ nằm trên worker-a mà client gọi NodePort trên worker-b, kết nối vẫn có thể thành công vì **externalTrafficPolicy: Cluster**, miễn worker-b còn đường mạng tới backend.

### 14.5. Bước 5 — Kiểm tra Service selector và EndpointSlice

~~~bash
kubectl -n nodeport-lab get pods \
  -l 'app.kubernetes.io/name=nodeport-web' --show-labels

kubectl -n nodeport-lab get endpointslices \
  -l 'kubernetes.io/service-name=nodeport-web'

kubectl -n nodeport-lab get endpointslices \
  -l 'kubernetes.io/service-name=nodeport-web' -o yaml
~~~

Kiểm tra:

- Endpoint addresses tương ứng Pod IPs.
- Port endpoint là 8080 (giá trị giải quyết từ named targetPort **http**).
- **conditions.ready** phản ánh readiness của Pod.
- **nodeName** cho biết endpoint nằm trên node nào, giúp giải thích externalTrafficPolicy Local nếu thử bước tùy chọn.

Nếu không có Ready endpoints, **đừng kiểm tra firewall trước**: đọc deployment/pod readiness và selector, rồi thử lại.

### 14.6. Bước 6 — Kiểm tra DNS và Service nội bộ bằng Pod client riêng

Tạo một Pod client ngắn hạn để kiểm tra đường ClusterIP/DNS, không phụ thuộc routing tới địa chỉ Node:

~~~bash
kubectl -n nodeport-lab run dns-check \
  --image=busybox:1.36 --restart=Never \
  --command -- /bin/sh -c \
  'nslookup nodeport-web.nodeport-lab.svc.cluster.local && wget -qO- http://nodeport-web.nodeport-lab.svc.cluster.local/'

kubectl -n nodeport-lab wait \
  --for=jsonpath='{.status.phase}'=Succeeded \
  pod/dns-check --timeout=120s

kubectl -n nodeport-lab logs pod/dns-check
~~~

Kỳ vọng **nslookup** phân giải Service và HTTP request trả JSON chứa tên Pod/backend.

Nếu DNS name của cluster không dùng **cluster.local**, lệnh với tên cố định có thể không phân giải. Kiểm tra cluster DNS domain thực hoặc dùng tên ngắn **nodeport-web.nodeport-lab.svc** từ Pod trong cluster.

Nếu image pull hoặc CNI không hoạt động, Pod client có thể chưa khởi động; kiểm tra:

~~~bash
kubectl -n nodeport-lab describe pod dns-check
kubectl -n nodeport-lab get events --sort-by=.metadata.creationTimestamp
~~~

Dọn Pod client sau khi lấy logs:

~~~bash
kubectl -n nodeport-lab delete pod dns-check --ignore-not-found
~~~

**Phép thử này kiểm chứng DNS/ClusterIP và backend**, chưa chứng minh kết nối NodePort từ mạng client bên ngoài.

### 14.7. Bước 7 — Kiểm tra NodePort từ một client được phép

Từ một máy trong **mạng quản trị/lab có route tới node** và được firewall cho phép, dùng địa chỉ node thực và cổng đã đọc ở bước 4:

~~~bash
curl -v --connect-timeout 5 --max-time 10 \
  "http://REACHABLE_NODE_IP:ALLOCATED_NODE_PORT/"
~~~

**REACHABLE_NODE_IP** và **ALLOCATED_NODE_PORT** là placeholder, phải thay bằng địa chỉ và số cổng thực. Không sao chép nguyên văn và kỳ vọng DNS tự phân giải placeholder này.

Khi thành công, API trả JSON tương tự:

~~~json
{
  "pod": "nodeport-web-7f8c-example",
  "node": "worker-c",
  "remote_addr": "10.10.1.21"
}
~~~

Các giá trị là **minh họa**. **node** trong JSON là node của backend Pod, có thể khác node mà curl kết nối. **remote_addr** là địa chỉ nhìn thấy sau proxy/NAT, không nhất thiết là IP máy client.

Nếu bạn có quyền mạng tới nhiều worker nodes, có thể thử **cùng nodePort** trên một node có Pod local và node không có Pod local. Với **Cluster**, cả hai có thể thành công nếu proxy/data plane hoạt động và node reachable.

Không mở cổng public chỉ vì một request thất bại. Nếu Node IP không reachable trên kind/minikube/VPC, ghi rõ **giới hạn môi trường lab** và hoàn tất các phép thử nội bộ trước.

### 14.8. Bước 8 — Tùy chọn: quan sát externalTrafficPolicy Local

Chỉ thử nếu cluster lab có nhiều nodes và bạn **biết node nào có/không có Ready Pod local**. Trên môi trường dùng chung hoặc public, nên bỏ qua thay đổi gây tác động tới NodePort.

Chuyển policy của **Service lab**:

~~~bash
kubectl -n nodeport-lab patch service nodeport-web \
  --type=merge \
  -p '{"spec":{"externalTrafficPolicy":"Local"}}'

kubectl -n nodeport-lab get service nodeport-web \
  -o jsonpath='{.spec.externalTrafficPolicy}{"\n"}'
~~~

Dùng cùng NodePort và thử:

- **Node có Ready Pod local:** request có thể thành công.
- **Node không có Ready Pod local:** request thông thường không được forward sang Pod ở node khác; có thể thất bại.
- **Node có Pod không Ready:** không coi Pod đó là backend phục vụ traffic thông thường.

Đừng chỉ dựa vào một lỗi timeout để kết luận chắc chắn do Local; đối chiếu EndpointSlice nodeName/ready, node address và firewall.

Sau khi quan sát, **khôi phục policy Cluster** trong Service lab:

~~~bash
kubectl -n nodeport-lab patch service nodeport-web \
  --type=merge \
  -p '{"spec":{"externalTrafficPolicy":"Cluster"}}'
~~~

Nếu dùng GitOps/Helm cho một môi trường thật, cập nhật **nguồn desired state** thay vì chỉ patch tay. Lab này dùng patch ngắn hạn chỉ trong namespace đã được kiểm soát.

### 14.9. Bước 9 — Dọn tài nguyên và đóng cổng

~~~bash
kubectl -n nodeport-lab delete service nodeport-web --ignore-not-found
kubectl -n nodeport-lab delete deployment nodeport-web --ignore-not-found
kubectl -n nodeport-lab delete pod dns-check --ignore-not-found
~~~

**Xóa Service trước** để dỡ đường NodePort. Chỉ xóa namespace nodeport-lab nếu do bạn tạo riêng và xác nhận không có tài nguyên của người khác.

Sau cleanup, kiểm tra:

~~~bash
kubectl -n nodeport-lab get services,deployments,pods
~~~

Đừng xem việc xóa Service thành công là bằng chứng firewall/ACL bên ngoài đã được đóng nếu trước đó bạn đã mở rule thủ công. Phải dọn các thay đổi mạng đó qua quy trình riêng.

## 15. Hướng dẫn vận hành khi mở NodePort cho một ứng dụng thật

### 15.1. Kiểm soát node lifecycle

Node có thể bị thay thế khi cluster autoscaler scale-down, node drain hoặc sự cố hạ tầng. Nếu client ghi cố định NodeIP trong cấu hình, việc node mất có thể khiến request thất bại dù Deployment còn replicas trên node khác.

Một kiến trúc NodePort production thường cần **LB/reverse proxy/VIP bên ngoài** quản lý địa chỉ node, kiểm tra health và tự loại node không reachable. Khi dùng **externalTrafficPolicy: Local**, health check còn phải phản ánh **endpoint local Ready** để tránh gửi traffic vào node không có backend local.

### 15.2. Capacity và topology spread

Deployment có nhiều replicas nhưng toàn bộ Pod nằm trên cùng node vẫn có thể là single point of failure. Cân nhắc **topologySpreadConstraints** hoặc Pod anti-affinity để rải Pod theo node/zone, cùng requests/limits và capacity ở từng zone.

Với Local, phân tán backend còn ảnh hưởng **những node nào có thể nhận NodePort traffic**. Với Cluster, NodePort có thể nhận ở node không có local Pod, nhưng data path có thể cross-node và thêm chi phí mạng.

Nếu yêu cầu chịu lỗi theo availability zone, Deployment có thể dùng **topologySpreadConstraints** với **topologyKey: topology.kubernetes.io/zone** và labelSelector khớp Pod template. Ví dụ rải Pod theo zone không làm NodePort tự có public IP hoặc DNS công khai; nó chỉ tác động vị trí backend. Với **externalTrafficPolicy: Local**, phải kiểm tra external LB thực sự gửi traffic tới những node đang có **Ready endpoint local**, kể cả khi các Pod đã được trải tốt trên nhiều zone.

### 15.3. Readiness và graceful shutdown

Khi Pod bị thay trong RollingUpdate:

1. Pod mới cần khởi động, vượt qua startup/readiness checks.
2. EndpointSlice được cập nhật về các backend sẵn sàng.
3. Pod cũ bước vào quá trình terminating, ứng dụng phải xử lý SIGTERM/drain phù hợp.
4. Traffic từ client hoặc LB cần được chuyển đi đúng lúc, tránh request vào backend đã dừng.
5. Kết nối TCP đã mở có thể vẫn chịu tác động khi backend bị thay, tùy proxy và timeout.

**NodePort không thay ứng dụng xử lý graceful shutdown**. Một request dài hoặc websocket giữ kết nối cần có chiến lược retry/drain ở client, proxy và server.

### 15.4. Quan sát ở nhiều tầng

Theo dõi:

- Số **Ready endpoints** của Service và vị trí node của từng endpoint.
- Deployment **readyReplicas/availableReplicas**, Pod restarts và reasons.
- Request rate, HTTP 4xx/5xx, latency và timeout ở backend.
- TCP connect errors/resets, connection tracking/NAT pressure nếu dataplane hỗ trợ metrics.
- Số lượng request tới mỗi node/LB target và mỗi Pod.
- Client source IP observed so với IP tại edge LB để phát hiện NAT/proxy behavior.
- Firewall/security group changes, Node events và trạng thái CNI/kube-proxy hoặc dataplane thay thế.

Không suy luận toàn bộ vấn đề từ một lệnh curl hoặc một Pod log. **Đường NodePort qua node** và **đường ClusterIP trong cluster** có thể có các điểm lỗi khác nhau.

## 16. Chẩn đoán Service NodePort từ trong ra ngoài

Khi một NodePort không hoạt động, cách làm hiệu quả là **xác định phép thử gần backend nhất đang thành công**, rồi mở rộng từng tầng. Điều này tránh việc thay firewall dù lỗi thật là Service selector không có endpoint.

### 16.1. Kiểm tra Deployment, Pod và ứng dụng

~~~bash
kubectl -n production get deployments,pods -o wide
kubectl -n production describe deployment <deployment-name>
kubectl -n production describe pod <pod-name>
kubectl -n production logs <pod-name> -c <container-name>
kubectl -n production get events --sort-by=.metadata.creationTimestamp
~~~

Xác minh:

- Container Running và **Pod Ready**? Nếu không, xem reason/liveness/readiness.
- Ứng dụng đã **bind đúng địa chỉ và cổng** chưa? Một server chỉ listen **127.0.0.1:8080** trong container có thể không nhận request tới PodIP:8080.
- Pod có bị **OOMKilled**, restart liên tục, image pull lỗi hoặc đang Pending?
- ReadinessProbe có dùng cổng/đường dẫn đúng? Một Pod Ready=false sẽ không là backend phục vụ traffic bình thường.

### 16.2. Kiểm tra cấu hình Service và endpoints

~~~bash
kubectl -n production get service <service-name> -o yaml
kubectl -n production get pods --show-labels -o wide
kubectl -n production get endpointslices \
  -l 'kubernetes.io/service-name=<service-name>' -o yaml
~~~

So trực tiếp:

- **spec.type** thực sự là **NodePort**?
- **spec.ports[].port** là Service port nào?
- **spec.ports[].nodePort** là số cổng thực được cấp?
- **spec.ports[].targetPort** trỏ đúng named port/port number ứng dụng không?
- **spec.selector** có khớp labels của Pod trong namespace không?
- EndpointSlice có addresses và **conditions.ready** hợp lệ không?
- **externalTrafficPolicy** hiện là Cluster hay Local?

**Service không có Ready endpoint** là một vấn đề khác với **node không reachable**. Đừng sửa DNS public trước khi xác minh endpoints.

### 16.3. Kiểm tra DNS/ClusterIP từ Pod client

Một phép thử từ Pod client trong namespace giúp tách đường nội bộ:

~~~text
Pod client -> Service DNS/ClusterIP:port -> Ready PodIP:targetPort
~~~

Nếu đường này thất bại, xem CoreDNS, Service dataplane, NetworkPolicy, ứng dụng/backend và Pod network. Nếu đường này chạy nhưng NodePort từ mạng ngoài không chạy, tập trung vào node route, địa chỉ node, firewall, NodePort address filtering và externalTrafficPolicy.

**kubectl port-forward** có thể hữu ích để xác định backend app hoạt động, nhưng nó đi qua một đường khác; nó không chứng minh NodePort đã được mở/route trên node.

### 16.4. Kiểm tra node IP và port đang dùng

~~~bash
kubectl get nodes -o wide
kubectl -n production get service <service-name> \
  -o jsonpath='{.spec.ports[0].nodePort}{"\n"}'
kubectl -n production get service <service-name> \
  -o jsonpath='{.spec.externalTrafficPolicy}{"\n"}'
~~~

Từ mạng được phép, thử kết nối tới **đúng Node IP reachable** và **đúng NodePort**. Một node có ExternalIP nhưng firewall chỉ cho phép các port khác vẫn có thể không truy cập được.

Nếu Service có nhiều ports, **spec.ports[0]** có thể không phải cổng bạn muốn. Hãy đọc cả Service YAML, tên cổng và protocol trước khi lấy bằng chỉ số.

### 16.5. Kiểm tra Cluster hoặc Local đúng bối cảnh

Với **Cluster**:

- Node không có Pod local vẫn có thể truy cập.
- Nếu chỉ một node thất bại, nghi vấn có thể là node IP, firewall, node dataplane hoặc đường mạng trên node ấy.
- Nếu tất cả nodes thất bại nhưng ClusterIP nội bộ chạy, xem routing/ACL/NodePort support cấp cụm.

Với **Local**:

- Chỉ thử node có **local Ready endpoint** khi mong kết nối thành công.
- Node không có Pod local thất bại có thể là **hành vi đúng chính sách**.
- Nếu external LB gửi traffic tới mọi node bất kể local endpoints, cần sửa LB target health/selection, không chỉ tăng replicas.

### 16.6. Phân biệt timeout, refusal và lỗi HTTP

| Kết quả ở client | Gợi ý điều tra | Không thể kết luận ngay |
| --- | --- | --- |
| **Connection timeout** | Routing/firewall, drop ở dataplane, không có backend theo policy | Chắc chắn lỗi Pod hoặc chắc chắn lỗi firewall |
| **Connection refused/reset** | Không có listener/route/backend, dataplane hoặc ứng dụng đóng kết nối | Cổng NodePort chưa được cấp |
| **HTTP 200 nhưng nội dung sai** | Có thể tới nhầm Service/backend hoặc app trả sai | Networking chắc chắn hỏng |
| **HTTP 404** | App/proxy trả 404 vì path/host sai | NodePort không hoạt động |
| **HTTP 502/503 từ proxy phía trước** | Proxy/LB có thể không tới được upstream hoặc backend lỗi | Lỗi trực tiếp do kube-proxy |
| **Pod Ready nhưng NodePort lỗi** | Điểm vào ngoài, ACL, node route, policy Local, NAT | Readiness probe đảm bảo external access |
| **Lúc được lúc không** | Một số nodes không reachable, Local endpoints biến động, connection timeouts | Chỉ cần tăng CPU limit |
| **Source IP trong app khác client** | NAT, upstream proxy, externalTrafficPolicy, CNI | Kubernetes nhất định đã làm SNAT |

**HTTP response có status rõ** cho thấy yêu cầu đã tới một endpoint ứng dụng/proxy nào đó; phải xác định đúng hop và host/path trước khi quy nguyên nhân cho NodePort.

## 17. Những tình huống nâng cao

### 17.1. Service sessionAffinity: ClientIP

Service có thể khai báo:

~~~yaml
spec:
  sessionAffinity: ClientIP
~~~

Khi được hỗ trợ bởi dataplane, điều này có thể tăng khả năng các kết nối từ cùng một client IP được gắn với backend nhất định trong thời gian affinity. Nhưng:

- Nếu nhiều clients đi qua một NAT, chúng có thể chia sẻ IP nguồn.
- Nếu client IP bị SNAT ở phía NodePort hoặc upstream, affinity có thể dựa trên IP không phải người dùng cuối.
- Affinity không bảo đảm backend không bao giờ đổi khi Pod bị xóa hoặc không Ready.
- Nó không thay thế session store/chia sẻ trạng thái của ứng dụng.

Đừng dùng sessionAffinity như giải pháp thay cho authentication hoặc persistence của phiên người dùng.

### 17.2. Dual-stack IPv4/IPv6

Một Service có thể được cấu hình IPv4/IPv6 theo chính sách dual-stack của cluster. Khả năng truy cập NodePort qua một địa chỉ IPv6 phụ thuộc:

- Node có địa chỉ IPv6 và đường mạng IPv6 phù hợp.
- Service IP family/IP family policy hỗ trợ.
- Dataplane NodePort xử lý address family đó.
- Firewall, upstream NAT/LB và ứng dụng xử lý giao thức tương ứng.

Không suy rằng curl NodePort qua IPv4 thành công có nghĩa kết nối IPv6 cũng thành công. DNS nội bộ của Service có thể trả các record tương ứng IP families của ClusterIP, nhưng đó là chuyện khác với Node IP được public qua DNS.

### 17.3. UDP và SCTP

NodePort không chỉ có thể dùng TCP. Tuy nhiên:

- UDP không có quá trình TCP connect/HTTP response nên cần client kiểm thử giao thức đúng.
- Firewall/NACL thường có rule tách theo protocol.
- Application-level timeouts và packet loss gây trải nghiệm khác TCP.
- SCTP cần hỗ trợ phù hợp của cluster, OS, CNI/dataplane và phiên bản Kubernetes.

Không dùng **curl HTTP/TCP** để xác nhận Service đã khai báo **protocol: UDP** rồi báo lỗi Service.

### 17.4. Service có nhiều ports

Với nhiều service ports, dùng **name** khác nhau và đảm bảo từng port ánh xạ tới targetPort/NodePort/protocol đúng. Khi đọc API:

~~~bash
kubectl -n production get service <service-name> -o yaml
~~~

Đừng chỉ đọc **spec.ports[0]** nếu Service có http, metrics và gRPC ports. Mỗi đường đi có thể dùng port và protocol khác nhau, và nên đánh giá **có thật cần lộ metrics/admin port qua NodePort không**.

### 17.5. Những NodePort được hỗ trợ bởi dataplane khác kube-proxy

Khi cluster dùng eBPF service load balancing hoặc một cơ chế proxy khác, sơ đồ logic **Node IP:NodePort → Pod backend** vẫn là điểm xuất phát, nhưng các chi tiết như:

- Rule iptables có hay không.
- Cách chọn endpoint và session affinity.
- SNAT/client source IP.
- Giới hạn node addresses.
- NetworkPolicy enforcement.
- Metrics cần xem ở thành phần nào.

có thể khác nhau. **Không thay iptables hoặc cài kube-proxy lại khi chưa xác nhận cluster đang dùng dataplane nào**. Với lỗi nâng cao, dùng tài liệu và quy trình quan sát của CNI/platform cụ thể.

### 17.6. Service không có selector

Kubernetes có thể cấu hình Service không có selector và quản lý EndpointSlices theo cách thủ công, thường dành cho tích hợp đặc biệt. Khi đó, việc Service không chọn Pod theo labels là **có chủ đích**, nhưng EndpointSlice đúng, ownership và bảo mật trở thành trách nhiệm của người vận hành. Bài lab dùng **selector-based Service** để dễ quan sát và tránh cấu hình endpoints thủ công không cần thiết.

## 18. Bảng sự cố NodePort thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Service có NodePort nhưng không có backend | Selector sai hoặc Pod chưa Ready | Labels, readiness, EndpointSlice |
| Client gọi NodeIP:80 không được | Nhầm Service port 80 với nodePort | Đọc spec.ports[].nodePort |
| Từ trong cluster gọi Service DNS thành công, từ laptop lỗi | Không route tới Node IP/ACL/firewall | Node IP, VPC/VPN, security group, nodePortAddresses |
| Node có Pod chạy được, node khác không | externalTrafficPolicy Local hoặc lỗi mạng node kia | EndpointSlice nodeName, policy và Node reachability |
| Mọi node đều timeout từ Internet | Nodes private hoặc chặn public traffic | Kiến trúc IP/NAT/LB, firewall |
| NodePort có trên Service nhưng ss không thấy LISTEN | Dataplane dùng rules/eBPF thay vì userspace listener | Xác nhận Service proxy implementation |
| Pod Running nhưng EndpointSlice không Ready | ReadinessProbe không đạt | Pod conditions, logs, probe endpoint |
| Service targetPort là http nhưng Pod không có named port | Không giải quyết được target đúng | Pod ports và Service targetPort |
| Truy cập TCP được nhưng HTTP 404 | Đường dẫn/Host header hoặc app routing | Response headers, app/proxy logs |
| HTTP requests không chia đều qua các Pod | Connection reuse, session affinity hoặc routing policy | Requests/connections và backend metrics |
| Cần client IP nhưng app thấy node IP | SNAT/NAT ở Service hoặc upstream | externalTrafficPolicy, packet path, proxy config |
| externalTrafficPolicy Local làm client timeout sau rollout | Local Ready endpoint đã chuyển sang node khác | Pod placement, health check upstream |
| Ingress hoạt động nhưng NodePort trực tiếp lỗi | Ingress sử dụng một đường truy cập khác hoặc LB port mapping | Tách đường Ingress và NodePort |
| Port-forward thành công nhưng NodePort không được | Port-forward bypass Node IP/port path | Test NodeIP:nodePort từ mạng phù hợp |
| NodePort cấp phát bị từ chối | Cổng ngoài range/đã bị giữ hoặc policy API | API error, dải nodePort được cấu hình |
| Service bị xóa/tạo lại và cổng đổi | NodePort tự cấp phát lại | Cập nhật firewall/client/LB hoặc quản lý cổng |
| Pod mới được tạo nhưng traffic lỗi ngắn hạn | Readiness/termination/drain chưa phối hợp | EndpointSlice, probes, rollout, logs |
| ClusterIP thành công, NodePort UDP thất bại | Firewall UDP/protocol dataplane không phù hợp | Service protocol, network ACL, CNI |
| NetworkPolicy được tạo nhưng traffic vẫn vào | CNI không thực thi policy hoặc NAT thay source IP | CNI support, policy selection và packet path |
| DNS Service không phân giải được từ mạng ngoài | Cluster DNS là namespace DNS nội bộ | Dùng DNS ngoài/LB entrypoint nếu cần |
| NodePort bị quét hoặc tấn công | Port được mở trên node có public path | Thu hẹp network, auth/TLS, security monitoring |

## 19. Checklist triển khai NodePort an toàn

Trước khi phát hành một Service NodePort:

1. **Mục đích:** Có thật cần NodePort không, hay ClusterIP/Ingress/Gateway/LoadBalancer phù hợp hơn?
2. **Phạm vi:** Node IP nào reachable từ client? Là private/VPN hay public?
3. **Dải cổng:** Đã xác minh **nodePort** được cấp hoặc cổng thủ công nằm trong range hợp lệ chưa?
4. **Ánh xạ:** Đã kiểm tra **port**, **targetPort**, **nodePort**, tên cổng và protocol?
5. **Backend:** Service selector có khớp Pod labels? EndpointSlice có Ready endpoints?
6. **Readiness:** Pod có trả Ready đúng lúc ứng dụng thực sự phục vụ được request?
7. **Placement:** Với Local, những nodes nhận traffic có local Ready endpoints không?
8. **Chính sách:** Cluster hay Local phù hợp yêu cầu source IP, cross-node hop và LB health?
9. **Firewall:** Chỉ mở NodePort cho mạng/nguồn thực sự cần, không mặc định toàn Internet?
10. **NetworkPolicy:** CNI có thực thi, và source IP qua NAT có làm policy khác dự kiến?
11. **TLS và auth:** Ai terminate TLS, ai xác thực và phân quyền client?
12. **Node lifecycle:** Client/LB có cơ chế bỏ node bị lỗi hoặc được thay không?
13. **Ingress/LB:** Nếu có upstream LB, health checks, timeouts và drain đã phù hợp chưa?
14. **Capacity:** Pod resources và phân bố qua nodes/zones có tránh single point of failure không?
15. **Rolling update:** Đã kiểm tra readiness, EndpointSlice và graceful shutdown khi thay Pod chưa?
16. **Monitoring:** Có metrics/logs cho NodePort traffic, backend Ready, error rate, timeout và node reachability?
17. **GitOps:** Thay đổi Service/port được quản lý trong nguồn desired state và có kế hoạch rollback?
18. **RBAC:** Người tạo Service/đọc Nodes có quyền tối thiểu?
19. **Thử nghiệm:** Đã tách phép thử Pod → ClusterIP/DNS → NodePort từ client thật?
20. **Cleanup:** Có đóng NodePort và firewall rules tạm sau khi lab/đợt thử hoàn tất?

## 20. Những hiểu lầm phổ biến

| Hiểu lầm | Cách hiểu đúng |
| --- | --- |
| “NodePort là một public IP” | Nó là port truy cập qua Node IP có thể route được, không tự cấp IP công khai |
| “NodePort dùng port=80 nên gọi NodeIP:80” | Phải gọi **NodeIP:nodePort**, thường là cổng khác 80 |
| “targetPort là cổng mở trên node” | targetPort là cổng Pod backend |
| “containerPort mở cổng firewall” | containerPort là khai báo container; app phải listen thực tế |
| “NodePort giống hostPort” | NodePort thuộc Service/dataplane, có thể route nhiều endpoints |
| “Node nào không chạy Pod thì không dùng được NodePort” | Với Cluster có thể forward tới backend trên node khác |
| “externalTrafficPolicy Local vẫn forward cross-node khi không có Pod” | Local chỉ chọn backend local cho external traffic |
| “externalTrafficPolicy Cluster luôn giữ client IP” | NAT/SNAT có thể thay IP nhìn thấy ở Pod |
| “Local luôn đảm bảo IP người dùng thật” | Upstream proxy/NAT vẫn có thể đã thay nguồn |
| “Load balancer tự có health check cho NodePort thuần” | Cần cấu hình health check/upstream; healthCheckNodePort liên quan LB phù hợp |
| “DNS nội bộ NodePort trả về Node IP” | DNS Service thông thường trả về ClusterIP |
| “NodePort tự tạo domain DNS public” | DNS public là hệ thống khác |
| “Có nodePort nghĩa firewall đã mở” | ACL/routing/firewall có thể vẫn chặn |
| “Không thấy port LISTEN trong ss nghĩa NodePort hỏng” | Service proxy có thể dùng packet rewriting/eBPF |
| “Pod Running nghĩa NodePort có endpoint Ready” | Readiness và EndpointSlice cần được kiểm tra |
| “Port-forward thành công chứng minh NodePort truy cập từ ngoài” | Port-forward là một đường khác |
| “NodePort tự cấp TLS/auth” | TLS và auth do ứng dụng/proxy/controller cung cấp |
| “Service load balance chính xác từng HTTP request” | Connection reuse và dataplane có thể tạo phân bố không đều |
| “Tất cả Node IP đều reachable từ Internet” | InternalIP thường không có public route |
| “NetworkPolicy luôn chặn đủ mọi đường tới NodePort” | Phụ thuộc CNI, NAT và chính sách hạ tầng |
| “Service type NodePort là yêu cầu bắt buộc cho mọi Ingress” | Tùy Ingress/Gateway controller và kiến trúc entrypoint |

## 21. Câu hỏi tự kiểm tra

1. Service **NodePort** bổ sung khả năng nào so với **ClusterIP**?
2. Trong manifest **port: 80, targetPort: 8080, nodePort: 31234**, client trong cluster và client qua node dùng những cổng nào?
3. **containerPort** khác **targetPort** và **hostPort** như thế nào?
4. NodePort có tự làm Node InternalIP trở thành public IP hay không? Vì sao?
5. Vì sao một node không có Pod backend vẫn có thể nhận traffic NodePort khi dùng **externalTrafficPolicy: Cluster**?
6. Khi **externalTrafficPolicy: Local**, điều gì xảy ra nếu client gọi một node không có local Ready endpoint?
7. Vì sao Local có thể giúp giữ source IP nhưng không bảo đảm ứng dụng thấy IP client gốc khi có upstream proxy/NAT?
8. **Service selector** và **EndpointSlice** ảnh hưởng đường NodePort ra sao?
9. Pod đang Running nhưng readinessProbe thất bại có chắc được dùng làm endpoint phục vụ traffic không?
10. NodePort được cấp tự động nằm trong dải nào theo cấu hình thông dụng và lấy cổng thật bằng lệnh nào?
11. Tại sao lỗi không thấy LISTEN trên nodePort qua công cụ xem socket không phải bằng chứng chắc chắn NodePort hỏng?
12. **nodePortAddresses** có thể ảnh hưởng những địa chỉ node nào xử lý NodePort như thế nào?
13. Vì sao **kubectl port-forward** thành công chưa chứng minh NodePort từ ngoài cluster hoạt động?
14. DNS tên **api.demo.svc.cluster.local** của NodePort thông thường trỏ tới loại IP nào?
15. Khi NodePort chạy trên kind nhưng laptop không tới NodeIP, cần kiểm tra kiến trúc mạng nào?
16. Vì sao phải phân biệt lỗi **HTTP 404** với **connection timeout** trong quá trình chẩn đoán?
17. Một Service NodePort có hai ports TCP và UDP; vì sao curl TCP không kiểm thử được luồng UDP?
18. Khi Deployment rollout làm Pod backend chuyển node, chính sách **Cluster/Local** tạo khác biệt gì?
19. Nếu client cấu hình cố định NodeIP của một node rồi node đó bị xóa, Service có tự đổi NodeIP ở phía client không?
20. Khi cần TLS, auth, host-based routing và public DNS, vì sao chỉ NodePort thường chưa đủ?
21. NetworkPolicy có thể ảnh hưởng traffic NodePort ở mức nào, và vì sao NAT/CNI cần được xét?
22. Trong lab, cách kiểm tra khác nhau giữa DNS/ClusterIP và NodePort là gì?
23. Nếu EndpointSlice không có Ready endpoints, tại sao mở thêm cổng firewall không giải quyết được vấn đề?
24. Với Local phía sau một external LB, cần chú ý health checking những node nào?
25. Trong production, vì sao phải gắn NodePort với readiness, topology spread, node lifecycle và monitoring?

**Ghi nhớ:** **NodePort cho phép truy cập Service qua Node IP:nodePort trong phạm vi mạng thực sự cho phép**, đồng thời vẫn giữ đường ClusterIP/DNS nội bộ của Service. **port** là cổng Service, **targetPort** là cổng backend, **nodePort** là cổng ở điểm vào node. **externalTrafficPolicy: Cluster** có thể chuyển tiếp sang Pod trên node khác, còn **Local** chỉ dùng endpoints local cho external traffic và có những hệ quả về source IP/health checking. Hãy luôn kiểm tra **route, firewall, Service selector, EndpointSlice, readiness, CNI/dataplane và bảo mật**, thay vì suy rằng tạo Service NodePort đồng nghĩa dịch vụ đã an toàn và truy cập được từ Internet.
