# kube-proxy hoặc thành phần thay thế trong luồng truy cập Service

> **Phạm vi:** Bài học thuộc chương **Kiến trúc cụm** của mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Mục tiêu là hiểu cách Kubernetes chuyển lưu lượng đến workload qua Service, từ mô hình trạng thái mong muốn trong API đến các quy tắc xử lý gói tin trên node. Kiến thức này là nền tảng để triển khai, cập nhật, giám sát và khắc phục sự cố liên quan tới Service, Pod networking, scheduling, quyền truy cập và vận hành cluster an toàn.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao **Service** cần một **dataplane thực thi** trên các node; phân biệt rõ vai trò của kube-proxy, CoreDNS, EndpointSlice, CNI và load balancer bên ngoài.
- Mô tả đường đi của một request tới **ClusterIP**, **NodePort** và **LoadBalancer**, cũng như khác biệt của **headless Service** và **ExternalName**.
- Hiểu cơ chế cơ bản của **kube-proxy** ở những chế độ thường gặp (iptables, IPVS, nftables tùy phiên bản) và **thành phần thay thế bằng eBPF**.
- Biết traffic được chọn đến **Pod endpoint** nào, vai trò của readiness, connection tracking, NAT và các chính sách lưu lượng.
- Thực hành kiểm tra từ DNS, Service selector, EndpointSlice, Pod, node đến dataplane; khoanh vùng nguyên nhân khi Service không truy cập được.
- Nhận diện những giả định sai gây sự cố khi thay kube-proxy hoặc mở rộng cluster.

## 1. Vấn đề: Pod thay đổi nhưng client cần điểm truy cập ổn định

Pod là đơn vị chạy workload trên Kubernetes. Một Deployment có thể tạo Pod mới khi scale, rolling update hoặc thay Pod bị lỗi. **Tên, IP và node của Pod có thể thay đổi**. Nếu ứng dụng gọi trực tiếp từng Pod IP rồi lưu cứng danh sách này, nó phải tự theo dõi mọi lần thay đổi.

**Service** giải quyết bài toán địa chỉ truy cập logic: client gửi request tới tên DNS hoặc địa chỉ của Service, còn cluster duy trì tập **endpoint** là những Pod/backend có thể nhận lưu lượng. Ví dụ:

~~~text
Client Pod: 10.244.2.15
      |
      | DNS: api.demo.svc.cluster.local → 10.96.18.20
      v
Service api (ClusterIP: 10.96.18.20:80)
      |
      | Service dataplane chọn một endpoint
      +------> Pod api-abc: 10.244.1.10:8080 (node A)
      |
      +------> Pod api-def: 10.244.3.11:8080 (node B)
~~~

**Mọi địa chỉ IP ở trên chỉ để minh họa.** Địa chỉ thực phụ thuộc dải Service/Pod CIDR, CNI và cấu hình cluster.

Trong đa số cluster, địa chỉ ClusterIP là **địa chỉ ảo phục vụ cơ chế Service**, không có một "container Service" lắng nghe trên đó. Cần có thành phần cài quy tắc hoặc chương trình xử lý gói tin để **dịch địa chỉ Service sang endpoint thực**. Đây là chỗ **kube-proxy** hoặc **dataplane thay thế** tham gia.

### Một câu phân biệt để tránh nhầm

- **Service**: đối tượng API thể hiện một điểm truy cập logic và quy tắc chọn backend.
- **EndpointSlice**: đối tượng API mô tả các endpoint thực và điều kiện của chúng.
- **kube-proxy / Service dataplane**: thành phần hiện thực việc đưa **gói tin** đến endpoint theo Service.
- **CNI và mạng Pod**: cung cấp khả năng Pod liên lạc với nhau qua các node; có thể cùng một sản phẩm đảm nhiệm cả CNI lẫn Service dataplane.
- **CoreDNS**: giúp phân giải **tên** Service; không trực tiếp chọn backend hay chuyển tiếp từng HTTP request.

## 2. Kiến trúc control plane và dataplane trong một truy cập Service

Kubernetes tách **mô tả mong muốn** khỏi **thao tác trên gói tin**. Trong trường hợp Service:

1. Người vận hành tạo Service, ví dụ `api`, có `selector: app: api` và `port: 80`.
2. Deployment/ReplicaSet quản lý các Pod API; Pod có IP và trạng thái sẵn sàng.
3. **EndpointSlice controller** theo dõi Service có selector và những Pod phù hợp để cập nhật EndpointSlice (gồm địa chỉ, port, điều kiện endpoint và thông tin topology khi có).
4. **CoreDNS** trả lời truy vấn DNS cho Service dựa trên tài nguyên Kubernetes.
5. **kube-proxy**, hoặc tác nhân Service của CNI/dataplane thay thế, quan sát Service và EndpointSlice qua API server rồi lập trình đường đi của gói tin trên các node.
6. Client tạo kết nối tới Service IP/port; **dataplane trên đường đi** chọn một backend theo chính sách và chuyển gói tin đến địa chỉ/port của Pod.
7. Hệ thống mạng Pod vận chuyển lưu lượng trong node hoặc qua các node; response đi về client theo cơ chế mạng và NAT/connection tracking tương ứng.

~~~mermaid
flowchart LR
    subgraph Desired["API và các vòng điều khiển"]
      S["Service: api:80"] --> E["EndpointSlice: PodIP:8080, conditions"]
      P["Pod và readiness"] --> E
    end
    DNS["CoreDNS"] -. "Tra cứu Service" .-> S
    E -. "Theo dõi qua API" .-> DP["kube-proxy hoặc Service dataplane"]
    S -. "Theo dõi qua API" .-> DP
    CL["Client Pod"] -->|"1. Hỏi DNS"| DNS
    DNS -->|"2. Trả ClusterIP"| CL
    CL -->|"3. Kết nối ClusterIP:80"| DP
    DP -->|"4. Chọn backend/biến đổi đích"| BE["Backend PodIP:8080"]
~~~

Sơ đồ diễn tả **trách nhiệm logic**. Với kube-proxy chế độ iptables/nftables/IPVS, thông thường **gói tin không đi qua một tiến trình kube-proxy làm reverse proxy ở userspace**. kube-proxy **cấu hình dataplane của kernel**, và kernel xử lý packet theo quy tắc đã được lập trình. Với eBPF, chương trình nằm ở các hook thích hợp của kernel hoặc socket; đường đi thực tế tùy triển khai.

Kết quả là kube-proxy có thể tạm thời không hoạt động nhưng các quy tắc đã lập trình **có thể vẫn xử lý một số kết nối**; tuy nhiên endpoint mới, Pod mới hay Service mới có thể **không được đồng bộ**. Vì vậy không thể chỉ dựa vào việc một request cũ thành công để kết luận Service dataplane đang khỏe.

## 3. kube-proxy là gì và không làm gì?

**kube-proxy** là tác nhân mạng Kubernetes thường chạy trên node, thường được phân phối bằng **DaemonSet** tại namespace `kube-system`. Nó xem thông tin từ API server và duy trì quy tắc chuyển tiếp Service tương ứng trên node. Tùy hệ điều hành, phiên bản và cấu hình, cách xử lý có thể khác nhau.

### 3.1. Các công việc chính

| Công việc | kube-proxy thực hiện như thế nào? |
| --- | --- |
| Phát hiện Service mới, cập nhật, bị xóa | Theo dõi API của Service |
| Biết backend nào có thể nhận lưu lượng | Theo dõi EndpointSlice và điều kiện endpoint |
| Hiện thực ClusterIP | Lập trình quy tắc chọn và dịch đến backend |
| Hiện thực NodePort | Lập trình xử lý lưu lượng tới cổng node được cấu hình |
| Hỗ trợ đường dữ liệu cho một số LoadBalancer Service | Xử lý NodePort/Service traffic theo cách triển khai của cluster và chính sách |
| Áp dụng chính sách chọn endpoint | Tôn trọng những trường liên quan như traffic policy, session affinity khi được hỗ trợ |
| Đồng bộ khi backend thay đổi | Cập nhật quy tắc hoặc bảng lập trình của dataplane |

### 3.2. Những việc không thuộc nhiệm vụ kube-proxy

- **Không build image, tạo Pod, chạy container hay lên lịch Pod:** đây là trách nhiệm của CI, controller, scheduler, kubelet và runtime.
- **Không cấp Pod IP hoặc tự xây mạng liên node:** trách nhiệm của nền tảng mạng/CNI và hạ tầng.
- **Không phải DNS server:** CoreDNS thường phân giải tên Service.
- **Không quyết định Pod có Ready hay không:** readiness được xác định qua kubelet/Pod status và thể hiện trong EndpointSlice.
- **Không trực tiếp tạo cloud Load Balancer:** thường là cloud-controller-manager hoặc bộ điều khiển tích hợp/provider khác.
- **Không phải HTTP reverse proxy/Ingress controller:** Service hoạt động chủ yếu ở **L4** (địa chỉ, cổng, TCP/UDP/SCTP trong phạm vi hỗ trợ), không tự hiểu URL, host header, cookie, TLS termination hoặc routing theo path.
- **Không phải cơ chế firewall toàn diện:** NetworkPolicy chỉ có hiệu lực khi giải pháp mạng hỗ trợ; RBAC điều khiển thao tác trên Kubernetes API, không xử lý gói tin giữa Pod.

**Chú ý:** Không phải cluster nào cũng có Pod `kube-proxy`. Một số giải pháp CNI triển khai **kube-proxy replacement** bằng eBPF hoặc cơ chế khác. Thiếu DaemonSet kube-proxy **chỉ là dấu hiệu cần xác định kiến trúc**, chưa đủ chứng minh cluster lỗi.

## 4. Theo dấu một request tới ClusterIP từ đầu đến cuối

Giả sử có:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: demo
spec:
  type: ClusterIP
  selector:
    app: catalog
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: 8080
~~~

Để tránh nhầm:

| Giá trị | Ý nghĩa |
| --- | --- |
| `catalog.demo.svc.cluster.local` | DNS name của Service trong namespace `demo`, giả sử cluster dùng domain mặc định `cluster.local` |
| `spec.clusterIP` | Địa chỉ logic cấp cho Service; giá trị cụ thể do cluster cấp nếu không chỉ định |
| `spec.ports[].port: 80` | Cổng client gửi đến Service |
| `spec.ports[].targetPort: 8080` | Cổng của endpoint/container mà Service sẽ chuyển tới |
| `spec.selector.app: catalog` | Chọn tập Pod phù hợp cho Service có selector |
| Pod IP `10.244.1.10` và `10.244.3.11` | Địa chỉ backend có thể thay đổi theo vòng đời Pod |

### Bước 1 — Tìm đích bằng DNS

Một container trong namespace `demo` thực hiện:

~~~bash
nslookup catalog
~~~

Trong cấu hình DNS cluster phổ biến, CoreDNS phân giải tên Service `catalog` thành **ClusterIP** của Service; với cùng namespace, tên ngắn thường được hỗ trợ thông qua search domain trong Pod. DNS trả về **địa chỉ Service**, không phải một danh sách Pod IP cho Service ClusterIP thông thường.

Nếu bạn dùng literal ClusterIP và kết nối thành công, truy vấn DNS không còn tham gia vào request đó. Vì vậy **lỗi DNS** và **lỗi Service dataplane** cần được kiểm tra riêng.

### Bước 2 — Client gửi packet đến Service IP:port

Client mở kết nối TCP tới `ClusterIP:80`. Packet được tạo ở network namespace của client Pod rồi đi qua đường mạng trên node. Trong cách triển khai kube-proxy iptables, các chuỗi NAT của kernel có thể bắt traffic hướng tới Service ngay trong đường đi packet và đổi đích.

Ví dụ logic chuyển tiếp:

~~~text
Before (client muốn gọi Service):
  src = 10.244.2.15:43120
  dst = 10.96.18.20:80

Service dataplane chọn backend B, xử lý kiểu DNAT:
  src = 10.244.2.15:43120
  dst = 10.244.3.11:8080

Gói tin đi tới Pod backend B qua mạng Pod.
~~~

Đây là mô hình **minh họa**. Địa chỉ nguồn có thể bị **SNAT/masquerade** tùy cấu hình và loại lưu lượng; một số eBPF implementation có thể tối ưu tại socket hoặc áp dụng chiến lược dịch gói khác, nên packet capture nhìn thấy có thể khác.

### Bước 3 — Chọn endpoint và duy trì tính nhất quán của kết nối

Dataplane sử dụng tập endpoint được phép phục vụ theo điều kiện và chính sách; nó không nhất thiết chọn round-robin cho từng HTTP request. Với TCP, một kết nối đã thiết lập thường gắn với cùng backend theo trạng thái **connection tracking (conntrack)** hoặc cơ chế tương đương. Nhiều HTTP request dùng chung một TCP connection có thể vào **một Pod**, không nhất thiết chia đều.

Với UDP, hệ thống cũng có thể duy trì thông tin ánh xạ theo flow trong một thời gian. Thuật toán chọn backend, phân bố theo session, xử lý packet và trường hợp endpoint biến mất phụ thuộc vào chế độ dataplane và cấu hình cụ thể.

### Bước 4 — Gói tin trở về client

Pod backend gửi response. Hệ thống mạng và trạng thái NAT/conntrack thực hiện các phép dịch cần thiết cho kết nối, khiến client thấy phản hồi tương ứng với đích mà nó gọi. Trong một số cấu hình, traffic sẽ theo một đường qua node khác hoặc có thể được tối ưu đường đi. Không nên mặc định **packet luôn phải đi qua một Pod kube-proxy**.

### Bước 5 — Khi Pod thay đổi

Nếu một Pod hết Ready, bị xóa hoặc có IP mới:

1. Thông tin của Pod thay đổi.
2. EndpointSlice được cập nhật (với Service có selector do controller quản lý).
3. Service dataplane đồng bộ endpoint mới.
4. **Kết nối mới** được chọn trong tập endpoint phù hợp.

**Kết nối đang mở** không có cam kết tự động chuyển sang Pod khác mà vẫn giữ được phiên TCP và trạng thái ứng dụng. Khi Pod đang kết thúc hoặc endpoint bị loại, kết nối cũ có thể bị đóng/reset hoặc tiếp tục trong một khoảng thời gian tùy cấu hình, tiến trình ứng dụng, termination grace period và dataplane.

## 5. EndpointSlice: nguồn backend mà dataplane cần

Kubernetes thường biểu diễn backend Service thông qua các đối tượng **EndpointSlice** trong cùng namespace của Service. Một Service có thể có **nhiều EndpointSlice** để mở rộng quy mô tập endpoint. EndpointSlice lưu thông tin như:

- **`addresses`:** IP của endpoint.
- **`ports`:** cổng và protocol tương ứng.
- **`conditions.ready`:** endpoint có thể được sử dụng cho lưu lượng thông thường hay không.
- **`conditions.serving` và `terminating`:** biểu diễn rõ hơn khả năng phục vụ và trạng thái đang kết thúc khi được hỗ trợ.
- **`nodeName`, `zone`, hints/topology:** dữ liệu giúp triển khai chính sách định tuyến theo vị trí khi được cấu hình.

Ví dụ rút gọn mang tính **minh họa**, không phải manifest bạn cần tự tạo để test Service thông thường:

~~~yaml
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata:
  name: catalog-example
  namespace: demo
  labels:
    kubernetes.io/service-name: catalog
addressType: IPv4
ports:
  - name: http
    protocol: TCP
    port: 8080
endpoints:
  - addresses: ["10.244.1.10"]
    conditions:
      ready: true
    nodeName: node-a
  - addresses: ["10.244.3.11"]
    conditions:
      ready: true
    nodeName: node-b
~~~

**Lưu ý quan trọng:** `kubectl get endpointslices` là công cụ quan sát. Với Service có selector bình thường, **không nên tự viết tay EndpointSlice** để "chữa" sự cố trước khi hiểu controller quản lý của nó; việc sửa thủ công có thể bị controller ghi đè hoặc tạo cấu hình không nhất quán.

### 5.1. Endpoint có phải lúc nào cũng là Pod không?

Không. Service có thể **không có selector** và được kết nối với EndpointSlice do người vận hành hoặc controller khác quản lý, ví dụ trỏ tới backend bên ngoài các Pod của cluster khi đáp ứng điều kiện. Phần lớn Service nội bộ mà người học gặp sẽ chọn Pod qua selector, nhưng đây không phải mô hình duy nhất.

### 5.2. Endpoint là danh sách tĩnh?

Không. EndpointSlice là **trạng thái quan sát có thể thay đổi**. Khi Pod Ready/NotReady, rollout, scale hoặc reschedule, tập endpoint thay đổi. Các bộ xử lý dataplane theo dõi API để cập nhật quy tắc; vì có độ trễ đồng bộ nên hệ thống phân tán có một khoảng **eventual consistency**. Một request không thành công ngay khoảnh khắc Pod vừa thay thế không tự động chứng minh API Service sai.

### 5.3. Ready, terminating và các ngoại lệ

Thông thường endpoint chưa Ready không nên được chọn cho lưu lượng bình thường. Với endpoint **terminating**, điều kiện và cách sử dụng có thêm sắc thái, đặc biệt trong traffic policy `Local` hoặc cơ chế phục vụ kết nối đang drain. Ngoài ra, Service có `publishNotReadyAddresses: true` được dùng trong một số mô hình discovery stateful sẽ thay đổi cách hiển thị/đánh dấu endpoint. Vì vậy không nên khẳng định tuyệt đối "chỉ cần Pod Running thì kube-proxy luôn đưa traffic vào".

## 6. kube-proxy thực thi Service bằng những cơ chế nào?

Lớp ý nghĩa của Service tương đối thống nhất, nhưng hiện thực dataplane tùy **nền tảng, phiên bản Kubernetes, kernel và cấu hình**. Dưới đây là các hướng triển khai cần nhận biết, tập trung vào môi trường Linux.

### 6.1. Chế độ iptables

Đây là cách triển khai được sử dụng rộng rãi trong nhiều cluster. kube-proxy cập nhật các quy tắc **iptables**, đặc biệt ở bảng NAT, để nhận diện traffic gửi tới Service và chuyển đích tới endpoint. Kernel thực hiện việc xử lý packet.

~~~text
Pod gửi TCP tới ClusterIP:80
      |
      v
Kernel netfilter / iptables rules
      |
      +-- match Service → chọn endpoint
      |
      +-- DNAT tới PodIP:8080
      |
      v
CNI / route liên node → Backend Pod
~~~

Đặc trưng:

- Phần điều khiển cài các quy tắc, phần xử lý packet chạy trong kernel.
- Thay đổi số lượng Service/endpoints có thể ảnh hưởng tới số quy tắc và chi phí cập nhật ở quy mô lớn.
- Phân bố traffic phụ thuộc rule/conntrack; không nên suy đoán round-robin đều cho từng request.
- Việc một địa chỉ ClusterIP không xuất hiện trong `ip addr` không đồng nghĩa Service không tồn tại, vì ở chế độ này địa chỉ ảo thường được xử lý bằng NAT/rule.

### 6.2. Chế độ IPVS

IPVS (IP Virtual Server) là một cơ chế load balancing ở kernel Linux, từng được kube-proxy hỗ trợ trong các cụm dùng chế độ IPVS. Nó lưu **virtual service** và backend **real servers**; kube-proxy đồng bộ cấu hình tương ứng. Đây là lựa chọn mang tính **phiên bản/khả năng tương thích**: cần kiểm tra tài liệu và cấu hình của bản Kubernetes đang sử dụng trước khi chọn hoặc duy trì IPVS, thay vì mặc định mọi phiên bản đều khuyến nghị nó.

Quan sát trong môi trường có IPVS:

~~~bash
# Chỉ có ích nếu node thực sự dùng IPVS và máy có ipvsadm
sudo ipvsadm -Ln
~~~

Đừng dùng lệnh trên làm bài kiểm tra chung của mọi cluster: khi dùng iptables, nftables hoặc eBPF, bảng IPVS trống có thể là **bình thường**.

### 6.3. Chế độ nftables

Ở các phiên bản và môi trường Linux có hỗ trợ, kube-proxy có thể dùng **nftables** để cài quy tắc vào netfilter hiện đại. Chi tiết về kernel tối thiểu, feature support và đường nâng cấp phụ thuộc bản Kubernetes và phân phối cụ thể. Nên kiểm tra **`mode`** thực tế và tương thích của nền tảng, thay vì chuyển mode tùy tiện vì nghĩ rằng mọi cơ chế có thể thay thế nóng cho nhau.

~~~bash
# Chỉ dùng khi bạn có quyền trên node và biết node sử dụng nftables
sudo nft list ruleset
~~~

Không dựa vào tên chain cố định trong tài liệu này; các chi tiết nội bộ của quy tắc không phải hợp đồng API ổn định cho ứng dụng.

### 6.4. Bảng đối chiếu cấp khái niệm

| Cơ chế | Ai lập trình? | Packet được xử lý chủ yếu ở đâu? | Điểm cần nhớ khi debug |
| --- | --- | --- | --- |
| kube-proxy + **iptables** | kube-proxy | netfilter/iptables trong kernel | Kiểm tra rule, NAT, conntrack và trạng thái đồng bộ EndpointSlice |
| kube-proxy + **IPVS** | kube-proxy | IPVS trong kernel, có thể có các quy tắc hỗ trợ khác | Kiểm tra virtual service/backend IPVS khi mode này thực sự được sử dụng |
| kube-proxy + **nftables** | kube-proxy | netfilter/nftables trong kernel | Kiểm tra ruleset nftables, cấu hình mode và phiên bản/kernel |
| **eBPF replacement** | Tác nhân/controller của giải pháp mạng | eBPF tại các hook của kernel/socket tùy triển khai | Kiểm tra map/service entries, trạng thái agent và khả năng hỗ trợ loại traffic |

**Không có một tập lệnh inspect dataplane áp dụng cho tất cả trường hợp.** Công cụ quan sát phải được chọn sau khi xác định node đang dùng mode nào.

## 7. Thành phần thay thế kube-proxy: eBPF và các Service dataplane khác

Một số giải pháp mạng triển khai **Service load balancing mà không cần kube-proxy**. Chẳng hạn, Cilium có chế độ kube-proxy replacement dùng eBPF; một số giải pháp mạng khác cũng có khả năng tương tự tùy phiên bản/cấu hình. Các giải pháp này thường đồng thời đảm nhiệm Pod networking, NetworkPolicy và quan sát mạng.

### 7.1. Nguyên lý chung của eBPF replacement

Tác nhân của giải pháp mạng theo dõi **Service và EndpointSlice** từ Kubernetes API, xây dựng bản đồ Service → backend trong cấu trúc như **eBPF maps**, rồi nạp các eBPF programs vào những hook thích hợp (ví dụ TC, XDP hoặc socket/cgroup, tùy sản phẩm và cấu hình).

~~~text
API Server: Service + EndpointSlices
               |
               | watch
               v
Network agent / eBPF controller
               |
               | cập nhật map Service → backend
               v
eBPF dataplane trên node
               |
Client → ClusterIP:80 → chọn PodIP:8080 → mạng Pod → server
~~~

Một số triển khai có thể xử lý kết nối sớm tại hook socket; một số xử lý gói tin ở TC/XDP hoặc kết hợp. Điều này ảnh hưởng vị trí có thể quan sát DNAT, source IP, packet capture và hiệu năng. **Không thể suy ra một đường đi duy nhất cho mọi sản phẩm eBPF**.

### 7.2. Lợi ích và điều kiện cần đánh giá

Khả năng eBPF thường được quan tâm vì có thể giảm một số chi phí quản lý rule ở quy mô lớn, bổ sung quan sát theo flow, tận dụng cơ chế load balancing và policy tích hợp, và trong một số điều kiện tối ưu đường packet.

Tuy nhiên, chọn eBPF replacement là **quyết định kiến trúc**, không chỉ là đổi tên DaemonSet:

- Phải tương thích **kernel, hệ điều hành, NIC, phiên bản CNI/agent** và đặc thù cloud/cluster.
- Cần kiểm tra hỗ trợ **ClusterIP, NodePort, LoadBalancer, host network, traffic policy, session affinity, IPv4/IPv6 và protocol** mà hệ thống đang dùng.
- Cần hiểu cách sản phẩm xử lý **SNAT/DSR, source IP, host firewall, NetworkPolicy, observability và upgrade**.
- Phải lên kế hoạch thay đổi theo hướng dẫn của **đúng giải pháp mạng** để tránh hai dataplane cùng tranh quyền điều khiển hoặc bỏ trống đường chuyển tiếp.
- Không được tự ý tắt kube-proxy ở cluster hiện tại chỉ vì đã cài một CNI có khả năng eBPF; **chế độ thực sự kích hoạt** và khả năng xử lý đầy đủ traffic phải được xác minh.

### 7.3. Nhận biết đang dùng kube-proxy hay replacement

Một số dấu hiệu quan sát:

~~~bash
kubectl -n kube-system get daemonsets
kubectl -n kube-system get pods -o wide
~~~

Nếu có DaemonSet `kube-proxy`, cần xem nó có đang hoạt động không và **cluster có thực sự dựa vào nó để xử lý Service hay không**. Nếu không có, hãy xem thông tin cài đặt mạng và các tác nhân CNI; nhiều cluster được quản lý có cấu hình khác nhau. Khi được phép, xem cấu hình kube-proxy hoặc thông tin agent:

~~~bash
# Có thể không tồn tại trên cluster dùng replacement.
kubectl -n kube-system get configmap kube-proxy -o yaml

# Nếu Cilium có cài đặt và tài khoản có quyền, ví dụ:
# kubectl -n kube-system exec <cilium-pod> -c cilium-agent -- cilium-dbg status
# kubectl -n kube-system exec <cilium-pod> -c cilium-agent -- cilium-dbg service list
~~~

Các lệnh `cilium-dbg` chỉ minh họa nhóm công cụ chẩn đoán; tên container, bản CLI và quyền truy cập khác nhau theo cách cài đặt. Không khẳng định "không thấy kube-proxy là eBPF" hoặc "có Cilium thì chắc chắn kube-proxy đã được thay thế".

## 8. Đường đi của từng loại Service

Các loại Service tạo trải nghiệm tương đối giống nhau ở cấp API, nhưng dataplane có vai trò khác nhau.

### 8.1. ClusterIP

- **Mặc định** cho Service thông thường.
- Client trong cluster gọi **DNS hoặc ClusterIP:port**.
- Dataplane chọn backend từ EndpointSlice và xử lý chuyển tiếp tới Pod IP:targetPort.
- ClusterIP thường không trực tiếp truy cập được từ bên ngoài mạng cluster nếu không có đường định tuyến/cơ chế truy cập riêng.

~~~text
Pod client → ClusterIP:80 → Service dataplane → Pod backend:8080
~~~

### 8.2. NodePort

Service kiểu `NodePort` thông thường cũng có ClusterIP và mở thêm **một cổng logic trên node** (theo dải NodePort của cluster; khoảng thường gặp là 30000–32767 nhưng có thể cấu hình khác). Client truy cập:

~~~text
Client → NodeIP:NodePort
                  |
                  v
             Service dataplane
                  |
                  v
            PodIP:targetPort
~~~

Khi `externalTrafficPolicy: Cluster`, một node nhận traffic NodePort có thể chuyển tới Pod trên **node khác**. Khi `externalTrafficPolicy: Local`, traffic ngoài chỉ được chuyển tới endpoint **cục bộ của node nhận traffic** theo quy tắc hỗ trợ; node không có endpoint cục bộ sẵn sàng có thể không phục vụ được request đó. Chế độ `Local` thường hỗ trợ giữ **source IP của client** tốt hơn trong những kiến trúc phù hợp, nhưng cần cân nhắc việc phân phối đều tải và health checks.

**Không mặc định mọi NodeIP đều truy cập được**: firewall, security group, nodePortAddresses, địa chỉ node, routing và cấu hình provider có thể hạn chế.

### 8.3. LoadBalancer

Service kiểu `LoadBalancer` yêu cầu một thành phần **bên ngoài Service dataplane** cấp điểm vào ngoài cluster, nếu môi trường có load balancer controller/provider hỗ trợ:

~~~text
Client từ bên ngoài
     |
     v
External LB / IP / DNS của provider
     |
     +-- có thể gửi tới NodeIP:NodePort
     |          |
     |          v
     |     Service dataplane → Pod backend
     |
     +-- hoặc đường trực tiếp tới Pod/backend tùy provider/cấu hình
~~~

**kube-proxy không tự mua/tạo cloud load balancer** và không đảm bảo `EXTERNAL-IP` sẽ xuất hiện. Trong cluster local/bare metal, Service `LoadBalancer` có thể ở trạng thái `pending` nếu chưa có controller phù hợp. Một số provider hỗ trợ backend trực tiếp hoặc cấu hình không dùng NodePort, vì vậy **không được khẳng định mọi LoadBalancer đều đi qua NodePort**.

### 8.4. Headless Service

Service `clusterIP: None` là **headless**. Với Service có selector, DNS thường trả về địa chỉ endpoint/Pod thay vì một ClusterIP ảo. Client chọn và kết nối đến địa chỉ được phân giải, theo cách ứng dụng xử lý DNS và topology:

~~~text
Client ──DNS──> headless Service name
                   └─> PodIP A, PodIP B, ...

Client ──kết nối trực tiếp──> PodIP:port
~~~

Vì không có VIP ClusterIP của Service, **không có bước cân bằng tải thông qua VIP do kube-proxy cung cấp** cho truy cập headless thông thường. Đây là lựa chọn hay gặp cho StatefulSet khi cần discovery từng replica. Không nên nhầm headless Service với Service ClusterIP bị lỗi.

### 8.5. ExternalName

`ExternalName` ánh xạ tên Service tới một **tên DNS bên ngoài** (thường qua bản ghi CNAME). Loại này **không tạo proxy/forwarding theo địa chỉ ảo của kube-proxy** như ClusterIP:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: reports-external
spec:
  type: ExternalName
  externalName: reports.example.org
~~~

Client sẽ xử lý DNS và kết nối tới tên đích theo semantics của protocol. Với HTTP/TLS, tên đích của kết nối, HTTP Host header và SNI/certificate cần được hiểu đúng; ExternalName **không tự sửa** Host header hoặc chứng chỉ.

### Bảng so sánh nhanh

| Loại Service | Có ClusterIP ảo? | Thành phần thực sự chuyển traffic đến backend |
| --- | --- | --- |
| **ClusterIP** | Thường có | kube-proxy hoặc dataplane thay thế |
| **NodePort** | Thường có | Dataplane nhận traffic qua NodeIP:NodePort và chọn backend |
| **LoadBalancer** | Thường có, tùy cấu hình | External LB/controller **và** dataplane hoặc đường đi backend trực tiếp của provider |
| **Headless** | Không (`None`) | Client kết nối trực tiếp tới endpoint được DNS/discovery trả về |
| **ExternalName** | Không | DNS trả tên khác; client/proxy ở phía ứng dụng tự kết nối đích |

## 9. Chính sách định tuyến và chi tiết hay gây nhầm

### 9.1. internalTrafficPolicy và externalTrafficPolicy

Hai trường này ảnh hưởng tập endpoint mà dataplane chọn:

| Chính sách | Tác động cấp khái niệm |
| --- | --- |
| `internalTrafficPolicy: Cluster` | Traffic nội bộ có thể đến endpoint trên các node trong cluster |
| `internalTrafficPolicy: Local` | Traffic nội bộ ưu tiên/giới hạn vào endpoint trên node hiện tại theo semantics chính sách; **không có endpoint cục bộ phù hợp thì traffic có thể bị drop** |
| `externalTrafficPolicy: Cluster` | Lưu lượng ngoài qua NodePort/LoadBalancer có thể tới endpoint ở node khác |
| `externalTrafficPolicy: Local` | Lưu lượng ngoài tại node nhận traffic chỉ đến endpoint cục bộ, thường giảm SNAT và hỗ trợ bảo toàn source IP |

Chính sách `Local` hữu ích trong một số kiến trúc cần giữ source IP/giảm hop, nhưng **không phù hợp** nếu bạn kỳ vọng bất kỳ node nào cũng nhận được traffic trong khi Pod chỉ nằm ở một số node. Cần thiết kế load balancer health check và lịch phân bố Pod tương ứng.

### 9.2. Session affinity

Service có thể khai báo `sessionAffinity: ClientIP` để ưu tiên gửi các kết nối từ cùng địa chỉ client tới cùng backend trong thời gian affinity. Nó **không biến session lưu trong RAM của Pod thành dữ liệu bền vững** và không đảm bảo trạng thái còn sau khi backend bị xóa, reset hoặc hết hạn affinity.

Nếu ứng dụng yêu cầu phiên đăng nhập/giỏ hàng bền vững, nên lưu state ở hệ thống dùng chung hoặc áp dụng thiết kế session phù hợp. Đừng dùng `ClientIP` như phương án thay thế cho kiến trúc stateless đúng đắn.

### 9.3. Source IP, SNAT và conntrack

- **DNAT** thay **địa chỉ/cổng đích** từ Service sang backend.
- **SNAT/masquerade** thay **địa chỉ nguồn** khi cần đảm bảo đường phản hồi hoặc vì cấu hình routing.
- **Conntrack** theo dõi các flow và phép ánh xạ để gói tiếp theo của kết nối được xử lý nhất quán.

Khi xử lý allowlist IP, audit hoặc phân tích log, **đừng giả định ứng dụng luôn nhìn thấy IP thật của client**. Điều đó còn phụ thuộc load balancer, chính sách traffic, proxy L7, eBPF mode và cách ghi log. Header như `X-Forwarded-For` chỉ có ý nghĩa khi được proxy tin cậy điền và ứng dụng kiểm tra đúng chuỗi proxy.

### 9.4. Port và protocol

`port` là cổng của Service; `targetPort` là cổng của backend, có thể là số hoặc tên cổng container. Cổng khai báo `containerPort` trên Pod chủ yếu là metadata hữu ích cho công cụ và cách tham chiếu; nó không tự chứng minh có process lắng nghe. Ứng dụng phải thực sự bind đúng địa chỉ/cổng.

Service có thể dùng TCP, UDP và SCTP khi phiên bản/hạ tầng hỗ trợ. Sự cố protocol hoặc việc cấu hình HTTP probe lên cổng không phục vụ HTTP có thể bị hiểu nhầm thành lỗi kube-proxy.

### 9.5. Traffic topology

Những tùy chọn như **traffic distribution**, topology hints, locality và vùng (zone) có thể ảnh hưởng cách chọn endpoint. Tên trường và semantics có thể thay đổi giữa các phiên bản Kubernetes hoặc phụ thuộc khả năng của dataplane. Vì vậy khi cần tối ưu liên vùng, hãy kiểm tra **phiên bản cụ thể, EndpointSlice thực tế, khả năng CNI** và lưu lượng đo được; không suy đoán tất cả Service đều phân bố ngẫu nhiên hoặc đồng đều.

## 10. Bài lab: quan sát Service và endpoint thực tế

Mục tiêu của bài lab là **xem kết quả**, không thay đổi trực tiếp cấu hình kube-proxy. Dùng một cluster thử nghiệm có `kubectl`, DNS nội bộ, mạng Pod và quyền tạo Deployment/Service/Pod. Các lệnh dưới đây giả định namespace `demo` được phép tạo; nếu không có quyền, sử dụng namespace được cấp sẵn và thay `demo` trong manifest/lệnh.

### 10.1. Chuẩn bị workload

~~~yaml
# catalog-demo.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      containers:
        - name: web
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 200m
              memory: 128Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: demo
spec:
  selector:
    app: catalog
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
  type: ClusterIP
~~~

Trong ví dụ này, Deployment tạo **hai Pod nginx**, mỗi Pod nhận traffic trên cổng **80**. Service chuyển cổng **80** đến cổng container **có tên `http`**, nên không cần gán `targetPort: 8080` như ví dụ khái niệm ở phần trước.

**Image `nginx:stable-alpine` là tag thay đổi theo thời gian**; lab dùng để học, còn production nên pin phiên bản/digest đã kiểm thử.

~~~bash
# Chạy nếu bạn được quyền tạo namespace trong cluster lab:
kubectl create namespace demo

# Nếu namespace demo đã tồn tại, bỏ qua lệnh tạo.
kubectl apply -f catalog-demo.yaml

# Đợi Deployment đạt điều kiện rollout
kubectl -n demo rollout status deployment/catalog

# Xem Service, Pod, node và EndpointSlice
kubectl -n demo get service catalog -o wide
kubectl -n demo get pods -l app=catalog -o wide
kubectl -n demo get endpointslices -l kubernetes.io/service-name=catalog -o wide
~~~

Ghi lại:

1. **ClusterIP** của Service.
2. Hai **Pod IP** và tên node của chúng.
3. Địa chỉ/port của endpoint trong EndpointSlice (dùng `-o yaml` nếu muốn xem chi tiết).

Các địa chỉ Pod có thể không đồng nhất với ví dụ `10.244.x.x` ở đầu bài; điều đó là bình thường.

### 10.2. Kiểm tra DNS từ một client Pod

~~~bash
# Bắt đầu một Pod client tạm trong namespace demo.
kubectl -n demo run netcheck --image=busybox:1.36 --restart=Never --command -- sleep 3600

# Đợi Pod client sẵn sàng.
kubectl -n demo wait pod/netcheck --for=condition=Ready --timeout=120s

# Phân giải tên và gửi request bằng wget có sẵn trong BusyBox.
kubectl -n demo exec netcheck -- nslookup catalog
kubectl -n demo exec netcheck -- wget -qO- http://catalog/

# Có thể gọi bằng FQDN trong cùng cluster:
kubectl -n demo exec netcheck -- wget -qO- http://catalog.demo.svc.cluster.local/
~~~

Nếu DNS trả ClusterIP nhưng HTTP request lỗi, bạn đã loại bớt khả năng **lỗi phân giải tên**. Tiếp tục xem selector, EndpointSlice và dataplane. Nếu chỉ FQDN hoạt động còn tên ngắn không hoạt động, cần kiểm tra namespace/search domains/DNS config của client.

### 10.3. Quan sát thay đổi backend

~~~bash
# Quan sát Pod và EndpointSlice trước khi scale
kubectl -n demo get pods -l app=catalog -o wide
kubectl -n demo get endpointslices -l kubernetes.io/service-name=catalog -o yaml

# Tăng từ 2 lên 3 replica để tạo endpoint mới
kubectl -n demo scale deployment/catalog --replicas=3
kubectl -n demo rollout status deployment/catalog

# Kiểm tra EndpointSlice có backend mới sau khi Pod Ready
kubectl -n demo get pods -l app=catalog -o wide
kubectl -n demo get endpointslices -l kubernetes.io/service-name=catalog -o yaml
~~~

Không nên dựa vào việc gọi trang nginx nhiều lần để xác định chắc chắn thuật toán cân bằng tải; các Pod dùng cùng image có nội dung giống nhau, còn kết nối HTTP có thể được reuse. Để chứng minh request đi đến backend nào, cần log/metric có **Pod identity**, công cụ packet tracing hoặc một ứng dụng mẫu phản hồi hostname.

### 10.4. Dọn lab

~~~bash
kubectl -n demo delete pod netcheck --ignore-not-found
kubectl -n demo delete -f catalog-demo.yaml
~~~

Nếu namespace `demo` được bạn **tạo riêng và hoàn toàn chỉ dùng cho lab**, có thể xóa namespace sau khi xác nhận không có tài nguyên cần giữ. Không dùng lệnh xóa toàn bộ namespace dùng chung của nhóm.

## 11. Chẩn đoán Service không truy cập được theo từng lớp

Với một request thất bại, nên điều tra từ **API object → DNS → backend readiness → dataplane → mạng Pod/ứng dụng**, thay vì lập tức restart kube-proxy.

~~~mermaid
flowchart TD
    A["Client không gọi được Service"] --> B{"Tên DNS phân giải đúng?"}
    B -->|Không| DNS["Kiểm tra CoreDNS, namespace, search domain"]
    B -->|Có| C{"Service port và selector đúng?"}
    C -->|Không| S["Sửa Service/labels/port"]
    C -->|Có| D{"EndpointSlice có endpoint phù hợp?"}
    D -->|Không| R["Kiểm tra Pod Ready, selector, targetPort"]
    D -->|Có| E{"Gọi trực tiếp PodIP:port được?"}
    E -->|Không| PN["Kiểm tra app listen, CNI, routing, NetworkPolicy"]
    E -->|Có| F["Kiểm tra Service dataplane, policy và conntrack"]
~~~

### 11.1. Xác minh chính Service

~~~bash
kubectl -n demo get svc catalog -o yaml
kubectl -n demo describe svc catalog
~~~

Đối chiếu `spec.selector`, `ports[].port`, `targetPort`, `protocol`, `clusterIP` và traffic policies. Service tên giống nhau nhưng **khác namespace** là hai tài nguyên khác nhau.

**Triệu chứng:** DNS đúng, Service tồn tại nhưng endpoint không có. **Nguyên nhân hay gặp:** selector không trùng labels của Pod hoặc Pod chưa Ready.

### 11.2. Kiểm tra EndpointSlice và Pod

~~~bash
kubectl -n demo get pods -l app=catalog -o wide
kubectl -n demo describe pod TEN_POD
kubectl -n demo get endpointslices -l kubernetes.io/service-name=catalog -o yaml
~~~

Nếu EndpointSlice rỗng/không có endpoint dùng được, đừng kết luận ngay kube-proxy lỗi. Xem sự kiện kubelet, image pull, readiness, port mà ứng dụng thực sự lắng nghe và nhãn Pod. Một số Service cố ý không có selector cần EndpointSlice do tác nhân riêng quản lý.

**Pod Running không tương đương Ready.** Endpoint chưa Ready có thể chưa được chọn; mặc định các Pod chưa sẵn sàng sẽ không xuất hiện như endpoint phục vụ lưu lượng bình thường.

### 11.3. So sánh truy cập Pod IP và Service

Từ một client Pod cùng namespace, thử **PodIP:targetPort** rồi **ClusterIP:port**. Nếu trực tiếp Pod IP hoạt động nhưng ClusterIP không hoạt động, hãy xem:

- Rules/maps của **Service dataplane** có được lập trình và đồng bộ không?
- Service `port` và `targetPort` có đúng không?
- Traffic policy `Local` có loại tất cả endpoint phù hợp với node client không?
- NetworkPolicy, host firewall hoặc cấu hình CNI có khác nhau giữa đường trực tiếp và đường đi qua Service không?
- Đang sử dụng kube-proxy, hay eBPF replacement có lỗi/không hỗ trợ đúng loại traffic?

Nếu **cả Pod IP và Service đều lỗi**, ưu tiên kiểm tra kết nối mạng Pod, security controls và ứng dụng có thực sự listen cổng không. Nếu chỉ **tên DNS** lỗi nhưng gọi ClusterIP thành công, điều tra CoreDNS và resolver.

### 11.4. Nhìn vào kube-proxy đúng cách

~~~bash
# Chỉ áp dụng nếu cluster thật sự triển khai kube-proxy như DaemonSet.
kubectl -n kube-system get daemonset kube-proxy
kubectl -n kube-system get pods -l k8s-app=kube-proxy -o wide

# Xem các sự kiện/khả năng restart/log tùy quyền và cách đặt nhãn.
kubectl -n kube-system describe daemonset kube-proxy
kubectl -n kube-system logs daemonset/kube-proxy --tail=100
~~~

Một số cluster đặt label hoặc tên workload khác; nếu lệnh không tìm thấy thì hãy **xác định lại tên và kiến trúc cluster**. Các log liên quan đến lỗi truy cập API server, sync Service/EndpointSlice hoặc lập trình rules có thể giúp thu hẹp nguyên nhân.

Nếu có quyền truy cập node và biết mode:

~~~bash
# Linux iptables mode (nếu có công cụ và đúng mode)
sudo iptables-save -t nat

# Linux nftables mode (nếu đúng mode)
sudo nft list ruleset

# Linux IPVS mode (nếu đúng mode)
sudo ipvsadm -Ln

# Quan sát conntrack (nếu công cụ được cài đặt)
sudo conntrack -L
~~~

Đây là **lệnh quan sát**, có thể tạo đầu ra lớn hoặc yêu cầu quyền quản trị. Không xóa conntrack toàn node hay xóa rule bằng tay trong môi trường đang phục vụ để "thử chữa" lỗi; những thao tác đó có thể gián đoạn nhiều Service khác.

### 11.5. Với eBPF replacement

Thay vì tìm iptables/IPVS rules cho mọi trường hợp, hãy kiểm tra **trạng thái agent của CNI**, dịch vụ được lập trình trong service maps, tình trạng health/identity/policy và log của chính giải pháp mạng. Khi thấy đúng Service và endpoint trong API nhưng không thấy trong dataplane, nghi ngờ lỗi **đồng bộ control plane → agent/dataplane** hoặc lỗi tương thích chế độ.

Trong các cluster dùng Cilium, ví dụ, các công cụ `cilium-dbg status`, `cilium-dbg service list`, flow observability có thể hữu ích nếu khả dụng và được phép. **Không dùng một lệnh Cilium làm tiêu chí cho tất cả CNI**.

### 11.6. Những triệu chứng dễ phân loại nhầm

| Triệu chứng | Kiểm tra đầu tiên | Không vội kết luận |
| --- | --- | --- |
| `nslookup catalog` thất bại | DNS trong Pod, CoreDNS, namespace, Service tồn tại | kube-proxy "không route" |
| DNS trả ClusterIP, connection refused | Service port/targetPort, process listen, EndpointSlice, policy | DNS hỏng |
| DNS đúng, timeout đến ClusterIP | EndpointSlice, route/CNI, NetworkPolicy, Service dataplane | Chỉ do thiếu replica |
| Pod IP hoạt động, Service IP thất bại | Service selector/port, dataplane, traffic policy | Ứng dụng chắc chắn lỗi |
| Có Service nhưng không có endpoint Ready | Labels/selector, readiness, Pod status | kube-proxy chắc chắn chết |
| NodePort trên một số node truy cập được, node khác không | `externalTrafficPolicy`, endpoint cục bộ, firewall, LB health | ClusterIP hỏng toàn cụm |
| External IP luôn `pending` | Cloud LB controller/bare metal provisioner | kube-proxy phải tạo external IP |
| Pod A nhận nhiều request hơn Pod B | HTTP keep-alive, algorithm, source affinity, locality, connections | Scheduler hoặc kube-proxy luôn "load balance sai" |
| Kết nối cũ bị reset sau rollout | Graceful shutdown, endpoint draining, retries, readiness | Service sẽ tự chuyển TCP session sang Pod mới |
| Không thấy DaemonSet kube-proxy | Có dùng replacement không? Kiểm tra CNI/agent | Chắc chắn thiếu thành phần Kubernetes |
| Pod mới Ready nhưng chưa được nhận traffic ngay | Sync delay, EndpointSlice, dataplane, DNS cache/client behavior | Mọi thành phần đã hội tụ tức thì |

## 12. Kịch bản thực tế: rollout một API qua Service

Giả sử Deployment `payments-api` có ba Pod đang Ready và được Service `payments-api` chọn. CI phát hành image mới:

1. **Deployment controller** tạo Pod dùng image mới theo chiến lược rolling update.
2. **Scheduler** xếp Pod lên node; kubelet và container runtime tạo container.
3. **Readiness probe** chưa đạt nên Pod mới chưa được coi là endpoint phục vụ thông thường.
4. Khi Pod mới Ready, EndpointSlice ghi nhận endpoint mới.
5. kube-proxy/eBPF agent đồng bộ bảng Service và chọn endpoint mới cho các kết nối phù hợp.
6. Pod cũ được đưa vào quy trình kết thúc; readiness/EndpointSlice và graceful termination giúp hạn chế request lỗi.
7. Service DNS/ClusterIP ổn định trong khi **tập Pod IP đằng sau thay đổi**.

Nếu chỉ nhìn hai thời điểm trước và sau rollout, bạn sẽ thấy tên Service không đổi. Nhưng nếu nhìn EndpointSlice và dataplane trong thời gian cập nhật, bạn sẽ thấy cơ chế **điều phối trạng thái mong muốn** chuyển thành **đường mạng thực tế**. Sự hội tụ này không xảy ra nguyên tử trên toàn bộ cluster.

Để rollout an toàn:

- Sử dụng **readiness probe** phản ánh khả năng nhận traffic thật.
- Thiết kế **graceful shutdown**, timeout và retry có giới hạn/idempotency ở client khi phù hợp.
- Cân nhắc **maxUnavailable/maxSurge**, phân bố Pod trên node/zone và năng lực dịch vụ phụ thuộc.
- Với ứng dụng stateful, kiểm soát việc thay đổi schema, compatibility và tính bền vững dữ liệu.
- Giám sát tỷ lệ lỗi/độ trễ và endpoint Ready trong lúc rollout; chỉ quan sát số Pod Running là chưa đủ.

## 13. Các ngộ nhận thường gặp

**"Service là một container trung gian."** Sai. Service là **đối tượng API logic**; dataplane thường ở kernel node hoặc cơ chế thay thế và không cần một Pod Service chuyên trách nhận mọi gói tin.

**"Mọi packet phải đi qua userspace của kube-proxy."** Sai. kube-proxy thông thường **lập trình** kernel; kernel thực hiện chuyển tiếp.

**"CoreDNS phân phối request đến Pod."** Không đúng với Service ClusterIP thông thường. DNS thường trả ClusterIP, còn dataplane chọn backend. Với **headless Service**, DNS lại có thể cung cấp các địa chỉ endpoint trực tiếp.

**"Pod Ready thì client kết nối chắc chắn thành công."** Chưa đủ. Cần xác minh endpoint đã được đồng bộ, app listen đúng cổng, chính sách mạng, routing và dataplane.

**"Một HTTP request bằng một lần chọn Pod mới."** Không chắc. TCP keep-alive/HTTP2 multiplexing và conntrack có thể khiến nhiều request đi trên cùng flow/backend.

**"Headless Service dùng cùng kube-proxy load balancing như ClusterIP."** Sai. Headless không có VIP ClusterIP để kube-proxy cân bằng tải theo mô hình thông thường.

**"LoadBalancer Service lúc nào cũng qua NodePort."** Sai. Đường đi tùy cloud provider và cấu hình; có thể dùng backend trực tiếp hoặc tắt cấp NodePort trong trường hợp được hỗ trợ.

**"Tắt kube-proxy sẽ tự chuyển sang eBPF."** Sai. Phải có thành phần thay thế được cài và cấu hình đúng, hỗ trợ tính năng đang sử dụng và có đường nâng cấp/rollback an toàn.

**"Session affinity giúp session sống qua lần Pod chết."** Sai. Affinity chỉ điều hướng traffic, không khôi phục state trong RAM của Pod.

**"Kubernetes đảm bảo mỗi backend nhận số request bằng nhau."** Sai. Dataplane chọn flow/connection theo cơ chế hỗ trợ; traffic thực tế còn phụ thuộc connection reuse, chính sách và độ lệch tải.

## 14. Tự kiểm tra kiến thức

### Câu 1 — DNS hay dataplane?

Client trong cluster phân giải `catalog.demo.svc.cluster.local` thành `10.96.18.20`, nhưng `curl http://10.96.18.20` timeout. Gọi trực tiếp `PodIP:targetPort` từ cùng client thành công. Bạn kiểm tra gì?

**Gợi ý:** DNS có thể đã làm đúng nhiệm vụ. Kiểm tra Service port, selector, EndpointSlice/Ready, traffic policy, dataplane Service trên node, NetworkPolicy và trạng thái conntrack/rules/maps phù hợp mode.

### Câu 2 — Vai trò của kube-proxy

Một Pod kube-proxy bị restart nhưng TCP connection đang mở vẫn hoạt động trong một khoảng thời gian. Điều này có mâu thuẫn với vai trò kube-proxy không?

**Gợi ý:** Không. kube-proxy thường **lập trình kernel dataplane**; kết nối và rule hiện có có thể tiếp tục hoạt động. Tuy vậy Service/endpoints mới có thể không được đồng bộ cho đến khi agent khôi phục.

### Câu 3 — NodePort và Local

Một NodePort Service có `externalTrafficPolicy: Local`, chỉ có backend ở node A. Request tới NodePort trên node A hoạt động; trên node B lỗi. Đây có thể là hành vi đúng không?

**Gợi ý:** Có. Local chỉ chọn endpoint cục bộ; node B không có backend phù hợp. Xem health check của LB, cách scheduler phân bố Pod và nhu cầu giữ source IP.

### Câu 4 — ClusterIP và headless

Hai Service cùng chọn ba Pod. Một Service có ClusterIP, một Service có `clusterIP: None`. Điểm khác biệt quan trọng đối với client là gì?

**Gợi ý:** Service ClusterIP cho địa chỉ ảo ổn định và Service dataplane chọn backend; headless thường trả địa chỉ endpoint qua DNS và client/discovery xử lý chọn đích.

### Câu 5 — Chọn công cụ chẩn đoán

Một cluster không có DaemonSet `kube-proxy` nhưng Pod truy cập `ClusterIP` được. Bạn có thể kết luận thiếu thành phần không? Nên quan sát thêm gì?

**Gợi ý:** Không. Kiểm tra kiến trúc CNI và khả năng kube-proxy replacement, tình trạng agent, map Service/backend và đường đi packet của triển khai thực tế.

### Câu 6 — Rollout và connection

Deployment thay Pod cũ bằng Pod mới, EndpointSlice chuyển endpoint sang Pod mới. Một WebSocket đang mở đến Pod cũ có tự "chuyển" sang Pod mới không?

**Gợi ý:** Không có bảo đảm tự chuyển kết nối TCP/WebSocket với đầy đủ state; ứng dụng và client phải xử lý reconnect, graceful termination và phục hồi trạng thái nếu cần.

## 15. Tổng kết và nguyên tắc vận hành

**Service tạo điểm truy cập logic; EndpointSlice phản ánh backend; kube-proxy hoặc dataplane thay thế lập trình đường đi thực tế của packet.** CoreDNS giúp client tìm tên, còn CNI/hạ tầng đảm bảo các địa chỉ Pod có thể giao tiếp qua mạng. Trong kiến trúc kube-proxy truyền thống, kernel xử lý packet dựa trên rules/tables đã được đồng bộ. Trong kiến trúc thay thế, eBPF hoặc cơ chế riêng có thể đảm nhiệm bước tương đương.

Khi thực hành vận hành, hãy luôn hỏi theo thứ tự:

1. **Tên và địa chỉ:** DNS có trả đúng Service và Service có port/protocol chính xác không?
2. **Backend:** EndpointSlice có địa chỉ/port sẵn sàng và selector có chọn đúng Pod không?
3. **Đường dữ liệu:** Cluster đang dùng kube-proxy mode nào hay dataplane thay thế? Nó đã đồng bộ Service/backend chưa?
4. **Kết nối:** Pod IP có reachable, ứng dụng có listen đúng cổng, network policy/NAT/conntrack/traffic policy có phù hợp không?
5. **Vòng đời:** Rollout, reschedule, readiness và graceful shutdown đã được thiết kế để xử lý thay đổi endpoint chưa?

Hiểu rõ năm bước này giúp bạn giải quyết sự cố Service một cách có căn cứ, tránh nhầm DNS với kube-proxy, nhầm ứng dụng không Ready với lỗi CNI và tránh thay dataplane mạo hiểm trong cluster đang phục vụ. Đó cũng là cơ sở để mở rộng sang các bài về Service networking, lưu trữ, scheduling, RBAC, autoscaling và vận hành Kubernetes dựa trên trạng thái mong muốn.
