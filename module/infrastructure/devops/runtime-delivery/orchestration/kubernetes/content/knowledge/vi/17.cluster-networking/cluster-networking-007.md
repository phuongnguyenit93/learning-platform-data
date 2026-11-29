# Vai trò kube-proxy hoặc dataplane thay thế khi chuyển tiếp Service

## Mục tiêu bài học

Khi một Pod gọi `http://orders-api:8080` trong Kubernetes, tên `orders-api` thường được DNS phân giải thành **ClusterIP của Service**. Nhưng địa chỉ đó không nhất thiết nằm trên một card mạng thực, và không có process HTTP tên `Service` đang lắng nghe để tự chuyển tiếp request. Ai biến một kết nối tới địa chỉ Service thành kết nối tới **Pod backend** đang sẵn sàng?

Trong nhiều cluster, đó là vai trò của **kube-proxy**, một thành phần theo dõi Service và EndpointSlice rồi cấu hình dataplane của Node. Trong những cluster khác, **một dataplane thay thế** (chẳng hạn hệ thống dựa trên eBPF) thực hiện chức năng tương đương mà không chạy kube-proxy hoặc không dựa vào cùng tập quy tắc iptables/IPVS/nftables.

Bài học này tập trung vào **đường đi thực tế của gói tin và trách nhiệm của từng thành phần**, thay vì coi Service là “một load balancer bí ẩn”.

Sau bài học, bạn có thể:

1. Mô tả được sự khác nhau giữa **Service API object**, **Service VIP/ClusterIP**, **EndpointSlice**, **kube-proxy** và **Pod IP**.
2. Vẽ và giải thích đường đi `client Pod → DNS → ClusterIP:port → backend Pod IP:targetPort`.
3. Hiểu kube-proxy thường **lập trình quy tắc trong kernel** để chuyển tiếp; nó không nhất thiết xử lý từng gói tin trong userspace.
4. Phân biệt những cơ chế dataplane thường gặp: **iptables**, **IPVS**, **nftables** và **eBPF-based replacement**, cùng các giới hạn khi so sánh.
5. Giải thích cơ bản về **DNAT**, trường hợp **SNAT/masquerade**, **conntrack**, sự ổn định của một kết nối TCP và phân phối kết nối giữa backend.
6. So sánh cách Service loại `ClusterIP`, `NodePort`, `LoadBalancer`, `ExternalName` và **headless** tham gia dataplane.
7. Hiểu ảnh hưởng của readiness, EndpointSlice conditions, `externalTrafficPolicy`, `internalTrafficPolicy` và session affinity tới lựa chọn backend.
8. Phân biệt trách nhiệm **CNI/Pod networking**, **CoreDNS**, **Ingress/Gateway**, **cloud load balancer**, **kube-proxy** và NetworkPolicy.
9. Chẩn đoán lỗi Service theo từng lớp mà không nhầm DNS, app readiness, selector, network policy hoặc dataplane.
10. Thực hành trên **kind** với hai backend: tạo Service, kiểm tra EndpointSlice, gọi qua tên DNS và ClusterIP, đổi selector để thấy không có backend, phục hồi và dọn lab an toàn.

**Bối cảnh module:** Đây là bài thuộc chương *Mạng trong cụm*, trong module Kubernetes về điều phối Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC và autoscaling. Các ví dụ nhấn mạnh **trạng thái mong muốn**: API object mô tả điều cần đạt, controller và dataplane trên Node liên tục đối soát để hiện thực hóa nó.

**Giới hạn:** Bài không yêu cầu thay dataplane của cluster đang chạy, vô hiệu hóa kube-proxy, chỉnh iptables hay cài plugin eBPF. Những thao tác này có thể làm toàn bộ traffic Service ngừng hoạt động. Lab chỉ dùng tài nguyên riêng trong một cluster kind do bạn sở hữu.

## 1. Vì sao Service cần cơ chế chuyển tiếp?

Hãy xem một Deployment có ba Pod:

```text
Service orders-api
  DNS: orders-api.shop.svc.cluster.local
  ClusterIP: 10.96.45.20 (ví dụ)
  port: 8080

Pod orders-abc    IP: 10.244.1.17:8080
Pod orders-def    IP: 10.244.2.31:8080
Pod orders-ghi    IP: 10.244.3.25:8080
```

IP của Pod có thể thay đổi khi replica được thay thế hoặc reschedule. Trong khi đó, các client muốn gọi **một địa chỉ ổn định**. Service cung cấp giao diện logic đó.

Nhưng ClusterIP `10.96.45.20` chỉ là một địa chỉ ảo trong phạm vi mạng Service của cluster. Khi một Pod gửi TCP SYN tới `10.96.45.20:8080`, hệ thống mạng phải:

- Nhận ra đích là một Service mà cluster quản lý.
- Biết Service hiện có những backend nào đủ điều kiện.
- Chọn một backend theo cơ chế/cấu hình dataplane.
- Chuyển tiếp packet tới Pod IP và target port thích hợp.
- Bảo đảm luồng phản hồi được xử lý đúng để client nhìn thấy kết nối nhất quán.
- Thích nghi khi Pod mới Ready, Pod cũ NotReady hoặc EndpointSlice thay đổi.

**Service API không tự chuyển packet.** Thành phần hiện thực hóa Service và kernel/network dataplane cần làm việc với nhau.

### 1.1. Tách ba khái niệm: danh tính, khám phá, chuyển tiếp

| Lớp | Thành phần thường liên quan | Câu hỏi được trả lời |
|---|---|---|
| Danh tính logic | Service object, namespace, port | “Ứng dụng này có tên Service nào?” |
| Khám phá | CoreDNS, Service/EndpointSlice | “Tên `orders-api` phân giải ra địa chỉ gì?” |
| Chuyển tiếp | kube-proxy hoặc dataplane thay thế, kernel, CNI | “Packet đến địa chỉ Service được đưa tới backend nào?” |

CoreDNS không phải proxy TCP cho mọi Service thông thường. Kube-proxy cũng **không phải DNS server** giải tên `orders-api` cho client. Hai khâu nối tiếp nhưng có thể bị lỗi độc lập.

### 1.2. Ví dụ với địa chỉ IP đã biết

Giả sử Pod gọi trực tiếp `10.96.45.20:8080` và ứng dụng vẫn trả lời. Điều đó chứng minh luồng dataplane Service có thể hoạt động **ngay cả khi truy vấn DNS bị lỗi**. Ngược lại, DNS trả đúng ClusterIP chưa chứng minh Service có endpoint, ứng dụng Ready hoặc packet tới được backend.

Vì vậy, bước chẩn đoán hiệu quả là **tách bài toán DNS khỏi bài toán Service VIP** trước khi suy luận lỗi.

## 2. Các đối tượng Kubernetes tham gia đường đi

### 2.1. Service: giao diện và chính sách truy cập

Ví dụ:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: shop
spec:
  type: ClusterIP
  selector:
    app: orders-api
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: http
```

API server cấp cho Service một `spec.clusterIP` (trừ các loại/cách cấu hình không có ClusterIP) và lưu các trường như selector, port, protocol, sessionAffinity, traffic policies.

Đọc kỹ:

- `metadata.name` cùng namespace giúp tạo tên DNS Service.
- `spec.selector` xác định Pod backend theo labels khi Service có selector.
- `ports[].port` là cổng client gọi trên Service.
- `ports[].targetPort` là cổng trên backend; có thể là số hoặc **tên cổng container** như `http`.
- `protocol` thường là TCP hoặc UDP; một số cluster/hệ sinh thái còn hỗ trợ SCTP nếu được bật.

**Không phải lúc nào `port` và `targetPort` cũng giống nhau.** Dataplane phải chuyển tới đúng cổng đích được giải quyết theo EndpointSlice.

### 2.2. Pod: backend thực sự xử lý request

Pod có:

```yaml
metadata:
  labels:
    app: orders-api
spec:
  containers:
    - name: api
      image: example.invalid/orders:1.0
      ports:
        - name: http
          containerPort: 8080
```

Đây là trích minh họa, image placeholder. Cấu hình Service chọn Pod theo label nhưng **label không chứng minh process đang mở cổng**. Readiness probe là tín hiệu giúp các controller biết Pod có sẵn sàng phục vụ hay chưa.

### 2.3. EndpointSlice: tập đích và điều kiện endpoint

Một Service có selector thường được controller quản lý tạo/cập nhật **EndpointSlice** với các địa chỉ backend, cổng và điều kiện. Trích minh họa:

```yaml
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata:
  name: orders-api-example
  namespace: shop
  labels:
    kubernetes.io/service-name: orders-api
addressType: IPv4
ports:
  - name: http
    protocol: TCP
    port: 8080
endpoints:
  - addresses: ["10.244.1.17"]
    conditions:
      ready: true
    targetRef:
      kind: Pod
      name: orders-abc
  - addresses: ["10.244.2.31"]
    conditions:
      ready: true
    targetRef:
      kind: Pod
      name: orders-def
```

**Không apply thủ công object EndpointSlice minh họa này cho Service có selector.** Trong thực tế các EndpointSlice do controller tạo có thêm labels/metadata và được cập nhật tự động. Khi muốn sửa backend của Service có selector, sửa workload/selector/Pod readiness, không đấu với EndpointSlice controller.

EndpointSlice có thể mô tả các điều kiện `ready`, `serving` và `terminating`; cách dataplane chọn endpoint phụ thuộc quy tắc Service, tình trạng endpoint và implementation. `ready=true` thường chỉ ra endpoint đủ điều kiện phục vụ lưu lượng, nhưng còn ngoại lệ do chính sách như `publishNotReadyAddresses` và hành vi xử lý endpoint đang kết thúc.

### 2.4. kube-proxy: người hiện thực hóa Service trên Node

Ở kiến trúc phổ biến, **kube-proxy** là thành phần theo dõi Service và EndpointSlice qua Kubernetes API rồi **lập trình dataplane trên Node** để tạo các đường chuyển tiếp Service.

Kube-proxy thường chạy như một DaemonSet trên Node đủ điều kiện. Tùy chế độ, nó cấu hình kernel tables/rules/virtual services; **đa số packet dữ liệu không đi xuyên qua process kube-proxy ở userspace**. Process này quản lý cấu hình, còn kernel xử lý packet theo cấu hình đó.

Một cluster có thể thay kube-proxy bằng dataplane khác. Lúc ấy **không thấy kube-proxy DaemonSet không tự chứng minh Service hỏng**; cần biết cluster có implementation nào đang chịu trách nhiệm Service routing.

### 2.5. CNI: xây dựng khả năng kết nối Pod-to-Pod

**CNI plugin** trong Kubernetes giúp cấp/cấu hình mạng Pod theo hệ sinh thái thực thi của cluster, ví dụ địa chỉ Pod, route, interface và các cơ chế nền tảng liên quan.

Kube-proxy hoặc Service dataplane cần đường mạng **Pod IP → Pod IP** hoạt động để packet đã chọn backend đến được đích. Nhưng **kube-proxy không phải CNI**, và **CNI không đồng nghĩa luôn thay kube-proxy**. Một số sản phẩm CNI cung cấp luôn Service dataplane, trong khi sản phẩm khác chỉ cung cấp Pod networking hoặc NetworkPolicy và vẫn dùng kube-proxy.

## 3. Đường đi cơ bản: client gọi ClusterIP

Xét một client Pod muốn gọi `http://orders-api.shop.svc.cluster.local:8080`.

```mermaid
flowchart LR
    C["Client Pod<br/>10.244.1.50"] -->|"1. DNS query"| DNS["CoreDNS"]
    DNS -->|"2. Service ClusterIP<br/>10.96.45.20"| C
    C -->|"3. TCP tới 10.96.45.20:8080"| DP["Node Service dataplane<br/>kube-proxy rules hoặc eBPF"]
    ES["EndpointSlice<br/>ready backend Pod IP:port"] -.->|"Theo dõi và lập trình"| DP
    DP -->|"4. Chọn endpoint,<br/>chuyển tiếp packet"| B["Backend Pod<br/>10.244.2.31:8080"]
    B -->|"5. Response qua đường mạng"| DP
    DP -->|"6. Kết nối được khôi phục<br/>theo flow/NAT state"| C
```

**Lưu ý:** Mũi tên qua hộp dataplane là **mô hình logic**. Nó không có nghĩa packet luôn đi vào kube-proxy process, hay packet phản hồi luôn phải quay đúng qua cùng một tiến trình. Các triển khai khác nhau có thể dùng NAT, direct routing, socket load balancing, DSR hoặc đường xử lý khác.

### 3.1. Bước 1 — DNS phân giải tên Service

Trong trường hợp Service `ClusterIP` thông thường, cluster DNS thường trả địa chỉ ClusterIP theo IP family của Service:

```text
orders-api.shop.svc.cluster.local
    A    10.96.45.20   # chỉ minh họa
```

Ở namespace `shop`, client có thể gọi tên ngắn `orders-api` nhờ search domain trong `/etc/resolv.conf`. Tên và cluster domain thực tế có thể khác; **`cluster.local` không bắt buộc trong mọi cluster**.

DNS server ở giai đoạn này **không nhất thiết chọn Pod backend**. Nó cung cấp địa chỉ Service. Nếu Service có ClusterIP, packet tiếp theo sẽ do Service dataplane xử lý.

### 3.2. Bước 2 — Packet hướng tới VIP

Client mở một kết nối TCP từ địa chỉ/port nguồn của nó tới `10.96.45.20:8080`. Trên đường egress/ingress mà implementation sử dụng, luật dataplane nhận biết tuple đích thuộc Service và tìm backend hiện có.

ClusterIP thường không phải IP cần gán trực tiếp lên một NIC thông thường như địa chỉ host; nó là địa chỉ ảo được dataplane nhận diện trong phạm vi cluster theo cách implementation.

### 3.3. Bước 3 — Chọn backend

Giả sử EndpointSlice có hai endpoint Ready:

```text
10.244.1.17:8080
10.244.2.31:8080
```

Dataplane chọn một backend dựa trên quy tắc, mode, traffic policy và thuật toán implementation. Kết quả cho một kết nối có thể là `10.244.2.31:8080`.

Đây thường là **cân bằng ở mức flow/kết nối**, không phải HTTP reverse proxy hiểu URL, cookie, header hay request body. Một kết nối HTTP keep-alive có thể gửi nhiều request tới **cùng một backend**, ngay cả khi Service có nhiều endpoint.

### 3.4. Bước 4 — Kết nối tới Pod IP

Dataplane chuyển hướng/định tuyến gói tới Pod IP đã chọn. Hạ tầng CNI và routing giữa Node chịu trách nhiệm giúp IP backend có thể đạt tới.

Nếu backend nằm trên Node khác, packet cần mạng liên Node. Nếu hai Pod cùng Node, đường đi có thể hoàn toàn nội bộ Node. Node placement, overlay/underlay, VXLAN, BGP, routing hay eBPF phụ thuộc CNI/cluster.

### 3.5. Bước 5 — Response và trạng thái kết nối

Với cơ chế NAT thông dụng, kernel sử dụng **connection tracking (conntrack)** hoặc trạng thái flow tương đương để packet chiều phản hồi xuất hiện nhất quán với kết nối mà client đã mở.

Client tin rằng nó nói chuyện với Service VIP, trong khi endpoint thực sự là Pod. Việc đổi endpoint giữa chừng cho một kết nối TCP đã thiết lập có thể phá kết nối; **thay đổi EndpointSlice không tự di chuyển một TCP session cũ sang Pod mới**.

## 4. kube-proxy thực hiện chức năng gì, và không làm gì?

### 4.1. Vòng điều khiển Service trên Node

Kube-proxy thông thường:

1. Kết nối API server với quyền phù hợp.
2. Theo dõi Service, EndpointSlice và các trạng thái cần thiết.
3. Tính trạng thái mong muốn của các tuyến chuyển tiếp Service trên Node.
4. Cấu hình/cập nhật kernel dataplane theo proxy mode được chọn.
5. Duy trì đồng bộ khi Service được tạo, xóa, port thay đổi hoặc backend Ready/NotReady.

Đó là một **vòng đối soát** giữa Kubernetes API và cấu hình mạng trên mỗi Node. Bất kỳ khác biệt nào có thể tạo ra giai đoạn hội tụ không tức thì.

### 4.2. Kube-proxy không phải HTTP proxy

Đừng nhầm `kube-proxy` với nginx/Envoy:

| Thuộc tính | kube-proxy / Service L4 dataplane thông thường | HTTP reverse proxy / Ingress / Gateway |
|---|---|---|
| Nhìn vào HTTP Host/path/header để route | Không phải chức năng mặc định | Có thể có, tùy sản phẩm |
| Chuyển tiếp theo Service IP, protocol, port | Có | Có thể làm phần frontend/backend theo thiết kế |
| Theo dõi EndpointSlice/Service | Có hoặc qua controller tích hợp | Tùy implementation |
| Terminate TLS, xử lý cookie, auth HTTP | Không phải nhiệm vụ kube-proxy | Có thể có |
| Thường xử lý ở mức | L3/L4, kernel/flow | L4/L7 và thường có process proxy chuyên biệt |

Một Service có thể truyền TCP tới backend chạy HTTPS, nhưng **Service L4 không tự giải mã TLS** để đọc HTTP header. Nếu cần route theo host/path, dùng Ingress/Gateway hoặc proxy/application phù hợp.

### 4.3. Kube-proxy không thay thế health check ứng dụng

Kube-proxy thông thường không tự HTTP GET `/health` trên mọi backend để quyết định ứng dụng có khỏe hay không. Nó tiêu thụ thông tin Service/EndpointSlice; Kubernetes readiness probes, Pod conditions và controller liên quan cung cấp tín hiệu backend nào đủ điều kiện.

Một ứng dụng **trả 500 nhưng readiness vẫn true** có thể tiếp tục được chọn làm endpoint. Đó có thể là lỗi thiết kế readiness/application, không phải bug kube-proxy.

### 4.4. Kube-proxy không cung cấp tất cả tính năng network

Kube-proxy không tự:

- Cấp Pod IP hoặc thiết lập toàn bộ kết nối Pod-to-Pod.
- Trả DNS record Service cho client.
- Thực thi một chính sách NetworkPolicy đầy đủ nếu CNI không cung cấp enforcement.
- Tạo cloud load balancer công khai hoặc một DNS public name.
- Quyết định ServiceAccount/RBAC của ứng dụng hay xác thực người dùng.
- Đảm bảo database replica đồng bộ, trạng thái leader hoặc ứng dụng có thể xử lý request.

Vì vậy khi Service lỗi, không nên mặc định khởi động lại kube-proxy là bước đầu tiên.

## 5. Dataplane kiểu iptables, IPVS và nftables

Kube-proxy có thể lập trình mạng Linux bằng nhiều mode tùy phiên bản Kubernetes, hệ điều hành và cấu hình cluster. Không nên suy rằng mọi cluster đều có cùng rule chain hoặc cùng dạng xử lý.

### 5.1. Mode iptables

Ở mode **iptables**, kube-proxy quan sát Service/EndpointSlice rồi tạo các quy tắc netfilter trong kernel để nhận diện traffic tới Service và chuyển hướng tới endpoint.

Mô hình đơn giản:

```text
Packet tới ClusterIP:port
  -> luật thuộc nhánh Service
  -> chọn một endpoint phù hợp
  -> DNAT tới PodIP:targetPort
  -> route qua mạng Pod
```

Các chi tiết thường gặp:

- Quy tắc được thiết lập và cập nhật khi Service/backend thay đổi.
- Packet thực tế được xử lý trong kernel theo các rule; không cần chuyển mỗi packet qua process kube-proxy.
- Các luồng TCP/UDP được hưởng cơ chế NAT/conntrack thích hợp.
- Tên chain nội bộ, cách tạo luật và thuật toán chọn backend là chi tiết triển khai, **không nên viết công cụ vận hành phụ thuộc cứng vào chúng**.

Ưu điểm: dựa trên cơ chế Linux phổ biến, đã được sử dụng rộng rãi. Một số nhược điểm ở quy mô lớn có thể liên quan số lượng rule, thời gian đồng bộ khi endpoint nhiều và khả năng quản lý rule tùy thiết kế/phiên bản. Tuy nhiên, **không thể kết luận mode iptables luôn chậm hơn mọi mode khác** nếu chưa đo workload cụ thể.

### 5.2. Mode IPVS

**IP Virtual Server (IPVS)** là khả năng L4 load balancing của kernel Linux. Trên các phiên bản/cấu hình kube-proxy có hỗ trợ, kube-proxy có thể dùng IPVS để biểu diễn **virtual service và real server/backend**, với các cơ chế kết hợp cho NodePort/masquerade và xử lý liên quan.

Mô hình:

```text
Service VIP:port
  -> IPVS virtual service
      -> backend Pod A
      -> backend Pod B
      -> backend Pod C
```

Đừng coi IPVS là “kube-proxy được viết lại hoàn toàn”: vẫn có những phần tích hợp kernel/routing/netfilter và phải khớp với CNI, giao thức, Service semantics của cluster.

**Khả năng hỗ trợ, khuyến nghị và vòng đời IPVS mode có thể thay đổi theo phiên bản Kubernetes.** Khi làm việc với cluster thật, kiểm tra tài liệu phiên bản và nhà cung cấp; không tự chuyển proxy mode chỉ vì nghe nói IPVS có hiệu năng tốt.

### 5.3. Mode nftables

**nftables** là hạ tầng packet filtering/NAT hiện đại trên Linux. Những phiên bản Kubernetes và môi trường phù hợp có thể triển khai kube-proxy với chế độ nftables, dùng rule set do kube-proxy quản lý thay vì cách tổ chức chain iptables cũ.

Điều cần hiểu:

- Chức năng logic vẫn là hiện thực hóa Service VIP/port tới các endpoint phù hợp.
- Rule syntax và cấu trúc dữ liệu **khác iptables**; một lệnh grep chain `KUBE-SVC-*` có thể không cho thấy thực tế của dataplane nftables.
- Hành vi về localhost NodePort, firewall, masquerade, conntrack, kernel requirement và các flag có thể khác giữa mode/phiên bản.
- Không chuyển từ iptables sang nftables trong production mà chưa đánh giá tương thích CNI, firewall, chính sách bảo mật và kiểm thử traffic.

Nói cách khác, **kube-proxy có thể vẫn chạy nhưng không dùng những luật iptables mà bạn quen nhìn**.

### 5.4. Bảng so sánh ở mức khái niệm

| Tiêu chí | iptables | IPVS | nftables |
|---|---|---|---|
| Công nghệ kernel chủ đạo | Netfilter iptables | IPVS virtual service, phối hợp cơ chế khác | nftables/netfilter |
| kube-proxy làm gì? | Tạo/cập nhật rule | Tạo/cập nhật virtual service và backend | Tạo/cập nhật nftables ruleset |
| Chuyển tiếp từng packet ở userspace kube-proxy? | **Không**, chủ yếu kernel | **Không**, chủ yếu kernel | **Không**, chủ yếu kernel |
| Quan sát cấu hình | Công cụ iptables/netfilter phù hợp | Công cụ IPVS/netfilter phù hợp | Công cụ nftables phù hợp |
| Tính khả dụng | Tùy cluster/phiên bản | Tùy cluster/phiên bản | Tùy cluster/phiên bản |
| Điều phải kiểm chứng | Service semantics, rule sync, NAT | Support lifecycle, thuật toán, kernel/IPVS setup | Kernel/support, firewall, mode-specific differences |

**Không có một mode tốt nhất cho mọi cluster.** Những so sánh benchmark cần cùng workload, số Service/EndpointSlice, kernel/CNI và điều kiện traffic; trong lớp học, ưu tiên hiểu trách nhiệm của dataplane.

### 5.5. Vì sao xem iptables không đủ để chẩn đoán mọi cluster?

Giả sử một kỹ sư kiểm tra:

```text
iptables -t nat ...
```

và không thấy rule Kubernetes. Điều này có **ít nhất ba** khả năng:

1. Cluster dùng một mode kube-proxy khác, ví dụ nftables.
2. Cluster dùng dataplane thay thế như eBPF.
3. Kỹ sư đang kiểm tra sai Node, namespace mạng, quyền đọc hoặc backend chưa được lập trình như mong đợi.

Đừng suy ra ngay “Service chưa tồn tại”. Trước tiên hãy tìm hiểu **dataplane thực tế** của cluster, trạng thái Service và EndpointSlice, rồi chọn công cụ kiểm tra đúng.

Việc xem kernel rules, conntrack table hay eBPF maps trên Node thường đòi quyền hệ thống cao và có thể làm lộ dữ liệu vận hành. Bài lab cơ bản không cần làm; ở production nên thực hiện qua đội nền tảng và runbook được phê duyệt.

## 6. DNAT, SNAT, conntrack và sự ổn định của kết nối

### 6.1. DNAT: đổi đích từ Service VIP sang backend

**Destination NAT (DNAT)** thay đổi thông tin đích để packet hướng tới Pod backend. Minh họa một TCP connection:

```text
Client tạo kết nối:
  src = 10.244.1.50:52314
  dst = 10.96.45.20:8080        (Service VIP)

Sau lựa chọn backend và DNAT (mô hình thường gặp):
  src = 10.244.1.50:52314
  dst = 10.244.2.31:8080        (backend Pod)
```

Địa chỉ/port chỉ là ví dụ. Trong một số dataplane thay thế, việc chọn backend có thể xảy ra ở socket hook hoặc bằng cơ chế khác chứ không nhất thiết là đúng một bước DNAT netfilter như trên.

### 6.2. SNAT: khi nào nguồn cũng bị thay?

**Source NAT (SNAT)** thay đổi IP/port nguồn khi cần theo topology, policy hoặc implementation. Ví dụ traffic đi từ ngoài cluster qua NodePort/LoadBalancer có thể được masquerade để đường phản hồi đúng; cũng có các cấu hình nhằm bảo toàn client source IP.

Không có quy tắc tổng quát “mọi gói Service đều bị SNAT”. Nó phụ thuộc:

- Client nằm trong cluster hay ngoài cluster.
- `externalTrafficPolicy`/`internalTrafficPolicy`.
- Chế độ kube-proxy hoặc dataplane thay thế.
- CNI, route, masquerade policy, network topology và mục tiêu preserve source IP.
- Có proxy/LoadBalancer khác đứng trước Service hay không.

Nếu backend thấy IP nguồn là Node hoặc proxy thay vì client thật, hãy khảo sát **toàn bộ chuỗi chuyển tiếp**, không chỉ nhìn trường Service.

### 6.3. Conntrack: gắn luồng đi và về

Ở NAT dataplane truyền thống, **connection tracking** giúp hệ thống nhớ ánh xạ kết nối. Trong cùng một TCP session, packet tiếp theo và packet trả về được xử lý nhất quán với ánh xạ đã chọn.

Ví dụ:

```text
Flow 1: client:52314 -> Service:8080 -> backend Pod B
Flow 2: client:52315 -> Service:8080 -> backend Pod A

Flow 1 giữ backend B cho tới khi connection kết thúc/timeout theo cơ chế.
```

Điểm này giải thích tại sao:

- Gửi 100 HTTP requests qua **một kết nối keep-alive** không nhất thiết phân phối chúng đều cho ba Pod.
- Đổi tập EndpointSlice không tự di chuyển kết nối đang tồn tại sang backend khác.
- Một Pod backend đã chết có thể làm những kết nối cũ lỗi cho đến khi client reconnect/retry.
- Những bảng conntrack hoặc bảng flow tương đương có thể là điểm nghẽn khi số kết nối lớn.

Không coi mọi dataplane eBPF đều triển khai conntrack giống netfilter. Một số có **flow tables/maps riêng**; vẫn cần theo dõi lifecycle của connection.

### 6.4. “Load balancing” ở Service không có nghĩa chia đều request

Tỉ lệ phân phối thực tế phụ thuộc thuật toán, source IP/session affinity, số kết nối mới, HTTP keep-alive, gRPC persistent channel, endpoint locality và các plugin policy.

Ví dụ một client dùng **một gRPC channel duy nhất** tới Service VIP có thể chủ yếu nói chuyện với một backend trong thời gian dài. Nếu cần cân bằng theo request hoặc chính sách L7, cân nhắc proxy/service mesh/client-side load balancing phù hợp thay vì kỳ vọng Service L4 tự hiểu từng RPC.

### 6.5. Khi endpoint chuyển sang NotReady

Với một Service thông thường có selector:

1. Readiness probe hoặc Pod condition thay đổi.
2. Controller EndpointSlice phản ánh điều kiện tương ứng.
3. Kube-proxy hoặc dataplane theo dõi update.
4. Kết nối **mới** không nên được gửi tới endpoint không đủ điều kiện trong trường hợp thông thường, theo chính sách Service.

Nhưng:

- Việc cập nhật là **bất đồng bộ**.
- Kết nối cũ có thể vẫn sống hoặc bị ngắt theo app/transport.
- Nếu Service dùng `publishNotReadyAddresses` hoặc chính sách endpoint terminating đặc biệt, việc backend được công bố/chọn có thể khác dự đoán đơn giản.

Vì vậy, readiness và graceful shutdown phải được thiết kế cùng nhau. Chỉ có readiness probe không tự đảm bảo zero dropped requests trong mọi tình huống.

## 7. Service type nào dùng dataplane ra sao?

### 7.1. ClusterIP: Service nội bộ

```yaml
spec:
  type: ClusterIP
  selector:
    app: demo
  ports:
    - port: 8080
      targetPort: 8080
```

Service thường được cấp ClusterIP, client trong cluster gửi tới VIP:port. Dataplane quyết định endpoint và forwarding. **ClusterIP không phải địa chỉ được bảo đảm truy cập trực tiếp từ Internet.**

Các cluster có dải Service CIDR và cơ chế route khác nhau; không copy địa chỉ VIP ví dụ thành constant trong ứng dụng.

### 7.2. NodePort: địa chỉ Node và cổng mở rộng

```yaml
spec:
  type: NodePort
  selector:
    app: demo
  ports:
    - port: 8080
      targetPort: 8080
      nodePort: 30080
```

Đây là trích Service chỉ dùng khi cluster cho phép `nodePort: 30080`. NodePort bổ sung điểm vào qua **Node IP:nodePort**, rồi dataplane chuyển tới backend phù hợp.

Những lưu ý:

- Dải NodePort mặc định thường được cấu hình quanh **30000–32767**, nhưng có thể thay đổi và 30080 chưa chắc trống/được phép.
- Node IP nào có thể nhận traffic phụ thuộc cấu hình nodePortAddresses, firewall, routing, kube-proxy/dataplane và chính sách của cluster.
- NodePort không tự thiết lập public DNS, firewall cloud, TLS termination hoặc Internet access.
- `externalTrafficPolicy` có thể hạn chế lựa chọn endpoint tại Node nhận kết nối.

Không mở NodePort production chỉ để chứng minh bài học; bề mặt truy cập mạng và policy tổ chức cần được review.

### 7.3. LoadBalancer: có thêm lớp cân bằng phía ngoài

```yaml
spec:
  type: LoadBalancer
  selector:
    app: demo
  ports:
    - port: 443
      targetPort: 8443
```

Ở nhiều môi trường, Service loại `LoadBalancer` làm controller/cloud provider hoặc hệ thống LB on-prem chuẩn bị **điểm nhận traffic từ bên ngoài**, sau đó traffic được đưa về cluster bằng NodePort, direct-to-Pod hoặc một cơ chế khác tùy provider.

**Service dataplane trên Node và external load balancer là hai thành phần có thể tách biệt.** Một số môi trường hỗ trợ `allocateLoadBalancerNodePorts: false` trong thiết kế không cần NodePort; đừng mặc định mọi LoadBalancer luôn buộc dùng NodePort.

Không có load balancer controller được triển khai phù hợp thì `EXTERNAL-IP` có thể ở `<pending>`. Điều này **không tự chứng minh ClusterIP nội bộ không hoạt động**.

### 7.4. ExternalName: chủ yếu là ánh xạ DNS

```yaml
apiVersion: v1
kind: Service
metadata:
  name: vendor-api
  namespace: shop
spec:
  type: ExternalName
  externalName: api.example.invalid
```

Với `ExternalName`, Service là một dạng alias DNS (thường trả CNAME phù hợp), **không tạo ClusterIP/EndpointSlice backend thông thường để kube-proxy chuyển tiếp**. Client giải tên đích và kết nối theo đường mạng tương ứng.

Đặc biệt lưu ý HTTP Host/TLS SNI: nếu gọi `vendor-api.shop.svc` nhưng chứng chỉ máy đích chỉ hợp lệ cho `api.vendor.example`, client có thể lỗi TLS vì **DNS alias không tự sửa tên host trong kết nối**.

### 7.5. Headless Service: không có Service VIP thông thường

```yaml
spec:
  clusterIP: None
  selector:
    app: stateful-demo
  ports:
    - port: 7000
      targetPort: 7000
```

Với **headless Service** có selector, DNS thường công bố IP của backend endpoint phù hợp thay vì trả một ClusterIP ảo để Service dataplane NAT/balancing. Client có thể lựa chọn endpoint trực tiếp; StatefulSet dùng cơ chế này để tạo DNS ổn định theo Pod ordinal.

Không nên nói headless Service “không có Service” hoặc “kube-proxy hỏng vì ClusterIP None”. Headless Service vẫn là API object để quản lý danh tính/khám phá; **không đi qua Service VIP load balancing thông thường**.

### 7.6. Service không có selector

Một Service có thể **không khai báo selector**, ví dụ trỏ tới backend bên ngoài hoặc endpoint do một controller khác quản lý. Trong trường hợp đó, Kubernetes không tự suy ra Pod từ selector; bạn hoặc controller phù hợp cần cung cấp EndpointSlice tương ứng với nhãn liên kết Service.

**Service không có selector không có nghĩa kube-proxy bỏ qua nó.** Nếu có endpoint hợp lệ và dataplane hỗ trợ, VIP vẫn có thể được chuyển tiếp. Nhưng thiếu EndpointSlice thì không có backend để chọn. Việc tạo EndpointSlice thủ công đòi quyền và tuân thủ giới hạn địa chỉ/port; không làm trên production khi chưa có runbook.

### 7.7. Bảng tổng hợp

| Kiểu Service | Điểm truy cập phổ biến | kube-proxy/Service dataplane VIP | Thành phần cần thêm |
|---|---|---|---|
| ClusterIP | ClusterIP:port, DNS nội bộ | Thường **có** | Backend/EndpointSlice và mạng Pod |
| NodePort | NodeIP:nodePort và ClusterIP | Thường **có** | Routing/firewall/node access |
| LoadBalancer | Địa chỉ LB bên ngoài, tùy provider | Thường có phần Service routing bên trong; có ngoại lệ tùy implementation | LB controller/provider và mạng ngoài |
| ExternalName | DNS alias tới tên khác | **Không** có VIP routing kiểu ClusterIP thông thường | DNS resolution và kết nối tới đích |
| Headless | DNS endpoint/Pod IP | **Không** có VIP cân bằng kiểu ClusterIP | Endpoint discovery và client chọn đích |

Đây là mô hình chung; chi tiết phụ thuộc cluster và dataplane đang triển khai.

## 8. Traffic policies và lựa chọn endpoint

Khi đọc Service, các trường policy khác nhau có thể làm tập endpoint hợp lệ hoặc cách dataplane lựa chọn backend thay đổi đáng kể.

### 8.1. externalTrafficPolicy: Cluster

Với Service `NodePort` hoặc `LoadBalancer` có trường:

```yaml
spec:
  type: NodePort
  externalTrafficPolicy: Cluster
```

Đây là trích minh họa. Chính sách `Cluster` thường cho phép Node nhận traffic bên ngoài chuyển tiếp tới các backend đủ điều kiện trên **những Node khác**. Điều này tăng lựa chọn backend nhưng có thể làm IP nguồn mà ứng dụng thấy bị thay đổi do masquerade/NAT ở một số kiểu triển khai.

### 8.2. externalTrafficPolicy: Local

```yaml
spec:
  type: NodePort
  externalTrafficPolicy: Local
```

Với `Local`, traffic bên ngoài nhận tại một Node thường chỉ được chuyển tới **endpoint local trên chính Node đó** theo chính sách. Nếu Node không có backend local đủ điều kiện, request nhận ở Node đó có thể không được phục vụ.

Đây là cơ chế thường dùng khi muốn **giữ source IP của client** trong các triển khai hỗ trợ, nhưng cần phối hợp load balancer bên ngoài/health check để tránh gửi traffic tới Node không có endpoint local.

| externalTrafficPolicy | Phạm vi endpoint thường chọn | Hệ quả |
|---|---|---|
| `Cluster` | Endpoint đủ điều kiện trong cluster | Có thể chuyển liên Node; source IP có thể bị SNAT |
| `Local` | Endpoint local của Node nhận traffic | Có thể giữ client source IP tốt hơn; Node không có endpoint local có thể không phục vụ |

Không hiểu `Local` là “Pod chỉ được schedule trên Node nhận traffic”: scheduler vẫn đặt Pod theo PodSpec. Traffic policy **không tự di chuyển hoặc tạo thêm Pod** để bảo đảm mọi Node có backend local.

### 8.3. healthCheckNodePort cho LoadBalancer

Ở những cấu hình `LoadBalancer` có `externalTrafficPolicy: Local`, có thể có **health check NodePort** phục vụ external LB/controller nhận biết Node nào có endpoint local. Cách LB sử dụng và điều kiện cấp health-check port phụ thuộc implementation.

Không tự mở firewall cho mọi NodePort theo giả định “chỉ cần healthCheckNodePort là an toàn”. Hãy kiểm tra đường health check, source CIDR và điều kiện health thực tế của provider.

### 8.4. internalTrafficPolicy: Cluster hoặc Local

Service nội bộ có thể có:

```yaml
spec:
  internalTrafficPolicy: Local
```

Khi dùng `Local`, traffic nội bộ được áp dụng chính sách chọn backend local trên Node nơi client hoạt động theo semantics được hỗ trợ. Nếu không có endpoint local đủ điều kiện, **traffic có thể không được chuyển tới Node khác**, thay vì tự fallback sang endpoint ở xa.

Điều này hữu ích cho một số cache/daemon có endpoint trên mọi Node, nhưng nguy hiểm nếu Service có ít replica phân bố không đều. Với `Cluster` (mặc định thường gặp), backend có thể được chọn ở toàn cluster theo các điều kiện khác.

### 8.5. Traffic locality và topology hints

EndpointSlice có thể chứa thông tin topology/zone và những hints phục vụ lựa chọn endpoint gần client hơn. Một số phiên bản Kubernetes cũng có trường Service liên quan **traffic distribution**, ví dụ ưu tiên endpoint gần theo topology khi thích hợp.

Tính năng, thuật toán và hỗ trợ có thể thay đổi theo phiên bản và dataplane. Hãy phân biệt:

- **Hard restriction:** không được chọn endpoint ngoài phạm vi theo chính sách như `Local` trong ngữ cảnh thích hợp.
- **Preference locality:** nên chọn endpoint gần hơn nếu đủ điều kiện, nhưng không phải bảo đảm tuyệt đối về đường truyền hoặc vị trí.
- **Readiness:** endpoint đủ điều kiện nhận traffic theo trạng thái Pod/controller.

Không dùng “đặt Service gần client” để thay thế latency SLO hay giải quyết sai topology PVC/Pod placement. Cần đo end-to-end.

### 8.6. sessionAffinity: ClientIP

Service hỗ trợ:

```yaml
spec:
  sessionAffinity: ClientIP
  sessionAffinityConfig:
    clientIP:
      timeoutSeconds: 10800
```

Với cơ chế hỗ trợ, các kết nối mới từ cùng client IP có thể được ưu tiên/giữ tới cùng backend trong cửa sổ affinity tương ứng. Nhưng:

- Đây là affinity dựa vào **client IP được dataplane nhìn thấy**, không phải HTTP cookie hay user ID.
- Nếu nhiều người dùng chung proxy/NAT IP, chúng có thể chia chung khóa affinity.
- Khi backend bị xóa, NotReady hoặc implementation reset state, kết quả có thể đổi.
- Nó không thay session storage hay bảo đảm không mất state khi Pod bị thay thế.

Nếu ứng dụng cần đăng nhập/session tồn tại qua failover, nên lưu session state ở tầng thích hợp thay vì phụ thuộc hoàn toàn vào một Pod.

### 8.7. Readiness, terminating endpoints và graceful shutdown

Khi một Pod bị xóa, Kubernetes có thể đưa endpoint vào trạng thái `terminating`, điều chỉnh `ready`/`serving` và các thành phần dataplane tiêu thụ những tín hiệu đó. Mục tiêu là tránh gửi kết nối mới vào backend không còn phục vụ, đồng thời hỗ trợ drain trong một số chính sách.

Một số cơ chế, nhất là những trường hợp traffic policy `Local` khi endpoint local đang kết thúc, có thể xem xét endpoint `serving`/`terminating` để giảm gián đoạn. **Không giả định mọi phiên bản/dataplane có cùng cách failover**.

Để graceful shutdown đáng tin cậy cần phối hợp:

1. Ứng dụng bắt SIGTERM và ngừng nhận việc mới.
2. Readiness chuyển trạng thái theo thiết kế.
3. EndpointSlice/dataplane hội tụ.
4. Các request đang xử lý hoàn tất hoặc bị hủy có kiểm soát.
5. `terminationGracePeriodSeconds` và `preStop` được dùng hợp lý.
6. Client thực hiện retry an toàn/idempotency khi cần.

**Không có một trường Service duy nhất bảo đảm không mất request.**

### 8.8. publishNotReadyAddresses

Một Service có thể cấu hình:

```yaml
spec:
  publishNotReadyAddresses: true
```

Đây là trường hợp đặc biệt thường liên quan discovery của workload stateful: backend chưa Ready vẫn có thể cần được công bố để peer có thể bootstrap. Nó thay đổi semantics của thông tin endpoint và có thể khiến client thấy backend **chưa sẵn sàng phục vụ**.

Đừng bật để “sửa Service không có endpoint” khi chưa hiểu nguyên nhân readiness. Một Service phục vụ người dùng bình thường thường cần chỉ đưa traffic tới những backend có khả năng xử lý.

## 9. Dataplane thay thế kube-proxy: eBPF và các kiến trúc khác

Một số cluster sử dụng giải pháp mạng cho phép **kube-proxy replacement** hoặc triển khai Service forwarding bằng một dataplane tích hợp khác.

### 9.1. eBPF ở đây có nghĩa gì?

**eBPF** cho phép chạy những chương trình được kiểm soát trong kernel Linux tại các điểm hook thích hợp (ví dụ một số network hook hoặc socket hook), kết hợp dữ liệu trong eBPF maps. Tùy sản phẩm, dataplane có thể:

- Quan sát Service và EndpointSlice qua controller/agent.
- Lập trình maps chứa VIP/port, backend và chính sách.
- Chọn backend ở socket path hoặc packet path.
- Thực hiện load balancing/NAT/forwarding trực tiếp trong kernel hoặc phối hợp lớp mạng khác.
- Cung cấp thống kê luồng, policy và tracing bổ sung theo tính năng.

**eBPF không tự động đồng nghĩa “nhanh hơn mọi hoàn cảnh”**; hiệu năng, tính tương thích và observability phụ thuộc kernel, NIC, CNI, connection profile, thuật toán và thiết lập cụ thể.

### 9.2. Sơ đồ trách nhiệm tương đương

```mermaid
flowchart TB
    API["Kubernetes API<br/>Service + EndpointSlice"] --> KP["kube-proxy controller"]
    API --> EB["eBPF/alternative dataplane agent"]
    KP --> K1["Kernel: iptables / IPVS / nftables"]
    EB --> K2["Kernel: BPF programs/maps<br/>hoặc dataplane thay thế"]
    CL["Client Pod: Service VIP"] --> K1
    CL --> K2
    K1 --> P["Backend Pod IP:port"]
    K2 --> P
```

Sơ đồ có **hai đường triển khai thay thế nhau**, không phải khuyến nghị bật cả hai trên cùng Service một cách không kiểm soát. Một cluster thực tế có thể kết hợp nhiều thành phần hoặc phân chia nhiệm vụ theo phạm vi; cần biết implementation đang hoạt động.

### 9.3. Các khác biệt cần hiểu

| Khía cạnh | kube-proxy truyền thống | Dataplane thay thế, ví dụ eBPF |
|---|---|---|
| Nguồn sự thật | Service/EndpointSlice trong Kubernetes API | Thường cũng lấy từ Kubernetes API |
| Công việc controller/agent | Lập trình kernel rules/virtual services | Lập trình BPF maps/programs hoặc routing state tương ứng |
| Packet path | Linux netfilter/IPVS/nftables tùy mode | Hook/socket/packet path tùy implementation |
| API Service | Kubernetes Service vẫn là interface thông dụng | Có thể vẫn bảo toàn Kubernetes Service semantics |
| Công cụ debug | kube-proxy logs/config, kernel rules, conntrack | Agent health, BPF maps, flow monitor, policy tracing, kernel |
| Rủi ro tương thích | Kernel/module/mode/CNI/firewall | Kernel/BPF feature, agent mode, host networking, firewall, DSR/NAT |

Không tự suy diễn rằng mọi dataplane thay thế hỗ trợ **100% mọi edge case** của kube-proxy trên mọi phiên bản. Cần kiểm tra ma trận tương thích về protocol, dual-stack, NodePort, LoadBalancer, sessionAffinity, externalTrafficPolicy, topology locality và host-network traffic.

### 9.4. Cilium là ví dụ, không phải tiêu chuẩn duy nhất

Một giải pháp thường được nhắc tới là **Cilium** trong cấu hình eBPF Service load balancing/kube-proxy replacement. Nhưng khả năng cụ thể phụ thuộc **version và mode** của Cilium, CNI, kernel và cài đặt.

Không nên nói “có Cilium nghĩa là kube-proxy chắc chắn bị tắt”. Cilium có thể triển khai trong một số mô hình cùng kube-proxy hoặc thay thế chức năng Service theo cấu hình. Muốn biết cluster đang dùng đường nào, xem cài đặt thật và tài liệu nền tảng.

### 9.5. NAT vs DSR và preserving source IP

Một số dataplane cung cấp **Direct Server Return (DSR)** hoặc cách chuyển tiếp khác để backend trả response theo đường tối ưu, có thể tránh một số dạng SNAT trong cấu hình hỗ trợ. Tuy nhiên:

- DSR có điều kiện về network topology, checksum, routing và kernel/NIC.
- Không phải tất cả traffic Service đều đi theo DSR.
- Việc nhìn thấy client source IP tại backend phụ thuộc toàn bộ đường truyền, kể cả external LB/Ingress.
- Không chuyển mode SNAT/DSR production mà chưa thử traffic bất đối xứng, firewall và observability.

### 9.6. Vì sao thiếu kube-proxy Pod không phải kết luận lỗi?

Một sự cố có thể được trình bày:

```text
kubectl -n kube-system get daemonsets
=> không thấy kube-proxy
```

Kết luận đúng phải là: **chưa xác định được implementation Service dataplane**. Kiểm tra:

1. Nhà cung cấp cluster hoặc tài liệu triển khai nói Service routing dùng thành phần nào?
2. Có CNI/agent eBPF replacement và nó đang healthy không?
3. Client gọi **Pod IP trực tiếp** có được không?
4. Client gọi **Service VIP** có được không?
5. EndpointSlice có backend Ready không?
6. NetworkPolicy/firewall/route và Service policy ra sao?

Không cài kube-proxy vào cluster eBPF replacement một cách tự phát. Hai implementation cùng lập trình đường Service có thể tạo tương tác khó dự đoán.

### 9.7. Thay dataplane không phải một thay đổi nhỏ

Migration Service dataplane có thể ảnh hưởng **toàn cluster** và mọi workload:

- Quy tắc NAT/conntrack hiện hành và kết nối đang sống.
- NodePort/LoadBalancer, source IP preservation và firewall.
- DNS Service, hostNetwork Pods và traffic trong/bên ngoài Node.
- NetworkPolicy, observability, logging và security review.
- Phiên bản kernel, BPF feature, Node OS/architecture và eBPF program limits.
- Khả năng rollback khi Pod-to-Pod vẫn chạy nhưng Service VIP lỗi.

Vì vậy một migration cần **staging, canary Node/pool nếu được hỗ trợ, kiểm thử ma trận giao thức và phương án khôi phục**; không áp dụng lệnh gỡ kube-proxy từ tài liệu học lên cluster production.

## 10. Vai trò CNI, DNS, dataplane và NetworkPolicy — đừng gộp thành một

Một request thành công thường đòi nhiều lớp hoạt động:

```text
Ứng dụng client
    |
    v
DNS của cluster: orders-api -> ClusterIP
    |
    v
Service dataplane: ClusterIP -> PodIP:targetPort
    |
    v
CNI / routing: chuyển packet tới Node/Pod backend
    |
    v
NetworkPolicy / firewall: packet được cho phép hay không
    |
    v
Ứng dụng backend: cổng mở, readiness đúng, phản hồi hợp lệ
```

Lớp NetworkPolicy có thể được thực thi ở những hook khác nhau và thứ tự quan sát/NAT có thể khác giữa CNI/dataplane. **Đừng tự suy luận NetworkPolicy luôn nhìn cùng source/destination IP trước hay sau NAT trên mọi cluster**.

### 10.1. Khi Pod IP hoạt động nhưng Service VIP không hoạt động

Có thể nghi ngờ:

- Service không có EndpointSlice/backend Ready.
- Service `port`/`targetPort` sai.
- Kube-proxy/dataplane chưa lập trình/đồng bộ Service.
- Chính sách `internalTrafficPolicy: Local` làm client Node không có endpoint local.
- NetworkPolicy/firewall áp dụng khác biệt cho đường Service/NAT.
- Conntrack/flow state hoặc kernel path gặp vấn đề.

**Không nhất thiết do CNI hỏng toàn bộ**, vì Pod-to-Pod direct vẫn chạy.

### 10.2. Khi DNS lỗi nhưng gọi thẳng ClusterIP thành công

Điều đó gợi ý đường Service forwarding hoạt động, còn cần kiểm tra:

- CoreDNS Pods/Service/health nếu có quyền.
- Pod client có `dnsPolicy`/`/etc/resolv.conf` phù hợp không.
- Namespace và tên FQDN đúng chưa.
- NetworkPolicy tới DNS, UDP/TCP 53 và recursive upstream.
- DNS caching hoặc cluster domain tùy chỉnh.

Đừng reset kube-proxy vì lỗi `nslookup` khi đã chứng minh VIP có thể gọi trực tiếp.

### 10.3. Khi cả Pod IP và ClusterIP đều lỗi

Kiểm tra:

- Backend process có thực sự listen trên `0.0.0.0:<port>` hay chỉ `127.0.0.1` bên trong Pod?
- Pod Ready/Running hay crash?
- Request có đúng protocol/TLS/SNI?
- Pod IP routing, CNI, Node firewall và NetworkPolicy.
- Các đường cross-node khác có hoạt động không?

Service routing không thể biến một backend không lắng nghe cổng thành ứng dụng phục vụ thành công.

### 10.4. Khi EndpointSlice trống nhưng Pod Ready

Đọc selector và labels:

```yaml
# Service
selector:
  app: orders-api

# Pod
metadata:
  labels:
    app: orders-v2
```

Chúng **không khớp**, nên EndpointSlice controller không lấy Pod đó làm backend Service. Sửa nhãn/selector **trong quy trình triển khai** là hướng đúng; sửa rule iptables sẽ không giải quyết sự khác biệt của trạng thái mong muốn.

## 11. Lab trên kind: theo dõi Service VIP tới nhiều Pod backend

Lab dùng một cluster kind **riêng**, ba Pod backend phục vụ HTTP đơn giản, một Service `ClusterIP` và một Pod client để kiểm tra DNS/VIP. Một Service thứ hai có selector sai có chủ đích sẽ minh họa **Service object tồn tại nhưng không có backend**.

Mục tiêu:

- Đọc rõ `port: 80` của Service và `targetPort: http` (port 8080) của container.
- Xem ClusterIP là **địa chỉ Service**, khác Pod IP.
- Đọc EndpointSlice và đối chiếu địa chỉ với Pod đang Ready.
- Gọi Service qua tên DNS và qua ClusterIP từ cùng một Pod client.
- Quan sát nhiều kết nối mới có thể tới những backend khác nhau, **không khẳng định phân phối đều**.
- Thấy Service có selector không khớp thường không có endpoint để chuyển tiếp.
- Hiểu `kubectl port-forward` có thể bỏ qua một phần dataplane Service và không phải phép thử VIP.
- Dọn tài nguyên theo phạm vi sở hữu, không đụng vào kube-proxy hoặc firewall.

**Quan trọng:** các lệnh dùng ở đây chỉ dành cho **cluster kind của chính bạn**. Không chạy thao tác thay đổi Service selector, xóa Deployment hoặc scale về 0 trong cluster production.

### 11.1. Điều kiện máy và khả năng truy cập

Cần:

1. `kubectl`, `kind` và container engine phù hợp để tạo cluster local.
2. Khả năng tải image `busybox:1.36` trong Node.
3. Quyền tạo/xóa cluster riêng, Namespace, Deployment, Service và Pod client.
4. Một terminal hỗ trợ lệnh theo cú pháp Bash/POSIX được dùng trong ví dụ; nếu dùng PowerShell, chỉnh cách khai báo biến shell.
5. Đủ tài nguyên cho control-plane và hai worker kind.

Không cần quyền root trên Node hay chạy `iptables -F`/`ipvsadm -C`/thay CNI. Các lệnh thay đổi kernel tables có thể làm hỏng networking toàn cluster và **không thuộc bài thực hành**.

### 11.2. Tạo cluster kind lab

Kiểm tra trước:

```bash
kubectl version --client
kind version
kind get clusters
```

Nếu tên `service-routing-lab` chưa được ai dùng và bạn được phép tạo:

Tạo file cấu hình **local** `kind-routing.yaml` (không thuộc file metadata của bài):

```yaml
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
  - role: worker
  - role: worker
```

```bash
kind create cluster --name service-routing-lab --config kind-routing.yaml

kubectl config get-contexts
kubectl --context kind-service-routing-lab cluster-info
kubectl --context kind-service-routing-lab get nodes -o wide
```

Nếu cluster có tên đó đã tồn tại và bạn không chắc quyền sở hữu, **không xóa hoặc ghi đè**; chọn tên cluster khác rồi thay toàn bộ context/tên tương ứng.

### 11.3. Tạo Namespace riêng

Kiểm tra:

```bash
kubectl --context kind-service-routing-lab \
  get namespace service-routing-lab
```

Chỉ nếu trả `NotFound` đúng như kỳ vọng trên cluster riêng:

```bash
kubectl --context kind-service-routing-lab \
  create namespace service-routing-lab
```

Nếu Namespace đã có workload không thuộc bạn, hãy chọn namespace khác và sửa đúng toàn bộ manifest/lệnh; không dùng `kubectl delete namespace` như bước giải quyết xung đột.

### 11.4. Manifest backend và Service

Tạo file local `service-demo.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: backend-demo
  namespace: service-routing-lab
  labels:
    app.kubernetes.io/name: service-routing-demo
spec:
  replicas: 3
  selector:
    matchLabels:
      app: service-routing-demo
  template:
    metadata:
      labels:
        app: service-routing-demo
        app.kubernetes.io/name: service-routing-demo
    spec:
      automountServiceAccountToken: false
      containers:
        - name: http
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              mkdir -p /www
              hostname > /www/index.html
              exec httpd -f -p 8080 -h /www
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 1
            periodSeconds: 3
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              memory: 64Mi
---
apiVersion: v1
kind: Service
metadata:
  name: demo-svc
  namespace: service-routing-lab
  labels:
    app.kubernetes.io/name: service-routing-demo
spec:
  type: ClusterIP
  selector:
    app: service-routing-demo
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
---
apiVersion: v1
kind: Service
metadata:
  name: demo-empty
  namespace: service-routing-lab
  labels:
    app.kubernetes.io/name: service-routing-demo
spec:
  type: ClusterIP
  selector:
    app: intentionally-missing
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
```

Manifest có ba loại object:

| Object | Vai trò | Kết quả kỳ vọng |
|---|---|---|
| `Deployment/backend-demo` | Tạo ba Pod chạy BusyBox HTTP server | Mỗi Pod trả hostname riêng qua `GET /` |
| `Service/demo-svc` | Chọn Pod có label `app=service-routing-demo` | Có ClusterIP và endpoint Ready |
| `Service/demo-empty` | Chọn nhãn `app=intentionally-missing` không có trên Pod | Có ClusterIP nhưng **không có backend khớp** |

Chú ý `Service.spec.ports[0].port=80`, nhưng container lắng nghe 8080. `targetPort: http` được giải quyết từ cổng container có tên `http`. Nếu đổi tên cổng container mà không sửa Service, EndpointSlice/forwarding có thể không như kỳ vọng.

HTTP server chỉ trả hostname của Pod, nhờ đó quan sát được request tới backend nào. Nó **không phải ứng dụng production**: không có TLS, auth, storage, persistence hoặc hardening đầy đủ. Chỉ dùng trong namespace lab.

### 11.5. Dry-run, diff và apply

Trước khi thay đổi cluster:

```bash
kubectl --context kind-service-routing-lab -n service-routing-lab \
  apply --dry-run=server -f service-demo.yaml -o name

kubectl --context kind-service-routing-lab -n service-routing-lab \
  diff -f service-demo.yaml
```

`kubectl diff` có thể trả exit code 1 để báo có khác biệt, không nhất thiết là lỗi. Chỉ khi đã xác minh context và file thực sự thuộc lab:

```bash
kubectl --context kind-service-routing-lab -n service-routing-lab \
  apply -f service-demo.yaml

kubectl --context kind-service-routing-lab -n service-routing-lab \
  rollout status deployment/backend-demo --timeout=180s

kubectl --context kind-service-routing-lab -n service-routing-lab \
  get deployment,pods,services -o wide
```

Kỳ vọng ba Pod `1/1 Ready`. Nếu rollout timeout, đọc Pod Events trước khi thử Service: image pull, Node pressure, readiness probe hoặc container crash đều có thể làm EndpointSlice chưa có backend Ready.

### 11.6. Xác định ClusterIP và backend IP

```bash
kubectl --context kind-service-routing-lab -n service-routing-lab \
  get service demo-svc -o wide

kubectl --context kind-service-routing-lab -n service-routing-lab \
  get service demo-svc \
  -o jsonpath='{.metadata.name}{"\t"}{.spec.clusterIP}{"\t"}{.spec.ports[0].port}{"\t"}{.spec.ports[0].targetPort}{"\n"}'

kubectl --context kind-service-routing-lab -n service-routing-lab \
  get pods -l app=service-routing-demo -o wide
```

Hãy ghi vào bảng:

| Giá trị | Lấy từ lệnh |
|---|---|
| Service VIP | `Service.spec.clusterIP` |
| Service port | `80` |
| Backend Pod 1 IP | `Pod.status.podIP` |
| Backend Pod 2 IP | `Pod.status.podIP` |
| Backend Pod 3 IP | `Pod.status.podIP` |
| Backend port | `8080` qua tên `http` |

**VIP không được mong đợi trùng với bất kỳ Pod IP nào** trong Service ClusterIP thường. Nếu bạn thấy cột ClusterIP là `None`, kiểm tra có đọc nhầm headless Service hay không.

### 11.7. Đọc EndpointSlice

```bash
kubectl --context kind-service-routing-lab -n service-routing-lab \
  get endpointslices \
  -l kubernetes.io/service-name=demo-svc

kubectl --context kind-service-routing-lab -n service-routing-lab \
  get endpointslices \
  -l kubernetes.io/service-name=demo-svc -o yaml

kubectl --context kind-service-routing-lab -n service-routing-lab \
  get endpointslices \
  -l kubernetes.io/service-name=demo-empty -o yaml
```

Kỳ vọng với `demo-svc` có địa chỉ và điều kiện endpoint tương ứng những Pod Ready. Với `demo-empty` thường **không có EndpointSlice backend** vì selector không khớp; cách controller biểu diễn tập rỗng có thể thay đổi, không mặc định bắt buộc có một object EndpointSlice rỗng.

Đọc lại Service selector:

```bash
kubectl --context kind-service-routing-lab -n service-routing-lab \
  get service demo-svc \
  -o jsonpath='{.spec.selector}{"\n"}'

kubectl --context kind-service-routing-lab -n service-routing-lab \
  get service demo-empty \
  -o jsonpath='{.spec.selector}{"\n"}'
```

**Chẩn đoán sơ bộ:** Service tồn tại và có ClusterIP chưa chứng minh có backend để forward. EndpointSlice là bằng chứng quan trọng để kiểm tra tập đích theo trạng thái mong muốn.

### 11.8. Tạo Pod client kiểm tra kết nối

Client dùng BusyBox. Lưu file `net-client.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: net-client
  namespace: service-routing-lab
  labels:
    app.kubernetes.io/name: service-routing-client
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
```

Apply sau dry-run:

```bash
kubectl --context kind-service-routing-lab -n service-routing-lab \
  apply --dry-run=server -f net-client.yaml -o name

kubectl --context kind-service-routing-lab -n service-routing-lab \
  apply -f net-client.yaml

kubectl --context kind-service-routing-lab -n service-routing-lab \
  wait --for=condition=Ready pod/net-client --timeout=120s
```

Nếu Client Pod chưa Ready, kiểm tra `kubectl describe pod net-client` và Events; không kết luận ngay DNS hay Service dataplane lỗi.

### 11.9. Kiểm tra DNS tên Service

Từ client:

```bash
kubectl --context kind-service-routing-lab -n service-routing-lab \
  exec net-client -- cat /etc/resolv.conf

kubectl --context kind-service-routing-lab -n service-routing-lab \
  exec net-client -- nslookup demo-svc

kubectl --context kind-service-routing-lab -n service-routing-lab \
  exec net-client -- nslookup demo-svc.service-routing-lab.svc.cluster.local
```

Kỳ vọng DNS trả ClusterIP của `demo-svc`. Nếu `cluster.local` khác vì cấu hình cluster, sử dụng search domain thực trong `resolv.conf`. Nếu DNS thất bại, chưa thể kết luận dataplane VIP thất bại — sẽ có phép thử qua IP ở bước sau.

### 11.10. Gọi Service bằng tên

```bash
kubectl --context kind-service-routing-lab -n service-routing-lab \
  exec net-client -- wget -qO- http://demo-svc/

kubectl --context kind-service-routing-lab -n service-routing-lab \
  exec net-client -- wget -qO- http://demo-svc.service-routing-lab.svc.cluster.local/
```

Kỳ vọng response là hostname của **một Pod backend**. Đây là HTTP qua Service port 80; backend server ở port 8080. Nếu gọi được, cả DNS, VIP dataplane, Pod routing và ứng dụng đều đã hoạt động trên **đường thử cụ thể**.

Gửi nhiều kết nối độc lập:

```bash
kubectl --context kind-service-routing-lab -n service-routing-lab \
  exec net-client -- sh -c \
  'for i in 1 2 3 4 5 6 7 8 9 10 11 12; do wget -qO- http://demo-svc/; done'
```

Kết quả có thể là hostname của nhiều Pod khác nhau. Nhưng **không bắt buộc thấy cả ba Pod trong 12 lần thử**. Thuật toán, session affinity, connection reuse, policy và điều kiện Node đều ảnh hưởng phân phối. Lab nhằm quan sát Service chọn backend, không chứng minh xác suất cân bằng chính xác.

### 11.11. Gọi thẳng ClusterIP để tách DNS và forwarding

Đầu tiên đọc VIP:

```bash
kubectl --context kind-service-routing-lab -n service-routing-lab \
  get service demo-svc \
  -o jsonpath='{.spec.clusterIP}{"\n"}'
```

Giả sử kết quả thật là `10.96.12.34` (chỉ là ví dụ). Thay IP này bằng **giá trị mà cluster trả**:

```bash
kubectl --context kind-service-routing-lab -n service-routing-lab \
  exec net-client -- wget -qO- http://10.96.12.34/
```

Nếu gọi bằng IP thành công nhưng `demo-svc` không phân giải, nên xem **DNS path**. Nếu cả tên và VIP đều lỗi mà Pod IP gọi được, xem Service/EndpointSlice/dataplane.

Không ghi cứng VIP minh họa vào manifest ứng dụng; ClusterIP của Service khác nhau theo cluster và có thể đổi khi xóa/tạo lại Service.

### 11.12. Gọi trực tiếp backend Pod IP

Đọc Pod IP thực:

```bash
kubectl --context kind-service-routing-lab -n service-routing-lab \
  get pods -l app=service-routing-demo -o wide
```

Giả sử một Pod có IP `10.244.1.7`, thử (thay IP thật):

```bash
kubectl --context kind-service-routing-lab -n service-routing-lab \
  exec net-client -- wget -qO- http://10.244.1.7:8080/
```

Phép thử này **bỏ qua Service VIP**, kiểm tra đường kết nối Pod-to-Pod và backend HTTP. Nếu Pod IP hoạt động nhưng Service VIP không, bạn có bằng chứng hữu ích để tập trung vào Service selector, EndpointSlice, policy và dataplane.

Không kết luận “toàn bộ CNI chắc chắn hoạt động” chỉ từ một cặp Pod; đường qua Node khác hoặc NetworkPolicy khác vẫn có thể lỗi.

### 11.13. Service có selector sai: DNS có thể vẫn phân giải

Thử:

```bash
kubectl --context kind-service-routing-lab -n service-routing-lab \
  exec net-client -- nslookup demo-empty

kubectl --context kind-service-routing-lab -n service-routing-lab \
  exec net-client -- wget -T 3 -qO- http://demo-empty/
```

Với Service ClusterIP `demo-empty`, DNS vẫn có thể trả **VIP của nó**, vì Service object tồn tại. Nhưng selector `app=intentionally-missing` không khớp backend nào nên kết nối HTTP **được kỳ vọng thất bại**. Cách thất bại (connection refused, timeout hoặc thông báo khác) phụ thuộc dataplane và network.

**Không cố tình sửa kube-proxy hay iptables để làm Service `demo-empty` trả thành công.** Đây là một minh họa đúng về “Service có IP nhưng không có endpoint”.

### 11.14. Sửa selector sai để khôi phục backend

Trên **lab riêng**, bạn có thể sửa Service `demo-empty` bằng cách **cập nhật manifest nguồn** cho selector:

```yaml
spec:
  selector:
    app: service-routing-demo
```

Trước khi làm, nhớ Service object vẫn mang name `demo-empty`. Nếu bạn sửa trực tiếp file `service-demo.yaml`, chỉ thay selector của **đúng Service demo-empty**, không làm thay đổi Deployment hoặc demo-svc.

```bash
kubectl --context kind-service-routing-lab -n service-routing-lab \
  apply --dry-run=server -f service-demo.yaml -o name

kubectl --context kind-service-routing-lab -n service-routing-lab \
  diff -f service-demo.yaml

kubectl --context kind-service-routing-lab -n service-routing-lab \
  apply -f service-demo.yaml

kubectl --context kind-service-routing-lab -n service-routing-lab \
  get endpointslices -l kubernetes.io/service-name=demo-empty

kubectl --context kind-service-routing-lab -n service-routing-lab \
  exec net-client -- wget -qO- http://demo-empty/
```

Khi selector được sửa và EndpointSlice có backend Ready, request thường thành công. Đây là ví dụ **thay đổi trạng thái mong muốn ở Service API**, cho phép controller/dataplane tự hội tụ, thay vì sửa kernel rules thủ công.

**Lưu ý:** sau sửa selector, `demo-empty` không còn “empty”. Trước khi dọn, vẫn xóa bằng tên object/manifest đúng phạm vi lab; không dùng ví dụ này để thay selector Service production ngoài change process.

### 11.15. Quan sát kube-proxy hoặc dataplane đang có (chỉ đọc)

Trong nhiều cấu hình kind mặc định, có kube-proxy chạy dưới dạng DaemonSet. Nhưng hãy **xem thực tế**, không suy đoán:

```bash
kubectl --context kind-service-routing-lab -n kube-system \
  get daemonsets

kubectl --context kind-service-routing-lab -n kube-system \
  get pods -o wide

kubectl --context kind-service-routing-lab -n kube-system \
  get configmaps
```

Nếu có `DaemonSet/kube-proxy` và tài khoản có quyền xem logs:

```bash
kubectl --context kind-service-routing-lab -n kube-system \
  logs daemonset/kube-proxy --tail=80
```

Lệnh `logs daemonset/kube-proxy` có thể chọn một Pod của DaemonSet; nó **không phải phép tổng hợp mọi Node**. Nếu cần điều tra Node cụ thể, xem Pod kube-proxy được gán tới Node đó. Một số cluster không có kube-proxy DaemonSet vì dùng replacement; khi ấy phải đọc health/status của agent thay thế theo tài liệu nhà cung cấp.

Không cần sửa ConfigMap kube-proxy, đặt mode mới, xóa DaemonSet hoặc thay network plugin trong lab. **Phép thử traffic qua Service đã đủ để thấy chức năng chuyển tiếp ở mức người dùng.**

### 11.16. Quan sát khi Deployment không còn endpoint

**Thử nghiệm tùy chọn, chỉ làm trên lab:** scale Deployment về 0 để thấy Service vẫn tồn tại nhưng không còn Pod backend:

```bash
kubectl --context kind-service-routing-lab -n service-routing-lab \
  scale deployment/backend-demo --replicas=0

kubectl --context kind-service-routing-lab -n service-routing-lab \
  get deployment,pods,services -o wide

kubectl --context kind-service-routing-lab -n service-routing-lab \
  get endpointslices \
  -l kubernetes.io/service-name=demo-svc -o yaml
```

Khi các Pod đã kết thúc và EndpointSlice hội tụ, `demo-svc` vẫn có ClusterIP nhưng **không có backend sẵn sàng**. Thử request từ client có thể thất bại hoặc timeout tùy dataplane:

```bash
kubectl --context kind-service-routing-lab -n service-routing-lab \
  exec net-client -- wget -T 3 -qO- http://demo-svc/
```

Phục hồi ngay sau khi quan sát:

```bash
kubectl --context kind-service-routing-lab -n service-routing-lab \
  scale deployment/backend-demo --replicas=3

kubectl --context kind-service-routing-lab -n service-routing-lab \
  rollout status deployment/backend-demo --timeout=180s

kubectl --context kind-service-routing-lab -n service-routing-lab \
  get endpointslices \
  -l kubernetes.io/service-name=demo-svc

kubectl --context kind-service-routing-lab -n service-routing-lab \
  exec net-client -- wget -qO- http://demo-svc/
```

**Bài học:** kube-proxy/dataplane có thể đang khỏe và VIP vẫn tồn tại trong khi endpoint rỗng; ứng dụng không có backend để xử lý request. Không scale production về 0 để thử giả thuyết này.

### 11.17. Vì sao port-forward không đủ để kết luận VIP hoạt động?

Một người thường kiểm tra Service bằng:

```bash
kubectl --context kind-service-routing-lab -n service-routing-lab \
  port-forward service/demo-svc 18080:80
```

Tùy đối tượng được chọn và cách kubectl/API server/kubelet triển khai, **port-forward có thể tạo luồng tới một Pod được chọn mà không kiểm tra đầy đủ đường Service VIP trên Node**. Nếu port-forward thành công nhưng client gọi ClusterIP lỗi, không nên kết luận dataplane Service khỏe.

Trong lab này, **`wget http://demo-svc/` từ Pod net-client** và **`wget http://<ClusterIP>/` từ chính Pod đó** là các phép thử gần đường Service forwarding thực tế hơn.

Tương tự, truy cập thẳng Pod IP hoặc gọi ứng dụng qua một external Ingress có thể đi qua các lớp khác nhau; mỗi phép thử cung cấp bằng chứng cho **đường dữ liệu riêng**.

### 11.18. Dọn dẹp an toàn

Trước khi xóa:

```bash
kubectl --context kind-service-routing-lab cluster-info

kubectl --context kind-service-routing-lab -n service-routing-lab \
  get deployments,services,pods
```

Chỉ khi mọi resource đều thuộc **lab của bạn**:

```bash
kubectl --context kind-service-routing-lab -n service-routing-lab \
  delete -f net-client.yaml

kubectl --context kind-service-routing-lab -n service-routing-lab \
  delete -f service-demo.yaml

# Chỉ xóa Namespace nếu chắc chắn không có tài nguyên/dữ liệu người khác.
kubectl --context kind-service-routing-lab \
  delete namespace service-routing-lab

# Xóa toàn cluster kind; chỉ chạy khi cluster này hoàn toàn là lab riêng.
kind delete cluster --name service-routing-lab
```

Lệnh `kind delete cluster` xóa **toàn bộ cluster kind** tên đó, không chỉ namespace. Nếu đang dùng cluster được chia sẻ, không thực hiện lệnh xóa cluster hoặc namespace. Bài học không yêu cầu xóa/sửa kube-proxy DaemonSet, CNI hay rules kernel.

## 12. Quy trình chẩn đoán Service theo tầng

Thay vì hỏi ngay “kube-proxy có lỗi không?”, bắt đầu bằng **triệu chứng** và thực hiện các phép thử đơn giản, ít quyền và ít rủi ro.

### 12.1. Cây quyết định

```mermaid
flowchart TD
    A["Client không gọi được Service"] --> B["Đúng context, namespace,<br/>Service name và port?"]
    B --> C{"DNS phân giải được?"}
    C -->|Không| D["Kiểm tra FQDN, DNS policy,<br/>CoreDNS, NetworkPolicy tới DNS"]
    C -->|Có| E{"Service có ClusterIP<br/>và endpoint Ready?"}
    E -->|Không| F["Selector, Pod labels, readiness,<br/>EndpointSlice, targetPort"]
    E -->|Có| G{"Gọi trực tiếp PodIP:port được?"}
    G -->|Không| H["Ứng dụng listen, CNI route,<br/>NetworkPolicy, Node/firewall"]
    G -->|Có| I{"Gọi Service VIP được?"}
    I -->|Không| J["Service dataplane, traffic policy,<br/>conntrack/NAT, replacement health"]
    I -->|Có| K["Xem protocol, app/TLS, client pool,<br/>L7 proxy, timeout/caching"]
```

Cây quyết định là **heuristic điều tra**, không phải chứng minh toán học. Một vấn đề NetworkPolicy có thể biểu hiện ở nhiều nhánh; trong cluster dual-stack, lỗi chỉ có thể ảnh hưởng một IP family; khi client và backend nằm trên các Node khác nhau, cần đối chiếu cả tuyến cross-node.

### 12.2. Bước 1 — Xác minh đúng đối tượng

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get service <SERVICE_NAME> -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe service <SERVICE_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get service <SERVICE_NAME> -o yaml
```

Kiểm tra:

- Tên/namespace có khớp địa chỉ client đang gọi không?
- `type` là ClusterIP, NodePort, LoadBalancer, ExternalName hay headless?
- `clusterIP` có thật sự được cấp và đúng IP family không?
- `ports[].port`, `targetPort` và `protocol` có đúng không?
- Selector có khớp Pod labels không?
- Có `externalTrafficPolicy`/`internalTrafficPolicy` đặc biệt?
- Có `sessionAffinity: ClientIP` hoặc policy endpoint locality không?

Không thay đổi Service selector chỉ vì một metric lỗi nếu chưa biết workloads liên quan.

### 12.3. Bước 2 — EndpointSlice, Pod labels và readiness

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get endpointslices \
  -l kubernetes.io/service-name=<SERVICE_NAME> -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get endpointslices \
  -l kubernetes.io/service-name=<SERVICE_NAME> -o yaml

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pods --show-labels -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe pod <BACKEND_POD_NAME>
```

Đối chiếu:

1. Service selector vs Pod labels.
2. Pod IP/ports vs EndpointSlice addresses/ports.
3. Pod Ready/terminating vs endpoint conditions.
4. Node placement, zone hints và traffic policies.
5. Nếu Service không selector, xác minh controller/owner tạo EndpointSlice có hợp lệ và đúng Service name label không.

Lưu ý `kubectl get endpoints` là API cũ được nhiều công cụ còn dùng để xem nhanh, nhưng **EndpointSlice là nguồn thông tin có cấu trúc phù hợp hơn** cho các hệ thống Service hiện đại, đặc biệt khi số endpoint lớn.

### 12.4. Bước 3 — Kiểm tra DNS và VIP độc lập

Từ **Pod client ở cùng phạm vi mạng**, so sánh:

```text
nslookup service.namespace.svc.<cluster-domain>

GET http://service.namespace.svc.<cluster-domain>:<service-port>/

GET http://<service-clusterip>:<service-port>/

GET http://<backend-podip>:<target-port>/
```

Đây là cú pháp mẫu, **không phải lệnh chạy nguyên xi**; thay đúng host/IP/port. Khi dùng hostname có TLS, phải giữ SNI/Host phù hợp, vì gọi trực tiếp IP có thể không tương đương với gọi tên về xác thực TLS.

| DNS | VIP | Pod IP | Hướng điều tra ban đầu |
|---|---|---|---|
| Lỗi | Thành công | Thành công | DNS/client resolver/search domain |
| Thành công | Lỗi | Thành công | EndpointSlice/Service dataplane/policy |
| Thành công | Lỗi | Lỗi | Ứng dụng/CNI/NetworkPolicy/Node |
| Thành công | Thành công | Thành công | Lỗi cao hơn như HTTP/TLS/session hoặc intermittent |

**Đừng bỏ qua yếu tố Node.** Một request qua Service trên Node A có thể hoạt động trong khi Node B lỗi vì rules chưa đồng bộ, endpoint locality hoặc firewall path khác.

### 12.5. Bước 4 — Kiểm tra dataplane đang vận hành

Các câu hỏi:

- kube-proxy có đang được cài đúng trên những Node cần thiết không?
- Cluster dùng iptables, IPVS, nftables hay eBPF replacement?
- Nếu dùng replacement, agent trên Node client/backend có healthy không?
- Có lỗi sync Service/EndpointSlice hoặc thiếu quyền watch API không?
- Có mismatch dual-stack, protocol (TCP/UDP/SCTP), NodePort hay localhost/hostNetwork không?
- Có dấu hiệu conntrack exhaustion, packet drop, route/masquerade sai?

Lệnh đọc tham khảo, nếu được phép:

```bash
kubectl --context <APPROVED_CONTEXT> -n kube-system \
  get daemonsets

kubectl --context <APPROVED_CONTEXT> -n kube-system \
  get pods -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get endpointslices \
  -l kubernetes.io/service-name=<SERVICE_NAME>
```

**Không tự patch DaemonSet, tắt kube-proxy hoặc chạy lệnh thay đổi kernel rules** trong lúc đang thu thập bằng chứng. Nếu cần inspect conntrack/iptables/nftables/eBPF maps, chuyển sang runbook của nền tảng và tài khoản được ủy quyền, xem xét việc lộ thông tin mạng/khóa dữ liệu qua debug output.

### 12.6. Bước 5 — Kiểm tra NodePort/LoadBalancer và traffic policy

Nếu chỉ traffic **từ ngoài** bị lỗi:

- Cloud/on-prem LB có nhận client, health check và route Node đúng không?
- LB chuyển về NodePort, Pod IP hoặc gateway nào?
- Node firewall/security group cho phép cổng và source CIDR không?
- Với `externalTrafficPolicy: Local`, Node nhận traffic có endpoint local Ready không?
- Source IP đã bị SNAT ở một lớp nào trước backend?
- Có sự cố dual-stack/public DNS, TLS termination, Ingress/Gateway không?

Không kết luận lỗi Service VIP nội bộ chỉ vì `EXTERNAL-IP=<pending>` hoặc NodePort bị chặn từ máy cá nhân. Đó có thể là vấn đề LB provisioning và firewall **ngoài cluster dataplane**.

### 12.7. Bước 6 — Kiểm tra intermittent/long-lived connections

Nếu request mới thành công nhưng gRPC connection lâu sống bị reset:

- Pod backend vừa rollout/terminate?
- Connection pool/client có retry đúng không?
- Readiness có chuyển trước shutdown không?
- Existing flow/NAT state còn trỏ tới Pod đã chết?
- Client có DNS cache hoặc keep-alive giữ endpoint cũ không?
- External LB/Ingress có idle timeout hoặc session affinity?

Hành vi này khác lỗi **Service không có backend**. Đôi khi cần chỉnh shutdown/retry, không phải sửa iptables.

## 13. Bảng sự cố thường gặp và hướng xử lý

| Triệu chứng | Tầng cần xem | Bằng chứng nên thu thập | Không nên làm ngay |
|---|---|---|---|
| `nslookup service` trả NXDOMAIN | DNS/tên/namespace | FQDN, CoreDNS, `resolv.conf`, Service tồn tại | Restart kube-proxy |
| DNS trả ClusterIP nhưng HTTP timeout | Endpoint/dataplane/app | Service port, EndpointSlice, gọi VIP và Pod IP | Đổi cluster DNS |
| Service không có EndpointSlice backend | Selector/readiness | Service selector, Pod labels/conditions | Xóa rule iptables |
| EndpointSlice có backend nhưng app `Connection refused` | App port/targetPort | Pod IP:port, container listening, EndpointSlice ports | Scale Deployment vô điều kiện |
| Pod IP được, VIP không được | Dataplane/policy | VIP, traffic policies, agent sync, Node path | Kết luận CNI hoàn toàn hỏng |
| Một Node gọi VIP được, Node khác không | Node-local dataplane/CNI/policy | Pod client trên từng Node, agent status, route/firewall | Restart mọi Node cùng lúc |
| NodePort từ ngoài timeout nhưng ClusterIP OK | Node firewall/LB/network ingress | NodeIP:nodePort, security group, nodePortAddresses | Sửa Pod labels ngẫu nhiên |
| LoadBalancer `EXTERNAL-IP <pending>` | LB controller/provider | Service Events, LB controller status | Sửa kube-proxy kernel rules |
| externalTrafficPolicy Local và Node không có backend | Policy/locality | Node nhận traffic, Pod placement, EndpointSlice conditions | Mở rộng NodePort không kiểm soát |
| internalTrafficPolicy Local làm client lỗi | Policy/locality | Có endpoint local trên Node client không? | Đổi readiness thành luôn true |
| Một Pod nhận hầu hết gRPC requests | Long-lived connection/L4 balancing | Số TCP connections, keep-alive, backend ID | Đòi mỗi RPC luân phiên Pod |
| Sau rollout còn kết nối tới Pod cũ | Conntrack/flow/client pool | Terminating endpoint, client reconnect, graceful shutdown | Force-delete tất cả Pod |
| kube-proxy DaemonSet không tồn tại | Kiến trúc cluster | Dataplane replacement nào đang chạy? | Cài lại kube-proxy khi chưa rõ |
| `iptables` không có chain Kubernetes | Proxy mode/replacement | nftables/IPVS/eBPF config, Node đúng chưa | Kết luận Service chưa có |
| NetworkPolicy chỉ làm lỗi cross-node | CNI/network policy/topology | Source/destination IP, Node, policy thực thi | Xóa toàn bộ NetworkPolicy |
| ClusterIP hoạt động nhưng HTTPS báo sai certificate | TLS/hostname/SNI | Certificate, Host/SNI, Ingress/service chain | Chỉnh Service targetPort không có bằng chứng |
| Pod `Ready` nhưng API trả 500 | Ứng dụng/readiness semantics | App logs/metrics, dependency, readiness implementation | Quy lỗi kube-proxy |
| DNS headless trả nhiều Pod IP nhưng client không cân bằng | Headless/client choice | DNS response, client resolver/load balancing | Đòi kube-proxy chọn Pod cho headless |

### 13.1. Lấy bằng chứng thay vì “reset mạng”

Các thao tác sửa trực tiếp kernel state như xóa conntrack table, flush iptables, xóa BPF maps hoặc khởi động lại agent diện rộng **có thể phá các kết nối đang phục vụ**. Những hành động đó đòi runbook/sự đồng thuận của đội quản trị và đánh giá ảnh hưởng.

Trong nhiều tình huống lỗi chỉ vì Service selector trỏ sai nhãn, Deployment thiếu readiness hoặc Pod listen nhầm port. **Giải quyết ở cấp Kubernetes object/ứng dụng** thường an toàn và bền vững hơn việc sửa tạm packet rules.

### 13.2. Không nhầm netstat/listen với Service VIP

Một kỹ sư chạy lệnh nghe cổng trên Node rồi không thấy process lắng nghe ở `ClusterIP:80`. Với dataplane kernel NAT hoặc eBPF, điều này **có thể hoàn toàn bình thường** vì Service VIP không nhất thiết tương ứng process userspace listening socket.

Hãy kiểm tra bằng **request từ Pod client tới VIP** và tình trạng EndpointSlice/dataplane, thay vì dùng netstat của Node làm bằng chứng duy nhất.

### 13.3. Không nhầm DNS và EndpointSlice của headless Service

Với headless Service, tên chung có thể trả các backend IP; trong một số trường hợp tên theo Pod được tạo dựa trên hostname/subdomain và endpoint conditions. Điều này khác việc DNS trả một ClusterIP cho Service thông thường.

Nếu cần kết nối trực tiếp member `db-1.db-headless`, ứng dụng thường có trách nhiệm lựa chọn/retry. Không mặc định đường headless “có kube-proxy cân bằng phía sau” như Service ClusterIP.

## 14. Runbook vận hành: kiểm soát thay đổi Service dataplane

Khi cần chỉnh Service traffic policy, chuyển dataplane hoặc thay đổi nền tảng mạng, hãy xác định **phạm vi ảnh hưởng** và **đường kiểm thử** trước.

### 14.1. Checklist trước khi sửa Service

1. **Xác minh context, namespace và owner** của Service/workload.
2. Đọc `type`, `clusterIP`/IP families, protocol, `port`, `targetPort`, selector.
3. Xem EndpointSlice, readiness, Pod placement và Node health.
4. Phân loại traffic: client trong cluster, NodePort, LoadBalancer, Ingress/Gateway, cross-zone.
5. Xác minh dataplane thật: kube-proxy mode hay replacement, version và health.
6. Đánh giá NetworkPolicy, firewall, source IP preservation, TLS/Host/SNI.
7. Dự kiến tác động lên kết nối đang sống, client retry, session affinity và load.
8. Chuẩn bị staging test, canary nếu hỗ trợ và phương án rollback phù hợp.
9. Đảm bảo quyền RBAC đúng mức; không mượn quyền cluster-admin cho thử nghiệm thông thường.
10. Theo dõi metric/log/trace phù hợp, không phát tán dữ liệu nhạy cảm.

### 14.2. Điều kiện Go/No-go

| Hạng mục | Có thể tiếp tục khi | Nên dừng khi |
|---|---|---|
| Backends | EndpointSlice đúng, readiness có nghĩa | Không biết selector/targetPort thực |
| Dataplane | Xác định rõ component chịu trách nhiệm | Không rõ đang dùng kube-proxy hay replacement |
| CNI | Pod-to-Pod qua Node cần thiết hoạt động | Mạng liên Node đang lỗi chưa phân tích |
| Traffic policy | Biết tác động tới endpoint locality/source IP | Đổi `Local` nhưng không có endpoint trên Node nhận traffic |
| External LB | Health checks, routes, firewall được xác nhận | Không biết LB đang gửi NodePort hay Pod IP |
| Client | Retry/timeouts và connection drain phù hợp | App giữ TCP session lâu mà không reconnect được |
| Rollback | Có manifest/helm values và lộ trình khôi phục dataplane | Chỉ có kế hoạch “cài lại kube-proxy” khi migration lỗi |
| Quan sát | Có kiểm thử DNS, VIP, backend và tỷ lệ lỗi | Chỉ dùng một lần `curl` làm bằng chứng |

### 14.3. Thay đổi selector/port trong Service

Trên một Service có selector, phần lớn thay đổi hợp lệ được API server lưu rồi các controller/agent đối soát. Tuy nhiên:

- Chuyển selector có thể làm tập endpoint thay đổi rất nhanh, thậm chí tạm rỗng.
- Đổi Service port hoặc targetPort có thể làm client gọi cổng cũ lỗi.
- Đổi protocol TCP/UDP ảnh hưởng hoàn toàn ngữ nghĩa kết nối.
- Một số field Service không thể thay đổi tự do sau khi tạo, hoặc có quy tắc validation/immutable.
- GitOps có thể revert sửa tay nếu desired state từ repo chưa cập nhật.

Review/diff trước khi apply, quan sát EndpointSlice/Service metrics và cả đường kết nối client khi rollout. Đừng chỉ dùng `kubectl apply --dry-run=server` làm bằng chứng traffic sẽ chuyển đúng; dry-run **không thực hiện scheduling hay packet forwarding**.

### 14.4. Thay đổi externalTrafficPolicy

Ví dụ chuyển LoadBalancer từ `Cluster` sang `Local` có thể nhằm giữ client source IP. Trước khi đổi:

1. Xác định backend đang được phân bố trên các Node nào.
2. Kiểm tra LB health check loại trừ Node không có endpoint local như thế nào.
3. Đánh giá số endpoint local, traffic skew và capacity tại Node nhận lưu lượng.
4. Xác minh firewall, source CIDR và security policy.
5. Test request từ ngoài, theo dõi backend logs/metrics **không chứa bí mật**.
6. Có kế hoạch đảo policy khi health check/routing không đáp ứng.

Đừng dùng `externalTrafficPolicy: Local` như một cách “cứu Service” khi backend không Ready; nó có thể làm **giảm** số endpoint hợp lệ từ góc nhìn Node nhận traffic.

### 14.5. Migrating từ kube-proxy sang eBPF replacement

Đây là thay đổi **nền tảng cluster**, không phải thao tác thuộc phạm vi một namespace. Một kế hoạch cấp production nên bao gồm:

- Ma trận phiên bản Kubernetes, Linux kernel, CNI, Node OS/arch.
- Cách disable/bypass kube-proxy theo hướng dẫn nhà cung cấp, không làm bằng lệnh bất kỳ.
- Thử ClusterIP, NodePort, LoadBalancer, headless, ExternalName, dual-stack và UDP khi có dùng.
- Test internal/externalTrafficPolicy, source IP, sessionAffinity, health check và hostNetwork.
- Test NetworkPolicy, ingress/gateway, mesh và observability.
- Kiểm tra reconnect của kết nối đang sống khi chuyển dataplane.
- Kế hoạch Node canary/rollout và rollback **được nhà cung cấp hỗ trợ**.
- Phương án ứng cứu khi Service VIP lỗi nhưng API server/CNI Pod IP còn hoạt động.

**Không gỡ kube-proxy trước khi dataplane thay thế đã sẵn sàng nhận trách nhiệm**, và không chạy hai implementation không tương thích song song theo suy đoán.

### 14.6. Xem xét security và quyền truy cập

Service ClusterIP làm việc trong mạng cluster, nhưng không phải ACL cho phép/tránh user cụ thể. NodePort/LoadBalancer tạo thêm bề mặt nhận traffic từ mạng bên ngoài tùy firewall và provider.

Để bảo vệ:

- Dùng NetworkPolicy khi CNI thực thi; kiểm tra ingress/egress từ Pod.
- Kiểm soát nguồn truy cập vào LB/NodePort qua firewall/security groups.
- Dùng TLS/mTLS, authn/authz của ứng dụng, Secret quản lý an toàn.
- Hạn chế quyền sửa Services, EndpointSlices và controller liên quan bằng RBAC/admission.
- Cảnh giác với Service không selector trỏ tới endpoint ngoài cluster; xác minh nguồn EndpointSlice và quản lý ownership.
- Ghi audit thay đổi Service/NetworkPolicy, nhưng tránh dump payload nhạy cảm vào logs/tickets.

**Dataplane khỏe không đồng nghĩa workload được bảo mật**; forwarding chỉ quyết định packet đi đâu theo quy tắc.

## 15. Các tình huống phân tích

### 15.1. Tình huống A — DNS đúng, không có endpoint

Một Service `inventory-api` có:

```text
ClusterIP: 10.96.70.10
DNS query: inventory-api.shop.svc.cluster.local -> 10.96.70.10
HTTP request: connection refused
EndpointSlice: không có backend Ready
Pod inventory-v2: Running, Ready
```

Điều tra thấy:

```yaml
# Service:
selector:
  app: inventory

# Pod:
metadata:
  labels:
    app: inventory-v2
```

**Kết luận:** điều kiện chọn backend ở tầng API không khớp. Việc sửa kube-proxy hoặc CoreDNS sẽ không tự khôi phục trạng thái mong muốn. Cần review selector/Pod labels, sửa manifest nguồn rồi chờ EndpointSlice hội tụ.

### 15.2. Tình huống B — Client kết nối từ Node không có endpoint local

Service `payments` có `internalTrafficPolicy: Local`. Backend Pod chỉ chạy trên Node A và B, nhưng client nằm trên Node C.

```text
Node A: payment Pod Ready
Node B: payment Pod Ready
Node C: client Pod, không có payment endpoint local
```

Client C gọi ClusterIP thất bại mặc dù endpoint toàn cluster có hai Pod Ready. **Đây có thể là kết quả đúng của chính sách Local**, không nhất thiết là lỗi kube-proxy.

Cách sửa tùy mục tiêu: nếu phải dùng backend local, cần bảo đảm có endpoint phù hợp trên Node C; nếu được phép gọi toàn cluster, đánh giá chuyển policy sang Cluster. Đừng thay policy khi chưa hiểu yêu cầu latency hoặc data locality.

### 15.3. Tình huống C — externalTrafficPolicy Local và load balancer

Một external LB gửi kết nối tới ba Node. Service `edge-api` chỉ có Pod Ready trên hai Node; Node thứ ba không có endpoint local, nhưng LB vẫn chuyển traffic tới nó.

Kết quả: một phần request thất bại mặc dù `ClusterIP` nội bộ hoạt động.

Các câu hỏi:

- LB health check có loại Node không có endpoint local không?
- LoadBalancer Service/NodePort đang hoạt động ở mode nào?
- Deployment replica placement có đáp ứng traffic topology mong muốn?
- Có source IP preservation requirement khiến nhóm chọn `Local`?
- Có thể dùng `Cluster` mà vẫn đáp ứng nhu cầu bảo mật/quan sát không?

**Không đặt tất cả Pod lên một Node chỉ để “có endpoint local” mà làm mất high availability.**

### 15.4. Tình huống D — gRPC giữ một backend quá lâu

Một client tạo một kênh gRPC dài sống tới `user-api`. Backend A nhận hầu hết RPC, trong khi backend B/C ít request.

Nguyên nhân có thể là Service L4 đã chọn backend cho **kết nối TCP ban đầu**, còn các RPC tiếp tục multiplex trên connection đó. Việc thêm Pod không làm gRPC channel tự cân bằng từng RPC.

Các phương án được cân nhắc tùy kiến trúc:

- Client-side gRPC load balancing phù hợp với service discovery.
- Proxy L7 phù hợp hỗ trợ routing theo request.
- Connection lifecycle/limits hợp lý.
- Giám sát active connections và số RPC thực tế theo Pod.

**Không coi điều này là bằng chứng thuật toán Service “bị hỏng”** nếu test được thiết kế bằng đúng một kết nối dai dẳng.

### 15.5. Tình huống E — DNS lỗi nhưng VIP trực tiếp thành công

Một Pod dùng `wget http://orders-api/` và nhận lỗi resolve, nhưng `wget http://10.96.45.20:8080/` thành công. Điều này gợi ý **dataplane Service vẫn xử lý được đường qua VIP**; tập trung DNS search domain, CoreDNS health, DNS policy/NetworkPolicy thay vì reset kube-proxy.

Lưu ý thử qua IP khi ứng dụng yêu cầu Host header/TLS SNI có thể không tương đương. Trong tình huống HTTP đơn giản của lab, hai phép thử dễ so sánh hơn.

### 15.6. Tình huống F — thiếu DaemonSet kube-proxy

Cluster managed Kubernetes không có `DaemonSet/kube-proxy` trong namespace hệ thống. Một kỹ sư đề nghị cài kube-proxy để sửa Service không kết nối được.

Trước tiên phải kiểm tra kiến trúc. Nếu cluster có eBPF replacement đang quản lý Service VIP, việc cài kube-proxy có thể gây xung đột. Cần kiểm tra health agent, maps/routing theo công cụ của nhà cung cấp, EndpointSlice và source/target policy.

**Không có process tên kube-proxy không đồng nghĩa thiếu chức năng kube-proxy**; chức năng có thể được cung cấp bởi implementation khác.

### 15.7. Tình huống G — Pod chuyển Node và kết nối cũ bị ngắt

Một Pod backend `orders-abc` bị reschedule và nhận Pod IP mới. EndpointSlice cập nhật, các kết nối mới qua Service thành công nhưng một số kết nối cũ lỗi.

Điều này tương thích với thực tế **Service ổn định tên/VIP nhưng không di chuyển TCP session cũ sang Pod khác**. Cần client retry, graceful shutdown, readiness và xử lý side effect idempotent; không chỉ điều chỉnh packet rules.

## 16. Câu hỏi và bài tập tự kiểm tra

### Bài 1 — Vẽ packet path

Cho:

```text
Client Pod:       10.244.1.5
Service ClusterIP:10.96.20.10
Service port:     80
Backend A:        10.244.2.11:8080
Backend B:        10.244.3.12:8080
```

Hãy mô tả:

1. DNS của Service ClusterIP thông thường trả gì?
2. Dataplane dùng những thông tin nào để biết hai backend?
3. DNAT từ tuple đích nào sang tuple đích nào, theo mô hình NAT thường gặp?
4. CNI/Pod routing làm gì sau khi backend đã được chọn?
5. Tại sao client không cần biết Pod IP để mở kết nối tới Service?
6. Nếu Pod A mất đi và Pod C thay thế, kết nối TCP cũ đến A có tự chuyển sang C không?

**Gợi ý:** tách DNS, EndpointSlice, dataplane, Pod network và trạng thái kết nối.

### Bài 2 — Phân biệt điều kiện tạo EndpointSlice

Service:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: profile
  namespace: shop
spec:
  selector:
    app: profile
  ports:
    - name: web
      port: 80
      targetPort: http
```

Pod:

```yaml
metadata:
  labels:
    app: profile-v2
spec:
  containers:
    - name: api
      ports:
        - name: http
          containerPort: 8080
```

Trả lời:

- Pod có được Service chọn không?
- Trường `targetPort: http` có ánh xạ tới cổng nào **nếu** Pod được chọn và cấu hình hợp lệ?
- Khi DNS vẫn trả ClusterIP nhưng Service không trả HTTP, nên xem những object nào?
- Có cần sửa kernel rule để sửa mismatch selector không?

**Đáp án định hướng:** nhãn không khớp, nên Pod không trở thành backend; nếu nhãn khớp thì tên port `http` ánh xạ 8080.

### Bài 3 — So sánh các mode

Viết một bảng ba cột đối chiếu iptables, IPVS và nftables theo:

- Kernel data structure/cơ chế chính.
- Phần kube-proxy cần theo dõi/lập trình.
- Công cụ/nguồn quan sát phù hợp khi sự cố.
- Vì sao không thấy một chain `KUBE-SVC-*` không đủ kết luận dataplane hỏng.

Sau đó giải thích vì sao **eBPF replacement** cũng cần biết Service và backend mặc dù không dùng cùng rule format.

### Bài 4 — NAT và source IP

Một external client đi qua LoadBalancer tới NodePort, rồi tới backend Pod. Tại backend, IP nguồn quan sát được là Node IP thay vì client IP.

Hãy liệt kê các lớp có thể làm thay đổi nguồn:

1. External LB hoặc proxy đứng trước.
2. NodePort/Service dataplane và policy.
3. CNI/masquerade/network routing.

Vì sao đổi `externalTrafficPolicy: Local` có thể giúp trong một số cấu hình nhưng không bảo đảm giữ IP gốc nếu **LB phía trước đã SNAT**?

### Bài 5 — externalTrafficPolicy: Local

Giả sử có Service NodePort với chính sách Local:

```text
Node A: Backend Ready
Node B: Không có backend
Node C: Backend Ready
```

External LB vẫn gửi một phần request tới Node B. Dự đoán kết quả; nêu tác dụng của health check Node và điều kiện để dùng Local an toàn. Chọn giữa phân bố Pod, điều chỉnh LB health check và thay policy có cân nhắc — không chỉ thêm toleration hoặc sửa DNS.

### Bài 6 — internalTrafficPolicy: Local

Một Pod client trên Node D gọi Service có endpoint Ready trên Node A/B, không có endpoint local D. Nếu `internalTrafficPolicy: Local`, vì sao request có thể lỗi dù EndpointSlice có hai backend Ready trên toàn cluster?

Nếu không có yêu cầu gọi backend local, nên cân nhắc thay đổi gì? Nếu buộc phải local để giảm chi phí/độ trễ, nên bảo đảm điều gì về placement backend?

### Bài 7 — Long-lived connection

Một ứng dụng gửi 50.000 RPC qua một gRPC channel duy nhất tới ClusterIP. Dữ liệu cho thấy một Pod nhận đa số RPC.

- Vì sao kết quả này **không tự chứng minh** Service load balancing hỏng?
- Conntrack/flow state có vai trò gì?
- Có nên kỳ vọng mỗi HTTP/2 stream được kube-proxy phân phối riêng không?
- Khi nào cần cân nhắc client-side LB hoặc proxy L7?

### Bài 8 — Headless và ExternalName

So sánh:

```yaml
# A. Headless
spec:
  clusterIP: None
  selector:
    app: db

# B. ExternalName
spec:
  type: ExternalName
  externalName: db.example.invalid
```

Trả lời:

- Kiểu nào dùng DNS để trả các endpoint IP theo Service/Pod thường gặp?
- Kiểu nào chủ yếu trả alias DNS?
- Kiểu nào tạo Service VIP để kube-proxy chuyển tiếp theo mô hình ClusterIP thông thường?
- Cần cẩn thận điều gì về TLS SNI/hostname với ExternalName?

### Bài 9 — DNS và dataplane cùng lúc bị nghi lỗi

Bạn có kết quả:

```text
nslookup orders-api -> lỗi
wget http://<ClusterIP>:8080 -> thành công
wget http://<PodIP>:8080 -> thành công
```

Đề xuất ít nhất bốn phép kiểm tra ở tầng DNS/client. Có nên khởi động lại kube-proxy ngay không? Vì sao?

### Bài 10 — Service có IP nhưng không có endpoint

`kubectl get svc` báo:

```text
NAME        TYPE        CLUSTER-IP
demo-empty  ClusterIP   10.96.40.22
```

`kubectl get endpointslices -l kubernetes.io/service-name=demo-empty` không hiển thị backend nào. Hãy phân tích:

- Service có tồn tại không?
- DNS có thể vẫn trả gì?
- VIP có backend nào để chuyển tiếp không?
- Chẩn đoán selector, Pod labels và readiness ra sao?
- Vì sao đây không tự chứng minh kube-proxy down?

### Bài 11 — Kiến trúc cluster không có kube-proxy

Một Kubernetes cluster dùng eBPF-based Service forwarding và không có kube-proxy DaemonSet.

1. Điều gì vẫn phải được triển khai để ClusterIP hoạt động?
2. Nguồn thông tin backend vẫn có thể là API object nào?
3. Vì sao kiểm tra iptables có thể không thấy Service rules?
4. Bạn cần kiểm tra agent/map/health bằng công cụ của sản phẩm nào?
5. Có nên cài thêm kube-proxy khi chưa xác minh mode replacement không?

### Bài 12 — Service VIP khác Pod IP

Cho một Service `payments` có ClusterIP giữ nguyên suốt tuần nhưng Pod backend được rollout ba lần.

Hãy phân biệt:

- Tính ổn định của **Service VIP/DNS**.
- Vòng đời của **Pod IP/UID**.
- Vòng đời của **TCP connection**.
- Thời gian **EndpointSlice/dataplane** hội tụ.
- Tại sao ứng dụng cần retry idempotent và graceful shutdown.

### Bài 13 — Triệu chứng sau rollout

Một Deployment có ba Pod mới `Ready` nhưng 2% request vào Service thất bại ngay sau rollout. Chỉ số lỗi giảm dần sau vài phút.

Hãy đưa ra các giả thuyết và cách kiểm chứng:

- Client keep-alive và kết nối tới Pod đang terminate.
- Pod readiness không phản ánh trạng thái dependency.
- EndpointSlice/dataplane update trễ.
- External LB health check/caching.
- Conntrack/connection pool và timeout.

**Tránh quy mọi lỗi hội tụ thành “kube-proxy cần restart”** khi chưa kiểm tra bằng chứng.

### Bài 14 — Review một Service phơi ra Internet

Một đội muốn đổi Service từ ClusterIP sang LoadBalancer để demo. Bạn sẽ yêu cầu gì trước khi approve?

- Môi trường, owner và phạm vi IP được phép truy cập.
- Authn/authz, TLS và source restriction.
- Firewall/security group, DNS public, LB controller/provider.
- Chi phí, rate limiting, quan sát và rollback.
- Chứng minh Pod backend/EndpointSlice/readiness phù hợp.

Vì sao chỉ thay `type: LoadBalancer` không bảo đảm có ngay public endpoint?

### Bài 15 — Thực hành từ kết quả lab

Sau khi chạy lab:

1. Ghi tên hai Service và ClusterIP của chúng.
2. Liệt kê Pod backend và so sánh Pod IP với EndpointSlice.
3. Truy vấn DNS `demo-svc`.
4. Gửi 12 kết nối HTTP mới và ghi lại hostname backend nhìn thấy; vì sao không bắt buộc thấy đều ba Pod?
5. Gọi trực tiếp ClusterIP:80 rồi backend PodIP:8080.
6. Giải thích tại sao `demo-empty` có VIP nhưng chưa chuyển tiếp được.
7. Sửa selector của `demo-empty` trong manifest lab, apply và kiểm tra EndpointSlice hội tụ.
8. Scale backend-demo về 0 **chỉ trên lab**, quan sát sự khác nhau giữa tồn tại Service và tồn tại endpoint.
9. Scale lại 3, xem readiness rồi xác nhận request phục hồi.
10. Dọn namespace/cluster chỉ khi chắc chắn thuộc quyền bạn.

### Bài 16 — Thiết kế cây troubleshooting

Hãy viết một checklist gồm **tối đa 10 phép kiểm tra**, sắp xếp từ rẻ/ít quyền tới chuyên sâu, cho kịch bản:

```text
Client Pod không gọi được http://inventory-api:8080
```

Checklist phải phân biệt:

- DNS FQDN và `resolv.conf`.
- Service type/port/selector.
- EndpointSlice conditions.
- Pod IP direct và ứng dụng listen.
- Service VIP direct.
- NetworkPolicy/CNI/Node.
- kube-proxy vs eBPF replacement.
- Traffic policy/conntrack.
- Quyền cần thiết khi debug Node.

Giải thích ở bước nào được phép kết luận “cần escalate cho đội dataplane”.

## 17. Câu hỏi phản biện: những suy luận sai thường gặp

**Sai:** “Service là một process đang listen trên ClusterIP.”  
**Đúng:** ClusterIP là địa chỉ logic; dataplane kernel hoặc implementation khác có thể chuyển tiếp mà không có process lắng nghe VIP theo cách truyền thống.

**Sai:** “Mọi packet đều đi xuyên qua process kube-proxy.”  
**Đúng:** kube-proxy thường lập trình kernel rules/virtual services, còn kernel xử lý packet.

**Sai:** “kube-proxy phân giải tên Service.”  
**Đúng:** cluster DNS thường phục vụ phân giải; kube-proxy/alternative dataplane chuyển tiếp packet tới VIP.

**Sai:** “Có ClusterIP thì chắc chắn có backend.”  
**Đúng:** cần EndpointSlice và endpoint đủ điều kiện theo Service/traffic policy.

**Sai:** “Pod có label khớp nghĩa là ứng dụng đang lắng nghe cổng.”  
**Đúng:** labels chỉ giúp selector, còn readiness/port/application là vấn đề khác.

**Sai:** “DNS trả đúng VIP chứng minh kube-proxy khỏe.”  
**Đúng:** DNS và forwarding có thể lỗi độc lập.

**Sai:** “Không có iptables chain Kubernetes là kube-proxy hỏng.”  
**Đúng:** cluster có thể dùng IPVS, nftables, eBPF hoặc một cấu hình khác; cần xác định kiến trúc thực.

**Sai:** “Không có kube-proxy DaemonSet là cluster thiếu Service routing.”  
**Đúng:** dataplane replacement có thể thực hiện chức năng đó.

**Sai:** “Service luôn cân bằng đều từng HTTP request.”  
**Đúng:** Service thường cân bằng ở L4/flow; keep-alive và gRPC có thể giữ cùng backend.

**Sai:** “Dùng `externalTrafficPolicy: Local` thì mọi Node tự có backend.”  
**Đúng:** policy chỉ giới hạn lựa chọn backend; Node không có endpoint local có thể không phục vụ.

**Sai:** “Service headless cũng có một VIP để kube-proxy load balance.”  
**Đúng:** headless `clusterIP: None` thường dùng DNS để công bố endpoint IP trực tiếp.

**Sai:** “ExternalName là một proxy tới URL bên ngoài.”  
**Đúng:** nó chủ yếu là DNS alias; không tự terminate TLS hay rewrite Host/SNI.

**Sai:** “Pod IP thay đổi là mọi kết nối cũ qua Service sẽ tự chuyển sang Pod mới.”  
**Đúng:** Service giữ điểm truy cập cho kết nối **mới**, còn kết nối đã thiết lập có trạng thái riêng; client cần reconnect/retry.

**Sai:** “Chỉnh rule iptables bằng tay là cách lâu dài sửa Service selector sai.”  
**Đúng:** controller sẽ đối soát API state; hãy sửa Kubernetes object/ứng dụng và kiểm tra health.

**Sai:** “CNI luôn thực hiện Service load balancing.”  
**Đúng:** CNI/Pod networking và Service dataplane là trách nhiệm phân biệt; có sản phẩm tích hợp cả hai.

## 18. Tổng kết

**Service** cung cấp một giao diện mạng ổn định như **ClusterIP:port**, trong khi Pod backend có thể được tạo, xóa và đổi IP. Kubernetes duy trì **EndpointSlice** để mô tả các backend/conditions; cluster DNS giúp client tìm tên Service; còn **kube-proxy hoặc dataplane thay thế** chịu trách nhiệm hiện thực hóa chuyển tiếp từ điểm truy cập Service tới backend hợp lệ.

Trong nhiều cluster, kube-proxy hoạt động như một **controller lập trình dataplane trong kernel**, qua iptables, IPVS hoặc nftables tùy mode; nó **không phải HTTP reverse proxy** và không xử lý từng packet ở userspace theo cách đơn giản. Một số cluster dùng **eBPF-based Service load balancing** hoặc implementation khác, có thể không có kube-proxy nhưng vẫn cung cấp Service routing. Vì vậy, **phải xác định dataplane thực tế trước khi chọn công cụ debug**.

Đường packet thường liên quan **DNS → VIP → chọn endpoint → DNAT/routing/NAT state → Pod IP → response**. Chính sách `externalTrafficPolicy`, `internalTrafficPolicy`, session affinity, readiness và endpoint terminating có thể làm tập đích hoặc hành vi source IP khác đi. **Một kết nối TCP đã thiết lập không tự chuyển sang backend khác chỉ vì EndpointSlice đổi.**

Khi troubleshooting, hãy kiểm tra theo tầng: **tên/namespace và DNS**, **Service selector/ports**, **EndpointSlice readiness**, **Pod IP/CNI/NetworkPolicy**, rồi mới tới **Service dataplane, NodePort/LoadBalancer và conntrack**. Một Service tồn tại nhưng không có endpoint, một DNS record đúng nhưng backend không Ready, hoặc một gRPC channel giữ một Pod đều có thể là kết quả hợp lý của kiến trúc — không nhất thiết là lỗi kube-proxy.

Vận hành an toàn bắt đầu từ **trạng thái mong muốn và bằng chứng thực tế**: sửa manifest/selector/Pod readiness khi lỗi ở API hoặc ứng dụng, xác minh context và phạm vi sở hữu, kiểm thử đường dữ liệu từ client, tránh thay kernel rules hoặc tắt proxy vô điều kiện. Nắm rõ ranh giới này giúp triển khai, giám sát và khắc phục sự cố Service trên Kubernetes chính xác, ít gián đoạn và có khả năng phục hồi.
