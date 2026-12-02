# Luồng kết nối giữa các workload trên cùng nút và khác nút

Trong module `DEVOPS_ORCHESTRATION_FUNDAMENTALS`, hiểu luồng mạng giữa các workload giúp người vận hành giải thích cách Pod giao tiếp trong cluster, xác định vị trí phát sinh lỗi và phân biệt trách nhiệm của Kubernetes với trách nhiệm của plugin mạng. Một Pod có địa chỉ IP riêng; các container trong cùng Pod chia sẻ network namespace. Khi hai Pod nằm trên cùng node, gói tin thường đi qua data plane mạng cục bộ của node. Khi hai Pod nằm trên hai node khác nhau, gói tin còn phải đi qua mạng giữa các node, có thể dùng định tuyến trực tiếp hoặc đường hầm overlay.

Kubernetes định nghĩa mô hình mạng ở mức hành vi: Pod có thể giao tiếp với Pod khác bằng địa chỉ Pod IP theo chính sách mạng của cluster; container trong cùng Pod dùng chung network namespace; Service cung cấp điểm truy cập ổn định tới nhóm backend. CNI plugin và data plane cụ thể quyết định cách tạo interface, cấp IP, định tuyến, encapsulation và thực thi NetworkPolicy.

## 1. Những địa chỉ và thành phần tham gia kết nối

Trước khi theo dõi một gói tin, cần phân biệt các lớp địa chỉ và đối tượng:

- **Container:** tiến trình ứng dụng chạy trong môi trường cô lập. Container trong cùng Pod dùng chung network namespace, nên có chung địa chỉ IP, interface, route table và port space.
- **Pod:** đơn vị mạng cơ bản của Kubernetes. Mỗi Pod thường có một Pod IP và có thể giao tiếp trực tiếp với Pod khác bằng địa chỉ này.
- **Node:** máy ảo hoặc máy vật lý chạy kubelet và container runtime. Node có địa chỉ trên mạng hạ tầng và kết nối với các node khác.
- **CNI plugin:** cấu hình mạng cho Pod sandbox, thường tạo interface, gán địa chỉ và route; plugin/agent của giải pháp mạng có thể thiết lập thêm bridge, tunnel, route hoặc policy.
- **Service:** địa chỉ và tên ổn định đại diện cho một nhóm Pod backend. Service không phải một Pod và ClusterIP thường là địa chỉ ảo được data plane xử lý.
- **DNS:** phân giải tên Service hoặc tên Pod theo cấu hình cluster. DNS tìm địa chỉ; việc chuyển tiếp gói tin tới địa chỉ đó do data plane thực hiện.

Một Pod thường có interface `eth0` bên trong network namespace. Interface này được nối với phía host thông qua một cặp veth hoặc cơ chế tương đương do CNI triển khai. Node cũng có interface vật lý hoặc interface ảo nối với mạng hạ tầng. Tên interface và cách nối thực tế tùy CNI; không nên giả định mọi cluster đều dùng Linux bridge hay `cni0`.

```mermaid
flowchart TB
    subgraph NODE[Node A]
        subgraph P1[Network namespace Pod A]
            A[Container A]
            AETH[eth0 / Pod IP A]
            A --> AETH
        end
        subgraph P2[Network namespace Pod B]
            B[Container B]
            BETH[eth0 / Pod IP B]
            B --> BETH
        end
        VA[veth hoặc endpoint tương đương A]
        VB[veth hoặc endpoint tương đương B]
        DP[Data plane CNI: bridge, route hoặc eBPF]
        HOST[Node network stack]
        AETH --- VA
        BETH --- VB
        VA --- DP
        VB --- DP
        DP --- HOST
    end
```

Sơ đồ minh họa ý tưởng Pod có network namespace riêng và được nối vào data plane của node. Một số CNI dùng Linux bridge; một số dùng routing trực tiếp, Open vSwitch hoặc eBPF. Dù cách triển khai khác nhau, mục tiêu vẫn là đưa gói tin từ Pod nguồn tới Pod đích theo địa chỉ và chính sách mạng.

## 2. Kết nối giữa hai container trong cùng Pod

Các container trong cùng Pod chia sẻ network namespace. Chúng dùng chung Pod IP và có thể gọi nhau qua `localhost` nếu ứng dụng lắng nghe trên port phù hợp. Vì cùng chia sẻ port space, hai tiến trình không thể cùng bind một địa chỉ IP và port giống nhau nếu không có cấu hình socket đặc biệt.

Ví dụ Pod có container API lắng nghe cổng 8080 và sidecar proxy lắng nghe cổng 15000. Sidecar có thể gọi API qua `http://127.0.0.1:8080`; không cần đi qua Service hay định tuyến giữa hai Pod. Đây là giao tiếp nội bộ một Pod, không phải luồng Pod-to-Pod.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: api-with-proxy
spec:
  containers:
    - name: api
      image: ghcr.io/example/api:1.0.0
      ports:
        - name: http
          containerPort: 8080
    - name: proxy
      image: ghcr.io/example/proxy:1.0.0
      ports:
        - name: admin
          containerPort: 15000
```

Hai container có thể dùng chung volume được khai báo trong Pod, ngoài network namespace. Tuy nhiên, chúng vẫn là các container riêng với filesystem và vòng đời container riêng. Chia sẻ network namespace không có nghĩa hai container chia sẻ cùng filesystem hoặc cùng một tiến trình.

## 3. Luồng gói tin giữa hai Pod trên cùng node

Giả sử Pod A và Pod B được lập lịch trên Node A. Pod A gửi TCP packet tới Pod IP của B. Ở mức khái niệm, luồng đi qua các bước sau:

1. Ứng dụng trong Pod A tạo socket và gửi dữ liệu tới địa chỉ Pod IP B.
2. Kernel trong network namespace của Pod A tra route table và gửi packet qua interface `eth0`.
3. Packet đi qua đầu host của cặp veth hoặc endpoint mạng tương đương.
4. Data plane CNI trên Node A tra địa chỉ đích và quyết định chuyển packet tới interface của Pod B.
5. Packet đi vào network namespace của Pod B qua `eth0`; kernel Pod B chuyển dữ liệu tới socket đang lắng nghe.

```mermaid
sequenceDiagram
    participant A as Process trong Pod A
    participant NA as Network namespace A
    participant DP as Data plane Node A
    participant NB as Network namespace B
    participant B as Process trong Pod B
    A->>NA: send() tới Pod IP B
    NA->>DP: Packet qua eth0 và host endpoint
    DP->>DP: Tra route / bridge / eBPF policy
    DP->>NB: Chuyển packet tới endpoint Pod B
    NB->>B: Giao dữ liệu tới socket
    B-->>A: Phản hồi theo đường ngược lại
```

Trong cùng node, packet thường không cần rời node qua card mạng vật lý. Tùy CNI, packet có thể được bridge ở Layer 2, route ở Layer 3 hoặc xử lý bằng eBPF. Một số giải pháp áp dụng policy, conntrack, NAT hoặc service translation trong cùng data plane. Vì vậy, khi điều tra, cần biết CNI đang dùng thay vì mặc định tìm interface `cni0`.

Nếu Pod A gọi Pod B bằng Pod IP mà không kết nối được, hãy kiểm tra Pod B có Ready và ứng dụng có lắng nghe đúng port không; sau đó kiểm tra route, NetworkPolicy, firewall cục bộ, endpoint veth/bridge hoặc trạng thái agent CNI trên node. Nếu kết nối TCP thành công nhưng ứng dụng trả lỗi, nguyên nhân có thể nằm ở giao thức hoặc ứng dụng chứ không phải định tuyến.

## 4. Luồng gói tin giữa hai Pod ở hai node khác nhau

Giả sử Pod A ở Node A và Pod B ở Node B. Pod A vẫn gửi tới Pod IP B. Gói tin rời network namespace Pod A, đi qua data plane Node A, qua mạng hạ tầng giữa hai node, rồi được Node B chuyển tới network namespace Pod B.

Điểm khác biệt lớn nhất là giữa hai node phải có cơ chế định tuyến tới Pod CIDR của node đích. CNI có thể triển khai một trong hai mô hình phổ biến:

- **Định tuyến trực tiếp (native routing):** mạng hạ tầng biết route tới Pod CIDR hoặc địa chỉ Pod thông qua route được cấu hình, BGP hoặc cơ chế tương đương. Packet có thể giữ nguyên IP nguồn/đích Pod khi đi qua mạng node.
- **Overlay/encapsulation:** CNI bọc packet Pod bên trong packet ngoài có địa chỉ node nguồn và node đích. Mạng hạ tầng chỉ cần chuyển packet ngoài tới node đích; Node B gỡ encapsulation rồi chuyển packet bên trong tới Pod B. Các giao thức thường gặp gồm VXLAN, Geneve hoặc IP-in-IP, tùy giải pháp.

```mermaid
flowchart LR
    subgraph NA[Node A]
        PA[Pod A<br/>Pod IP A]
        DPA[Data plane CNI A]
        PA --> DPA
    end
    NET[Mạng giữa các node]
    subgraph NB[Node B]
        DPB[Data plane CNI B]
        PB[Pod B<br/>Pod IP B]
        DPB --> PB
    end
    DPA -->|Native route hoặc tunnel| NET
    NET --> DPB
```

Với overlay, packet bên trong có thể mang nguồn Pod A và đích Pod B; packet bên ngoài mang nguồn Node A và đích Node B. Node B nhận packet ngoài, giải mã hoặc gỡ encapsulation, sau đó định tuyến packet bên trong tới Pod B. Với native routing, mạng hạ tầng chuyển packet tới node đích theo route tới Pod CIDR mà không cần tunnel.

Việc dùng overlay có thể tăng overhead header và giảm MTU hữu dụng cho packet bên trong. Nếu MTU không được cấu hình phù hợp, một số kết nối có thể gặp hiện tượng truyền dữ liệu nhỏ thành công nhưng truyền dữ liệu lớn bị treo hoặc timeout. Với native routing, cần bảo đảm router và mạng hạ tầng có route tới Pod CIDR, đồng thời không chặn dải địa chỉ Pod.

## 5. Vai trò của CNI và IPAM

CNI (Container Network Interface) là giao diện và hệ sinh thái plugin để cấu hình kết nối mạng cho container. Khi kubelet yêu cầu tạo Pod sandbox, runtime phối hợp với CNI theo cấu hình node để cấp kết nối mạng cho Pod. Plugin có thể tạo interface, gán IP, cài route và cấu hình các thành phần mạng cần thiết.

IPAM (IP Address Management) quản lý việc cấp phát địa chỉ IP. Mỗi Pod cần một địa chỉ không xung đột trong phạm vi cluster hoặc phạm vi mạng được thiết kế. Dải Pod CIDR phải được lập kế hoạch để không trùng với dải node, Service CIDR, mạng doanh nghiệp hoặc mạng bên ngoài có thể kết nối tới cluster.

Trong nhiều cluster, mỗi node được cấp một phần Pod CIDR. CNI/IPAM phân bổ địa chỉ trong phần dải đó cho Pod trên node. Một số giải pháp dùng IPAM tập trung hoặc mô hình cấp phát khác. Không nên giả định mọi cluster đều cấp một subnet /24 cho mỗi node; kích thước và cách chia dải phụ thuộc cấu hình và số Pod tối đa.

Nếu CNI không thể cấp IP, Pod có thể ở trạng thái sandbox/network setup lỗi dù scheduler đã gán node. Events và log kubelet/runtime thường cho biết lỗi `FailedCreatePodSandBox` hoặc lỗi plugin. Khi đó cần kiểm tra cấu hình CNI, IPAM, dải địa chỉ còn trống, quyền truy cập API của plugin và trạng thái agent trên node.

## 6. Service: truy cập nhóm Pod qua một địa chỉ ổn định

Pod IP có thể thay đổi khi Pod được tạo lại. Nếu client lưu cố định IP của một Pod, kết nối có thể hỏng sau rollout hoặc tự phục hồi. Service cung cấp một tên và địa chỉ ổn định để client truy cập nhóm backend phù hợp với selector.

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
spec:
  type: ClusterIP
  selector:
    app: catalog-api
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

Service trên nhận kết nối tại cổng 80 và chuyển tới cổng 8080 của các Pod có nhãn `app: catalog-api`. Kubernetes duy trì EndpointSlice để biểu diễn các backend. EndpointSlice chứa địa chỉ endpoint và thông tin điều kiện như ready, serving và terminating.

Service `ClusterIP` thường được thực thi bằng data plane như kube-proxy ở chế độ iptables/IPVS hoặc một giải pháp CNI/eBPF tương đương. ClusterIP không nhất thiết là một địa chỉ được gán cho interface vật lý; nó là virtual IP được các node xử lý để chọn backend. Việc chọn backend có thể dùng conntrack để giữ tính nhất quán cho luồng kết nối.

Khi client gọi `catalog-api` bằng DNS, DNS phân giải tên Service thành ClusterIP. Sau đó packet tới ClusterIP được data plane chuyển tới một endpoint Pod. Nếu Service không có endpoint phù hợp, nguyên nhân thường nằm ở selector, nhãn Pod, readiness hoặc trạng thái EndpointSlice.

## 7. Luồng kết nối qua Service trên cùng node và khác node

Khi client gọi Service thay vì Pod IP, luồng có thêm bước chọn backend:

1. Ứng dụng phân giải tên Service qua DNS nếu dùng tên.
2. Client gửi packet tới ClusterIP và port của Service.
3. Data plane trên node xử lý virtual IP, tra Service/EndpointSlice đã được đồng bộ và chọn backend.
4. Packet được chuyển tới Pod backend. Backend có thể nằm cùng node hoặc node khác.
5. Nếu backend ở node khác, packet tiếp tục đi qua mạng liên node bằng native routing hoặc overlay.

```mermaid
flowchart TD
    C[Client Pod] --> DNS[DNS phân giải Service]
    DNS --> VIP[ClusterIP:ServicePort]
    VIP --> DP[Service data plane trên node nguồn]
    DP --> PICK{Backend nằm ở đâu?}
    PICK -->|Cùng node| LOCAL[Chuyển tới Pod backend cục bộ]
    PICK -->|Node khác| ROUTE[Native route hoặc overlay qua mạng node]
    ROUTE --> REMOTE[Pod backend trên node đích]
    LOCAL --> APP[Ứng dụng backend]
    REMOTE --> APP
```

Nếu kube-proxy hoặc CNI dùng eBPF, chi tiết packet processing khác nhau; tuy nhiên, mục tiêu là ánh xạ Service virtual IP/port sang endpoint backend. `targetPort` xác định cổng container đích; nó không buộc ứng dụng phải bind trên cổng Service `port`.

## 8. DNS và khám phá workload

CoreDNS thường cung cấp DNS service discovery trong Kubernetes. Client trong cùng namespace có thể gọi Service bằng tên ngắn như `catalog-api`; client ở namespace khác thường dùng `catalog-api.<namespace>` hoặc tên đầy đủ `catalog-api.<namespace>.svc.<cluster-domain>`.

Với Service thông thường có ClusterIP, DNS trả về ClusterIP của Service. Data plane tiếp tục chọn Pod backend. Với headless Service (`clusterIP: None`), DNS có thể trả về địa chỉ của các Pod endpoint thay vì một ClusterIP; client hoặc thư viện phía ứng dụng có thể chọn endpoint trực tiếp.

Ví dụ headless Service thường dùng cùng StatefulSet khi client cần khám phá từng Pod:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: database-peers
spec:
  clusterIP: None
  selector:
    app: database
  ports:
    - name: client
      port: 5432
      targetPort: 5432
```

DNS chỉ giải quyết tên thành địa chỉ. DNS thành công không chứng minh backend đang sẵn sàng hoặc NetworkPolicy cho phép kết nối. Nếu client phân giải được ClusterIP nhưng kết nối timeout, cần tiếp tục kiểm tra Service, EndpointSlice, data plane và mạng tới Pod.

## 9. NetworkPolicy kiểm soát ai được kết nối

NetworkPolicy cho phép khai báo chính sách ingress và egress ở mức Pod. Policy chọn Pod bằng `podSelector` và quy định loại traffic được phép theo namespace, Pod selector hoặc CIDR. NetworkPolicy chỉ có hiệu lực khi CNI plugin hỗ trợ thực thi policy; tạo tài nguyên NetworkPolicy trong cluster mà plugin không hỗ trợ không tự động chặn traffic.

Ví dụ chỉ cho phép Pod có nhãn `role: frontend` trong namespace được truy cập cổng TCP 8080 của backend:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-to-api
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: catalog-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: frontend
      ports:
        - protocol: TCP
          port: 8080
```

Trong ví dụ, `podSelector` bên trong `from` chọn Pod nguồn trong cùng namespace `shop`, vì không khai báo `namespaceSelector`. Nếu muốn cho phép Pod từ namespace khác, cần kết hợp `namespaceSelector` với `podSelector`. Khi một Pod được chọn bởi policy ingress, traffic vào Pod bị giới hạn theo các rule cho phép; cần xem tất cả policy áp dụng vì nhiều policy có thể cộng dồn quyền cho phép.

NetworkPolicy là lớp kiểm soát kết nối Pod, không thay thế firewall node, security group cloud, TLS hoặc xác thực ở tầng ứng dụng. Với kết nối liên node, cả policy lẫn đường mạng hạ tầng đều phải cho phép packet đi qua.

## 10. MTU, encapsulation và lỗi chỉ xảy ra với packet lớn

MTU là kích thước tối đa của packet ở một liên kết mà không cần phân mảnh ở tầng IP. Khi CNI dùng VXLAN, Geneve hoặc IP-in-IP, encapsulation thêm header bên ngoài, làm giảm kích thước payload còn có thể truyền an toàn trong MTU của mạng vật lý.

Nếu Pod interface được cấu hình MTU quá lớn so với đường đi, packet nhỏ có thể đi qua nhưng packet lớn bị drop hoặc phân mảnh không như mong đợi. TCP có thể biểu hiện thành kết nối bắt tay thành công nhưng truyền file lớn bị treo; một số ứng dụng thấy timeout không ổn định giữa node.

Khi nghi ngờ MTU:

- So sánh MTU trên Pod interface, node interface và tunnel interface.
- Xác định CNI đang dùng encapsulation hay native routing.
- Dùng `ping` với kích thước payload phù hợp và cờ không phân mảnh nếu môi trường cho phép.
- Kiểm tra firewall có chặn ICMP cần thiết cho Path MTU Discovery không.
- Đối chiếu packet capture ở node nguồn và node đích để biết packet bị mất ở đâu.

Không nên tùy tiện tăng MTU trên Pod interface. MTU phải tương thích với toàn bộ đường đi và overhead của tunnel.

## 11. Chẩn đoán kết nối theo từng lớp

Khi Pod A không kết nối được Pod B, hãy xác định lỗi ở DNS, Service, Pod network, node network hay ứng dụng. Các lệnh dưới đây là điểm bắt đầu; một số lệnh kiểm tra trong network namespace hoặc packet capture cần quyền quản trị node.

```bash
# Xác định Pod nằm trên node nào và IP nào
kubectl get pods -o wide -A

# Kiểm tra nhãn và trạng thái Pod đích
kubectl describe pod <pod-b> -n <namespace>

# Kiểm tra Service và selector
kubectl get service <service-name> -n <namespace> -o yaml

# Kiểm tra EndpointSlice của Service
kubectl get endpointslice -n <namespace> \
  -l kubernetes.io/service-name=<service-name> -o yaml

# Kiểm tra DNS từ một Pod có công cụ phù hợp
kubectl exec -n <namespace> <client-pod> -- \
  nslookup <service-name>.<namespace>.svc

# Kiểm tra kết nối TCP tới Service hoặc Pod IP
kubectl exec -n <namespace> <client-pod> -- \
  nc -vz <service-name> <port>

# Kiểm tra trạng thái node và sự kiện
kubectl get nodes -o wide
kubectl get events -A --sort-by=.lastTimestamp
```

Nếu image ứng dụng không có `nslookup`, `curl` hoặc `nc`, có thể dùng một Pod debug được phê duyệt trong namespace để kiểm tra. Không nên cài công cụ tùy tiện vào container sản xuất chỉ để chẩn đoán.

| Triệu chứng | Lớp cần kiểm tra trước | Nguyên nhân có thể |
|---|---|---|
| Không phân giải được tên Service | DNS/CoreDNS và cấu hình Pod resolver | CoreDNS không khỏe, sai tên/namespace, DNS policy hoặc NetworkPolicy chặn DNS. |
| DNS trả ClusterIP nhưng kết nối thất bại | Service và EndpointSlice | Selector không khớp, không có endpoint Ready, sai `port`/`targetPort`. |
| Pod cùng node liên lạc được, khác node thất bại | CNI và mạng liên node | Thiếu route Pod CIDR, tunnel/encapsulation lỗi, firewall hoặc security group chặn. |
| Chỉ một node không liên lạc được | Node và CNI agent | Agent lỗi, route/interface sai, conntrack đầy hoặc node firewall không đồng nhất. |
| Kết nối TCP thành công nhưng ứng dụng lỗi | Container và giao thức ứng dụng | Sai protocol, TLS, authentication, port listener hoặc dependency. |
| Packet nhỏ đi được, packet lớn timeout | MTU và Path MTU Discovery | MTU tunnel không phù hợp, ICMP bị chặn hoặc packet bị drop. |
| Kết nối bị từ chối ngay | Ứng dụng hoặc port mapping | Không có process listen, sai targetPort hoặc ứng dụng chỉ bind localhost. |

## 12. Dùng packet capture để lần theo gói tin

Khi cần xác định packet biến mất ở đâu, có thể capture tại Pod network namespace, host-side veth, node interface hoặc tunnel interface. Trên Linux, `tcpdump` thường dùng để xem SYN, SYN-ACK, RST, retransmission và ICMP.

Ví dụ lệnh minh họa trên node:

```bash
# Quan sát lưu lượng tới Pod IP đích trên node
sudo tcpdump -ni any host <pod-b-ip>

# Quan sát traffic trên interface mạng vật lý của node
sudo tcpdump -ni <node-interface> host <node-b-ip>

# Lọc kết nối TCP tới port ứng dụng
sudo tcpdump -ni any 'host <pod-b-ip> and tcp port 8080'
```

Tên interface và vị trí packet xuất hiện phụ thuộc CNI, offload, bridge, tunnel và eBPF. Một số packet có thể được xử lý trong kernel và không xuất hiện như mong đợi trên interface mà người vận hành đang capture. Cần capture ở cả node nguồn và node đích để xác định packet đã rời nguồn chưa, có tới đích không và phản hồi có quay lại không.

Khi kiểm tra kết nối TCP, hãy phân biệt:

- Không thấy SYN rời Pod nguồn: kiểm tra ứng dụng, route trong Pod và policy egress.
- Thấy SYN ở node nguồn nhưng không thấy ở node đích: kiểm tra route, tunnel, firewall và mạng hạ tầng.
- Thấy SYN tới node đích nhưng không tới Pod: kiểm tra data plane CNI, policy ingress và endpoint Pod.
- SYN tới Pod nhưng nhận RST: thường không có listener ở địa chỉ/port đó hoặc ứng dụng chủ động từ chối.
- Bắt tay thành công nhưng dữ liệu không truyền ổn định: kiểm tra MTU, retransmission, conntrack và ứng dụng.

## 13. Các lỗi cấu hình phổ biến

**Service selector không khớp nhãn Pod.** Service tồn tại và DNS vẫn trả ClusterIP, nhưng EndpointSlice không có backend. So sánh `spec.selector` với `metadata.labels` của Pod.

**Ứng dụng chỉ bind vào `127.0.0.1`.** Process chỉ nhận kết nối loopback trong Pod; traffic từ Service hoặc Pod khác tới Pod IP không thể tới listener. Với dịch vụ cần nhận kết nối qua Pod IP, ứng dụng thường phải bind `0.0.0.0` hoặc địa chỉ interface thích hợp.

**Nhầm `port` với `targetPort`.** Client gọi Service port, còn Service chuyển tới targetPort của Pod. Nếu targetPort sai hoặc ứng dụng lắng nghe cổng khác, kết nối có thể bị từ chối hoặc timeout.

**Pod chưa Ready.** Pod có thể đã có IP nhưng chưa được đưa vào endpoint phục vụ thông thường vì readiness probe chưa thành công. Kiểm tra trạng thái container và probe.

**NetworkPolicy chặn traffic.** Một policy ingress hoặc egress có thể giới hạn luồng dù route và Service đúng. Kiểm tra tất cả policy áp dụng và xác nhận CNI có thực thi NetworkPolicy.

**Pod CIDR trùng với mạng bên ngoài.** Địa chỉ trùng làm route không rõ ràng hoặc packet đi sai đường. Cần thiết kế Pod CIDR, Service CIDR và dải mạng doanh nghiệp không chồng lấn.

**MTU không đồng nhất.** Đặc biệt khi overlay thêm header, MTU cấu hình quá lớn có thể khiến packet lớn bị drop trên đường liên node.

## 14. Tình huống thực tế: API và worker ở hai node

Giả sử `frontend` ở Node A gọi `catalog-api` qua ClusterIP. DNS phân giải `catalog-api` thành ClusterIP. Service data plane trên Node A chọn một endpoint Pod API trong EndpointSlice. Nếu Pod API nằm trên Node B, packet được CNI chuyển qua mạng liên node bằng native routing hoặc overlay. Node B nhận packet và đưa tới network namespace của Pod API. API trả lời theo đường ngược lại, có thể qua conntrack để giữ ánh xạ Service cho luồng kết nối.

Sau rollout, Pod API cũ bị xóa và Pod mới có địa chỉ khác. EndpointSlice được cập nhật khi trạng thái endpoint thay đổi; Service IP và tên DNS vẫn giữ ổn định. Client tiếp tục gọi Service mà không cần biết Pod mới nằm trên node nào. Nếu endpoint mới chưa Ready, Service không nên gửi traffic thông thường tới endpoint đó.

Nếu frontend gọi được API khi cả hai ở Node A nhưng thất bại sau khi API chuyển sang Node B, hãy so sánh đường đi cùng node và khác node. Kiểm tra route tới Pod CIDR Node B, tunnel hoặc BGP, firewall giữa node, MTU và trạng thái CNI agent ở cả hai node. Cách so sánh này giúp khoanh vùng lỗi ở mạng liên node thay vì sửa Service hoặc ứng dụng một cách không cần thiết.

## 15. Những điểm cần nắm vững

- Container trong cùng Pod chia sẻ network namespace, Pod IP và port space; chúng có thể giao tiếp qua `localhost`.
- Mỗi Pod có địa chỉ IP riêng; CNI/IPAM thiết lập interface, địa chỉ và route cho Pod.
- Hai Pod cùng node trao đổi qua data plane cục bộ như bridge, routing hoặc eBPF; chi tiết phụ thuộc CNI.
- Hai Pod khác node cần route tới Pod CIDR qua mạng hạ tầng, bằng native routing hoặc overlay encapsulation.
- Overlay thêm header và có thể làm giảm MTU hữu dụng; MTU sai thường gây lỗi với packet lớn.
- Service cung cấp địa chỉ ổn định; EndpointSlice biểu diễn backend; DNS phân giải tên Service thành địa chỉ để client kết nối.
- NetworkPolicy kiểm soát ingress/egress ở mức Pod khi CNI hỗ trợ thực thi; nó không thay thế firewall hoặc TLS.
- Khi chẩn đoán, kiểm tra theo thứ tự DNS, Service/EndpointSlice, Pod listener, policy, CNI, route liên node, MTU và ứng dụng.

Khi lần theo đường đi từ socket của Pod nguồn tới socket Pod đích, người vận hành có thể phân biệt lỗi phân giải tên, chọn backend, mạng cục bộ, mạng liên node và ứng dụng. Đây là cơ sở để vận hành service discovery và kết nối workload ổn định trên cluster.
