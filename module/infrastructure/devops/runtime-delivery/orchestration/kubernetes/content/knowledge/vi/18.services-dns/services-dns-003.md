# Port, targetPort và nodePort trong định tuyến tới ứng dụng

Một backend lắng nghe HTTP trên cổng **80** bên trong container, nhưng đội vận hành muốn các ứng dụng trong cluster gọi nó qua `http://web:8080`. Đồng thời, một công cụ kiểm thử bên ngoài cluster cần truy cập backend qua cổng **31xxx** của node. Kubernetes giải quyết ba yêu cầu này qua ba trường cùng nằm trong `Service.spec.ports[]`: **`port`**, **`targetPort`** và **`nodePort`**.

Các số cổng trông rất giống nhau nhưng có ý nghĩa hoàn toàn khác. Nhầm `port` với `targetPort` khiến DNS vẫn phân giải được Service nhưng request không tới đúng process. Nhầm `nodePort` với `containerPort` có thể mở một cổng trên mọi node mà người vận hành không chủ ý. Và việc Service tồn tại trong Kubernetes API **không bảo đảm có backend Pod đang sẵn sàng**.

Bài học thuộc chương **Service và DNS**, trong module Kubernetes về điều phối Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC, autoscaling, triển khai, giám sát và khắc phục sự cố theo nguyên tắc **trạng thái mong muốn**. Ta tập trung vào đường định tuyến của packet, không chỉ học thuộc ba tên field.

**Sau bài học, bạn có thể:**

- Phân biệt `Service.port`, `Service.targetPort`, `Service.nodePort` với `containerPort` và `hostPort`.
- Vẽ được đường đi **Pod client → ClusterIP:port → PodIP:targetPort**, cũng như **client ngoài → NodeIP:nodePort → PodIP:targetPort**.
- Giải thích khác biệt giữa `ClusterIP`, `NodePort` và `LoadBalancer`; hiểu mối quan hệ với Ingress/Gateway API.
- Sử dụng `targetPort` dạng số hoặc **tên cổng** trong PodSpec, kể cả khi nhiều phiên bản Pod mở những cổng số khác nhau.
- Hiểu Service selector, EndpointSlice, readiness và vai trò của Service dataplane như kube-proxy hoặc triển khai khác.
- Phân biệt DNS trả **địa chỉ Service** với quá trình chuyển packet đến **port ứng dụng**.
- Phân tích `externalTrafficPolicy: Cluster/Local`, phạm vi phơi lộ NodePort và rủi ro bảo mật.
- Thực hành trên namespace thử nghiệm, quan sát ClusterIP, Pod IP, EndpointSlice, kiểm tra cổng đúng/sai và tùy chọn thử NodePort an toàn.

> **Quy tắc ngắn:** `port` là cổng mà client dùng khi gọi **Service**; `targetPort` là cổng đích mà **backend Pod** phải thực sự lắng nghe; `nodePort` là cổng mở ở **địa chỉ node** cho Service kiểu NodePort hoặc LoadBalancer có cấp NodePort. Các field này không phải ba cổng tuần tự trong một container.

## 1. Một sơ đồ để ghi nhớ ba cổng

Giả sử:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: demo
spec:
  type: NodePort
  selector:
    app: web
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: 80
      nodePort: 31080
~~~

Đường gọi trong cluster và từ ngoài cluster:

~~~mermaid
flowchart LR
    INSIDE["Pod client bên trong cluster"] -->|"ServiceIP:8080"| VIP["Service web ClusterIP"]
    OUTSIDE["Client có đường mạng tới node"] -->|"NodeIP:31080"| NP["NodePort listener/dataplane"]
    NP --> VIP
    VIP --> RULE["Service dataplane chọn backend"]
    RULE -->|"PodIP_A:80"| P1["Pod web-a: ứng dụng listen 80"]
    RULE -->|"PodIP_B:80"| P2["Pod web-b: ứng dụng listen 80"]
~~~

Đây là **sơ đồ logic**. Dataplane thật có thể dùng iptables, IPVS, nftables, eBPF, xử lý trực tiếp hoặc một tổ hợp khác; packet không nhất thiết “đi xuyên” mọi hình chữ nhật như các hop vật lý riêng biệt. Với một Service NodePort thông thường, đường vào từ nodePort cuối cùng cũng chọn endpoint Pod và chuyển tới `targetPort`.

| Trường | Giá trị ví dụ | Ai truy cập / ý nghĩa | Có bắt buộc bằng nhau không? |
| --- | ---: | --- | --- |
| `Service.spec.ports[].port` | `8080` | Client **bên trong** gọi `web:8080` hoặc `ClusterIP:8080` | Không |
| `Service.spec.ports[].targetPort` | `80` | Dataplane gửi traffic đến `PodIP:80` | Không |
| `Service.spec.ports[].nodePort` | `31080` | Client có route tới node gọi `NodeIP:31080` | Không |
| `Pod.spec.containers[].ports[].containerPort` | `80` | Metadata mô tả cổng process trong container và cho phép đặt tên | Không bắt buộc khi `targetPort` là số |
| `Pod.spec.containers[].ports[].hostPort` | *Không khai báo* | Nếu dùng, bind/mapping cổng ở cấp node theo cơ chế mạng Pod/runtime | Không liên quan trực tiếp đến việc tạo Service NodePort |

**Không có chuyện NodePort traffic luôn đi vào container tại `nodePort`.** Client dùng `NodeIP:31080` nhưng backend vẫn nhận trên `PodIP:80` trong ví dụ này. Phần chuyển đích do Service dataplane thực hiện.

### 1.1. Hai câu hỏi kiểm tra nhanh

**Client trong Pod sẽ gọi `http://web:80` hay `http://web:8080`?**  
Với manifest trên, client cần gọi `http://web:8080` vì `Service.port=8080`. `targetPort=80` không tự tạo một Service listener ở port 80.

**App bên trong container nên listen cổng nào?**  
Nó cần listen trên **80** theo Pod network namespace, với địa chỉ phù hợp như `0.0.0.0:80` nếu muốn Pod khác truy cập. Nếu chỉ bind `127.0.0.1:80`, lưu lượng tới Pod IP thường không chạm được listener.

## 2. Định nghĩa chính xác port, targetPort, nodePort

### 2.1. `port`: cổng truy cập logic của Service

`port` là cổng trên **Service** mà client sử dụng. Ví dụ Service `web` có ClusterIP `10.96.120.40` và `port: 8080`:

~~~text
web.demo.svc.cluster.local:8080
10.96.120.40:8080
~~~

DNS trong Kubernetes thường trả IP của Service kiểu ClusterIP, **không tự gắn `:8080`** vào tên miền. Ứng dụng client phải tự chọn port trong URL/config, trừ khi sử dụng cơ chế discovery hỗ trợ port như DNS SRV record cho named ports.

`port` có thể trùng cổng app nhưng không bắt buộc. Nhiều tổ chức chuẩn hóa cổng Service, chẳng hạn Service expose `80` hay `443` dù container listen `8080`.

### 2.2. `targetPort`: cổng đích trên backend Pod

`targetPort` là cổng mà Service dataplane dùng khi chuyển lưu lượng tới một endpoint Pod được chọn. Có thể là **số**:

~~~yaml
ports:
  - port: 80
    targetPort: 8080
~~~

hoặc **tên**:

~~~yaml
ports:
  - name: http
    port: 80
    targetPort: web-http
~~~

Với tên `web-http`, Kubernetes dựa vào cổng được đặt tên trong PodSpec của backend tương ứng để suy ra cổng số. Cần có tên container port phù hợp; sai tên có thể làm backend không có port EndpointSlice hợp lệ cho Service.

Nếu **không khai báo `targetPort`**, mặc định thông dụng là **bằng `port`**. Vì thế Service `port: 8080` không có `targetPort` sẽ hướng đến port 8080 của backend, không tự đọc `containerPort: 80` để đoán app listen port 80.

### 2.3. `nodePort`: cổng ở địa chỉ node

`nodePort` áp dụng với Service kiểu `NodePort` và, tùy cấu hình, `LoadBalancer`. Kubernetes thường cấp một port từ dải NodePort được cấu hình; giá trị mặc định thường gặp là **30000–32767**, nhưng cluster có thể dùng dải khác.

~~~yaml
spec:
  type: NodePort
  ports:
    - port: 8080
      targetPort: 80
      nodePort: 31080
~~~

Lúc này có thể gọi `<NODE_REACHABLE_IP>:31080` từ nơi **có đường mạng và firewall cho phép**. NodePort không tự tạo DNS công khai, public IP hay cloud load balancer. Nếu node chỉ có private IP, client Internet có thể không truy cập được. Việc được phân bổ NodePort cũng không tự bảo đảm ứng dụng có backend Ready.

Nếu tự chọn `nodePort`, giá trị phải nằm trong dải cluster cho phép, chưa bị Service khác chiếm và thỏa admission policy. Trên lab, **nên bỏ trường `nodePort`** để Kubernetes tự cấp, tránh đụng cổng hiện hữu.

### 2.4. Không nhầm với `containerPort`

`containerPort` là trường mô tả cổng container lắng nghe, dùng bởi một số controller/tooling và đặc biệt hữu ích cho **named targetPort**. Nó **không làm process tự mở cổng**. Nếu ứng dụng không có process listen, khai báo:

~~~yaml
ports:
  - name: http
    containerPort: 8080
~~~

không khiến cổng 8080 hoạt động. Ngược lại, với `targetPort` **dạng số**, app có thể listen cổng 8080 và Service chuyển tới được dù PodSpec không có `containerPort: 8080`; việc khai báo containerPort vẫn tốt để tài liệu hóa và hỗ trợ các công cụ.

### 2.5. Không nhầm với `hostPort`

`hostPort` yêu cầu map một port tại network namespace của node tới container theo cách runtime/plugin hỗ trợ. Đây là cơ chế gắn với **node nơi Pod chạy**, dễ tạo xung đột scheduling nếu nhiều Pod muốn cùng hostPort trên cùng node.

`nodePort` lại thuộc Service và được triển khai ở các node phù hợp thông qua **Service dataplane**, độc lập với việc Pod backend có được schedule lên chính node mà client kết nối hay không.

| Tình huống | `hostPort` | `nodePort` |
| --- | --- | --- |
| Cấu hình ở đâu? | PodSpec container port | ServiceSpec port |
| Phạm vi | Pod cụ thể trên một node | Service có khả năng truy cập qua các node được dataplane phục vụ |
| Phụ thuộc Pod ở node nhận traffic? | Thường có | Với `externalTrafficPolicy: Cluster`, có thể chuyển sang backend ở node khác |
| Dùng để truy cập app qua Service DNS? | Không trực tiếp | Không trực tiếp; Service DNS thường dùng `port` |
| Rủi ro | Xung đột host port, tăng coupling Pod–node | Mở cổng trên các node, phạm vi tấn công và firewall |

## 3. Service type thay đổi đường vào, không đổi ý nghĩa targetPort

Kubernetes Service có nhiều kiểu. Ba kiểu cần nắm ở bài này:

| `spec.type` | Điểm truy cập chính | Có ClusterIP? | Có NodePort? | Tình huống |
| --- | --- | --- | --- | --- |
| **ClusterIP** (mặc định) | `ClusterIP:port` hoặc DNS tên Service | Có | Không | Nội bộ cluster |
| **NodePort** | `NodeIP:nodePort`; vẫn có thể dùng `ClusterIP:port` | Thông thường có | Có | Mở cổng L4 trên node cho mạng có thể reach node |
| **LoadBalancer** | Địa chỉ/hostname LB ngoài theo provider; thường kết hợp ClusterIP | Thông thường có | **Thường có** theo mặc định, có thể tắt cấp trong cấu hình phù hợp | Cung cấp entry point ngoài cluster qua LB |

Một kiểu khác là **ExternalName**: Service chỉ ánh xạ tên DNS tới một tên khác (CNAME theo cấu hình), **không có ClusterIP hay Endpoints thông thường**, và không dùng giống các kiểu chuyển packet đến Pod. Headless Service dùng `clusterIP: None`, có semantics DNS/endpoint khác ClusterIP thông thường.

### 3.1. ClusterIP thường là điểm truy cập ứng dụng nội bộ

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: api-internal
spec:
  type: ClusterIP
  selector:
    app: api
  ports:
    - name: http
      port: 80
      targetPort: 8080
~~~

Pod client trong cluster gọi `http://api-internal:80`; nếu backend Pod listen 8080, packet được chuyển đến `PodIP:8080`. NodePort **không được tạo**.

### 3.2. NodePort thêm đường vào qua node

Với Service NodePort, cluster thường có **cả đường ClusterIP:port và NodeIP:nodePort**. Điều đó không có nghĩa nodePort luôn mở Internet: accessibility còn phụ thuộc địa chỉ node, host/cloud firewall, routing và chính sách network.

### 3.3. LoadBalancer không nhất thiết cần NodePort trong mọi triển khai

Với `type: LoadBalancer`, Kubernetes/nhà cung cấp có thể tạo external load balancer. Mô hình mặc định thường **cấp NodePort** làm đường LB vào node, sau đó chuyển tới endpoints. Nhưng những triển khai LB hỗ trợ routing trực tiếp tới Pod hoặc cơ chế khác có thể dùng:

~~~yaml
spec:
  type: LoadBalancer
  allocateLoadBalancerNodePorts: false
~~~

Việc tắt cấp NodePort **chỉ phù hợp khi implementation LB không cần NodePort**. Không copy tùy chọn này rồi mong mọi cloud load balancer vẫn hoạt động. Với Service từng có NodePort, việc đổi field không nhất thiết tự giải phóng các `nodePort` đã cấp; cần kiểm tra và xử lý theo quy trình API/provider.

LoadBalancer có thể cần cloud-controller-manager, operator, MetalLB hoặc thành phần hạ tầng khác. `kubectl get svc` hiển thị `EXTERNAL-IP: <pending>` không chứng minh mapping `port`/`targetPort` sai; thường cần điều tra controller, quota, permissions và hạ tầng LB.

### 3.4. Ingress và Gateway API nằm ở lớp cao hơn

Ingress/Gateway thường dùng hostname, HTTP path, TLS và route tới **Service name + Service port**:

~~~text
Client HTTPS → Gateway/Ingress listener :443
  → HTTPRoute/Ingress backendRef: Service web, port 8080
  → Service dataplane / EndpointSlice
  → PodIP:targetPort 80
~~~

Trong khai báo backend của Ingress/Gateway, port thường là **Service port** (hoặc tên cổng Service theo loại API), **không phải nodePort** và không phải luôn là containerPort. Tùy controller có thể route trực tiếp endpoint thay vì đi qua ClusterIP, nhưng về mặt API, backend vẫn được xác định qua Service/port.

## 4. Điều gì diễn ra khi gọi ClusterIP:port?

Giả sử Deployment `web` có hai Pod Ready:

~~~text
Service web:
  ClusterIP 10.96.120.40
  port 8080
  targetPort 80

Pod web-a: 10.244.1.17:80
Pod web-b: 10.244.2.19:80
~~~

Một client gửi TCP tới `10.96.120.40:8080`. Dataplane Service dựa trên state của Service và các endpoint để chọn backend, chẳng hạn `10.244.2.19:80`. Packet được chuyển/định tuyến tới Pod đích theo cơ chế tương ứng, rồi phản hồi quay lại client.

~~~mermaid
sequenceDiagram
    participant CL as Pod client
    participant DNS as CoreDNS
    participant DP as Service dataplane
    participant EP as Backend Pod
    CL->>DNS: Resolve web.demo.svc
    DNS-->>CL: ClusterIP 10.96.120.40
    CL->>DP: TCP tới ClusterIP:8080
    DP->>EP: Chọn endpoint PodIP:80
    EP-->>CL: TCP response qua đường dataplane phù hợp
~~~

### 4.1. Service là địa chỉ ổn định, không phải tiến trình “listen”

Service có **virtual IP** và port; không có một application container bên trong Service object đang chạy listener. Một số cách triển khai tạo network rules để xử lý traffic; cách khác dùng eBPF hoặc dataplane tích hợp. Vì vậy công cụ kiểu `ss -lnt` trên node có thể **không hiển thị một process đang LISTEN đúng ClusterIP:port hoặc nodePort** dù Service hoạt động bình thường. Không kết luận “port chưa mở” chỉ từ việc không thấy process listen trên node.

### 4.2. Ai chọn Pod backend?

Service có `selector` (ví dụ `app: web`) để controllers duy trì **EndpointSlice**, chứa địa chỉ endpoint/port và các điều kiện phục vụ. Dataplane quan sát Service/EndpointSlice theo cơ chế triển khai và chuyển traffic tới các endpoint phù hợp.

Kubernetes mặc định không đòi các Pod phải có cùng tên hay cùng node. Khi Deployment rollout tạo Pod mới và xóa Pod cũ, Service vẫn có thể giữ địa chỉ `web:8080`, trong khi danh sách endpoint thay đổi theo Pod Ready.

### 4.3. Vai trò của CNI khác vai trò Service dataplane

CNI/networking solution cấp Pod IP và đảm bảo đường truyền Pod-to-Pod. Service dataplane biến **Service IP:port** thành một backend **Pod IP:targetPort**. Hai lớp có thể được cùng một sản phẩm triển khai nhưng không được đánh đồng:

- Pod IP traffic hỏng xuyên node: kiểm tra CNI route/overlay, policy, MTU, node firewall.
- Pod IP traffic chạy, Service VIP hỏng: kiểm tra selector, EndpointSlice, Service port, kube-proxy/eBPF service translation.
- VIP qua IP chạy, tên Service không resolve: kiểm tra DNS/CoreDNS và network policy egress tới DNS.

## 5. `targetPort` dạng số và dạng tên

### 5.1. targetPort dạng số

~~~yaml
spec:
  ports:
    - name: http
      port: 80
      targetPort: 8080
~~~

Mọi endpoint phù hợp của Service sẽ được hướng tới port số **8080**, dù PodSpec có khai báo `containerPort` hay không. App phải thực sự listen đúng port.

### 5.2. targetPort dạng tên

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: web
spec:
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: web-http
~~~

Pod phiên bản A:

~~~yaml
containers:
  - name: app
    image: example.invalid/web:v1
    ports:
      - name: web-http
        containerPort: 8080
        protocol: TCP
~~~

Pod phiên bản B:

~~~yaml
containers:
  - name: app
    image: example.invalid/web:v2
    ports:
      - name: web-http
        containerPort: 9090
        protocol: TCP
~~~

*`example.invalid` là domain hình mẫu, không phải image để triển khai.* Nếu cả hai phiên bản cùng mang label selector và sẵn sàng, Service `port:80` có thể chọn endpoint A tại `:8080` hoặc B tại `:9090`, vì mỗi Pod định nghĩa cùng tên port `web-http` với số tương ứng. EndpointSlices có thể phản ánh các nhóm endpoint/port khác nhau.

Đây là lợi ích quan trọng khi rolling update đổi cổng listen của ứng dụng mà không muốn client phải đổi `Service.port`. Tuy nhiên, không có `containerPort.name` đúng sẽ khiến hệ thống không có thông tin để ánh xạ named `targetPort` theo Pod. App vẫn phải được cấu hình listen thật.

### 5.3. Một Service có nhiều port

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: api
spec:
  selector:
    app: api
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http-app
    - name: metrics
      protocol: TCP
      port: 9090
      targetPort: metrics-app
~~~

Khi Service có nhiều ports, **đặt tên mỗi port** để các API/controller và người vận hành phân biệt. `targetPort` dạng tên phải khớp tên container port của backend. Hai Service ports có thể chuyển đến hai container khác nhau **trong cùng Pod**, vì các container trong cùng Pod chia sẻ network namespace.

### 5.4. Protocol cũng là một phần của cổng

Service ports có `protocol` như `TCP` hoặc `UDP`, và một số cluster/network implementations hỗ trợ `SCTP` theo điều kiện tương ứng. TCP 53 và UDP 53 không phải cùng một socket hay cùng một đường kiểm thử.

~~~yaml
ports:
  - name: dns-udp
    protocol: UDP
    port: 53
    targetPort: 5353
  - name: dns-tcp
    protocol: TCP
    port: 53
    targetPort: 5353
~~~

Không dùng `curl` HTTP/TCP để kết luận một Service UDP lỗi, và đừng kỳ vọng NetworkPolicy `protocol: TCP` tự cho phép UDP cùng số cổng. Những triển khai dual-stack, mixed protocols hoặc SCTP cần kiểm tra compatibility theo phiên bản cluster/dataplane.

## 6. NodePort thực sự tiếp nhận traffic ở đâu?

Một Service NodePort điển hình:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: web-external
spec:
  type: NodePort
  selector:
    app: web
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: 80
      nodePort: 31080
~~~

Với mặc định thường gặp của Service dataplane, client có thể kết nối `NodeIP:31080` tới **các node có đường mạng phù hợp**, không nhất thiết chỉ node đang chạy web Pod. Dataplane ở node nhận traffic có thể chuyển nó tới endpoint ở chính node đó hoặc node khác.

### 6.1. nodePort có được mở trên mọi interface của node không?

Phụ thuộc Service proxy/dataplane configuration. Các triển khai mặc định thường phục vụ NodePort ở nhiều địa chỉ node; cấu hình `nodePortAddresses`/`--nodeport-addresses` (hoặc tương đương) có thể giới hạn phạm vi địa chỉ. Host firewall, cloud security groups, routing và chính sách hạ tầng vẫn quyết định ai thật sự truy cập được.

**Không khẳng định NodePort luôn truy cập được từ Internet.** Node private IP, firewall chặn, proxy policy hoặc giới hạn address có thể khiến nodePort chỉ truy cập được từ mạng nội bộ. Ngược lại, với node có public IP và firewall mở rộng, NodePort có thể **phơi lộ endpoint rộng ngoài ý muốn**.

### 6.2. Vì sao mỗi node có NodePort dù backend ở node khác?

Ở `externalTrafficPolicy: Cluster`, dataplane node nhận traffic có thể chọn endpoint trên node khác. Điều này làm NodePort dễ dùng với một LB bên ngoài chỉ cần có route đến node.

~~~text
Client 203.0.113.10
    ↓ TCP node-b:31080
Node B: Service NodePort dataplane
    ↓ chọn endpoint ở Node A
Pod web-a trên Node A:80
    ↓ response theo dataplane và reverse NAT nếu có
Client
~~~

Các địa chỉ dùng để minh họa luồng, không phải thông tin mạng của cluster thật. Source NAT có thể làm backend không thấy IP client nguyên gốc theo một số chế độ/triển khai.

### 6.3. nodePort không được khai báo thì thế nào?

Với Service `type: NodePort`, bạn có thể bỏ trường `nodePort`:

~~~yaml
ports:
  - name: http
    port: 8080
    targetPort: 80
~~~

API server chọn một port từ dải cho phép và đưa vào `spec.ports[].nodePort`. Hãy **đọc lại Service** để biết giá trị được cấp. Không tự đoán rằng API sẽ chọn 31080 hay bất kỳ port cố định nào.

Trong môi trường shared cluster, **tránh yêu cầu một nodePort cố định** khi không bắt buộc. Nếu cần port ổn định cho firewall/LB, phải cấp phát qua quy trình sở hữu port, tránh đụng các Service khác và quản lý change/rollback.

### 6.4. NodePort vẫn là L4 entrypoint

NodePort phục vụ giao thức/port của Service; bản thân nó **không định tuyến theo hostname HTTP, URL path, JWT identity hay TLS certificate**. Các nhu cầu L7 nên dùng Gateway/Ingress, application reverse proxy hoặc giải pháp phù hợp. Một NodePort được mở không có nghĩa traffic đã được mã hóa hay xác thực.

## 7. externalTrafficPolicy: Cluster và Local

`spec.externalTrafficPolicy` ảnh hưởng cách một Service kiểu NodePort/LoadBalancer xử lý **external traffic**. Hai giá trị phổ biến:

| Chính sách | Khi packet từ ngoài vào một node | Ưu điểm | Rủi ro hoặc đổi lấy |
| --- | --- | --- | --- |
| **Cluster** (mặc định phổ biến) | Có thể chọn endpoint ở bất kỳ node nào phù hợp trong cluster | Dùng toàn bộ backend Ready; không đòi node nhận traffic có Pod local | Có thể thêm hop liên node; source IP có thể bị SNAT/che khuất tùy dataplane |
| **Local** | Chỉ dùng endpoint **local trên node nhận traffic** | Thường hỗ trợ giữ IP nguồn client và tránh hop liên node ở lớp Service | Node không có endpoint local thường không phục vụ traffic tới Service; cần LB chọn node đúng |

### 7.1. Ví dụ Cluster

~~~mermaid
flowchart LR
    CLIENT["External client"] --> NB["Node B : nodePort"]
    NB -->|"Cluster policy có thể chọn cross-node"| NA["Node A"]
    NA --> PA["Pod web-a:targetPort"]
~~~

Node B không cần có web Pod local để chuyển traffic tới web Pod trên Node A khi dataplane/routing cho phép.

### 7.2. Ví dụ Local

~~~mermaid
flowchart LR
    CLIENT["External client"] --> NB["Node B : nodePort"]
    NB --> CHECK{"Node B có endpoint local Ready?"}
    CHECK -->|"Có"| PB["Pod web-b tại node B"]
    CHECK -->|"Không"| DROP["Không phục vụ traffic Service tại node B"]
~~~

Với `Local`, nếu backend Pod chỉ chạy trên Node A nhưng client truy cập `NodeB:nodePort`, request có thể thất bại dù `NodeA:nodePort` hoạt động. Đây là hành vi **theo policy**, không mặc định là CNI lỗi.

### 7.3. Client IP preservation có giới hạn

Trong nhiều triển khai, `Local` giúp backend giữ IP nguồn gốc từ client vì tránh SNAT phục vụ chuyển traffic liên node. Nhưng IP mà backend thấy còn phụ thuộc thiết bị LB, reverse proxy, CDN, tunnel, NAT trước node và sự hỗ trợ của dataplane. Nếu client đi qua HTTP LB, IP ở socket TCP có thể là địa chỉ LB; cần xử lý header tin cậy như `X-Forwarded-For` theo trust boundary, không tin mọi header do client tự gửi.

### 7.4. Health checks của external load balancer

Khi `type: LoadBalancer` và `externalTrafficPolicy: Local`, Kubernetes/provider có thể dùng `healthCheckNodePort` để LB xác định node nào có endpoint local sẵn sàng. `healthCheckNodePort` **không phải targetPort của app** và không tự tạo health check cho mọi Service NodePort. Hành vi thực phụ thuộc cloud controller/LB implementation.

Đừng copy một số `healthCheckNodePort` cố định vào mọi Service. Trong nhiều trường hợp hệ thống tự cấp theo cơ chế phù hợp; phải kiểm tra API, provider và điều kiện của Service.

### 7.5. Khi nào chọn policy nào?

Chọn `Cluster` khi ưu tiên phân bố backend toàn cluster, chấp nhận thêm hop và cần nodePort hoạt động ở các node nhận traffic phù hợp. Cân nhắc `Local` khi cần giữ client source IP và có LB/điều phối node biết **node nào đang có endpoint local**. Với Deployment replica ít hơn số node, `Local` có thể khiến một số node không phục vụ traffic ngoài; phải thiết kế health check/node selection và số replica cho phù hợp.

## 8. EndpointSlice, selector và readiness: vì sao đúng port vẫn lỗi?

Một Service không tự chứa ứng dụng. Nó **chọn backend** dựa vào `spec.selector` và controllers tạo EndpointSlices mô tả endpoints được quan sát.

Ví dụ:

~~~yaml
metadata:
  labels:
    app: web
---
spec:
  selector:
    app: web
~~~

Nếu Pod có label `app: frontend` nhưng Service selector là `app: web`, Kubernetes sẽ không chọn Pod ấy làm endpoint cho Service. DNS vẫn có thể trả ClusterIP, nhưng không có backend đúng để phục vụ.

### 8.1. Quan sát EndpointSlice

~~~bash
kubectl -n <NAMESPACE> get service <SERVICE_NAME> -o yaml
kubectl -n <NAMESPACE> get pods --show-labels -o wide
kubectl -n <NAMESPACE> get endpointslices \
  -l kubernetes.io/service-name=<SERVICE_NAME> -o wide
kubectl -n <NAMESPACE> describe service <SERVICE_NAME>
~~~

EndpointSlice cho biết các endpoint addresses, port/protocol và conditions như `ready`, `serving`, `terminating` tùy phiên bản và loại Service. Không chỉ xem Pod `Running`: một Pod chưa `Ready` có thể không nằm trong tập endpoint được dùng cho traffic thông thường.

### 8.2. Readiness probe tác động tới endpoint

~~~yaml
readinessProbe:
  httpGet:
    path: /ready
    port: http
  periodSeconds: 5
~~~

Nếu probe sai đường dẫn (HTTP 404) hoặc app chưa sẵn sàng, Pod có thể `Ready=False`; Service không nên chuyển traffic mới tới endpoint không Ready trong mô hình mặc định. Đặt sai readiness có thể làm **cả Service không có backend** dù containers đang Running.

Các tùy chọn như `publishNotReadyAddresses` hoặc trường endpoint `serving/terminating` có semantics đặc thù, nhất là khi ứng dụng stateful hoặc graceful termination. Không bật `publishNotReadyAddresses` chỉ để “đỡ lỗi DNS” khi chưa hiểu hậu quả gửi traffic vào Pod chưa sẵn sàng.

### 8.3. Named targetPort có thể tạo các nhóm endpoint port khác nhau

Nếu Service có `targetPort: web-http`, một Pod định nghĩa `web-http:8080` và Pod khác định nghĩa `web-http:9090`, controller có thể tạo EndpointSlices với port phù hợp từng Pod. Ngược lại, thiếu tên cổng trên Pod phiên bản mới có thể khiến traffic tới replica mới không được định tuyến như ý định.

### 8.4. Service không có selector là trường hợp nâng cao

Kubernetes cho phép Service không có `selector`, nhưng khi đó EndpointSlices **không tự được tạo từ Pod labels** theo cách thông thường. Người vận hành/controller phải cung cấp cơ chế endpoints tương ứng, tuân thủ ràng buộc địa chỉ và quyền. Không xóa selector của Service production để thử vì sẽ làm thay đổi discovery/routing.

## 9. DNS: tên Service đưa client tới địa chỉ nào?

Với Service ClusterIP:

~~~text
Tên ngắn trong namespace: web
Tên theo namespace:        web.demo
Tên Service đầy đủ:        web.demo.svc.cluster.local
Record A/AAAA:             ClusterIP theo IP family phù hợp
Port HTTP của Service:     8080 (do client chọn, không nằm trong A record)
~~~

Suffix `cluster.local` là **ví dụ thường gặp**, có thể khác trên cluster thật. Resolver trong Pod dùng `/etc/resolv.conf`, `dnsPolicy`, search domains và cluster DNS service. Nếu Pod gọi từ namespace khác, nên dùng tên kèm namespace như `web.demo` để tránh vô tình resolve Service trùng tên ở namespace hiện tại.

### 9.1. DNS không tự biến port thành targetPort

~~~text
Client tra web.demo.svc → 10.96.120.40
Client kết nối          → 10.96.120.40:8080
Dataplane chuyển        → 10.244.1.17:80
~~~

CoreDNS thường trả IP/DNS record; phần chuyển tới backend là nhiệm vụ dataplane Service. Nếu DNS đúng nhưng Service trả connection refused/timeout, kiểm tra Service/EndpointSlice/app trước khi restart CoreDNS.

### 9.2. DNS SRV record dành cho named ports

Với Service có cổng **đặt tên** như `name: http`, DNS có thể phục vụ SRV record dạng:

~~~text
_http._tcp.web.demo.svc.cluster.local
~~~

SRV record có thể mô tả **Service port** và host đích theo loại Service; với ClusterIP Service, nó hướng tới tên Service và port được khai báo, ví dụ 8080, **không phải tự trả `nodePort`**. Với headless Service, record có thể trỏ tới các endpoint/Pod name phù hợp. Phần lớn HTTP clients không tự dùng SRV record, nên vẫn phải cấu hình `:8080` hoặc lựa chọn port theo ứng dụng.

### 9.3. Headless Service không giống ClusterIP Service

Nếu `clusterIP: None`, DNS cho Service có thể trả địa chỉ của các endpoint/Pods thay vì virtual ClusterIP. Client/ứng dụng có thể phải tự chọn endpoint và xử lý kết nối; semantics của Service port/targetPort vẫn quan trọng, nhưng **không nên áp dụng nguyên xi sơ đồ VIP DNAT** cho headless Service.

### 9.4. Kiểm tra DNS phải tách khỏi HTTP

~~~bash
kubectl -n <NAMESPACE> exec <CLIENT_POD> -- nslookup <SERVICE_NAME>
kubectl -n <NAMESPACE> exec <CLIENT_POD> -- cat /etc/resolv.conf
~~~

Một tên resolve được chỉ xác nhận phần DNS; phải kiểm tra thêm TCP/HTTP tới Service port. Ngược lại, khi Pod→PodIP thành công nhưng Service name không resolve, có thể do CoreDNS, resolver hoặc NetworkPolicy egress chặn DNS, không phải CNI route đến backend.

## 10. Các bẫy khi thiết kế nhiều cổng và rolling update

### 10.1. Mismatch giữa Service port và app port

~~~text
Ứng dụng listen:              PodIP:8080
Service port:                 80
Service targetPort:           9090  ← sai
Client gọi ServiceIP:80:     DNS OK, Service object OK,
                             nhưng endpoint được chuyển tới PodIP:9090
                             nơi không có listener
~~~

Sửa **`targetPort`** để khớp cổng app thật hoặc thay app configuration. Không sửa `port` để “cho giống containerPort” nếu clients đã phụ thuộc một Service port ổn định.

### 10.2. Đổi image khiến app đổi cổng listen

Phiên bản A dùng 8080, phiên bản B dùng 9090. Nếu Service có `targetPort: 8080`, Pod B có thể Ready nhưng nhận traffic Service sai port (nếu readiness lại kiểm tra port khác). Tốt hơn là:

- Duy trì cổng listen ổn định, hoặc
- Dùng **named targetPort** thống nhất (`targetPort: web-http`) và để Pod A/B khai báo số containerPort theo version, hoặc
- Lập kế hoạch chuyển đổi Service/endpoints rõ ràng, kiểm thử trước khi rollout.

### 10.3. Thêm cổng metrics không có nghĩa nên mở ra ngoài

Nếu container có cổng `metrics:9090`, bạn có thể tạo một **ClusterIP Service nội bộ** riêng cho metrics thay vì thêm NodePort/LoadBalancer public. Exposing metrics qua NodePort không có auth có thể làm lộ thông tin workload/hạ tầng.

### 10.4. Chỉ dùng một NodePort cho nhiều hostname?

NodePort ở L4 không phân biệt `Host: a.example.com` với `Host: b.example.com`. Muốn chia cùng entrypoint theo hostname/path, dùng Gateway/Ingress hoặc reverse proxy hỗ trợ HTTP/TLS routing, rồi route đến những **Service ports** tương ứng.

### 10.5. Session affinity không cam kết một backend mãi mãi

Service có `sessionAffinity: ClientIP` và `sessionAffinityConfig.clientIP.timeoutSeconds` theo API hỗ trợ. Điều này có thể ảnh hưởng backend selection cho các client flows, nhưng không thay data persistence, authentication session hay sticky routing tuyệt đối khi endpoint churn, NAT hoặc client IP bị thay bởi proxy. Không dùng nó thay session store trung tâm hay StatefulSet identity.

## 11. Bài lab: quan sát port và targetPort trên ClusterIP Service

Lab sử dụng một namespace riêng **`service-ports-lab`** và không mở NodePort theo mặc định. App Nginx lắng nghe **80**; Service nội bộ expose **8080**; BusyBox client gọi tên `web:8080`. Không cần sửa node networking, CNI hoặc Service trong namespace hệ thống.

### 11.1. Điều kiện và preflight

Cần cluster thử nghiệm, `kubectl` và quyền tạo namespace/Deployment/Service/Pod. Node phải có khả năng tải image Nginx/BusyBox hoặc registry mirror thích hợp. Với cluster có PodSecurity/NetworkPolicy nghiêm ngặt, dùng image và securityContext đã được phê duyệt, **không nới policy chung chỉ để chạy lab**.

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl create namespace service-ports-lab
~~~

Trước khi chạy lệnh, bảo đảm đây là **namespace lab riêng** và không phải production context.

### 11.2. Tạo Deployment, Service và client

Lưu thành `service-ports-lab.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: service-ports-lab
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
            - name: http-app
              containerPort: 80
              protocol: TCP
          readinessProbe:
            httpGet:
              path: /
              port: http-app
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
  namespace: service-ports-lab
  labels:
    app: web
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: http-app
---
apiVersion: v1
kind: Pod
metadata:
  name: client
  namespace: service-ports-lab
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

Lưu ý Service `targetPort: http-app` là **tên cổng của Pod**, tức `containerPort: 80`; client vẫn phải gọi **Service port 8080**.

~~~bash
kubectl apply -f service-ports-lab.yaml
kubectl -n service-ports-lab rollout status deployment/web --timeout=180s
kubectl -n service-ports-lab wait --for=condition=Ready pod/client --timeout=180s
kubectl -n service-ports-lab get deployments,services,pods -o wide
~~~

Nếu rollout timeout, điều tra `kubectl describe pod` và Events, không cho rằng cổng Service sai trước khi app Ready.

### 11.3. Xem cổng Service và backend EndpointSlice

~~~bash
kubectl -n service-ports-lab get svc web \
  -o custom-columns='NAME:.metadata.name,TYPE:.spec.type,CLUSTERIP:.spec.clusterIP,SVC_PORT:.spec.ports[*].port,TARGET:.spec.ports[*].targetPort,NODEPORT:.spec.ports[*].nodePort'

kubectl -n service-ports-lab get pods -l app=web -o wide
kubectl -n service-ports-lab get endpointslices \
  -l kubernetes.io/service-name=web -o yaml
~~~

Kỳ vọng:

~~~text
Service web:
  type       = ClusterIP
  port       = 8080
  targetPort = http-app
  nodePort   = không có

EndpointSlice web:
  addresses  = IP của các Pod web Ready
  port       = 80 (đã resolve từ tên http-app)
~~~

Các Pod chưa Ready, terminating hoặc policy đặc biệt có thể làm điều kiện endpoint khác thời điểm mong đợi. Xem `conditions` và deployment `readyReplicas`.

### 11.4. Kiểm tra DNS và cổng đúng

~~~bash
kubectl -n service-ports-lab exec client -- nslookup web
kubectl -n service-ports-lab exec client -- \
  wget -T 5 -qO- http://web:8080/
~~~

Kỳ vọng nhận được HTML mặc định của Nginx. Phép thử này kiểm chứng đường:

~~~text
client → DNS web → ClusterIP:8080 → endpoint PodIP:80 → Nginx
~~~

**Không cần** mở NodePort để các Pod nội bộ gọi Service.

### 11.5. Thử cổng Service sai

~~~bash
kubectl -n service-ports-lab exec client -- \
  wget -T 5 -qO- http://web:80/
~~~

Với Service lab chỉ khai báo `port:8080`, lệnh tới `web:80` **thường thất bại** vì không có Service listener trên port 80. Kết quả cụ thể có thể là timeout hoặc connection refused tùy dataplane. Đây là minh họa rằng **Service DNS chỉ trả địa chỉ, không tự chuyển mọi port trên ClusterIP tới backend**.

### 11.6. Đối chiếu direct Pod IP

Với Bash/Unix shell, lấy một backend:

~~~bash
WEB_POD=$(kubectl -n service-ports-lab get pods \
  -l app=web -o jsonpath='{.items[0].metadata.name}')
WEB_IP=$(kubectl -n service-ports-lab get pod "$WEB_POD" \
  -o jsonpath='{.status.podIP}')

echo "Selected backend Pod: $WEB_POD"
kubectl -n service-ports-lab exec client -- \
  wget -T 5 -qO- "http://$WEB_IP:80/"
~~~

Kỳ vọng direct `PodIP:80` hoạt động vì Nginx listen 80. So sánh với `Service:8080` sẽ thấy **hai số cổng khác nhau nhưng cùng tới một backend**.

Nếu cluster dual-stack và `PodIP` là IPv6, URL cần cú pháp có dấu ngoặc vuông quanh literal IPv6; các câu lệnh Bash mẫu trên giả định `PodIP` là IPv4. Với PowerShell, cần thay cú pháp biến và nối dòng.

### 11.7. Lab tùy chọn: tạo một Service sai targetPort để chẩn đoán

Không thay Service `web` đang hoạt động. Tạo một **Service riêng** `web-wrong-port` trong namespace lab:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: web-wrong-port
  namespace: service-ports-lab
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - name: http
      port: 8080
      targetPort: 9999
~~~

Lưu thành `wrong-port.yaml` rồi:

~~~bash
kubectl apply -f wrong-port.yaml
kubectl -n service-ports-lab get endpointslices \
  -l kubernetes.io/service-name=web-wrong-port -o wide
kubectl -n service-ports-lab exec client -- \
  wget -T 5 -qO- http://web-wrong-port:8080/
~~~

EndpointSlice có thể chứa **Pod addresses nhưng port 9999**, vì selector vẫn đúng; Nginx không listen 9999 nên request sẽ không thành công trong điều kiện lab thông thường. Đó là lỗi `targetPort`, không phải DNS hay thiếu Pod IP.

~~~bash
kubectl -n service-ports-lab delete service web-wrong-port
~~~

## 12. Lab tùy chọn: NodePort chỉ trên cluster cô lập, được phép mở cổng

**Đây không phải bước bắt buộc.** NodePort có thể mở đường truy cập tới ứng dụng trên các node, vì vậy **chỉ chạy trên cluster thử nghiệm do bạn được quyền quản trị và hiểu firewall/network exposure**. Nếu môi trường cấm NodePort, bỏ qua toàn bộ mục này; bài lab ClusterIP vẫn đủ để hiểu `port` và `targetPort`.

### 12.1. Tạo Service NodePort tách biệt

Lưu `web-nodeport.yaml`:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: web-nodeport
  namespace: service-ports-lab
spec:
  type: NodePort
  selector:
    app: web
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: http-app
      # Không khai báo nodePort: API server sẽ cấp cổng còn trống.
~~~

~~~bash
kubectl apply -f web-nodeport.yaml
kubectl -n service-ports-lab get service web-nodeport -o wide
kubectl -n service-ports-lab get service web-nodeport \
  -o jsonpath='{.spec.ports[0].nodePort}{"\n"}'
~~~

Giả sử Kubernetes trả `nodePort=31234` (chỉ minh họa). Khi đó:

~~~text
Trong cluster: http://web-nodeport:8080/
Qua node:      http://<NODE_REACHABLE_IP>:31234/
Backend:       Pod web-<suffix> có Nginx listen 80
~~~

**Không hardcode 31234** vào runbook: đọc nodePort thật của Service bạn vừa tạo.

### 12.2. Kiểm tra NodePort từ mạng được phép

Xác định một node và địa chỉ mà **máy kiểm thử được phép** kết nối:

~~~bash
kubectl get nodes -o wide
kubectl -n service-ports-lab get pods -l app=web -o wide
~~~

Nếu máy kiểm thử có `curl` và mạng tới node, dùng địa chỉ và port thực:

~~~bash
# Thay hai placeholder bằng địa chỉ node có route và nodePort được cấp.
curl --connect-timeout 5 "http://<NODE_REACHABLE_IP>:<ALLOCATED_NODEPORT>/"
~~~

Nếu request không thành công, chưa thể kết luận Service sai: có thể máy kiểm thử không có route tới NodeIP, firewall/security group chặn, `nodePortAddresses` giới hạn listener, `externalTrafficPolicy: Local` không có endpoint local, hoặc backend chưa Ready. **Không tự mở firewall công khai hoặc gán public IP** chỉ để khiến ví dụ thành công.

### 12.3. Không nhầm 3 cách test

| Cách test | Địa chỉ | Điều kiểm chứng |
| --- | --- | --- |
| Từ Pod client | `http://web-nodeport:8080` | ClusterIP Service port và backend targetPort |
| Từ máy có route tới node | `http://NodeIP:AllocatedNodePort` | NodePort ingress, firewall/route, Service backend |
| Từ Pod client tới Pod IP | `http://PodIP:80` | Kết nối Pod-to-Pod và app listen port |

Không dùng `kubectl port-forward` làm bằng chứng NodePort đã được firewall cho phép: port-forward đi qua kết nối API/kubelet, là **đường truy cập khác** với `NodeIP:nodePort`.

### 12.4. Dọn NodePort ngay sau khi học

~~~bash
kubectl -n service-ports-lab delete service web-nodeport
kubectl -n service-ports-lab get services
~~~

Kiểm tra Service NodePort đã biến mất trước khi kết thúc. Khi xóa Service, nodePort allocation tương ứng được giải phóng theo cơ chế Kubernetes; nhưng các quy tắc firewall bên ngoài do người quản trị tạo **không nhất thiết tự bị dọn**. Trong lab này không cần sửa firewall.

## 13. Troubleshooting theo đường đi của packet

Lệnh đọc an toàn:

~~~bash
kubectl config current-context
kubectl -n <NAMESPACE> get services -o wide
kubectl -n <NAMESPACE> describe service <SERVICE_NAME>
kubectl -n <NAMESPACE> get pods --show-labels -o wide
kubectl -n <NAMESPACE> get endpointslices \
  -l kubernetes.io/service-name=<SERVICE_NAME> -o wide
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
~~~

### 13.1. Bảng triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| `nslookup web` không trả IP | Sai namespace/tên, DNS/CoreDNS hoặc NetworkPolicy chặn DNS | `/etc/resolv.conf`, Service name, CoreDNS |
| DNS trả ClusterIP nhưng HTTP tới Service thất bại | Không có endpoints Ready, sai Service port, targetPort, app listener hoặc dataplane | `get svc/endpointslices`, direct Pod IP |
| Direct PodIP:80 chạy, ServiceIP:8080 lỗi | Selector/EndpointSlice, Service port/protocol, service proxy/eBPF | Đối chiếu từng port, readiness, dataplane |
| Service port 80 lỗi, port 8080 chạy | Client dùng sai `Service.port` | `kubectl get svc -o yaml` |
| Endpoints có port 9999 nhưng app listen 80 | `targetPort` sai dạng số | Sửa targetPort, quan sát EndpointSlice |
| EndpointSlice trống | Selector không khớp, Pod chưa được chọn hoặc Service không có selector | Pod labels, Service selector và conditions |
| Endpoints có addresses nhưng `ready=false` | Readiness fail, Pod terminating hoặc chính sách đặc thù | `describe pod`, probes và EndpointSlice conditions |
| Named targetPort không resolve đúng | Pod thiếu tên `containerPort` hoặc protocol/name không khớp | PodSpec từng version và EndpointSlice ports |
| NodePort hoạt động ở node A, không hoạt động ở node B | `externalTrafficPolicy: Local` không có local endpoint, hoặc route/firewall/node-specific dataplane | Policy, Pod node placement, node conditions |
| NodePort không kết nối được từ Internet | Node IP private, firewall/SG chặn, không có external routing | Kiểm tra đường mạng; không mở công khai tùy tiện |
| NodePort được cấp nhưng cluster không có Pod Ready | Scheduler/probes/image/runtime lỗi | Deployment Ready, Events, endpoint conditions |
| `type: LoadBalancer` EXTERNAL-IP Pending | LB/cloud controller, quota, policy/provider lỗi | Service events, cloud/LB operator logs |
| App mất client IP gốc | `externalTrafficPolicy: Cluster`/SNAT/LB proxy | Packet path, proxy headers và trust policy |
| Lỗi chỉ khi packet lớn | MTU/CNI path hoặc TLS/proxy | Direct PodIP cross-node, MTU và dataplane |
| Rollout app đổi cổng làm Service chập chờn | targetPort dạng số cũ hoặc tên cổng không nhất quán | PodSpec từng version, named ports, EndpointSlice |

### 13.2. Quy trình từ ứng dụng ra ngoài

1. **Ứng dụng:** Nginx/API có listen trên đúng port và địa chỉ không? Log/probes có lỗi không?
2. **Pod IP:** có PodIP, Pod Ready và kết nối trực tiếp tới `PodIP:targetPort` được không?
3. **Service selector và EndpointSlice:** có endpoint Ready, đúng port/protocol và backend mong muốn không?
4. **Service port:** client có gọi đúng `ClusterIP:port` hoặc `service-name:port` không?
5. **DNS:** Service name có resolve đúng địa chỉ/namespace không? Nếu direct VIP hoạt động nhưng name lỗi, tập trung DNS.
6. **NodePort/external policy:** nếu truy cập ngoài, có route tới NodeIP, firewall cho phép và nodePort đúng không? `Cluster` hay `Local`?
7. **LoadBalancer/Ingress/Gateway:** nếu có, kiểm tra health checks, listener, route backend Service port và TLS/HTTP policy.
8. **Quan sát lại sau thay đổi:** xác nhận backend Ready, error rate, latency, routes qua nhiều node và không tạo NodePort dư thừa.

### 13.3. Đừng chỉ dùng ping để kiểm tra port TCP

ICMP có thể bị firewall/NetworkPolicy chặn hoặc xử lý khác traffic TCP; một Pod có thể không trả lời ping nhưng HTTP vẫn hoạt động. Kiểm tra đúng **protocol + IP + port** của ứng dụng, ví dụ HTTP qua `wget/curl`. Đồng thời một HTTP 404/503 cho biết đường kết nối có thể đã tới ứng dụng/proxy, khác lỗi TCP timeout.

### 13.4. Không kết luận từ process LISTEN trên node

Service NodePort/ClusterIP có thể được thực thi bởi iptables/IPVS/nftables/eBPF mà không có một userspace process bind đúng NodePort. Do đó `netstat`/`ss` trên node không là phép thử duy nhất để xác định Service hoạt động. Ưu tiên API Service/EndpointSlice, connectivity test đúng đường và logs của dataplane đã xác định.

## 14. An toàn khi mở NodePort/LoadBalancer

NodePort có thể tăng bề mặt tấn công vì một Service được công bố qua các node có đường mạng phù hợp. Với ứng dụng production:

- **Chỉ mở khi cần:** ứng dụng nội bộ nên mặc định dùng ClusterIP và Service DNS.
- **Xác định trust boundary:** NodeIP private/public, routing, firewall/security groups, VPN, nodePortAddresses và clients được phép truy cập.
- **Không coi port mở là auth:** ứng dụng vẫn cần authentication, authorization, TLS/mTLS theo tính chất dữ liệu.
- **Không dùng NodePort thay WAF/Gateway:** nếu cần HTTP hostname/path/TLS policies, dùng controller lớp ứng dụng phù hợp.
- **Giới hạn traffic:** NetworkPolicy ingress/egress nếu CNI hỗ trợ enforcement; song không nhầm NetworkPolicy với host firewall hay cloud SG.
- **Quản lý TLS rõ ràng:** Service `port:443` chỉ là số cổng; **không tự bật TLS**. TLS phải được terminate ở app, proxy hoặc Gateway/Ingress theo kiến trúc.
- **Tách metrics/admin ports:** không phơi lộ cổng quản trị, debug hay metrics không có bảo vệ qua NodePort công khai.
- **Bảo vệ kube-system:** đừng chỉnh/xóa kube-proxy hoặc CNI DaemonSet để “reset Service” nếu không có runbook hạ tầng.
- **Theo dõi thay đổi:** review Service `type`, `nodePort`, `externalTrafficPolicy`, `externalIPs` và các LB annotations trong GitOps/admission.
- **Dự trù capacity:** `Local` cần endpoint local và cơ chế LB health checks; `Cluster` có thể thêm hop liên node, ảnh hưởng source IP và latency.

### 14.1. externalIPs không phải NodePort

`spec.externalIPs` cho phép Service được truy cập qua một hoặc nhiều IP bên ngoài **nếu mạng của cluster đã định tuyến IP đó tới node**. Kubernetes không tự cấp hay quảng bá địa chỉ externalIPs như cách một LB controller có thể làm. Trường này có thể tạo lỗ hổng routing/tenant isolation nếu không được admission kiểm soát; không dùng nó thay NodePort/LoadBalancer một cách tùy tiện.

### 14.2. Dual-stack và địa chỉ IPv6

Service có thể hỗ trợ IPv4, IPv6 hoặc dual-stack theo `ipFamilyPolicy`/`ipFamilies` và khả năng cluster. Khi client gọi IPv6 literal phải dùng dấu ngoặc vuông trong URL, ví dụ `http://[2001:db8::10]:8080/`. NodePort, firewall, DNS A/AAAA, CNI và dataplane cần hỗ trợ IP family được sử dụng. Không suy rằng vì IPv4 NodePort hoạt động nên IPv6 cũng được mở.

## 15. Case study: Service DNS đúng, NodePort một node không hoạt động

**Bối cảnh:** Deployment `checkout` có hai replicas và chỉ nằm trên node A, vì Pod node affinity hoặc tài nguyên. Service `checkout` là NodePort, `port: 8080`, `targetPort: 8081`, `nodePort: 31500`, `externalTrafficPolicy: Local`.

Triệu chứng:

~~~text
Pod backend:
  checkout-a → node A, listen 8081, Ready=True
  checkout-b → node A, listen 8081, Ready=True

Service:
  ClusterIP:8080 → OK khi gọi trong cluster
  NodeA:31500    → OK
  NodeB:31500    → TIMEOUT / không phục vụ
~~~

### Phân tích

DNS và ClusterIP hoạt động, `targetPort` đã trỏ đúng process 8081 và EndpointSlice có backend Ready. `externalTrafficPolicy: Local` khiến node B **không chọn endpoint ở node A**. Nếu không có backend local, NodePort trên B có thể không phục vụ traffic; đó là hành vi mong đợi của chính sách.

**Hướng xử lý tùy mục tiêu:**

1. Nếu không cần giữ source IP, cân nhắc `externalTrafficPolicy: Cluster` để traffic vào B có thể tới backend A, sau khi đánh giá SNAT/cross-node hop.
2. Nếu cần `Local`, phân bố replica trên các node được LB dùng, và cấu hình LB health checks không gửi traffic tới node thiếu endpoint local.
3. Đừng tăng `nodePort` hoặc đổi `targetPort` khi nguyên nhân là **không có endpoint local trên B**.
4. Kiểm chứng qua `get pods -o wide`, EndpointSlice, Service policy và connectivity từ đúng điểm vào; theo dõi source IP thực ở app/proxy.

### Một case khác: sai targetPort trong rolling update

Service `port:8080,targetPort:8081`; app v1 listen 8081 nhưng app v2 chuyển sang 9090. Trong giai đoạn v1/v2 cùng Ready, client có thể gặp **lỗi không liên tục** khi backend v2 được chọn. Đặt tên container port thống nhất `app-http` và dùng `targetPort: app-http` là một giải pháp nếu controllers/EndpointSlices và ứng dụng đã cấu hình đúng. Dù vậy vẫn cần readiness thực sự kiểm tra listener của version tương ứng.

## 16. Câu hỏi tự kiểm tra

**1. Service có `port: 8080`, `targetPort: 80`; client nội bộ gọi port nào?**  
Gọi **8080** trên tên/ClusterIP của Service. Backend nhận traffic tại Pod IP port 80.

**2. NodePort 31080 có nghĩa app phải listen 31080 trong container?**  
Không. Client ngoài gọi `NodeIP:31080`, nhưng backend nhận trên `targetPort`, ví dụ 80.

**3. Khai báo `containerPort: 9090` có tự làm ứng dụng listen 9090 không?**  
Không. Nó là metadata và tên cổng cho mapping; process cần tự bind/listen.

**4. Nếu Service bỏ `targetPort`, đích mặc định là gì?**  
Thông thường **bằng `port`**. Không tự chuyển sang cổng trong containerPort nếu khác số.

**5. Service NodePort có còn ClusterIP để Pod nội bộ truy cập không?**  
Thông thường có. Pod gọi `ServiceIP:port`, còn client có route tới node gọi `NodeIP:nodePort`.

**6. DNS lookup `web` có trả số `nodePort` không?**  
Không. DNS A/AAAA của ClusterIP Service trả địa chỉ. SRV record cho named ports diễn tả Service port chứ không biến NodePort thành DNS port mặc định.

**7. Vì sao Service selector sai nhưng `kubectl get svc` vẫn có ClusterIP?**  
ClusterIP thuộc Service object; selector sai khiến không có endpoint mong muốn, nhưng không làm Service IP tự biến mất.

**8. Một Pod Running nhưng Ready=False có chắc được Service chọn làm backend không?**  
Không. Trong semantics mặc định, readiness ảnh hưởng EndpointSlice endpoint readiness; policy đặc biệt như publishNotReadyAddresses có thể khác.

**9. `targetPort: web-http` dùng để làm gì?**  
Kubernetes resolve tên container port `web-http` trong từng backend Pod thành cổng số; các version Pod có thể dùng số khác nhau nhưng cùng tên.

**10. Với `externalTrafficPolicy: Local`, NodePort trên node không có Pod backend local có hoạt động không?**  
Thường không phục vụ traffic cho Service đó. Cần LB chỉ gửi tới node có endpoint local hoặc đổi policy theo mục tiêu.

**11. `externalTrafficPolicy: Cluster` có bảo đảm backend luôn thấy IP client công khai gốc không?**  
Không. Packet có thể qua SNAT/LB/proxy và thay đổi source IP tùy dataplane.

**12. Một Service LoadBalancer có bắt buộc luôn có NodePort?**  
Không. Mặc định thường cấp NodePort, nhưng một số implementation có thể dùng `allocateLoadBalancerNodePorts: false` khi LB không cần NodePort.

**13. Vì sao `kubectl port-forward service/web 8080:8080` không chứng minh NodePort hoạt động?**  
Port-forward dùng đường kết nối qua API/kubelet, khác đường client đến `NodeIP:nodePort`, firewall và external policy.

**14. HTTP app listen 80, Service `port:8080,targetPort:9999`, EndpointSlice vẫn có Pod addresses. Request có thành công không?**  
Thường không, vì dataplane gửi tới PodIP:9999 mà app không listen. Selector đúng không cứu được targetPort sai.

**15. Vì sao không nên mở NodePort trực tiếp cho metrics/admin endpoint?**  
Nó có thể phơi lộ endpoint trên các node và vượt phạm vi mạng dự định; cần ClusterIP, RBAC/auth, policy/firewall và kiến trúc truy cập phù hợp.

**16. Một HTTPRoute/Gateway backend tham chiếu port 8080 của Service, app listen 80. BackendRef ghi 8080 hay 80?**  
Theo API backend Service port, ghi **8080**. Service chịu trách nhiệm mapping sang `targetPort:80`.

## 17. Checklist và tài liệu tham khảo

| Cần kiểm tra | Trường/lệnh hoặc nguyên tắc |
| --- | --- |
| Service port client nội bộ dùng | `Service.spec.ports[].port` |
| Port backend Pod dùng | `Service.spec.ports[].targetPort` |
| Cổng client tới node dùng | `Service.spec.ports[].nodePort` khi phù hợp Service type |
| Tên cổng app trong Pod | `Pod.spec.containers[].ports[].name` |
| Cổng mô tả trong PodSpec | `containerPort` không tự tạo listener |
| Port trên node gắn với một Pod | `hostPort`, khác NodePort |
| Cổng được cấp tự động | `kubectl get svc -o jsonpath='{.spec.ports[0].nodePort}'` |
| Backend nào đang phục vụ | `EndpointSlice` theo label `kubernetes.io/service-name` |
| Pod nào được selector chọn | `Service.spec.selector` so với Pod labels |
| DNS Service | `service.namespace.svc` và cluster DNS |
| Cổng DNS SRV | Named Service ports; không phải NodePort |
| Điều kiện endpoint | Pod readiness, EndpointSlice `conditions` |
| Phạm vi chuyển traffic ngoài | `externalTrafficPolicy: Cluster/Local` |
| Hạn chế NodePort address | nodePortAddresses/dataplane configuration |
| Kiểm tra Service | `kubectl get/describe svc` |
| Kiểm tra direct Pod | `PodIP:targetPort` với công cụ đúng protocol |
| Kiểm tra load balancer | Service events, LB controller/provider health |
| Mặc định an toàn cho app nội bộ | `type: ClusterIP`; không mở NodePort khi không cần |

Tài liệu chính thức để đối chiếu với phiên bản Kubernetes và Service dataplane thực tế:

- [Service](https://kubernetes.io/docs/concepts/services-networking/service/) — Service types, `port`, `targetPort`, `nodePort`, named ports và load balancers.
- [EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/) — endpoint IP/port, conditions và controller integration.
- [DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/) — A/AAAA, SRV, namespaced names và headless Services.
- [Virtual IPs and Service Proxies](https://kubernetes.io/docs/reference/networking/virtual-ips/) — Service virtual IP/dataplane, kube-proxy modes và NodePort considerations.
- [Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/) — backend Service port và L7 routing.
- [Gateway API](https://gateway-api.sigs.k8s.io/) — Gateway/HTTPRoute và Service backendRefs.
- [Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — kiểm soát ingress/egress theo Pod/protocol/port.
- [Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — readiness và graceful termination ảnh hưởng endpoint availability.

**Kết luận:** `port` là cổng client gọi trên **Service**, `targetPort` là cổng **ứng dụng trong Pod** mà lưu lượng được chuyển tới, còn `nodePort` là cổng trên **node** để tiếp nhận traffic ngoài cluster khi Service type và dataplane cho phép. Để vận hành an toàn, phải kiểm chứng **app listener → Pod IP → EndpointSlice/readiness → Service port → DNS → NodePort/LB/Gateway**, đồng thời kiểm soát firewall, exposure và `externalTrafficPolicy`. Hiểu đúng từng lớp giúp triển khai, cập nhật, giám sát và khắc phục sự cố Service có căn cứ mà không cần mở những cổng không mong muốn.
