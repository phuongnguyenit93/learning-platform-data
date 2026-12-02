# Giao tiếp Pod cùng node, khác node và tới dịch vụ bên ngoài

> **Chương:** Mạng trong cụm  
> **Mô-đun:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`  
> **Phạm vi:** Đường đi gói tin của Pod, mạng giữa các node, Service và DNS, egress tới hệ thống bên ngoài, giới hạn NetworkPolicy và quy trình quan sát/khắc phục sự cố.

Kubernetes điều phối Pod, Deployment và Service theo nguyên tắc **trạng thái mong muốn**. Một ứng dụng có thể được đặt trên bất kỳ node nào đáp ứng scheduling; Pod có thể bị tạo lại ở node khác khi triển khai, cập nhật hoặc phục hồi. Vì thế mạng của cluster phải giúp ứng dụng trao đổi dữ liệu mà **không phụ thuộc vào việc hai container tình cờ nằm trên cùng máy hay khác máy**.

Để vận hành an toàn, người học cần phân biệt ba đường đi thường gặp:

1. **Pod A → Pod B trên cùng node:** lưu lượng đi qua datapath nội bộ node do CNI/runtime và hệ điều hành tổ chức.
2. **Pod A → Pod B trên hai node khác nhau:** dữ liệu phải đi qua hạ tầng mạng giữa node, theo định tuyến native hoặc cơ chế overlay/tunnel của CNI.
3. **Pod A → dịch vụ bên ngoài cluster:** ngoài định tuyến và DNS còn phải xét egress gateway, SNAT/masquerade, firewall, NetworkPolicy, proxy và TLS.

**Ghi nhớ từ đầu:** Pod IP, Service ClusterIP, địa chỉ Node, địa chỉ DNS và public egress IP là **những khái niệm khác nhau**. Kubernetes có một **mô hình kết nối** chung, nhưng không buộc mọi cluster phải dùng cùng bridge, tunnel, iptables hay eBPF.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả các loại địa chỉ quan trọng: Pod IP, node IP, Service ClusterIP, endpoint IP, hostname DNS và địa chỉ nguồn quan sát được ở bên ngoài.
2. Giải thích tại sao hai container trong **cùng Pod** dùng được `localhost`, nhưng **hai Pod khác nhau** phải dùng Pod IP hoặc một địa chỉ Service.
3. Vẽ đường đi điển hình của Pod-to-Pod **cùng node** qua network namespace, veth, bridge/routing/eBPF theo CNI.
4. So sánh cross-node communication dùng **overlay encapsulation** với **native/direct routing**, biết điều kiện định tuyến, MTU và firewall của hạ tầng.
5. Hiểu vai trò của Service, ClusterIP, EndpointSlice, kube-proxy hoặc dataplane thay thế và CoreDNS.
6. Phân tích kết nối từ Pod đến database/API bên ngoài qua DNS, route, SNAT, NAT gateway, proxy, NetworkPolicy và TLS.
7. Phân biệt egress **ra ngoài** với ingress **từ ngoài vào** qua NodePort, LoadBalancer hoặc Gateway/Ingress.
8. Dùng `kubectl` và công cụ trong Pod để tách lỗi **DNS, TCP connectivity, TLS, HTTP, Service endpoint, CNI và egress policy**.
9. Thực hành Deployment + Service + client Pod không đặc quyền trong namespace lab, so sánh gọi trực tiếp Pod IP và gọi Service.
10. Thiết kế kiểm soát bảo mật, quan sát và khắc phục sự cố phù hợp khi workload di chuyển giữa node hoặc được autoscaling.

## 1. Bản đồ các địa chỉ trong cluster

Hãy xét mô hình minh họa sau. Các địa chỉ IP đều là **giá trị giả**: một số thuộc dải địa chỉ dành cho tài liệu và số khác thuộc dải private thường gặp; chúng không đại diện cho cấu hình thực tế trên mọi cluster.

~~~text
                      Kubernetes cluster
   ┌───────────────────────────────────────────────────────┐
   │ Node A: 192.0.2.11                                   │
   │  Pod frontend-a: 10.244.1.10                         │
   │  Pod worker-a:   10.244.1.11                         │
   │                │                                     │
   │                └── CNI / node datapath               │
   │                          │                           │
   │  ───────── underlay network / tunnel / route ─────── │
   │                          │                           │
   │ Node B: 192.0.2.12    ───┘                           │
   │  Pod catalog-b: 10.244.2.20                          │
   │  Pod catalog-c: 10.244.2.21                          │
   │                                                       │
   │ Service catalog: ClusterIP 10.96.10.50:8080          │
   │ DNS: catalog.demo.svc.cluster.local                  │
   └───────────────────────────────────────────────────────┘
                   │
                   │ egress via routing / possible SNAT
                   ▼
          API / database ngoài cluster
~~~

### 1.1. Các địa chỉ có nhiệm vụ khác nhau

| Khái niệm | Ví dụ minh họa | Ai dùng? | Đặc điểm |
| --- | --- | --- | --- |
| **Node IP** | `192.0.2.11` | Hạ tầng/kubelet/underlay | Địa chỉ giao tiếp của node; node có thể có nhiều interface/IP |
| **Pod IP** | `10.244.1.10` | Pod-to-Pod hoặc endpoint | Cấp cho **một Pod**, có thể thay khi Pod được tạo lại |
| **Container localhost** | `127.0.0.1` | Các container **trong cùng Pod** | Các container chung network namespace của Pod thường dùng chung loopback |
| **ClusterIP** | `10.96.10.50` | Client trong cluster truy cập Service | VIP logic của Service, không phải IP cố định của một Pod |
| **Endpoint IP** | `10.244.2.20` | Dataplane phân phối tới backend thực | Thường là Pod IP của Pod được chọn bởi Service |
| **Service DNS** | `catalog.demo.svc.cluster.local` | Client muốn tên ổn định | Thường phân giải tới ClusterIP của Service thường |
| **Public egress IP** | IP gateway/NAT được cấp bởi hạ tầng | Dịch vụ bên ngoài nhìn thấy | Có thể khác cả Pod IP lẫn Node IP |

**Lưu ý:** các dải `192.0.2.0/24` là dải địa chỉ minh họa; ví dụ không dùng để áp vào cluster. Pod CIDR và Service CIDR thực phụ thuộc cấu hình CNI/cluster, không nhất thiết là `10.244.0.0/16` và `10.96.0.0/12`.

### 1.2. Pod IP không phải Service IP

Nếu bạn chạy:

~~~bash
kubectl -n demo get pods -o wide
kubectl -n demo get services -o wide
kubectl -n demo get endpointslices
~~~

bạn có thể thấy một Service có **một ClusterIP** nhưng nhiều Pod backend có **nhiều IP khác nhau**. Điều này chính là lý do Service hữu ích: client không cần biết Pod nào vừa thay IP trong một rollout.

**ClusterIP không được bảo đảm truy cập từ Internet hoặc từ máy bên ngoài cluster.** Đó là địa chỉ ảo phục vụ dataplane của cluster và mạng nơi có route/xử lý phù hợp.

### 1.3. Networking model tiêu chuẩn

Ở mức mô hình Kubernetes, thường kỳ vọng:

- Mỗi Pod có một địa chỉ IP riêng trong phạm vi cluster, trừ một số cấu hình đặc biệt như `hostNetwork`.
- Các container trong cùng Pod chia sẻ network namespace, IP và không gian port.
- Pod có thể giao tiếp trực tiếp với Pod khác bằng Pod IP, **không yêu cầu ứng dụng tự làm NAT để chuyển đổi địa chỉ Pod-to-Pod**.
- Kubelet và thành phần node có thể giao tiếp với Pod theo yêu cầu của mô hình networking, với cách hiện thực tùy runtime/CNI.

**Mô hình không đồng nghĩa có kết nối được phép trong mọi hoàn cảnh:** NetworkPolicy, firewall, route, CNI, Service mesh hoặc quy tắc bảo mật bổ sung vẫn có thể chặn lưu lượng. Cũng không có nghĩa mạng **tự mã hóa** traffic giữa các node; việc mã hóa phụ thuộc giao thức ứng dụng hoặc CNI/hạ tầng.

## 2. Phân biệt localhost trong Pod và giao tiếp giữa hai Pod

### 2.1. Hai container trong cùng Pod

Một Pod có thể có container `app` lắng nghe TCP `8080` và container `proxy` gọi `http://127.0.0.1:8080`. Điều này hoạt động vì chúng thường chia sẻ **cùng network namespace**, gồm địa chỉ IP Pod và loopback.

~~~text
Pod frontend-0 (IP 10.244.1.10)
  ├── Container app:   listen 0.0.0.0:8080
  └── Container proxy: connect 127.0.0.1:8080
            │
            └── cùng network namespace / localhost
~~~

**Port là tài nguyên dùng chung trong Pod.** Nếu hai container cùng muốn bind `0.0.0.0:8080` trong cùng namespace, có thể xung đột `address already in use`. Hai container không có mỗi container một IP/port namespace riêng chỉ vì chạy trong hai container.

### 2.2. Hai Pod khác nhau, dù cùng node

~~~text
Pod frontend-a IP 10.244.1.10
  app gọi 127.0.0.1:8080  → chính Pod frontend-a

Pod catalog-a IP 10.244.1.20
  server listen :8080

Muốn gọi catalog-a từ frontend-a:
  http://10.244.1.20:8080
  hoặc http://catalog:8080 nếu có Service
~~~

**Sai lầm phổ biến:** Pod A và Pod B cùng node nên gọi `localhost` được. Thực tế **localhost là của network namespace**, không phải "mọi container trên node". Chỉ dùng chung localhost khi là các container cùng Pod hoặc có cấu hình namespace đặc biệt.

### 2.3. Container phải listen trên interface phù hợp

Server trong Pod B nếu chỉ bind `127.0.0.1:8080` thì có thể được gọi từ chính Pod B nhưng **Pod A gọi Pod IP của B không vào được**. Để Pod khác kết nối, server thường cần listen trên **`0.0.0.0:8080` hoặc Pod IP cụ thể**, sau đó kiểm soát truy cập bằng NetworkPolicy/TLS/application auth.

~~~text
Bind 127.0.0.1:8080 → chỉ loopback của Pod đó
Bind 0.0.0.0:8080   → các interface IPv4 phù hợp, bao gồm Pod IP
~~~

Đừng hiểu `0.0.0.0` là "mở Internet" mặc nhiên: việc Internet có truy cập được Pod hay không còn phụ thuộc route, Service/ingress, policy và hạ tầng. Nhưng bind mọi interface làm tăng bề mặt tiếp nhận trong mạng Pod, nên cần giới hạn truy cập phù hợp.

## 3. Pod-to-Pod trên cùng node: dữ liệu đi qua đâu?

### 3.1. Một triển khai phổ biến

Nhiều CNI tạo một đầu veth trong network namespace của Pod và một đầu ở node. Một bridge Linux, routing table, iptables/nftables hoặc eBPF datapath kết nối các interface đó. Không phải cluster nào cũng dùng bridge hoặc veth theo cùng một cách.

~~~mermaid
flowchart LR
    PA["Pod A\n10.244.1.10:random"] --> VA["Pod netns A / veth"]
    VA --> DP["Node datapath:\nbridge, routing hoặc eBPF"]
    DP --> VB["veth / Pod netns B"]
    VB --> PB["Pod B\n10.244.1.20:8080"]
~~~

Khi Pod A gửi TCP packet tới `10.244.1.20:8080`:

1. Ứng dụng phân giải địa chỉ đích nếu có hostname, rồi tạo TCP socket.
2. Packet rời network namespace Pod A qua interface do CNI chuẩn bị.
3. Datapath trên **cùng node** chuyển packet tới namespace Pod B nếu route/policy cho phép.
4. TCP stack Pod B nhận packet và chuyển đến process đang listen.
5. Response quay lại Pod A; không cần gói tin đi ra switch vật lý trong đường đi thông thường này.

**Không mặc định "cùng node thì gói tin chắc chắn không qua bất kỳ datapath/service logic nào"**. Nếu Pod A gọi **Service ClusterIP** thay vì Pod IP, packet vẫn có thể đi qua logic Service translation dù endpoint ở cùng node; Service mesh hoặc CNI eBPF có thể có đường đi bổ sung.

### 3.2. Điều kiện để kết nối thành công

| Điều kiện | Nếu thiếu có thể gặp |
| --- | --- |
| Pod B đã có Pod IP và network setup hoàn tất | Pod `ContainerCreating`, chưa có endpoint dùng được |
| Process B listen đúng interface/port | `Connection refused` hoặc timeout tùy đường đi |
| CNI datapath trên node hoạt động | Timeout, packet drop, Pod không có route |
| NetworkPolicy/host firewall cho phép | Timeout/drop hoặc TCP RST tùy cơ chế |
| Application protocol tương thích | HTTP 400/404/500 dù TCP thành công |
| TLS hostname/chứng chỉ chính xác | TLS handshake/verification error |

**`containerPort` trong manifest chỉ là khai báo metadata**, không làm process tự listen port đó, và thường không phải công tắc mở firewall nội bộ. Bạn phải kiểm tra **process thực tế** và các policy liên quan.

### 3.3. Same-node traffic có cần NAT không?

Ở mô hình Kubernetes Pod-to-Pod trực tiếp, client thường nhìn thấy **Pod IP nguồn và Pod IP đích**; không yêu cầu NAT giữa các Pod. Nhưng datapath thực tế có thể áp dụng translation trong các trường hợp riêng như gọi Service, hairpin hoặc đặc thù CNI/mesh.

**Không dùng một câu "Kubernetes không bao giờ NAT"** để suy luận. Cần tách:

- **Pod IP → Pod IP:** mô hình trực tiếp.
- **Pod IP → ClusterIP → endpoint Pod IP:** thường có logic Service NAT hoặc forwarding tương đương.
- **Pod IP → external IP:** có thể có SNAT/masquerade/egress gateway.

### 3.4. Cùng node nhanh hơn có phải luôn đúng?

Đường đi nội bộ node thường tránh một số network hops và phụ thuộc underlay, nhưng **latency, bandwidth và hiệu năng** còn bị chi phối bởi:

- CNI datapath (bridge, veth, eBPF, vSwitch), conntrack và policy enforcement.
- CPU contention, softirq, IRQ, kernel networking và hạn mức CPU.
- Sidecar/service mesh mTLS, proxy hop, L7 routing.
- Application serialization, HTTP connection pooling và database calls.

Không đưa ra lời hứa cố định rằng same-node luôn nhanh hơn cross-node hoặc bỏ qua thiết kế topology chỉ vì muốn tối ưu từng microsecond. Đo bằng telemetry thật và đánh giá khả năng chịu lỗi.

## 4. Pod-to-Pod trên hai node khác nhau

Với Pod A trên Node A và Pod B trên Node B, packet cần được vận chuyển qua **mạng kết nối hai node**. Kubernetes yêu cầu CNI/cluster networking thiết lập đường đi logic, nhưng **không quy định tất cả cluster phải dùng overlay**.

### 4.1. Đường đi chung

~~~mermaid
flowchart LR
    A["Pod A\n10.244.1.10"] --> NA["Datapath Node A\nroute, policy"]
    NA --> U["Underlay network\n192.0.2.11 ⇄ 192.0.2.12"]
    U --> NB["Datapath Node B\nroute, policy"]
    NB --> B["Pod B\n10.244.2.20"]
~~~

Đường đi thường gồm:

1. Pod A gửi packet tới IP của Pod B, có thể qua route trong Pod namespace.
2. Node A/datapath tra thông tin Pod B nằm ở node nào.
3. Gói tin được gửi qua mạng underlay đến node đích (có thể được **encapsulate** hoặc **route native**).
4. Node B đưa packet vào namespace của Pod B.
5. Response cần có đường trở về; route/firewall/policy ở **cả chiều** đều quan trọng.

### 4.2. Mô hình overlay/tunnel

Một số CNI dùng VXLAN, Geneve hoặc cơ chế tunnel tương tự:

~~~text
Packet gốc bên trong:
  Src Pod A: 10.244.1.10
  Dst Pod B: 10.244.2.20

Đóng gói outer packet:
  Src Node A: 192.0.2.11
  Dst Node B: 192.0.2.12
  Payload: inner Pod-to-Pod packet
~~~

Khi Node B nhận outer packet, datapath giải đóng gói để chuyển inner packet đến Pod B. Tùy hệ thống, tunnel có thể do kernel, eBPF hoặc phần mềm/thiết bị mạng xử lý.

**Hệ quả:**

- Underlay cần cho phép protocol/port tunnel tương ứng, với firewall giữa node.
- Encapsulation thêm header, làm **giảm MTU hiệu dụng** dành cho packet trong Pod.
- Overlay **không tự bảo đảm traffic được mã hóa**. Encapsulation chỉ thay đổi cách vận chuyển; muốn bảo mật dữ liệu cần TLS/mTLS hoặc encryption từ CNI/hạ tầng (ví dụ IPsec/WireGuard nếu triển khai).
- Node-to-node reachability vẫn là nền tảng. Tunnel không sửa được firewall/route cơ bản bị chặn.

### 4.3. Mô hình native/direct routing

Một số CNI và mạng cloud dùng định tuyến trực tiếp tới Pod CIDR/Pod IP thay vì encapsulate mọi packet:

~~~text
Node A biết tuyến đến 10.244.2.0/24 qua Node B / underlay route
             ↓
Packet giữ Pod IP ở lớp IP phù hợp với mô hình định tuyến
             ↓
Node B nhận và chuyển tiếp đến Pod B
~~~

Để hoạt động:

- Router, VPC route table, BGP hoặc cơ chế phân phối route của CNI phải biết đường đến Pod subnet.
- Underlay/firewall phải cho phép traffic với những source/destination IP đó.
- Không được có CIDR trùng/lấn gây định tuyến sai.
- Route chiều về phải đúng; asymmetric route và firewall stateful có thể làm lỗi chỉ một chiều.

**Native routing không tự tốt hơn overlay trong mọi cluster**. Lựa chọn phụ thuộc topology, quy mô, khả năng network fabric, giới hạn cloud provider, policy, MTU và vận hành.

### 4.4. Bảng so sánh

| Khía cạnh | Overlay | Native/direct routing |
| --- | --- | --- |
| Cách chuyển cross-node | Đóng gói packet Pod trong packet underlay | Route packet Pod qua mạng có kiến thức về Pod CIDR/IP |
| Yêu cầu mạng nền | Node IP reachability + tunnel traffic được phép | Route/ACL/underlay tới Pod CIDR hoặc IP |
| MTU | Cần trừ overhead encapsulation | Có thể ít overhead hơn nhưng vẫn phụ thuộc đường đi |
| IP nguồn đích logic | Pod A ↔ Pod B ở inner packet | Thường Pod A ↔ Pod B trực tiếp |
| Độ phức tạp | Tunnel config, endpoint state, policy | Quản lý route, BGP/VPC route, firewall và CIDR |
| Encryption | **Không mặc nhiên** | **Không mặc nhiên** |
| Ví dụ sự cố | Tunnel traffic bị chặn, sai MTU, endpoint tunnel stale | Thiếu route, route bất đối xứng, ACL block Pod CIDR |

### 4.5. CNI làm gì và không làm gì?

**CNI (Container Network Interface)** là cơ chế tích hợp networking với container runtime và các plugin/triển khai CNI. Tùy plugin, hệ thống có thể đảm nhiệm:

- Tạo network interface/network namespace integration cho Pod.
- Cấp phát Pod IP qua IPAM hoặc cơ chế hạ tầng.
- Cài route, bridge, tunnel, policy và/hoặc eBPF maps.
- Phân phối thông tin route/endpoint giữa các node.
- Hỗ trợ NetworkPolicy/observability/encryption nếu plugin và cấu hình triển khai có tính năng đó.

**Không phải mọi plugin CNI đều hỗ trợ NetworkPolicy**, cũng không nhất thiết dùng bridge/overlay. Không suy đoán kiến trúc một cluster từ một output Pod IP; cần xem cấu hình thực của nền tảng được quản trị, nhưng bài này không yêu cầu chỉnh sửa CNI.

### 4.6. MTU và lỗi chỉ xảy ra với response lớn

MTU là kích thước packet lớp mạng có thể đi qua liên kết. Với overlay, header encapsulation làm giảm payload hiệu dụng. Một kết nối có thể:

- DNS hoạt động.
- TCP connect thành công.
- HTTP request nhỏ nhận được response.
- Nhưng TLS handshake lớn, upload hoặc response lớn lại timeout/hang khi Path MTU Discovery/fragmentation bị chặn.

Đây có thể là vấn đề **MTU/PMTUD/ICMP filtering**, không phải Service selector. Chẩn đoán cần so sánh size, đường đi cùng node/khác node, cấu hình CNI MTU, packet drop và network path theo runbook hạ tầng. Không tự đổi MTU của node interface production để thử.

### 4.7. Khi node hỏng và Pod được tạo lại

Một Deployment có thể thay Pod B ở Node C, cấp IP `10.244.3.20` thay vì `10.244.2.20`. Nếu client hard-code IP cũ, kết nối có thể thất bại. **Service/DNS** giúp ổn định điểm truy cập logic bằng cách cập nhật endpoint khi Pod mới Ready.

Vì vậy ứng dụng thông thường nên gọi **Service DNS**, không ghim Pod IP. Ngoại lệ là phần mềm cần giao tiếp từng member như database cluster; khi đó dùng cơ chế DNS per-Pod/headless Service hoặc controller/leader discovery chuyên dụng.

## 5. Service và DNS: gọi tên logic thay vì theo dõi Pod IP

Gọi trực tiếp Pod IP phù hợp cho lab và chẩn đoán, nhưng khi ứng dụng chạy trên Deployment nhiều replica, Pod IP thay đổi theo scheduling, rollout và scaling.

### 5.1. Service thông thường

Ví dụ:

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
      port: 8080
      targetPort: 8080
~~~

Với hai Pod backend mang label `app=catalog`, Service cung cấp tên logic:

~~~text
catalog.demo.svc.cluster.local:8080
~~~

Trong cùng namespace `demo`, client thường có thể dùng tên ngắn:

~~~text
http://catalog:8080/
~~~

Từ namespace khác, dùng tên có namespace rõ ràng như `catalog.demo.svc` hoặc FQDN phù hợp.

### 5.2. Data path qua ClusterIP

~~~mermaid
flowchart LR
    A["Client Pod\nGET http://catalog:8080"] --> DNS["CoreDNS:\ncatalog → ClusterIP"]
    DNS --> VIP["Service ClusterIP\n10.96.10.50:8080"]
    VIP --> DP["kube-proxy hoặc dataplane eBPF"]
    DP --> EP["EndpointSlice:\nPod catalog-a/b"]
    EP --> B["Chosen endpoint Pod\n10.244.2.20:8080"]
~~~

Ở mức logic:

1. Client phân giải hostname Service thành địa chỉ/record phù hợp.
2. Client mở TCP connection tới ClusterIP và Service port.
3. Dataplane của cluster chuyển lưu lượng tới một endpoint backend hợp lệ. Triển khai có thể dùng **iptables, nftables, IPVS hoặc eBPF/giải pháp thay thế**, tùy cluster.
4. Nếu backend được chọn trên node khác, packet tiếp tục đi qua **cross-node datapath** tương tự mục 4.
5. Response được trả về client theo trạng thái connection tracking/dataplane phù hợp.

**Service ClusterIP không tự mở một process lắng nghe trên VIP như Pod bình thường**; đó là địa chỉ dịch vụ ảo do dataplane thực hiện. Không yêu cầu mọi cluster phải chạy kube-proxy dạng process truyền thống; một số CNI thay thế kube-proxy bằng eBPF.

### 5.3. EndpointSlice, selector và readiness

Service có `spec.selector`; controller quản lý **EndpointSlice** phản ánh backend được chọn. Dataplane xem các endpoint và conditions như readiness/serving/terminating tùy phiên bản, cấu hình Service và chính sách traffic.

Khi Pod chưa Ready, backend thường không được chọn để nhận traffic Service theo semantics thông thường, trừ các cơ chế/thuộc tính ngoại lệ như `publishNotReadyAddresses`. Nếu Service selector sai:

~~~text
Service catalog selector app=catalog
Pod labels: app=catalog-v2

→ Có Service, có ClusterIP, DNS có thể phân giải,
  nhưng không có endpoint backend tương ứng
~~~

**Service tồn tại không chứng minh nó có backend khỏe**. Kiểm tra cả:

~~~bash
kubectl -n demo get service catalog -o wide
kubectl -n demo get pods -l app=catalog -o wide
kubectl -n demo get endpointslices \
  -l kubernetes.io/service-name=catalog
~~~

### 5.4. CoreDNS và chuỗi phân giải tên

CoreDNS (hoặc DNS tương đương được cài trong cluster) thường là nơi giải tên Service/Pod. Pod nhận cấu hình resolver như `/etc/resolv.conf`, phụ thuộc `dnsPolicy` và cấu hình node/cluster.

~~~text
Trong Pod ở namespace demo:

catalog
   ↓ resolver/search domains
catalog.demo.svc.cluster.local
   ↓ CoreDNS
ClusterIP của Service catalog
~~~

Một số điểm:

- Tên `catalog` ngắn thường chỉ dùng thuận tiện trong **cùng namespace**.
- Tên `catalog.demo.svc.cluster.local` dựa vào **cluster domain mặc định `cluster.local`**; cluster có thể dùng domain khác.
- Search domains và `ndots` có thể dẫn tới nhiều truy vấn DNS trước khi tới kết quả.
- DNS cache/negative cache có thể khiến thay endpoint/tên mới chưa thấy ngay.
- NetworkPolicy egress hoặc firewall chặn DNS có thể làm **mọi hostname lỗi** dù gọi Pod IP còn hoạt động.

### 5.5. Headless Service khác ClusterIP

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-headless
  namespace: demo
spec:
  clusterIP: None
  selector:
    app: catalog
  ports:
    - port: 8080
      targetPort: 8080
~~~

Headless Service **không có VIP ClusterIP thông thường**. DNS có thể trả về các endpoint addresses trực tiếp; client chọn/đi tới từng endpoint dựa trên phần mềm và DNS resolver. Nó hữu ích cho discovery member (ví dụ StatefulSet), nhưng **không tự triển khai load balancing Service VIP hoặc leader election**.

### 5.6. NetworkPolicy có thể chặn dù Service vẫn có endpoint

Một Service có endpoints Ready không có nghĩa nguồn nào cũng được gọi. Policy tại nguồn/đích có thể chặn egress/ingress, hoặc Service mesh yêu cầu mTLS/auth. Vì vậy:

~~~text
DNS OK ≠ TCP OK
TCP OK ≠ TLS OK
TLS OK ≠ HTTP nghiệp vụ OK
Endpoint Ready ≠ mọi client được phép truy cập
~~~

Tách lớp kiểm tra sẽ tránh sửa sai Kubernetes Service khi nguyên nhân ở NetworkPolicy hoặc credential.

## 6. Từ Pod tới dịch vụ bên ngoài cluster

"Dịch vụ bên ngoài" có thể là:

- API công khai trên Internet (ví dụ hệ thống thanh toán).
- Database trong mạng VPC/VNet riêng ngoài cluster.
- Dịch vụ ở data center qua VPN/private link.
- Cloud object storage hoặc managed messaging service.
- Một cluster Kubernetes khác qua peering/mesh/gateway.

Mỗi loại có route, firewall, DNS và identity khác nhau. Kubernetes **không bảo đảm mọi Pod mặc nhiên có Internet egress**.

### 6.1. Luồng phổ biến: Pod gọi HTTPS API

~~~mermaid
flowchart TD
    P["Pod client\n10.244.1.10"] --> D["DNS query: api.partner.example"]
    D --> IP["DNS trả địa chỉ đích"]
    P --> C["TCP/TLS kết nối IP:443"]
    C --> NP["CNI / NetworkPolicy egress"]
    NP --> R["Node routing / optional SNAT"]
    R --> G["NAT gateway, egress gateway\nhoặc proxy (nếu có)"]
    G --> FW["Underlay/VPC firewall / routes"]
    FW --> EXT["External HTTPS service"]
    EXT --> RET["Response theo đường trở về"]
    RET --> P
~~~

**Các bước cần phân biệt:**

1. Ứng dụng gọi hostname; DNS tìm địa chỉ của dịch vụ bên ngoài (có thể qua CoreDNS forward tới resolver khác).
2. TCP connection tới IP/port, ví dụ 443, cần route đến mạng đích.
3. NetworkPolicy egress hoặc policy của service mesh/egress gateway có thể cho/chặn.
4. CNI/node/egress gateway có thể thực hiện **SNAT/masquerade**.
5. Cloud NAT gateway, firewall hoặc corporate proxy có thể tham gia.
6. TLS handshake phải xác minh hostname/certificate, sau đó application authentication quyết định request có quyền hay không.

**Thành công của bước DNS không nói gì về TCP/TLS/HTTP.** Ngược lại, gọi trực tiếp external IP thành công nhưng hostname không phân giải được gợi ý lỗi DNS.

### 6.2. SNAT và public IP mà bên ngoài nhìn thấy

Mô hình ví dụ:

~~~text
Pod IP nguồn:       10.244.1.10
Node private IP:    10.0.4.12
Egress gateway IP:  203.0.113.25  (địa chỉ minh họa)
External API:       198.51.100.80:443

External API có thể thấy:
  Src IP = 203.0.113.25 (gateway)
  Không phải 10.244.1.10
~~~

IP public trong ví dụ thuộc dải địa chỉ tài liệu, không phải IP egress thật.

Tùy cluster:

- Pod egress có thể SNAT thành **Node IP** trước khi ra một số mạng.
- NAT gateway của cloud có thể tiếp tục chuyển thành **public egress IP**.
- Egress gateway của CNI/mesh có thể chọn địa chỉ nguồn cố định theo workload.
- Với VPC-native networking/private route, Pod IP có thể được giữ trong nội bộ VPC hoặc mạng riêng không cần SNAT ở chặng đó.
- Một HTTP proxy có thể là điểm kết nối ra ngoài, khiến server thấy IP proxy thay vì Pod.

**Không khẳng định "server ngoài Internet luôn thấy Node IP".** Muốn allowlist tại đối tác, phải xác minh **địa chỉ nguồn thực tại egress path được tổ chức công bố**, sự ổn định của NAT/egress gateway và khả năng node autoscale đổi IP.

### 6.3. Egress không tự có cố định public IP

Nếu đối tác chỉ chấp nhận một danh sách IP, việc Pod chạy ở Node A hay Node B có thể dẫn đến IP nguồn khác nếu không có egress policy/gateway nhất quán. Những lựa chọn thiết kế có thể gồm:

- NAT gateway cố định theo subnet/zone với quản lý IP đã được phê duyệt.
- CNI egress gateway/effective source-IP policy nếu cluster hỗ trợ.
- Corporate HTTP(S) proxy hoặc API gateway được kiểm soát.
- Private endpoint/PrivateLink/VPC peering/VPN để không phải dựa vào Internet công khai.

**Cần cân nhắc HA cho egress:** một NAT/proxy duy nhất có thể thành single point of failure; route nhiều zone và failover có thể tạo nhiều public IP phải được allowlist đúng.

### 6.4. NetworkPolicy egress và DNS

Khi một Pod bị policy egress cô lập, thường phải **cho phép DNS tới đúng resolver** và **cho phép traffic tới dịch vụ đích** theo mô hình đang dùng. Nếu chỉ cho TCP 443 đến một IP nhưng chặn UDP/TCP DNS, hostname có thể không phân giải được.

**Không áp dụng rule "allow toàn bộ 53/UDP tới mọi IP" trong production nếu tổ chức yêu cầu egress hạn chế.** Xác định DNS resolver thực, `kube-dns`/CoreDNS hoặc NodeLocal DNSCache, namespace/port và cách CNI enforcement hoạt động. DNS cũng có thể dùng TCP 53 khi fallback hoặc các giao thức resolver được cấu hình.

Một NetworkPolicy cơ bản dựa IP/port **không phải firewall FQDN động**. Dịch vụ ngoài có IP thay đổi qua DNS/CDN; một số CNI có extension FQDN policy nhưng **không thuộc API NetworkPolicy chuẩn**, cần xác minh môi trường trước khi dùng.

### 6.5. Private database ngoài cluster

Ví dụ Pod trong cluster cần kết nối PostgreSQL managed ở private subnet:

~~~text
orders-api Pod → DNS database.internal → private IP:5432
              → CNI/node route → VPC peering/private route
              → firewall/SG → PostgreSQL
~~~

Ngoài việc có route:

- DNS private zone phải được phân giải từ Pod.
- NetworkPolicy egress cho phép, nếu namespace/workload đang bị cô lập.
- Cloud security group/firewall của DB phải chấp nhận nguồn thực (Pod subnet, Node subnet, NAT gateway... tùy datapath).
- Database credential phải được quản lý qua Secret/workload identity, không hard-code vào manifest/log.
- TLS certificate/hostname phù hợp; không tắt xác minh TLS để chữa lỗi hostname.
- Connection pools/retry phải xử lý Pod restart, DNS failover và database endpoint thay đổi.

**Sai lầm thường gặp:** database trả `password authentication failed` mà nhóm đi chỉnh CNI. Nếu TCP và TLS tới DB đã thành công, lỗi có thể là xác thực ứng dụng chứ không phải packet routing.

### 6.6. Proxy và biến môi trường

Một số cluster yêu cầu egress qua proxy, cấu hình qua `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY` hoặc cơ chế proxy của runtime/application.

~~~text
Pod app → HTTP CONNECT/HTTPS proxy → External API
~~~

**Cần xem:**

- Ứng dụng/SDK có thực sự đọc các biến proxy không?
- `NO_PROXY` có liệt kê tên/địa chỉ nội bộ cần bypass proxy đúng không?
- Tên Service/Pod CIDR/cluster domains có bị gửi nhầm qua proxy không?
- TLS interception được chính sách chấp thuận chưa; CA trust trong image có đúng không?
- Credential của proxy có bị log hoặc hard-code trong URL không?

Chỉ sửa `HTTPS_PROXY` trong Pod template không bảo đảm mọi SDK/CLI sử dụng giống nhau; cần kiểm thử request thực và log đã redact.

### 6.7. TLS, authentication và networking là các lớp khác nhau

| Kết quả thử | Ý nghĩa thường gặp |
| --- | --- |
| `no such host` / `NXDOMAIN` | DNS hoặc tên sai |
| TCP timeout | Route, firewall, NetworkPolicy, gateway hoặc backend không phản hồi |
| `connection refused` | Có đường tới đích nhưng không có listener hoặc endpoint từ chối theo cơ chế |
| TLS certificate/hostname failure | Cấu hình CA/SNI/certificate/clock/proxy, **không tự là lỗi Pod IP** |
| HTTP 401/403 | Đã có giao tiếp application layer; thường là auth/permission |
| HTTP 429 | Rate limiting/quota ứng dụng |
| HTTP 502/503/504 | Proxy/upstream/gateway/backend health hoặc timeout; cần phân tầng |

Không tắt TLS validation, không mở egress toàn Internet hoặc in credential vào logs chỉ để vượt lỗi trong một bài lab.

## 7. Phân biệt outbound egress với inbound ingress

Khi Pod **chủ động** gọi một API bên ngoài, đó là **egress**. Khi **client bên ngoài** cần gọi một app trong cluster, cần một đường **ingress** vào cluster với các thành phần thích hợp.

| Cơ chế | Chủ yếu phục vụ | Lưu ý |
| --- | --- | --- |
| Pod IP | Giao tiếp tới một Pod, thường trong mạng cluster | IP không ổn định theo lifecycle Pod |
| ClusterIP Service | Service endpoint **nội bộ** | Không mặc nhiên có public entry |
| NodePort Service | Expose service qua port trên Node theo network reachability | Cần firewall/route, không tự có DNS/TLS |
| LoadBalancer Service | Kết hợp với provider/load balancer controller để expose service | IP có thể public hoặc private theo cấu hình |
| Ingress/Gateway API | HTTP(S)/L4 routing qua controller/gateway implementation | Cần controller, listener, TLS và policy phù hợp |
| Egress gateway/NAT/proxy | Pod đi **ra ngoài** | Kiểm soát địa chỉ nguồn/route/allowlist, không làm Service thành public |

**Không nhầm LoadBalancer Service với cách duy nhất để Pod gọi Internet**. Pod egress thường dùng node/VPC/NAT route; không cần tạo LoadBalancer cho mỗi API đối tác. Ngược lại, chỉ có NAT egress **không cho phép client bên ngoài truy cập app từ Internet**.

## 8. NetworkPolicy: kiểm soát ai được nói chuyện với ai

### 8.1. NetworkPolicy có tác dụng khi CNI hỗ trợ enforcement

API `networking.k8s.io/v1 NetworkPolicy` mô tả chính sách ingress/egress cho các Pod theo label, namespace và IP blocks. **Chính sách chỉ được thực thi nếu network plugin của cluster hỗ trợ**; một cluster có thể chấp nhận object NetworkPolicy nhưng không áp dụng filtering nếu CNI thiếu enforcement.

Mặc định, nếu không có policy áp dụng để cô lập một chiều, traffic ở chiều đó thường được phép theo mô hình NetworkPolicy. Khi có policy chọn một Pod cho **Ingress**, lưu lượng vào Pod đó chịu những allow rules tổng hợp; tương tự với **Egress**.

### 8.2. Ingress và egress được xét độc lập

Một request từ client Pod A tới server Pod B có thể bị chặn ở:

- **Egress policy của Pod A**; hoặc
- **Ingress policy của Pod B**; hoặc
- Các cơ chế ngoài NetworkPolicy như host firewall, mesh auth, Service policy, cloud ACL.

**Một phía cho phép không đủ** nếu phía kia có policy cô lập chiều tương ứng và không cho traffic đó. Các NetworkPolicy chuẩn **cộng dồn tập traffic được cho phép** cho Pod được chọn; không có "deny rule" override mọi allow rule theo kiểu firewall thứ tự.

### 8.3. Mẫu policy chỉ cho client lab gọi server lab

Đây là ví dụ **tùy chọn, không áp dụng vào namespace có workloads khác**:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-client-to-echo
  namespace: net-path-lab
spec:
  podSelector:
    matchLabels:
      app: net-echo
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: net-client
      ports:
        - protocol: TCP
          port: 8080
~~~

Nếu CNI thực thi NetworkPolicy, policy này **cô lập ingress** cho các server Pod có `app=net-echo`, rồi cho phép Pod trong **cùng namespace** mang `role=net-client` gọi TCP 8080. Các NetworkPolicy khác chọn cùng server có thể **mở thêm** traffic; không thể hiểu đây là allowlist tuyệt đối nếu có policy khác.

Không có egress rule trong policy trên vì nó chỉ chọn `Ingress`. Những policy egress có sẵn ở client vẫn có thể chặn. Label `role=net-client` cũng không tự là bằng chứng danh tính đáng tin nếu ai đó có thể sửa Pod labels; với phân tách nhạy cảm phải kết hợp RBAC/admission và identity.

### 8.4. Không coi policy là TLS hoặc authorization

NetworkPolicy có thể giới hạn kết nối theo IP/port/selector nhưng **không tự mã hóa payload**, không kiểm tra JWT và không thay thế TLS/mTLS hay database permissions.

Với dịch vụ ngoài cluster, policy có thể cho/khóa egress theo IP/CIDR. Nhưng `ipBlock` và traffic bị NAT ở chặng nào có thể chịu semantics khác nhau theo CNI/cluster; **đừng giả định thứ tự SNAT/DNAT và enforcement giống hệt giữa mọi plugin**. Cần test rule trong môi trường thực.

## 9. Lab: quan sát Pod IP, Service DNS và kết nối qua node

Lab dùng **một Deployment ba replica** chạy web server BusyBox, một **Service ClusterIP** và một **client Pod** để gọi thử. Mỗi server trả về **tên Pod và tên node đang chạy** trên đường dẫn `/`. Bạn sẽ nhìn được việc gọi trực tiếp Pod IP khác gọi Service DNS, và có thể so sánh kết nối **cùng node/khác node** nếu cluster có đủ node được scheduler chọn.

**Không dùng lệnh can thiệp CNI, iptables, firewall hoặc Node labels**. Bài này chủ yếu thao tác trên namespace lab riêng và không yêu cầu quyền đặc biệt trong container.

### 9.1. Điều kiện và giới hạn của lab

- Có cluster học tập hoạt động, với CNI, DNS và quyền tạo namespace, Deployment, Service, Pod.
- Namespace `net-path-lab` chưa được người khác dùng, hoặc bạn có namespace riêng được cấp phép; không xóa namespace chia sẻ.
- Cluster có thể pull image `busybox:1.36` hoặc có image thay thế tương đương được chấp thuận.
- Pod Security/admission cho phép container non-root, capabilities drop, `emptyDir` và `seccompProfile: RuntimeDefault`.
- Node có đủ tài nguyên tối thiểu để chạy ba Pod server nhỏ và một Pod client.
- Lab không yêu cầu Internet; **thử egress ra ngoài là tùy chọn** và có thể bị chặn đúng theo chính sách an toàn của cluster.
- Bạn chỉ thao tác với dữ liệu giả, không gửi credential hoặc payload khách hàng thật ra website công khai.

**Hạn chế quan trọng:** ba replica có thể cùng nằm trên một node nếu cluster chỉ có một node schedulable hoặc scheduler không phân tán được. Khi đó lab chứng minh **same-node** và **Service**, nhưng **không được tuyên bố đã kiểm thử cross-node**. Không thay taints/labels hoặc ép pod vào control-plane node chỉ để có kết quả đẹp.

### 9.2. Manifest hoàn chỉnh: Deployment + Service + client Pod

Lưu thành file `net-path-lab.yaml` trong máy lab:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: net-echo
  namespace: net-path-lab
  labels:
    app: net-echo
spec:
  replicas: 3
  revisionHistoryLimit: 2
  selector:
    matchLabels:
      app: net-echo
  template:
    metadata:
      labels:
        app: net-echo
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 20
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: net-echo
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: http
          image: busybox:1.36
          imagePullPolicy: IfNotPresent
          command: ["/bin/sh", "-c"]
          args:
            - |
              printf 'pod=%s\nnode=%s\n' "$POD_NAME" "$NODE_NAME" > /www/index.html
              exec httpd -f -p 8080 -h /www
          env:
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
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 25m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          volumeMounts:
            - name: webroot
              mountPath: /www
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
      volumes:
        - name: webroot
          emptyDir: {}
---
apiVersion: v1
kind: Service
metadata:
  name: net-echo
  namespace: net-path-lab
  labels:
    app: net-echo
spec:
  type: ClusterIP
  selector:
    app: net-echo
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: http
---
apiVersion: v1
kind: Pod
metadata:
  name: net-client
  namespace: net-path-lab
  labels:
    role: net-client
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 7200"]
      resources:
        requests:
          cpu: 20m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

### 9.3. Phân tích manifest

| Thành phần | Lý do có trong lab |
| --- | --- |
| Deployment `net-echo`, `replicas: 3` | Có các backend Pod với Pod IP và node placement riêng |
| `topologySpreadConstraints.ScheduleAnyway` | **Ưu tiên** phân tán theo hostname, không chặn lab nếu chỉ có một node |
| Downward API `POD_NAME`/`NODE_NAME` | Khi HTTP request tới server, thấy đúng server Pod và node đã nhận request |
| `httpd -f -p 8080` | BusyBox server listen HTTP trên port không cần root |
| `emptyDir` và `/www/index.html` | Tạo response động lúc Pod start, không cần image tùy biến/PVC |
| `readinessProbe` | Chỉ để Service chọn backend đã có HTTP server sẵn sàng |
| Service `net-echo` | Có ClusterIP và DNS ổn định, route tới endpoints Ready |
| Pod `net-client` | Môi trường client riêng để chạy `nslookup`/`wget` trong cluster |
| Non-root và capabilities drop | Hạn chế đặc quyền, không đọc network namespace của node |

**Chi tiết cần hiểu:** `topologySpreadConstraints` với `ScheduleAnyway` chỉ tạo **ưu tiên mềm** về phân bố; nó **không cam kết** server có mặt trên hai node. Ngoài ra, Pod client không bị ép nằm ở node khác server, nên chỉ kết luận same-node/cross-node **sau khi xem NODE thực**.

Image `busybox:1.36` chỉ phục vụ bài học; trong production cần pin digest và dùng image/registry đã được kiểm thử theo policy. Một số cluster có policy hoặc image runtime khác khiến `httpd`/`wget` không sẵn: đọc Events/logs và dùng image phù hợp, **không bỏ security controls để chạy cho bằng được**.

### 9.4. Tạo namespace lab và áp dụng

~~~bash
# Xác minh chính xác cluster/context.
kubectl config current-context
kubectl cluster-info
kubectl get namespaces

# Chỉ tạo namespace khi chưa tồn tại và bạn được phép.
kubectl create namespace net-path-lab

# Tạo đúng ba tài nguyên của bài.
kubectl apply -f net-path-lab.yaml

# Chờ Pod server và client được khởi chạy.
kubectl -n net-path-lab rollout status deployment/net-echo --timeout=180s
kubectl -n net-path-lab wait pod/net-client --for=condition=Ready --timeout=120s
~~~

Nếu namespace đã tồn tại vì bạn đã tạo trước đó, không lặp `kubectl create namespace`; chỉ áp dụng sau khi xác minh không có tài nguyên trùng tên thuộc người khác. **Không dùng namespace `default` hoặc `kube-system` để chạy ngẫu nhiên.**

Xem kết quả:

~~~bash
kubectl -n net-path-lab get deployment net-echo
kubectl -n net-path-lab get pods -o wide
kubectl -n net-path-lab get service net-echo -o wide
kubectl -n net-path-lab get endpointslices \
  -l kubernetes.io/service-name=net-echo -o wide
~~~

Output **minh họa**, IP, tên Pod và node thực tế sẽ khác:

~~~text
NAME                    READY   STATUS    IP            NODE
net-echo-7abc-aaaaa     1/1     Running   10.244.1.10   worker-a
net-echo-7abc-bbbbb     1/1     Running   10.244.1.11   worker-a
net-echo-7abc-ccccc     1/1     Running   10.244.2.20   worker-b
net-client              1/1     Running   10.244.1.30   worker-a

Service net-echo:
  TYPE: ClusterIP
  CLUSTER-IP: 10.96.10.50
  PORT: 8080/TCP
~~~

**Không suy luận mạng bằng tiền tố IP một mình.** Một số CNI cấp Pod IP theo node/subnet; một số khác cấp từ pool phẳng. **Cột NODE** và cấu hình datapath mới giúp kết luận hai Pod nằm cùng hay khác node.

### 9.5. Kiểm tra DNS và gọi Service

~~~bash
# DNS nội bộ cho Service.
kubectl -n net-path-lab exec net-client -c client -- \
  nslookup net-echo.net-path-lab.svc.cluster.local

# Gọi tên Service ngắn, client và Service cùng namespace.
kubectl -n net-path-lab exec net-client -c client -- \
  wget -qO- http://net-echo:8080/

# Gọi theo tên có namespace, cũng trong cùng cluster.
kubectl -n net-path-lab exec net-client -c client -- \
  wget -qO- http://net-echo.net-path-lab.svc:8080/
~~~

Kỳ vọng server trả về hai dòng:

~~~text
pod=net-echo-7abc-bbbbb
node=worker-a
~~~

Một lần khác có thể trả về Pod khác. Nhưng **không kỳ vọng vòng tròn đều chính xác**: lựa chọn backend có thể phụ thuộc conntrack, cơ chế load balancing, client connection reuse, session affinity hoặc dataplane. Việc gọi 3 lần trúng cùng một Pod không đủ chứng minh Service chỉ có một endpoint.

Nếu DNS FQDN ở trên không hoạt động nhưng tên ngắn lại hoạt động, hãy kiểm tra cluster domain thực tế (không phải tất cả cluster dùng `cluster.local`). Đừng sửa CoreDNS trước khi kiểm tra `/etc/resolv.conf` và cấu hình cluster.

### 9.6. Gọi trực tiếp một Pod IP

Lấy Pod IP thật từ API:

~~~bash
kubectl -n net-path-lab get pods -l app=net-echo -o wide

# Bash/POSIX shell: lấy IP của một server Pod đang được API liệt kê.
POD_IP=$(kubectl -n net-path-lab get pods \
  -l app=net-echo \
  -o jsonpath='{.items[0].status.podIP}')

# Gọi trực tiếp server, không qua Service ClusterIP.
kubectl -n net-path-lab exec net-client -c client -- \
  wget -qO- "http://$POD_IP:8080/"
~~~

**Quan sát:** kết quả cố định theo **Pod IP đã chọn** tại thời điểm thử. Khác với Service, nếu Pod này bị thay, IP cũ có thể biến mất. Khi debug, hãy đọc **Pod name, UID, IP, node và trạng thái Ready** để không nhầm một endpoint đã bị thay bởi rollout.

**Lưu ý cho PowerShell:** biến môi trường và command substitution trong ví dụ trên là cú pháp **Bash/POSIX**. Trên PowerShell, lấy Pod IP bằng một lệnh `kubectl get pods -o wide` rồi dùng IP thực trong URL, hoặc chuyển sang cú pháp biến/shell phù hợp. Không paste nguyên script Bash vào PowerShell nếu không biết sự khác biệt.

### 9.7. Phân loại đường đi same-node và cross-node

Lập bảng từ `kubectl get pods -o wide`:

| Nguồn | Node nguồn | Đích | Node đích | Loại đường đi |
| --- | --- | --- | --- | --- |
| `net-client` | worker-a | net-echo Pod A | worker-a | Same-node Pod-to-Pod |
| `net-client` | worker-a | net-echo Pod B | worker-b | Cross-node Pod-to-Pod |
| `net-client` | worker-a | Service `net-echo` | Tùy endpoint | ClusterIP; backend có thể same-node hoặc cross-node |

Bảng chỉ là ví dụ. Nếu lab chỉ có một node, mọi server đều trên node đó; ghi rõ **"cross-node chưa được kiểm chứng trong môi trường này"** thay vì thay node labels/taints hoặc bắt Pod sang node đang mang workload khác.

Nếu có hai server trên hai node, hãy thực hiện request direct Pod IP tới từng server và so sánh kết quả:

~~~bash
# Thay đúng địa chỉ IP thật từ get pods -o wide.
kubectl -n net-path-lab exec net-client -c client -- \
  wget -qO- http://10.244.1.10:8080/

kubectl -n net-path-lab exec net-client -c client -- \
  wget -qO- http://10.244.2.20:8080/
~~~

**Hai IP trong lệnh trên là ví dụ**. Không chạy nguyên xi nếu cluster không có những địa chỉ đó. Quan sát mỗi server trả `node=...` để xác minh đích thực sự nằm ở node nào.

### 9.8. Tùy chọn: kiểm tra DNS và HTTPS egress ngoài cluster

Chỉ làm khi chính sách lab cho phép outbound Internet và bạn **không gửi dữ liệu nhạy cảm**:

~~~bash
# Kiểm tra resolver trong Pod có tìm tên công khai được không.
kubectl -n net-path-lab exec net-client -c client -- \
  nslookup example.com

# Tùy chọn: HTTP/TLS thử tới domain ví dụ chuẩn.
kubectl -n net-path-lab exec net-client -c client -- \
  wget -S -O /dev/null https://example.com/
~~~

**Cách diễn giải:**

- DNS thành công nhưng HTTPS timeout: có thể route, firewall, NetworkPolicy, proxy hoặc gateway chặn.
- `wget` báo không hỗ trợ HTTPS/TLS/CA: đó có thể là **giới hạn image/công cụ**, không đủ chứng minh network bị chặn.
- TLS certificate error: xem CA, hostname, proxy, đồng hồ hệ thống; **không tắt xác minh TLS để đạt pass**.
- HTTP status 200 không cho biết public egress IP. Chỉ có server đích hoặc hệ thống egress telemetry được cho phép mới xác nhận được địa chỉ nguồn mà đối tác nhìn thấy.
- Nếu egress bị khóa theo chính sách, xem đó là **kết quả mong đợi** và chỉ ghi nhận điều kiện kiểm soát, không tự tạo NAT/LoadBalancer hoặc gỡ NetworkPolicy.

### 9.9. Tùy chọn: kiểm tra NetworkPolicy trong namespace lab

Nếu cluster hỗ trợ enforcement và bạn có quyền thao tác trong namespace riêng, có thể áp **policy `allow-client-to-echo` ở Mục 8.3** qua file riêng. Sau đó chỉ Pod `role=net-client` có quyền ingress tới `app=net-echo` theo **policy này**, tuy nhiên các policy khác có thể cho phép thêm traffic.

Vì thao tác thay đổi policy **có thể ngắt kết nối** của Pod khác cùng namespace, chỉ thực hiện khi `net-path-lab` là namespace **dành riêng** cho bài và không có workloads chung. Kiểm tra:

~~~bash
kubectl -n net-path-lab get networkpolicies
kubectl -n net-path-lab get pods --show-labels
~~~

Nếu không chắc CNI áp dụng policy hay không, không được tuyên bố "đã an toàn" chỉ vì API chấp nhận đối tượng. Hãy dùng một Pod khác **không có label role=net-client** để kiểm tra hành vi từ cùng namespace, đồng thời đảm bảo không có policy mở thêm; kiểm thử phải được nhóm sở hữu cluster cho phép.

### 9.10. Dọn lab đúng phạm vi

~~~bash
# Trước khi xóa, xác nhận context/namespace.
kubectl config current-context
kubectl -n net-path-lab get pods,service,deployment

# Xóa chính xác các đối tượng trong file lab đã tạo.
kubectl delete -f net-path-lab.yaml

# Nếu có tạo policy tùy chọn, xóa đúng policy lab.
# kubectl -n net-path-lab delete networkpolicy allow-client-to-echo

# Kiểm tra còn tài nguyên nào do bạn sở hữu.
kubectl -n net-path-lab get pods,services,deployments,networkpolicies
~~~

**Không xóa namespace nếu còn tài nguyên do người khác sở hữu.** Chỉ khi namespace do bạn tạo riêng và đã được xác nhận trống, mới có thể xóa nó theo runbook. Không dùng `kubectl delete pods --all -A`, không sửa CNI/NetworkPolicy toàn cluster và không chạy packet capture đặc quyền ngoài quy trình được cấp phép.

## 10. Chẩn đoán kết nối theo lớp: DNS → route → TCP → TLS → HTTP

Hãy bắt đầu từ **nguồn Pod, đích Pod/Service/hostname, port, protocol, namespace và thời điểm lỗi**. Một câu "không ping được" không đủ cho biết HTTP/TCP có hoạt động hay không: ICMP có thể bị chặn dù TCP được phép, và một số image không có công cụ `ping`.

### 10.1. Flowchart chẩn đoán

~~~mermaid
flowchart TD
    A["Client Pod không gọi được đích"] --> B{"Client Pod có Running/Ready?"}
    B -->|Không| C["Kubelet, image, CNI setup, Pod events"]
    B -->|Có| D{"Đích là hostname?"}
    D -->|Có| E{"DNS phân giải được?"}
    E -->|Không| F["CoreDNS/resolv.conf, egress DNS policy, tên, namespace"]
    E -->|Có| G["Xác nhận IP đích và port"]
    D -->|Không| G
    G --> H{"TCP connect/UDP trao đổi được?"}
    H -->|Không| I["Route/CNI, NetworkPolicy, firewall, endpoint, process listener, NAT"]
    H -->|Có| J{"Có TLS?"}
    J -->|Có| K{"TLS handshake và certificate hợp lệ?"}
    K -->|Không| L["CA/SNI/hostname, proxy, clock, mTLS"]
    K -->|Có| M["Kiểm tra HTTP/app protocol"]
    J -->|Không| M
    M --> N{"Application request thành công?"}
    N -->|Không| O["Auth, route L7, backend status, timeout, rate limit"]
    N -->|Có| P["Kết nối hoạt động; theo dõi latency/loss/metrics"]
~~~

### 10.2. Bước 1 — Xác nhận context và workload

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl -n net-path-lab get pods -o wide
kubectl -n net-path-lab get events --sort-by=.metadata.creationTimestamp
~~~

Xem `STATUS` và `NODE` của client và server. Nếu client Pod chưa được schedule hoặc CNI setup chưa xong, chưa thể kết luận network route giữa Pod bị lỗi. Đặc biệt phân biệt:

- `Pending` / `FailedScheduling`: scheduler/taint/resources.
- `ContainerCreating` / `FailedCreatePodSandBox`: CNI/runtime setup có thể lỗi.
- `ImagePullBackOff`: registry/network/credential/image.
- `Running` nhưng NotReady: ứng dụng/probe.

### 10.3. Bước 2 — Kiểm tra Service và backend

~~~bash
kubectl -n net-path-lab get service net-echo -o yaml
kubectl -n net-path-lab get endpointslices \
  -l kubernetes.io/service-name=net-echo -o yaml
kubectl -n net-path-lab get pods -l app=net-echo -o wide
kubectl -n net-path-lab describe deployment net-echo
~~~

Đặt câu hỏi:

1. Service selector có khớp Pod labels không?
2. Service `port` và `targetPort` có map đúng cổng process đang listen không?
3. EndpointSlice có địa chỉ Pod backend và điều kiện Ready/serving đúng không?
4. Pod có dùng `hostNetwork` hoặc cơ chế endpoint không mặc định không?
5. NetworkPolicy nào đang chọn client/server?
6. Nếu Service không có endpoint, vấn đề là **Service/backend discovery** trước khi là firewall cross-node.

### 10.4. Bước 3 — Kiểm tra DNS từ đúng Pod

~~~bash
kubectl -n net-path-lab exec net-client -c client -- \
  cat /etc/resolv.conf

kubectl -n net-path-lab exec net-client -c client -- \
  nslookup net-echo

kubectl -n net-path-lab exec net-client -c client -- \
  nslookup net-echo.net-path-lab.svc.cluster.local
~~~

Nếu DNS thất bại:

- Kiểm tra hostname có namespace, cluster domain và đúng spelling không.
- Kiểm tra Pod có `dnsPolicy`/`dnsConfig` đặc biệt hay không.
- Kiểm tra CoreDNS/kube-dns Service và Pod ở namespace hạ tầng qua **lệnh chỉ đọc** và quyền được cấp.
- Kiểm tra egress DNS NetworkPolicy, NetworkPolicy của DNS Pod và NodeLocal DNSCache nếu sử dụng.
- Kiểm tra CNI datapath cho đường tới DNS ClusterIP.

**Không chỉnh sửa CoreDNS config hoặc xóa DNS Pod trong `kube-system` chỉ để thử**. Nếu DNS làm việc ở các Pod khác, tập trung vào Pod/namespace/policy bị ảnh hưởng.

### 10.5. Bước 4 — So sánh trực tiếp Pod IP và Service

Lấy Pod IP và thử kết nối:

~~~bash
kubectl -n net-path-lab get pods -l app=net-echo -o wide

# Thay địa chỉ sau bằng Pod IP thật.
kubectl -n net-path-lab exec net-client -c client -- \
  wget -qO- http://10.244.1.10:8080/

# Gọi Service qua DNS.
kubectl -n net-path-lab exec net-client -c client -- \
  wget -qO- http://net-echo:8080/
~~~

Kịch bản:

| Direct Pod IP | Service DNS | Hướng tìm nguyên nhân |
| --- | --- | --- |
| **Được** | **Được** | Pod datapath và Service cơ bản hoạt động; nếu app vẫn lỗi, xem tầng application |
| **Được** | **Không phân giải DNS** | Tên Service, namespace, CoreDNS/resolv.conf, DNS policy |
| **Được** | DNS được nhưng TCP lỗi | Service selector/EndpointSlice, dataplane ClusterIP, policy/port |
| **Không được** | **Được** | Direct Pod IP có thể cũ/sai, policy khác, selected backend qua Service khác |
| **Không được** | **Không được** | CNI/NetworkPolicy/route, process listener, node conditions hoặc client lỗi |

Không phải bảng này tự xác nhận nguồn lỗi; nó là **cách thu hẹp phạm vi**. Một Service có nhiều endpoint có thể đưa request sang Pod khác nên Service success không chứng minh mọi backend đều khỏe.

### 10.6. Bước 5 — Phân biệt same-node và cross-node failure

Nếu:

- Pod A → Pod B cùng node hoạt động.
- Pod A → Pod C khác node **timeout**.

hãy nghi ngờ:

1. Route/encapsulation giữa Node A và Node C.
2. Underlay firewall/SG/NACL chặn traffic cần thiết.
3. CNI agent/tunnel map hoặc route ở một node bị lỗi.
4. NetworkPolicy chỉ áp dụng hoặc đánh giá khác theo endpoint/node.
5. MTU/PMTUD nếu request nhỏ hoạt động nhưng response lớn lỗi.

Kiểm tra **cột NODE**, trạng thái CNI agent và Events bằng lệnh chỉ đọc được phê duyệt. Packet capture, debug node, thay routes/iptables hoặc restart CNI có thể ảnh hưởng toàn cluster, nên phải theo runbook platform team. Không suy đoán CNI nào đang chạy chỉ từ IP Pod.

### 10.7. Bước 6 — Phân biệt external DNS, egress, proxy và auth

Với API bên ngoài:

~~~bash
# Chỉ thực hiện khi egress được tổ chức cho phép.
kubectl -n net-path-lab exec net-client -c client -- \
  nslookup example.com

kubectl -n net-path-lab exec net-client -c client -- \
  wget -S -O /dev/null https://example.com/
~~~

Khi external DNS thành công nhưng HTTPS thất bại, có thể:

- NetworkPolicy egress chỉ cho phép nội bộ.
- Cloud NAT gateway/egress gateway không có route.
- Firewall/SG/NACL chặn TCP 443 hoặc nguồn IP thực.
- Corporate proxy bắt buộc nhưng Pod không cấu hình.
- TLS cert trust/SNI của client không hợp lệ.
- Dịch vụ đối tác chặn/deny public egress IP hoặc token.

**Phân biệt lỗi từ ứng dụng:** HTTP 401/403/429 hoặc message nghiệp vụ thường cho thấy request đã đến một HTTP endpoint, tuy không chứng minh endpoint đó là backend đích cuối nếu có gateway/proxy. Không mở firewall hoặc in token để "chữa" lỗi xác thực.

### 10.8. Bước 7 — Đọc NetworkPolicy có phạm vi chính xác

~~~bash
kubectl -n net-path-lab get networkpolicies
kubectl -n net-path-lab describe networkpolicy TEN_POLICY
kubectl -n net-path-lab get pods --show-labels
kubectl get namespaces --show-labels
~~~

Đừng chỉ đọc policy trong namespace server: **egress của client** và **ingress của server** đều có thể quyết định kết quả. Policy có selector dựa namespace cũng cần xét namespace labels tại thời điểm đó. Nếu namespace không có policy, vẫn cần xét CNI-specific/global policy, service mesh hoặc cloud firewall ngoài Kubernetes NetworkPolicy API.

### 10.9. Bước 8 — Log, Events và network telemetry không làm lộ dữ liệu

Các công cụ quan sát thường gặp:

- `kubectl get/describe` Pod, Service, EndpointSlice, NetworkPolicy và Nodes.
- Application logs với request ID, HTTP status, timeout duration và destination logical name.
- DNS query metrics/errors ở CoreDNS hoặc resolver được triển khai.
- CNI-specific flow logs/drop reasons nếu CNI hỗ trợ và được bật.
- Node networking metrics: drops, conntrack occupancy, tunnel errors, retransmits.
- Service mesh metrics: L7 status, mTLS errors, retries và timeouts.
- Cloud VPC flow logs/NAT gateway metrics khi có quyền.

**Chỉ thu thập metadata cần thiết**. Không bật traffic capture chứa payload, Authorization header, database password hoặc mTLS keys trong lab; nếu cần packet capture production phải có phép, phạm vi, chính sách lưu giữ và redaction phù hợp.

## 11. Bảng lỗi thực tế theo tầng

| Dấu hiệu | Tầng nghi vấn | Bằng chứng/kiểm tra | Không nên làm |
| --- | --- | --- | --- |
| `nslookup catalog` thất bại | DNS/service name | `resolv.conf`, đúng namespace, CoreDNS, DNS egress policy | Sửa CNI route chưa có bằng chứng |
| DNS Service được nhưng không endpoint | Service/controller | `get svc`, `get endpointslices`, Pod labels/Ready | Đổi Pod IP thủ công |
| Direct Pod IP cùng node OK, khác node timeout | Cross-node CNI/underlay | Cột NODE, CNI status, route/tunnel/firewall được phê duyệt | Restart toàn bộ CNI |
| TCP connection refused | Process/port hoặc dataplane response | Listener `0.0.0.0`, Service targetPort, app logs | Chỉ tăng replicas |
| Pod IP không ping được, TCP 8080 OK | ICMP policy/tool | Dùng kiểm tra TCP/HTTP theo protocol thật | Kết luận network hỏng từ ping |
| HTTP 503 từ Service/gateway | Endpoint/health/L7 | EndpointSlice, readiness, upstream logs | Mở egress Internet tùy tiện |
| HTTPS tới đối tác timeout | Egress/route/firewall/proxy | DNS, TCP/TLS, NAT/egress telemetry | Tắt TLS verification |
| HTTPS TLS verify error | Trust/cert/SNI | Hostname, CA bundle, certificate, clock | Dùng `-k` trong production làm giải pháp |
| HTTP 401/403 | Authentication/authorization | Redacted status, credential revision, provider request ID | Printenv token/Secret.data |
| Gửi file lớn timeout nhưng file nhỏ OK | MTU/PMTUD/transport | Gói lớn, retransmit, CNI MTU, network path | Sửa DNS Service |
| Cross-node chỉ lỗi một node | Node/CNI agent/network ACL | Node conditions, CNI flow drop, network route | Xóa mọi Pod trên node |
| ClusterIP gọi được nhưng public ingress không vào | Inbound exposure | LoadBalancer/Gateway listener, firewall/route, DNS bên ngoài | Sửa Pod-to-Pod path vô căn cứ |
| Pod gọi external API, đối tác không thấy IP đã allowlist | SNAT/egress address | NAT gateway/egress gateway, node placement, provider logs | Hard-code Pod IP vào allowlist |
| Cập nhật Pod xong client gọi IP cũ lỗi | Pod lifecycle | Service/DNS/EndpointSlice, UID/new Pod IP | Cố giữ IP cũ trong Deployment |
| NetworkPolicy đã tạo nhưng không chặn | CNI enforcement/khác policy | Plugin support, selector, policyTypes, union allow rules | Coi policy object là bằng chứng enforcement |
| Pod hostNetwork khác hành vi | Network namespace exception | Pod `hostNetwork`, host firewall/CNI policy specifics | Áp mô hình Pod IP mặc định máy móc |

## 12. Bảo mật, tính sẵn sàng và vận hành production

### 12.1. Pod IP reachability không có nghĩa "được tin tưởng"

Pod A có thể nhìn thấy Pod B trong mạng cluster, nhưng **không nên dựa vào IP nội bộ làm bằng chứng danh tính**. Cần áp dụng:

- NetworkPolicy hoặc policy tương đương để giới hạn nguồn/đích/port.
- mTLS/TLS để xác thực và mã hóa traffic, đặc biệt với dữ liệu nhạy cảm.
- Application authentication/authorization độc lập với vị trí node.
- ServiceAccount/RBAC để kiểm soát Kubernetes API; không nhầm RBAC với network firewall.
- Secret/workload identity để cấp credential an toàn; không đưa token vào ConfigMap, logs hoặc URL.

**NetworkPolicy không thay thế TLS**; TLS không tự sửa route, DNS hoặc endpoint health.

### 12.2. DNS là dependency của cả nội bộ lẫn bên ngoài

Một lỗi DNS trung tâm có thể khiến:

- Pod không phân giải Service nội bộ.
- Pod không phân giải managed database/API bên ngoài.
- Ứng dụng timeout dù Pod/Service vẫn Running/Ready.

Vì vậy cần quan sát:

- CoreDNS resolver latency, error rate, NXDOMAIN/SERVFAIL.
- Endpoint/backend readiness của DNS Service.
- NodeLocal DNSCache nếu được triển khai.
- NetworkPolicy egress DNS và DNS search domains.
- Behavior khi DNS cache entry hết hạn, failover và negative caching.

Không hard-code IP để tránh DNS trong mọi ứng dụng; đó thường chỉ thay một dependency bằng rủi ro endpoint thay đổi mà client không biết.

### 12.3. Egress policy và NAT gateway có thể là điểm nghẽn

Khi HPA tăng số Pod hoặc lưu lượng tăng mạnh, egress gateway/NAT/proxy có thể trở thành bottleneck vì giới hạn session/port mapping/throughput. Một nhóm nhìn thấy timeout tới external API dù traffic Pod-to-Pod vẫn tốt.

Phân tích:

1. Tăng số concurrent connections và connection churn?
2. NAT gateway có saturation, port exhaustion, flow drops không?
3. Proxy có giới hạn connection pool/worker không?
4. Đối tác có áp dụng rate limit/allowlist theo egress IP không?
5. Retry có tạo amplification khi backend chậm không?

Lệnh Kubernetes chỉ cho thấy Pod workload; muốn tìm bottleneck egress cần metrics của **gateway/cloud/network infrastructure** có quyền truy cập phù hợp.

### 12.4. Phân bố replica giữa node/zone

Một Service có ba Pod Ready nhưng cả ba ở một node thì **mất node đó** có thể làm Service mất toàn bộ backend. Việc Pod-to-Pod giao tiếp được không đảm bảo HA.

Cần kết hợp:

- Replica requests/limits phù hợp scheduler.
- `topologySpreadConstraints` hoặc anti-affinity theo hostname/zone.
- PodDisruptionBudget cho voluntary disruptions khi phù hợp.
- Deployment RollingUpdate readiness/minReadySeconds và traffic draining.
- Network datapath giữa zone, latency, egress/NAT availability.
- Node pool autoscaling có đủ headroom và ràng buộc storage/topology.

**Không đặt hard anti-affinity quá chặt mà cluster chỉ có một node**, nếu mục tiêu quan trọng hơn là chạy được trong lab. Ở production phải lựa chọn mức HA cần thiết và capacity thực.

### 12.5. Observability: biết chính xác lỗi ở bước nào

Một dashboard mạng hữu ích nên tách:

| Lớp | Metric/tín hiệu | Câu hỏi |
| --- | --- | --- |
| DNS | Query latency/error/NXDOMAIN | Client có tìm đúng IP không? |
| Endpoint | Pod Ready/EndpointSlice backend count | Service có đích khỏe không? |
| Transport | TCP connects, retransmits, timeouts, drops | Packet có đi-về ổn không? |
| Cross-node | Tunnel/route/MTU flow errors, node health | Lỗi chỉ giữa node nào? |
| NetworkPolicy | Allowed/denied flows theo CNI | Policy nào chặn luồng? |
| Egress | NAT/proxy flow count, failures, source IP | Dịch vụ ngoài thấy nguồn nào? |
| TLS | Handshake errors, expiry, SNI mismatch | Danh tính/CA có hợp lệ không? |
| Application | HTTP codes, p95/p99, errors, retries | Dịch vụ nghiệp vụ có thực sự hoạt động không? |

Tránh dùng **một lệnh `curl` thành công** thay cho theo dõi SLO. Hệ thống có thể mất gói nhẹ, latency tăng hoặc chỉ lỗi trên một node/zone mà kiểm thử ngắn không thấy.

### 12.6. Những nguyên tắc khi debug mạng production

- Chỉ thu thập dữ liệu cần thiết, **không dump Secret, token, private key, payload khách hàng**.
- Kiểm tra đúng context, namespace, workload owner, maintenance window và phê duyệt.
- Dùng lệnh **chỉ đọc** trước: `get`, `describe`, Events, logs đã redact, metrics.
- Không đổi CNI configuration, node routes, tunnel MTU, iptables/nftables/eBPF maps hoặc firewall khi chưa có runbook và kế hoạch rollback.
- Không xóa Pod của `kube-system`, CoreDNS, CNI agent hoặc kube-proxy ở production như bước "thử khởi động lại".
- Không gỡ NetworkPolicy egress/ingress chỉ để thấy request thành công; cần xác minh nguyên nhân và thay rule có kiểm soát.
- Nếu cần packet capture/ephemeral debug container/node shell, đó là thao tác có quyền và rủi ro cao hơn lab; bắt buộc theo quy trình tổ chức.
- Ghi lại bằng chứng theo **thời điểm**, vì Pod IP/endpoint/Node condition thay đổi nhanh khi rollout hoặc node failure.

## 13. Case study: API trên hai node gọi managed database ngoài cluster

Một Deployment `orders-api` có bốn replica chạy trên hai node trong hai zone. Service `orders-api` được dùng cho traffic nội bộ. API kết nối một managed PostgreSQL ở private subnet qua hostname `orders-db.internal.example`.

### 13.1. Tình huống

~~~text
orders-api replicas:
  Pod A/B trên node zone-a
  Pod C/D trên node zone-b

Lưu lượng nội bộ:
  web frontend → orders-api Service → A/B/C/D

Lưu lượng ra ngoài:
  A/B/C/D → DNS orders-db.internal.example → DB private IP:5432
~~~

Trong lúc update node zone-b, hai Pod mới chạy trên node khác nhưng request tới DB timeout; hai Pod ở zone-a vẫn hoạt động.

### 13.2. Những giả thuyết hợp lý

1. DB private DNS trả IP khác hoặc resolver ở Pod zone-b có vấn đề.
2. Zone-b node subnet không có route/peering/private link đúng tới database.
3. Security group/firewall của database chỉ allowlist một tập Pod/Node subnet nhất định.
4. CNI policy hoặc namespace NetworkPolicy chặn egress với Pod/labels mới.
5. Egress NAT/proxy của zone-b không được đối tác/DB chấp nhận.
6. TLS CA/trust, hostname/SNI hoặc database authentication thay đổi ở phiên bản Pod mới.

**Không kết luận "Service orders-api lỗi"** chỉ vì request business thất bại. Service inbound có thể hoạt động, trong khi kết nối **egress từ backend tới database** bị chặn.

### 13.3. Quy trình điều tra

1. Xem `kubectl get pods -o wide` và ánh xạ lỗi theo Pod/Node/zone.
2. Xem DNS resolution tới `orders-db.internal.example` từ **một Pod lỗi và một Pod tốt**, không in credential.
3. Kiểm tra TCP connectivity tới DB private IP:5432 bằng công cụ chẩn đoán được tổ chức cấp phép.
4. Xem route/SG/NACL/VPC flow log theo subnet và **source IP thực** do egress path sử dụng.
5. So sánh NetworkPolicy/ServiceAccount/security context/Pod labels giữa revision tốt và revision lỗi.
6. Nếu TCP thành công, kiểm tra TLS handshake và auth status qua redacted logs.
7. Chỉ sau khi tìm đúng lớp lỗi mới sửa route, policy, cấu hình DB client hoặc credential theo change process.

### 13.4. Kết luận của tình huống

Giả sử bằng chứng cho thấy subnet của node zone-b không nằm trong allowlist mạng của DB. Biện pháp đúng là cập nhật **network allowlist/route ở nguồn quản lý hạ tầng** theo quyền phê duyệt, xác minh các zone đều kết nối được, rồi theo dõi lỗi TCP và nghiệp vụ.

Không cần biến `orders-api` thành NodePort/LoadBalancer, không nên hard-code Pod IP và không cần tắt TLS. Đây là ví dụ cho thấy phân biệt **giao tiếp giữa Pod** và **egress tới hệ thống ngoài** giúp chọn đúng lớp sửa sự cố.

## 14. Những ngộ nhận thường gặp

**"Hai Pod cùng node dùng được `localhost` để giao tiếp."** Sai. Chỉ các container **trong cùng Pod** thường chung network namespace/localhost.

**"Mọi Pod của Kubernetes phải có Pod IP thuộc một dải nhất định."** Sai. Dải Pod CIDR/IPAM phụ thuộc CNI và cấu hình cluster.

**"Kubernetes bắt buộc dùng VXLAN."** Sai. Có các triển khai overlay, native routing, VPC-native và datapath khác.

**"Overlay = encrypted."** Sai. Tunnel encapsulation không mặc nhiên mã hóa payload.

**"Pod-to-Pod luôn qua Service."** Sai. Pod có thể gọi trực tiếp Pod IP; Service giúp giữ điểm truy cập ổn định/điều phối backend.

**"ClusterIP là IP của một Pod."** Sai. ClusterIP là VIP logic của Service.

**"Service ClusterIP đã tồn tại thì chắc chắn có backend Ready."** Sai. Selector/EndpointSlice/readiness có thể khiến Service không có endpoint phù hợp.

**"DNS OK thì networking OK."** Sai. TCP, TLS, NetworkPolicy, route và application vẫn có thể lỗi.

**"Gọi HTTPS từ Pod ra Internet luôn dùng Node public IP."** Sai. Địa chỉ nguồn server thấy có thể là IP của NAT/egress gateway/proxy.

**"Có Service LoadBalancer mới có egress."** Sai. LoadBalancer thường phục vụ đường **ingress** vào workload, không phải điều kiện mặc định để Pod chủ động gọi external API.

**"NetworkPolicy object tồn tại thì CNI chắc chắn đã chặn traffic."** Sai. CNI phải hỗ trợ enforcement; các allow policies cộng dồn.

**"Một ingress allow policy ở server là đủ để request từ client thành công."** Chưa đủ nếu client có egress policy đang chặn.

**"Cùng Pod IP nhưng ứng dụng luôn listen cổng khai báo containerPort."** Sai. `containerPort` không tự tạo listener.

**"HTTP 401 từ database/API bên ngoài chứng minh CNI lỗi."** Sai. Thường cần xem ứng dụng/auth; request đã đi tới một tầng HTTP nhận và trả 401.

**"Một request thành công tới Service chứng minh mọi backend đều ổn."** Sai. Request có thể liên tục trúng một Pod khỏe trong khi endpoint khác lỗi.

**"Có NetworkPolicy là không cần TLS hoặc Secret."** Sai. Chính sách mạng, mã hóa truyền thông và authentication là các lớp độc lập.

## 15. Bài tập tự kiểm tra

### Bài tập 1 — Localhost thuộc phạm vi nào?

Pod `orders-0` có container `api` và `sidecar`. Pod `cache-0` chạy cùng node, có Pod IP khác. `api` có thể gọi `sidecar` qua `127.0.0.1` không? Có gọi được `cache-0` qua localhost không?

**Gợi ý đáp án:** Container cùng Pod chia sẻ network namespace nên có thể gọi nhau qua localhost nếu listener/port phù hợp. Pod `cache-0` có network namespace khác nên phải dùng Pod IP, Service hoặc cơ chế kết nối khác.

### Bài tập 2 — Cùng node khác Pod

Pod A và Pod B cùng Node X. A gọi IP của B ở cổng 8080 nhưng bị `connection refused`. Những điều đầu tiên cần kiểm tra?

**Gợi ý đáp án:** Process B có listen đúng port/interface không; có bind `127.0.0.1` thay vì `0.0.0.0` không; policy/firewall có ảnh hưởng không; Pod B đã Ready chưa. Không vội kiểm tra underlay cross-node.

### Bài tập 3 — Cross-node khi overlay

Pod A ở Node A, Pod B ở Node B; CNI dùng tunnel. Hạ tầng chặn traffic tunnel giữa Node A và B. DNS Service vẫn phân giải. Điều gì có thể xảy ra?

**Gợi ý đáp án:** DNS có thể hoạt động nhưng kết nối tới endpoint trên node B timeout/drop; server cùng node vẫn có thể hoạt động. Cần kiểm tra CNI route/tunnel và firewall underlay theo quyền.

### Bài tập 4 — Native routing cần gì?

Nếu CNI không dùng overlay tunnel, làm thế nào Node A đưa packet đến Pod CIDR trên Node B?

**Gợi ý đáp án:** Underlay/router/VPC/BGP hoặc cơ chế phân phối route phải biết đường tới Pod subnet/IP; ACL và route chiều về phải đúng. Không tự động hoạt động chỉ vì có Pod IP.

### Bài tập 5 — Service VIP và endpoint

Service `catalog` có ClusterIP `10.96.10.50`, hai Pod IP `10.244.1.10` và `10.244.2.20`. Client gọi `catalog:8080` thì kết nối đến địa chỉ logic nào và ai chuyển tới Pod?

**Gợi ý đáp án:** DNS Service thông thường trỏ ClusterIP; dataplane Service (kube-proxy hoặc cơ chế thay thế như eBPF) chuyển tiếp tới endpoint phù hợp.

### Bài tập 6 — Service không có endpoint

Service selector `app=orders`, trong khi Pod labels là `app=orders-v2`. DNS Service vẫn có thể trả ClusterIP. Vì sao request vẫn thất bại?

**Gợi ý đáp án:** Không có endpoint được chọn do selector không khớp; xem `get endpointslices`, Pod labels và readiness. DNS record không bảo đảm backend hoạt động.

### Bài tập 7 — Service từ namespace khác

Client ở namespace `frontend` muốn gọi Service `catalog` ở namespace `demo`. Nên dùng hostname nào?

**Gợi ý đáp án:** `catalog.demo.svc` hoặc FQDN với cluster domain đúng, ví dụ `catalog.demo.svc.cluster.local` trong cluster mặc định. `catalog` ngắn có thể tìm trong namespace `frontend` thay vì `demo`.

### Bài tập 8 — Pod thay IP sau rollout

Client hard-code Pod IP của `catalog`. Sau Deployment rollout, Pod mới có IP khác, còn Service `catalog` vẫn tồn tại. Nên sửa thiết kế như thế nào?

**Gợi ý đáp án:** Dùng Service DNS làm điểm truy cập logic; theo dõi EndpointSlice/readiness. Pod IP không ổn định qua lifecycle Pod.

### Bài tập 9 — Bên ngoài thấy nguồn nào?

Pod IP `10.244.1.10` gọi API public qua NAT gateway. Đối tác yêu cầu allowlist. Họ có chắc phải allowlist `10.244.1.10` không?

**Gợi ý đáp án:** Không. Bên ngoài thường thấy địa chỉ egress/NAT/proxy thực, có thể là public IP gateway; xác minh egress path và IP ổn định với network/platform team.

### Bài tập 10 — DNS được nhưng TCP timeout

`nslookup api.partner.example` trả IP, nhưng HTTPS timeout trước TLS. Hãy nêu các lớp cần kiểm tra.

**Gợi ý đáp án:** Route, NetworkPolicy egress, node/CNI datapath, firewall/SG/NACL, NAT/egress gateway, proxy và remote endpoint. Đừng kết luận DNS hỏng.

### Bài tập 11 — TLS lỗi nhưng ping được

Pod ping được IP đối tác và TCP connect tới 443, nhưng TLS hostname verification thất bại. Có nên tắt kiểm tra certificate?

**Gợi ý đáp án:** Không. Kiểm tra hostname/SNI, CA trust, certificate chain, proxy và đồng hồ; ping/TCP chỉ chứng minh một phần network, không chứng minh TLS identity đúng.

### Bài tập 12 — Ingress policy và egress policy

Server Pod B có NetworkPolicy cho phép A vào 8080. Nhưng A có egress isolation chỉ cho port 443. Kết nối A → B:8080 có chắc thành công không?

**Gợi ý đáp án:** Không. Egress của A còn chặn TCP 8080; cả các chiều policy liên quan phải cho phép, cùng route và listener.

### Bài tập 13 — Mặc định NetworkPolicy

Bạn tạo `kind: NetworkPolicy` hợp lệ trong cluster nhưng sau thử nghiệm, traffic vẫn vào Pod như cũ. Có thể vì sao?

**Gợi ý đáp án:** CNI không hỗ trợ enforcement hoặc policy selector/namespace không chọn Pod như tưởng, policyTypes không đúng, một allow policy khác còn cho phép. Cần kiểm tra plugin và rule thực tế.

### Bài tập 14 — Egress DNS bị chặn

Một Pod có policy chỉ cho TCP 443 đến IP public nhưng không cho phép DNS. Pod có thể dùng hostname public thành công không?

**Gợi ý đáp án:** Chưa chắc; DNS resolution có thể thất bại. Cần cho phép đúng resolver/port UDP/TCP DNS hoặc cơ chế resolver được cluster sử dụng, và vẫn kiểm soát destination egress.

### Bài tập 15 — Traffic lớn lỗi

Pod-to-Pod khác node trả response nhỏ tốt nhưng response lớn thường hang; cùng node không lỗi. Giả thuyết nào đáng điều tra?

**Gợi ý đáp án:** MTU/PMTUD, encapsulation overhead, ICMP bị chặn, cross-node tunnel/route, retransmits; không chỉ Service selector hoặc password.

### Bài tập 16 — Không có multi-node trong lab

Bạn chạy ba replica `net-echo` nhưng tất cả nằm trên cùng một worker. Có thể nói đã kiểm thử cross-node không?

**Gợi ý đáp án:** Không. Có thể chứng minh same-node, Service DNS và direct Pod IP; cần môi trường nhiều node có Pod được schedule khác node mới xác minh cross-node, không ép thay node hệ thống.

### Bài tập 17 — Node mới egress bị deny

Hai Pod cũ trên zone-a gọi managed database thành công; hai Pod mới trên zone-b không kết nối được. Service inbound vẫn trả request. Điều tra đầu tiên?

**Gợi ý đáp án:** Đối chiếu Node/zone, DNS và TCP tới DB từ cả hai nhóm; xem route/subnet, security group/ACL, NetworkPolicy, NAT/egress IP và phiên bản Pod trước khi đụng Service inbound.

### Bài tập 18 — Lựa chọn kiểu Service

Một ứng dụng phân tán cần tự kết nối tới từng member theo ordinal, không muốn load balancing VIP. Có thể cân nhắc Service nào và cần lưu ý gì?

**Gợi ý đáp án:** Headless Service với DNS từng Pod/endpoint, thường kết hợp StatefulSet. Client phải xử lý discovery, readiness, DNS caching; headless không tự bầu leader hay đảm bảo replication.

### Bài tập 19 — HTTP status cho biết gì?

Client nhận HTTP 403 từ API đối tác. Bạn có thể khẳng định underlay route hoàn toàn khỏe và app được cấp quyền không?

**Gợi ý đáp án:** HTTP 403 cho thấy đã tới một HTTP endpoint/gateway có trả response, nhưng chưa chứng minh toàn bộ backend cuối hoặc quyền hợp lệ. Điều tra auth/authorization và proxy/gateway response, không in token.

### Bài tập 20 — Egress gateway và HA

Cluster có ba zone nhưng toàn bộ Pod ra Internet qua một egress gateway duy nhất. Rủi ro nào tồn tại?

**Gợi ý đáp án:** Gateway/zone phụ thuộc có thể thành single point of failure, giới hạn throughput/connection/NAT ports; cần thiết kế HA, địa chỉ allowlist đầy đủ khi failover và quan sát egress theo zone.

## 16. Checklist vận hành và tổng kết

### 16.1. Trước khi triển khai ứng dụng

- [ ] Đã phân biệt **Pod IP, ClusterIP, Node IP, external endpoint và public egress IP**.
- [ ] Service selector khớp Pod template labels, `port/targetPort` đúng với process listener.
- [ ] App listen interface phù hợp nếu nhận kết nối từ Pod khác.
- [ ] CoreDNS/search domain/namespace dùng đúng với hostname.
- [ ] Các node có route/underlay/CNI thích hợp để Pod-to-Pod khác node.
- [ ] NetworkPolicy ingress/egress đã được kiểm thử với CNI có enforcement.
- [ ] Nếu cần external dependency, có DNS/private route/NAT/proxy/firewall và TLS/credential hợp lệ.
- [ ] Đã tính MTU/overlay khi có traffic lớn, không giả định tất cả cluster dùng cùng datapath.
- [ ] Đã có probes, requests/limits và topology/replica placement phù hợp HA.
- [ ] Secrets và ServiceAccount được bảo vệ; không log raw credentials.

### 16.2. Khi xảy ra sự cố

- [ ] Xác minh context, namespace, nguồn, đích, protocol, port, thời điểm và Pod UID.
- [ ] Xác định Pod đã schedule chưa, container/Pod có Ready không.
- [ ] Nếu dùng Service, xem ClusterIP, selector và EndpointSlice/backend readiness.
- [ ] Thử từ **đúng client Pod**, so sánh direct Pod IP với Service DNS nếu phù hợp.
- [ ] Phân biệt **same-node** và **cross-node** bằng cột NODE thực tế.
- [ ] Kiểm tra DNS → TCP/UDP → TLS → HTTP theo thứ tự, không đánh đồng các lớp.
- [ ] Kiểm tra NetworkPolicy ở cả ingress và egress cùng các global/CNI-specific controls.
- [ ] Với external, kiểm tra route, NAT/egress gateway, firewall/SG/NACL, proxy và IP nguồn thực.
- [ ] Nếu chỉ response lớn lỗi, xem MTU/PMTUD và retransmits.
- [ ] Không sửa CNI/iptables/routing/Cluster DNS production khi chưa có runbook và quyền.
- [ ] Ghi nhận kết quả theo từng node/zone, không dựa vào một request duy nhất.
- [ ] Xác nhận ứng dụng trở lại đúng SLO, không chỉ `nslookup` hoặc `ping` thành công.

### 16.3. Bảng ghi nhớ cuối cùng

| Đường đi | Thành phần chính | Điều cần xác minh |
| --- | --- | --- |
| **Cùng Pod** | Network namespace chung, `localhost` | Process listen và không xung đột port |
| **Hai Pod cùng node** | Pod IP, veth/bridge/routing/eBPF theo CNI | Listener, CNI/node datapath, NetworkPolicy |
| **Hai Pod khác node** | CNI + underlay, overlay hoặc direct routing | Route/tunnel/MTU/firewall hai chiều, node health |
| **Gọi Service** | DNS, ClusterIP hoặc headless, EndpointSlice/dataplane | Selector, readiness, port, DNS/policy |
| **Pod đi ra ngoài** | DNS, route, SNAT/egress gateway/proxy, TLS | Egress policy, external firewall, public source IP, identity |
| **Client bên ngoài đi vào** | LoadBalancer/NodePort/Gateway/Ingress theo thiết kế | Public/private exposure, route, firewall, TLS và backend |

**Kết luận:** Kubernetes đưa ra một mô hình kết nối thống nhất cho các Pod, nhưng đường đi vật lý phụ thuộc CNI và hạ tầng mạng. **Cùng Pod** có thể dùng `localhost`; **hai Pod cùng node** giao tiếp qua Pod IP và node datapath; **hai Pod khác node** cần đường định tuyến/overlay qua underlay; **Service** giúp client không phụ thuộc Pod IP; và **egress tới dịch vụ bên ngoài** còn chịu DNS, NAT/proxy/gateway, firewall, NetworkPolicy, TLS và authorization.

Khi triển khai hoặc xử lý sự cố, hãy kiểm tra **trạng thái mong muốn của Service/Pod**, **địa chỉ/endpoint thực**, **nơi Pod đang chạy**, rồi tách rõ các lớp **DNS → routing → TCP/UDP → TLS → ứng dụng**. Cách quan sát này giúp giữ workload Kubernetes ổn định khi scheduling, rollout, node autoscaling và failover thay đổi Pod IP hoặc vị trí node, đồng thời duy trì kiểm soát networking, storage, RBAC và vận hành an toàn trên cluster.

